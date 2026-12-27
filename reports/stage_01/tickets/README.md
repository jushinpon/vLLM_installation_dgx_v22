# Stage 1 — ATDD Tickets

**Stage:** S1 — Research and Technical Feasibility
**Rule:** Do not modify the production path, alias, keys, or permissions. Candidate work only in isolated environments.

| Ticket | Stage | Objective | Allowed scope | Acceptance tests | Status |
|---|---|---|---|---|---|
| T-01-01 | S1 | Confirm official model name/revision and local provenance | read-only inspection | record model_type/architectures/sha256; compare to official card | DONE (research) |
| T-01-02 | S1 | Confirm vLLM FP8 support (weights + KV) | docs | evidence from docs.vllm.ai | DONE |
| T-01-03 | S1 | Confirm SGLang FP8 support on DGX Spark | docs | evidence from sglang cookbook + NVIDIA | DONE |
| T-01-04 | S1 | MTP compatibility assessment (support vs measured) | docs + live isolated test (S2) | official recipe uses mtp; live acceptance test required | PARTIAL (docs done; live test deferred to S2) |
| T-01-05 | S1 | DFlash2 compatibility assessment (support vs measured) | docs + live isolated test (S2/S4) | draft repo pinned; live acceptance required | PARTIAL (docs done; live test deferred) |
| T-01-06 | S1 | GB10 backend compatibility matrix | docs | compatibility_matrix.md | DONE |
| T-01-07 | S1 | Third-party patch risk analysis | review | risk_register.md with R-classes | DONE |
| T-01-08 | S1 | Prototype plan (P1–P4) | docs | prototype_plan.md | DONE |
| T-01-09 | S1 | SPEC + this ticket set + ADRs | docs | SPEC.md, tickets/, adr/ | DONE |
| T-01-10 | S2 | P1 vLLM+MTP isolated prototype | candidate env (port :8010) | contract 11/11, quality, throughput, 12h soak, rollback | NOT_STARTED (blocked on G0→S1 gate; S2 not started per task scope) |
| T-01-11 | S2 | P2 vLLM+DFlash2 isolated prototype | candidate env (:8011) | as T-01-10 + draft model check | NOT_STARTED |
| T-01-12 | S3 | P3 SGLang FP8 isolated prototype | independent env (:8020) | S3-AT01..AT10 | NOT_STARTED |

Notes:
- T-01-04/T-01-05 are "docs done, live acceptance deferred": method support is documented, but acceptance on SM121 in this build is a live measurement that belongs to S2/S4. They are not marked PASS for performance, only for documentation.
- T-01-10..12 are NOT started: the current task explicitly says do not run V5 S17/S19 and to complete S0 then S1 research. S2+ execution awaits further direction.