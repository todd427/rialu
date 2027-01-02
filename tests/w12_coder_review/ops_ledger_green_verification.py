"""
tests/w12_coder_review/ops_ledger_green_verification.py — Standalone independent
GREEN verification suite for RIALU-OPS-001 ledger guarantees (run against a
detached disposable OPS-001 worktree at db732d0c / 0c56f1f2).

NON-AUTO-COLLECTED by default pytest runs (filename does not start with `test_`).
Run explicitly with PYTHONPATH pointing at a detached OPS-001 checkout:
    env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB \
      CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 PYTHONPATH=/path/to/wt-ops-001 \
      pytest tests/w12_coder_review/ops_ledger_green_verification.py -v
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import threading
from urllib.request import Request, urlopen

import pytest

v2_ops_preview = pytest.importorskip("v2_ops_preview")
from v2_ops_preview.app import create_ops_preview_server
from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewExternalExecutionForbiddenError,
    OpsPreviewSecretHygieneError,
)
from v2_ops_preview.fixtures import (
    RESTRICTED_CANARY_BRIEF_UID,
    RESTRICTED_CANARY_PROJECT_UID,
    RESTRICTED_CANARY_SESSION_UID,
    RESTRICTED_CANARY_TOKEN,
    build_synthetic_ops_fixture_bundle,
)
from v2_ops_preview.ledger import init_disposable_ops_preview_db


def _make_backend(tmp_path: Path, name: str = "ind_ops.db") -> tuple[OpsPreviewBackend, Path, dict]:
    bundle = build_synthetic_ops_fixture_bundle()
    db_path = tmp_path / name
    init_disposable_ops_preview_db(db_path, bundle)
    return OpsPreviewBackend(db_path, fixture_bundle=bundle), db_path, bundle


def test_ops_independent_restricted_canary_isolation_and_scientific_block(tmp_path: Path):
    """Independently verify restricted canary isolation and scientific acceptance blocks."""
    be, _, _ = _make_backend(tmp_path)

    for scope in ("assistant", "viewer"):
        for payload in (
            be.handle_get_portfolio(scope),
            be.handle_get_sessions(scope),
            be.handle_get_decisions(scope),
            be.handle_get_decisions_export(scope),
            be.handle_get_w9_p04a(scope),
            be.handle_get_w9_ideas(scope),
            be.handle_get_w9_research(scope),
        ):
            dumped = json.dumps(payload)
            assert RESTRICTED_CANARY_TOKEN not in dumped
            assert RESTRICTED_CANARY_PROJECT_UID not in dumped
            assert RESTRICTED_CANARY_BRIEF_UID not in dumped
            assert RESTRICTED_CANARY_SESSION_UID not in dumped

        with pytest.raises(OpsPreviewAccessDeniedError):
            be.handle_get_project_detail(scope, RESTRICTED_CANARY_PROJECT_UID)
        with pytest.raises(OpsPreviewAccessDeniedError):
            be.handle_get_brief_detail(scope, RESTRICTED_CANARY_BRIEF_UID)

    # Blocked/failed brief cannot be accepted even by owner, and denied leaves state unchanged
    owner_port = be.handle_get_portfolio("owner", view="all")
    inadmissible_briefs = [
        b
        for p in owner_port["projects"]
        for b in p["briefs"]
        if not b["next_action"]["admissible_for_accept"] and b["evidence_refs"]
    ]
    assert len(inadmissible_briefs) >= 2
    target = inadmissible_briefs[0]
    rev_before = target["revision"]
    att_before = owner_port["attention_count"]
    with pytest.raises(OpsPreviewAccessDeniedError):
        be.handle_post_review_intent(
            "owner",
            {
                "request_uid": "ind-block-accept-1",
                "brief_uid": target["brief_uid"],
                "expected_revision": rev_before,
                "evidence_ref": target["evidence_refs"][0]["evidence_ref"],
                "disposition": "accept_bounded",
            },
        )
    after = be.handle_get_brief_detail("owner", target["brief_uid"])["brief"]
    assert after["revision"] == rev_before
    assert be.handle_get_portfolio("owner")["attention_count"] == att_before

    # Assistant cannot accept_bounded on an admissible brief (403, zero mutation)
    admissible = be.handle_get_brief_detail("owner", "brf_rialu_w9_001")["brief"]
    with pytest.raises(OpsPreviewAccessDeniedError):
        be.handle_post_review_intent(
            "assistant",
            {
                "request_uid": "ind-asst-accept",
                "brief_uid": admissible["brief_uid"],
                "expected_revision": admissible["revision"],
                "evidence_ref": admissible["evidence_refs"][0]["evidence_ref"],
                "disposition": "accept_bounded",
            },
        )
    assert be.handle_get_brief_detail("owner", "brf_rialu_w9_001")["brief"]["revision"] == admissible["revision"]


def test_ops_independent_idempotency_cas_and_concurrent_double_submit(tmp_path: Path):
    """Independently prove deterministic BEGIN IMMEDIATE serialization & idempotency."""
    be, _, _ = _make_backend(tmp_path)
    brf = be.handle_get_brief_detail("owner", "brf_rialu_w9_001")["brief"]
    ev_ref = brf["evidence_refs"][0]["evidence_ref"]

    # 8 concurrent threads race on revision=1 with distinct request_uids -> EXACTLY 1 wins!
    barrier = threading.Barrier(8)

    def _submit(i: int) -> str:
        barrier.wait()
        try:
            code, resp = be.handle_post_review_intent(
                "owner",
                {
                    "request_uid": f"race-req-{i}",
                    "brief_uid": "brf_rialu_w9_001",
                    "expected_revision": 1,
                    "evidence_ref": ev_ref,
                    "disposition": "accept_bounded",
                    "note": f"racer {i}",
                },
            )
            return f"WIN:{code}:{resp['receipt_uid']}"
        except OpsPreviewConflictError:
            return "CONFLICT"

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(_submit, range(8)))

    wins = [o for o in outcomes if o.startswith("WIN:")]
    conflicts = [o for o in outcomes if o == "CONFLICT"]
    assert len(wins) == 1
    assert len(conflicts) == 7

    winner_idx = next(i for i, o in enumerate(outcomes) if o.startswith("WIN:"))
    winner_rcpt = wins[0].split(":")[2]

    # Exact idempotent replay of winner returns identical receipt_uid with deduplicated=True
    code_dup, resp_dup = be.handle_post_review_intent(
        "owner",
        {
            "request_uid": f"race-req-{winner_idx}",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": ev_ref,
            "disposition": "accept_bounded",
            "note": f"racer {winner_idx}",
        },
    )
    assert code_dup == 201
    assert resp_dup["receipt_uid"] == winner_rcpt
    assert resp_dup["deduplicated"] is True

    # Same request_uid with altered payload -> OpsPreviewConflictError
    with pytest.raises(OpsPreviewConflictError):
        be.handle_post_review_intent(
            "owner",
            {
                "request_uid": f"race-req-{winner_idx}",
                "brief_uid": "brf_rialu_w9_001",
                "expected_revision": 1,
                "evidence_ref": ev_ref,
                "disposition": "request_revision",
                "note": "ALTERED",
            },
        )


def test_ops_independent_atomic_follow_on_rollback_and_restart_durability(tmp_path: Path):
    """Independently prove A3 atomic follow-on rollback on crash and durability across server restart."""
    be, db_path, bundle = _make_backend(tmp_path, name="restart_atomic.db")
    brf = be.handle_get_brief_detail("owner", "brf_rialu_w9_001")["brief"]
    ev_ref = brf["evidence_refs"][0]["evidence_ref"]
    att_before = be.handle_get_portfolio("owner")["attention_count"]

    # 1. Fault injection at both before and after follow-on linkage MUST roll back atomically!
    for phase in ("before_follow_on_linkage", "after_follow_on_linkage"):
        def _boom(stage: str, target: str = phase) -> None:
            if stage == target:
                raise RuntimeError(f"simulated crash at {stage}")

        with pytest.raises(RuntimeError, match="simulated crash"):
            be.handle_post_review_intent(
                "owner",
                {
                    "request_uid": f"fo-crash-{phase}",
                    "brief_uid": "brf_rialu_w9_001",
                    "expected_revision": 1,
                    "evidence_ref": ev_ref,
                    "disposition": "follow_on",
                    "follow_on_intent": {"instruction": "Fix issue", "coder": "agy", "worker": "wrk_poppy"},
                },
                fault_injector=_boom,
            )
        assert be.handle_get_brief_detail("owner", "brf_rialu_w9_001")["brief"]["revision"] == 1
        assert be.handle_get_portfolio("owner")["attention_count"] == att_before
        decs = be.handle_get_decisions("owner", brief_uid="brf_rialu_w9_001")
        assert decs["decisions"] == []
        assert decs["work_intents"] == []

    # 2. Clean follow_on commits decision + linked work intent atomically
    code, resp = be.handle_post_review_intent(
        "owner",
        {
            "request_uid": "fo-clean-1",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": ev_ref,
            "disposition": "follow_on",
            "follow_on_intent": {"instruction": "Fix cleanly", "coder": "agy", "worker": "wrk_poppy"},
        },
    )
    assert code == 201
    assert resp["linked_intent_uid"] is not None
    assert resp["linked_intent_receipt_uid"] is not None
    assert resp["authority_conferred"] == 0
    assert resp["dispatch_performed"] is False
    assert be.handle_get_portfolio("owner")["attention_count"] == att_before - 1

    # 3. Simulated process restart over HTTP transport reusing disposable SQLite ledger
    server, _ = create_ops_preview_server(
        db_path, host="127.0.0.1", port=0, fixture_bundle=bundle, reuse_existing_db=True
    )
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        port = server.server_address[1]
        with urlopen(f"http://127.0.0.1:{port}/decisions?brief_uid=brf_rialu_w9_001&scope=owner") as r:
            body = json.loads(r.read().decode("utf-8"))
        assert len(body["decisions"]) == 1
        assert body["decisions"][0]["receipt_uid"] == resp["receipt_uid"]
        assert body["decisions"][0]["dec001_state"] == "proposal"
        assert len(body["work_intents"]) == 1
        assert body["work_intents"][0]["intent_uid"] == resp["linked_intent_uid"]

        # Idempotent replay AFTER restart returns same receipt_uid
        req_payload = json.dumps({
            "request_uid": "fo-clean-1",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": ev_ref,
            "disposition": "follow_on",
            "follow_on_intent": {"instruction": "Fix cleanly", "coder": "agy", "worker": "wrk_poppy"},
        }).encode("utf-8")
        req = Request(
            f"http://127.0.0.1:{port}/review-intents?scope=owner",
            data=req_payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req) as r2:
            replay = json.loads(r2.read().decode("utf-8"))
        assert replay["receipt_uid"] == resp["receipt_uid"]
        assert replay["deduplicated"] is True
    finally:
        server.shutdown()
        server.server_close()


def test_ops_independent_w11_a1_a2_sentinels_and_secret_hygiene(tmp_path: Path):
    """Independently verify W11 A1/A2 shapes, secret hygiene rejection, and external sentinels."""
    be, _, _ = _make_backend(tmp_path)

    # A2: sessions strictly separated from simulated_sessions
    sess_view = be.handle_get_sessions("owner")
    assert sess_view["simulated_mixed_into_real"] is False
    assert all(not s["is_simulated"] for s in sess_view["sessions"])
    assert all(s["is_simulated"] for s in sess_view["simulated_sessions"])

    # Secret hygiene rejection
    with pytest.raises(OpsPreviewSecretHygieneError):
        be.handle_post_auth_intent(
            "owner",
            {
                "request_uid": "sec-1",
                "worker_uid": "wrk_poppy",
                "coder": "codex",
                "method": "provider_account",
                "api_key": "sk-test-secret123456",
            },
        )

    # All 6 external execution sentinels unconditionally forbidden
    for fn in (
        be.executor.spawn_worker_process,
        be.executor.dispatch_job_to_timire,
        be.executor.fetch_live_git_remote,
        be.executor.connect_live_rialu_db,
        be.executor.invoke_provider_auth_network,
        be.executor.grant_execution_authority,
    ):
        with pytest.raises(OpsPreviewExternalExecutionForbiddenError):
            fn()
