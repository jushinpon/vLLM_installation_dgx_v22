# HANDOFF

## Task
DGX Spark Qwen4-35B-A3B FP8 high-stability/high-throughput optimization (IDEAS.md, idea-to-delivery + stage-gated-atdd). Autonomous run.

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
