# RIALU-C005-R1 — Internal Beta Install, Upgrade, Rollback, Recovery & Support Runbook (G2)

**Brief:** [briefs/RIALU-C005-R1.md](../../../briefs/RIALU-C005-R1.md)  
**Scope:** Local-first, single-organisation internal beta candidate procedures (**G2 Preparation Only — G3 Execution HELD; External Distribution BLOCKED**).  
**Date:** 2026-12-24  
**Disposable DB Dry-Run Harness:** [disposable_db_rehearsal.py](../../../tests/commercial/c005_r1/harness/disposable_db_rehearsal.py)

> **Operational Safety Notice:** All procedures in this runbook use synthetic paths (`/srv/syn-rialu`, `/srv/syn-workspaces/org-syn-001`), synthetic identities (`org-syn-001`, `worker-syn-gpu-01`), and disposable storage. **Do NOT execute against production hosts, live databases, or external customer environments.** Packaging format (`OD-A4`: Python wheel + customer-built container vs vendor-built container) remains provisional pending `RIALU-C004-R1` and owner/counsel decisions (`BLK-IP-07`, `BLK-IP-09`).

---

## 1. Reproducible Clean Install & First-Run Bootstrap Procedure

### 1.1 Pre-Install Checklist (Isolated G3 Candidate Host)
1. Confirm explicit owner G3 release record pinning exact candidate SHAs (`rialu`, `timire`, `foxxe-mcp`) and SHA-256 checksums of all install artifacts.
2. Verify isolated disposable host/worktree with **no** live credentials, production endpoints, or shared live SQLite files.
3. Verify prerequisites: Python `3.11`/`3.12`, SQLite `>= 3.40`, local-only asset bundle verified (`0` external CDN URLs), and dedicated non-root service user (`rialu-svc`).
4. Prepare isolated environment file (mode `0600`, never committed to Git) supplying:
   - `RIALU_DB=/srv/syn-rialu/data/rialu.db`
   - `RIALU_SIGNING_KEY_PATH=/srv/syn-rialu/keys/verifier-ed25519.key`
   - `RIALU_POLICY_PATH=/srv/syn-rialu/config/policy-v2.json` (must validate against `RIALU-000-R1` schema: `60s`/`30s`/`900s`/`72h`/`€0`)
   - `RIALU_PUBLIC_SURFACE_MODE=view_and_propose_only` (zero execution/PTY/kill routes)
   - `RIALU_PRIVATE_SURFACE_BIND=127.0.0.1:18443` (or private enrolled network interface only)

### 1.2 Clean Install & Fail-Closed Startup Verification
1. Install pinned package into an isolated virtual environment (or build local container from pinned clean-room `Dockerfile` — zero hardcoded personal paths/domains):
   ```bash
   python3 -m venv /srv/syn-rialu/venv
   /srv/syn-rialu/venv/bin/pip install --no-deps --require-hashes -r requirements-locked.txt
   ```
2. **Fail-Closed Negative Check (Mandatory):** Attempt startup with `RIALU_SIGNING_KEY_PATH` unset, then with unwritable DB path, then with invalid policy schema. Service MUST exit non-zero with plain-language diagnostic code (`MISSING_SIGNING_KEY`, `STORAGE_NOT_WRITABLE`, `INVALID_POLICY_CONTRACT`) and NEVER expose an unauthenticated admin surface.
3. **Bootstrap Ceremony (`J1`):**
   - Step 1: Initialise `org-syn-001` root record and schema (`PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;`).
   - Step 2: Enrol Primary Owner Device (`dev-syn-primary`, Ed25519).
   - Step 3: Enrol Recovery Owner Device (`dev-syn-recovery`, Ed25519) and verify offline recovery kit checksum (displayed once, never logged). If skipped during trial, verify persistent non-dismissible `SINGLE_DEVICE_RECOVERY_RISK_ADVISORY` banner.
   - Step 4: Enrol initial worker (`worker-syn-gpu-01`) with least-privilege scoped credentials (`heartbeat` vs `execute_verified_claim`) and explicit workspace root allowlist (`/srv/syn-workspaces/org-syn-001`).
   - Step 5: Select initial UI palette (`Dark`, `Light`, `Paper`, `Contrast`, or `System`) and verify `Overview` empty state and coverage indicators.
4. **Interrupted Ceremony Drill:** Reload/terminate browser after Step 2; re-opening MUST resume cleanly at Step 3 (offering `Resume setup` or `Reset uninitialised state`) without losing Step 1–2 commits or exposing an unauthenticated control route.

---

## 2. Reproducible Upgrade, Migration Dry-Run & Rollback Procedure

### 2.1 Pre-Upgrade Online WAL Backup & Freeze
1. Pause new Timire dispatches (`suspend_dispatch`) and confirm no ambiguous in-flight acknowledgements (`RECONCILIATION_REQUIRED` count `== 0`).
2. Take an online SQLite WAL backup using `sqlite3.Connection.backup()` (never raw `cp` of an active WAL file without checkpointing) and record its SHA-256 checksum:
   ```bash
   python3 -c "
   import hashlib, sqlite3
   src = sqlite3.connect('/srv/syn-rialu/data/rialu.db')
   dst = sqlite3.connect('/srv/syn-rialu/backups/pre-upgrade.db')
   src.backup(dst); dst.close(); src.close()
   print(hashlib.sha256(open('/srv/syn-rialu/backups/pre-upgrade.db','rb').read()).hexdigest())
   " > /srv/syn-rialu/backups/pre-upgrade.db.sha256
   ```
3. Record pre-upgrade row reconciliation totals (`projects`, `decisions`, `briefs`, `runs`, `consumed_grants`, `audit_receipts`).

### 2.2 Disposable Clone Migration Dry-Run & Idempotency Check
1. Clone `pre-upgrade.db` to a disposable temp directory (`/tmp/rialu-mig-dryrun/clone.db`).
2. Run additive v2 migrations **twice** against the disposable clone:
   - Verify Pass 1 reconciliation totals preserve 100% of v1 rows with zero silently dropped records.
   - Verify Pass 2 produces **zero duplicate facts** and identical row counts.
   - Verify `PRAGMA integrity_check` returns `ok` and `audit_receipts` hash chain verifies cleanly.
3. Apply the verified upgrade to the target candidate only after the disposable dry-run passes.

### 2.3 Deterministic Rollback Procedure
Trigger rollback immediately if migration reconciliation mismatches, `PRAGMA integrity_check` fails, hash-chain verification fails, or smoke health checks fail:
1. Stop candidate services (`private_control`, `hosted_public`, `timire`).
2. Verify `pre-upgrade.db` against `pre-upgrade.db.sha256` (fail closed if checksum mismatches).
3. Restore `pre-upgrade.db` to the target DB path via `sqlite3.Connection.backup()` into a clean file (removing stale `-wal` and `-shm` sidecars of the failed upgrade).
4. Re-pin previous release virtualenv/image digest and restart services in `VIEWING` / dispatch-suspended mode.
5. Verify pre-upgrade row counts, v1/prior queries, intact audit receipts, and consumed-grant replay denial before resuming dispatch via explicit owner approval.

**G2 Dry-Run Status:** Verified on disposable SQLite WAL databases in [disposable_db_rehearsal.py](../../../tests/commercial/c005_r1/harness/disposable_db_rehearsal.py) (`test_migration_idempotency_rollback_backup_restore_and_replay_denial` — `DISPOSABLE_DB_PASS`). Integrated v2 `RIALU-009` runtime migration remains `NOT_RUN` (G3 HELD).

---

## 3. Disposable Backup, Proved Restore & Audit/Replay Verification

1. **Automated Online WAL Backup:** Schedule online `sqlite3.Connection.backup()` + SHA-256 manifest generation into an off-host/isolated backup path. Track `last_backup_utc` **separately** from `last_proved_restore_utc` (`P10` — never display an untested backup as a proved restore).
2. **Proved Restore Drill (Mandatory before G3 sign-off and periodically in operation):**
   - Verify backup SHA-256 against manifest (negative drill: mutated checksum MUST fail with `BACKUP_CHECKSUM_MISMATCH`).
   - Restore into a fresh disposable SQLite file.
   - Run `PRAGMA integrity_check` (`ok`), verify schema version, and compare reconciliation totals.
   - Walk every row of `audit_receipts` in `seq` order recomputing SHA-256(`seq`, `receipt_id`, `ts_utc`, `actor_id`, `action`, `decision`, `reason`, `prev_hash`) (negative drill: altered row MUST fail with `AUDIT_HASH_CHAIN_BROKEN` and exact `divergent_receipt_id`).
   - Verify post-restore replay denial: presenting any `grant_id` in `consumed_grants` MUST fail closed (`REPLAY_DENIED_GRANT_ALREADY_CONSUMED`).
   - Verify hard purge of project artifacts (`DELETE` project artifacts while appending a purge receipt) keeps the redacted audit receipt hash chain 100% intact.

---

## 4. Privacy-Safe Logs, Diagnostic Bundles & Support Boundaries

### 4.1 Mandatory Log & Export Redaction Policy
- **Never logged or exported in general telemetry/diagnostics:** credentials, bearer/OAuth tokens, API keys, Ed25519 private keys, recovery kit secrets, raw LLM prompts, raw terminal transcripts, environment variable dumps, real private hostnames/IPs outside local customer custody.
- All structured log/export records pass through allowlist redaction (`redact_record` in `fakes.py` for G2 rehearsal; shared `RIALU-007`/`REM-07` in G3).
- Before sharing any diagnostic bundle for support, the operator previews the redacted archive locally; vendor never pulls logs remotely and holds zero customer keys or remote backdoor access.

### 4.2 Provisional Support Boundaries (`[COMMERCIAL_HYPOTHESIS]`)
- Local-first single-org internal beta support operates via reproducible runbooks, customer-reviewed redacted diagnostic bundles, and asynchronous issue triage.
- **No external customer support, SLA commitment, or hosted incident response** is active during `C005-R1`.

---

## 5. SBOM, Third-Party Notices & Clean-Room Packaging Checklist (`BLK-IP-07` / `BLK-IP-09`)

Required before G3 internal candidate freeze (and subject to Irish IP counsel review before any external distribution):

| Artifact | Required Format / Rule | Current G2 Status |
| --- | --- | :---: |
| Python & JS SBOM | CycloneDX JSON (`>= 1.5`) and SPDX JSON (`2.3`) generated from exact locked virtualenv + locally bundled UI assets | `CHECKLIST_READY` / `G3_GENERATION_NOT_RUN` |
| `THIRD_PARTY_NOTICES` | Complete licence texts & copyright notices for all bundled Python (`requirements.txt`, `agent/requirements.txt`) and locally bundled JS/CSS libraries | `CHECKLIST_READY` / `G3_GENERATION_NOT_RUN` |
| Zero External CDN Audit | Automated verification that `0` requests leave `BASE_URL` (`playwright_hci_ux_spec.mjs`) and `0` CDN URLs remain in `static/` (v1 currently has `4` CDN tags across `3` packages) | `BASELINE_GAP_CONFIRMED` (`RIALU-006`) |
| Retired Brand & Hygiene Scrub | Zero residual `Faire` commercial branding (`BLK-IP-06`) and zero personal paths/domains/emails (`BLK-IP-08`) in installer/templates/fixtures | `FIXTURES_CLEAN` / `V1_AGENT_TEMPLATES_PENDING_REM09` |
| Conditional GPL Container Source Offer | Triggered ONLY if `OD-A4` selects vendor-published container images (`BLK-IP-09`); avoided if Candidate A (Python wheel + customer-built container) is chosen | `CONDITIONAL_ON_OD_A4` |

---

## 6. Incident Response & Emergency Recovery Checklist (`J7`)

| Incident Scenario | Immediate Containment Action | Expected Honest System Behaviour | Mandatory Recovery Gate |
| --- | --- | --- | --- |
| **Compound Outage (`hosted_public` + `scheduler` down)** | From any enrolled owner device (`dev-syn-primary` or `dev-syn-recovery`) over `worker_direct_emergency` (verified at `320px` viewport), issue `stop` / `hold_worker` / `lockdown` | Reports exact per-target state (`ACKNOWLEDGED` vs `UNREACHABLE`); never reports unreachable worker as acknowledged; `EMERGENCY` banner shown with word + icon + surface token | Separate fresh approvals for `release_lockdown` and each `resume_worker`; pre-emergency grants stay invalidated |
| **Lost / Compromised Owner Device** | From recovery device (`dev-syn-recovery`), issue `revoke(dev-syn-primary)` | Persisted revocation survives restarts; `30s` propagation target, `60s` hard authority-age fail-closed ceiling; revoked device denied all actions | Enrol replacement recovery device to clear `SINGLE_DEVICE_RECOVERY_RISK_ADVISORY` |
| **Worker Disconnect & Reconnect After Missed Lockdown** | Do not manually kill healthy jobs on transient disconnect unless local safety interlock fires | Running job preserved on ordinary disconnect; on reconnect after missed lockdown (even if fleet lockdown lifted), worker enters `SELF_QUARANTINED_RECONCILIATION_REQUIRED` and refuses new dispatches | Explicit owner reconciliation + worker-scoped `resume_worker` |
| **Ambiguous Dispatch Acknowledgement** | Do not retry dispatch blindly | Job enters `RECONCILIATION_REQUIRED`; reservations held; zero automatic replay | Operator inspects worker state, reconciles receipt, then explicitly issues new attempt if needed |
| **Degraded Audit Persistence (`AUDIT_WRITE_FAILED`)** | Investigate local storage/permissions immediately | All authority-increasing actions fail closed; local emergency restrictions still take effect with `DEGRADED_PERSISTENCE` banner | Restore writable storage, reconcile degraded period receipts, confirm hash chain before reopening dispatch |
| **Corrupted Backup or Broken Receipt Hash Chain** | Quarantine fleet immediately; preserve forensic copy outside Git | Restore verification fails closed reporting exact `BACKUP_CHECKSUM_MISMATCH` or `divergent_receipt_id` | Owner incident review & verified clean backup restore before returning to service |
