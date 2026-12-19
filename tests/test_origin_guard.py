"""
tests/test_origin_guard.py — the origin guard on non-exempt HTTP routes.

Two doors, each of which needs its own proof:

  1. a Bearer token — Faire, the MCP client, the weekly divergence
     self-call, which posts to the Fly edge and never traverses Cloudflare;
  2. a signed Cloudflare Access JWT, presented from a Cloudflare edge
     address — a browser that has been through the Access login.

The JWT half is not decoration. A proxied DNS record with no Access
policy in front of it satisfies a peer-address check and serves the app
to the whole internet: the 2026-08-21 incident with one layer missing.
So the signature is the gate, and the peer address only says where the
request came from.

A throwaway RSA key stands in for Cloudflare's, so nothing here touches
the network.
"""

import time

import pytest

jwt = pytest.importorskip("jwt")
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.requests import Request
from starlette.responses import JSONResponse

import cf_access
import main

CF_EDGE = "104.16.0.1"        # inside Cloudflare's published ranges
NOT_CF_EDGE = "203.0.113.9"   # a normal client, straight at the origin


@pytest.fixture
def signing_key(monkeypatch):
    """Install a fake Cloudflare signing key under a known kid."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(cf_access, "_keys", {"test-kid": key.public_key()})
    monkeypatch.setattr(cf_access, "_fetched_at", time.time())
    return key


@pytest.fixture
def guard(monkeypatch):
    """The middleware, with the test-mode bypass switched off."""
    monkeypatch.setattr(main, "TEST_MODE", False)
    monkeypatch.setenv("FAIRE_WS_TOKEN", "faire-token-value")
    return main.CanonicalHostMiddleware(None)


def _token(key, **overrides):
    claims = {
        "aud": cf_access.AUD,
        "iss": cf_access.ISSUER,
        "email": "todd427@gmail.com",
        "exp": int(time.time()) + 600,
        "iat": int(time.time()) - 10,
    }
    claims.update(overrides)
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-kid"})


def _request(path="/api/projects", headers=None, peer=CF_EDGE):
    raw = [(b"host", b"rialu.ie"), (b"fly-client-ip", peer.encode())]
    for k, v in (headers or {}).items():
        raw.append((k.lower().encode(), v.encode()))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "https",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": raw,
        "client": (peer, 44321),
        "server": ("rialu.ie", 443),
    }
    return Request(scope)


async def _dispatch(guard, request):
    called = {"n": 0}

    async def call_next(_request):
        called["n"] += 1
        return JSONResponse({"ok": True})

    response = await guard.dispatch(request, call_next)
    return response, called["n"]


@pytest.mark.asyncio
async def test_direct_origin_request_refused(guard):
    """No credentials at all: this is the 2026-12-16 state of rialu.ie."""
    response, called = await _dispatch(guard, _request())
    assert response.status_code == 403
    assert called == 0


@pytest.mark.asyncio
async def test_bearer_token_allowed_without_cloudflare(guard):
    """Faire and the weekly self-call post straight to the Fly edge."""
    response, called = await _dispatch(
        guard,
        _request(headers={"authorization": "Bearer faire-token-value"},
                 peer=NOT_CF_EDGE),
    )
    assert response.status_code == 200
    assert called == 1


@pytest.mark.asyncio
async def test_wrong_bearer_token_refused(guard):
    response, called = await _dispatch(
        guard, _request(headers={"authorization": "Bearer wrong"},
                        peer=NOT_CF_EDGE),
    )
    assert response.status_code == 403
    assert called == 0


@pytest.mark.asyncio
async def test_valid_access_token_from_cloudflare_allowed(guard, signing_key):
    """The normal browser path: Access login, then the signed token."""
    response, called = await _dispatch(
        guard,
        _request(headers={cf_access.JWT_HEADER: _token(signing_key)}),
    )
    assert response.status_code == 200
    assert called == 1


@pytest.mark.asyncio
async def test_valid_access_token_from_stranger_refused(guard, signing_key):
    """A genuine token, replayed straight at the origin: refused."""
    response, called = await _dispatch(
        guard,
        _request(headers={cf_access.JWT_HEADER: _token(signing_key)},
                 peer=NOT_CF_EDGE),
    )
    assert response.status_code == 403
    assert called == 0


@pytest.mark.asyncio
async def test_forged_access_token_refused(guard):
    """The whole point: an attacker cannot mint one without Cloudflare's key."""
    attacker = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = jwt.encode(
        {"aud": cf_access.AUD, "iss": cf_access.ISSUER,
         "email": "attacker@evil.example", "exp": int(time.time()) + 600},
        attacker, algorithm="RS256", headers={"kid": "test-kid"},
    )
    response, called = await _dispatch(
        guard, _request(headers={cf_access.JWT_HEADER: forged}),
    )
    assert response.status_code == 403
    assert called == 0


@pytest.mark.asyncio
async def test_token_for_another_access_app_refused(guard, signing_key):
    """A token minted for a different app in the team must not work here."""
    response, called = await _dispatch(
        guard,
        _request(headers={cf_access.JWT_HEADER: _token(signing_key,
                                                       aud="another-app")}),
    )
    assert response.status_code == 403
    assert called == 0


@pytest.mark.asyncio
async def test_expired_access_token_refused(guard, signing_key):
    stale = _token(signing_key, exp=int(time.time()) - 60)
    response, called = await _dispatch(
        guard, _request(headers={cf_access.JWT_HEADER: stale}),
    )
    assert response.status_code == 403
    assert called == 0


@pytest.mark.asyncio
async def test_garbage_token_refused(guard):
    response, called = await _dispatch(
        guard, _request(headers={cf_access.JWT_HEADER: "not-a-jwt"}),
    )
    assert response.status_code == 403
    assert called == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("path", [
    "/api/health",
    "/version",
    "/ws/agent",
    "/mcp",
    "/.well-known/oauth-authorization-server",
])
async def test_exempt_paths_stay_open(guard, path):
    """Health, the fleet drift instrument, the sockets and MCP stay reachable."""
    response, called = await _dispatch(guard, _request(path=path, peer=NOT_CF_EDGE))
    assert response.status_code == 200
    assert called == 1


@pytest.mark.asyncio
async def test_other_hostname_still_refused(guard):
    """rialu.fly.dev may serve /mcp and /api/health, nothing else."""
    request = _request()
    request.scope["headers"] = [(b"host", b"rialu.fly.dev")]
    response, called = await _dispatch(guard, request)
    assert response.status_code == 421
    assert called == 0
