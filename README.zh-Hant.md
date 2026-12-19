**語言 / Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# 格物（Dianalyze）— 每週熱點與證據分析

[![Tests](https://img.shields.io/badge/tests-pytest-green)](https://github.com/dreamnight16/weekly-hotspot/actions)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)

收集每週熱點素材，在分析之前建立證據檔案，可選擇執行五階段辯證／經驗分析流程。只走證據路徑時，不需要模型即可從抓取或快取的來源產生 JSON 與 Markdown；啟用分析後，斷言會被分類並評估風險，審閱結論會實際套用到文本，最後由確定性的發布閘門決定結果能否發布。

![證據流水線與評測切分](docs/evaluation-flow.svg)

*依目前實作繪製的資料流；計數與分數來自倉庫內的 fixture。這是技術圖，不是產品截圖。*

![格物網頁首頁，1440×900 桌面](docs/screenshots/dndl4/home-1440.png)

![格物網頁期次頁，1440×900 桌面](docs/screenshots/dndl4/week-1440.png)

![格物網頁首頁，390×844 行動端](docs/screenshots/dndl4/home-390.png)

*格物網頁建置（DNDL 4.0），2026-W51：桌面端首頁與期次頁 1440×900，行動端首頁 390×844。截自本次提交的本地 Astro 建置。行動端是 390 px 真實視口，不是桌面截圖縮放。*

## 架構

```
微博 / 知乎 / Hacker News
  ↓ Phase 0：抓取 + 去重 + 快取回退
  ↓ Phase 0.5：證據建檔（來源、片段、斷言）
  ↓ Phase 1-5：辯證分析 + 經驗檢驗（可選模型）
  ↓ 斷言分類 → 修訂（KEEP / QUALIFY / REWRITE / REMOVE）
  ↓ 發布閘門：ALLOW / DEGRADE / BLOCK
輸出 → JSON + Markdown → Blog-mizuki；每週資料 → Astro 網站
```

## 專案結構

```
weekly-cli/              # Python CLI 流程
  main.py                # 編排器，Phase 0-5 以及 Phase 0.5 證據建檔
  config.py              # 環境變數設定 + 路徑安全檢查
  schema.py              # Pydantic v2 模型（來源、斷言、週報）
  merger.py              # 合併辯證與經驗階段的輸出
  quality.py             # 發布閘門、引用存在性、引用支持檢查
  search.py              # DuckDuckGo + Bing 搜尋與去重

  scraper/               # 熱點抓取與快取回退
  evidence/              # 事實層，先於分析執行
    sources.py           #   來源記錄、頁面抓取、轉載辨識
    claims.py            #   斷言分類、風險評級、模糊限定
    collector.py         #   查詢擴展、檢索、檔案組裝
    store.py             #   依內容指紋快取的檔案
    citation.py          #   確定性的斷言—來源支持檢查
  dialectical/           # grasping、contradiction、unfolding、positioning、practice
  empirical/             # verifier、adversary、causal、connections、quantitative、scenarios
  narrative/             # 文章生成與修訂套用
  tracking/events.py     # 穩定事件 ID、聚類、跨週修訂
  evaluation/
    runner.py            #   回放集（66 例，CI 閘門）
    holdout.py           #   引用留出集 + 洩漏檢查
    metrics.py           #   回放指標
    cases/               #   從歷史週報產出抽取的回放案例
    holdout/             #   W21-W29 的獨立引用案例
  prompts/               # 外部化 LLM 提示詞範本
  tests/                 # 單元與整合測試
  test_config.py test_main.py test_search.py

web/                     # Astro 靜態網站
  src/pages/             #   週列表、週詳情、方法頁、評測頁
  src/components/        #   .astro 元件
  src/data/weekly/       #   網站讀取的每週 JSON
  src/lib/weeks.ts       #   資料載入與型別
```

### 證據鏈

檢索發生在分析之前，每條關鍵斷言都帶有類型、核驗狀態與證據 ID。對動機的推斷只能作為假設發布；審閱結論會套用到正文，而不只是列印在報告裡。發布閘門會阻擋懸空引用與殘留的高風險斷言，並在引用無法支持斷言時降級輸出。詳見 [docs/dianalyze-v3-evidence-layer.md](docs/dianalyze-v3-evidence-layer.md)。

## 評測

三套切分分開維護，都不是真實世界基準：

- **回放集**：66 個固定案例，來自歷史週報產出（62 個種子案例、4 個建構案例），用於防止規則回歸，不用來估計新主題上的準確率。
- **引用測試切分**：31 個來自 W21/W22/W26/W27/W29 的案例。每條由一名標註者對照被引來源標為 `support`、`insufficient` 或 `refute`；計入指標，且未用於選擇引用閾值。
- **引用校準切分**：6 個來自 W24 的案例。引用重合閾值曾在該事件上校驗，因此保留在 fixture 中但不計分，也不能用來證明泛化。

目前結果：

| 指標 | 數值 |
|---|---|
| 回放：無依據事實斷言率 | 0.939 |
| 回放：錯誤動機歸因率 | 0.000 |
| 回放：高風險斷言證據覆蓋率 | n/a（66 例修訂後均無高風險斷言） |
| 回放：嚴重錯誤攔截率 | 0.727 |
| 回放：有效分析保留率 | 0.979 |
| 測試切分：引用支持精確率 | 0.773（17 / 預測支持 22） |
| 測試切分：引用支持召回率 | 0.895（17 / 金標支持 19） |
| 測試切分：F1 / 準確率 | 0.829 / 0.774（24 / 31） |
| 測試切分：反駁辨識 | 1 / 3 |

覆蓋率回傳 `n/a` 而非 1.0 是刻意設計：空的高風險集合不能證明分析有據。早期 37 例留出口徑把 W24 計入，而閾值正是在 W24 上校驗的；該口徑已作廢。計分的測試切分是五個週的 31 例，只有單人標註。檢查器是詞法層級的（字元二元組重合，加上數字與否定檢查），會漏掉改寫，也會被轉述動詞誤導。7 條錯誤與 6 例校準切分列在 [docs/evaluation-protocol.md](docs/evaluation-protocol.md)。

## 使用

### 手動執行

```bash
# 可選：啟用分析階段
export DEEPSEEK_API_KEY=sk-your-key
export BLOG_CONTENT_DIR="$HOME/Documents/Blog-mizuki/src/content/weekly"

python -m pip install -r weekly-cli/requirements.txt
cd weekly-cli && python main.py
```

只走證據路徑不需要 `DEEPSEEK_API_KEY`；模型分析還需要 `weekly-cli/requirements-llm.txt`。

### 網站

```bash
cd web
npm ci
npm run build
npm run preview
```

### 測試與評測

```bash
python -m pytest -q

# 回放集；案例違反規則時退出碼非零
python weekly-cli/evaluation/runner.py

# 引用留出集；與回放集發生洩漏時退出碼非零
python weekly-cli/evaluation/holdout.py
```

### 自動執行

`.github/workflows/weekly-analysis.yml` 每週執行，把結果寫入 Blog-mizuki。可選 GitHub Secrets：`DEEPSEEK_API_KEY`、`BLOG_PAT`。如果 `BLOG_PAT` 缺失或無法讀取 `Blog-mizuki`，跳過部落格推送，Web 資料仍會提交。

## 技術棧

- **核心**：Python 3.11+、Pydantic v2、httpx、ddgs、固定提交的 chinese-scraper-utils
- **可選分析**：透過 OpenAI SDK 呼叫 DeepSeek API（辯證階段 `deepseek-v4-pro`，經驗階段 `deepseek-v4-flash`）
- **前端**：Astro ^7.3.7、TypeScript ^7.0.2、靜態 `.astro` 元件；無客戶端框架；介面使用隨倉庫引入的 DNDL 4.0 固定層（`web/public/vendor/dndl4/`），頁面樣式只消費語意權杖
- **儲存**：倉庫內 JSON 檔案；無資料庫

## 限制

- 引用檢查器是確定性的詞法檢查，不證明語意蘊含，不能當作事實查核系統。
- 留出集只測引用支持，不測檢索覆蓋、斷言抽取完整性與生成文本品質。
- 66 例回放集是調參材料，其指標描述規則在已知產出上的行為，不代表新主題上的表現。
- 計分的引用測試切分只有 31 例、單人標註；W24 的 6 例校準樣本不計分。精確率與召回率的不確定性較大，反駁辨識偏弱。
- 模型分析需要 API Key。測試不呼叫線上模型或付費 API。

## 相關專案

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — 本專案使用的通用工具庫
- [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) — 每週報告發布在 dreamnight.net.cn

---

<div align="center">

**Language / 语言 / 言語**

[**English**](README.md) | [**简体中文**](README.zh-CN.md) | [**繁體中文**](README.zh-Hant.md) | [**日本語**](README.ja.md)

</div>
