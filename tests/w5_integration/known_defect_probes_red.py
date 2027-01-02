"""Expected-RED defect probe recorded during RIALU-W5-INTEGRATION-001.

Intentionally NOT named test_*.py so pytest auto-collection does not silently
absorb unresolved downstream defects. Run explicitly via:
    TZ=UTC RIALU_TEST=1 pytest -v tests/w5_integration/known_defect_probes_red.py

Records DEF-W5-BACKFILL-01 (pre-identified in accepted RIALU-001-R2 §6(3) and
docs/v2/data-model.md §3.4): v2_records/schema.py::sync_legacy_backfill still
calls register_alias(..., alias_kind='legacy_slug', valid_from_utc=created_utc)
for projects that already have v2_entity_aliases legacy_slug history, causing
repeated opt-in backfill after record_project_slug_rename() to fail closed with
AliasConflictError instead of succeeding idempotently. Must be resolved before
RIALU-003/004 external rename wiring or RIALU-009 live migration.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import db as db_mod
from slugs import record_project_slug_rename
from v2_records.ids import resolve_alias


def test_probe_red_w5_01_repeated_opt_in_backfill_after_rename_should_be_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Desired invariant (currently RED): repeated init_db(include_v2=True) after rename succeeds idempotently."""
    db_path = tmp_path / "w5_probe_red_backfill.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        cur = conn.execute(
            """
            INSERT INTO projects (name, slug, status, created_at, updated_at)
            VALUES ('Synth Red Backfill', 'red-old-slug', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        pid = int(cur.lastrowid)

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        record_project_slug_rename(conn, pid, "red-new-slug", changed_at="2026-06-01T00:00:00.000Z")

    # Desired behaviour for RIALU-003/004/009: repeated opt-in backfill after rename
    # skips existing legacy_slug timelines without raising AliasConflictError
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="red-new-slug") is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="red-old-slug") is None
