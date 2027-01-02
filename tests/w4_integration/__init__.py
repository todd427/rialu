"""Synthetic qualification checks for RIALU-W4-INTEGRATION-001.

Counted separately from the 577-test merged Wave 4 regression baseline.
Strictly offline, CPU-only, disposable SQLite fixtures, synthetic identities.
Verifies corrected opt-in migration activation, rollback, route/MCP isolation,
non-privileged RIALU-002/005 persistence readiness boundaries, and truthful
preservation of remaining holds (001-R2 alias ambiguity, unaccepted R2/R3).
"""
