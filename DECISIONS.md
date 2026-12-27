# DECISIONS.md — decision log (ADR index) for fp8_optimization

| ADR | Date (CST) | Decision | Status |
|---|---|---|---|
| ADR-0001 | 2026-12-26 | FP8 project state lives in `FP8_TASK_STATE.json`; V5 `TASK_STATE.json` and `.durable-all/state.json` are not overwritten (V5 run still finishing S16). Same repository and structure. | accepted |
| ADR-0002 | 2026-12-26 | Golden Baseline = the running production system: vLLM v0.36.0 (`0.36.1.dev0+g770a0d5ea`) + `Qwen-Qwen4-35B-A3B-FP8` served as `mel_llm` on node13:8000 behind nginx `:9000`, gpu 0.75 / max-model-len 560000 / max-num-seqs 10 / kv fp8. | accepted |
| ADR-0003 | 2026-12-26 | Current soak (`vllm-soak.service`, started 13:55:30, 24.1 h) is the Stage 0 soak source. S0 stays IN_PROGRESS until `complete_24h` is true; no production parameter changes before that. | accepted |
| ADR-0004 | 2026-12-26 | V5 S19 cutover (`:9000 → gate → Bifrost`) is **deferred/not executed**: the FP8 plan keeps the existing gateway path until S6/S7; the V5 resume cron is updated to stop after S16 harvest. Gate/Bifrost stay as validated candidate path on `:8008`. | accepted |
| ADR-0005 | 2026-12-26 | Candidates (MTP, other kernels, SGLang) are tested only in separate environments (own port/dir/logs). Single DGX Spark: alternate model loads are maintenance-window or verified no-production-overlap only. | accepted |
| ADR-0006 | 2026-12-26 | SGLang will be attempted on official DGX Spark image/instructions (Stage 3) or marked UNSUPPORTED with evidence. vLLM stays golden until a candidate beats it on the weighted ranking and passes all Hard Gates. | accepted |
| ADR-0007 | 2026-12-26 | No MTP / speculative change is applied to production before S4/S5 evidence; baseline measurements for any comparison use the same prompts, template, sampling and max_tokens. | accepted |
| ADR-0008 | 2026-12-27 | Stage 1 research completed: vLLM and SGLang both have documented FP8 + MTP + DFlash2 support for Qwen4-35B-A3B on DGX Spark; NO candidate promoted; production stays vLLM 0.36.0 + FP8 KV, MTP/DFlash2 off. | accepted |
| ADR-0009 | 2026-12-27 | MTP/DFlash2 treated as available methods, not enabled features; any enablement requires a live isolated acceptance test (acceptance length, drift/quality, throughput) on sm_121a with rollback. | accepted |
| ADR-0010 | 2026-12-27 | SGLang is prototyped in isolation (P3, own port/dir/logs) and is not a production replacement in S1/S2; vLLM stays golden until a candidate beats it on weighted ranking and passes all Hard Gates (ADR-0006). | accepted |
| ADR-0011 | 2026-12-27 | Third-party kernels/patches (TensorFold, MXFP8 lm_head patch, INT4/per-token-head KV, FlashInfer vendor patch) are R3/R4 at best, requiring code review + source verification + quality regression + correctness + independent test (+24h soak for S4). R5 (NVFP4 production, undocumented images, precision downgrade) never enters production. | accepted |
| ADR-0008 | 2026-12-27 | Owner override: candidate soak = **2 h** each (replaces 12/24/72 h in IDEAS for this run); final settings report due 2026-12-28 02:00 CST; owner makes the final adoption choice. Production vllm-mel stopped on owner instruction so candidates can occupy the single GB10 one at a time (watchdog kept quiet by maintenance marker). | accepted |
| ADR-0009 | 2026-12-27 | Candidate A2 = vLLM + `--spec-method qwen4_exp_mtp --spec-tokens 1` on node13:8011 (same FP8 weights, same other args as A0). Planned A3 = same with `--spec-tokens 2`. Baseline A0 re-measured with the same harness after A2 for a fair comparison. | accepted |

| ADR-0012 | 2026-12-28 | **Owner decision: adopt A2 in production** — `--spec-method qwen4_exp_mtp --spec-tokens 1` added to `/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh` (backup `/local_opt/vllm-backup-v5/pre_a2_20261228T011151/`). max-model-len kept **560000** (validated baseline; model native 1,048,576). Verified: Qwen4ExpMTP, spec_tokens=1, KV 2,437,879 tokens / 4.35x, contract 11/11, probes PASS, prod bench c1 median 51.65 tok/s, watchdog PROBE_OK. Proposal to use 320K max context: feasible but no measured benefit, not adopted (awaiting explicit instruction). | accepted |

## Open questions (to resolve with measurements, not guesses)

- Can MTP be enabled on Qwen4-35B-A3B with a Qwen4-native MTP head? (deployer currently allows dflash / qwen3_*_mtp only)
- Does SGLang support Qwen4-35B-A3B FP8 on GB10 (sm121a) with OpenAI-compatible API? (Stage 1 research)
