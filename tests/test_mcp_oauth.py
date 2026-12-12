"""tests/test_mcp_oauth.py — OAuth 2.1 + Owner Consent Gate + CanonicalHost tests.

Covers the mounted MCP app inside Rialú's FastAPI parent:
  - RFC 8414 metadata (CIMD, private_key_jwt, RFC 9207 iss) + RFC 9728 PRM
  - Mandatory TOTP owner consent gate (never auto-approves; CSP omits form-action)
  - Full DCR -> /authorize -> /oauth/consent/verify -> /token -> /mcp flow
  - RIALU_MCP_STATIC_TOKEN preservation for first-party callers (Duel / CLI)
  - SQLite persistence across provider reload
  - CanonicalHostMiddleware exempts /oauth/* on rialu.fly.dev while still
    blocking /api/projects and / with 421
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from foxxe_mcp import (
    TotpAuthenticator,
    generate_totp_secret,
    mounted_app,
    totp_code_at,
)
from starlette.routing import Mount

import main as rialu_main
import mcp_server
from db import init_db
from mcp_server import RialuOAuthProvider


def _pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def _extract_csrf(html_body: str) -> str:
    m = re.search(r'name="csrf"\s+value="([^"]+)"', html_body)
    assert m is not None, f"CSRF token not found in consent HTML: {html_body[:300]}"
    return m.group(1)


def _mcp_post(client: TestClient, token: str, method: str, params: dict | None = None) -> dict:
    payload: dict = {"jsonrpc": "2.0", "id": "1", "method": method}
    if params is not None:
        payload["params"] = params
    r = client.post(
        "/mcp",
        json=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {token}",
        },
    )
    assert r.status_code == 200, f"MCP {method} failed: {r.status_code} {r.text}"
    lines = []
    for line in r.text.strip().splitlines():
        line = line.strip()
        if line.startswith("data: "):
            line = line[6:]
        if line.startswith("{"):
            lines.append(line)
    return json.loads(lines[-1] if lines else r.text)


@pytest.fixture()
def totp_secret() -> str:
    return generate_totp_secret()


@pytest.fixture()
def oauth_env(tmp_path, totp_secret, monkeypatch):
    """Mount a fresh RialuOAuthProvider with isolated SQLite DB onto main.app."""
    init_db()
    db_file = str(tmp_path / "oauth.db")
    provider = RialuOAuthProvider(
        issuer_url="https://rialu.fly.dev",
        resource_url="https://rialu.fly.dev/mcp",
        state_file=db_file,
        owner_auth=TotpAuthenticator(totp_secret, owner_id="todd"),
        static_token="rialu-static-secret",
    )

    orig_provider = mcp_server._oauth_provider
    orig_mcp_provider = mcp_server.mcp._auth_server_provider
    orig_auth = mcp_server.mcp.settings.auth
    orig_routes = list(rialu_main.app.router.routes)

    mcp_server._oauth_provider = provider
    mcp_server.mcp._auth_server_provider = provider
    mcp_server.mcp.settings.auth = provider.auth_settings()
    if mcp_server.mcp._token_verifier:
        mcp_server.mcp._token_verifier.provider = provider
    mcp_server.mcp._session_manager = None

    # Replace the trailing Mount("/") with the fresh mounted MCP app
    rialu_main.app.router.routes[:] = [
        r for r in orig_routes if not (isinstance(r, Mount) and r.path == "")
    ]
    rialu_main.app.router.routes.append(
        Mount("/", app=mounted_app(mcp_server.mcp, path="/mcp", stateless_http=True))
    )

    try:
        with TestClient(rialu_main.app, base_url="https://rialu.fly.dev") as client:
            yield client, provider, totp_secret, db_file
    finally:
        mcp_server._oauth_provider = orig_provider
        mcp_server.mcp._auth_server_provider = orig_mcp_provider
        mcp_server.mcp.settings.auth = orig_auth
        if mcp_server.mcp._token_verifier:
            mcp_server.mcp._token_verifier.provider = orig_provider
        mcp_server.mcp._session_manager = None
        rialu_main.app.router.routes[:] = orig_routes


def test_discovery_metadata(oauth_env):
    client, _provider, _secret, _db = oauth_env

    r = client.get("/.well-known/oauth-authorization-server")
    assert r.status_code == 200
    meta = r.json()
    assert meta["issuer"] == "https://rialu.fly.dev"
    assert meta["client_id_metadata_document_supported"] is True
    assert meta["authorization_response_iss_parameter_supported"] is True
    assert "private_key_jwt" in meta["token_endpoint_auth_methods_supported"]
    assert "none" in meta["token_endpoint_auth_methods_supported"]

    for path in (
        "/.well-known/oauth-protected-resource",
        "/.well-known/oauth-protected-resource/mcp",
    ):
        prm = client.get(path)
        assert prm.status_code == 200
        assert prm.json()["resource"] == "https://rialu.fly.dev/mcp"


def test_full_oauth_totp_flow_and_mcp_call(oauth_env):
    client, _provider, secret, db_file = oauth_env
    mcp_server.create_project(name="Test Project", status="live")

    # 1. Unauthenticated /mcp rejected
    r_unauth = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": "1", "method": "initialize", "params": {}},
        headers={"Accept": "application/json, text/event-stream"},
    )
    assert r_unauth.status_code == 401

    # 2. DCR
    reg = client.post(
        "/register",
        json={
            "client_name": "rialu-e2e",
            "redirect_uris": ["https://claude.ai/oauth/callback"],
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "client_secret_post",
            "scope": "mcp",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.json()

    # 3. /authorize redirects to /oauth/consent (never auto-approves)
    verifier, challenge = _pkce_pair()
    authz = client.get(
        "/authorize",
        params={
            "response_type": "code",
            "client_id": reg_data["client_id"],
            "redirect_uri": "https://claude.ai/oauth/callback",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "scope": "mcp",
            "state": "st-1",
        },
        follow_redirects=False,
    )
    assert authz.status_code == 302
    consent_loc = authz.headers["location"]
    assert "/oauth/consent?" in consent_loc

    # 4. Consent page omits form-action in CSP
    page = client.get(consent_loc)
    assert page.status_code == 200
    assert "form-action" not in page.headers.get("content-security-policy", "")
    req_id = parse_qs(urlparse(consent_loc).query)["req"][0]
    csrf = _extract_csrf(page.text)

    # 5. Wrong TOTP rejected
    bad = client.post(
        "/oauth/consent/verify",
        data={
            "req": req_id,
            "csrf": csrf,
            "action": "approve",
            "method": "totp",
            "code": "000000",
        },
        follow_redirects=False,
    )
    assert bad.status_code == 200
    assert "invalid or expired" in bad.text.lower()

    # 6. Valid TOTP returns 303 with code, state, and RFC 9207 iss
    good = client.post(
        "/oauth/consent/verify",
        data={
            "req": req_id,
            "csrf": csrf,
            "action": "approve",
            "method": "totp",
            "code": totp_code_at(secret),
        },
        follow_redirects=False,
    )
    assert good.status_code == 303
    qs = parse_qs(urlparse(good.headers["location"]).query)
    assert qs["state"][0] == "st-1"
    assert qs["iss"][0] == "https://rialu.fly.dev"
    code = qs["code"][0]

    # 7. Token exchange
    tok = client.post(
        "/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": "https://claude.ai/oauth/callback",
            "client_id": reg_data["client_id"],
            "client_secret": reg_data["client_secret"],
            "code_verifier": verifier,
        },
    )
    assert tok.status_code == 200
    tokens = tok.json()
    access = tokens["access_token"]

    # 8. Authenticated MCP initialize + tools/list + list_projects
    init_res = _mcp_post(
        client,
        access,
        "initialize",
        {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "rialu-e2e", "version": "1.0"},
        },
    )
    assert "result" in init_res

    tools_res = _mcp_post(client, access, "tools/list")
    names = [t["name"] for t in tools_res["result"]["tools"]]
    assert "list_projects" in names

    call_res = _mcp_post(
        client,
        access,
        "tools/call",
        {"name": "list_projects", "arguments": {}},
    )
    assert "Test Project" in json.dumps(call_res)

    # 9. SQLite persistence survives reload
    reloaded = RialuOAuthProvider(
        issuer_url="https://rialu.fly.dev",
        resource_url="https://rialu.fly.dev/mcp",
        state_file=db_file,
        owner_auth=TotpAuthenticator(secret, owner_id="todd"),
    )
    import asyncio
    loaded = asyncio.run(reloaded.load_access_token(access))
    assert loaded is not None
    assert loaded.client_id == reg_data["client_id"]


def test_static_bearer_token_preserved(oauth_env):
    client, _provider, _secret, _db = oauth_env
    res = _mcp_post(
        client,
        "rialu-static-secret",
        "initialize",
        {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "duel", "version": "1.0"},
        },
    )
    assert "result" in res


def test_canonical_host_allows_oauth_consent_and_blocks_api(oauth_env, monkeypatch):
    """CanonicalHostMiddleware must allow /oauth/* on rialu.fly.dev while still 421ing /api/*."""
    client, _provider, _secret, _db = oauth_env
    monkeypatch.setattr(rialu_main, "TEST_MODE", False)

    # /oauth/consent reaches the OAuth handler (400 missing req, NOT 421)
    r_consent = client.get("/oauth/consent", headers={"Host": "rialu.fly.dev"})
    assert r_consent.status_code == 400
    assert "Use rialu.ie" not in r_consent.text

    # /version still exempt
    r_ver = client.get("/version", headers={"Host": "rialu.fly.dev"})
    assert r_ver.status_code == 200

    # /api/projects and / STILL blocked with 421
    r_api = client.get("/api/projects", headers={"Host": "rialu.fly.dev"})
    assert r_api.status_code == 421
    r_root = client.get("/", headers={"Host": "rialu.fly.dev"})
    assert r_root.status_code == 421
