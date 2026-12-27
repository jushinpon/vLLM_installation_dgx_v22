# Stage 0 — API Compatibility Contract (S0-AT05 / AT06)

**Generated:** 2026-12-27 (post-soak)
**Target:** production `:9000` (nginx) → node13:8000 (vLLM `mel_llm`)
**Contract source:** `API_CONTRACT.md` + live execution

## 1. Contract statement

The production surface is unchanged for all existing clients:

- Base URL: `http://<master>:9000/v1` (students configure this; not modified)
- Model alias: `mel_llm` (must be the only public model id)
- Auth: bearer token from `/local_opt/lab-vllm-gateway/config/students_tokens.json` (0600,
  20 real students, no rotation, no edits by this project)
- Endpoints exercised: `/healthz`, `/v1/models`, `/v1/chat/completions` (streaming + non-streaming),
  `/v1/metrics`, `/v1/chat/completions` with tools and `chat_template_kwargs.enable_thinking`
- Negative auth: invalid token → 401; missing token → 401
- Admin readouts (non-destructive): gateway CLI `help`, `nginx -t`

## 2. Live contract results (`:9000`, after soak + s16soak removal)

| # | Check | Expected | Actual | Result |
|---|---|---|---|---|
| 1 | healthz_noauth | 200 | 200 | PASS |
| 2 | models_noauth | 401 | 401 | PASS |
| 3 | metrics_noauth | 401 | 401 | PASS |
| 4 | models_bad_token | 401 | 401 | PASS |
| 5 | models_valid_token | 200 | 200 | PASS |
| 6 | metrics_valid_token | 200 | 200 | PASS |
| 7 | public_model_alias | 200 & id==mel_llm | 200, ids=["mel_llm"] | PASS |
| 8 | chat_completion | "OK" | "OK" | PASS |
| 9 | stream_sse | ≥1 SSE chunk | 1+ | PASS |
| 10 | admin_help | exit 0 | 0 | PASS |
| 11 | nginx_conf_valid | exit 0 | 0 | PASS |

**Totals: passed=11 failed=0 (exit 0).**

Tool calling / thinking (S0-AT07), same production path:

| Check | Expected | Actual | Result |
|---|---|---|---|
| tool call emitted | calculator tool_calls | name=calculator, args=`{"a": 2, "b": 3}`, finish_reason=tool_calls | PASS |
| thinking enabled | reasoning present, >0 | `reasoning` 146 chars, reasoning_tokens=60 | PASS |
| thinking disabled | reasoning empty | reasoning_len=0, reasoning_tokens=0 | PASS |
| negative auth on chat | 401 | 401 | PASS |

Alias detail: `/v1/models` returns exactly one entry, `mel_llm`, `max_model_len=560000`,
`owned_by=vllm`, root=`/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8`.

## 3. Student count / keys

- Enabled students: **20** after removing the `s16soak` soak student and after the S14 synthetic
  `s14c1..10` run (removed). `s16soak` absent. `s14c*` absent.
- `students_tokens.json` sha256 (hash only, contents not stored): `26812cab…481d` (see baseline_manifest.json).

## 4. Non-goals / explicit exclusions

- No key rotation, no alias change, no URL change, no permission.json edits.
- The candidate path `:8008` (gate → Bifrost) is **not** production; its contract was 11/11 before
  the soak and is out of scope for S0 (ADR-0004).
- No live rollback in S0 (see rollback_manifest.json).

## 5. Verdict

**S0-AT05 PASS, S0-AT06 PASS** — the existing API/auth/alias/tool/thinking contract holds on
production `:9000` after the soak, with zero student-visible changes.