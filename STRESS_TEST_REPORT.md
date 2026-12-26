# STRESS_TEST_REPORT.md — S15 ten-student stress (candidate path :8008 → gate → Bifrost → vLLM)

Date 2026-12-26 13:48–13:53 CST. Harness `scripts/s15_stress.py` +
`scripts/s15_burst_retest.py` (master, python3.6). Raw:
`evidence/S15/s15_results.jsonl` (150 records), `evidence/S15/s15_summary.json`.
10 synthetic students `s15c1..10` / `s15b1..10` (created before, removed after; the
20 real students' `students_tokens.json` entries verified byte-identical before/after).

## Workload

Phase 1 "normal": each of 10 student-agents ran sequentially through the candidate path:
2 chat (96 tok), 1 coding (256), 1 reasoning (`reasoning_effort=high`, 300),
1 long-context (~34K-token prompt, 16 out), 1 tool-call (128), 1 streaming completion,
1 streaming **cancellation** (client closed after 1.5 s of a 2000-token request) — 8 requests each, 80 total.

Phase 2/3: bursts — 20 simultaneous requests (2/student) and 40 simultaneous requests (4/student),
with 9 s idle gaps between phases. Phase 4: 10 sequential requests after the bursts.

## Results

| Metric | Target | Measured | Verdict |
|---|---|---|---|
| students completed workload | 10/10 | **10/10** (80/80 requests OK) | PASS |
| success rate (normal workload) | ≥ 99 % | **100 %** (80/80) | PASS |
| per-user output throughput @10 users | ≥ 3 tok/s | **18.25–18.29 tok/s** (mean 18.26) | PASS |
| aggregate output (phase 1, 41.1 s, 7,490 tokens) | — | **182 tok/s** | PASS |
| queue waiting time max | ≤ 120 s | **3.6 s** (34 waits logged by the gate, all in bursts) | PASS |
| admission state polled max | queue ≤ 20, running ≤ 10 | queued 10, running 10 | PASS |
| burst 20 (after retry fix) | graceful | **20 × 200** | PASS |
| burst 40 (after retry fix) | bounded queue, overload → compatible error | **26 × 200 + 14 × 429** `overload_student_queue` (JSON), no 5xx | PASS |
| post-burst recovery | all served | **10 × 200** sequential | PASS |
| cancellation | releases slot, reaches backend | 10 clients cancelled at 1.5 s → 10 `client_disconnect` in gate journal, gate state returns to running 0 / queued 0 | PASS |
| fairness | equal service | per-student tokens identical (749 each) and tok/s within 0.04 | PASS |
| OOM / kernel OOM | 0 | vLLM log OOM lines 0, dmesg OOM-kill 0 | PASS |
| unexpected restarts | 0 | watchdog window: 0 `RESTART_BEGIN`; node13 MainPID 126650 unchanged | PASS |
| existing student permissions | unchanged | before/after JSON identical (20 students) | PASS |

## Finding fixed during S15 — Bifrost stale keep-alive 502s

First run: bursts and the recovery phase lost 2 requests each (6 total) with
`502 {"error":"fasthttp: the server closed connection before returning the first response byte..."}`
from Bifrost (duration 2–3 ms). Root cause: Bifrost reuses pooled keep-alive
connections to vLLM that uvicorn has closed (5 s keep-alive); the first request on
a stale pool entry fails fast.

Fix: `providers.vllm.network_config` `max_retries: 3, retry_backoff_initial: 100,
retry_backoff_max: 1000` in `/local_opt/bifrost/config.json` (restarted
bifrost.service). Retest (two runs of `s15_burst_retest.py`): burst 20 → 20×200,
burst 40 → 26×200 + 14×429, sequential 10 → 10×200, **zero 502**.
Note: one retest without a 3 s pause after adding students saw 2×401 (nginx
auth-map reload race while students were being added); a 3 s pause removed it.

## Validated operating envelope (candidate path)

- 10 concurrent student identities, up to 10 in-flight inference streams
  (`max_concurrent 10` gate = vLLM `max_num_seqs 10`), queue ≤ 20 (2/student),
  token reservation ≤ 1.5 M; bursts of 40 collapse cleanly to 429s.
- Per-user throughput stays >18 tok/s with 10 active users on mixed 96–300 token answers
  and a 34K-token prompt; queue waits < 4 s.
- Cancellation releases slots immediately; overload never returns 5xx.

## Reproduce

```
# create s15c1..10 (rpm 600, max-concurrent 4) then:
python3 scripts/s15_stress.py
# burst retest:
python3 scripts/s15_burst_retest.py
```
