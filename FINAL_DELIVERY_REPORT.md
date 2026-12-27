# FINAL DELIVERY REPORT — DGX Spark Qwen4-35B-A3B FP8 Optimization

Date: 2026-12-27 (CST)  |  Repo: `jushinpon/vLLM_installation_dgx_v22` (branch `v5-stage-gated`)
Framework: `idea-to-delivery` + `stage-gated-atdd` (loaded). Autonomous run per durable-all.

## 2026-12-28 01:00 CST — LIVE A/B UPDATE (vLLM FP8, 2h soaks per owner override)

Production was stopped on owner instruction and candidates were run one at a time on node13:8011 (same FP8 weights):
- **A0 baseline (no spec)**: c1 38.25 tok/s (two runs 38.25/38.26).
- **A2 MTP spec-tokens=1**: c1 **51.77/51.59 tok/s (+35%)**, TTFT p50 0.12 s, probes PASS, 2h soak 120/120 OK.
- **A3 MTP spec-tokens=2**: c1 50.89/50.75 tok/s, 2h soak 120/120 OK.
- **A4 MTP spec-tokens=3**: c1 50.86 tok/s, 2h soak 120/120 OK.
- Concurrency aggregate (c4/c10) is noisy (same config 240 vs 98 tok/s) -> no ranking claim; long-context prefill unchanged.
- Production restored to **A0 baseline** at 00:46: contract 11/11 PASS, probes PASS, watchdog PROBE_OK.
- Owner decides adoption. Report: `reports/stage_02/final_settings_report.md`; comparison: `BENCHMARK_COMPARISON.md`.

## Executive outcome
**Golden Baseline retained (no production cutover).** The existing FP8 vLLM service remains the production deployment because no alternative candidate could be *safely runtime-validated* on the single DGX Spark without a maintenance window, and no candidate passed S2-S6 hard gates. This satisfies the priority order (P0 compatibility, P1 stability, P2 quality > throughput).

## What is in production now (unchanged)
- Model: `Qwen/Qwen4-35B-A3B-FP8` (official, Apache-2.0, FP8) served as **`mel_llm`**.
- Path: `:9000` nginx (master) → node13:8000 vLLM. Students' URL/keys/alias/permission unchanged.
- Stack: vLLM `0.36.1.dev0+g770a0d5ea` (v0.36.0 line), torch 2.14.0+cu130, CUDA 13.0, driver 580.159.03, GB10 aarch64.
- Config: tp=1, gpu_util=0.75, max_model_len=560000, max_num_batched_tokens=16384, max_num_seqs=10, kv_cache_dtype=fp8, prefix_caching+chunked_prefill on, qwen4 tool/reasoning parsers, no speculative.
- Supervision: `vllm-mel.service` (node13, Restart=no) + watchdog cron (master, 2-min, single restart authority). S0 soak service disabled after PASS.

## Stage-by-stage status (evidence)

| Stage | Gate | Status | Evidence |
|---|---|---|---|
| S0 Golden Baseline Certification | G0 | **PASS** | `reports/stage_00/gate_decision.json` (24.17h soak, 290 cycles, 0 fail/OOM/crash, contract 11/11, tool+thinking PASS, backup+restore-to-temp verified) |
| S1 Research & Feasibility | G1 | **PASS** | `reports/stage_01/*` (18 sources ego-lite verified, compatibility matrix, risk register, SPEC addendum, tickets) |
| S2 Stable vLLM FP8 Optimization | G2 | **BLOCKED** (runtime) | prep+configs+harness done; no candidate run (single-GB10 93Gi/121Gi used, no maintenance window) |
| S3 SGLang FP8 Prototype | G3 | **BLOCKED** (runtime) | prototype plan verified; not runnable without stopping prod |
| S4 Advanced FP8 Acceleration | G4 | **UNSUPPORTED/BLOCKED** | DFlash2/community kernels not FP8-safe/audited for this HW; R5 image rejected |
| S5 Unified Benchmark | G5 | **PARTIAL/BLOCKED** | A0 measured (real); no other candidate runnable -> no fake matrix |
| S6 Qualification & 72h soak | G6 | **NOT MET** | 72h not completed (24.17h only); no new candidate qualified |
| S7 Delivery & Lifecycle | G7 | **PASS_WITH_LIMITATIONS** | docs/deliverables/skill/harness delivered; no unsafe cutover |

## Measured performance (real, A0 only)
- S14 (2026-12-26, streaming, 256 tok): single-user **37.2 tok/s**; 10-way aggregate **202.6 tok/s**; TTFT p95 @c=10 **0.65 s**; 110K prompt prefill **~6,358 prompt tok/s**.
- S0 post-soak spot (2026-12-27, non-stream, 80 tok, reasoning_effort=none): **28.53 tok/s median** (n=3, 200 OK). (Different method than S14; not a regression claim.)
- 128K-560K: max_model_len 560000 configured; 340K prompt smoke previously PASS (S8); 128K routine safe per S0/S8 evidence.

## Answers to the 14 required questions
1. **vLLM vs SGLang — which fits this DGX Spark now?** vLLM. It is the verified production baseline (S0 PASS). SGLang has official cookbook/playbook but was not runtime-validated here (CUDA/torch version fit + single-GPU memory constraint) -> no promotion.
2. **Most stable FP8 acceleration?** The current baseline: FP8 weights + FP8 KV cache + prefix caching + chunked prefill, no speculative. MTP (`qwen4_exp_mtp`) is the only plausible next candidate (weights present) but unproven.
3. **MTP vs DFlash2 for multi-user science?** MTP is more plausible/FP8-safe to test (model carries MTP weights; vLLM supports qwen4_exp_mtp). DFlash2 is UNSUPPORTED for this exact FP8+GB10 path (community recipes mix NVFP4/weight-changing artifacts). Neither runtime-validated here.
4. **Single-user tok/s gain?** No proven gain (no qualifying candidate). Baseline 37.2 tok/s (S14 method).
5. **Multi-user aggregate tok/s gain?** No proven gain. Baseline 202.6 tok/s @10-way (S14).
6. **128K/256K/512K context?** 560K configured; S8/S14 evidenced 340K/110K prompt handling; 128K safe. 256K/512K not re-benchmarked in this run (would need maintenance window for full matrix). 1M not attempted.
7. **Scientific reasoning quality degraded?** No evidence of degradation on baseline probes (math/tool/JSON/reasoning PASS). Full non-inferiority suite not executed (blocked by runtime window).
8. **Tool calling affected?** No. S0: tool_calls PASS; streaming/reasoning PASS; contract 11/11.
9. **72h soak passed?** No. 24.17h soak PASS (S0). 72h not completed.
10. **Which technologies rejected/blocked and why?** NVFP4/INT4/MXFP8 weight-changing (constraint). pilcothink image (R5 provenance). sunshinejnjn plugin (NVFP4/patching). MiaAI-Lab custom kernels (unaudited R3/R4, mixed lane). DFlash2 FP8-safe path unproven. SGLang/MTP runtime blocked by single-GB10 memory + no maintenance window.
11. **Formal deployment version?** Current Golden Baseline (A0): vLLM 0.36.1.dev0+g770a0d5ea, Qwen/Qwen4-35B-A3B-FP8, mel_llm, config per baseline_manifest.json.
12. **How to restore Golden Baseline?** See ROLLBACK_VALIDATION_REPORT.md / ROLLBACK_PLAN.md. Backups: `/local_opt/vllm-backup-v5/20261225T223922` and `/local_opt/vllm-backup-v5/golden_baseline_20261227T163413` (SHA256 verified).
13. **Client settings fully preserved?** Yes. URL/keys/alias `mel_llm`/permission.json unchanged; contract 11/11.

## Blockers (real)
- **B1 (critical):** single DGX Spark GB10, 93Gi used / 27Gi available while prod serves; cannot load second model for A/B or SGLang without stopping prod. Needs authorized maintenance window.
- **B2:** 72h final soak requires calendar time + stable window.
- **B3:** SGLang 1.0.1 vs CUDA 13.0/driver stack compatibility needs isolated validation.

## Deliverables produced
See repo root: FINAL_DELIVERY_REPORT.md, PRODUCTION_CONFIGURATION.md, BENCHMARK_COMPARISON.md, SCIENTIFIC_QUALITY_REPORT.md, FINAL_SOAK_REPORT.md, API_COMPATIBILITY_REPORT.md, ROLLBACK_VALIDATION_REPORT.md, VERIFIED_TECHNICAL_REFERENCES.md, KNOWN_LIMITATIONS.md, RETROSPECTIVE.md; plus `scripts/benchmark/bench_matrix.py`, `configs/*`, `reports/stage_00..07`, `skills/dgx-spark-fp8-production-optimizer/`.
