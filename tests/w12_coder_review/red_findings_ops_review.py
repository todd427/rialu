"""
tests/w12_coder_review/red_findings_ops_review.py — Frozen independent RED
adversarial defect & cross-track interop probes for RIALU-OPS-001 (db732d0c /
0c56f1f2) and CODER-001 <-> OPS-001 contract alignment.

NON-AUTO-COLLECTED by default pytest runs (filename does not start with `test_`).
Run explicitly with PYTHONPATH pointing at a detached OPS-001 checkout:
    env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB \
      CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 PYTHONPATH=/path/to/wt-ops-001:. \
      pytest tests/w12_coder_review/red_findings_ops_review.py -v

Each probe asserts the REQUIRED security/contract invariant and currently FAILS
(RED) against pinned OPS-001 (`0c56f1f2`) and CODER-001 (`67a5174d`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

v2_ops_preview = pytest.importorskip("v2_ops_preview")
from v2_ops_preview.adapter_seam import CODER_MANIFESTS, FAKE_EXECUTOR_STATES, stage_safe_argv
from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    FIRSTLIGHT_BY_UID,
    OpsPreviewAccessDeniedError,
    OpsPreviewValidationError,
)
from v2_ops_preview.fixtures import build_synthetic_ops_fixture_bundle
from v2_ops_preview.ledger import init_disposable_ops_preview_db

from v2_coder_preview.manifest import CoderManifestRegistry
from v2_coder_preview.sessions import SESSION_STATES
from v2_coder_preview.vectors import build_synthetic_workers


def _make_backend(tmp_path: Path, bundle: dict | None = None) -> OpsPreviewBackend:
    b = bundle if bundle is not None else build_synthetic_ops_fixture_bundle()
    db_path = tmp_path / "ops_red.db"
    init_disposable_ops_preview_db(db_path, b)
    return OpsPreviewBackend(db_path, fixture_bundle=b)


# ── OPS-REV-01 (High): Hosted Assistant Must Propose Only (No decline/retain_block/reopen) ─

@pytest.mark.parametrize("forbidden_disposition", ["decline", "retain_block", "reopen"])
def test_red_ops_rev_01_assistant_cannot_suppress_attention_or_reopen_owner_decision(
    tmp_path: Path,
    forbidden_disposition: str,
):
    """[OPS-REV-01 / High] Hosted assistant may propose only and MUST get 403/AccessDenied
    for decline, retain_block, and reopen (cannot override owner decisions or clear attention)."""
    be = _make_backend(tmp_path)
    brf = be.handle_get_brief_detail("owner", "brf_rialu_w9_001")["brief"]
    ev_ref = brf["evidence_refs"][0]["evidence_ref"]
    _, r_own = be.handle_post_review_intent(
        "owner",
        {
            "request_uid": "own-accept-base",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": brf["revision"],
            "evidence_ref": ev_ref,
            "disposition": "accept_bounded",
        },
    )

    with pytest.raises(OpsPreviewAccessDeniedError):
        be.handle_post_review_intent(
            "assistant",
            {
                "request_uid": f"asst-forbidden-{forbidden_disposition}",
                "brief_uid": "brf_rialu_w9_001",
                "expected_revision": r_own["revision"],
                "evidence_ref": ev_ref,
                "disposition": forbidden_disposition,
                "note": "assistant attempting disposition mutation",
            },
        )


# ── OPS-REV-02 (Medium): Cross-Programme Scope Leak in GET /decisions & session_intents ─

def test_red_ops_rev_02_viewer_decisions_and_work_intents_enforce_allowed_programmes(tmp_path: Path):
    """[OPS-REV-02 / Medium] GET /decisions MUST filter by scope.allowed_programme_uids in
    addition to allowed_classifications (preventing cross-programme leaks of public_safe items)."""
    bundle = build_synthetic_ops_fixture_bundle()
    bundle["projects"].append({
        "project_uid": "prj_robo_pub_red",
        "name": "Robotics Public Canary",
        "programme_uid": "prg_robotics",  # viewer only permitted prg_aire, prg_infra!
        "primary_worker_uid": "wrk_lily",
        "deployment": None,
        "phase": "prototype",
        "aliases": [],
        "access_classification": "public_safe",
        "repo_hint": "synth-org/robo-pub-red",
    })
    bundle["brief_registrations"].append({
        "brief_uid": "brf_robo_pub_red",
        "project_uid": "prj_robo_pub_red",
        "title": "Public brief outside viewer programme",
        "registration_state": "done",
        "registration_commit": "3333333333333333333333333333333333333333",
        "registration_ref": "main",
        "registered_at": "2027-01-01T00:00:00.000Z",
        "access_classification": "public_safe",
        "is_archived": False,
    })
    bundle["evidence_records"].append({
        "evidence_ref": "ev_robo_pub_red",
        "brief_uid": "brf_robo_pub_red",
        "source": "git_report_fixture",
        "ref": "main",
        "commit": "3333333333333333333333333333333333333333",
        "report_path": "reports/robo-red.md",
        "observed_at": "2027-01-01T11:00:00.000Z",
        "last_checked": "2027-01-01T11:55:00.000Z",
        "classification": "report",
        "verdict": "PASS_ENGINEERING",
        "failed_gates": [],
        "summary": "ok",
    })
    be = _make_backend(tmp_path, bundle=bundle)
    be.handle_post_review_intent(
        "owner",
        {
            "request_uid": "own-robo-dec",
            "brief_uid": "brf_robo_pub_red",
            "expected_revision": 1,
            "evidence_ref": "ev_robo_pub_red",
            "disposition": "accept_bounded",
        },
    )
    be.handle_post_work_intent(
        "owner",
        {
            "request_uid": "own-robo-wi",
            "brief_uid": "brf_robo_pub_red",
            "instruction": "Robotics work",
            "coder": "agy",
            "worker": "wrk_lily",
        },
    )
    with pytest.raises(OpsPreviewAccessDeniedError):
        be.handle_get_brief_detail("viewer", "brf_robo_pub_red")

    viewer_decs = be.handle_get_decisions("viewer")
    assert all(d["brief_uid"] != "brf_robo_pub_red" for d in viewer_decs["decisions"]), (
        "OPS-REV-02: GET /decisions leaked decision event from programme outside viewer scope"
    )
    assert all(w["brief_uid"] != "brf_robo_pub_red" for w in viewer_decs["work_intents"]), (
        "OPS-REV-02: GET /decisions leaked work_intent from programme outside viewer scope"
    )


# ── OPS-REV-03 (Medium): stage_safe_argv Prompt-in-Argv & Bypass Flag Gaps ───

def test_red_ops_rev_03_stage_safe_argv_separates_prompt_and_blocks_bypass_flags():
    """[OPS-REV-03 / Medium] stage_safe_argv MUST NOT place raw instruction inside argv and
    MUST reject --full-auto, --last, and flag-like native_session_ref."""
    staged = stage_safe_argv(
        coder="codex",
        operation="start",
        instruction="Review safely",
        permission_profile="read_only_review",
    )
    assert "Review safely" not in staged["argv"], (
        f"OPS-REV-03: OPS stage_safe_argv embedded raw prompt directly inside argv={staged['argv']!r}"
    )

    with pytest.raises(OpsPreviewValidationError):
        stage_safe_argv(
            coder="codex",
            operation="resume",
            instruction="Continue",
            native_session_ref="--last",
        )


# ── OPS-REV-04 (Low): Bool-as-Int expected_generation ────────────────────────

def test_red_ops_rev_04_expected_generation_rejects_boolean(tmp_path: Path):
    """[OPS-REV-04 / Low] expected_generation=True must fail validation, not coerce to 1."""
    be = _make_backend(tmp_path)
    ses = be.handle_get_sessions("owner")["simulated_sessions"][0]
    with pytest.raises(OpsPreviewValidationError):
        be.handle_post_session_intent(
            "owner",
            {
                "request_uid": "red-bool-gen",
                "session_uid": ses["session_uid"],
                "expected_revision": ses["revision"],
                "operation": "resume",
                "expected_generation": True,
            },
        )


# ── CODER-REV-06 (Medium): Cross-Track Interop Between CODER-001 & OPS-001 ───

def test_red_cross_track_coder_ops_worker_uid_auth_methods_and_state_enum_parity():
    """[CODER-REV-06 / Medium] CODER-001 and OPS-001 must agree on canonical worker UIDs,
    supported auth_methods per coder, and normalized session/executor state vocabulary."""
    coder_workers = build_synthetic_workers()
    coder_uids = {w.worker_uid for w in coder_workers}
    ops_uids = set(FIRSTLIGHT_BY_UID.keys())
    assert coder_uids.issubset(ops_uids), (
        f"CODER-REV-06: worker UID mismatch — CODER-001={sorted(coder_uids)} vs OPS-001={sorted(ops_uids)}"
    )

    coder_reg = CoderManifestRegistry()
    for coder in ("agy", "codex", "claude", "mcode"):
        coder_supports_vault = coder_reg.require(coder).auth.supports_taisce_api_key_ref
        ops_supports_vault = "vault_reference" in CODER_MANIFESTS[coder]["auth_methods"]
        assert coder_supports_vault == ops_supports_vault, (
            f"CODER-REV-06: vault_reference auth_method mismatch for {coder!r} "
            f"(CODER-001={coder_supports_vault}, OPS-001={ops_supports_vault})"
        )

    assert "unknown_uncertain" in FAKE_EXECUTOR_STATES or "unknown" in SESSION_STATES, (
        "CODER-REV-06: terminal uncertain state enum mismatch (CODER-001 uses 'unknown_uncertain' vs OPS-001 'timeout'/'unknown')"
    )
    assert SESSION_STATES.issubset(set(FAKE_EXECUTOR_STATES)), (
        f"CODER-REV-06: SESSION_STATES diff vs OPS FAKE_EXECUTOR_STATES: {sorted(SESSION_STATES - set(FAKE_EXECUTOR_STATES))}"
    )
