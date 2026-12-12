"""
mcp_server.py — MCP server for Rialú.

Exposes project data to Claude via MCP.
Mount point: /mcp (mounted in main.py)

Auth: OAuth 2.1 with PKCE + DCR + CIMD + RFC 7523 private_key_jwt + mandatory
      owner consent gate (TOTP / optional Email OTP) via foxxe-mcp's
      FoxxeOAuthProvider. Never auto-approves.
      State persisted to SQLite WAL at /data/oauth.db (Fly.io volume).
      Preserves RIALU_MCP_STATIC_TOKEN for first-party automation callers.

Canonical public URL: https://rialu.ie/mcp

OAuth issuer URL: RIALU_MCP_ISSUER (default https://rialu.ie) is embedded in
the OAuth Protected Resource Metadata (RFC 9728). MUST match the canonical
client-facing URL or Claude Code will refuse the cross-origin metadata
reference and report "Failed to connect".

DNS rebinding protection: DISABLED.

  The MCP SDK's TransportSecuritySettings (CVE-2025-66416 mitigation,
  mcp>=1.23.0) is designed for localhost MCP servers reachable via DNS
  rebinding from a malicious browser tab. Rialú is a public OAuth-protected
  server behind Cloudflare; the threat model doesn't apply, and the SDK's
  Host-header validation actively interferes with legitimate Cloudflare ->
  Fly.io traffic (CF rewrites Host: rialu.ie -> rialu.fly.dev when
  forwarding to the origin, and the SDK's internal resource-server check
  is keyed off the issuer URL, not the explicit allowed_hosts list, so
  setting transport_security with both hostnames doesn't help).

  Security in this deployment is layered:
    - TLS termination + (optional) Cloudflare Access at the edge
    - OAuth 2.1 PKCE + DCR for authentication
    - Bearer token + scope validation per request

  Disabling DNS rebinding protection here is the SDK-documented path for
  servers managing security at another layer (see
  https://github.com/modelcontextprotocol/python-sdk/issues/1798).

Tools:
  list_projects   — all projects with status
  update_project  — patch status, platform, site_url, or any other project field by id
  create_project  — create a new project, returns the created record
  get_project     — fetch a single project by id
"""

import hmac
import os
import re
import time
from typing import Any, Optional

from foxxe_mcp import (
    FoxxeOAuthProvider,
    MCPServer,
    OwnerAuthenticator,
    mounted_app,
    owner_authenticator_from_env,
)
from mcp.server.auth.provider import AccessToken

from db import db, row_to_dict
from routers.divergence import commits_since_narrative, narrative_changed
from routers.briefs import STATUSES as BRIEF_STATUSES, list_briefs
from routers.lifecycle import run_census


# ── Config ───────────────────────────────────────────────────────────────────

# Canonical public URL — embedded in OAuth Protected Resource Metadata.
# See module docstring for why this must match the canonical client-facing URL.
_ISSUER_URL = (
    os.environ.get("RIALU_MCP_ISSUER")
    or os.environ.get("FOXXE_MCP_ISSUER")
    or "https://rialu.ie"
).rstrip("/")
_RESOURCE_URL = os.environ.get("FOXXE_MCP_RESOURCE_URL", f"{_ISSUER_URL}/mcp").rstrip("/")
_OAUTH_STATE = (
    os.environ.get("FOXXE_MCP_OAUTH_STORE")
    or os.environ.get("RIALU_OAUTH_STATE_PATH")
    or ("/data/oauth.db" if os.path.isdir("/data") else None)
)
_ADMIN_TOKENS = [
    t.strip()
    for t in os.environ.get("FOXXE_MCP_ADMIN_TOKENS", "").split(",")
    if t.strip()
]
_SCOPE = "mcp"


# ── OAuth Provider ───────────────────────────────────────────────────────────


class RialuOAuthProvider(FoxxeOAuthProvider):
    """Rialú OAuth 2.1 provider built on ``FoxxeOAuthProvider``.

    Adds Rialú's one server-specific behaviour:
      - Preserves ``RIALU_MCP_STATIC_TOKEN`` for first-party automation callers
        (e.g. Duel / CLI) that authenticate without the OAuth dance.
    """

    def __init__(
        self,
        *,
        issuer_url: str | None = None,
        resource_url: str | None = None,
        state_file: str | None = None,
        owner_auth: OwnerAuthenticator | None = None,
        static_token: str | None = None,
        **kwargs: Any,
    ) -> None:
        resolved_issuer = (issuer_url or _ISSUER_URL).rstrip("/")
        resolved_resource = (resource_url or f"{resolved_issuer}/mcp").rstrip("/")
        resolved_auth = (
            owner_auth
            if owner_auth is not None
            else owner_authenticator_from_env(server_name="Rialú")
        )

        kwargs.setdefault("refresh_token_ttl", None)
        kwargs.setdefault("server_name", "Rialú")
        kwargs.setdefault("valid_scopes", (_SCOPE,))
        kwargs.setdefault("default_scopes", (_SCOPE,))

        super().__init__(
            issuer_url=resolved_issuer,
            resource_url=resolved_resource,
            owner_auth=resolved_auth,
            state_path=state_file,
            **kwargs,
        )
        self._static = (
            static_token
            if static_token is not None
            else os.environ.get("RIALU_MCP_STATIC_TOKEN", "")
        )

    async def load_access_token(self, token: str) -> AccessToken | None:
        # First-party static bearer (e.g. Duel / CLI) — bypasses OAuth dance
        if self._static and hmac.compare_digest(token, self._static):
            return AccessToken(
                token=token,
                client_id="static",
                scopes=[_SCOPE],
                expires_at=int(time.time()) + 3650 * 24 * 3600,  # ~10y
            )
        return await super().load_access_token(token)


# ── Server ────────────────────────────────────────────────────────────────────

_oauth_provider = RialuOAuthProvider(
    issuer_url=_ISSUER_URL,
    resource_url=_RESOURCE_URL,
    state_file=_OAUTH_STATE,
    admin_tokens=_ADMIN_TOKENS,
)

mcp = MCPServer(
    name="Rialú",
    instructions=(
        "Rialú is Todd's personal DevOps command centre. Use these tools to "
        "view and manage project status across the portfolio."
    ),
    auth_server_provider=_oauth_provider,
    auth=_oauth_provider.auth_settings(),
)


def _slugify(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_-]+", "-", s)
    return s.strip("-")[:64]


# ── Project tools ────────────────────────────────────────────────────────────

@mcp.tool()
def list_projects() -> list[dict]:
    """List all Rialú projects with name, status, phase, and platform.

    Lean projection: the free-text ``notes`` column is deliberately excluded so
    the response stays small enough not to truncate in MCP clients (a bloated
    row shape once caused this tool to silently under-report the project count).
    Full ``notes`` is available per-record via ``get_project(project_id)``.

    ``commits_since_narrative`` is how many commits have landed since ``phase``
    (and ``notes``) were last authored. It is the discount rate on the prose: a
    high number means the record reads as current but the code has moved on, so
    open the repo rather than trusting the phase string. One int per row — no
    material cost to the truncation budget that motivated the lean projection.

    ``started_at`` is when the project actually began — Rian's first mention in
    chat, else the GitHub repo date, with ``started_at_source`` saying which (or
    ``manual``). It is NOT ``created_at``, which is merely when the row was
    registered and reads 2026 for everything backfilled in March. Two short
    strings per row; ``first_seen``/``last_seen`` stay in the full record.
    """
    with db() as conn:
        rows = conn.execute(
            "SELECT id, name, slug, phase, status, platform, repo_url, site_url, machine, "
            "updated_at, started_at, started_at_source "
            "FROM projects ORDER BY updated_at DESC"
        ).fetchall()
        narrative_counts = commits_since_narrative(conn)
    projects = [row_to_dict(r) for r in rows]
    for p in projects:
        p["commits_since_narrative"] = narrative_counts.get(p["id"], 0)
    return projects


@mcp.tool()
def update_project(
    project_id: int,
    status: Optional[str] = None,
    platform: Optional[str] = None,
    site_url: Optional[str] = None,
    phase: Optional[str] = None,
    machine: Optional[str] = None,
    notes: Optional[str] = None,
    repo_url: Optional[str] = None,
    name: Optional[str] = None,
) -> dict:
    """
    Update one or more fields on a project. All fields are optional — only
    supplied fields are changed. Returns the updated project record.

    Args:
        project_id: Project id (from list_projects)
        status:     e.g. 'development', 'deployed', 'paused', 'archived', 'running'
        platform:   e.g. 'fly.io', 'railway', 'cf-pages', 'tauri'
        site_url:   Live URL for the project
        phase:      Current phase string
        machine:    Primary machine, e.g. 'daisy', 'rose', 'iris'
        notes:      Free-text notes
        repo_url:   GitHub URL
        name:       Rename the project
    """
    fields = {k: v for k, v in {
        "name": name, "phase": phase, "status": status, "notes": notes,
        "repo_url": repo_url, "site_url": site_url, "machine": machine,
        "platform": platform,
    }.items() if v is not None}
    if not fields:
        return {"error": "No fields supplied"}
    set_clause = ", ".join(f"{k} = ?" for k in fields)
    set_clause += ", updated_at = datetime('now')"
    values = list(fields.values()) + [project_id]
    with db() as conn:
        # Same guard as the HTTP path: narrative_written_at tracks when the prose
        # was authored, so it moves only on a real value change to phase/notes.
        if narrative_changed(conn, project_id, fields):
            set_clause += ", narrative_written_at = datetime('now')"
        conn.execute(
            f"UPDATE projects SET {set_clause} WHERE id = ?", values
        )
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
    if not row:
        return {"error": f"Project {project_id} not found"}
    return row_to_dict(row)


@mcp.tool()
def create_project(
    name: str,
    status: str = "development",
    phase: Optional[str] = None,
    platform: Optional[str] = None,
    repo_url: Optional[str] = None,
    site_url: Optional[str] = None,
    machine: Optional[str] = None,
    notes: Optional[str] = None,
) -> dict:
    """
    Create a new project in Rialú.

    Slug is auto-generated from name. If the slug already exists, a suffix
    is appended to ensure uniqueness. Returns the created project record.

    Args:
        name:     Project display name, e.g. 'Litir'
        status:   'development' (default), 'deployed', 'paused', 'research', 'running'
        phase:    Current phase string, e.g. 'prd', 'phase-1'
        platform: e.g. 'fly.io', 'railway', 'cf-pages', 'local'
        repo_url: GitHub URL, e.g. 'https://github.com/todd427/anseo'
        site_url: Live URL, e.g. 'https://litir.anseo.irish'
        machine:  Primary machine, e.g. 'daisy', 'rose', 'iris'
        notes:    Free-text notes
    """
    slug = _slugify(name)
    with db() as conn:
        existing = conn.execute(
            "SELECT id FROM projects WHERE slug = ?", (slug,)
        ).fetchone()
        if existing:
            slug = f"{slug}-{existing['id']}"
        # Creating with prose IS authoring it (see routers/projects.py).
        written = "datetime('now')" if (phase or notes) else "NULL"
        cur = conn.execute(
            f"""INSERT INTO projects
               (name, slug, phase, status, notes, repo_url, site_url, machine, platform, narrative_written_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, {written})""",
            (name, slug, phase, status, notes, repo_url, site_url, machine, platform),
        )
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return row_to_dict(row)


@mcp.tool()
def get_project(project_id: int) -> dict:
    """
    Fetch a single project by id. Returns the full project record.

    Args:
        project_id: Project id (from list_projects)
    """
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
    if not row:
        return {"error": f"Project {project_id} not found"}
    return row_to_dict(row)


# ── Briefs ───────────────────────────────────────────────────────────────────

@mcp.tool()
def briefs(status: str = "open", limit: int = 10) -> dict:
    """Outstanding briefs and PRDs across every registered repo, oldest first.

    Rialú scans each repo's docs/ and briefs/ for `**Status:**` lines
    (vocabulary: not-started, ready, in-progress, parked, done; anything else
    is `unknown`, never guessed). This is the read side of that scan.

    Args:
        status: "open" (default: not-started, ready, in-progress, unknown),
                "all", or one exact status value.
        limit:  rows to return, 1–50. `count_open` and `by_status` always
                describe the whole set, so "and N more" is one subtraction.

    Rows are six short fields (repo, path, title, status, age_days,
    last_commit, plus `authored` when the file states it), so the list stays
    well inside the truncation budget that motivated list_projects' lean shape.
    """
    if status not in ("open", "all", "unknown") + BRIEF_STATUSES:
        return {"error": f"unknown status filter {status!r}"}
    return list_briefs(status=status, limit=limit)


@mcp.tool()
def project_census(year: int | None = None) -> dict:
    """How many projects were started in a year, and how many are in production.

    ``started`` counts projects by their derived ``started_at`` (Rian's first
    mention in chat, else the GitHub repo creation date) — never ``created_at``,
    which is only when the project was registered here and says 2026 for every
    row backfilled when the register began in March 2026.

    ``no_start_date`` is reported separately and never folded into ``started``:
    a project Rian has not matched and GitHub cannot date is unknown, not new.
    ``in_production`` counts status in deployed/live/running/shipped.

    Args:
        year: e.g. 2026. Omit for the whole portfolio.
    """
    return run_census(year)


# ── Machines ─────────────────────────────────────────────────────────────────

@mcp.tool()
def machine_loads() -> list[dict]:
    """1-minute load average per machine, from each one's latest heartbeat.

    ``load_1m`` is a run-queue count (what ``uptime`` reports), not a percent,
    and is null where the agent is old or the platform has none — unknown, not
    zero. ``received_at`` is when that heartbeat arrived (UTC); a stale value is
    normal for Lava, which is a laptop and intermittent by design.
    """
    with db() as conn:
        rows = conn.execute(
            "SELECT machine_name, load_1m, received_at FROM machine_heartbeats "
            "ORDER BY machine_name"
        ).fetchall()
    return [
        {"machine": r["machine_name"], "load_1m": r["load_1m"],
         "received_at": r["received_at"]}
        for r in rows
    ]


# ── ASGI app ─────────────────────────────────────────────────────────────────

def get_asgi_app():
    """Return the MCP ASGI app for mounting in main.py.

    mounted_app() carries the Mount("/") path-strip fix, and supplies the
    DNS-rebinding setting this module used to build by hand: foxxe-mcp
    >=0.5.0 leaves that protection OFF by default, for exactly the reason
    the module docstring gives. rialu reached that conclusion before the
    library did — ainm's 2026-09-04 outage is what forced it in fleet-wide.

    stateless_http and the transport-security settings move here from the
    constructor: 1.x reads them off settings at construction, 2.x takes them
    as streamable_http_app() kwargs, and absorbing that split is the point.
    """
    return mounted_app(mcp, path="/mcp", stateless_http=True)
