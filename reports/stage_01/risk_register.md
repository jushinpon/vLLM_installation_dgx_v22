# Stage 1 — Risk Register

| ID | Risk | Impact | Likelihood | Class | Mitigation / Gate |
|---|---|---|---:|---|---|
| RSK-01 | MTP (`qwen4_exp_mtp`) degrades quality or tool-calling behavior | High (P2/P0) | Medium | R2 | Isolated port A/B; fixed prompt set incl. tool/JSON/math; reject on any contract/quality regression |
| RSK-02 | Speculative decoding increases TTFT or memory pressure under concurrency | High (P1/P3) | Medium | R2 | Measure TTFT p95 + aggregate tok/s + KV usage; keep baseline config |
| RSK-03 | DFlash2 requires drafter/model artifacts not FP8-safe for this exact model | High (constraint) | High | R3 | Only use FP8-compatible, checksum-pinned artifacts; else UNSUPPORTED |
| RSK-04 | Community kernels (sm_121 custom) introduce silent numeric errors | Critical | Medium | R3/R4 | Code audit, deterministic small-case diff, NaN/Inf scan, scientific regression suite; reject on mismatch |
| RSK-05 | SGLang version/CUDA mismatch on node (CUDA 13.0 driver / SGLang 1.0.1 notes cu134 torch2.15) | Medium | Medium | R2 | Isolated container with pinned image; do not touch vLLM venv |
| RSK-06 | Switching runtime breaks OpenAI-compatible edge behavior (tool schema/streaming/reasoning fields) | Critical (P0) | Medium | R2 | Run full contract 11/11 + tool + reasoning + streaming + cancellation tests before any promotion |
| RSK-07 | Over-tuning for single-user tok/s harms multi-user aggregate / fairness | High (P3>P5) | Medium | R1 | Use weighted ranking; include c=1/4/10/16; reject peak-only wins |
| RSK-08 | 1M context claims exceed safe KV memory on 128GB unified | High (P1) | High | R1 | Bound by KV math; test 128K/256K/512K incrementally; 1M only if measured safe |
| RSK-09 | Untrusted Docker image / binary (pilcothink) | Critical | High | R5 | Do not use in production; only source-built/pinned official images |
| RSK-10 | Production change during soak/validation causes student outage | Critical (P0/P1) | Low (process) | process | PROTECTED_SCOPE: no prod change; isolated ports; rollback verified |
| RSK-11 | Tool-call parser behavior differs across vLLM/SGLang versions (seen in issue lists) | High | Medium | R2 | Contract tests + real agentic tool-call transcript tests |
| RSK-12 | Watchdog/gateway assumptions break on alternate backend | High | Medium | R1 | Keep gateway unchanged; candidate uses separate port; only cutover at S7 with rollback |

## Risk acceptance rule
- R5 artifacts: reject. R4: only with explicit evidence + audit + rollback. R3: isolated test only. R1/R2: preferred.
