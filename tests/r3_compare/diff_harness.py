"""Differential snapshot, count-semantics, edge-case, and bounded-scale harness (G2).

Runs identical public-seam scenarios in isolated subprocesses against two
candidate worktrees (Candidate I and Candidate T) without mutating either
candidate's tracked files, comparing:
1. Semantic final DB snapshots (retaining exact literal history/timestamp strings,
   normalizing only nondeterministic migration ledger timestamps where needed).
2. `sync_legacy_backfill` return count semantics across all modes.
3. Missing-both-timelines vs legitimate initial import & pre-linked `create_project`.
4. Exact SQL query counts (`set_trace_callback`) and repeated wall-clock timing
   on a bounded synthetic fixture (50 projects x 3 renames + 200 non-slug rows).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


WORKER_CODE = r"""
import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

os.environ["TZ"] = "UTC"
os.environ["RIALU_TEST"] = "1"
if hasattr(time, "tzset"):
    time.tzset()

import db as db_mod
from slugs import record_project_slug_rename, backfill_project_slug_history
from v2_records import (
    create_project,
    sync_legacy_backfill,
    deterministic_legacy_uid,
)
from v2_records.ids import resolve_alias

def snap(conn: sqlite3.Connection) -> dict:
    return {
        "projects": [
            dict(r)
            for r in conn.execute(
                "SELECT id, name, slug, status, notes, created_at, updated_at FROM projects ORDER BY id"
            ).fetchall()
        ],
        "project_slug_history": [
            dict(r)
            for r in conn.execute(
                "SELECT project_id, slug, from_ts, to_ts FROM project_slug_history ORDER BY project_id, from_ts, slug"
            ).fetchall()
        ],
        "v2_projects": [
            dict(r)
            for r in conn.execute(
                "SELECT project_uid, legacy_project_id, name, lifecycle_state, legacy_raw_status, "
                "owner_prose, version, created_at_utc, updated_at_utc FROM v2_projects ORDER BY project_uid"
            ).fetchall()
        ],
        "v2_entity_aliases": [
            dict(r)
            for r in conn.execute(
                "SELECT entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc "
                "FROM v2_entity_aliases ORDER BY entity_type, alias_kind, alias_value, valid_from_utc, entity_id"
            ).fetchall()
        ],
        "v2_deploy_links": [
            dict(r)
            for r in conn.execute(
                "SELECT deploy_link_uid, project_uid, platform, service_name, legacy_deploy_history_id, linked_at_utc "
                "FROM v2_deploy_links ORDER BY deploy_link_uid"
            ).fetchall()
        ],
    }

out = {}

with tempfile.TemporaryDirectory() as td:
    td_path = Path(td)

    # Scenario A: Standard lifecycle (initial import -> repeat -> rename x2 -> repeat + non-slug rows -> repeat)
    db_a = td_path / "scen_a.db"
    os.environ["RIALU_DB"] = str(db_a)
    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, slug, status, created_at, updated_at) "
            "VALUES (1, 'Alpha', 'alpha-v1', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO decisions (id, project_id, trigger_type, payload, created_at) "
            "VALUES ('dec-1', 1, 'review', '{}', '2026-01-02 00:00:00')"
        )
        conn.execute(
            "INSERT INTO deploy_history (id, service_name, platform, result, deployed_at) "
            "VALUES (1, 'alpha-v1', 'fly.io', 'success', '2026-01-03 00:00:00')"
        )
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        c_repeat_never_renamed = sync_legacy_backfill(conn)
        record_project_slug_rename(conn, 1, "alpha-v2", changed_at="2026-02-01T00:00:00.000Z")
        record_project_slug_rename(conn, 1, "alpha-v3", changed_at="2026-03-01T00:00:00.000Z")
        c_repeat_post_rename = sync_legacy_backfill(conn)
        snap_a = snap(conn)
    out["scenario_a"] = {
        "counts_repeat_never_renamed_with_1_decision": c_repeat_never_renamed,
        "counts_repeat_post_rename_with_1_decision": c_repeat_post_rename,
        "snapshot": snap_a,
    }

    # Scenario B: Zero non-slug rows, initial + repeat never-renamed + repeat post-rename
    db_b = td_path / "scen_b.db"
    os.environ["RIALU_DB"] = str(db_b)
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, slug, status, created_at, updated_at) "
            "VALUES (1, 'Beta', 'beta-v1', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        c_initial = sync_legacy_backfill(conn)
        c_repeat_1 = sync_legacy_backfill(conn)
        record_project_slug_rename(conn, 1, "beta-v2", changed_at="2026-02-01T00:00:00.000Z")
        c_repeat_2 = sync_legacy_backfill(conn)
        snap_b = snap(conn)
    out["scenario_b"] = {
        "counts_initial_1_project_0_nonslug": c_initial,
        "counts_repeat_never_renamed_0_nonslug": c_repeat_1,
        "counts_repeat_post_rename_0_nonslug": c_repeat_2,
        "snapshot": snap_b,
    }

    # Scenario C: Missing BOTH timelines on already-backfilled deterministic v2_projects row
    # vs legitimate initial import vs pre-linked create_project
    db_c = td_path / "scen_c.db"
    os.environ["RIALU_DB"] = str(db_c)
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, slug, status, created_at, updated_at) "
            "VALUES (1, 'Gamma', 'gamma-v1', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        sync_legacy_backfill(conn)
        uid1 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        # Wipe BOTH timelines while leaving v2_projects + legacy_project_id intact
        conn.execute("DELETE FROM project_slug_history WHERE project_id = 1")
        conn.execute("DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug'", (uid1,))
        try:
            c_both_wiped = sync_legacy_backfill(conn)
            both_wiped_outcome = {"status": "succeeded", "counts": c_both_wiped}
        except Exception as exc:
            both_wiped_outcome = {"status": "raised", "type": type(exc).__name__, "msg": str(exc)}
    out["scenario_c_both_timelines_wiped_keeping_v2_project"] = both_wiped_outcome

    # Scenario D: Pre-linked create_project AFTER backfill_project_slug_history already ran
    db_d = td_path / "scen_d.db"
    os.environ["RIALU_DB"] = str(db_d)
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, slug, status, created_at, updated_at) "
            "VALUES (1, 'Delta', 'delta-v1', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        backfill_project_slug_history(conn)
        create_project(
            conn,
            name="Delta",
            lifecycle_state="development",
            legacy_project_id=1,
            created_at_utc="2026-01-01T00:00:00.000Z",
        )
        try:
            c_d = sync_legacy_backfill(conn)
            d_outcome = {"status": "succeeded", "counts": c_d}
        except Exception as exc:
            d_outcome = {"status": "raised", "type": type(exc).__name__, "msg": str(exc)}
    out["scenario_d_prelinked_after_slug_history_seeded"] = d_outcome

    # Scenario E: Bounded scale & query cost (50 projects x 3 renames + 200 decisions, 5 repeated sync runs)
    db_e = td_path / "scen_e.db"
    os.environ["RIALU_DB"] = str(db_e)
    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        for i in range(1, 51):
            conn.execute(
                "INSERT INTO projects (id, name, slug, status, created_at, updated_at) "
                "VALUES (?, ?, ?, 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')",
                (i, f"Project {i}", f"proj-{i:03d}-v0"),
            )
        for j in range(1, 201):
            conn.execute(
                "INSERT INTO decisions (id, project_id, trigger_type, payload, created_at) "
                "VALUES (?, 1, 'review', '{}', '2026-01-02 00:00:00')",
                (f"dec-{j:04d}",),
            )
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        for i in range(1, 51):
            record_project_slug_rename(conn, i, f"proj-{i:03d}-v1", changed_at="2026-02-01T00:00:00.000Z")
            record_project_slug_rename(conn, i, f"proj-{i:03d}-v2", changed_at="2026-03-01T00:00:00.000Z")
            record_project_slug_rename(conn, i, f"proj-{i:03d}-v3", changed_at="2026-04-01T00:00:00.000Z")

    timings_ms = []
    sql_counts = []
    for _ in range(5):
        with db_mod.db() as conn:
            qcount = [0]
            def _tracer(_sql: str) -> None:
                qcount[0] += 1
            conn.set_trace_callback(_tracer)
            t0 = time.perf_counter()
            res_e = sync_legacy_backfill(conn)
            dt_ms = (time.perf_counter() - t0) * 1000.0
            conn.set_trace_callback(None)
            timings_ms.append(round(dt_ms, 3))
            sql_counts.append(qcount[0])
    with db_mod.db() as conn:
        snap_e_summary = {
            "projects": conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0],
            "project_slug_history": conn.execute("SELECT COUNT(*) FROM project_slug_history").fetchone()[0],
            "v2_projects": conn.execute("SELECT COUNT(*) FROM v2_projects").fetchone()[0],
            "v2_entity_aliases": conn.execute("SELECT COUNT(*) FROM v2_entity_aliases").fetchone()[0],
        }
    out["scenario_e_bounded_scale"] = {
        "counts": res_e,
        "sql_statements_per_run": sql_counts,
        "timings_ms": timings_ms,
        "median_ms": sorted(timings_ms)[len(timings_ms) // 2],
        "row_counts": snap_e_summary,
    }

print(json.dumps(out, sort_keys=True))
"""


def run_candidate(python_bin: str, worktree_path: str) -> dict:
    env = dict(os.environ)
    env["TZ"] = "UTC"
    env["RIALU_TEST"] = "1"
    env["PYTHONPATH"] = worktree_path
    proc = subprocess.run(
        [python_bin, "-c", WORKER_CODE],
        cwd=worktree_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def main() -> None:
    if len(sys.argv) != 4:
        print("Usage: diff_harness.py <python_bin> <iris_wt> <tulip_wt>", file=sys.stderr)
        sys.exit(2)
    py_bin, iris_wt, tulip_wt = sys.argv[1], sys.argv[2], sys.argv[3]
    res_i = run_candidate(py_bin, iris_wt)
    res_t = run_candidate(py_bin, tulip_wt)
    summary = {
        "snapshot_a_identical": res_i["scenario_a"]["snapshot"] == res_t["scenario_a"]["snapshot"],
        "snapshot_b_identical": res_i["scenario_b"]["snapshot"] == res_t["scenario_b"]["snapshot"],
        "iris": res_i,
        "tulip": res_t,
    }
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
