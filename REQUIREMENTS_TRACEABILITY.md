# REQUIREMENTS_TRACEABILITY.md — fp8_optimization

Legend: Stage · Mandatory? · Verification · Evidence · Status (as of 2026-12-26 23:40 CST)

| Req ID | Requirement (from IDEAS.md) | Stage | Mandatory | Verification | Evidence | Status |
|---|---|---|---|---|---|---|
| R-00 | Use idea-to-delivery workflow (phases 1–7) | all | yes | plan/artifacts per phase | IDEAS.md, DECISIONS.md, STAGES.md | PASS (framework loaded, entry gate PASS) |
| R-01 | P0 API compatibility | all | yes | api_contract_check 11/11 | evidence/S10, S11, S14, S17 plan | PASS (pre-S0 check 11/11) |
| R-02 | P1 production stability (no unexpected OOM/crash/restart) | S0,S2,S3,S4,S6 | yes | soak + watchdog logs | reports/stage_00 | IN_PROGRESS (S0 soak 9.7/24 h) |
| R-03 | P2 scientific reasoning quality | S0,S2,S4,S6 | yes | quality prompt set + non-inferiority margin (declare before S4) | reports/stage_00 | PENDING |
| R-04 | P3 multi-user aggregate throughput | S0,S2,S4,S5 | yes | benchmark (c=1/2/4/8/10/16) | evidence/S14 (+S5 matrix) | BASELINE MEASURED (202.6 tok/s @ c10) |
| R-05 | P4 long-context capability | S0,S2,S3,S5 | yes | 8K–512K (1M if safe) context tests | evidence/S08, S14 | BASELINE MEASURED (340K prompt OK) |
| R-06 | P5 single-user speed | S0,S2,S5 | yes | benchmark c=1 | evidence/S14 | BASELINE MEASURED (37.2 tok/s) |
| R-07 | Non-negotiable客户端不變（URL、Key、alias、permission） | all | yes | hash/compare + contract + real request | evidence/S13, S15 | PASS so far |
| R-08 | No secrets in git/logs/reports | all | yes | grep 64-hex scan, 0600 checks | evidence/S13 | PASS so far |
| R-09 | FP8 weights preserved; no precision downgrade | S0–S6 | yes | weight/path/checksum check | baseline_manifest (to collect) | PENDING (manifest) |
| R-10 | No nightly/main unverified; candidates isolated | S2/S3/S4 | yes | source verification + isolated env | reports/stage_01..04 | PENDING |
| R-11 | S0 S0-AT01..AT10 | S0 | yes | see STAGES.md | reports/stage_00 | IN_PROGRESS |
| R-12 | S1 S1-AT01..AT10 (ego-lite verified sources, compatibility matrix, SPEC, tickets) | S1 | yes | verified_sources.json, compatibility_matrix.md | reports/stage_01 | NOT_STARTED |
| R-13 | S2 S2-AT01..AT09 (vLLM FP8 optimization incl. 12 h soak, rollback) | S2 | yes | ATDD tests | reports/stage_02 | NOT_STARTED |
| R-14 | S3 S3-AT01..AT10 (SGLang FP8 prototype incl. 12 h soak) | S3 | yes | ATDD tests | reports/stage_03 | NOT_STARTED |
| R-15 | S4 S4-AT01..AT10 (advanced acceleration, 24 h soak, traceable patches) | S4 | yes | ATDD tests | reports/stage_04 | NOT_STARTED |
| R-16 | S5 unified benchmark matrix, fair conditions, ≥3 reps, cold/warm | S5 | yes | benchmark plan + raw data | reports/stage_05 | NOT_STARTED |
| R-17 | S6 Hard Gates + ≥72 h final soak + weighted ranking | S6 | yes | gate checklist + soak | reports/stage_06 | NOT_STARTED |
| R-18 | S7 S7-AT01..AT10 delivery + live rollback + auto restart | S7 | yes | ATDD tests | reports/stage_07 | NOT_STARTED |
| R-19 | 13 final deliverables | S7 | yes | file existence + content review | repo root + reports | NOT_STARTED |
| R-20 | Final report must answer the 14 owner questions | S7 | yes | FINAL_DELIVERY_REPORT.md checklist | reports/stage_07 | NOT_STARTED |
| R-21 | Reusable Skill `dgx-spark-fp8-production-optimizer` with verification record | S7 | yes (should) | skill file + real run | skills dir + reports/stage_07 | NOT_STARTED |
| R-22 | Tokens per Watt-hour | S5/S6 | optional | power telemetry if available | reports/stage_05 | NOT_STARTED (optional) |

## Stage 0 mapping (current)

| AT | Test | Method (actual) | Status |
|---|---|---|---|
| S0-AT01 | soak start/end/conditions | `/root/soak_status.json` start_iso/elapsed_h/complete_24h + script/config snapshot | IN_PROGRESS (start 2026-12-26 13:55:30) |
| S0-AT02 | no unexpected OOM | vLLM log OOM lines, dmesg/journal OOM-kill counters in samples | PENDING (so far 0) |
| S0-AT03 | no unexpected container crash | vLLM MainPID constant, `vllm-mel` active, watchdog `RESTART_BEGIN` count in sample window | PENDING (so far 0) |
| S0-AT04 | no GPU/CUDA/driver fatal | vLLM log grep + Xid/journal kernel errors + nvidia-smi | PENDING |
| S0-AT05 | API auth+permission tests | contract 11/11 on :9000, auth negative tests, student permissions hash | PENDING (rerun after soak) |
| S0-AT06 | model alias identical | `/v1/models` → `mel_llm` | PENDING |
| S0-AT07 | tool calling + thinking mode | tool probe + reasoning_effort=high probe | PENDING |
| S0-AT08 | reproducible benchmark | benchmark harness rerun (same params as S14) + raw data | PENDING |
| S0-AT09 | Golden Baseline backup | snapshot config+manifest+checksums under `/local_opt/vllm-backup-v5/golden_baseline_<ts>/` | PENDING |
| S0-AT10 | rollback feasibility | verify backup SHA256SUMS + restore test in isolated copy (no prod touch) | PENDING |
