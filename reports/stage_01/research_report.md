# Stage 1 — Research & Technical Feasibility Report (DGX Spark GB10, Qwen4-35B-A3B FP8)

Date: 2026-12-27 (CST)  |  Method: ego-lite browser (mel_ai Profile 5) live verification + local node13 checks
Status: evidence-backed research; no production changes.

## 1) Scope / question
Can we safely improve throughput/latency for **Qwen/Qwen4-35B-A3B-FP8** on **one DGX Spark GB10 (128GB unified, aarch64, CUDA 13.0, driver 580.159.03)** while preserving: API URL/Key/alias `mel_llm`/permission.json compatibility, FP8 weights, stability, and scientific quality?

## 2) Verified official facts (high confidence)

- **Model (official):** `Qwen/Qwen4-35B-A3B-FP8` exists on Hugging Face (Apache-2.0, FP8 safetensors, 33 shards locally). Model card states MTP module updated 2026/12/07 to improve generation speed; *main model weights unchanged* (quality unaffected claim by vendor). (SRC-14)
- **Base model:** `Qwen/Qwen4-35B-A3B` (BF16) same family/license/MTP note. (SRC-15)
- **vLLM support signal:** vLLM docs list FP8 quantization and speculative decoding methods incl. MTP/EAGLE/DFlash/DFlash2/DSpark; releases mention Qwen4 MoE + DGX Spark recipes. Local vLLM `0.36.1.dev0+g770a0d5ea` exposes `--spec-method qwen4_exp_mtp` and `dflash` among others and serves the model in production (`mel_llm`, 560000 ctx). (SRC-01/02/16, LOC-01/04)
- **SGLang support signal:** SGLang releases/docs show Qwen4-35B-A3B cookbook/card and DGX Spark SGLang playbook exists on NVIDIA build site. SGLang 1.0.1 release notes require PyTorch 2.15 / CUDA 13.4 for that release line. (SRC-03/04/05)
- **NVIDIA DGX Spark playbooks exist** for vLLM and SGLang (reachable). (SRC-05/06)
- **Local model contains MTP weights** (`mtp.*` keys present, 1565 mtp-related weight keys) and config is `qwen4_moe` / `Qwen4MoeForConditionalGeneration` FP8 block-quantized. (LOC-02)

## 3) Community candidates (verified reachable; NOT production-trusted)

| Candidate | What it claims | FP8-only? | Risk |
|---|---|---:|---|
| prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark | 80.4 tok/s agent turns on 1x DGX Spark GB10, FP8 checkpoint, vLLM | Yes (claims 8-bit+) | R3 (third-party recipe/scripts) |
| MiaAI-Lab/Qwen4-35B-FP8-DGX-Spark | FP8 + custom sm_121 kernels + DFlash2 default + 512K default/1M max claim | Mixed (has Cyber-Frost lane) | R3/R4 (custom kernels) |
| tonyd2wild/Qwen4-35B-A3B-DGX-Spark | Day-0 FP8 vLLM SPEED/CONTEXT + MTP sweep; later NVFP4/TensorFold/MXFP8 profiles | Mixed | R3/R4; FP8-only subset only |
| sunshinejnjn/qwen4-sm121a-native | Qwen4 on GB10 SM121a via plugin; NVFP4-focused | No (NVFP4-focused) | R4/UNSUPPORTED for FP8 constraint |
| pilcothink/vllm_spark Docker image | prebuilt vLLM image for Spark | Unknown | R5 (provenance insufficient) |

**YouTube (SRC-13):** verified but **mismatched** (4090D vs 5090D, not DGX Spark) — no usable evidence.

## 4) Feasibility conclusion (by priority)

- **P0/P1/P2 compatible path (feasible, low risk):** keep current vLLM FP8 baseline; tune only *supported* vLLM runtime knobs with A/B evidence (max-num-seqs, batching, prefix-cache already on, chunked prefill already on, FP8 KV already on, attention backend selectable) — no weight change.
- **MTP (feasible to test, medium risk):** model ships MTP weights and vLLM exposes `qwen4_exp_mtp`; but enabling speculative decoding changes scheduler/latency behavior and must pass quality+tool+soak gates. Test as isolated candidate on a separate port first (never production in-place).
- **DFlash2 (technically visible, higher risk/unclear fit):** vLLM supports `dflash` method name, but Qwen4-specific DFlash2 drafter/checkpoint/recipe for *this exact FP8 model on GB10* is community-driven (MiaAI-Lab/TensorFold/NVFP4 ecosystems mix). Treat as **R3/R4 experimental**; only attempt after MTP/baseline tuning and only with FP8-safe artifacts.
- **SGLang (feasible to prototype, migration risk):** official docs/cookbook exists, but SGLang 1.0.1 release notes show CUDA 13.4 / PyTorch 2.15 line; our node runs CUDA 13.0 driver stack and production is already stable on vLLM. SGLang prototype is **worth Stage 3** only in an isolated env with pinned image; keep vLLM as default. Do not replace production.
- **NVFP4/weight-changing fast profiles:** **UNSUPPORTED by project constraint** (FP8 must remain).

## 5) GB10/stack reality (local)
- GB10, driver 580.159.03, CUDA 13.0, aarch64, Ubuntu 24.04.4, vLLM 0.36.1.dev0+g770a0d5ea, torch 2.14.0+cu130.
- Production: `mel_llm` on node13:8000, nginx :9000, contract 11/11, tool+thinking OK, 24h soak PASS (S0). No sglang installed.

## 6) Recommendation (next stages)
1. **S2 (vLLM FP8, same weights):** baseline measurement → test low-risk knobs one at a time (concurrency/batching/`--max-num-batched-tokens`/`--kv-cache-dtype` already fp8/`--enable-chunked-prefill` tuning) → evaluate MTP (`qwen4_exp_mtp`) in isolated port with correctness+tool+quality+soak. 
2. **S3 (SGLang prototype):** only after S2 baseline; run in separate container/port; verify OpenAI compat + tool calling + thinking + context; compare fairly.
3. **S4:** only if S2/S3 shows headroom; reject R5 images; audit any R3/R4 patch.
4. **Never** switch production alias/URL/keys/permissions; only S7 after S6 hard gates.

## 7) Evidence / limits
- Evidence: `reports/stage_01/verified_sources.json`, raw logs `s1_sources_a/b.json`.
- Limits: NVIDIA playbook pages and some HF card bodies were partially extracted (dynamic pages); claims recorded as reachable/limited where not fully captured. No community benchmark numbers are accepted as our results.
