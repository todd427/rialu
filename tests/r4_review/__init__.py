"""RIALU-000-R4-REVIEW — Fresh independent non-author adversarial verification package.

Scope: offline model only (synthetic identities, fake time, disposable local storage).
No live hosts, real credentials, network calls, or authority source modifications.

Modules:
- `test_r4_independent_verification.py`: Auto-collected GREEN independent controls
  and 400 non-vacuous alternated barrier-synchronised race rounds beyond the author
  suite (passes cleanly under raw unfiltered `pytest tests/`).
- `red_findings_r4_review.py`: Explicitly-invoked frozen RED defect probes
  empirically demonstrating open findings `REV-R4-01`..`REV-R4-05` on pinned R4
  implementation `0011885f133f88ad328e459ddd9ed1546adce276`. Intentionally named
  without a `test_` prefix so default `pytest tests/` remains clean while explicit
  invocation (`pytest tests/r4_review/red_findings_r4_review.py -v`) reproduces
  every open finding deterministically.
"""
