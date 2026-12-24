# RIALU-PROD-001 — Development Productivity and Human Intervention Benchmark
**Status:** ready
**Authored:** 2026-12-24
**Priority:** P0 measurement / commercial evidence
**Programme:** Rialú 2.0
**Execution:** Protocol and harness preparation ready; integrated comparative trials held until prerequisites and explicit owner approval.
**Suggested host:** Iris, CPU-only, subject to Timire placement and owner approval.

## 1. Purpose and hypotheses
Measure incremental productivity from Rialú 2.0 against the existing AI-assisted workflow, not against an imaginary manual-development baseline. Separate orchestration overhead, total human effort, elapsed time, cost, quality and accepted output. Business-planning hypotheses (not established results): 60–75% reduction in orchestration time, 50–100% increase in overall accepted-deliverable productivity, approximately 3x orchestration capacity. No revenue uplift or FTE displacement claim follows automatically. Preserve null and negative results.

## 2. Prerequisites and authority
Read docs/rialu-prd-v2.md and applicable briefs, especially RIALU-000 and RIALU-010. Record exact commits and implemented capabilities for each arm. Preparation may proceed with isolated synthetic fixtures; full D trials require owner acceptance of the applicable private authority boundary and integrated engineering acceptance of the capabilities exercised (RIALU-010 or explicitly accepted equivalent). Do not simulate unavailable v2 functionality and label it as measured productivity. Do not start real jobs, contact production control endpoints, or use live private records. Use disposable isolated worktrees, databases, test identities and local fixtures. Real agent execution or metered provider calls require separate explicit approval with budget and scoped permissions. No changes to ongoing research runs, other repos, production, or main. Follow the common execution contract in the v2 PRD.

## 3. Experimental arms
| Arm | Configuration |
|---|---|
| A | Coding agent alone, normal repository access and task specification |
| B | A plus Mnemos-style recall and Git-MCP tooling |
| C | Current v1 Rialú workflow with B tools and current approved session management |
| D | Integrated v2 workflow with equivalent agent, context access and acceptance criteria |
Primary contrast D vs C. Secondary B vs A and C vs B; D vs A descriptive. Pin provider/model/version, agent settings, context budgets, resource limits and comparable fixtures. If provider drift cannot be controlled, block or report a separate exploratory cohort. Do not double count benefits from existing tooling.

## 4. Design and custody
Construct at least 24 independent matched task families spanning small feature, defect repair, integration, recovery/interruption, test/evaluation and handoff. Each family has four equivalent but distinct variants, matched on complexity, expected outputs and blinded acceptance rubric. Use synthetic/public-safe repositories and seeded context; avoid leakage across arms. Counterbalance arm order with balanced Latin squares, randomise variant assignment using a frozen seed, isolate state, record operator experience and fatigue, prohibit access to other arms' solutions. Pilot on separate families, estimate variance, freeze sample size/power or precision justification and time limits before primary execution. Target at least 24 families x four arms (96 attempts), subject to budget approval; if infeasible, report pilot only, no confirmatory claim. Include a separate sealed confirmation cohort of at least 8 families if custody and budget permit; no tuning after primary, disclose if independent custody unavailable. Human operators must actually perform human workflow steps; scripted proxies are harness tests only. Founder-only results cannot generalise to other teams. Recruit additional consenting operators only with explicit approval and appropriate privacy/ethics review; no covert monitoring.

## 5. Measurement
Instrument event IDs, monotonic durations, active human time (including review, rework, recovery, setup and handoff), blocked/waiting time, elapsed wall time, agent execution time, accepted deliverables, failed/cancelled/timeouts, intervention count, defects, rework, context recovery, provider usage/cost and host utilisation. Separate shared setup/training and ongoing maintenance overhead; report amortisation sensitivity. Define active-time start/stop and overlapping work accounting; do not sum overlapping human intervals. Cross-check telemetry against operator diary and sampled observations. Measure cognitive workload via optional consented self-report, not inferred psychological state. Record uncertainty, missingness and provenance. Distinguish machine concurrency from human concurrency; test concurrency separately with matched workload batches and fixed resource/approval budgets. No automatic dispatch without valid independent approval.

## 6. Endpoints and analysis
Primary endpoint: accepted deliverables per active human hour, computed as aggregate accepted counts / total active hours including failed attempts. Primary contrast D/C ratio with matched-family bootstrap confidence interval (95%, frozen resampling seed); report absolute rates and counts. Secondary: orchestration minutes per attempt and per accepted deliverable, elapsed time, cost per accepted deliverable, defect/rework rates, throughput per week and concurrent capacity at fixed human and compute budgets. Report medians, tails, paired differences, CIs, missing data and denominator definitions. Zero accepted output or zero/unknown denominator is undefined, never silently replaced. Quality gate: independent blinded assessors apply identical frozen rubrics, mandatory security/functional checks, and acceptance-rate noninferiority margin of 5 percentage points (D minus C); justify sample precision before trials, report inconclusive if interval insufficient. Critical safety/authority regression blocks promotion regardless of productivity. Analyse all assigned attempts; sensitivity for censored timeouts, missing logs and amortised setup. Do not exclude failures post hoc. Secondary comparisons exploratory unless prespecified multiplicity control. No cherry-picking tasks or providers.

## 7. Gates and verdict
- G0: Audit prerequisite commits, capability parity, privacy and approval boundaries; register protocol, power/precision, budget and task custody plan.
- G1: Build synthetic task corpus, blinded evaluator, fixtures and instrumentation; verify clock/overlap, missingness, failure and retry handling.
- G2: Run separate pilot, establish measurement reliability and task matching; freeze primary manifest, rubrics, randomisation, analysis code and exact configuration before opening primary tasks.
- G3: Execute A–D under approved isolated conditions; if D not available or owner approval absent, BLOCKED; never substitute mock timings.
- G4: Blind acceptance review and quality/security gate; preserve disagreements and adjudication.
- G5: Analyse primary and secondary endpoints; report uncertainty, full denominators and negative findings.
- G6: Optional sealed confirmation under frozen protocol; report custody limitations and separate verdict.
- G7: Separate bounded concurrency and amortisation analysis, commercial planning sensitivity; do not translate recovered hours directly into cash or sales.
- G8: Reproducible safe report and owner review. Engineering PASS means benchmark correctly executed, not that hypothesis succeeded. Scientific result: SUPPORTED (quality gate and primary point estimate >=1.5x with CI lower bound >1), BELOW_TARGET (CI upper bound <1.5x), INCONCLUSIVE otherwise; quality failure separately recorded and blocks any productivity promotion. Claim >=50% established only if CI lower bound >=1.5x; 3x capacity and 60–75% overhead reductions require their own measured endpoints. Confirmation status separate.

## 8. Deliverables and publication
Implement isolated harness and tests, frozen manifests, synthetic fixtures, event schema, analysis scripts, aggregate safe data, reproducibility instructions and report under reports/v2/RIALU-PROD-001/. Include baseline and exact commits, raw counts, quality, cost, limitations, and commercial sensitivity with no unsupported revenue attribution. Public repository: never commit private telemetry, real prompts, customer data, machine topology, secrets or screenshots; retain private evidence locally with access controls and publish only reviewed synthetic/aggregate artifacts. Any human-subject research/publication requires separate ethics determination and consent as applicable. No public activation or manuscript submission.
Work on research/rialu-prod-001; commit protocol freeze separately from execution results; verify remote tip; stop for owner review. Use PASS_ENGINEERING/PARTIAL/BLOCKED/FAIL and per-gate evidence per v2 PRD. Do not mark done until required evidence exists. No automatic follow-on.
