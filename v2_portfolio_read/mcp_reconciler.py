"""
v2_portfolio_read/mcp_reconciler.py — G2 MCP fleet reconciliation adapter.

Reconciles:
- Foxxe-MCP 14-entry `fleet.toml` source manifest (pinned at 3e69120)
- Rialú v1 6-entry hard-coded `MCP_SERVERS` list (`routers/mcp_status.py` at 8ca353fc)
- Evidenced runtime deployments (Fly Machines, Fly Sprite trials, local Daisy systemd)
- Evidenced client connector aliases (e.g., `ainm`, `ainm-ay` from `ainm/docs/briefs/0002-findings.md`)
- Persisted verification observations with provenance & age

HARD INVARIANTS:
- ZERO live HTTP/network probes, ZERO edits to `foxxe-mcp` or v1 routers, ZERO
  credentials or OAuth state reads.
- Registration in `fleet.toml` NEVER implies live health, OAuth validity, or
  authenticated tool health: unprobed entries report `health="unknown"`,
  `authenticated_tool_call="unknown"`, `freshness="unprobed"`.
- Distinct identities: `server_id` != `deployment_id` != `client_alias`.
  Client aliases (including Ainm variants like `ainm-ay`/`ainm3`) are counted
  as evidenced ONLY when backed by an explicit source reference; three client
  connectors are NEVER assumed to be three server deployments.
- Liveness (`/health`) is strictly separated from authenticated `/mcp` tool
  execution (codifying the Ainm 2026-09-04 421 incident lesson).
- Local Timire (`app=""`, systemd on Daisy over Féith mesh) is explicitly
  classified `transport_locality="local_mesh_systemd"` and
  `freshness="unprobeable_from_cloud"` rather than failed/down.
- Emits proposed reconciliation changes only — never mutates any manifest or router.
"""

from __future__ import annotations

import re
import tomllib
from datetime import datetime
from typing import Any, Optional

from v2_portfolio_read.contracts import (
    MCP_RECONCILE_CONTRACT_VERSION,
    PortfolioValidationError,
    ReadScope,
    assert_no_secrets_or_paths,
    compute_freshness,
    make_read_envelope,
    parse_strict_utc,
)

MCP_OBSERVATION_STALE_AFTER_SECONDS = 86400.0  # 24h

# Normalize legacy static names from routers/mcp_status.py to manifest server_id
_LEGACY_NAME_TO_SERVER_ID: dict[str, str] = {
    "rialú": "rialu",
    "rialu": "rialu",
    "sentinel": "sentinel",
    "mnemos": "mnemos",
    "git-mcp": "git-mcp",
    "flyer": "flyer",
    "eric": "eric",
}

_MANIFEST_FOXXE_VER_RE = re.compile(r"foxxe-mcp\s+([0-9]+\.[0-9]+\.[0-9]+)", re.IGNORECASE)
_MANIFEST_MCP_VER_RE = re.compile(r"\bmcp\s+([0-9]+\.[0-9]+\.[0-9]+)", re.IGNORECASE)

# Explicit record of missing live read permissions & minimal later approved scopes
MISSING_LIVE_READ_PERMISSIONS: tuple[dict[str, str], ...] = (
    {
        "permission_id": "perm_mcp_unauth_version_read",
        "target": "Cloud Fly MCP servers (/version, /health, /.well-known/oauth-authorization-server)",
        "current_state": "not_authorized_offline_wave12",
        "minimal_later_scope": "read-only GET /version and /.well-known metadata from approved poller, no credentials",
    },
    {
        "permission_id": "perm_mcp_auth_tool_probe",
        "target": "Authenticated MCP initialize + tools/list + read-only health tool call",
        "current_state": "held_requires_explicit_owner_grant_and_taisce_scoped_token",
        "minimal_later_scope": "least-privilege read-only probe client per server with short-lived token, zero write tools",
    },
    {
        "permission_id": "perm_timire_mesh_status_read",
        "target": "Local Timire systemd service on Daisy over Feith mesh",
        "current_state": "unprobeable_from_cloud_held_offline",
        "minimal_later_scope": "Daisy-local read-only status/version heartbeat emitted to Rialu agent; no public exposure",
    },
    {
        "permission_id": "perm_client_connector_inventory_read",
        "target": "External MCP client connector registrations (Claude.ai / ChatGPT / AGY)",
        "current_state": "no_automated_client_api_permission",
        "minimal_later_scope": "Owner-curated signed alias inventory or explicit read-only client export; never guessed",
    },
)


def _extract_manifest_declared_versions(note: str) -> dict[str, Optional[str]]:
    """Extract declared version hints from manifest notes (provenance = manifest_note, NOT live!)."""
    fm = _MANIFEST_FOXXE_VER_RE.findall(note or "")
    mm = _MANIFEST_MCP_VER_RE.findall(note or "")
    return {
        "foxxe_mcp_hint": fm[-1] if fm else None,
        "mcp_sdk_hint": mm[-1] if mm else None,
    }


def _normalize_legacy_server_id(entry: dict[str, Any]) -> str:
    raw_name = str(entry.get("name") or "").strip().lower()
    if raw_name in _LEGACY_NAME_TO_SERVER_ID:
        return _LEGACY_NAME_TO_SERVER_ID[raw_name]
    return raw_name or "unknown"


class McpFleetReconciler:
    """Offline, zero-probe reconciler for Foxxe-MCP manifest vs v1 static list."""

    def __init__(
        self,
        *,
        manifest_toml: str,
        manifest_commit: str,
        legacy_static_servers: list[dict[str, Any]],
        legacy_static_commit: str,
        extra_deployments: list[dict[str, Any]],
        client_aliases: list[dict[str, Any]],
        persisted_observations: list[dict[str, Any]],
        as_of_utc: str,
    ) -> None:
        if not isinstance(manifest_toml, str) or not manifest_toml.strip():
            raise PortfolioValidationError("manifest_toml must be a non-empty TOML string.")
        try:
            parsed = tomllib.loads(manifest_toml)
        except tomllib.TOMLDecodeError as exc:
            raise PortfolioValidationError(f"Malformed fleet.toml manifest: {exc}") from exc

        servers = parsed.get("server")
        if not isinstance(servers, list):
            raise PortfolioValidationError("fleet.toml must contain [[server]] list entries.")

        self._manifest_servers = servers
        self._manifest_commit = manifest_commit
        self._legacy_static = legacy_static_servers
        self._legacy_commit = legacy_static_commit
        self._extra_deployments = extra_deployments
        self._client_aliases = client_aliases
        self._observations = persisted_observations
        self._as_of_utc = as_of_utc
        self._as_of_dt = parse_strict_utc(as_of_utc, field_name="as_of_utc")

    def reconcile(self, scope: ReadScope) -> dict[str, Any]:
        """Produce complete reconciled MCP inventory, deployments, aliases & diffs."""
        legacy_by_sid: dict[str, dict[str, Any]] = {}
        legacy_duplicates: list[str] = []
        for item in self._legacy_static:
            sid = _normalize_legacy_server_id(item)
            if sid in legacy_by_sid:
                legacy_duplicates.append(sid)
            legacy_by_sid[sid] = item

        # Index persisted observations by deployment_id (latest wins, keeping all conflicts)
        obs_by_dep: dict[str, list[dict[str, Any]]] = {}
        for obs in self._observations:
            dep_id = str(obs.get("deployment_id") or "")
            if dep_id:
                obs_by_dep.setdefault(dep_id, []).append(obs)

        # Build canonical deployments from manifest + evidenced extra deployments (e.g. Ainm Sprite trial)
        deployments_by_id: dict[str, dict[str, Any]] = {}
        deployments_by_server: dict[str, list[dict[str, Any]]] = {}
        manifest_by_sid: dict[str, dict[str, Any]] = {}

        for m in self._manifest_servers:
            sid = str(m.get("name") or "").strip()
            if not sid:
                raise PortfolioValidationError("Manifest [[server]] entry missing 'name'.")
            app_name = str(m.get("app") or "").strip()
            is_local_mesh = app_name == ""
            transport_locality = "local_mesh_systemd" if is_local_mesh else "cloud_fly"
            dep_id = f"dep_local_daisy_{sid}" if is_local_mesh else f"dep_fly_{app_name}"
            note = str(m.get("note") or "")
            version_hints = _extract_manifest_declared_versions(note)
            manifest_by_sid[sid] = {
                "server_id": sid,
                "app": app_name,
                "repo": str(m.get("repo") or sid),
                "shape": str(m.get("shape") or "serve"),
                "migrated": bool(m.get("migrated", False)),
                "bound": bool(m.get("bound", False)),
                "deploy_args": m.get("deploy_args"),
                "transport_locality": transport_locality,
                "manifest_version_hints": version_hints,
                "note": note,
            }

            dep_record = self._build_deployment_record(
                deployment_id=dep_id,
                server_id=sid,
                runtime_platform="systemd_daisy" if is_local_mesh else "fly.io_machine",
                transport_locality=transport_locality,
                app_name=app_name or None,
                endpoint_url=None if is_local_mesh else f"https://{app_name}.fly.dev/mcp",
                is_production=True,
                evidence_source=f"foxxe-mcp@{self._manifest_commit[:7]}:fleet.toml",
                evidence_status="manifest_declared",
                observations=obs_by_dep.get(dep_id, []),
                manifest_version_hints=version_hints,
            )
            deployments_by_id[dep_id] = dep_record
            deployments_by_server.setdefault(sid, []).append(dep_record)

        # Attach evidenced extra deployments (such as ainm-trial Sprite from Brief 0002)
        for extra in self._extra_deployments:
            dep_id = str(extra["deployment_id"])
            sid = str(extra["server_id"])
            dep_record = self._build_deployment_record(
                deployment_id=dep_id,
                server_id=sid,
                runtime_platform=str(extra.get("runtime_platform") or "unknown"),
                transport_locality=str(extra.get("transport_locality") or "unknown"),
                app_name=extra.get("app_name"),
                endpoint_url=extra.get("endpoint_url"),
                is_production=bool(extra.get("is_production", False)),
                evidence_source=str(extra.get("evidence_source") or "unknown"),
                evidence_status=str(extra.get("evidence_status") or "evidenced_trial"),
                observations=obs_by_dep.get(dep_id, []),
                manifest_version_hints={},
                note=extra.get("note"),
            )
            deployments_by_id[dep_id] = dep_record
            deployments_by_server.setdefault(sid, []).append(dep_record)

        # Reconcile client aliases — NEVER conflate aliases with server deployments!
        aliases_out: list[dict[str, Any]] = []
        aliases_by_server: dict[str, list[dict[str, Any]]] = {}
        evidenced_alias_count = 0
        unevidenced_alias_count = 0
        alias_conflicts: list[dict[str, Any]] = []
        seen_alias_targets: dict[tuple[str, str], str] = {}

        for raw_a in self._client_aliases:
            alias_name = str(raw_a.get("alias_name") or "").strip()
            client_surface = str(raw_a.get("client_surface") or "unknown")
            sid = str(raw_a.get("server_id") or "").strip()
            dep_id = raw_a.get("deployment_id")
            ev_source = raw_a.get("evidence_source")
            ev_status = str(raw_a.get("evidence_status") or "unevidenced")
            is_evidenced = ev_status == "evidenced" and bool(ev_source) and dep_id in deployments_by_id

            flags: list[str] = []
            if not is_evidenced:
                unevidenced_alias_count += 1
                flags.append("unevidenced_client_alias")
                if dep_id is None:
                    flags.append("no_verified_deployment_binding")
                alias_conflicts.append({
                    "kind": "unevidenced_client_alias",
                    "alias_name": alias_name,
                    "server_id": sid,
                    "detail": (
                        f"Client alias {alias_name!r} lacks verified source evidence or deployment "
                        "binding; NOT counted as a distinct server deployment."
                    ),
                })
            else:
                evidenced_alias_count += 1
                pair = (client_surface, alias_name.lower())
                if pair in seen_alias_targets and seen_alias_targets[pair] != dep_id:
                    flags.append("duplicate_alias_conflicting_deployment")
                    alias_conflicts.append({
                        "kind": "duplicate_alias_conflicting_deployment",
                        "alias_name": alias_name,
                        "detail": (
                            f"Alias {alias_name!r} on {client_surface} bound to multiple deployments "
                            f"({seen_alias_targets[pair]} vs {dep_id})."
                        ),
                    })
                seen_alias_targets[pair] = str(dep_id)

            alias_entry = {
                "alias_id": str(raw_a.get("alias_id") or f"alias_{alias_name}"),
                "alias_name": alias_name,
                "client_surface": client_surface,
                "server_id": sid,
                "deployment_id": dep_id if is_evidenced else None,
                "advertised_server_info_name": raw_a.get("advertised_server_info_name"),
                "evidence_status": "evidenced" if is_evidenced else "unevidenced",
                "evidence_source": ev_source if is_evidenced else None,
                "counted_as_deployment": False,  # Client alias is NEVER a deployment!
                "conflict_flags": flags,
                "note": raw_a.get("note"),
            }
            aliases_out.append(alias_entry)
            aliases_by_server.setdefault(sid, []).append(alias_entry)

        # Build server-level reconciled records + proposed changes
        reconciled_servers: list[dict[str, Any]] = []
        proposed_changes: list[dict[str, Any]] = []
        missing_from_legacy: list[str] = []
        legacy_only_orphans = sorted(set(legacy_by_sid) - set(manifest_by_sid))
        inventory_conflicts: list[dict[str, Any]] = list(alias_conflicts)

        if legacy_duplicates:
            inventory_conflicts.append({
                "kind": "duplicate_legacy_entries",
                "servers": sorted(set(legacy_duplicates)),
            })
        for orphan in legacy_only_orphans:
            inventory_conflicts.append({
                "kind": "legacy_entry_not_in_manifest",
                "server_id": orphan,
                "detail": f"Static entry {orphan!r} exists in legacy list but not in Foxxe-MCP manifest.",
            })

        for sid, m in manifest_by_sid.items():
            legacy_entry = legacy_by_sid.get(sid)
            in_legacy = legacy_entry is not None
            if not in_legacy:
                missing_from_legacy.append(sid)
                proposed_changes.append({
                    "action": "propose_add_to_manifest_backed_inventory",
                    "server_id": sid,
                    "transport_locality": m["transport_locality"],
                    "rationale": (
                        f"Present in Foxxe-MCP manifest@{self._manifest_commit[:7]} "
                        f"(app={m['app'] or '<local systemd>'}) but absent from v1 static 6-entry MCP_SERVERS."
                    ),
                    "applied": False,
                })

            server_drifts: list[str] = []
            if in_legacy:
                # Check known v1 static metadata drifts
                desc = str(legacy_entry.get("description") or "")
                if sid == "rialu" and "vault" in desc.lower():
                    server_drifts.append("stale_legacy_description_claims_vault")
                    proposed_changes.append({
                        "action": "propose_update_description",
                        "server_id": sid,
                        "rationale": "Legacy static description still mentions vault; vault was extracted to Taisce (2026-06-03).",
                        "applied": False,
                    })
                legacy_url = str(legacy_entry.get("url") or "")
                if sid == "eric" and "mark-foxxelabs.fly.dev" in legacy_url:
                    server_drifts.append("legacy_url_uses_fly_dev_instead_of_custom_host")
                    proposed_changes.append({
                        "action": "propose_verify_canonical_endpoint",
                        "server_id": sid,
                        "rationale": "Legacy list targets mark-foxxelabs.fly.dev while manifest notes eric.foxxelabs.ie/mcp.",
                        "applied": False,
                    })

            deps = deployments_by_server.get(sid, [])
            aliases = aliases_by_server.get(sid, [])
            primary_dep = next((d for d in deps if d["is_production"]), deps[0] if deps else None)

            # Aggregate server conflicts from deployments & aliases
            for d in deps:
                for c in d["conflicts"]:
                    inventory_conflicts.append({**c, "server_id": sid, "deployment_id": d["deployment_id"]})

            reconciled_servers.append({
                "server_id": sid,
                "inventory_source": "manifest_and_legacy" if in_legacy else "manifest_only",
                "in_foxxe_manifest": True,
                "in_legacy_static_list": in_legacy,
                "manifest": {
                    "app": m["app"],
                    "repo": m["repo"],
                    "shape": m["shape"],
                    "migrated": m["migrated"],
                    "bound": m["bound"],
                    "deploy_args": m["deploy_args"],
                    "transport_locality": m["transport_locality"],
                    "manifest_version_hints": m["manifest_version_hints"],
                },
                "legacy_static_entry": (
                    {
                        "name": legacy_entry["name"],
                        "url": legacy_entry["url"],
                        "mcp_path": legacy_entry.get("mcp_path", "/mcp"),
                        "description": legacy_entry.get("description"),
                    }
                    if in_legacy
                    else None
                ),
                "legacy_drifts": server_drifts,
                # Distinct deployment and client alias lists (NEVER merged)
                "deployment_count": len(deps),
                "deployments": deps,
                "evidenced_client_alias_count": sum(1 for a in aliases if a["evidence_status"] == "evidenced"),
                "unevidenced_client_alias_count": sum(1 for a in aliases if a["evidence_status"] != "evidenced"),
                "client_aliases": aliases,
                # Top-level summary strictly mirrors primary deployment's actual observation (unknown if unprobed!)
                "primary_observation": (
                    primary_dep["observation"] if primary_dep else self._unprobed_observation()
                ),
            })

        all_deps = list(deployments_by_id.values())
        fly_manifest_count = sum(1 for m in manifest_by_sid.values() if m["transport_locality"] == "cloud_fly")
        local_mesh_count = sum(1 for m in manifest_by_sid.values() if m["transport_locality"] == "local_mesh_systemd")
        sprite_trial_count = sum(1 for d in all_deps if d["transport_locality"] == "cloud_fly_sprite_trial")
        unprobed_dep_count = sum(1 for d in all_deps if d["observation"]["freshness"] == "unprobed")
        stale_dep_count = sum(1 for d in all_deps if d["observation"]["freshness"] == "stale")
        fresh_auth_verified_count = sum(
            1
            for d in all_deps
            if d["observation"]["freshness"] == "fresh"
            and d["observation"]["authenticated_tool_call"] == "verified_ok"
        )
        unprobeable_cloud_count = sum(
            1 for d in all_deps if d["observation"]["freshness"] == "unprobeable_from_cloud"
        )

        # Scope hygiene: redact private internal notes for lower scopes if needed
        if not scope.can_view_sensitive_system_details:
            for s in reconciled_servers:
                for d in s["deployments"]:
                    if d.get("endpoint_url") and "sprites.app" in d["endpoint_url"]:
                        d["endpoint_url"] = "https://<redacted-sprite-trial>.sprites.app/mcp"

        body = {
            "domain": "mcp_fleet_reconciliation",
            "v1_endpoints_mapped": [
                "GET /api/mcp",
                "GET /api/mcp/servers",
            ],
            "sources": {
                "foxxe_mcp_manifest_commit": self._manifest_commit,
                "legacy_static_list_commit": self._legacy_commit,
                "live_probes_executed": 0,
                "health_inferred_from_registration": False,
                "foxxe_mcp_modified": False,
                "v1_routers_modified": False,
            },
            "reconciliation_summary": {
                "manifest_server_count": len(manifest_by_sid),
                "legacy_static_count": len(self._legacy_static),
                "matched_in_both_count": len(manifest_by_sid) - len(missing_from_legacy),
                "missing_from_legacy_count": len(missing_from_legacy),
                "missing_from_legacy_servers": missing_from_legacy,
                "legacy_only_orphan_count": len(legacy_only_orphans),
                "legacy_only_orphans": legacy_only_orphans,
                "manifest_cloud_fly_count": fly_manifest_count,
                "manifest_local_mesh_count": local_mesh_count,
                "extra_evidenced_trial_deployments_count": sprite_trial_count,
                "total_distinct_deployments": len(all_deps),
                "evidenced_client_aliases_count": evidenced_alias_count,
                "unevidenced_client_aliases_count": unevidenced_alias_count,
                "fresh_authenticated_verified_deployments": fresh_auth_verified_count,
                "stale_observation_deployments": stale_dep_count,
                "unprobed_unknown_deployments": unprobed_dep_count,
                "unprobeable_from_cloud_deployments": unprobeable_cloud_count,
                "inventory_conflicts_count": len(inventory_conflicts),
            },
            "servers": reconciled_servers,
            "deployments": all_deps,
            "client_aliases": aliases_out,
            "conflicts": inventory_conflicts,
            "proposed_changes": proposed_changes,
            "missing_live_read_permissions": list(MISSING_LIVE_READ_PERMISSIONS),
        }
        return make_read_envelope(
            contract_version=MCP_RECONCILE_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_zero_probe",
            body=body,
        )

    def _unprobed_observation(self, *, local_mesh: bool = False) -> dict[str, Any]:
        if local_mesh:
            return {
                "health": "unknown",
                "liveness_health": "unknown",
                "oauth_discovery": "not_applicable_local_bearer",
                "mcp_handshake": "unknown",
                "authenticated_tool_call": "unknown",
                "verified_tool_name": None,
                "versions": {
                    "foxxe_mcp": None,
                    "mcp_sdk": None,
                    "fastmcp": None,
                },
                "provenance": "none",
                "observed_at": None,
                "age_seconds": None,
                "freshness": "unprobeable_from_cloud",
                "uncertainty_note": (
                    "Local systemd server on Daisy over Feith mesh (app=''); unprobeable "
                    "from cloud Fly edge; health is unknown without local Daisy telemetry."
                ),
            }
        return {
            "health": "unknown",
            "liveness_health": "unknown",
            "oauth_discovery": "unknown",
            "mcp_handshake": "unknown",
            "authenticated_tool_call": "unknown",
            "verified_tool_name": None,
            "versions": {
                "foxxe_mcp": None,
                "mcp_sdk": None,
                "fastmcp": None,
            },
            "provenance": "none",
            "observed_at": None,
            "age_seconds": None,
            "freshness": "unprobed",
            "uncertainty_note": "Manifest registration only; never probed, live health is unknown.",
        }

    def _build_deployment_record(
        self,
        *,
        deployment_id: str,
        server_id: str,
        runtime_platform: str,
        transport_locality: str,
        app_name: Optional[str],
        endpoint_url: Optional[str],
        is_production: bool,
        evidence_source: str,
        evidence_status: str,
        observations: list[dict[str, Any]],
        manifest_version_hints: dict[str, Optional[str]],
        note: Optional[str] = None,
    ) -> dict[str, Any]:
        is_local_mesh = transport_locality == "local_mesh_systemd"
        conflicts: list[dict[str, Any]] = []

        if not observations:
            obs_summary = self._unprobed_observation(local_mesh=is_local_mesh)
        else:
            latest = max(
                observations,
                key=lambda o: (
                    parse_strict_utc(o["observed_at"], field_name="observed_at"),
                    str(o.get("observation_uid") or ""),
                ),
            )
            freshness, age_s = compute_freshness(
                latest.get("observed_at"),
                self._as_of_dt,
                stale_after_seconds=MCP_OBSERVATION_STALE_AFTER_SECONDS,
                unobserved_state="unprobed",
            )
            liveness = str(latest.get("liveness_health") or "unknown")
            oauth_disc = str(latest.get("oauth_discovery") or "unknown")
            handshake = str(latest.get("mcp_handshake") or "unknown")
            auth_call = str(latest.get("authenticated_tool_call") or "unknown")

            # Ainm 2026-09-04 lesson: green /health does NOT prove MCP works!
            if liveness == "ok" and auth_call.startswith("failed"):
                conflicts.append({
                    "kind": "liveness_vs_authenticated_mcp_divergence",
                    "detail": (
                        f"Liveness reported {liveness!r} while authenticated tool call reported "
                        f"{auth_call!r}; overall MCP health MUST NOT be reported ok."
                    ),
                })

            # Detect version drift between manifest note hint and observed /version
            obs_fm = latest.get("foxxe_mcp_version")
            hint_fm = manifest_version_hints.get("foxxe_mcp_hint")
            if obs_fm and hint_fm and obs_fm != hint_fm:
                conflicts.append({
                    "kind": "manifest_vs_observed_version_drift",
                    "detail": f"Manifest hints foxxe-mcp {hint_fm} while persisted observation reports {obs_fm}.",
                })

            # Overall health rollup — strict fail-closed semantics
            if freshness != "fresh":
                overall_health = "unknown"
                uncertainty_note = "Persisted observation is stale; current live health is unknown."
            elif auth_call.startswith("failed"):
                overall_health = "degraded_auth_failed"
                uncertainty_note = "Authenticated MCP probe failed despite liveness status."
            elif liveness == "ok" and auth_call == "verified_ok":
                overall_health = "verified_ok"
                uncertainty_note = None
            elif liveness == "ok" and auth_call in {"unverified", "unknown"}:
                overall_health = "liveness_only_unverified"
                uncertainty_note = (
                    "Liveness check passed, but authenticated MCP tool execution is unverified."
                )
            else:
                overall_health = "unknown"
                uncertainty_note = "Incomplete observation; live MCP status is unknown."

            obs_summary = {
                "health": overall_health,
                "liveness_health": liveness,
                "oauth_discovery": oauth_disc,
                "mcp_handshake": handshake,
                "authenticated_tool_call": auth_call,
                "verified_tool_name": latest.get("verified_tool_name"),
                "versions": {
                    "foxxe_mcp": latest.get("foxxe_mcp_version"),
                    "mcp_sdk": latest.get("mcp_sdk_version"),
                    "fastmcp": latest.get("fastmcp_version"),
                },
                "provenance": str(latest.get("provenance") or "unknown"),
                "observed_at": latest.get("observed_at"),
                "age_seconds": age_s,
                "freshness": freshness,
                "uncertainty_note": uncertainty_note,
            }

        return {
            "deployment_id": deployment_id,
            "server_id": server_id,
            "runtime_platform": runtime_platform,
            "transport_locality": transport_locality,
            "app_name": app_name,
            "endpoint_url": endpoint_url,
            "is_production": is_production,
            "evidence_source": evidence_source,
            "evidence_status": evidence_status,
            "observation": obs_summary,
            "conflicts": conflicts,
            "note": note,
        }
