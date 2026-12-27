# Stage 0 — Golden Baseline Soak Report (S16)

**Date:** 2026-12-27 14:00 CST (harvest) / 14:45 CST (post-soak verification)
**Source of truth:** `/root/soak_status.json` and `/root/soak_samples.jsonl` on cluster195-root (master), harvested read-only.

## 1. Run definition

| Item | Value |
|---|---|
| Service | `vllm-soak.service` (master) |
| Start | 2026-12-26 13:55:30 CST |
| Planned duration | 24.1 h (`SOAK_HOURS=24.1`) |
| Planned end | 2026-12-27 13:55:30 CST |
| Actual end | 2026-12-27 ~14:01 CST (`finished: true`) |
| Cadence | every 5 min |
| Cycles | 290 (0..289, contiguous, none missing) |
| Coverage | 2026-12-26T13:55:30+0800 → 2026-12-27T14:00:31+0800 |
| Public path | `:9000` nginx (students) → node13:8000 vLLM `mel_llm` |
| Candidate path | `:8008` → gate :8009 → Bifrost :8081 → node13:8000 (synthetic `s16soak`) |

## 2. Acceptance summary (from soak_status.json)

```
start_iso          2026-12-26 13:55:30
elapsed_h          24.17
cycles             290
fail_public        0
fail_candidate     0
complete_24h       true
finished           true
```

## 3. Sample-level analysis (290 records)

- Public chat: **290/290 ok (100%)**, 0 non-200, 0 errors
- Candidate chat (probed in 97 cycles): **97/97 ok**, 0 errors
- `health_public` / `health_candidate` / `bifrost_health` / `gate_state` == 200 in all 290 cycles
- `dmesg_oom_kills` max 0 · `vllm_oom_lines` max 0 · `kernel_oom_dmesg_master` max 0
- `wd_fail_count` max 0
- MainPID: **single value 126650 across all cycles** → no container crash/restart
- `wd_last_restart`: single value 1798262388 across all cycles → no watchdog restart
- `mem_available_MiB`: min 27709 / max 28142 / mean 27768.9 → ≥27 GB headroom throughout
- `kv_cache_usage_perc`: max 0.1985 / mean 0.023 / min 0.0 → no KV pressure
- `num_requests_running`: max 3.0 / mean 0.328 → no saturation
- public chat latency: max 5.36 s (one tail), typical 0.1 s

## 4. Interpretation and non-issues (recorded honestly)

1. **193 records without `chat_candidate`** — those cycles simply did not include the candidate
   probe in the harness payload; they are not failures. `fail_candidate` is 0. Public coverage is
   complete (290/290).
2. **`gpu_mem_used_MiB` is null in every sample** — the soak harness does not report GPU memory,
   so GPU-memory evidence is not available from the soak; S0-AT04 covers GPU health via
   `nvidia-smi`/journal/dmesg separately (see test_results.json).
3. **`slurmd.service` on master is failed** — pre-existing since 2026-12-14
   ("Unable to determine this slurmd's NodeName"), unrelated to this project and not restarted
   or modified as part of S0.
4. Public chat latency tail of 5.36 s occurred once; no failure and no OOM. It is a latency
   outlier, not a soak failure, and is retained in the raw data.

## 5. Production impact of the soak window

- No production parameter, engine, model, alias, key or permission was changed during the soak
  (PROTECTED_SCOPE invariant 2).
- The soak used a synthetic `s16soak` student on the candidate path only; production `:9000`
  traffic continued for real students with 0 failures.
- After completion: `vllm-soak.service` disabled and stopped; `s16soak` removed; students back
  to 20; `:9000` contract re-run 11/11.

## 6. Verdict

**S16 PASS / soak qualified as Stage 0 evidence.** Zero unexpected OOM, zero unexpected crash,
zero fatal errors, full 24 h coverage, stable single process, healthy memory/KV headroom.