"""Explicitly separated expected-RED probes for RIALU-W3-INTEGRATION-001.

NOT named `test_*.py` so default `pytest tests/` never collects or weakens these
probes. Invoke explicitly via:

    RIALU_TEST=1 python -m pytest tests/w3_integration/known_defect_probes_red.py -v

Each probe asserts a desired invariant that currently FAILS RED on the pinned
Wave 3 combined candidate without silently repairing source code:
1. RIALU-001 default startup activation defect (assigned to RIALU-001-R1).
2. RIALU-000-R2 OwnerConfirmation review gap (assigned to RIALU-000-R2-REVIEW).
3. RIALU-000-R2 optional bound_run_id review gap (assigned to RIALU-000-R2-REVIEW).
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import main as main_mod
from tests.v2.test_policy_contract import _make_env, _sample_proposal
from tools.v2_policy import OwnerConfirmation, Principal, ResourceLimits


def test_probe_red_001_default_startup_must_not_activate_v2_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Expected RED on pinned 4ab4a5c4: ordinary startup activates 28 v2 tables (51 != 23)."""
    db_path = tmp_path / "probe_startup.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    class _NoopSessionManager:
        @asynccontextmanager
        async def run(self):
            yield

    monkeypatch.setattr(main_mod._mcp.mcp, "_session_manager", _NoopSessionManager())
    with TestClient(main_mod.app):
        pass

    conn = sqlite3.connect(str(db_path))
    try:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    finally:
        conn.close()

    assert len(tables) == 23, (
        f"Known RIALU-001 defect: default lifespan init_db() activated {len(tables) - 23} "
        f"additive v2/ledger tables without explicit opt-in (total={len(tables)})."
    )


def test_probe_red_r2_owner_confirmation_must_bind_proposal_limits_and_commit():
    """Expected RED on pinned 0c86a922: OwnerConfirmation does not bind proposal digest/limits/commit."""
    ev, clock, p, d = _make_env()

    # Owner issues confirmation intended for a low-resource proposal on commit 'a'*40
    conf = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="req-probe-conf",
        confirmed_subject_id="job-probe-conf",
        confirmed_target_alias="worker-alpha",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )

    # A materially altered proposal (different commit, tool, and higher GPU/runtime limits)
    # shares the same request_id/subject_id/target_alias.
    mutated_prop = _sample_proposal(
        proposal_id="prop-mutated",
        subject_id="job-probe-conf",
        target="worker-alpha",
        commit="f" * 40,
        tool="bash-alt",
        limits=ResourceLimits(runtime_seconds=1800, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
    )

    private_verifier = Principal(
        principal_id="verifier-sim",
        role="private_verifier",
        assigned_projects=frozenset({"proj-alpha"}),
    )

    res, grant = ev.authorise_proposal(
        owner=private_verifier,
        device=None,
        surface="private_control",
        proposal=mutated_prop,
        request_id="req-probe-conf",
        owner_confirmation=conf,
    )

    # Desired invariant (under independent R2 review): OwnerConfirmation without canonical
    # proposal/digest/limits/project binding MUST NOT authorise a mutated proposal.
    assert res.allowed is False and grant is None, (
        "Known R2 review gap: OwnerConfirmation only binds (action, request_id, subject_id, "
        "target_alias, surface, confirmed_at) and permitted private_verifier to mint a grant "
        "for a proposal with unconfirmed commit/tool/limits."
    )


def test_probe_red_r2_grant_minting_must_require_authoritative_bound_run_id():
    """Expected RED on pinned 0c86a922: mint_grant allows bound_run_id=None and caller-chosen run_id."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="prop-runbind", subject_id="job-runbind", target="worker-alpha")

    auth_res, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop,
        request_id="req-probe-runbind",
        bound_run_id=None,
    )
    assert auth_res.allowed and grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop).allowed
    start_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=prop,
        run_id="caller-chosen-arbitrary-run-999",
    )

    # Desired invariant (under independent R2 review): Grant/claim lineage should not allow
    # an unbound grant to accept an arbitrary caller-supplied run_id at worker start.
    assert start_res.allowed is False, (
        "Known R2 review gap: optional bound_run_id=None allowed caller-supplied run_id "
        "'caller-chosen-arbitrary-run-999' at worker start without authoritative pre-binding."
    )
