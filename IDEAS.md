# IDEAS.md — DGX Spark Qwen4-35B-A3B FP8 高穩定性與高吞吐量最佳化計畫

> Authoritative entry point for the idea-to-delivery framework (Stage-Gated ATDD).
> This file is protected: read-only for the framework; edit only by the owner.
> Created 2026-12-26 from the owner's project brief (owner instruction: use `idea-to-deliver` Skill).

## Project Name

DGX Spark Qwen4-35B-A3B FP8 High-Stability & High-Throughput Optimization (fp8_optimization)

## Project Description

以 Hermes Agent 的 `idea-to-delivery` Skill 與 Stage-Gated ATDD 方式，完成 NVIDIA DGX Spark 上
Qwen4-35B-A3B FP8 模型的效能最佳化、雙推理引擎比較（vLLM vs SGLang）、品質驗證及正式部署。
必須以現有系統為基礎進行增量式開發，不得任意重建或破壞已經穩定運作的服務。

- Existing Repository: https://github.com/jushinpon/vLLM_installation_dgx_v22
- Target Hardware: NVIDIA DGX Spark / NVIDIA GB10 Grace Blackwell / 128 GB Unified Memory /
  ARM64 (aarch64); 實際 CUDA、Driver、SM Architecture、Container Runtime 版本由 Agent 自動檢查。
- Current Project Status: FP8 模型的 Soak Test 進行中（2026-12-26 13:55:30 CST 開始，
  `vllm-soak.service`，SOAK_HOURS=24.1；必須以實際資料判定是否通過，不得依 IDEA.md 描述判定）。

## Core Requirements

### Must Have (Mandatory)

1. **使用 idea-to-delivery 作為主要 Orchestration Workflow**
   - 完整讀取 SKILL.md、references、scripts、templates 及相依 Skills。
   - 整合使用 setup-matt-pocock-skills / grill-with-docs / to-spec / to-tickets / implement-spec / code-review / retro 等 Skills。
   - 不可因 IDEA.md 已詳細而跳過需求分析、規格制定、Prototype 或驗收測試。
   - 可逆低風險決策自主完成並留 ADR；正式服務中斷/不可逆/權限不足/重大安全風險必須停止並取得授權。
   - Priority: Critical

2. **Permanent Priorities（不得調換）**
   - P0 Existing API compatibility
   - P1 Production stability
   - P2 Scientific reasoning quality
   - P3 Multi-user aggregate throughput
   - P4 Long-context capability
   - P5 Single-user generation speed
   - P6 Maintenance simplicity
   - 不得為了 tokens/s 犧牲 API 相容性、科學推理品質或長時間穩定性；不得僅依單使用者 Benchmark 選擇正式引擎。
   - Priority: Critical

3. **Non-Negotiable Constraints（永久性）**
   - 不得要求老師或學生修改 API Key。
   - 不得修改既有 API URL。
   - 不得修改既有 Model Alias（`mel_llm`）。
   - 不得修改既有 `permission.json`。
   - 不得要求任何客戶端重新安裝或設定。
   - 不得破壞既有 API Gateway。
   - 不得降低既有安全性、認證及權限管理能力。
   - 不得將 API Key、Token 或其他敏感資訊寫入 GitHub、測試報告或公開日誌。
   - 所有模型與推理引擎切換均在伺服器後端完成。
   - 不得未經驗證直接使用 Nightly 或最新 Main Branch 取代正式版本。
   - 不得未經驗證將 FP8 模型權重降為 NVFP4、INT4 或其他低精度格式。
   - 不得同時載入超過 DGX Spark 記憶體安全容量的多套模型。
   - 不得刪除 Golden Baseline、Rollback Artifacts 或既有有效備份。
   - 不得以模擬測試、Mock Result 或推測數據取代實際 DGX Spark 測試。
   - 不得將尚未通過的測試標記為 PASS。
   - 正式服務必須維持 FP8 權重，除非未來使用者另外批准精度變更。
   - Priority: Critical

4. **Stage-Gated ATDD Roadmap S0–S7**（全部 Acceptance ID 見 §Stage Gates）
   - 每 Stage 依序：Define acceptance criteria → Create ATDD tests → Execute initial/baseline →
     Implement minimal changes → Acceptance tests → Regression → Code review → Evidence → Stage report → Gate。
   - Stage 狀態只能是 NOT_STARTED / IN_PROGRESS / PASS / FAIL / BLOCKED / UNSUPPORTED；不得自動把
     FAIL/BLOCKED/UNSUPPORTED 轉 PASS。
   - 每個 Stage 建立 stage_plan.md / acceptance_tests/ / test_results.json / raw_logs/ /
     review_report.md / gate_decision.json / stage_report.md。
   - Priority: Critical

5. **Stage 0 — Golden Baseline Certification（S0-AT01..AT10）**
   - 完成目前 FP8 Soak Test，建立可重現、可驗證、可回滾的 Golden Baseline。
   - 收集並保存：Git Commit SHA、Docker Image Digest（如有）、Model Repository Revision、
     Model Weight Checksum、CUDA Version、NVIDIA Driver Version、vLLM Version、Python Package Versions、
     Launch Arguments、GPU Memory Configuration、KV Cache Configuration、Maximum Context Length、
     Maximum Concurrent Requests、API Compatibility Contract、Soak Test Logs、Benchmark Raw Data、
     System Health Metrics。
   - Deliverables: baseline_manifest.json、baseline_benchmark.json、baseline_soak_report.md、
     api_compatibility_contract.md、rollback_manifest.json。
   - 不得在既有 Soak 未完成時修改模型、引擎、參數或測試環境。
   - Gate G0：Golden Baseline 通過驗證才能進 Stage 1；若 soak 失敗，優先修復既有 FP8 系統，不得直接換引擎掩蓋問題。
   - Priority: Critical

6. **Stage 1 — Research and Technical Feasibility（S1-AT01..AT10）**
   - 調查官方（vllm-project/vllm、docs.vllm.ai、sgl-project/sglang、docs.sglang.io、
     build.nvidia.com/spark/sglang、forums.developer.nvidia.com）與社群候選：
     prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark、MiaAI-Lab/Qwen4-35B-FP8-DGX-Spark、
     tonyd2wild/Qwen4-35B-A3B-DGX-Spark、sunshinejnjn/qwen4-sm121a-native、
     hub.docker.com/r/pilcothink/vllm_spark；YouTube https://youtu.be/g8m6e0VrgLE。
   - 所有網頁研究必須使用 ego-lite browser 實際開啟並確認（不得只依搜尋摘要/標題/AI 生成內容）；
     查無資料須明確記錄，不得虛構影片內容。
   - 交付：research_report.md、verified_sources.json、compatibility_matrix.md、risk_register.md、
     SPEC.md、tickets/、adr/。Gate G1：不支援者標 UNSUPPORTED，不得強制實作。
   - Priority: Critical

7. **Stage 2 — Stable vLLM FP8 Optimization（S2-AT01..AT09）**
   - 依風險由低到高逐一測試：Golden Baseline → 官方穩定版本效能改善 → FP8 KV Cache →
     Prefix Caching → MTP-1/2/3 → Continuous Batching Optimization → Chunked Prefill Optimization →
     GB10-compatible FP8 MoE Backend；一次只改一項主要變因。
   - 目標（非保證值）：Single-user 50–80 tok/s；aggregate 相對 Golden Baseline +≥20%；
     科學推理品質不得顯著下降。
   - 需至少 12 小時 Candidate Soak、Rollback Test；不得直接取代正式服務。
   - Priority: Critical

8. **Stage 3 — Stable SGLang FP8 Prototype（S3-AT01..AT10）**
   - 採 NVIDIA 官方 DGX Spark 安裝、官方 Release/可驗證穩定 Image、官方 FP8 權重、
     RadixAttention、Prefix Caching、Continuous Batching、FP8 KV Cache、官方 MTP。
   - 獨立 Container、測試 Port、Configuration Directory、Logs；不得破壞既有 vLLM 安裝。
   - 單台 DGX Spark 用輪流載入模型測試；若無法在正式服務運作下安全測試，先安排維護時段。
   - Priority: High

9. **Stage 4 — Advanced FP8 Acceleration（S4-AT01..AT10）**
   - 候選：DFlash2、MTP Optimization、Triton W8A8 Block-FP8 MoE、GB10-specific Kernel、
     FP8 Draft Head、FP8 Indexer KV Cache、CUDA Graph Optimization、Memory Allocation Optimization、
     Engram Offload（僅限確認架構支援且官方/可信實作）、其他已驗證 DGX Spark 最佳化。
   - 風險分類 R1..R5；優先 R1/R2；R3/R4 需 code review、來源驗證、品質回歸、獨立測試；R5 不得進正式服務。
   - 需 24h Candidate Soak、正確性（無 NaN/Inf/異常輸出）、品質回歸、Tool Calling、長上下文、多人並行、實質效能改善。
   - Priority: Medium

10. **Stage 5 — Unified Scientific Workload Benchmark（Gate G5）**
    - 候選矩陣 A0–A3 (vLLM) 與 B1–B3 (SGLang)，未過前置 Gate 不得排名。
    - Context lengths：8K/32K/64K/128K/256K/512K/1M（1M 僅在安全支援時）；Concurrency：1/2/4/8/10/16，
      不可盲目全笛卡兒積，須先依記憶體/KV 預估建立安全矩陣。
    - 真實科學研究工作負載（計算材料科學、Agentic workloads）＋必要指標（Generation、Prefill、
      Throughput、Useful throughput、Latency TTFT/TPOT/P50/P95/P99、Max context、Cache hit、
      Speculation acceptance、Memory/Swap、Stability OOM/Crash/Restart/Error、Thermal、Quality、
      Agent Tool Calling/Task completion、Tokens per Watt-hour）。
    - 公平：同權重 revision、同 prompt dataset、同 chat template 語意、同 sampling、同 output limits、
      cold/warm cache、shared/independent prefix、分記 thinking/answer tokens、warm-up、每項重複三次、
      記平均/中位/變異、測試順序/溫度/背景負載。
    - Priority: High

11. **Stage 6 — Production Qualification and Final Soak（Gate G6）**
    - Hard Gates：API/API Key/Alias/permission 相容 100%；Unexpected OOM 0；Unexpected Crash 0；
      Fatal GPU Error 0；Critical Security Regression 0；Cross-user Data Leakage 0；Rollback Test PASS；
      Scientific Quality 與 Tool Calling 在事先定義的非劣性邊界內；Final Soak Test ≥ 72 小時
      （多人並行、長上下文、科學研究、Tool Calling、Agentic、Streaming、Cancellation、
      Client Disconnect、Queue Saturation、Memory Pressure、Container Restart Recovery、
      Gateway Compatibility、Thermal Stability）；Soak 期間配置變更或非預期崩潰→修復後重跑完整 soak。
    - Weighted Ranking：Scientific reasoning quality 30%、Production stability 25%、
      Multi-user aggregate throughput 20%、Long-context 10%、Tool Calling/Agent completion 10%、
      Single-user speed 5%。Stability-first tie-break；若 SGLang 與 vLLM 相近保留 vLLM；
      若全未達標保留 Golden Baseline。
    - 品質退化容許範圍須在測試前定義且不得事後更改。
    - Priority: Critical

12. **Stage 7 — Production Delivery and Lifecycle Management（S7-AT01..AT10）**
    - 保留既有 API Gateway/URL/Key/Model Alias/permission.json/客戶端相容性；固定 Image Digest、
      Model Revision、Dependencies；建立 Health Check、Automatic Restart、Automatic Rollback、
      版本切換紀錄、Resource Monitoring、可重現安裝流程。
    - 單台 DGX Spark 大型模型切換不得宣稱 Zero Downtime（除非實證）。
    - Rollback Triggers：Model Startup Failure、Health Check Failure、Auth/Permission Regression、
      Repeated Container Crash、Unexpected OOM、Fatal GPU Error、Scientific Quality Regression、
      Severe Throughput Regression、Persistent Thermal Instability。
    - Priority: Critical

13. **Final Deliverables（13 項 + 必須回答的問題）**
    - FINAL_DELIVERY_REPORT.md、PRODUCTION_CONFIGURATION.md、BENCHMARK_COMPARISON.md、
      SCIENTIFIC_QUALITY_REPORT.md、FINAL_SOAK_REPORT.md、API_COMPATIBILITY_REPORT.md、
      ROLLBACK_VALIDATION_REPORT.md、VERIFIED_TECHNICAL_REFERENCES.md、KNOWN_LIMITATIONS.md、
      RETROSPECTIVE.md、可重複安裝/升級 Scripts、完整 Stage-Gated ATDD Test Suite、
      Golden Baseline 與正式版本 Manifest、Hermes Agent Skill（`dgx-spark-fp8-production-optimizer`）
      及其實際驗證紀錄。
    - 最終報告須回答：vLLM vs SGLang 何者更適合？哪種 FP8 加速最穩定？MTP vs DFlash2 何者更適合多人科學研究？
      單使用者 tok/s 提升多少？多使用者 aggregate 提升多少？128K/256K/512K context 實際表現？
      科學推理品質是否下降？Tool Calling 是否受影響？72h Soak 是否通過？哪些技術被淘汰及原因？
      正式部署版本為何？如何恢復 Golden Baseline？是否完全維持原有客戶端設定？
    - Priority: Critical

### Should Have (Important)

1. **Permanent Automation Skill `dgx-spark-fp8-production-optimizer`**
   - 整合到 idea-to-delivery workflow（不衝突），具備：自動讀服務狀態、識別 Golden Baseline、
     ego-lite browser 搜尋驗證、檢查 GitHub Release/Issues/Image、建 Prototype、產生 SPEC/Tickets、
     獨立候選環境、公平 Benchmark、科學品質驗證、Soak Test、Code Review、Gate Decision、
     選擇合格候選、授權內部署、自動回滾、交付報告、Retrospective。
   - 不得因發現新版 Release 就直接更新正式服務；每次升級重新通過適用的 Stage-Gated ATDD。
   - Priority: High

2. **Repository Structure（優先沿用既有結構，避免不必要重構）**
   - 新增：docs/fp8_optimization/、adr/、tickets/、configs/{golden_baseline,vllm_fp8,sglang_fp8}/、
     benchmarks/{datasets,scientific,agentic,concurrency}/、tests/{acceptance,compatibility,regression,soak,rollback}/、
     scripts/{research,deployment,benchmark,monitoring,rollback}/、reports/stage_00..stage_07/、artifacts/。
   - 大型模型權重、敏感配置、完整私有研究資料與大型 Raw Logs 不得直接提交 GitHub。
   - Priority: Medium

### Could Have (Nice to Have)

1. Tokens per Watt-hour 量測（若可取得電力/功耗讀值）。
2. 研究品質非劣性統計檢定（bootstrap CI 等）。
   - Priority: Low

## Technical Constraints

- Programming Language: Python 3 (master py3.6.8 / node13 py3.12), Perl, Bash — follow existing repo.
- Platform: 既有 master（cluster195 = spark）＋ node13（DGX Spark / GB10, aarch64）架構，系統服務以 systemd 管理。
- 既有 vLLM 安裝：`/local_opt/vllm-install-qwen38-v0271`（v0.36.0, 0.36.1.dev0+g770a0d5ea），
  model `/local_opt/vllm-models/Qwen-Qwen4-35B-A3B-FP8`，served as `mel_llm`，
  `vllm-mel.service`（node13, enabled, Restart=no）、watchdog cron（master）為唯一重啟權威。
- 候選路徑：`:8008` nginx → admission gate `:8009` → Bifrost `:8081` → node13:8000。
- 正式路徑：`:9000` nginx → node13:8000（學生端設定不得改動）。
- 監控/記錄不得輸出任何 API token 明文（已於 S13 修正為 `***<last4>`）。
- 不得寫入或提交任何密鑰（`/etc/bifrost/secrets.env`、`students_tokens.json` 等）。
- Soak（S16 / Stage 0）進行中，於 2026-12-26 13:55:30 開始，預定 2026-12-27 13:55:30 滿 24h。

## Integration Requirements

- Existing API Gateway (nginx :9000) — 不變更學生端 URL/Key/Alias（`mel_llm`）。
- Existing model server (vLLM on node13:8000) — 現行 production。
- Existing watchdog/systemd — 保持唯一重啟權威設計。
- Existing backup `/local_opt/vllm-backup-v5/20261225T223922` — 不得刪除。
- ego-lite browser（Profile 5 = mel_ai，`ego-browser nodejs`）— 用於 Stage 1 網頁研究驗證。
- SGLang 候選（Stage 3）— 需獨立環境，不得破壞現行 vLLM。

## User Workflows

1. 學生以既有的 API URL / Key / model alias `mel_llm` 呼叫；不得有任何改動。
2. 每 Stage：plan → acceptance_tests → implement → tests → review → gate_decision → stage_report。
3. 階段結束：證據入 repo、更新狀態、commit/push；Gate 未過不得進下一階段。
4. 最終交付：FINAL_DELIVERY_REPORT.md 等 13 項。

## Verification Requirements

- [x] Functional testing（API contract 11/11、streaming、tool calling、thinking）
- [x] User workflow validation（真實學生 token 走 :9000）
- [x] Performance requirements（單人/多人吞吐、128K–512K 上下文）
- [x] Security requirements（不洩漏 token、permission 不變）
- [x] Documentation completeness
- [x] Actual DGX Spark measurements only; no mock/simulated results

## Non-Goals

- 不允許變更前端/學生端設定、Key、URL、alias、permission。
- 不允許降精度（NVFP4/INT4）取代 FP8 權重。
- 不允許未驗證的 Nightly/Main 進正式服務。
- 不以單人 tokens/s 排名取捨；避免 peak-only 選擇。

## Timeline and Milestones

- Stage 0 soak 完成：~2026-12-27 13:55 CST（之後做 baseline manifest/benchmark/rollback 認證）。
- Stage 1 研究 → Stage 2 vLLM 最佳化 → Stage 3 SGLang → Stage 4 進階 → Stage 5 基準比較 → Stage 6 72h soak → Stage 7 交付。
- 既有 V5 排程（cron 2026-12-27 14:40）將用於 S16 收割（不再進行原 S19 :9000 切換，見 DECISIONS.md）。

## Additional Context

- Target Audience: MEL lab 約 10 位研究學生與其 AI agent。
- Current production benchmark (S14, 2026-12-26): single-user ≈ 37.2 tok/s; 10-way aggregate ≈ 202.6 tok/s;
  TTFT p95 0.65 s @ c=10; gateway overhead < 1 ms; 110K prompt ≈ 6,358 prompt tok/s.
- Soak (started 13:55:30) status must come from `/root/soak_status.json` on master only.
- Linked docs: SPEC.md, ROLLBACK_PLAN.md, ADMISSION_POLICY.md, SUPERVISION.md, MANAGEMENT.md,
  STRESS_TEST_REPORT.md, TOKENS_PER_SECOND_REPORT.md, CUTOVER_PLAN.md, HANDOFF.md, TASK_STATE.json.

---

## Stage Gates (Acceptance IDs)

### Stage 0 — Golden Baseline Certification
- S0-AT01 確認目前 Soak Test 的實際開始、結束時間及測試條件
- S0-AT02 無非預期 OOM
- S0-AT03 無非預期 Container Crash
- S0-AT04 無 GPU、CUDA 或 Driver Fatal Error
- S0-AT05 既有 API 認證及權限測試全部通過
- S0-AT06 原有 Model Alias 完全一致
- S0-AT07 Tool Calling 與 Thinking Mode 正常
- S0-AT08 完成可重現的效能 Benchmark
- S0-AT09 完成 Golden Baseline 備份
- S0-AT10 實際驗證 Rollback 可行性

### Stage 1 — Research and Technical Feasibility
- S1-AT01 所有候選資源均有實際網頁驗證紀錄
- S1-AT02 確認目標模型官方名稱及 Revision
- S1-AT03 確認 vLLM FP8 支援狀態
- S1-AT04 確認 SGLang FP8 支援狀態
- S1-AT05 確認 MTP 相容性
- S1-AT06 確認 DFlash2 相容性
- S1-AT07 完成 GB10 Backend Compatibility Matrix
- S1-AT08 完成第三方 Patch 風險分析
- S1-AT09 完成 Prototype Plan
- S1-AT10 完成 Specification 與後續 ATDD Tickets

### Stage 2 — Stable vLLM FP8 Optimization
- S2-AT01 FP8 Model Weight Revision 與基準一致
- S2-AT02 API Contract 全部通過
- S2-AT03 科學推理品質未超過允許退化範圍
- S2-AT04 Tool Calling 正常
- S2-AT05 無 OOM 或 Fatal Error
- S2-AT06 128K Context 正常
- S2-AT07 多人並行吞吐量不低於基準
- S2-AT08 完成至少 12 小時 Candidate Soak Test
- S2-AT09 Rollback Test 通過

### Stage 3 — Stable SGLang FP8 Prototype
- S3-AT01 SGLang 在 DGX Spark 成功啟動
- S3-AT02 FP8 模型權重未被替換
- S3-AT03 OpenAI-compatible API 測試通過
- S3-AT04 Streaming Response 正常
- S3-AT05 Tool Calling 正常
- S3-AT06 Thinking Mode 正常
- S3-AT07 128K Context 正常
- S3-AT08 Prefix Cache 正確且無跨使用者資料洩漏
- S3-AT09 12 小時 Candidate Soak Test 通過
- S3-AT10 既有客戶端不需要任何修改

### Stage 4 — Advanced FP8 Acceleration
- S4-AT01 所有 Patch 均可追溯來源
- S4-AT02 無未授權模型權重修改
- S4-AT03 Speculative Decoding 正確性驗證通過
- S4-AT04 無 NaN、Inf 或異常輸出
- S4-AT05 科學推理品質回歸測試通過
- S4-AT06 Tool Calling Regression Test 通過
- S4-AT07 長上下文測試通過
- S4-AT08 多人並行測試通過
- S4-AT09 24 小時 Candidate Soak Test 通過
- S4-AT10 相對低風險方案具有實質效能改善

### Stage 6 — Production Qualification (Hard Gates)
- API compatibility 100% / API Key compatibility 100% / Model Alias compatibility 100% / Permission compatibility 100%
- Unexpected OOM 0 / Unexpected Crash 0 / Fatal GPU Error 0 / Critical Security Regression 0 / Cross-user Data Leakage 0
- Rollback Test PASS / Scientific Quality within non-inferiority margin / Tool Calling within non-inferiority margin
- Final Soak Test ≥ 72 hours
- Weighted ranking: Quality 30 / Stability 25 / Aggregate 20 / Long-context 10 / Agent 10 / Single-user 5

### Stage 7 — Production Delivery
- S7-AT01 正式部署成功
- S7-AT02 原有客戶端無須修改
- S7-AT03 實際 API Smoke Test 通過
- S7-AT04 Health Monitoring 正常
- S7-AT05 Automatic Restart 正常
- S7-AT06 Automatic Rollback 實測通過
- S7-AT07 重新開機後服務可正常恢復
- S7-AT08 安裝流程具備 Idempotency
- S7-AT09 文件與實際部署一致
- S7-AT10 Code Review 無未解決 Critical Issue

---

## Execution Directive

現在開始執行本計畫：先讀取並啟用 idea-to-delivery Skill，檢查現有 Repository、DGX Spark 環境
及目前 FP8 Soak Test 狀態，從 Stage 0 開始，依 Stage-Gated ATDD 逐步完成。
不得只提供建議或計畫書；必要權限或工具缺失必須明確指出 Blocker，不得虛構執行結果。
最終成功標準：完全維持既有客戶端相容性與 FP8 科學推理品質前提下，交付經過長時間驗證、
可重現、可維護、可回滾，且具有最佳實際研究吞吐量的 DGX Spark 推理服務。
