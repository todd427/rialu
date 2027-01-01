"""
RIALU-005 G1 — Versioned adapter registry contract tests (4 core + 5th extensible).

Verifies:
- Distinct vendor adapters for AGY, Codex, Claude Code, and MCode.
- Example fifth adapter + custom sixth adapter registered via the exact same
  public `AdapterRegistry.register()` interface with zero core changes.
- Fixture validation explicitly separated from installed-client qualification.
- Unknown versions degrade to labelled observation-only; explicitly unsupported
  versions refuse parsing cleanly.
- All control capabilities stay held_proposal_only/unsupported; direct control
  raises ControlExecutionHeldError; proposals enforce DB CHECK(authority_conferred=0).
- Boundary redaction strips raw terminal output, prompts, transcripts, env,
  cmdline, and canary secrets before storage or export.
- Orthogonal states (unknown, stale, idle, waiting, progressing) and measurable
  vs estimated progress metrics.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

import db as db_mod
from v2_observations import (
    ACTIVITY_STATES,
    AdapterCapabilityDeclaration,
    AdapterVersionProfile,
    CAPABILITY_NAMES,
    ControlExecutionHeldError,
    ExampleFifthAdapter,
    HELD_CONTROL_CAPABILITIES,
    ObservationAdapter,
    ObservationError,
    ObservationLedger,
    ProgressMetric,
    QUALIFICATION_FIXTURE_VALIDATED,
    RawCaptureProhibitedError,
    build_default_registry,
    redact_boundary_payload,
)
from v2_observations.adapters import NormalizedSessionObservation, _common_process_and_attribution
from v2_records.repository import (
    HeldJobAuthorityError,
    assert_proposal_cannot_authorise_execution,
    create_project,
)


def _sample_record(adapter_id: str, **extra) -> dict:
    base = {
        "pid": 2001,
        "process_start_time_utc": "2026-12-30T10:00:00.000Z",
        "project_uid": "prj_synth_01",
        "run_uid": "run_synth_01",
        "attempt_uid": "att_synth_01",
        "session_uid": "ses_synth_01",
        "attribution_evidence": ["v2_session_record"],
        "terminal_name": f"{adapter_id}-term-1",
        "repo_provenance": {
            "repository_full_name": "synth-org/synth-repo",
            "revision_sha": "1111222233334444555566667777888899990000",
            "branch_name": "dev/synth-test",
            "worktree_uid": "wtr_synth_01",
            "worktree_label": "wt-01",
            "verified": True,
        },
    }
    base.update(extra)
    return base


def test_g1_four_core_plus_fifth_adapter_contract_without_core_changes():
    """All 4 core adapters + ExampleFifthAdapter satisfy the versioned contract with distinct vendor behaviour."""
    registry = build_default_registry(include_example_fifth=False)
    assert registry.list_adapter_ids() == ("agy", "claude_code", "codex", "mcode")

    # Dynamically register the 5th adapter using the same public interface
    registry.register(ExampleFifthAdapter())
    assert registry.list_adapter_ids() == (
        "agy",
        "claude_code",
        "codex",
        "mcode",
        "synth_lab_agent",
    )

    profiles = registry.inspect_all()
    mechanisms = set()
    for aid, prof in profiles.items():
        assert prof.version_status == "supported"
        # Fixture validation MUST stay strictly distinct from installed-client qualification
        assert prof.qualification_scope == QUALIFICATION_FIXTURE_VALIDATED
        assert prof.installed_client_qualified is False
        assert set(prof.capabilities.keys()) == set(CAPABILITY_NAMES)
        mechanisms.add(prof.telemetry_mechanism)

        # Every control capability must be held_proposal_only or unsupported
        for ctrl in HELD_CONTROL_CAPABILITIES:
            decl = prof.capabilities[ctrl]
            assert decl.execution_mode in {"held_proposal_only", "unsupported"}
            assert decl.status in {"held_proposal_only", "unsupported"}

    # Distinct vendor mechanisms (no forced identical vendor behaviour)
    assert len(mechanisms) == 5
    assert profiles["codex"].capabilities["attach"].status == "unsupported"
    assert profiles["mcode"].capabilities["attach"].status == "unsupported"
    assert profiles["mcode"].capabilities["input"].status == "unsupported"
    assert profiles["agy"].capabilities["attach"].status == "held_proposal_only"
    assert profiles["synth_lab_agent"].capabilities["resume"].status == "unsupported"


def test_g1_custom_sixth_adapter_registers_cleanly_without_core_edits():
    """An external caller can plug in a brand-new adapter subclass without modifying core modules."""

    class _CustomLabAdapter(ObservationAdapter):
        adapter_id = "custom_sixth_synth"
        display_name = "Custom Sixth Synth"
        vendor = "Synth Labs"
        supported_versions = ("1.0",)
        telemetry_mechanism = "custom_sixth_structured_v1"

        def _supported_capabilities(self, version: str):
            return {
                cap: AdapterCapabilityDeclaration(
                    cap,
                    "supported" if cap in {"discovery", "observation", "result", "handover"} else "unsupported",
                    "observation_only" if cap in {"discovery", "observation", "result", "handover"} else "unsupported",
                    f"custom v{version}",
                )
                for cap in CAPABILITY_NAMES
            }

        def _parse_vendor_record(
            self,
            record,
            *,
            profile,
            machine_uid,
            machine_alias,
            host_boot_id,
            snapshot_observed_at_utc,
            source,
            coverage_status,
            redacted_fields,
        ):
            proc_id, attr, repo_prov, term_name, obs_utc = _common_process_and_attribution(
                record,
                adapter_id=self.adapter_id,
                machine_uid=machine_uid,
                machine_alias=machine_alias,
                host_boot_id=host_boot_id,
                snapshot_observed_at_utc=snapshot_observed_at_utc,
            )
            return NormalizedSessionObservation(
                adapter_id=self.adapter_id,
                adapter_version=profile.declared_version,
                version_status=profile.version_status,
                qualification_scope=profile.qualification_scope,
                telemetry_mechanism=profile.telemetry_mechanism,
                session_key="custom-key-1",
                terminal_name=term_name,
                session_mode="external_view_only",
                process_identity=proc_id,
                observed_liveness="alive",
                activity_state="progressing",
                waiting_for_input=False,
                wait_reason=None,
                terminal_activity_at_utc=obs_utc,
                progress=ProgressMetric(status="progressing", numerator=2, denominator=5, unit="steps"),
                execution_state="running",
                scientific_verdict="pending",
                model_turn_ended=False,
                attribution=attr,
                repo_provenance=repo_prov,
                observed_at_utc=obs_utc,
                source=source,
                coverage_status=coverage_status,
                safe_summary="custom-sixth-running",
                redacted_fields=redacted_fields,
            )

    registry = build_default_registry(include_example_fifth=True)
    registry.register(_CustomLabAdapter())
    batch = registry.ingest_fixture(
        "custom_sixth_synth",
        {
            "adapter_version": "1.0",
            "machine_uid": "mch_synth_01",
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-01",
            "observed_at_utc": "2026-12-30T11:00:00.000Z",
            "sessions": [_sample_record("custom_sixth_synth")],
        },
    )
    assert batch.profile.version_status == "supported"
    assert len(batch.observations) == 1
    assert batch.observations[0].progress.format_display() == "2/5 steps"


def test_g1_unknown_version_degrades_and_unsupported_version_refuses_parsing():
    """Unknown versions degrade to labelled observation-only; explicitly unsupported versions stay unsupported."""
    registry = build_default_registry(include_example_fifth=True)

    # 1. Unknown AGY version -> unknown_degraded
    degraded = registry.ingest_fixture(
        "agy",
        {
            "adapter_version": "9.9-experimental",
            "machine_uid": "mch_synth_01",
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-01",
            "observed_at_utc": "2026-12-30T11:00:00.000Z",
            "sessions": [_sample_record("agy", agy_envelope={"phase": "executing"})],
        },
    )
    assert degraded.profile.version_status == "unknown_degraded"
    assert degraded.profile.capabilities["observation"].status == "degraded_observation"
    assert degraded.profile.capabilities["launch"].status == "unsupported"
    assert len(degraded.observations) == 1
    assert degraded.observations[0].activity_state == "unknown"
    assert degraded.observations[0].progress.status == "unknown"
    assert any("degraded" in n.lower() for n in degraded.observations[0].uncertainty_notes)

    # 2. Missing version -> unknown_degraded
    missing_prof = registry.get("codex").inspect_version(None)
    assert missing_prof.version_status == "unknown_degraded"

    # 3. Explicitly unsupported legacy MCode version -> unsupported, 0 parsed observations, coverage unavailable
    unsup = registry.ingest_fixture(
        "mcode",
        {
            "adapter_version": "0.3",
            "machine_uid": "mch_synth_01",
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-01",
            "observed_at_utc": "2026-12-30T11:00:00.000Z",
            "sessions": [_sample_record("mcode")],
        },
    )
    assert unsup.profile.version_status == "unsupported"
    assert unsup.coverage_status == "unavailable"
    assert unsup.observations == ()
    assert all(c.status == "unsupported" for c in unsup.profile.capabilities.values())


def test_g1_cannot_forge_installed_client_qualification_or_live_control():
    """Profile forbids installed_client_qualified=True; direct control raises; DB CHECK holds proposals."""
    registry = build_default_registry(include_example_fifth=True)

    # Cannot construct a profile claiming installed_client_qualified=True
    base_prof = registry.get("agy").inspect_version("2.0")
    with pytest.raises(ObservationError):
        AdapterVersionProfile(
            adapter_id="agy",
            display_name="AGY",
            vendor="Google",
            declared_version="2.0",
            supported_versions=("2.0",),
            version_status="supported",
            qualification_scope=QUALIFICATION_FIXTURE_VALIDATED,
            installed_client_qualified=True,
            telemetry_mechanism="agy_v1",
            capabilities=base_prof.capabilities,
        )

    # Cannot declare a control capability with non-held execution mode
    with pytest.raises(ControlExecutionHeldError):
        AdapterCapabilityDeclaration("stop", "supported", "live_control", "forbidden")

    # Direct control execution always fails closed
    for aid in registry.list_adapter_ids():
        adapter = registry.get(aid)
        for action in HELD_CONTROL_CAPABILITIES:
            with pytest.raises(ControlExecutionHeldError):
                adapter.execute_control(action)


def test_g1_held_control_proposals_persist_inert_with_db_check(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Control requests persist ONLY as inert held v2_job_proposals enforced by SQLite CHECK."""
    db_path = tmp_path / "g1_held_proposals.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    registry = build_default_registry(include_example_fifth=True)
    ledger = ObservationLedger(registry)

    with db_mod.db() as conn:
        prj = create_project(conn, name="Synth Control Guard Project")
        prop = ledger.propose_held_control_action(
            conn=conn,
            adapter_id="claude_code",
            action="stop",
            project_uid=prj["project_uid"],
            proposed_by="owner-sim",
            version="2.1",
            target_session_uid="ses_synth_99",
            reason="Test inert held stop proposal",
            created_at_utc="2026-12-30T11:05:00.000Z",
        )
        assert prop["state"] == "held"
        assert prop["authority_conferred"] == 0
        assert prop["command_spec"]["execution_mode"] == "held_proposal_only"

        with pytest.raises(HeldJobAuthorityError):
            assert_proposal_cannot_authorise_execution(conn, prop["proposal_uid"])

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE v2_job_proposals SET authority_conferred = 1 WHERE proposal_uid = ?",
                (prop["proposal_uid"],),
            )


def test_g1_boundary_redaction_strips_raw_terminal_prompts_and_canary_secrets():
    """Raw terminal output, prompts, env, and canary secrets never survive boundary ingestion."""
    registry = build_default_registry(include_example_fifth=True)
    canary = "CANARY_SECRET_G1_XYZ987654"
    snapshot = {
        "adapter_version": "2.1",
        "machine_uid": "mch_synth_01",
        "machine_alias": "synth-host-alpha",
        "host_boot_id": "boot-01",
        "observed_at_utc": "2026-12-30T11:10:00.000Z",
        "raw_terminal_output": f"stdout leak {canary}",
        "raw_prompt": f"secret prompt {canary}",
        "sessions": [
            _sample_record(
                "claude_code",
                claude_hook={"hook_event_name": "PreToolUse", "tool_name": "read_file"},
                transcript=f"full transcript {canary}",
                env={"API_TOKEN": canary},
                safe_summary=f"Checking build with {canary}",
            )
        ],
    }

    batch = registry.ingest_fixture("claude_code", snapshot)
    batch_dict = batch.to_dict()
    assert canary not in str(batch_dict)
    assert "stdout leak" not in str(batch_dict)
    assert "secret prompt" not in str(batch_dict)
    assert "full transcript" not in str(batch_dict)
    obs0 = batch_dict["observations"][0]
    assert "raw_terminal_output" not in obs0
    assert "raw_prompt" not in obs0
    assert "transcript" not in obs0
    assert "env" not in obs0
    assert len(batch.redacted_fields) >= 4
    assert "$.raw_terminal_output" in batch.redacted_fields
    assert "[REDACTED]" in batch.observations[0].safe_summary

    # Strict mode raises RawCaptureProhibitedError on raw capture keys
    with pytest.raises(RawCaptureProhibitedError):
        redact_boundary_payload({"raw_terminal_output": "should fail"}, strict_reject_raw_capture=True)


def test_g1_distinct_activity_states_and_measurable_vs_estimated_progress():
    """Distinguish unknown, stale, idle, waiting, and progressing + explicit progress units/estimates."""
    registry = build_default_registry(include_example_fifth=True)

    # Progressing (AGY)
    b_agy = registry.ingest_fixture(
        "agy",
        {
            "adapter_version": "2.0",
            "machine_uid": "mch_1",
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-1",
            "observed_at_utc": "2026-12-30T11:00:00.000Z",
            "sessions": [
                _sample_record(
                    "agy",
                    agy_envelope={
                        "phase": "executing",
                        "progress": {
                            "status": "progressing",
                            "numerator": 15,
                            "denominator": 40,
                            "unit": "epochs",
                            "is_estimate": False,
                        },
                    },
                )
            ],
        },
    )
    assert b_agy.observations[0].activity_state == "progressing"
    assert b_agy.observations[0].progress.format_display() == "15/40 epochs"

    # Waiting for input (Claude Code permission prompt hook)
    b_cc = registry.ingest_fixture(
        "claude_code",
        {
            "adapter_version": "2.1",
            "machine_uid": "mch_1",
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-1",
            "observed_at_utc": "2026-12-30T11:00:00.000Z",
            "sessions": [
                _sample_record(
                    "claude_code",
                    claude_hook={
                        "hook_event_name": "Notification",
                        "notification_type": "permission_prompt",
                    },
                )
            ],
        },
    )
    assert b_cc.observations[0].activity_state == "waiting"
    assert b_cc.observations[0].waiting_for_input is True

    # Idle with explicit estimated progress (MCode)
    b_mc = registry.ingest_fixture(
        "mcode",
        {
            "adapter_version": "1.0",
            "machine_uid": "mch_1",
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-1",
            "observed_at_utc": "2026-12-30T11:00:00.000Z",
            "sessions": [
                _sample_record(
                    "mcode",
                    mcode_frame={
                        "frame_id": "frm-1",
                        "frame_state": "idle",
                        "steps_completed": 8,
                        "steps_planned": 10,
                        "steps_planned_is_estimate": True,
                        "estimate_source": "mcode_planner_step_estimate",
                    },
                )
            ],
        },
    )
    assert b_mc.observations[0].activity_state == "idle"
    assert b_mc.observations[0].progress.is_estimate is True
    assert "estimate: mcode_planner_step_estimate" in b_mc.observations[0].progress.format_display()

    # Model turn ending on Codex NEVER promotes scientific_verdict to positive
    b_cdx = registry.ingest_fixture(
        "codex",
        {
            "adapter_version": "1.0",
            "machine_uid": "mch_1",
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-1",
            "observed_at_utc": "2026-12-30T11:00:00.000Z",
            "sessions": [
                _sample_record("codex", codex_turn={"turn_status": "turn_completed"})
            ],
        },
    )
    assert b_cdx.observations[0].model_turn_ended is True
    assert b_cdx.observations[0].scientific_verdict == "pending"
    assert {"unknown", "stale", "idle", "waiting", "progressing"}.issubset(ACTIVITY_STATES)

    # Estimated progress without estimate_source must fail validation
    with pytest.raises(ObservationError):
        ProgressMetric(status="progressing", numerator=1, denominator=2, unit="steps", is_estimate=True)
