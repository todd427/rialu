"""
tests/portfolio_read/test_security_boundaries_and_conformance.py — G3 security,
read-only enforcement, zero-network/subprocess sentinel, input validation,
secret/path hygiene, and Poppy/Tulip conformance vector verification.
"""

from __future__ import annotations

import socket
import subprocess
from pathlib import Path

import pytest

from v2_portfolio_read.conformance import build_conformance_vector_bundle
from v2_portfolio_read.contracts import (
    PortfolioSecretHygieneError,
    PortfolioValidationError,
    PortfolioWriteForbiddenError,
    assert_no_secrets_or_paths,
    parse_strict_utc,
    sanitize_csv_cell,
    validate_uid,
)
from v2_portfolio_read.service import PortfolioReadService
from v2_portfolio_read.source_adapters import ReadOnlySQLiteRegistryAdapter


def test_sqlite_adapter_physically_rejects_writes_and_service_forbids_mutation(tmp_path: Path):
    db_file = tmp_path / "ro_test.db"
    svc = PortfolioReadService.from_disposable_sqlite(db_file)
    assert isinstance(svc.registry_source, ReadOnlySQLiteRegistryAdapter)

    with pytest.raises(PortfolioWriteForbiddenError):
        svc.mutate()
    with pytest.raises(PortfolioWriteForbiddenError):
        svc.registry_source.execute_write("DELETE FROM projects")
    with pytest.raises(PortfolioWriteForbiddenError):
        svc.registry_source.attempt_raw_sql_check("DELETE FROM projects WHERE id = 101")
    with pytest.raises(PortfolioWriteForbiddenError):
        svc.registry_source.attempt_raw_sql_check(
            "INSERT INTO projects (name, slug, created_at, updated_at) VALUES ('x','x','2027-01-01','2027-01-01')"
        )


def test_zero_network_and_zero_subprocess_sentinel(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Prove no read-model adapter ever opens a network socket or spawns a subprocess."""
    def _forbid(*args, **kwargs):
        raise AssertionError("External network or subprocess call is strictly forbidden!")

    monkeypatch.setattr(socket, "socket", _forbid)
    monkeypatch.setattr(subprocess, "Popen", _forbid)
    monkeypatch.setattr(subprocess, "run", _forbid)

    svc = PortfolioReadService.from_disposable_sqlite(tmp_path / "zero_net.db")
    for scope in ("owner", "assistant", "viewer", "restricted_contributor"):
        svc.get_portfolio(scope, view="all")
        svc.get_worklog(scope)
        svc.get_commits(scope, days=90)
        svc.get_projects_census(scope)
        svc.get_deployments(scope)
        svc.get_machines_and_repos(scope)
        svc.get_sentinel(scope)
        svc.get_budget_and_usage(scope)
        svc.get_mnemos(scope, query="portfolio")
        svc.get_mcp_reconciliation(scope)
        svc.get_system_overview(scope)
        svc.build_redacted_read_receipt(scope)


def test_invalid_inputs_rejected_fail_closed():
    svc = PortfolioReadService()

    for bad_scope in ("", "   ", "root", "admin", None):
        with pytest.raises(PortfolioValidationError):
            svc.get_portfolio(bad_scope)  # type: ignore[arg-type]

    with pytest.raises(PortfolioValidationError):
        svc.get_portfolio("owner", view="invalid_view")
    with pytest.raises(PortfolioValidationError):
        validate_uid("../etc/passwd", field_name="project_uid")
    with pytest.raises(PortfolioValidationError):
        validate_uid("prj/traversal", field_name="project_uid")
    with pytest.raises(PortfolioValidationError):
        parse_strict_utc("2027-01-02T12:00:00", field_name="observed_at")  # missing TZ
    with pytest.raises(PortfolioValidationError):
        svc.get_commits("owner", days=0)
    with pytest.raises(PortfolioValidationError):
        svc.get_commits("owner", days=9999)
    with pytest.raises(PortfolioValidationError):
        svc.get_worklog("owner", limit=-5)
    with pytest.raises(PortfolioValidationError):
        svc.get_mnemos("owner", query="   ")


def test_secret_and_credential_path_hygiene_blocks_leaks_and_csv_formulas():
    # Forbidden secret keys
    for bad in (
        {"api_key": "dummy"},
        {"client_secret": "dummy"},
        {"bearer_token": "dummy"},
        {"device_code": "ABCD-1234"},
    ):
        with pytest.raises(PortfolioSecretHygieneError):
            assert_no_secrets_or_paths(bad)

    # Forbidden token patterns & secret paths
    for bad_val in (
        "sk-ant-api03-1234567890abcdef1234567890",
        "ghp_1234567890abcdef1234567890",
        "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig",
        "/data/rialu.db",
        "/data/oauth.db",
        "/home/todd/.ssh/id_ed25519",
        "/home/Projects/Keys/prod.env",
    ):
        with pytest.raises(PortfolioSecretHygieneError):
            assert_no_secrets_or_paths({"note": bad_val})

    # Production DB path refused by SQLite adapter before opening
    with pytest.raises(PortfolioSecretHygieneError):
        ReadOnlySQLiteRegistryAdapter(Path("/data/rialu.db"))

    # CSV formula injection neutralized
    assert sanitize_csv_cell("=HYPERLINK(\"http://evil\")").startswith("'")
    assert sanitize_csv_cell("+cmd|' /C calc'!A0").startswith("'")
    assert sanitize_csv_cell("normal text") == "normal text"


def test_conformance_bundle_and_redacted_receipt_deterministic_and_clean():
    bundle_1 = build_conformance_vector_bundle()
    bundle_2 = build_conformance_vector_bundle()

    assert bundle_1["bundle_sha256"] == bundle_2["bundle_sha256"]
    assert bundle_1["vector_count"] == 16
    assert bundle_1["synthetic_only"] is True
    assert bundle_1["live_data_connected"] is False
    assert_no_secrets_or_paths(bundle_1)

    # Verify assistant conformance vector contains zero canary leaks
    asst_vec = next(
        v for v in bundle_1["vectors"] if v["vector_id"] == "VEC-READ-PORTFOLIO-ASSISTANT-NO-CANARY"
    )
    assert "canary" not in str(asst_vec["response"]).lower()

    # Verify redacted sample receipt
    receipt = PortfolioReadService().build_redacted_read_receipt("assistant")
    assert receipt["read_only"] is True
    assert receipt["writes_performed"] == 0
    assert receipt["live_db_accessed"] is False
    assert receipt["live_probes_executed"] == 0
    assert receipt["credentials_present"] is False
    assert receipt["totals_snapshot"]["mcp_manifest_servers"] == 14
    assert receipt["totals_snapshot"]["mcp_legacy_static_servers"] == 6
    assert receipt["totals_snapshot"]["mcp_missing_from_legacy"] == 8
    assert receipt["receipt_sha256"].startswith("sha256:")
    assert_no_secrets_or_paths(receipt)
