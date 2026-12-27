# FINAL SOAK REPORT

## S0 Golden Baseline soak (real) — PASS
- Start: 2026-12-26 13:55:30 +08:00
- End (last sample): 2026-12-27 14:00:31 +08:00
- Elapsed: 24.17 h, cycles 290, complete_24h true
- health_public/candidate/bifrost/gate: 200 across all samples (0 bad)
- chat_public: 290/290 HTTP 200; chat_candidate: 97/97 HTTP 200
- OOM events: 0; watchdog fail_count max: 0; distinct vLLM main PID: [126650] constant
- mem_available_MiB min/max: 27709/28142; kv_cache_usage_perc max: 0.1985
- Evidence: `reports/stage_00/raw_logs/soak_summary.json`, `baseline_soak_report.md`

## 72h final soak — NOT MET
Required by S6 hard gate (>=72h). Not completed in this run (calendar/maintenance constraint). No new candidate qualified for 72h soak.
