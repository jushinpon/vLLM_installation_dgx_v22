# STAGES.md — Stage-Gated ATDD stages for fp8_optimization (derived from IDEAS.md)

Status vocabulary (only these): NOT_STARTED | IN_PROGRESS | PASS | FAIL | BLOCKED | UNSUPPORTED

| Stage | Name | Prereq | Gate | Status (2026-12-26T23:40+08:00) |
|---|---|---|---|---|
| S0 | Golden Baseline Certification | — | G0: baseline digest verified; soak completed; rollback validated | **IN_PROGRESS** (soak 9.7 h / 24 h, 0 failures) |
| S1 | Research and Technical Feasibility | S0 PASS | G1: verified sources + compatibility matrix + SPEC/tickets/adr | NOT_STARTED |
| S2 | Stable vLLM FP8 Optimization | S1 PASS | G2: stable candidate, 12 h candidate soak, rollback | NOT_STARTED |
| S3 | Stable SGLang FP8 Prototype | S1 PASS | G3: startable, contract-compatible or UNSUPPORTED (evidence kept) | NOT_STARTED |
| S4 | Advanced FP8 Acceleration | S2/S3 PASS | G4: traceable patches, correctness, 24 h soak, real gain | NOT_STARTED |
| S5 | Unified Scientific Workload Benchmark | S2/S3/S4 PASS | G5: fair matrix, raw data, ranking | NOT_STARTED |
| S6 | Production Qualification + Final Soak | S5 PASS | G6: Hard Gates + ≥72 h soak + weighted ranking | NOT_STARTED |
| S7 | Production Delivery and Lifecycle | S6 PASS | G7: deployed, rollback live-verified, docs consistent | NOT_STARTED |

## Per-stage required artifacts (all stages)

- `reports/stage_0X/stage_plan.md`
- `tests/acceptance/stage_0X/` (ATDD test implementations, S0-AT01..S0-AT10 etc.)
- `reports/stage_0X/test_results.json`
- `reports/stage_0X/raw_logs/`
- `reports/stage_0X/review_report.md`
- `reports/stage_0X/gate_decision.json` (evidence, timestamp, versions, failure reasons)
- `reports/stage_0X/stage_report.md`

## Stage execution order (per IDEAS.md §6)

1 Define acceptance criteria → 2 Create ATDD tests → 3 Execute initial tests + baseline →
4 Implement minimal change → 5 Acceptance tests → 6 Regression tests → 7 Code review →
8 Collect evidence → 9 Stage report → 10 Evaluate gate.

FAIL/BLOCKED/UNSUPPORTED are never auto-converted to PASS.
