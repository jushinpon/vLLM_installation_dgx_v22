# Stage 1 — Stage Report (Research and Technical Feasibility)

**Stage:** S1 — Research and Technical Feasibility
**Stage ID:** S1
**Status:** **PASS** (Gate G1 PASS — S1-AT01..AT10 satisfied; live MTP/DFlash2 *acceptance* deferred to S2/S4 by ADR-0009)
**Date:** 2026-12-27
**Framework:** idea-to-delivery + stage-gated-atdd

## 1. Objective

Investigate official and community sources for Qwen4-35B-A3B FP8 on DGX Spark, confirm vLLM/SGLang FP8 + MTP + DFlash2 support, build the GB10 compatibility matrix and third-party risk analysis, and produce a prototype plan + SPEC + tickets. Do **not** modify production.

## 2. What was done (all web research via ego-lite, Profile 5 = mel_ai, pages actually opened)

- Official: vLLM Quantization, Speculative Decoding, Quantized KV Cache; Qwen4-35B-A3B model card; vLLM Recipes (Qwen4-35B-A3B); SGLang Cookbook (DGX Spark section); NVIDIA DGX Spark SGLang playbook.
- Community: prestonlogan (22★), MiaAI-Lab (93★), tonyd2wild (54★), sunshinejnjn (2★) repos; pilcothink Docker Hub (no overview); YouTube g8m6e0VrgLE (title/author/length/description read).
- Local inspection on node13: production dir `Qwen-Qwen4-35B-A3B-FP8` is `qwen4_moe`/`Qwen4MoeForConditionalGeneration` with custom encoding/processing scripts and a native MTP config; a separate `Qwen-Qwen3.6-35B-A3B-FP8` (`qwen3_5_moe`) exists.

## 3. Acceptance results (S1-AT01..AT10)

| ID | Test | Result | Evidence |
|---|---|---|---|
| AT01 | all candidates have real page verification | PASS | verified_sources.json (5 repos + Docker Hub + YouTube; Docker Hub had no overview — recorded) |
| AT02 | official model name/revision | PASS | Qwen/Qwen4-35B-A3B(-FP8); local qwen4_moe; Qwen3.6 separate |
| AT03 | vLLM FP8 support | PASS | docs quantization + quantized KV + recipe (GB10 fp8 KV) |
| AT04 | SGLang FP8 support | PASS | SGLang cookbook GB10 recipe + NVIDIA playbook |
| AT05 | MTP compatibility | PASS (docs) / live acceptance deferred | checkpoint native MTP; vLLM/SGLang methods; ADR-0009 |
| AT06 | DFlash2 compatibility | PASS (docs) / live acceptance deferred | draft repo; vLLM `dflash`/SGLang block 8; ADR-0009 |
| AT07 | GB10 compatibility matrix | PASS | compatibility_matrix.md |
| AT08 | third-party patch risk analysis | PASS | risk_register.md (R1–R5) |
| AT09 | prototype plan | PASS | prototype_plan.md (P1–P4) |
| AT10 | SPEC + tickets + ADRs | PASS | SPEC.md, tickets/, adr/ |

Note on AT05/AT06: marked PASS for *documentation/compatibility assessment*; they are explicitly **not** PASS for measured performance/acceptance. That live acceptance is a S2/S4 task (ADR-0009). No test was marked PASS without evidence; the deferral is recorded, not hidden.

## 4. Deliverables

- `reports/stage_01/research_report.md`
- `reports/stage_01/verified_sources.json`
- `reports/stage_01/compatibility_matrix.md`
- `reports/stage_01/risk_register.md`
- `reports/stage_01/prototype_plan.md`
- `reports/stage_01/SPEC.md`
- `reports/stage_01/tickets/README.md`
- `reports/stage_01/adr/README.md` (ADR-0008..0011)
- `reports/stage_01/gate_decision.json`, `reports/stage_01/stage_report.md` (this file)
- `DECISIONS.md` updated (ADR-0008..0011)
- `FP8_TASK_STATE.json` S1 → PASS

## 5. Protected invariants / constraints honored

- No production change, no alias/URL/key/permission change; no S17/S19; no V5 cutover (ADR-0004).
- No secrets in git/logs/evidence; no precision downgrade; no unverified Nightly/Main substitution.
- Candidate work remains isolated (ADR-0005); comparisons use fair protocol (ADR-0007).
- Not started (per task scope): V5 S17/S19, S2+ execution.

## 6. Limitations / honest notes

- Community throughput numbers are author-reported; not re-measured here (must be in S2/S4).
- The YouTube source is a 48G/32G consumer-GPU comparison, not DGX Spark; used as qualitative context only.
- pilcothink image had no usable documentation; recorded as unavailable, not fabricated.
- MTP/DFlash2 live acceptance on SM121 is an open measurement (see DECISIONS open questions).

## 7. Gate G1 decision

**PASS** for Stage 1 (research/feasibility, deliverables, risk analysis, prototype plan, SPEC/tickets/ADRs). S2+ execution not started per task scope. See `gate_decision.json`.