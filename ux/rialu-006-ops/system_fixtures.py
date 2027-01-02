"""Synthetic Iris-aligned System read-model fixtures for RIALU-006-UX-003.

Covers full functional parity for all 8 existing Rialú v1 System categories:
  1. Work log (manual + [auto-git] multi-machine union + auto: git LOC + 365d commit/LOC series)
  2. Projects register (constellations, divergence/narrative staleness, started_at provenance,
     milestones, untracked GitHub repos, project census)
  3. Machines detailed telemetry (per-die CPU/temp, Lily 2 dissimilar GPUs RTX 5080 + RTX 5070 Ti
     with max-not-mean scalar, Daisy unknown sensor null != 0, Lava intermittent normal stale,
     Rose policy excluded, tmux sessions/panes, Claude/coder sessions, repo git status)
  4. Deployments (Fly.io & Railway infrastructure monitoring ONLY — Fónamh explicitly excluded)
  5. Sentinel (RFC 5737 TEST-NET synthetic IPs ONLY: 192.0.2.x, 198.51.100.x, 203.0.113.x)
  6. Budget & APIs (EUR platform costs accurately summed, Anthropic token usage, API registry,
     cost-by-project, Suim USD/hr spend rollups with over_budget flag)
  7. Mnemos (collection stats, composition, 7d activity, scoped searchable memory corpus + canary)
  8. MCP (Foxxe-MCP fleet.toml 3e69120 14-entry manifest-driven consumer contract vs legacy 6
     hard-coded routers/mcp_status.py; distinct server_id, deployment_id, evidenced Ainm client
     aliases ainm-ay/ainm3 -> single deployment, local mesh vs cloud, health vs authenticated
     probe vs version vs freshness vs unknown; zero invented live health).

All records are strictly synthetic; zero live secrets, private IPs, or production snapshots.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from fixtures_data import GENERATED_AT, RESTRICTED_CANARY_TOKEN

SYSTEM_PROVENANCE = {
    "adapter_contract": "iris-system-read-model/0.1-consumer",
    "source_mode": "synthetic_fixture_only",
    "live_backend_connected": False,
    "generated_at": GENERATED_AT,
    "authority_conferred": 0,
    "dispatch_performed": False,
    "note": (
        "Synthetic System parity fixtures matching Iris v2_portfolio_read consumer contracts "
        "and main 8ca353fc v1 surfaces. Consequential external/production actions remain held."
    ),
}


def build_commit_series_365d() -> list[dict[str, Any]]:
    """Deterministic 365-day daily commit + LOC series for global and per-project SVG charts."""
    end_date = dt.date(2027, 1, 2)
    projects = [
        ("prj-rialu", "Rialú"),
        ("prj-aire", "Aire"),
        ("prj-asm-core", "ASM Core"),
        ("prj-mini-aire", "Mini-Aire"),
        ("prj-geall", "Geall"),
        ("other", "Other"),
    ]
    series: list[dict[str, Any]] = []
    for offset in range(364, -1, -1):
        day = end_date - dt.timedelta(days=offset)
        idx = 364 - offset
        weekday = day.weekday()
        # Deterministic realistic cadence with weekend dips and active bursts
        base = 2 if weekday < 5 else 1
        burst = 3 if (idx % 11 == 0 or idx % 17 == 3) else 0
        by_project: dict[str, int] = {}
        total_commits = 0
        for p_i, (p_uid, _p_name) in enumerate(projects):
            val = ((idx + p_i * 5) % (3 + (p_i == 0)))
            if weekday >= 5 and p_i > 2:
                val = 0
            if p_i == 0 and idx > 330:
                val += 2  # Recent Wave 11/12 activity on Rialú
            if p_i == 1 and idx > 340:
                val += 1 + (idx % 2)
            c = max(0, val + (burst if p_i == (idx % 3) else 0) - (1 if base == 1 and val > 0 else 0))
            by_project[p_uid] = c
            total_commits += c
        loc_added = total_commits * (58 + (idx * 13) % 75)
        loc_deleted = total_commits * (21 + (idx * 7) % 34)
        series.append(
            {
                "date": day.isoformat(),
                "commits": total_commits,
                "loc_added": loc_added,
                "loc_deleted": loc_deleted,
                "loc_changed": loc_added + loc_deleted,
                "by_project": by_project,
            }
        )
    return series


def build_initial_worklog() -> list[dict[str, Any]]:
    """Manual, [auto-git] multi-machine union, and auto: git LOC entries."""
    return [
        {
            "entry_id": "wl-101",
            "date": "2027-01-02",
            "project_uid": "prj-rialu",
            "project_name": "Rialú",
            "session_type": "code",
            "minutes": 115,
            "loc_added": 642,
            "loc_deleted": 188,
            "source_kind": "auto_git_union",
            "machines": ["tulip", "poppy"],
            "notes": "[auto-git] 6 commits merged across tulip + poppy (union by hash; max minutes)",
            "scope": "public_fixture",
        },
        {
            "entry_id": "wl-102",
            "date": "2027-01-02",
            "project_uid": "prj-aire",
            "project_name": "Aire",
            "session_type": "research",
            "minutes": 90,
            "loc_added": 214,
            "loc_deleted": 76,
            "source_kind": "manual",
            "machines": ["iris"],
            "notes": "Evaluated 64k context KV cache scaling checkpoint and failure trace.",
            "scope": "public_fixture",
        },
        {
            "entry_id": "wl-103",
            "date": "2027-01-01",
            "project_uid": "prj-asm-core",
            "project_name": "ASM Core",
            "session_type": "debug",
            "minutes": 75,
            "loc_added": 148,
            "loc_deleted": 92,
            "source_kind": "auto_git_union",
            "machines": ["daisy"],
            "notes": "[auto-git] 3 commits — determinism comparator fix for boundary tensors",
            "scope": "public_fixture",
        },
        {
            "entry_id": "wl-104",
            "date": "2027-01-01",
            "project_uid": "prj-rialu",
            "project_name": "Rialú",
            "session_type": "design",
            "minutes": 60,
            "loc_added": 0,
            "loc_deleted": 0,
            "source_kind": "manual",
            "machines": ["tulip"],
            "notes": "Wave 12 Command console + System parity walkthrough and contrast audit.",
            "scope": "public_fixture",
        },
        {
            "entry_id": "wl-105",
            "date": "2026-12-31",
            "project_uid": "prj-mini-aire",
            "project_name": "Mini-Aire",
            "session_type": "code",
            "minutes": 85,
            "loc_added": 390,
            "loc_deleted": 110,
            "source_kind": "auto_github_loc",
            "machines": ["lily"],
            "notes": "auto: git LOC — tokenizer vocab compaction & latency harness",
            "scope": "public_fixture",
        },
        {
            "entry_id": "wl-106",
            "date": "2026-12-30",
            "project_uid": "prj-geall",
            "project_name": "Geall",
            "session_type": "deploy",
            "minutes": 45,
            "loc_added": 64,
            "loc_deleted": 18,
            "source_kind": "manual",
            "machines": ["poppy"],
            "notes": "Verified watchdog alerts and infrastructure health metrics.",
            "scope": "public_fixture",
        },
        {
            "entry_id": "wl-107",
            "date": "2026-12-29",
            "project_uid": "prj-aire-python",
            "project_name": "Aire-Python",
            "session_type": "writing",
            "minutes": 50,
            "loc_added": 120,
            "loc_deleted": 24,
            "source_kind": "manual",
            "machines": ["poppy"],
            "notes": "Documented strict type hints and wheel compatibility matrix.",
            "scope": "public_fixture",
        },
        {
            "entry_id": "wl-108",
            "date": "2026-12-28",
            "project_uid": "prj-vespera-restricted",
            "project_name": "Vespera Private Audit",
            "session_type": "research",
            "minutes": 65,
            "loc_added": 95,
            "loc_deleted": 15,
            "source_kind": "manual",
            "machines": ["daisy"],
            "notes": f"Private canary worklog entry ({RESTRICTED_CANARY_TOKEN}) — restricted scope only.",
            "scope": "restricted_owner_only",
        },
    ]


def build_initial_system_projects_meta() -> dict[str, Any]:
    """Enrichment metadata for System -> Projects (constellations, divergence, milestones, untracked)."""
    project_meta: dict[str, dict[str, Any]] = {
        "prj-rialu": {
            "constellation": "core-ops",
            "v1_status": "deployed",
            "runtime": "running",
            "health": "healthy",
            "narrative_health": "narrative-fresh",
            "commits_since_narrative": 4,
            "commits_7d": 19,
            "started_at": "2026-03-14",
            "started_at_source": "manual",
            "revisit_trigger": None,
            "repo_url": "https://github.com/todd427/rialu",
            "site_url": "https://rialu.ie",
            "notes": "Personal DevOps command centre — Wave 12 offline qualification candidate.",
            "milestones": [
                {"milestone_id": "ms-rialu-1", "title": "Wave 11 ops-preview/0.1 contract", "done": True},
                {"milestone_id": "ms-rialu-2", "title": "Two-mode Command console + System parity", "done": False},
                {"milestone_id": "ms-rialu-3", "title": "Owner 5-minute usability trial", "done": False},
            ],
        },
        "prj-aire": {
            "constellation": "ai-research",
            "v1_status": "running",
            "runtime": "running",
            "health": "healthy",
            "narrative_health": "narrative-stale",
            "commits_since_narrative": 21,
            "commits_7d": 14,
            "started_at": "2025-11-04",
            "started_at_source": "rian",
            "revisit_trigger": None,
            "repo_url": "https://github.com/todd427/aire",
            "site_url": "",
            "notes": "Core model research programme; narrative note lags recent 64k scale runs.",
            "milestones": [
                {"milestone_id": "ms-aire-1", "title": "32k context baseline parity", "done": True},
                {"milestone_id": "ms-aire-2", "title": "64k scaling OOM remediation", "done": False},
            ],
        },
        "prj-asm-core": {
            "constellation": "ai-research",
            "v1_status": "development",
            "runtime": "stopped",
            "health": "healthy",
            "narrative_health": "narrative-fresh",
            "commits_since_narrative": 6,
            "commits_7d": 9,
            "started_at": "2026-01-19",
            "started_at_source": "rian",
            "revisit_trigger": None,
            "repo_url": "https://github.com/todd427/asm-core",
            "site_url": "",
            "notes": "Deterministic kernel core and boundary comparator.",
            "milestones": [
                {"milestone_id": "ms-asm-1", "title": "Comparator invariant check", "done": True},
                {"milestone_id": "ms-asm-2", "title": "Cross-host replay pass", "done": False},
            ],
        },
        "prj-aire-python": {
            "constellation": "ai-research",
            "v1_status": "development",
            "runtime": "sleeping",
            "health": "stale-active",
            "narrative_health": "narrative-fresh",
            "commits_since_narrative": 3,
            "commits_7d": 2,
            "started_at": "2026-04-08",
            "started_at_source": "github",
            "revisit_trigger": None,
            "repo_url": "https://github.com/todd427/aire-python",
            "site_url": "",
            "notes": "Python SDK bindings — marked active with low commit activity in 30d window.",
            "milestones": [
                {"milestone_id": "ms-ap-1", "title": "PEP 561 typed wheel build", "done": True},
            ],
        },
        "prj-aire-studio": {
            "constellation": "ai-research",
            "v1_status": "paused",
            "runtime": "stopped",
            "health": "no-trigger",
            "narrative_health": "narrative-fresh",
            "commits_since_narrative": 0,
            "commits_7d": 0,
            "started_at": "2026-05-12",
            "started_at_source": "github",
            "revisit_trigger": None,
            "repo_url": "https://github.com/todd427/aire-studio",
            "site_url": "",
            "notes": "Paused notebook workbench — no revisit trigger recorded yet.",
            "milestones": [
                {"milestone_id": "ms-as-1", "title": "Record explicit revisit trigger", "done": False},
            ],
        },
        "prj-mini-aire": {
            "constellation": "ai-research",
            "v1_status": "development",
            "runtime": "running",
            "health": "healthy",
            "narrative_health": "narrative-stale",
            "commits_since_narrative": 18,
            "commits_7d": 11,
            "started_at": "2026-02-21",
            "started_at_source": "rian",
            "revisit_trigger": None,
            "repo_url": "https://github.com/todd427/mini-aire",
            "site_url": "",
            "notes": "Compact model edge benchmark — commits landed since phase summary authored.",
            "milestones": [
                {"milestone_id": "ms-ma-1", "title": "Tokenizer compaction pass", "done": True},
                {"milestone_id": "ms-ma-2", "title": "CPU quantization check", "done": False},
            ],
        },
        "prj-geall": {
            "constellation": "core-ops",
            "v1_status": "deployed",
            "runtime": "running",
            "health": "healthy",
            "narrative_health": "narrative-fresh",
            "commits_since_narrative": 2,
            "commits_7d": 5,
            "started_at": "2026-06-09",
            "started_at_source": "github",
            "revisit_trigger": None,
            "repo_url": "https://github.com/todd427/geall",
            "site_url": "https://geall.example.invalid",
            "notes": "Watchdog telemetry verification service (synthetic fixture URL).",
            "milestones": [
                {"milestone_id": "ms-ge-1", "title": "Health probe alert wiring", "done": True},
            ],
        },
        "prj-robotics-lab": {
            "constellation": "robotics",
            "v1_status": "research",
            "runtime": "stopped",
            "health": "stale-active",
            "narrative_health": "narrative-fresh",
            "commits_since_narrative": 1,
            "commits_7d": 0,
            "started_at": "2026-07-03",
            "started_at_source": "manual",
            "revisit_trigger": "trigger: after Wave 12 offline milestone",
            "repo_url": "https://github.com/todd427/robotics-sim-fixture",
            "site_url": "",
            "notes": "Kinematics testbench — synthetic placeholder.",
            "milestones": [],
        },
        "prj-vespera-restricted": {
            "constellation": "private-audit",
            "v1_status": "paused",
            "runtime": "stopped",
            "health": "no-trigger",
            "narrative_health": "narrative-fresh",
            "commits_since_narrative": 0,
            "commits_7d": 0,
            "started_at": "2026-08-18",
            "started_at_source": "manual",
            "revisit_trigger": None,
            "repo_url": "https://github.com/todd427/vespera-restricted-fixture",
            "site_url": "",
            "notes": f"Restricted owner-only project metadata ({RESTRICTED_CANARY_TOKEN}).",
            "milestones": [
                {"milestone_id": "ms-vesp-1", "title": f"Restricted milestone ({RESTRICTED_CANARY_TOKEN})", "done": False},
            ],
        },
    }

    untracked_repos = [
        {
            "repo_name": "synthetic-bench-harness",
            "full_name": "todd427/synthetic-bench-harness",
            "private": True,
            "language": "Python",
            "pushed_at": "2026-12-27T14:20:00Z",
            "description": "Synthetic untracked repo fixture awaiting optional adoption.",
            "scope": "public_fixture",
        },
        {
            "repo_name": "firstlight-icons-draft",
            "full_name": "todd427/firstlight-icons-draft",
            "private": True,
            "language": "SVG",
            "pushed_at": "2026-12-22T09:10:00Z",
            "description": "Floral machine identifier assets (fixture entry).",
            "scope": "public_fixture",
        },
    ]

    milestone_review_log = [
        {
            "reviewed_at": "2026-12-30T08:00:00Z",
            "project_name": "Rialú",
            "milestone": "Wave 11 ops-preview/0.1 contract",
            "confidence": 82,
            "action_taken": "verified_fixture_only",
            "evidence": "Fixture audit log — live GitHub auto-write held in offline preview.",
        },
        {
            "reviewed_at": "2026-12-28T08:00:00Z",
            "project_name": "ASM Core",
            "milestone": "Comparator invariant check",
            "confidence": 74,
            "action_taken": "verified_fixture_only",
            "evidence": "Matched synthetic test report ref.",
        },
    ]

    return {
        "project_meta": project_meta,
        "untracked_repos": untracked_repos,
        "milestone_review_log": milestone_review_log,
        "census": {
            "year": 2026,
            "started_in_year": 14,
            "in_production_count": 4,
            "sources": {"rian": 6, "github": 5, "manual": 3},
            "note": "Synthetic census fixture (started_at uses manual > rian > github; never created_at).",
        },
    }


def build_initial_machines_telemetry() -> dict[str, Any]:
    """Detailed per-die telemetry, tmux sessions, Claude/coder observations, and repo git status."""
    per_machine: dict[str, dict[str, Any]] = {
        "wrk-poppy": {
            "ws_connected": True,
            "uptime_s": 842100,
            "load_1m": 1.18,
            "cpu": {"load_pct": 18, "temp_c": 46},
            "ram_pct": 34,
            "disk_pct": 48,
            "gpus": [],
            "gpu_pct": None,
            "heartbeat_pace_s": 30,
            "intermittent_by_design": False,
            "processes": [
                {"name": "python3", "script": "v2_ops_preview", "pid": 4120, "uptime_s": 7200},
            ],
        },
        "wrk-tulip": {
            "ws_connected": True,
            "uptime_s": 612400,
            "load_1m": 0.92,
            "cpu": {"load_pct": 14, "temp_c": 43},
            "ram_pct": 29,
            "disk_pct": 41,
            "gpus": [],
            "gpu_pct": None,
            "heartbeat_pace_s": 30,
            "intermittent_by_design": False,
            "processes": [
                {"name": "python3", "script": "ux/rialu-006-ops/serve.py", "pid": 5218, "uptime_s": 1840},
            ],
        },
        "wrk-iris": {
            "ws_connected": True,
            "uptime_s": 1294000,
            "load_1m": 3.45,
            "cpu": {"load_pct": 42, "temp_c": 61},
            "ram_pct": 58,
            "disk_pct": 63,
            "gpus": [
                {"index": 0, "name": "RTX 5090 (fixture)", "util_pct": 71, "temp_c": 67, "vram_used_gb": 19.4, "vram_total_gb": 32.0},
            ],
            "gpu_pct": 71,
            "heartbeat_pace_s": 30,
            "intermittent_by_design": False,
            "processes": [
                {"name": "python3", "script": "aire_eval_runner.py", "pid": 8842, "uptime_s": 14400},
            ],
        },
        "wrk-lily": {
            "ws_connected": True,
            "uptime_s": 941200,
            "load_1m": 2.84,
            "cpu": {"load_pct": 31, "temp_c": 57},
            "ram_pct": 49,
            "disk_pct": 52,
            "gpus": [
                {"index": 0, "name": "RTX 5080 (fixture)", "util_pct": 88, "temp_c": 76, "vram_used_gb": 13.8, "vram_total_gb": 16.0},
                {"index": 1, "name": "RTX 5070 Ti (fixture)", "util_pct": 2, "temp_c": 39, "vram_used_gb": 0.6, "vram_total_gb": 16.0},
            ],
            "gpu_pct": 88,  # MAX across dissimilar cards (88%), NEVER mean (45%)
            "gpu_aggregation_rule": "max_across_dies_never_mean",
            "heartbeat_pace_s": 2,  # Teas 2s fast pacing because die 0 >= 75C warn threshold
            "intermittent_by_design": False,
            "processes": [
                {"name": "python3", "script": "mini_aire_quant.py", "pid": 7301, "uptime_s": 5600},
            ],
        },
        "wrk-daisy": {
            "ws_connected": True,
            "uptime_s": 2150400,
            "load_1m": 1.65,
            "cpu": {"load_pct": 26, "temp_c": None},  # Unknown sensor != 0
            "ram_pct": 52,
            "disk_pct": 59,
            "gpus": [
                {"index": 0, "name": "GPU 0 (sensor unavailable)", "util_pct": None, "temp_c": None, "vram_used_gb": None, "vram_total_gb": None},
            ],
            "gpu_pct": None,
            "heartbeat_pace_s": 30,
            "intermittent_by_design": False,
            "processes": [
                {"name": "python3", "script": "asm_comparator.py", "pid": 3109, "uptime_s": 4300},
            ],
        },
        "wrk-lava": {
            "ws_connected": False,
            "uptime_s": None,
            "load_1m": None,
            "cpu": {"load_pct": None, "temp_c": None},
            "ram_pct": None,
            "disk_pct": None,
            "gpus": [],
            "gpu_pct": None,
            "heartbeat_pace_s": None,
            "intermittent_by_design": True,
            "intermittent_note": (
                "Laptop host — intermittent by design. A stale 'last seen' status is normal and NOT an incident; do not remove."
            ),
            "processes": [],
        },
        "wrk-rose": {
            "ws_connected": False,
            "uptime_s": None,
            "load_1m": None,
            "cpu": {"load_pct": None, "temp_c": None},
            "ram_pct": None,
            "disk_pct": None,
            "gpus": [],
            "gpu_pct": None,
            "heartbeat_pace_s": None,
            "intermittent_by_design": False,
            "policy_note": "Excluded from automated scheduling and dispatch by owner policy.",
            "processes": [],
        },
    }

    tmux_sessions = [
        {
            "machine": "tulip",
            "worker_uid": "wrk-tulip",
            "session": "ux-003-preview",
            "attached": True,
            "windows": 2,
            "panes": [
                {"pane_id": "%11", "command": "python3", "size": "140x42"},
                {"pane_id": "%12", "command": "bash", "size": "140x18"},
            ],
        },
        {
            "machine": "iris",
            "worker_uid": "wrk-iris",
            "session": "aire-64k-eval",
            "attached": False,
            "windows": 1,
            "panes": [
                {"pane_id": "%21", "command": "python3", "size": "160x48"},
            ],
        },
        {
            "machine": "lily",
            "worker_uid": "wrk-lily",
            "session": "mini-aire-bench",
            "attached": False,
            "windows": 2,
            "panes": [
                {"pane_id": "%31", "command": "python3", "size": "120x36"},
                {"pane_id": "%32", "command": "nvidia-smi", "size": "120x16"},
            ],
        },
    ]

    claude_sessions = [
        {
            "machine": "iris",
            "worker_uid": "wrk-iris",
            "pane_id": "%21",
            "project": "Aire",
            "claude_state": "waiting",
            "last_lines": "[fixture observation] Waiting for owner approval before modifying eval config (raw send-keys held per REM-03 / DEF-UI-01).",
            "observed_at": "2027-01-02T11:25:00Z",
        },
        {
            "machine": "poppy",
            "worker_uid": "wrk-poppy",
            "pane_id": "%04",
            "project": "Rialú",
            "claude_state": "running",
            "last_lines": "[fixture observation] Running offline ops-preview/0.1 conformance test suite...",
            "observed_at": "2027-01-02T11:29:00Z",
        },
    ]

    repo_status = [
        {
            "machine": "tulip",
            "repo": "rialu-wt-006-ux-003",
            "branch": "research/rialu-006-ux-003",
            "dirty": False,
            "ahead": 0,
            "behind": 0,
            "last_commit": "a16c826 Clarify Ainm client alias reconciliation in Wave 12",
        },
        {
            "machine": "poppy",
            "repo": "rialu-wt-w12-integration-001",
            "branch": "integration/rialu-w12-integration-001",
            "dirty": False,
            "ahead": 1,
            "behind": 0,
            "last_commit": "db732d0 Publish RIALU-OPS-001 G3 report",
        },
        {
            "machine": "iris",
            "repo": "aire",
            "branch": "exp/kv-64k-check",
            "dirty": True,
            "ahead": 2,
            "behind": 0,
            "last_commit": "91e4c2a Add OOM guard around long-context eval",
        },
        {
            "machine": "lily",
            "repo": "mini-aire",
            "branch": "dev/tokenizer-compact",
            "dirty": False,
            "ahead": 0,
            "behind": 1,
            "last_commit": "4d01ab2 Benchmark 4-bit KV latency on dual-GPU host",
        },
        {
            "machine": "daisy",
            "repo": "asm-core",
            "branch": "main",
            "dirty": False,
            "ahead": 0,
            "behind": 0,
            "last_commit": "7c2f811 Verify comparator edge determinism",
        },
    ]

    return {
        "per_machine": per_machine,
        "tmux_sessions": tmux_sessions,
        "claude_sessions": claude_sessions,
        "repo_status": repo_status,
    }


def build_initial_deployments() -> dict[str, Any]:
    """Infrastructure deployment monitoring ONLY (Fly.io & Railway). Never Fónamh customer ops."""
    return {
        "boundary_notice": (
            "Infrastructure monitoring only (Fly.io & Railway services). Customer portals, tenant "
            "provisioning, and production release operations belong exclusively to Fónamh (separate "
            "repository and authority; zero coupling, shared DB, or production command bridge)."
        ),
        "services": [
            {
                "service_id": "dep-rialu",
                "name": "rialu",
                "platform": "fly.io",
                "region": "lhr",
                "status": "healthy",
                "runtime": "running",
                "machines": 1,
                "url": "https://rialu.ie",
                "checked_at": "2027-01-02T11:28:00Z",
                "freshness": "synthetic_fixture",
            },
            {
                "service_id": "dep-mnemos",
                "name": "mnemos",
                "platform": "fly.io",
                "region": "lhr",
                "status": "healthy",
                "runtime": "running",
                "machines": 1,
                "url": "https://mnemos.foxxelabs.ie",
                "checked_at": "2027-01-02T11:28:00Z",
                "freshness": "synthetic_fixture",
            },
            {
                "service_id": "dep-sentinel",
                "name": "sentinel-foxxelabs",
                "platform": "fly.io",
                "region": "lhr",
                "status": "healthy",
                "runtime": "running",
                "machines": 1,
                "url": "https://sentinel-foxxelabs.fly.dev",
                "checked_at": "2027-01-02T11:28:00Z",
                "freshness": "synthetic_fixture",
            },
            {
                "service_id": "dep-taisce",
                "name": "taisce",
                "platform": "fly.io",
                "region": "lhr",
                "status": "healthy",
                "runtime": "running",
                "machines": 1,
                "url": "https://taisce.irish",
                "checked_at": "2027-01-02T11:28:00Z",
                "freshness": "synthetic_fixture",
            },
            {
                "service_id": "dep-geall-worker",
                "name": "geall-watchdog",
                "platform": "railway",
                "region": "eu-west",
                "status": "stopped",
                "runtime": "sleeping",
                "machines": 0,
                "url": "https://geall.example.invalid",
                "checked_at": "2027-01-02T11:26:00Z",
                "freshness": "synthetic_fixture",
            },
        ],
        "history": [
            {
                "when": "2026-12-19T14:12:00Z",
                "service": "rialu",
                "platform": "fly.io",
                "result": "healthy",
                "commit": "8ca353f — main production-source baseline (fixture observation)",
            },
            {
                "when": "2026-12-14T10:05:00Z",
                "service": "sentinel-foxxelabs",
                "platform": "fly.io",
                "result": "healthy",
                "commit": "2b81f4e — Threat rule update (fixture observation)",
            },
        ],
        "history_provenance_note": (
            "Audit finding DEF-DB-01: v1 deploy_history currently has zero INSERT writers in main; "
            "rows above are synthetic fixture observations illustrating the target Iris read-model shape."
        ),
    }


def build_initial_sentinel() -> dict[str, Any]:
    """Synthetic threat intelligence data using RFC 5737 TEST-NET documentation IPs ONLY."""
    return {
        "stats": {
            "events_24h": 47,
            "events_7d": 312,
            "reports_sent": 9,
            "ips_blocked": 6,
            "checked_at": "2027-01-02T11:25:00Z",
        },
        "top_offenders": [
            {"ip": "192.0.2.44", "events": 19},
            {"ip": "198.51.100.17", "events": 14},
            {"ip": "203.0.113.88", "events": 9},
            {"ip": "192.0.2.109", "events": 5},
        ],
        "by_project": [
            {"project": "rialu", "events": 21},
            {"project": "mnemos", "events": 15},
            {"project": "taisce", "events": 7},
            {"project": "sentinel", "events": 4},
        ],
        "events": [
            {
                "time": "2027-01-02T11:18:12Z",
                "ip": "192.0.2.44",
                "path": "/.env",
                "method": "GET",
                "code": 403,
                "project": "rialu",
                "score": 92,
                "reported": True,
            },
            {
                "time": "2027-01-02T10:54:03Z",
                "ip": "198.51.100.17",
                "path": "/wp-login.php",
                "method": "POST",
                "code": 403,
                "project": "mnemos",
                "score": 84,
                "reported": True,
            },
            {
                "time": "2027-01-02T09:40:27Z",
                "ip": "203.0.113.88",
                "path": "/api/admin/config",
                "method": "GET",
                "code": 403,
                "project": "taisce",
                "score": 68,
                "reported": False,
            },
            {
                "time": "2027-01-02T08:15:44Z",
                "ip": "192.0.2.109",
                "path": "/xmlrpc.php",
                "method": "POST",
                "code": 403,
                "project": "rialu",
                "score": 45,
                "reported": False,
            },
            {
                "time": "2027-01-02T07:02:19Z",
                "ip": "198.51.100.91",
                "path": "/actuator/env",
                "method": "GET",
                "code": 403,
                "project": "sentinel",
                "score": 28,
                "reported": False,
            },
        ],
        "blocklist": [
            "192.0.2.44",
            "192.0.2.109",
            "198.51.100.17",
            "198.51.100.204",
            "203.0.113.88",
            "203.0.113.120",
        ],
        "admin_settings_held_note": (
            "Synthetic RFC 5737 TEST-NET IPs only. Sentinel PATCH /api/sentinel/settings is held "
            "off hosted preview per REM-03; IP lookups validate strict IP syntax per REM-08."
        ),
    }


def build_initial_budget() -> dict[str, Any]:
    """EUR platform costs (reconciled sum), Anthropic usage, API registry, and Suim USD/hr rollups."""
    platform_costs = {
        "currency": "EUR",
        "fly_eur": 34.80,
        "railway_eur": 12.40,
        "cloudflare_eur": 0.00,
        "anthropic_30d_eur": 68.50,
        "total_all_in_eur": 115.70,  # Exact reconciled sum (fixes v1 DEF-COST-08 mismatch)
        "fx_note": "Platform costs strictly EUR (fixture rate 1 USD = 0.92 EUR; COST-001 G1–G6 held).",
    }

    anthropic_usage = {
        "month_label": "2027-01 (synthetic fixture)",
        "input_tokens": 18_420_000,
        "output_tokens": 3_190_000,
        "web_searches": 142,
        "est_cost_eur": 68.50,
        "by_model": [
            {"model": "claude-opus-4-6", "input_tokens": 4_120_000, "output_tokens": 890_000, "cost_eur": 36.20},
            {"model": "claude-sonnet-4-6", "input_tokens": 11_800_000, "output_tokens": 1_950_000, "cost_eur": 27.80},
            {"model": "claude-haiku-4-5-20251001", "input_tokens": 2_500_000, "output_tokens": 350_000, "cost_eur": 4.50},
        ],
        "by_key": [
            {"key_label": "cc-dev-primary (label only)", "input_tokens": 12_100_000, "output_tokens": 2_050_000, "cost_eur": 44.10},
            {"key_label": "research-eval-box (label only)", "input_tokens": 6_320_000, "output_tokens": 1_140_000, "cost_eur": 24.40},
        ],
    }

    api_costs_by_project = [
        {"project": "Rialú", "tokens_in": 7_450_000, "tokens_out": 1_310_000, "calls": 412, "cost_eur": 28.40},
        {"project": "Aire", "tokens_in": 6_820_000, "tokens_out": 1_180_000, "calls": 308, "cost_eur": 25.10},
        {"project": "ASM Core", "tokens_in": 2_900_000, "tokens_out": 480_000, "calls": 144, "cost_eur": 10.60},
        {"project": "Unattributed", "tokens_in": 1_250_000, "tokens_out": 220_000, "calls": 61, "cost_eur": 4.40},
    ]

    suim_spend_rollups = [
        {
            "project": "Aire",
            "spend_usd_per_hr": 2.45,
            "cost_limit_hr_usd": 2.00,
            "over_budget": True,
            "window_hours": 24,
            "note": "Rialú computes over_budget flag; execution services enforce caps.",
        },
        {
            "project": "Rialú",
            "spend_usd_per_hr": 0.62,
            "cost_limit_hr_usd": 1.50,
            "over_budget": False,
            "window_hours": 24,
            "note": "Within hourly budget ceiling.",
        },
        {
            "project": "ASM Core",
            "spend_usd_per_hr": 0.35,
            "cost_limit_hr_usd": 1.50,
            "over_budget": False,
            "window_hours": 24,
            "note": "Within hourly budget ceiling.",
        },
    ]

    api_registry = [
        {"api": "Anthropic Messages", "provider": "Anthropic", "billing": "usage", "est_mo_eur": 68.50, "poll": "csv_import + suim", "status": "active"},
        {"api": "Fly.io GraphQL", "provider": "Fly.io", "billing": "postpaid", "est_mo_eur": 34.80, "poll": "poller (1h)", "status": "active"},
        {"api": "Railway GraphQL", "provider": "Railway", "billing": "usage", "est_mo_eur": 12.40, "poll": "poller (60s)", "status": "active"},
        {"api": "GitHub REST", "provider": "GitHub", "billing": "included", "est_mo_eur": 0.00, "poll": "poller (6h)", "status": "active"},
        {"api": "Cloudflare Access", "provider": "Cloudflare", "billing": "free_tier", "est_mo_eur": 0.00, "poll": "manual", "status": "active"},
    ]

    return {
        "platform_costs": platform_costs,
        "anthropic_usage": anthropic_usage,
        "api_costs_by_project": api_costs_by_project,
        "suim_spend_rollups": suim_spend_rollups,
        "api_registry": api_registry,
    }


def build_initial_mnemos() -> dict[str, Any]:
    """Synthetic Mnemos collection stats, composition, 7d activity, and scoped memory documents."""
    return {
        "stats": {
            "status": "synthetic_fixture",
            "total": 4_218,
            "date_range": "2024-02-11 → 2027-01-02",
            "undated": 84,
            "last_update": "2027-01-02T10:45:00Z",
        },
        "composition": [
            {"source": "project", "docs": 1_890, "pct": 44.8},
            {"source": "nonfiction", "docs": 1_412, "pct": 33.5},
            {"source": "personal", "docs": 916, "pct": 21.7},
        ],
        "activity_7d": [
            {"date": "2027-01-02", "chunks": 42},
            {"date": "2027-01-01", "chunks": 68},
            {"date": "2026-12-31", "chunks": 51},
            {"date": "2026-12-30", "chunks": 39},
            {"date": "2026-12-29", "chunks": 27},
            {"date": "2026-12-28", "chunks": 19},
            {"date": "2026-12-27", "chunks": 14},
        ],
        "documents": [
            {
                "doc_id": "mn-001",
                "title": "Wave 12 Command Console + System Parity Direction",
                "source": "project",
                "date": "2027-01-02",
                "snippet": "Default Command console handles ongoing work and decisions; System preserves Work log, Projects, Machines, Deployments, Sentinel, Budget & APIs, Mnemos, and MCP. Fónamh stays separate.",
                "scope": "public_fixture",
            },
            {
                "doc_id": "mn-002",
                "title": "Lily Multi-GPU Telemetry Max-Not-Mean Rule",
                "source": "project",
                "date": "2026-12-18",
                "snippet": "Lily has two dissimilar GPUs (RTX 5080 and RTX 5070 Ti). Always report per-die gpus[] and compute scalar gpu_pct as max across dies, never mean.",
                "scope": "public_fixture",
            },
            {
                "doc_id": "mn-003",
                "title": "MCP Fleet Manifest vs Hard-Coded Six Connectors",
                "source": "nonfiction",
                "date": "2027-01-01",
                "snippet": "Foxxe-MCP fleet.toml lists 14 entries compared to 6 hard-coded in routers/mcp_status.py. Ainm client aliases ainm-ay and ainm3 map to one deployment when evidenced.",
                "scope": "public_fixture",
            },
            {
                "doc_id": "mn-004",
                "title": "Personal Research Notes on Accessible High-Contrast Palettes",
                "source": "personal",
                "date": "2026-12-29",
                "snippet": "Five persistent palettes (System light/dark, Light, Dark, Paper, Contrast) keep >= 7:1 contrast and 44px touch targets across 320px narrow reflow.",
                "scope": "public_fixture",
            },
            {
                "doc_id": "mn-005",
                "title": "Vespera Private Owner Canary Memory",
                "source": "personal",
                "date": "2027-01-01",
                "snippet": f"Restricted memory entry ({RESTRICTED_CANARY_TOKEN}) — must never appear in restricted_contributor / assistant search results.",
                "scope": "restricted_owner_only",
            },
        ],
    }


def build_initial_mcp_inventory() -> dict[str, Any]:
    """Manifest-driven 14-entry MCP consumer contract fixture (Iris v2_portfolio_read shape).

    Compares legacy v1 routers/mcp_status.py (6 hard-coded entries) against the 14-entry
    Foxxe-MCP fleet.toml manifest (3e69120). Distinctly models:
      - server_id (manifest key)
      - deployment_id / deployment_label (actual deployment)
      - client_aliases (ONLY evidenced aliases: Ainm ainm-ay / ainm3 -> 1 deployment!)
      - topology (cloud vs local_mesh)
      - inventory_state, health_status, authenticated_probe_status, version, freshness, unknown
    Never invents live health or unverified external service status.
    """
    entries: list[dict[str, Any]] = [
        {
            "server_id": "rialu",
            "display_name": "Rialú",
            "deployment_id": "fly:rialu",
            "deployment_label": "rialu (Fly.io lhr)",
            "client_aliases": [],
            "alias_evidence": None,
            "topology": "cloud",
            "in_legacy_v1_router": True,
            "legacy_description_drift": "v1 router still says 'vault + projects' (vault extracted to Taisce 2026-06-03)",
            "inventory_state": "manifest_declared",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "rialu", "foxxe_mcp": "0.6.2 (source ref)", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "https://rialu.ie/mcp",
            "notes": "Self-hosted MCP connector (7 tools); live probe held offline.",
        },
        {
            "server_id": "sentinel",
            "display_name": "Sentinel",
            "deployment_id": "fly:sentinel-foxxelabs",
            "deployment_label": "sentinel-foxxelabs (Fly.io)",
            "client_aliases": [],
            "alias_evidence": None,
            "topology": "cloud",
            "in_legacy_v1_router": True,
            "legacy_description_drift": None,
            "inventory_state": "manifest_declared",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "sentinel", "foxxe_mcp": "unknown", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "https://sentinel-foxxelabs.fly.dev/mcp",
            "notes": "IP threat intelligence connector; /health is distinct from authenticated MCP probe.",
        },
        {
            "server_id": "mnemos",
            "display_name": "Mnemos",
            "deployment_id": "fly:mnemos",
            "deployment_label": "mnemos (Fly.io)",
            "client_aliases": [],
            "alias_evidence": None,
            "topology": "cloud",
            "in_legacy_v1_router": True,
            "legacy_description_drift": None,
            "inventory_state": "manifest_declared",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "mnemos", "foxxe_mcp": "unknown", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "https://mnemos.foxxelabs.ie/mcp",
            "notes": "Personal memory system MCP connector.",
        },
        {
            "server_id": "git-mcp",
            "display_name": "git-mcp",
            "deployment_id": "fly:git-mcp-foxxelabs",
            "deployment_label": "git-mcp-foxxelabs (Fly.io)",
            "client_aliases": [],
            "alias_evidence": None,
            "topology": "cloud",
            "in_legacy_v1_router": True,
            "legacy_description_drift": None,
            "inventory_state": "manifest_declared",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "git-mcp", "foxxe_mcp": "unknown", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "https://git-mcp-foxxelabs.fly.dev/mcp",
            "notes": "Git operations connector.",
        },
        {
            "server_id": "flyer",
            "display_name": "Flyer",
            "deployment_id": "fly:fly-mcp-foxxelabs",
            "deployment_label": "fly-mcp-foxxelabs (Fly.io)",
            "client_aliases": [],
            "alias_evidence": None,
            "topology": "cloud",
            "in_legacy_v1_router": True,
            "legacy_description_drift": None,
            "inventory_state": "manifest_declared",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "flyer", "foxxe_mcp": "unknown", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "https://fly-mcp-foxxelabs.fly.dev/mcp",
            "notes": "Fly.io infrastructure management connector.",
        },
        {
            "server_id": "eric",
            "display_name": "Eric",
            "deployment_id": "fly:mark-foxxelabs",
            "deployment_label": "mark-foxxelabs (Fly.io)",
            "client_aliases": [],
            "alias_evidence": None,
            "topology": "cloud",
            "in_legacy_v1_router": True,
            "legacy_description_drift": None,
            "inventory_state": "manifest_declared",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "eric", "foxxe_mcp": "unknown", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "https://mark-foxxelabs.fly.dev/mcp",
            "notes": "M. Eric Ting marketing intelligence connector.",
        },
        {
            "server_id": "taisce",
            "display_name": "Taisce",
            "deployment_id": "fly:taisce",
            "deployment_label": "taisce (Fly.io)",
            "client_aliases": [],
            "alias_evidence": None,
            "topology": "cloud",
            "in_legacy_v1_router": False,
            "legacy_description_drift": "Missing from legacy 6-entry routers/mcp_status.py",
            "inventory_state": "manifest_declared",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "taisce", "foxxe_mcp": "unknown", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "https://taisce.irish/mcp",
            "notes": "Standalone encrypted credential vault (sole source of truth for secrets).",
        },
        {
            "server_id": "timire",
            "display_name": "Timire",
            "deployment_id": "mesh:timire-local",
            "deployment_label": "Timire local mesh (Féith)",
            "client_aliases": [],
            "alias_evidence": None,
            "topology": "local_mesh",
            "in_legacy_v1_router": False,
            "legacy_description_drift": "Missing from legacy 6-entry routers/mcp_status.py (local mesh, not public cloud)",
            "inventory_state": "manifest_declared",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "timire", "foxxe_mcp": "0.5.2 (audit ref)", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "local-mesh://timire/mcp",
            "notes": "Local mesh scheduler/dispatcher MCP (10 tools); distinct from cloud Fly.io services.",
        },
        {
            "server_id": "ainm",
            "display_name": "Ainm",
            "deployment_id": "fly:ainm",
            "deployment_label": "ainm (Single deployment; evidenced client aliases below)",
            "client_aliases": [
                {"alias": "ainm-ay", "evidenced": True, "evidence_ref": "Wave 12 spec a16c826 (client connector alias, NOT a separate deployment)"},
                {"alias": "ainm3", "evidenced": True, "evidence_ref": "Wave 12 spec a16c826 (client connector alias, NOT a separate deployment)"},
            ],
            "alias_evidence": "Reconciled as 1 deployment + 2 evidenced client aliases (3 client connectors != 3 deployments).",
            "topology": "cloud",
            "in_legacy_v1_router": False,
            "legacy_description_drift": "Missing from legacy 6-entry routers/mcp_status.py; requires authenticated probe verification (421 history)",
            "inventory_state": "alias_reconciled",
            "health_status": "unknown",
            "authenticated_probe_status": "unprobed_unknown",
            "version": {"server": "ainm", "foxxe_mcp": "unknown", "sdk": "unknown"},
            "freshness": {"observed_at": None, "age_label": "Unprobed in offline preview", "stale": True},
            "endpoint_ref": "https://ainm.example.invalid/mcp (fixture consumer slot)",
            "notes": "Evidenced client aliases ainm-ay and ainm3 share one Ainm deployment; authenticated call required to verify (not /health alone).",
        },
    ]

    # Remaining 5 manifest slots from the 14-entry Foxxe-MCP fleet.toml (3e69120):
    # Iris v2_portfolio_read owns parsing fleet.toml directly; UI consumer contract renders
    # all 14 slots honestly as manifest-declared / unknown without inventing unverified names or health.
    for slot_num in range(10, 15):
        entries.append(
            {
                "server_id": f"manifest-slot-{slot_num:02d}",
                "display_name": f"Manifest entry #{slot_num} (Iris adapter slot)",
                "deployment_id": f"manifest:unreconciled-{slot_num:02d}",
                "deployment_label": "Awaiting Iris fleet.toml (3e69120) read-model binding",
                "client_aliases": [],
                "alias_evidence": None,
                "topology": "unknown",
                "in_legacy_v1_router": False,
                "legacy_description_drift": "Absent from legacy 6-entry routers/mcp_status.py",
                "inventory_state": "manifest_slot_unprobed",
                "health_status": "unknown",
                "authenticated_probe_status": "unprobed_unknown",
                "version": {"server": "unknown", "foxxe_mcp": "unknown", "sdk": "unknown"},
                "freshness": {"observed_at": None, "age_label": "Unprobed — unknown", "stale": True},
                "endpoint_ref": "unknown (populated by Iris v2_portfolio_read)",
                "notes": "Consumer contract slot ensuring UI renders all 14 manifest entries dynamically with zero invented health or status.",
            }
        )

    return {
        "manifest_source": "Foxxe-MCP fleet.toml @ 3e69120 (consumer contract fixture — Iris owns live manifest parsing)",
        "manifest_entry_count": len(entries),
        "legacy_v1_router_count": 6,
        "evidenced_deployment_count": 9,
        "evidenced_client_alias_count": 2,
        "blind_probes_performed": False,
        "entries": entries,
    }
