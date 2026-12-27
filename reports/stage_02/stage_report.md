# Stage 2 — vLLM FP8 Optimization (report)

## Status: BLOCKED (runtime) / PREP COMPLETE

## Baseline (A0, measured, production)
- Source: S0/S14 evidence (real DGX Spark measurements).
- Single-user (S14 reference): 37.2 tok/s (256 tok streaming). Post-soak spot (S0, 80 tok non-stream, reasoning_effort=none): 28.53 tok/s median.
- 10-way aggregate (S14): 202.6 tok/s; TTFT p95 0.65s @c=10; 110K prompt ~6,358 prompt tok/s.
- Contract: 11/11 PASS. Tool+thinking PASS. 24.17h soak PASS (0 fail/OOM/crash, PID constant).
- Config: vLLM 0.36.1.dev0+g770a0d5ea, FP8 weights, tp=1, gpu_util=0.75, max_model_len=560000, max_num_batched_tokens=16384, max_num_seqs=10, kv fp8, prefix cache+chunked prefill, qwen4 parsers, no speculative.

## Optimization candidates (one variable at a time) — PREPARED, NOT RUN
| ID | Change | Risk | Expected effect | Status |
|---|---|---:|---|---|
| A1 | control (same config, isolated port) | R1 | baseline reproduction | NOT RUN (blocked) |
| A2 | `--speculative-method qwen4_exp_mtp --num-speculative-tokens 1` | R2 | lower latency / higher single-stream tok/s | NOT RUN (blocked) |
| A3 | `--max-num-seqs 12` (only) | R1 | higher aggregate under concurrency | NOT RUN (blocked) |
| A4 | `--max-num-batched-tokens 24576` (only) | R1/R2 | better prefill throughput | NOT RUN (blocked) |

MTP feasibility evidence: model contains 1565 `mtp.*` weight keys (LOC-02); vLLM supports `qwen4_exp_mtp` (LOC-01); HF card notes MTP module updated 2026/12/07 (weights unchanged).

## Why blocked
Single DGX Spark GB10, 128GB unified. `free -h`: 93Gi used, 27Gi available; production vLLM holds model+KV (~>60Gi footprint). No second model can load safely; stopping prod would violate "no interruption / P0/P1" without maintenance window. (RSK-10)

## Acceptance (S2) — not satisfiable without runtime
S2-AT01 PASS (weights FP8 same) by design. S2-AT02..AT09 BLOCKED (need live candidate).

## Next to unblock
Maintenance window: stop vllm-mel, run candidate on 8000/8011, execute `scripts/benchmark/bench_matrix.py` + contract + 12h soak, restart prod on failure.
