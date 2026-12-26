# ADMISSION_POLICY.md — S11 resource policy (admission gate)

Implementation: `scripts/admission_gate.py` (Python 3.6 stdlib, master CentOS 8),
deployed `/local_opt/lab-vllm-gateway/admission_gate.py`, loopback
`127.0.0.1:8009`, upstream `127.0.0.1:8081` (Bifrost). nginx candidate listener
`:8008` proxies to the gate; nginx still enforces student auth, **60 rpm**
(`zone=gw_rl`) and per-student concurrency (2/4/6 via `gw_conc_*`).

## Defaults (validated in evidence/S11/S11-acceptance.json)

| Parameter | Value | Rationale |
|---|---|---|
| `max_concurrent` (global running) | 10 | matches vLLM `--max-num-seqs 10`; KV 2.88M tokens supports 5.15× 560K or ~22× 131K |
| `per_student_concurrent` | 4 | in line with nginx `max_concurrent` 2/4/6 tiers |
| `max_queue` (bounded waiting queue) | 20 | ~2× running; bounded memory |
| `per_student_queue` | 2 | one student cannot fill the queue |
| `token_budget` (reservation pool) | 1,500,000 tokens | ≈52 % of 2.88M KV tokens; leaves headroom for prefill/chunked work and other students |
| `max_wait_s` | 120 s | p95 queue target from SPEC §5 (`≤ 120 s`) |
| `retry_after_s` | 5 | Retry-After header on 429/503 |

Token estimate per request: `chars(messages+prompt+tools)/3.2 + 64 + min(max_tokens, 65536)`.
Single request whose estimate > token_budget is rejected immediately (429
`overload_token_budget`) rather than queued.

## Behaviour

- Admission: immediate slot if `running < max_concurrent`, `student_running < per_student_concurrent`,
  `tokens_reserved + tokens <= token_budget`, and no queue ahead (FIFO fairness).
  Otherwise enqueue (bounded); waiters wake FIFO; head-of-queue only.
- Rejections:
  - `429 overload_queue_full` (global queue full)
  - `429 overload_student_queue` (this student already has 2 queued)
  - `429 overload_token_budget` (single request too large)
  - `503 overload_queue_timeout` (waited > 120 s)
  - JSON body = OpenAI-style `{"error":{"message","type","code"}}` + `Retry-After`.
- Release: slot + token reservation released on normal finish, upstream error, or
  client disconnect (socket EOF monitor closes the upstream connection so vLLM
  cancels the generation).
- Pass-through (not admitted): `/v1/models`, `/healthz`, `/metrics`, `/v1/embeddings`
  is admitted (POST), others as defined in `ADMITTED_PATHS`.
- State introspection: `GET /_admission/state` returns running/queued/tokens_reserved
  per student (loopback only).
- Identity: `X-Student-ID` comes from nginx's token map (`proxy_set_header`), never
  from the client; gate trusts it because it binds loopback only.

## Tuning rules

- Increasing `max_concurrent` above 10 or `token_budget` above 1.5M requires an
  S14/S15 load run showing 0 OOM and available ≥ 8 GiB.
- `max_queue × avg_tokens` must stay within the host memory reserve; the gate holds
  no bodies in memory (streaming relay 4 KiB at a time).
