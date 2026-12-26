# BIFROST_CAPABILITY_REPORT.md — Bifrost v2.9.2 on cluster195 master (S09)

Installed: `/local_opt/bifrost/bifrost-http` (v2.9.2, linux/amd64, 178.7 MB, from
`downloads.getmaxim.ai/bifrost/v2.9.2/linux/amd64/bifrost-http`).
Config: `/local_opt/bifrost/config.json` (no secrets; `setup_token` = `env.BIFROST_SETUP_TOKEN`)
+ SQLite config store `/local_opt/bifrost/config.db`; `logs_store` disabled (no prompt logging).
Secrets (setup token, admin password, internal virtual key `sk-bf-…`) live only in
`/root/.bifrost_secrets` (0600) on master.
Listener: `127.0.0.1:8081` (loopback only; nothing exposed to students).

## Verified behaviours (2026-12-26, evidence/S09/S09-acceptance.json)

| Capability | Result | Evidence |
|---|---|---|
| OpenAI-compatible API | PASS | `/v1/models`, `/v1/chat/completions` through Bifrost |
| vLLM upstream via `vllm` provider (`vllm_key_config.url=http://node13:8000`) | PASS | `vllm/mel_llm` and `mel_llm` both routed; response `model: mel_llm`, vLLM fingerprint 0.36.1 |
| Streaming | PASS | 17 SSE `data:` chunks, `chat.completion.chunk` |
| Tool calling | PASS | `finish_reason=tool_calls`, `get_weather {"city":"Kaohsiung"}` |
| Reasoning content compatibility | PASS | `reasoning_effort=high` → `reasoning`, `reasoning_content`, `reasoning_details` present; usage reports `reasoning_tokens: 56` |
| Usage accounting | PARTIAL | token usage returned per response; persistent accounting needs `logs_store` (disabled here by privacy choice) |
| Virtual keys / access control | PASS | internal VK scoped to provider `vllm`, model `mel_llm`, `key_ids:["*"]`; no VK → 401 |
| Rate limiting (per virtual key) | PASS | VK with `request_max_limit:2 / 1m`: req1 200, req2 200, req3 **429 request_limited** |
| Admin API protection | PASS | `/api/governance/virtual-keys` and `/metrics`: 401 unauthenticated, 200 with admin basic auth |
| Private network upstream | PASS | requires `network_config.allow_private_network: true` (default blocks private IPs) |
| Timeout configuration | PASS (config) | `network_config.default_request_timeout_in_seconds: 600` applied; a >600 s forced-timeout run was not executed |
| Retry control | PASS (config) | `max_retries: 0` shown by `/api/providers` (retries disabled by default) |
| Health/monitoring | PARTIAL | `/metrics` requires auth; Prometheus labels configurable |
| Multi-provider routing, circuit breaking, semantic cache, MCP | not exercised | available upstream but out of scope (no external inference providers allowed) |

## Integration model for S10

```
student --:9000--> nginx (existing auth map, rpm/limit_conn, per-student tokens)
                        |  proxy_pass http://127.0.0.1:8081  (+ inject x-bf-vk, strip client x-bf-vk / x-api-key)
                        v
                    Bifrost (127.0.0.1:8081, VK lab-internal) --> vLLM node13:8000 (mel_llm)
```

- Students keep their existing tokens / endpoints (zero student-side change).
- nginx keeps single authority for student auth, per-student rpm and concurrency.
- Bifrost adds: model access control per internal VK, request/token rate limits at gateway
  level, routing metadata (provider/model/key in `extra_fields`), optional per-student VKs
  in a later iteration.
- Client-supplied `x-bf-vk`/`x-api-key`/`Authorization` must be overwritten by nginx so a
  student cannot pick another VK or bypass nginx auth.
- Bifrost binds 127.0.0.1 on master; admin UI/API is password-protected.

## Known limitations

- Persistent usage accounting/budgets require `logs_store` (SQLite/Postgres/ClickHouse);
  deliberately disabled to avoid storing prompt/response content. If enabled, use
  Postgres with content logging off.
- Bifrost does not provide GPU-memory-aware scheduling (upstream note); admission control
  stays in S11 (nginx/edge) and vLLM parameters.
- `model` naming in Bifrost is provider-qualified (`vllm/mel_llm`); unqualified `mel_llm`
  also resolves because only one provider serves it.
