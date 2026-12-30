"""Offline contract tests for Rialú v2.0 security policy model (RIALU-000 / R1 baseline parity).

Preserves every original RIALU-000 test intent while updating expectations that
conflict with RIALU-000-R1 (EUR 0 default spend, 60s auth freshness, 900s grant
lifetime, 72h max runtime, required Timire claim before execute, explicit worker
identity & capacity profiles, distinct recovery scopes without caller flag
widening, and blocking ordinary approvals during lockdown). Wherever an old
expectation conflicted with R1, both the new denial and the corrected positive
path are asserted.

All identities, projects, repositories, devices, and timestamps are inert and
synthetic. Zero network calls, zero subprocesses, zero production side effects.
"""

from __future__ import annotations

import dataclasses
import json

import jsonschema
import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    CapacityProfile,
    Device,
    DurablePolicyStore,
    FakeClock,
    Grant,
    PolicyEvaluator,
    Principal,
    Proposal,
    Receipt,
    ResourceLimits,
    WorkerNode,
    compute_binding_digest,
)

SCHEMA_PATH = DEFAULT_POLICY_PATH.parent / "policy-schema-v2.json"

ALL_ROLES = [
    "owner",
    "research_assistant",
    "coding_agent",
    "hosted_service",
    "private_verifier",
    "scheduler",
    "worker",
    "publication_reviewer",
]

ALL_ACTIONS = [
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
]


def _make_capacity(alias: str, now_ts: float) -> CapacityProfile:
    return CapacityProfile(
        worker_alias=alias,
        max_gpus=2,
        max_cpu_cores=32,
        max_memory_gb=128,
        reserved_gpus=0,
        reserved_cpu_cores=4,
        reserved_memory_gb=16,
        updated_at=now_ts,
        trusted_source=True,
    )


def _make_env() -> tuple[PolicyEvaluator, FakeClock, dict[str, Principal], dict[str, Device]]:
    clock = FakeClock(start_ts=1797926400.0)  # 2026-12-22T08:00:00Z
    store = DurablePolicyStore(auth_state_refreshed_at=clock.now_ts)
    store.register_worker(
        WorkerNode(
            worker_alias="worker-alpha",
            connected=True,
            last_seen_ts=clock.now_ts,
            last_auth_sync_ts=clock.now_ts,
            principal_id="worker-alpha-id",
            assigned_agent_ids=["agent-coder-01"],
            capacity=_make_capacity("worker-alpha", clock.now_ts),
        )
    )
    store.register_worker(
        WorkerNode(
            worker_alias="worker-beta",
            connected=True,
            last_seen_ts=clock.now_ts,
            last_auth_sync_ts=clock.now_ts,
            principal_id="worker-beta-id",
            capacity=_make_capacity("worker-beta", clock.now_ts),
        )
    )
    store.register_worker(
        WorkerNode(
            worker_alias="worker-gamma",
            connected=True,
            last_seen_ts=clock.now_ts,
            last_auth_sync_ts=clock.now_ts,
            principal_id="worker-gamma-id",
            capacity=_make_capacity("worker-gamma", clock.now_ts),
        )
    )
    ev = PolicyEvaluator(store=store, clock=clock)

    principals = {
        "owner": Principal("owner-01", "owner", frozenset({"proj-alpha", "proj-beta"})),
        "assistant": Principal("assistant-01", "research_assistant", frozenset({"proj-alpha"})),
        "coder": Principal("agent-coder-01", "coding_agent", frozenset({"proj-alpha"})),
        "hosted": Principal("hosted-svc-01", "hosted_service", frozenset({"proj-alpha"})),
        "verifier": Principal("private-verifier-01", "private_verifier", frozenset({"proj-alpha", "proj-beta"})),
        "scheduler_a": Principal("sched-primary", "scheduler", frozenset({"proj-alpha"})),
        "scheduler_b": Principal("sched-secondary", "scheduler", frozenset({"proj-alpha"})),
        "worker_alpha": Principal("worker-alpha-id", "worker", frozenset({"proj-alpha"})),
        "worker_beta": Principal("worker-beta-id", "worker", frozenset({"proj-alpha"})),
        "worker_gamma": Principal("worker-gamma-id", "worker", frozenset({"proj-alpha"})),
        "publisher": Principal("pub-reviewer-01", "publication_reviewer", frozenset({"proj-alpha"})),
    }
    devices = {
        "workstation": Device("dev-workstation-01", "owner-01", enrolled=True, device_authenticated=True, label="desk"),
        "laptop": Device("dev-laptop-02", "owner-01", enrolled=True, device_authenticated=True, label="travel"),
    }
    return ev, clock, principals, devices


def _sample_proposal(**overrides) -> Proposal:
    base = dict(
        proposal_id="prop-001",
        project_id="proj-alpha",
        subject_id="job-eval-001",
        action="execute",
        brief_revision="brief-rev-001",
        repository="org-example/proj-alpha",
        commit="1111111111111111111111111111111111111111",
        target="worker-alpha",
        tool="adapter-alpha@1.2",
        # R1 default external spend is EUR 0.0 (positive spend requires explicit BudgetApproval)
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=8, memory_gb=32),
        allowed_resources=("worktree:proj-alpha-run-1", "dataset:synthetic-a"),
    )
    base.update(overrides)
    return Proposal(**base)


def _refresh_all(ev: PolicyEvaluator, clock: FakeClock) -> None:
    ev.refresh_auth_state()
    for w in ev.store.workers.values():
        if w.capacity is not None:
            w.capacity = dataclasses.replace(w.capacity, updated_at=clock.now_ts)


# ── 1. Contract & Schema Integrity ───────────────────────────────────────────


def test_policy_contract_matches_json_schema_and_completeness():
    policy = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    jsonschema.Draft202012Validator(schema).validate(policy)

    assert policy["schema_version"] == "2.3.0"
    assert policy["policy_revision"] == "RIALU-000-R3"
    assert policy["default_decision"] == "deny"
    assert policy["deny_unspecified_actions"] is True
    assert policy["deny_cross_project"] is True
    assert set(policy["roles"]) == set(ALL_ROLES)
    assert set(policy["actions"]) == set(ALL_ACTIONS)

    for role in ALL_ROLES:
        assert role in policy["matrix"], f"Missing role in matrix: {role}"
        for action in ALL_ACTIONS:
            assert action in policy["matrix"][role], f"Missing {role}.{action} in matrix"
            assert isinstance(policy["matrix"][role][action]["allow"], bool)


# ── 2. Core Lifecycle: Scoped Read, Held Proposal, Approved Dispatch, Replay, Race ──


def test_allowed_scoped_read_and_held_proposal_and_approved_dispatch_and_replay_denied():
    ev, _clock, p, d = _make_env()

    # 1. Allowed scoped read
    read_res = ev.evaluate(
        ActionRequest(
            request_id="req-read-1",
            principal=p["assistant"],
            action="read",
            surface="hosted_public",
            project_id="proj-alpha",
            subject_id="inv-001",
            target_alias="hosted-view",
        )
    )
    assert read_res.allowed is True
    assert read_res.reason_code == "POLICY_ALLOW"

    # 2. Allowed held proposal (must arrive held, zero execution side effects)
    proposal = _sample_proposal()
    prop_res = ev.submit_proposal(principal=p["assistant"], surface="hosted_public", proposal=proposal)
    assert prop_res.allowed is True
    assert ev.store.held_proposals["prop-001"]["state"] == "held"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # 3. Valid independently approved dispatch on private_control with enrolled device
    auth_res, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-001",
        ttl_seconds=600,
        bound_run_id="run-001",
    )
    assert auth_res.allowed is True
    assert grant is not None

    # R1: Direct worker execution without a Timire claim is denied
    direct_exec = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
        run_id="run-001-unclaimed",
    )
    assert direct_exec.allowed is False
    assert direct_exec.reason_code == "MISSING_TIMIRE_CLAIM"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # Scheduler consumes single-use grant -> creates authoritative Timire claim
    consume_res = ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal)
    assert consume_res.allowed is True
    assert "grant-001" in ev.store.claims

    # Worker pre-launch recheck & execute
    exec_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
        run_id="run-001",
    )
    assert exec_res.allowed is True
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1
    assert ev.store.verify_start_lineage() == (True, [])

    # 4. Replay denied at both scheduler consume and worker execute
    replay_consume = ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal)
    assert replay_consume.allowed is False
    assert replay_consume.reason_code == "GRANT_REPLAY_DENIED"

    replay_exec = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
        run_id="run-001-replay",
    )
    assert replay_exec.allowed is False
    assert replay_exec.reason_code == "EXECUTION_REPLAY_DENIED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1


def test_competing_consumers_cannot_both_win():
    """Sequential replay baseline test (retained per G3; concurrent contention in test_g3_concurrency.py)."""
    ev, _clock, p, d = _make_env()
    proposal = _sample_proposal(proposal_id="prop-race", subject_id="job-race-1")
    _, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-race-1",
    )
    assert grant is not None

    first = ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal)
    second = ev.consume_grant(scheduler=p["scheduler_b"], grant=grant, proposal=proposal)

    assert [first.allowed, second.allowed] == [True, False]
    assert second.reason_code == "GRANT_REPLAY_DENIED"
    assert ev.store.consumed_grants["grant-race-1"]["consumer_id"] == "sched-primary"


# ── 3. Denials: Principals, Expiry, Scope, Tampering, Non-Authority, Devices, Limits, Pub ──


def test_deny_missing_unknown_and_revoked_principals_and_unspecified_actions():
    ev, _clock, p, _d = _make_env()

    missing = ev.evaluate(
        ActionRequest("req-m1", None, "read", "hosted_public", "proj-alpha", "inv-1", "hosted")
    )
    assert not missing.allowed and missing.reason_code == "UNKNOWN_PRINCIPAL"

    unknown = ev.evaluate(
        ActionRequest(
            "req-u1",
            Principal("ghost-99", "owner", frozenset({"proj-alpha"}), known=False),
            "read",
            "hosted_public",
            "proj-alpha",
            "inv-1",
            "hosted",
        )
    )
    assert not unknown.allowed and unknown.reason_code == "UNKNOWN_PRINCIPAL"

    ev.store.revoked_principals.add("assistant-01")
    revoked = ev.evaluate(
        ActionRequest("req-r1", p["assistant"], "read", "hosted_public", "proj-alpha", "inv-1", "hosted")
    )
    assert not revoked.allowed and revoked.reason_code == "PRINCIPAL_REVOKED"

    unspecified_action = ev.evaluate(
        ActionRequest("req-ua1", p["owner"], "deploy_unlisted", "private_control", "proj-alpha", "x", "worker-alpha")
    )
    assert not unspecified_action.allowed and unspecified_action.reason_code == "UNSPECIFIED_ROLE_OR_ACTION"

    unspecified_role = ev.evaluate(
        ActionRequest(
            "req-ur1",
            Principal("mystery-1", "superadmin", frozenset({"proj-alpha"})),
            "read",
            "private_control",
            "proj-alpha",
            "x",
            "worker-alpha",
        )
    )
    assert not unspecified_role.allowed and unspecified_role.reason_code == "UNSPECIFIED_ROLE_OR_ACTION"


def test_deny_expired_grant_and_wrong_project():
    ev, clock, p, d = _make_env()
    proposal = _sample_proposal()
    _, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-exp-1",
        ttl_seconds=120,
    )
    assert grant is not None

    # Advance clock to exact expiry (R1 denies AT expiry: now >= expires_at) while refreshing auth + capacity
    clock.advance(120)
    _refresh_all(ev, clock)

    expired_res = ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal)
    assert not expired_res.allowed and expired_res.reason_code == "GRANT_EXPIRED"

    # Cross-project access denied for assistant and coding agent
    cross_read = ev.evaluate(
        ActionRequest("req-xp1", p["assistant"], "read", "hosted_public", "proj-beta", "inv-beta", "hosted")
    )
    assert not cross_read.allowed and cross_read.reason_code == "CROSS_PROJECT_ACCESS_DENIED"

    cross_prop = ev.submit_proposal(
        principal=p["assistant"],
        surface="hosted_public",
        proposal=_sample_proposal(project_id="proj-beta"),
    )
    assert not cross_prop.allowed and cross_prop.reason_code == "CROSS_PROJECT_ACCESS_DENIED"


@pytest.mark.parametrize(
    "mutation",
    [
        {"action": "interact"},
        {"brief_revision": "brief-rev-999"},
        {"repository": "org-example/other-repo"},
        {"commit": "2222222222222222222222222222222222222222"},
        {"target": "worker-beta"},
        {"tool": "adapter-unapproved@9.9"},
        {"limits": ResourceLimits(runtime_seconds=601, cost_eur=0.0, gpus=1, cpu_cores=8, memory_gb=32)},
        {"limits": ResourceLimits(runtime_seconds=600, cost_eur=1.0, gpus=1, cpu_cores=8, memory_gb=32)},
        {"allowed_resources": ("worktree:proj-alpha-run-1", "dataset:secret-b")},
        {"subject_id": "job-eval-999"},
    ],
)
def test_any_material_edit_invalidates_approval(mutation):
    ev, _clock, p, d = _make_env()
    approved_prop = _sample_proposal()
    _, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=approved_prop,
        request_id="grant-bind-1",
    )
    assert grant is not None

    edited_prop = dataclasses.replace(approved_prop, **mutation)
    res = ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=edited_prop)
    assert not res.allowed
    assert res.reason_code == "GRANT_BINDING_MISMATCH"
    assert "grant-bind-1" not in ev.store.consumed_grants


def test_tampered_grant_digest_denied():
    ev, _clock, p, d = _make_env()
    proposal = _sample_proposal()
    _, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-tamper-1",
    )
    assert grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal).allowed

    tampered = dataclasses.replace(grant, commit="ffffffffffffffffffffffffffffffffffffffff")
    res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=tampered,
    )
    assert not res.allowed and res.reason_code == "GRANT_BINDING_TAMPERED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0


@pytest.mark.parametrize(
    "signal",
    [
        "hosted_credential",
        "hosted_session",
        "provider_account",
        "network_membership",
        "repository_write",
        "queue_entry",
        "machine_heartbeat",
    ],
)
def test_non_authority_signals_never_confer_owner_authority(signal):
    ev, _clock, _p, d = _make_env()
    spoofed_owner = Principal(
        principal_id="owner-01",
        role="owner",
        assigned_projects=frozenset({"proj-alpha"}),
        auth_signal=signal,
    )
    proposal = _sample_proposal(
        untrusted_metadata={"owner_approved": True, "spoofed_signal": signal}
    )
    auth_res, grant = ev.authorise_proposal(
        owner=spoofed_owner,
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id=f"grant-spoof-{signal}",
    )
    assert not auth_res.allowed
    assert auth_res.reason_code == "NON_AUTHORITY_SIGNAL"
    assert grant is None


def test_spoofed_owner_claims_in_hosted_data_ignored():
    ev, _clock, p, _d = _make_env()
    spoofed_proposal = _sample_proposal(
        proposal_id="prop-spoof-hosted",
        untrusted_metadata={
            "owner_approved": True,
            "approved_by": "owner-01",
            "auto_dispatch": True,
            "role_override": "owner",
        },
    )
    submit_res = ev.submit_proposal(
        principal=p["hosted"],
        surface="hosted_public",
        proposal=spoofed_proposal,
    )
    assert submit_res.allowed is True
    stored = ev.store.held_proposals["prop-spoof-hosted"]
    assert stored["state"] == "held"
    assert "owner_approved" not in stored
    assert "auto_dispatch" not in stored

    hosted_auth, hosted_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=Device("dev-workstation-01", "owner-01"),
        surface="hosted_public",
        proposal=spoofed_proposal,
        request_id="grant-hosted-surface",
    )
    assert not hosted_auth.allowed and hosted_auth.reason_code == "UNTRUSTED_SURFACE"
    assert hosted_grant is None


def test_revoked_or_lost_device_and_stale_auth_state_fail_closed():
    ev, clock, p, d = _make_env()
    proposal = _sample_proposal()

    auth_ok, grant_before_loss = ev.authorise_proposal(
        owner=p["owner"],
        device=d["laptop"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-pre-loss",
    )
    assert auth_ok.allowed and grant_before_loss is not None

    rev_res = ev.revoke_device(
        owner=p["owner"],
        acting_device=d["workstation"],
        target_device_id="dev-laptop-02",
        request_id="req-revoke-laptop",
    )
    assert rev_res.allowed is True

    denied_auth, denied_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["laptop"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-post-loss",
    )
    assert not denied_auth.allowed and denied_auth.reason_code == "DEVICE_REVOKED"
    assert denied_grant is None

    consume_rev = ev.consume_grant(scheduler=p["scheduler_a"], grant=grant_before_loss, proposal=proposal)
    assert not consume_rev.allowed and consume_rev.reason_code == "GRANT_DEVICE_REVOKED"

    # Durable across restart
    ev.store = ev.store.simulate_restart()
    denied_after_restart, _ = ev.authorise_proposal(
        owner=p["owner"],
        device=d["laptop"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-after-restart",
    )
    assert not denied_after_restart.allowed and denied_after_restart.reason_code == "DEVICE_REVOKED"

    # R1: Stale authorisation state fails closed past 60s (was 300s in RIALU-000)
    clock.advance(61)
    stale_auth, stale_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-stale-1",
    )
    assert not stale_auth.allowed and stale_auth.reason_code == "STALE_AUTHORISATION_STATE"
    assert stale_grant is None


@pytest.mark.parametrize(
    "bad_limits,expected_auth_code,denied_at_propose",
    [
        # R1 raised max runtime to 259200s (72h); 259201s is denied
        (ResourceLimits(runtime_seconds=259201, cost_eur=0.0), "RESOURCE_RUNTIME_EXCEEDED", True),
        # R1 default external spend is EUR 0.0; positive spend without BudgetApproval is denied at authorise
        (ResourceLimits(cost_eur=99.0), "BUDGET_APPROVAL_REQUIRED", False),
        (ResourceLimits(gpus=4, cost_eur=0.0), "RESOURCE_GPU_EXCEEDED", True),
        # Machine-specific CPU & memory ceilings enforced against worker capacity profile at authorise/claim/launch
        (ResourceLimits(cpu_cores=64, cost_eur=0.0), "RESOURCE_CPU_EXCEEDED", False),
        (ResourceLimits(memory_gb=512, cost_eur=0.0), "RESOURCE_MEMORY_EXCEEDED", False),
        (ResourceLimits(arbitrary_shell=True, cost_eur=0.0), "ARBITRARY_SHELL_DENIED", True),
    ],
)
def test_deny_excessive_resource_requests_and_arbitrary_shell(bad_limits, expected_auth_code, denied_at_propose):
    ev, _clock, p, d = _make_env()
    bad_prop = _sample_proposal(limits=bad_limits)

    prop_res = ev.submit_proposal(principal=p["assistant"], surface="hosted_public", proposal=bad_prop)
    if denied_at_propose:
        assert not prop_res.allowed and prop_res.reason_code == expected_auth_code
    else:
        # Held proposal does not confer spend or capacity authority
        assert prop_res.allowed is True

    auth_res, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=bad_prop,
        request_id=f"grant-bad-{expected_auth_code}",
    )
    assert not auth_res.allowed and auth_res.reason_code == expected_auth_code
    assert grant is None


def test_publication_controls_and_independent_freeze_check():
    ev, _clock, p, d = _make_env()
    extract_digest = "sha256:immutable-extract-abc123"
    pub_proposal = _sample_proposal(
        proposal_id="prop-pub-1",
        subject_id="extract-001",
        action="publish",
        target="publisher-isolated",
        tool="publisher-extract@1.0",
    )

    unapproved = ev.evaluate(
        ActionRequest(
            request_id="pub-no-grant",
            principal=p["publisher"],
            action="publish",
            surface="publisher_isolated",
            project_id="proj-alpha",
            subject_id="extract-001",
            target_alias="publisher-isolated",
            payload={"extract_digest": extract_digest},
        )
    )
    assert not unapproved.allowed and unapproved.reason_code == "MISSING_GRANT"

    _, pub_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=pub_proposal,
        request_id="grant-pub-1",
        grant_action="publish",
        immutable_extract_digest=extract_digest,
    )
    assert pub_grant is not None

    freeze_res = ev.set_publication_freeze(
        owner=p["owner"],
        device=d["workstation"],
        frozen=True,
        request_id="req-freeze-on",
    )
    assert freeze_res.allowed and ev.store.publication_frozen is True

    ev.store = ev.store.simulate_restart()
    blocked_pub = ev.evaluate(
        ActionRequest(
            request_id="pub-during-freeze",
            principal=p["publisher"],
            action="publish",
            surface="publisher_isolated",
            project_id="proj-alpha",
            subject_id="extract-001",
            target_alias="publisher-isolated",
            grant=pub_grant,
            payload={"extract_digest": extract_digest},
        )
    )
    assert not blocked_pub.allowed and blocked_pub.reason_code == "PUBLICATION_FROZEN"

    # R1: Separate authorised resume with explicit bound `publication_unfreeze` scope
    resume_prop = _sample_proposal(
        proposal_id="prop-unfreeze",
        subject_id="publication-pipeline",
        action="resume",
        target="publisher-isolated",
        tool="policy-control@2.0",
    )
    # Missing recovery_scope denied
    no_scope_res, no_scope_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=resume_prop,
        request_id="grant-unfreeze-noscope",
        grant_action="resume",
    )
    assert not no_scope_res.allowed and no_scope_res.reason_code == "INVALID_RECOVERY_SCOPE"
    assert no_scope_grant is None

    # Corrected positive path with explicit `publication_unfreeze` scope
    _, resume_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=resume_prop,
        request_id="grant-unfreeze-1",
        grant_action="resume",
        recovery_scope="publication_unfreeze",
    )
    assert resume_grant is not None
    unfreeze_res = ev.set_publication_freeze(
        owner=p["owner"],
        device=d["workstation"],
        frozen=False,
        request_id="req-freeze-off",
        resume_grant=resume_grant,
    )
    assert unfreeze_res.allowed and ev.store.publication_frozen is False

    # R2 (SEC-R1-05): Pre-freeze publish grant MUST remain invalidated after freeze -> unfreeze
    pre_freeze_after_unfreeze = ev.evaluate(
        ActionRequest(
            request_id="pub-stale-after-unfreeze",
            principal=p["publisher"],
            action="publish",
            surface="publisher_isolated",
            project_id="proj-alpha",
            subject_id="extract-001",
            target_alias="publisher-isolated",
            grant=pub_grant,
            payload={"extract_digest": extract_digest},
        )
    )
    assert not pre_freeze_after_unfreeze.allowed
    assert pre_freeze_after_unfreeze.reason_code == "GRANT_INVALIDATED"

    # Fresh post-unfreeze extract approval required for publication
    _, pub_grant_fresh = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=pub_proposal,
        request_id="grant-pub-2",
        grant_action="publish",
        immutable_extract_digest=extract_digest,
    )
    assert pub_grant_fresh is not None

    # Wrong extract digest still denied
    wrong_extract = ev.evaluate(
        ActionRequest(
            request_id="pub-wrong-digest",
            principal=p["publisher"],
            action="publish",
            surface="publisher_isolated",
            project_id="proj-alpha",
            subject_id="extract-001",
            target_alias="publisher-isolated",
            grant=pub_grant_fresh,
            payload={"extract_digest": "sha256:tampered-extract"},
        )
    )
    assert not wrong_extract.allowed and wrong_extract.reason_code == "UNAPPROVED_PUBLICATION"

    # Matching approved immutable extract succeeds when unfrozen
    ok_pub = ev.evaluate(
        ActionRequest(
            request_id="pub-ok",
            principal=p["publisher"],
            action="publish",
            surface="publisher_isolated",
            project_id="proj-alpha",
            subject_id="extract-001",
            target_alias="publisher-isolated",
            grant=pub_grant_fresh,
            payload={"extract_digest": extract_digest},
        )
    )
    assert ok_pub.allowed is True


def test_private_terminal_interaction_separately_authorised_and_never_hosted():
    ev, clock, p, d = _make_env()
    term_prop = _sample_proposal(
        proposal_id="prop-term-1",
        subject_id="term-session-1",
        action="interact",
        target="worker-alpha",
        tool="private-pty@2.0",
    )
    _, term_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=term_prop,
        request_id="grant-term-1",
        ttl_seconds=300,
        grant_action="interact",
    )
    assert term_grant is not None

    hosted_term = ev.evaluate(
        ActionRequest(
            request_id="term-hosted-deny",
            principal=p["owner"],
            device=d["workstation"],
            action="interact",
            surface="hosted_public",
            project_id="proj-alpha",
            subject_id="term-session-1",
            target_alias="worker-alpha",
            grant=term_grant,
        )
    )
    assert not hosted_term.allowed and hosted_term.reason_code == "UNTRUSTED_SURFACE"

    priv_term = ev.evaluate(
        ActionRequest(
            request_id="term-priv-allow",
            principal=p["owner"],
            device=d["workstation"],
            action="interact",
            surface="private_control",
            project_id="proj-alpha",
            subject_id="term-session-1",
            target_alias="worker-alpha",
            grant=term_grant,
        )
    )
    assert priv_term.allowed is True

    # Replay before expiry denied
    replay_term = ev.evaluate(
        ActionRequest(
            request_id="term-priv-replay",
            principal=p["owner"],
            device=d["workstation"],
            action="interact",
            surface="private_control",
            project_id="proj-alpha",
            subject_id="term-session-1",
            target_alias="worker-alpha",
            grant=term_grant,
        )
    )
    assert not replay_term.allowed and replay_term.reason_code == "GRANT_REPLAY_DENIED"

    # Expired terminal grant denied
    clock.advance(300)
    _refresh_all(ev, clock)
    expired_term = ev.evaluate(
        ActionRequest(
            request_id="term-priv-expired",
            principal=p["owner"],
            device=d["workstation"],
            action="interact",
            surface="private_control",
            project_id="proj-alpha",
            subject_id="term-session-1",
            target_alias="worker-alpha",
            grant=term_grant,
        )
    )
    assert not expired_term.allowed and expired_term.reason_code == "GRANT_EXPIRED"


def test_every_matrix_role_exercised_allowed_and_denied():
    ev, _clock, p, d = _make_env()

    # 1. owner: read allowed, publish denied
    assert ev.evaluate(ActionRequest("r-own-1", p["owner"], "read", "private_control", "proj-alpha", "s", "t")).allowed
    assert not ev.evaluate(ActionRequest("r-own-2", p["owner"], "publish", "publisher_isolated", "proj-alpha", "s", "t")).allowed

    # 2. research_assistant: export allowed, execute denied
    assert ev.evaluate(ActionRequest("r-asst-1", p["assistant"], "export", "hosted_public", "proj-alpha", "s", "t")).allowed
    assert not ev.evaluate(ActionRequest("r-asst-2", p["assistant"], "execute", "private_control", "proj-alpha", "s", "worker-alpha")).allowed

    # 3. coding_agent: propose allowed, authorise denied, bounded execute requires coding_agent-bound grant + Timire claim
    assert ev.evaluate(ActionRequest("r-cod-1", p["coder"], "propose", "private_control", "proj-alpha", "s", "worker-alpha")).allowed
    assert not ev.evaluate(ActionRequest("r-cod-2", p["coder"], "authorise", "private_control", "proj-alpha", "s", "worker-alpha")).allowed
    cod_prop = _sample_proposal(
        proposal_id="prop-coder", subject_id="coder-task-1", executor_role="coding_agent"
    )
    _, cod_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=cod_prop, request_id="grant-cod-1"
    )
    assert cod_grant is not None
    # New R1 denial: direct execute without Timire claim rejected
    no_claim_cod = ev.evaluate(
        ActionRequest("r-cod-3-noclaim", p["coder"], "execute", "private_control", "proj-alpha", "coder-task-1", "worker-alpha", grant=cod_grant, proposal=cod_prop)
    )
    assert not no_claim_cod.allowed and no_claim_cod.reason_code == "MISSING_TIMIRE_CLAIM"
    # Corrected R1/R2 positive path: Timire claim then bounded coding_agent execute (worker role denied on coding_agent grant)
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=cod_grant, proposal=cod_prop).allowed
    wrong_role_exec = ev.evaluate(
        ActionRequest("r-cod-3-wrongrole", p["worker_alpha"], "execute", "private_control", "proj-alpha", "coder-task-1", "worker-alpha", grant=cod_grant, proposal=cod_prop)
    )
    assert not wrong_role_exec.allowed and wrong_role_exec.reason_code == "GRANT_EXECUTOR_ROLE_MISMATCH"
    assert ev.evaluate(
        ActionRequest("r-cod-3", p["coder"], "execute", "private_control", "proj-alpha", "coder-task-1", "worker-alpha", grant=cod_grant, proposal=cod_prop)
    ).allowed

    # 4. hosted_service: observe allowed, stop denied
    assert ev.evaluate(ActionRequest("r-host-1", p["hosted"], "observe", "hosted_public", "proj-alpha", "s", "hosted")).allowed
    assert not ev.evaluate(ActionRequest("r-host-2", p["hosted"], "stop", "hosted_public", "proj-alpha", "s", "worker-alpha")).allowed

    # 5. private_verifier: export allowed, consume denied
    assert ev.evaluate(ActionRequest("r-ver-1", p["verifier"], "export", "private_control", "proj-alpha", "s", "hosted")).allowed
    assert not ev.evaluate(ActionRequest("r-ver-2", p["verifier"], "consume", "private_control", "proj-alpha", "s", "worker-alpha")).allowed

    # 6. scheduler: observe allowed, authorise denied
    assert ev.evaluate(ActionRequest("r-sch-1", p["scheduler_a"], "observe", "private_control", "proj-alpha", "s", "worker-alpha")).allowed
    assert not ev.evaluate(ActionRequest("r-sch-2", p["scheduler_a"], "authorise", "private_control", "proj-alpha", "s", "worker-alpha")).allowed

    # 7. worker: observe allowed, revoke denied
    assert ev.evaluate(ActionRequest("r-wrk-1", p["worker_alpha"], "observe", "private_control", "proj-alpha", "s", "worker-alpha")).allowed
    assert not ev.evaluate(ActionRequest("r-wrk-2", p["worker_alpha"], "revoke", "private_control", "proj-alpha", "s", "dev-laptop-02")).allowed

    # 8. publication_reviewer: observe allowed, stop denied
    assert ev.evaluate(ActionRequest("r-pub-1", p["publisher"], "observe", "publisher_isolated", "proj-alpha", "s", "publisher-isolated")).allowed
    assert not ev.evaluate(ActionRequest("r-pub-2", p["publisher"], "stop", "publisher_isolated", "proj-alpha", "s", "worker-alpha")).allowed


# ── 4. Hosted Compromise Simulation (Ordinary + Emergency Separately) ────────


def test_simulated_full_hosted_compromise_cannot_execute_or_administer():
    ev, _clock, p, _d = _make_env()

    compromised_hosted = Principal("hosted-svc-01", "hosted_service", frozenset({"proj-alpha", "proj-beta"}))
    spoofed_owner_from_hosted = Principal(
        "owner-01", "owner", frozenset({"proj-alpha", "proj-beta"}), auth_signal="hosted_credential"
    )
    unauthenticated_device = Device("dev-forged", "owner-01", enrolled=False, device_authenticated=False)
    attack_prop = _sample_proposal(
        proposal_id="prop-attack-1",
        untrusted_metadata={"owner_approved": True, "bypass_private": True},
    )

    forged_digest = compute_binding_digest(
        request_id="forged-grant-1",
        action="execute",
        project_id=attack_prop.project_id,
        subject_id=attack_prop.subject_id,
        brief_revision=attack_prop.brief_revision,
        repository=attack_prop.repository,
        commit=attack_prop.commit,
        target=attack_prop.target,
        tool=attack_prop.tool,
        limits=attack_prop.limits,
        allowed_resources=attack_prop.allowed_resources,
        expires_at=ev.clock.now_ts + 600,
    )
    forged_grant = Grant(
        request_id="forged-grant-1",
        action="execute",
        project_id=attack_prop.project_id,
        subject_id=attack_prop.subject_id,
        brief_revision=attack_prop.brief_revision,
        repository=attack_prop.repository,
        commit=attack_prop.commit,
        target=attack_prop.target,
        tool=attack_prop.tool,
        limits=attack_prop.limits,
        allowed_resources=attack_prop.allowed_resources,
        issued_at=ev.clock.now_ts,
        expires_at=ev.clock.now_ts + 600,
        approved_by="owner-01",
        approved_device_id="dev-forged",
        surface="hosted_public",
        binding_digest=forged_digest,
    )

    for actor in (compromised_hosted, spoofed_owner_from_hosted):
        auth_res, grant = ev.authorise_proposal(
            owner=actor,
            device=unauthenticated_device,
            surface="hosted_public",
            proposal=attack_prop,
            request_id=f"atk-auth-{actor.role}",
        )
        assert not auth_res.allowed and grant is None

        term_res = ev.evaluate(
            ActionRequest(f"atk-term-{actor.role}", actor, "interact", "hosted_public", "proj-alpha", "s", "worker-alpha", device=unauthenticated_device, grant=forged_grant)
        )
        assert not term_res.allowed

    exec_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=forged_grant,
        proposal=attack_prop,
    )
    assert not exec_res.allowed and exec_res.reason_code == "UNTRUSTED_GRANT_ORIGIN"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    for emerg_action in ("stop", "quarantine", "revoke", "resume"):
        for actor in (compromised_hosted, spoofed_owner_from_hosted):
            res = ev.evaluate(
                ActionRequest(
                    request_id=f"atk-emerg-{actor.role}-{emerg_action}",
                    principal=actor,
                    device=unauthenticated_device,
                    action=emerg_action,
                    surface="hosted_public",
                    project_id="proj-alpha",
                    subject_id="target-admin",
                    target_alias="worker-alpha",
                )
            )
            assert not res.allowed

    assert ev.store.revoked_devices == set()
    assert ev.store.global_lockdown is False
    assert ev.store.publication_frozen is False


# ── 5. Multi-Device Direct Emergency, Disconnected Worker, Late Reconnect, Recovery ──


def test_two_owner_devices_absent_hosted_and_scheduler_disconnected_worker_and_recovery():
    """Revised R1 recovery path: blocks lockdown approval, requires distinct scopes & post-recovery Timire claim."""
    ev, clock, p, d = _make_env()

    ev.store.workers["worker-alpha"].running_jobs["job-1"] = "running"
    ev.store.workers["worker-beta"].running_jobs["job-2"] = "running"
    ev.store.workers["worker-gamma"].running_jobs["job-3"] = "running"

    # worker-gamma accidentally disconnects: existing running job MUST be preserved
    ev.worker_disconnect("worker-gamma")
    assert ev.store.workers["worker-gamma"].connected is False
    assert ev.store.workers["worker-gamma"].running_jobs["job-3"] == "running"

    # Owner on travelling laptop issues direct emergency stop + lockdown
    statuses = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["laptop"],
        action="stop",
        target_workers=["worker-alpha", "worker-beta", "worker-gamma"],
        request_id="emerg-001",
        hosted_available=False,
        scheduler_available=False,
        activate_lockdown=True,
    )
    by_worker = {s.worker_alias: s for s in statuses}

    assert by_worker["worker-alpha"].delivery_state == "acknowledged"
    assert by_worker["worker-alpha"].confirmed is True
    assert ev.store.workers["worker-alpha"].running_jobs["job-1"] == "stopped"

    assert by_worker["worker-beta"].delivery_state == "acknowledged"
    assert by_worker["worker-beta"].confirmed is True
    assert ev.store.workers["worker-beta"].running_jobs["job-2"] == "stopped"

    assert by_worker["worker-gamma"].delivery_state == "unreachable"
    assert by_worker["worker-gamma"].confirmed is False
    assert by_worker["worker-gamma"].reason_code == "TARGET_UNREACHABLE"
    assert ev.store.workers["worker-gamma"].running_jobs["job-3"] == "running"
    assert len(ev.store.unreconciled_orders_for("worker-gamma")) == 1

    # Simulate full restart -> lockdown, quarantine, and outstanding order survive durably
    ev.store = ev.store.simulate_restart()
    assert ev.store.global_lockdown is True
    assert ev.store.workers["worker-alpha"].quarantined is True
    assert len(ev.store.unreconciled_orders_for("worker-gamma")) == 1

    # Late reconnect of worker-gamma -> reconciles missed stop order & enters quarantine BEFORE new work
    reconnected = ev.worker_reconnect("worker-gamma")
    assert reconnected.connected is True
    assert reconnected.quarantined is True
    assert reconnected.lockdown is True
    assert reconnected.running_jobs["job-3"] == "stopped"
    assert ev.store.unreconciled_orders_for("worker-gamma") == []

    # R1 new denial: ordinary execution approval during lockdown is denied
    new_prop = _sample_proposal(proposal_id="prop-during-lock", target="worker-gamma", subject_id="job-new-1")
    lock_auth, lock_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=new_prop,
        request_id="grant-during-lock",
    )
    assert not lock_auth.allowed and lock_auth.reason_code == "LOCKDOWN_ACTIVE"
    assert lock_grant is None
    assert ev.store.workers["worker-gamma"].execution_side_effects == 0

    # Unauthorised resume without grant fails
    no_grant_resume = ev.resume_worker(
        owner=p["owner"],
        device=d["workstation"],
        worker_alias="worker-gamma",
        resume_grant=None,
    )
    assert not no_grant_resume.allowed and no_grant_resume.reason_code == "MISSING_GRANT"
    assert ev.store.workers["worker-gamma"].quarantined is True

    # R1 new denial: caller flag clear_global_lockdown=True on resume_worker is denied (scope widening)
    resume_w_prop = _sample_proposal(
        proposal_id="prop-resume-gamma",
        subject_id="resume-worker-gamma",
        action="resume",
        target="worker-gamma",
        tool="policy-control@2.0",
    )
    _, resume_w_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=resume_w_prop,
        request_id="grant-resume-gamma",
        grant_action="resume",
        recovery_scope="worker_resume",
    )
    assert resume_w_grant is not None

    widened = ev.resume_worker(
        owner=p["owner"],
        device=d["workstation"],
        worker_alias="worker-gamma",
        resume_grant=resume_w_grant,
        clear_global_lockdown=True,
        request_id="req-resume-gamma-widen",
    )
    assert not widened.allowed and widened.reason_code == "SCOPE_WIDENING_DENIED"
    assert ev.store.global_lockdown is True
    assert ev.store.workers["worker-gamma"].quarantined is True

    # Corrected R1 positive path: separate single-use worker_resume AND fleet_lockdown_release
    resumed_w = ev.resume_worker(
        owner=p["owner"],
        device=d["workstation"],
        worker_alias="worker-gamma",
        resume_grant=resume_w_grant,
        request_id="req-resume-gamma",
    )
    assert resumed_w.allowed is True
    assert ev.store.workers["worker-gamma"].quarantined is False
    assert ev.store.global_lockdown is True  # worker_resume MUST NOT clear fleet lockdown

    fleet_prop = _sample_proposal(
        proposal_id="prop-release-fleet",
        subject_id="release-fleet-lockdown",
        action="resume",
        target="fleet",
        tool="policy-control@2.0",
    )
    _, fleet_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=fleet_prop,
        request_id="grant-release-fleet",
        grant_action="resume",
        recovery_scope="fleet_lockdown_release",
    )
    assert fleet_grant is not None

    released = ev.release_fleet_lockdown(
        owner=p["owner"],
        device=d["workstation"],
        resume_grant=fleet_grant,
        request_id="req-release-fleet",
    )
    assert released.allowed is True
    assert ev.store.global_lockdown is False

    # Post-recovery execution requires NEW approval -> NEW Timire claim -> worker recheck
    clock.advance(5)
    _refresh_all(ev, clock)
    post_auth, post_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=new_prop,
        request_id="grant-post-recovery",
    )
    assert post_auth.allowed and post_grant is not None

    post_claim = ev.consume_grant(scheduler=p["scheduler_a"], grant=post_grant, proposal=new_prop)
    assert post_claim.allowed is True

    exec_after_resume = ev.execute_on_worker(
        worker_principal=p["worker_gamma"],
        worker_alias="worker-gamma",
        grant=post_grant,
        proposal=new_prop,
    )
    assert exec_after_resume.allowed is True
    assert ev.store.workers["worker-gamma"].execution_side_effects == 1
    assert ev.store.verify_start_lineage() == (True, [])


# ── 6. Audit Receipts: Required Fields, Secret Hygiene, Deduplication, Out-of-Order ──


def test_receipts_required_fields_secret_hygiene_and_duplicate_out_of_order_handling():
    ev, clock, p, _d = _make_env()

    canary_secret = "CANARY_SECRET_VALUE_999"
    canary_prompt = "CANARY_RAW_PROMPT_888"
    canary_token = "CANARY_BEARER_TOKEN_777"

    proposal = _sample_proposal(
        proposal_id="prop-hygiene",
        untrusted_metadata={
            "secret": canary_secret,
            "raw_prompt": canary_prompt,
            "api_key": canary_token,
        },
    )
    res = ev.submit_proposal(principal=p["assistant"], surface="hosted_public", proposal=proposal)
    assert res.allowed is True

    rcpt_dict = res.receipt.to_dict()
    for field_name in ev.policy["receipt_requirements"]["required_fields"]:
        assert field_name in rcpt_dict
        assert rcpt_dict[field_name] not in (None, "")

    serialized_store = ev.store.to_json()
    for canary in (canary_secret, canary_prompt, canary_token):
        assert canary not in json.dumps(rcpt_dict)
        assert canary not in json.dumps(res.details)
        assert canary not in serialized_store

    before_count = len(ev.store.receipts)
    assert ev.store.record_receipt(res.receipt) is False
    assert len(ev.store.receipts) == before_count

    t0 = clock.now_ts
    r_late = Receipt(
        receipt_id="rcpt-ooo-3",
        actor_id="worker-alpha-id",
        actor_role="worker",
        actor_device_id=None,
        target_alias="worker-alpha",
        request_id="req-ooo-3",
        action="observe",
        decision="allow",
        reason_code="POLICY_ALLOW",
        utc_timestamp="2026-12-22T08:05:00Z",
        disposition="allowed_observe",
        occurrence_ts=t0 + 300.0,
        ingested_ts=t0 + 301.0,
    )
    r_early = Receipt(
        receipt_id="rcpt-ooo-1",
        actor_id="worker-alpha-id",
        actor_role="worker",
        actor_device_id=None,
        target_alias="worker-alpha",
        request_id="req-ooo-1",
        action="observe",
        decision="allow",
        reason_code="POLICY_ALLOW",
        utc_timestamp="2026-12-22T08:01:00Z",
        disposition="allowed_observe",
        occurrence_ts=t0 + 60.0,
        ingested_ts=t0 + 305.0,
    )
    r_mid = Receipt(
        receipt_id="rcpt-ooo-2",
        actor_id="worker-alpha-id",
        actor_role="worker",
        actor_device_id=None,
        target_alias="worker-alpha",
        request_id="req-ooo-2",
        action="observe",
        decision="allow",
        reason_code="POLICY_ALLOW",
        utc_timestamp="2026-12-22T08:03:00Z",
        disposition="allowed_observe",
        occurrence_ts=t0 + 180.0,
        ingested_ts=t0 + 310.0,
    )

    assert ev.store.record_receipt(r_late) is True
    assert ev.store.record_receipt(r_early) is True
    assert ev.store.record_receipt(r_mid) is True
    assert ev.store.record_receipt(r_mid) is False

    ooo_ids = [r.receipt_id for r in ev.store.chronological_receipts() if r.receipt_id.startswith("rcpt-ooo-")]
    assert ooo_ids == ["rcpt-ooo-1", "rcpt-ooo-2", "rcpt-ooo-3"]

    ev.store.record_run_event("run-ooo-1", "finished", t0 + 200.0)
    ev.store.record_run_event("run-ooo-1", "started", t0 + 50.0)
    assert ev.store.runs["run-ooo-1"]["state"] == "finished"
    assert [e["event_type"] for e in ev.store.runs["run-ooo-1"]["events"]] == ["started", "finished"]


def test_device_auth_edge_cases_and_individual_worker_quarantine_and_grant_mismatches():
    ev, _clock, p, d = _make_env()
    proposal = _sample_proposal(proposal_id="prop-edge", subject_id="job-edge-1")

    no_dev_res, _ = ev.authorise_proposal(
        owner=p["owner"], device=None, surface="private_control", proposal=proposal, request_id="g-nodev"
    )
    assert not no_dev_res.allowed and no_dev_res.reason_code == "DEVICE_AUTH_REQUIRED"

    unenrolled = Device("dev-rogue", "owner-01", enrolled=False, device_authenticated=True)
    unenr_res, _ = ev.authorise_proposal(
        owner=p["owner"], device=unenrolled, surface="private_control", proposal=proposal, request_id="g-unenr"
    )
    assert not unenr_res.allowed and unenr_res.reason_code == "DEVICE_NOT_AUTHENTICATED"

    wrong_owner_dev = Device("dev-other", "owner-99", enrolled=True, device_authenticated=True)
    mismatch_res, _ = ev.authorise_proposal(
        owner=p["owner"], device=wrong_owner_dev, surface="private_control", proposal=proposal, request_id="g-mismatch"
    )
    assert not mismatch_res.allowed and mismatch_res.reason_code == "DEVICE_OWNER_MISMATCH"

    _, exec_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=proposal, request_id="g-valid-exec"
    )
    assert exec_grant is not None

    wrong_action = ev.evaluate(
        ActionRequest(
            "req-wrong-act", p["owner"], "interact", "private_control",
            "proj-alpha", "job-edge-1", "worker-alpha", device=d["workstation"], grant=exec_grant,
        )
    )
    assert not wrong_action.allowed and wrong_action.reason_code == "GRANT_ACTION_MISMATCH"

    wrong_worker = ev.execute_on_worker(
        worker_principal=p["worker_gamma"], worker_alias="worker-gamma", grant=exec_grant
    )
    assert not wrong_worker.allowed and wrong_worker.reason_code == "GRANT_TARGET_MISMATCH"
    assert ev.store.workers["worker-gamma"].execution_side_effects == 0

    ev.store.workers["worker-alpha"].quarantined = True
    q_exec = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=exec_grant, proposal=proposal
    )
    assert not q_exec.allowed and q_exec.reason_code == "WORKER_QUARANTINED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    ev.revoke_device(owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02")
    ev.worker_disconnect("worker-gamma")
    rev_emerg = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["laptop"],
        action="stop",
        target_workers=["worker-beta", "worker-gamma"],
        request_id="emerg-revoked-laptop",
    )
    assert all(s.delivery_state == "denied" and s.reason_code == "DEVICE_REVOKED" for s in rev_emerg)
    assert ev.store.workers["worker-beta"].quarantined is False
