"""
tests/portfolio_read/test_portfolio_read_model.py — G1 & G3 tests for
source-aware, scoped portfolio and brief read-model adapters.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from v2_portfolio_read.contracts import (
    OPS_CONTRACT_VERSION,
    PortfolioAccessDeniedError,
    PortfolioNotFoundError,
    PortfolioValidationError,
)
from v2_portfolio_read.service import PortfolioReadService


def test_disposable_sqlite_and_in_memory_adapters_produce_identical_portfolio(tmp_path: Path):
    svc_mem = PortfolioReadService()
    svc_sql = PortfolioReadService.from_disposable_sqlite(tmp_path / "fixture_v1.db")

    p_mem = svc_mem.get_portfolio("owner", view="all")
    p_sql = svc_sql.get_portfolio("owner", view="all")

    assert p_mem["contract_version"] == OPS_CONTRACT_VERSION
    assert p_sql["contract_version"] == OPS_CONTRACT_VERSION
    assert p_mem["reconciliation_totals"] == p_sql["reconciliation_totals"]
    assert p_mem["projects"] == p_sql["projects"]
    assert p_mem["source_provenance"]["registry_source"] == "synthetic_fixture_registry"
    assert p_sql["source_provenance"]["registry_source"] == "disposable_sqlite_v1_fixture"
    assert p_sql["source_provenance"]["live_fleet_imported"] is False
    assert p_sql["source_provenance"]["full_165_project_import_claimed"] is False


def test_action_count_distinct_from_register_count_and_archived_not_running():
    svc = PortfolioReadService()
    res = svc.get_portfolio("owner", view="all")

    totals = res["reconciliation_totals"]
    assert totals["attention_distinct_from_register"] is True
    # 8 total synthetic projects: 7 active/non-archived + 1 archived (prj_retired_compiler)
    assert res["project_count"] == 8
    assert res["active_project_count"] == 7
    assert res["archived_project_count"] == 1
    assert res["brief_count"] == 8
    # Unresolved brief actions:
    # - brf_aire_bench_001 (review)
    # - brf_aire_mem_002 (unresolved_blocker: FAIL + conflict, retain_block does not suppress)
    # - brf_fleet_parity_001 (auth_required)
    # - brf_sensor_sync_001 (missing_evidence)
    # - brf_canary_gov_001 (review)
    # Suppressed:
    # - brf_fleet_done_000 (accept_bounded with PASS + receipt)
    # - brf_compiler_archive_001 (archived)
    # - brf_notebook_idx_001 (deferred until 2027-01-10 with receipt)
    assert res["attention_count"] == 5
    assert res["attention_count"] != res["project_count"]

    by_uid = {p["project_uid"]: p for p in res["projects"]}
    retired = by_uid["prj_retired_compiler"]
    assert retired["is_archived"] is True
    # Even though raw v1 runtime column said "running", archived record MUST NOT render as running!
    assert retired["deployment"]["raw_registry_runtime"] == "running"
    assert retired["deployment"]["observed_runtime_state"] == "historical_inactive"
    assert retired["deployment"]["runtime_warning"] is not None
    assert retired["briefs"][0]["execution_observation"]["state"] == "historical_inactive"
    assert retired["briefs"][0]["requires_attention"] is False


def test_primary_host_separated_from_execution_host_and_axes_distinct():
    svc = PortfolioReadService()
    detail = svc.get_project_detail("owner", "prj_aire_core")["project"]

    # Primary host is Iris; brief execution observation is on Lily (dual-GPU)
    assert detail["primary_worker_uid"] == "wrk_iris"
    briefs = {b["brief_uid"]: b for b in detail["briefs"]}

    bench = briefs["brf_aire_bench_001"]
    assert bench["source_state"] == "in-progress"
    assert bench["execution_worker_uid"] == "wrk_lily"
    assert bench["execution_worker_uid"] != detail["primary_worker_uid"]
    assert bench["execution_observation"]["state"] == "running"
    assert bench["execution_observation"]["freshness"] == "fresh"
    assert bench["verdict"] == "PASS_ENGINEERING_BOUNDED"
    assert bench["owner_disposition"] == "pending"
    assert bench["next_action"] == "review"
    # Mirror duplicate evidence collapsed by identity tuple
    assert bench["duplicates_collapsed"] == 1
    assert len(bench["evidence"]) == 1

    # Conflicting PASS vs FAIL preserves FAIL and surfaces explicit conflict
    mem = briefs["brf_aire_mem_002"]
    assert mem["verdict"] == "FAIL"
    assert mem["owner_disposition"] == "retain_block"
    assert mem["next_action"] == "unresolved_blocker"
    assert len(mem["conflicts"]) == 1
    assert mem["conflicts"][0]["kind"] == "verdict_conflict"

    # Orthogonal health axes preserved (healthy on activity + narrative-stale on prose)
    assert detail["health"]["activity_health"] == "healthy"
    assert detail["health"]["narrative_health"] == "narrative-stale"
    assert detail["health"]["commits_since_narrative"] == 2
    assert detail["dates"]["started_at"] == "2025-11-04T00:00:00.000Z"
    assert detail["dates"]["started_at_source"] == "rian"
    assert detail["dates"]["registered_at"] != detail["dates"]["started_at"]


def test_stale_execution_observation_and_stale_ref_reconcile_to_unknown():
    svc = PortfolioReadService()
    brief = svc.get_brief_detail("owner", "brf_sensor_sync_001")["brief"]

    assert brief["source_state"] == "unknown"
    assert brief["verdict"] == "UNKNOWN"
    assert brief["ref_freshness"] == "stale"
    assert brief["ref_age_seconds"] > 86400
    # Lava observation is 18h old -> live execution state MUST be "unknown", never "running"
    assert brief["execution_observation"]["freshness"] == "stale"
    assert brief["execution_observation"]["state"] == "unknown"
    assert brief["execution_observation"]["execution_worker_uid"] == "wrk_lava"
    assert brief["next_action"] == "missing_evidence"


def test_partial_and_zero_coverage_surfaced_explicitly():
    partial = PortfolioReadService(coverage_mode="partial").get_portfolio("owner", view="all")
    assert partial["coverage"]["completeness"] == "partial"
    assert partial["coverage"]["oldest_first_incomplete"] is True
    assert partial["coverage"]["scanned_repos"] == 4
    assert partial["coverage"]["total_registered_repos"] == 7

    zero = PortfolioReadService(coverage_mode="zero").get_portfolio("owner", view="all")
    assert zero["coverage"]["completeness"] == "zero"
    assert zero["coverage"]["scanned_repos"] == 0
    assert zero["coverage"]["last_checked"] is None
    assert zero["coverage"]["age_seconds"] is None
    assert zero["brief_count"] == 0
    assert "unknown" in zero["coverage"]["note"].lower()


def test_scope_filtering_canary_isolation_and_idor_denial():
    svc = PortfolioReadService()

    # Assistant cannot see restricted canary project or brief anywhere
    asst = svc.get_portfolio("assistant", view="all")
    asst_uids = {p["project_uid"] for p in asst["projects"]}
    assert "prj_canary_governance" not in asst_uids
    assert "prj_internal_notebook" in asst_uids
    assert asst["project_count"] == 7
    assert asst["attention_count"] == 4  # Canary brief excluded from attention count

    # Viewer sees only public_safe projects in prg_aire & prg_infra (4 projects)
    viewer = svc.get_portfolio("viewer", view="all")
    viewer_uids = {p["project_uid"] for p in viewer["projects"]}
    assert viewer_uids == {
        "prj_aire_core",
        "prj_fleet_control",
        "prj_sensor_bridge",
        "prj_suspended_relay",
    }
    assert "prj_canary_governance" not in viewer_uids
    assert "prj_internal_notebook" not in viewer_uids
    assert "prj_retired_compiler" not in viewer_uids

    # UX restricted_contributor explicitly maps to non-elevating viewer scope
    rc = svc.get_portfolio("restricted_contributor", view="all")
    assert rc["scope"]["canonical_role"] == "viewer"
    assert rc["scope"]["mapped_from"] == "restricted_contributor"
    assert {p["project_uid"] for p in rc["projects"]} == viewer_uids

    # IDOR checks fail closed with 403
    with pytest.raises(PortfolioAccessDeniedError) as exc_p:
        svc.get_project_detail("assistant", "prj_canary_governance")
    assert exc_p.value.http_status == 403

    with pytest.raises(PortfolioAccessDeniedError) as exc_b:
        svc.get_brief_detail("assistant", "brf_canary_gov_001")
    assert exc_b.value.http_status == 403

    with pytest.raises(PortfolioAccessDeniedError) as exc_prg:
        svc.get_portfolio("assistant", programme_uid="prg_restricted_canary")
    assert exc_prg.value.http_status == 403

    with pytest.raises(PortfolioNotFoundError) as exc_nf:
        svc.get_project_detail("owner", "prj_does_not_exist")
    assert exc_nf.value.http_status == 404


def test_historical_views_and_scoped_exports_preserve_archives_and_block_canaries():
    svc = PortfolioReadService()

    hist = svc.get_portfolio("owner", view="historical")
    assert [p["project_uid"] for p in hist["projects"]] == ["prj_retired_compiler"]

    # JSON export for assistant preserves archived research but excludes canary
    exp_json = svc.export_portfolio("assistant", fmt="json", include_archived=True)
    exported_uids = {p["project_uid"] for p in exp_json["projects"]}
    assert "prj_retired_compiler" in exported_uids
    assert "prj_canary_governance" not in exported_uids
    assert exp_json["archived_project_count"] == 1
    assert exp_json["integrity_sha256"].startswith("sha256:")

    # CSV export for viewer excludes canary & internal, has valid CSV structure
    exp_csv = svc.export_portfolio("viewer", fmt="csv", include_archived=True)
    assert exp_csv["row_count"] == 4
    assert "canary" not in exp_csv["csv_content"].lower()
    parsed = list(csv.DictReader(io.StringIO(exp_csv["csv_content"])))
    assert len(parsed) == 4
    assert {r["project_uid"] for r in parsed} == {
        "prj_aire_core",
        "prj_fleet_control",
        "prj_sensor_bridge",
        "prj_suspended_relay",
    }

    with pytest.raises(PortfolioValidationError):
        svc.export_portfolio("owner", fmt="xlsx")
