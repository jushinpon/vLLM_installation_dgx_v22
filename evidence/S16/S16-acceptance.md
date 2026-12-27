# S16 Soak Acceptance — 2026-12-27 14:00 CST

## Source of truth
`/root/soak_status.json` on cluster195-root (master), plus `/root/soak_samples.jsonl`.

## Soak run conditions
- Service: `vllm-soak.service` on master (systemd), started 2026-12-26 13:55:30 CST
- `SOAK_HOURS=24.1` → target end 2026-12-27 13:55:30 CST
- Harness: `scripts/s16_soak.py` (5-min cadence, ~290 cycles)
- Probe: public path `:9000` (students), candidate path `:8008` (synthetic `s16soak` student)
- Every cycle: health_public / health_candidate / bifrost_health / gate_state, one public chat
  (s16soak via `:9000`) and one candidate chat, node13 mem available / KV usage / running reqs /
  MainPID / OOM counters (dmesg + vLLM log) / watchdog state

## Acceptance result
| Check | Result |
|---|---|
| `complete_24h` == true | **true** |
| elapsed_h | 24.17 (target 24.1) |
| cycles | 290 (0..289, contiguous, no gaps) |
| covered window | 2026-12-26T13:55:30+0800 → 2026-12-27T14:00:31+0800 |
| `finished` | true |
| fail_public | 0 |
| fail_candidate | 0 |

## Sample-level analysis (290 records, cycle 0–289, none missing)
- Public chat: **290/290 ok (100%)**, 0 HTTP != 200
- Candidate chat (probed in 97 cycles, s16soak path): **97/97 ok**, 0 errors
- health_public / health_candidate / bifrost_health / gate_state == 200 in **every** cycle
- dmesg_oom_kills max = 0; vllm_oom_lines max = 0; kernel_oom_dmesg_master max = 0
- wd_fail_count max = 0
- MainPID: **single distinct value 126650 across all 290 cycles** (no restart)
- wd_last_restart constant 1798262388 (0 changes — no watchdog restart)
- mem_available_MiB: min 27709 / max 28142 / mean 27768.9 (headroom ≥ 27 GB throughout)
- kv_cache_usage_perc: max 0.19846796657381616, mean 0.023, min 0.0 (no KV pressure)
- num_requests_running: max 3.0, mean 0.328 (no saturation)
- public chat latency t max 5.36 s (one tail), most 0.1 s

## Verdict
**S16 PASS** — full 24 h covered, zero public/candidate failures, zero unexpected OOM, zero
container crash (MainPID constant, no watchdog restarts), single long-lived vLLM process.

Notes / non-issues recorded honestly:
- `gpu_mem_used_MiB` is null in every sample (not reported by the harness) — memory evidence
  therefore uses `mem_available_MiB` (node13 unified memory), not GPU memory.
- The 193 records lacking `chat_candidate` are cycles where the soak script did not include the
  candidate probe, **not** failures; the soak status `fail_candidate` is 0.
- S16 did not measure GPU memory; GPU health is covered by S0-AT04 (nvidia-smi / journal scan).

## Evidence files
- `evidence/S16/raw_soak_samples.jsonl` — raw harvested copy (329 lines incl. embedded status JSON)
- `evidence/S16/soak_samples_parsed.json` — 290 parsed records (0 missing cycles)
- `evidence/S16/S16-acceptance.json` — this acceptance record (machine-readable, below)