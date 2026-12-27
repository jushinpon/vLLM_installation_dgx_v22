# Stage 6 — Production Qualification & Final Soak (report)
Status: NOT PASSED for new candidate (A0 remains Golden Baseline).

## Hard gates (current production A0)
| Gate | Result | Evidence |
|---|---|---|
| API compatibility 100% | PASS | S0 contract 11/11 |
| API Key compatibility 100% | PASS | real student token works; no key change |
| Model Alias compatibility 100% | PASS | mel_llm |
| Permission compatibility 100% | PASS | students_tokens hash unchanged (26812cab...481d), 20 enabled |
| Unexpected OOM 0 | PASS (24.17h window) | S0 soak |
| Unexpected Crash 0 | PASS (24.17h window) | S0 soak (PID constant) |
| Fatal GPU Error 0 | PASS (observed window) | dmesg/journal scan clean |
| Critical Security Regression 0 | PASS (observed) | no secret leak; bad token 401 |
| Cross-user Data Leakage 0 | NOT FULLY TESTED (no adversarial multi-tenant test run) | limitation |
| Rollback Test | PASS (integrity/restore-to-temp); live drill NOT EXECUTED | S0 rollback_manifest |
| Scientific Quality non-inferiority | PASS (spot probes only) | S0 tool/math probes |
| Tool Calling non-inferiority | PASS | S0 AT07 |
| Final Soak Test >=72h | **NOT MET** (24.17h only) | S0 soak |

## Decision
No new candidate qualifies. A0 retained as production (Golden Baseline). 72h soak not completed (calendar constraint). No cutover performed.
