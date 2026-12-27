# Stage 02 — Stable vLLM FP8 Optimization — Stage Report

Status: **PASS (measured; user-directed 2h soaks)** — 2026-12-28 01:00 CST
Owner override: soak = 2h per candidate (ADR-0008); final adoption choice stays with owner.

## What was tested (same FP8 weights, one variable only: MTP speculative tokens)
| Cand | Setting | Result |
|---|---|---|
| A0 | baseline (no spec) | reference |
| A2 | `--spec-method qwen4_exp_mtp --spec-tokens 1` | best single-user, simplest |
| A3 | `--spec-method qwen4_exp_mtp --spec-tokens 2` | same single-user, slightly higher TTFT |
| A4 | `--spec-method qwen4_exp_mtp --spec-tokens 3` | no further gain |

All four: probes PASS (chat, 391, tool call, thinking, stream, JSON), 110K prompt OK,
2h soak 120 samples each: 0 health/chat failures, 0 OOM/crash, KV max 0.0%.

## Headline numbers (same harness; run1/run2)
- Single-user decode median tok/s: A0 38.25/38.26 → A2 **51.77/51.59** (+35%) → A3 50.89/50.75 → A4 50.86
- c=10 aggregate: high variance (A0 240.1 vs 98.0 across repeats) → no rank claim; MTP neutral within noise
- 110K prompt prefill: ~6,150–6,350 prompt tok/s for all (unchanged)
- TTFT p50 c=1: 0.11 (A0) → 0.12/0.13/0.15 (A2/A3/A4)

## Production state at end
- Restored A0 baseline (`vllm-mel.service` active, MainPID 423033) — contract 11/11 PASS, probes PASS, watchdog PROBE_OK.
- No change to URL / keys / alias `mel_llm` / permission.json.
- Speculative MTP is NOT enabled in production (owner decides).

## Files
- `reports/stage_02/final_settings_report.md` (decision-ready report, Chinese)
- `reports/stage_02/raw_logs/*` (bench, soak, probes, contracts, logs)
- configs: `configs/vllm_fp8/candidates/{A2_mtp1_launch.sh,cand_start.sh,cand_stop.sh}`
- scripts: `scripts/benchmark/{bench_candidate.py,probes.py,compare_results.py}`, `scripts/monitoring/soak_candidate.py`, `scripts/deployment/{s2_sweep.sh,s2_r2.sh}`
