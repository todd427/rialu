"""
tests/cost_prep — RIALU-COST-001-PREP (G0/G0a) frozen synthetic fixtures,
safe non-network replay harness, green baseline reproduction/compatibility
tests, and separated red desired-invariant suite.

How to run:
  1. Full green regression suite (includes baseline defect reproductions,
     frozen fixture checks, and legacy consumer compatibility):
       RIALU_TEST=1 python -m pytest tests/ -q

  2. Red desired-invariant suite (NOT auto-collected by pytest tests/;
     every test asserts a target post-fix invariant for DEF-COST-01..08
     and DEF-DB-01 and is expected to FAIL RED against unmodified baseline):
       RIALU_TEST=1 python -m pytest tests/cost_prep/desired_invariants_red.py -v
"""
