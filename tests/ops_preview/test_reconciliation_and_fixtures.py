"""
tests/ops_preview/test_reconciliation_and_fixtures.py — Tests for synthetic
portfolio fixtures (165+ projects), identity-based evidence reconciliation,
duplicate alias/evidence handling, host separation, stale/absent telemetry,
action derivation, partial/zero scan coverage, and Firstlight workers.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    CONTRACT_VERSION,
    FIRSTLIGHT_FLOWERS,
    assert_no_secrets,
)
from v2_ops_preview.fixtures import (
    RESTRICTED_CANARY_PROJECT_UID,
    build_synthetic_ops_fixture_bundle,
)
from v2_ops_preview.ledger import init_disposable_ops_preview_db


def _make_backend(tmp_path: Path, *, coverage_mode: str = "default") -> OpsPreviewBackend:
    bundle = build_synthetic_ops_fixture_bundle(coverage_mode=coverage_mode)
    db_file = tmp_path / f"ops_{coverage_mode}.db"
    init_disposable_ops_preview_db(db_file, bundle, _already_created=True)
    return OpsPreviewBackend(db_file, fixture_bundle=bundle)


def test_fixture_bundle_serializable_165_plus_projects_and_secret_free():
    bundle = build_synthetic_ops_fixture_bundle(coverage_mode="default")
    # Serializable JSON round-trip
    raw = json.dumps(bundle)
    reloaded = json.loads(raw)
    assert reloaded["synthetic_only"] is True
    assert reloaded["contains_real_ids_or_credentials"] is False
    assert len(reloaded["projects"]) >= 165
    assert len(reloaded["projects"]) == 172

    # Aire family present under prg_aire
    aire_names = {
        p["name"] for p in reloaded["projects"] if p["programme_uid"] == "prg_aire"
    }
    for expected in ("Aire", "ASM Core", "Aire-Python", "Aire Studio", "Mini-Aire"):
        assert expected in aire_names

    # Zero secret-like patterns anywhere in fixture bundle
    assert_no_secrets(reloaded)


def test_primary_and_deployed_host_never_used_as_execution_host(tmp_path: Path):
    backend = _make_backend(tmp_path)
    portfolio = backend.handle_get_portfolio("owner", view="all")
    assert portfolio["contract_version"] == CONTRACT_VERSION
    assert portfolio["project_count"] == 172

    by_uid = {p["project_uid"]: p for p in portfolio["projects"]}

    # Rialú has primary/deployed host wrk_tulip AND phase='running',
    # yet its briefs have completely independent execution observations:
    rialu = by_uid["prj_rialu_001"]
    assert rialu["primary_worker_uid"] == "wrk_tulip"
    assert rialu["phase"] == "running"
    assert rialu["deployment"]["state"] == "running"
    briefs_by_uid = {b["brief_uid"]: b for b in rialu["briefs"]}

    # brf_rialu_w9_001 ran on Poppy (exited), NOT Tulip
    assert briefs_by_uid["brf_rialu_w9_001"]["execution_observation"]["worker_uid"] == "wrk_poppy"
    assert briefs_by_uid["brf_rialu_w9_001"]["execution_observation"]["state"] == "exited"

    # brf_rialu_missing_001 has ONLY a registration commit and NO worker observation:
    # MUST reconcile to state='unknown' and worker_uid=None (NEVER Tulip, NEVER running!)
    missing_obs = briefs_by_uid["brf_rialu_missing_001"]["execution_observation"]
    assert missing_obs["state"] == "unknown"
    assert missing_obs["worker_uid"] is None
    assert missing_obs["freshness"] == "absent"

    # ASM Core has primary_worker_uid='wrk_iris', absent worker telemetry -> unknown!
    asm = by_uid["prj_asm_core_001"]
    assert asm["primary_worker_uid"] == "wrk_iris"
    asm_brf = asm["briefs"][0]
    assert asm_brf["execution_observation"]["state"] == "unknown"
    assert asm_brf["execution_observation"]["worker_uid"] is None


def test_stale_worker_observation_reconciles_to_unknown_and_duplicate_aliases_distinct(tmp_path: Path):
    backend = _make_backend(tmp_path)
    portfolio = backend.handle_get_portfolio("owner", view="all")
    by_uid = {p["project_uid"]: p for p in portfolio["projects"]}

    # Both Aire-Python and Aire Studio share the display alias "Aire Studio"
    # yet remain distinct projects reconciled strictly by stable project_uid
    py_proj = by_uid["prj_aire_python_001"]
    st_proj = by_uid["prj_aire_studio_001"]
    assert "Aire Studio" in py_proj["aliases"]
    assert "Aire Studio" in st_proj["aliases"]
    assert py_proj["project_uid"] != st_proj["project_uid"]

    # Aire Studio has a 4-hour stale worker observation on wrk_lava -> MUST be 'unknown', not 'reported_running'
    st_brf = st_proj["briefs"][0]
    assert st_brf["execution_observation"]["freshness"] == "stale"
    assert st_brf["execution_observation"]["state"] == "unknown"


def test_duplicate_evidence_reconciled_by_identity_not_text_and_conflicts_surfaced(tmp_path: Path):
    backend = _make_backend(tmp_path)
    portfolio = backend.handle_get_portfolio("owner", view="all")
    aire = next(p for p in portfolio["projects"] if p["project_uid"] == "prj_aire_001")
    briefs = {b["brief_uid"]: b for b in aire["briefs"]}

    # brf_aire_edu_001 has two fixture records with identical (brief_uid, report, commit, report_path)
    # and different prose summaries -> reconciled into ONE evidence entry with corroborating_sources!
    edu = briefs["brf_aire_edu_001"]
    assert len(edu["evidence_refs"]) == 1
    assert edu["evidence_refs"][0]["evidence_ref"] == "evd_aire_edu_report"
    assert "registry_mirror_fixture" in edu["evidence_refs"][0]["corroborating_sources"]
    assert edu["conflicts"] == []
    assert edu["next_action"]["action_kind"] == "review"
    assert edu["next_action"]["admissible_for_accept"] is True

    # brf_aire_conflict_001 has conflicting PASS vs FAILED reports + ready registration mismatch
    conf = briefs["brf_aire_conflict_001"]
    assert len(conf["evidence_refs"]) == 2
    assert conf["source_mismatch"] is True
    conflict_kinds = {c["kind"] for c in conf["conflicts"]}
    assert "conflicting_report_verdicts" in conflict_kinds
    assert "registration_report_mismatch" in conflict_kinds
    assert conf["verdict"] == "FAILED"
    assert "G2_REPLAY_DETERMINISM" in conf["failed_gates"]
    assert conf["next_action"]["action_kind"] == "unresolved_blocker"
    assert conf["next_action"]["admissible_for_accept"] is False


def test_explicit_action_derivation_and_attention_counts_briefs_not_projects(tmp_path: Path):
    backend = _make_backend(tmp_path)
    portfolio = backend.handle_get_portfolio("owner", view="all")

    all_briefs = {
        b["brief_uid"]: b
        for p in portfolio["projects"]
        for b in p["briefs"]
    }

    # Verify all five distinct actionable kinds + none
    assert all_briefs["brf_rialu_w9_001"]["next_action"]["action_kind"] == "review"
    assert all_briefs["brf_aire_scale_001"]["next_action"]["action_kind"] == "unresolved_blocker"
    assert all_briefs["brf_aire_comp_001"]["next_action"]["action_kind"] == "unresolved_blocker"
    assert all_briefs["brf_aire_py_run_001"]["next_action"]["action_kind"] == "auth_required"
    assert all_briefs["brf_mini_aire_perm_001"]["next_action"]["action_kind"] == "permission_required"
    assert all_briefs["brf_rialu_missing_001"]["next_action"]["action_kind"] == "missing_evidence"
    assert all_briefs["brf_aire_studio_001"]["next_action"]["action_kind"] == "none"

    # attention_count MUST equal count of unresolved briefs, strictly > count of projects with attention
    att_view = backend.handle_get_portfolio("owner", view="attention")
    unresolved_briefs = [
        b for p in att_view["projects"] for b in p["briefs"] if b["needs_attention"]
    ]
    assert att_view["attention_count"] == len(unresolved_briefs)
    assert att_view["attention_count"] > att_view["project_count"]
    assert portfolio["attention_count"] == att_view["attention_count"]

    # Archived brief appears in index view, not active attention
    idx_view = backend.handle_get_portfolio("owner", view="index")
    idx_uids = {b["brief_uid"] for p in idx_view["projects"] for b in p["briefs"]}
    assert "brf_aire_arch_001" in idx_uids
    assert "brf_aire_arch_001" not in all_briefs


def test_partial_oldest_first_scan_and_zero_coverage_surface_uncertainty(tmp_path: Path):
    partial_be = _make_backend(tmp_path, coverage_mode="partial_scan")
    p_res = partial_be.handle_get_portfolio("owner", view="all")
    assert p_res["coverage"]["completeness"] == "partial"
    assert p_res["coverage"]["count"] == 40
    assert p_res["coverage"]["total_known"] == 172
    assert p_res["coverage"]["age_seconds"] == 7200
    unscanned = [p for p in p_res["projects"] if p["scan_status"] == "unscanned_unknown"]
    assert len(unscanned) == 132
    assert all("NOT evidence of no work" in (p["brief_status_note"] or "") for p in unscanned)

    zero_be = _make_backend(tmp_path, coverage_mode="zero_coverage")
    z_res = zero_be.handle_get_portfolio("owner", view="all")
    assert z_res["coverage"]["completeness"] == "zero"
    assert z_res["coverage"]["count"] == 0
    assert z_res["coverage"]["total_known"] == 172
    assert z_res["attention_count"] == 0
    assert all(p["scan_status"] == "unscanned_unknown" for p in z_res["projects"])


def test_firstlight_workers_rose_excluded_lava_unknown_and_no_quota_inference(tmp_path: Path):
    backend = _make_backend(tmp_path)
    res = backend.handle_get_workers("owner")
    assert res["recommendation_only"] is True
    assert res["reservation_implied"] is False
    assert res["quota_inferred_from_cpu_load"] is False

    by_uid = {w["worker_uid"]: w for w in res["workers"]}
    assert len(by_uid) == len(FIRSTLIGHT_FLOWERS) == 7

    # Rose excluded by default policy
    rose = by_uid["wrk_rose"]
    assert rose["flower"] == "🌹"
    assert rose["policy_excluded"] is True
    assert rose["recommendation"]["eligible"] is False
    assert rose["recommendation"]["recommended"] is False

    # Stale Lava MUST report unknown / None resources, NEVER 0
    lava = by_uid["wrk_lava"]
    assert lava["flower"] == "🌋"
    assert lava["freshness"] == "stale"
    assert lava["resources"]["cpu_free_cores"] is None
    assert lava["resources"]["ram_free_gb"] is None
    assert lava["resources"]["gpu_free_count"] is None
    assert lava["resources"]["reservations_count"] is None
    assert lava["resources"]["thermal_state"] == "unknown"
    assert lava["recommendation"]["eligible"] is False

    # Every worker has normalized coder matrix with no tokens/login codes
    for w in res["workers"]:
        assert w["quota_inferred_from_cpu_load"] is False
        assert w["recommendation"]["reservation_implied"] is False
        assert set(w["coder_matrix"].keys()) == {"agy", "codex", "claude", "mcode"}
        assert w["coder_matrix"]["mcode"]["headless_native_resume_qualified"] is False
        assert_no_secrets(w)


def test_sessions_separate_real_observed_from_simulated_and_preserve_unknown_native_id(tmp_path: Path):
    backend = _make_backend(tmp_path)
    res = backend.handle_get_sessions("owner")
    assert res["simulated_mixed_into_real"] is False
    assert all(s["is_simulated"] is False for s in res["sessions"])
    assert all(s["is_simulated"] is True for s in res["simulated_sessions"])

    # Observed Aire-Python session has unknown native_session_ref (None)
    aire_py = next(s for s in res["sessions"] if s["session_uid"] == "ses_obs_aire_py_001")
    assert aire_py["native_session_ref"] is None
    assert aire_py["auth_state"] == "expired"
