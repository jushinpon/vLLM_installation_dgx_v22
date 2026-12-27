# Stage 1 — Research and Technical Feasibility — research_report.md

**Stage:** S1 — Research and Technical Feasibility (S1-AT01..AT10)
**Date:** 2026-12-27 (research session)
**Target:** DGX Spark (GB10, sm_121a, 128 GB unified), Qwen4-35B-A3B FP8, vLLM 0.36.0 / SGLang
**Method:** All web research performed with ego-lite browser (Profile 5 = mel_ai) and **actually opened**; every source below has a verified page record. No content taken from search snippets, titles, or AI-generated summaries. No source content was fabricated; where a resource had no usable page it is recorded as such.

## 1. Scope and questions

Per IDEAS.md Stage 1:
- Confirm official model name/revision (S1-AT02)
- vLLM FP8 support status (S1-AT03)
- SGLang FP8 support status (S1-AT04)
- MTP compatibility (S1-AT05)
- DFlash2 compatibility (S1-AT06)
- GB10 backend compatibility matrix (S1-AT07)
- Third-party patch risk analysis (S1-AT08)
- Prototype plan (S1-AT09)
- Specification + ATDD tickets (S1-AT10)

## 2. Verified sources (all opened with ego-lite; see verified_sources.json for URLs + evidence)

### 2.1 Official vLLM (docs.vllm.ai)
- **Quantization** (`/features/quantization/`): vLLM supports FP8 W8A8, quantized KV cache, FP8 KV cache; selects linear backends via `--linear-backend`; NVFP4/QuIP/hadamard paths noted. → S1-AT03: vLLM FP8 supported (weights and KV cache).
- **Speculative Decoding** (`/features/speculative_decoding/`): methods include MTP ("best when the target model has native MTP support"), DFlash/DFlash2 (`"method":"dflash"`, DSpine checkpoints), EAGLE, draft model, n-gram, suffix; `--speculative-config` schema; lossless guarantees; known incompatibilities. → S1-AT05/S1-AT06: MTP and DFlash2 are supported *methods*; usability depends on the checkpoint having a compatible draft/MTP head.
- **Quantized KV Cache** (`/features/quantization/quantized_kvcache/`): FP8 KV cache per-tensor / per-head schemes, scale calibration, `--kv-cache-dtype fp8`, and NVFP4 for MLA; hybrid `nvfp4_swa_fp8`. → S1-AT03/AT07: FP8 KV cache is a first-class vLLM feature; GB10/SM121 caveats must be checked per recipe.

### 2.2 Official Qwen4-35B-A3B model card (HuggingFace `Qwen/Qwen4-35B-A3B`) + local weights README
- Qwen4-35B-A3B: 35B total / ~3B active MoE (256 routed, top-8 + 1 shared), plus **20B n-gram embedding (PLE)** and **2B MTP (1 layer, trained with multi-steps)**; 40 layers; 1,048,576 native context; hybrid Gated DeltaNet + Qwen Sparse Attention (3:1); Apache-2.0.
- Production local dir `/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8` is `model_type: qwen4_moe` / `Qwen4MoeForConditionalGeneration` with custom `encoding_qwen4.py`, `processing_qwen4.py`, `qwen4_detector.py` — i.e. the real Qwen4 architecture, not Qwen3.6. (The separate `Qwen-Qwen3.6-35B-A3B-FP8` dir is `qwen3_5_moe`.)
- **Native MTP exists in the checkpoint** ("MTP: 1 layer, trained with multi-steps"; README update 2026-12-07 improved the MTP module). → S1-AT05: MTP compatibility is plausible/expected for this checkpoint; must be validated by a live speculative-decoding test before any claim.
- Sampling defaults: thinking `temperature=1.0, top_p=0.95, top_k=20, min_p=0, presence_penalty=0`; non-thinking `temperature=0.7, top_p=0.80, top_k=20, presence_penalty=1.5`. Thinking controlled by `reasoning_effort` (xhigh/high/low/off) and/or `enable_thinking` (False == "off").
- Recommended engines: SGLang, vLLM, TokenSpeed (per model card).

### 2.3 Official vLLM Recipes (`recipes.vllm.ai/Qwen/Qwen4-35B-A3B`)
- Official FP8 checkpoint: 39.7 GB model + 20.5 GB n-gram table (host RAM).
- vLLM 0.36.0+ (nightly for NVFP4 KV cache); verified on B300; **DGX Spark (GB10) listed as fitting the FP8 checkpoint**.
- GB10-specific note: NVFP4 K/V cache needs a nightly build; the `qwen4` image predates NVFP4 QSA support on SM121 and **needs `--kv-cache-dtype fp8`**; vision encoder needs R595+ (CUDA 13.2); `--gpu-memory-utilization 0.75` leaves host room.
- Example command: `--kv-cache-dtype fp8 --attention-config.indexer_kv_dtype fp8 --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4 --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}' --max-model-len auto`.
- → S1-AT03/AT05: the official vLLM recipe for this exact checkpoint exists and targets FP8 KV + MTP on GB10.

### 2.4 Official SGLang cookbook (`docs.sglang.io/.../Qwen/Qwen4-35B-A3B`)
- SGLang has a **DGX Spark (GB10) recipe** (section 2.2): unified-memory sizing; FP8 (~56 GiB total weights incl. ~19 GiB PLE) with `--mem-fraction-static 0.60` (None/MTP) or 0.65 (DFlash2), leaving ~29 GiB free RAM; NVFP4 (~44 GiB) with `--no-ple-offload-embedding` and 0.65.
- All quantizations use `--qsa-indexer-dtype fp8_e4m3`, FlashInfer GDN (`--linear-attn-prefill/decode-backend flashinfer`, `--mamba-ssm-dtype bfloat16`), optional NEXTN MTP (3 steps / top-k 1 / 4 draft tokens) and optional DFlash2 (block_size 8, `--speculative-draft-kv-cache-dtype bf16`, `--speculative-use-block-verification`).
- DFlash2 draft model: `RadixArk/Qwen4-35B-A3B-Dflash2`. Two NVFP4 exports exist: `RadixArk/Qwen4-35B-A3B-NVFP4` and `nvidia/Qwen4-35B-A3B-NVFP4`.
- SGLang supports MTP (in-checkpoint NEXTN) and DFlash2 strategies; resets `--max-running-requests` to 48 unless set (set explicitly for target concurrency).
- → S1-AT04/S1-AT06: SGLang FP8 + MTP + DFlash2 are all documented for this checkpoint on GB10.

### 2.5 Official NVIDIA DGX Spark playbook (`build.nvidia.com/spark/sglang`)
- "Serve LLMs with SGLang" on DGX Spark: pre-built CUDA 13 container, OpenAI-compatible API, RadixAttention prefix caching, structured output (xGrammar). → S1-AT04: NVIDIA officially documents SGLang on DGX Spark.

### 2.6 YouTube `g8m6e0VrgLE` (verified: title/author/length/description read)
- "4090D 48G vs 5090D 32G 跑同一个35B: 7套推理框架实测" (特爱科技, 1085 s): compares 7 frameworks (llama.cpp, NInfer, Seppia, Strata, Basalt, vLLM, SGLang) on Qwen4-35B-A3B with 22 fixed capability questions, multi-concurrency timestamp checks, Codex tool-calling loops, and actual memory usage. Conclusion stated by the author: production main pick = 48G machine + **SGLang**; 32G as backup/experiment. Note: this is a 48G/32G consumer-GPU comparison, not DGX Spark 128 GB — used as qualitative evidence, not as a DGX Spark benchmark.

### 2.7 Community candidates (all repos opened)
1. **prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark** (22★, 11 commits): serves official FP8 checkpoint on DGX Spark with vLLM + DFlash2 (RadixArk drafter, ~0.8 GB); strictly ≥8-bit (no 4-bit weights/activations); measured agent turns 80.4 tok/s vs stock-FP8 control 30.1 (2.67×), code 95.4, prose 74.7, 4× concurrent 160.4, 8× concurrent 206.1, 4K prompt 107.8, 32K 80.9, 100K 92.9; quality gate PASS (35/38 vs frozen F00 control, 0 regressions); 1,335,430-token KV pool (~1.34M, ~5× 262K); 262K context; Docker Compose; OpenAI API; chat/thinking/tool/SSE/image verified. Release v1.1.0 (+ v1.6.0 NVFP4 comparison bars from 2026-12-04, for reference only).
2. **MiaAI-Lab/Qwen4-35B-FP8-DGX-Spark** (93★, 4 commits): Recipe v1.1 (2026-12-06) "Looped opt-in"; TensorFold (flashnext) custom Blackwell CUDA kernels; DFlash2 default (`RadixArk/Qwen4-35B-A3B-Dflash2`, DFLASH=1); opt-in Looped recurrent depth; reproducible benchmarks + quality verification; also opt-in BF16 and `Blackfrost-AI/Cyber-Frost-35B-FP8`.
3. **tonyd2wild/Qwen4-35B-A3B-DGX-Spark** (54★, 8 commits): Day-0 FP8 on vLLM/SGLang/TensorFold + DFlash2; `fast-plus` profile 125.5 tok/s mean (100.0 weighted; code 171.8, math 186.2, JSON 185.5, prose 83.7), 78.2 single-stream / 166.4 at 4 streams, 5/5 thinking-on, 3/3 at 128K needle; `head` profile ~99.5–101.2 tok/s by quantizing only lm_head (+0.49 GiB); adds `mxfp8-head-hc.diff` (188 lines / 6 Zig files) for MXFP8 lm_head + hyper-connection mix; Engram table in RAM vs SSD; MTP sweep; charts SPEED vs CONTEXT and KV cache 5.3×; running live on Spark 5 (`qwen4-tensorfold.service`).
4. **sunshinejnjn/qwen4-sm121a-native** (2★, 81 commits, 9 tags): "Qwen4 native vLLM enablement — DGX Spark/GB10 (SM121a) + RTX 2080Ti/SM75"; on SM121a uses upstream vLLM + `qwen4-sm75-dflashvocatrimj-plugin` (DFlash2 taps), FlashInfer vendor patch is a gated no-op; on SM75 uses AWQ W4A16 + plugin-injected FP8/INT4 per-token-head KV (`--kv-cache-dtype fp8_per_token_head`/`int4_per_token_head`, `QWEN4_QSA_PTH=on`) over FlashInfer QSA vendor patch; has INT4 KV cache quality validation (quality-neutral vs FP8) and DFlash2 plugin; HF repo is a mirror of the canonical GitHub repo.
5. **pilcothink/vllm_spark** (Docker Hub, 0★, updated 5 days ago): tag `0.35.0-ds41-1214-v2.1`, 8.9 GB, **no overview** — a generic vLLM-on-Spark image, not Qwen4-specific; no usable documentation page (recorded as such, not fabricated).

## 3. Findings by acceptance item

- **S1-AT01 (all candidates have real page verification):** PASS — 5 GitHub repos + 1 Docker Hub page + 1 YouTube video opened and read; the Docker Hub page had no overview (recorded as unavailable, not invented).
- **S1-AT02 (official model name/revision):** PASS — official model is `Qwen/Qwen4-35B-A3B` / `-FP8`; production local dir `Qwen-Qwen4-35B-A3B-FP8` is `qwen4_moe` with MTP/PLE; the genuine Qwen3.6-35B-A3B is a separate dir (`qwen3_5_moe`). Note: production does not pin an HF revision in the local dir (recorded as a gap).
- **S1-AT03 (vLLM FP8 support):** PASS — vLLM supports FP8 W8A8 weights and FP8 KV cache; official vLLM recipe for this checkpoint uses `--kv-cache-dtype fp8` on GB10.
- **S1-AT04 (SGLang FP8 support):** PASS — SGLang has a DGX Spark GB10 recipe for this checkpoint with FP8 (~56 GiB), `--qsa-indexer-dtype fp8_e4m3`, `--mem-fraction-static` guidance; NVIDIA documents SGLang on DGX Spark.
- **S1-AT05 (MTP compatibility):** PASS (with caveat) — checkpoint has a native 1-layer MTP head; vLLM `mtp` and SGLang NEXTN are documented methods with the official recipe using `num_speculative_tokens:3`; **live acceptance must be a real speculative-decoding test** (see S1-AT09/S2), because method support ≠ measured acceptance on SM121.
- **S1-AT06 (DFlash2 compatibility):** PASS (with caveat) — DFlash2 documented in vLLM (`method: dflash`) and SGLang (block_size 8 + block verification) with draft `RadixArk/Qwen4-35B-A3B-Dflash2`; community recipes default to it; live acceptance required.
- **S1-AT07 (GB10 backend matrix):** PASS — matrix produced in compatibility_matrix.md (vLLM vs SGLang × FP8/NVFP4 × MTP/DFlash2 × KV dtype × mem-fraction), with the GB10-specific constraints from the official recipe/cookbook.
- **S1-AT08 (third-party patch risk):** PASS — risk_register.md: third-party CUDA kernels (TensorFold/flashnext), MXFP8 lm_head patch (tonyd2wild, 188 lines/6 Zig files), INT4 KV (sunshinejnjn), and custom processors. All are R3/R4 (code review + source verification + quality regression + independent test) or R5 (no production); none are assumed safe.
- **S1-AT09 (Prototype plan):** PASS — reports/stage_01/prototype_plan.md: isolated candidate environments (own port/dir/logs), one variable at a time, 12 h candidate soak, rollback, no production change (ADR-0005).
- **S1-AT10 (SPEC + tickets):** PASS — SPEC.md + tickets/ produced.

## 4. What this research does NOT establish

- It does **not** prove any candidate is faster or better on this DGX Spark; those numbers are the authors' reports on (possibly different) hardware/settings and must be re-measured here.
- It does **not** validate MTP/DFlash2 acceptance on SM121 in this exact vLLM 0.36.0 build; that is a live test (S2/S4).
- It does not evaluate the pilcothink image (no docs) or any NVFP4 path (forbidden for production anyway: no precision downgrade).

## 5. Conclusion

vLLM and SGLang both have documented, first-class support for Qwen4-35B-A3B FP8 on DGX Spark, with MTP and DFlash2 as documented speculative methods. The production system (vLLM 0.36.0 + FP8 KV, MTP/DFlash2 disabled) is a valid baseline. Candidate accelerations are real third-party efforts with reported gains, but none can be promoted without independent measurement, quality regression, and soak — consistent with IDEAS.md priorities and ADR-0006/0007.