# TOKENS_PER_SECOND_REPORT.md — S14 benchmark report (Qwen4-35B-A3B-FP8 on node13)

Measured 2026-12-26 13:50–14:05 CST through the public gateway `http://127.0.0.1:9000`
(student token, 10 synthetic per-client student tokens `s14c1..10` created for the
sweep and removed afterwards). Raw data: `evidence/S14/s14_results.jsonl` (54 records,
per-request + per-phase summaries), correctness: `evidence/S14/s14_correctness.json`.
Harness: `scripts/s14_benchmark.py` (streaming, `reasoning_effort=none` except the
thinking-on phase, `max_tokens=128`, prompt ≈ 40 tokens, temperature 0).

## Summary (all phases: success_rate = 1.0, failed-request count = 0)

| Phase | concurrency | requests | aggregate out tok/s | per-user out tok/s (mean) | TTFT p50 / p95 / p99 (s) | ITL p95 (s) | total p95 (s) | prompt tok/s p50 |
|---|---|---|---|---|---|---|---|---|
| single_think_off | 1 | 5 | **37.19** | 37.20 | 0.108 / 0.110 / 0.110 | 0.026 | 3.446 | 664 |
| single_think_on | 1 | 3 | **36.95** | 36.96 | 0.109 / 0.110 / 0.110 | 0.027 | 3.497 | 654 |
| conc_2 | 2 | 4 | 70.53 | 35.30 | 0.120 / 0.125 / 0.126 | 0.028 | 3.635 | 601 |
| conc_4 | 4 | 8 | 102.12 | 25.57 | 0.220 / 0.235 / 0.235 | 0.038 | 5.017 | 327 |
| conc_10 | 10 | 20 | **202.60** | 20.57 | 0.450 / 0.650 / 0.655 | 0.051 | 6.645 | 160 |

- Single-user output: **≈37 tok/s** (thinking off 37.19, thinking on 36.95 on this prompt; the
  reasoning tokens are included in completion tokens).
- Ten concurrent streams: **202.6 tok/s aggregate**, each user still 20.6 tok/s;
  ITL p95 51 ms (interactive feel preserved).
- Queued waiting time: on the production path `:9000 → vLLM` there is no admission queue;
  TTFT p95 at c=10 = 0.65 s includes scheduling wait within vLLM's 10 running slots
  (`vllm:num_requests_running` sampled at 4.0 during the KV probe; `vllm:admission_rejections_total` unchanged).
- Gateway overhead (`gw_overhead`): gateway TTFT p50 0.0866 s vs direct node13:8000 0.0868 s;
  total 0.1129 s vs 0.1137 s → **< 1 ms observable overhead** (nginx on the same master).
- Long context: 110,033-token prompt → served at ~6,358 prompt tok/s, TTFT 17.3 s, 12 output tokens.
  (S08: 340,001-token prompt 60.5 s ≈ 5,620 prompt tok/s at the same profile.)
- Memory during load: host `Mem:` available min **29,658 MiB** (vs 27.7 GB idle), no swap growth.
- KV cache: during 4 concurrent 400-token streams `vllm:kv_cache_usage_perc` = **0.0167** (1.7 %),
  0.0 after; headroom is large with `--max-model-len 560000` (2.9 M token pool).
- OOM: vLLM log OOM-pattern count 0, `dmesg`/`journalctl -k` OOM-kill count 0 (12 h window).
- Research correctness (thinking off): 17×23 → `391` ✓; capital of France → `Paris` ✓;
  sum_sq code → `def sum_sq(n): return n * (n + 1) * (2 * n + 1) // 6` ✓;
  Second Law → entropy statement ✓ (4/4).

## Configuration comparison

| Configuration | Result | Decision |
|---|---|---|
| thinking on vs off (single user) | 36.95 vs 37.19 tok/s (same prompt, 128-token cap) | no default change; clients use `reasoning_effort` |
| `max-model-len` 131072 / 320000 / 560000 (S08) | KV 2.55 M / 2.79 M / 2.88 M tokens; all start + pass smoke; 340K-token request proven at 560000 | **560000 kept** |
| gateway path (:9000) vs direct (:8000) | TTFT 0.0866 s vs 0.0868 s | no penalty; keep the gateway |
| `gpu-memory-utilization` 0.75 | 29.7 GiB available during load, KV 1.7 % | keep 0.75 (spec: never widen without proof) |
| MTP speculative decoding | **not measured / not adopted in S14**: deployer supports only dflash / qwen3_*_mtp methods; Qwen4 needs its own MTP checkpoint and a manager option path; risk to stability not justified by the measured 202 tok/s headroom | documented as future work before S19 only if measured |
| `max_num_seqs` 10 | 10 concurrent streams accepted, aggregate 202 tok/s, no queue rejects | keep 10 (matches KV math 2.88 M tokens) |

## Justification of the production configuration

`--gpu-memory-utilization 0.75 --max-model-len 560000 --max-num-seqs 10
--max-num-batched-tokens 16384 --kv-cache-dtype fp8 --language-model-only
--moe-backend triton --reasoning-parser qwen4 --tool-call-parser qwen4`

- reproducible: two runs of the single-user check (S13 37.58, S14 37.19 tok/s; earlier S02-style 33.5 with
  256-token thinking runs) agree within normal jitter;
- not peak-chasing: the chosen profile keeps 29.7 GiB host memory free and KV at ~2 % under realistic load;
- KV and concurrency envelope (10 streams) is the vLLM `max_num_seqs` bound, no admission rejects observed.

## Reproduce

```
ssh cluster195-root 'cd /home/vLLM_installation_dgx_v22 && python3 scripts/s14_benchmark.py all'
```
(creates synthetic `s14c1..10` students before the run and removes them after — see `scripts/stage_helpers/s14_run.sh`.)
