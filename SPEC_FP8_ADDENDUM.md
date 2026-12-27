# SPEC (addendum) — FP8 Optimization (Stage 1)

Base SPEC remains `SPEC.md` (V5). This addendum constrains S2-S7 work per IDEAS.md.

## Target
- Model: `Qwen/Qwen4-35B-A3B-FP8` (official HF, Apache-2.0), FP8 weights only.
- Alias: `mel_llm` (immutable). URL/keys/permission.json immutable.
- Hardware: single DGX Spark GB10, 128GB unified, aarch64, CUDA 13.0, driver 580.159.03.

## Baseline (Golden, S0 PASS)
- vLLM 0.36.1.dev0+g770a0d5ea (v0.36.0 line), torch 2.14.0+cu130.
- Args: tp=1, gpu_util=0.75, max_model_len=560000, max_num_batched_tokens=16384, max_num_seqs=10,
  kv_cache_dtype=fp8, prefix_caching+chunked_prefill on, qwen4 tool/reasoning parsers, no speculative.
- Evidence: `reports/stage_00/*` (24.17h soak, 290 cycles, 0 fail/OOM, contract 11/11).

## Candidate rules
- FP8 weights unchanged. No NVFP4/INT4/weight-modifying profiles in production.
- Every candidate runs on an isolated port/config/log; production :9000 untouched.
- One major variable at a time; A/B against baseline with identical prompts/sampling/max_tokens.
- Promotion requires: contract 11/11, tool+thinking pass, quality non-inferiority (declared before test),
  stability soak (S2>=12h candidate, S4>=24h, S6>=72h final), rollback verified.

## Planned candidates (priority order)
1. vLLM knob tuning (no behavior change): batching/seq limits within memory budget.
2. vLLM MTP: `--spec-method qwen4_exp_mtp` (model has MTP weights) — isolated test.
3. SGLang FP8 prototype (official image/cookbook) — isolated container/port.
4. DFlash2 / custom kernels — only if FP8-safe, audited, and justified (R3/R4 gate).

## Out of scope / blocked
- R5 untrusted images (pilcothink) — reject.
- Any change to student URL/key/alias/permission/gateway.
- Production cutover before S6 hard gates + 72h soak + rollback drill.
