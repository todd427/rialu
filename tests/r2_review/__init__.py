"""Independent non-author security review test suite for RIALU-000-R2 (G2/G3).

Layout:
- `test_r2_independent_verification.py`: auto-collected green independent
  adversarial verification tests across SEC-R1-01..18 (malformed inputs,
  role/scope isolation, freshness/revocation, file-backed restart, cumulative
  budget persistence, and bounded barrier-synchronised races).
- `red_findings_r2_review.py`: intentionally NOT named `test_*.py` so
  unfiltered `pytest tests/` does not weaken or suppress collection; invoke
  explicitly to observe frozen RED findings (`REV-R2-01`..`REV-R2-08`) against
  R2 pinned implementation `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e`:
      RIALU_TEST=1 python -m pytest tests/r2_review/red_findings_r2_review.py -v
"""
