# Stage 0 — Stage Report (Golden Baseline Certification)

**Gate: PASS** (2026-12-27T16:40:00+08:00)

## What was done
- Confirmed running 24h soak completed: 24.17 h, 290 cycles, 0 failures, 0 OOM, constant PID 126650, mem 27.1–28.1 GiB avail, KV max 0.20%. (`reports/stage_00/baseline_soak_report.md`)
- Disabled `vllm-soak.service` post-completion (no further prod impact). Confirmed `s16soak` student absent (20/20 enabled).
- Verified production contract on `:9000`: `api_contract_check.sh` 11/11 PASS; `/v1/models` = mel_llm/560000; bad token 401; tool call OK; reasoning_effort=high OK.
- Spot benchmark (3x, real token): median 28.53 tok/s (80 tok, non-stream) — service healthy.
- Collected baseline manifest (versions, hashes, launch args, gateway config hashes, weight sha256 manifest of 33 safetensors). 
- Created golden backup `/local_opt/vllm-backup-v5/golden_baseline_20261227T163413` + SHA256SUMS verified; existing 20261225T223922 verified; restore-to-temp verified.

## Acceptance
S0-AT01..AT10 all PASS (see `gate_decision.json`). 

## Residual / carried forward
- Full S14-method multi-concurrency benchmark rerun moves to S5 (fair matrix).
- Live rollback drill (service restart/restore) deferred to gated maintenance window before S7.
- 1M context not attempted (safety). KV cache not under real multi-user pressure during soak (light canary by design).

## Next
Stage 1 — Research & Technical Feasibility (ego-lite browser verified sources for vLLM/SGLang FP8 on DGX Spark GB10, MTP/DFlash2/Qwen4-35B-A3B FP8). No production changes.
