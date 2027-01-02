"""Immutable synthetic fixture dataset for Rialú Wave 11 ops-preview/0.1.

All IDs, projects, briefs, telemetry, sessions, and notes are purely synthetic.
Zero real project snapshots, credentials, live host data, or private notes.
Firstlight canonical floral identifiers follow commit a9a894f71edb7106581f4c74410fa154482c9919.
"""

from __future__ import annotations

from typing import Any

API_VERSION = "ops-preview/0.1"
GENERATED_AT = "2027-01-01T12:00:00Z"
RESTRICTED_CANARY_TOKEN = "CANARY-RESTRICTED-OPS-UX002"

SCOPES = {
    "owner_preview": {
        "scope_id": "owner_preview",
        "ops_scope": "owner",
        "label": "Owner preview (full synthetic fixture)",
        "description": "Includes all synthetic projects and restricted canary items for preview testing. Still demo-only (authority_conferred = 0).",
        "can_view_restricted": True,
        "can_accept_bounded": True,
        "implicit_role_grant": False,
        "explicit_authorization_semantics": "Preview owner fixture scope; demo-only with authority_conferred = 0.",
    },
    "restricted_contributor": {
        "scope_id": "restricted_contributor",
        "ops_scope": "assistant",
        "label": "Scoped contributor / assistant (restricted items withheld)",
        "description": "Server-side preview scope excluding restricted records across lists, counts, deep links, exports, and intents; mapped to assistant vocabulary only by explicit authorization semantics (not an implicit role grant).",
        "can_view_restricted": False,
        "can_accept_bounded": False,
        "implicit_role_grant": False,
        "explicit_authorization_semantics": "Explicitly denies restricted records and bounded acceptance; preview assistant is not an implicit role grant.",
    },
}

SCOPE_ALIASES = {
    "owner": "owner_preview",
    "owner_preview": "owner_preview",
    "assistant": "restricted_contributor",
    "restricted_contributor": "restricted_contributor",
    "viewer": "restricted_contributor",
}

CODERS: dict[str, dict[str, Any]] = {
    "agy": {
        "coder_id": "agy",
        "label": "AGY",
        "installed_version": "unknown",
        "local_qualification": "unverified_fixture",
        "supported_modes": ["headless"],
        "supported_operations": ["start", "resume", "queue_followup", "pause_at_checkpoint", "cancel", "handoff"],
        "headless_resume_supported": True,
        "auth_methods": ["provider_account", "vault_reference"],
        "login_argv": ["agy", "login", "--no-browser"],
        "check_argv": ["agy", "login", "--status"],
        "start_argv_template": ["agy", "-p", "<prompt-arg>", "--output-format", "stream-json"],
        "resume_argv_template": ["agy", "--conversation", "<native-session-ref>", "-p", "<prompt-arg>"],
        "auth_guidance": (
            "The worker initiates its provider login and returns an official one-time verification flow "
            "over a private, short-lived authorised channel. No password or token is entered in Rialú."
        ),
        "docs_url": "https://antigravity.google/docs/install/",
        "notes": "Headless stream-json mode documented; local binary qualification required per worker.",
    },
    "codex": {
        "coder_id": "codex",
        "label": "Codex",
        "installed_version": "unknown",
        "local_qualification": "unverified_fixture",
        "supported_modes": ["headless"],
        "supported_operations": ["start", "resume", "queue_followup", "pause_at_checkpoint", "cancel", "handoff"],
        "headless_resume_supported": True,
        "auth_methods": ["provider_account", "vault_reference"],
        "login_argv": ["codex", "login", "--device-auth"],
        "check_argv": ["codex", "login", "status"],
        "start_argv_template": ["codex", "exec", "--json", "--sandbox", "workspace-write", "<prompt-arg>"],
        "resume_argv_template": ["codex", "exec", "resume", "<native-session-ref>", "<prompt-arg>"],
        "auth_guidance": (
            "The worker requests a provider device code when authorised. Open the official verification "
            "page directly and enter the short-lived code there; never paste tokens into Rialú."
        ),
        "docs_url": "https://learn.chatgpt.com/docs/auth",
        "notes": "Workspace-write sandbox default; no blanket approval bypass.",
    },
    "claude": {
        "coder_id": "claude",
        "label": "Claude Code",
        "installed_version": "unknown",
        "local_qualification": "unverified_fixture",
        "supported_modes": ["headless"],
        "supported_operations": ["start", "resume", "queue_followup", "pause_at_checkpoint", "cancel", "handoff"],
        "headless_resume_supported": True,
        "auth_methods": ["provider_account", "vault_reference"],
        "login_argv": ["claude", "auth", "login"],
        "check_argv": ["claude", "auth", "status"],
        "start_argv_template": ["claude", "-p", "<prompt-arg>", "--output-format", "stream-json", "--verbose"],
        "resume_argv_template": ["claude", "-p", "--resume", "<native-session-ref>", "<prompt-arg>"],
        "auth_guidance": (
            "Use the official browser sign-in on the worker or an approved Taisce API credential reference. "
            "Never enter a password or API key into Rialú."
        ),
        "docs_url": "https://code.claude.com/docs/en/cli-reference",
        "notes": "Supports headless print/stream-json resume when exact session ID is attested.",
    },
    "mcode": {
        "coder_id": "mcode",
        "label": "MCode",
        "installed_version": "unknown",
        "local_qualification": "unverified_fixture",
        "supported_modes": ["headless_start", "interactive_fallback_unqualified"],
        "supported_operations": ["start", "pause_at_checkpoint", "cancel", "handoff"],
        "headless_resume_supported": False,
        "auth_methods": ["provider_account", "vault_reference"],
        "login_argv": ["mcode", "login", "--region", "global"],
        "check_argv": ["mcode", "status"],
        "start_argv_template": ["mcode", "exec", "<prompt-arg>"],
        "resume_argv_template": ["mcode", "--session", "<native-session-ref>"],
        "auth_guidance": (
            "Use the provider's official global-account sign-in on the target worker or an approved Taisce "
            "reference. Do not copy tokens between machines."
        ),
        "docs_url": "https://code.minimax.io/docs/cli/quick-start",
        "notes": "Headless native resume is NOT qualified; resume requests are held and routed to handoff or qualified interactive fallback.",
    },
}

PROGRAMMES: list[dict[str, str]] = [
    {"programme_uid": "prog-aire", "slug": "aire", "name": "Aire"},
    {"programme_uid": "prog-infra", "slug": "infra", "name": "Infrastructure"},
    {"programme_uid": "prog-research", "slug": "research", "name": "Other research"},
    {"programme_uid": "prog-robotics", "slug": "robotics", "name": "Robotics"},
]


def build_initial_workers() -> list[dict[str, Any]]:
    """Return the 7 Firstlight floral workers with distinct freshness, policy, and unknown telemetry."""
    base_matrix = lambda overrides=None: {
        cid: {
            "coder": cid,
            "installed_version": "unknown",
            "capability_status": "unverified_fixture",
            "auth_status": "unverified",
            "account_ref": None,
            "auth_checked_at": None,
            "auth_expires_at": None,
            "auth_method": None,
            **(overrides.get(cid, {}) if overrides else {}),
        }
        for cid in CODERS
    }
    return [
        {
            "worker_uid": "wrk-poppy",
            "slug": "poppy",
            "name": "Poppy",
            "icon": "🌺",
            "policy_eligible": True,
            "policy_note": "Eligible for synthetic recommendation (subject to live worker qualification and owner approval).",
            "freshness": "fresh_fixture",
            "observed_at": "2027-01-01T11:57:00Z",
            "observation_age_sec": 180,
            "source": "Synthetic Teas fixture (demo only)",
            "resources": {
                "cpu_load_1m": 1.42,
                "ram_used_gb": 18.4,
                "ram_total_gb": 64.0,
                "gpu_count": 2,
                "gpu_vram_free_gb": 36.0,
                "gpu_vram_total_gb": 48.0,
                "thermal_c": 51,
                "thermal_margin": "comfortable",
                "quota_policy": "unknown (not inferred from CPU load)",
            },
            "reservations": [
                {
                    "reservation_uid": "res-pop-01",
                    "label": "Reserved GPU 0 — Aire training window (idle between epochs, never auto-released)",
                    "scope": "public_fixture",
                    "active": True,
                }
            ],
            "coders": base_matrix(
                {
                    "agy": {
                        "auth_status": "verified_demo",
                        "account_ref": "demo-acct:poppy-agy-ref",
                        "auth_checked_at": "2027-01-01T11:40:00Z",
                        "auth_expires_at": "2027-01-01T17:40:00Z",
                        "auth_method": "provider_account",
                    }
                }
            ),
        },
        {
            "worker_uid": "wrk-tulip",
            "slug": "tulip",
            "name": "Tulip",
            "icon": "🌷",
            "policy_eligible": True,
            "policy_note": "CPU-only eligible worker for reviews, UX builds, and lightweight tasks.",
            "freshness": "fresh_fixture",
            "observed_at": "2027-01-01T11:58:00Z",
            "observation_age_sec": 120,
            "source": "Synthetic Teas fixture (demo only)",
            "resources": {
                "cpu_load_1m": 0.65,
                "ram_used_gb": 11.2,
                "ram_total_gb": 64.0,
                "gpu_count": 0,
                "gpu_vram_free_gb": None,
                "gpu_vram_total_gb": None,
                "thermal_c": 44,
                "thermal_margin": "comfortable",
                "quota_policy": "unknown (not inferred from CPU load)",
            },
            "reservations": [],
            "coders": base_matrix(
                {
                    "mcode": {
                        "auth_status": "verified_demo",
                        "account_ref": "demo-acct:tulip-mcode-ref",
                        "auth_checked_at": "2027-01-01T11:30:00Z",
                        "auth_expires_at": "2027-01-01T15:30:00Z",
                        "auth_method": "provider_account",
                    }
                }
            ),
        },
        {
            "worker_uid": "wrk-iris",
            "slug": "iris",
            "name": "Iris",
            "icon": "🪻",
            "policy_eligible": True,
            "policy_note": "Eligible worker, currently warm under synthetic thermal watch.",
            "freshness": "fresh_fixture",
            "observed_at": "2027-01-01T11:56:00Z",
            "observation_age_sec": 240,
            "source": "Synthetic Teas fixture (demo only)",
            "resources": {
                "cpu_load_1m": 4.10,
                "ram_used_gb": 34.0,
                "ram_total_gb": 64.0,
                "gpu_count": 1,
                "gpu_vram_free_gb": 6.0,
                "gpu_vram_total_gb": 24.0,
                "thermal_c": 82,
                "thermal_margin": "warm_constrained",
                "quota_policy": "unknown (not inferred from CPU load)",
            },
            "reservations": [],
            "coders": base_matrix(
                {
                    "codex": {
                        "auth_status": "expired",
                        "account_ref": "demo-acct:iris-codex-ref",
                        "auth_checked_at": "2027-01-01T08:00:00Z",
                        "auth_expires_at": "2027-01-01T11:00:00Z",
                        "auth_method": "provider_account",
                    }
                }
            ),
        },
        {
            "worker_uid": "wrk-daisy",
            "slug": "daisy",
            "name": "Daisy",
            "icon": "🌼",
            "policy_eligible": True,
            "policy_note": "Eligible worker; GPU sensor counter reset reported as unknown (not zero).",
            "freshness": "fresh_fixture",
            "observed_at": "2027-01-01T11:55:00Z",
            "observation_age_sec": 300,
            "source": "Synthetic Teas fixture (demo only)",
            "resources": {
                "cpu_load_1m": 1.88,
                "ram_used_gb": 22.0,
                "ram_total_gb": 64.0,
                "gpu_count": 1,
                "gpu_vram_free_gb": None,  # Unknown (sensor reset), distinct from 0
                "gpu_vram_total_gb": 24.0,
                "thermal_c": None,  # Unknown sensor reading
                "thermal_margin": "unknown",
                "quota_policy": "unknown (not inferred from CPU load)",
            },
            "reservations": [],
            "coders": base_matrix(),
        },
        {
            "worker_uid": "wrk-lily",
            "slug": "lily",
            "name": "Lily",
            "icon": "🪷",
            "policy_eligible": True,
            "policy_note": "Eligible worker; currently holding an active research reservation window.",
            "freshness": "fresh_fixture",
            "observed_at": "2027-01-01T11:57:30Z",
            "observation_age_sec": 150,
            "source": "Synthetic Teas fixture (demo only)",
            "resources": {
                "cpu_load_1m": 0.92,
                "ram_used_gb": 14.0,
                "ram_total_gb": 64.0,
                "gpu_count": 1,
                "gpu_vram_free_gb": 20.0,
                "gpu_vram_total_gb": 24.0,
                "thermal_c": 46,
                "thermal_margin": "comfortable",
                "quota_policy": "unknown (not inferred from CPU load)",
            },
            "reservations": [
                {
                    "reservation_uid": "res-lil-01",
                    "label": "Reserved — scheduled research window (12:00–16:00 UTC, details scoped)",
                    "scope": "public_fixture",
                    "active": True,
                }
            ],
            "coders": base_matrix(),
        },
        {
            "worker_uid": "wrk-lava",
            "slug": "lava",
            "name": "Lava",
            "icon": "🌋",
            "policy_eligible": True,
            "policy_note": "Heartbeat stale (> 6 hours old); capacity and telemetry are unknown and cannot be assumed idle.",
            "freshness": "stale_unknown",
            "observed_at": "2027-01-01T05:12:00Z",
            "observation_age_sec": 24480,
            "source": "Stale synthetic Teas fixture (telemetry unknown)",
            "resources": {
                "cpu_load_1m": None,
                "ram_used_gb": None,
                "ram_total_gb": None,
                "gpu_count": None,
                "gpu_vram_free_gb": None,
                "gpu_vram_total_gb": None,
                "thermal_c": None,
                "thermal_margin": "unknown",
                "quota_policy": "unknown (stale heartbeat)",
            },
            "reservations": [],
            "coders": base_matrix(),
        },
        {
            "worker_uid": "wrk-rose",
            "slug": "rose",
            "name": "Rose",
            "icon": "🌹",
            "policy_eligible": False,
            "policy_note": "Excluded by current owner workload policy default. Cannot be auto-selected or dispatched.",
            "freshness": "policy_excluded",
            "observed_at": "2027-01-01T11:58:00Z",
            "observation_age_sec": 120,
            "source": "Synthetic Teas fixture (policy excluded)",
            "resources": {
                "cpu_load_1m": None,
                "ram_used_gb": None,
                "ram_total_gb": None,
                "gpu_count": None,
                "gpu_vram_free_gb": None,
                "gpu_vram_total_gb": None,
                "thermal_c": None,
                "thermal_margin": "excluded_by_policy",
                "quota_policy": "excluded_by_owner_policy",
            },
            "reservations": [],
            "coders": base_matrix(),
        },
    ]


def build_initial_projects() -> list[dict[str, Any]]:
    """Build >= 165 synthetic projects (8 core + 160 scaled portfolio projects = 168 total)."""
    core_projects: list[dict[str, Any]] = [
        {
            "project_uid": "prj-rialu",
            "name": "Rialú",
            "programme_uid": "prog-infra",
            "programme_slug": "infra",
            "primary_worker_uid": "wrk-tulip",
            "deployment": {"target": "hosted-preview-fixture", "status": "deployed_v1_unchanged", "worker_uid": None},
            "phase": "Wave 11 action-first operational workspace candidate (synthetic fixture).",
            "lifecycle_state": "active_development",
            "scope": "public_fixture",
            "coverage_status": "verified_fixture",
            "updated_at": "2027-01-01T11:50:00Z",
            "briefs": [
                {
                    "brief_uid": "brf-demo-integration",
                    "code": "DEMO-INTEGRATION",
                    "title": "Unified non-privileged workspace integration",
                    "source_state": "completed_report",
                    "execution_observation": {
                        "state": "Stopped (completed)",
                        "worker_uid": "wrk-poppy",
                        "observed_at": "2027-01-01T10:15:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "PASS_ENGINEERING (offline synthetic)",
                        "classification": "pass_bounded",
                        "immutable": True,
                        "accept_allowed": True,
                        "boundary_warning": "Acceptance is limited to the tested synthetic offline workspace. Live migration, production deployment, and release remain held.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-int-01",
                            "classification": "report",
                            "source": "Synthetic Git report fixture",
                            "ref": "integration/demo-w9-fixture",
                            "commit": "f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0",
                            "report_path": "reports/demo/DEMO-INTEGRATION/report.md",
                            "observed_at": "2027-01-01T10:15:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "730/730 synthetic offline tests passing; migration checksums unchanged.",
                        }
                    ],
                    "next_action": "Accept bounded integration",
                    "action_label": "Review & approve",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                },
                {
                    "brief_uid": "brf-demo-authority",
                    "code": "DEMO-AUTHORITY",
                    "title": "Offline authority contract review",
                    "source_state": "completed_report",
                    "execution_observation": {
                        "state": "Stopped (completed)",
                        "worker_uid": "wrk-iris",
                        "observed_at": "2027-01-01T09:40:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "PASS_ENGINEERING (offline contract only)",
                        "classification": "pass_offline_scope",
                        "immutable": True,
                        "accept_allowed": True,
                        "boundary_warning": (
                            "Reviewing or accepting offline authority scope NEVER clears downstream gates: "
                            "live assurance, privileged controls (003/004/009), Timire dispatch, parity, and commercial release remain held."
                        ),
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-auth-01",
                            "classification": "report",
                            "source": "Synthetic independent review fixture",
                            "ref": "dev/demo-r5-review",
                            "commit": "a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9",
                            "report_path": "reports/demo/DEMO-AUTHORITY/review.md",
                            "observed_at": "2027-01-01T09:40:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "606/606 offline contract tests passing; 0 critical/high/medium; live assurance NOT cleared.",
                        }
                    ],
                    "next_action": "Accept offline authority scope only",
                    "action_label": "Review & approve",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                },
                {
                    "brief_uid": "brf-demo-ux",
                    "code": "DEMO-UX",
                    "title": "Action-first operational workspace design",
                    "source_state": "completed_report",
                    "execution_observation": {
                        "state": "Stopped (completed)",
                        "worker_uid": "wrk-tulip",
                        "observed_at": "2027-01-01T11:20:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "PASS_PROTOTYPE (fixture-only)",
                        "classification": "pass_bounded",
                        "immutable": True,
                        "accept_allowed": True,
                        "boundary_warning": "Fixture-only UX review; parent RIALU-006 remains gated and manual AT/human evaluation is pending.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-ux-01",
                            "classification": "report",
                            "source": "Synthetic UX qualification fixture",
                            "ref": "research/demo-ux-fixture",
                            "commit": "11223344556677889900aabbccddeeff00112233",
                            "report_path": "reports/demo/DEMO-UX/summary.md",
                            "observed_at": "2027-01-01T11:20:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Automated browser checks and screenshots captured across 5 palettes; owner trial pending.",
                        }
                    ],
                    "next_action": "Review design candidate",
                    "action_label": "Review design",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                },
                {
                    "brief_uid": "brf-hist-w4",
                    "code": "DEMO-W4-ARCHIVE",
                    "title": "Historical early foundation baseline",
                    "source_state": "archived_report",
                    "execution_observation": {
                        "state": "Archived",
                        "worker_uid": "wrk-poppy",
                        "observed_at": "2026-12-28T16:00:00Z",
                        "freshness": "historical",
                    },
                    "verdict": {
                        "label": "Superseded baseline",
                        "classification": "historical",
                        "immutable": True,
                        "accept_allowed": False,
                        "boundary_warning": "Historical archive record only.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-w4-01",
                            "classification": "report",
                            "source": "Archived Git report fixture",
                            "ref": "archive/demo-w4",
                            "commit": "99887766554433221100ffeeddccbbaa99887766",
                            "report_path": "reports/demo/DEMO-W4/report.md",
                            "observed_at": "2026-12-28T16:00:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Retained for historical provenance.",
                        }
                    ],
                    "next_action": "",
                    "action_label": "",
                    "review_state": "archived",
                    "owner_disposition": "Superseded",
                    "archive": True,
                    "revision": 1,
                },
            ],
        },
        {
            "project_uid": "prj-aire",
            "name": "Aire",
            "programme_uid": "prog-aire",
            "programme_slug": "aire",
            "primary_worker_uid": "wrk-poppy",
            "deployment": {"target": "research-cluster-local", "status": "research_active", "worker_uid": "wrk-poppy"},
            "phase": "Core local-attention & continual learning research programme (synthetic fixture).",
            "lifecycle_state": "active_research",
            "scope": "public_fixture",
            "coverage_status": "verified_fixture",
            "updated_at": "2027-01-01T11:45:00Z",
            "briefs": [
                {
                    "brief_uid": "brf-demo-scale",
                    "code": "DEMO-SCALE",
                    "title": "Local attention save-transfer checkpoint regression",
                    "source_state": "failed_gate",
                    "execution_observation": {
                        "state": "Stopped (gate failed)",
                        "worker_uid": "wrk-tulip",
                        "observed_at": "2027-01-01T10:50:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "FAIL / Adoption withheld",
                        "classification": "failed_withheld",
                        "immutable": True,
                        "accept_allowed": False,
                        "boundary_warning": (
                            "A failed or withheld gate CANNOT be accepted or relabelled as a pass. "
                            "You may retain the block, defer with a revisit trigger, or start a corrective follow-on brief."
                        ),
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-scale-01",
                            "classification": "report",
                            "source": "Synthetic benchmark report fixture",
                            "ref": "research/demo-scale-fixture",
                            "commit": "22334455667788990011aabbccddeeff22334455",
                            "report_path": "reports/demo/DEMO-SCALE/report.md",
                            "observed_at": "2027-01-01T10:50:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Save-transfer checkpoint diverged by 4.1% beyond tolerance; gate withheld.",
                        }
                    ],
                    "next_action": "Decide save-transfer fix",
                    "action_label": "Resolve / plan fix",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                },
                {
                    "brief_uid": "brf-demo-comparator",
                    "code": "DEMO-COMPARATOR",
                    "title": "Comparator isolation under shared cache",
                    "source_state": "blocked",
                    "execution_observation": {
                        "state": "Blocked (precondition unmet)",
                        "worker_uid": "wrk-lily",
                        "observed_at": "2027-01-01T09:10:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "BLOCKED",
                        "classification": "blocked",
                        "immutable": True,
                        "accept_allowed": False,
                        "boundary_warning": (
                            "Blocked outcome cannot be accepted or relabelled. Retain block or launch a separate corrective follow-on brief."
                        ),
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-comp-01",
                            "classification": "report",
                            "source": "Synthetic isolation report fixture",
                            "ref": "research/demo-comparator-fixture",
                            "commit": "33445566778899001122aabbccddeeff33445566",
                            "report_path": "reports/demo/DEMO-COMPARATOR/report.md",
                            "observed_at": "2027-01-01T09:10:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Baseline comparator shared warm cache; isolated re-measurement required.",
                        }
                    ],
                    "next_action": "Resolve comparator isolation",
                    "action_label": "Resolve / plan fix",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                },
                {
                    "brief_uid": "brf-demo-education",
                    "code": "DEMO-EDUCATION",
                    "title": "Continuous education retention curve",
                    "source_state": "completed_report",
                    "execution_observation": {
                        "state": "Stopped (completed)",
                        "worker_uid": "wrk-poppy",
                        "observed_at": "2027-01-01T08:45:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "Performance pass (synthetic)",
                        "classification": "pass_bounded",
                        "immutable": True,
                        "accept_allowed": True,
                        "boundary_warning": "Synthetic fixture verdict; demo acceptance does not confer real approval.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-edu-01",
                            "classification": "report",
                            "source": "Synthetic evaluation fixture",
                            "ref": "research/demo-education-fixture",
                            "commit": "44556677889900112233aabbccddeeff44556677",
                            "report_path": "reports/demo/DEMO-EDUCATION/report.md",
                            "observed_at": "2027-01-01T08:45:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Retention held within 0.4% over 12 synthetic curriculum steps.",
                        }
                    ],
                    "next_action": "Review retention decision",
                    "action_label": "Review & decide",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                },
            ],
        },
        {
            "project_uid": "prj-asm-core",
            "name": "ASM Core",
            "programme_uid": "prog-aire",
            "programme_slug": "aire",
            "primary_worker_uid": None,
            "deployment": {"target": "library-crate", "status": "internal_dev", "worker_uid": None},
            "phase": "Low-level state-machine kernel for Aire family (synthetic fixture).",
            "lifecycle_state": "active_development",
            "scope": "public_fixture",
            "coverage_status": "verified_fixture",
            "updated_at": "2027-01-01T11:10:00Z",
            "briefs": [
                {
                    "brief_uid": "brf-demo-core",
                    "code": "DEMO-CORE",
                    "title": "Core kernel determinism qualification",
                    "source_state": "completed_report",
                    "execution_observation": {
                        "state": "Execution host unknown",
                        "worker_uid": None,
                        "observed_at": None,
                        "freshness": "unknown",
                    },
                    "verdict": {
                        "label": "Internal pass (host unattested)",
                        "classification": "pass_bounded",
                        "immutable": True,
                        "accept_allowed": True,
                        "boundary_warning": "Execution host is unattested in this fixture; verify worker provenance before real sign-off.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-core-01",
                            "classification": "registry",
                            "source": "Synthetic brief registry",
                            "ref": "dev/demo-core-fixture",
                            "commit": "55667788990011223344aabbccddeeff55667788",
                            "report_path": "reports/demo/DEMO-CORE/report.md",
                            "observed_at": "2027-01-01T07:30:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Deterministic replay verified on synthetic vector set; execution host missing from registry.",
                        }
                    ],
                    "next_action": "Review qualification result",
                    "action_label": "Review & decide",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                }
            ],
        },
        {
            "project_uid": "prj-aire-python",
            "name": "Aire-Python",
            "programme_uid": "prog-aire",
            "programme_slug": "aire",
            "primary_worker_uid": "wrk-daisy",
            "deployment": {"target": "python-package-local", "status": "active_development", "worker_uid": "wrk-daisy"},
            "phase": "Python bindings & agent harness for Aire (synthetic fixture).",
            "lifecycle_state": "active_development",
            "scope": "public_fixture",
            "coverage_status": "verified_fixture",
            "updated_at": "2027-01-01T11:54:00Z",
            "briefs": [
                {
                    "brief_uid": "brf-demo-agent",
                    "code": "DEMO-AGENT",
                    "title": "Long-horizon synthetic harness check",
                    "source_state": "reported_running",
                    "execution_observation": {
                        "state": "Reported running (native ID unknown)",
                        "worker_uid": "wrk-daisy",
                        "observed_at": "2027-01-01T11:54:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "Pending (no completed verdict)",
                        "classification": "pending",
                        "immutable": True,
                        "accept_allowed": False,
                        "boundary_warning": "Reported running does not imply verified process liveness or scientific completion.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-agent-01",
                            "classification": "worker",
                            "source": "Synthetic worker observation (unverified native ID)",
                            "ref": "dev/demo-agent-fixture",
                            "commit": "66778899001122334455aabbccddeeff66778899",
                            "report_path": None,
                            "observed_at": "2027-01-01T11:54:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Worker reported activity without attested native session ID.",
                        }
                    ],
                    "next_action": "",
                    "action_label": "",
                    "review_state": "monitoring",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                }
            ],
        },
        {
            "project_uid": "prj-aire-studio",
            "name": "Aire Studio",
            "programme_uid": "prog-aire",
            "programme_slug": "aire",
            "primary_worker_uid": "wrk-daisy",
            "deployment": {"target": "local-web-studio", "status": "registered", "worker_uid": "wrk-daisy"},
            "phase": "Interactive evaluation workbench for Aire models (synthetic fixture).",
            "lifecycle_state": "development",
            "scope": "public_fixture",
            "coverage_status": "verified_fixture",
            "updated_at": "2027-01-01T10:00:00Z",
            "briefs": [
                {
                    "brief_uid": "brf-demo-studio",
                    "code": "DEMO-STUDIO",
                    "title": "Unified studio telemetry hookup",
                    "source_state": "registered",
                    "execution_observation": {
                        "state": "Not started (registration commit only)",
                        "worker_uid": None,
                        "observed_at": "2027-01-01T10:00:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "Not run",
                        "classification": "not_run",
                        "immutable": True,
                        "accept_allowed": False,
                        "boundary_warning": "A Git registration commit is never treated as a running process.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-studio-01",
                            "classification": "registration",
                            "source": "Synthetic Git registration",
                            "ref": "dev/demo-studio-spec",
                            "commit": "77889900112233445566aabbccddeeff77889900",
                            "report_path": "briefs/DEMO-STUDIO.md",
                            "observed_at": "2027-01-01T10:00:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Brief registered; awaiting owner dispatch authorisation.",
                        }
                    ],
                    "next_action": "",
                    "action_label": "",
                    "review_state": "registered",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                }
            ],
        },
        {
            "project_uid": "prj-mini-aire",
            "name": "Mini-Aire",
            "programme_uid": "prog-aire",
            "programme_slug": "aire",
            "primary_worker_uid": "wrk-lava",
            "deployment": {"target": "edge-cpu-fixture", "status": "stale_unknown", "worker_uid": "wrk-lava"},
            "phase": "Compact edge distillation of Aire (synthetic fixture).",
            "lifecycle_state": "active_research",
            "scope": "public_fixture",
            "coverage_status": "stale_partial",
            "updated_at": "2027-01-01T05:12:00Z",
            "briefs": [
                {
                    "brief_uid": "brf-mini-stale",
                    "code": "DEMO-MINI-01",
                    "title": "Quantised edge latency sweep (stale observation)",
                    "source_state": "stale_evidence",
                    "execution_observation": {
                        "state": "Stale / unknown (Lava heartbeat >6h old)",
                        "worker_uid": "wrk-lava",
                        "observed_at": "2027-01-01T05:12:00Z",
                        "freshness": "stale_unknown",
                    },
                    "verdict": {
                        "label": "Unverified (incomplete stale scan)",
                        "classification": "unverified",
                        "immutable": True,
                        "accept_allowed": False,
                        "boundary_warning": "Evidence is stale and unverified; cannot be accepted as a pass. Defer or request a fresh run.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-mini-01",
                            "classification": "unverified",
                            "source": "Stale worker observation",
                            "ref": "research/demo-mini-fixture",
                            "commit": "88990011223344556677aabbccddeeff88990011",
                            "report_path": None,
                            "observed_at": "2027-01-01T05:12:00Z",
                            "last_checked": "2027-01-01T05:12:00Z",
                            "summary": "Last heartbeat from Lava was >6h ago; output report missing.",
                        }
                    ],
                    "next_action": "Review stale evidence & decide follow-on",
                    "action_label": "Resolve / plan fix",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                }
            ],
        },
        {
            "project_uid": "prj-cothu",
            "name": "Cothú",
            "programme_uid": "prog-research",
            "programme_slug": "research",
            "primary_worker_uid": "wrk-poppy",
            "deployment": {"target": "local-research-sandbox", "status": "ready", "worker_uid": None},
            "phase": "Synthetic nutrition & schedule modelling experiment (demo fixture).",
            "lifecycle_state": "development",
            "scope": "public_fixture",
            "coverage_status": "verified_fixture",
            "updated_at": "2027-01-01T11:30:00Z",
            "briefs": [
                {
                    "brief_uid": "brf-cothu-001",
                    "code": "COTHU-001",
                    "title": "Demo suspended checkpoint task",
                    "source_state": "ready",
                    "execution_observation": {
                        "state": "Not running (demo session checkpointed)",
                        "worker_uid": None,
                        "observed_at": "2027-01-01T11:30:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "Not run",
                        "classification": "not_run",
                        "immutable": True,
                        "accept_allowed": False,
                        "boundary_warning": "Ready brief awaiting authorised execution.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-cothu-01",
                            "classification": "registration",
                            "source": "Synthetic brief registry",
                            "ref": "dev/cothu-001",
                            "commit": "99001122334455667788aabbccddeeff99001122",
                            "report_path": "briefs/COTHU-001.md",
                            "observed_at": "2027-01-01T11:30:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Registered demo brief.",
                        }
                    ],
                    "next_action": "",
                    "action_label": "",
                    "review_state": "ready",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                }
            ],
        },
        {
            "project_uid": "prj-vespera-restricted",
            "name": "Vespera Private Canary",
            "programme_uid": "prog-research",
            "programme_slug": "research",
            "primary_worker_uid": "wrk-poppy",
            "deployment": {"target": "private-vault-fixture", "status": "restricted_fixture", "worker_uid": "wrk-poppy"},
            "phase": f"Restricted scope verification fixture ({RESTRICTED_CANARY_TOKEN}).",
            "lifecycle_state": "restricted_preview",
            "scope": "restricted_owner_only",
            "coverage_status": "verified_fixture",
            "updated_at": "2027-01-01T11:52:00Z",
            "briefs": [
                {
                    "brief_uid": "brf-restricted-canary",
                    "code": "DEMO-RESTRICTED-01",
                    "title": f"Restricted scope canary review ({RESTRICTED_CANARY_TOKEN})",
                    "source_state": "completed_report",
                    "execution_observation": {
                        "state": "Stopped (completed)",
                        "worker_uid": "wrk-poppy",
                        "observed_at": "2027-01-01T11:52:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "PASS_ENGINEERING (restricted fixture)",
                        "classification": "pass_bounded",
                        "immutable": True,
                        "accept_allowed": True,
                        "boundary_warning": "Synthetic restricted canary record; must never leak outside owner_preview scope.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": "ev-canary-01",
                            "classification": "report",
                            "source": "Restricted synthetic fixture",
                            "ref": "private/demo-canary",
                            "commit": "ccddeeff00112233445566778899aabbccddeeff",
                            "report_path": "reports/demo/RESTRICTED/canary.md",
                            "observed_at": "2027-01-01T11:52:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": f"Canary payload {RESTRICTED_CANARY_TOKEN} — withheld from restricted_contributor scope.",
                        }
                    ],
                    "next_action": "Review restricted canary",
                    "action_label": "Review & approve",
                    "review_state": "needs_action",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                }
            ],
        },
    ]

    # Generate 160 additional synthetic projects -> 168 total (>= 165 required)
    # Explicitly represent scan-window coverage gaps as unknown, never fake inactive work.
    prog_cycle = [
        ("prog-aire", "aire", "Aire Subsystem"),
        ("prog-robotics", "robotics", "Robotics Track"),
        ("prog-infra", "infra", "Platform Module"),
        ("prog-research", "research", "Research Study"),
    ]
    worker_cycle = [None, "wrk-poppy", "wrk-tulip", "wrk-daisy", "wrk-lily", "wrk-iris"]

    scaled_projects: list[dict[str, Any]] = []
    for idx in range(1, 161):
        prog_uid, prog_slug, prefix = prog_cycle[(idx - 1) % len(prog_cycle)]
        primary_w = worker_cycle[idx % len(worker_cycle)]
        # Make 2 entries reported running on robotics so Robotics programme has real structure,
        # and leave the remaining 158 explicitly marked as unscanned/unknown coverage (no fake inactive work).
        briefs: list[dict[str, Any]] = []
        coverage_status = "unscanned_in_window"
        if idx in (2, 6):
            coverage_status = "verified_fixture"
            briefs = [
                {
                    "brief_uid": f"brf-rob-{idx:03d}",
                    "code": f"DEMO-ROB-{idx:03d}",
                    "title": f"Synthetic kinematic replay check #{idx:03d}",
                    "source_state": "reported_running" if idx == 2 else "registered",
                    "execution_observation": {
                        "state": "Reported running (native ID unknown)" if idx == 2 else "Not started (registration only)",
                        "worker_uid": "wrk-lily" if idx == 2 else None,
                        "observed_at": "2027-01-01T11:48:00Z",
                        "freshness": "fresh_fixture",
                    },
                    "verdict": {
                        "label": "Pending" if idx == 2 else "Not run",
                        "classification": "pending" if idx == 2 else "not_run",
                        "immutable": True,
                        "accept_allowed": False,
                        "boundary_warning": "Synthetic portfolio scale fixture.",
                    },
                    "evidence_refs": [
                        {
                            "evidence_uid": f"ev-rob-{idx:03d}",
                            "classification": "worker" if idx == 2 else "registration",
                            "source": "Synthetic portfolio fixture",
                            "ref": f"dev/demo-rob-{idx:03d}",
                            "commit": f"{idx:040x}",
                            "report_path": None,
                            "observed_at": "2027-01-01T11:48:00Z",
                            "last_checked": "2027-01-01T11:55:00Z",
                            "summary": "Synthetic scaled robotics brief.",
                        }
                    ],
                    "next_action": "",
                    "action_label": "",
                    "review_state": "monitoring" if idx == 2 else "registered",
                    "owner_disposition": None,
                    "archive": False,
                    "revision": 1,
                }
            ]
        scaled_projects.append(
            {
                "project_uid": f"prj-synth-{idx:03d}",
                "name": f"{prefix} {idx:03d}",
                "programme_uid": prog_uid,
                "programme_slug": prog_slug,
                "primary_worker_uid": primary_w,
                "deployment": {
                    "target": "local-fixture",
                    "status": "unknown_unscanned" if coverage_status == "unscanned_in_window" else "development",
                    "worker_uid": primary_w,
                },
                "phase": "Synthetic scale fixture — brief status not scanned in current window (not assumed inactive).",
                "lifecycle_state": "registered_synthetic",
                "scope": "public_fixture",
                "coverage_status": coverage_status,
                "updated_at": None if coverage_status == "unscanned_in_window" else "2027-01-01T11:48:00Z",
                "briefs": briefs,
            }
        )

    return core_projects + scaled_projects


def build_initial_sessions() -> list[dict[str, Any]]:
    """Return demo sessions strictly separated from unverified real/discovered work."""
    return [
        {
            "session_uid": "sess-demo-001",
            "display_id": "DEMO-001",
            "project_uid": "prj-cothu",
            "project_name": "Cothú",
            "brief_uid": "brf-cothu-001",
            "brief_code": "COTHU-001",
            "worker_uid": "wrk-poppy",
            "coder": "agy",
            "model": "demo-synthetic-model",
            "native_session_ref": "demo-agy-001",
            "worktree_ref": "/tmp/demo-wt/cothu-001",
            "permission_profile": "standard_coding",
            "state": "waiting_instruction",
            "revision": 1,
            "turn": 1,
            "observed_at": "2027-01-01T11:42:00Z",
            "source": "Simulated demo adapter (not a real process)",
            "simulated": True,
            "scope": "public_fixture",
            "purpose": "Illustrative suspended session — continue checkpoint verification with exact native ID.",
            "queued_instruction": None,
            "parent_session_uid": None,
            "source_evidence_refs": ["ev-cothu-01"],
            "events": [
                {"at": "2027-01-01T11:35:00Z", "kind": "worktree_staged", "message": "Demo isolated worktree prepared (/tmp/demo-wt/cothu-001)"},
                {"at": "2027-01-01T11:38:00Z", "kind": "session_bound", "message": "Exact demo native session ID captured: demo-agy-001"},
                {"at": "2027-01-01T11:42:00Z", "kind": "checkpoint", "message": "Demo turn 1 ended at safe checkpoint; waiting for next instruction"},
            ],
        },
        {
            "session_uid": "sess-demo-002",
            "display_id": "DEMO-002",
            "project_uid": "prj-aire",
            "project_name": "Aire",
            "brief_uid": "brf-demo-scale",
            "brief_code": "DEMO-SCALE",
            "worker_uid": "wrk-tulip",
            "coder": "mcode",
            "model": "demo-mcode-model",
            "native_session_ref": "demo-mcode-002",
            "worktree_ref": "/tmp/demo-wt/aire-scale",
            "permission_profile": "read_only_review",
            "state": "paused",
            "revision": 1,
            "turn": 1,
            "observed_at": "2027-01-01T11:31:00Z",
            "source": "Simulated demo adapter (MCode headless resume unqualified)",
            "simulated": True,
            "scope": "public_fixture",
            "purpose": "Demonstrates unsupported headless resume held cleanly instead of forcing unsafe resume.",
            "queued_instruction": None,
            "parent_session_uid": None,
            "source_evidence_refs": ["ev-scale-01"],
            "events": [
                {"at": "2027-01-01T11:25:00Z", "kind": "worktree_staged", "message": "Demo read-only worktree prepared (/tmp/demo-wt/aire-scale)"},
                {"at": "2027-01-01T11:31:00Z", "kind": "paused", "message": "Demo checkpoint retained; MCode headless resume is unqualified"},
            ],
        },
        {
            "session_uid": "sess-demo-003",
            "display_id": "DEMO-003",
            "project_uid": "prj-rialu",
            "project_name": "Rialú",
            "brief_uid": "brf-demo-authority",
            "brief_code": "DEMO-AUTHORITY",
            "worker_uid": "wrk-iris",
            "coder": "codex",
            "model": "demo-codex-model",
            "native_session_ref": "demo-codex-003",
            "worktree_ref": "/tmp/demo-wt/rialu-auth",
            "permission_profile": "read_only_review",
            "state": "auth_required",
            "revision": 1,
            "turn": 1,
            "observed_at": "2027-01-01T11:05:00Z",
            "source": "Simulated demo adapter (expired auth on Iris)",
            "simulated": True,
            "scope": "public_fixture",
            "purpose": "Demonstrates authentication expiry hold on Iris for Codex until re-verified.",
            "queued_instruction": None,
            "parent_session_uid": None,
            "source_evidence_refs": ["ev-auth-01"],
            "events": [
                {"at": "2027-01-01T10:40:00Z", "kind": "session_bound", "message": "Exact demo native session ID captured: demo-codex-003"},
                {"at": "2027-01-01T11:05:00Z", "kind": "auth_expired", "message": "Codex auth expired on Iris; checkpoint held for user-action re-verification"},
            ],
        },
    ]


def build_discovered_unknown_work() -> list[dict[str, Any]]:
    """Reported running work whose real native session identity is unavailable/unknown."""
    return [
        {
            "discovery_uid": "disc-agent-01",
            "project_uid": "prj-aire-python",
            "project_name": "Aire-Python",
            "brief_uid": "brf-demo-agent",
            "brief_code": "DEMO-AGENT",
            "worker_uid": "wrk-daisy",
            "coder": "unknown",
            "native_session_ref": None,
            "worktree_ref": None,
            "state": "reported_running_identity_unknown",
            "observed_at": "2027-01-01T11:54:00Z",
            "source": "Unverified worker heartbeat fixture",
            "scope": "public_fixture",
            "reason": (
                "Real native session identity is unavailable. A connected worker must inventory matching "
                "sessions and worktrees and attest ownership; Rialú must NEVER attach the latest session indiscriminately."
            ),
        },
        {
            "discovery_uid": "disc-rob-002",
            "project_uid": "prj-synth-002",
            "project_name": "Robotics Track 002",
            "brief_uid": "brf-rob-002",
            "brief_code": "DEMO-ROB-002",
            "worker_uid": "wrk-lily",
            "coder": "unknown",
            "native_session_ref": None,
            "worktree_ref": None,
            "state": "reported_running_identity_unknown",
            "observed_at": "2027-01-01T11:48:00Z",
            "source": "Unverified worker heartbeat fixture",
            "scope": "public_fixture",
            "reason": (
                "No attested native session ID or process ownership proof was returned. "
                "Create a bounded follow-on from pinned evidence instead of guessing a session."
            ),
        },
    ]


def build_initial_p04a_alerts() -> list[dict[str, Any]]:
    """Preserved P04a unattended workload findings (observation-only, zero cleanup actions)."""
    return [
        {
            "alert_uid": "alt-p04a-01",
            "title": "Idle container holding 4.2 GB RAM after run ended",
            "worker_uid": "wrk-poppy",
            "project_uid": "prj-aire",
            "project_name": "Aire",
            "workload_type": "container",
            "review_state": "unresolved",
            "expected_until": None,
            "observed_at": "2027-01-01T11:50:00Z",
            "coverage_note": "Container group aggregated as 1 finding (children not double-counted); Lava excluded from coverage due to stale heartbeat.",
            "signals": [
                "Parent experiment brief DEMO-EDUCATION ended 3h ago",
                "Zero GPU utilisation and <0.1% CPU over 90 minutes",
                "4.2 GB resident RAM still allocated by container cgroup",
            ],
            "resources": {"ram_gb": 4.2, "gpu_vram_gb": 0.0, "child_processes": 3},
            "scope": "public_fixture",
            "revision": 1,
        },
        {
            "alert_uid": "alt-p04a-02",
            "title": "Detached Python worker process without active brief lease",
            "worker_uid": "wrk-iris",
            "project_uid": "prj-rialu",
            "project_name": "Rialú",
            "workload_type": "host_process",
            "review_state": "unresolved",
            "expected_until": None,
            "observed_at": "2027-01-01T11:46:00Z",
            "coverage_note": "Single host process group; no automatic termination or cleanup exposed.",
            "signals": [
                "Process has no matching active Timire claim",
                "Holding 1.8 GB RAM while thermal margin on Iris is warm (82 C)",
            ],
            "resources": {"ram_gb": 1.8, "gpu_vram_gb": None, "child_processes": 1},
            "scope": "public_fixture",
            "revision": 1,
        },
    ]


def build_initial_ideas() -> list[dict[str, Any]]:
    """Preserved UX-001 one-sentence idea capture queue."""
    return [
        {
            "idea_uid": "idea-001",
            "sentence": "Compare local-attention save-transfer drift across 16-bit and 32-bit accumulator checkpoints.",
            "project_uid": "prj-aire",
            "project_name": "Aire",
            "status": "active",
            "created_at": "2027-01-01T09:15:00Z",
            "defer_reason": None,
            "scope": "public_fixture",
        },
        {
            "idea_uid": "idea-002",
            "sentence": "Audit whether MCode interactive terminal fallback can emit structured checkpoint markers.",
            "project_uid": "prj-rialu",
            "project_name": "Rialú",
            "status": "deferred",
            "created_at": "2026-12-31T18:20:00Z",
            "defer_reason": "Deferred until MCode CLI capability probe is qualified.",
            "scope": "public_fixture",
        },
        {
            "idea_uid": "idea-canary-01",
            "sentence": f"Restricted owner research seed ({RESTRICTED_CANARY_TOKEN}) — must not appear in contributor scope.",
            "project_uid": "prj-vespera-restricted",
            "project_name": "Vespera Private Canary",
            "status": "active",
            "created_at": "2027-01-01T11:00:00Z",
            "defer_reason": None,
            "scope": "restricted_owner_only",
        },
    ]


def build_initial_research() -> list[dict[str, Any]]:
    """Preserved UX-001 research notebooks with hypotheses, contradictions, missing evidence, non-merged recall."""
    return [
        {
            "notebook_uid": "nb-aire-01",
            "title": "Aire Save-Transfer Stability Investigation",
            "project_uid": "prj-aire",
            "project_name": "Aire",
            "scope": "public_fixture",
            "updated_at": "2027-01-01T11:10:00Z",
            "hypotheses": [
                "H1: Checkpoint serialisation drops local-attention rotary offset metadata on transfer.",
                "H2: Warm cache sharing in comparator runs masks a 1.5% baseline variance.",
            ],
            "contributions": [
                {"producer": "AGY (synthetic)", "at": "2027-01-01T10:20:00Z", "note": "Isolated divergence to post-save reload step in DEMO-SCALE."},
                {"producer": "Claude Code (synthetic)", "at": "2027-01-01T10:55:00Z", "note": "Disagreed with H1 alone; flagged comparator cache contamination in DEMO-COMPARATOR."},
            ],
            "contradictions": [
                "AGY attributes 4.1% drift to serialisation rounding; Claude Code attributes 1.5% to unisolated comparator cache."
            ],
            "missing_evidence": [
                "Cold-cache comparator rerun on Lily after reserved window closes.",
                "Exact tensor checksum before and after checkpoint write.",
            ],
            "related_unmerged": [
                {
                    "record_uid": "rec-overlap-01",
                    "title": "Aire Studio UI state transfer",
                    "reason": "Same word 'transfer' — different topic; never auto-merged.",
                }
            ],
        },
        {
            "notebook_uid": "nb-vespera-restricted",
            "title": f"Restricted Research Notebook ({RESTRICTED_CANARY_TOKEN})",
            "project_uid": "prj-vespera-restricted",
            "project_name": "Vespera Private Canary",
            "scope": "restricted_owner_only",
            "updated_at": "2027-01-01T11:52:00Z",
            "hypotheses": [f"Restricted canary hypothesis ({RESTRICTED_CANARY_TOKEN})."],
            "contributions": [],
            "contradictions": [],
            "missing_evidence": [],
            "related_unmerged": [],
        },
    ]


def build_initial_incoming_handoffs() -> list[dict[str, Any]]:
    """Structured chat handoff drafts ('Send it to Rialú') — editable drafts, never auto-launched."""
    return [
        {
            "handoff_uid": "ho-chat-001",
            "source_conversation_ref": "chat:synthetic-handoff-2027-01-01-a",
            "title": "Prepare isolated comparator rerun brief for Aire",
            "project_uid": "prj-aire",
            "project_name": "Aire",
            "brief_uid": "brf-demo-comparator",
            "suggested_brief_code": "DEMO-COMPARATOR · follow-on",
            "instruction": (
                "Draft a bounded corrective brief that flushes shared cache before comparator measurement "
                "and preserves existing blocked evidence. Stop for owner approval before dispatch."
            ),
            "suggested_coder": "auto",
            "suggested_worker": "auto",
            "permission_profile": "standard_coding",
            "source_evidence_refs": ["ev-comp-01"],
            "received_at": "2027-01-01T11:49:00Z",
            "scope": "public_fixture",
            "status": "draft_ready",
        },
        {
            "handoff_uid": "ho-chat-002",
            "source_conversation_ref": "chat:synthetic-handoff-2027-01-01-b",
            "title": "Exploratory read-only review (no repo required yet)",
            "project_uid": None,
            "project_name": None,
            "brief_uid": None,
            "suggested_brief_code": "EXPLORE-NOTES-01",
            "instruction": (
                "Review the published evidence for ASM Core determinism without creating a repository "
                "or modifying any worktree."
            ),
            "suggested_coder": "claude",
            "suggested_worker": "wrk-tulip",
            "permission_profile": "read_only_review",
            "source_evidence_refs": ["ev-core-01"],
            "received_at": "2027-01-01T11:51:00Z",
            "scope": "public_fixture",
            "status": "draft_ready",
        },
        {
            "handoff_uid": "ho-chat-canary",
            "source_conversation_ref": "chat:restricted-canary-handoff",
            "title": f"Restricted chat handoff ({RESTRICTED_CANARY_TOKEN})",
            "project_uid": "prj-vespera-restricted",
            "project_name": "Vespera Private Canary",
            "brief_uid": "brf-restricted-canary",
            "suggested_brief_code": "DEMO-RESTRICTED · follow-on",
            "instruction": f"Restricted canary instruction ({RESTRICTED_CANARY_TOKEN}).",
            "suggested_coder": "auto",
            "suggested_worker": "auto",
            "permission_profile": "read_only_review",
            "source_evidence_refs": ["ev-canary-01"],
            "received_at": "2027-01-01T11:53:00Z",
            "scope": "restricted_owner_only",
            "status": "draft_ready",
        },
    ]
