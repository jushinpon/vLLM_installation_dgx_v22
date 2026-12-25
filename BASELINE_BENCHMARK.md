# BASELINE_BENCHMARK.md — Pre-upgrade performance and OOM baseline (S02)

> Measured 2026-12-25 22:33–22:34 CST from `master` against the live
> production gateway. No production configuration was changed. Only one
> short single-user run was made; no load/stress was applied.
> Evidence: `evidence/S02/S02-acceptance.json`, raw CSV copied into
> `evidence/S02/s02_baseline_master.csv`.

## 1. Serving configuration measured (unchanged from S00)

| Item | Value |
|---|---|
| Backend | node13 DGX Spark GB10, aarch64, Ubuntu 24.04.4, driver 580.159.03, CUDA 13.0 |
| vLLM | 0.27.2.dev0+g6e448d0ea, torch 2.13.0+cu130, transformers 5.17.0 |
| Model | `/local_opt/vllm-models/nvidia-Qwen3.8-27B-NVFP4`, served `mel_llm` |
| Speculative | DFlash2 draft model `incoai-Qwen3.8-27B-DFlash2`, 7 tokens |
| Flags | `--gpu-memory-utilization 0.85 --max-model-len 131072 --max-num-batched-tokens 16384 --max-num-seqs 10 --kv-cache-dtype fp8 --enable-prefix-caching --enable-chunked-prefill --moe-backend triton --performance-mode throughput --optimization-level 2 --reasoning-parser qwen3 --tool-call-parser qwen3_coder` |
| Thinking | disabled by default (`enable_thinking=false`) |
| Gateway | nginx 1.14.1 on `master:9000`, 60 rpm / 4 concurrent default |

## 2. Single-user baseline through the public gateway (measured)

Command (on `master`, token supplied through env, never printed):

```
LAB_VLLM_API_KEY=*** perl benchmark_vllm_token_rate_v022_qwen35b.pl \
  --target=master --runs=3 --warmup=1 --max-tokens=256 \
  --request-disable-thinking --timeout=300 --csv=/tmp/s02_baseline_master.csv
```

| Metric | Value |
|---|---|
| Prompt tokens | 28 (per request) |
| Completion tokens | 256 (per request, `finish_reason=length`) |
| Elapsed per request | 9.978 s / 9.713 s / 9.284 s |
| Output tokens/s | 25.656 / 26.355 / 27.573 |
| **Mean output tok/s (n=3)** | **26.528** |
| Aggregate output tok/s | 26.505 |
| Reasoning tokens | none (`reasoning=no`, thinking disabled) |
| Warmup | 1 run: 25.779 tok/s |

Context before each run: vLLM `/metrics` showed
`vllm:num_requests_running 0`, `vllm:num_requests_waiting 0`,
`vllm:kv_cache_usage_perc 0.0` — the system was idle.

## 3. Memory state at baseline (measured, idle)

- `node13` `free -m`: total 124546 MiB, used 119913, free 2148, buff/cache 3839, **available 4632 MiB**.
- Swap: 16383 MiB total, 555 MiB used (data file `/swap.img`).
- vLLM: PID 4037986 (APIServer, RSS 3.27 GB) + VLLM::EngineCore PID 4038081 (RSS 4.22 GB); the
  unified-memory accounting is not visible through `nvidia-smi` (GB10 reports `Not Supported`).
- Uptime 51 days; system load 0.21.

## 4. Historical reliability and OOM evidence (measured)

| Evidence | Finding |
|---|---|
| `node13` `dmesg -T | grep -ci 'out of memory|oom-kill|killed process'` | **0** since boot 2026-11-04 |
| `node13` journalctl -k 06:35–06:45 2026-12-25 | no entries (kernel journal not persisted) |
| vLLM archive logs `/local_opt/vllm-service-qwen35b/hosts/node13/logs/archive/` | **22 files**, 2026-10-27 → 2026-12-25 (≈ one engine restart every 2.7 days) |
| `grep -i 'CUDA out of memory|OutOfMemoryError'` across archive | **0** — no vLLM CUDA-OOM record in the retained logs |
| Most recent failure (archive `…_20261225_064226.log`) | EngineCore exited 12-25 ~06:30; watchdog probes timed out 06:30:02, 06:36:01, 06:42:01 → `RESTART_BEGIN` 06:42:02 → `RESTART_OK` 06:46:24 (4 m 22 s recovery). Log ends with `vllm.v1.engine.exceptions.EngineDeadError` inside the API server's output handler; **no EngineCore error line and no kernel OOM line was logged** → root cause not captured (unexplained engine death / hang). |
| Previous watchdog restart | 2026-12-20 12:20:32, clean shutdown path in the log (SIGTERM to EngineCore) |
| Watchdog log coverage | `/var/log/vllm_qwen35b_watchdog.log` 4687 lines, only 2026-12-20 → 2026-12-25 (rotated; earlier history is in the 1626 forensic directories: 1567 in Oct, 41 in Nov, 18 in Dec) |
| Forensics | master `/var/lib/vllm_qwen35b_watchdog/forensics/<id>_probe_fail_N` holds gateway access/error tails + master kernel; `node13_capture_path.log` was empty (0 B) in the newest incident → the backend capture script produced no output (needs fixing in S12) |
| Gateway access log | rotated, 231 lines; recent statuses: 200 dominant, 9×400, 4×401, 10×429, 4×502 (the 4×502/4×401 from this session's synthetic probes) |
| Error classes seen in vLLM archive | `ERROR [hf.py:786]` chat-template errors on client requests (`reasoning effort none`; unknown model `qwen3.6-27b-fp8`) — client-caused, not infrastructure failures |

## 5. What this baseline means for later stages

1. There is **no evidence of CUDA OOM** in retained logs; the recurring
   failure mode is an **unexplained EngineCore death/hang** ~every 2–3 days
   that the watchdog recovers in ~4 minutes. S17/S12 must add EngineCore
   exit-cause capture (exit code/signal in the manager and in kernel logs).
2. Memory headroom is **4.6 GiB at idle** with 0.85 utilisation — the
   dominant constraint for S08 (memory budget) and S11 (admission).
3. The only reproducible baseline number is **~26.5 output tok/s**
   single-user through the gateway with a 28-token prompt and 256 generated
   tokens, thinking off. Multi-user and long-context baselines were NOT
   measured here (load testing requires an authorized window) and must be
   taken in S14/S15.
4. The archive files rotate at each engine start, so the count of archive
   files is a usable restart counter for future regression.

## 6. Reproduce

```
# on master
TOKEN=$(python3 -c "import json;d=json.load(open('/local_opt/lab-vllm-gateway/config/students_tokens.json'));print(next(v['token'] for v in d['students'].values() if v.get('enabled') and v.get('token')))")
LAB_VLLM_API_KEY="$TOKEN" perl /home/vLLM_installation_dgx_v22/benchmark_vllm_token_rate_v022_qwen35b.pl \
  --target=master --runs=3 --warmup=1 --max-tokens=256 --request-disable-thinking
```
