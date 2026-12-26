# Stage 00 — Golden Baseline Certification — stage_plan.md

Status: **IN_PROGRESS** (entry 2026-12-26T23:40+08:00)
Prerequisites: none.
Protected invariants in force: see PROTECTED_SCOPE.md (no production change while soak runs).

## Objective

Complete the in-flight FP8 soak and certify a reproducible, verifiable, rollback-able Golden Baseline
for the current production vLLM + Qwen4-35B-A3B-FP8 (`mel_llm`) deployment.

## Fact base at entry (measured, not assumed)

- Soak: `vllm-soak.service` (master), start `2026-12-26 13:55:30 CST`, `SOAK_HOURS=24.1`; at 23:37 CST
  `elapsed_h=9.67`, `cycles=117`, `fail_public=0`, `fail_candidate=0`, `complete_24h=false`
  (`/root/soak_status.json`). Due: 2026-12-27 13:55:30 CST → script exit ~14:01.
- Production path verified 2026-12-26 14:00 CST: `:9000` contract 11/11, `:8008` contract 11/11,
  `/v1/models` = `mel_llm` max_model_len 560000, chat 200.
- Stack: vLLM `0.36.1.dev0+g770a0d5ea.d20261225` (tag v0.36.0), Python 3.12.3 on node13,
  CUDA/GB10 per S06 evidence; weight dir `/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8`;
  launch args in `/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh`.

## ATDD tests (S0-AT01..S0-AT10)

| ID | Test | Implementation | Status |
|---|---|---|---|
| S0-AT01 | soak start/end/conditions | read soak_status + record config snapshot (args, versions) | PENDING (soak running) |
| S0-AT02 | no unexpected OOM | samples dmesg_oom_kills / vllm_oom_lines == 0 + end scan | PENDING (0 so far) |
| S0-AT03 | no unexpected crash | MainPID constant in samples, watchdog RESTART lines == 0, `vllm-mel` active | PENDING (0 so far) |
| S0-AT04 | no GPU/CUDA/driver fatal | vLLM log scan + journal Xid/NVRM errors + `nvidia-smi` health | PENDING |
| S0-AT05 | API auth & permission tests | contract 11/11 `:9000` + negative auth (bad token 401) + students_tokens hash vs entry | PENDING (rerun after soak) |
| S0-AT06 | model alias identical | `/v1/models` == `mel_llm` | PENDING |
| S0-AT07 | tool calling + thinking | tools probe + reasoning_effort=high probe | PENDING |
| S0-AT08 | reproducible benchmark | rerun S14 harness (same prompts/max_tokens) — after soak end | PENDING |
| S0-AT09 | Golden Baseline backup | `/local_opt/vllm-backup-v5/golden_baseline_<ts>/` manifest + checksums, root-only | PENDING |
| S0-AT10 | rollback feasible | verify backup SHA256SUMS + checksum-verified restore in temp dir; live rollback test in maintenance window only | PENDING |

## Deliverables

- baseline_manifest.json (git sha, image/digest if container, model revision+checksum, CUDA, driver,
  vLLM, python packages, launch args, GPU/KV config, max context, max concurrent, contract)
- baseline_benchmark.json (S14-compatible rerun)
- baseline_soak_report.md
- api_compatibility_contract.md (from API_CONTRACT.md + live contract run)
- rollback_manifest.json

## Gate G0 rule

PASS only when S0-AT01..AT10 all PASS with evidence (soak `complete_24h` true, zero anomalies,
benchmark reproducible, rollback verified). No production changes before.

## Procedure (when soak completes)

1. Verify `/root/soak_status.json` complete_24h + summarize `/root/soak_samples.jsonl`; copy to
   `reports/stage_00/raw_logs/`; write baseline_soak_report.md.
2. `systemctl disable --now vllm-soak.service`; remove synthetic `s16soak` student (students back to 20).
3. Collect manifest (read-only): versions, sha256 of weight safetensors index/files, launch args,
   config files; write baseline_manifest.json + checksums.
4. Run AT05–AT08 checks; write test_results.json + api_compatibility_contract.md + baseline_benchmark.json.
5. Create golden baseline backup dir with manifest copies + `sha256sum` manifest; AT09.
6. AT10: verify SHA256SUMS of `/local_opt/vllm-backup-v5/20261225T223922`; restore-to-temp check;
   record rollback_manifest.json.
7. review_report.md + gate_decision.json + stage_report.md; if all PASS → G0 PASS → Stage 1.
