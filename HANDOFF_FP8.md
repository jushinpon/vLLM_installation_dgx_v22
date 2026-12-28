# HANDOFF

## Task
DGX Spark Qwen4-35B-A3B FP8 high-stability/high-throughput optimization (IDEAS.md, idea-to-delivery + stage-gated-atdd). Autonomous run.

## UPDATE 2026-12-28 01:00 CST — S2 live A/B completed (2h soaks, owner override)

- Production: restored **A0 baseline** (vllm-mel.service active, MainPID 423033, contract 11/11 at 00:46, probes PASS, watchdog PROBE_OK 00:48).
- Tested (node13:8011, same FP8 weights, isolated): A2 MTP-1, A3 MTP-2, A4 MTP-3 — each 2h soak (120 samples, 0 fail/OOM); probes PASS all.
- Numbers: c1 decode median A0 38.25 → A2 51.77 (+35%) / A3 50.89 / A4 50.86 (repeats stable ±0.3%). Concurrency agg noisy (A0 c10 240 vs 98) → no rank claim. 110K prompt prefill unchanged (~6.2K tok/s).
- Recommendation awaiting owner decision: **A2** (`--spec-method qwen4_exp_mtp --spec-tokens 1`). Report: `FINAL_SETTINGS_REPORT.md` / `reports/stage_02/final_settings_report.md`.
- To adopt: add the two args to `/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh` (backup first), `systemctl restart vllm-mel.service`, contract 11/11. Rollback = restore .bak_A0.

## UPDATE 2026-12-28 01:16 CST — A2 ADOPTED IN PRODUCTION (owner decision)

- Applied: `CMD+=(--spec-method 'qwen4_exp_mtp')` + `CMD+=(--spec-tokens '1')` in `/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh` (backup `/local_opt/vllm-backup-v5/pre_a2_20261228T011151/`; repo copy `configs/vllm_fp8/production/launch_vllm_v022_qwen35b_node13_A2.sh`).
- Verified live: Resolved architecture Qwen4ExpMTP, `SpeculativeConfig(method='mtp', num_spec_tokens=1)`, max_seq_len 560000, KV 2,437,879 tokens / 4.35x, Application startup complete, `contract passed=11 failed=0`, probes PASS, prod bench c1 median 51.65 tok/s (TTFT p50 0.126 s), watchdog PROBE_OK 01:16:08 (fail_count 0).
- max-model-len kept 560000. 320K was proposed by owner: technically OK (native max_position_embeddings 1,048,576) but not adopted — no measured benefit, and it would change /v1/models max_model_len (client-visible).
- Rollback to A0: restore the backup launch script, `systemctl restart vllm-mel.service`, run contract 11/11.

## UPDATE 2026-12-28 10:20 CST — multimodal enabled; docs updated

- Production now: A2 (MTP-1) + max-model-len 320000 + **vision enabled** (`--no-language-model-only --limit-mm-per-prompt '{"image":8}'`), deployed via repo pipeline (`deploy_qwen4_35b_a3b.sh --all`, repo defaulted to multimodal).
- Verified: vision warmup OK, model load 37.4 GiB, KV 2,258,934 tokens / 7.06x @320K, image through :9000 -> "Blue" (correct), contract 11/11, probes PASS, bench c1 52.37 tok/s.
- Repo: deploy_qwen4_35b_a3b.sh (multimodal args), manage_lab_...pl (no duplicate --limit-mm-per-prompt in watchdog template), docs updated (PRODUCTION_CONFIGURATION, AGENTS.md, DECISIONS ADR-0014, MEMORY_BUDGET, OOM_PREVENTION).
- Client note: reasoning fails with 400 when `chat_template_kwargs.enable_thinking=false` and `reasoning_effort=high` are sent together (Hermes config `mel_vllm-fast` provider sets enable_thinking false) - use mel_vllm-reasoning or drop enable_thinking.

## Current phase
All phases recorded done in `.durable-all/fp8.json` (S0 PASS; S1 PASS; S2-S6 prep done but runtime BLOCKED by real constraints; S7 deliverables produced). Golden Baseline retained in production.

## Key decisions
- ADR-0001..0007 in DECISIONS.md (FP8 state separate; S19 cutover deferred; no prod change during soak).
- Did NOT load a second model / stop prod: single GB10 93Gi/121Gi used, 27Gi available (measured). No maintenance window granted.
- Rejected R5 image (pilcothink); marked DFlash2/NVFP4/plugin paths UNSUPPORTED for FP8-only constraint.
- 14:40 V5 resume cron removed (superseded by FP8 plan); midcheck cron removed (soak already complete).

## Files changed (this run)
- IDEAS.md, DECISIONS.md, PROTECTED_SCOPE.md, STAGES.md, VERIFICATION_PLAN.md, REQUIREMENTS_TRACEABILITY.md, FP8_TASK_STATE.json
- reports/stage_00..07/*, configs/*, scripts/benchmark/bench_matrix.py
- FINAL_DELIVERY_REPORT.md + 9 deliverable docs + RETROSPECTIVE.md + SPEC_FP8_ADDENDUM.md + tickets/TICKETS.md
- skills/dgx-spark-fp8-production-optimizer/SKILL.md
- .durable-all/fp8.json

## Verification (real)
- `python E:/bundle_and_workbase/idea-to-delivery-skills/scripts/validate-ideas.py --project-root .` -> PASS
- master `/root/soak_status.json`: complete_24h true, elapsed_h 24.17, cycles 290, fail 0/0 (2026-12-27T14:00:31+08:00)
- `GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh` -> passed=11 failed=0
- bad token -> 401; /v1/models -> mel_llm 560000; tool call + reasoning probes PASS
- golden baseline backup SHA256 verified; restore-to-temp PASS
- git pushed: bb45d79, b5c1590 (+ final commit)

## Unfinished / blockers
- B1: single GB10 memory, no maintenance window -> S2/S3/S5 runtime A/B blocked.
- B2: 72h soak not met (24.17h only).
- Live rollback drill / reboot recovery not executed.

## Next step
Obtain maintenance window; run `scripts/benchmark/bench_matrix.py` + candidate A2 (qwen4_exp_mtp) on isolated port; if passes, 12h soak then S5/S6 72h soak + live rollback drill; only then S7 cutover. Otherwise keep A0.
