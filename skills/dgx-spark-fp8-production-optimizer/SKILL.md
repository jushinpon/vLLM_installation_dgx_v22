---
name: dgx-spark-fp8-production-optimizer
description: "Stage-gated FP8 inference optimizer for DGX Spark (GB10): verify baseline, research with ego-lite, A/B candidates in isolated ports, benchmark/soak, then promote only through hard gates."
---

# DGX Spark FP8 Production Optimizer

Use with `idea-to-delivery` + `stage-gated-atdd`. Goal: maximize real research throughput **without** breaking P0-P2.

## Non-negotiables
- Keep API URL/keys/model alias `mel_llm`/permission.json unchanged.
- FP8 weights only (no NVFP4/INT4/weight-modifying profile) unless owner approves.
- No prod change during active soak; no second model load on a memory-saturated single GPU without maintenance window.
- No fake benchmarks; no PASS without evidence.

## Workflow
1. **S0 Baseline**: harvest soak (`/root/soak_status.json`, samples), contract 11/11, tool+thinking probes, weight/launch/config manifest+SHA256, backup verify, rollback-to-temp.
2. **S1 Research** (ego-lite browser, mel_ai Profile 5): verify vLLM/SGLang/HF/NVIDIA/community sources; record `verified_sources.json`; classify R1-R5.
3. **S2 vLLM FP8**: isolated port candidate; one variable at a time (A1 control, A2 `qwen4_exp_mtp`, A3 batch knobs). Run contract+quality+bench+>=12h soak.
4. **S3 SGLang**: pinned image, isolated port, same FP8 weights; OpenAI-compat + tool+thinking + soak.
5. **S4 Advanced**: only FP8-safe/audited (reject R5, gate R3/R4).
6. **S5 Benchmark**: `scripts/benchmark/bench_matrix.py`; same prompts/sampling/max_tokens; >=3 runs; cold/warm noted.
7. **S6**: hard gates + >=72h soak + live rollback drill.
8. **S7**: promote only if gates pass; else retain Golden Baseline.

## Evidence
Per stage: stage_plan.md, acceptance tests, test_results.json, raw_logs/, review_report.md, gate_decision.json, stage_report.md.
 nunca