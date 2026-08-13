# HMA LLM Benchmark

[English](README.md) · [即時排行榜](https://pxxd1998.github.io/hma-llm-benchmark/)

這是一套小型、可重現的 LLM Benchmark：固定 Hermes Agent 評測外殼，只替換下列設定進行比較：

```text
Provider × Model × Reasoning effort
```

每個模型會收到相同的任務工作區與只能使用檔案工具的 Hermes harness。Benchmark 擷取模型產生的 Git patch，套用到全新副本，再於無網路 Docker 容器內執行可程式化驗證器。評分不使用 LLM-as-a-judge。

## 已發布的煙霧測試結果

目前消毒後的公開快照共有 11 次成功執行，涵蓋四種模型設定：

| Provider | 實際解析模型 | Reasoning | 題目／執行數 | 通過 | Pass@1 | 成本狀態 |
|---|---|---|---:|---:|---:|---|
| DeepSeek | `deepseek-v4-flash` | low | `slugify` × 2 | 2/2 | 100% | 合計估算 US$0.00155470 |
| OpenAI Codex | `gpt-5.6-luna` | medium | 3 題 × 1 | 3/3 | 100% | 訂閱內含額度；沒有獨立美元帳單 |
| OpenAI Codex | `gpt-5.6-luna` | high | 3 題 × 1 | 3/3 | 100% | 訂閱內含額度；沒有獨立美元帳單 |
| OpenAI Codex | `gpt-5.6-luna` | xhigh | 3 題 × 1 | 3/3 | 100% | 訂閱內含額度；沒有獨立美元帳單 |

Luna 三種 effort 中，medium 使用 1,383 reasoning tokens、耗時 82.985 秒；high 使用 2,016、耗時 92.370 秒；xhigh 使用 2,937、耗時 119.384 秒。三者在這個小型題庫取得相同分數。這些都是單次觀察，不是穩定度估計。

這只能證明評測管線能實際運作，不是通用模型排行。目前題庫只有三個小型 Python 任務；DeepSeek Flash 是同一題兩次，Luna 每種 effort 各涵蓋全部三題一次。

公開匯出會刻意排除 Session 識別碼、Agent 原始輸出、patch、本機路徑、時間戳與逐項隱藏測試細節。消毒後的機器可讀資料位於 [`docs/results.json`](docs/results.json)。

## 運作方式

```text
選擇 Provider／Model／Reasoning
        ↓
建立暫時 Git 工作區
        ↓
Hermes Agent 以 safe mode＋file tools 修改檔案
        ↓
擷取 Git binary patch
        ↓
將 patch 套用到全新任務副本
        ↓
在無網路、唯讀 Docker 容器執行隱藏 verifier
        ↓
保存 JSONL 結果並產生可排序報表
```

### 公平性契約

- 不同模型設定使用相同 Hermes Agent harness。
- 固定使用 `--safe-mode --toolsets file`。
- 不載入 User Memory、Skills、Plugins 或 MCP servers。
- Agent 工作區包含任務說明與可修改檔案，但不包含 verifier 資料夾。
- 評分只移送相對 baseline 的 patch。
- Patch 會套用到新的任務副本。
- Verifier 無網路、檔案系統唯讀、移除 Linux capabilities，並限制 CPU、記憶體與 process 數量。
- 分別記錄使用者要求的模型別名與 Hermes 實際解析的模型 ID。
- 每個 `provider × resolved model × reasoning × harness` 都是獨立排行榜列。

## 環境需求

- Python 3.11 以上
- Git
- Docker
- 已設定至少一個 Provider 的 [Hermes Agent](https://github.com/NousResearch/hermes-agent)

檢查環境：

```bash
python3 --version
git --version
docker version
hermes --version
```

## 快速開始

列出內建題目，不呼叫 LLM：

```bash
python3 -m hma_bench list
```

只預覽，不呼叫 LLM、不花模型 Token：

```bash
python3 -m hma_bench run \
  --provider deepseek \
  --model deepseek-chat \
  --reasoning low \
  --task slugify
```

明確確認後正式執行：

```bash
python3 -m hma_bench run \
  --provider deepseek \
  --model deepseek-chat \
  --reasoning low \
  --task slugify \
  --runs 3 \
  --max-cost-usd 0.10 \
  --yes
```

要更換 LLM，只需修改：

```text
--provider ... --model ... --reasoning ...
```

未指定 `--task` 時，會執行全部內建題目。

## 內建題目

| 任務 | 測量能力 |
|---|---|
| `slugify` | Unicode 正規化與 deterministic slug 產生 |
| `nested-config` | 含邊界條件的巢狀 dict/list 讀取 |
| `retry-policy` | deterministic exponential backoff 與輸入驗證 |

這些題目刻意維持小型，用於驗證評測管線與建立可換模型的初始 harness；題數不足以代表廣泛軟體工程能力。

## 結果與報表

本機原始執行資料會寫入指定的 results 目錄：

```text
results/
├── results.jsonl
├── latest-summary.json
├── report/
│   ├── index.html
│   └── leaderboard.json
└── runs/<run-id>/
    ├── result.json
    ├── model.patch
    ├── agent-stdout.txt
    └── agent-stderr.txt
```

原始目錄可能包含本機稽核資料，因此已被 Git 忽略。

從一個或多個結果目錄產生消毒後的靜態網站：

```bash
python3 -m hma_bench publish-report \
  --results-dir results \
  --results-dir results-smoke \
  --output-dir docs
```

匯出器會保留彙總指標與可重現環境資訊，同時移除私人執行識別資料與原始 Log。

## 成本邊界

真實執行必須提供 `--yes`。未提供時只顯示預覽，在呼叫 LLM 前結束。

`--max-cost-usd` 是請求完成後的停止閘門：每次請求完成後，若已知累積成本達到門檻，就不再啟動後續執行。它無法取消 Provider 已接受的單次請求，也不能取代 Provider 端硬性預算。

若 Provider 沒提供帳單資料，Hermes 可能記錄估算成本及價格資料來源，而非實際扣款。

## 測試

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q hma_bench tasks tests
```

目前候選通過九項單元／整合測試，涵蓋 Docker verifier、零 LLM 預覽、hidden verifier 分離、公開匯出消毒與多來源結果彙總。

## 資安與隱私

公開網站只發布消毒後的量化指標，排除：

- Hermes Session ID
- Agent 原始 stdout／stderr
- 模型 patch
- 本機檔案路徑
- 執行時間戳
- Verifier 逐項檢查細節
- 憑證與 Provider Token

v0.1 的 Agent process 仍在 Host 執行。其工作區與 hidden verifier 做路徑分離，但這不是能抵禦惡意 Agent 的強沙箱；Verifier 才有較強的 Docker 隔離。若要經營公開防作弊排行榜，還需要把 Agent runtime 本身容器化。

## 已知限制

- 三個小型 Python 任務不能代表通用 Coding 能力。
- 單次成功不是穩定性估計；每個設定至少建議重跑三次。
- Provider 可用性、模型別名、價格與模型行為都可能變動。
- 公開成本可能是估算值，不是帳單值。
- Wall-clock 時間會受 Provider 與 Host 負載影響。
- 本專案是獨立作品，不是 Nous Research、Hermes Agent、DataCurve 或 DeepSWE 的官方 Benchmark。

## 授權

第一次公開版本尚未選擇開源授權。Repo 公開不等於授予再利用權利；日後可另行明確決定並加入 License。
