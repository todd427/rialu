#!/usr/bin/env python3
"""Deterministic DAG validator, critical-path calculator, and RCPSP schedule simulator
for RIALU-C003-R2 (Python 3.12 standard library only, zero external dependencies).

Separates:
  - Engineering effort (person-weeks) vs elapsed calendar duration (weeks)
  - Active engineering work vs independent review effort vs async gate waits
  - Finite internal engineering milestones vs unknown/blocked external gates
  - Unassisted human baseline (AI-0) vs explicitly bounded AI assistance (AI-B)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

EPS = 1e-9
ROUND_DIGITS = 4


def _r(val: float) -> float:
    return round(val + 0.0, ROUND_DIGITS)


class ValidationError(ValueError):
    """Raised when a DAG or schedule fails deterministic integrity checks."""


def load_json(path: str | Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_basic_dag(
    nodes: list[dict[str, Any]],
    *,
    effort_field: str = "effort_eng_wks",
    allow_null_effort_types: set[str] | None = None,
    require_source_brief: bool = False,
) -> tuple[dict[str, dict[str, Any]], list[str], list[str]]:
    """Validate IDs, acyclicity, non-negative bounds, and optional source attribution.

    Returns (node_map, topo_order, errors).
    """
    errors: list[str] = []
    node_map: dict[str, dict[str, Any]] = {}
    for idx, node in enumerate(nodes):
        nid = node.get("id")
        if not nid or not isinstance(nid, str):
            errors.append(f"Node index {idx} missing valid string id.")
            continue
        if nid in node_map:
            errors.append(f"Duplicate node id: {nid}")
            continue
        node_map[nid] = node

        if require_source_brief and not node.get("source_brief"):
            errors.append(f"Node {nid} missing source_brief attribution.")

        eff = node.get(effort_field)
        ntype = node.get("node_type", "")
        if eff is None:
            if allow_null_effort_types is not None and ntype not in allow_null_effort_types:
                errors.append(
                    f"Node {nid} ({ntype}) has null {effort_field} but is not an external_unknown node."
                )
        else:
            if (
                not isinstance(eff, list)
                or len(eff) != 2
                or not all(isinstance(v, (int, float)) for v in eff)
            ):
                errors.append(f"Node {nid} has malformed {effort_field}: {eff}")
            else:
                lo, hi = float(eff[0]), float(eff[1])
                if lo < -EPS or hi < -EPS:
                    errors.append(f"Node {nid} has negative {effort_field}: [{lo}, {hi}]")
                if lo > hi + EPS:
                    errors.append(f"Node {nid} has min > max in {effort_field}: [{lo}, {hi}]")
                if ntype in {"external_dependency", "external_gate"}:
                    errors.append(
                        f"External node {nid} must have null {effort_field} (unknown wait), not finite {eff}."
                    )

        for extra_field in ("remaining_effort_eng_wks", "review_effort_eng_wks", "gate_wait_wks"):
            if extra_field in node and node[extra_field] is not None:
                val = node[extra_field]
                if (
                    not isinstance(val, list)
                    or len(val) != 2
                    or not all(isinstance(v, (int, float)) for v in val)
                ):
                    errors.append(f"Node {nid} has malformed {extra_field}: {val}")
                else:
                    lo, hi = float(val[0]), float(val[1])
                    if lo < -EPS or hi < -EPS or lo > hi + EPS:
                        errors.append(f"Node {nid} has invalid {extra_field}: [{lo}, {hi}]")

    # Edge existence & topological sort (Kahn's algorithm)
    adj: dict[str, list[str]] = defaultdict(list)
    indeg: dict[str, int] = {nid: 0 for nid in node_map}
    for nid, node in node_map.items():
        deps = node.get("depends_on", [])
        if not isinstance(deps, list):
            errors.append(f"Node {nid} depends_on is not a list.")
            continue
        seen_deps: set[str] = set()
        for dep in deps:
            if dep not in node_map:
                errors.append(f"Node {nid} references missing dependency: {dep}")
                continue
            if dep == nid:
                errors.append(f"Node {nid} has self-dependency.")
                continue
            if dep in seen_deps:
                errors.append(f"Node {nid} has duplicate dependency edge: {dep}")
                continue
            seen_deps.add(dep)
            adj[dep].append(nid)
            indeg[nid] += 1

    q = deque(sorted([nid for nid, d in indeg.items() if d == 0]))
    topo: list[str] = []
    while q:
        u = q.popleft()
        topo.append(u)
        for v in sorted(adj[u]):
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)

    if len(topo) != len(node_map):
        cycle_nodes = sorted(set(node_map) - set(topo))
        errors.append(f"Cycle detected involving nodes: {cycle_nodes}")

    return node_map, topo, errors


def compute_longest_paths(
    node_map: dict[str, dict[str, Any]],
    topo: list[str],
    weight_fn,
    *,
    propagate_unknown: bool = False,
) -> dict[str, dict[str, Any]]:
    """Compute exact longest weighted precedence path (including all ties) to every node.

    If propagate_unknown=True, any node whose weight_fn(node) is None or that depends
    on an unknown node is marked blocked_unknown=True (never treated as 0-duration).
    """
    dist: dict[str, float | None] = {}
    preds: dict[str, list[list[str]]] = {}
    unknown_blockers: dict[str, set[str]] = {}

    for u in topo:
        node = node_map[u]
        w = weight_fn(node)
        deps = node.get("depends_on", [])

        if propagate_unknown:
            blockers: set[str] = set()
            if w is None:
                blockers.add(u)
            for d in deps:
                if unknown_blockers.get(d):
                    blockers.update(unknown_blockers[d])
            unknown_blockers[u] = blockers
            if blockers:
                dist[u] = None
                preds[u] = []
                continue

        w_val = 0.0 if w is None else float(w)
        if not deps:
            dist[u] = _r(w_val)
            preds[u] = [[u]]
        else:
            best = max(dist[d] for d in deps if dist[d] is not None)
            dist[u] = _r(best + w_val)
            paths: list[list[str]] = []
            for d in deps:
                if dist[d] is not None and abs(dist[d] - best) <= EPS:
                    for p in preds[d]:
                        paths.append(p + [u])
            preds[u] = paths

    out: dict[str, dict[str, Any]] = {}
    for u in topo:
        out[u] = {
            "length": dist[u],
            "blocked_unknown": bool(unknown_blockers.get(u)),
            "unknown_blockers": sorted(unknown_blockers.get(u, set())),
            "paths": preds[u],
        }
    return out


def compute_cpm_slack(
    node_map: dict[str, dict[str, Any]],
    topo: list[str],
    weight_fn,
    target_id: str,
) -> dict[str, dict[str, Any]]:
    """Compute earliest start/finish, latest start/finish, and total slack for all
    finite ancestors of target_id."""
    # Collect ancestors of target_id
    ancestors: set[str] = set()
    stack = [target_id]
    while stack:
        cur = stack.pop()
        if cur in ancestors:
            continue
        ancestors.add(cur)
        for d in node_map[cur].get("depends_on", []):
            stack.append(d)

    sub_topo = [u for u in topo if u in ancestors]
    es: dict[str, float] = {}
    ef: dict[str, float] = {}
    dur: dict[str, float] = {}

    for u in sub_topo:
        w = weight_fn(node_map[u])
        if w is None:
            raise ValidationError(
                f"Cannot compute finite CPM slack for target {target_id}: ancestor {u} has unknown duration."
            )
        dur[u] = float(w)
        deps = [d for d in node_map[u].get("depends_on", []) if d in ancestors]
        es[u] = max((ef[d] for d in deps), default=0.0)
        ef[u] = _r(es[u] + dur[u])

    project_len = ef[target_id]
    succs: dict[str, list[str]] = defaultdict(list)
    for u in sub_topo:
        for d in node_map[u].get("depends_on", []):
            if d in ancestors:
                succs[d].append(u)

    ls: dict[str, float] = {}
    lf: dict[str, float] = {}
    for u in reversed(sub_topo):
        if u == target_id or not succs[u]:
            lf[u] = project_len
        else:
            lf[u] = min(ls[s] for s in succs[u])
        ls[u] = _r(lf[u] - dur[u])

    result: dict[str, dict[str, Any]] = {}
    for u in sub_topo:
        slack = _r(ls[u] - es[u])
        result[u] = {
            "duration": _r(dur[u]),
            "es": _r(es[u]),
            "ef": _r(ef[u]),
            "ls": _r(ls[u]),
            "lf": _r(lf[u]),
            "slack": slack,
            "is_critical": abs(slack) <= 1e-6,
        }
    return result


def verify_original_r1(r1_path: str | Path) -> dict[str, Any]:
    """Reproduce RIALU-C003-R1 sums, longest paths (min/max + ties), and discrepancies."""
    data = load_json(r1_path)
    nodes = data["nodes"]
    node_map, topo, errors = validate_basic_dag(nodes, effort_field="effort_eng_wks")
    if errors:
        raise ValidationError(f"Original R1 DAG validation failed: {errors}")

    est_nodes = [n for n in nodes if n["effort_eng_wks"] is not None]
    unest_nodes = [n["id"] for n in nodes if n["effort_eng_wks"] is None]

    totals = {
        "node_count": len(nodes),
        "estimated_node_count": len(est_nodes),
        "unestimated_nodes": unest_nodes,
        "view_3_active_sum": [
            _r(sum(n["effort_eng_wks"][0] for n in est_nodes)),
            _r(sum(n["effort_eng_wks"][1] for n in est_nodes)),
        ],
        "shared_v2_deduction_sum": [
            _r(sum(n["effort_eng_wks"][0] for n in est_nodes if n["shared_v2_deduction"])),
            _r(sum(n["effort_eng_wks"][1] for n in est_nodes if n["shared_v2_deduction"])),
        ],
        "view_1_commercial_incremental_sum": [
            _r(sum(n["effort_eng_wks"][0] for n in est_nodes if not n["shared_v2_deduction"])),
            _r(sum(n["effort_eng_wks"][1] for n in est_nodes if not n["shared_v2_deduction"])),
        ],
    }

    # Check rollups match declared R1 rollups
    r1_v1 = data["rollups_eng_weeks"]["view_1_net_commercial_incremental"]["active_engineering"]
    r1_v3 = data["rollups_eng_weeks"]["view_3_full_integrated_programme_from_1a901f67"]["active_engineering"]
    rollup_checks = {
        "view_1_matches_json": totals["view_1_commercial_incremental_sum"] == r1_v1,
        "view_3_matches_json": totals["view_3_active_sum"] == r1_v3,
    }

    lp_min = compute_longest_paths(
        node_map, topo, lambda n: n["effort_eng_wks"][0] if n["effort_eng_wks"] else 0.0
    )
    lp_max = compute_longest_paths(
        node_map, topo, lambda n: n["effort_eng_wks"][1] if n["effort_eng_wks"] else 0.0
    )

    # Audit declared chains in R1 JSON critical_path
    declared_chain_audit: dict[str, Any] = {}
    for cname, clist in data.get("critical_path", {}).items():
        if not isinstance(clist, list):
            continue
        missing_edges = []
        for a, b in zip(clist, clist[1:]):
            if a not in node_map[b]["depends_on"]:
                missing_edges.append([a, b])
        s_min = _r(sum(node_map[x]["effort_eng_wks"][0] if node_map[x]["effort_eng_wks"] else 0.0 for x in clist))
        s_max = _r(sum(node_map[x]["effort_eng_wks"][1] if node_map[x]["effort_eng_wks"] else 0.0 for x in clist))
        declared_chain_audit[cname] = {
            "nodes": clist,
            "sum_min": s_min,
            "sum_max": s_max,
            "missing_direct_edges": missing_edges,
        }

    target = "RIALU-C005-R1-G3-G4"
    discrepancies = [
        {
            "id": "DISC-01",
            "summary": "True weighted longest path to RIALU-C005-R1-G3-G4 is [21.75, 33.0] (2 tied paths via RIALU-000-R1 and RIALU-AUDIT-001 through 001-004->005->006->007->008->009->REM-09), not prose's ~12.75-20.0.",
            "recomputed": [lp_min[target]["length"], lp_max[target]["length"]],
            "r1_prose_claimed": [12.75, 20.0],
            "delta": [_r(lp_min[target]["length"] - 12.75), _r(lp_max[target]["length"] - 20.0)],
        },
        {
            "id": "DISC-02",
            "summary": "Declared JSON primary_security_execution_chain sums to [11.25, 18.0] (not [12.75, 20.0] in prose, where RIALU-009 was written 1.0-1.5 vs 0.5-1.0 in JSON and C005-R1-G3-G4 mixed review 1.5-2.5 vs 0.5-1.0 active in JSON).",
            "json_chain_sum": [
                declared_chain_audit["primary_security_execution_chain"]["sum_min"],
                declared_chain_audit["primary_security_execution_chain"]["sum_max"],
            ],
            "r1_prose_claimed": [12.75, 20.0],
        },
        {
            "id": "DISC-03",
            "summary": "Declared JSON co_critical_ui_accessibility_chain has non-existent direct edge RIALU-006 -> RIALU-010 and prose split RIALU-001 (1.5-2.0) from bundled RIALU-001-004 (3.5-5.5).",
            "missing_direct_edges": declared_chain_audit["co_critical_ui_accessibility_chain"]["missing_direct_edges"],
        },
        {
            "id": "DISC-04",
            "summary": "Declared JSON external_beta_gating_chain lists RIALU-C002-R1-FIELDWORK -> C001-A-COUNSEL-WAVES sequentially despite no dependency edge (both are parallel external blockers with null effort).",
            "missing_direct_edges": declared_chain_audit["external_beta_gating_chain"]["missing_direct_edges"],
        },
        {
            "id": "DISC-05",
            "summary": "Coarse bundled nodes (001-004, 005, 006, 007, 008) force false serial dependencies, conflate person-week effort with calendar duration, and omit explicit unknown-wait propagation for external blockers.",
        },
    ]

    return {
        "artifact": data.get("artifact"),
        "totals": totals,
        "rollup_checks": rollup_checks,
        "recomputed_longest_paths": {
            t: {
                "min": lp_min[t]["length"],
                "max": lp_max[t]["length"],
                "min_paths": lp_min[t]["paths"],
                "max_paths": lp_max[t]["paths"],
            }
            for t in (
                "RIALU-008",
                "RIALU-009",
                "RIALU-010",
                "REM-09-COMMERCIAL-PACKAGING",
                "RIALU-C005-R1-G3-G4",
                "C005-ORIGINAL-EXTERNAL-BETA",
            )
        },
        "declared_chain_audit": declared_chain_audit,
        "discrepancies": discrepancies,
    }


def verify_refined_dag(
    refined_path: str | Path,
    original_r1_path: str | Path | None = None,
) -> dict[str, Any]:
    """Deterministically verify refined DAG integrity, parent-R1 reconciliation,
    three effort views (baseline & remaining + review), and milestone precedence paths."""
    data = load_json(refined_path)
    nodes = data["nodes"]
    node_map, topo, errors = validate_basic_dag(
        nodes,
        effort_field="baseline_effort_eng_wks",
        allow_null_effort_types={"external_dependency", "external_gate"},
        require_source_brief=True,
    )

    # Verify remaining <= baseline on every finite node
    for n in nodes:
        b = n.get("baseline_effort_eng_wks")
        rem = n.get("remaining_effort_eng_wks")
        if b is None:
            if rem is not None:
                errors.append(f"External node {n['id']} has non-null remaining_effort_eng_wks.")
        else:
            if rem is None:
                errors.append(f"Finite node {n['id']} has null remaining_effort_eng_wks.")
            else:
                if rem[0] > b[0] + EPS or rem[1] > b[1] + EPS:
                    errors.append(f"Node {n['id']} remaining effort {rem} exceeds baseline {b}.")

    # Verify rollups across View 1, View 2, View 3 (baseline, remaining, review)
    finite = [n for n in nodes if n["baseline_effort_eng_wks"] is not None]

    def _sum_pair(items: list[dict[str, Any]], field_name: str) -> list[float]:
        return [
            _r(sum(float(x[field_name][0]) for x in items)),
            _r(sum(float(x[field_name][1]) for x in items)),
        ]

    v1_nodes = [n for n in finite if not n["shared_v2_deduction"]]
    v2_nodes = [n for n in finite if n.get("in_view_2")]
    v3_nodes = finite

    computed_rollups = {
        "historical_baseline": {
            "view_1_active": _sum_pair(v1_nodes, "baseline_effort_eng_wks"),
            "view_1_review": _sum_pair(v1_nodes, "review_effort_eng_wks"),
            "view_2_active": _sum_pair(v2_nodes, "baseline_effort_eng_wks"),
            "view_2_review": _sum_pair(v2_nodes, "review_effort_eng_wks"),
            "view_3_active": _sum_pair(v3_nodes, "baseline_effort_eng_wks"),
            "view_3_review": _sum_pair(v3_nodes, "review_effort_eng_wks"),
        },
        "remaining_at_wave2": {
            "view_1_active": _sum_pair(v1_nodes, "remaining_effort_eng_wks"),
            "view_1_review": _sum_pair(v1_nodes, "review_effort_eng_wks"),
            "view_2_active": _sum_pair(v2_nodes, "remaining_effort_eng_wks"),
            "view_2_review": _sum_pair(v2_nodes, "review_effort_eng_wks"),
            "view_3_active": _sum_pair(v3_nodes, "remaining_effort_eng_wks"),
            "view_3_review": _sum_pair(v3_nodes, "review_effort_eng_wks"),
        },
    }

    declared = data["rollups_eng_weeks"]
    hb = declared["historical_baseline_from_1a901f67"]
    rem_decl = declared["remaining_effort_at_945dbd06"]

    checks = [
        ("baseline_v1_active", computed_rollups["historical_baseline"]["view_1_active"], hb["view_1_net_commercial_incremental"]["active_engineering"]),
        ("baseline_v1_review", computed_rollups["historical_baseline"]["view_1_review"], hb["view_1_net_commercial_incremental"]["independent_review_assurance"]),
        ("baseline_v2_active", computed_rollups["historical_baseline"]["view_2_active"], hb["view_2_reconciled_c001b_plus_commercial_prep"]["active_engineering"]),
        ("baseline_v2_review", computed_rollups["historical_baseline"]["view_2_review"], hb["view_2_reconciled_c001b_plus_commercial_prep"]["independent_review_assurance"]),
        ("baseline_v3_active", computed_rollups["historical_baseline"]["view_3_active"], hb["view_3_full_integrated_programme"]["active_engineering"]),
        ("baseline_v3_review", computed_rollups["historical_baseline"]["view_3_review"], hb["view_3_full_integrated_programme"]["independent_review_assurance"]),
        ("remaining_v1_active", computed_rollups["remaining_at_wave2"]["view_1_active"], rem_decl["view_1_net_commercial_incremental"]["active_engineering"]),
        ("remaining_v2_active", computed_rollups["remaining_at_wave2"]["view_2_active"], rem_decl["view_2_reconciled_c001b_plus_commercial_prep"]["active_engineering"]),
        ("remaining_v3_active", computed_rollups["remaining_at_wave2"]["view_3_active"], rem_decl["view_3_full_integrated_programme"]["active_engineering"]),
    ]
    for cname, got, exp in checks:
        if abs(got[0] - exp[0]) > 1e-6 or abs(got[1] - exp[1]) > 1e-6:
            errors.append(f"Rollup mismatch on {cname}: computed {got} != declared {exp}")

    # Cross-check exact parent-R1 node effort conservation if original R1 DAG supplied
    parent_reconciliation: dict[str, Any] = {}
    if original_r1_path is not None:
        r1_data = load_json(original_r1_path)
        r1_map = {n["id"]: n for n in r1_data["nodes"]}
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for n in nodes:
            pr = n.get("parent_r1_node")
            if pr:
                grouped[pr].append(n)
        for r1_id, r1_node in r1_map.items():
            children = grouped.get(r1_id, [])
            if not children:
                errors.append(f"Original R1 node {r1_id} has no mapped child in refined DAG.")
                continue
            if r1_node["effort_eng_wks"] is None:
                if any(c["baseline_effort_eng_wks"] is not None for c in children):
                    errors.append(f"Unestimated R1 node {r1_id} mapped to finite refined effort.")
                parent_reconciliation[r1_id] = {
                    "r1_effort": None,
                    "refined_baseline_sum": None,
                    "children": [c["id"] for c in children],
                }
            else:
                c_sum = _sum_pair(children, "baseline_effort_eng_wks")
                r_eff = r1_node["effort_eng_wks"]
                if abs(c_sum[0] - r_eff[0]) > 1e-6 or abs(c_sum[1] - r_eff[1]) > 1e-6:
                    errors.append(
                        f"Parent R1 conservation failed for {r1_id}: R1 {r_eff} != refined children sum {c_sum}"
                    )
                parent_reconciliation[r1_id] = {
                    "r1_effort": r_eff,
                    "refined_baseline_sum": c_sum,
                    "refined_remaining_sum": _sum_pair(children, "remaining_effort_eng_wks"),
                    "children": [c["id"] for c in children],
                }

    if errors:
        raise ValidationError("Refined DAG verification failed:\n  - " + "\n  - ".join(errors))

    # Compute weighted precedence paths to every key milestone (unknown-propagating!)
    def _w_active(idx: int):
        return lambda n: None if n["remaining_effort_eng_wks"] is None else float(n["remaining_effort_eng_wks"][idx])

    def _w_active_plus_gate(idx: int):
        return lambda n: (
            None
            if n["remaining_effort_eng_wks"] is None or n["gate_wait_wks"] is None
            else float(n["remaining_effort_eng_wks"][idx]) + float(n["gate_wait_wks"][idx])
        )

    lp_act_min = compute_longest_paths(node_map, topo, _w_active(0), propagate_unknown=True)
    lp_act_max = compute_longest_paths(node_map, topo, _w_active(1), propagate_unknown=True)
    lp_tot_min = compute_longest_paths(node_map, topo, _w_active_plus_gate(0), propagate_unknown=True)
    lp_tot_max = compute_longest_paths(node_map, topo, _w_active_plus_gate(1), propagate_unknown=True)

    milestones = [
        "GATE-AUDIT-001",
        "GATE-000-R1",
        "WP-C005-R1-G2",
        "GATE-C004-R1-ACCEPT",
        "GATE-TIMIRE-SEC",
        "GATE-SEC-001-REVIEW",
        "GATE-WCAG-AAA-AT",
        "GATE-008-SEC-REVIEW",
        "GATE-V2-ACCEPT",
        "WP-REM09-B",
        "GATE-C005-R1-G4",
        "GATE-C002-R2",
        "GATE-C005-EXTERNAL-BETA",
    ]
    milestone_paths = {}
    for m in milestones:
        milestone_paths[m] = {
            "active_only_min": lp_act_min[m]["length"],
            "active_only_max": lp_act_max[m]["length"],
            "active_plus_gate_min": lp_tot_min[m]["length"],
            "active_plus_gate_max": lp_tot_max[m]["length"],
            "blocked_unknown": lp_tot_min[m]["blocked_unknown"],
            "unknown_blockers": lp_tot_min[m]["unknown_blockers"],
            "critical_paths_active_plus_gate_min": [
                [x for x in p if (node_map[x]["remaining_effort_eng_wks"][0] + node_map[x]["gate_wait_wks"][0]) > 0]
                for p in lp_tot_min[m]["paths"]
            ],
            "critical_paths_active_plus_gate_max": [
                [x for x in p if (node_map[x]["remaining_effort_eng_wks"][1] + node_map[x]["gate_wait_wks"][1]) > 0]
                for p in lp_tot_max[m]["paths"]
            ],
        }

    # CPM slack table to internal beta qualification (GATE-C005-R1-G4)
    cpm_min = compute_cpm_slack(node_map, topo, _w_active_plus_gate(0), "GATE-C005-R1-G4")
    cpm_max = compute_cpm_slack(node_map, topo, _w_active_plus_gate(1), "GATE-C005-R1-G4")

    return {
        "artifact": data["artifact"],
        "node_count": len(nodes),
        "finite_node_count": len(finite),
        "external_unknown_nodes": sorted([n["id"] for n in nodes if n["baseline_effort_eng_wks"] is None]),
        "computed_rollups": computed_rollups,
        "parent_r1_reconciliation": parent_reconciliation,
        "milestone_paths": milestone_paths,
        "cpm_to_c005_r1_g4": {"min": cpm_min, "max": cpm_max},
    }


@dataclass
class ScheduledTask:
    node_id: str
    start: float
    end: float
    duration: float
    resources: dict[str, float]


def audit_schedule(
    scheduled: dict[str, ScheduledTask],
    node_map: dict[str, dict[str, Any]],
    capacities: dict[str, float],
    expected_finite_ids: set[str],
    external_ids: set[str],
) -> list[str]:
    """Independent schedule feasibility auditor: verifies precedence, zero resource
    over-allocation, zero hidden/duplicate allocations, and zero finite promises on
    external unknown tasks."""
    errors: list[str] = []

    if set(scheduled.keys()) != expected_finite_ids:
        missing = sorted(expected_finite_ids - set(scheduled.keys()))
        extra = sorted(set(scheduled.keys()) - expected_finite_ids)
        errors.append(f"Scheduled task set mismatch. Missing={missing}, Extra={extra}")

    for ext in external_ids:
        if ext in scheduled:
            errors.append(f"External unknown node {ext} illegally assigned finite schedule.")

    for nid, task in scheduled.items():
        if task.start < -EPS or task.end < task.start - EPS:
            errors.append(f"Invalid interval for {nid}: [{task.start}, {task.end}]")
        if abs((task.end - task.start) - task.duration) > 1e-5:
            errors.append(f"Duration mismatch for {nid}: {task.end - task.start} != {task.duration}")
        for dep in node_map[nid].get("depends_on", []):
            if dep in scheduled:
                if scheduled[dep].end > task.start + 1e-6:
                    errors.append(
                        f"Precedence violated: {dep} ends at {scheduled[dep].end} > {nid} starts at {task.start}"
                    )
            else:
                errors.append(f"Finite task {nid} depends on unscheduled/blocked node {dep}")

    # Sweep-line exact resource capacity verification across all interval boundaries
    points = sorted({t.start for t in scheduled.values()} | {t.end for t in scheduled.values()})
    for a, b in zip(points, points[1:]):
        if b - a <= 1e-9:
            continue
        mid = 0.5 * (a + b)
        usage: dict[str, float] = defaultdict(float)
        for task in scheduled.values():
            if task.start - 1e-9 <= mid < task.end - 1e-9:
                for rname, qty in task.resources.items():
                    usage[rname] += qty
        for rname, used in usage.items():
            cap = capacities.get(rname, 0.0)
            if used > cap + 1e-6:
                errors.append(
                    f"Resource over-allocation on '{rname}' in [{_r(a)}, {_r(b)}]: used {_r(used)} > cap {cap}"
                )

    return errors


def simulate_rcpsp(
    data: dict[str, Any],
    *,
    capacity_key: str,
    regime_key: str,
    bound: str,
    target_milestone: str = "GATE-C005-R1-G4",
    enforce_skills: bool = True,
    gate_wait_multiplier: float | None = None,
    blocked_gates: set[str] | None = None,
) -> dict[str, Any]:
    """Deterministic event-driven RCPSP list scheduler prioritized by CPM latest-start
    (criticality), strictly respecting human engineering capacity, skill caps,
    independent reviewer slots, owner gate slots, and parallel AI worktree compute slots."""
    assert bound in {"min", "max"}
    b_idx = 0 if bound == "min" else 1
    nodes = data["nodes"]
    node_map, topo, errors = validate_basic_dag(
        nodes,
        effort_field="baseline_effort_eng_wks",
        allow_null_effort_types={"external_dependency", "external_gate"},
        require_source_brief=True,
    )
    if errors:
        raise ValidationError(f"Cannot simulate invalid DAG: {errors}")

    regime = data["resource_model"]["ai_regimes"][regime_key]
    cap_profile = data["resource_model"]["capacity_profiles"][capacity_key]
    gw_mult = (
        gate_wait_multiplier
        if gate_wait_multiplier is not None
        else float(regime.get("gate_wait_multiplier", 1.0))
    )
    rev_mult = float(regime.get("review_overhead_multiplier", 1.0))
    blocked_set = set(blocked_gates or set())

    # Determine reachable finite vs blocked nodes
    blocked_propagated: set[str] = set()
    for u in topo:
        n = node_map[u]
        if (
            n["remaining_effort_eng_wks"] is None
            or u in blocked_set
            or any(d in blocked_propagated for d in n["depends_on"])
        ):
            blocked_propagated.add(u)

    if target_milestone in blocked_propagated:
        # Collect root blockers
        roots = []
        for u in topo:
            if u in blocked_propagated and (
                node_map[u]["remaining_effort_eng_wks"] is None or u in blocked_set
            ):
                # Check if u is an ancestor of target_milestone
                roots.append(u)
        return {
            "capacity": capacity_key,
            "regime": regime_key,
            "bound": bound,
            "target_milestone": target_milestone,
            "status": "BLOCKED_UNKNOWN_WAIT",
            "makespan_wks": None,
            "root_blockers": sorted(roots),
            "feasible": True,
        }

    # Build capacities dict for sweep-line auditor & scheduler
    capacities: dict[str, float] = {
        "human_eng": float(cap_profile["human_eng"]),
        "owner_gate": float(cap_profile["owner_gate"]),
        "sec_reviewer": float(cap_profile["sec_reviewer"]),
        "at_reviewer": float(cap_profile["at_reviewer"]),
        "ai_worktree_compute": float(cap_profile["ai_worktree_compute"]),
    }
    if enforce_skills:
        for sk, val in cap_profile["skill_caps"].items():
            capacities[f"skill:{sk}"] = float(val)

    # Filter to ancestors of target_milestone (all guaranteed finite & unblocked)
    target_ancestors: set[str] = set()
    st = [target_milestone]
    while st:
        cur = st.pop()
        if cur in target_ancestors:
            continue
        target_ancestors.add(cur)
        for d in node_map[cur]["depends_on"]:
            st.append(d)

    # Compute dedicated-focus effective human effort & gate duration per task
    base_human_effort: dict[str, float] = {}
    dedicated_durations: dict[str, float] = {}
    gate_durations: dict[str, float] = {}
    total_active_effort_baseline_human = 0.0
    total_effective_human_effort = 0.0
    total_review_effort = 0.0

    for nid in target_ancestors:
        n = node_map[nid]
        cat = n["ai_category"]
        alpha = float(regime["effort_compression_alpha"][cat])
        active_base = float(n["remaining_effort_eng_wks"][b_idx])
        gate_base = float(n["gate_wait_wks"][b_idx])
        rev_base = float(n["review_effort_eng_wks"][b_idx]) * rev_mult

        total_review_effort += rev_base

        if n["node_type"] == "work_package" and active_base > EPS:
            eff_h = _r(active_base * alpha)
            base_human_effort[nid] = eff_h
            dedicated_durations[nid] = eff_h
            gate_durations[nid] = 0.0
            total_active_effort_baseline_human += active_base
            total_effective_human_effort += eff_h
        elif n["node_type"] == "gate" and gate_base > EPS:
            gd = _r(gate_base * gw_mult)
            base_human_effort[nid] = 0.0
            dedicated_durations[nid] = gd
            gate_durations[nid] = gd
        else:
            base_human_effort[nid] = 0.0
            dedicated_durations[nid] = 0.0
            gate_durations[nid] = 0.0

    # Priority: CPM latest-start using dedicated-focus durations (infinite-capacity precedence floor)
    cpm_prio = compute_cpm_slack(
        node_map,
        topo,
        lambda n: dedicated_durations.get(n["id"], 0.0),
        target_milestone,
    )

    # Event-driven parallel RCPSP scheduler with conservation of human attention:
    # - Critical-path / security / manual tasks receive dedicated 1.0 human focus when available.
    # - Under AI-B, non-critical implementation_scaffold_tests tasks MAY use split attention (0.50 human)
    #   when 1.0 full focus isn't free, strictly conserving human effort with split context-switch overhead:
    #       duration = (alpha * remaining_effort * split_overhead) / attention
    scheduled: dict[str, ScheduledTask] = {}
    remaining_ids = set(target_ancestors)
    t = 0.0
    active_tasks: list[ScheduledTask] = []

    def _current_usage() -> dict[str, float]:
        u: dict[str, float] = defaultdict(float)
        for task in active_tasks:
            for rname, qty in task.resources.items():
                u[rname] += qty
        return u

    def _fits(req: dict[str, float], used: dict[str, float]) -> bool:
        for rname, qty in req.items():
            if used.get(rname, 0.0) + qty > capacities.get(rname, 0.0) + 1e-6:
                return False
        return True

    def _build_req_and_dur(nid: str, used: dict[str, float]) -> tuple[dict[str, float], float] | None:
        n = node_map[nid]
        if n["node_type"] == "gate" and gate_durations[nid] > EPS:
            rpool = n.get("reviewer_pool") or "owner_gate"
            req = {rpool: 1.0}
            return (req, gate_durations[nid]) if _fits(req, used) else None
        if n["node_type"] != "work_package" or base_human_effort[nid] <= EPS:
            return ({}, 0.0)

        cat = n["ai_category"]
        ai_slots = float(regime["ai_worktree_slots_per_active_task"]) if cat != "manual_human_at_ux_acceptance" else 0.0

        # Candidate attention allocations:
        # 1) Dedicated 1.0 human focus (always preferred for critical-path, security, manual tasks, or when free)
        # 2) Split attention (0.50 human focus + context-switch overhead) ONLY when AI-B allows splitting
        #    and task is implementation_scaffold_tests (never splitting manual AT/audit or security protocols!)
        candidates: list[tuple[float, float]] = [(1.0, 1.0)]
        if (
            regime.get("allow_split_attention")
            and cat == "implementation_scaffold_tests"
            and not cpm_prio[nid]["is_critical"]
        ):
            frac = float(regime["split_attention_fraction"])
            ov = float(regime["split_context_switch_overhead"])
            candidates.append((frac, ov))

        for att, ov in candidates:
            req: dict[str, float] = {"human_eng": att}
            if enforce_skills and n.get("skill_pool"):
                req[f"skill:{n['skill_pool']}"] = att
            if ai_slots > EPS:
                req["ai_worktree_compute"] = ai_slots
            if _fits(req, used):
                dur = _r((base_human_effort[nid] * ov) / att)
                return (req, dur)
        return None

    max_iters = len(target_ancestors) * 20 + 100
    iters = 0
    while remaining_ids:
        iters += 1
        if iters > max_iters:
            raise ValidationError(f"RCPSP scheduler stalled; remaining={sorted(remaining_ids)}")

        active_tasks = [task for task in active_tasks if task.end > t + 1e-9]

        eligible = [
            nid
            for nid in remaining_ids
            if all(d in scheduled and scheduled[d].end <= t + 1e-9 for d in node_map[nid]["depends_on"])
        ]

        # Prioritize: zero-duration milestones -> gates (by LS) -> work packages (by LS, LF, -dur, id)
        eligible.sort(
            key=lambda nid: (
                0 if dedicated_durations[nid] <= EPS else (1 if node_map[nid]["node_type"] == "gate" else 2),
                cpm_prio[nid]["ls"],
                cpm_prio[nid]["lf"],
                -dedicated_durations[nid],
                nid,
            )
        )

        used = _current_usage()
        started_any = False
        for nid in eligible:
            alloc = _build_req_and_dur(nid, used)
            if alloc is not None:
                req, dur = alloc
                task = ScheduledTask(
                    node_id=nid,
                    start=_r(t),
                    end=_r(t + dur),
                    duration=dur,
                    resources=dict(req),
                )
                scheduled[nid] = task
                remaining_ids.remove(nid)
                if dur > EPS:
                    active_tasks.append(task)
                    for rname, qty in req.items():
                        used[rname] = used.get(rname, 0.0) + qty
                started_any = True

        if not remaining_ids:
            break

        # Advance time to next completion event when no more eligible tasks can start at t
        can_start_more = any(
            all(d in scheduled and scheduled[d].end <= t + 1e-9 for d in node_map[nid]["depends_on"])
            and _build_req_and_dur(nid, used) is not None
            for nid in remaining_ids
        )
        if not started_any or not can_start_more:
            if not active_tasks:
                raise ValidationError(
                    f"Infeasible resource requirement at t={t}: no active tasks and eligible cannot fit. "
                    f"Eligible={eligible}, capacities={capacities}"
                )
            t = min(task.end for task in active_tasks)

    # Run independent feasibility auditor!
    ext_ids = {n["id"] for n in nodes if n["baseline_effort_eng_wks"] is None}
    audit_errors = audit_schedule(scheduled, node_map, capacities, target_ancestors, ext_ids)
    if audit_errors:
        raise ValidationError("Schedule feasibility audit failed:\n  - " + "\n  - ".join(audit_errors))

    makespan = _r(scheduled[target_milestone].end)

    # Verify conservation of human engineering effort: scheduled human-weeks >= effective human effort!
    scheduled_human_wks = _r(sum(task.resources.get("human_eng", 0.0) * task.duration for task in scheduled.values()))
    if scheduled_human_wks + 1e-4 < total_effective_human_effort:
        raise ValidationError(
            f"Human effort conservation violated: scheduled {scheduled_human_wks} < required {total_effective_human_effort}"
        )

    # Compute peak resource utilization & average human utilization
    points = sorted({task.start for task in scheduled.values()} | {task.end for task in scheduled.values()})
    peak_usage: dict[str, float] = defaultdict(float)
    human_busy_area = 0.0
    ai_slot_area = 0.0
    for a, b in zip(points, points[1:]):
        if b - a <= 1e-9:
            continue
        mid = 0.5 * (a + b)
        u: dict[str, float] = defaultdict(float)
        for task in scheduled.values():
            if task.start - 1e-9 <= mid < task.end - 1e-9:
                for rname, qty in task.resources.items():
                    u[rname] += qty
        for rname, qty in u.items():
            if qty > peak_usage[rname]:
                peak_usage[rname] = _r(qty)
        human_busy_area += u.get("human_eng", 0.0) * (b - a)
        ai_slot_area += u.get("ai_worktree_compute", 0.0) * (b - a)

    key_milestones_out = {}
    for m in (
        "GATE-AUDIT-001",
        "GATE-000-R1",
        "WP-C005-R1-G2",
        "GATE-C004-R1-ACCEPT",
        "GATE-TIMIRE-SEC",
        "GATE-SEC-001-REVIEW",
        "GATE-WCAG-AAA-AT",
        "GATE-008-SEC-REVIEW",
        "GATE-V2-ACCEPT",
        "WP-REM09-B",
        "GATE-C005-R1-G4",
    ):
        if m in scheduled:
            key_milestones_out[m] = scheduled[m].end

    return {
        "capacity": capacity_key,
        "regime": regime_key,
        "bound": bound,
        "enforce_skills": enforce_skills,
        "gate_wait_multiplier": gw_mult,
        "target_milestone": target_milestone,
        "status": "FEASIBLE_INTERNAL_ONLY",
        "makespan_wks": makespan,
        "precedence_floor_wks": cpm_prio[target_milestone]["ef"],
        "remaining_active_effort_eng_wks": _r(total_active_effort_baseline_human),
        "effective_human_effort_eng_wks": _r(total_effective_human_effort),
        "scheduled_human_effort_eng_wks": scheduled_human_wks,
        "independent_review_effort_eng_wks": _r(total_review_effort),
        "human_utilization_pct": _r(100.0 * human_busy_area / (makespan * capacities["human_eng"]))
        if makespan > EPS
        else 0.0,
        "avg_concurrent_ai_worktrees": _r(ai_slot_area / makespan) if makespan > EPS else 0.0,
        "peak_resource_usage": dict(peak_usage),
        "milestone_finishes_wks": key_milestones_out,
        "feasible": True,
        "task_count": len(scheduled),
    }


def run_full_matrix(
    refined_path: str | Path,
    original_r1_path: str | Path,
) -> dict[str, Any]:
    """Run complete verification + 1H/2H/3H x AI-0/AI-B/AI-B-HIGH-REV + sensitivity matrix."""
    r1_report = verify_original_r1(original_r1_path)
    r2_report = verify_refined_dag(refined_path, original_r1_path)
    data = load_json(refined_path)

    scenarios: dict[str, Any] = {}
    for cap in ("1H", "2H", "3H"):
        for reg in ("AI-0", "AI-B", "AI-B-HIGH-REV"):
            for bnd in ("min", "max"):
                key = f"{cap}_{reg}_{bnd}"
                scenarios[key] = simulate_rcpsp(
                    data,
                    capacity_key=cap,
                    regime_key=reg,
                    bound=bnd,
                    target_milestone="GATE-C005-R1-G4",
                    enforce_skills=True,
                )

    sensitivities = {
        "fungible_no_skill_caps_2H_AI0_min": simulate_rcpsp(
            data, capacity_key="2H", regime_key="AI-0", bound="min", enforce_skills=False
        ),
        "fungible_no_skill_caps_2H_AI0_max": simulate_rcpsp(
            data, capacity_key="2H", regime_key="AI-0", bound="max", enforce_skills=False
        ),
        "fungible_no_skill_caps_3H_AI0_min": simulate_rcpsp(
            data, capacity_key="3H", regime_key="AI-0", bound="min", enforce_skills=False
        ),
        "fungible_no_skill_caps_3H_AI0_max": simulate_rcpsp(
            data, capacity_key="3H", regime_key="AI-0", bound="max", enforce_skills=False
        ),
        "fungible_no_skill_caps_3H_AIB_min": simulate_rcpsp(
            data, capacity_key="3H", regime_key="AI-B", bound="min", enforce_skills=False
        ),
        "fungible_no_skill_caps_3H_AIB_max": simulate_rcpsp(
            data, capacity_key="3H", regime_key="AI-B", bound="max", enforce_skills=False
        ),
        "slow_review_2x_2H_AI0_min": simulate_rcpsp(
            data, capacity_key="2H", regime_key="AI-0", bound="min", gate_wait_multiplier=2.0
        ),
        "slow_review_2x_2H_AI0_max": simulate_rcpsp(
            data, capacity_key="2H", regime_key="AI-0", bound="max", gate_wait_multiplier=2.0
        ),
        "v2_only_under_c002_r2_hold_2H_AIB_min": simulate_rcpsp(
            data,
            capacity_key="2H",
            regime_key="AI-B",
            bound="min",
            target_milestone="GATE-V2-ACCEPT",
            blocked_gates={"GATE-REM09-AUTH"},
        ),
        "v2_only_under_c002_r2_hold_2H_AIB_max": simulate_rcpsp(
            data,
            capacity_key="2H",
            regime_key="AI-B",
            bound="max",
            target_milestone="GATE-V2-ACCEPT",
            blocked_gates={"GATE-REM09-AUTH"},
        ),
        "c005_r1_g4_under_c002_r2_hold_blocked": simulate_rcpsp(
            data,
            capacity_key="2H",
            regime_key="AI-B",
            bound="min",
            target_milestone="GATE-C005-R1-G4",
            blocked_gates={"GATE-REM09-AUTH"},
        ),
        "external_beta_always_blocked": simulate_rcpsp(
            data,
            capacity_key="3H",
            regime_key="AI-B",
            bound="min",
            target_milestone="GATE-C005-EXTERNAL-BETA",
        ),
    }

    return {
        "r1_reproduction": r1_report,
        "r2_verification": r2_report,
        "schedule_matrix": scenarios,
        "sensitivities": sensitivities,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RIALU-C003-R2 deterministic DAG & RCPSP verifier")
    parser.add_argument(
        "--original",
        default="reports/commercial/RIALU-C003-R1/dependency-graph.json",
        help="Path to original RIALU-C003-R1 dependency-graph.json",
    )
    parser.add_argument(
        "--refined",
        default="reports/commercial/RIALU-C003-R2/dependency-graph-refined.json",
        help="Path to refined RIALU-C003-R2 dependency-graph-refined.json",
    )
    parser.add_argument("--json", action="store_true", help="Emit full machine-readable JSON output")
    args = parser.parse_args(argv)

    result = run_full_matrix(args.refined, args.original)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        r1 = result["r1_reproduction"]
        r2 = result["r2_verification"]
        print("=== RIALU-C003-R1 REPRODUCTION ===")
        print(f"Nodes: {r1['totals']['node_count']} ({r1['totals']['estimated_node_count']} est)")
        print(f"View 3 active sum: {r1['totals']['view_3_active_sum']}")
        lp = r1["recomputed_longest_paths"]["RIALU-C005-R1-G3-G4"]
        print(f"Recomputed longest path to RIALU-C005-R1-G3-G4: [{lp['min']}, {lp['max']}] ({len(lp['min_paths'])} tied paths)")
        print(f"Discrepancies detected: {len(r1['discrepancies'])}")
        print("\n=== RIALU-C003-R2 REFINED VERIFICATION ===")
        print(f"Nodes: {r2['node_count']} ({r2['finite_node_count']} finite, {len(r2['external_unknown_nodes'])} external_unknown)")
        print(f"Baseline View 3: {r2['computed_rollups']['historical_baseline']['view_3_active']} + rev {r2['computed_rollups']['historical_baseline']['view_3_review']}")
        print(f"Remaining View 3: {r2['computed_rollups']['remaining_at_wave2']['view_3_active']}")
        m = r2["milestone_paths"]["GATE-C005-R1-G4"]
        print(f"Precedence floor to GATE-C005-R1-G4: active [{m['active_only_min']}, {m['active_only_max']}], active+gate [{m['active_plus_gate_min']}, {m['active_plus_gate_max']}]")
        print("\n=== RCPSP SCHEDULE MATRIX (to GATE-C005-R1-G4, internal only; NO calendar promise) ===")
        for cap in ("1H", "2H", "3H"):
            for reg in ("AI-0", "AI-B", "AI-B-HIGH-REV"):
                lo = result["schedule_matrix"][f"{cap}_{reg}_min"]
                hi = result["schedule_matrix"][f"{cap}_{reg}_max"]
                print(
                    f"  {cap} | {reg:13s} : [{lo['makespan_wks']:5.2f}, {hi['makespan_wks']:5.2f}] wks "
                    f"(prec floor [{lo['precedence_floor_wks']:5.2f}, {hi['precedence_floor_wks']:5.2f}], "
                    f"human util [{lo['human_utilization_pct']:4.1f}%, {hi['human_utilization_pct']:4.1f}%], "
                    f"avg AI streams [{lo['avg_concurrent_ai_worktrees']:.2f}, {hi['avg_concurrent_ai_worktrees']:.2f}])"
                )
        ext = result["sensitivities"]["external_beta_always_blocked"]
        print(f"\nExternal Beta (GATE-C005-EXTERNAL-BETA): {ext['status']} (blockers: {ext['root_blockers']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
