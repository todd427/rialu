"""
v2_observations/lineage.py — Concurrent run, attempt, session, heartbeat,
freshness, and agent handover checkpoint tracking for RIALU-005 (G2–G4).

Uses existing `v2_records` repository & event/outbox helpers on disposable
SQLite databases — zero new shared tables, zero schema edits, zero live hooks,
and zero control execution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import copy
import json
import sqlite3
from typing import Any, Optional

from slugs import atomic_write_savepoint, normalize_utc, parse_utc
from v2_observations.adapters import (
    AdapterObservationBatch,
    AdapterRegistry,
    NormalizedSessionObservation,
)
from v2_observations.contracts import (
    ACTIVITY_STATES,
    AttributionRecord,
    ControlExecutionHeldError,
    OBSERVATION_SCHEMA_VERSION,
    ObservationError,
    ProcessGenerationIdentity,
    ProgressMetric,
    RepoProvenance,
    opaque_ref,
    redact_boundary_payload,
    sanitize_safe_label,
)
from v2_records.ids import canonical_json, payload_sha256
from v2_records.repository import (
    HeldJobAuthorityError,
    IdempotencyConflictError,
    assert_proposal_cannot_authorise_execution,
    create_attempt,
    create_job_proposal,
    create_session,
    record_event,
)
from v2_records.transitions import TERMINAL_EXECUTION_STATES


@dataclass
class TrackedMachineState:
    """In-memory projection of an enrolled machine's latest observation state."""

    machine_uid: str
    machine_alias: str
    host_boot_id: str
    observed_liveness: str = "unknown"
    last_observed_at_utc: Optional[str] = None
    last_ingested_at_utc: Optional[str] = None
    last_source: Optional[str] = None
    coverage_status: str = "unknown"
    reconnect_count: int = 0
    boot_history: list[str] = field(default_factory=list)
    stale_after_seconds: float = 120.0

    def freshness_at(self, now_utc: str) -> dict[str, Any]:
        if self.last_observed_at_utc is None:
            return {
                "freshness_status": "unknown",
                "effective_liveness": "unknown",
                "age_seconds": None,
            }
        now_dt = parse_utc(now_utc)
        obs_dt = parse_utc(self.last_observed_at_utc)
        assert now_dt is not None and obs_dt is not None
        age = max(0.0, (now_dt - obs_dt).total_seconds())
        if age > self.stale_after_seconds:
            return {
                "freshness_status": "stale",
                "effective_liveness": "stale",
                "age_seconds": round(age, 3),
            }
        return {
            "freshness_status": "fresh",
            "effective_liveness": self.observed_liveness,
            "age_seconds": round(age, 3),
        }


@dataclass
class TrackedSessionState:
    """Projected state for one distinct process-generation / session observation."""

    identity_key: str  # Stable key bound to process_generation (resilient to PID reuse!)
    session_uid: Optional[str]
    adapter_id: str
    adapter_version: Optional[str]
    version_status: str
    qualification_scope: str
    session_mode: str  # "managed" | "external_view_only"
    terminal_name: str
    process_identity: ProcessGenerationIdentity
    attribution: AttributionRecord
    repo_provenance: Optional[RepoProvenance]
    observed_liveness: str
    activity_state: str
    waiting_for_input: Optional[bool]
    wait_reason: Optional[str]
    terminal_activity_at_utc: Optional[str]
    progress: ProgressMetric
    execution_state: str
    scientific_verdict: str
    model_turn_ended: bool
    first_observed_at_utc: str
    last_observed_at_utc: str
    last_ingested_at_utc: str
    last_source: str
    coverage_status: str
    safe_summary: str
    detached: bool = False
    absent_since_utc: Optional[str] = None
    stale_after_seconds: float = 120.0
    uncertainty_notes: list[str] = field(default_factory=list)
    redacted_fields: list[str] = field(default_factory=list)
    heartbeat_count: int = 1
    out_of_order_events_ignored: int = 0

    def view_at(self, now_utc: str) -> dict[str, Any]:
        """Return a freshness-aware read-only projection at `now_utc`.

        Distinguishes unknown, stale, idle, waiting, progressing, and exited
        while preserving last-known state + timestamps.
        """
        now_dt = parse_utc(now_utc)
        obs_dt = parse_utc(self.last_observed_at_utc)
        assert now_dt is not None and obs_dt is not None
        age = max(0.0, (now_dt - obs_dt).total_seconds())
        is_stale = (
            self.observed_liveness not in {"exited", "lost"}
            and age > self.stale_after_seconds
        )
        if self.observed_liveness == "exited":
            effective_activity = "exited"
            effective_liveness = "exited"
            freshness_status = "fresh" if self.coverage_status == "complete" else "unknown"
        elif self.coverage_status in {"denied", "unavailable", "unknown"}:
            effective_activity = "unknown"
            effective_liveness = "unknown"
            freshness_status = "unknown"
        elif is_stale:
            effective_activity = "stale"
            effective_liveness = "stale"
            freshness_status = "stale"
        else:
            effective_activity = self.activity_state
            effective_liveness = self.observed_liveness
            freshness_status = "fresh"

        return {
            "identity_key": self.identity_key,
            "session_uid": self.session_uid,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "version_status": self.version_status,
            "qualification_scope": self.qualification_scope,
            "session_mode": self.session_mode,
            "terminal_name": self.terminal_name,
            "detached": self.detached,
            "process_identity": self.process_identity.to_dict(),
            "attribution": self.attribution.to_dict(),
            "repo_provenance": self.repo_provenance.to_dict() if self.repo_provenance else None,
            "observed_liveness": effective_liveness,
            "last_known_liveness": self.observed_liveness,
            "activity_state": effective_activity,
            "last_known_activity_state": self.activity_state,
            "waiting_for_input": self.waiting_for_input,
            "wait_reason": self.wait_reason,
            "terminal_activity_at_utc": self.terminal_activity_at_utc,
            "progress": self.progress.to_dict(),
            "execution_state": self.execution_state,
            "scientific_verdict": self.scientific_verdict,
            "model_turn_ended": self.model_turn_ended,
            "first_observed_at_utc": self.first_observed_at_utc,
            "last_observed_at_utc": self.last_observed_at_utc,
            "last_ingested_at_utc": self.last_ingested_at_utc,
            "age_seconds": round(age, 3),
            "freshness_status": freshness_status,
            "last_source": self.last_source,
            "coverage_status": self.coverage_status,
            "absent_since_utc": self.absent_since_utc,
            "safe_summary": self.safe_summary,
            "uncertainty_notes": list(self.uncertainty_notes),
            "heartbeat_count": self.heartbeat_count,
            "out_of_order_events_ignored": self.out_of_order_events_ignored,
        }


@dataclass(frozen=True)
class HandoverCheckpoint:
    """Scoped, redacted handover checkpoint preserving work identity across agent changes."""

    handover_uid: str
    brief_revision_uid: str
    project_uid: str
    run_uid: str
    attempt_uid: str
    from_session_uid: str
    from_adapter_id: str
    target_adapter_id: str
    checkpoint_summary: str
    outstanding_gates: tuple[str, ...]
    permitted_changes: tuple[str, ...]
    preserved_evidence_refs: tuple[dict[str, Any], ...]
    uncertainty_notes: tuple[str, ...]
    model_turn_ended: bool
    execution_state: str
    scientific_verdict: str
    created_at_utc: str
    actor_id: str
    redacted_fields: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": OBSERVATION_SCHEMA_VERSION,
            "handover_uid": self.handover_uid,
            "brief_revision_uid": self.brief_revision_uid,
            "project_uid": self.project_uid,
            "run_uid": self.run_uid,
            "attempt_uid": self.attempt_uid,
            "from_session_uid": self.from_session_uid,
            "from_adapter_id": self.from_adapter_id,
            "target_adapter_id": self.target_adapter_id,
            "checkpoint_summary": self.checkpoint_summary,
            "outstanding_gates": list(self.outstanding_gates),
            "permitted_changes": list(self.permitted_changes),
            "preserved_evidence_refs": [dict(r) for r in self.preserved_evidence_refs],
            "uncertainty_notes": list(self.uncertainty_notes),
            "model_turn_ended": self.model_turn_ended,
            "execution_state": self.execution_state,
            "scientific_verdict": self.scientific_verdict,
            "created_at_utc": self.created_at_utc,
            "actor_id": self.actor_id,
            "redacted_fields": list(self.redacted_fields),
        }


class ObservationLedger:
    """Deterministic observation, heartbeat, concurrency, and handover tracker.

    Optionally persists immutable provenance events & held proposals to a
    disposable v2 SQLite connection via `v2_records` helpers — zero new tables.
    """

    def __init__(
        self,
        registry: AdapterRegistry,
        *,
        stale_after_seconds: float = 120.0,
    ) -> None:
        self.registry = registry
        self.stale_after_seconds = float(stale_after_seconds)
        self._machines: dict[str, TrackedMachineState] = {}
        self._sessions: dict[str, TrackedSessionState] = {}
        # Latest snapshot timestamp per (machine_uid, adapter_id) to detect out-of-order batches
        self._latest_batch_ts: dict[tuple[str, str], str] = {}
        # Dedupe cache for in-memory mode when no SQLite connection is passed
        self._seen_events: dict[tuple[str, str], str] = {}
        self._handovers: dict[str, HandoverCheckpoint] = {}

    @classmethod
    def from_db(
        cls,
        conn: sqlite3.Connection,
        registry: AdapterRegistry,
        *,
        stale_after_seconds: float = 120.0,
    ) -> ObservationLedger:
        """Reconstruct durable handover checkpoints and observation state from SQLite.

        Honest restart invariant: persisted `v2_sessions` or `v2_machines` rows that
        have NO durable heartbeat proof are reconstructed strictly with
        `observed_liveness="unknown"` and `activity_state="unknown"` (never fabricated).
        """
        ledger = cls(registry, stale_after_seconds=stale_after_seconds)
        ledger.load_from_db(conn)
        return ledger

    def load_from_db(self, conn: sqlite3.Connection) -> dict[str, Any]:
        """Load persisted handovers, durable heartbeat checkpoints, and unproved persisted rows."""
        self._machines = {}
        self._sessions = {}
        self._latest_batch_ts = {}
        self._seen_events = {}
        self._handovers = {}

        # 1. Reconstruct handover checkpoints
        h_rows = conn.execute(
            """
            SELECT payload_json FROM v2_events
            WHERE event_type = 'handover.checkpoint_created'
            ORDER BY rowid ASC
            """
        ).fetchall()
        for r in h_rows:
            d = json.loads(r["payload_json"])
            cp = HandoverCheckpoint(
                handover_uid=str(d["handover_uid"]),
                brief_revision_uid=str(d["brief_revision_uid"]),
                project_uid=str(d["project_uid"]),
                run_uid=str(d["run_uid"]),
                attempt_uid=str(d["attempt_uid"]),
                from_session_uid=str(d["from_session_uid"]),
                from_adapter_id=str(d["from_adapter_id"]),
                target_adapter_id=str(d["target_adapter_id"]),
                checkpoint_summary=str(d["checkpoint_summary"]),
                outstanding_gates=tuple(str(g) for g in (d.get("outstanding_gates") or [])),
                permitted_changes=tuple(str(p) for p in (d.get("permitted_changes") or [])),
                preserved_evidence_refs=tuple(dict(x) for x in (d.get("preserved_evidence_refs") or []) if isinstance(x, dict)),
                uncertainty_notes=tuple(str(n) for n in (d.get("uncertainty_notes") or [])),
                model_turn_ended=bool(d.get("model_turn_ended", False)),
                execution_state=str(d.get("execution_state") or "unknown"),
                scientific_verdict=str(d.get("scientific_verdict") or "pending"),
                created_at_utc=str(d["created_at_utc"]),
                actor_id=str(d.get("actor_id") or "unknown"),
                redacted_fields=tuple(str(x) for x in (d.get("redacted_fields") or [])),
            )
            self._handovers[cp.handover_uid] = cp

        # 2. Reconstruct machines & sessions from durable redacted observation.heartbeat events
        hb_rows = conn.execute(
            """
            SELECT producer, source_event_id, entity_uid, occurred_at_utc, ingested_at_utc, payload_json, payload_sha256
            FROM v2_events
            WHERE event_type = 'observation.heartbeat'
            ORDER BY rowid ASC
            """
        ).fetchall()
        for r in hb_rows:
            self._seen_events[(str(r["producer"]), str(r["source_event_id"]))] = str(r["payload_sha256"])
            p = json.loads(r["payload_json"])
            m_uid = str(r["entity_uid"])
            m_alias = str(p.get("machine_alias") or m_uid)
            boot_id = str(p.get("host_boot_id") or "boot-unknown")
            obs_utc = str(p.get("observed_at_utc") or r["occurred_at_utc"])
            ing_utc = str(r["ingested_at_utc"])
            cov = str(p.get("coverage_status") or "unknown")
            adapter_id = str(p.get("adapter_id") or "unknown")

            machine = self._machines.get(m_uid)
            obs_dt = parse_utc(obs_utc)
            if machine is None:
                self._machines[m_uid] = TrackedMachineState(
                    machine_uid=m_uid,
                    machine_alias=m_alias,
                    host_boot_id=boot_id,
                    observed_liveness="alive" if cov in {"complete", "partial"} else "unknown",
                    last_observed_at_utc=obs_utc,
                    last_ingested_at_utc=ing_utc,
                    last_source=str(p.get("source") or r["producer"]),
                    coverage_status=cov,
                    boot_history=[boot_id],
                    stale_after_seconds=self.stale_after_seconds,
                )
            else:
                prev_dt = parse_utc(machine.last_observed_at_utc) if machine.last_observed_at_utc else None
                if obs_dt is not None and (prev_dt is None or obs_dt >= prev_dt):
                    if boot_id not in machine.boot_history:
                        machine.boot_history.append(boot_id)
                    if boot_id != machine.host_boot_id:
                        machine.reconnect_count += 1
                        for sess in self._sessions.values():
                            if (
                                sess.process_identity.machine_uid == m_uid
                                and sess.process_identity.host_boot_id != boot_id
                                and sess.observed_liveness not in {"exited", "lost"}
                            ):
                                sess.observed_liveness = "exited"
                                sess.activity_state = "exited"
                                sess.absent_since_utc = obs_utc
                    machine.machine_alias = m_alias
                    machine.host_boot_id = boot_id
                    machine.last_observed_at_utc = obs_utc
                    machine.last_ingested_at_utc = ing_utc
                    machine.coverage_status = cov
                    machine.observed_liveness = "alive" if cov in {"complete", "partial"} else "unknown"

            scope_key = (m_uid, adapter_id)
            latest_ts = self._latest_batch_ts.get(scope_key)
            if latest_ts is not None and obs_dt is not None:
                latest_dt = parse_utc(latest_ts)
                if latest_dt is not None and obs_dt < latest_dt:
                    continue
            self._latest_batch_ts[scope_key] = obs_utc

            seen_gens: set[str] = set()
            for s_raw in p.get("session_snapshots") or []:
                if not isinstance(s_raw, dict):
                    continue
                pi_raw = s_raw.get("process_identity") or {}
                proc_id = ProcessGenerationIdentity(
                    machine_uid=str(pi_raw.get("machine_uid") or m_uid),
                    machine_alias=str(pi_raw.get("machine_alias") or m_alias),
                    host_boot_id=str(pi_raw.get("host_boot_id") or boot_id),
                    pid=int(pi_raw.get("pid") or 0),
                    process_start_time_utc=str(pi_raw.get("process_start_time_utc") or obs_utc),
                )
                ik = str(s_raw.get("identity_key") or proc_id.process_generation)
                seen_gens.add(ik)
                attr_raw = s_raw.get("attribution") or {}
                attr = AttributionRecord(
                    project_uid=attr_raw.get("project_uid"),
                    run_uid=attr_raw.get("run_uid"),
                    attempt_uid=attr_raw.get("attempt_uid"),
                    session_uid=attr_raw.get("session_uid"),
                    launcher_ref=attr_raw.get("launcher_ref"),
                    confidence=str(attr_raw.get("confidence") or "unknown"),
                    evidence_basis=tuple(str(x) for x in (attr_raw.get("evidence_basis") or ())),
                    uncertainty_notes=tuple(str(x) for x in (attr_raw.get("uncertainty_notes") or ())),
                )
                rp_raw = s_raw.get("repo_provenance")
                rp = (
                    RepoProvenance(
                        repository_full_name=rp_raw.get("repository_full_name"),
                        revision_sha=rp_raw.get("revision_sha"),
                        branch_name=rp_raw.get("branch_name"),
                        worktree_uid=rp_raw.get("worktree_uid"),
                        worktree_label=rp_raw.get("worktree_label"),
                        verified=bool(rp_raw.get("verified", False)),
                        provenance_source=str(rp_raw.get("provenance_source") or "unverified"),
                        uncertainty_reason=rp_raw.get("uncertainty_reason"),
                    )
                    if isinstance(rp_raw, dict)
                    else None
                )
                prog_raw = s_raw.get("progress") or {}
                prog = ProgressMetric(
                    status=str(prog_raw.get("status") or "unknown"),
                    numerator=prog_raw.get("numerator"),
                    denominator=prog_raw.get("denominator"),
                    unit=prog_raw.get("unit"),
                    is_estimate=bool(prog_raw.get("is_estimate", False)),
                    estimate_source=prog_raw.get("estimate_source"),
                    observed_at_utc=prog_raw.get("observed_at_utc"),
                    checkpoint_id=prog_raw.get("checkpoint_id"),
                )
                existing_s = self._sessions.get(ik)
                first_obs = existing_s.first_observed_at_utc if existing_s else obs_utc
                hb_count = (existing_s.heartbeat_count + 1) if existing_s else 1
                self._sessions[ik] = TrackedSessionState(
                    identity_key=ik,
                    session_uid=s_raw.get("session_uid"),
                    adapter_id=str(s_raw.get("adapter_id") or adapter_id),
                    adapter_version=s_raw.get("adapter_version"),
                    version_status=str(s_raw.get("version_status") or "unknown_degraded"),
                    qualification_scope=str(s_raw.get("qualification_scope") or "fixture_validated"),
                    session_mode=str(s_raw.get("session_mode") or "managed"),
                    terminal_name=str(s_raw.get("terminal_name") or f"term-{ik[:8]}"),
                    process_identity=proc_id,
                    attribution=attr,
                    repo_provenance=rp,
                    observed_liveness=str(s_raw.get("observed_liveness") or "unknown"),
                    activity_state=str(s_raw.get("activity_state") or "unknown"),
                    waiting_for_input=s_raw.get("waiting_for_input"),
                    wait_reason=s_raw.get("wait_reason"),
                    terminal_activity_at_utc=s_raw.get("terminal_activity_at_utc"),
                    progress=prog,
                    execution_state=str(s_raw.get("execution_state") or "unknown"),
                    scientific_verdict=str(s_raw.get("scientific_verdict") or "pending"),
                    model_turn_ended=bool(s_raw.get("model_turn_ended", False)),
                    first_observed_at_utc=first_obs,
                    last_observed_at_utc=obs_utc,
                    last_ingested_at_utc=ing_utc,
                    last_source=str(s_raw.get("last_source") or r["producer"]),
                    coverage_status=str(s_raw.get("coverage_status") or cov),
                    safe_summary=str(s_raw.get("safe_summary") or "reconstructed-session"),
                    detached=bool(s_raw.get("detached", False)),
                    stale_after_seconds=self.stale_after_seconds,
                    uncertainty_notes=[str(u) for u in (s_raw.get("uncertainty_notes") or [])],
                    heartbeat_count=hb_count,
                )

            if cov == "complete" and "session_snapshots" in p:
                for ik, sess in self._sessions.items():
                    if (
                        sess.process_identity.machine_uid == m_uid
                        and sess.process_identity.host_boot_id == boot_id
                        and sess.adapter_id == adapter_id
                        and ik not in seen_gens
                        and sess.observed_liveness not in {"exited", "lost"}
                    ):
                        sess.observed_liveness = "exited"
                        sess.activity_state = "exited"
                        sess.absent_since_utc = obs_utc
                        sess.last_observed_at_utc = obs_utc

        # 3. Audit persisted v2_machines / v2_sessions lacking durable heartbeat proof -> explicitly mark UNKNOWN (never fabricate!)
        m_rows = conn.execute(
            "SELECT machine_uid, machine_name, host_boot_id FROM v2_machines ORDER BY machine_uid ASC"
        ).fetchall()
        machine_alias_map: dict[str, str] = {}
        for mr in m_rows:
            muid = str(mr["machine_uid"])
            malias = str(mr["machine_name"] or muid)
            machine_alias_map[muid] = malias
            if muid not in self._machines:
                self._machines[muid] = TrackedMachineState(
                    machine_uid=muid,
                    machine_alias=malias,
                    host_boot_id=str(mr["host_boot_id"] or "boot-unknown"),
                    observed_liveness="unknown",
                    last_observed_at_utc=None,
                    last_ingested_at_utc=None,
                    last_source="v2_machines_persisted_unproved",
                    coverage_status="unknown",
                    boot_history=[str(mr["host_boot_id"] or "boot-unknown")],
                    stale_after_seconds=self.stale_after_seconds,
                )

        s_rows = conn.execute(
            """
            SELECT session_uid, project_uid, run_uid, attempt_uid, machine_uid,
                   agent_kind, host_boot_id, process_generation, started_at_utc
            FROM v2_sessions
            ORDER BY started_at_utc ASC, session_uid ASC
            """
        ).fetchall()
        for sr in s_rows:
            pgen = str(sr["process_generation"] or "")
            if not pgen or pgen in self._sessions:
                continue
            muid = str(sr["machine_uid"] or "mch_unknown")
            malias = machine_alias_map.get(muid, muid)
            started_utc = str(sr["started_at_utc"])
            proc_id = ProcessGenerationIdentity(
                machine_uid=muid,
                machine_alias=malias,
                host_boot_id=str(sr["host_boot_id"] or "boot-unknown"),
                pid=0,
                process_start_time_utc=started_utc,
            )
            # Preserve exact stored process_generation when reconstructed from v2_sessions
            class _PersistedProcessIdentity(ProcessGenerationIdentity):
                @property
                def process_generation(self) -> str:
                    return pgen

            persisted_pid = _PersistedProcessIdentity(
                machine_uid=proc_id.machine_uid,
                machine_alias=proc_id.machine_alias,
                host_boot_id=proc_id.host_boot_id,
                pid=0,
                process_start_time_utc=started_utc,
            )
            self._sessions[pgen] = TrackedSessionState(
                identity_key=pgen,
                session_uid=str(sr["session_uid"]),
                adapter_id=str(sr["agent_kind"] or "unknown"),
                adapter_version=None,
                version_status="unknown_degraded",
                qualification_scope="fixture_validated",
                session_mode="managed",
                terminal_name=f"persisted-{str(sr['session_uid'])[:10]}",
                process_identity=persisted_pid,
                attribution=AttributionRecord(
                    project_uid=sr["project_uid"],
                    run_uid=sr["run_uid"],
                    attempt_uid=sr["attempt_uid"],
                    session_uid=str(sr["session_uid"]),
                    confidence="verified" if sr["run_uid"] else "unknown",
                    evidence_basis=("v2_session_record",) if sr["run_uid"] else (),
                ),
                repo_provenance=None,
                observed_liveness="unknown",
                activity_state="unknown",
                waiting_for_input=None,
                wait_reason=None,
                terminal_activity_at_utc=None,
                progress=ProgressMetric(status="unknown"),
                execution_state="unknown",
                scientific_verdict="pending",
                model_turn_ended=False,
                first_observed_at_utc=started_utc,
                last_observed_at_utc=started_utc,
                last_ingested_at_utc=started_utc,
                last_source="v2_sessions_persisted_unproved",
                coverage_status="unknown",
                safe_summary="Persisted session without post-restart heartbeat proof (state unknown)",
                stale_after_seconds=self.stale_after_seconds,
                uncertainty_notes=[
                    "Reconstructed from persisted v2_sessions row after restart without durable heartbeat proof; live activity is unknown (not fabricated)."
                ],
                heartbeat_count=0,
            )

        return {
            "handovers_reconstructed": len(self._handovers),
            "machines_reconstructed": len(self._machines),
            "sessions_reconstructed": len(self._sessions),
        }

    def _dedupe_or_record_event(
        self,
        *,
        conn: Optional[sqlite3.Connection],
        producer: str,
        source_event_id: str,
        entity_type: str,
        entity_uid: str,
        event_type: str,
        actor_id: str,
        actor_role: str,
        payload: dict[str, Any],
        occurred_at_utc: str,
        ingested_at_utc: str,
        outbox_topic: Optional[str] = None,
    ) -> tuple[bool, Optional[dict[str, Any]]]:
        """Record event via v2_records when conn is supplied, else dedupe in-memory."""
        sanitized_payload, _ = redact_boundary_payload(payload)
        if conn is not None:
            evt = record_event(
                conn,
                source_event_id=source_event_id,
                producer=producer,
                entity_type=entity_type,
                entity_uid=entity_uid,
                event_type=event_type,
                actor_id=actor_id,
                actor_role=actor_role,
                payload=sanitized_payload,
                occurred_at_utc=occurred_at_utc,
                ingested_at_utc=ingested_at_utc,
                outbox_topic=outbox_topic,
            )
            return bool(evt["deduplicated"]), evt

        digest = payload_sha256(
            {
                "entity_type": entity_type,
                "entity_uid": entity_uid,
                "event_type": event_type,
                "payload": sanitized_payload,
            }
        )
        key = (producer, source_event_id)
        if key in self._seen_events:
            if self._seen_events[key] != digest:
                raise IdempotencyConflictError(
                    f"Conflicting heartbeat replay for ({producer!r}, {source_event_id!r})"
                )
            return True, None
        self._seen_events[key] = digest
        return False, None

    def ingest_heartbeat(
        self,
        *,
        adapter_id: str,
        snapshot: dict[str, Any],
        source_event_id: str,
        producer: str = "worker-fixture-observer",
        version: Optional[str] = None,
        ingested_at_utc: Optional[str] = None,
        conn: Optional[sqlite3.Connection] = None,
    ) -> dict[str, Any]:
        """Ingest one versioned adapter fixture heartbeat with dedupe, ordering, and empty-list handling."""
        batch: AdapterObservationBatch = self.registry.ingest_fixture(
            adapter_id, snapshot, version=version
        )
        ing_utc = normalize_utc(ingested_at_utc) or batch.observed_at_utc

        raw_sessions_for_persist = snapshot.get("sessions") if isinstance(snapshot.get("sessions"), list) else []
        durable_session_snapshots: list[dict[str, Any]] = []
        for idx, obs in enumerate(batch.observations):
            raw_rec = (
                raw_sessions_for_persist[idx]
                if idx < len(raw_sessions_for_persist) and isinstance(raw_sessions_for_persist[idx], dict)
                else {}
            )
            durable_session_snapshots.append({
                "identity_key": obs.process_identity.process_generation,
                "session_uid": obs.attribution.session_uid,
                "adapter_id": obs.adapter_id,
                "adapter_version": obs.adapter_version,
                "version_status": obs.version_status,
                "qualification_scope": obs.qualification_scope,
                "session_mode": obs.session_mode,
                "terminal_name": obs.terminal_name,
                "process_identity": obs.process_identity.to_dict(),
                "attribution": obs.attribution.to_dict(),
                "repo_provenance": obs.repo_provenance.to_dict() if obs.repo_provenance else None,
                "observed_liveness": obs.observed_liveness,
                "activity_state": obs.activity_state,
                "waiting_for_input": obs.waiting_for_input,
                "wait_reason": obs.wait_reason,
                "terminal_activity_at_utc": obs.terminal_activity_at_utc,
                "progress": obs.progress.to_dict(),
                "execution_state": obs.execution_state,
                "scientific_verdict": obs.scientific_verdict,
                "model_turn_ended": obs.model_turn_ended,
                "coverage_status": obs.coverage_status,
                "safe_summary": obs.safe_summary,
                "detached": bool(raw_rec.get("detached", False)),
                "uncertainty_notes": list(obs.uncertainty_notes),
                "last_source": obs.source,
            })

        deduped, evt = self._dedupe_or_record_event(
            conn=conn,
            producer=producer,
            source_event_id=source_event_id,
            entity_type="machine",
            entity_uid=batch.machine_uid,
            event_type="observation.heartbeat",
            actor_id=producer,
            actor_role="worker",
            payload={
                "adapter_id": adapter_id,
                "adapter_version": batch.profile.declared_version,
                "version_status": batch.profile.version_status,
                "machine_alias": batch.machine_alias,
                "host_boot_id": batch.host_boot_id,
                "observed_at_utc": batch.observed_at_utc,
                "coverage_status": batch.coverage_status,
                "explicit_empty": batch.explicit_empty,
                "session_count": len(batch.observations),
                "session_generations": [
                    o.process_identity.process_generation for o in batch.observations
                ],
                "session_snapshots": durable_session_snapshots,
            },
            occurred_at_utc=batch.observed_at_utc,
            ingested_at_utc=ing_utc,
            outbox_topic=None,
        )
        if deduped:
            return {
                "deduplicated": True,
                "out_of_order": False,
                "applied": False,
                "batch": batch.to_dict(),
                "event": evt,
                "sessions_updated": [],
                "sessions_marked_exited": [],
            }

        # Update machine state (handles reconnects & boot changes without duplicating machine)
        machine = self._machines.get(batch.machine_uid)
        batch_dt = parse_utc(batch.observed_at_utc)
        assert batch_dt is not None

        if machine is None:
            machine = TrackedMachineState(
                machine_uid=batch.machine_uid,
                machine_alias=batch.machine_alias,
                host_boot_id=batch.host_boot_id,
                observed_liveness="alive" if batch.coverage_status == "complete" else "unknown",
                last_observed_at_utc=batch.observed_at_utc,
                last_ingested_at_utc=ing_utc,
                last_source=batch.source,
                coverage_status=batch.coverage_status,
                boot_history=[batch.host_boot_id],
                stale_after_seconds=self.stale_after_seconds,
            )
            self._machines[batch.machine_uid] = machine
        else:
            prev_dt = parse_utc(machine.last_observed_at_utc) if machine.last_observed_at_utc else None
            if prev_dt is None or batch_dt >= prev_dt:
                gap_seconds = (batch_dt - prev_dt).total_seconds() if prev_dt is not None else 0.0
                if gap_seconds > self.stale_after_seconds or batch.host_boot_id != machine.host_boot_id:
                    machine.reconnect_count += 1
                if batch.host_boot_id not in machine.boot_history:
                    machine.boot_history.append(batch.host_boot_id)
                # If machine rebooted (host_boot_id changed), prior boot sessions cannot stay alive
                if batch.host_boot_id != machine.host_boot_id:
                    for sess in self._sessions.values():
                        if (
                            sess.process_identity.machine_uid == batch.machine_uid
                            and sess.process_identity.host_boot_id != batch.host_boot_id
                            and sess.observed_liveness not in {"exited", "lost"}
                        ):
                            sess.observed_liveness = "exited"
                            sess.activity_state = "exited"
                            sess.absent_since_utc = batch.observed_at_utc
                            sess.uncertainty_notes.append(
                                f"Host rebooted ({sess.process_identity.host_boot_id} -> {batch.host_boot_id}); prior boot process exited."
                            )
                machine.machine_alias = batch.machine_alias
                machine.host_boot_id = batch.host_boot_id
                machine.last_observed_at_utc = batch.observed_at_utc
                machine.last_ingested_at_utc = ing_utc
                machine.last_source = batch.source
                machine.coverage_status = batch.coverage_status
                machine.observed_liveness = (
                    "alive" if batch.coverage_status in {"complete", "partial"} else "unknown"
                )

        # Out-of-order batch detection per (machine_uid, adapter_id)
        scope_key = (batch.machine_uid, adapter_id)
        latest_ts = self._latest_batch_ts.get(scope_key)
        if latest_ts is not None:
            latest_dt = parse_utc(latest_ts)
            assert latest_dt is not None
            if batch_dt < latest_dt:
                for obs in batch.observations:
                    ik = obs.process_identity.process_generation
                    if ik in self._sessions:
                        self._sessions[ik].out_of_order_events_ignored += 1
                return {
                    "deduplicated": False,
                    "out_of_order": True,
                    "applied": False,
                    "batch": batch.to_dict(),
                    "event": evt,
                    "sessions_updated": [],
                    "sessions_marked_exited": [],
                }
        self._latest_batch_ts[scope_key] = batch.observed_at_utc

        # Apply session observations (each keyed by stable process_generation so PID reuse never collides)
        seen_generations: set[str] = set()
        updated_keys: list[str] = []
        raw_sessions = snapshot.get("sessions") if isinstance(snapshot.get("sessions"), list) else []

        for idx, obs in enumerate(batch.observations):
            raw_rec = raw_sessions[idx] if idx < len(raw_sessions) and isinstance(raw_sessions[idx], dict) else {}
            detached = bool(raw_rec.get("detached", False))
            ik = obs.process_identity.process_generation
            seen_generations.add(ik)
            existing = self._sessions.get(ik)

            if existing is None:
                self._sessions[ik] = TrackedSessionState(
                    identity_key=ik,
                    session_uid=obs.attribution.session_uid,
                    adapter_id=obs.adapter_id,
                    adapter_version=obs.adapter_version,
                    version_status=obs.version_status,
                    qualification_scope=obs.qualification_scope,
                    session_mode=obs.session_mode,
                    terminal_name=obs.terminal_name,
                    process_identity=obs.process_identity,
                    attribution=obs.attribution,
                    repo_provenance=obs.repo_provenance,
                    observed_liveness=obs.observed_liveness,
                    activity_state=obs.activity_state,
                    waiting_for_input=obs.waiting_for_input,
                    wait_reason=obs.wait_reason,
                    terminal_activity_at_utc=obs.terminal_activity_at_utc,
                    progress=obs.progress,
                    execution_state=obs.execution_state,
                    scientific_verdict=obs.scientific_verdict,
                    model_turn_ended=obs.model_turn_ended,
                    first_observed_at_utc=obs.observed_at_utc,
                    last_observed_at_utc=obs.observed_at_utc,
                    last_ingested_at_utc=ing_utc,
                    last_source=obs.source,
                    coverage_status=obs.coverage_status,
                    safe_summary=obs.safe_summary,
                    detached=detached,
                    stale_after_seconds=self.stale_after_seconds,
                    uncertainty_notes=list(obs.uncertainty_notes),
                    redacted_fields=list(obs.redacted_fields),
                    heartbeat_count=1,
                )
                updated_keys.append(ik)
            else:
                prev_obs_dt = parse_utc(existing.last_observed_at_utc)
                curr_obs_dt = parse_utc(obs.observed_at_utc)
                assert prev_obs_dt is not None and curr_obs_dt is not None
                if curr_obs_dt < prev_obs_dt:
                    existing.out_of_order_events_ignored += 1
                    continue
                # Terminal execution state or confirmed exit cannot be reopened by late/conflicting liveness
                if existing.observed_liveness == "exited" and obs.observed_liveness != "exited":
                    existing.out_of_order_events_ignored += 1
                    existing.uncertainty_notes.append(
                        "Ignored non-exited heartbeat for already-exited process generation."
                    )
                    continue
                existing.observed_liveness = obs.observed_liveness
                existing.activity_state = obs.activity_state
                existing.waiting_for_input = obs.waiting_for_input
                existing.wait_reason = obs.wait_reason
                existing.terminal_activity_at_utc = obs.terminal_activity_at_utc or existing.terminal_activity_at_utc
                existing.progress = obs.progress
                if existing.execution_state not in TERMINAL_EXECUTION_STATES:
                    existing.execution_state = obs.execution_state
                existing.scientific_verdict = obs.scientific_verdict
                existing.model_turn_ended = obs.model_turn_ended or existing.model_turn_ended
                existing.last_observed_at_utc = obs.observed_at_utc
                existing.last_ingested_at_utc = ing_utc
                existing.last_source = obs.source
                existing.coverage_status = obs.coverage_status
                existing.safe_summary = obs.safe_summary
                existing.detached = detached
                existing.heartbeat_count += 1
                updated_keys.append(ik)

        # Handle explicit empty session list or complete snapshot reconciliation:
        # Missing previously-alive sessions on this (machine, boot, adapter) cannot stay phantom running!
        marked_exited: list[str] = []
        if batch.coverage_status == "complete":
            for ik, sess in self._sessions.items():
                if (
                    sess.process_identity.machine_uid == batch.machine_uid
                    and sess.process_identity.host_boot_id == batch.host_boot_id
                    and sess.adapter_id == adapter_id
                    and ik not in seen_generations
                    and sess.observed_liveness not in {"exited", "lost"}
                ):
                    sess.observed_liveness = "exited"
                    sess.activity_state = "exited"
                    sess.coverage_status = "complete"
                    sess.absent_since_utc = batch.observed_at_utc
                    sess.last_observed_at_utc = batch.observed_at_utc
                    sess.last_ingested_at_utc = ing_utc
                    # Never fabricate execution 'finished' or scientific 'positive' from absence!
                    if sess.execution_state == "running":
                        sess.execution_state = "unknown"
                    sess.uncertainty_notes.append(
                        "Absent from complete observation snapshot (explicit empty or departed); "
                        "marked exited without assuming execution completion or scientific success."
                    )
                    marked_exited.append(ik)
        elif batch.coverage_status in {"denied", "unavailable", "partial", "incomplete"}:
            for ik, sess in self._sessions.items():
                if (
                    sess.process_identity.machine_uid == batch.machine_uid
                    and sess.adapter_id == adapter_id
                    and ik not in seen_generations
                    and sess.observed_liveness not in {"exited", "lost"}
                ):
                    sess.coverage_status = batch.coverage_status
                    sess.uncertainty_notes.append(
                        f"Coverage degraded ({batch.coverage_status}); preserving last known state without silent resolution."
                    )

        return {
            "deduplicated": False,
            "out_of_order": False,
            "applied": True,
            "batch": batch.to_dict(),
            "event": evt,
            "sessions_updated": updated_keys,
            "sessions_marked_exited": marked_exited,
        }

    def snapshot_view(self, *, now_utc: str) -> dict[str, Any]:
        """Compute accurate, freshness-aware machine/session/run counts at `now_utc`."""
        now_norm = normalize_utc(now_utc)
        if now_norm is None:
            raise ObservationError("now_utc must be a valid UTC timestamp.")

        machines_out = []
        for m in sorted(self._machines.values(), key=lambda x: x.machine_alias):
            f = m.freshness_at(now_norm)
            machines_out.append({
                "machine_uid": m.machine_uid,
                "machine_alias": m.machine_alias,
                "host_boot_id": m.host_boot_id,
                "observed_liveness": f["effective_liveness"],
                "last_known_liveness": m.observed_liveness,
                "freshness_status": f["freshness_status"],
                "age_seconds": f["age_seconds"],
                "last_observed_at_utc": m.last_observed_at_utc,
                "coverage_status": m.coverage_status,
                "reconnect_count": m.reconnect_count,
                "boot_history": list(m.boot_history),
            })

        sessions_out = [
            s.view_at(now_norm)
            for s in sorted(
                self._sessions.values(),
                key=lambda x: (x.process_identity.machine_alias, x.first_observed_at_utc, x.identity_key),
            )
        ]

        distinct_runs = {
            s["attribution"]["run_uid"]
            for s in sessions_out
            if s["attribution"]["run_uid"] is not None
        }
        active_runs = {
            s["attribution"]["run_uid"]
            for s in sessions_out
            if s["attribution"]["run_uid"] is not None and s["observed_liveness"] not in {"exited", "lost"}
        }
        by_project: dict[str, dict[str, Any]] = {}
        for s in sessions_out:
            puid = s["attribution"]["project_uid"] or "unattributed"
            bucket = by_project.setdefault(
                puid,
                {
                    "session_count": 0,
                    "active_session_count": 0,
                    "managed_count": 0,
                    "external_view_only_count": 0,
                    "distinct_run_uids": set(),
                },
            )
            bucket["session_count"] += 1
            if s["observed_liveness"] not in {"exited", "lost"}:
                bucket["active_session_count"] += 1
            if s["session_mode"] == "managed":
                bucket["managed_count"] += 1
            else:
                bucket["external_view_only_count"] += 1
            if s["attribution"]["run_uid"]:
                bucket["distinct_run_uids"].add(s["attribution"]["run_uid"])

        by_project_json = {
            puid: {
                "session_count": b["session_count"],
                "active_session_count": b["active_session_count"],
                "managed_count": b["managed_count"],
                "external_view_only_count": b["external_view_only_count"],
                "distinct_run_count": len(b["distinct_run_uids"]),
                "distinct_run_uids": sorted(b["distinct_run_uids"]),
            }
            for puid, b in sorted(by_project.items())
        }

        activity_counts: dict[str, int] = {state: 0 for state in sorted(ACTIVITY_STATES)}
        for s in sessions_out:
            st = s["activity_state"]
            activity_counts[st] = activity_counts.get(st, 0) + 1

        return {
            "observed_as_of_utc": now_norm,
            "machines": machines_out,
            "sessions": sessions_out,
            "counts": {
                "machines_total": len(machines_out),
                "sessions_total": len(sessions_out),
                "sessions_active": sum(1 for s in sessions_out if s["observed_liveness"] not in {"exited", "lost"}),
                "sessions_exited": sum(1 for s in sessions_out if s["observed_liveness"] == "exited"),
                "sessions_managed": sum(1 for s in sessions_out if s["session_mode"] == "managed"),
                "sessions_external_view_only": sum(1 for s in sessions_out if s["session_mode"] == "external_view_only"),
                "sessions_detached": sum(1 for s in sessions_out if s["detached"]),
                "distinct_process_generations": len({s["process_identity"]["process_generation"] for s in sessions_out}),
                "distinct_terminal_names": len({s["terminal_name"] for s in sessions_out}),
                "distinct_runs_total": len(distinct_runs),
                "distinct_runs_active": len(active_runs),
                "by_activity_state": activity_counts,
                "by_project": by_project_json,
            },
        }

    # ── G4: Handover Checkpoints, Cross-Agent Continuation & Explicit Retry ──

    def create_handover_checkpoint(
        self,
        *,
        brief_revision_uid: str,
        project_uid: str,
        run_uid: str,
        attempt_uid: str,
        from_session_uid: str,
        from_adapter_id: str,
        target_adapter_id: str,
        checkpoint_summary: str,
        outstanding_gates: list[str],
        permitted_changes: list[str],
        preserved_evidence_refs: list[dict[str, Any]],
        created_at_utc: str,
        actor_id: str = "operator-sim",
        uncertainty_notes: Optional[list[str]] = None,
        model_turn_ended: bool = False,
        execution_state: str = "running",
        scientific_verdict: str = "pending",
        conn: Optional[sqlite3.Connection] = None,
    ) -> HandoverCheckpoint:
        """Create a scoped, redacted handover checkpoint retaining run/brief identity.

        Enforces: a model turn ending never implies scientific success.
        """
        created_norm = normalize_utc(created_at_utc)
        if created_norm is None:
            raise ObservationError("created_at_utc must be a valid UTC timestamp.")
        if model_turn_ended and scientific_verdict == "positive":
            raise ObservationError(
                "A handover checkpoint triggered by model_turn_ended cannot assert scientific_verdict='positive' "
                "without an independently verified result report."
            )

        raw_bundle = {
            "checkpoint_summary": checkpoint_summary,
            "outstanding_gates": list(outstanding_gates),
            "permitted_changes": list(permitted_changes),
            "preserved_evidence_refs": list(preserved_evidence_refs),
            "uncertainty_notes": list(uncertainty_notes or []),
        }
        sanitized, redacted_paths = redact_boundary_payload(raw_bundle)
        safe_summary, summary_redacted = sanitize_safe_label(
            str(sanitized.get("checkpoint_summary") or ""),
            fallback="scoped-handover-checkpoint",
        )
        if summary_redacted:
            redacted_paths.append("$.checkpoint_summary")

        handover_uid = opaque_ref(
            "hnd",
            brief_revision_uid,
            run_uid,
            attempt_uid,
            from_session_uid,
            target_adapter_id,
            created_norm,
        )
        notes_list = [str(n) for n in sanitized.get("uncertainty_notes", [])]
        if model_turn_ended and scientific_verdict == "pending":
            notes_list.append("Prior model turn ended; scientific verdict remains pending verification.")

        cp = HandoverCheckpoint(
            handover_uid=handover_uid,
            brief_revision_uid=brief_revision_uid,
            project_uid=project_uid,
            run_uid=run_uid,
            attempt_uid=attempt_uid,
            from_session_uid=from_session_uid,
            from_adapter_id=from_adapter_id,
            target_adapter_id=target_adapter_id,
            checkpoint_summary=safe_summary,
            outstanding_gates=tuple(str(g) for g in sanitized.get("outstanding_gates", [])),
            permitted_changes=tuple(str(p) for p in sanitized.get("permitted_changes", [])),
            preserved_evidence_refs=tuple(
                dict(r) for r in sanitized.get("preserved_evidence_refs", []) if isinstance(r, dict)
            ),
            uncertainty_notes=tuple(notes_list),
            model_turn_ended=bool(model_turn_ended),
            execution_state=execution_state,
            scientific_verdict=scientific_verdict,
            created_at_utc=created_norm,
            actor_id=actor_id,
            redacted_fields=tuple(redacted_paths),
        )
        if conn is not None:
            with atomic_write_savepoint(conn, "sp_handover_cp"):
                record_event(
                    conn,
                    source_event_id=f"handover:{handover_uid}",
                    producer="v2_observations.handover",
                    entity_type="run",
                    entity_uid=run_uid,
                    event_type="handover.checkpoint_created",
                    actor_id=actor_id,
                    actor_role="operator",
                    payload=cp.to_dict(),
                    occurred_at_utc=created_norm,
                    ingested_at_utc=created_norm,
                    outbox_topic="handover.checkpoint_created",
                )
        self._handovers[handover_uid] = cp
        return cp

    def continue_from_handover(
        self,
        *,
        conn: sqlite3.Connection,
        handover_uid: str,
        target_machine_uid: str,
        target_host_boot_id: str,
        target_pid: int,
        target_process_start_time_utc: str,
        target_worktree_uid: Optional[str] = None,
        continued_at_utc: str,
        actor_id: str = "operator-sim",
    ) -> dict[str, Any]:
        """Continue an interrupted run under a new agent session retaining brief, run, and attempt.

        Creates a distinct `v2_sessions` record linked to the SAME `run_uid` and
        `attempt_uid`, plus an immutable `handover.session_continued` event.
        Zero live launch/control actions are executed.
        """
        cp = self._handovers.get(handover_uid)
        if cp is None:
            raise LookupError(f"Handover checkpoint {handover_uid!r} not found.")
        cont_norm = normalize_utc(continued_at_utc)
        proc_start_norm = normalize_utc(target_process_start_time_utc)
        if cont_norm is None or proc_start_norm is None:
            raise ObservationError("continued_at_utc and target_process_start_time_utc must be valid UTC timestamps.")

        proc_id = ProcessGenerationIdentity(
            machine_uid=target_machine_uid,
            machine_alias=target_machine_uid,
            host_boot_id=target_host_boot_id,
            pid=int(target_pid),
            process_start_time_utc=proc_start_norm,
        )
        new_session = create_session(
            conn,
            project_uid=cp.project_uid,
            run_uid=cp.run_uid,
            attempt_uid=cp.attempt_uid,
            machine_uid=target_machine_uid,
            worktree_uid=target_worktree_uid,
            agent_kind=cp.target_adapter_id,
            agent_id=f"{cp.target_adapter_id}-fixture-continuation",
            host_boot_id=target_host_boot_id,
            process_generation=proc_id.process_generation,
            observed_liveness="alive",
            started_at_utc=cont_norm,
        )
        evt = record_event(
            conn,
            source_event_id=f"handover-continue:{handover_uid}:{new_session['session_uid']}",
            producer="v2_observations.handover",
            entity_type="run",
            entity_uid=cp.run_uid,
            event_type="handover.session_continued",
            actor_id=actor_id,
            actor_role="operator",
            payload={
                "handover_uid": handover_uid,
                "brief_revision_uid": cp.brief_revision_uid,
                "run_uid": cp.run_uid,
                "attempt_uid": cp.attempt_uid,
                "from_session_uid": cp.from_session_uid,
                "from_adapter_id": cp.from_adapter_id,
                "to_session_uid": new_session["session_uid"],
                "to_adapter_id": cp.target_adapter_id,
                "process_generation": proc_id.process_generation,
            },
            occurred_at_utc=cont_norm,
            ingested_at_utc=cont_norm,
            outbox_topic="handover.session_continued",
        )
        return {
            "handover": cp.to_dict(),
            "new_session": new_session,
            "event": evt,
        }

    def create_explicit_retry(
        self,
        *,
        conn: sqlite3.Connection,
        project_uid: str,
        run_uid: str,
        parent_attempt_uid: str,
        brief_revision_uid: str,
        reason: str,
        proposed_by: str = "operator-sim",
        machine_uid: Optional[str] = None,
        worktree_uid: Optional[str] = None,
        created_at_utc: Optional[str] = None,
    ) -> dict[str, Any]:
        """Record an explicit retry as a distinct attempt + inert held job proposal (zero auto-launch)."""
        now = normalize_utc(created_at_utc) if created_at_utc else None
        proposal = create_job_proposal(
            conn,
            project_uid=project_uid,
            brief_revision_uid=brief_revision_uid,
            worktree_uid=worktree_uid,
            title=f"Explicit retry for run {run_uid}",
            command_spec={
                "mode": "held_proposal_only",
                "action": "retry_attempt",
                "run_uid": run_uid,
                "parent_attempt_uid": parent_attempt_uid,
                "reason": sanitize_safe_label(reason, fallback="explicit_retry")[0],
            },
            proposed_by=proposed_by,
            proposed_role="operator",
            created_at_utc=now,
        )
        # Verify the held proposal invariant holds
        try:
            assert_proposal_cannot_authorise_execution(conn, proposal["proposal_uid"])
        except HeldJobAuthorityError:
            pass
        else:
            raise ControlExecutionHeldError("Retry proposal must never confer execution authority.")

        attempt = create_attempt(
            conn,
            run_uid=run_uid,
            brief_revision_uid=brief_revision_uid,
            proposal_uid=proposal["proposal_uid"],
            parent_attempt_uid=parent_attempt_uid,
            worktree_uid=worktree_uid,
            machine_uid=machine_uid,
            created_at_utc=now,
        )
        evt = record_event(
            conn,
            source_event_id=f"retry-attempt:{attempt['attempt_uid']}",
            producer="v2_observations.handover",
            entity_type="run",
            entity_uid=run_uid,
            event_type="run.retry_attempt_created",
            actor_id=proposed_by,
            actor_role="operator",
            payload={
                "run_uid": run_uid,
                "attempt_uid": attempt["attempt_uid"],
                "attempt_number": attempt["attempt_number"],
                "parent_attempt_uid": parent_attempt_uid,
                "proposal_uid": proposal["proposal_uid"],
                "proposal_state": proposal["state"],
                "authority_conferred": proposal["authority_conferred"],
            },
            occurred_at_utc=now,
            ingested_at_utc=now,
            outbox_topic="run.retry_attempt_created",
        )
        return {
            "attempt": attempt,
            "held_proposal": proposal,
            "event": evt,
        }

    def propose_held_control_action(
        self,
        *,
        conn: sqlite3.Connection,
        adapter_id: str,
        action: str,
        project_uid: str,
        proposed_by: str,
        version: Optional[str] = None,
        target_session_uid: Optional[str] = None,
        target_run_uid: Optional[str] = None,
        brief_revision_uid: Optional[str] = None,
        reason: str = "operator_proposed",
        created_at_utc: Optional[str] = None,
    ) -> dict[str, Any]:
        """Record any control request strictly as an inert held `v2_job_proposals` row."""
        spec = self.registry.build_held_control_proposal_spec(
            adapter_id,
            action=action,
            version=version,
            target_session_uid=target_session_uid,
            target_run_uid=target_run_uid,
            reason=reason,
        )
        proposal = create_job_proposal(
            conn,
            project_uid=project_uid,
            brief_revision_uid=brief_revision_uid,
            title=f"Held {adapter_id}.{action} proposal",
            command_spec=spec,
            proposed_by=proposed_by,
            proposed_role="operator",
            created_at_utc=normalize_utc(created_at_utc) if created_at_utc else None,
        )
        return proposal

    def list_handovers(self) -> list[dict[str, Any]]:
        return [
            cp.to_dict()
            for cp in sorted(self._handovers.values(), key=lambda x: (x.created_at_utc, x.handover_uid))
        ]
