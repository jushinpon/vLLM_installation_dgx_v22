# SPEC.md — Stage 1 Research Outcomes & S2 Prototype Specification

**Stage:** S1 (research/feasibility) → specification for S2 (Stable vLLM FP8 Optimization) prototypes
**Date:** 2026-12-27
**Owner:** MEL lab (NSYSU) / fp8_optimization

## 1. Purpose

Record the Stage 1 findings as a specification that drives S2 prototypes, without modifying production.
This SPEC is descriptive/authorized scope for isolated candidate work; production changes remain gated by S6/S7.

## 2. Current production (golden baseline) — fixed, unchanged

- vLLM 0.36.1.dev0+g770a0d5ea (tag v0.36.0) on node13; model `Qwen-Qwen4-35B-A3B-FP8` (qwen4_moe) served as `mel_llm`.
- Launch: gpu-mem 0.75 / max-model-len 560000 / max-num-seqs 10 / max-num-batched-tokens 16384 / kv-cache-dtype fp8 / moe triton / reasoning-parser qwen4 / tool-call-parser qwen4 / prefix-caching / chunked-prefill / language-model-only / trust-remote-code.
- Production path: `:9000` nginx → node13:8000. Students: 20, unchanged keys/URL/alias/permissions.
- Baseline measured: single ~37.3 tok/s; c=10 aggregate ~212.9 tok/s; TTFT p95 ~0.288 s @ c=10; 110K prompt ~6403 prompt tok/s; soak 24 h clean.
- MTP / DFlash2 / speculative decoding: NOT enabled in production.

## 3. In-scope work (S2 prototypes, isolated)

1. **P1 vLLM + MTP** on an isolated port; same weights/install; add MTP speculative config.
2. **P2 vLLM + DFlash2** on an isolated port with pinned draft model.
3. **P3 SGLang FP8 on DGX Spark** (independent install/container; optional strategy variants None/MTP/DFlash2).
4. **P4 third-party kernel/patch acceleration** only after S2/S3 results and risk-register approval (R3/R4 review; 24 h soak).

Each prototype:
- one primary variable;
- isolated port/dir/logs (no production change);
- fair comparison vs golden baseline (same prompts/template/sampling/max_tokens; 3 reps; mean/median/spread; cold/warm noted);
- functional gates: contract 11/11, tool calling, thinking, streaming, long context, no OOM/crash/fatal, rollback-to-baseline;
- 12 h candidate soak (S2-AT08) or 24 h (S4) where applicable;
- no precision downgrade (no NVFP4/INT4 weights) for any production-aimed prototype.

## 4. Out of scope / prohibited

- Changing production `:9000` path, alias `mel_llm`, keys, `permission.json`, or gateway config.
- Loading > safe memory; simultaneous production + candidate model overlap without a verified no-overlap/maintenance window.
- NVFP4/INT4 weight replacement (precision downgrade) for production.
- Nightly/Main unverified substitution for the stable production version.
- Any live cutover/rollback as part of S1/S2 without a maintenance window and verified rollback.

## 5. Acceptance criteria carried into S2 (from IDEAS.md)

- S2-AT01 FP8 weight revision consistent with baseline (sha256 unchanged).
- S2-AT02 API contract 11/11.
- S2-AT03 scientific reasoning quality within pre-defined non-inferiority margin (defined before testing; not changed after).
- S2-AT04 tool calling normal.
- S2-AT05 no OOM/fatal error.
- S2-AT06 128K context normal.
- S2-AT07 multi-user aggregate throughput not below baseline (with the chosen optimization; goal is +≥20% aggregate as a target, not guaranteed).
- S2-AT08 ≥12 h candidate soak.
- S2-AT09 rollback test pass.

## 6. Verification method

- Real measurements on the DGX Spark only; no mock/simulated results.
- Every PASS requires the artifact (test_results/logs) and a reproducible command.
- Criteria defined before testing; never weakened to obtain PASS.

## 7. Open questions to resolve by measurement (not guesses)

- Measured MTP acceptance/length and quality on SM121 with vLLM 0.36.0 for this checkpoint.
- Measured DFlash2 acceptance/quality and whether block verification helps.
- Whether SGLang GB10 FP8 recipe fits the 128 GB budget at target concurrency without swap/OOM.
- Whether any third-party kernel patch yields substantial gain at acceptable risk (S4).