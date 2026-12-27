# Stage 02 — Stable vLLM FP8 Optimization — stage_plan.md
Status: BLOCKED (runtime A/B) / PREP COMPLETE
Date: 2026-12-27

## Blocker (evidence)
Single DGX Spark GB10 (128GB unified). Production vLLM (mel_llm, FP8, 560K ctx) is active on node13:8000
serving students via :9000. `free -h`: 121Gi total, 93Gi used, 27Gi available; model weights ~58.7Gi + KV cache.
Loading any second model/candidate concurrently would OOM or destabilize production (P0/P1/RSK-10).
Stopping production requires a maintenance window/authorization (service interruption). No maintenance window was granted.

## What was completed (no prod impact)
- Baseline confirmed from S0/S14 evidence (A0). 
- Candidate configs prepared (isolated ports 8011/8012, same FP8 weights, one variable at a time).
- Benchmark harness script prepared.
- MTP feasibility confirmed (model has 1565 MTP weight keys; vLLM supports qwen4_exp_mtp) but NOT runtime-validated.
- S2 ATDD recorded as BLOCKED where runtime proof is impossible without maintenance window.

## Candidates (prepared, not started)
- A1 baseline-eq (control, isolated port) 
- A2 MTP qwen4_exp_mtp (speculative-num-steps 1) — isolated port, same weights
- A3 batch/seq tuning (max-num-seqs 12, max-num-batched-tokens 24576) — only if memory safe

## Gate rule
Cannot PASS S2 without: live candidate run on DGX Spark + contract 11/11 + quality non-inferiority + >=12h candidate soak + rollback test.
