**语言 / Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# 格物（Dianalyze）— 每周热点与证据分析

[![Tests](https://img.shields.io/badge/tests-pytest-green)](https://github.com/dreamnight16/weekly-hotspot/actions)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)

收集每周热点素材，在分析之前建立证据档案，可以选择运行五阶段辩证/经验分析流水线。只走证据路径时，不需要模型即可从抓取或缓存的来源生成 JSON 和 Markdown；启用分析后，断言会被分类并评估风险，审阅结论会真正作用到文本，最后由确定性发布门禁决定结果能否发布。

![证据流水线与评测切分](docs/evaluation-flow.svg)

*按当前实现绘制的数据流；计数与分数来自仓库内的 fixture。这是技术图，不是产品截图。*

![格物网页首页，1440×900 桌面](docs/screenshots/dndl4/home-1440.png)

![格物网页期次页，1440×900 桌面](docs/screenshots/dndl4/week-1440.png)

![格物网页首页，390×844 移动端](docs/screenshots/dndl4/home-390.png)

*格物网页构建（DNDL 4.0），2026-W51：桌面端首页与期次页 1440×900，移动端首页 390×844。截自本提交的本地 Astro 构建。移动端是 390 px 真实视口，不是桌面截图缩放。*

## 架构

```
微博 / 知乎 / Hacker News
  ↓ Phase 0：抓取 + 去重 + 缓存回退
  ↓ Phase 0.5：证据建档（来源、片段、断言）
  ↓ Phase 1-5：辩证分析 + 经验检验（可选模型）
  ↓ 断言分类 → 修订（KEEP / QUALIFY / REWRITE / REMOVE）
  ↓ 发布门禁：ALLOW / DEGRADE / BLOCK
输出 → JSON + Markdown → Blog-mizuki；每周数据 → Astro 站点
```

## 项目结构

```
weekly-cli/              # Python CLI 流水线
  main.py                # 编排器，Phase 0-5 以及 Phase 0.5 证据建档
  config.py              # 环境变量配置 + 路径安全校验
  schema.py              # Pydantic v2 模型（来源、断言、周报）
  merger.py              # 合并辩证与经验阶段的输出
  quality.py             # 发布门禁、引用存在性、引用支持校验
  search.py              # DuckDuckGo + Bing 搜索与去重

  scraper/               # 热点抓取与缓存回退
  evidence/              # 事实层，先于分析运行
    sources.py           #   来源记录、页面抓取、转载识别
    claims.py            #   断言分类、风险评级、模糊限定
    collector.py         #   查询扩展、检索、档案组装
    store.py             #   按内容指纹缓存的档案
    citation.py          #   确定性的断言—来源支持校验
  dialectical/           # grasping、contradiction、unfolding、positioning、practice
  empirical/             # verifier、adversary、causal、connections、quantitative、scenarios
  narrative/             # 文章生成与修订应用
  tracking/events.py     # 稳定事件 ID、聚类、跨周修订
  evaluation/
    runner.py            #   回放集（66 例，CI 门禁）
    holdout.py           #   引用留出集 + 泄漏检查
    metrics.py           #   回放指标
    cases/               #   从历史周报产出中抽取的回放案例
    holdout/             #   W21-W29 的独立引用案例
  prompts/               # 外部化 LLM 提示词模板
  tests/                 # 单元与集成测试
  test_config.py test_main.py test_search.py

web/                     # Astro 静态站点
  src/pages/             #   周列表、周详情、方法页、评测页
  src/components/        #   .astro 组件
  src/data/weekly/       #   站点读取的每周 JSON
  src/lib/weeks.ts       #   数据加载与类型
```

### 证据链

检索发生在分析之前，每条关键断言都带有类型、核验状态和证据 ID。对动机的推断只能作为假设发布；审阅结论会作用到正文，而不只是打印在报告里。发布门禁会阻断悬空引用和残留的高风险断言，并在引用不能支持断言时降级输出。详见 [docs/dianalyze-v3-evidence-layer.md](docs/dianalyze-v3-evidence-layer.md)。

## 评测

三套切分分开维护，都不是真实世界基准：

- **回放集**：66 个固定案例，来自历史周报产出（62 个种子案例、4 个构造案例），用于防止规则回归，不用来估计新主题上的准确率。
- **引用测试切分**：31 个来自 W21/W22/W26/W27/W29 的案例。每条由一名标注者对照被引来源标为 `support`、`insufficient` 或 `refute`；计入指标，且未用于选择引用阈值。
- **引用校准切分**：6 个来自 W24 的案例。引用重合阈值曾在该事件上校验，因此保留在 fixture 中但不计分，也不能用来证明泛化。

当前结果：

| 指标 | 数值 |
|---|---|
| 回放：无依据事实断言率 | 0.939 |
| 回放：错误动机归因率 | 0.000 |
| 回放：高风险断言证据覆盖率 | n/a（66 例修订后均无高风险断言） |
| 回放：严重错误拦截率 | 0.727 |
| 回放：有效分析保留率 | 0.979 |
| 测试切分：引用支持精确率 | 0.773（17 / 预测支持 22） |
| 测试切分：引用支持召回率 | 0.895（17 / 金标支持 19） |
| 测试切分：F1 / 准确率 | 0.829 / 0.774（24 / 31） |
| 测试切分：反驳识别 | 1 / 3 |

覆盖率返回 `n/a` 而不是 1.0 是刻意设计：空的高风险集合不能证明分析有据。早期 37 例留出口径把 W24 计入，而阈值正是在 W24 上校验的；该口径已作废。计分的测试切分是五个周的 31 例，只有单人标注。检查器是词法级的（字符二元组重合，加数字与否定校验），会漏掉改写，也会被转述动词误导。7 条错误与 6 例校准切分列在 [docs/evaluation-protocol.md](docs/evaluation-protocol.md)。

## 使用

### 手动运行

```bash
# 可选：启用分析阶段
export DEEPSEEK_API_KEY=sk-your-key
export BLOG_CONTENT_DIR="$HOME/Documents/Blog-mizuki/src/content/weekly"

python -m pip install -r weekly-cli/requirements.txt
cd weekly-cli && python main.py
```

只走证据路径不需要 `DEEPSEEK_API_KEY`；模型分析还需要 `weekly-cli/requirements-llm.txt`。

### 站点

```bash
cd web
npm ci
npm run build
npm run preview
```

### 测试与评测

```bash
python -m pytest -q

# 回放集；案例违反规则时退出码非零
python weekly-cli/evaluation/runner.py

# 引用留出集；与回放集发生泄漏时退出码非零
python weekly-cli/evaluation/holdout.py
```

### 自动运行

`.github/workflows/weekly-analysis.yml` 每周运行，把结果写入 Blog-mizuki。可选 GitHub Secrets：`DEEPSEEK_API_KEY`、`BLOG_PAT`。如果 `BLOG_PAT` 缺失或无法读取 `Blog-mizuki`，跳过博客推送，Web 数据仍会提交。

## 技术栈

- **核心**：Python 3.11+、Pydantic v2、httpx、ddgs、固定提交的 chinese-scraper-utils
- **可选分析**：通过 OpenAI SDK 调用 DeepSeek API（辩证阶段 `deepseek-v4-pro`，经验阶段 `deepseek-v4-flash`）
- **前端**：Astro ^7.3.7、TypeScript ^7.0.2、静态 `.astro` 组件；无客户端框架；界面使用随仓库引入的 DNDL 4.0 固定层（`web/public/vendor/dndl4/`），页面样式只消费语义令牌
- **存储**：仓库内 JSON 文件；无数据库

## 限制

- 引用检查器是确定性的词法校验，不证明语义蕴含，不能当作事实核查系统。
- 留出集只测引用支持，不测检索覆盖、断言抽取完整性和生成文本质量。
- 66 例回放集是调参材料，其指标描述规则在已知产出上的行为，不代表新主题上的表现。
- 计分的引用测试切分只有 31 例、单人标注；W24 的 6 例校准样本不计分。精确率与召回率的不确定性较大，反驳识别偏弱。
- 模型分析需要 API Key。测试不调用在线模型或付费 API。

## 相关项目

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — 本项目使用的通用工具库
- [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) — 每周报告发布在 dreamnight.net.cn

---

<div align="center">

**Language / 语言 / 言語**

[**English**](README.md) | [**简体中文**](README.zh-CN.md) | [**繁體中文**](README.zh-Hant.md) | [**日本語**](README.ja.md)

</div>
