# Stage 01 — Research and Technical Feasibility — stage_plan.md

Status: IN_PROGRESS (2026-12-27T16:45+08:00)
Prereq: S0 PASS (gate_decision.json). No production changes.

## Objective
Verify official/community sources for Qwen4-35B-A3B FP8 optimization on DGX Spark (GB10, aarch64, 128GB unified, CUDA 13, driver 580.159.03) and produce a compatibility matrix, risk register, SPEC/tickets/ADR inputs.

## ATDD (S1-AT01..AT10)
- S1-AT01 all candidate resources have actual web verification record (ego-lite browser)
- S1-AT02 confirm target model official name & revision
- S1-AT03 confirm vLLM FP8 support status
- S1-AT04 confirm SGLang FP8 support status
- S1-AT05 confirm MTP compatibility
- S1-AT06 confirm DFlash2 compatibility
- S1-AT07 complete GB10 backend compatibility matrix
- S1-AT08 complete third-party patch risk analysis
- S1-AT09 complete Prototype Plan
- S1-AT10 complete Specification & follow-up ATDD Tickets

## Sources to verify (IDEAS.md)
Official: https://github.com/vllm-project/vllm, https://docs.vllm.ai/, https://github.com/sgl-project/sglang, https://docs.sglang.io/, https://build.nvidia.com/spark/sglang, https://forums.developer.nvidia.com/
Community: prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark, MiaAI-Lab/Qwen4-35B-FP8-DGX-Spark, tonyd2wild/Qwen4-35B-A3B-DGX-Spark, sunshinejnjn/qwen4-sm121a-native, hub.docker.com/r/pilcothink/vllm_spark
YouTube: https://youtu.be/g8m6e0VrgLE (record only if accessible; do not fabricate)

## Method
- Use `ego-browser nodejs` (Profile 5 mel_ai) to open each URL, capture title/status/key facts.
- Cross-check with live local environment (node13) for actual versions.
- Mark UNSUPPORTED where evidence is absent/negative; never guess.
