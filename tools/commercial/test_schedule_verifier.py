#!/usr/bin/env python3
"""Deterministic verification & regression tests for RIALU-C003-R2 (G0, G3, G4).

Uses Python standard library unittest only (zero third-party runtime dependencies).
"""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools.commercial.schedule_verifier import (
    ScheduledTask,
    ValidationError,
    audit_schedule,
    compute_longest_paths,
    load_json,
    run_full_matrix,
    simulate_rcpsp,
    validate_basic_dag,
    verify_original_r1,
    verify_refined_dag,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
R1_GRAPH = REPO_ROOT / "reports/commercial/RIALU-C003-R1/dependency-graph.json"
R2_GRAPH = REPO_ROOT / "reports/commercial/RIALU-C003-R2/dependency-graph-refined.json"
BAD_FIXTURES = REPO_ROOT / "tools/commercial/fixtures/inconsistent_dag_fixtures.json"


class TestOriginalR1Reproduction(unittest.TestCase):
    """Gate G0: Reproduce C003-R1 sums, longest paths, ties, and exact discrepancies."""

    def test_r1_totals_and_discrepancy_reproduction(self) -> None:
        rep = verify_original_r1(R1_GRAPH)
        self.assertEqual(rep["totals"]["node_count"], 22)
        self.assertEqual(rep["totals"]["estimated_node_count"], 18)
        self.assertEqual(rep["totals"]["view_3_active_sum"], [30.75, 47.5])
        self.assertEqual(rep["totals"]["shared_v2_deduction_sum"], [26.25, 40.5])
        self.assertEqual(rep["totals"]["view_1_commercial_incremental_sum"], [4.5, 7.0])
        self.assertTrue(rep["rollup_checks"]["view_1_matches_json"])
        self.assertTrue(rep["rollup_checks"]["view_3_matches_json"])

        # Exact longest path to RIALU-C005-R1-G3-G4 is [21.75, 33.0] with 2 tied paths
        target = rep["recomputed_longest_paths"]["RIALU-C005-R1-G3-G4"]
        self.assertEqual(target["min"], 21.75)
        self.assertEqual(target["max"], 33.0)
        self.assertEqual(len(target["min_paths"]), 2)
        self.assertEqual(len(target["max_paths"]), 2)

        starts = {p[0] for p in target["min_paths"]}
        self.assertEqual(starts, {"RIALU-000-R1", "RIALU-AUDIT-001"})

        # Verify declared JSON chains reveal exact structural & arithmetic flaws
        self.assertEqual(rep["declared_chain_audit"]["primary_security_execution_chain"]["sum_min"], 11.25)
        self.assertEqual(rep["declared_chain_audit"]["primary_security_execution_chain"]["sum_max"], 18.0)
        self.assertEqual(
            rep["declared_chain_audit"]["co_critical_ui_accessibility_chain"]["missing_direct_edges"],
            [["RIALU-006", "RIALU-010"]],
        )
        self.assertEqual(
            rep["declared_chain_audit"]["external_beta_gating_chain"]["missing_direct_edges"],
            [["RIALU-C002-R1-FIELDWORK", "C001-A-COUNSEL-WAVES"]],
        )
        self.assertEqual(len(rep["discrepancies"]), 5)


class TestRefinedDagIntegrity(unittest.TestCase):
    """Gate G1-G2 & G4: Validate refined DAG acyclicity, rollups, R1 conservation & gates."""

    def test_refined_dag_passes_all_invariants(self) -> None:
        rep = verify_refined_dag(R2_GRAPH, R1_GRAPH)
        hb = rep["computed_rollups"]["historical_baseline"]
        rem = rep["computed_rollups"]["remaining_at_wave2"]

        # Exact reconciliation of all three views (active + review) to C003-R1 baseline
        self.assertEqual(hb["view_1_active"], [4.5, 7.0])
        self.assertEqual(hb["view_1_review"], [0.9, 1.35])
        self.assertEqual(hb["view_2_active"], [19.25, 30.0])
        self.assertEqual(hb["view_2_review"], [3.15, 4.4])
        self.assertEqual(hb["view_3_active"], [30.75, 47.5])
        self.assertEqual(hb["view_3_review"], [4.65, 6.9])

        # Exact verified remaining effort deduction (0.40-0.65 verified W0 + C001-B-R1 G0-G3)
        self.assertEqual(rem["view_1_active"], [4.5, 7.0])
        self.assertEqual(rem["view_2_active"], [18.85, 29.35])
        self.assertEqual(rem["view_3_active"], [30.35, 46.85])

        # External gates MUST be blocked_unknown (never 0-duration promises)
        self.assertTrue(rep["milestone_paths"]["GATE-C002-R2"]["blocked_unknown"])
        self.assertTrue(rep["milestone_paths"]["GATE-C005-EXTERNAL-BETA"]["blocked_unknown"])
        self.assertFalse(rep["milestone_paths"]["GATE-C005-R1-G4"]["blocked_unknown"])

        # Precedence floor to internal beta qualification (GATE-C005-R1-G4)
        g4 = rep["milestone_paths"]["GATE-C005-R1-G4"]
        self.assertEqual(g4["active_only_min"], 10.5)
        self.assertEqual(g4["active_only_max"], 16.5)
        self.assertEqual(g4["active_plus_gate_min"], 12.05)
        self.assertEqual(g4["active_plus_gate_max"], 19.55)

        # C004-R1 design start separates AUDIT-001 from 000-R1
        data = load_json(R2_GRAPH)
        nmap = {n["id"]: n for n in data["nodes"]}
        self.assertEqual(set(nmap["WP-C004-R1-DESIGN"]["depends_on"]), {"MS-C003-R1-ACCEPTED", "GATE-AUDIT-001"})
        self.assertIn("GATE-000-R1", nmap["WP-C004-R1-AUTH-FINAL"]["depends_on"])
        # C005-R1 G0-G1 is ready immediately upon accepted C003-R1
        self.assertEqual(nmap["WP-C005-R1-G0-G1"]["depends_on"], ["MS-C003-R1-ACCEPTED"])
        self.assertEqual(nmap["WP-C005-R1-G0-G1"]["status"], "ready")
        # Governance invariants preserved
        self.assertFalse(data["governance_invariants"]["calendar_date_promised"])
        self.assertFalse(data["governance_invariants"]["external_beta_authorised"])
        self.assertFalse(data["governance_invariants"]["prod_001_measured"])


class TestRcpspScheduleModel(unittest.TestCase):
    """Gate G3: Validate 1H/2H/3H resource-constrained schedules, monotonicity & sensitivities."""

    def test_full_schedule_matrix_feasible_and_monotonic(self) -> None:
        res = run_full_matrix(R2_GRAPH, R1_GRAPH)
        mat = res["schedule_matrix"]

        for reg in ("AI-0", "AI-B", "AI-B-HIGH-REV"):
            for bnd in ("min", "max"):
                s1 = mat[f"1H_{reg}_{bnd}"]
                s2 = mat[f"2H_{reg}_{bnd}"]
                s3 = mat[f"3H_{reg}_{bnd}"]

                self.assertTrue(s1["feasible"])
                self.assertTrue(s2["feasible"])
                self.assertTrue(s3["feasible"])

                # Monotonicity: 1H >= 2H >= 3H >= precedence_floor
                self.assertGreaterEqual(s1["makespan_wks"], s2["makespan_wks"])
                self.assertGreaterEqual(s2["makespan_wks"], s3["makespan_wks"])
                self.assertGreaterEqual(s3["makespan_wks"], s3["precedence_floor_wks"])

                # Non-linear scaling: 3H cannot achieve naive 1H / 3 division
                self.assertGreater(s3["makespan_wks"], s1["makespan_wks"] / 3.0)

                # Strict conservation of human engineering effort
                for s in (s1, s2, s3):
                    self.assertGreaterEqual(
                        s["scheduled_human_effort_eng_wks"] + 1e-4,
                        s["effective_human_effort_eng_wks"],
                    )

        # AI-B is strictly bounded (conservative < 1.30x blended compression on 1H, far below unmeasured PROD-001 1.5-3x)
        ratio_1h_min = mat["1H_AI-0_min"]["makespan_wks"] / mat["1H_AI-B_min"]["makespan_wks"]
        ratio_1h_max = mat["1H_AI-0_max"]["makespan_wks"] / mat["1H_AI-B_max"]["makespan_wks"]
        self.assertGreater(ratio_1h_min, 1.10)
        self.assertLess(ratio_1h_min, 1.30)
        self.assertGreater(ratio_1h_max, 1.10)
        self.assertLess(ratio_1h_max, 1.30)

        # Sensitivities: C002-R2 HOLD blocks commercial C005-R1 G4 while internal v2 completes
        sens = res["sensitivities"]
        self.assertEqual(sens["v2_only_under_c002_r2_hold_2H_AIB_min"]["status"], "FEASIBLE_INTERNAL_ONLY")
        self.assertEqual(sens["c005_r1_g4_under_c002_r2_hold_blocked"]["status"], "BLOCKED_UNKNOWN_WAIT")
        self.assertEqual(sens["external_beta_always_blocked"]["status"], "BLOCKED_UNKNOWN_WAIT")
        self.assertIsNone(sens["external_beta_always_blocked"]["makespan_wks"])

    def test_determinism_and_reviewer_capacity_cap(self) -> None:
        r1 = run_full_matrix(R2_GRAPH, R1_GRAPH)
        r2 = run_full_matrix(R2_GRAPH, R1_GRAPH)
        self.assertEqual(json.dumps(r1, sort_keys=True), json.dumps(r2, sort_keys=True))

        # Peak independent reviewer usage never exceeds 1.0 across any scenario
        for key, scen in r1["schedule_matrix"].items():
            peak = scen["peak_resource_usage"]
            self.assertLessEqual(peak.get("sec_reviewer", 0.0), 1.0 + 1e-6, key)
            self.assertLessEqual(peak.get("at_reviewer", 0.0), 1.0 + 1e-6, key)
            self.assertLessEqual(peak.get("owner_gate", 0.0), 1.0 + 1e-6, key)

    def test_audit_schedule_detects_reviewer_double_booking(self) -> None:
        node_map = {
            "G1": {"id": "G1", "depends_on": []},
            "G2": {"id": "G2", "depends_on": []},
        }
        bad = {
            "G1": ScheduledTask("G1", 0.0, 0.5, 0.5, {"sec_reviewer": 1.0}),
            "G2": ScheduledTask("G2", 0.25, 0.75, 0.5, {"sec_reviewer": 1.0}),
        }
        errs = audit_schedule(
            bad,
            node_map,
            {"sec_reviewer": 1.0},
            expected_finite_ids={"G1", "G2"},
            external_ids=set(),
        )
        self.assertTrue(any("sec_reviewer" in e for e in errs), errs)


class TestIntentionallyInconsistentFixtures(unittest.TestCase):
    """Gate G4: Verifier MUST reject intentionally inconsistent DAGs and infeasible schedules."""

    def setUp(self) -> None:
        self.fixtures = load_json(BAD_FIXTURES)["fixtures"]

    def test_cycle_detected(self) -> None:
        _, _, errs = validate_basic_dag(
            self.fixtures["cycle_graph"]["nodes"],
            effort_field="baseline_effort_eng_wks",
            require_source_brief=True,
        )
        self.assertTrue(any("Cycle detected" in e for e in errs), f"Expected cycle error, got: {errs}")

    def test_missing_dependency_detected(self) -> None:
        _, _, errs = validate_basic_dag(
            self.fixtures["missing_dependency"]["nodes"],
            effort_field="baseline_effort_eng_wks",
            require_source_brief=True,
        )
        self.assertTrue(any("missing dependency" in e for e in errs), f"Expected missing dep error, got: {errs}")

    def test_negative_effort_detected(self) -> None:
        _, _, errs = validate_basic_dag(
            self.fixtures["negative_effort"]["nodes"],
            effort_field="baseline_effort_eng_wks",
            require_source_brief=True,
        )
        self.assertTrue(any("negative" in e for e in errs), f"Expected negative effort error, got: {errs}")

    def test_inverted_bounds_detected(self) -> None:
        _, _, errs = validate_basic_dag(
            self.fixtures["inverted_bounds"]["nodes"],
            effort_field="baseline_effort_eng_wks",
            require_source_brief=True,
        )
        self.assertTrue(any("min > max" in e for e in errs), f"Expected min > max error, got: {errs}")

    def test_duplicate_node_id_detected(self) -> None:
        _, _, errs = validate_basic_dag(
            self.fixtures["duplicate_node_id"]["nodes"],
            effort_field="baseline_effort_eng_wks",
            require_source_brief=True,
        )
        self.assertTrue(any("Duplicate node id" in e for e in errs), f"Expected duplicate ID error, got: {errs}")

    def test_missing_source_attribution_detected(self) -> None:
        _, _, errs = validate_basic_dag(
            self.fixtures["missing_source_attribution"]["nodes"],
            effort_field="baseline_effort_eng_wks",
            require_source_brief=True,
        )
        self.assertTrue(any("source_brief" in e for e in errs), f"Expected source_brief error, got: {errs}")

    def test_external_zero_duration_promise_rejected(self) -> None:
        _, _, errs = validate_basic_dag(
            self.fixtures["external_zero_duration_promise"]["nodes"],
            effort_field="baseline_effort_eng_wks",
            allow_null_effort_types={"external_dependency", "external_gate"},
            require_source_brief=True,
        )
        self.assertTrue(any("External node" in e for e in errs), f"Expected external zero error, got: {errs}")

    def test_self_dependency_rejected(self) -> None:
        _, _, errs = validate_basic_dag(
            self.fixtures["self_dependency"]["nodes"],
            effort_field="baseline_effort_eng_wks",
            require_source_brief=True,
        )
        self.assertTrue(any("self-dependency" in e for e in errs), f"Expected self-dep error, got: {errs}")

    def test_rollup_and_parent_conservation_mismatch_rejected(self) -> None:
        mutated = copy.deepcopy(load_json(R2_GRAPH))
        # Mutate WP-001 baseline effort without updating rollups or R1 parent sum
        for n in mutated["nodes"]:
            if n["id"] == "WP-001":
                n["baseline_effort_eng_wks"] = [2.25, 3.00]
                n["remaining_effort_eng_wks"] = [2.25, 3.00]
                break
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(mutated, tf)
            tmp_path = Path(tf.name)
        try:
            with self.assertRaises(ValidationError) as ctx:
                verify_refined_dag(tmp_path, R1_GRAPH)
            msg = str(ctx.exception)
            self.assertIn("Rollup mismatch", msg)
            self.assertIn("Parent R1 conservation failed", msg)
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_schedule_auditor_catches_resource_over_allocation_and_precedence_bug(self) -> None:
        node_map = {
            "A": {"id": "A", "depends_on": []},
            "B": {"id": "B", "depends_on": ["A"]},
            "EXT": {"id": "EXT", "depends_on": []},
        }
        # Deliberately overlap A and B on 1.0 human capacity AND violate A -> B precedence
        bad_sched = {
            "A": ScheduledTask("A", 0.0, 2.0, 2.0, {"human_eng": 1.0}),
            "B": ScheduledTask("B", 1.0, 3.0, 2.0, {"human_eng": 1.0}),
            "EXT": ScheduledTask("EXT", 0.0, 0.0, 0.0, {}),
        }
        errs = audit_schedule(
            bad_sched,
            node_map,
            {"human_eng": 1.0},
            expected_finite_ids={"A", "B"},
            external_ids={"EXT"},
        )
        self.assertTrue(any("Resource over-allocation" in e for e in errs), errs)
        self.assertTrue(any("Precedence violated" in e for e in errs), errs)
        self.assertTrue(any("External unknown node" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
