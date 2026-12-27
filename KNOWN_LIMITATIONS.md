# KNOWN LIMITATIONS

1. **Single-GPU memory wall (B1):** DGX Spark GB10 128GB unified; production uses ~93Gi. No second model/candidate could be loaded concurrently; runtime A/B (S2/S3/S5) blocked without maintenance window.
2. **72h soak not completed (B2):** S0 achieved 24.17h PASS; S6 requires >=72h. Calendar constraint.
3. **No live rollback drill:** backup integrity + restore-to-temp verified; service-level rollback drill not executed.
4. **SGLang not runtime-validated:** version/CUDA stack (SGLang 1.0.1 notes torch 2.15/cu134) vs node CUDA 13.0 needs isolated test.
5. **MTP not runtime-validated:** feasible by model/vLLM evidence but no A/B/quality/soak proof.
6. **DFlash2 FP8-safe path unproven:** community paths mix NVFP4/MXFP8/weight-changing profiles.
7. **Scientific non-inferiority suite incomplete:** probes passed; full 30-case domain suite not run.
8. **No adversarial cross-user data-leak test:** only normal auth/permission checks.
9. **Benchmark method mismatch:** S0 spot (28.53 tok/s, 80 tok, non-stream) vs S14 (37.2 tok/s, 256 tok, streaming) — not comparable for regression.
10. **No 1M context test:** not attempted (memory safety).
