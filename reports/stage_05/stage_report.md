# Stage 5 — Unified Benchmark (report)
Status: PARTIAL (A0 baseline only) / comparative matrix BLOCKED.

## A0 Golden Baseline (real, DGX Spark GB10)
Source: S0 (2026-12-27) + S14 (2026-12-26) real measurements.

| Metric | Value | Evidence |
|---|---:|---|
| Single-user (S14, 256 tok streaming) | 37.2 tok/s | reports referenced in S0/S14 logs |
| 10-way aggregate (S14) | 202.6 tok/s | S14 evidence |
| TTFT p95 @ c=10 (S14) | 0.65 s | S14 evidence |
| 110K prompt prefill (S14) | ~6,358 prompt tok/s | S14 evidence |
| Post-soak spot (S0, 80 tok non-stream, no-reasoning) | 28.53 tok/s median (n=3) | reports/stage_00/baseline_benchmark.json |
| 24h soak | PASS (290 cycles, 0 fail/OOM/crash) | reports/stage_00/baseline_soak_report.md |
| Contract | 11/11 PASS | reports/stage_00/api_compatibility_contract.md |
| Tool+thinking | PASS | S0 gate decision |

## Comparative matrix
A1/A2/A3/B1/B2/B3: NOT RUN (single GB10 memory constraint; no maintenance window). No fabricated numbers.

## Harness
`scripts/benchmark/bench_matrix.py` provided for rerun in maintenance window.
