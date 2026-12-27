# Stage 1 — Prototype Plan (S1-AT09)

**Date:** 2026-12-27
**Principle:** Test one main variable at a time, in isolated environments, never touching production (`:9000` → node13:8000). See ADR-0005 (isolated candidate environments) and ADR-0007 (fair comparison protocol).

## 1. Candidate prototypes (in priority order by risk/effort)

### P1 — vLLM stock + MTP (lowest risk, official recipe)
- Env: separate port (e.g. `:8010`) on node13, separate log dir, same vLLM 0.36.0 install (no reinstall), same weights dir read-only.
- Variable: add `--speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}'` (keep everything else identical to baseline launch args).
- Compare vs golden baseline (S14 protocol): single-user tok/s, aggregate c=10, TTFT/ITL, acceptance length, quality (fixed prompts), tool/thinking probes.
- Soak: 12 h candidate soak (S2-AT08) if it passes functional gates; else stop.
- Rollback: stop candidate process; production untouched (it is a separate port).

### P2 — vLLM stock + DFlash2 (medium risk, needs draft model)
- Env: separate port `:8011`; download pinned `RadixArk/Qwen4-35B-A3B-Dflash2` (~0.8 GB) to a scratch cache (not production model dir).
- Variable: `--speculative-config '{"method":"dflash","model":"<draft>","num_speculative_tokens":3,...}'` with FP8 verifier/draft LM head options per recipe.
- Compare as P1; additionally compare block verification on/off; check acceptance length and any drift.
- Soak: 12 h candidate soak.

### P3 — SGLang FP8 on DGX Spark (separate engine, medium-high setup risk)
- Env: independent SGLang install/container, own port `:8020`, own config dir/logs; must not disturb existing vLLM install.
- Variable: official GB10 FP8 recipe (`--qsa-indexer-dtype fp8_e4m3`, `--mem-fraction-static 0.60` None/MTP or `0.65` DFlash2, explicit `--max-running-requests`).
- Strategy variants: None, MTP (NEXTN), DFlash2 (block 8 + block verification) — one at a time.
- Compare vs golden baseline on the S14/S5 protocol; verify API contract 11/11, tool/thinking, streaming, long context, prefix-cache correctness/no cross-user leakage.
- Soak: 12 h candidate soak (S3-AT09) for the chosen strategy.

### P4 — Third-party kernel/patch acceleration (highest risk, S4 scope)
- Env: isolated build/container with the patch (TensorFold/flashnext or mxfp8-head patch), own port.
- Preconditions: code review (R3/R4), source verification, quality regression, correctness (no NaN/Inf), tool/thinking/long-context/multi-user, 24 h candidate soak (S4-AT09).
- Not started in S1; gated by S2/S3 results and risk register approvals.

## 2. Prototype execution rules
1. One primary variable per prototype; all other launch args identical to the golden baseline where applicable.
2. Isolated port/directory/logs; production path never touched (ADR-0005).
3. Fair comparison: same prompts dataset, chat template semantics, sampling, output limits; cold/warm cache noted; 3 repetitions; report mean/median/spread (IDEAS.md Stage 5 fairness).
4. Every prototype must pass: API contract 11/11, tool calling, thinking, streaming, long context, no OOM/crash, rollback-to-baseline feasible.
5. No precision downgrade (no NVFP4/INT4 weights) in any prototype aimed at production.
6. If a prototype cannot run safely alongside production, schedule a maintenance window or mark UNSUPPORTED with evidence — do not force it.
7. Production students keep working on `:9000` unchanged at all times.

## 3. Decision gate after prototypes
- A candidate advances only if it beats the golden baseline on the weighted criteria (quality/stability/aggregate/long-context/agent/single-user per IDEAS.md), passes all functional/soak/rollback gates, and has a verified rollback path.
- If none qualifies, keep the golden baseline (vLLM 0.36.0 + FP8, MTP/DFlash2 off) and document why.

## 4. Resources / constraints
- Single DGX Spark: candidates are alternate loads → maintenance window or verified no-overlap only.
- No host reboot; no production parameter changes in S1.
- Secrets: never in logs/evidence; only hashes.