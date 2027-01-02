# RIALU-PORTFOLIO-001 — G2 MCP Fleet Reconciliation (14 Manifest vs 6 Legacy Static)

**Foxxe-MCP Manifest Pinned Commit:** `3e6912074d9519ff23e57801714e8de8b5129e34` (`fleet.toml`, **14** `[[server]]` entries)  
**Rialú Legacy Static List Pinned Commit:** `8ca353fc3fbabf50e3c4757283767caea7bfabb8` (`routers/mcp_status.py`, **6** `MCP_SERVERS` entries)  
**Ainm Trial Evidence:** `/home/Projects/ainm/docs/briefs/0002-findings.md` (evidences `ainm-ay` Claude.ai connector -> Fly Sprite `ainm-trial`)  
**Live HTTP Probes Executed:** `0` *(zero probes; zero edits to `foxxe-mcp` or `routers/mcp_status.py`)*

---

## 1. Complete 14-Entry Manifest vs 6-Entry Static Reconciliation Table

| # | `server_id` (Manifest) | Fly App (`app`) | Repo | Shape | Transport Locality | In Legacy 6? | Declared Version Hint (Manifest Note, NOT Live) | Distinct Deployments | Legacy Drift / Proposed Action (Not Applied) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `ainm` | `ainm-foxxelabs` | `ainm` | `serve` | `cloud_fly` (+ evidenced Sprite trial) | **NO** | `foxxe-mcp 0.6.2`, `mcp 1.30.0` | `dep_fly_ainm-foxxelabs` (prod), `dep_sprite_ainm-trial` (evidenced trial) | Propose adding manifest-backed entry; keep Fly Machine and Sprite trial as distinct deployments |
| 2 | `tomhas` | `tomhas-foxxelabs` | `tomhas` | `mounted` | `cloud_fly` | **NO** | `foxxe-mcp 0.5.0` | `dep_fly_tomhas-foxxelabs` | Propose adding manifest-backed entry; health=`unknown` (`unprobed`) |
| 3 | `taithi` | `taithi` | `taithi` | `serve` | `cloud_fly` (auto-stop suspend) | **NO** | `foxxe-mcp 0.5.0` | `dep_fly_taithi` | Propose adding manifest-backed entry; note `min_machines_running=0` suspend behavior |
| 4 | `rialu` | `rialu` | `rialu` | `mounted` | `cloud_fly` | **YES** (`Rialú`) | `foxxe-mcp 0.6.2`, `mcp 1.30.0` | `dep_fly_rialu` | Drift: legacy description still claims `"vault + projects"` after vault moved to Taisce (2026-06-03) |
| 5 | `eric` | `mark-foxxelabs` | `mark` | `mounted` | `cloud_fly` | **YES** (`Eric`) | `foxxe-mcp 0.5.0` | `dep_fly_mark-foxxelabs` | Drift: legacy URL uses `mark-foxxelabs.fly.dev` while manifest notes `eric.foxxelabs.ie/mcp` |
| 6 | `fiosru` | `fiosru-foxxelabs` | `fiosru` | `serve` | `cloud_fly` | **NO** | `foxxe-mcp 0.5.0`, `mcp 1.29.1` | `dep_fly_fiosru-foxxelabs` | Propose adding manifest-backed entry; health=`unknown` (`unprobed`) |
| 7 | `mnemos` | `mnemos` | `mnemos` | `mounted` | `cloud_fly` | **YES** (`Mnemos`) | `foxxe-mcp 0.6.2`, `mcp 1.30.0` | `dep_fly_mnemos` | Matched; keep version & authenticated probe provenance separate from `/health` |
| 8 | `flyer` | `fly-mcp-foxxelabs` | `mnemos/mcp-servers/fly-mcp` | `serve` | `cloud_fly` | **YES** (`Flyer`) | `foxxe-mcp 0.5.0`, `mcp 1.30.0` | `dep_fly_fly-mcp-foxxelabs` | Matched; advertises `serverInfo.name="FlyMCP"`; repo lives inside `mnemos` |
| 9 | `git-mcp` | `git-mcp-foxxelabs` | `git-mcp` | `serve` | `cloud_fly` | **YES** (`git-mcp`) | `foxxe-mcp 0.6.2`, `mcp 1.30.0` | `dep_fly_git-mcp-foxxelabs` | Matched; keep static bearer & OAuth owner-gate verification separate |
| 10 | `taisce` | `taisce` | `taisce` | `mounted` | `cloud_fly` | **NO** | `foxxe-mcp 0.5.0`, `mcp 1.30.0` | `dep_fly_taisce` | Propose adding manifest-backed entry; note non-fatal MCP mount & CanonicalHostMiddleware |
| 11 | `timire` | `""` *(none)* | `timire` | `serve` | `local_mesh_systemd` (Daisy / Féith) | **NO** | `foxxe-mcp 0.5.2` | `dep_local_daisy_timire` | Propose adding local-mesh inventory row; `freshness="unprobeable_from_cloud"`, never marked down by Fly poller |
| 12 | `sentinel` | `sentinel-foxxelabs` | `sentinel` | `mounted` | `cloud_fly` (stateful) | **YES** (`Sentinel`) | `foxxe-mcp 0.5.0`, `mcp 1.29.1` | `dep_fly_sentinel-foxxelabs` | Matched; note `stateless_http=False` stateful session semantics |
| 13 | `testy` | `testy-foxxelabs` | `testy` | `serve` | `cloud_fly` | **NO** | `foxxe-mcp 0.5.4`, `mcp 1.30.0` | `dep_fly_testy-foxxelabs` | Propose adding manifest-backed entry; client-behaviour probe server |
| 14 | `testy-auth` | `testy-auth-foxxelabs` | `testy` | `serve` | `cloud_fly` (1 machine, in-memory) | **NO** | `foxxe-mcp 0.5.4` | `dep_fly_testy-auth-foxxelabs` | Propose adding manifest-backed entry; distinct deployment sharing repo `testy` (`-c fly.probe.toml`) |

**Reconciliation Totals:** `14` manifest servers (`13` cloud Fly + `1` local Daisy systemd) vs `6` legacy static entries -> **`6` matched, `8` missing from legacy, `0` legacy-only orphans** (`15` distinct deployments once the evidenced Ainm Sprite trial is accounted for).

---

## 2. Ainm Server vs Deployment vs Client Alias Reconciliation

Per `docs/v2/wave12-execution.md` and `briefs/RIALU-PORTFOLIO-001.md`, **server identity**, **runtime deployment**, and **client connector alias** are modeled as three separate entities so connector aliases are never mistaken for extra server deployments:

| Entity Layer | Identifier | Target / Binding | Source Evidence | Counted as Server Deployment? |
| --- | --- | --- | --- | --- |
| **Manifest Server** | `server_id="ainm"` | Logical Name & Registry Clearance MCP | `foxxe-mcp@3e69120:fleet.toml` | N/A (logical server) |
| **Production Deployment** | `deployment_id="dep_fly_ainm-foxxelabs"` | Fly.io Machine (`ainm-foxxelabs`, `lhr`) | `foxxe-mcp@3e69120:fleet.toml` & `ainm/fly.toml` | **Yes** (production) |
| **Trial Deployment** | `deployment_id="dep_sprite_ainm-trial"` | Fly.io Sprite (`ainm-trial`, Brief 0002) | `ainm/docs/briefs/0002-findings.md` | **Yes** (non-production trial, flagged for cleanup) |
| **Evidenced Client Alias** | `alias_name="ainm"` (`claude.ai`) | Bound to `dep_fly_ainm-foxxelabs` | `foxxe-mcp@3e69120:fleet.toml` | **No** (`counted_as_deployment=false`) |
| **Evidenced Client Alias** | `alias_name="ainm-ay"` (`claude.ai`) | Bound to `dep_sprite_ainm-trial` | `ainm/docs/briefs/0002-findings.md:5,87,124,156` | **No** (`counted_as_deployment=false`) |
| **Unevidenced Candidate** | `alias_name="ainm3"` | `deployment_id=None` | **None found** in `foxxe-mcp@3e69120`, `ainm`, or `rialu` | **No** — flagged `evidence_status="unevidenced"` + `conflict_flags=["unevidenced_client_alias", "no_verified_deployment_binding"]`; NEVER counted as a 3rd deployment |

---

## 3. Health, Probe & Version Provenance Discipline

1. **Zero health inference from registration:** Presence in `fleet.toml` proves inventory intent only. Any deployment without a fresh persisted observation reports `health="unknown"`, `authenticated_tool_call="unknown"`, `freshness="unprobed"`.
2. **Liveness `/health` separated from authenticated `/mcp` tool calls:** Directly encodes the `ainm` 2026-09-04 outage documented in `fleet.toml`, where `/health` and `/version` returned `200 OK` while every authenticated `/mcp` call failed with `421 Invalid Host header`.
   - `liveness_health="ok"` + `authenticated_tool_call="unverified"` -> `health="liveness_only_unverified"` (not `verified_ok`).
   - `liveness_health="ok"` + `authenticated_tool_call="failed_http_421"` -> `health="degraded_auth_failed"` + conflict `liveness_vs_authenticated_mcp_divergence`.
3. **Stale observations:** Any persisted observation older than `86400s` (24h) reconciles top-level `health` to `"unknown"` with `freshness="stale"` while preserving `observed_at`, `age_seconds`, and `provenance`.
4. **Version drift detection:** When a persisted `/version` observation (`foxxe_mcp`, `mcp_sdk`, `fastmcp`) disagrees with the manifest note hint, the reconciler emits `manifest_vs_observed_version_drift` without mutating either record.
5. **Local mesh vs cloud:** `timire` (`app=""`) runs under systemd on Daisy over Féith mesh with `MCP_BEARER_TOKENS` from Taisce and no public exposure; it reports `transport_locality="local_mesh_systemd"` and `freshness="unprobeable_from_cloud"`.
