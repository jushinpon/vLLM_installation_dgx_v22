# VERIFICATION_PLAN.md — fp8_optimization

Every mandatory requirement from IDEAS.md must map to: verification method, environment, input,
expected result, tolerance, PASS/FAIL definition, evidence, diagnosis path, protected invariants.

## Environment

- master `cluster195` (ssh alias `cluster195-root`): nginx `:9000` (prod), candidate listener `:8008`,
  admission gate `:8009`, Bifrost `:8081`, watchdog cron, soak service.
- node13 (DGX Spark, GB10, aarch64): vLLM `vllm-mel.service` port 8000; model dir `/local_opt/vllm-models`.
- Python: master 3.6.8 (`/home/vLLM_installation_dgx_v22/scripts/*`), node13 3.12.3.
- Browser research: ego-lite (`ego-browser nodejs`, Profile 5 = mel_ai) — required in Stage 1.
- Evidence: `reports/stage_0X/raw_logs/` + `evidence/` (no secrets, no token values).

## Verification methods per requirement class

| Requirement class | Method | PASS | FAIL |
|---|---|---|---|
| API compatibility (API contract) | `GW=… bash /root/api_contract_check.sh` (11 checks: auth, alias, streaming, tools, limits, health…) | `passed=11 failed=0` on `:9000` (and candidate port if applicable) | any failed/mismatch |
| Soak / long stability | S0: `soak_status.json` `complete_24h` + samples analysis; S2/S3 12 h; S4 24 h; S6 ≥72 h | 0 unexpected OOM, 0 unexpected crash/restart, 0 fatal GPU error, success ≥99 % (overload 429s excluded), `complete_*` true | any violation; soak restarts from its beginning |
| Performance | benchmark harness (same prompts/template/sampling/max_tokens; warm-up; ≥3 repetitions) | measured numbers recorded with mean/median/spread | <3 reps or mixed conditions |
| Scientific quality | fixed scientific prompt set (math, physics, materials, code) with expected-answer checks; compare vs baseline | within pre-declared non-inferiority margin (declare before S4/S6 measurement; e.g. no case may lose correctness and overall pass ≥ baseline−0) | any regression outside margin |
| Tool calling / thinking | tool-call probe + reasoning_effort=high check through public path | tool_calls present, reasoning tokens present | missing/invalid |
| Rollback | restore snapshot on candidate env (and production at S7) + contract 11/11 | restores and serves 11/11 | any failed step |
| Security | masked tokens (`grep -cE '[0-9a-f]{64}'` == 0), 0600 files, 401s for unauth admin, loopback-only binds, repo scanner | all true | any leak/failure |
| Compatibility of students | `students_tokens.json` hash + `/v1/models` alias `mel_llm` + one real-student request on `:9000` | unchanged & 200 | any change |

## Numerical tolerances

- Throughput measurements are stochastic: report median + spread; treat <5 % difference as noise
  (stability-first tie-break applies).
- OOM / NaN / Inf / crash: absolute zero (no tolerance).

## Evidence rules

- No token/key/secret value printed or stored. Timestamps in CST (+08:00). Every gate decision lists
  command, versions, start/end, expected/actual, PASS/FAIL, evidence path.
- Evidence is valid only while dependencies (configuration/version/prompt set) stay unchanged;
  any material change INVALIDATES dependent evidence (re-verify).
