# BENCHMARK COMPARISON

## A0 Golden Baseline (real)
| Metric | Value | Source |
|---|---:|---|
| Single-user tok/s (S14, 256 tok, streaming) | 37.2 | S14 evidence |
| 10-way aggregate tok/s (S14) | 202.6 | S14 evidence |
| TTFT p95 @ c=10 | 0.65 s | S14 evidence |
| 110K prompt prefill | ~6,358 prompt tok/s | S14 evidence |
| Post-soak spot (S0, 80 tok, non-stream) | 28.53 tok/s median (n=3) | reports/stage_00/baseline_benchmark.json |

## Other candidates
| Candidate | Status | Reason |
|---|---|---|
| A1 control isolated | NOT RUN | single GB10 memory / no maintenance window |
| A2 vLLM + qwen4_exp_mtp | NOT RUN | blocked by S2 runtime |
| A3 batch tuning | NOT RUN | blocked by S2 runtime |
| B1 SGLang FP8 baseline | NOT RUN | blocked by S3 runtime |
| B2 SGLang + MTP | NOT RUN | blocked |
| B3 DFlash2 | UNSUPPORTED | no FP8-safe verified path for this model/HW |

No fabricated numbers. Re-run with `scripts/benchmark/bench_matrix.py` during maintenance window.
