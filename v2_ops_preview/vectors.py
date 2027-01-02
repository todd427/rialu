"""
v2_ops_preview/vectors.py — Deterministic JSON request/response conformance
vectors for all shared `ops-preview/0.1` paths, including zero-coverage and
restricted-canary scenarios, for UI (UX-002) and Coder (CODER-001) track
interoperability.
"""

from __future__ import annotations

from typing import Any

from v2_ops_preview.contracts import CONTRACT_VERSION
from v2_ops_preview.fixtures import (
    RESTRICTED_CANARY_BRIEF_UID,
    RESTRICTED_CANARY_INVESTIGATION_UID,
    RESTRICTED_CANARY_PROJECT_UID,
    RESTRICTED_CANARY_SESSION_UID,
    RESTRICTED_CANARY_TOKEN,
)


def build_conformance_vectors() -> dict[str, Any]:
    """Return canonical request/expected-response conformance vectors for all shared preview paths."""
    return {
        "contract_version": CONTRACT_VERSION,
        "non_authoritative": True,
        "synthetic_only": True,
        "vectors": [
            {
                "id": "VEC-GET-PORTFOLIO-OWNER",
                "method": "GET",
                "path": "/portfolio?scope=owner&view=all",
                "coverage_mode": "default",
                "expected_http_status": 200,
                "expected_assertions": {
                    "contract_version": CONTRACT_VERSION,
                    "min_project_count": 172,
                    "coverage_completeness": "complete",
                    "contains_project_uid": RESTRICTED_CANARY_PROJECT_UID,
                    "attention_counts_briefs_not_projects": True,
                },
            },
            {
                "id": "VEC-GET-PORTFOLIO-ASSISTANT-NO-CANARY",
                "method": "GET",
                "path": "/portfolio?scope=assistant&view=all",
                "coverage_mode": "default",
                "expected_http_status": 200,
                "expected_assertions": {
                    "contract_version": CONTRACT_VERSION,
                    "forbids_substring": RESTRICTED_CANARY_TOKEN,
                    "forbids_project_uid": RESTRICTED_CANARY_PROJECT_UID,
                    "min_project_count": 171,
                },
            },
            {
                "id": "VEC-GET-PORTFOLIO-PARTIAL-SCAN",
                "method": "GET",
                "path": "/portfolio?scope=owner&view=all",
                "coverage_mode": "partial_scan",
                "expected_http_status": 200,
                "expected_assertions": {
                    "coverage_completeness": "partial",
                    "coverage_count": 40,
                    "coverage_total_known": 172,
                },
            },
            {
                "id": "VEC-GET-PORTFOLIO-ZERO-COVERAGE",
                "method": "GET",
                "path": "/portfolio?scope=owner&view=all",
                "coverage_mode": "zero_coverage",
                "expected_http_status": 200,
                "expected_assertions": {
                    "coverage_completeness": "zero",
                    "coverage_count": 0,
                    "coverage_total_known": 172,
                    "attention_count": 0,
                },
            },
            {
                "id": "VEC-GET-PORTFOLIO-CANARY-IDOR-DENIED",
                "method": "GET",
                "path": f"/portfolio/projects/{RESTRICTED_CANARY_PROJECT_UID}?scope=assistant",
                "coverage_mode": "default",
                "expected_http_status": 403,
                "expected_assertions": {
                    "forbids_substring": RESTRICTED_CANARY_TOKEN,
                },
            },
            {
                "id": "VEC-GET-SESSIONS-OWNER",
                "method": "GET",
                "path": "/sessions?scope=owner",
                "coverage_mode": "default",
                "expected_http_status": 200,
                "expected_assertions": {
                    "simulated_mixed_into_real": False,
                    "contains_observed_unknown_native_id": True,
                },
            },
            {
                "id": "VEC-GET-SESSIONS-ASSISTANT-NO-CANARY",
                "method": "GET",
                "path": "/sessions?scope=assistant",
                "coverage_mode": "default",
                "expected_http_status": 200,
                "expected_assertions": {
                    "forbids_session_uid": RESTRICTED_CANARY_SESSION_UID,
                    "simulated_mixed_into_real": False,
                },
            },
            {
                "id": "VEC-GET-WORKERS",
                "method": "GET",
                "path": "/workers?scope=owner",
                "coverage_mode": "default",
                "expected_http_status": 200,
                "expected_assertions": {
                    "worker_count": 7,
                    "rose_policy_excluded": True,
                    "lava_stale_unknown_resources": True,
                    "reservation_implied": False,
                    "quota_inferred_from_cpu_load": False,
                },
            },
            {
                "id": "VEC-GET-DECISIONS",
                "method": "GET",
                "path": "/decisions?scope=owner",
                "coverage_mode": "default",
                "expected_http_status": 200,
                "expected_assertions": {
                    "dec001_proposal_only": True,
                    "original_scientific_results_preserved": True,
                },
            },
            {
                "id": "VEC-POST-REVIEW-ACCEPT-BOUNDED-OWNER",
                "method": "POST",
                "path": "/review-intents?scope=owner",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_rev_accept_001",
                    "brief_uid": "brf_rialu_w9_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_rialu_w9_report",
                    "disposition": "accept_bounded",
                    "note": "Conformance vector bounded preview acceptance.",
                },
                "expected_http_status": 201,
                "expected_assertions": {
                    "status": "recorded_demo",
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                    "revision": 2,
                    "real_approval_granted": False,
                },
            },
            {
                "id": "VEC-POST-REVIEW-BLOCKED-ACCEPT-DENIED",
                "method": "POST",
                "path": "/review-intents?scope=owner",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_rev_blocked_001",
                    "brief_uid": "brf_aire_scale_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_aire_scale_report",
                    "disposition": "accept_bounded",
                },
                "expected_http_status": 403,
                "expected_assertions": {
                    "status": "denied",
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                },
            },
            {
                "id": "VEC-POST-REVIEW-FOLLOW-ON-ATOMIC",
                "method": "POST",
                "path": "/review-intents?scope=owner",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_rev_followon_001",
                    "brief_uid": "brf_aire_comp_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_aire_comp_report",
                    "disposition": "follow_on",
                    "note": "Create bounded comparator fix follow-on brief.",
                    "follow_on_intent": {
                        "instruction": "Isolate comparator fixture without mutating sealed gates.",
                        "coder": "auto",
                        "worker": "auto",
                        "permission_profile": "standard_coding",
                    },
                },
                "expected_http_status": 201,
                "expected_assertions": {
                    "status": "recorded_demo",
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                    "has_linked_intent_uid": True,
                },
            },
            {
                "id": "VEC-POST-REVIEW-DEFER-WITH-REVISIT",
                "method": "POST",
                "path": "/review-intents?scope=owner",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_rev_defer_001",
                    "brief_uid": "brf_asm_core_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_asm_core_report",
                    "disposition": "defer",
                    "note": "Defer until next weekly review.",
                    "revisit_at": "2027-01-08T12:00:00.000Z",
                },
                "expected_http_status": 201,
                "expected_assertions": {
                    "status": "recorded_demo",
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                },
            },
            {
                "id": "VEC-POST-REVIEW-CANARY-ASSISTANT-DENIED",
                "method": "POST",
                "path": "/review-intents?scope=assistant",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_rev_canary_001",
                    "brief_uid": RESTRICTED_CANARY_BRIEF_UID,
                    "expected_revision": 1,
                    "evidence_ref": "evd_canary_restricted_report",
                    "disposition": "request_revision",
                },
                "expected_http_status": 403,
                "expected_assertions": {
                    "status": "denied",
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                },
            },
            {
                "id": "VEC-POST-WORK-INTENT-CHAT-HANDOFF",
                "method": "POST",
                "path": "/work-intents?scope=owner",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_work_001",
                    "project_uid": "prj_aire_001",
                    "brief_uid": "brf_aire_edu_001",
                    "source_conversation_ref": "chat_synth_conv_001",
                    "instruction": "Prepare bounded evaluation script without touching live repos.",
                    "coder": "auto",
                    "worker": "auto",
                    "permission_profile": "standard_coding",
                    "source_evidence_refs": ["evd_aire_edu_report"],
                },
                "expected_http_status": 201,
                "expected_assertions": {
                    "status": "held",
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                },
            },
            {
                "id": "VEC-POST-SESSION-INTENT-MISSING-NATIVE-HELD",
                "method": "POST",
                "path": "/session-intents?scope=owner",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_ses_missing_001",
                    "session_uid": "ses_obs_aire_py_001",
                    "expected_revision": 1,
                    "operation": "resume",
                    "instruction": "Continue sweep.",
                },
                "expected_http_status": 201,
                "expected_assertions": {
                    "status": "held",
                    "binding_verified": False,
                    "fallback_to_latest_allowed": False,
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                },
            },
            {
                "id": "VEC-POST-SESSION-INTENT-CROSS-CODER-HANDOFF",
                "method": "POST",
                "path": "/session-intents?scope=owner",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_ses_handoff_001",
                    "session_uid": "ses_demo_cothu_001",
                    "expected_revision": 1,
                    "operation": "handoff",
                    "instruction": "Hand off from AGY on Poppy to Codex on Iris.",
                    "target_coder": "codex",
                    "target_worker": "wrk_iris",
                },
                "expected_http_status": 201,
                "expected_assertions": {
                    "status": "held",
                    "original_session_preserved": True,
                    "has_linked_intent_uid": True,
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                },
            },
            {
                "id": "VEC-POST-AUTH-INTENT-PROVIDER",
                "method": "POST",
                "path": "/auth-intents?scope=owner",
                "coverage_mode": "default",
                "request_body": {
                    "request_uid": "vec_req_auth_001",
                    "worker_uid": "wrk_poppy",
                    "coder": "codex",
                    "account_ref": "acct_synth_poppy_codex",
                    "method": "provider_account",
                },
                "expected_http_status": 201,
                "expected_assertions": {
                    "status": "held",
                    "real_challenge_url": None,
                    "real_device_code": None,
                    "credentials_logged": False,
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                },
            },
            {
                "id": "VEC-GET-W9-BRIDGE-EXPORT-CANARY-DENIED",
                "method": "GET",
                "path": f"/workspace-bridge/export/{RESTRICTED_CANARY_INVESTIGATION_UID}?scope=assistant&format=markdown",
                "coverage_mode": "default",
                "expected_http_status": 403,
                "expected_assertions": {
                    "forbids_substring": RESTRICTED_CANARY_TOKEN,
                },
            },
        ],
    }
