# RIALU-C005-R1 — Isolated Synthetic Acceptance Fixtures & Rehearsal Harness

**Scope:** `RIALU-C005-R1` G0–G2 synthetic preparation ONLY (**G3–G4 HELD**).  
**Epistemic Boundary:** Every test executed in G1–G2 runs strictly against **in-memory/disposable synthetic fixtures and fake interfaces** (`MODEL_SYNTHETIC` / `MOCK_HARNESS`). Passing these checks proves fixture validity, contract alignment, token math, and rehearsal scriptability — **NOT** integrated runtime assurance, production security clearance, or WCAG 2.2 AAA conformance.

## Layout

| Path | Role | Execution Status (G0–G2) |
| --- | --- | --- |
| `fixtures/personas_and_actors.json` | Synthetic personas (`PER-S1A`, `PER-S2A`, `PER-S2B`, `UX-P1`–`UX-P5`) & 11 actors (`AC-PERM-01`–`11`) | `SYNTHETIC_FIXTURE_VALIDATED` |
| `fixtures/onboarding_and_recovery.json` | J1 bootstrap checkpoints, fail-closed startup, interrupted reload, lost-device revocation, worker reconnect self-quarantine & scoped recovery | `SYNTHETIC_FIXTURE_VALIDATED` |
| `fixtures/scenarios_e2e.json` | 10 end-to-end synthetic scenarios (`SCN-01`–`SCN-10`) + `P04a`, `P06a`, `COST-001` snapshots | `SYNTHETIC_FIXTURE_VALIDATED` |
| `fixtures/palettes_wcag_aaa.json` | Five-palette (6 rendered modes) WCAG 2.2 AAA contrast tokens & per-criterion checklist (`AC-A11Y-01`–`10`) | `TOKEN_MATH_VERIFIED` / `RUNTIME_AND_MANUAL_UNVERIFIED` |
| `fixtures/hci_ux_harness_plan.json` | Stage A (Playwright+axe 180-cell matrix) & Stage B (`UX-T01`–`T08`, `RIALU-PROD-001` non-duplication) | `PLAN_VALIDATED` / `RUNTIME_NOT_RUN` |
| `fixtures/environment_matrix.json` | Supported local-first OS/Python/SQLite/browser/AT/adapter version matrix | `PROVISIONAL_G3_NOT_RUN` |
| `harness/fakes.py` | Fake clock, hash-chained audit ledger, privacy redactor, `RIALU-000-R1` (`60s`/`30s`/`900s`/`72h`/`€0`) fake authority/Timire/worker harness, 4+1 non-parity adapters, `P04a`/`P06a`/`COST-001` fakes | `SYNTHETIC_DRY_RUN_ONLY` |
| `harness/wcag_contrast.py` | WCAG 2.2 relative luminance & contrast ratio math + read-only v1 static UI baseline audit | `SYNTHETIC_DRY_RUN_ONLY` |
| `harness/disposable_db_rehearsal.py` | Disposable SQLite WAL migration, idempotent rerun, rollback, online WAL backup, proved restore & replay denial | `DISPOSABLE_DB_DRY_RUN_ONLY` |
| `harness/hci_ux_spec_runner.py` | `PROD-001` monotonic non-overlapping active-time union calculator & WCAG/Stage-B claim guards | `HARNESS_SELF_TEST_ONLY` |
| `playwright_hci_ux_spec.mjs` | Ready-to-run Stage A Playwright + `@axe-core/playwright` browser suite (guarded by `RIALU_C005_G3_APPROVED=1`) | `NOT_RUN` (G3 HELD) |
| `test_c005_r1_synthetic_rehearsal.py` | Executable `unittest` & `pytest`-compatible synthetic rehearsal suite | Runs in G1–G2 dry-run |

## Running the G1–G2 Synthetic Dry-Run (CPU-Only, Zero Live Resources)

```bash
python3 -m unittest discover -s tests/commercial/c005_r1 -p "test_*.py" -v
```

Zero production files, live databases, network endpoints, shell commands, or real credentials are accessed.
