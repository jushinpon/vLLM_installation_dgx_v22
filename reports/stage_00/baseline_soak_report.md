# Stage 0 — Baseline Soak Report (S16 source) 

**Verdict: PASS (soak criteria met)**

## Window (measured from /root/soak_status.json + soak_samples.jsonl)
- Service: `vllm-soak.service` on master (disabled after completion)
- Start: 2026-12-26 13:55:30 +08:00 (CST)
- Last sample: 2026-12-27 14:00:31 +08:00
- Elapsed: 24.17 h  |  Cycles: 290  |  `complete_24h: true`

## Results (from /root/s0_harvest/soak_summary.json, 290 records)
| Metric | Result |
|---|---:|
| health_public 200 | 290/290 (bad 0) |
| health_candidate 200 | 290/290 (bad 0) |
| bifrost_health 200 | 290/290 |
| gate_state 200 | 290/290 |
| chat_public 200 | 290/290 (bad 0) |
| chat_candidate 200 | 97/97 (bad 0; sampled every 3rd cycle) |
| fail_public / fail_candidate | 0 / 0 |
| OOM events (dmesg/vllm/kernel) | 0 |
| distinct vLLM MainPID | [126650] (constant) |
| watchdog fail_count max | 0 |
| mem_available_MiB min/max | 27709 / 28142 |
| kv_cache_usage_perc max | 0.1985 |
| gpu_mem_used_MiB max | null (not reported by sampler) |

## Interpretation
- No unexpected OOM, no crash/restart (PID constant), no health/chat failures on either path over 24.17 h.
- Memory and KV cache stayed flat (mem min 27.1 GiB available; KV peak 0.20%).
- S0-AT01/AT02/AT03 supported by this evidence. S0-AT04 (GPU/CUDA fatal) cross-checked separately (vLLM journal scan + dmesg Xid/NVRM = no matches) — PASS.
- Evidence files: `reports/stage_00/raw_logs/soak_status.json`, `soak_summary.json`, `soak_last_sample.json` (copied from master `/root/s0_harvest/`).

## Caveat
- The sampler records `mem_available_MiB`/`main_pid` per-sample (present in 290/290) but the first-pass summary script looked for different key names; corrected summary above uses the actual keys (`mem_available_MiB`, `main_pid`). GPU memory was not reported by this sampler build (field null) — GPU health separately confirmed by nvidia-smi + no Xid/NVRM in dmesg/journal.
