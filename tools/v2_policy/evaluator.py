"""Reference offline policy evaluator for Rialú v2.0 (contract 2.4.0, revision RIALU-000-R5).

Loads and validates `docs/v2/contracts/policy-v2.json` directly so the
machine-readable contract and executable reference specification stay locked
together.

Strict offline specification only (Python standard library only):
- No network listeners or sockets
- No subprocess launches
- No real credentials or custom cryptography
- Synthetic principals, fake clock, thread-safe simulated durable state
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from .models import (
    ActionRequest,
    BudgetApproval,
    CanonicalOperation,
    ClaimRecord,
    DecisionResult,
    Device,
    EmergencyTargetStatus,
    FakeClock,
    Grant,
    OutstandingOrder,
    OwnerConfirmation,
    PersistenceWriteError,
    PolicyCompatibilityError,
    Principal,
    Proposal,
    Receipt,
    ResourceLimits,
    SafetyInterlockPolicy,
    SyntheticTelemetrySample,
    VALID_OPERATION_KINDS,
    WorkerNode,
    canonical_approve_budget_operation,
    canonical_approve_safety_interlock_operation,
    canonical_authorise_grant_operation,
    canonical_direct_emergency_operation,
    canonical_direct_evaluate_operation,
    canonical_mark_claim_uncertain_operation,
    canonical_publication_freeze_operation,
    canonical_reconcile_persistence_operation,
    canonical_reconcile_uncertain_claim_operation,
    canonical_revoke_device_operation,
    canonical_revoke_principal_operation,
    compute_binding_digest,
    compute_budget_digest,
    compute_owner_confirmation_digest,
    format_utc,
    is_valid_id,
    is_valid_int_value,
    is_valid_number_value,
)
from .store import DurablePolicyStore

DEFAULT_POLICY_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "v2"
    / "contracts"
    / "policy-v2.json"
)

SUPPORTED_SCHEMA_PATTERN = re.compile(r"^2\.4\.[0-9]+$")
REQUIRED_ROLES = frozenset(
    {
        "owner",
        "research_assistant",
        "coding_agent",
        "hosted_service",
        "private_verifier",
        "scheduler",
        "worker",
        "publication_reviewer",
    }
)
REQUIRED_ACTIONS = frozenset(
    {
        "read",
        "propose",
        "authorise",
        "consume",
        "execute",
        "observe",
        "interact",
        "stop",
        "quarantine",
        "revoke",
        "resume",
        "export",
        "publish",
    }
)
REQUIRED_SURFACES = frozenset(
    {
        "hosted_public",
        "private_control",
        "worker_direct_emergency",
        "publisher_isolated",
    }
)
REQUIRED_SURFACE_FLAGS = frozenset(
    {
        "trusted_for_owner_approval",
        "trusted_for_execution_authority",
        "trusted_for_terminal",
        "trusted_for_admin",
    }
)
REQUIRED_NON_AUTHORITY_SIGNALS = frozenset(
    {
        "hosted_credential",
        "hosted_session",
        "provider_account",
        "network_membership",
        "repository_write",
        "queue_entry",
        "machine_heartbeat",
    }
)
REQUIRED_GRANT_BINDING_FIELDS = frozenset(
    {
        "request_id",
        "action",
        "project_id",
        "subject_id",
        "brief_revision",
        "repository",
        "commit",
        "target",
        "tool",
        "limits",
        "allowed_resources",
        "expires_at",
        "approval_epoch",
        "executor_role",
        "publication_epoch",
    }
)
VALID_RECOVERY_SCOPES = frozenset(
    {"worker_resume", "fleet_lockdown_release", "publication_unfreeze"}
)
VALID_EXECUTE_ROLES = frozenset({"worker", "coding_agent"})
NORMATIVE_FRESHNESS_CONSTS: dict[str, int] = {
    "max_auth_staleness_seconds": 60,
    "max_owner_confirmation_ttl_seconds": 60,
    "revocation_propagation_target_seconds": 30,
    "max_grant_ttl_seconds": 900,
    "max_interact_ttl_seconds": 900,
}
NORMATIVE_CEILING_INT_CONSTS: dict[str, int] = {
    "max_runtime_seconds": 259200,
    "max_gpus": 2,
}


def _has_project_scope(principal: Any, project_id: Any) -> bool:
    """Return True iff principal has a valid collection of string project IDs containing project_id."""
    if not isinstance(principal, Principal) or not is_valid_id(project_id):
        return False
    projects = principal.assigned_projects
    if not isinstance(projects, (set, frozenset, list, tuple)):
        return False
    return any(isinstance(p, str) and p == project_id for p in projects)


def _require_non_empty_str_list(value: Any, name: str, *, min_len: int = 1) -> list[str]:
    if not isinstance(value, list) or len(value) < min_len:
        raise PolicyCompatibilityError(f"Policy field {name!r} must be a non-empty list")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise PolicyCompatibilityError(f"Policy field {name!r} contains invalid entry {item!r}")
        out.append(item)
    if len(set(out)) != len(out):
        raise PolicyCompatibilityError(f"Policy field {name!r} contains duplicate entries")
    return out


def _require_exact_keys(obj: Any, expected: set[str], section_name: str) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise PolicyCompatibilityError(f"Policy {section_name} must be an object")
    keys = set(obj.keys())
    missing = expected - keys
    if missing:
        raise PolicyCompatibilityError(
            f"Policy {section_name} missing required keys {sorted(missing)}"
        )
    extra = keys - expected
    if extra:
        raise PolicyCompatibilityError(
            f"Policy {section_name} contains unexpected extra keys {sorted(extra)}"
        )
    return obj


def _require_allowed_keys(
    obj: Any, required: set[str], allowed: set[str], section_name: str
) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise PolicyCompatibilityError(f"Policy {section_name} must be an object")
    keys = set(obj.keys())
    missing = required - keys
    if missing:
        raise PolicyCompatibilityError(
            f"Policy {section_name} missing required keys {sorted(missing)}"
        )
    extra = keys - allowed
    if extra:
        raise PolicyCompatibilityError(
            f"Policy {section_name} contains unexpected extra keys {sorted(extra)}"
        )
    return obj


def validate_policy_data(policy: Any) -> None:
    """Validate policy compatibility and every mandatory R4 contract invariant recursively."""
    if not isinstance(policy, dict):
        raise PolicyCompatibilityError("Policy document must be a JSON object")

    required_top_keys = {
        "schema_version",
        "policy_id",
        "policy_revision",
        "status",
        "compatibility",
        "default_decision",
        "deny_unspecified_actions",
        "deny_cross_project",
        "roles",
        "actions",
        "trust_surfaces",
        "allowed_authority_signals",
        "non_authority_signals",
        "owner_confirmation_contract",
        "freshness_and_revocation",
        "dispatch_contract",
        "required_grant_bindings",
        "resource_ceilings",
        "emergency_actions",
        "emergency_precedence",
        "recovery_scopes",
        "safety_interlock_contract",
        "publication_controls",
        "conflict_rules",
        "receipt_requirements",
        "matrix",
    }
    missing = required_top_keys - set(policy.keys())
    if missing:
        raise PolicyCompatibilityError(
            f"Incompatible policy data: missing required sections {sorted(missing)}"
        )
    extra_top = set(policy.keys()) - required_top_keys
    if extra_top:
        raise PolicyCompatibilityError(
            f"Incompatible policy data: unexpected top-level sections {sorted(extra_top)}"
        )

    schema_version = policy.get("schema_version")
    if not isinstance(schema_version, str) or not SUPPORTED_SCHEMA_PATTERN.match(schema_version):
        raise PolicyCompatibilityError(
            f"Incompatible policy schema_version {schema_version!r}; evaluator requires 2.4.x"
        )

    if not is_valid_id(policy.get("policy_id")):
        raise PolicyCompatibilityError("Policy policy_id must be a non-empty trimmed string")
    if policy.get("policy_revision") != "RIALU-000-R4":
        raise PolicyCompatibilityError(
            f"Incompatible policy_revision {policy.get('policy_revision')!r}; expected 'RIALU-000-R4'"
        )
    if policy.get("status") not in ("proposed-for-owner-review", "accepted", "superseded"):
        raise PolicyCompatibilityError(f"Invalid policy status {policy.get('status')!r}")

    compat = _require_exact_keys(
        policy.get("compatibility"),
        {
            "supported_schema_major_minor",
            "supersedes_schema_version",
            "backward_compatible_with_v2_0",
            "backward_compatible_with_v2_1",
            "backward_compatible_with_v2_2",
            "backward_compatible_with_v2_3",
            "reject_incompatible_policy_data",
            "breaking_changes",
        },
        "compatibility",
    )
    if compat.get("supported_schema_major_minor") != "2.4":
        raise PolicyCompatibilityError("Policy compatibility.supported_schema_major_minor must be '2.4'")
    if compat.get("supersedes_schema_version") != "2.3.0":
        raise PolicyCompatibilityError("Policy compatibility.supersedes_schema_version must be '2.3.0'")
    if compat.get("reject_incompatible_policy_data") is not True:
        raise PolicyCompatibilityError("Policy must reject incompatible policy data")
    if compat.get("backward_compatible_with_v2_0") is not False:
        raise PolicyCompatibilityError("Policy must mark backward_compatible_with_v2_0=false")
    if compat.get("backward_compatible_with_v2_1") is not False:
        raise PolicyCompatibilityError("Policy must mark backward_compatible_with_v2_1=false")
    if compat.get("backward_compatible_with_v2_2") is not False:
        raise PolicyCompatibilityError("Policy must mark backward_compatible_with_v2_2=false")
    if compat.get("backward_compatible_with_v2_3") is not False:
        raise PolicyCompatibilityError("Policy must mark backward_compatible_with_v2_3=false")
    _require_non_empty_str_list(compat.get("breaking_changes"), "compatibility.breaking_changes", min_len=1)

    if policy.get("default_decision") != "deny":
        raise PolicyCompatibilityError("Policy default_decision must be 'deny'")
    if policy.get("deny_unspecified_actions") is not True:
        raise PolicyCompatibilityError("Policy deny_unspecified_actions must be true")
    if policy.get("deny_cross_project") is not True:
        raise PolicyCompatibilityError("Policy deny_cross_project must be true")

    roles_list = _require_non_empty_str_list(policy.get("roles"), "roles", min_len=len(REQUIRED_ROLES))
    if set(roles_list) != REQUIRED_ROLES:
        raise PolicyCompatibilityError("Policy roles do not match required 8-role contract")
    actions_list = _require_non_empty_str_list(policy.get("actions"), "actions", min_len=len(REQUIRED_ACTIONS))
    if set(actions_list) != REQUIRED_ACTIONS:
        raise PolicyCompatibilityError("Policy actions do not match required 13-action contract")

    # Trust surfaces validation
    trust_surfaces = policy.get("trust_surfaces")
    if not isinstance(trust_surfaces, dict) or not REQUIRED_SURFACES.issubset(set(trust_surfaces.keys())):
        raise PolicyCompatibilityError("Policy trust_surfaces missing required surfaces")
    for s_name, s_cfg in trust_surfaces.items():
        if not is_valid_id(s_name):
            raise PolicyCompatibilityError(f"Malformed trust_surface entry {s_name!r}")
        _require_exact_keys(s_cfg, set(REQUIRED_SURFACE_FLAGS), f"trust_surfaces.{s_name}")
        for flag_name in REQUIRED_SURFACE_FLAGS:
            if not isinstance(s_cfg[flag_name], bool):
                raise PolicyCompatibilityError(f"trust_surface {s_name}.{flag_name} must be boolean")
    if any(trust_surfaces["hosted_public"].values()):
        raise PolicyCompatibilityError("hosted_public trust surface must have all trust flags false")
    if not all(trust_surfaces["private_control"].values()):
        raise PolicyCompatibilityError("private_control trust surface must have all trust flags true")
    if (
        trust_surfaces["worker_direct_emergency"]["trusted_for_execution_authority"] is not False
        or trust_surfaces["worker_direct_emergency"]["trusted_for_terminal"] is not False
        or trust_surfaces["worker_direct_emergency"]["trusted_for_owner_approval"] is not True
        or trust_surfaces["worker_direct_emergency"]["trusted_for_admin"] is not True
    ):
        raise PolicyCompatibilityError("worker_direct_emergency trust surface flags invalid")
    if any(trust_surfaces["publisher_isolated"].values()):
        raise PolicyCompatibilityError("publisher_isolated trust surface must have all trust flags false")

    # Allowed & non-authority signals validation (strict disjoint allowlist)
    allowed_signals = _require_non_empty_str_list(
        policy.get("allowed_authority_signals"),
        "allowed_authority_signals",
        min_len=1,
    )
    if "private_identity" not in allowed_signals:
        raise PolicyCompatibilityError("Policy allowed_authority_signals must include 'private_identity'")
    nas_list = _require_non_empty_str_list(
        policy.get("non_authority_signals"),
        "non_authority_signals",
        min_len=len(REQUIRED_NON_AUTHORITY_SIGNALS),
    )
    if not REQUIRED_NON_AUTHORITY_SIGNALS.issubset(set(nas_list)):
        raise PolicyCompatibilityError("Policy non_authority_signals missing mandatory signals")
    if set(allowed_signals) & set(nas_list):
        raise PolicyCompatibilityError("Policy allowed_authority_signals and non_authority_signals must be disjoint")

    # OwnerConfirmation canonical contract validation (strict exact keys)
    oc_bool_keys = (
        "require_canonical_operation_binding",
        "require_single_use_proof_persistence",
        "require_monotonic_epoch_binding",
        "require_bounded_proof_lifetime_on_all_paths",
        "separate_proof_creation_from_verifier",
        "forbid_cross_operation_reuse",
        "do_not_consume_proof_on_denied_mutation",
        "require_direct_owner_device_proof_attribution_match",
        "fail_closed_on_malformed_confirmation_components",
    )
    oc_cfg = _require_exact_keys(
        policy.get("owner_confirmation_contract"),
        set(oc_bool_keys) | {"max_owner_confirmation_ttl_seconds", "local_safety_exceptions"},
        "owner_confirmation_contract",
    )
    for bool_key in oc_bool_keys:
        if oc_cfg.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy owner_confirmation_contract.{bool_key} must be true")
    if (
        not is_valid_int_value(oc_cfg.get("max_owner_confirmation_ttl_seconds"))
        or oc_cfg["max_owner_confirmation_ttl_seconds"] != 60
    ):
        raise PolicyCompatibilityError("Invalid owner_confirmation_contract.max_owner_confirmation_ttl_seconds")
    _require_non_empty_str_list(
        oc_cfg.get("local_safety_exceptions"),
        "owner_confirmation_contract.local_safety_exceptions",
        min_len=1,
    )

    # Freshness and revocation validation (strict exact keys)
    freshness_int_keys = (
        "max_auth_staleness_seconds",
        "max_owner_confirmation_ttl_seconds",
        "revocation_propagation_target_seconds",
        "max_grant_ttl_seconds",
        "max_interact_ttl_seconds",
        "telemetry_stale_after_seconds",
        "capacity_stale_after_seconds",
    )
    freshness_bool_keys = (
        "deny_at_grant_expiry",
        "fail_closed_on_stale_auth",
        "fail_closed_on_clock_rollback",
        "fail_closed_on_missing_worker_sync",
        "enforce_worker_revocation_epoch",
        "preserve_running_jobs_on_accidental_disconnect",
        "quarantine_reconnecting_worker_under_lockdown",
        "reconcile_outstanding_orders_on_reconnect",
    )
    freshness = _require_exact_keys(
        policy.get("freshness_and_revocation"),
        set(freshness_int_keys)
        | set(freshness_bool_keys)
        | {"auth_freshness_interval_semantics", "grant_validity_interval_semantics", "live_sla_claimed"},
        "freshness_and_revocation",
    )
    for int_key in freshness_int_keys:
        if not is_valid_int_value(freshness.get(int_key)) or freshness[int_key] <= 0:
            raise PolicyCompatibilityError(f"Invalid {int_key}")
    for const_key, expected_val in NORMATIVE_FRESHNESS_CONSTS.items():
        if freshness[const_key] != expected_val:
            raise PolicyCompatibilityError(
                f"Policy freshness_and_revocation.{const_key} must equal normative const {expected_val}, got {freshness[const_key]!r}"
            )
    if freshness["max_owner_confirmation_ttl_seconds"] != oc_cfg["max_owner_confirmation_ttl_seconds"]:
        raise PolicyCompatibilityError(
            "freshness_and_revocation.max_owner_confirmation_ttl_seconds must match owner_confirmation_contract"
        )
    if freshness.get("auth_freshness_interval_semantics") != "closed_0_to_max_seconds":
        raise PolicyCompatibilityError("Invalid auth_freshness_interval_semantics")
    if freshness.get("grant_validity_interval_semantics") != "half_open_issued_inclusive_expiry_exclusive":
        raise PolicyCompatibilityError("Invalid grant_validity_interval_semantics")
    for bool_key in freshness_bool_keys:
        if freshness.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy freshness_and_revocation.{bool_key} must be true")
    if freshness.get("live_sla_claimed") is not False:
        raise PolicyCompatibilityError("Offline policy must not claim a live SLA")

    # Dispatch contract validation (strict exact keys incl. R4 authenticated completion & terminal lineage)
    dispatch_true_keys = (
        "require_timire_claim_before_execute",
        "require_trusted_local_authority_for_grant",
        "require_trusted_local_authority_for_claim",
        "require_worker_identity_binding",
        "require_executor_role_binding",
        "require_unique_run_id",
        "require_authoritative_run_id_before_start",
        "require_attempt_id_binding",
        "forbid_worker_identity_substitution",
        "require_authoritative_dispatch_payload",
        "reclaim_expired_unstarted_claims",
        "never_reclaim_uncertain_launch_claims",
        "require_authenticated_completion",
        "require_completion_attempt_and_role_match",
        "require_completion_audit_receipt",
        "forbid_completion_clock_rollback",
        "verify_terminal_lineage_timestamps_and_identity",
    )
    dispatch = _require_exact_keys(
        policy.get("dispatch_contract"),
        set(dispatch_true_keys)
        | {
            "run_id_assignment_stage",
            "allow_direct_execution_shortcut",
            "allow_caller_claim_flag_substitution",
            "max_claims_per_grant",
            "max_starts_per_grant",
        },
        "dispatch_contract",
    )
    for bool_key in dispatch_true_keys:
        if dispatch.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy dispatch_contract.{bool_key} must be true")
    if dispatch.get("run_id_assignment_stage") != "approval":
        raise PolicyCompatibilityError("Policy dispatch_contract.run_id_assignment_stage must be 'approval'")
    if dispatch.get("allow_direct_execution_shortcut") is not False:
        raise PolicyCompatibilityError("Policy must forbid direct execution shortcuts")
    if dispatch.get("allow_caller_claim_flag_substitution") is not False:
        raise PolicyCompatibilityError("Policy must forbid caller claim flag substitution")
    if (
        not is_valid_int_value(dispatch.get("max_claims_per_grant"))
        or dispatch["max_claims_per_grant"] != 1
        or not is_valid_int_value(dispatch.get("max_starts_per_grant"))
        or dispatch["max_starts_per_grant"] != 1
    ):
        raise PolicyCompatibilityError("Policy must enforce max 1 claim and 1 start per grant")

    # Required grant bindings validation
    rgb = _require_non_empty_str_list(
        policy.get("required_grant_bindings"),
        "required_grant_bindings",
        min_len=len(REQUIRED_GRANT_BINDING_FIELDS),
    )
    if not REQUIRED_GRANT_BINDING_FIELDS.issubset(set(rgb)):
        raise PolicyCompatibilityError("Policy required_grant_bindings missing mandatory fields")

    # Resource ceilings validation (strict exact keys)
    ceilings_true_keys = (
        "enforce_budget_approval_on_all_actions",
        "enforce_cumulative_budget_accounting",
        "forbid_budget_approval_overwrite",
        "forbid_budget_approval_substitution",
        "enforce_machine_capacity_profile",
    )
    ceilings = _require_exact_keys(
        policy.get("resource_ceilings"),
        set(ceilings_true_keys)
        | {
            "max_runtime_seconds",
            "default_cost_eur",
            "require_explicit_budget_approval_above_eur",
            "max_gpus",
            "allow_arbitrary_shell",
        },
        "resource_ceilings",
    )
    if ceilings.get("allow_arbitrary_shell") is not False:
        raise PolicyCompatibilityError("Policy must deny arbitrary shell")
    for const_key, expected_val in NORMATIVE_CEILING_INT_CONSTS.items():
        if not is_valid_int_value(ceilings.get(const_key)) or ceilings[const_key] != expected_val:
            raise PolicyCompatibilityError(
                f"Policy resource_ceilings.{const_key} must equal normative const {expected_val}, got {ceilings.get(const_key)!r}"
            )
    if not is_valid_number_value(ceilings.get("default_cost_eur")) or float(ceilings["default_cost_eur"]) != 0.0:
        raise PolicyCompatibilityError("R4 policy default_cost_eur must be 0.0")
    if (
        not is_valid_number_value(ceilings.get("require_explicit_budget_approval_above_eur"))
        or float(ceilings["require_explicit_budget_approval_above_eur"]) != 0.0
    ):
        raise PolicyCompatibilityError("R4 policy require_explicit_budget_approval_above_eur must be 0.0")
    for bool_key in ceilings_true_keys:
        if ceilings.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy resource_ceilings.{bool_key} must be true")

    # Emergency, recovery, interlock, publication, conflict sections (strict exact keys)
    emerg_actions = _require_non_empty_str_list(policy.get("emergency_actions"), "emergency_actions", min_len=4)
    if not set(emerg_actions).issubset(REQUIRED_ACTIONS):
        raise PolicyCompatibilityError("Policy emergency_actions contains unknown action")
    emerg_prec_keys = (
        "preempts_ordinary_dispatch",
        "bypass_hosted_service",
        "bypass_scheduler",
        "atomic_fleet_lockdown_before_worker_handling",
        "requires_per_worker_ack",
        "unreachable_reported_as_unconfirmed",
        "deny_unregistered_emergency_targets",
        "durable_across_restart",
        "requires_separate_authorised_resume",
        "preserve_outstanding_orders_across_restart",
    )
    emerg_prec = _require_exact_keys(
        policy.get("emergency_precedence"), set(emerg_prec_keys), "emergency_precedence"
    )
    for bool_key in emerg_prec_keys:
        if emerg_prec.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy emergency_precedence.{bool_key} must be true")

    scopes_true_keys = (
        "require_single_use_grant_per_scope",
        "invalidate_pre_emergency_approvals_and_claims",
        "invalidate_pre_emergency_resume_grants",
        "block_ordinary_approval_during_lockdown",
        "unify_direct_evaluate_and_helper_recovery_checks",
        "do_not_consume_authority_on_denied_mutation",
    )
    scopes = _require_exact_keys(
        policy.get("recovery_scopes"),
        set(scopes_true_keys) | {"allowed_scopes", "allow_caller_flag_scope_widening"},
        "recovery_scopes",
    )
    if (
        not isinstance(scopes.get("allowed_scopes"), list)
        or len(scopes["allowed_scopes"]) != len(VALID_RECOVERY_SCOPES)
        or set(scopes["allowed_scopes"]) != VALID_RECOVERY_SCOPES
    ):
        raise PolicyCompatibilityError("Policy recovery_scopes.allowed_scopes invalid")
    if scopes.get("allow_caller_flag_scope_widening") is not False:
        raise PolicyCompatibilityError("Policy must forbid caller flag scope widening")
    for bool_key in scopes_true_keys:
        if scopes.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy recovery_scopes.{bool_key} must be true")

    interlock_true_keys = (
        "require_pre_approved_policy",
        "require_authenticated_bound_worker_principal",
        "reject_revoked_interlock_approver",
        "block_interlock_approval_during_lockdown",
        "forbid_interlock_policy_overwrite",
        "enforce_monotonic_clock_watermark",
    )
    interlock_false_keys = (
        "halt_on_unknown_telemetry",
        "halt_on_stale_telemetry",
        "real_hardware_thresholds_selected",
    )
    interlock_cfg = _require_exact_keys(
        policy.get("safety_interlock_contract"),
        set(interlock_true_keys) | set(interlock_false_keys),
        "safety_interlock_contract",
    )
    for bool_key in interlock_true_keys:
        if interlock_cfg.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy safety_interlock_contract.{bool_key} must be true")
    for false_key in interlock_false_keys:
        if interlock_cfg.get(false_key) is not False:
            raise PolicyCompatibilityError(f"Policy safety_interlock_contract.{false_key} must be false")

    pub_true_keys = (
        "requires_immutable_extract",
        "requires_owner_extract_approval",
        "requires_publication_reviewer_role",
        "must_check_publication_freeze",
        "enforce_freeze_and_extract_on_publisher_export",
        "enforce_freeze_and_epoch_by_publisher_role_not_alias",
        "require_approved_destination_match",
        "invalidate_pre_freeze_publication_grants",
    )
    pub_cfg = _require_exact_keys(
        policy.get("publication_controls"),
        set(pub_true_keys) | {"automatic_public_feed_allowed", "unfreeze_authorises_publication"},
        "publication_controls",
    )
    for bool_key in pub_true_keys:
        if pub_cfg.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy publication_controls.{bool_key} must be true")
    if (
        pub_cfg.get("automatic_public_feed_allowed") is not False
        or pub_cfg.get("unfreeze_authorises_publication") is not False
    ):
        raise PolicyCompatibilityError("Policy publication_controls flags invalid")

    conflict_cfg = _require_exact_keys(
        policy.get("conflict_rules"),
        {
            "authoritative_source_for_decisions",
            "authoritative_source_for_permissions",
            "hosted_imports_treated_as_untrusted",
            "last_writer_wins_for_decisions",
            "last_writer_wins_for_permissions",
            "late_start_reopens_finished_run",
            "older_terminal_event_overwrites_newer_terminal_state",
        },
        "conflict_rules",
    )
    if (
        conflict_cfg.get("authoritative_source_for_decisions") != "private_verifier"
        or conflict_cfg.get("authoritative_source_for_permissions") != "private_verifier"
        or conflict_cfg.get("hosted_imports_treated_as_untrusted") is not True
        or conflict_cfg.get("last_writer_wins_for_decisions") is not False
        or conflict_cfg.get("last_writer_wins_for_permissions") is not False
        or conflict_cfg.get("late_start_reopens_finished_run") is not False
        or conflict_cfg.get("older_terminal_event_overwrites_newer_terminal_state") is not False
    ):
        raise PolicyCompatibilityError("Policy conflict_rules flags invalid")

    # Receipt requirements validation (strict exact keys incl. R4 uncertain-claim safeguard)
    rcpt_true_keys = (
        "survive_hosted_loss",
        "deduplicate_by_receipt_id",
        "reject_conflicting_receipt_id",
        "preserve_out_of_order_history",
        "deterministic_equal_timestamp_ordering",
        "avoid_provisional_success_receipts",
        "block_authority_increase_on_persistence_failure",
        "allow_local_emergency_on_persistence_failure",
        "atomic_pending_reconciliation_buffering",
        "require_reconciliation_after_degraded_persistence",
        "block_uncertain_claim_release_while_reconciliation_required",
    )
    rcpt_req = _require_exact_keys(
        policy.get("receipt_requirements"),
        set(rcpt_true_keys)
        | {"required_fields", "public_evidence_allowlist", "forbidden_content_keys", "redaction_sentinel"},
        "receipt_requirements",
    )
    _require_non_empty_str_list(rcpt_req.get("required_fields"), "receipt_requirements.required_fields", min_len=10)
    _require_non_empty_str_list(
        rcpt_req.get("public_evidence_allowlist"), "receipt_requirements.public_evidence_allowlist", min_len=5
    )
    _require_non_empty_str_list(
        rcpt_req.get("forbidden_content_keys"), "receipt_requirements.forbidden_content_keys", min_len=5
    )
    if not isinstance(rcpt_req.get("redaction_sentinel"), str) or not rcpt_req["redaction_sentinel"].strip():
        raise PolicyCompatibilityError("Invalid receipt_requirements.redaction_sentinel")
    for bool_key in rcpt_true_keys:
        if rcpt_req.get(bool_key) is not True:
            raise PolicyCompatibilityError(f"Policy receipt_requirements.{bool_key} must be true")

    # Matrix completeness, strict allowed keys, & surface validity validation
    matrix = policy.get("matrix")
    if not isinstance(matrix, dict) or set(matrix.keys()) != REQUIRED_ROLES:
        raise PolicyCompatibilityError("Policy matrix must define exactly the 8 required roles")
    valid_surface_names = set(trust_surfaces.keys())
    matrix_opt_bools = (
        "requires_separate_device_auth",
        "requires_owner_confirmation",
        "self_only_local_containment",
        "requires_project_scope",
        "requires_grant",
        "requires_timire_claim",
        "requires_fresh_auth_state",
    )
    matrix_allowed_rule_keys = {"allow", "surfaces", "notes"} | set(matrix_opt_bools)
    for role in REQUIRED_ROLES:
        role_rules = matrix.get(role)
        if not isinstance(role_rules, dict) or set(role_rules.keys()) != REQUIRED_ACTIONS:
            raise PolicyCompatibilityError(f"Policy matrix for role {role!r} must define all 13 actions")
        for action in REQUIRED_ACTIONS:
            rule = _require_allowed_keys(
                role_rules.get(action),
                {"allow"},
                matrix_allowed_rule_keys,
                f"matrix.{role}.{action}",
            )
            if not isinstance(rule.get("allow"), bool):
                raise PolicyCompatibilityError(f"Policy matrix missing boolean rule for {role}.{action}")
            if "notes" in rule and not isinstance(rule["notes"], str):
                raise PolicyCompatibilityError(f"Matrix {role}.{action}.notes must be a string")
            if "surfaces" in rule:
                if not isinstance(rule["surfaces"], list):
                    raise PolicyCompatibilityError(f"Matrix {role}.{action}.surfaces must be a list")
                for surf in rule["surfaces"]:
                    if not isinstance(surf, str) or surf not in valid_surface_names:
                        raise PolicyCompatibilityError(
                            f"Matrix {role}.{action} references undeclared trust surface {surf!r}"
                        )
            if rule["allow"] and not rule.get("surfaces"):
                raise PolicyCompatibilityError(
                    f"Matrix {role}.{action} allows action without declaring valid trust surfaces"
                )
            for opt_bool in matrix_opt_bools:
                if opt_bool in rule and not isinstance(rule[opt_bool], bool):
                    raise PolicyCompatibilityError(f"Matrix {role}.{action}.{opt_bool} must be boolean")

    # Normative role-separation guards in matrix
    if matrix["worker"]["stop"].get("self_only_local_containment") is not True:
        raise PolicyCompatibilityError("worker.stop must declare self_only_local_containment=true")
    if matrix["worker"]["quarantine"].get("self_only_local_containment") is not True:
        raise PolicyCompatibilityError("worker.quarantine must declare self_only_local_containment=true")
    for pv_act in ("authorise", "quarantine", "revoke"):
        if matrix["private_verifier"][pv_act].get("requires_owner_confirmation") is not True:
            raise PolicyCompatibilityError(
                f"private_verifier.{pv_act} must declare requires_owner_confirmation=true"
            )


class PolicyEvaluator:
    """Fail-closed offline reference evaluator for the Rialú v2.0 (R4) authority policy."""

    def __init__(
        self,
        *,
        policy_path: Path | str = DEFAULT_POLICY_PATH,
        store: Optional[DurablePolicyStore] = None,
        clock: Optional[FakeClock] = None,
    ) -> None:
        self.policy_path = Path(policy_path)
        try:
            with self.policy_path.open("r", encoding="utf-8") as fh:
                self.policy: dict[str, Any] = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            raise PolicyCompatibilityError(f"Failed to load policy file: {exc}") from exc

        validate_policy_data(self.policy)

        self.clock = clock or FakeClock()
        self.store = store or DurablePolicyStore(
            auth_state_refreshed_at=self.clock.now_ts
        )
        self._forbidden_keys = frozenset(
            k.lower()
            for k in self.policy["receipt_requirements"]["forbidden_content_keys"]
        )
        self._public_allowlist = frozenset(
            self.policy["receipt_requirements"]["public_evidence_allowlist"]
        )
        self._redaction_sentinel = str(
            self.policy["receipt_requirements"]["redaction_sentinel"]
        )
        self._allowed_authority_signals = frozenset(self.policy["allowed_authority_signals"])
        self._non_authority_signals = frozenset(self.policy["non_authority_signals"])
        self._required_grant_bindings = tuple(self.policy["required_grant_bindings"])

    # ── Watermark & Degraded-Ack Helpers ─────────────────────────────────────

    def _observe_raw_clock(self) -> float:
        """Return raw (unclamped) clock observation without modifying monotonic watermarks."""
        return float(self.clock.now_ts)

    def _is_clock_rolled_back(self, raw_now: Optional[float] = None) -> bool:
        """Return True iff raw clock observation precedes last_observed_ts or auth_state_refreshed_at."""
        now = self._observe_raw_clock() if raw_now is None else float(raw_now)
        if self.store.last_observed_ts is not None and now < float(self.store.last_observed_ts):
            return True
        if (
            is_valid_number_value(self.store.auth_state_refreshed_at)
            and now < float(self.store.auth_state_refreshed_at)
        ):
            return True
        return False

    def _monotonic_event_ts(self, *, min_ts: Optional[float] = None) -> float:
        """Return authoritative monotonic effective timestamp for ordered lineage events.

        Separates raw clock observations from monotonic effective terminal/event
        timestamps so legitimate restrictive operations (emergency stop, reconnect
        order reconciliation, revocation) remain possible under host clock rollback
        while preserving strictly monotonic lineage without refreshing authority.
        """
        raw_now = self._observe_raw_clock()
        effective = raw_now
        if self.store.last_observed_ts is not None and float(self.store.last_observed_ts) > effective:
            effective = float(self.store.last_observed_ts)
        if min_ts is not None and is_valid_number_value(min_ts) and float(min_ts) > effective:
            effective = float(min_ts)
        if self.store.last_observed_ts is None or effective > float(self.store.last_observed_ts):
            self.store.last_observed_ts = effective
        return effective

    def _run_monotonic_floor(self, run_ids: list[str]) -> Optional[float]:
        """Return max(executed_at, latest_ts) across the specified run_ids for monotonic termination."""
        floor: Optional[float] = None
        for rid in run_ids:
            run_rec = self.store.runs.get(rid)
            if not isinstance(run_rec, dict):
                continue
            lts = run_rec.get("latest_ts")
            if is_valid_number_value(lts):
                val = float(lts)
                floor = val if floor is None else max(floor, val)
            gid = run_rec.get("grant_id")
            exec_rec = self.store.executed_grants.get(gid) if isinstance(gid, str) else None
            if isinstance(exec_rec, dict):
                ets = exec_rec.get("executed_at")
                if is_valid_number_value(ets):
                    val = float(ets)
                    floor = val if floor is None else max(floor, val)
        return floor

    def _advance_clock_watermark(self) -> float:
        """Advance monotonic clock watermark and return the raw observed clock timestamp."""
        now = self._observe_raw_clock()
        if self.store.last_observed_ts is None or now > self.store.last_observed_ts:
            self.store.last_observed_ts = now
        return now

    def _apply_degraded_tx_outcome(
        self, res: DecisionResult, tx_info: dict[str, Any]
    ) -> DecisionResult:
        """Adjust a DecisionResult truthfully AFTER transaction exit."""
        if tx_info["durable_ack"]:
            return res
        disposition = "local_effect_unpersisted" if res.allowed else "denied_degraded_persistence"
        return DecisionResult(
            allowed=res.allowed,
            decision=res.decision,
            reason_code=res.reason_code,
            disposition=disposition,
            receipt=res.receipt,
            details={
                **res.details,
                "durable_ack": False,
                "persistence_degraded": True,
                "reconciliation_required": True,
            },
            durable_ack=False,
            persistence_degraded=True,
        )

    # ── Evidence & Receipt Helpers ───────────────────────────────────────────

    def sanitize_public_evidence(self, raw: Optional[dict[str, Any]]) -> dict[str, Any]:
        """Keep only allowlisted safe public evidence keys and strip forbidden keys."""
        if not raw:
            return {}
        clean: dict[str, Any] = {}
        for k, v in raw.items():
            kl = str(k).lower()
            if any(bad in kl for bad in self._forbidden_keys):
                continue
            if k not in self._public_allowlist:
                continue
            if isinstance(v, (str, int, float, bool)) or v is None:
                clean[k] = v
            elif isinstance(v, list):
                clean[k] = [
                    item for item in v
                    if isinstance(item, (str, int, float, bool)) or item is None
                ]
        return clean

    def redact_evidence_view(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Return a safe diagnostic copy replacing forbidden keys with the redaction sentinel."""
        out: dict[str, Any] = {}
        for k, v in raw.items():
            kl = str(k).lower()
            if any(bad in kl for bad in self._forbidden_keys):
                out[k] = self._redaction_sentinel
            elif isinstance(v, dict):
                out[k] = self.redact_evidence_view(v)
            else:
                out[k] = v
        return out

    def _build_receipt(
        self,
        req: ActionRequest,
        *,
        allowed: bool,
        reason_code: str,
        disposition: str,
        details: Optional[dict[str, Any]] = None,
        receipt_id: Optional[str] = None,
        occurrence_ts: Optional[float] = None,
        attempt_id: Optional[str] = None,
        grant_id: Optional[str] = None,
        claim_id: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> Receipt:
        now = self.clock.now_ts
        occ = now if occurrence_ts is None else float(occurrence_ts)
        seq = self.store.next_receipt_seq()
        att = attempt_id or req.attempt_id or self.store.next_attempt_id()
        actor_id = (
            req.principal.principal_id
            if isinstance(req.principal, Principal) and isinstance(req.principal.principal_id, str)
            else "anonymous"
        )
        actor_role = (
            req.principal.role
            if isinstance(req.principal, Principal) and isinstance(req.principal.role, str)
            else "unknown"
        )
        if isinstance(req.device, Device) and isinstance(req.device.device_id, str):
            device_id: Optional[str] = req.device.device_id
        elif (
            isinstance(req.owner_confirmation, OwnerConfirmation)
            and isinstance(req.owner_confirmation.device, Device)
            and isinstance(req.owner_confirmation.device.device_id, str)
        ):
            device_id = req.owner_confirmation.device.device_id
        else:
            device_id = None
        effective_grant_id = grant_id or (req.grant.request_id if req.grant else None)
        rid = receipt_id or f"rcpt-{seq:06d}-{req.request_id}"
        public_ev = self.sanitize_public_evidence(details)
        return Receipt(
            receipt_id=rid,
            actor_id=actor_id,
            actor_role=actor_role,
            actor_device_id=device_id,
            target_alias=req.target_alias or "unspecified",
            request_id=req.request_id,
            action=req.action,
            decision="allow" if allowed else "deny",
            reason_code=reason_code,
            utc_timestamp=format_utc(occ),
            disposition=disposition,
            occurrence_ts=occ,
            ingested_ts=now,
            receipt_seq=seq,
            attempt_id=att,
            grant_id=effective_grant_id,
            claim_id=claim_id,
            run_id=run_id,
            approval_epoch=self.store.approval_epoch,
            public_evidence=public_ev,
        )

    def _emit_in_tx(
        self,
        req: ActionRequest,
        *,
        allowed: bool,
        reason_code: str,
        disposition: str,
        details: Optional[dict[str, Any]] = None,
        receipt_id: Optional[str] = None,
        occurrence_ts: Optional[float] = None,
        attempt_id: Optional[str] = None,
        grant_id: Optional[str] = None,
        claim_id: Optional[str] = None,
        run_id: Optional[str] = None,
        durable_ack: bool = True,
        persistence_degraded: bool = False,
        tx_info: Optional[dict[str, Any]] = None,
    ) -> DecisionResult:
        receipt = self._build_receipt(
            req,
            allowed=allowed,
            reason_code=reason_code,
            disposition=disposition,
            details=details,
            receipt_id=receipt_id,
            occurrence_ts=occurrence_ts,
            attempt_id=attempt_id,
            grant_id=grant_id,
            claim_id=claim_id,
            run_id=run_id,
        )
        self.store.record_receipt(receipt)
        if tx_info is not None:
            tx_info["emitted_receipts"].append(receipt)
        return DecisionResult(
            allowed=allowed,
            decision=receipt.decision,
            reason_code=reason_code,
            disposition=disposition,
            receipt=receipt,
            details=dict(receipt.public_evidence),
            durable_ack=durable_ack,
            persistence_degraded=persistence_degraded,
        )

    def _persistence_failure_result(
        self,
        req: ActionRequest,
        *,
        attempt_id: Optional[str] = None,
        grant_id: Optional[str] = None,
        claim_id: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> DecisionResult:
        """Build an explicit degraded-persistence denial without mutating rolled-back store."""
        now = self.clock.now_ts
        unpersisted_seq = self.store.next_unpersisted_receipt_seq()
        actor_id = (
            req.principal.principal_id
            if isinstance(req.principal, Principal) and isinstance(req.principal.principal_id, str)
            else "anonymous"
        )
        actor_role = (
            req.principal.role
            if isinstance(req.principal, Principal) and isinstance(req.principal.role, str)
            else "unknown"
        )
        device_id = (
            req.device.device_id
            if isinstance(req.device, Device) and isinstance(req.device.device_id, str)
            else None
        )
        att = attempt_id or req.attempt_id or f"att-unpersisted-{unpersisted_seq:06d}"
        ev = self.sanitize_public_evidence(
            {
                "surface": req.surface,
                "project_id": req.project_id,
                "persistence_degraded": True,
                "durable_ack": False,
                "reconciliation_required": True,
            }
        )
        receipt = Receipt(
            receipt_id=f"rcpt-unpersisted-{unpersisted_seq:06d}-{req.request_id}-{int(now)}",
            actor_id=actor_id,
            actor_role=actor_role,
            actor_device_id=device_id,
            target_alias=req.target_alias or "unspecified",
            request_id=req.request_id,
            action=req.action,
            decision="deny",
            reason_code="PERSISTENCE_WRITE_FAILED",
            utc_timestamp=format_utc(now),
            disposition="denied_degraded_persistence",
            occurrence_ts=now,
            ingested_ts=now,
            receipt_seq=0,
            attempt_id=att,
            grant_id=grant_id or (req.grant.request_id if req.grant else None),
            claim_id=claim_id,
            run_id=run_id,
            approval_epoch=self.store.approval_epoch,
            public_evidence=ev,
        )
        return DecisionResult(
            allowed=False,
            decision="deny",
            reason_code="PERSISTENCE_WRITE_FAILED",
            disposition="denied_degraded_persistence",
            receipt=receipt,
            details=dict(ev),
            durable_ack=False,
            persistence_degraded=True,
        )

    # ── Validation Helpers (Pure Checks — Emit Zero Receipts) ────────────────

    def _check_clock_and_freshness(
        self, *, worker: Optional[WorkerNode] = None
    ) -> Optional[tuple[str, str]]:
        now = self.clock.now_ts
        last_obs = self.store.last_observed_ts
        if last_obs is not None and now < last_obs:
            return ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
        if (
            not is_valid_number_value(self.store.auth_state_refreshed_at)
            or self.store.auth_state_refreshed_at <= 0.0
        ):
            return ("STALE_AUTHORISATION_STATE", "denied_stale_auth_state")
        if now < self.store.auth_state_refreshed_at:
            return ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")

        max_age = self.policy["freshness_and_revocation"]["max_auth_staleness_seconds"]
        if (now - self.store.auth_state_refreshed_at) > max_age:
            return ("STALE_AUTHORISATION_STATE", "denied_stale_auth_state")

        if worker is not None:
            if (
                not is_valid_number_value(worker.last_auth_sync_ts)
                or worker.last_auth_sync_ts <= 0.0
            ):
                return ("STALE_AUTHORISATION_STATE", "denied_stale_auth_state")
            if now < worker.last_auth_sync_ts:
                return ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
            if (now - worker.last_auth_sync_ts) > max_age:
                return ("STALE_AUTHORISATION_STATE", "denied_stale_auth_state")
            if (
                not is_valid_int_value(worker.last_revocation_epoch)
                or worker.last_revocation_epoch != self.store.revocation_epoch
            ):
                return ("WORKER_REVOCATION_EPOCH_STALE", "denied_stale_revocation_epoch")
        return None

    def _check_principal_identity_and_signal(
        self,
        principal: Optional[Principal],
        *,
        action: str,
        surface: str,
    ) -> Optional[tuple[str, str]]:
        """Strict trimmed non-empty identity & allowlist auth-signal check."""
        if (
            principal is None
            or not isinstance(principal, Principal)
            or not isinstance(principal.known, bool)
            or not principal.known
            or not is_valid_id(principal.principal_id)
        ):
            return ("UNKNOWN_PRINCIPAL", "denied_unknown_principal")
        if principal.principal_id in self.store.revoked_principals:
            return ("PRINCIPAL_REVOKED", "denied_revoked_principal")

        sig = principal.auth_signal
        if not is_valid_id(sig):
            return ("INVALID_AUTH_SIGNAL", "denied_invalid_auth_signal")
        if sig in self._non_authority_signals:
            if (
                principal.role != "owner"
                and surface == "hosted_public"
                and action in ("read", "propose", "observe")
                and sig in ("hosted_credential", "hosted_session")
            ):
                return None
            return ("NON_AUTHORITY_SIGNAL", "denied_non_authority_signal")
        if sig not in self._allowed_authority_signals:
            return ("INVALID_AUTH_SIGNAL", "denied_invalid_auth_signal")
        return None

    def _check_device_identity(
        self, device: Optional[Device], expected_owner_id: str
    ) -> Optional[tuple[str, str]]:
        """Strict trimmed non-empty enrolled device identity check."""
        if device is None:
            return ("DEVICE_AUTH_REQUIRED", "denied_missing_device")
        if not isinstance(device, Device):
            return ("DEVICE_NOT_AUTHENTICATED", "denied_unauthenticated_device")
        if not is_valid_id(device.device_id):
            return ("DEVICE_AUTH_REQUIRED", "denied_missing_device")
        if not is_valid_id(device.owner_id):
            return ("DEVICE_OWNER_MISMATCH", "denied_device_owner_mismatch")
        if (
            not isinstance(device.enrolled, bool)
            or not isinstance(device.device_authenticated, bool)
            or not device.enrolled
            or not device.device_authenticated
        ):
            return ("DEVICE_NOT_AUTHENTICATED", "denied_unauthenticated_device")
        if device.owner_id != expected_owner_id:
            return ("DEVICE_OWNER_MISMATCH", "denied_device_owner_mismatch")
        if device.device_id in self.store.revoked_devices:
            return ("DEVICE_REVOKED", "denied_revoked_device")
        return None

    def _verify_owner_confirmation(
        self,
        req: ActionRequest,
        *,
        expected_operation: CanonicalOperation,
        require_project_scope: bool,
    ) -> Optional[tuple[str, str]]:
        """Validate a canonical, immutable, scoped, single-use OwnerConfirmation proof.

        Pure validation only (emits zero receipts and does NOT consume the proof;
        proof consumption occurs atomically at commit time of an allowed mutation).
        Fail-closed on any malformed component with zero pre-validation dereference.
        """
        conf = req.owner_confirmation
        if conf is None:
            return ("OWNER_CONFIRMATION_REQUIRED", "denied_owner_confirmation_required")
        if not isinstance(conf, OwnerConfirmation):
            return ("OWNER_CONFIRMATION_INVALID", "denied_owner_confirmation_invalid")
        owner = conf.owner
        device = conf.device
        if (
            owner is None
            or not isinstance(owner, Principal)
            or not isinstance(owner.known, bool)
            or not owner.known
            or not is_valid_id(owner.principal_id)
        ):
            return ("OWNER_CONFIRMATION_INVALID", "denied_owner_confirmation_invalid")
        if owner.role != "owner":
            return ("OWNER_CONFIRMATION_INVALID", "denied_owner_confirmation_invalid")
        if owner.principal_id in self.store.revoked_principals:
            return ("PRINCIPAL_REVOKED", "denied_revoked_principal")
        if not is_valid_id(owner.auth_signal):
            return ("INVALID_AUTH_SIGNAL", "denied_invalid_auth_signal")
        if owner.auth_signal in self._non_authority_signals:
            return ("NON_AUTHORITY_SIGNAL", "denied_non_authority_signal")
        if owner.auth_signal not in self._allowed_authority_signals:
            return ("INVALID_AUTH_SIGNAL", "denied_invalid_auth_signal")

        if device is None:
            return ("DEVICE_AUTH_REQUIRED", "denied_missing_device")
        if not isinstance(device, Device):
            return ("OWNER_CONFIRMATION_INVALID", "denied_owner_confirmation_invalid")

        if require_project_scope:
            if not _has_project_scope(owner, expected_operation.project_id):
                return ("CROSS_PROJECT_ACCESS_DENIED", "denied_cross_project")

        dev_err = self._check_device_identity(device, owner.principal_id)
        if dev_err is not None:
            return dev_err

        # REV-R3-05a: When a direct owner + device attaches an OwnerConfirmation,
        # proof owner and device MUST agree unambiguously with acting owner and device.
        if isinstance(req.principal, Principal) and req.principal.role == "owner":
            if owner.principal_id != req.principal.principal_id:
                return (
                    "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH",
                    "denied_owner_confirmation_attribution_mismatch",
                )
            if not isinstance(req.device, Device) or device.device_id != req.device.device_id:
                return (
                    "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH",
                    "denied_owner_confirmation_attribution_mismatch",
                )

        if (
            not isinstance(conf.confirmed_surface, str)
            or not isinstance(conf.confirmed_action, str)
            or not isinstance(conf.confirmed_request_id, str)
            or not isinstance(conf.confirmed_subject_id, str)
            or not isinstance(conf.confirmed_target_alias, str)
            or (conf.confirmed_project_id is not None and not isinstance(conf.confirmed_project_id, str))
        ):
            return ("OWNER_CONFIRMATION_INVALID", "denied_owner_confirmation_invalid")

        surf_cfg = self.policy["trust_surfaces"].get(conf.confirmed_surface)
        if not surf_cfg or not surf_cfg.get("trusted_for_owner_approval", False):
            return ("UNTRUSTED_SURFACE", "denied_untrusted_surface")
        if conf.confirmed_surface != expected_operation.surface:
            return ("UNTRUSTED_SURFACE", "denied_untrusted_surface")
        if req.action == "authorise" and conf.confirmed_surface != "private_control":
            return ("UNTRUSTED_SURFACE", "denied_untrusted_surface")

        # Require complete canonical R3 proof fields (explicitly distinguish missing vs empty)
        if (
            not is_valid_id(conf.proof_id)
            or not is_valid_id(conf.operation_kind)
            or conf.operation_kind not in VALID_OPERATION_KINDS
            or not is_valid_id(conf.operation_digest)
            or not conf.operation_digest.startswith("sha256:")
            or not is_valid_id(conf.proof_digest)
            or not conf.proof_digest.startswith("sha256:")
            or not is_valid_number_value(conf.confirmed_at)
            or float(conf.confirmed_at) <= 0.0
            or not is_valid_number_value(conf.expires_at)
            or float(conf.expires_at) <= float(conf.confirmed_at)
            or not is_valid_int_value(conf.approval_epoch)
            or conf.approval_epoch < 1
            or not is_valid_int_value(conf.revocation_epoch)
            or conf.revocation_epoch < 1
            or not is_valid_int_value(conf.publication_epoch)
            or conf.publication_epoch < 1
        ):
            return ("OWNER_CONFIRMATION_INVALID", "denied_owner_confirmation_invalid")

        # Verify canonical proof digest integrity
        recomputed_proof_digest = compute_owner_confirmation_digest(
            proof_id=conf.proof_id,
            owner_id=owner.principal_id,
            device_id=device.device_id,
            confirmed_surface=conf.confirmed_surface,
            confirmed_action=conf.confirmed_action,
            operation_kind=conf.operation_kind,
            confirmed_request_id=conf.confirmed_request_id,
            confirmed_project_id=conf.confirmed_project_id,
            confirmed_subject_id=conf.confirmed_subject_id,
            confirmed_target_alias=conf.confirmed_target_alias,
            operation_digest=conf.operation_digest,
            confirmed_at=float(conf.confirmed_at),
            expires_at=float(conf.expires_at),
            approval_epoch=conf.approval_epoch,
            revocation_epoch=conf.revocation_epoch,
            publication_epoch=conf.publication_epoch,
        )
        if recomputed_proof_digest != conf.proof_digest:
            return ("OWNER_CONFIRMATION_TAMPERED", "denied_owner_confirmation_tampered")

        # Compute expected canonical operation digest (reject non-finite/malformed params)
        try:
            expected_digest = expected_operation.digest()
        except ValueError:
            return ("INVALID_RESOURCE_VALUE", "denied_invalid_operation")

        # Exact canonical operation match (every consequential parameter bound!)
        if (
            conf.operation_kind != expected_operation.operation_kind
            or conf.confirmed_action != expected_operation.action
            or conf.confirmed_request_id != expected_operation.request_id
            or conf.confirmed_project_id != expected_operation.project_id
            or conf.confirmed_subject_id != expected_operation.subject_id
            or conf.confirmed_target_alias != expected_operation.target_alias
            or conf.operation_digest != expected_digest
        ):
            return ("OWNER_CONFIRMATION_MISMATCH", "denied_owner_confirmation_mismatch")

        # Monotonic clock watermark, bounded proof lifetime, expiry & freshness on ALL paths
        now = self.clock.now_ts
        if self.store.last_observed_ts is not None and now < self.store.last_observed_ts:
            return ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
        if now < float(conf.confirmed_at):
            return ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
        max_conf_ttl = self.policy["freshness_and_revocation"]["max_owner_confirmation_ttl_seconds"]
        if (float(conf.expires_at) - float(conf.confirmed_at)) > max_conf_ttl:
            return ("OWNER_CONFIRMATION_TTL_EXCEEDED", "denied_owner_confirmation_ttl_exceeded")
        if now >= float(conf.expires_at):
            return ("OWNER_CONFIRMATION_EXPIRED", "denied_owner_confirmation_expired")
        if (now - float(conf.confirmed_at)) > max_conf_ttl:
            return ("STALE_AUTHORISATION_STATE", "denied_stale_auth_state")

        # Monotonic epoch verification across all 3 authority epochs
        if conf.approval_epoch != self.store.approval_epoch:
            return ("APPROVAL_EPOCH_MISMATCH", "denied_invalidated_confirmation")
        if conf.revocation_epoch != self.store.revocation_epoch:
            return ("REVOCATION_EPOCH_MISMATCH", "denied_invalidated_confirmation")
        if conf.publication_epoch != self.store.publication_epoch:
            return ("PUBLICATION_EPOCH_MISMATCH", "denied_invalidated_confirmation")

        # Durable single-use replay/conflict check (pure read; consumption occurs at commit)
        replay_err = self.store.check_owner_confirmation_replay(conf.proof_id, conf.proof_digest)
        if replay_err is not None:
            return replay_err
        return None

    def _consume_owner_confirmation_atomic(
        self,
        conf: Optional[OwnerConfirmation],
        expected_operation: Optional[CanonicalOperation],
        now: float,
    ) -> Optional[tuple[str, str]]:
        """Atomically persist single-use consumption of a verified OwnerConfirmation."""
        if conf is None:
            return None
        assert conf.proof_id is not None and conf.proof_digest is not None
        assert conf.operation_digest is not None and conf.operation_kind is not None
        return self.store.consume_owner_confirmation(
            proof_id=conf.proof_id,
            proof_digest=conf.proof_digest,
            operation_digest=conf.operation_digest,
            operation_kind=conf.operation_kind,
            request_id=conf.confirmed_request_id,
            owner_id=conf.owner.principal_id,
            device_id=conf.device.device_id,
            consumed_at=now,
        )

    def _effective_approver_identity(
        self, actor: Principal, device: Optional[Device], owner_confirmation: Optional[OwnerConfirmation]
    ) -> tuple[str, str]:
        """Return verified (approver_principal_id, approver_device_id) — never empty device ID."""
        if actor.role == "private_verifier" and owner_confirmation is not None:
            return owner_confirmation.owner.principal_id, owner_confirmation.device.device_id
        assert device is not None and device.device_id
        return actor.principal_id, device.device_id

    def _check_limits(
        self,
        limits: ResourceLimits,
        *,
        project_id: Optional[str] = None,
        subject_id: Optional[str] = None,
        budget_approval: Optional[BudgetApproval] = None,
        budget_approval_id: Optional[str] = None,
        require_budget_approval: bool = True,
        grant_request_id: Optional[str] = None,
        forbid_budget_substitution: bool = False,
    ) -> Optional[tuple[str, str]]:
        ceilings = self.policy["resource_ceilings"]
        if not isinstance(limits.arbitrary_shell, bool):
            return ("INVALID_RESOURCE_VALUE", "denied_invalid_resource")
        if limits.arbitrary_shell and not ceilings["allow_arbitrary_shell"]:
            return ("ARBITRARY_SHELL_DENIED", "denied_arbitrary_shell")

        if (
            not is_valid_int_value(limits.runtime_seconds)
            or not is_valid_int_value(limits.gpus)
            or not is_valid_int_value(limits.cpu_cores)
            or not is_valid_int_value(limits.memory_gb)
            or not is_valid_number_value(limits.cost_eur)
        ):
            return ("INVALID_RESOURCE_VALUE", "denied_invalid_resource")

        if (
            limits.runtime_seconds <= 0
            or limits.gpus < 0
            or limits.cpu_cores <= 0
            or limits.memory_gb <= 0
            or float(limits.cost_eur) < 0.0
        ):
            return ("INVALID_RESOURCE_VALUE", "denied_invalid_resource")

        if limits.runtime_seconds > ceilings["max_runtime_seconds"]:
            return ("RESOURCE_RUNTIME_EXCEEDED", "denied_excessive_resources")
        if limits.gpus > ceilings["max_gpus"]:
            return ("RESOURCE_GPU_EXCEEDED", "denied_excessive_resources")

        cost = float(limits.cost_eur)
        threshold = float(ceilings["require_explicit_budget_approval_above_eur"])
        if cost > threshold:
            if require_budget_approval:
                return self._check_budget_approval(
                    cost_eur=cost,
                    project_id=project_id,
                    subject_id=subject_id,
                    budget_approval=budget_approval,
                    budget_approval_id=budget_approval_id,
                    grant_request_id=grant_request_id,
                    forbid_budget_substitution=forbid_budget_substitution,
                )
        return None

    def _check_budget_approval(
        self,
        *,
        cost_eur: float,
        project_id: Optional[str],
        subject_id: Optional[str],
        budget_approval: Optional[BudgetApproval] = None,
        budget_approval_id: Optional[str] = None,
        grant_request_id: Optional[str] = None,
        forbid_budget_substitution: bool = False,
    ) -> Optional[tuple[str, str]]:
        if budget_approval is not None and not isinstance(budget_approval, BudgetApproval):
            return ("BUDGET_APPROVAL_INVALID", "denied_invalid_budget_approval")
        if forbid_budget_substitution:
            # Post-mint stages (consume/execute/etc.) MUST use strictly the exact
            # persisted BudgetApproval referenced by grant.budget_approval_id.
            if not is_valid_id(budget_approval_id):
                return ("BUDGET_APPROVAL_REQUIRED", "denied_budget_approval_required")
            if budget_approval is not None and budget_approval.budget_approval_id != budget_approval_id:
                return ("BUDGET_APPROVAL_MISMATCH", "denied_budget_approval_mismatch")
            stored = self.store.budget_approvals.get(budget_approval_id)
            if stored is None:
                return ("BUDGET_APPROVAL_UNAUTHORISED", "denied_budget_unauthorised")
            if budget_approval is not None and stored != budget_approval:
                return ("BUDGET_APPROVAL_UNAUTHORISED", "denied_budget_unauthorised")
            ba = stored
        else:
            ba = budget_approval
            if ba is None and budget_approval_id:
                ba = self.store.budget_approvals.get(budget_approval_id)
            if ba is None:
                return ("BUDGET_APPROVAL_REQUIRED", "denied_budget_approval_required")
            if budget_approval_id is not None and ba.budget_approval_id != budget_approval_id:
                return ("BUDGET_APPROVAL_MISMATCH", "denied_budget_approval_mismatch")
            stored = self.store.budget_approvals.get(ba.budget_approval_id)
            if stored is None or stored != ba:
                return ("BUDGET_APPROVAL_UNAUTHORISED", "denied_budget_unauthorised")

        surface_cfg = self.policy["trust_surfaces"].get(ba.surface)
        if not surface_cfg or not surface_cfg.get("trusted_for_owner_approval", False):
            return ("UNTRUSTED_GRANT_ORIGIN", "denied_budget_untrusted_origin")

        if not ba.approved_device_id:
            return ("BUDGET_APPROVAL_UNAUTHORISED", "denied_budget_unauthorised")
        if ba.approved_by in self.store.revoked_principals:
            return ("BUDGET_APPROVER_REVOKED", "denied_budget_approver_revoked")
        if ba.approved_device_id in self.store.revoked_devices:
            return ("BUDGET_DEVICE_REVOKED", "denied_budget_device_revoked")

        recomputed = compute_budget_digest(
            budget_approval_id=ba.budget_approval_id,
            project_id=ba.project_id,
            subject_id=ba.subject_id,
            max_cost_eur=ba.max_cost_eur,
            expires_at=ba.expires_at,
            approval_epoch=ba.approval_epoch,
        )
        if recomputed != ba.binding_digest:
            return ("BUDGET_APPROVAL_TAMPERED", "denied_budget_tampered")

        if ba.approval_epoch != self.store.approval_epoch:
            return ("BUDGET_APPROVAL_INVALIDATED", "denied_budget_invalidated")

        now = self.clock.now_ts
        if now < ba.issued_at:
            return ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
        if now >= ba.expires_at:
            return ("BUDGET_APPROVAL_EXPIRED", "denied_budget_expired")

        # Never skip scope comparison on empty or missing project_id/subject_id
        if not project_id or ba.project_id != project_id:
            return ("BUDGET_SCOPE_MISMATCH", "denied_budget_scope_mismatch")
        if not subject_id or ba.subject_id != subject_id:
            return ("BUDGET_SCOPE_MISMATCH", "denied_budget_scope_mismatch")

        # Cumulative spend accounting across all grants committed under this BudgetApproval
        already_committed = self.store.committed_budget_spend(
            ba.budget_approval_id, exclude_grant_id=grant_request_id
        )
        if round(already_committed + float(cost_eur), 6) > round(float(ba.max_cost_eur), 6):
            return ("RESOURCE_COST_EXCEEDED", "denied_budget_exceeded")
        return None

    def _check_worker_capacity(
        self,
        worker_alias: str,
        limits: ResourceLimits,
        *,
        exclude_claim_request_id: Optional[str] = None,
    ) -> Optional[tuple[str, str]]:
        worker = self.store.workers.get(worker_alias)
        if worker is None:
            return ("UNREGISTERED_WORKER", "denied_unregistered_worker")
        cap = worker.capacity
        if cap is None:
            return ("CAPACITY_PROFILE_MISSING", "denied_missing_capacity")
        if not cap.trusted_source:
            return ("CAPACITY_PROFILE_UNTRUSTED", "denied_untrusted_capacity")
        if cap.worker_alias != worker_alias:
            return ("CAPACITY_PROFILE_INVALID", "denied_invalid_capacity")

        if (
            not is_valid_int_value(cap.max_gpus)
            or not is_valid_int_value(cap.max_cpu_cores)
            or not is_valid_int_value(cap.max_memory_gb)
            or not is_valid_int_value(cap.reserved_gpus)
            or not is_valid_int_value(cap.reserved_cpu_cores)
            or not is_valid_int_value(cap.reserved_memory_gb)
            or not is_valid_number_value(cap.updated_at)
        ):
            return ("CAPACITY_PROFILE_INVALID", "denied_invalid_capacity")

        if (
            cap.max_gpus < 0
            or cap.max_cpu_cores <= 0
            or cap.max_memory_gb <= 0
            or cap.reserved_gpus < 0
            or cap.reserved_cpu_cores < 0
            or cap.reserved_memory_gb < 0
            or cap.reserved_gpus > cap.max_gpus
            or cap.reserved_cpu_cores > cap.max_cpu_cores
            or cap.reserved_memory_gb > cap.max_memory_gb
        ):
            return ("CAPACITY_PROFILE_INVALID", "denied_invalid_capacity")

        now = self.clock.now_ts
        if now < float(cap.updated_at):
            return ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
        cap_max_age = self.policy["freshness_and_revocation"]["capacity_stale_after_seconds"]
        if (now - float(cap.updated_at)) > cap_max_age:
            return ("CAPACITY_PROFILE_STALE", "denied_stale_capacity")

        policy_max_gpus = int(self.policy["resource_ceilings"]["max_gpus"])
        if limits.gpus > policy_max_gpus or limits.gpus > cap.max_gpus:
            return ("RESOURCE_GPU_EXCEEDED", "denied_excessive_resources")
        if limits.cpu_cores > cap.max_cpu_cores:
            return ("RESOURCE_CPU_EXCEEDED", "denied_excessive_resources")
        if limits.memory_gb > cap.max_memory_gb:
            return ("RESOURCE_MEMORY_EXCEEDED", "denied_excessive_resources")

        # Atomically reclaim strictly-unstarted expired non-uncertain claims before computing headroom
        last_obs = self.store.last_observed_ts
        if last_obs is None or now >= last_obs:
            self.store.reclaim_expired_claims(now)

        claimed_gpus = 0
        claimed_cpu = 0
        claimed_mem = 0
        for req_id, claim in self.store.claims.items():
            if (
                claim.state == "claimed"
                and claim.target_worker == worker_alias
                and req_id != exclude_claim_request_id
            ):
                claimed_gpus += int(claim.reserved_resources.get("gpus", 0))
                claimed_cpu += int(claim.reserved_resources.get("cpu_cores", 0))
                claimed_mem += int(claim.reserved_resources.get("memory_gb", 0))

        running_gpus = sum(int(a.get("gpus", 0)) for a in worker.active_allocations.values())
        running_cpu = sum(int(a.get("cpu_cores", 0)) for a in worker.active_allocations.values())
        running_mem = sum(int(a.get("memory_gb", 0)) for a in worker.active_allocations.values())

        alloc_gpus = claimed_gpus + running_gpus
        alloc_cpu = claimed_cpu + running_cpu
        alloc_mem = claimed_mem + running_mem

        avail_gpus = min(
            policy_max_gpus - alloc_gpus,
            cap.max_gpus - cap.reserved_gpus - alloc_gpus,
        )
        avail_cpu = cap.max_cpu_cores - cap.reserved_cpu_cores - alloc_cpu
        avail_mem = cap.max_memory_gb - cap.reserved_memory_gb - alloc_mem

        if limits.gpus > avail_gpus:
            return ("CAPACITY_GPU_EXHAUSTED", "denied_capacity_exhausted")
        if limits.cpu_cores > avail_cpu:
            return ("CAPACITY_CPU_EXHAUSTED", "denied_capacity_exhausted")
        if limits.memory_gb > avail_mem:
            return ("CAPACITY_MEMORY_EXHAUSTED", "denied_capacity_exhausted")
        return None

    def _check_worker_identity(
        self,
        principal: Principal,
        worker_alias: str,
        *,
        require_connected: bool = True,
    ) -> Optional[tuple[str, str]]:
        worker = self.store.workers.get(worker_alias)
        if worker is None:
            return ("UNREGISTERED_WORKER", "denied_unregistered_worker")
        if require_connected and not worker.connected:
            return ("WORKER_DISCONNECTED", "denied_worker_disconnected")

        if principal.role == "worker":
            matching = [
                alias
                for alias, w in self.store.workers.items()
                if w.principal_id and w.principal_id == principal.principal_id
            ]
            if len(matching) > 1:
                return ("WORKER_IDENTITY_AMBIGUOUS", "denied_ambiguous_worker_identity")
            if not worker.principal_id:
                return ("WORKER_IDENTITY_UNBOUND", "denied_unbound_worker_identity")
            if worker.principal_id != principal.principal_id:
                return ("WORKER_IDENTITY_MISMATCH", "denied_worker_identity_mismatch")
        elif principal.role == "coding_agent":
            matching = [
                alias
                for alias, w in self.store.workers.items()
                if principal.principal_id in w.assigned_agent_ids
            ]
            if len(matching) > 1:
                return ("WORKER_IDENTITY_AMBIGUOUS", "denied_ambiguous_worker_identity")
            if not worker.assigned_agent_ids:
                return ("WORKER_IDENTITY_UNBOUND", "denied_unbound_worker_identity")
            if principal.principal_id not in worker.assigned_agent_ids:
                return ("WORKER_IDENTITY_MISMATCH", "denied_worker_identity_mismatch")
        else:
            return ("ACTION_NOT_PERMITTED_FOR_ROLE", "denied_by_matrix")
        return None

    def _is_publisher_grant(
        self,
        action: str,
        target: str,
        recovery_scope: Optional[str] = None,
        executor_role: Optional[str] = None,
    ) -> bool:
        return (
            action == "publish"
            or (
                action == "export"
                and (
                    executor_role == "publication_reviewer"
                    or target == "publisher-isolated"
                )
            )
            or (action == "resume" and recovery_scope == "publication_unfreeze")
        )

    def _verify_grant(
        self,
        req: ActionRequest,
        grant: Grant,
        *,
        expected_action: Optional[str] = None,
        expected_recovery_scope: Optional[str] = None,
        require_authoritative_dispatch: bool = False,
        rule_requires_project_scope: bool = True,
    ) -> Optional[tuple[str, str]]:
        """Validate a bound grant's origin, authority record, epochs, freshness, limits, and bindings."""
        surface_cfg = self.policy["trust_surfaces"].get(grant.surface)
        if not surface_cfg or not surface_cfg.get("trusted_for_owner_approval", False):
            return ("UNTRUSTED_GRANT_ORIGIN", "denied_invalid_grant")

        # Enforce all required_grant_bindings from loaded policy contract
        grant_dict = grant.to_dict()
        for field_name in self._required_grant_bindings:
            val = grant_dict.get(field_name)
            if val is None or (isinstance(val, str) and not val.strip()):
                return ("GRANT_MISSING_REQUIRED_BINDING", "denied_invalid_grant")

        # Authoritative binding digest integrity check first so tampered grants are clearly flagged
        recomputed = compute_binding_digest(
            request_id=grant.request_id,
            action=grant.action,
            project_id=grant.project_id,
            subject_id=grant.subject_id,
            brief_revision=grant.brief_revision,
            repository=grant.repository,
            commit=grant.commit,
            target=grant.target,
            tool=grant.tool,
            limits=grant.limits,
            allowed_resources=grant.allowed_resources,
            expires_at=grant.expires_at,
            immutable_extract_digest=grant.immutable_extract_digest,
            approval_epoch=grant.approval_epoch,
            recovery_scope=grant.recovery_scope,
            budget_approval_id=grant.budget_approval_id,
            executor_role=grant.executor_role,
            publication_epoch=grant.publication_epoch,
            bound_run_id=grant.bound_run_id,
        )
        if recomputed != grant.binding_digest:
            return ("GRANT_BINDING_TAMPERED", "denied_invalid_grant")

        # Verify grant was minted by trusted local authority with verified enrolled device
        issued_entry = self.store.get_issued_grant(grant.request_id)
        if issued_entry is None:
            return ("UNAUTHORISED_GRANT_ORIGIN", "denied_invalid_grant")
        stored_grant = Grant.from_dict(issued_entry["grant"])
        if stored_grant.binding_digest != grant.binding_digest or stored_grant != grant:
            return ("GRANT_BINDING_MISMATCH", "denied_invalid_grant")
        if not grant.approved_device_id:
            return ("UNAUTHORISED_GRANT_ORIGIN", "denied_invalid_grant")

        if grant.approved_by in self.store.revoked_principals:
            return ("GRANT_APPROVER_REVOKED", "denied_invalid_grant")
        if grant.approved_device_id in self.store.revoked_devices:
            return ("GRANT_DEVICE_REVOKED", "denied_invalid_grant")

        if issued_entry.get("invalidated"):
            return ("GRANT_INVALIDATED", "denied_invalidated_grant")

        # Enforce approval_epoch on ALL grants including resume!
        if grant.approval_epoch != self.store.approval_epoch:
            return ("APPROVAL_EPOCH_MISMATCH", "denied_invalidated_grant")

        # Enforce publication_epoch on publication / publisher-export / publication_unfreeze grants
        if self._is_publisher_grant(
            grant.action, grant.target, grant.recovery_scope, grant.executor_role
        ):
            if grant.publication_epoch != self.store.publication_epoch:
                return ("PUBLICATION_EPOCH_MISMATCH", "denied_invalidated_grant")

        # Execute grants MUST carry an authoritative non-empty bound_run_id
        if grant.action == "execute" and not is_valid_id(grant.bound_run_id):
            return ("GRANT_MISSING_REQUIRED_BINDING", "denied_invalid_grant")

        max_ttl = (
            self.policy["freshness_and_revocation"]["max_interact_ttl_seconds"]
            if grant.action == "interact"
            else self.policy["freshness_and_revocation"]["max_grant_ttl_seconds"]
        )
        if (grant.expires_at - grant.issued_at) <= 0 or (grant.expires_at - grant.issued_at) > max_ttl:
            return ("GRANT_TTL_EXCEEDS_POLICY", "denied_invalid_grant")

        now = self.clock.now_ts
        if now < grant.issued_at:
            return ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
        # Half-open validity interval [issued_at, expires_at): deny AT expiry (now >= expires_at)
        if now >= grant.expires_at:
            return ("GRANT_EXPIRED", "denied_invalid_grant")

        # Enforce budget approval across ALL actions with positive cost_eur (no caller substitution!)
        limit_err = self._check_limits(
            grant.limits,
            project_id=grant.project_id,
            subject_id=grant.subject_id,
            budget_approval=req.budget_approval,
            budget_approval_id=grant.budget_approval_id,
            require_budget_approval=True,
            grant_request_id=grant.request_id,
            forbid_budget_substitution=True,
        )
        if limit_err is not None:
            return limit_err

        if expected_action and grant.action != expected_action:
            return ("GRANT_ACTION_MISMATCH", "denied_invalid_grant")

        # Enforce executor_role binding for execution and non-consume grant uses
        if req.principal is not None and req.action != "consume":
            if grant.action == "execute":
                if grant.executor_role not in VALID_EXECUTE_ROLES or req.principal.role != grant.executor_role:
                    return ("GRANT_EXECUTOR_ROLE_MISMATCH", "denied_executor_role_mismatch")
            elif grant.executor_role and req.principal.role != grant.executor_role:
                return ("GRANT_EXECUTOR_ROLE_MISMATCH", "denied_executor_role_mismatch")

        # Enforce recovery_scope unconditionally for ALL resume grants (including direct evaluate())
        if grant.action == "resume" or req.action == "resume":
            if grant.recovery_scope not in VALID_RECOVERY_SCOPES:
                return ("INVALID_RECOVERY_SCOPE", "denied_invalid_recovery_scope")
            if expected_recovery_scope is not None and grant.recovery_scope != expected_recovery_scope:
                return ("RECOVERY_SCOPE_MISMATCH", "denied_recovery_scope_mismatch")
            if grant.recovery_scope == "fleet_lockdown_release" and grant.target != "fleet":
                return ("RECOVERY_SCOPE_MISMATCH", "denied_recovery_scope_mismatch")
            if grant.recovery_scope == "publication_unfreeze" and grant.target != "publisher-isolated":
                return ("RECOVERY_SCOPE_MISMATCH", "denied_recovery_scope_mismatch")
            if grant.recovery_scope == "worker_resume":
                if grant.target not in self.store.workers:
                    return ("RECOVERY_SCOPE_MISMATCH", "denied_recovery_scope_mismatch")
                if req.payload.get("clear_global_lockdown"):
                    return ("SCOPE_WIDENING_DENIED", "denied_scope_widening")

        # Strict non-empty binding checks (empty string NEVER skips validation!)
        if rule_requires_project_scope or req.project_id is not None:
            if not req.project_id or grant.project_id != req.project_id:
                return ("GRANT_PROJECT_MISMATCH", "denied_invalid_grant")
        if not req.subject_id or grant.subject_id != req.subject_id:
            return ("GRANT_SUBJECT_MISMATCH", "denied_invalid_grant")
        if not req.target_alias or grant.target != req.target_alias:
            return ("GRANT_TARGET_MISMATCH", "denied_invalid_grant")

        # Validate immutable dispatch payload (explicit proposal or authoritative stored spec)
        dispatch_spec = issued_entry.get("dispatch_spec")
        if req.proposal is not None:
            p = req.proposal
            if (
                p.action != grant.action
                or p.project_id != grant.project_id
                or p.subject_id != grant.subject_id
                or p.brief_revision != grant.brief_revision
                or p.repository != grant.repository
                or p.commit != grant.commit
                or p.target != grant.target
                or p.tool != grant.tool
                or p.limits != grant.limits
                or p.allowed_resources != grant.allowed_resources
                or (grant.action == "execute" and p.executor_role != grant.executor_role)
            ):
                return ("GRANT_BINDING_MISMATCH", "denied_invalid_grant")
        elif "dispatch" in req.payload:
            disp = req.payload.get("dispatch")
            if not isinstance(disp, dict) or not disp:
                return ("MISSING_DISPATCH_PAYLOAD", "denied_missing_payload")
            expected_fields = {
                "action": grant.action,
                "project_id": grant.project_id,
                "subject_id": grant.subject_id,
                "brief_revision": grant.brief_revision,
                "repository": grant.repository,
                "commit": grant.commit,
                "target": grant.target,
                "tool": grant.tool,
                "limits": grant.limits.to_dict(),
                "allowed_resources": list(grant.allowed_resources),
            }
            for field_name, expected_val in expected_fields.items():
                if field_name not in disp:
                    return ("MISSING_DISPATCH_PAYLOAD", "denied_missing_payload")
                if disp[field_name] != expected_val:
                    return ("GRANT_BINDING_MISMATCH", "denied_invalid_grant")
            if "executor_role" in disp and disp["executor_role"] != grant.executor_role:
                return ("GRANT_BINDING_MISMATCH", "denied_invalid_grant")
        elif require_authoritative_dispatch:
            if not isinstance(dispatch_spec, dict) or not dispatch_spec:
                return ("MISSING_DISPATCH_PAYLOAD", "denied_missing_payload")
            required_spec_keys = (
                "action",
                "project_id",
                "subject_id",
                "brief_revision",
                "repository",
                "commit",
                "target",
                "tool",
                "limits",
                "allowed_resources",
            )
            if any(k not in dispatch_spec for k in required_spec_keys):
                return ("MISSING_DISPATCH_PAYLOAD", "denied_missing_payload")

        return None

    def _verify_timire_claim(
        self, req: ActionRequest, grant: Grant, worker_alias: str
    ) -> tuple[Optional[ClaimRecord], Optional[tuple[str, str]]]:
        """Verify an authoritative persisted Timire claim for worker execution.

        Caller-supplied flags (e.g. `payload={'claimed': True}`) are ignored.
        """
        claim = self.store.claims.get(grant.request_id)
        if claim is None:
            return None, ("MISSING_TIMIRE_CLAIM", "denied_missing_claim")
        if claim.state == "started":
            return None, ("EXECUTION_REPLAY_DENIED", "denied_execution_replay")
        if claim.state == "invalidated":
            return None, ("CLAIM_INVALIDATED", "denied_invalidated_claim")
        if claim.state == "expired":
            return None, ("CLAIM_EXPIRED", "denied_expired_claim")
        if claim.state != "claimed":
            return None, ("CLAIM_INVALID_STATE", "denied_invalid_claim")
        if claim.launch_uncertain:
            return None, ("CLAIM_LAUNCH_UNCERTAIN", "denied_launch_uncertain")

        if claim.claimant_id in self.store.revoked_principals:
            return None, ("CLAIMANT_REVOKED", "denied_claimant_revoked")
        if claim.grant_binding_digest != grant.binding_digest:
            return None, ("CLAIM_BINDING_MISMATCH", "denied_claim_mismatch")
        if (
            claim.request_id != grant.request_id
            or claim.action != grant.action
            or claim.project_id != grant.project_id
            or claim.subject_id != grant.subject_id
            or claim.target_worker != worker_alias
            or claim.target_worker != grant.target
        ):
            return None, ("CLAIM_BINDING_MISMATCH", "denied_claim_mismatch")
        if claim.executor_role != grant.executor_role or (
            req.principal is not None and req.principal.role != claim.executor_role
        ):
            return None, ("GRANT_EXECUTOR_ROLE_MISMATCH", "denied_executor_role_mismatch")
        if claim.approval_epoch != grant.approval_epoch or claim.approval_epoch != self.store.approval_epoch:
            return None, ("CLAIM_EPOCH_MISMATCH", "denied_invalidated_claim")

        if not is_valid_id(claim.run_id) or claim.run_id != grant.bound_run_id:
            return None, ("RUN_ID_BINDING_MISMATCH", "denied_run_id_mismatch")
        if not is_valid_id(claim.attempt_id):
            return None, ("INVALID_ATTEMPT_ID", "denied_invalid_attempt_id")

        now = self.clock.now_ts
        if now < claim.claimed_at:
            return None, ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
        if now >= claim.expires_at:
            return None, ("CLAIM_EXPIRED", "denied_expired_claim")

        return claim, None

    def _validate_run_and_attempt_uniqueness(
        self,
        req: ActionRequest,
        grant: Grant,
        claim: ClaimRecord,
    ) -> tuple[Optional[tuple[str, str]], Optional[tuple[str, str]]]:
        """Strictly enforce authoritative grant/claim run_id & attempt_id with zero worker substitution."""
        if not is_valid_id(grant.bound_run_id) or not is_valid_id(claim.run_id):
            return None, ("INVALID_RUN_ID", "denied_invalid_run_id")
        if claim.run_id != grant.bound_run_id:
            return None, ("RUN_ID_BINDING_MISMATCH", "denied_run_id_mismatch")
        if not is_valid_id(claim.attempt_id):
            return None, ("INVALID_ATTEMPT_ID", "denied_invalid_attempt_id")

        # Worker caller cannot substitute run_id
        if "run_id" in req.payload and req.payload["run_id"] is not None:
            raw_run_id = req.payload["run_id"]
            if not is_valid_id(raw_run_id):
                return None, ("INVALID_RUN_ID", "denied_invalid_run_id")
            if raw_run_id != claim.run_id:
                return None, ("RUN_ID_BINDING_MISMATCH", "denied_run_id_mismatch")
        run_id = claim.run_id

        # Worker caller cannot substitute attempt_id
        if req.attempt_id is not None:
            if not is_valid_id(req.attempt_id):
                return None, ("INVALID_ATTEMPT_ID", "denied_invalid_attempt_id")
            if req.attempt_id != claim.attempt_id:
                return None, ("ATTEMPT_ID_BINDING_MISMATCH", "denied_attempt_id_mismatch")
        attempt_id = claim.attempt_id

        # Reject collision against any existing grant, claim, active/historical run, or worker
        if self.store.is_run_id_in_use(run_id, exclude_grant_request_id=grant.request_id):
            return None, ("RUN_ID_CONFLICT", "denied_run_id_conflict")
        if self.store.is_attempt_id_in_use(attempt_id, exclude_grant_request_id=grant.request_id):
            return None, ("ATTEMPT_ID_CONFLICT", "denied_attempt_id_conflict")

        return (run_id, attempt_id), None

    def _precheck_request(
        self,
        req: ActionRequest,
        *,
        expected_recovery_scope: Optional[str] = None,
        require_budget_approval_on_proposal: bool = False,
        is_resume_authorisation: bool = False,
        expected_operation: Optional[CanonicalOperation] = None,
    ) -> tuple[Optional[dict[str, Any]], Optional[tuple[str, str]]]:
        """Validate all policy gates without mutating state or emitting receipts."""
        # 1-3. Strict principal identity, revocation, and allowlisted auth_signal check
        prin_err = self._check_principal_identity_and_signal(
            req.principal, action=req.action, surface=req.surface
        )
        if prin_err is not None:
            return None, prin_err

        assert req.principal is not None
        principal = req.principal

        # 4. Unspecified role or action -> default deny
        if principal.role not in self.policy["roles"] or req.action not in self.policy["actions"]:
            return None, ("UNSPECIFIED_ROLE_OR_ACTION", "denied_unspecified")

        # 5. Matrix rule lookup
        rule = self.policy["matrix"].get(principal.role, {}).get(req.action, {"allow": False})
        if not rule.get("allow", False):
            return None, ("ACTION_NOT_PERMITTED_FOR_ROLE", "denied_by_matrix")

        # 6. Trust surface validation (membership + normative surface trust flags)
        allowed_surfaces = rule.get("surfaces", [])
        surface_cfg = self.policy["trust_surfaces"].get(req.surface)
        if surface_cfg is None or req.surface not in allowed_surfaces:
            return None, ("UNTRUSTED_SURFACE", "denied_untrusted_surface")
        if req.action == "authorise" and not surface_cfg.get("trusted_for_owner_approval", False):
            return None, ("UNTRUSTED_SURFACE", "denied_untrusted_surface")
        if req.action in ("consume", "execute") and not surface_cfg.get("trusted_for_execution_authority", False):
            return None, ("UNTRUSTED_SURFACE", "denied_untrusted_surface")
        if req.action == "interact" and not surface_cfg.get("trusted_for_terminal", False):
            return None, ("UNTRUSTED_SURFACE", "denied_untrusted_surface")
        if req.action in ("stop", "quarantine", "revoke", "resume") and not surface_cfg.get("trusted_for_admin", False):
            return None, ("UNTRUSTED_SURFACE", "denied_untrusted_surface")

        # 7. Separate user + device authentication where required
        if req.budget_approval is not None and not isinstance(req.budget_approval, BudgetApproval):
            return None, ("BUDGET_APPROVAL_INVALID", "denied_invalid_budget_approval")
        if rule.get("requires_separate_device_auth", False):
            dev_err = self._check_device_identity(req.device, principal.principal_id)
            if dev_err is not None:
                return None, dev_err

        # 7b. Canonical single-use OwnerConfirmation check (mandatory for private_verifier;
        #     also applied uniformly if an owner explicitly attaches an owner_confirmation).
        effective_op = expected_operation
        if rule.get("requires_owner_confirmation", False) or req.owner_confirmation is not None:
            if effective_op is None:
                effective_op = canonical_direct_evaluate_operation(
                    req=req,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
            conf_err = self._verify_owner_confirmation(
                req,
                expected_operation=effective_op,
                require_project_scope=bool(rule.get("requires_project_scope", False)),
            )
            if conf_err is not None:
                return None, conf_err

        # 7c. Self-only local containment for worker stop/quarantine (never peer/fleet/owner targets)
        if rule.get("self_only_local_containment", False):
            self_err = self._check_worker_identity(
                principal, req.target_alias, require_connected=False
            )
            if self_err is not None:
                return None, self_err

        # 8. Project scope check (cross-project denied)
        if rule.get("requires_project_scope", False):
            if not _has_project_scope(principal, req.project_id):
                return None, ("CROSS_PROJECT_ACCESS_DENIED", "denied_cross_project")

        # 9. Degraded persistence reconciliation gate blocks authority-increasing actions
        authority_increasing = req.action in (
            "authorise",
            "consume",
            "execute",
            "interact",
            "resume",
            "publish",
            "export",
        )
        if authority_increasing and self.store.reconciliation_required:
            return None, ("RECONCILIATION_REQUIRED", "denied_reconciliation_required")

        # 10. Freshness & clock rollback check
        worker_for_sync = (
            self.store.workers.get(req.target_alias)
            if req.action == "execute"
            else None
        )
        if rule.get("requires_fresh_auth_state", False):
            fresh_err = self._check_clock_and_freshness(worker=worker_for_sync)
            if fresh_err is not None:
                return None, fresh_err

        # 11. Proposal limit checks
        if req.action == "propose" and req.proposal is not None:
            limit_err = self._check_limits(
                req.proposal.limits,
                project_id=req.proposal.project_id,
                subject_id=req.proposal.subject_id,
                budget_approval=req.budget_approval,
                require_budget_approval=require_budget_approval_on_proposal,
            )
            if limit_err is not None:
                return None, limit_err

        # 12. Lockdown / quarantine / outstanding-orders enforcement for ordinary operations
        #     (including direct evaluate(action="authorise") unless explicitly resume authorisation)
        if req.action in ("consume", "execute", "interact") or (
            req.action == "authorise"
            and not is_resume_authorisation
            and (req.proposal is None or req.proposal.action != "resume")
        ):
            if self.store.global_lockdown:
                return None, ("LOCKDOWN_ACTIVE", "denied_lockdown")
            worker = self.store.workers.get(req.target_alias)
            if worker is not None:
                if worker.quarantined or worker.lockdown:
                    return None, ("WORKER_QUARANTINED", "denied_worker_quarantined")
                if self.store.unreconciled_orders_for(req.target_alias):
                    return None, ("OUTSTANDING_ORDERS_UNRECONCILED", "denied_outstanding_orders")

        # 13. Worker identity & connection check for execute (and connection check for consume)
        if req.action == "execute":
            id_err = self._check_worker_identity(principal, req.target_alias, require_connected=True)
            if id_err is not None:
                return None, id_err
        elif req.action == "consume":
            worker = self.store.workers.get(req.target_alias)
            if worker is None:
                return None, ("UNREGISTERED_WORKER", "denied_unregistered_worker")
            if not worker.connected:
                return None, ("WORKER_DISCONNECTED", "denied_worker_disconnected")

        # 13b. Publication freeze check (after grant presence & action-type check so wrong-action grants report GRANT_ACTION_MISMATCH)
        is_pub_export = req.action == "export" and principal.role == "publication_reviewer"
        if req.action == "publish" or is_pub_export:
            if req.grant is None:
                return None, ("MISSING_GRANT", "denied_missing_grant")
            if req.grant.action != req.action:
                return None, ("GRANT_ACTION_MISMATCH", "denied_invalid_grant")
            if self.store.publication_frozen:
                return None, ("PUBLICATION_FROZEN", "denied_publication_frozen")

        # 14. Bound grant checks
        if rule.get("requires_grant", False):
            if req.grant is None:
                return None, ("MISSING_GRANT", "denied_missing_grant")
            expected_grant_action = "execute" if req.action == "consume" else req.action
            grant_err = self._verify_grant(
                req,
                req.grant,
                expected_action=expected_grant_action,
                expected_recovery_scope=expected_recovery_scope,
                require_authoritative_dispatch=(req.action in ("consume", "execute")),
                rule_requires_project_scope=bool(rule.get("requires_project_scope", False)),
            )
            if grant_err is not None:
                return None, grant_err

            if req.action == "consume":
                if req.grant.request_id in self.store.consumed_grants or req.grant.request_id in self.store.claims:
                    return None, ("GRANT_REPLAY_DENIED", "denied_grant_already_consumed")
                # Strict run_id validation & collision check at Timire claim
                if not is_valid_id(req.grant.bound_run_id):
                    return None, ("INVALID_RUN_ID", "denied_invalid_run_id")
                if "run_id" in req.payload and req.payload["run_id"] is not None:
                    raw_run = req.payload["run_id"]
                    if not is_valid_id(raw_run):
                        return None, ("INVALID_RUN_ID", "denied_invalid_run_id")
                    if raw_run != req.grant.bound_run_id:
                        return None, ("RUN_ID_BINDING_MISMATCH", "denied_run_id_mismatch")
                if self.store.is_run_id_in_use(
                    req.grant.bound_run_id, exclude_grant_request_id=req.grant.request_id
                ):
                    return None, ("RUN_ID_CONFLICT", "denied_run_id_conflict")
                # Strict attempt_id validation & uniqueness check at Timire claim
                if req.attempt_id is not None:
                    if not is_valid_id(req.attempt_id):
                        return None, ("INVALID_ATTEMPT_ID", "denied_invalid_attempt_id")
                    if self.store.is_attempt_id_in_use(
                        req.attempt_id, exclude_grant_request_id=req.grant.request_id
                    ):
                        return None, ("ATTEMPT_ID_CONFLICT", "denied_attempt_id_conflict")
                cap_err = self._check_worker_capacity(req.target_alias, req.grant.limits)
                if cap_err is not None:
                    return None, cap_err

            elif req.action == "execute":
                if req.grant.request_id in self.store.executed_grants:
                    return None, ("EXECUTION_REPLAY_DENIED", "denied_execution_replay")
                claim, claim_err = self._verify_timire_claim(req, req.grant, req.target_alias)
                if claim_err is not None:
                    return None, claim_err
                assert claim is not None
                # Validate run_id & attempt_id exact binding BEFORE capacity / execution
                lineage_ids, lineage_err = self._validate_run_and_attempt_uniqueness(
                    req, req.grant, claim
                )
                if lineage_err is not None:
                    return None, lineage_err
                # Recheck capacity without double-counting this claim's own reservation
                cap_err = self._check_worker_capacity(
                    req.target_alias,
                    req.grant.limits,
                    exclude_claim_request_id=req.grant.request_id,
                )
                if cap_err is not None:
                    return None, cap_err
                assert lineage_ids is not None
                return {
                    "rule": rule,
                    "claim": claim,
                    "bound_run_id": lineage_ids[0],
                    "bound_attempt_id": lineage_ids[1],
                    "canonical_operation": effective_op,
                }, None

            else:
                # Unified recovery preconditions on BOTH direct evaluate(action="resume") and helpers
                # Checked BEFORE single-use grant consumption so denied mutations never consume authority!
                if req.action == "resume" and req.grant.recovery_scope == "worker_resume":
                    worker = self.store.workers.get(req.target_alias)
                    if worker is None:
                        return None, ("UNREGISTERED_WORKER", "denied_unregistered_worker")
                    if not worker.connected:
                        return None, ("WORKER_DISCONNECTED", "denied_worker_disconnected")
                    if self.store.unreconciled_orders_for(req.target_alias):
                        return None, ("OUTSTANDING_ORDERS_UNRECONCILED", "denied_outstanding_orders")
                # Single-use replay check for resume, publish, interact, export (publisher), stop (scheduler)
                if req.grant.request_id in self.store.consumed_single_use_grants:
                    return None, ("GRANT_REPLAY_DENIED", "denied_grant_replay")

        # 15. Immutable extract verification for BOTH publish AND publication_reviewer.export
        if req.action == "publish" or is_pub_export:
            extract_digest = req.payload.get("extract_digest")
            if (
                req.grant is None
                or not is_valid_id(req.grant.immutable_extract_digest)
                or not is_valid_id(extract_digest)
                or req.grant.immutable_extract_digest != extract_digest
            ):
                return None, ("UNAPPROVED_PUBLICATION", "denied_unapproved_publication")

        # 16. Authorise checks on proposal limits (ALL actions require BudgetApproval for positive cost)
        if req.action == "authorise" and req.proposal is not None:
            limit_err = self._check_limits(
                req.proposal.limits,
                project_id=req.proposal.project_id,
                subject_id=req.proposal.subject_id,
                budget_approval=req.budget_approval,
                require_budget_approval=True,
            )
            if limit_err is not None:
                return None, limit_err

        return {"rule": rule, "canonical_operation": effective_op}, None

    # ── Core Policy Engine ───────────────────────────────────────────────────

    def evaluate(
        self,
        req: ActionRequest,
        *,
        expected_recovery_scope: Optional[str] = None,
    ) -> DecisionResult:
        """Evaluate an ActionRequest strictly fail-closed inside an atomic transaction."""
        # Only direct ungranted emergency containment (NOT grant-gated scheduler.stop) allows local degraded effect
        has_valid_principal = isinstance(req.principal, Principal) and isinstance(req.principal.role, str)
        rule_preview = (
            self.policy["matrix"].get(req.principal.role, {}).get(req.action, {})
            if has_valid_principal
            else {}
        )
        is_direct_emergency = (
            req.action in ("stop", "quarantine", "revoke")
            and not rule_preview.get("requires_grant", False)
            and has_valid_principal
            and req.principal.role in ("owner", "worker", "private_verifier")
        )
        try:
            with self.store.transaction(allow_local_on_failure=is_direct_emergency) as tx_info:
                ctx, err = self._precheck_request(
                    req, expected_recovery_scope=expected_recovery_scope
                )
                if err is not None:
                    reason_code, disposition = err
                    details: dict[str, Any] = {
                        "surface": req.surface,
                        "project_id": req.project_id,
                    }
                    if reason_code == "NON_AUTHORITY_SIGNAL" and isinstance(req.principal, Principal):
                        details["auth_signal"] = req.principal.auth_signal
                    if reason_code == "CLOCK_ROLLBACK_DETECTED":
                        details["clock_rollback_detected"] = True
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=reason_code,
                        disposition=disposition,
                        details=details,
                        tx_info=tx_info,
                    )
                else:
                    assert ctx is not None
                    rule = ctx["rule"]
                    canonical_op = ctx.get("canonical_operation")
                    claim_id: Optional[str] = None
                    run_id: Optional[str] = None
                    attempt_id = req.attempt_id or self.store.next_attempt_id()
                    now = self._advance_clock_watermark()
                    early_deny: Optional[DecisionResult] = None

                    if rule.get("requires_grant", False) and req.grant is not None:
                        if req.action == "consume":
                            assert req.principal is not None
                            assert req.grant.bound_run_id is not None
                            bound_run = req.grant.bound_run_id
                            if req.attempt_id is not None:
                                attempt_id = req.attempt_id
                            else:
                                while self.store.is_attempt_id_in_use(attempt_id):
                                    attempt_id = self.store.next_attempt_id()
                            claim_id = self.store.next_claim_id(req.grant.request_id)
                            claim_rec = ClaimRecord(
                                claim_id=claim_id,
                                request_id=req.grant.request_id,
                                grant_binding_digest=req.grant.binding_digest,
                                action=req.grant.action,
                                project_id=req.grant.project_id,
                                subject_id=req.grant.subject_id,
                                target_worker=req.target_alias,
                                claimant_id=req.principal.principal_id,
                                approval_epoch=req.grant.approval_epoch,
                                attempt_id=attempt_id,
                                claimed_at=now,
                                expires_at=req.grant.expires_at,
                                state="claimed",
                                reserved_resources={
                                    "gpus": int(req.grant.limits.gpus),
                                    "cpu_cores": int(req.grant.limits.cpu_cores),
                                    "memory_gb": int(req.grant.limits.memory_gb),
                                },
                                run_id=bound_run,
                                executor_role=req.grant.executor_role,
                            )
                            won = self.store.claim_grant_atomic(
                                req.grant.request_id,
                                req.principal.principal_id,
                                now,
                                req.target_alias,
                                claim_record=claim_rec,
                            )
                            if not won:
                                early_deny = self._emit_in_tx(
                                    req,
                                    allowed=False,
                                    reason_code="GRANT_REPLAY_DENIED",
                                    disposition="denied_grant_already_consumed",
                                    attempt_id=attempt_id,
                                    tx_info=tx_info,
                                )

                        elif req.action == "execute":
                            assert req.principal is not None
                            claim = ctx["claim"]
                            claim_id = claim.claim_id
                            run_id = ctx["bound_run_id"]
                            attempt_id = ctx["bound_attempt_id"]
                            ok_exec = self.store.mark_grant_executed(
                                req.grant.request_id,
                                req.target_alias,
                                now,
                                claim_id=claim.claim_id,
                                attempt_id=attempt_id,
                                run_id=run_id,
                                approval_epoch=req.grant.approval_epoch,
                                executor_role=req.grant.executor_role,
                                executed_by=req.principal.principal_id,
                                project_id=req.grant.project_id,
                                subject_id=req.grant.subject_id,
                            )
                            if not ok_exec:
                                early_deny = self._emit_in_tx(
                                    req,
                                    allowed=False,
                                    reason_code="EXECUTION_REPLAY_DENIED",
                                    disposition="denied_execution_replay",
                                    attempt_id=attempt_id,
                                    claim_id=claim_id,
                                    tx_info=tx_info,
                                )
                            else:
                                claim.state = "started"
                                claim.started_at = now
                                claim.run_id = run_id
                                claim.reserved_resources = {}
                                worker = self.store.workers[req.target_alias]
                                worker.execution_side_effects += 1
                                worker.running_jobs[run_id] = "running"
                                worker.active_allocations[run_id] = {
                                    "gpus": int(req.grant.limits.gpus),
                                    "cpu_cores": int(req.grant.limits.cpu_cores),
                                    "memory_gb": int(req.grant.limits.memory_gb),
                                }
                                self.store.record_run_event(
                                    run_id,
                                    "started",
                                    now,
                                    grant_id=req.grant.request_id,
                                    claim_id=claim_id,
                                    attempt_id=attempt_id,
                                    worker_alias=req.target_alias,
                                    actor_id=req.principal.principal_id if req.principal else None,
                                    actor_role=req.principal.role if req.principal else None,
                                )

                        else:
                            assert req.principal is not None
                            ok_use = self.store.consume_single_use_grant(
                                req.grant.request_id,
                                req.action,
                                req.principal.principal_id,
                                now,
                            )
                            if not ok_use:
                                early_deny = self._emit_in_tx(
                                    req,
                                    allowed=False,
                                    reason_code="GRANT_REPLAY_DENIED",
                                    disposition="denied_grant_replay",
                                    attempt_id=attempt_id,
                                    tx_info=tx_info,
                                )
                            elif req.action == "resume":
                                # Unify direct evaluate(action="resume") effect with helper methods
                                if req.grant.recovery_scope == "worker_resume":
                                    w = self.store.workers[req.target_alias]
                                    w.quarantined = False
                                    w.lockdown = False
                                elif req.grant.recovery_scope == "fleet_lockdown_release":
                                    self.store.global_lockdown = False
                                elif req.grant.recovery_scope == "publication_unfreeze":
                                    self.store.publication_frozen = False

                    if early_deny is None and req.owner_confirmation is not None:
                        conf_consume_err = self._consume_owner_confirmation_atomic(
                            req.owner_confirmation, canonical_op, now
                        )
                        if conf_consume_err is not None:
                            early_deny = self._emit_in_tx(
                                req,
                                allowed=False,
                                reason_code=conf_consume_err[0],
                                disposition=conf_consume_err[1],
                                attempt_id=attempt_id,
                                claim_id=claim_id,
                                tx_info=tx_info,
                            )

                    if early_deny is not None:
                        res = early_deny
                    else:
                        details = {
                            "surface": req.surface,
                            "project_id": req.project_id,
                        }
                        if req.grant and req.grant.recovery_scope:
                            details["recovery_scope"] = req.grant.recovery_scope
                        if req.grant and req.grant.budget_approval_id:
                            details["budget_approval_id"] = req.grant.budget_approval_id
                        if req.grant and req.grant.executor_role:
                            details["executor_role"] = req.grant.executor_role
                        if req.owner_confirmation is not None:
                            details["confirmed_by_owner_id"] = req.owner_confirmation.owner.principal_id
                            details["confirmed_by_device_id"] = req.owner_confirmation.device.device_id
                            details["proof_id"] = req.owner_confirmation.proof_id
                            details["operation_kind"] = req.owner_confirmation.operation_kind

                        res = self._emit_in_tx(
                            req,
                            allowed=True,
                            reason_code="POLICY_ALLOW",
                            disposition=f"allowed_{req.action}",
                            details=details,
                            attempt_id=attempt_id,
                            claim_id=claim_id,
                            run_id=run_id,
                            tx_info=tx_info,
                        )
            return self._apply_degraded_tx_outcome(res, tx_info)
        except PersistenceWriteError:
            return self._persistence_failure_result(req)

    # ── Authority Freshness & Budget Approval Helpers ────────────────────────

    def refresh_auth_state(
        self, *, worker_aliases: Optional[list[str]] = None
    ) -> float:
        """Refresh authoritative trust timestamp and sync connected workers durably.

        Refuses to refresh authority freshness if the host clock has rolled back
        below `last_observed_ts` or `auth_state_refreshed_at`.
        """
        with self.store.transaction(allow_local_on_failure=False):
            if self._is_clock_rolled_back():
                raise ValueError(
                    "CLOCK_ROLLBACK_DETECTED: cannot refresh auth state under host clock rollback"
                )
            now = self._advance_clock_watermark()
            self.store.auth_state_refreshed_at = now
            targets = (
                worker_aliases
                if worker_aliases is not None
                else list(self.store.workers.keys())
            )
            for alias in targets:
                w = self.store.workers.get(alias)
                if w is not None and w.connected:
                    w.last_auth_sync_ts = now
                    w.last_revocation_epoch = self.store.revocation_epoch
            return now

    def approve_budget(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        surface: str,
        project_id: str,
        subject_id: str,
        max_cost_eur: float,
        budget_approval_id: str,
        ttl_seconds: int = 900,
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> tuple[DecisionResult, Optional[BudgetApproval]]:
        """Independently approve an immutable scoped positive simulated budget on private_control."""
        req = ActionRequest(
            request_id=budget_approval_id,
            principal=owner,
            device=device,
            action="authorise",
            surface=surface,
            project_id=project_id,
            subject_id=subject_id,
            target_alias="budget-authority",
            owner_confirmation=owner_confirmation,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                expected_op = canonical_approve_budget_operation(
                    project_id=project_id,
                    subject_id=subject_id,
                    max_cost_eur=max_cost_eur,
                    budget_approval_id=budget_approval_id,
                    ttl_seconds=ttl_seconds,
                    surface=surface,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                _, err = self._precheck_request(req, expected_operation=expected_op)
                if err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=err[0],
                        disposition=err[1],
                        details={"surface": surface, "project_id": project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                if not is_valid_id(budget_approval_id):
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="INVALID_BUDGET_APPROVAL_ID",
                        disposition="denied_invalid_budget",
                        details={"surface": surface, "project_id": project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                if not is_valid_id(subject_id):
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="BUDGET_SCOPE_MISMATCH",
                        disposition="denied_invalid_budget",
                        details={"surface": surface, "project_id": project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                # Forbid silent overwrite of an existing immutable BudgetApproval
                if budget_approval_id in self.store.budget_approvals:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="DUPLICATE_BUDGET_APPROVAL_ID",
                        disposition="denied_duplicate_budget_approval",
                        details={"surface": surface, "project_id": project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                if self.store.global_lockdown:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="LOCKDOWN_ACTIVE",
                        disposition="denied_lockdown",
                        details={"surface": surface, "project_id": project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                if not is_valid_number_value(max_cost_eur) or float(max_cost_eur) <= 0.0:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="INVALID_RESOURCE_VALUE",
                        disposition="denied_invalid_budget",
                        details={"surface": surface, "project_id": project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                max_ttl = self.policy["freshness_and_revocation"]["max_grant_ttl_seconds"]
                if not is_valid_int_value(ttl_seconds) or ttl_seconds <= 0 or ttl_seconds > max_ttl:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="GRANT_TTL_EXCEEDS_POLICY",
                        disposition="denied_ttl_exceeded",
                        details={"surface": surface, "project_id": project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                now = self._advance_clock_watermark()
                conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, now)
                if conf_err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=conf_err[0],
                        disposition=conf_err[1],
                        details={"surface": surface, "project_id": project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                expires_at = now + ttl_seconds
                epoch = self.store.approval_epoch
                approver_id, approver_device_id = self._effective_approver_identity(
                    owner, device, owner_confirmation
                )
                digest = compute_budget_digest(
                    budget_approval_id=budget_approval_id,
                    project_id=project_id,
                    subject_id=subject_id,
                    max_cost_eur=float(max_cost_eur),
                    expires_at=expires_at,
                    approval_epoch=epoch,
                )
                ba = BudgetApproval(
                    budget_approval_id=budget_approval_id,
                    project_id=project_id,
                    subject_id=subject_id,
                    max_cost_eur=float(max_cost_eur),
                    issued_at=now,
                    expires_at=expires_at,
                    approved_by=approver_id,
                    approved_device_id=approver_device_id,
                    surface=surface,
                    approval_epoch=epoch,
                    binding_digest=digest,
                )
                self.store.budget_approvals[budget_approval_id] = ba
                details: dict[str, Any] = {
                    "surface": surface,
                    "project_id": project_id,
                    "budget_approval_id": budget_approval_id,
                }
                if owner_confirmation is not None:
                    details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                    details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                    details["proof_id"] = owner_confirmation.proof_id
                    details["operation_kind"] = owner_confirmation.operation_kind
                res = self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="POLICY_ALLOW",
                    disposition="allowed_budget_approval",
                    details=details,
                    tx_info=tx_info,
                )
                return res, ba
        except PersistenceWriteError:
            return self._persistence_failure_result(req), None

    # ── Higher-Level Workflow Operations ─────────────────────────────────────

    def submit_proposal(
        self,
        *,
        principal: Principal,
        surface: str,
        proposal: Proposal,
    ) -> DecisionResult:
        """Submit an untrusted proposal. Always arrives held; never executes or authorises spend."""
        req = ActionRequest(
            request_id=f"prop-{proposal.proposal_id}",
            principal=principal,
            action="propose",
            surface=surface,
            project_id=proposal.project_id,
            subject_id=proposal.subject_id,
            target_alias=proposal.target,
            proposal=proposal,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                _, err = self._precheck_request(
                    req, require_budget_approval_on_proposal=False
                )
                if err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=err[0],
                        disposition=err[1],
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                self._advance_clock_watermark()
                # Store strictly held, stripping all untrusted metadata claims.
                self.store.held_proposals[proposal.proposal_id] = {
                    "proposal_id": proposal.proposal_id,
                    "project_id": proposal.project_id,
                    "subject_id": proposal.subject_id,
                    "action": proposal.action,
                    "brief_revision": proposal.brief_revision,
                    "repository": proposal.repository,
                    "commit": proposal.commit,
                    "target": proposal.target,
                    "tool": proposal.tool,
                    "executor_role": proposal.executor_role,
                    "limits": proposal.limits.to_dict(),
                    "allowed_resources": list(proposal.allowed_resources),
                    "state": "held",
                    "submitted_by": principal.principal_id,
                    "submitted_at": self.clock.now_iso(),
                }
                return self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="POLICY_ALLOW",
                    disposition="allowed_propose",
                    details={"surface": surface, "project_id": proposal.project_id},
                    tx_info=tx_info,
                )
        except PersistenceWriteError:
            return self._persistence_failure_result(req)

    def _resolve_grant_executor_role(
        self, grant_action: str, target: str, proposal_executor_role: str
    ) -> Optional[str]:
        if grant_action == "execute":
            return proposal_executor_role if proposal_executor_role in VALID_EXECUTE_ROLES else None
        if grant_action in ("interact", "resume"):
            return "owner"
        if grant_action == "publish" or (
            grant_action == "export"
            and (proposal_executor_role == "publication_reviewer" or target == "publisher-isolated")
        ):
            return "publication_reviewer"
        if grant_action == "stop":
            return "scheduler"
        return proposal_executor_role if proposal_executor_role in REQUIRED_ROLES else None

    def authorise_proposal(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        surface: str,
        proposal: Proposal,
        request_id: str,
        ttl_seconds: int = 600,
        grant_action: str = "execute",
        immutable_extract_digest: Optional[str] = None,
        recovery_scope: Optional[str] = None,
        budget_approval: Optional[BudgetApproval] = None,
        bound_run_id: Optional[str] = None,
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> tuple[DecisionResult, Optional[Grant]]:
        """Display and confirm a proposal on a trusted private surface to mint a Grant.

        Validates ALL invariants (principal, device/OwnerConfirmation, freshness,
        lockdown, limits, cumulative budget approval, recovery scope, executor role,
        publication extract digest, TTL) BEFORE emitting a single authoritative
        receipt — never emits a provisional allow receipt for a failed approval.
        """
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action="authorise",
            surface=surface,
            project_id=proposal.project_id,
            subject_id=proposal.subject_id,
            target_alias=proposal.target,
            proposal=proposal,
            budget_approval=budget_approval,
            owner_confirmation=owner_confirmation,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                if budget_approval is not None and not isinstance(budget_approval, BudgetApproval):
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="BUDGET_APPROVAL_INVALID",
                        disposition="denied_invalid_budget_approval",
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                    return res, None
                expected_op = canonical_authorise_grant_operation(
                    proposal=proposal,
                    request_id=request_id,
                    surface=surface,
                    ttl_seconds=ttl_seconds,
                    grant_action=grant_action,
                    immutable_extract_digest=immutable_extract_digest,
                    recovery_scope=recovery_scope,
                    budget_approval_id=(
                        budget_approval.budget_approval_id
                        if isinstance(budget_approval, BudgetApproval)
                        else None
                    ),
                    bound_run_id=bound_run_id,
                    executor_role=proposal.executor_role,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                _, err = self._precheck_request(
                    req,
                    is_resume_authorisation=(grant_action == "resume"),
                    expected_operation=expected_op,
                )
                if err is not None:
                    details: dict[str, Any] = {
                        "surface": surface,
                        "project_id": proposal.project_id,
                    }
                    if err[0] == "NON_AUTHORITY_SIGNAL" and isinstance(owner, Principal):
                        details["auth_signal"] = owner.auth_signal
                    if err[0] == "CLOCK_ROLLBACK_DETECTED":
                        details["clock_rollback_detected"] = True
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=err[0],
                        disposition=err[1],
                        details=details,
                        tx_info=tx_info,
                    )
                    return res, None

                if not is_valid_id(request_id):
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="INVALID_GRANT_REQUEST_ID",
                        disposition="denied_invalid_request_id",
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                # Do not allow duplicate request_id overwrite
                if request_id in self.store.issued_grants:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="DUPLICATE_GRANT_REQUEST_ID",
                        disposition="denied_duplicate_request_id",
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                # Validate non-empty trimmed core bound fields on proposal
                for bfield in (
                    proposal.project_id,
                    proposal.subject_id,
                    proposal.brief_revision,
                    proposal.repository,
                    proposal.commit,
                    proposal.target,
                    proposal.tool,
                ):
                    if not is_valid_id(bfield):
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="GRANT_MISSING_REQUIRED_BINDING",
                            disposition="denied_invalid_grant",
                            details={"surface": surface, "project_id": proposal.project_id},
                            tx_info=tx_info,
                        )
                        return res, None

                # Validate bound_run_id uniqueness across ALL grants, claims, runs, and workers
                if bound_run_id is not None:
                    if not is_valid_id(bound_run_id):
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="INVALID_RUN_ID",
                            disposition="denied_invalid_run_id",
                            details={"surface": surface, "project_id": proposal.project_id},
                            tx_info=tx_info,
                        )
                        return res, None
                    if self.store.is_run_id_in_use(bound_run_id):
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="RUN_ID_CONFLICT",
                            disposition="denied_run_id_conflict",
                            details={"surface": surface, "project_id": proposal.project_id},
                            tx_info=tx_info,
                        )
                        return res, None

                # Block ordinary approvals during fleet lockdown or target worker quarantine
                if grant_action != "resume":
                    if self.store.global_lockdown:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="LOCKDOWN_ACTIVE",
                            disposition="denied_lockdown",
                            details={"surface": surface, "project_id": proposal.project_id},
                            tx_info=tx_info,
                        )
                        return res, None
                    if grant_action in ("execute", "interact"):
                        w = self.store.workers.get(proposal.target)
                        if w is not None and (w.quarantined or w.lockdown):
                            res = self._emit_in_tx(
                                req,
                                allowed=False,
                                reason_code="WORKER_QUARANTINED",
                                disposition="denied_worker_quarantined",
                                details={"surface": surface, "project_id": proposal.project_id},
                                tx_info=tx_info,
                            )
                            return res, None
                        if self.store.unreconciled_orders_for(proposal.target):
                            res = self._emit_in_tx(
                                req,
                                allowed=False,
                                reason_code="OUTSTANDING_ORDERS_UNRECONCILED",
                                disposition="denied_outstanding_orders",
                                details={"surface": surface, "project_id": proposal.project_id},
                                tx_info=tx_info,
                            )
                            return res, None
                else:
                    # Distinct bound recovery scopes
                    if recovery_scope not in VALID_RECOVERY_SCOPES:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="INVALID_RECOVERY_SCOPE",
                            disposition="denied_invalid_recovery_scope",
                            details={"surface": surface, "project_id": proposal.project_id},
                            tx_info=tx_info,
                        )
                        return res, None
                    if recovery_scope == "fleet_lockdown_release" and proposal.target != "fleet":
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="RECOVERY_SCOPE_MISMATCH",
                            disposition="denied_recovery_scope_mismatch",
                            details={"surface": surface, "recovery_scope": recovery_scope},
                            tx_info=tx_info,
                        )
                        return res, None
                    if recovery_scope == "publication_unfreeze" and proposal.target != "publisher-isolated":
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="RECOVERY_SCOPE_MISMATCH",
                            disposition="denied_recovery_scope_mismatch",
                            details={"surface": surface, "recovery_scope": recovery_scope},
                            tx_info=tx_info,
                        )
                        return res, None
                    if recovery_scope == "worker_resume" and proposal.target not in self.store.workers:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="UNREGISTERED_WORKER",
                            disposition="denied_unregistered_worker",
                            details={"surface": surface, "recovery_scope": recovery_scope},
                            tx_info=tx_info,
                        )
                        return res, None

                # Proposal action must match requested grant_action
                if proposal.action != grant_action:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="GRANT_ACTION_MISMATCH",
                        disposition="denied_action_mismatch",
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                # Resolve and validate bound executor_role FIRST so publisher role applies uniformly
                exec_role = self._resolve_grant_executor_role(
                    grant_action, proposal.target, proposal.executor_role
                )
                if exec_role is None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="INVALID_EXECUTOR_ROLE",
                        disposition="denied_invalid_executor_role",
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                # Publication & publisher-export grants require explicit immutable extract digest
                # and unfrozen pipeline by actual publisher role/action (NOT literal target alias!)
                if grant_action == "publish" or (
                    grant_action == "export" and exec_role == "publication_reviewer"
                ):
                    if self.store.publication_frozen:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="PUBLICATION_FROZEN",
                            disposition="denied_publication_frozen",
                            details={"surface": surface, "project_id": proposal.project_id},
                            tx_info=tx_info,
                        )
                        return res, None
                    if not is_valid_id(immutable_extract_digest):
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="UNAPPROVED_PUBLICATION",
                            disposition="denied_unapproved_publication",
                            details={"surface": surface, "project_id": proposal.project_id},
                            tx_info=tx_info,
                        )
                        return res, None

                # Validate TTL BEFORE emitting any allow receipt
                max_ttl = (
                    self.policy["freshness_and_revocation"]["max_interact_ttl_seconds"]
                    if grant_action == "interact"
                    else self.policy["freshness_and_revocation"]["max_grant_ttl_seconds"]
                )
                if not is_valid_int_value(ttl_seconds) or ttl_seconds <= 0 or ttl_seconds > max_ttl:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="GRANT_TTL_EXCEEDS_POLICY",
                        disposition="denied_ttl_exceeded",
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                # Check limits & cumulative budget requirement for ALL actions
                lim_err = self._check_limits(
                    proposal.limits,
                    project_id=proposal.project_id,
                    subject_id=proposal.subject_id,
                    budget_approval=budget_approval,
                    require_budget_approval=True,
                )
                if lim_err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=lim_err[0],
                        disposition=lim_err[1],
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                # For execute grants, check machine capacity profile (and reclaim expired unstarted claims)
                if grant_action == "execute":
                    cap_err = self._check_worker_capacity(proposal.target, proposal.limits)
                    if cap_err is not None:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code=cap_err[0],
                            disposition=cap_err[1],
                            details={"surface": surface, "project_id": proposal.project_id},
                            tx_info=tx_info,
                        )
                        return res, None

                issued_at = self._advance_clock_watermark()
                conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, issued_at)
                if conf_err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=conf_err[0],
                        disposition=conf_err[1],
                        details={"surface": surface, "project_id": proposal.project_id},
                        tx_info=tx_info,
                    )
                    return res, None

                # Authoritatively assign immutable non-empty bound_run_id at approval for execute grants
                effective_bound_run_id = bound_run_id
                if grant_action == "execute" and effective_bound_run_id is None:
                    effective_bound_run_id = self.store.next_run_id(request_id)

                expires_at = issued_at + ttl_seconds
                epoch = self.store.approval_epoch
                pub_epoch = self.store.publication_epoch
                ba_id = budget_approval.budget_approval_id if budget_approval is not None else None
                approver_id, approver_device_id = self._effective_approver_identity(
                    owner, device, owner_confirmation
                )
                digest = compute_binding_digest(
                    request_id=request_id,
                    action=grant_action,
                    project_id=proposal.project_id,
                    subject_id=proposal.subject_id,
                    brief_revision=proposal.brief_revision,
                    repository=proposal.repository,
                    commit=proposal.commit,
                    target=proposal.target,
                    tool=proposal.tool,
                    limits=proposal.limits,
                    allowed_resources=proposal.allowed_resources,
                    expires_at=expires_at,
                    immutable_extract_digest=immutable_extract_digest,
                    approval_epoch=epoch,
                    recovery_scope=recovery_scope,
                    budget_approval_id=ba_id,
                    executor_role=exec_role,
                    publication_epoch=pub_epoch,
                    bound_run_id=effective_bound_run_id,
                )
                grant = Grant(
                    request_id=request_id,
                    action=grant_action,
                    project_id=proposal.project_id,
                    subject_id=proposal.subject_id,
                    brief_revision=proposal.brief_revision,
                    repository=proposal.repository,
                    commit=proposal.commit,
                    target=proposal.target,
                    tool=proposal.tool,
                    limits=proposal.limits,
                    allowed_resources=proposal.allowed_resources,
                    issued_at=issued_at,
                    expires_at=expires_at,
                    approved_by=approver_id,
                    approved_device_id=approver_device_id,
                    surface=surface,
                    binding_digest=digest,
                    immutable_extract_digest=immutable_extract_digest,
                    approval_epoch=epoch,
                    recovery_scope=recovery_scope,
                    budget_approval_id=ba_id,
                    executor_role=exec_role,
                    publication_epoch=pub_epoch,
                    bound_run_id=effective_bound_run_id,
                )
                dispatch_spec = {
                    "action": proposal.action,
                    "project_id": proposal.project_id,
                    "subject_id": proposal.subject_id,
                    "brief_revision": proposal.brief_revision,
                    "repository": proposal.repository,
                    "commit": proposal.commit,
                    "target": proposal.target,
                    "tool": proposal.tool,
                    "executor_role": exec_role,
                    "limits": proposal.limits.to_dict(),
                    "allowed_resources": list(proposal.allowed_resources),
                    "bound_run_id": effective_bound_run_id,
                }
                self.store.record_issued_grant(grant, dispatch_spec=dispatch_spec)

                # Commit cumulative spend accounting against BudgetApproval
                if ba_id is not None and float(proposal.limits.cost_eur) > 0.0:
                    self.store.record_budget_spend(ba_id, grant.request_id, float(proposal.limits.cost_eur))

                details = {
                    "surface": surface,
                    "project_id": proposal.project_id,
                    "executor_role": exec_role,
                }
                if recovery_scope:
                    details["recovery_scope"] = recovery_scope
                if ba_id:
                    details["budget_approval_id"] = ba_id
                if owner_confirmation is not None:
                    details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                    details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                    details["proof_id"] = owner_confirmation.proof_id
                    details["operation_kind"] = owner_confirmation.operation_kind
                res = self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="POLICY_ALLOW",
                    disposition="allowed_authorise",
                    details=details,
                    grant_id=grant.request_id,
                    tx_info=tx_info,
                )
                return res, grant
        except PersistenceWriteError:
            return self._persistence_failure_result(req), None

    def consume_grant(
        self,
        *,
        scheduler: Principal,
        grant: Grant,
        proposal: Optional[Proposal] = None,
        surface: str = "private_control",
        attempt_id: Optional[str] = None,
        budget_approval: Optional[BudgetApproval] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> DecisionResult:
        """Scheduler atomically claims a single-use grant and persists a Timire claim."""
        req = ActionRequest(
            request_id=f"consume-{grant.request_id}-{scheduler.principal_id}",
            principal=scheduler,
            action="consume",
            surface=surface,
            project_id=grant.project_id,
            subject_id=grant.subject_id,
            target_alias=grant.target,
            grant=grant,
            proposal=proposal,
            payload=dict(payload or {}),
            attempt_id=attempt_id,
            budget_approval=budget_approval,
        )
        return self.evaluate(req)

    def execute_on_worker(
        self,
        *,
        worker_principal: Principal,
        worker_alias: str,
        grant: Optional[Grant],
        proposal: Optional[Proposal] = None,
        surface: str = "private_control",
        run_id: Optional[str] = None,
        attempt_id: Optional[str] = None,
        budget_approval: Optional[BudgetApproval] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> DecisionResult:
        """Worker pre-launch recheck (requiring authoritative Timire claim) and one recorded start.

        All state changes (claim transition, executed grant, running job,
        active allocation, side-effect counter, run event, receipt) commit
        atomically together. A denied command produces zero side effects and
        preserves any legitimate claimant's claim.
        """
        eff_payload = dict(payload or {})
        if run_id is not None:
            eff_payload["run_id"] = run_id
        req = ActionRequest(
            request_id=f"exec-{grant.request_id if grant else 'none'}-{worker_alias}",
            principal=worker_principal,
            action="execute",
            surface=surface,
            project_id=grant.project_id if grant else (proposal.project_id if proposal else None),
            subject_id=grant.subject_id if grant else (proposal.subject_id if proposal else "unknown"),
            target_alias=worker_alias,
            grant=grant,
            proposal=proposal,
            payload=eff_payload,
            attempt_id=attempt_id,
            budget_approval=budget_approval,
        )
        return self.evaluate(req)

    def mark_claim_launch_uncertain(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        grant_request_id: str,
        surface: str = "private_control",
        request_id: str = "mark-launch-uncertain",
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> DecisionResult:
        """Mark an active claimed launch as uncertain so expired-claim reclamation NEVER frees its capacity."""
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action="quarantine",
            surface=surface,
            project_id=None,
            subject_id=grant_request_id,
            target_alias="claim-reconciliation",
            owner_confirmation=owner_confirmation,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                expected_op = canonical_mark_claim_uncertain_operation(
                    grant_request_id=grant_request_id,
                    request_id=request_id,
                    surface=surface,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                auth_err = self._check_owner_admin_auth(
                    req, require_fresh=False, expected_operation=expected_op
                )
                if auth_err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=auth_err[0],
                        disposition=auth_err[1],
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                claim = self.store.claims.get(grant_request_id)
                if claim is None or claim.state != "claimed":
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="CLAIM_INVALID_STATE",
                        disposition="denied_invalid_claim",
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                now = self._advance_clock_watermark()
                conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, now)
                if conf_err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=conf_err[0],
                        disposition=conf_err[1],
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                claim.launch_uncertain = True
                details: dict[str, Any] = {"surface": surface, "worker_alias": claim.target_worker}
                if owner_confirmation is not None:
                    details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                    details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                    details["proof_id"] = owner_confirmation.proof_id
                    details["operation_kind"] = owner_confirmation.operation_kind
                return self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="CLAIM_MARKED_UNCERTAIN",
                    disposition="marked_launch_uncertain",
                    details=details,
                    grant_id=grant_request_id,
                    claim_id=claim.claim_id,
                    tx_info=tx_info,
                )
        except PersistenceWriteError:
            return self._persistence_failure_result(req)

    def reconcile_uncertain_claim(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        grant_request_id: str,
        confirmed_not_started: bool,
        surface: str = "private_control",
        request_id: str = "reconcile-uncertain-claim",
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> DecisionResult:
        """Explicitly reconcile an uncertain launch claim; releases capacity ONLY if confirmed not started."""
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action="quarantine",
            surface=surface,
            project_id=None,
            subject_id=grant_request_id,
            target_alias="claim-reconciliation",
            owner_confirmation=owner_confirmation,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                if not isinstance(confirmed_not_started, bool):
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="INVALID_RESOURCE_VALUE",
                        disposition="denied_invalid_reconciliation",
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                expected_op = canonical_reconcile_uncertain_claim_operation(
                    grant_request_id=grant_request_id,
                    confirmed_not_started=confirmed_not_started,
                    request_id=request_id,
                    surface=surface,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                auth_err = self._check_owner_admin_auth(
                    req, require_fresh=True, expected_operation=expected_op
                )
                if auth_err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=auth_err[0],
                        disposition=auth_err[1],
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                if confirmed_not_started and self.store.reconciliation_required:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="RECONCILIATION_REQUIRED",
                        disposition="denied_reconciliation_required",
                        details={
                            "surface": surface,
                            "reconciliation_required": True,
                            "persistence_degraded": self.store.degraded_persistence,
                        },
                        grant_id=grant_request_id,
                        tx_info=tx_info,
                    )
                claim = self.store.claims.get(grant_request_id)
                if claim is None or not claim.launch_uncertain:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="CLAIM_INVALID_STATE",
                        disposition="denied_invalid_claim",
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                now = self._advance_clock_watermark()
                if confirmed_not_started:
                    conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, now)
                    if conf_err is not None:
                        return self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code=conf_err[0],
                            disposition=conf_err[1],
                            details={"surface": surface},
                            tx_info=tx_info,
                        )
                    claim.launch_uncertain = False
                    claim.state = "invalidated"
                    claim.invalidated_reason = "UNCERTAIN_LAUNCH_RECONCILED_NOT_STARTED"
                    claim.reserved_resources = {}
                    details: dict[str, Any] = {"surface": surface, "worker_alias": claim.target_worker}
                    if owner_confirmation is not None:
                        details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                        details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                        details["proof_id"] = owner_confirmation.proof_id
                        details["operation_kind"] = owner_confirmation.operation_kind
                    return self._emit_in_tx(
                        req,
                        allowed=True,
                        reason_code="UNCERTAIN_CLAIM_RELEASED",
                        disposition="reconciled_claim_released",
                        details=details,
                        grant_id=grant_request_id,
                        claim_id=claim.claim_id,
                        tx_info=tx_info,
                    )
                return self._emit_in_tx(
                    req,
                    allowed=False,
                    reason_code="LAUNCH_STILL_UNCERTAIN",
                    disposition="denied_launch_uncertain",
                    details={"surface": surface, "worker_alias": claim.target_worker},
                    grant_id=grant_request_id,
                    claim_id=claim.claim_id,
                    tx_info=tx_info,
                )
        except PersistenceWriteError:
            return self._persistence_failure_result(req)

    def complete_run(
        self,
        *,
        worker_alias: str,
        run_id: str,
        final_state: str = "finished",
        worker_principal: Optional[Principal] = None,
        attempt_id: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Mark an active running job completed/stopped and release its capacity allocation.

        Enforces strict public completion authentication and terminal lineage (REV-R3-01):
        - Requires a valid, non-revoked, bound `worker_principal` matching the run's
          exact `executor_role` (`worker` vs `coding_agent`), `worker_alias`, and project.
        - Requires exact matching `attempt_id`, connected worker, fresh auth sync,
          current `revocation_epoch`, and non-degraded persistence (`reconciliation_required=False`).
        - Matches authoritative `runs`, `executed_grants`, `claims`, `running_jobs`, and
          `active_allocations`; rejects clock rollback, terminal event order violations,
          and replay without releasing capacity.
        - Emits a safe audit receipt on both allow and deny; on durable write failure
          rolls back all state/allocations and buffers reconciliation evidence truthfully.
        """
        terminal_states = ("finished", "stopped", "failed", "cancelled", "superseded")
        safe_run_id = run_id if isinstance(run_id, str) and run_id.strip() else "invalid-run"
        safe_worker = worker_alias if isinstance(worker_alias, str) and worker_alias.strip() else "invalid-worker"
        safe_req_id = request_id if is_valid_id(request_id) else f"complete-{safe_run_id}"
        safe_principal = worker_principal if isinstance(worker_principal, Principal) else None
        safe_attempt = attempt_id if is_valid_id(attempt_id) else None

        base_req = ActionRequest(
            request_id=safe_req_id,
            principal=safe_principal,
            action="execute",
            surface="private_control",
            project_id=None,
            subject_id=safe_run_id,
            target_alias=safe_worker,
            attempt_id=safe_attempt,
        )

        denial_error: Optional[str] = None
        denial_receipt_fallback: Optional[Receipt] = None
        grant_id_ref: Optional[str] = None
        claim_id_ref: Optional[str] = None
        completed_result: Optional[dict[str, Any]] = None

        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                # Resolve best-effort audit context without mutating anything
                run_rec = self.store.runs.get(run_id) if is_valid_id(run_id) else None
                grant_id_ref = run_rec.get("grant_id") if isinstance(run_rec, dict) else None
                exec_rec = (
                    self.store.executed_grants.get(grant_id_ref)
                    if isinstance(grant_id_ref, str)
                    else None
                )
                claim = (
                    self.store.claims.get(grant_id_ref)
                    if isinstance(grant_id_ref, str)
                    else None
                )
                claim_id_ref = claim.claim_id if claim is not None else None
                exec_project = exec_rec.get("project_id") if isinstance(exec_rec, dict) else None
                exec_subject = (
                    exec_rec.get("subject_id")
                    if isinstance(exec_rec, dict) and is_valid_id(exec_rec.get("subject_id"))
                    else safe_run_id
                )
                req = ActionRequest(
                    request_id=safe_req_id,
                    principal=safe_principal,
                    action="execute",
                    surface="private_control",
                    project_id=exec_project if is_valid_id(exec_project) else None,
                    subject_id=exec_subject,
                    target_alias=safe_worker,
                    attempt_id=safe_attempt,
                )

                def _record_deny(
                    reason_code: str,
                    disposition: str,
                    msg: str,
                    *,
                    extra: Optional[dict[str, Any]] = None,
                ) -> None:
                    nonlocal denial_error, denial_receipt_fallback
                    det: dict[str, Any] = {
                        "surface": "private_control",
                        "project_id": req.project_id,
                        "worker_alias": safe_worker,
                    }
                    if extra:
                        det.update(extra)
                    d_res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=reason_code,
                        disposition=disposition,
                        details=det,
                        attempt_id=safe_attempt,
                        grant_id=grant_id_ref,
                        claim_id=claim_id_ref,
                        run_id=safe_run_id if is_valid_id(run_id) else None,
                        tx_info=tx_info,
                    )
                    denial_receipt_fallback = d_res.receipt
                    denial_error = f"{reason_code}: {msg}"

                # 1. Parameter & mandatory identity validation
                if not isinstance(final_state, str) or final_state not in terminal_states:
                    _record_deny("INVALID_TERMINAL_STATE", "denied_invalid_terminal_state", f"Invalid terminal run state: {final_state!r}")
                elif not is_valid_id(worker_alias):
                    _record_deny("INVALID_WORKER_ALIAS", "denied_invalid_worker_alias", "worker_alias must be a non-empty trimmed string")
                elif not is_valid_id(run_id):
                    _record_deny("INVALID_RUN_ID", "denied_invalid_run_id", "run_id must be a non-empty trimmed string")
                elif request_id is not None and not is_valid_id(request_id):
                    _record_deny("INVALID_REQUEST_ID", "denied_invalid_request_id", "request_id must be a non-empty trimmed string")
                elif worker_principal is None or not isinstance(worker_principal, Principal):
                    _record_deny("UNKNOWN_PRINCIPAL", "denied_completion_auth", "Authenticated bound worker_principal is required for complete_run")
                elif attempt_id is None or not is_valid_id(attempt_id):
                    _record_deny("INVALID_ATTEMPT_ID", "denied_invalid_attempt_id", "Valid bound attempt_id is required for complete_run")
                elif self.store.reconciliation_required:
                    _record_deny("RECONCILIATION_REQUIRED", "denied_reconciliation_required", "Cannot complete run or release capacity while persistence reconciliation is required")
                else:
                    # 2. Authenticate principal, signal, role, worker binding, and connection
                    prin_err = self._check_principal_identity_and_signal(
                        worker_principal, action="execute", surface="private_control"
                    )
                    if prin_err is not None:
                        _record_deny(prin_err[0], prin_err[1], f"Worker principal authentication failed: {prin_err[0]}")
                    elif worker_principal.role not in VALID_EXECUTE_ROLES:
                        _record_deny("ACTION_NOT_PERMITTED_FOR_ROLE", "denied_by_matrix", f"Role {worker_principal.role!r} is not permitted to complete runs")
                    else:
                        id_err = self._check_worker_identity(
                            worker_principal, worker_alias, require_connected=True
                        )
                        if id_err is not None:
                            _record_deny(id_err[0], id_err[1], f"Worker principal identity/connection check failed: {id_err[0]}")
                        else:
                            worker = self.store.workers[worker_alias]
                            # 3. Freshness, clock rollback, and worker revocation epoch
                            fresh_err = self._check_clock_and_freshness(worker=worker)
                            if fresh_err is not None:
                                extra = {"clock_rollback_detected": True} if fresh_err[0] == "CLOCK_ROLLBACK_DETECTED" else None
                                _record_deny(fresh_err[0], fresh_err[1], f"Worker freshness/epoch/clock check failed: {fresh_err[0]}", extra=extra)
                            elif run_rec is None:
                                _record_deny("UNKNOWN_RUN_ID", "denied_unknown_run_id", f"Unknown run_id: {run_id!r}")
                            elif run_rec.get("state") in terminal_states:
                                _record_deny("RUN_ALREADY_TERMINAL", "denied_run_completion_replay", f"Run {run_id!r} is already in terminal state {run_rec.get('state')!r}")
                            elif run_rec.get("state") != "started":
                                _record_deny("RUN_INVALID_STATE", "denied_invalid_run_state", f"Run {run_id!r} is in non-active state {run_rec.get('state')!r}")
                            elif not grant_id_ref or exec_rec is None or claim is None:
                                _record_deny("MISSING_EXECUTION_RECORD", "denied_missing_execution_record", f"Run {run_id!r} lacks authoritative execution/claim lineage")
                            elif claim.state != "started":
                                _record_deny("CLAIM_INVALID_STATE", "denied_invalid_claim", f"Claim for run {run_id!r} is in state {claim.state!r}")
                            elif not _has_project_scope(worker_principal, exec_project):
                                _record_deny("CROSS_PROJECT_ACCESS_DENIED", "denied_cross_project", f"Principal {worker_principal.principal_id!r} is not assigned to project {exec_project!r}")
                            elif (
                                run_rec.get("worker_alias") != worker_alias
                                or exec_rec.get("worker_alias") != worker_alias
                                or claim.target_worker != worker_alias
                            ):
                                _record_deny("WORKER_OWNERSHIP_MISMATCH", "denied_worker_ownership_mismatch", f"Run {run_id!r} does not belong to worker {worker_alias!r}")
                            elif (
                                exec_rec.get("executor_role") not in VALID_EXECUTE_ROLES
                                or claim.executor_role != exec_rec.get("executor_role")
                                or worker_principal.role != exec_rec.get("executor_role")
                            ):
                                _record_deny(
                                    "EXECUTOR_ROLE_MISMATCH",
                                    "denied_executor_role_mismatch",
                                    f"Principal role {worker_principal.role!r} does not match authoritative executor_role {exec_rec.get('executor_role')!r}",
                                )
                            elif not is_valid_id(exec_rec.get("executed_by")):
                                _record_deny(
                                    "MISSING_EXECUTION_PRINCIPAL",
                                    "denied_missing_execution_principal",
                                    f"Run {run_id!r} lacks authoritative executed_by principal binding",
                                )
                            elif (
                                worker_principal.principal_id != exec_rec.get("executed_by")
                                or (
                                    run_rec.get("executed_by") is not None
                                    and run_rec.get("executed_by") != exec_rec.get("executed_by")
                                )
                            ):
                                _record_deny(
                                    "EXECUTOR_PRINCIPAL_MISMATCH",
                                    "denied_executor_principal_mismatch",
                                    f"Principal {worker_principal.principal_id!r} does not match authoritative executing principal {exec_rec.get('executed_by')!r}",
                                )
                            elif exec_rec.get("run_id") != run_id or claim.run_id != run_id:
                                _record_deny("RUN_ID_BINDING_MISMATCH", "denied_run_id_mismatch", f"Authoritative run_id binding mismatch for {run_id!r}")
                            elif (
                                exec_rec.get("attempt_id") != attempt_id
                                or run_rec.get("attempt_id") != attempt_id
                                or claim.attempt_id != attempt_id
                            ):
                                _record_deny("ATTEMPT_ID_BINDING_MISMATCH", "denied_attempt_id_mismatch", f"attempt_id {attempt_id!r} does not match authoritative attempt {exec_rec.get('attempt_id')!r}")
                            elif run_id not in worker.running_jobs or worker.running_jobs.get(run_id) != "running":
                                _record_deny("RUN_NOT_ACTIVE_ON_WORKER", "denied_run_not_active", f"Run {run_id!r} is not actively running on worker {worker_alias!r}")
                            elif run_id not in worker.active_allocations:
                                _record_deny("MISSING_ACTIVE_ALLOCATION", "denied_missing_active_allocation", f"Run {run_id!r} has no active allocation on worker {worker_alias!r}")
                            elif any(
                                other_alias != worker_alias
                                and (run_id in other_worker.running_jobs or run_id in other_worker.active_allocations)
                                for other_alias, other_worker in self.store.workers.items()
                            ):
                                _record_deny("RUN_OWNERSHIP_CONFLICT", "denied_run_ownership_conflict", f"Run {run_id!r} is present on another worker")
                            else:
                                now = self.clock.now_ts
                                exec_ts = float(exec_rec["executed_at"])
                                latest_ts = float(run_rec.get("latest_ts", -1.0))
                                existing_events = run_rec.get("events", [])
                                if now < exec_ts or now < latest_ts:
                                    _record_deny(
                                        "CLOCK_ROLLBACK_DETECTED",
                                        "denied_clock_rollback",
                                        f"Completion timestamp {now} precedes execution/latest timestamp",
                                        extra={"clock_rollback_detected": True},
                                    )
                                elif any(e.get("event_type") in terminal_states for e in existing_events):
                                    _record_deny("RUN_ALREADY_TERMINAL", "denied_run_completion_replay", f"Run {run_id!r} already has a terminal event")
                                elif any(float(e.get("occurrence_ts", -1.0)) > now for e in existing_events):
                                    _record_deny("TERMINAL_EVENT_ORDER_VIOLATION", "denied_terminal_event_order", f"Completion timestamp {now} violates existing event order")
                                else:
                                    # 4. Atomic completion, capacity release, audit receipt, and lineage update
                                    now = self._advance_clock_watermark()
                                    allow_res = self._emit_in_tx(
                                        req,
                                        allowed=True,
                                        reason_code="RUN_COMPLETED",
                                        disposition=f"completed_{final_state}",
                                        details={
                                            "surface": "private_control",
                                            "project_id": exec_project,
                                            "worker_alias": worker_alias,
                                            "executor_role": worker_principal.role,
                                            "completed_by": worker_principal.principal_id,
                                            "completed_role": worker_principal.role,
                                            "final_state": final_state,
                                            "durable_ack": True,
                                            "persistence_degraded": False,
                                        },
                                        attempt_id=attempt_id,
                                        grant_id=grant_id_ref,
                                        claim_id=claim.claim_id,
                                        run_id=run_id,
                                        tx_info=tx_info,
                                    )
                                    worker.running_jobs[run_id] = final_state
                                    worker.active_allocations.pop(run_id, None)
                                    updated = self.store.record_run_event(
                                        run_id,
                                        final_state,
                                        now,
                                        grant_id=grant_id_ref,
                                        claim_id=claim.claim_id,
                                        attempt_id=attempt_id,
                                        worker_alias=worker_alias,
                                        actor_id=worker_principal.principal_id,
                                        actor_role=worker_principal.role,
                                        terminal_source="authenticated_completion",
                                        completion_receipt_id=allow_res.receipt.receipt_id,
                                    )
                                    completed_result = {
                                        **updated,
                                        "durable_ack": True,
                                        "persistence_degraded": False,
                                    }
        except PersistenceWriteError:
            # Store transaction rolled back ALL state/allocations and marked
            # degraded_persistence=True & reconciliation_required=True.
            # Retain explicit reconciliation evidence under store lock.
            if denial_error is not None:
                if denial_receipt_fallback is not None:
                    self.store.buffer_pending_audit_receipt(denial_receipt_fallback)
                raise ValueError(denial_error)
            fail_res = self._persistence_failure_result(
                base_req,
                attempt_id=safe_attempt,
                grant_id=grant_id_ref,
                claim_id=claim_id_ref,
                run_id=safe_run_id if is_valid_id(run_id) else None,
            )
            self.store.buffer_pending_audit_receipt(fail_res.receipt)
            raise

        if denial_error is not None:
            raise ValueError(denial_error)
        assert completed_result is not None
        return completed_result

    # ── Direct Multi-Device Emergency Control, Interlocks & Scoped Recovery ──

    def _check_owner_admin_auth(
        self,
        req: ActionRequest,
        *,
        require_fresh: bool = False,
        allow_private_verifier_with_confirmation: bool = True,
        expected_operation: Optional[CanonicalOperation] = None,
    ) -> Optional[tuple[str, str]]:
        """Strict auth for owner/fleet admin operations (NEVER admits worker role)."""
        prin_err = self._check_principal_identity_and_signal(
            req.principal, action=req.action, surface=req.surface
        )
        if prin_err is not None:
            return prin_err

        assert req.principal is not None
        role = req.principal.role
        if role not in ("owner", "private_verifier"):
            return ("ACTION_NOT_PERMITTED_FOR_ROLE", "denied_by_matrix")
        if role == "private_verifier" and not allow_private_verifier_with_confirmation:
            return ("ACTION_NOT_PERMITTED_FOR_ROLE", "denied_by_matrix")

        rule = self.policy["matrix"].get(role, {}).get(req.action, {"allow": False})
        if not rule.get("allow", False):
            return ("ACTION_NOT_PERMITTED_FOR_ROLE", "denied_by_matrix")
        surface_cfg = self.policy["trust_surfaces"].get(req.surface)
        if (
            surface_cfg is None
            or req.surface not in rule.get("surfaces", [])
            or not surface_cfg.get("trusted_for_admin", False)
        ):
            return ("UNTRUSTED_SURFACE", "denied_untrusted_surface")

        if role == "owner":
            dev_err = self._check_device_identity(req.device, req.principal.principal_id)
            if dev_err is not None:
                return dev_err
            if req.owner_confirmation is not None:
                eff_op = expected_operation or canonical_direct_evaluate_operation(
                    req=req,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                conf_err = self._verify_owner_confirmation(
                    req, expected_operation=eff_op, require_project_scope=False
                )
                if conf_err is not None:
                    return conf_err
        else:
            eff_op = expected_operation or canonical_direct_evaluate_operation(
                req=req,
                approval_epoch=self.store.approval_epoch,
                revocation_epoch=self.store.revocation_epoch,
                publication_epoch=self.store.publication_epoch,
            )
            conf_err = self._verify_owner_confirmation(
                req, expected_operation=eff_op, require_project_scope=False
            )
            if conf_err is not None:
                return conf_err

        if require_fresh:
            fresh_err = self._check_clock_and_freshness()
            if fresh_err is not None:
                return fresh_err
        return None

    def revoke_device(
        self,
        *,
        owner: Principal,
        acting_device: Optional[Device],
        target_device_id: str,
        surface: str = "private_control",
        request_id: str = "revoke-device",
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> DecisionResult:
        """Revoke a lost or compromised owner device from another enrolled device."""
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=acting_device,
            action="revoke",
            surface=surface,
            project_id=None,
            subject_id=target_device_id,
            target_alias=target_device_id,
            owner_confirmation=owner_confirmation,
        )
        with self.store.transaction(allow_local_on_failure=True) as tx_info:
            expected_op = canonical_revoke_device_operation(
                target_device_id=target_device_id,
                request_id=request_id,
                surface=surface,
                approval_epoch=self.store.approval_epoch,
                revocation_epoch=self.store.revocation_epoch,
                publication_epoch=self.store.publication_epoch,
            )
            auth_err = self._check_owner_admin_auth(
                req, require_fresh=False, expected_operation=expected_op
            )
            if auth_err is not None:
                res = self._emit_in_tx(
                    req,
                    allowed=False,
                    reason_code=auth_err[0],
                    disposition=auth_err[1],
                    details={"surface": surface},
                    tx_info=tx_info,
                )
            elif not is_valid_id(target_device_id):
                res = self._emit_in_tx(
                    req,
                    allowed=False,
                    reason_code="INVALID_REVOCATION_TARGET",
                    disposition="denied_invalid_revocation_target",
                    details={"surface": surface},
                    tx_info=tx_info,
                )
            else:
                now = self._monotonic_event_ts()
                conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, now)
                if conf_err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=conf_err[0],
                        disposition=conf_err[1],
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                else:
                    self.store.revoked_devices.add(target_device_id)
                    self.store.revocation_epoch += 1
                    self.store.invalidate_grants_and_claims(
                        reason="DEVICE_REVOKED",
                        approved_device_id=target_device_id,
                        include_resume=True,
                    )
                    for alias, w in self.store.workers.items():
                        self.store.revocation_deliveries[alias] = {
                            "target_epoch": self.store.revocation_epoch,
                            "revoked_at": now,
                            "delivered_at": None,
                            "lag_seconds": None,
                            "within_propagation_target": None,
                            "confirmed": False,
                            "delivery_state": "pending" if w.connected else "unconfirmed_isolated",
                        }
                    details: dict[str, Any] = {
                        "surface": surface,
                        "revocation_epoch": self.store.revocation_epoch,
                    }
                    if owner_confirmation is not None:
                        details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                        details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                        details["proof_id"] = owner_confirmation.proof_id
                        details["operation_kind"] = owner_confirmation.operation_kind
                    res = self._emit_in_tx(
                        req,
                        allowed=True,
                        reason_code="POLICY_ALLOW",
                        disposition="allowed_revoke",
                        details=details,
                        occurrence_ts=now,
                        tx_info=tx_info,
                    )
        return self._apply_degraded_tx_outcome(res, tx_info)

    def revoke_principal(
        self,
        *,
        owner: Principal,
        acting_device: Optional[Device],
        target_principal_id: str,
        surface: str = "private_control",
        request_id: str = "revoke-principal",
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> DecisionResult:
        """Explicitly revoke a principal (assistant, agent, scheduler, worker, or compromised identity)."""
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=acting_device,
            action="revoke",
            surface=surface,
            project_id=None,
            subject_id=target_principal_id,
            target_alias=target_principal_id,
            owner_confirmation=owner_confirmation,
        )
        with self.store.transaction(allow_local_on_failure=True) as tx_info:
            expected_op = canonical_revoke_principal_operation(
                target_principal_id=target_principal_id,
                request_id=request_id,
                surface=surface,
                approval_epoch=self.store.approval_epoch,
                revocation_epoch=self.store.revocation_epoch,
                publication_epoch=self.store.publication_epoch,
            )
            auth_err = self._check_owner_admin_auth(
                req, require_fresh=False, expected_operation=expected_op
            )
            if auth_err is not None:
                res = self._emit_in_tx(
                    req,
                    allowed=False,
                    reason_code=auth_err[0],
                    disposition=auth_err[1],
                    details={"surface": surface},
                    tx_info=tx_info,
                )
            elif not is_valid_id(target_principal_id):
                res = self._emit_in_tx(
                    req,
                    allowed=False,
                    reason_code="INVALID_REVOCATION_TARGET",
                    disposition="denied_invalid_revocation_target",
                    details={"surface": surface},
                    tx_info=tx_info,
                )
            else:
                now = self._monotonic_event_ts()
                conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, now)
                if conf_err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=conf_err[0],
                        disposition=conf_err[1],
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                else:
                    self.store.revoked_principals.add(target_principal_id)
                    self.store.revocation_epoch += 1
                    # Invalidate grants approved by this principal AND claims claimed by this principal
                    self.store.invalidate_grants_and_claims(
                        reason="PRINCIPAL_REVOKED",
                        approved_by=target_principal_id,
                        claimant_id=target_principal_id,
                        include_resume=True,
                    )
                    # Also invalidate grants/claims targeting any worker bound to this revoked worker principal
                    for alias, w in self.store.workers.items():
                        if w.principal_id == target_principal_id:
                            self.store.invalidate_grants_and_claims(
                                reason="PRINCIPAL_REVOKED",
                                worker_alias=alias,
                                include_resume=True,
                            )
                        self.store.revocation_deliveries[alias] = {
                            "target_epoch": self.store.revocation_epoch,
                            "revoked_at": now,
                            "delivered_at": None,
                            "lag_seconds": None,
                            "within_propagation_target": None,
                            "confirmed": False,
                            "delivery_state": "pending" if w.connected else "unconfirmed_isolated",
                        }
                    details: dict[str, Any] = {
                        "surface": surface,
                        "revocation_epoch": self.store.revocation_epoch,
                    }
                    if owner_confirmation is not None:
                        details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                        details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                        details["proof_id"] = owner_confirmation.proof_id
                        details["operation_kind"] = owner_confirmation.operation_kind
                    res = self._emit_in_tx(
                        req,
                        allowed=True,
                        reason_code="POLICY_ALLOW",
                        disposition="allowed_revoke_principal",
                        details=details,
                        occurrence_ts=now,
                        tx_info=tx_info,
                    )
        return self._apply_degraded_tx_outcome(res, tx_info)

    def propagate_revocation(self, worker_alias: str) -> dict[str, Any]:
        """Simulate revocation propagation to a worker durably and report commit outcome truthfully."""
        delivered_locally = False
        with self.store.transaction(allow_local_on_failure=True) as tx_info:
            rollback_detected = self._is_clock_rolled_back()
            now = self._monotonic_event_ts()
            worker = self.store.workers.get(worker_alias)
            rec = self.store.revocation_deliveries.get(worker_alias)
            target_sec = self.policy["freshness_and_revocation"][
                "revocation_propagation_target_seconds"
            ]
            if worker is None or not worker.connected:
                status: dict[str, Any] = {
                    "worker_alias": worker_alias,
                    "target_epoch": self.store.revocation_epoch,
                    "revoked_at": rec["revoked_at"] if rec else now,
                    "delivered_at": None,
                    "lag_seconds": max(0.0, now - rec["revoked_at"]) if rec else 0.0,
                    "within_propagation_target": False,
                    "confirmed": False,
                    "durable_ack": True,
                    "persistence_degraded": False,
                    "delivery_state": "unconfirmed_isolated",
                    "live_sla_claimed": False,
                }
                self.store.revocation_deliveries[worker_alias] = status
            else:
                revoked_at = rec["revoked_at"] if rec else now
                lag = max(0.0, now - revoked_at)
                within = lag <= target_sec
                worker.last_revocation_epoch = self.store.revocation_epoch
                if not rollback_detected:
                    worker.last_auth_sync_ts = now
                delivered_locally = True
                status = {
                    "worker_alias": worker_alias,
                    "target_epoch": self.store.revocation_epoch,
                    "revoked_at": revoked_at,
                    "delivered_at": now,
                    "lag_seconds": lag,
                    "within_propagation_target": within,
                    "confirmed": True,
                    "durable_ack": True,
                    "persistence_degraded": False,
                    "delivery_state": "confirmed_within_target" if within else "confirmed_delayed",
                    "live_sla_claimed": False,
                }
                self.store.revocation_deliveries[worker_alias] = status
                # Buffer propagation receipt in tx_info so degraded write failures preserve evidence atomically
                prop_req = ActionRequest(
                    request_id=f"propagate-revocation-{worker_alias}-ep{self.store.revocation_epoch}",
                    principal=Principal(
                        principal_id="private-verifier-system",
                        role="private_verifier",
                        assigned_projects=frozenset(),
                    ),
                    action="revoke",
                    surface="private_control",
                    project_id=None,
                    subject_id=f"revocation-epoch-{self.store.revocation_epoch}",
                    target_alias=worker_alias,
                )
                rcpt = self._build_receipt(
                    prop_req,
                    allowed=True,
                    reason_code="REVOCATION_PROPAGATED",
                    disposition="revocation_propagated",
                    details={
                        "surface": "private_control",
                        "worker_alias": worker_alias,
                        "revocation_epoch": self.store.revocation_epoch,
                        "within_propagation_target": within,
                        "delivery_state": status["delivery_state"],
                    },
                )
                self.store.record_receipt(rcpt)
                tx_info["emitted_receipts"].append(rcpt)

        # Evaluate durable commit outcome strictly AFTER store.transaction() exits!
        if not tx_info["durable_ack"]:
            degraded_status = {
                **status,
                "confirmed": False,
                "durable_ack": False,
                "persistence_degraded": True,
                "reconciliation_required": True,
                "delivery_state": (
                    "local_effect_unpersisted"
                    if delivered_locally
                    else "unconfirmed_degraded_persistence"
                ),
            }
            with self.store._lock:
                self.store.revocation_deliveries[worker_alias] = degraded_status
            return degraded_status
        return status

    def set_publication_freeze(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        frozen: bool,
        surface: str = "private_control",
        request_id: str = "pub-freeze",
        resume_grant: Optional[Grant] = None,
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> DecisionResult:
        """Freeze publication immediately (quarantine, invalidating pre-freeze grants) or lift freeze (single-use publication_unfreeze)."""
        action = "quarantine" if frozen else "resume"
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action=action,
            surface=surface,
            project_id=resume_grant.project_id if (not frozen and resume_grant) else None,
            subject_id="publication-pipeline",
            target_alias="publisher-isolated",
            grant=resume_grant,
            owner_confirmation=owner_confirmation,
        )
        if frozen:
            with self.store.transaction(allow_local_on_failure=True) as tx_info:
                expected_op = canonical_publication_freeze_operation(
                    frozen=True,
                    request_id=request_id,
                    surface=surface,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                auth_err = self._check_owner_admin_auth(
                    req, require_fresh=False, expected_operation=expected_op
                )
                if auth_err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=auth_err[0],
                        disposition=auth_err[1],
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                else:
                    now = self._monotonic_event_ts()
                    conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, now)
                    if conf_err is not None:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code=conf_err[0],
                            disposition=conf_err[1],
                            details={"surface": surface},
                            tx_info=tx_info,
                        )
                    else:
                        self.store.publication_frozen = True
                        self.store.publication_epoch += 1
                        self.store.invalidate_grants_and_claims(
                            reason="PUBLICATION_FROZEN",
                            publication_only=True,
                            include_resume=True,
                        )
                        details: dict[str, Any] = {
                            "surface": surface,
                            "publication_epoch": self.store.publication_epoch,
                        }
                        if owner_confirmation is not None:
                            details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                            details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                            details["proof_id"] = owner_confirmation.proof_id
                            details["operation_kind"] = owner_confirmation.operation_kind
                        res = self._emit_in_tx(
                            req,
                            allowed=True,
                            reason_code="POLICY_ALLOW",
                            disposition="allowed_publication_freeze",
                            details=details,
                            occurrence_ts=now,
                            tx_info=tx_info,
                        )
            return self._apply_degraded_tx_outcome(res, tx_info)

        # Unfreeze requires explicit single-use `publication_unfreeze` scope (owner + device only)
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                _, err = self._precheck_request(
                    req, expected_recovery_scope="publication_unfreeze"
                )
                if err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=err[0],
                        disposition=err[1],
                        details={"surface": surface, "recovery_scope": "publication_unfreeze"},
                        tx_info=tx_info,
                    )
                assert resume_grant is not None
                now = self._advance_clock_watermark()
                if not self.store.consume_single_use_grant(
                    resume_grant.request_id, "resume", owner.principal_id, now
                ):
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="GRANT_REPLAY_DENIED",
                        disposition="denied_grant_replay",
                        details={"surface": surface, "recovery_scope": "publication_unfreeze"},
                        tx_info=tx_info,
                    )
                self.store.publication_frozen = False
                return self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="POLICY_ALLOW",
                    disposition="allowed_publication_unfreeze",
                    details={
                        "surface": surface,
                        "recovery_scope": "publication_unfreeze",
                        "publication_epoch": self.store.publication_epoch,
                    },
                    grant_id=resume_grant.request_id,
                    tx_info=tx_info,
                )
        except PersistenceWriteError:
            return self._persistence_failure_result(req)

    def issue_direct_emergency(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        action: str,
        target_workers: list[str],
        request_id: str,
        hosted_available: bool = False,
        scheduler_available: bool = False,
        activate_lockdown: bool = False,
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> list[EmergencyTargetStatus]:
        """Atomic direct owner-to-worker emergency control without hosted UI or scheduler.

        Executes inside ONE atomic store transaction:
        - Strictly requires authenticated owner + enrolled non-revoked device (NEVER worker
          and NEVER private_verifier — no expanded emergency authority).
        - If the owner optionally attaches an `OwnerConfirmation`, binds and verifies it via
          `canonical_direct_emergency_operation` with strict owner/device attribution match
          and single-use consumption on allowed effect only.
        - Validates target_workers (rejects empty target list unless activate_lockdown=True,
          in which case applies atomic fleet lockdown and returns an explicit fleet status).
        - Applies global_lockdown, approval_epoch bump, and grant/claim invalidation
          (including pre-emergency resume, export, stop, execute, interact, publish)
          ATOMICALLY BEFORE per-worker handling so no concurrent launch can interleave.
        - Denies unregistered worker aliases explicitly with ZERO phantom OutstandingOrders.
        - Reachable workers halt owned jobs (for `stop`), persist quarantine/lockdown, and ack.
        - Disconnected registered workers receive a durable OutstandingOrder reconciled on reconnect.
        - Under persistence failure, local containment still applies, pending receipts buffer
          atomically inside the lock, and durable_ack=False / confirmed=False is reported
          truthfully for BOTH allow and deny outcomes.
        """
        if action not in ("stop", "quarantine"):
            raise ValueError(f"Unsupported direct emergency action: {action}")

        safe_req_id = request_id if is_valid_id(request_id) else "invalid-emergency-req"
        raw_items: list[EmergencyTargetStatus] = []

        with self.store.transaction(allow_local_on_failure=True) as tx_info:
            # REV-R4-05: Validate target_workers before dereference / canonical operation build
            if not isinstance(target_workers, (list, tuple)) or any(
                not is_valid_id(tw) for tw in target_workers
            ):
                bad_req = ActionRequest(
                    request_id=f"{safe_req_id}-invalid-targets",
                    principal=owner if isinstance(owner, Principal) else None,
                    device=device if isinstance(device, Device) else None,
                    action=action,
                    surface="worker_direct_emergency",
                    project_id=None,
                    subject_id=f"emergency-{action}",
                    target_alias="unspecified",
                    owner_confirmation=owner_confirmation if isinstance(owner_confirmation, OwnerConfirmation) else None,
                )
                denied = self._emit_in_tx(
                    bad_req,
                    allowed=False,
                    reason_code="INVALID_TARGET_WORKERS",
                    disposition="denied_invalid_target_workers",
                    details={"surface": "worker_direct_emergency"},
                    tx_info=tx_info,
                )
                raw_items.append(
                    EmergencyTargetStatus(
                        worker_alias="unspecified",
                        delivery_state="denied",
                        confirmed=False,
                        reason_code="INVALID_TARGET_WORKERS",
                        receipt=denied.receipt,
                        local_effect_applied=False,
                        durable_ack=True,
                        persistence_degraded=False,
                    )
                )
            else:
                expected_op = canonical_direct_emergency_operation(
                    action=action,
                    target_workers=list(target_workers),
                    request_id=request_id,
                    activate_lockdown=activate_lockdown,
                    surface="worker_direct_emergency",
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                # Handle empty target_workers explicitly
                if not target_workers:
                    if not activate_lockdown:
                        empty_req = ActionRequest(
                            request_id=f"{request_id}-empty",
                            principal=owner,
                            device=device,
                            action=action,
                            surface="worker_direct_emergency",
                            project_id=None,
                            subject_id=f"emergency-{action}",
                            target_alias="unspecified",
                            owner_confirmation=owner_confirmation,
                        )
                        denied = self._emit_in_tx(
                            empty_req,
                            allowed=False,
                            reason_code="EMPTY_TARGET_LIST",
                            disposition="denied_empty_target_list",
                            details={"surface": "worker_direct_emergency"},
                            tx_info=tx_info,
                        )
                        raw_items.append(
                            EmergencyTargetStatus(
                                worker_alias="unspecified",
                                delivery_state="denied",
                                confirmed=False,
                                reason_code="EMPTY_TARGET_LIST",
                                receipt=denied.receipt,
                                local_effect_applied=False,
                                durable_ack=True,
                                persistence_degraded=False,
                            )
                        )
                    else:
                        fleet_req = ActionRequest(
                            request_id=f"{request_id}-fleet",
                            principal=owner,
                            device=device,
                            action=action,
                            surface="worker_direct_emergency",
                            project_id=None,
                            subject_id=f"emergency-{action}",
                            target_alias="fleet",
                            payload={
                                "hosted_available": hosted_available,
                                "scheduler_available": scheduler_available,
                            },
                            owner_confirmation=owner_confirmation,
                        )
                        auth_err = self._check_owner_admin_auth(
                            fleet_req,
                            require_fresh=False,
                            allow_private_verifier_with_confirmation=False,
                            expected_operation=expected_op,
                        )
                        if auth_err is not None:
                            denied = self._emit_in_tx(
                                fleet_req,
                                allowed=False,
                                reason_code=auth_err[0],
                                disposition="denied_emergency_auth",
                                details={"surface": "worker_direct_emergency", "worker_alias": "fleet"},
                                tx_info=tx_info,
                            )
                            raw_items.append(
                                EmergencyTargetStatus(
                                    worker_alias="fleet",
                                    delivery_state="denied",
                                    confirmed=False,
                                    reason_code=auth_err[0],
                                    receipt=denied.receipt,
                                    local_effect_applied=False,
                                    durable_ack=True,
                                    persistence_degraded=False,
                                )
                            )
                        else:
                            rollback_detected = self._is_clock_rolled_back()
                            now = self._monotonic_event_ts()
                            conf_err = self._consume_owner_confirmation_atomic(
                                owner_confirmation, expected_op, now
                            )
                            if conf_err is not None:
                                denied = self._emit_in_tx(
                                    fleet_req,
                                    allowed=False,
                                    reason_code=conf_err[0],
                                    disposition=conf_err[1],
                                    details={"surface": "worker_direct_emergency", "worker_alias": "fleet"},
                                    tx_info=tx_info,
                                )
                                raw_items.append(
                                    EmergencyTargetStatus(
                                        worker_alias="fleet",
                                        delivery_state="denied",
                                        confirmed=False,
                                        reason_code=conf_err[0],
                                        receipt=denied.receipt,
                                        local_effect_applied=False,
                                        durable_ack=True,
                                        persistence_degraded=False,
                                    )
                                )
                            else:
                                self.store.global_lockdown = True
                                self.store.approval_epoch += 1
                                self.store.invalidate_grants_and_claims(
                                    reason="EMERGENCY_LOCKDOWN",
                                    all_ordinary=True,
                                    include_resume=True,
                                )
                                fleet_details: dict[str, Any] = {
                                    "surface": "worker_direct_emergency",
                                    "worker_alias": "fleet",
                                    "delivery_state": "acknowledged",
                                }
                                if rollback_detected:
                                    fleet_details["clock_rollback_detected"] = True
                                if owner_confirmation is not None:
                                    fleet_details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                                    fleet_details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                                    fleet_details["proof_id"] = owner_confirmation.proof_id
                                    fleet_details["operation_kind"] = owner_confirmation.operation_kind
                                ack = self._emit_in_tx(
                                    fleet_req,
                                    allowed=True,
                                    reason_code="POLICY_ALLOW",
                                    disposition=f"allowed_{action}",
                                    details=fleet_details,
                                    occurrence_ts=now,
                                    tx_info=tx_info,
                                )
                                raw_items.append(
                                    EmergencyTargetStatus(
                                        worker_alias="fleet",
                                        delivery_state="acknowledged",
                                        confirmed=True,
                                        reason_code="EMERGENCY_ACKNOWLEDGED",
                                        receipt=ack.receipt,
                                        local_effect_applied=True,
                                        durable_ack=True,
                                        persistence_degraded=False,
                                    )
                                )
                else:
                    # Verify owner+device auth once up front before any state mutation
                    probe_req = ActionRequest(
                        request_id=f"{request_id}-{target_workers[0]}",
                        principal=owner,
                        device=device,
                        action=action,
                        surface="worker_direct_emergency",
                        project_id=None,
                        subject_id=f"emergency-{action}",
                        target_alias=target_workers[0],
                        owner_confirmation=owner_confirmation,
                    )
                    auth_err = self._check_owner_admin_auth(
                        probe_req,
                        require_fresh=False,
                        allow_private_verifier_with_confirmation=False,
                        expected_operation=expected_op,
                    )
                    if auth_err is not None:
                        for alias in target_workers:
                            req = ActionRequest(
                                request_id=f"{request_id}-{alias}",
                                principal=owner,
                                device=device,
                                action=action,
                                surface="worker_direct_emergency",
                                project_id=None,
                                subject_id=f"emergency-{action}",
                                target_alias=alias,
                                payload={
                                    "hosted_available": hosted_available,
                                    "scheduler_available": scheduler_available,
                                },
                                owner_confirmation=owner_confirmation,
                            )
                            denied = self._emit_in_tx(
                                req,
                                allowed=False,
                                reason_code=auth_err[0],
                                disposition="denied_emergency_auth",
                                details={"surface": "worker_direct_emergency", "worker_alias": alias},
                                tx_info=tx_info,
                            )
                            raw_items.append(
                                EmergencyTargetStatus(
                                    worker_alias=alias,
                                    delivery_state="denied",
                                    confirmed=False,
                                    reason_code=auth_err[0],
                                    receipt=denied.receipt,
                                    local_effect_applied=False,
                                    durable_ack=True,
                                    persistence_degraded=False,
                                )
                            )
                    else:
                        rollback_detected = self._is_clock_rolled_back()
                        effective_now = self._monotonic_event_ts()
                        has_effective_mutation = activate_lockdown or any(
                            alias in self.store.workers for alias in target_workers
                        )
                        conf_err = (
                            self._consume_owner_confirmation_atomic(
                                owner_confirmation, expected_op, effective_now
                            )
                            if has_effective_mutation
                            else None
                        )
                        if conf_err is not None:
                            for alias in target_workers:
                                req = ActionRequest(
                                    request_id=f"{request_id}-{alias}",
                                    principal=owner,
                                    device=device,
                                    action=action,
                                    surface="worker_direct_emergency",
                                    project_id=None,
                                    subject_id=f"emergency-{action}",
                                    target_alias=alias,
                                    payload={
                                        "hosted_available": hosted_available,
                                        "scheduler_available": scheduler_available,
                                    },
                                    owner_confirmation=owner_confirmation,
                                )
                                denied = self._emit_in_tx(
                                    req,
                                    allowed=False,
                                    reason_code=conf_err[0],
                                    disposition=conf_err[1],
                                    details={"surface": "worker_direct_emergency", "worker_alias": alias},
                                    tx_info=tx_info,
                                )
                                raw_items.append(
                                    EmergencyTargetStatus(
                                        worker_alias=alias,
                                        delivery_state="denied",
                                        confirmed=False,
                                        reason_code=conf_err[0],
                                        receipt=denied.receipt,
                                        local_effect_applied=False,
                                        durable_ack=True,
                                        persistence_degraded=False,
                                    )
                                )
                        else:
                            # Atomic fleet lockdown & epoch bump BEFORE per-worker handling
                            if activate_lockdown:
                                self.store.global_lockdown = True
                                self.store.approval_epoch += 1
                                self.store.invalidate_grants_and_claims(
                                    reason="EMERGENCY_LOCKDOWN",
                                    all_ordinary=True,
                                    include_resume=True,
                                )

                            for alias in target_workers:
                                req = ActionRequest(
                                    request_id=f"{request_id}-{alias}",
                                    principal=owner,
                                    device=device,
                                    action=action,
                                    surface="worker_direct_emergency",
                                    project_id=None,
                                    subject_id=f"emergency-{action}",
                                    target_alias=alias,
                                    payload={
                                        "hosted_available": hosted_available,
                                        "scheduler_available": scheduler_available,
                                    },
                                    owner_confirmation=owner_confirmation,
                                )
                                worker = self.store.workers.get(alias)
                                if worker is None:
                                    # Explicitly reject unregistered worker — NEVER create phantom OutstandingOrder
                                    unreg = self._emit_in_tx(
                                        req,
                                        allowed=False,
                                        reason_code="UNREGISTERED_WORKER",
                                        disposition="denied_unregistered_worker",
                                        details={
                                            "surface": "worker_direct_emergency",
                                            "worker_alias": alias,
                                            "delivery_state": "denied",
                                        },
                                        tx_info=tx_info,
                                    )
                                    raw_items.append(
                                        EmergencyTargetStatus(
                                            worker_alias=alias,
                                            delivery_state="denied",
                                            confirmed=False,
                                            reason_code="UNREGISTERED_WORKER",
                                            receipt=unreg.receipt,
                                            local_effect_applied=activate_lockdown,
                                            durable_ack=True,
                                            persistence_degraded=False,
                                        )
                                    )
                                elif not worker.connected:
                                    self.store.invalidate_grants_and_claims(
                                        reason=f"EMERGENCY_{action.upper()}",
                                        worker_alias=alias,
                                        include_resume=True,
                                    )
                                    assert device is not None
                                    order = OutstandingOrder(
                                        order_id=self.store.next_order_id(alias),
                                        worker_alias=alias,
                                        action=action,
                                        activate_lockdown=activate_lockdown,
                                        issued_at=effective_now,
                                        issued_by=owner.principal_id,
                                        issued_device_id=device.device_id,
                                        approval_epoch=self.store.approval_epoch,
                                    )
                                    self.store.add_outstanding_order(order)
                                    unconfirmed_details: dict[str, Any] = {
                                        "surface": "worker_direct_emergency",
                                        "worker_alias": alias,
                                        "delivery_state": "unreachable",
                                    }
                                    if rollback_detected:
                                        unconfirmed_details["clock_rollback_detected"] = True
                                    if owner_confirmation is not None:
                                        unconfirmed_details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                                        unconfirmed_details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                                        unconfirmed_details["proof_id"] = owner_confirmation.proof_id
                                        unconfirmed_details["operation_kind"] = owner_confirmation.operation_kind
                                    unconfirmed = self._emit_in_tx(
                                        req,
                                        allowed=False,
                                        reason_code="TARGET_UNREACHABLE",
                                        disposition="unconfirmed_unreachable",
                                        details=unconfirmed_details,
                                        occurrence_ts=effective_now,
                                        tx_info=tx_info,
                                    )
                                    raw_items.append(
                                        EmergencyTargetStatus(
                                            worker_alias=alias,
                                            delivery_state="unreachable",
                                            confirmed=False,
                                            reason_code="TARGET_UNREACHABLE",
                                            receipt=unconfirmed.receipt,
                                            local_effect_applied=activate_lockdown,
                                            durable_ack=True,
                                            persistence_degraded=False,
                                            order_id=order.order_id,
                                        )
                                    )
                                else:
                                    running_ids = [
                                        jid for jid, st in worker.running_jobs.items() if st == "running"
                                    ]
                                    run_floor = (
                                        self._run_monotonic_floor(running_ids)
                                        if action == "stop"
                                        else None
                                    )
                                    worker_effective_ts = self._monotonic_event_ts(min_ts=run_floor)

                                    ack_details: dict[str, Any] = {
                                        "surface": "worker_direct_emergency",
                                        "worker_alias": alias,
                                        "delivery_state": "acknowledged",
                                    }
                                    if rollback_detected:
                                        ack_details["clock_rollback_detected"] = True
                                    if owner_confirmation is not None:
                                        ack_details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                                        ack_details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                                        ack_details["proof_id"] = owner_confirmation.proof_id
                                        ack_details["operation_kind"] = owner_confirmation.operation_kind
                                    ack = self._emit_in_tx(
                                        req,
                                        allowed=True,
                                        reason_code="POLICY_ALLOW",
                                        disposition=f"allowed_{action}",
                                        details=ack_details,
                                        occurrence_ts=worker_effective_ts,
                                        tx_info=tx_info,
                                    )

                                    if activate_lockdown:
                                        worker.lockdown = True
                                    if action == "stop":
                                        for job_id in running_ids:
                                            worker.running_jobs[job_id] = "stopped"
                                            worker.active_allocations.pop(job_id, None)
                                            self.store.record_run_event(
                                                job_id,
                                                "stopped",
                                                worker_effective_ts,
                                                worker_alias=alias,
                                                actor_id=owner.principal_id,
                                                actor_role=owner.role,
                                                terminal_source="direct_emergency",
                                                completion_receipt_id=ack.receipt.receipt_id,
                                            )
                                        worker.quarantined = True
                                    elif action == "quarantine":
                                        worker.quarantined = True

                                    self.store.invalidate_grants_and_claims(
                                        reason=f"EMERGENCY_{action.upper()}",
                                        worker_alias=alias,
                                        include_resume=True,
                                    )
                                    raw_items.append(
                                        EmergencyTargetStatus(
                                            worker_alias=alias,
                                            delivery_state="acknowledged",
                                            confirmed=True,
                                            reason_code="EMERGENCY_ACKNOWLEDGED",
                                            receipt=ack.receipt,
                                            local_effect_applied=True,
                                            durable_ack=True,
                                            persistence_degraded=False,
                                        )
                                    )

        # Post-transaction truthful reporting (pending receipts already buffered atomically inside tx!)
        if tx_info["durable_ack"]:
            return raw_items

        degraded_results: list[EmergencyTargetStatus] = []
        for item in raw_items:
            if item.delivery_state == "denied":
                degraded_results.append(
                    EmergencyTargetStatus(
                        worker_alias=item.worker_alias,
                        delivery_state="denied",
                        confirmed=False,
                        reason_code=item.reason_code,
                        receipt=item.receipt,
                        local_effect_applied=item.local_effect_applied,
                        durable_ack=False,
                        persistence_degraded=True,
                        order_id=item.order_id,
                    )
                )
            else:
                degraded_results.append(
                    EmergencyTargetStatus(
                        worker_alias=item.worker_alias,
                        delivery_state=(
                            "local_effect_unpersisted"
                            if item.local_effect_applied
                            else item.delivery_state
                        ),
                        confirmed=False,
                        reason_code="PERSISTENCE_DEGRADED_LOCAL_EFFECT",
                        receipt=item.receipt,
                        local_effect_applied=item.local_effect_applied,
                        durable_ack=False,
                        persistence_degraded=True,
                        order_id=item.order_id,
                    )
                )
        return degraded_results

    def worker_disconnect(self, worker_alias: str) -> None:
        """Simulate an accidental worker disconnect durably.

        Existing running jobs are preserved unless an explicit emergency stop
        or an applicable pre-approved local safety interlock terminates them.
        """
        with self.store.transaction(allow_local_on_failure=True):
            self._advance_clock_watermark()
            worker = self.store.workers[worker_alias]
            worker.connected = False

    def worker_reconnect(self, worker_alias: str) -> WorkerNode:
        """Simulate a late worker reconnect and reconcile ALL outstanding orders atomically.

        Reconciles missed emergency orders BEFORE accepting any new work,
        INCLUDING when `global_lockdown` has since been lifted. Under host clock
        rollback, uses authoritative monotonic event timestamps for order
        reconciliation and terminal lineage while NEVER refreshing auth freshness.
        Pending receipts under persistence failure are buffered atomically inside
        the transaction lock.
        """
        with self.store.transaction(allow_local_on_failure=True) as tx_info:
            worker = self.store.workers[worker_alias]
            rollback_detected = self._is_clock_rolled_back()
            pending = self.store.unreconciled_orders_for(worker_alias)
            running_ids = [
                jid for jid, st in worker.running_jobs.items() if st == "running"
            ]
            has_stop_order = any(o.action == "stop" for o in pending)
            run_floor = self._run_monotonic_floor(running_ids) if has_stop_order else None
            effective_now = self._monotonic_event_ts(min_ts=run_floor)

            worker.connected = True
            worker.last_seen_ts = effective_now
            if not rollback_detected:
                worker.last_auth_sync_ts = self.store.auth_state_refreshed_at
            worker.last_revocation_epoch = self.store.revocation_epoch

            reconciled_count = len(pending)
            will_quarantine = (
                worker.quarantined
                or any(o.action in ("stop", "quarantine") for o in pending)
                or (
                    self.store.global_lockdown
                    and self.policy["freshness_and_revocation"][
                        "quarantine_reconnecting_worker_under_lockdown"
                    ]
                )
            )
            reconnect_rcpt_id: Optional[str] = None
            if reconciled_count > 0 or will_quarantine:
                verifier_principal = Principal(
                    principal_id="private-verifier-system",
                    role="private_verifier",
                    assigned_projects=frozenset(),
                )
                rec_req = ActionRequest(
                    request_id=f"reconnect-{worker_alias}-{int(effective_now)}",
                    principal=verifier_principal,
                    action="quarantine",
                    surface="private_control",
                    project_id=None,
                    subject_id=f"reconcile-{worker_alias}",
                    target_alias=worker_alias,
                )
                rec_details: dict[str, Any] = {
                    "surface": "private_control",
                    "worker_alias": worker_alias,
                    "outstanding_orders_reconciled": reconciled_count,
                }
                if rollback_detected:
                    rec_details["clock_rollback_detected"] = True
                rec_res = self._emit_in_tx(
                    rec_req,
                    allowed=True,
                    reason_code="RECONNECT_RECONCILED_QUARANTINE",
                    disposition="reconciled_quarantine",
                    details=rec_details,
                    occurrence_ts=effective_now,
                    tx_info=tx_info,
                )
                reconnect_rcpt_id = rec_res.receipt.receipt_id

            for order in pending:
                if order.action == "stop":
                    for job_id, state in list(worker.running_jobs.items()):
                        if state == "running":
                            worker.running_jobs[job_id] = "stopped"
                            worker.active_allocations.pop(job_id, None)
                            self.store.record_run_event(
                                job_id,
                                "stopped",
                                effective_now,
                                worker_alias=worker_alias,
                                actor_id=order.issued_by,
                                actor_role="owner",
                                terminal_source="emergency_order_reconciliation",
                                completion_receipt_id=reconnect_rcpt_id,
                            )
                    worker.quarantined = True
                elif order.action == "quarantine":
                    worker.quarantined = True
                if order.activate_lockdown and self.store.global_lockdown:
                    worker.lockdown = True
                order.reconciled = True
                order.reconciled_at = effective_now

            if (
                self.store.global_lockdown
                and self.policy["freshness_and_revocation"][
                    "quarantine_reconnecting_worker_under_lockdown"
                ]
            ):
                worker.quarantined = True
                worker.lockdown = True

            return worker

    def resume_worker(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        worker_alias: str,
        resume_grant: Optional[Grant],
        clear_global_lockdown: bool = False,
        surface: str = "private_control",
        request_id: str = "resume-worker",
    ) -> DecisionResult:
        """Explicit single-use recovery for ONE worker (`recovery_scope='worker_resume'`).

        Caller flags (`clear_global_lockdown=True`) CANNOT widen scope; doing so
        is explicitly denied with `SCOPE_WIDENING_DENIED`.
        """
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action="resume",
            surface=surface,
            project_id=resume_grant.project_id if resume_grant else None,
            subject_id=f"resume-{worker_alias}",
            target_alias=worker_alias,
            grant=resume_grant,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                if clear_global_lockdown:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="SCOPE_WIDENING_DENIED",
                        disposition="denied_scope_widening",
                        details={"surface": surface, "worker_alias": worker_alias},
                        tx_info=tx_info,
                    )
                _, err = self._precheck_request(
                    req, expected_recovery_scope="worker_resume"
                )
                if err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=err[0],
                        disposition=err[1],
                        details={"surface": surface, "worker_alias": worker_alias},
                        tx_info=tx_info,
                    )
                worker = self.store.workers.get(worker_alias)
                if worker is None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="UNREGISTERED_WORKER",
                        disposition="denied_unregistered_worker",
                        details={"surface": surface, "worker_alias": worker_alias},
                        tx_info=tx_info,
                    )
                if not worker.connected:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="WORKER_DISCONNECTED",
                        disposition="denied_worker_disconnected",
                        details={"surface": surface, "worker_alias": worker_alias},
                        tx_info=tx_info,
                    )
                if self.store.unreconciled_orders_for(worker_alias):
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="OUTSTANDING_ORDERS_UNRECONCILED",
                        disposition="denied_outstanding_orders",
                        details={"surface": surface, "worker_alias": worker_alias},
                        tx_info=tx_info,
                    )
                assert resume_grant is not None
                now = self._advance_clock_watermark()
                if not self.store.consume_single_use_grant(
                    resume_grant.request_id, "resume", owner.principal_id, now
                ):
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="GRANT_REPLAY_DENIED",
                        disposition="denied_grant_replay",
                        details={"surface": surface, "worker_alias": worker_alias},
                        tx_info=tx_info,
                    )
                worker.quarantined = False
                worker.lockdown = False
                return self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="POLICY_ALLOW",
                    disposition="allowed_worker_resume",
                    details={
                        "surface": surface,
                        "worker_alias": worker_alias,
                        "recovery_scope": "worker_resume",
                    },
                    grant_id=resume_grant.request_id,
                    tx_info=tx_info,
                )
        except PersistenceWriteError:
            return self._persistence_failure_result(req)

    def release_fleet_lockdown(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        resume_grant: Optional[Grant],
        surface: str = "private_control",
        request_id: str = "release-fleet-lockdown",
    ) -> DecisionResult:
        """Explicit single-use fleet lockdown release (`recovery_scope='fleet_lockdown_release'`).

        Releases `global_lockdown` ONLY; NEVER clears individual worker quarantine
        or publication freeze.
        """
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action="resume",
            surface=surface,
            project_id=resume_grant.project_id if resume_grant else None,
            subject_id="release-fleet-lockdown",
            target_alias="fleet",
            grant=resume_grant,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                _, err = self._precheck_request(
                    req, expected_recovery_scope="fleet_lockdown_release"
                )
                if err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=err[0],
                        disposition=err[1],
                        details={"surface": surface, "recovery_scope": "fleet_lockdown_release"},
                        tx_info=tx_info,
                    )
                assert resume_grant is not None
                now = self._advance_clock_watermark()
                if not self.store.consume_single_use_grant(
                    resume_grant.request_id, "resume", owner.principal_id, now
                ):
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="GRANT_REPLAY_DENIED",
                        disposition="denied_grant_replay",
                        details={"surface": surface, "recovery_scope": "fleet_lockdown_release"},
                        tx_info=tx_info,
                    )
                self.store.global_lockdown = False
                return self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="POLICY_ALLOW",
                    disposition="allowed_fleet_lockdown_release",
                    details={"surface": surface, "recovery_scope": "fleet_lockdown_release"},
                    grant_id=resume_grant.request_id,
                    tx_info=tx_info,
                )
        except PersistenceWriteError:
            return self._persistence_failure_result(req)

    # ── Degraded Persistence Reconciliation ──────────────────────────────────

    def reconcile_persistence(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        surface: str = "private_control",
        request_id: str = "reconcile-persistence",
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> DecisionResult:
        """Explicitly reconcile degraded persistence and flush buffered audit events before reopening dispatch.

        Requires authenticated owner + enrolled non-revoked device (or private_verifier
        with verified OwnerConfirmation). NEVER admits worker role.
        """
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action="quarantine",
            surface=surface,
            project_id=None,
            subject_id="persistence-reconciliation",
            target_alias="private-store",
            owner_confirmation=owner_confirmation,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                expected_op = canonical_reconcile_persistence_operation(
                    request_id=request_id,
                    surface=surface,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                auth_err = self._check_owner_admin_auth(
                    req, require_fresh=True, expected_operation=expected_op
                )
                if auth_err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=auth_err[0],
                        disposition="denied_reconciliation_auth",
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                now = self._advance_clock_watermark()
                conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, now)
                if conf_err is not None:
                    return self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=conf_err[0],
                        disposition="denied_reconciliation_auth",
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                for raw_rcpt in list(self.store.pending_audit_reconciliation):
                    rcpt = Receipt.from_dict(raw_rcpt)
                    if rcpt.receipt_id not in self.store.receipts:
                        self.store.record_receipt(rcpt)
                self.store.pending_audit_reconciliation.clear()
                self.store.degraded_persistence = False
                self.store.reconciliation_required = False
                details: dict[str, Any] = {
                    "surface": surface,
                    "persistence_degraded": False,
                    "reconciliation_required": False,
                    "durable_ack": True,
                }
                if owner_confirmation is not None:
                    details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                    details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                    details["proof_id"] = owner_confirmation.proof_id
                    details["operation_kind"] = owner_confirmation.operation_kind
                return self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="PERSISTENCE_RECONCILED",
                    disposition="reconciled_persistence",
                    details=details,
                    tx_info=tx_info,
                )
        except PersistenceWriteError:
            return self._persistence_failure_result(req)

    # ── Pre-Approved Local Safety Interlock (Synthetic Telemetry Only) ───────

    def approve_safety_interlock(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        policy_id: str,
        metric_name: str,
        threshold: float,
        dwell_seconds: float,
        worker_alias: Optional[str] = None,
        surface: str = "private_control",
        project_id: Optional[str] = None,
        owner_confirmation: Optional[OwnerConfirmation] = None,
    ) -> tuple[DecisionResult, Optional[SafetyInterlockPolicy]]:
        """Pre-approve an immutable synthetic local safety interlock policy on private_control."""
        # Deterministic project_id resolution (fail-closed, zero pre-validation dereference)
        effective_project_id = project_id
        if effective_project_id is None:
            if (
                isinstance(owner, Principal)
                and owner.role == "private_verifier"
                and isinstance(owner_confirmation, OwnerConfirmation)
                and isinstance(owner_confirmation.owner, Principal)
                and isinstance(owner_confirmation.owner.assigned_projects, (set, frozenset, list, tuple))
            ):
                assigned = sorted(
                    p_id for p_id in owner_confirmation.owner.assigned_projects if isinstance(p_id, str)
                )
            elif isinstance(owner, Principal) and isinstance(
                owner.assigned_projects, (set, frozenset, list, tuple)
            ):
                assigned = sorted(p_id for p_id in owner.assigned_projects if isinstance(p_id, str))
            else:
                assigned = []
            effective_project_id = assigned[0] if assigned else None

        req = ActionRequest(
            request_id=f"interlock-approve-{policy_id}",
            principal=owner,
            device=device,
            action="authorise",
            surface=surface,
            project_id=effective_project_id,
            subject_id=policy_id,
            target_alias=worker_alias or "fleet",
            owner_confirmation=owner_confirmation,
        )
        try:
            with self.store.transaction(allow_local_on_failure=False) as tx_info:
                expected_op = canonical_approve_safety_interlock_operation(
                    policy_id=policy_id,
                    metric_name=metric_name,
                    threshold=threshold,
                    dwell_seconds=dwell_seconds,
                    project_id=effective_project_id,
                    worker_alias=worker_alias,
                    surface=surface,
                    approval_epoch=self.store.approval_epoch,
                    revocation_epoch=self.store.revocation_epoch,
                    publication_epoch=self.store.publication_epoch,
                )
                _, err = self._precheck_request(req, expected_operation=expected_op)
                if err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=err[0],
                        disposition=err[1],
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                    return res, None

                if self.store.global_lockdown:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="LOCKDOWN_ACTIVE",
                        disposition="denied_lockdown",
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                    return res, None

                if not is_valid_id(policy_id) or not is_valid_id(metric_name):
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="INVALID_INTERLOCK_POLICY",
                        disposition="denied_invalid_interlock",
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                    return res, None

                # Forbid silent overwrite of an existing interlock policy
                if policy_id in self.store.safety_interlocks:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="DUPLICATE_INTERLOCK_POLICY_ID",
                        disposition="denied_duplicate_interlock",
                        details={"surface": surface, "interlock_policy_id": policy_id},
                        tx_info=tx_info,
                    )
                    return res, None

                if worker_alias is not None:
                    w = self.store.workers.get(worker_alias)
                    if w is None:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="UNREGISTERED_WORKER",
                            disposition="denied_unregistered_worker",
                            details={"surface": surface, "worker_alias": worker_alias},
                            tx_info=tx_info,
                        )
                        return res, None
                    if w.quarantined or w.lockdown:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="WORKER_QUARANTINED",
                            disposition="denied_worker_quarantined",
                            details={"surface": surface, "worker_alias": worker_alias},
                            tx_info=tx_info,
                        )
                        return res, None

                if (
                    not is_valid_number_value(threshold)
                    or not is_valid_number_value(dwell_seconds)
                    or float(dwell_seconds) < 0.0
                ):
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="INVALID_RESOURCE_VALUE",
                        disposition="denied_invalid_interlock",
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                    return res, None

                now = self._advance_clock_watermark()
                conf_err = self._consume_owner_confirmation_atomic(owner_confirmation, expected_op, now)
                if conf_err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=conf_err[0],
                        disposition=conf_err[1],
                        details={"surface": surface},
                        tx_info=tx_info,
                    )
                    return res, None

                approver_id, approver_device_id = self._effective_approver_identity(
                    owner, device, owner_confirmation
                )
                policy_obj = SafetyInterlockPolicy(
                    policy_id=policy_id,
                    metric_name=metric_name,
                    threshold=float(threshold),
                    dwell_seconds=float(dwell_seconds),
                    approved_by=approver_id,
                    approved_device_id=approver_device_id,
                    approved_at=now,
                    worker_alias=worker_alias,
                    action="stop",
                    enabled=True,
                )
                self.store.safety_interlocks[policy_id] = policy_obj
                details: dict[str, Any] = {
                    "surface": surface,
                    "interlock_policy_id": policy_id,
                }
                if owner_confirmation is not None:
                    details["confirmed_by_owner_id"] = owner_confirmation.owner.principal_id
                    details["confirmed_by_device_id"] = owner_confirmation.device.device_id
                    details["proof_id"] = owner_confirmation.proof_id
                    details["operation_kind"] = owner_confirmation.operation_kind
                res = self._emit_in_tx(
                    req,
                    allowed=True,
                    reason_code="POLICY_ALLOW",
                    disposition="allowed_interlock_approval",
                    details=details,
                    tx_info=tx_info,
                )
                return res, policy_obj
        except PersistenceWriteError:
            return self._persistence_failure_result(req), None

    def evaluate_safety_interlock(
        self,
        *,
        worker_principal: Optional[Principal],
        sample: SyntheticTelemetrySample,
        candidate_policy: Optional[SafetyInterlockPolicy] = None,
    ) -> DecisionResult:
        """Evaluate synthetic telemetry against pre-approved local safety interlocks.

        Security invariants (SEC-R1-01, REV-R2-08b):
        - `worker_principal` MUST be a known, non-revoked, allowlisted `worker`
          principal unambiguously bound to `sample.worker_alias` (works while disconnected).
        - Host clock rollback vs `store.last_observed_ts` fails closed (`CLOCK_ROLLBACK_DETECTED`).
        - `sample.value`, `sample.observed_ts`, and `sample.dwell_observed_seconds`
          MUST all be finite numbers (and `dwell >= 0`); unknown, stale, rolled-back,
          NaN, or infinite inputs NEVER halt a running job.
        - Interlock policy MUST be persisted in authoritative store, enabled, applicable
          to `sample.worker_alias`, and neither `approved_by` nor `approved_device_id`
          may be revoked.
        """
        req = ActionRequest(
            request_id=f"interlock-eval-{sample.worker_alias}-{int(self.clock.now_ts)}",
            principal=worker_principal,
            action="stop",
            surface="worker_direct_emergency",
            project_id=None,
            subject_id=sample.metric_name,
            target_alias=sample.worker_alias,
        )
        with self.store.transaction(allow_local_on_failure=True) as tx_info:
            # 1. Authenticate worker_principal strictly (trimmed ID + allowlisted auth_signal)
            prin_err = self._check_principal_identity_and_signal(
                worker_principal, action="stop", surface="worker_direct_emergency"
            )
            if prin_err is not None:
                details: dict[str, Any] = {"worker_alias": sample.worker_alias}
                if (
                    prin_err[0] in ("NON_AUTHORITY_SIGNAL", "INVALID_AUTH_SIGNAL")
                    and isinstance(worker_principal, Principal)
                ):
                    details["auth_signal"] = worker_principal.auth_signal
                res = self._emit_in_tx(
                    req,
                    allowed=False,
                    reason_code=prin_err[0],
                    disposition=prin_err[1],
                    details=details,
                    tx_info=tx_info,
                )
            elif worker_principal is None or worker_principal.role != "worker":
                res = self._emit_in_tx(
                    req,
                    allowed=False,
                    reason_code="ACTION_NOT_PERMITTED_FOR_ROLE",
                    disposition="denied_by_matrix",
                    details={"worker_alias": sample.worker_alias},
                    tx_info=tx_info,
                )
            else:
                id_err = self._check_worker_identity(
                    worker_principal, sample.worker_alias, require_connected=False
                )
                if id_err is not None:
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code=id_err[0],
                        disposition=id_err[1],
                        details={"worker_alias": sample.worker_alias},
                        tx_info=tx_info,
                    )
                elif (
                    self.store.last_observed_ts is not None
                    and self.clock.now_ts < self.store.last_observed_ts
                ):
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="CLOCK_ROLLBACK_DETECTED",
                        disposition="denied_clock_rollback",
                        details={
                            "worker_alias": sample.worker_alias,
                            "clock_rollback_detected": True,
                        },
                        tx_info=tx_info,
                    )
                elif (
                    sample.unknown
                    or sample.value is None
                    or not is_valid_number_value(sample.value)
                    or not is_valid_number_value(sample.observed_ts)
                    or not is_valid_number_value(sample.dwell_observed_seconds)
                    or float(sample.dwell_observed_seconds) < 0.0
                ):
                    # Reject unknown or non-finite / invalid telemetry conservatively (NEVER halt job)
                    res = self._emit_in_tx(
                        req,
                        allowed=False,
                        reason_code="TELEMETRY_UNKNOWN_NO_HALT",
                        disposition="interlock_not_triggered",
                        details={"worker_alias": sample.worker_alias},
                        tx_info=tx_info,
                    )
                else:
                    now = self._advance_clock_watermark()
                    stale_limit = self.policy["freshness_and_revocation"]["telemetry_stale_after_seconds"]
                    obs_ts = float(sample.observed_ts)
                    if now < obs_ts or (now - obs_ts) > stale_limit:
                        res = self._emit_in_tx(
                            req,
                            allowed=False,
                            reason_code="TELEMETRY_STALE_NO_HALT",
                            disposition="interlock_not_triggered",
                            details={"worker_alias": sample.worker_alias},
                            tx_info=tx_info,
                        )
                    else:
                        # Determine applicable pre-approved non-revoked policy
                        applicable: Optional[SafetyInterlockPolicy] = None
                        policy_err: Optional[tuple[str, str]] = None
                        if candidate_policy is not None:
                            stored = self.store.safety_interlocks.get(candidate_policy.policy_id)
                            if stored is None or stored != candidate_policy:
                                policy_err = ("INTERLOCK_POLICY_UNAPPROVED", "denied_unapproved_interlock")
                            elif not stored.approved_device_id:
                                policy_err = ("INTERLOCK_POLICY_UNAPPROVED", "denied_unapproved_interlock")
                            elif stored.approved_by in self.store.revoked_principals:
                                policy_err = ("INTERLOCK_APPROVER_REVOKED", "denied_revoked_interlock_approver")
                            elif stored.approved_device_id in self.store.revoked_devices:
                                policy_err = ("INTERLOCK_DEVICE_REVOKED", "denied_revoked_interlock_device")
                            elif now < stored.approved_at:
                                policy_err = ("CLOCK_ROLLBACK_DETECTED", "denied_clock_rollback")
                            elif stored.enabled and stored.metric_name == sample.metric_name and (
                                stored.worker_alias is None or stored.worker_alias == sample.worker_alias
                            ):
                                applicable = stored
                        else:
                            revoked_match_err: Optional[tuple[str, str]] = None
                            for p_obj in self.store.safety_interlocks.values():
                                if (
                                    p_obj.enabled
                                    and p_obj.metric_name == sample.metric_name
                                    and (p_obj.worker_alias is None or p_obj.worker_alias == sample.worker_alias)
                                ):
                                    if not p_obj.approved_device_id:
                                        continue
                                    if p_obj.approved_by in self.store.revoked_principals:
                                        revoked_match_err = (
                                            "INTERLOCK_APPROVER_REVOKED",
                                            "denied_revoked_interlock_approver",
                                        )
                                        continue
                                    if p_obj.approved_device_id in self.store.revoked_devices:
                                        revoked_match_err = (
                                            "INTERLOCK_DEVICE_REVOKED",
                                            "denied_revoked_interlock_device",
                                        )
                                        continue
                                    if now < p_obj.approved_at:
                                        revoked_match_err = (
                                            "CLOCK_ROLLBACK_DETECTED",
                                            "denied_clock_rollback",
                                        )
                                        continue
                                    applicable = p_obj
                                    break
                            if applicable is None and revoked_match_err is not None:
                                policy_err = revoked_match_err

                        if policy_err is not None:
                            res = self._emit_in_tx(
                                req,
                                allowed=False,
                                reason_code=policy_err[0],
                                disposition=policy_err[1],
                                details={"worker_alias": sample.worker_alias},
                                tx_info=tx_info,
                            )
                        elif applicable is None:
                            res = self._emit_in_tx(
                                req,
                                allowed=False,
                                reason_code="NO_APPLICABLE_INTERLOCK_POLICY",
                                disposition="interlock_not_triggered",
                                details={"worker_alias": sample.worker_alias},
                                tx_info=tx_info,
                            )
                        elif (
                            float(sample.value) < applicable.threshold
                            or float(sample.dwell_observed_seconds) < applicable.dwell_seconds
                        ):
                            res = self._emit_in_tx(
                                req,
                                allowed=False,
                                reason_code="INTERLOCK_THRESHOLD_NOT_MET",
                                disposition="interlock_not_triggered",
                                details={
                                    "worker_alias": sample.worker_alias,
                                    "interlock_policy_id": applicable.policy_id,
                                },
                                tx_info=tx_info,
                            )
                        else:
                            # Applicable pre-approved interlock triggered: halt owned running jobs locally
                            worker = self.store.workers[sample.worker_alias]
                            running_ids = [
                                jid for jid, st in worker.running_jobs.items() if st == "running"
                            ]
                            run_floor = self._run_monotonic_floor(running_ids)
                            effective_ts = self._monotonic_event_ts(min_ts=run_floor)
                            res = self._emit_in_tx(
                                req,
                                allowed=True,
                                reason_code="INTERLOCK_TRIGGERED_STOP",
                                disposition="stopped_by_approved_interlock",
                                details={
                                    "worker_alias": sample.worker_alias,
                                    "interlock_policy_id": applicable.policy_id,
                                },
                                occurrence_ts=effective_ts,
                                tx_info=tx_info,
                            )
                            for job_id in running_ids:
                                worker.running_jobs[job_id] = "stopped"
                                worker.active_allocations.pop(job_id, None)
                                self.store.record_run_event(
                                    job_id,
                                    "stopped",
                                    effective_ts,
                                    worker_alias=sample.worker_alias,
                                    actor_id=worker_principal.principal_id,
                                    actor_role=worker_principal.role,
                                    terminal_source="safety_interlock",
                                    completion_receipt_id=res.receipt.receipt_id,
                                )
                            worker.quarantined = True
                            self.store.invalidate_grants_and_claims(
                                reason=f"INTERLOCK_{applicable.policy_id}",
                                worker_alias=sample.worker_alias,
                                include_resume=True,
                            )
        return self._apply_degraded_tx_outcome(res, tx_info)
