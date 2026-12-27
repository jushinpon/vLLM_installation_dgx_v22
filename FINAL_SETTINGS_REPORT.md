# 最終 LLM 最佳設定報告（DGX Spark GB10 / Qwen4-35B-A3B FP8）

產出時間：2026-12-28 01:00 CST ｜ 決策者：Pon（本報告提供數據，由你決定採用哪個設定）
執行環境：node13（NVIDIA GB10, 128GB unified, driver 580.159.03, CUDA 13.0, aarch64）
共同條件：vLLM `0.36.1.dev0+g770a0d5ea.d20261225`、同一份 `Qwen/Qwen4-35B-A3B-FP8` 權重（未改精度）、
所有非 MTP 參數相同（tp=1, gpu 0.75, max_model_len 560000, max_num_batched_tokens 16384,
max_num_seqs 10, kv_cache_dtype fp8, prefix caching, chunked prefill, qwen4 tool/reasoning parser, moe triton）。

## 1. 結論（建議，等你拍板）

- **若目標是「單人互動速度大幅提升」→ 推薦 A2：`--spec-method qwen4_exp_mtp --spec-tokens 1`**
  單人解碼速率中位數 **51.6–51.8 tok/s**（基準 38.25 → **+35%**），TTFT 幾乎不變（0.12 vs 0.11 s），
  probes 全 PASS，2h soak 零失敗，rollback 已驗證。
- **A3（spec-tokens 2）**：單人 50.9 tok/s（與 A2 同級、略低 1–2%）；併發數字與 A2 差異在量測噪音內。
- **A4（spec-tokens 3）**：單人 50.9 tok/s，未再提升，TTFT 略增（0.15 s）→ 不建議。
- **A0（基準，無 speculative）**：多人併發結果與 MTP 無統計上可分辨差異；若你只在意穩定性與最保守 → 維持 A0。
- **不要把 MTP 說成「提升多人吞吐」**：本次資料顯示多人聚合速率雜訊很大（A0 c10 兩次 240 vs 98 tok/s），
  沒有證據顯示 MTP 對高併發有增益或損失。MTP 的確定收益是**單人解碼 +35%**。

## 2. 量測方法

- bench harness：`scripts/benchmark/bench_candidate.py`（同題目、temp 0、streaming、max_tokens 256、
  reasoning_effort=none；單人 5 題；c=4 8 題；c=10 20 題；110K prompt 1 題）。
- probes：`scripts/benchmark/probes.py`（chat、17×23=391、tool call get_weather、thinking high、streaming、JSON mode）。
- candidate soak：`scripts/monitoring/soak_candidate.py` 每 60 s 一筆（health + 1 個 16-token chat + metrics），
  每個 candidate **2 小時**（依你 18:15 指示改為 2h，非原 IDEAS 的 12/24/72h）。
- 每個候選皆為獨立埠（8011）手動啟動，產線服務 `vllm-mel.service` 在測試期間停用（依你指示，單張 GB10 一次只能一個 LLM）。

## 3. 效能結果（同一 harness；A0/A2/A3 各跑兩輪）

| 設定 | c=1 解碼 tok/s (run1 / run2) | c=1 TTFT p50 | c=4 聚合 tok/s | c=4 TTFT p95 | c=10 聚合 tok/s | c=10 TTFT p95 | 110K prompt tok/s |
|---|---|---:|---:|---:|---:|---:|---:|
| **A0** 基準（無 spec） | 38.25 / 38.26 | 0.11 s | 91.4 / 54.2 | 0.17–0.27 s | 240.1 / 98.0 | 0.29–1.76 s | 6355 / 5100 |
| **A2** MTP spec-tokens=1 | **51.77 / 51.59** | 0.12 s | 61.2 / 48.4 | 0.34–1.18 s | 193.5 / 175.9 | 0.33 s | 6197 / 6158 |
| **A3** MTP spec-tokens=2 | 50.89 / 50.75 | 0.13 s | 106.3 / 55.0 | 0.36–1.19 s | 236.7 / 188.3 | 0.31–0.43 s | 6198 / 6174 |
| **A4** MTP spec-tokens=3 | 50.86 | 0.15 s | 65.2 | 0.43 s | 203.9 | 0.40 s | 6139 |

- 單人（c=1）非常穩定（重跑差 <0.3%）：**MTP 三個變體都在 50.8–51.8，基準 38.25 → +33~35%**。
- 併發（c=4/10）**同一設定重跑差異可達 2 倍**（A0 c10 240 vs 98），因此不做排名；需要更嚴謹時要多次重跑＋固定 warm-up。
- 110K prompt prefill 不受 MTP 影響（~6,150–6,350 prompt tok/s），只因整體系統狀態有小幅波動。

## 4. MTP 內部數據

| 設定 | mean acceptance length | bench 期間 draft 接受率（重跑輪） |
|---|---:|---:|
| A2 (spec-tokens=1) | 1.74 | 74.0% |
| A3 (spec-tokens=2) | 2.21 | 60.4% |
| A4 (spec-tokens=3) | 3.91 (soak 平均) | ~56%（推估） |

- soak 小請求（"Reply with OK" 16 tok）接受率 100%，代表 MTP 對簡單短回覆幾乎零成本。
- 記憶體：MTP 開啟後模型載入 36.56 GiB、可用 KV 30.78 GiB（gpu_util 0.75、上限 91.22 GiB，仍保留 ~24.5 GiB）。

## 5. 穩定性與相容性（實測）

| 項目 | A0 | A2 | A3 | A4 |
|---|---|---|---|---|
| 2h soak 取樣數 | —（S0 已有 24.17h 紀錄） | 120 | 120 | 120 |
| health/chat 失敗 | 0（S0） | 0 / 0 | 0 / 0 | 0 / 0 |
| chat 最長延遲 | — | 0.11 s | 0.12 s | 0.13 s |
| KV 使用峰值 | — | 0.0% | 0.0% | 0.0% |
| probes（chat/391/tool/thinking/stream/JSON） | PASS | PASS | PASS | PASS |
| 切換後產線回歸（contract 11/11 + probes） | PASS（00:33、00:46 兩次） | — | — | — |

- 所有候選 soak 期間 0 次 OOM、0 次 crash、0 次 health/chat 失敗。
- 測試結束後已把 production 還原為 **A0 基準**（`vllm-mel.service` active、MainPID 423033）：
  `GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh` → **passed=11 failed=0**（00:46:09）、
  FINAL probes PASS（00:46:29）、watchdog `PROBE_OK`（00:48:02）。
  期間唯一一次 watchdog 探測失敗（00:46:02，剛好在後端啟動中，count=1/3）已於下一輪自動恢復，fail_count=0。

## 6. 限制（未證明的事）

1. 品質驗證只有 probe 級（數學 391、tool call、thinking、JSON mode），**沒有**跑完整科學品質 non-inferiority 套件。
2. 併發聚合數據雜訊大（單輪 n 小、warm-up/前綴快取狀態會影響），未達可宣稱排名。
3. 長上下文只測 110K prompt（~6.2K prompt tok/s）；128K/256K/560K 完整矩陣未測。
4. SGLang 未測（時間與相容性，仍列為後續選項）。
5. A4 只跑一輪 bench（c1 數值仍與 A2/A3 一致 50.86，故結論可用）。

## 7. 如果你要採用 A2（或 A3/A4）— 切換方式

目前產線是 A0（systemd `vllm-mel.service` — launch script 為 `/local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh`）。
採用 MTP 只需在該 launch script 的 CMD 加入兩行參數（並保留備份）：

```bash
# 備份
cp /local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh \
   /local_opt/vllm-service-qwen35b/bin/launch_vllm_v022_qwen35b_node13.sh.bak_A0
# 在 CMD+=(...) 區塊加入（A2 用 1；A3 用 2）
CMD+=(--spec-method 'qwen4_exp_mtp')
CMD+=(--spec-tokens '1')
# 重啟 + 驗證
systemctl restart vllm-mel.service            # node13
GW=http://127.0.0.1:9000 bash /root/api_contract_check.sh   # 期望 passed=11 failed=0
```
（也可以直接複製 `configs/vllm_fp8/candidates/A2_mtp1_launch.sh` 的 CMD 參數組合；埠仍是 8000、alias `mel_llm`、金鑰/URL/permission 完全不變。）

回滾：還原 `.bak_A0`，`systemctl restart vllm-mel.service`，再跑一次 contract 11/11。

## 8. 證據檔案（repo `reports/stage_02/raw_logs/`）

- `A0_bench_summary.json` / `A0r2_bench_summary.json` / `A2*` / `A3*` / `A4_bench_summary.json`
- `A2_soak.jsonl`、`A3_soak.jsonl`、`A4_soak.jsonl`（各 120 筆）＋ `*_soak_summary.json`
- `A*_probes.json`、`FINAL_probes_r2.json`、`final_contract.txt`、`final_contract_r2.txt`
- `sweep.log`、`r2.log`（完整時間軸）
- harness：`scripts/benchmark/bench_candidate.py`、`scripts/benchmark/probes.py`、`scripts/monitoring/soak_candidate.py`、`scripts/deployment/s2_sweep.sh`、`scripts/deployment/s2_r2.sh`
