"""
v2_ops_preview/fixtures.py — Serializable, 100% synthetic fixture bundle for
Wave 11 operations-preview (`ops-preview/0.1`).

Includes:
- 172 synthetic projects (>= 165 required) across programmes (Aire family,
  Infra, Robotics, Other Research, plus restricted canary programme).
- Realistic Aire family (`Aire`, `ASM Core`, `Aire-Python`, `Aire Studio`,
  `Mini-Aire`) and Rialú multi-run / multi-brief structures.
- Duplicate aliases, renamed slugs, report vs registration evidence, source
  timestamp/ref/commit provenance, conflicting records, stale vs fresh index,
  partial oldest-first scan mode, and zero-coverage mode.
- Strict separation of primary/deployed host vs per-brief execution host.
- Firstlight floral workers (Daisy, Iris, Rose policy-excluded, Lava stale &
  unknown resources, Lily, Poppy, Tulip) with unknown resources as None/unknown.
- Observed sessions (unknown native IDs stay None) strictly separated from
  simulated preview sessions.
- W9 read-model bridge fixtures (P04a, ideas, research, export) including
  restricted canaries.
- ZERO credentials, ZERO real IDs, ZERO live DBs or private snapshots.
"""

from __future__ import annotations

import copy
from typing import Any

from v2_ops_preview.contracts import FIRSTLIGHT_FLOWERS

DEFAULT_AS_OF_UTC = "2027-01-01T12:00:00.000Z"

RESTRICTED_CANARY_PROGRAMME_UID = "prg_restricted_canary"
RESTRICTED_CANARY_PROJECT_UID = "prj_canary_restricted_001"
RESTRICTED_CANARY_BRIEF_UID = "brf_canary_restricted_001"
RESTRICTED_CANARY_INVESTIGATION_UID = "inv_canary_restricted_001"
RESTRICTED_CANARY_SESSION_UID = "ses_canary_restricted_001"
RESTRICTED_CANARY_TOKEN = "CANARY-RESTRICTED-OPS-PREVIEW-991"


def _build_programmes() -> list[dict[str, Any]]:
    return [
        {
            "programme_uid": "prg_aire",
            "slug": "aire",
            "name": "Aire",
            "access_classification": "public_safe",
        },
        {
            "programme_uid": "prg_infra",
            "slug": "infra",
            "name": "Infrastructure",
            "access_classification": "public_safe",
        },
        {
            "programme_uid": "prg_robotics",
            "slug": "robotics",
            "name": "Robotics",
            "access_classification": "internal",
        },
        {
            "programme_uid": "prg_research",
            "slug": "research",
            "name": "Other Research",
            "access_classification": "internal",
        },
        {
            "programme_uid": RESTRICTED_CANARY_PROGRAMME_UID,
            "slug": "restricted-canary",
            "name": f"Restricted Canary Programme ({RESTRICTED_CANARY_TOKEN})",
            "access_classification": "restricted",
        },
    ]


def _build_core_projects() -> list[dict[str, Any]]:
    """Flagship synthetic projects covering Aire family, Rialú, and key edge cases."""
    return [
        {
            "project_uid": "prj_rialu_001",
            "name": "Rialú",
            "programme_uid": "prg_infra",
            "primary_worker_uid": "wrk_tulip",
            "deployment": {
                "target": "synth_fly_edge",
                "host_uid": "wrk_tulip",
                "state": "running",  # Deployment running MUST NOT infer active brief process!
                "url": None,
            },
            "phase": "running",  # Project phase 'running' MUST NOT infer live worker execution!
            "aliases": ["rialu-v2-synth", "rialu-control-plane-demo"],
            "access_classification": "public_safe",
            "repo_hint": "synth-org/rialu-demo",
        },
        {
            "project_uid": "prj_aire_001",
            "name": "Aire",
            "programme_uid": "prg_aire",
            "primary_worker_uid": "wrk_daisy",
            "deployment": {
                "target": "synth_cluster_local",
                "host_uid": "wrk_daisy",
                "state": "development",
                "url": None,
            },
            "phase": "active_research",
            "aliases": ["aire-main-synth", "aire-core-family"],
            "access_classification": "public_safe",
            "repo_hint": "synth-org/aire-demo",
        },
        {
            "project_uid": "prj_asm_core_001",
            "name": "ASM Core",
            "programme_uid": "prg_aire",
            "primary_worker_uid": "wrk_iris",
            "deployment": None,
            "phase": "qualification",
            "aliases": ["aire-asm-legacy", "asm-core-synth"],
            "access_classification": "public_safe",
            "repo_hint": "synth-org/asm-core-demo",
        },
        {
            "project_uid": "prj_aire_python_001",
            "name": "Aire-Python",
            "programme_uid": "prg_aire",
            "primary_worker_uid": "wrk_daisy",
            "deployment": None,
            "phase": "development",
            "aliases": ["aire-py", "Aire Studio"],  # Intentional duplicate display alias!
            "access_classification": "public_safe",
            "repo_hint": "synth-org/aire-python-demo",
        },
        {
            "project_uid": "prj_aire_studio_001",
            "name": "Aire Studio",
            "programme_uid": "prg_aire",
            "primary_worker_uid": "wrk_poppy",
            "deployment": None,
            "phase": "development",
            "aliases": ["aire-studio-ui", "Aire Studio"],  # Duplicate alias disambiguated by project_uid!
            "access_classification": "public_safe",
            "repo_hint": "synth-org/aire-studio-demo",
        },
        {
            "project_uid": "prj_mini_aire_001",
            "name": "Mini-Aire",
            "programme_uid": "prg_aire",
            "primary_worker_uid": "wrk_lily",
            "deployment": None,
            "phase": "evaluation",
            "aliases": ["mini-aire-compact"],
            "access_classification": "public_safe",
            "repo_hint": "synth-org/mini-aire-demo",
        },
        {
            "project_uid": "prj_cothu_001",
            "name": "Cothú",
            "programme_uid": "prg_research",
            "primary_worker_uid": "wrk_poppy",
            "deployment": None,
            "phase": "development",
            "aliases": ["cothu-synth"],
            "access_classification": "internal",
            "repo_hint": "synth-org/cothu-demo",
        },
        {
            "project_uid": "prj_timire_001",
            "name": "Timire",
            "programme_uid": "prg_infra",
            "primary_worker_uid": "wrk_iris",
            "deployment": None,
            "phase": "specification",
            "aliases": ["timire-queue-synth"],
            "access_classification": "public_safe",
            "repo_hint": "synth-org/timire-demo",
        },
        {
            "project_uid": "prj_kinematics_001",
            "name": "Kinematics Rig",
            "programme_uid": "prg_robotics",
            "primary_worker_uid": "wrk_lily",
            "deployment": None,
            "phase": "prototype",
            "aliases": ["robo-kinematics-synth"],
            "access_classification": "internal",
            "repo_hint": "synth-org/kinematics-demo",
        },
        {
            "project_uid": RESTRICTED_CANARY_PROJECT_UID,
            "name": f"Restricted Canary Project ({RESTRICTED_CANARY_TOKEN})",
            "programme_uid": RESTRICTED_CANARY_PROGRAMME_UID,
            "primary_worker_uid": "wrk_iris",
            "deployment": {"target": "synth_private_vault", "host_uid": "wrk_iris", "state": "held", "url": None},
            "phase": "restricted_review",
            "aliases": ["canary-restricted-alias"],
            "access_classification": "restricted",
            "repo_hint": "synth-private/canary-demo",
        },
    ]


def _build_bulk_synthetic_projects(count: int = 162) -> list[dict[str, Any]]:
    """Generate 162 deterministic synthetic projects so total projects == 172 (>= 165)."""
    programmes = ("prg_aire", "prg_infra", "prg_robotics", "prg_research")
    families = ("Aire-Exp", "Infra-Mod", "Robo-Cell", "Lab-Study")
    workers = ("wrk_daisy", "wrk_iris", "wrk_lily", "wrk_poppy", "wrk_tulip")
    phases = ("development", "evaluation", "archive", "running", "specification")

    out: list[dict[str, Any]] = []
    for idx in range(1, count + 1):
        prg_idx = (idx - 1) % len(programmes)
        prg_uid = programmes[prg_idx]
        cls = "public_safe" if prg_uid in {"prg_aire", "prg_infra"} else "internal"
        proj_uid = f"prj_synth_{idx:03d}"
        out.append({
            "project_uid": proj_uid,
            "name": f"{families[prg_idx]}-{idx:03d}",
            "programme_uid": prg_uid,
            "primary_worker_uid": workers[(idx - 1) % len(workers)],
            "deployment": (
                {"target": "synth_preview_node", "host_uid": workers[(idx - 1) % len(workers)], "state": "running", "url": None}
                if idx % 7 == 0
                else None
            ),
            "phase": phases[(idx - 1) % len(phases)],
            "aliases": [f"alias-{families[prg_idx].lower()}-{idx:03d}"],
            "access_classification": cls,
            "repo_hint": f"synth-org/{families[prg_idx].lower()}-{idx:03d}",
        })
    return out


def _build_brief_registry() -> list[dict[str, Any]]:
    """Synthetic brief registrations & metadata covering all status/action classes."""
    return [
        # 1. Rialú — passing bounded integration awaiting review (execution host Poppy != primary host Tulip!)
        {
            "brief_uid": "brf_rialu_w9_001",
            "project_uid": "prj_rialu_001",
            "title": "Unified workspace offline integration",
            "registration_state": "done",
            "registration_commit": "1111111111111111111111111111111111111111",
            "registration_ref": "dev/v2.0-wave10-spec",
            "registered_at": "2026-12-31T08:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 2. Rialú — second concurrent run / authority review awaiting review
        {
            "brief_uid": "brf_rialu_r5_001",
            "project_uid": "prj_rialu_001",
            "title": "Offline authority contract review",
            "registration_state": "done",
            "registration_commit": "2222222222222222222222222222222222222222",
            "registration_ref": "dev/v2.0-rialu-000-r5-review",
            "registered_at": "2026-12-31T09:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 3. Rialú — third brief with missing report / registration only (source_mismatch & missing_evidence)
        {
            "brief_uid": "brf_rialu_missing_001",
            "project_uid": "prj_rialu_001",
            "title": "Telemetry parity verification (missing report)",
            "registration_state": "done",
            "registration_commit": "3333333333333333333333333333333333333333",
            "registration_ref": "dev/v2.0-telemetry-synth",
            "registered_at": "2026-12-31T10:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 4. Aire — adoption withheld / failed test gate (CANNOT accept_bounded!)
        {
            "brief_uid": "brf_aire_scale_001",
            "project_uid": "prj_aire_001",
            "title": "Local attention save-transfer qualification",
            "registration_state": "done",
            "registration_commit": "4444444444444444444444444444444444444444",
            "registration_ref": "exp/aire-scale-synth",
            "registered_at": "2026-12-30T14:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 5. Aire — explicitly blocked comparator (CANNOT accept_bounded!)
        {
            "brief_uid": "brf_aire_comp_001",
            "project_uid": "prj_aire_001",
            "title": "Comparator isolation harness",
            "registration_state": "blocked",
            "registration_commit": "5555555555555555555555555555555555555555",
            "registration_ref": "exp/aire-comparator-synth",
            "registered_at": "2026-12-30T15:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 6. Aire — performance pass awaiting review (with duplicate report records from two sources!)
        {
            "brief_uid": "brf_aire_edu_001",
            "project_uid": "prj_aire_001",
            "title": "Continuous education benchmark",
            "registration_state": "done",
            "registration_commit": "6666666666666666666666666666666666666666",
            "registration_ref": "exp/aire-edu-synth",
            "registered_at": "2026-12-30T16:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 7. Aire — conflicting records (registration says ready, report A says PASS, report B says FAILED)
        {
            "brief_uid": "brf_aire_conflict_001",
            "project_uid": "prj_aire_001",
            "title": "Sparse checkpoint replay (conflicting reports)",
            "registration_state": "ready",
            "registration_commit": "7777777777777777777777777777777777777777",
            "registration_ref": "exp/aire-conflict-synth",
            "registered_at": "2026-12-31T06:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 8. ASM Core — internal pass with absent worker telemetry (execution host unknown, NOT primary host Iris!)
        {
            "brief_uid": "brf_asm_core_001",
            "project_uid": "prj_asm_core_001",
            "title": "ASM Core microkernel qualification",
            "registration_state": "done",
            "registration_commit": "8888888888888888888888888888888888888888",
            "registration_ref": "exp/asm-core-synth",
            "registered_at": "2026-12-29T12:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 9. Aire-Python — active reported running session with auth expiry hold!
        {
            "brief_uid": "brf_aire_py_run_001",
            "project_uid": "prj_aire_python_001",
            "title": "Tokeniser regression sweep (auth hold)",
            "registration_state": "in-progress",
            "registration_commit": "9999999999999999999999999999999999999999",
            "registration_ref": "exp/aire-py-run-synth",
            "registered_at": "2027-01-01T09:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 10. Aire Studio — registered only, stale worker observation -> execution unknown, no action needed
        {
            "brief_uid": "brf_aire_studio_001",
            "project_uid": "prj_aire_studio_001",
            "title": "Studio canvas binding (registered)",
            "registration_state": "ready",
            "registration_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "registration_ref": "dev/aire-studio-synth",
            "registered_at": "2027-01-01T07:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 11. Mini-Aire — permission/scope hold brief
        {
            "brief_uid": "brf_mini_aire_perm_001",
            "project_uid": "prj_mini_aire_001",
            "title": "Quantised weight export (permission hold)",
            "registration_state": "in-progress",
            "registration_commit": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "registration_ref": "exp/mini-aire-perm-synth",
            "registered_at": "2027-01-01T08:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": False,
        },
        # 12. Cothú — internal ready brief with suspended session
        {
            "brief_uid": "brf_cothu_001",
            "project_uid": "prj_cothu_001",
            "title": "Cothú ingestion pipeline rehearsal",
            "registration_state": "ready",
            "registration_commit": "cccccccccccccccccccccccccccccccccccccccc",
            "registration_ref": "dev/cothu-synth",
            "registered_at": "2027-01-01T06:00:00.000Z",
            "access_classification": "internal",
            "is_archived": False,
        },
        # 13. Aire — archived historical run (appears in index view, not active attention)
        {
            "brief_uid": "brf_aire_arch_001",
            "project_uid": "prj_aire_001",
            "title": "Legacy baseline archive run",
            "registration_state": "done",
            "registration_commit": "dddddddddddddddddddddddddddddddddddddddd",
            "registration_ref": "archive/aire-baseline-synth",
            "registered_at": "2026-11-15T12:00:00.000Z",
            "access_classification": "public_safe",
            "is_archived": True,
        },
        # 14. Restricted Canary brief — visible ONLY to owner scope!
        {
            "brief_uid": RESTRICTED_CANARY_BRIEF_UID,
            "project_uid": RESTRICTED_CANARY_PROJECT_UID,
            "title": f"Restricted Canary Brief ({RESTRICTED_CANARY_TOKEN})",
            "registration_state": "done",
            "registration_commit": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
            "registration_ref": "private/canary-synth",
            "registered_at": "2027-01-01T10:00:00.000Z",
            "access_classification": "restricted",
            "is_archived": False,
        },
    ]


def _build_git_evidence_records() -> list[dict[str, Any]]:
    """Synthetic Git report & registration evidence records (including duplicates and conflicts)."""
    return [
        # Rialú W9 passing report (executed on Poppy, distinct from primary host Tulip)
        {
            "evidence_ref": "evd_rialu_w9_report",
            "brief_uid": "brf_rialu_w9_001",
            "source": "git_report_fixture",
            "ref": "integration/rialu-w9-integration-001",
            "commit": "434be95f833526407f2ec0fe7a8ddd10cf254e94",
            "report_path": "reports/v2/RIALU-W9-INTEGRATION-001/report.md",
            "observed_at": "2026-12-31T14:00:00.000Z",
            "last_checked": "2027-01-01T11:55:00.000Z",
            "classification": "report",
            "verdict": "PASS_ENGINEERING",
            "failed_gates": [],
            "execution_worker_uid": "wrk_poppy",
            "summary": "Synthetic fixture representing bounded offline integration pass.",
        },
        # Rialú R5 passing review report
        {
            "evidence_ref": "evd_rialu_r5_report",
            "brief_uid": "brf_rialu_r5_001",
            "source": "git_report_fixture",
            "ref": "dev/v2.0-rialu-000-r5-review",
            "commit": "f2342258a2629da31f3c737b74b02c583aa952c5",
            "report_path": "reports/v2/RIALU-000-R5-REVIEW/report.md",
            "observed_at": "2026-12-31T15:30:00.000Z",
            "last_checked": "2027-01-01T11:55:00.000Z",
            "classification": "report",
            "verdict": "PASS_ENGINEERING",
            "failed_gates": [],
            "execution_worker_uid": "wrk_iris",
            "summary": "Synthetic fixture representing offline authority contract review pass.",
        },
        # Rialú missing report — registration commit ONLY (unverified / missing report)
        {
            "evidence_ref": "evd_rialu_missing_reg",
            "brief_uid": "brf_rialu_missing_001",
            "source": "git_registration_fixture",
            "ref": "dev/v2.0-telemetry-synth",
            "commit": "3333333333333333333333333333333333333333",
            "report_path": None,
            "observed_at": "2026-12-31T10:00:00.000Z",
            "last_checked": "2027-01-01T11:55:00.000Z",
            "classification": "registration",
            "verdict": None,
            "failed_gates": [],
            "execution_worker_uid": None,
            "summary": "Registration commit exists but no verification report has been published.",
        },
        # Aire Scale — WITHHELD with failed test gate (MUST block accept_bounded!)
        {
            "evidence_ref": "evd_aire_scale_report",
            "brief_uid": "brf_aire_scale_001",
            "source": "git_report_fixture",
            "ref": "exp/aire-scale-synth",
            "commit": "4444444444444444444444444444444444444445",
            "report_path": "reports/aire/DEMO-SCALE/report.md",
            "observed_at": "2026-12-30T19:10:00.000Z",
            "last_checked": "2027-01-01T11:50:00.000Z",
            "classification": "report",
            "verdict": "WITHHELD",
            "failed_gates": ["G2_SAVE_TRANSFER_PARITY"],
            "execution_worker_uid": "wrk_tulip",
            "summary": "Synthetic adoption-withheld report with failed save-transfer gate.",
        },
        # Aire Comparator — BLOCKED
        {
            "evidence_ref": "evd_aire_comp_report",
            "brief_uid": "brf_aire_comp_001",
            "source": "git_report_fixture",
            "ref": "exp/aire-comparator-synth",
            "commit": "5555555555555555555555555555555555555556",
            "report_path": "reports/aire/DEMO-COMPARATOR/report.md",
            "observed_at": "2026-12-30T20:00:00.000Z",
            "last_checked": "2027-01-01T11:50:00.000Z",
            "classification": "report",
            "verdict": "BLOCKED",
            "failed_gates": ["G1_COMPARATOR_ISOLATION"],
            "execution_worker_uid": "wrk_lily",
            "summary": "Synthetic blocked comparator report; failed gate must remain intact.",
        },
        # Aire Education — PASS + exact duplicate identity from second mirror source (must deduplicate by identity!)
        {
            "evidence_ref": "evd_aire_edu_report",
            "brief_uid": "brf_aire_edu_001",
            "source": "git_report_fixture",
            "ref": "exp/aire-edu-synth",
            "commit": "6666666666666666666666666666666666666667",
            "report_path": "reports/aire/DEMO-EDUCATION/report.md",
            "observed_at": "2026-12-30T21:00:00.000Z",
            "last_checked": "2027-01-01T11:50:00.000Z",
            "classification": "report",
            "verdict": "PASS_ENGINEERING",
            "failed_gates": [],
            "execution_worker_uid": "wrk_poppy",
            "summary": "Synthetic performance pass report.",
        },
        {
            "evidence_ref": "evd_aire_edu_report_dup_mirror",
            "brief_uid": "brf_aire_edu_001",
            "source": "registry_mirror_fixture",
            "ref": "exp/aire-edu-synth",
            "commit": "6666666666666666666666666666666666666667",
            "report_path": "reports/aire/DEMO-EDUCATION/report.md",
            "observed_at": "2026-12-30T21:00:00.000Z",
            "last_checked": "2027-01-01T11:52:00.000Z",
            "classification": "report",
            "verdict": "PASS_ENGINEERING",
            "failed_gates": [],
            "execution_worker_uid": "wrk_poppy",
            "summary": "Different prose summary for the EXACT same commit+report identity (must deduplicate by identity, not text!).",
        },
        # Aire Conflict — two conflicting report commits (PASS vs FAILED) + registration mismatch
        {
            "evidence_ref": "evd_aire_conflict_a",
            "brief_uid": "brf_aire_conflict_001",
            "source": "git_report_fixture",
            "ref": "exp/aire-conflict-synth",
            "commit": "7777777777777777777777777777777777777778",
            "report_path": "reports/aire/DEMO-CONFLICT/report.md",
            "observed_at": "2026-12-31T18:00:00.000Z",
            "last_checked": "2027-01-01T11:50:00.000Z",
            "classification": "report",
            "verdict": "PASS_ENGINEERING",
            "failed_gates": [],
            "execution_worker_uid": "wrk_daisy",
            "summary": "Earlier branch report claiming PASS.",
        },
        {
            "evidence_ref": "evd_aire_conflict_b",
            "brief_uid": "brf_aire_conflict_001",
            "source": "git_report_fixture",
            "ref": "exp/aire-conflict-synth-recheck",
            "commit": "7777777777777777777777777777777777777779",
            "report_path": "reports/aire/DEMO-CONFLICT/report.md",
            "observed_at": "2027-01-01T02:00:00.000Z",
            "last_checked": "2027-01-01T11:50:00.000Z",
            "classification": "report",
            "verdict": "FAILED",
            "failed_gates": ["G2_REPLAY_DETERMINISM"],
            "execution_worker_uid": "wrk_lily",
            "summary": "Conflicting recheck report showing FAILED replay determinism.",
        },
        # ASM Core — internal pass, no execution worker known
        {
            "evidence_ref": "evd_asm_core_report",
            "brief_uid": "brf_asm_core_001",
            "source": "git_report_fixture",
            "ref": "exp/asm-core-synth",
            "commit": "8888888888888888888888888888888888888889",
            "report_path": "reports/asm/DEMO-CORE/report.md",
            "observed_at": "2026-12-29T18:00:00.000Z",
            "last_checked": "2027-01-01T11:45:00.000Z",
            "classification": "report",
            "verdict": "PASS_ENGINEERING_BOUNDED",
            "failed_gates": [],
            "execution_worker_uid": None,
            "summary": "Synthetic internal pass with unknown execution host.",
        },
        # Aire-Python — registration + worker observation showing auth_required
        {
            "evidence_ref": "evd_aire_py_reg",
            "brief_uid": "brf_aire_py_run_001",
            "source": "git_registration_fixture",
            "ref": "exp/aire-py-run-synth",
            "commit": "9999999999999999999999999999999999999999",
            "report_path": None,
            "observed_at": "2027-01-01T09:00:00.000Z",
            "last_checked": "2027-01-01T11:55:00.000Z",
            "classification": "registration",
            "verdict": None,
            "failed_gates": [],
            "execution_worker_uid": None,
            "summary": "Registered in-progress run.",
        },
        # Aire Studio — registration only
        {
            "evidence_ref": "evd_aire_studio_reg",
            "brief_uid": "brf_aire_studio_001",
            "source": "git_registration_fixture",
            "ref": "dev/aire-studio-synth",
            "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "report_path": None,
            "observed_at": "2027-01-01T07:00:00.000Z",
            "last_checked": "2027-01-01T11:55:00.000Z",
            "classification": "registration",
            "verdict": None,
            "failed_gates": [],
            "execution_worker_uid": None,
            "summary": "Registered ready brief.",
        },
        # Mini-Aire — permission hold evidence
        {
            "evidence_ref": "evd_mini_aire_perm",
            "brief_uid": "brf_mini_aire_perm_001",
            "source": "worker_observation_fixture",
            "ref": "exp/mini-aire-perm-synth",
            "commit": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "report_path": None,
            "observed_at": "2027-01-01T11:40:00.000Z",
            "last_checked": "2027-01-01T11:55:00.000Z",
            "classification": "worker",
            "verdict": None,
            "failed_gates": [],
            "permission_hold": True,
            "execution_worker_uid": "wrk_lily",
            "summary": "Synthetic worker reported permission profile escalation required (held).",
        },
        # Archive brief report
        {
            "evidence_ref": "evd_aire_arch_report",
            "brief_uid": "brf_aire_arch_001",
            "source": "git_report_fixture",
            "ref": "archive/aire-baseline-synth",
            "commit": "dddddddddddddddddddddddddddddddddddddddd",
            "report_path": "reports/aire/ARCHIVE-001/report.md",
            "observed_at": "2026-11-16T10:00:00.000Z",
            "last_checked": "2027-01-01T11:00:00.000Z",
            "classification": "report",
            "verdict": "PASS_ENGINEERING",
            "failed_gates": [],
            "execution_worker_uid": "wrk_poppy",
            "summary": "Historical archived run.",
        },
        # Restricted canary report
        {
            "evidence_ref": "evd_canary_restricted_report",
            "brief_uid": RESTRICTED_CANARY_BRIEF_UID,
            "source": "git_report_fixture",
            "ref": "private/canary-synth",
            "commit": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
            "report_path": "reports/private/CANARY-001/report.md",
            "observed_at": "2027-01-01T10:30:00.000Z",
            "last_checked": "2027-01-01T11:55:00.000Z",
            "classification": "report",
            "verdict": "PASS_ENGINEERING",
            "failed_gates": [],
            "execution_worker_uid": "wrk_iris",
            "summary": f"Restricted canary report ({RESTRICTED_CANARY_TOKEN}).",
        },
    ]


def _build_worker_observations() -> list[dict[str, Any]]:
    """Synthetic worker execution observations (distinct from Git & primary host)."""
    return [
        # Fresh observation: Aire-Python running on Daisy, auth expired
        {
            "observation_uid": "obs_aire_py_001",
            "brief_uid": "brf_aire_py_run_001",
            "worker_uid": "wrk_daisy",
            "state": "reported_running",
            "auth_state": "expired",
            "observed_at": "2027-01-01T11:58:00.000Z",
            "stale_after_seconds": 300,
            "source": "worker_heartbeat_fixture",
        },
        # Stale observation on Lava for Aire Studio -> MUST reconcile to 'unknown'!
        {
            "observation_uid": "obs_aire_studio_stale",
            "brief_uid": "brf_aire_studio_001",
            "worker_uid": "wrk_lava",
            "state": "reported_running",
            "auth_state": "unknown",
            "observed_at": "2027-01-01T08:00:00.000Z",  # 4 hours stale!
            "stale_after_seconds": 300,
            "source": "worker_heartbeat_fixture",
        },
        # Fresh observation: Mini-Aire paused on permission hold on Lily
        {
            "observation_uid": "obs_mini_aire_perm",
            "brief_uid": "brf_mini_aire_perm_001",
            "worker_uid": "wrk_lily",
            "state": "paused",
            "auth_state": "verified_demo",
            "permission_hold": True,
            "observed_at": "2027-01-01T11:57:00.000Z",
            "stale_after_seconds": 300,
            "source": "worker_heartbeat_fixture",
        },
        # Fresh exited observation for Rialú W9 on Poppy
        {
            "observation_uid": "obs_rialu_w9_exited",
            "brief_uid": "brf_rialu_w9_001",
            "worker_uid": "wrk_poppy",
            "state": "exited",
            "auth_state": "verified_demo",
            "observed_at": "2027-01-01T11:59:00.000Z",
            "stale_after_seconds": 300,
            "source": "worker_heartbeat_fixture",
        },
    ]


def _build_workers() -> list[dict[str, Any]]:
    """Firstlight floral workers with freshness, unknown-not-zero resources,
    coder capability matrices, Rose policy exclusion, and stale Lava unknown."""
    worker_telemetry: dict[str, dict[str, Any]] = {
        "wrk_daisy": {
            "freshness": "fresh",
            "observed_at": "2027-01-01T11:59:10.000Z",
            "resources": {
                "cpu_free_cores": 12.0,
                "ram_free_gb": 48.0,
                "gpu_free_count": 1,
                "thermal_state": "nominal",
                "reservations_count": 1,
            },
            "coder_auth": {
                "agy": {"auth_status": "verified_demo", "account_ref": "acct_synth_daisy_agy", "installed_version": "unknown"},
                "codex": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
                "claude": {"auth_status": "expired", "account_ref": "acct_synth_daisy_claude", "installed_version": "unknown"},
                "mcode": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
            },
        },
        "wrk_iris": {
            "freshness": "fresh",
            "observed_at": "2027-01-01T11:59:20.000Z",
            "resources": {
                "cpu_free_cores": 18.0,
                "ram_free_gb": 96.0,
                "gpu_free_count": 2,
                "thermal_state": "nominal",
                "reservations_count": 0,
            },
            "coder_auth": {
                "agy": {"auth_status": "verified_demo", "account_ref": "acct_synth_iris_agy", "installed_version": "unknown"},
                "codex": {"auth_status": "verified_demo", "account_ref": "acct_synth_iris_codex", "installed_version": "unknown"},
                "claude": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
                "mcode": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
            },
        },
        "wrk_rose": {
            "freshness": "fresh",
            "observed_at": "2027-01-01T11:59:00.000Z",
            "resources": {
                "cpu_free_cores": 20.0,
                "ram_free_gb": 64.0,
                "gpu_free_count": None,
                "thermal_state": "nominal",
                "reservations_count": 0,
            },
            "coder_auth": {
                "agy": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
                "codex": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
                "claude": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
                "mcode": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
            },
        },
        "wrk_lava": {
            "freshness": "stale",
            "observed_at": "2027-01-01T07:30:00.000Z",
            # Stale Lava MUST report unknown / None, NEVER 0!
            "resources": {
                "cpu_free_cores": None,
                "ram_free_gb": None,
                "gpu_free_count": None,
                "thermal_state": "unknown",
                "reservations_count": None,
            },
            "coder_auth": {
                "agy": {"auth_status": "unknown", "account_ref": None, "installed_version": "unknown"},
                "codex": {"auth_status": "unknown", "account_ref": None, "installed_version": "unknown"},
                "claude": {"auth_status": "unknown", "account_ref": None, "installed_version": "unknown"},
                "mcode": {"auth_status": "unknown", "account_ref": None, "installed_version": "unknown"},
            },
        },
        "wrk_lily": {
            "freshness": "fresh",
            "observed_at": "2027-01-01T11:58:45.000Z",
            "resources": {
                "cpu_free_cores": 14.0,
                "ram_free_gb": 60.0,
                "gpu_free_count": 1,
                "thermal_state": "nominal",
                "reservations_count": 1,
            },
            "coder_auth": {
                "agy": {"auth_status": "verified_demo", "account_ref": "acct_synth_lily_agy", "installed_version": "unknown"},
                "codex": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
                "claude": {"auth_status": "verified_demo", "account_ref": "acct_synth_lily_claude", "installed_version": "unknown"},
                "mcode": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
            },
        },
        "wrk_poppy": {
            "freshness": "fresh",
            "observed_at": "2027-01-01T11:59:30.000Z",
            "resources": {
                "cpu_free_cores": 20.0,
                "ram_free_gb": 58.0,
                "gpu_free_count": None,  # CPU-only, unknown/not-present rather than fabricated GPU count
                "thermal_state": "nominal",
                "reservations_count": 0,
            },
            "coder_auth": {
                "agy": {"auth_status": "verified_demo", "account_ref": "acct_synth_poppy_agy", "installed_version": "unknown"},
                "codex": {"auth_status": "verified_demo", "account_ref": "acct_synth_poppy_codex", "installed_version": "unknown"},
                "claude": {"auth_status": "verified_demo", "account_ref": "acct_synth_poppy_claude", "installed_version": "unknown"},
                "mcode": {"auth_status": "verified_demo", "account_ref": "acct_synth_poppy_mcode", "installed_version": "unknown"},
            },
        },
        "wrk_tulip": {
            "freshness": "fresh",
            "observed_at": "2027-01-01T11:59:05.000Z",
            "resources": {
                "cpu_free_cores": 10.0,
                "ram_free_gb": 36.0,
                "gpu_free_count": 1,
                "thermal_state": "nominal",
                "reservations_count": 0,
            },
            "coder_auth": {
                "agy": {"auth_status": "verified_demo", "account_ref": "acct_synth_tulip_agy", "installed_version": "unknown"},
                "codex": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
                "claude": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
                "mcode": {"auth_status": "not_verified", "account_ref": None, "installed_version": "unknown"},
            },
        },
    }

    workers: list[dict[str, Any]] = []
    for base in FIRSTLIGHT_FLOWERS:
        uid = base["worker_uid"]
        tel = worker_telemetry[uid]
        excluded = bool(base["policy_excluded"])
        fresh = tel["freshness"] == "fresh"

        reasons_for: list[str] = []
        reasons_against: list[str] = []
        if excluded:
            reasons_against.append("Excluded by default owner workload policy (Rose).")
        elif not fresh:
            reasons_against.append("Telemetry heartbeat is stale; capacity and auth state are unknown.")
        else:
            reasons_for.append(f"Fresh synthetic telemetry observed at {tel['observed_at']}.")
            reasons_for.append("Not excluded by default workload policy.")
            reasons_against.append("Quota and real CLI qualification remain unknown until verified.")

        workers.append({
            "worker_uid": uid,
            "name": base["name"],
            "slug": base["slug"],
            "flower": base["flower"],
            "floral_identity": f"{base['flower']} {base['name']}",
            "policy_excluded": excluded,
            "freshness": tel["freshness"],
            "observed_at": tel["observed_at"],
            "resources": copy.deepcopy(tel["resources"]),
            "quota_status": "unknown",
            "quota_inferred_from_cpu_load": False,
            "coder_matrix": {
                coder: {
                    "coder": coder,
                    "installed_version": meta["installed_version"],
                    "local_qualification": "unqualified_fixture_only",
                    "auth_status": meta["auth_status"],
                    "account_ref": meta["account_ref"],
                    "headless_native_resume_qualified": coder != "mcode",
                }
                for coder, meta in tel["coder_auth"].items()
            },
            "recommendation": {
                "eligible": (not excluded) and fresh,
                "recommended": uid == "wrk_poppy",
                "why": reasons_for,
                "why_not": reasons_against,
                "reservation_implied": False,
                "advisory_only": True,
            },
        })
    return workers


def _build_sessions() -> list[dict[str, Any]]:
    """Observed vs simulated sessions (never mixing simulated native IDs into real list)."""
    return [
        # Observed session 1: real-equivalent observation with UNKNOWN native_session_ref!
        {
            "session_uid": "ses_obs_aire_py_001",
            "is_simulated": False,
            "brief_uid": "brf_aire_py_run_001",
            "project_uid": "prj_aire_python_001",
            "programme_uid": "prg_aire",
            "worker_uid": "wrk_daisy",
            "coder": "claude",
            "model": "unknown",
            "native_session_ref": None,  # Unknown unless qualified evidence!
            "worktree_ref": "wt_synth_aire_py_01",
            "worktree_generation": 1,
            "state": "auth_required",
            "revision": 1,
            "observed_at": "2027-01-01T11:58:00.000Z",
            "source": "worker_observation_fixture",
            "capabilities": ["observe_only", "handoff"],
            "auth_state": "expired",
            "access_classification": "public_safe",
        },
        # Observed session 2: real-equivalent observation with qualified native_session_ref
        {
            "session_uid": "ses_obs_mini_aire_001",
            "is_simulated": False,
            "brief_uid": "brf_mini_aire_perm_001",
            "project_uid": "prj_mini_aire_001",
            "programme_uid": "prg_aire",
            "worker_uid": "wrk_lily",
            "coder": "agy",
            "model": "synth-model-a",
            "native_session_ref": "qual-agy-conv-mini-001",
            "worktree_ref": "wt_synth_mini_aire_01",
            "worktree_generation": 2,
            "state": "paused",
            "revision": 1,
            "observed_at": "2027-01-01T11:57:00.000Z",
            "source": "worker_observation_qualified_fixture",
            "capabilities": ["resume", "queue_followup", "pause_at_checkpoint", "cancel", "handoff"],
            "auth_state": "verified_demo",
            "access_classification": "public_safe",
        },
        # Simulated preview session 1: Cothú on Poppy with AGY (resumable in preview)
        {
            "session_uid": "ses_demo_cothu_001",
            "is_simulated": True,
            "brief_uid": "brf_cothu_001",
            "project_uid": "prj_cothu_001",
            "programme_uid": "prg_research",
            "worker_uid": "wrk_poppy",
            "coder": "agy",
            "model": "synth-demo-model",
            "native_session_ref": "demo-agy-cothu-001",
            "worktree_ref": "wt_demo_cothu_01",
            "worktree_generation": 1,
            "state": "waiting_instruction",
            "revision": 1,
            "observed_at": "2027-01-01T11:55:00.000Z",
            "source": "ops_preview_demo_fixture",
            "capabilities": ["resume", "queue_followup", "pause_at_checkpoint", "cancel", "handoff"],
            "auth_state": "verified_demo",
            "access_classification": "internal",
        },
        # Simulated preview session 2: MCode session (headless resume NOT qualified -> must hold!)
        {
            "session_uid": "ses_demo_mcode_001",
            "is_simulated": True,
            "brief_uid": "brf_aire_edu_001",
            "project_uid": "prj_aire_001",
            "programme_uid": "prg_aire",
            "worker_uid": "wrk_poppy",
            "coder": "mcode",
            "model": "synth-mcode-model",
            "native_session_ref": "demo-mcode-edu-001",
            "worktree_ref": "wt_demo_aire_edu_01",
            "worktree_generation": 1,
            "state": "paused",
            "revision": 1,
            "observed_at": "2027-01-01T11:50:00.000Z",
            "source": "ops_preview_demo_fixture",
            "capabilities": ["pause_at_checkpoint", "cancel", "handoff"],
            "auth_state": "verified_demo",
            "access_classification": "public_safe",
        },
        # Restricted canary observed session (owner only!)
        {
            "session_uid": RESTRICTED_CANARY_SESSION_UID,
            "is_simulated": False,
            "brief_uid": RESTRICTED_CANARY_BRIEF_UID,
            "project_uid": RESTRICTED_CANARY_PROJECT_UID,
            "programme_uid": RESTRICTED_CANARY_PROGRAMME_UID,
            "worker_uid": "wrk_iris",
            "coder": "codex",
            "model": "unknown",
            "native_session_ref": None,
            "worktree_ref": "wt_canary_restricted_01",
            "worktree_generation": 1,
            "state": "paused",
            "revision": 1,
            "observed_at": "2027-01-01T11:40:00.000Z",
            "source": "worker_observation_fixture",
            "capabilities": ["handoff"],
            "auth_state": "unknown",
            "access_classification": "restricted",
        },
    ]


def _build_w9_read_model_fixture() -> dict[str, Any]:
    """Synthetic W9 read-model projections preserving P04a, ideas, research, export semantics."""
    return {
        "p04a_coverage": {
            "status": "partial",
            "scanned_hosts": ["wrk_daisy", "wrk_iris", "wrk_lily", "wrk_poppy", "wrk_tulip"],
            "unscanned_hosts": ["wrk_lava"],
            "notes": ["wrk_lava telemetry is stale; abandoned-work status on wrk_lava is unknown."],
        },
        "p04a_findings": [
            {
                "finding_uid": "p04a_synth_001",
                "project_uid": "prj_aire_001",
                "programme_uid": "prg_aire",
                "worker_uid": "wrk_daisy",
                "status": "open",
                "classification": "abandoned_candidate",
                "explanation": "Synthetic container idle > grace window with no active attributed run.",
                "auto_intervention_allowed": False,
                "access_classification": "public_safe",
            },
            {
                "finding_uid": "p04a_synth_restricted_001",
                "project_uid": RESTRICTED_CANARY_PROJECT_UID,
                "programme_uid": RESTRICTED_CANARY_PROGRAMME_UID,
                "worker_uid": "wrk_iris",
                "status": "open",
                "classification": "abandoned_candidate",
                "explanation": f"Restricted canary P04a finding ({RESTRICTED_CANARY_TOKEN}).",
                "auto_intervention_allowed": False,
                "access_classification": "restricted",
            },
        ],
        "ideas": [
            {
                "idea_uid": "ide_synth_001",
                "programme_uid": "prg_aire",
                "title": "Aire save-transfer deterministic checkpointing",
                "idea_sentence": "Explore deterministic checkpoint serialisation for local attention transfers.",
                "tags": ["aire", "checkpoint"],
                "state": "investigating",
                "access_classification": "public_safe",
            },
            {
                "idea_uid": "ide_synth_restricted_001",
                "programme_uid": RESTRICTED_CANARY_PROGRAMME_UID,
                "title": f"Restricted Canary Idea ({RESTRICTED_CANARY_TOKEN})",
                "idea_sentence": f"Restricted idea content ({RESTRICTED_CANARY_TOKEN}).",
                "tags": ["canary", "restricted"],
                "state": "captured",
                "access_classification": "restricted",
            },
        ],
        "deferred_items": [
            {
                "idea_uid": "ide_synth_deferred_001",
                "programme_uid": "prg_infra",
                "title": "Deferred synthetic multi-region telemetry digest",
                "reason": "Deferred pending Wave 12 integration review.",
                "revisit_at_utc": "2027-02-01T00:00:00.000Z",
                "tags": ["telemetry", "deferred"],
                "access_classification": "public_safe",
            },
        ],
        "investigations": [
            {
                "investigation_uid": "inv_synth_001",
                "idea_uid": "ide_synth_001",
                "programme_uid": "prg_aire",
                "working_title": "Aire checkpoint determinism investigation",
                "question": "Does strict ordering eliminate replay divergence across hosts?",
                "scientific_status": "inconclusive_evidence_preserved",
                "proposal_state": "proposal",
                "access_classification": "public_safe",
                "contributions": [
                    {
                        "contribution_uid": "cnt_synth_001",
                        "author_kind": "assistant",
                        "claim_summary": "Observed non-deterministic key order in synthetic replay fixture.",
                    },
                    {
                        "contribution_uid": "cnt_synth_002",
                        "author_kind": "owner",
                        "claim_summary": "Preserve negative evidence; require explicit follow-on brief.",
                    },
                ],
            },
            {
                "investigation_uid": RESTRICTED_CANARY_INVESTIGATION_UID,
                "idea_uid": "ide_synth_restricted_001",
                "programme_uid": RESTRICTED_CANARY_PROGRAMME_UID,
                "working_title": f"Restricted Canary Investigation ({RESTRICTED_CANARY_TOKEN})",
                "question": f"Restricted canary question ({RESTRICTED_CANARY_TOKEN})",
                "scientific_status": "restricted_internal",
                "proposal_state": "proposal",
                "access_classification": "restricted",
                "contributions": [
                    {
                        "contribution_uid": "cnt_canary_001",
                        "author_kind": "owner",
                        "claim_summary": f"Restricted canary contribution ({RESTRICTED_CANARY_TOKEN}).",
                    }
                ],
            },
        ],
    }


def build_synthetic_ops_fixture_bundle(*, coverage_mode: str = "default") -> dict[str, Any]:
    """Build a complete, JSON-serializable synthetic fixture bundle.

    coverage_mode:
    - "default": fresh scan with 172 synthetic projects (partial on stale worker Lava)
    - "partial_scan": stale oldest-first partial scan (only 40/172 projects scanned, age 7200s)
    - "zero_coverage": zero scan coverage (0/172 projects scanned, completeness="zero")
    """
    if coverage_mode not in {"default", "partial_scan", "zero_coverage"}:
        raise ValueError(f"Unsupported coverage_mode: {coverage_mode!r}")

    core_projects = _build_core_projects()
    bulk_projects = _build_bulk_synthetic_projects(162)
    all_projects = core_projects + bulk_projects  # Exactly 172 synthetic projects (>= 165)

    briefs = _build_brief_registry()
    evidence = _build_git_evidence_records()
    worker_observations = _build_worker_observations()

    if coverage_mode == "default":
        index_meta = {
            "source": "synthetic_git_and_registry_index",
            "generated_at": DEFAULT_AS_OF_UTC,
            "age_seconds": 95,
            "scanned_project_uids": [p["project_uid"] for p in all_projects],
            "total_known_projects": len(all_projects),
            "completeness": "complete",
            "scan_order": "full_deterministic",
            "notes": [
                "Synthetic fixture bundle (172 projects); zero live Git, Rialú, or host data.",
                "Worker wrk_lava heartbeat is stale; execution state on stale workers reconciles to unknown.",
            ],
        }
    elif coverage_mode == "partial_scan":
        scanned = [p["project_uid"] for p in all_projects[:40]]
        index_meta = {
            "source": "synthetic_stale_oldest_first_index",
            "generated_at": DEFAULT_AS_OF_UTC,
            "age_seconds": 7200,
            "scanned_project_uids": scanned,
            "total_known_projects": len(all_projects),
            "completeness": "partial",
            "scan_order": "oldest_first_truncated",
            "notes": [
                "Stale oldest-first partial scan: 40 of 172 projects scanned (age 7200s).",
                "Unscanned projects have unknown brief status; NEVER treat unscanned coverage as no work.",
            ],
        }
    else:  # zero_coverage
        briefs = []
        evidence = []
        worker_observations = []
        index_meta = {
            "source": "synthetic_zero_coverage_index",
            "generated_at": DEFAULT_AS_OF_UTC,
            "age_seconds": None,
            "scanned_project_uids": [],
            "total_known_projects": len(all_projects),
            "completeness": "zero",
            "scan_order": "none",
            "notes": [
                "Zero index coverage: no repositories or briefs were scanned.",
                "Absence of evidence is NOT absence of work; coverage completeness is explicitly zero.",
            ],
        }

    return {
        "bundle_version": "ops-preview-fixture/0.1",
        "synthetic_only": True,
        "contains_real_ids_or_credentials": False,
        "as_of_utc": DEFAULT_AS_OF_UTC,
        "coverage_mode": coverage_mode,
        "programmes": _build_programmes(),
        "projects": all_projects,
        "brief_registrations": briefs,
        "evidence_records": evidence,
        "worker_observations": worker_observations,
        "index_metadata": index_meta,
        "workers": _build_workers(),
        "sessions": _build_sessions(),
        "w9_read_models": _build_w9_read_model_fixture(),
    }
