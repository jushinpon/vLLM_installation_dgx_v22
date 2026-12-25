# API_CONTRACT.md — Protected Public API Contract (S01)

> Baseline captured 2026-12-25 from the live gateway. This contract is
> **protected**: no stage may change it. Any change is an automatic FAIL.
> Evidence: `evidence/S01/S01-acceptance.json`. Executable check:
> `tests/api_contract_check.sh` (run on `master`).

## 1. Public endpoint

| Item | Value |
|---|---|
| Base URL | `http://<master>:9000` (`140.117.59.195:9000`, hostname `master`) |
| Model alias (public) | `mel_llm` |
| Backend served name | `mel_llm` (`rewrite_model_name: true`) |
| Backend real model | `/local_opt/vllm-models/nvidia-Qwen3.8-27B-NVFP4` |
| Protocol | OpenAI-compatible HTTP/1.1 (`/v1/...`) |
| Sections | `/v1/chat/completions`, `/v1/models`, `/v1/completions` etc. proxied verbatim to `node13:8000` |

## 2. Authentication

- `Authorization: Bearer <token>` where `<token>` is a 64-char hex student
  token from `/local_opt/lab-vllm-gateway/config/students_tokens.json`
  (20 students, all `enabled: true` at capture time).
- nginx `map $http_authorization $gw_student_id` → the token must match one
  record; the student id is forwarded as `X-Student-ID`.
- No token, malformed, unknown token → **HTTP 401**
  `{"error":"missing or invalid token"}` + `WWW-Authenticate: Bearer realm="vllm-gateway"`.
- Tokens are never in request logs (forensics format excludes `Authorization`).

## 3. Endpoints and measured responses (2026-12-25 22:32-22:33 CST)

| Request | Expected | Measured |
|---|---|---|
| `GET /healthz` (no auth) | 200 JSON status | 200, `{"status":"ok","public_model":"mel_llm","backend_host":"node13","backend_port":8000,"gateway_port":9000}` (104 B) |
| `GET /metrics` (no auth) | 401 | 401 `{"error":"missing or invalid token"}` |
| `GET /metrics` (valid token) | 200 Prometheus text | 200 (59 KB) proxied from vLLM |
| `GET /v1/models` (no auth / bad token / bare Bearer) | 401 | 401 (36 B JSON) |
| `GET /v1/models` (valid) | 200, `mel_llm` listed | 200, `{"object":"list","data":[{"id":"mel_llm",... "max_model_len":131072}]}` |
| `POST /v1/chat/completions` non-stream | 200 OpenAI JSON | 200, `mel_llm`, `prompt=28`, `completion=256` in ~9.7 s |
| `POST /v1/chat/completions` `stream:true` | SSE chunks | 200 `text/event-stream`; first chunk `role assistant`, incremental `delta.content` |
| `POST /v1/chat/completions` + `tools` | 200 with tool-call output | 200, response accepted (tool schema honoured) |
| `POST /v1/chat/completions` `thinking` | `chat_template_kwargs.enable_thinking=false` default | applied (server default set) |

## 4. Limits (measured)

| Control | Setting | Measured |
|---|---|---|
| Rate limit | `limit_req_zone $http_authorization ... rate=60r/m` with `burst=20 nodelay`, `limit_req_status 429` | 30 rapid `GET /v1/models`: 21×200 then 9×429 |
| 429 body | nginx default HTML | `429 Too Many Requests` (nginx/1.14.1), not JSON — clients must tolerate HTML on 429 |
| Concurrency | `limit_conn_zone` per class: default 4, `dsh` 6, `hermes` 6, `jsp` 6, `vps` 2 → 429 | not exercised in S01 (needs long-running streams; deferred to S11 test) |
| Timeouts | proxy_connect 300 s, proxy_read 900 s, proxy_send 900 s, `client_max_body_size 100m` | from config |
| Gateway config | `gateway_config.json` v191: rpm 60, max_concurrent 4, accept_backlog 256, client_timeout 300, downstream_timeout 600, request_hard_timeout 900, max_children 96 | from file |

## 5. Client identities and compatibility obligations

- 20 enabled student identities in `students_tokens.json`, incl.
  `alice`, `charlie`, `chuang`, `conghanouo`, `dsh`, `ericlai`, `hermes`,
  `jsp`, `vps`, `vps_jsp`, `weilin`, `win185`, `yuq`, and records whose key
  literally begins with `id=` (`id=dongye`, `id=engfox`, `id=jolene`,
  `id=kaihsiang`, `id=minzhe`, `id=ting`, `id=workbuddy`) — those IDs are
  what nginx maps; do not rename them.
- Per-student overrides: `dsh`/`hermes`/`jsp` max_concurrent 6; `vps`
  max_concurrent 2 + rpm 120; `jsp` rpm 120.
- `permission.json` was **not found** on `master` (searched `/etc/nginx`,
  `/local_opt/lab-vllm-gateway`, `/home/vLLM_installation_dgx_v22`); the only
  JSON files are `students_tokens.json`, `gateway_config.json`,
  `run/state/rpm_jsp.json`. Documented equivalent of "permission.json
  compatibility" = these three files plus per-student fields
  (`enabled`, `allowed_ips`, `rpm_limit`, `max_concurrent`). Confirmed again
  in S01; to be re-checked on `node13` if any client references the name.
- Legacy clients still request a removed model id: gateway log shows
  `ERROR [serving.py:208] ... The model 'qwen3.6-27b-fp8' does not exist`
  and `chat template ... Unexpected reasoning effort none`. These return an
  OpenAI-style error to the client. Do not "fix" by renaming `mel_llm`.

## 6. Existing administrative operations (protected)

From `deploy_nginx_gateway_v022_qwen35b.pl help` (gateway, runs on `master`):

- `setup | install`, `start | stop | restart | reload`, `generate`,
  `status`, `list-students`, `add-student --student-id=ID [--token=…] [--allow-ip=IP]`,
  `remove-student --student-id=ID`,
  `set-student-limits --student-id=ID [--rpm-limit=N] [--max-concurrent=N]`, `help`

From `manage_lab_vllm_nginx_from_master_v022_qwen35b.pl help` (orchestrator):

- `show | status`, `apply-all`, `restart-all`, `stop-all`
- backend (via SSH to node13): `backend-start|restart|stop|status`,
  `backend-smoke`, `force-kill-backend`
- local: `master-cleanup`, `install-watchdog`, `uninstall-watchdog`
- gateway: `gateway-setup|start|stop|restart|reload|status`
- students: `add-student`, `remove-student`, `set-student-limits`, `list-students`
- options: `--model-id`, `--served-model-name`, `--gpu-memory-utilization`,
  `--max-model-len`, `--max-num-seqs`, `--max-num-batched-tokens`,
  `--reasoning-parser=qwen3`, `--tool-call-parser=qwen3_xml`,
  `--enable-thinking/--disable-thinking`, `--default-chat-template-kwargs`,
  `--no-language-model-only`, `--vllm-allow-long-max-model-len`,
  `--skip-backend`, `--with-cleanup`, `--with-watchdog`,
  `--max-concurrent-per-student`, `--rpm-limit`, `--client-timeout`,
  `--downstream-timeout`, `--request-hard-timeout`, `--max-children`

**Defect found (security)**: `deploy_nginx_gateway_v022_qwen35b.pl status`
prints every student's full token. Must be masked (see S13/S17); the
`tests/api_contract_check.sh` never prints tokens.

**Drift found**: running vLLM uses `--tool-call-parser qwen3_coder` (set by
`manage_lab…pl backend-restart` from the watchdog's call), while the manager
`help` default and `launch_vllm_v022_qwen35b_node13.sh` show `qwen3_xml`.
Resolve in S05 before any reinstall; the contract is "tool calling works",
not a specific parser.

## 7. Regression rule

Before any modification of nginx, `gateway_config.json`, `students_tokens.json`
or the backend launch arguments: run `tests/api_contract_check.sh` on `master`
and store the output. It must remain PASS.
