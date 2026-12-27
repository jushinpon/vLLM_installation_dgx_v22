# Stage 0 — API Compatibility Contract (baseline) 

Date: 2026-12-27 16:36 CST  (post-soak, production path :9000)
Gateway: http://127.0.0.1:9000  |  Model alias: mel_llm  |  max_model_len: 560000

## Contract checks (api_contract_check.sh)
- Result: **passed=11 failed=0** (exit 0)
- Covers: healthz/health, /v1/models, chat completion, streaming, tool call shape, alias, auth-required behavior, limits (per contract script).

## Manual confirmations
| Check | Result |
|---|---|
| `/v1/models` id/max_model_len | `[('mel_llm', 560000)]` PASS |
| bad token -> 401 | HTTP 401 PASS |
| tool calling (get_weather) | HTTP 200, `tool_calls_n=1 name=get_weather` PASS |
| reasoning_effort=high | HTTP 200, `reasoning_chars=275 content_chars=0` PASS (thinking returned) |
| real-student chat (no-reasoning) | HTTP 200, completion_tokens=80, content returned PASS |

## Notes
- Tokens were never printed; a real enabled student token was used from master config.
- Students registry: 20 total, 20 enabled, `s16soak` absent; sha256 unchanged (26812cab...481d).
- Production path remained `:9000 -> node13:8000` (nginx). No client-facing URL/key/alias/permission change.
