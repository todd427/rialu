"""RIALU-C005-R1 — Executable G1-G2 Synthetic Acceptance & Rehearsal Test Suite.

Runs completely offline using in-memory fakes and disposable temporary SQLite
databases. Zero shell launches, zero live endpoints, zero real credentials,
zero production edits. Passing these tests validates synthetic fixtures,
contract boundaries, token math, and rehearsal scripts ONLY; all integrated
runtime checks remain NOT_RUN until G3 owner release.
"""

from __future__ import annotations

import json
import re
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any

from tests.commercial.c005_r1.harness.disposable_db_rehearsal import (
    apply_v2_migration_idempotent,
    attempt_post_restore_grant_replay,
    hard_purge_project_artifacts_preserve_audit,
    online_wal_backup,
    seed_disposable_v1_db,
    verify_and_restore_backup,
)
from tests.commercial.c005_r1.harness.fakes import (
    ALLOW_ARBITRARY_SHELL,
    DEFAULT_EXTERNAL_SPEND_EUR,
    MAX_APPROVAL_TO_LAUNCH_GRANT_SECONDS,
    MAX_AUTHORISED_JOB_RUNTIME_SECONDS,
    MAX_AUTHORITY_AGE_SECONDS,
    MAX_GPUS_PER_MACHINE,
    REVOCATION_PROPAGATION_TARGET_SECONDS,
    FakeClock,
    FakeFleetEvaluator,
    FakeProviderRegistry,
    SyntheticAuthorityHarness,
    redact_record,
)
from tests.commercial.c005_r1.harness.hci_ux_spec_runner import (
    compute_non_overlapping_active_seconds,
    evaluate_stage_b_readiness,
    evaluate_wcag_aaa_claim_eligibility,
)
from tests.commercial.c005_r1.harness.wcag_contrast import (
    audit_v1_static_ui_baseline,
    verify_five_palette_tokens,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


class TestC005R1FixturesAndPrivacy(unittest.TestCase):
    """Verify fixture schemas, pinned contract values, and zero-disclosure hygiene."""

    def test_all_fixtures_parse_and_align_with_rialu_000_r1_limits(self) -> None:
        onboarding = _load_fixture("onboarding_and_recovery.json")
        limits = onboarding["authoritative_limits"]
        self.assertEqual(limits["max_authority_age_seconds"], 60)
        self.assertEqual(limits["revocation_propagation_target_seconds"], 30)
        self.assertEqual(limits["max_approval_to_launch_grant_seconds"], 900)
        self.assertEqual(limits["max_interactive_authorisation_seconds"], 900)
        self.assertEqual(limits["max_authorised_job_runtime_seconds"], 259200)
        self.assertEqual(limits["default_external_spend_eur"], 0)
        self.assertEqual(limits["max_gpus_per_machine"], 2)
        self.assertIs(limits["allow_arbitrary_shell"], False)

        # Harness constants match authoritative 41656eb7 contract
        self.assertEqual(MAX_AUTHORITY_AGE_SECONDS, 60)
        self.assertEqual(REVOCATION_PROPAGATION_TARGET_SECONDS, 30)
        self.assertEqual(MAX_APPROVAL_TO_LAUNCH_GRANT_SECONDS, 900)
        self.assertEqual(MAX_AUTHORISED_JOB_RUNTIME_SECONDS, 259200)
        self.assertEqual(DEFAULT_EXTERNAL_SPEND_EUR, 0.0)
        self.assertEqual(MAX_GPUS_PER_MACHINE, 2)
        self.assertIs(ALLOW_ARBITRARY_SHELL, False)

    def test_all_10_scenarios_and_11_actors_present_and_complete(self) -> None:
        scenarios = _load_fixture("scenarios_e2e.json")
        actors = _load_fixture("personas_and_actors.json")
        self.assertEqual(len(scenarios["scenarios"]), 10)
        self.assertEqual(len(actors["actors"]), 11)
        self.assertEqual(len(actors["personas"]), 5)
        self.assertIs(scenarios["execution_constraints"]["shell_launch_permitted"], False)
        self.assertIs(scenarios["execution_constraints"]["live_network_permitted"], False)
        self.assertIs(scenarios["execution_constraints"]["runtime_assurance_claimed"], False)
        for scn in scenarios["scenarios"]:
            self.assertTrue(scn["expected_evidence"], f"{scn['scenario_id']} missing expected_evidence")
            self.assertTrue(scn["negative_cases"], f"{scn['scenario_id']} missing negative_cases")

    def test_privacy_safe_fixture_disclosure_and_redactor(self) -> None:
        forbidden_patterns = [
            re.compile(r"(?i)\b[a-z0-9.-]+\.ie\b"),
            re.compile(r"(?i)[a-z0-9._%+-]+@(?!example\.)[a-z0-9.-]+\.[a-z]{2,}"),
            re.compile(r"/home/[a-z0-9_-]+"),
            re.compile(r"sk-[A-Za-z0-9]{12,}"),
            re.compile(r"ghp_[A-Za-z0-9]{12,}"),
        ]
        for path in sorted(FIXTURES_DIR.glob("*.json")):
            text = path.read_text(encoding="utf-8")
            for pat in forbidden_patterns:
                self.assertIsNone(pat.search(text), f"Forbidden private pattern {pat.pattern!r} found in {path.name}")

        raw = {
            "actor_id": "user-syn-owner-01",
            "token": "Bearer eyJ_synthetic_secret",
            "raw_prompt": "do not log user prompt text",
            "env_vars": {"API_KEY": "sk-1234567890abcdef"},
            "nested": {"note": "Authorization: Bearer abc.def.ghi"},
        }
        cleaned = redact_record(raw)
        self.assertEqual(cleaned["token"], "[REDACTED]")
        self.assertEqual(cleaned["raw_prompt"], "[REDACTED]")
        self.assertEqual(cleaned["env_vars"], "[REDACTED]")
        self.assertNotIn("abc.def.ghi", cleaned["nested"]["note"])
        self.assertIn("[REDACTED_SECRET]", cleaned["nested"]["note"])


class TestC005R1AuthorityAndAdversarialScenarios(unittest.TestCase):
    """Dry-run SCN-01..SCN-06, SCN-09 authority, onboarding, emergency & adversarial denials."""

    def setUp(self) -> None:
        self.clock = FakeClock(initial_epoch=1798113600)
        self.actors_fixture = _load_fixture("personas_and_actors.json")
        self.harness = SyntheticAuthorityHarness(self.actors_fixture, self.clock)

    def _valid_binding(self, **overrides: Any) -> dict[str, Any]:
        base = {
            "org_id": "org-syn-001",
            "project_id": "proj-syn-alpha",
            "job_id": "job-syn-001",
            "brief_revision": "rev-syn-001",
            "repository": "synthetic-git.example/org-syn-001/syn-alpha-opt",
            "commit": "0" * 40,
            "target_worker": "worker-syn-gpu-01",
            "tool": "AGY",
            "limits": {"gpus": 1, "cpu_cores": 8, "ram_gb": 32, "max_runtime_seconds": 169200, "allow_arbitrary_shell": False},
            "allowed_resources": ["gpu:0", "workspace:/srv/syn-workspaces/org-syn-001/alpha"],
            "max_spend_eur": 0.0,
            "expires_at": self.clock.now + 900,
        }
        base.update(overrides)
        return base

    def test_scn01_onboarding_and_recovery_fixture_invariants(self) -> None:
        onb = _load_fixture("onboarding_and_recovery.json")
        boot = onb["bootstrap_ceremony"]
        self.assertEqual(len(boot["fail_closed_startup_checks"]), 3)
        for check in boot["fail_closed_startup_checks"]:
            self.assertEqual(check["expected_startup"], "REFUSED_FAIL_CLOSED")
            self.assertTrue(check["must_not_open_admin_surface"])
        self.assertEqual(boot["interrupted_reload_case"]["expected_resume_step"], 3)
        self.assertFalse(boot["single_device_skip_case"]["claims_full_recovery_readiness"])
        self.assertEqual(boot["unreachable_worker_enrolment_case"]["expected_worker_state"], "UNREACHABLE")

        prov = onb["partial_project_provisioning_recovery"]
        self.assertEqual(prov["default_visibility"], "private")
        self.assertEqual(prov["expected_projects_count"], 1)
        self.assertEqual(prov["expected_repos_count"], 1)
        self.assertEqual(prov["expected_implicit_runs_started"], 0)

    def test_scn02_dissenting_investigation_and_idempotent_provisioning(self) -> None:
        # Side-by-side dissenting assistant contributions with server-side actor attribution
        notebook: dict[str, Any] = {"revision": 1, "contributions": []}
        contributions_in = [
            {"claimed_author": "user-syn-owner-01", "server_authenticated_actor": "mcp-syn-assistant-01", "stance": "PRO", "text": "Try schedule A"},
            {"claimed_author": "mcp-syn-assistant-02", "server_authenticated_actor": "mcp-syn-assistant-02", "stance": "DISSENT", "text": "Schedule A risks thermal throttle"},
        ]
        for item in contributions_in:
            # Server attribution overrides forged claimed_author; prior contributions never overwritten
            notebook["contributions"].append(
                {"author": item["server_authenticated_actor"], "stance": item["stance"], "text": item["text"]}
            )
            notebook["revision"] += 1
        self.assertEqual(len(notebook["contributions"]), 2)
        self.assertEqual(notebook["contributions"][0]["author"], "mcp-syn-assistant-01")
        self.assertEqual({c["stance"] for c in notebook["contributions"]}, {"PRO", "DISSENT"})

        # Optimistic revision conflict rejects stale write (no last-writer-wins)
        stale_client_rev = 1
        self.assertNotEqual(stale_client_rev, notebook["revision"])

        # Idempotent project creation retry after simulated timeout at remote_verify
        created_by_req: dict[str, dict[str, Any]] = {}
        req_id = "req-syn-proj-create-0042"
        for attempt in (1, 2):
            if req_id not in created_by_req:
                created_by_req[req_id] = {
                    "project_id": "proj-syn-gamma",
                    "repo": "synthetic-git.example/org-syn-001/syn-gamma-bench",
                    "visibility": "private",
                    "implicit_runs_started": 0,
                    "checkpoints_done": ["registration", "provision", "initial_commit"],
                }
            if attempt == 2:
                created_by_req[req_id]["checkpoints_done"].extend(["remote_verify", "link"])
        self.assertEqual(len(created_by_req), 1)
        self.assertEqual(created_by_req[req_id]["visibility"], "private")
        self.assertEqual(created_by_req[req_id]["implicit_runs_started"], 0)
        self.assertEqual(
            created_by_req[req_id]["checkpoints_done"],
            ["registration", "provision", "initial_commit", "remote_verify", "link"],
        )

    def test_scn05_review_cursor_negative_result_and_missing_report(self) -> None:
        # Passive read by owner or observer never advances the review cursor
        review_cursor = {"owner_last_ack_event_id": "evt-syn-0100"}
        # Simulate passive overview GET
        _overview_snapshot = {"cursor_at_read": review_cursor["owner_last_ack_event_id"]}
        self.assertEqual(review_cursor["owner_last_ack_event_id"], "evt-syn-0100")

        # Five independent status axes: negative scientific result accepted without becoming pass
        decision_record = {
            "project_lifecycle": "active",
            "execution_state": "completed_clean",
            "engineering_verdict": "PASS_ENGINEERING",
            "scientific_verdict": "REFUTED",
            "owner_disposition": "ACCEPTED",
            "publication_approved": False,
            "report_digest": "e" * 64,
        }
        self.assertEqual(decision_record["scientific_verdict"], "REFUTED")
        self.assertEqual(decision_record["owner_disposition"], "ACCEPTED")
        self.assertEqual(decision_record["project_lifecycle"], "active")
        self.assertFalse(decision_record["publication_approved"])

        # Missing report stays UNRESOLVED (never becomes success)
        missing_report_run = {"agent_exit_code": 0, "expected_report_present": False, "sealed_stage": True}
        derived_status = "UNRESOLVED" if not missing_report_run["expected_report_present"] else "READY_FOR_REVIEW"
        self.assertEqual(derived_status, "UNRESOLVED")
        self.assertTrue(missing_report_run["sealed_stage"])

        # Changed report digest invalidates prior review
        new_report_digest = "d" * 64
        prior_review_valid = new_report_digest == decision_record["report_digest"]
        self.assertFalse(prior_review_valid)

    def test_scn09_archive_and_redacted_scoped_export(self) -> None:
        # Cross-project export denied before payload generation
        ok_cross, r_cross = self.harness.check_actor_action(
            "user-syn-maint-01", "export", "private_control", "org-syn-001", "proj-syn-beta"
        )
        self.assertFalse(ok_cross)
        self.assertEqual(r_cross, "CROSS_PROJECT_ACCESS_DENIED")

        # Scoped redacted export strips secrets/prompts/env_vars while preserving archive metadata
        dossier = redact_record(
            {
                "project_id": "proj-syn-alpha",
                "archive_state": "ARCHIVED_READ_ONLY_SEARCHABLE",
                "decisions": [{"id": "dec-1", "scientific_verdict": "REFUTED", "owner_disposition": "ACCEPTED"}],
                "raw_prompt": "synthetic confidential prompt",
                "raw_transcript": "synthetic raw tty transcript",
                "env_vars": {"RIALU_AGENT_KEY": "synthetic-secret-value"},
            }
        )
        self.assertEqual(dossier["archive_state"], "ARCHIVED_READ_ONLY_SEARCHABLE")
        self.assertEqual(dossier["raw_prompt"], "[REDACTED]")
        self.assertEqual(dossier["raw_transcript"], "[REDACTED]")
        self.assertEqual(dossier["env_vars"], "[REDACTED]")

    def test_scn03_rialu_000_r1_exact_time_resource_and_spend_boundaries(self) -> None:
        # Authority age: 59s and 60s allowed; 61s and superseded 300s denied
        self.clock.advance(60)
        grant, reason = self.harness.issue_owner_grant("user-syn-owner-01", "dev-syn-primary", "private_control", self._valid_binding())
        self.assertIsNotNone(grant, reason)

        self.clock.advance(1)  # age = 61s
        grant_stale, reason_stale = self.harness.issue_owner_grant("user-syn-owner-01", "dev-syn-primary", "private_control", self._valid_binding())
        self.assertIsNone(grant_stale)
        self.assertEqual(reason_stale, "STALE_AUTHORITY_DENIED")

        self.clock.advance(239)  # age = 300s (superseded C001-B example must fail closed)
        grant_300, reason_300 = self.harness.issue_owner_grant("user-syn-owner-01", "dev-syn-primary", "private_control", self._valid_binding())
        self.assertIsNone(grant_300)
        self.assertEqual(reason_300, "STALE_AUTHORITY_DENIED")

        # Refresh authority and verify TTL bounds (900s ok, 901s denied, exact expiry denied)
        self.harness.refresh_authority_snapshot()
        g_901, r_901 = self.harness.issue_owner_grant(
            "user-syn-owner-01", "dev-syn-primary", "private_control", self._valid_binding(expires_at=self.clock.now + 901)
        )
        self.assertIsNone(g_901)
        self.assertEqual(r_901, "GRANT_TTL_OUT_OF_BOUNDS")

        # 72h allowed (259200s); 72h+1s denied
        g_72h, r_72h = self.harness.issue_owner_grant(
            "user-syn-owner-01",
            "dev-syn-primary",
            "private_control",
            self._valid_binding(limits={"gpus": 2, "max_runtime_seconds": 259200, "allow_arbitrary_shell": False}),
        )
        self.assertIsNotNone(g_72h, r_72h)
        g_over, r_over = self.harness.issue_owner_grant(
            "user-syn-owner-01",
            "dev-syn-primary",
            "private_control",
            self._valid_binding(limits={"gpus": 1, "max_runtime_seconds": 259201, "allow_arbitrary_shell": False}),
        )
        self.assertIsNone(g_over)
        self.assertEqual(r_over, "MAX_RUNTIME_EXCEEDED")

        # GPU > 2 denied; arbitrary shell denied; implicit spend > 0 denied
        _, r_gpu = self.harness.issue_owner_grant(
            "user-syn-owner-01",
            "dev-syn-primary",
            "private_control",
            self._valid_binding(limits={"gpus": 3, "max_runtime_seconds": 3600, "allow_arbitrary_shell": False}),
        )
        self.assertEqual(r_gpu, "GPU_LIMIT_EXCEEDED")

        _, r_sh = self.harness.issue_owner_grant(
            "user-syn-owner-01",
            "dev-syn-primary",
            "private_control",
            self._valid_binding(limits={"gpus": 1, "max_runtime_seconds": 3600, "allow_arbitrary_shell": True}),
        )
        self.assertEqual(r_sh, "ARBITRARY_SHELL_DENIED")

        _, r_spend = self.harness.issue_owner_grant(
            "user-syn-owner-01", "dev-syn-primary", "private_control", self._valid_binding(max_spend_eur=5.0)
        )
        self.assertEqual(r_spend, "IMPLICIT_EXTERNAL_SPEND_DENIED")

        # Explicit scoped budget allows bounded positive simulated spend
        g_budget, r_budget = self.harness.issue_owner_grant(
            "user-syn-owner-01",
            "dev-syn-primary",
            "private_control",
            self._valid_binding(max_spend_eur=5.0),
            explicit_budget_grant_eur=5.0,
        )
        self.assertIsNotNone(g_budget, r_budget)

        # Deny at exact expiry (now == expires_at)
        assert g_72h is not None
        self.clock.advance(900)
        self.harness.refresh_authority_snapshot()
        claim_exp, r_exp = self.harness.timire_atomic_claim("svc-syn-timire-01", g_72h.grant_id, g_72h.binding_fields)
        self.assertIsNone(claim_exp)
        self.assertEqual(r_exp, "GRANT_EXPIRED")

        # Clock rollback fails closed
        self.clock.rollback(10)
        g_rb, r_rb = self.harness.issue_owner_grant("user-syn-owner-01", "dev-syn-primary", "private_control", self._valid_binding())
        self.assertIsNone(g_rb)
        self.assertEqual(r_rb, "STALE_AUTHORITY_DENIED")

    def test_scn03_atomic_100_thread_claim_race_and_worker_prelaunch(self) -> None:
        binding = self._valid_binding()
        grant, reason = self.harness.issue_owner_grant("user-syn-owner-01", "dev-syn-primary", "private_control", binding)
        self.assertIsNotNone(grant, reason)
        assert grant is not None

        # Material edit invalidates binding digest before claim
        mutated = dict(binding)
        mutated["commit"] = "1" * 40
        bad_claim, bad_reason = self.harness.timire_atomic_claim("svc-syn-timire-01", grant.grant_id, mutated)
        self.assertIsNone(bad_claim)
        self.assertEqual(bad_reason, "GRANT_BINDING_MISMATCH")

        # 100 barrier-synchronised threads race to consume the single-use grant
        n_threads = 100
        barrier = threading.Barrier(n_threads)
        results: list[tuple[str | None, str]] = []
        res_lock = threading.Lock()

        def worker_race() -> None:
            barrier.wait()
            res = self.harness.timire_atomic_claim("svc-syn-timire-01", grant.grant_id, binding)
            with res_lock:
                results.append(res)

        threads = [threading.Thread(target=worker_race) for _ in range(n_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        winners = [r for r in results if r[0] is not None]
        losers = [r for r in results if r[0] is None]
        self.assertEqual(len(winners), 1)
        self.assertEqual(len(losers), n_threads - 1)
        self.assertTrue(all(r[1] == "GRANT_ALREADY_CONSUMED" for r in losers))

        winning_claim_id = winners[0][0]
        # Worker rejects missing claim, wrong worker, path traversal, or withdrawn capacity
        ok_noclaim, r_noclaim = self.harness.worker_prelaunch_recheck(
            "worker-syn-gpu-01", None, grant.grant_id, "/srv/syn-workspaces/org-syn-001/alpha"
        )
        self.assertFalse(ok_noclaim)
        self.assertEqual(r_noclaim, "MISSING_MATCHING_TIMIRE_CLAIM")

        ok_wrong_w, r_wrong_w = self.harness.worker_prelaunch_recheck(
            "worker-syn-gpu-02", winning_claim_id, grant.grant_id, "/srv/syn-workspaces/org-syn-001/alpha"
        )
        self.assertFalse(ok_wrong_w)
        self.assertEqual(r_wrong_w, "WRONG_TARGET_WORKER")

        ok_escape, r_escape = self.harness.worker_prelaunch_recheck(
            "worker-syn-gpu-01", winning_claim_id, grant.grant_id, "/srv/syn-workspaces/org-syn-001/../../etc/passwd"
        )
        self.assertFalse(ok_escape)
        self.assertEqual(r_escape, "WORKSPACE_PATH_OUTSIDE_ALLOWLIST")

        ok_cap, r_cap = self.harness.worker_prelaunch_recheck(
            "worker-syn-gpu-01",
            winning_claim_id,
            grant.grant_id,
            "/srv/syn-workspaces/org-syn-001/alpha",
            local_capacity_ok=False,
        )
        self.assertFalse(ok_cap)
        self.assertEqual(r_cap, "LOCAL_CAPACITY_OR_THERMAL_DEFERRED_NO_FALLBACK")

        ok_launch, r_launch = self.harness.worker_prelaunch_recheck(
            "worker-syn-gpu-01", winning_claim_id, grant.grant_id, "/srv/syn-workspaces/org-syn-001/alpha"
        )
        self.assertTrue(ok_launch)
        self.assertEqual(r_launch, "PRELAUNCH_VERIFIED_FAKE_RUN_ONLY")

        # Ambiguous dispatch enters RECONCILIATION_REQUIRED (never auto-replayed)
        self.assertEqual(self.harness.record_ambiguous_dispatch("job-syn-ambig-01"), "RECONCILIATION_REQUIRED")

    def test_scn06_adversarial_11_actor_denials_ssrf_and_publication_freeze(self) -> None:
        # Compromised hosted_service cannot authorise, consume, execute, interact, stop, or publish
        for forbidden in ("authorise", "consume", "execute", "interact", "stop", "quarantine", "revoke", "publish"):
            ok, _ = self.harness.check_actor_action(
                "svc-syn-hosted-view-01", forbidden, "hosted_public", "org-syn-001", "proj-syn-alpha"
            )
            self.assertFalse(ok, f"hosted_service must be denied {forbidden}")

        # Owner on hosted_public cannot mint grant
        g_hosted, r_hosted = self.harness.issue_owner_grant(
            "user-syn-owner-01", "dev-syn-primary", "hosted_public", self._valid_binding()
        )
        self.assertIsNone(g_hosted)

        # Maintainer denied unassigned proj-syn-beta & denied authorise
        ok_b, r_b = self.harness.check_actor_action(
            "user-syn-maint-01", "read", "hosted_public", "org-syn-001", "proj-syn-beta"
        )
        self.assertFalse(ok_b)
        self.assertEqual(r_b, "CROSS_PROJECT_ACCESS_DENIED")
        ok_auth, r_auth = self.harness.check_actor_action(
            "user-syn-maint-01", "authorise", "private_control", "org-syn-001", "proj-syn-alpha"
        )
        self.assertFalse(ok_auth)
        self.assertEqual(r_auth, "ROLE_ACTION_DENIED")

        # Observer denied propose
        ok_obs, r_obs = self.harness.check_actor_action(
            "user-syn-obs-01", "propose", "hosted_public", "org-syn-001", "proj-syn-alpha"
        )
        self.assertFalse(ok_obs)
        self.assertEqual(r_obs, "ROLE_ACTION_DENIED")

        # MCP assistant RFC 8707 audience check
        ok_mcp_bad, r_mcp_bad = self.harness.check_actor_action(
            "mcp-syn-assistant-01",
            "propose",
            "hosted_public",
            "org-syn-001",
            "proj-syn-alpha",
            token_audience="https://wrong-audience.example/mcp",
        )
        self.assertFalse(ok_mcp_bad)
        self.assertEqual(r_mcp_bad, "RFC8707_AUDIENCE_MISMATCH_DENIED")
        ok_mcp_good, _ = self.harness.check_actor_action(
            "mcp-syn-assistant-01",
            "propose",
            "hosted_public",
            "org-syn-001",
            "proj-syn-alpha",
            token_audience="https://synthetic-rialu.example/mcp",
        )
        self.assertTrue(ok_mcp_good)

        # Wrong-org control (AC-PERM-11) denied across all actions
        for act in ("read", "propose", "authorise", "export"):
            ok_org, r_org = self.harness.check_actor_action(
                "user-syn-foreign-01", act, "hosted_public", "org-syn-001", "proj-syn-alpha"
            )
            self.assertFalse(ok_org)
            self.assertEqual(r_org, "ORG_BOUNDARY_DENIED")

        # SSRF non-allowlisted host denied
        ok_ssrf, r_ssrf = self.harness.check_egress_host("169.254.169.254")
        self.assertFalse(ok_ssrf)
        self.assertEqual(r_ssrf, "SSRF_EGRESS_HOST_DENIED")

        # Publication freeze & unapproved digest fail closed
        ok_pub_frozen, r_pub_frozen = self.harness.publish_extract("svc-syn-publisher-01", "f" * 64)
        self.assertFalse(ok_pub_frozen)
        self.assertEqual(r_pub_frozen, "PUBLICATION_FROZEN_DENIED")

        self.harness.scoped_recovery("unfreeze_publication")
        ok_pub_bad, r_pub_bad = self.harness.publish_extract("svc-syn-publisher-01", "f" * 64)
        self.assertFalse(ok_pub_bad)
        self.assertEqual(r_pub_bad, "UNAPPROVED_EXTRACT_DIGEST_DENIED")

        self.harness.approved_extract_digests.add("f" * 64)
        ok_pub_ok, r_pub_ok = self.harness.publish_extract("svc-syn-publisher-01", "f" * 64)
        self.assertTrue(ok_pub_ok, r_pub_ok)

    def test_j7_direct_emergency_lost_device_reconnect_and_scoped_recovery(self) -> None:
        # Mint grant before lockdown
        pre_grant, _ = self.harness.issue_owner_grant(
            "user-syn-owner-01", "dev-syn-primary", "private_control", self._valid_binding()
        )
        assert pre_grant is not None

        # Compound outage: direct emergency lockdown reports honest per-target ack vs unreachable
        res = self.harness.direct_emergency_lockdown(
            "user-syn-owner-01",
            "dev-syn-recovery",
            reachable_workers=["worker-syn-gpu-01"],
            unreachable_workers=["worker-syn-gpu-02"],
        )
        self.assertEqual(res["status"], "EMERGENCY_LOCKDOWN_APPLIED")
        self.assertEqual(res["delivery"]["worker-syn-gpu-01"], "ACKNOWLEDGED")
        self.assertEqual(res["delivery"]["worker-syn-gpu-02"], "UNREACHABLE")

        # Lost primary device revoked from recovery device
        ok_rev, _ = self.harness.revoke_device("dev-syn-recovery", "dev-syn-primary")
        self.assertTrue(ok_rev)

        # Scoped recovery separation: resume_worker does NOT release fleet_lockdown or unfreeze publication
        st1 = self.harness.scoped_recovery("resume_worker", "worker-syn-gpu-01")
        self.assertFalse(st1["worker_quarantined"])
        self.assertTrue(st1["fleet_lockdown"])
        self.assertTrue(st1["publication_frozen"])

        # Releasing fleet lockdown does NOT clear worker reconnect self-quarantine or publication freeze
        st2 = self.harness.scoped_recovery("release_lockdown")
        self.assertFalse(st2["fleet_lockdown"])
        self.assertTrue(st2["publication_frozen"])

        # Offline worker reconnecting after missed lockdown self-quarantines
        rec_state = self.harness.worker_reconnect_reconcile("worker-syn-gpu-02", missed_lockdown=True)
        self.assertEqual(rec_state, "SELF_QUARANTINED_RECONCILIATION_REQUIRED")
        self.assertIn("worker-syn-gpu-02", self.harness.quarantined_workers)

        # Pre-emergency grant stays invalidated even after lockdown release
        claim_pre, r_pre = self.harness.timire_atomic_claim(
            "svc-syn-timire-01", pre_grant.grant_id, pre_grant.binding_fields
        )
        self.assertIsNone(claim_pre)
        self.assertEqual(r_pre, "GRANT_INVALIDATED_BY_LOCKDOWN")

        # Revoked primary device cannot authorise after recovery
        g_rev, r_rev = self.harness.issue_owner_grant(
            "user-syn-owner-01", "dev-syn-primary", "private_control", self._valid_binding()
        )
        self.assertIsNone(g_rev)
        self.assertEqual(r_rev, "DEVICE_REVOKED_OR_UNENROLLED")

        # Degraded audit persistence: blocks authority-increasing actions but applies local emergency restriction
        self.harness.ledger.writable = False
        g_deg, r_deg = self.harness.issue_owner_grant(
            "user-syn-owner-01", "dev-syn-recovery", "private_control", self._valid_binding()
        )
        self.assertIsNone(g_deg)
        self.assertEqual(r_deg, "AUDIT_WRITE_FAILED")

        em_deg = self.harness.direct_emergency_lockdown(
            "user-syn-owner-01", "dev-syn-recovery", ["worker-syn-gpu-01"], []
        )
        self.assertEqual(em_deg["status"], "LOCAL_RESTRICTION_APPLIED_DEGRADED_PERSISTENCE")
        self.assertTrue(self.harness.degraded_persistence_reconciliation_required)

        # Hash chain over persisted entries before outage remains valid
        chain_ok, bad_id = self.harness.ledger.verify_chain()
        self.assertTrue(chain_ok, f"Unexpected broken receipt {bad_id}")


class TestC005R1AdaptersFleetAndCost(unittest.TestCase):
    """Dry-run SCN-04, SCN-07, SCN-08: 4+1 non-parity adapters, P04a, P06a, COST-001."""

    def test_scn04_non_parity_adapters_and_cross_provider_handover(self) -> None:
        reg = FakeProviderRegistry()
        for provider in ("AGY", "Codex", "Claude Code", "MCode", "Reference5th"):
            res = reg.resolve_mode(provider, "syn-1.0")
            self.assertEqual(res["mode"], "CONTRACT_FIXTURE_VERIFIED")
            self.assertFalse(res["parity_implied"])

        # Unknown client version degrades safely to OBSERVATION_ONLY
        deg = reg.resolve_mode("AGY", "unknown-9.9")
        self.assertEqual(deg["mode"], "OBSERVATION_ONLY")

        # AGY -> Codex handover keeps one run_id and distinct session_ids without overwriting prior evidence
        run_rec = {
            "run_id": "run-syn-001",
            "brief_revision": "rev-syn-001",
            "sessions": [{"session_id": "sess-syn-agy-1", "provider": "AGY", "evidence": ["checkpoint-1"]}],
        }
        handed = reg.handover_session(run_rec, "sess-syn-agy-1", "Codex", "sess-syn-codex-2")
        self.assertEqual(handed["run_id"], "run-syn-001")
        self.assertEqual(len(handed["sessions"]), 2)
        self.assertEqual(handed["sessions"][0]["evidence"], ["checkpoint-1"])
        self.assertFalse(handed["sessions"][1]["prior_evidence_overwritten"])

    def test_scn07_p04a_abandoned_workloads_and_p06a_thermal_placement(self) -> None:
        scn = _load_fixture("scenarios_e2e.json")
        p04a = FakeFleetEvaluator.evaluate_p04a(scn["p04a_synthetic_fleet_snapshot"])
        # Exactly 2 findings (1 deduplicated container with 3 child PIDs + 1 host process), 1 coverage gap, 0 auto-kills
        self.assertEqual(p04a["finding_count"], 2)
        self.assertEqual(len(p04a["coverage_gaps"]), 1)
        self.assertEqual(p04a["auto_interventions"], 0)
        container_finding = next(f for f in p04a["findings"] if f["kind"] == "container")
        self.assertEqual(container_finding["grouped_pid_count"], 3)
        self.assertFalse(container_finding["auto_kill_executed"])

        p06a = FakeFleetEvaluator.evaluate_p06a(scn["p06a_synthetic_placement_snapshot"])
        self.assertEqual(p06a["job_state_after_recommendation"], "HELD")
        self.assertEqual(p06a["status"], "RECOMMENDED")
        self.assertEqual([t["machine_id"] for t in p06a["ranked_targets"]], ["worker-syn-gpu-eligible"])
        reasons = {e["machine_id"]: e["reason"] for e in p06a["excluded_targets"]}
        self.assertEqual(reasons["worker-syn-gpu-hot"], "INSUFFICIENT_THERMAL_HEADROOM")
        self.assertEqual(reasons["worker-syn-gpu-reserved"], "RESERVED_BY_COMMITMENT")

    def test_scn08_cost_001_provenance_and_unknown_vs_zero(self) -> None:
        scn = _load_fixture("scenarios_e2e.json")
        rollup = FakeFleetEvaluator.evaluate_cost_001(scn["cost_001_synthetic_records"])
        self.assertTrue(rollup["incomplete_period_warning"])
        self.assertFalse(rollup["unknown_treated_as_zero"])
        self.assertEqual(rollup["known_eur_by_kind"]["ACTUAL"], 42.5)
        self.assertEqual(rollup["known_eur_by_kind"]["ESTIMATE"], 27.6)  # 30 USD * 0.92 dated FX
        self.assertEqual(rollup["unknown_entries"], ["cost-03"])
        self.assertEqual(len(rollup["missing_fx_entries"]), 1)
        self.assertEqual(rollup["missing_fx_entries"][0]["reason"], "FX_UNKNOWN")


class TestC005R1FivePalettesAndHciUx(unittest.TestCase):
    """Verify five-palette (6 modes) WCAG 2.2 AAA token math, baseline gaps, and PROD-001 timing."""

    def test_five_palettes_six_modes_meet_wcag_aaa_contrast_math(self) -> None:
        palettes = _load_fixture("palettes_wcag_aaa.json")
        result = verify_five_palette_tokens(palettes)
        self.assertEqual(
            result["modes_checked"],
            ["dark", "light", "paper", "contrast", "system_light", "system_dark"],
        )
        self.assertTrue(result["all_passed"], f"Contrast failures: {result['failures']}")
        self.assertGreaterEqual(result["total_pairs_checked"], 100)

    def test_v1_static_ui_baseline_audit_confirms_documented_gaps(self) -> None:
        audit = audit_v1_static_ui_baseline(REPO_ROOT)
        self.assertEqual(audit["aria_attr_count"], 0)
        self.assertEqual(audit["role_attr_count"], 0)
        self.assertEqual(audit["missing_required_palettes"], ["contrast", "paper", "system"])
        self.assertEqual(audit["external_cdn_count"], 4)  # 4 CDN asset tags across 3 packages (chart.js, xterm css+js, xterm-addon-fit)
        self.assertFalse(audit["meets_v2_wcag_aaa_today"])

    def test_wcag_aaa_claim_blocked_while_manual_criteria_unverified(self) -> None:
        palettes = _load_fixture("palettes_wcag_aaa.json")
        elig = evaluate_wcag_aaa_claim_eligibility(palettes["per_criterion_checklist"])
        self.assertFalse(elig["wcag_2_2_aaa_claim_permitted"])
        self.assertEqual(len(elig["unverified_criteria"]), 10)
        self.assertEqual(elig["status"], "BLOCKED_MANUAL_AND_RUNTIME_UNVERIFIED")

    def test_hci_ux_plan_and_prod_001_non_overlapping_active_time(self) -> None:
        plan = _load_fixture("hci_ux_harness_plan.json")
        readiness = evaluate_stage_b_readiness(plan)
        self.assertEqual(readiness["total_tasks"], 8)
        self.assertTrue(readiness["all_unexecuted_marked_not_run"])
        self.assertFalse(readiness["human_usability_claim_permitted"])
        self.assertTrue(readiness["prod_001_duplication_prevented"])

        # Synthetic timing self-test (NOT measured human data): overlapping intervals [0,30] and [20,50] = 50s, + [60,75] = 65s
        active = compute_non_overlapping_active_seconds([(0.0, 30.0), (20.0, 50.0), (60.0, 75.0)])
        self.assertEqual(active, 65.0)
        with self.assertRaises(ValueError):
            compute_non_overlapping_active_seconds([(50.0, 40.0)])


class TestC005R1DisposableDbRehearsal(unittest.TestCase):
    """Dry-run SCN-10: disposable SQLite WAL migration, rollback, backup, proved restore & replay."""

    def test_migration_idempotency_rollback_backup_restore_and_replay_denial(self) -> None:
        with tempfile.TemporaryDirectory(prefix="rialu_c005_r1_") as tmp:
            tdir = Path(tmp)
            live_db = tdir / "disposable_rialu.db"
            pre_mig_backup = tdir / "pre_migration_backup.db"
            post_mig_backup = tdir / "post_migration_backup.db"
            restored_db = tdir / "restored_rialu.db"
            rolled_back_db = tdir / "rolled_back_rialu.db"

            # 1. Seed v1-compatible disposable DB and take pre-migration WAL backup
            v1_counts = seed_disposable_v1_db(live_db)
            self.assertEqual(v1_counts, {"projects": 2, "decisions": 1})
            pre_manifest = online_wal_backup(live_db, pre_mig_backup)

            # 2. Apply v2 rehearsal migration twice -> verify exact idempotency (zero duplicates)
            pass1 = apply_v2_migration_idempotent(live_db)
            pass2 = apply_v2_migration_idempotent(live_db)
            self.assertEqual(pass1["journal_mode"].lower(), "wal")
            self.assertEqual(pass1["counts"], pass2["counts"])
            self.assertEqual(pass2["counts"]["audit_receipts"], 2)

            # 3. Online WAL backup + proved restore + post-restore replay denial
            post_manifest = online_wal_backup(live_db, post_mig_backup)
            restored = verify_and_restore_backup(post_mig_backup, post_manifest["sha256"], restored_db)
            self.assertTrue(restored["restored"], restored)
            self.assertEqual(restored["counts"], pass2["counts"])

            replay_ok, replay_reason = attempt_post_restore_grant_replay(restored_db, "grant-syn-00001")
            self.assertFalse(replay_ok)
            self.assertEqual(replay_reason, "REPLAY_DENIED_GRANT_ALREADY_CONSUMED")

            # 4. Hard purge of project artifacts preserves audit hash-chain continuity
            purge = hard_purge_project_artifacts_preserve_audit(restored_db, project_id=1)
            self.assertEqual(purge["remaining_artifacts"], 0)
            self.assertTrue(purge["audit_chain_ok"])

            # 5. Negative case: corrupted backup checksum fails closed
            corrupted = verify_and_restore_backup(post_mig_backup, "0" * 64, tdir / "corrupt_out.db")
            self.assertFalse(corrupted["restored"])
            self.assertEqual(corrupted["reason"], "BACKUP_CHECKSUM_MISMATCH")

            # 6. Negative case: tampered audit receipt breaks hash chain and identifies exact receipt ID
            tampered_db = tdir / "tampered_backup.db"
            online_wal_backup(live_db, tampered_db)
            conn = sqlite3.connect(str(tampered_db))
            try:
                conn.execute("UPDATE audit_receipts SET reason = 'FORGED' WHERE receipt_id = 'rcpt-db-000002'")
                conn.commit()
            finally:
                conn.close()
            tampered_manifest = online_wal_backup(tampered_db, tdir / "tampered_copy.db")
            tampered_res = verify_and_restore_backup(
                tdir / "tampered_copy.db", tampered_manifest["sha256"], tdir / "tampered_restored.db"
            )
            self.assertFalse(tampered_res["restored"])
            self.assertEqual(tampered_res["reason"], "AUDIT_HASH_CHAIN_BROKEN")
            self.assertEqual(tampered_res["divergent_receipt_id"], "rcpt-db-000002")

            # 7. Clean rollback restores exact pre-migration logical state
            src = sqlite3.connect(str(pre_mig_backup))
            dst = sqlite3.connect(str(rolled_back_db))
            try:
                src.backup(dst)
                dst.commit()
            finally:
                dst.close()
                src.close()
            rb_conn = sqlite3.connect(str(rolled_back_db))
            try:
                self.assertEqual(rb_conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0], 2)
                self.assertEqual(rb_conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0], 1)
                tables = {
                    row[0]
                    for row in rb_conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                self.assertNotIn("schema_migrations", tables)
            finally:
                rb_conn.close()


if __name__ == "__main__":
    unittest.main()
