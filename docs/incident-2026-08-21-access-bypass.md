# Incident — Zero Trust bypass and unauthenticated shell exposure

**Date discovered:** 21 August 2026
**Exposure window:** ~18 Aug 2026 22:30 UTC → 21 Aug 2026 ~09:00 UTC (≈58 hours)
**Severity:** Critical — unauthenticated remote code execution as `todd` on Daisy
**Status:** Contained and fixed. Credential rotation outstanding.

---

## Summary

`rialu.ie` served the full application, its data APIs, and a **live root-capable
shell** to anyone on the public internet for roughly two and a half days.
Access was confirmed by a third party who contacted Todd directly.

Two failures had to coincide, and neither was visible from the dashboard:

1. **Cloudflare Access was not in the request path.** The DNS record was
   DNS-only (grey cloud), so traffic went straight to Fly. No policy was ever
   evaluated.
2. **The application had no authentication of its own.** Its "lockdown"
   checked the `Host` header — which the caller sets — and it trusted
   `Cf-Access-Authenticated-User-Email`, a plain header anyone can add.

Either alone would have been survivable. Together they meant Zero Trust was
decorative and nothing behind it was defended.

---

## Root cause

Fly can only issue or renew a TLS certificate for a hostname if that hostname
resolves **to Fly** at validation time. Proxying through Cloudflare hides the
origin and the validation fails. So obtaining a cert for `rialu.ie` required
un-proxying the DNS record — and nothing ever put it back.

The evidence is the certificate Fly presents on the origin:

```
subject = CN = rialu.ie
issuer  = Let's Encrypt
notBefore = Aug 18 23:56:42 2026 GMT
```

Which lines up exactly with the Cloudflare Security Insights findings:

| Time (18 Aug 2026) | Event |
|---|---|
| 22:31 | Cloudflare flags Bot Fight Mode, Security.txt on `rialu.ie` |
| 23:07 | Cloudflare flags "Exposed RDP Servers" |
| **23:56** | **Let's Encrypt issues Fly's cert for `rialu.ie`** |

Those findings were not a coincidence — they were the *consequence*.
Un-proxying made the Fly origin directly visible, so Cloudflare's own scanner
could suddenly probe it. The "Exposed RDP" finding was a false positive (Fly's
anycast edge completes a TCP handshake on **every** port, and nothing spoke
RDP), but it was a true signal wearing the wrong label: the origin had become
reachable. That signal went unread for three days.

---

## Impact

`/ws/terminal/{machine}` bridged a browser WebSocket to a PTY on the named
machine with **no authentication whatsoever**. An anonymous connection
returned a live prompt:

```
{"type": "terminal_data", "data": "[?2004h🌼 agent$ "}
```

`agent/rialu-agent.service` sets `User=todd`, so that shell was Todd's own
account, not a sandbox. Readable with one `cat`:

- `~/.ssh/id_ed25519`
- `~/.fly/config.yml` — Fly session token. Decoding it later showed a
  macaroon with a third-party caveat and a **630-second validity window**,
  i.e. a `fly auth login` session that re-discharges every ~10 minutes, not
  a standing key. It was initially assessed as a long-lived full-power
  token; that was wrong. Still worth re-establishing, but a stolen copy
  stops working in minutes.
- `~/.config/gh/hosts.yml` — GitHub PAT
- `/home/Projects/Keys/` (324K)
- 32 `.env` files under `/home/Projects`
- Taisce vault, reachable from Daisy
- Chrome's cookie store, including the live Cloudflare Access session

`sudo` required a password, so there was no free path to root. It was the
account, not the box.

Also readable unauthenticated: `/api/projects` (86 projects with notes),
`/api/machines` (hostnames, repo paths, running processes), `/api/worklog`.

**Fly logs retain only minutes, so what was actually accessed cannot be
reconstructed.** Assume everything above is compromised.

---

## Fixes (commit `6a49fe2`)

Three layers, none of which trusts an unverified header.

1. **Peer verification** — `CanonicalHostMiddleware` checks the real client
   address from `Fly-Client-IP` against Cloudflare's 22 published edge ranges.
   Not `Host`, not `Cf-*`. Unparseable addresses fail closed. A valid Bearer
   token is an accepted alternative, because the guard exists to stop
   *unauthenticated* access, not to force everything through Cloudflare —
   `scripts/divergence_selfcall.py` POSTs to the Fly edge and never traverses
   it. Without that exemption the weekly digest would have failed silently.
2. **Signed Access JWT** — `cf_access.py` verifies `Cf-Access-Jwt-Assertion`:
   `iss`, `aud` (so a token minted for another app in the team cannot be
   replayed), key selected by `kid` rather than `public_cert`, which Cloudflare
   warn breaks during rotation via stale caches.
3. **Self-authenticating terminal sockets** — `/ws/terminal` and `/ws/pane`
   require a verified Access JWT on the upgrade (which a browser cannot set and
   an origin-direct caller cannot forge) *or* the agent's HMAC handshake.

Verified against production: direct-to-origin 403; Access 401 via normal DNS;
`/mcp` and `/api/health` unaffected; no shell served to a forged JWT header.
Tests in `tests/test_cf_access.py` (10, offline, throwaway RSA key).

---

## Recurrence risk — read this before November

**Fly will attempt to renew the `rialu.ie` certificate around 16 November 2026
and it will fail**, because validation requires the record to be un-proxied.
`fly certs list` already reports `Not verified`. The failure will look like
something to fix, and the obvious fix — un-proxying the record — is exactly
what caused this incident.

Two ways to defuse it:

1. Confirm Cloudflare SSL/TLS mode is **Full**, not Full (strict), then let the
   cert lapse and `fly certs remove rialu.ie`. Cloudflare terminates TLS at the
   edge; the origin cert stops mattering and nothing ever wants the record
   un-proxied again.
2. Run a **Cloudflare Tunnel** from inside the Fly container — no public
   origin, no cert to validate, no bypass surface. Strictly better, more work.

The origin-side defences now hold independently, so a repeat un-proxying would
be an inconvenience rather than an incident.

---

## What actually happened (2026-12-16)

It recurred, and the prediction above is the reason.

`rialu.ie` served **403 `{"detail":"Direct origin access is not permitted;
use rialu.ie"}`** for every browser request. The cause was the DNS record, not
the code: `dig rialu.ie` returned `66.241.125.46` (a Fly address) and the
responses carried `server: Fly` with no `cf-ray`, so Cloudflare Access was not
in the request path at all. The origin guard was doing its job — it was the
only thing standing between the public internet and the app.

The timeline: the `rialu.ie` certificate was issued **2026-11-11** and expires
2027-02-09, so the record had to be un-proxied around 11 November for HTTP-01
validation to reach Fly. It was never re-proxied, and rialu.ie stayed dark for
five weeks.

Two corrections to the advice above, both verified on 2026-12-16:

- **Option 1 is wrong as written.** `fly certs remove rialu.ie` would break the
  site, not save it. Cloudflare connects to the origin with SNI `rialu.ie`, and
  Fly's edge serves *nothing* for a hostname it holds no certificate for — the
  TLS handshake fails outright (checked against `rian.foxxelabs.ie`, which Fly
  holds no certificate for: "no peer certificate available"). The origin
  certificate has to stay, and it has to keep renewing. Keep the record
  proxied and make renewal work through it.
- **Whether Access blocks the renewal depends on the Access app, and the
  first answer I gave here was wrong.** Access does intercept
  `/.well-known/acme-challenge/*` and answer 302 to the login — but that was
  observed on `rian.foxxelabs.ie`, not on `rialu.ie`. On `rialu.ie` the Access
  application already lets `/.well-known/*` (and the OAuth endpoints) through
  unauthenticated: the challenge path reaches Fly's edge and is answered
  there by fly-proxy, which is not the app — the reply is a 9-byte
  `Not Found` with `via: 1.1 fly.io`, where the app's own 404 is JSON. Every
  other path is still challenged (`/api/health` and `/mcp` answer 401).
  So the January renewal should succeed through the proxy, and the
  un-proxying on 2026-11-11 was not needed in the first place.

  The risk that remains is second-order: someone later narrows the
  `/.well-known/*` bypass (it is there for the MCP OAuth discovery metadata),
  the challenge gets challenged, and the renewal breaks again. The belt and
  braces is to give Fly DNS-01 so the renewal stops depending on the HTTP
  path at all — `fly certs setup rialu.ie` prints the delegation:

      CNAME _acme-challenge.rialu.ie -> rialu.ie.539wreq.flydns.net.

  It must be **DNS only** (grey cloud). A proxied CNAME is flattened: the
  CNAME disappears from the public answer and the name resolves to
  Cloudflare edge IPs instead, so a validator chasing the delegation never
  reaches the TXT record. Measured in `foxxelabs.ie` on 2026-12-19 by
  creating both forms of the same record and reading them back: DNS-only
  returned the CNAME intact, proxied returned no CNAME and two edge
  addresses. The three `_acme-challenge` records already in that zone
  (`lorg`, `sruth`, `suim`) are all proxied, so those delegations are not
  doing what they look like they do.

The options that actually defuse it, both needing a Cloudflare-side change:

1. **Delegate `_acme-challenge.rialu.ie` to Fly** for DNS-01 validation,
   DNS only. Independent of Access and of the HTTP path entirely — this is
   the one taken on 2026-12-19.
2. **Bypass Access for `/.well-known/acme-challenge/*`** on the `rialu.ie`
   Access application. One rule; Fly's edge answers the challenge and the
   record can stay proxied forever. On `rialu.ie` this is already in effect
   in practice — its Access application lets `/.well-known/*` through — so it
   is the fallback for anyone who would rather not add the DNS record.

Until then, note the date: `fly certs check rialu.ie` says the certificate
expires **in one month** (2027-02-09) and renews around mid-January 2027.
If that renewal ever does fail, the fix that will look obvious — un-proxy the
record — is the one that caused this.

Meanwhile the origin-side defence was strengthened (2026-12-16): HTTP routes
now require a **verified Cloudflare Access token**, not merely a Cloudflare edge
peer address. A proxied record with no Access policy in front of it satisfies a
peer check and would serve the app to the internet; the signed token does not.
See `tests/test_origin_guard.py`.

---

## Outstanding

- [x] **`FLY_API_TOKEN` rotated** (22 Aug). Replaced with a **read-only** org
      token expiring Aug 2027 — `poller.py` only ever reads, so the previous
      full-power token was over-privileged. Note: the first rotation attempt
      used an unguarded `$(...)`; `fly tokens create org` failed for want of an
      org slug, and the empty result blanked the secret and broke Fly polling
      for a few minutes. Guard command substitutions that feed a secret.
- [x] **Agents updated** (22 Aug) — Daisy, Iris and Lily pulled and restarted;
      all three now report per-die telemetry. Lava is Todd's laptop and picks
      it up whenever it next reconnects.
- [ ] **Remaining credential rotation.** The Fly *session* token via
      `fly auth login` + revoke at fly.io/user/personal_access_tokens (logging
      out does not revoke server-side). Then `RIALU_AGENT_KEY` — now one of the
      two credentials guarding the terminal socket, so it must change on every
      machine *and* in Fly secrets together — then GitHub PAT, SSH key,
      `/home/Projects/Keys/`, the 32 `.env` files.
- [ ] Two Fly tokens with **Expires: Never** (`Org deploy token`, which has no
      identified consumer, and `flyer-foxxelabs-org-20260402`, in active use by
      `fly-mcp-foxxelabs` — replace before revoking). Hygiene, not incident.
- [ ] Cloudflare Audit Log (Manage Account → Audit Log, `rialu.ie` zone, 18 Aug
      22:00–23:00) to name the exact action. Not required for remediation.

---

## Invariants worth keeping

- **"It's behind Access" is not a property the origin can assume — it must be
  one the origin can check.** A proxy in front is a control you do not own.
- **A publicly-addressable origin makes Zero Trust advisory.** The Fly IPs are
  permanently public: they were in DNS, in Cloudflare's scan data, and in every
  passive-DNS database.
- **Never gate on `Host` or any `Cf-*` header.** Both are attacker-controlled
  on a direct connection. Verify the peer, or verify a signature.
- **Any route that hands out a shell authenticates itself, always.**
- A security scanner finding on the *wrong* port can still be a true signal
  about the *right* problem. "Exposed RDP" meant "your origin is exposed."
