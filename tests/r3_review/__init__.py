"""Independent non-author security review test suites for RIALU-000-R3 (contract 2.3.0).

Provenance & Invocation Guide:
- Target implementation pinned at `49bcb789bd7aebc01d9d223e2d8db92dda408eaa`
  (tree `b6732ac46176db3ab556379802668eb85d623ddc`, report tip `7ba809a964848c3a7efed189ff620bdffa896921`).
- Historical `tests/r2_review/` files are preserved strictly byte-for-byte unmodified.
- `test_r3_independent_verification.py` (auto-collected by `pytest tests/`):
  Fresh independent synthetic verification controls and 600 non-vacuous
  barrier-synchronised race rounds with verified dual-winner eligibility.
- `compat_r2_historical_r3.py` (explicit invocation only):
  Minimal R3 compatibility re-runs of the 5 frozen R2 red fixtures and 3 R2
  independent controls with 100% original assertion parity and explicit provenance.
    TZ=UTC RIALU_TEST=1 python -m pytest tests/r3_review/compat_r2_historical_r3.py -v
- `red_findings_r3_review.py` (explicit invocation only; intentionally NOT `test_*.py`):
  Frozen RED adversarial defect probes reproducing newly discovered R3 findings
  (`REV-R3-01`, `REV-R3-03`, `REV-R3-04`, `REV-R3-05`) on `49bcb789`.
    TZ=UTC RIALU_TEST=1 python -m pytest tests/r3_review/red_findings_r3_review.py -v
"""
