# API COMPATIBILITY REPORT

Date: 2026-12-27 16:36 CST (post-soak)
- Endpoint: http://127.0.0.1:9000 (production)
- Contract script: `/root/api_contract_check.sh` (GW override supported)
- Result: **passed=11 failed=0**

## Checks (real)
- /v1/models alias: `mel_llm` (max_model_len 560000) PASS
- bad token: HTTP 401 PASS
- chat completion: HTTP 200 PASS
- tool calling: get_weather tool_calls_n=1 PASS
- reasoning_effort=high: HTTP 200, reasoning returned PASS
- streaming: covered by contract + S14 streaming benchmark PASS

## Invariants preserved
- API URL unchanged (:9000)
- API keys unchanged (no rotation; hash unchanged 26812cab...481d)
- model alias unchanged (mel_llm)
- permission.json / student limits unchanged (20 enabled, s16soak removed)
- gateway config unchanged
