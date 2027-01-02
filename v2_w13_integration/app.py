"""
v2_w13_integration/app.py — Wave 13 single runnable loopback application & CLI
launcher uniting:
  1. UX-003 Command console (default) & 8-category System UI (`ux/rialu-006-ops/`)
  2. Pinned W12 canonical backend (`v2_ops_integration.OpsIntegrationComposition`)
     backed by ONE disposable SQLite ledger + real `v2_coder_preview` adapters
  3. Pinned Iris `v2_portfolio_read.PortfolioReadService` injected via
     `IrisPortfolioReadModelProvider` (`PortfolioReadModelProvider` seam)

BOUNDARY CONTRACT:
- Loopback-only (`127.0.0.1`, `localhost`, `::1`); non-loopback refused.
- Unique safe default port `8783`; fails clearly on `EADDRINUSE` without
  modifying existing listeners or silently switching ports.
- Refuses production env overrides (`RIALU_DB`, `RIALU_DEMO_DB`,
  `RIALU_WORKSPACE_DB`, `RIALU_OPS_PREVIEW_DB`, `RIALU_002_DB`).
- ZERO import of `ux/rialu-006-ops/preview_api.py`, `serve.py`, `fixtures_data.py`,
  or `system_fixtures.py` — ZERO second mutable ledger or stub fallback.
- ZERO edits to Poppy's `v2_ops_preview/` or existing `v2_ops_integration/` internals,
  and ZERO edits to Iris's `v2_coder_preview/` or `v2_portfolio_read/`.

Launch:
    env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB \\
      CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \\
      python3 -m v2_w13_integration.app --host 127.0.0.1 --port 8783
"""

from __future__ import annotations

import argparse
import errno
import hashlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import sys
from typing import Any, Optional
from urllib.parse import parse_qs, unquote, urlparse

from v2_ops_integration.composition import OpsIntegrationComposition
from v2_ops_integration.scope import INTEGRATION_CONTRACT_VERSION, resolve_integration_scope
from v2_ops_preview.contracts import (
    ALLOWED_LOOPBACK_HOSTS,
    CLI_FORBIDDEN_ENV_OVERRIDES,
    FORBIDDEN_ENV_OVERRIDES,
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewExternalExecutionForbiddenError,
    OpsPreviewNotFoundError,
    OpsPreviewSecretHygieneError,
    OpsPreviewValidationError,
    utc_now,
)
from v2_ops_preview.ledger import (
    cleanup_disposable_db_files,
    validate_and_create_disposable_ops_db_path,
)
from v2_portfolio_read.contracts import (
    PortfolioAccessDeniedError,
    PortfolioNotFoundError,
    PortfolioValidationError,
    PortfolioWriteForbiddenError,
)
from v2_w13_integration.read_provider_shim import IrisPortfolioReadModelProvider

MAX_JSON_BODY_BYTES = 256_000
DEFAULT_W13_PORT = 8783
W13_INTEGRATION_VERSION = "ops-preview/0.1"

REPO_ROOT = Path(__file__).resolve().parents[1]
UX003_STATIC_DIR = REPO_ROOT / "ux" / "rialu-006-ops"
UX003_STATIC_FILES: dict[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/system_views.js": ("system_views.js", "application/javascript; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}


class W13PortInUseError(OSError):
    """Raised on loopback EADDRINUSE without touching existing listeners or switching ports."""

    def __init__(self, host: str, port: int, cause: Optional[OSError] = None) -> None:
        self.host = host
        self.port = port
        alt_port = port + 1 if 1 <= port < 65535 else 8784
        self.user_message = (
            f"Requested loopback port {port} on {host} is already in use (EADDRINUSE). "
            "No existing process was modified and the port was not silently changed. "
            f"Retry with an available loopback port, e.g.: "
            f"python3 -m v2_w13_integration.app --host {host} --port {alt_port} "
            "(or --port 0 for an OS-assigned loopback port)."
        )
        err_no = cause.errno if (cause is not None and cause.errno is not None) else errno.EADDRINUSE
        super().__init__(err_no, self.user_message)


def _http_status_for_error(exc: Exception) -> tuple[int, str]:
    if isinstance(
        exc,
        (
            OpsPreviewAccessDeniedError,
            OpsPreviewExternalExecutionForbiddenError,
            PortfolioAccessDeniedError,
            PortfolioWriteForbiddenError,
        ),
    ):
        return int(HTTPStatus.FORBIDDEN), "denied"
    if isinstance(exc, (OpsPreviewNotFoundError, PortfolioNotFoundError)):
        return int(HTTPStatus.NOT_FOUND), "denied"
    if isinstance(exc, OpsPreviewConflictError):
        return int(HTTPStatus.CONFLICT), "conflict"
    if isinstance(
        exc,
        (OpsPreviewSecretHygieneError, OpsPreviewValidationError, PortfolioValidationError, ValueError),
    ):
        return int(HTTPStatus.BAD_REQUEST), "denied"
    return int(HTTPStatus.INTERNAL_SERVER_ERROR), "denied"


def _read_ux003_static_asset(path: str) -> Optional[tuple[bytes, str, str]]:
    spec = UX003_STATIC_FILES.get(path)
    if spec is None:
        return None
    filename, content_type = spec
    file_path = (UX003_STATIC_DIR / filename).resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"Expected UX-003 presentation asset missing: {file_path}")
    raw = file_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    return raw, content_type, digest


def _build_w13_health(comp: OpsIntegrationComposition) -> dict[str, Any]:
    """Build canonical W13 health payload without crashing on W12 registry.manifest_sha256 drift."""
    manifests_raw = json.dumps(comp.coder_bridge.manifests_dict(), sort_keys=True).encode("utf-8")
    manifest_sha = getattr(comp.coder_bridge.registry, "manifest_sha256", None) or hashlib.sha256(manifests_raw).hexdigest()
    return {
        "contract_version": INTEGRATION_CONTRACT_VERSION,
        "service": "v2_w13_integration",
        "unified_w13_app": True,
        "storage_engine": "ops_preview_sqlite_single_ledger",
        "duplicate_json_store": False,
        "ux_stub_imported": "preview_api" in sys.modules,
        "non_authoritative": True,
        "synthetic_only": True,
        "authority_conferred": 0,
        "dispatch_performed": False,
        "coverage_mode": comp.coverage_mode,
        "coder_manifest_sha256": manifest_sha,
        "fake_executor_spawn_count": comp.coder_bridge.executor.spawn_count,
        "read_model_provider": comp.read_model_provider.get_source_provenance(),
    }


def _build_scoped_incoming_handoffs(
    comp: OpsIntegrationComposition, scope_name: Optional[str]
) -> dict[str, Any]:
    scope = comp.resolve_scope(scope_name)
    handoffs: list[dict[str, Any]] = [
        {
            "handoff_uid": "ho_synth_rialu_001",
            "title": "Follow-on verification draft for Rialú W9 offline integration",
            "project_uid": "prj_rialu_001",
            "project_name": "Rialú",
            "brief_uid": "brf_rialu_w9_001",
            "suggested_brief_code": "RIALU-W13-FOLLOWON-DRAFT",
            "source_conversation_ref": "chat:synth-handoff-2027-01-02-01",
            "instruction": (
                "Verify offline integration receipts and preserve v1 migration invariants; "
                "stop for owner review."
            ),
            "suggested_coder": "agy",
            "suggested_worker": "wrk_poppy",
            "permission_profile": "read_only_review",
            "source_evidence_refs": ["evd_rialu_w9_report"],
            "access_classification": "public_safe",
        },
        {
            "handoff_uid": "ho_synth_aire_002",
            "title": "Corrective investigation draft for Aire scale gate failure",
            "project_uid": "prj_aire_001",
            "project_name": "Aire",
            "brief_uid": "brf_aire_scale_001",
            "suggested_brief_code": "AIRE-SCALE-CORRECTIVE-DRAFT",
            "source_conversation_ref": "chat:synth-handoff-2027-01-02-02",
            "instruction": (
                "Inspect deterministic failure trace on brf_aire_scale_001 without altering "
                "sealed benchmark gates; prepare bounded corrective brief."
            ),
            "suggested_coder": "codex",
            "suggested_worker": "wrk_iris",
            "permission_profile": "standard_coding",
            "source_evidence_refs": ["evd_aire_scale_report"],
            "access_classification": "public_safe",
        },
    ]
    visible = [h for h in handoffs if scope.allows_classification(str(h["access_classification"]))]
    return {
        "contract_version": INTEGRATION_CONTRACT_VERSION,
        "scope": scope.to_ops_dict(),
        "generated_at": comp.backend.as_of_utc,
        "non_authoritative": True,
        "synthetic_only": True,
        "authority_conferred": 0,
        "dispatch_performed": False,
        "handoffs": visible,
    }


def _build_scoped_export(
    comp: OpsIntegrationComposition, scope_name: Optional[str], *, fmt: str = "json"
) -> tuple[str, str]:
    scope = comp.resolve_scope(scope_name)
    port = comp.get_portfolio(scope.requested, view="all")
    dec = comp.get_decisions(scope.requested)
    ideas = comp.get_ideas(scope.requested)
    p04a = comp.get_p04a_alerts(scope.requested)
    bundle = {
        "contract_version": INTEGRATION_CONTRACT_VERSION,
        "scope": scope.to_ops_dict(),
        "generated_at": comp.backend.as_of_utc,
        "authority_conferred": 0,
        "dispatch_performed": False,
        "attention_count": port["attention_count"],
        "total_scoped_projects": port["total_scoped_projects"],
        "decisions": dec["decisions"],
        "work_intents": dec["work_intents"],
        "ideas": ideas["ideas"],
        "p04a_alerts": p04a["alerts"],
    }
    if fmt == "md":
        lines = [
            "# Rialú Command Console — Scoped Offline Export",
            "",
            f"- Contract: `{INTEGRATION_CONTRACT_VERSION}`",
            f"- Scope: `{scope.requested}` (`{scope.actor_role}`)",
            f"- Unresolved brief actions: `{port['attention_count']}`",
            f"- Scoped projects: `{port['total_scoped_projects']}`",
            f"- Decision events: `{len(dec['decisions'])}`",
            f"- Held work intents: `{len(dec['work_intents'])}`",
            "- Authority conferred: `0` · Dispatch performed: `false`",
            "",
            "## Decision Events",
        ]
        if dec["decisions"]:
            for ev in dec["decisions"]:
                lines.append(
                    f"- `{ev['receipt_uid']}` · `{ev['brief_uid']}` · `{ev['disposition']}` · {ev.get('note') or ''}"
                )
        else:
            lines.append("- None recorded in this disposable session.")
        return "text/markdown; charset=utf-8", "\n".join(lines) + "\n"
    return "application/json; charset=utf-8", json.dumps(bundle, indent=2, ensure_ascii=False)


def create_w13_integrated_server(
    db_path: Optional[Path] = None,
    *,
    host: str = "127.0.0.1",
    port: int = DEFAULT_W13_PORT,
    coverage_mode: str = "default",
    portfolio_coverage_mode: str = "complete",
    sentinel_mode: str = "available",
    mnemos_mode: str = "available",
    include_unevidenced_ainm3: bool = True,
    include_mcp_conflict: bool = False,
    reuse_existing_db: bool = False,
) -> tuple[ThreadingHTTPServer, OpsIntegrationComposition, IrisPortfolioReadModelProvider]:
    """Create the unified Wave 13 loopback HTTP server (Command console + 8 System categories)."""
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Wave 13 integrated server refuses non-loopback host {host!r}; use 127.0.0.1, localhost, or ::1."
        )
    if isinstance(port, bool) or not isinstance(port, int) or port < 0 or port > 65535:
        raise ValueError(
            f"Invalid loopback TCP port {port!r}; expected integer between 0 and 65535."
        )

    for env_key in FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            raise ValueError(
                f"Refusing environment override {env_key!r}; Wave 13 server uses strictly disposable storage."
            )

    owned_tmp_dir = None
    if reuse_existing_db and db_path is not None:
        resolved_path = Path(db_path).resolve()
        if not resolved_path.exists():
            raise FileNotFoundError(f"Expected existing disposable DB for restart: {resolved_path}")
    else:
        resolved_path, owned_tmp_dir = validate_and_create_disposable_ops_db_path(
            db_path,
            prefix="rialu-w13-integrated-",
            default_filename="rialu_w13_integrated.db",
        )

    def _cleanup_disposable() -> None:
        if reuse_existing_db:
            return
        if owned_tmp_dir is not None:
            owned_tmp_dir.cleanup()
        else:
            cleanup_disposable_db_files(resolved_path)

    provider: Optional[IrisPortfolioReadModelProvider] = None
    comp: Optional[OpsIntegrationComposition] = None
    try:
        provider = IrisPortfolioReadModelProvider(
            coverage_mode=coverage_mode,
            portfolio_coverage_mode=portfolio_coverage_mode,
            sentinel_mode=sentinel_mode,
            mnemos_mode=mnemos_mode,
            include_unevidenced_ainm3=include_unevidenced_ainm3,
            include_mcp_conflict=include_mcp_conflict,
        )
        comp = OpsIntegrationComposition(
            resolved_path,
            coverage_mode=coverage_mode,
            read_model_provider=provider,
            reuse_existing_db=reuse_existing_db,
        )

        class _W13Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send_bytes(
                self,
                status: int,
                raw: bytes,
                content_type: str,
                extra_headers: Optional[dict[str, str]] = None,
            ) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Ops-Preview-Contract", INTEGRATION_CONTRACT_VERSION)
                self.send_header("X-Rialu-W13-Unified", "true")
                if extra_headers:
                    for hk, hv in extra_headers.items():
                        self.send_header(hk, hv)
                self.end_headers()
                self.wfile.write(raw)

            def _send_json(
                self,
                status: int,
                payload: dict[str, Any],
                *,
                adapter_tag: str = "w13-canonical-ops-sqlite",
            ) -> None:
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self._send_bytes(
                    status,
                    raw,
                    "application/json; charset=utf-8",
                    extra_headers={"X-Ops-Integration-Adapter": adapter_tag},
                )

            def _read_json_body(self) -> dict[str, Any]:
                raw_len = self.headers.get("Content-Length") or "0"
                try:
                    length = int(raw_len)
                except ValueError as exc:
                    raise OpsPreviewValidationError("Invalid Content-Length header.") from exc
                if length < 0 or length > MAX_JSON_BODY_BYTES:
                    raise OpsPreviewValidationError(
                        f"Request payload length {length} exceeds {MAX_JSON_BODY_BYTES} byte limit."
                    )
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    parsed = json.loads(raw.decode("utf-8"))
                except Exception as exc:
                    raise OpsPreviewValidationError("Malformed JSON request body.") from exc
                if not isinstance(parsed, dict):
                    raise OpsPreviewValidationError("JSON body must be an object.")
                return parsed

            def _explicit_scope_or_none(self, qs: dict[str, list[str]]) -> Optional[str]:
                if "scope" in qs and qs["scope"]:
                    return qs["scope"][0]
                hdr = self.headers.get("X-Preview-Scope")
                if hdr:
                    return hdr
                return None

            def _send_post_error(
                self,
                exc: Exception,
                scope_raw: Optional[str],
                request_uid: Optional[str],
                *,
                adapter_tag: str = "w13-canonical-ops-sqlite",
            ) -> None:
                http_code, post_status = _http_status_for_error(exc)
                try:
                    scope_dict = resolve_integration_scope(scope_raw or "owner").to_ops_dict()
                except Exception:
                    scope_dict = {
                        "selected": str(scope_raw),
                        "actor_id": "unverified",
                        "actor_role": "denied",
                        "allowed_classifications": [],
                        "implicit_role_grant": False,
                        "synthetic_identity": True,
                        "browser_security_boundary": False,
                    }
                rev = getattr(exc, "current_revision", None)
                payload = {
                    "contract_version": INTEGRATION_CONTRACT_VERSION,
                    "non_authoritative": True,
                    "synthetic_only": True,
                    "scope": scope_dict,
                    "generated_at": utc_now(),
                    "request_uid": request_uid or "invalid",
                    "status": post_status,
                    "reason": str(exc),
                    "revision": int(rev) if isinstance(rev, int) else 0,
                    "receipt_uid": None,
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                    "error": str(exc),
                }
                self._send_json(http_code, payload, adapter_tag=adapter_tag)

            # ── GET ──────────────────────────────────────────────────────────

            def do_GET(self) -> None:  # noqa: N802
                assert comp is not None and provider is not None
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                explicit_scope = self._explicit_scope_or_none(qs)

                try:
                    # 1. UX-003 presentation static assets
                    if path in UX003_STATIC_FILES:
                        asset = _read_ux003_static_asset(path)
                        assert asset is not None
                        raw, ctype, digest = asset
                        self._send_bytes(
                            HTTPStatus.OK,
                            raw,
                            ctype,
                            extra_headers={
                                "X-UX003-Static-SHA256": digest,
                                "X-Ops-Integration-Adapter": "w13-ux003-presentation",
                            },
                        )
                        return

                    # 2. Health convenience alias
                    if path == "/health":
                        self._send_json(HTTPStatus.OK, _build_w13_health(comp))
                        return

                    # 3. Canonical OPS API surface (`/api/ops/*`) — single W12 SQLite ledger
                    if path.startswith("/api/ops/"):
                        sub = path.removeprefix("/api/ops")
                        if sub in {"", "/", "/health"}:
                            self._send_json(HTTPStatus.OK, _build_w13_health(comp))
                            return
                        if sub == "/read-model-seam":
                            self._send_json(HTTPStatus.OK, comp.get_read_model_seam(explicit_scope))
                            return
                        if sub == "/preview-scope":
                            sc = comp.resolve_scope(explicit_scope)
                            self._send_json(
                                HTTPStatus.OK,
                                {
                                    "contract_version": INTEGRATION_CONTRACT_VERSION,
                                    "active_scope": comp.get_active_preview_scope_name(),
                                    "scope": sc.to_ops_dict(),
                                    "authority_conferred": 0,
                                },
                            )
                            return
                        if sub == "/portfolio":
                            self._send_json(
                                HTTPStatus.OK,
                                comp.get_portfolio(
                                    explicit_scope,
                                    programme_uid=(qs.get("programme_uid") or [None])[0],
                                    project_uid=(qs.get("project_uid") or [None])[0],
                                    query=(qs.get("q") or [""])[0],
                                    view=(qs.get("view") or ["all"])[0],
                                    as_of_utc=(qs.get("as_of_utc") or [None])[0],
                                ),
                            )
                            return
                        if sub.startswith("/portfolio/projects/"):
                            p_uid = unquote(sub.removeprefix("/portfolio/projects/"))
                            self._send_json(HTTPStatus.OK, comp.get_project_detail(explicit_scope, p_uid))
                            return
                        if sub.startswith("/portfolio/briefs/"):
                            b_uid = unquote(sub.removeprefix("/portfolio/briefs/"))
                            self._send_json(HTTPStatus.OK, comp.get_brief_detail(explicit_scope, b_uid))
                            return
                        if sub == "/sessions":
                            self._send_json(HTTPStatus.OK, comp.get_sessions(explicit_scope))
                            return
                        if sub == "/workers":
                            self._send_json(
                                HTTPStatus.OK,
                                comp.get_workers(
                                    explicit_scope,
                                    permission_profile=(qs.get("profile") or ["standard_coding"])[0],
                                    requested_worker=(qs.get("worker") or ["auto"])[0],
                                    requested_coder=(qs.get("coder") or ["auto"])[0],
                                ),
                            )
                            return
                        if sub == "/decisions":
                            self._send_json(
                                HTTPStatus.OK,
                                comp.get_decisions(
                                    explicit_scope,
                                    brief_uid=(qs.get("brief_uid") or [None])[0],
                                    project_uid=(qs.get("project_uid") or [None])[0],
                                    disposition=(qs.get("disposition") or [None])[0],
                                ),
                            )
                            return
                        if sub == "/decisions/export":
                            self._send_json(
                                HTTPStatus.OK,
                                comp.get_decisions_export(
                                    explicit_scope,
                                    brief_uid=(qs.get("brief_uid") or [None])[0],
                                ),
                            )
                            return
                        if sub == "/incoming":
                            self._send_json(
                                HTTPStatus.OK,
                                _build_scoped_incoming_handoffs(comp, explicit_scope),
                            )
                            return
                        if sub == "/export":
                            fmt = (qs.get("format") or ["json"])[0]
                            ctype, text = _build_scoped_export(comp, explicit_scope, fmt=fmt)
                            self._send_bytes(
                                HTTPStatus.OK,
                                text.encode("utf-8"),
                                ctype,
                                extra_headers={"X-Ops-Integration-Adapter": "w13-canonical-ops-sqlite"},
                            )
                            return
                        if sub == "/workspace-bridge/p04a":
                            self._send_json(HTTPStatus.OK, comp.get_p04a_alerts(explicit_scope))
                            return
                        if sub == "/workspace-bridge/ideas":
                            self._send_json(HTTPStatus.OK, comp.get_ideas(explicit_scope))
                            return
                        if sub == "/workspace-bridge/research":
                            sc = comp.resolve_scope(explicit_scope)
                            self._send_json(
                                HTTPStatus.OK,
                                comp.backend.handle_get_w9_research(
                                    sc.ops_scope,
                                    investigation_uid=(qs.get("investigation_uid") or [None])[0],
                                ),
                            )
                            return
                        if sub.startswith("/workspace-bridge/export/"):
                            sc = comp.resolve_scope(explicit_scope)
                            inv_uid = unquote(sub.removeprefix("/workspace-bridge/export/"))
                            fmt = (qs.get("format") or ["markdown"])[0]
                            self._send_json(
                                HTTPStatus.OK,
                                comp.backend.handle_get_w9_export(sc.ops_scope, inv_uid, fmt=fmt),
                            )
                            return
                        raise OpsPreviewNotFoundError(f"Unknown canonical /api/ops path: {path}")

                    # 4. Iris `PortfolioReadService` System read endpoints (`/api/system/*`)
                    if path.startswith("/api/system/"):
                        sub = path.removeprefix("/api/system")
                        sc = comp.resolve_scope(explicit_scope)
                        tag = "w13-iris-portfolio-read-service"

                        if sub == "/overview":
                            self._send_json(HTTPStatus.OK, provider.get_system_overview(sc), adapter_tag=tag)
                            return
                        if sub == "/worklog":
                            days_raw = (qs.get("days") or ["90"])[0]
                            try:
                                days = int(days_raw)
                            except ValueError as exc:
                                raise PortfolioValidationError(f"Invalid days query: {days_raw!r}") from exc
                            self._send_json(
                                HTTPStatus.OK,
                                provider.get_system_worklog(sc, days=days),
                                adapter_tag=tag,
                            )
                            return
                        if sub == "/projects":
                            self._send_json(HTTPStatus.OK, provider.get_system_projects(sc), adapter_tag=tag)
                            return
                        if sub.startswith("/projects/") and sub.endswith("/commits"):
                            p_uid = unquote(sub.removeprefix("/projects/").removesuffix("/commits"))
                            days_raw = (qs.get("days") or ["90"])[0]
                            try:
                                days = int(days_raw)
                            except ValueError as exc:
                                raise PortfolioValidationError(f"Invalid days query: {days_raw!r}") from exc
                            fmt = (qs.get("format") or ["json"])[0]
                            res = provider.get_system_project_commits(sc, p_uid, days=days, fmt=fmt)
                            if fmt == "csv":
                                self._send_bytes(
                                    HTTPStatus.OK,
                                    str(res["csv_content"]).encode("utf-8"),
                                    "text/csv; charset=utf-8",
                                    extra_headers={"X-Ops-Integration-Adapter": tag},
                                )
                            else:
                                self._send_json(HTTPStatus.OK, res, adapter_tag=tag)
                            return
                        if sub.startswith("/portfolio/projects/"):
                            p_uid = unquote(sub.removeprefix("/portfolio/projects/"))
                            self._send_json(
                                HTTPStatus.OK,
                                provider.get_portfolio_read_detail(sc, "project", p_uid),
                                adapter_tag=tag,
                            )
                            return
                        if sub.startswith("/portfolio/briefs/"):
                            b_uid = unquote(sub.removeprefix("/portfolio/briefs/"))
                            self._send_json(
                                HTTPStatus.OK,
                                provider.get_portfolio_read_detail(sc, "brief", b_uid),
                                adapter_tag=tag,
                            )
                            return
                        if sub == "/portfolio":
                            view = (qs.get("view") or ["all"])[0]
                            p_scope = sc.requested if sc.requested == "restricted_contributor" else sc.ops_scope
                            self._send_json(
                                HTTPStatus.OK,
                                provider.service.get_portfolio(
                                    p_scope,
                                    view=view,
                                    programme_uid=(qs.get("programme_uid") or [None])[0],
                                    project_uid=(qs.get("project_uid") or [None])[0],
                                ),
                                adapter_tag=tag,
                            )
                            return
                        if sub == "/machines":
                            self._send_json(
                                HTTPStatus.OK,
                                provider.get_system_machines(sc, comp),
                                adapter_tag=tag,
                            )
                            return
                        if sub == "/deployments":
                            self._send_json(HTTPStatus.OK, provider.get_system_deployments(sc), adapter_tag=tag)
                            return
                        if sub == "/sentinel":
                            self._send_json(HTTPStatus.OK, provider.get_system_sentinel(sc), adapter_tag=tag)
                            return
                        if sub == "/budget":
                            days = int((qs.get("days") or ["30"])[0])
                            lookback = int((qs.get("lookback_hours") or ["24"])[0])
                            self._send_json(
                                HTTPStatus.OK,
                                provider.get_system_budget(sc, days=days, lookback_hours=lookback),
                                adapter_tag=tag,
                            )
                            return
                        if sub == "/mnemos":
                            q_val = (qs.get("q") or [None])[0]
                            self._send_json(
                                HTTPStatus.OK,
                                provider.get_system_mnemos(sc, query=q_val),
                                adapter_tag=tag,
                            )
                            return
                        if sub == "/mcp":
                            self._send_json(HTTPStatus.OK, provider.get_system_mcp(sc), adapter_tag=tag)
                            return
                        if sub.startswith("/export/") and sub.endswith(".csv"):
                            kind = sub.removeprefix("/export/").removesuffix(".csv")
                            days = int((qs.get("days") or ["90"])[0])
                            ctype, csv_text = provider.export_system_csv(sc, kind, days=days)
                            self._send_bytes(
                                HTTPStatus.OK,
                                csv_text.encode("utf-8"),
                                ctype,
                                extra_headers={"X-Ops-Integration-Adapter": tag},
                            )
                            return
                        raise OpsPreviewNotFoundError(f"Unknown /api/system path: {path}")

                    raise OpsPreviewNotFoundError(f"Unknown path: {path}")
                except Exception as exc:
                    http_code, _ = _http_status_for_error(exc)
                    self._send_json(
                        http_code,
                        {
                            "contract_version": INTEGRATION_CONTRACT_VERSION,
                            "non_authoritative": True,
                            "authority_conferred": 0,
                            "error": str(exc),
                        },
                    )

            # ── POST ─────────────────────────────────────────────────────────

            def do_POST(self) -> None:  # noqa: N802
                assert comp is not None and provider is not None
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                explicit_scope = self._explicit_scope_or_none(qs)
                req_uid: Optional[str] = None
                tag = "w13-canonical-ops-sqlite"

                try:
                    body = self._read_json_body()
                    if isinstance(body.get("request_uid"), str):
                        req_uid = body["request_uid"]

                    if path.startswith("/api/ops/"):
                        sub = path.removeprefix("/api/ops")
                        if sub == "/review-intents":
                            code, payload = comp.post_review_intent(explicit_scope, body)
                            if (
                                code in (200, 201)
                                and not payload.get("deduplicated")
                                and str(body.get("disposition") or "") == "follow_on"
                                and payload.get("linked_intent_uid")
                                and bool(body.get("stage_simulated_session", False))
                            ):
                                fo = body.get("follow_on_intent") or {}
                                b_uid = str(body.get("brief_uid") or "")
                                b_detail = comp.get_brief_detail(explicit_scope, b_uid)
                                proj = b_detail["project"]
                                chosen_coder = str(fo.get("coder") or "auto")
                                if chosen_coder == "auto":
                                    chosen_coder = "agy"
                                chosen_worker = str(fo.get("worker") or "auto")
                                if chosen_worker == "auto":
                                    chosen_worker = "wrk_poppy"
                                demo_sess = comp._create_held_simulated_session_in_db(
                                    brief_uid=b_uid,
                                    project_uid=str(proj["project_uid"]),
                                    programme_uid=str(proj["programme_uid"]),
                                    worker_uid=chosen_worker,
                                    coder=chosen_coder,
                                    permission_profile=str(fo.get("permission_profile") or "standard_coding"),
                                    purpose=str(fo.get("instruction") or body.get("note") or f"Follow-on for {b_uid}"),
                                    access_classification=str(
                                        b_detail["brief"].get("access_classification") or "public_safe"
                                    ),
                                    linked_intent_uid=str(payload["linked_intent_uid"]),
                                )
                                payload["demo_session"] = demo_sess
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub == "/work-intents":
                            stage = bool(body.get("stage_simulated_session", False))
                            code, payload = comp.post_work_intent(
                                explicit_scope,
                                body,
                                stage_simulated_session=stage,
                            )
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub == "/session-intents":
                            code, payload = comp.post_session_intent(
                                explicit_scope,
                                body,
                                execute_fake_event_on_verified_resume=bool(body.get("run_fake_event", False)),
                                fake_scenario=str(body.get("fake_scenario") or "turn_completed"),
                            )
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub == "/auth-intents":
                            code, payload = comp.post_auth_intent(explicit_scope, body)
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub.startswith("/sessions/") and sub.endswith("/simulate-event"):
                            s_uid = unquote(sub.removeprefix("/sessions/").removesuffix("/simulate-event"))
                            payload = comp.run_fake_executor_event(
                                explicit_scope,
                                s_uid,
                                instruction=str(body.get("instruction") or "Complete bounded synthetic turn."),
                                scenario=str(body.get("scenario") or "turn_completed"),
                                attempt_uid=str(body["attempt_uid"]) if body.get("attempt_uid") else None,
                            )
                            self._send_json(HTTPStatus.OK, payload, adapter_tag=tag)
                            return
                        if sub == "/drafts":
                            sc = comp.resolve_scope(explicit_scope)
                            code, payload = comp.backend.handle_post_draft(sc.ops_scope, body)
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub == "/workspace-bridge/ideas":
                            code, payload = comp.post_idea_action(explicit_scope, body)
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub.startswith("/workspace-bridge/p04a/") and sub.endswith("/review"):
                            a_uid = unquote(sub.removeprefix("/workspace-bridge/p04a/").removesuffix("/review"))
                            code, payload = comp.post_p04a_review(explicit_scope, a_uid, body)
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub == "/preview-scope":
                            new_scope = comp.set_active_preview_scope_name(str(body.get("scope") or ""))
                            self._send_json(
                                HTTPStatus.OK,
                                {
                                    "contract_version": INTEGRATION_CONTRACT_VERSION,
                                    "active_scope": new_scope.ux_scope,
                                    "scope": new_scope.to_ops_dict(),
                                    "authority_conferred": 0,
                                },
                                adapter_tag=tag,
                            )
                            return
                        if sub == "/preview-reset":
                            comp.reset_disposable_ledger()
                            self._send_json(
                                HTTPStatus.OK,
                                {
                                    "contract_version": INTEGRATION_CONTRACT_VERSION,
                                    "reset": True,
                                    "authority_conferred": 0,
                                },
                                adapter_tag=tag,
                            )
                            return
                        raise OpsPreviewNotFoundError(f"Unknown canonical /api/ops POST path: {path}")

                    if path.startswith("/api/system/"):
                        sub = path.removeprefix("/api/system")
                        sc = comp.resolve_scope(explicit_scope)
                        sys_tag = "w13-iris-portfolio-read-service"
                        if sub == "/mnemos/search":
                            query = str(body.get("query") or "").strip()
                            top = int(body.get("top") or 8)
                            self._send_json(
                                HTTPStatus.OK,
                                provider.get_system_mnemos(sc, query=query, top=top),
                                adapter_tag=sys_tag,
                            )
                            return
                        if sub == "/budget/preview-csv":
                            self._send_json(
                                HTTPStatus.OK,
                                provider.preview_budget_csv(str(body.get("csv_text") or "")),
                                adapter_tag=sys_tag,
                            )
                            return
                        if sub == "/held-action":
                            self._send_json(
                                HTTPStatus.OK,
                                provider.record_held_system_action(
                                    sc,
                                    str(body.get("action") or "unknown"),
                                    str(body.get("target") or ""),
                                ),
                                adapter_tag=sys_tag,
                            )
                            return
                        raise OpsPreviewNotFoundError(f"Unknown /api/system POST path: {path}")

                    raise OpsPreviewNotFoundError(f"Unknown POST path: {path}")
                except Exception as exc:
                    self._send_post_error(exc, explicit_scope, req_uid, adapter_tag=tag)

            # ── DELETE ───────────────────────────────────────────────────────

            def do_DELETE(self) -> None:  # noqa: N802
                assert comp is not None
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                explicit_scope = self._explicit_scope_or_none(qs) or "owner"
                try:
                    if path.startswith("/api/ops/drafts/"):
                        sc = comp.resolve_scope(explicit_scope)
                        d_uid = unquote(path.removeprefix("/api/ops/drafts/"))
                        code, payload = comp.backend.handle_cancel_draft(sc.ops_scope, d_uid)
                        self._send_json(code, payload)
                        return
                    raise OpsPreviewNotFoundError(f"Unknown DELETE path: {path}")
                except Exception as exc:
                    http_code, _ = _http_status_for_error(exc)
                    self._send_json(
                        http_code,
                        {
                            "contract_version": INTEGRATION_CONTRACT_VERSION,
                            "non_authoritative": True,
                            "error": str(exc),
                        },
                    )

        class _DisposableW13HTTPServer(ThreadingHTTPServer):
            allow_reuse_address = False

            def server_close(self) -> None:
                try:
                    super().server_close()
                finally:
                    if comp is not None:
                        comp.close()
                    if provider is not None:
                        provider.close()
                    if owned_tmp_dir is not None and not reuse_existing_db:
                        owned_tmp_dir.cleanup()

        server = _DisposableW13HTTPServer((host, port), _W13Handler)
    except OSError as exc:
        if comp is not None:
            comp.close()
        if provider is not None:
            provider.close()
        _cleanup_disposable()
        if exc.errno == errno.EADDRINUSE:
            raise W13PortInUseError(host, port, exc) from None
        raise
    except Exception:
        if comp is not None:
            comp.close()
        if provider is not None:
            provider.close()
        _cleanup_disposable()
        raise

    return server, comp, provider


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run Wave 13 unified Rialú Command console & System loopback server (127.0.0.1:8783)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Loopback bind host (default: 127.0.0.1)")
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_W13_PORT,
        help=f"Loopback TCP port (default: {DEFAULT_W13_PORT}; fail clearly if busy, or pass --port 0)",
    )
    parser.add_argument(
        "--coverage-mode",
        choices=("default", "partial_scan", "zero_coverage"),
        default="default",
        help="Synthetic OPS fixture coverage mode (default: default)",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help="Optional explicit disposable SQLite DB path inside temporary directory",
    )
    parser.add_argument(
        "--reuse-existing-db",
        action="store_true",
        help="Reuse an existing disposable SQLite DB path inside tempdir (for restart/replay verification)",
    )
    args = parser.parse_args(argv)

    for env_key in CLI_FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            print(
                f"ERROR: Refusing to launch Wave 13 integrated server while {env_key} is set; "
                "unset it so preview uses strictly disposable storage.",
                file=sys.stderr,
            )
            raise SystemExit(2)

    explicit_path = Path(args.db_path) if args.db_path else None
    try:
        server, comp, _provider = create_w13_integrated_server(
            explicit_path,
            host=args.host,
            port=args.port,
            coverage_mode=args.coverage_mode,
            reuse_existing_db=bool(args.reuse_existing_db),
        )
    except W13PortInUseError as exc:
        print(f"ERROR: {exc.user_message}", file=sys.stderr)
        raise SystemExit(1) from None
    except (ValueError, FileExistsError, FileNotFoundError, PermissionError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    except OSError as exc:
        detail = exc.strerror or str(exc)
        print(
            f"ERROR: Unable to bind loopback Wave 13 server on {args.host}:{args.port}: {detail}",
            file=sys.stderr,
        )
        raise SystemExit(1) from None

    actual_host, actual_port = server.server_address[:2]
    print(
        f"Rialú Wave 13 unified application ({W13_INTEGRATION_VERSION}) running at http://{actual_host}:{actual_port}/",
        flush=True,
    )
    print(f"Canonical OPS API: http://{actual_host}:{actual_port}/api/ops/health", flush=True)
    print(f"Iris System Read API: http://{actual_host}:{actual_port}/api/system/overview", flush=True)
    print(f"Disposable single SQLite ledger: {comp.db_path}", flush=True)
    print(
        "Boundary: offline synthetic fixtures + read-only PortfolioReadService + allowlisted fake coder scripts · "
        "authority_conferred=0 · dispatch_performed=false · Ctrl+C to stop.",
        flush=True,
    )

    prev_sigterm: Any = None
    sigterm_installed = False
    try:
        def _handle_sigterm(signum: int, frame: Any) -> None:
            raise KeyboardInterrupt

        prev_sigterm = signal.signal(signal.SIGTERM, _handle_sigterm)
        sigterm_installed = True
    except (ValueError, AttributeError):
        sigterm_installed = False

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if sigterm_installed:
            signal.signal(signal.SIGTERM, prev_sigterm)
        server.server_close()


if __name__ == "__main__":
    main()
