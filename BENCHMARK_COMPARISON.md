# BENCHMARK COMPARISON (updated 2026-12-28 01:00 CST)

Measured on the real DGX Spark GB10 (node13), same weights (Qwen/Qwen4-35B-A3B-FP8), vLLM 0.36.1.dev0+g770a0d5ea,
same harness `scripts/benchmark/bench_candidate.py` (streaming, temp 0, max_tokens 256, reasoning_effort=none).

| Setting | c=1 median tok/s (r1 / r2) | c=1 TTFT p50 | c=4 agg tok/s (r1/r2) | c=10 agg tok/s (r1/r2) | c=10 TTFT p95 | 110K prompt tok/s |
|---|---|---:|---|---|---:|---:|
| A0 baseline (no spec) | 38.25 / 38.26 | 0.11 s | 91.4 / 54.2 | 240.1 / 98.0 | 0.29–1.76 s | 6355 / 5100 |
| **A2 MTP spec-tokens=1** | **51.77 / 51.59** | 0.12 s | 61.2 / 48.4 | 193.5 / 175.9 | 0.33 s | 6197 / 6158 |
| A3 MTP spec-tokens=2 | 50.89 / 50.75 | 0.13 s | 106.3 / 55.0 | 236.7 / 188.3 | 0.31–0.43 s | 6198 / 6174 |
| A4 MTP spec-tokens=3 | 50.86 | 0.15 s | 65.2 | 203.9 | 0.40 s | 6139 |

Notes:
- Single-user decode rate is reproducible (±0.3% across repeats) → MTP +35% vs baseline, all MTP variants ≈ same.
- Concurrency aggregate is NOT reproducible (same config 240 vs 98 tok/s) → no ranking claim; MTP neutral within noise.
- Long-context prefill unaffected by MTP.
- 2h soak per candidate: 120 samples, 0 failures (health/chat), 0 OOM/crash, KV peak 0.0%.
- MTP acceptance: A2 mean length 1.74 (74%), A3 2.21 (60%), A4 3.91.
- Reference S0/S14 (24h soak, different harness): single 37.2 tok/s, c10 202.6 agg, TTFT p95 0.65 s.

Decision: production currently A0 (restored 00:46, contract 11/11). Candidate recommendation: A2.
Details: `reports/stage_02/final_settings_report.md`.

## Production deploy verification 2026-12-28 01:16 CST
A2 live on node13:8000 behind gateway: c1 median **51.65 tok/s**, c1 TTFT p50 0.126 s, c4 agg 61.9, c10 agg 193.7 (TTFT p95 0.335 s); contract 11/11; probes PASS. Raw: `reports/stage_02/raw_logs/A2prod_bench_summary.json`.
