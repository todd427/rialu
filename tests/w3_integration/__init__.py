"""Independent safe provisional integration checks for RIALU-W3-INTEGRATION-001.

Scope:
- Exercises cross-track boundaries across pinned Wave 3 tips
  (RIALU-000-R2 @ 0c86a922, RIALU-001 @ 4ab4a5c4, RIALU-COST-001-PREP @ 90a902ca)
  strictly offline on disposable SQLite databases and mock HTTP transports.
- Zero modifications to existing tests or source modules.
- Passing checks live in `test_w3_provisional_integration.py` (counted separately
  from the 554-test merged Wave 3 union).
- Known-defect confirmation probes live in `known_defect_probes_red.py` and are
  explicitly excluded from default pytest collection.
"""
