# 评测协议：回放集、引用测试切分与校准切分

本文固定当前评测口径。目的是把"规则在历史样本上还能跑通"、"引用是否真的支持断言"与
"阈值在哪些样本上选过"分开，避免把调参样本的通过率当成质量证明。

## 1. 三套样本，三种用途

| 样本 | 来源 | 用途 | 不用于 |
|---|---|---|---|
| 回放集 66 例 | W31/W32/W33/W34/W37/W38/W39/W41 的周报产出，62 例由 `seed_cases.py` 抽取，4 例构造 | 规则回归：修订后高风险断言是否清零、禁用措辞是否残留、分析是否被过度删除 | 估计真实世界准确率；阈值调参后仍用它证明泛化 |
| 引用测试切分 31 例 | W21/W22/W26/W27/W29 的真实 event/evidence | 估计"引用来源是否支持断言"的精确率/召回率 | 调阈值；检索覆盖、抽取完整性、端到端生成质量 |
| 引用校准切分 6 例 | W24 的真实 event/evidence | 保留阈值选择所用到的事件，使排除过程可复现 | 计入测试指标；证明泛化 |

引用样本每条包含：`claim`、该事件的全部候选 `sources`、`citedSourceIds`、
人工 `gold`（support / insufficient / refute）与 `labelNote`。

## 2. 人工标签规则

标注只读被引用的那条（或那几条）来源正文，不替来源补全常识，也不看同事件的其他来源。

- `support`：引用文本直接蕴含断言，包括数值、年份、主体和否定极性一致。
- `insufficient`：引用文本没有提供断言所需的信息；即使别的事件来源能证明，也算不足。
- `refute`：引用文本与断言方向相反，典型是数字不符、涨跌相反、肯定/否定相反。

当前 31 + 6 例均为单人标注，尚未做双人盲标，也没有计算标注者一致性。`labelNote` 记录
每条的判断依据；有争议时以引用原文为准，不修改标签去迁就检查器输出。

## 3. 污染与切分处理

阈值 `CITATION_OVERLAP_THRESHOLD = 0.30` 曾在 W24 极兔立案事件上校验过。W24 的 6 条
案例仍保留在 fixture 中，但标为 `split: "calibration"`，不计入测试指标。`load_cases()`
默认只返回测试切分；若测试切分里出现 W24，直接抛 `ValueError`。

早期版本的文档称 W24 案例已被删除，实际 fixture 保留了这 6 条，并把它们计入了 37 例指标；
那个 37 例口径因此作废（旧值 P=0.808、R=0.913、F1=0.857、accuracy=0.811、反驳 1/4）。
当前只报告 31 例测试切分。

`evaluation/holdout.py` 默认执行泄漏检查，发现任一项即退出码 1：

- `caseId` 与回放集或校准切分重复；
- 周份与回放集或校准切分重叠；
- 来源 URL 与回放集或校准切分重复（忽略 http/https、`www.`、尾斜杠、fragment 与 query 参数顺序）；
- 测试断言与回放集断言的内容 bigram Jaccard ≥ 0.8；
- 测试来源正文与回放集来源正文的内容 bigram Jaccard ≥ 0.8。

回放集案例没有顶层 `claims` 字段，检查器会用 `extract_claims(analysis)` 现场抽取断言。
早期实现只读 `claims`，对真实回放集等于空转；这一问题由
`test_analysis_only_dev_still_detects_text_leakage` 覆盖。

检查通过只说明没有发现上述重叠，不等于证明两套样本在主题上独立。

## 4. 指标定义

把 `support` 视为正类，`insufficient` 与 `refute` 视为负类：

- 精确率 = 判为 supported 且 gold=support ÷ 所有判为 supported；
- 召回率 = 判为 supported 且 gold=support ÷ 所有 gold=support；
- F1 = 2·P·R / (P+R)；准确率 = 判定正确的样本 ÷ 31；
- 反驳识别单列：gold=refute 中判为 `CONTRADICTED` 的数量 ÷ 3。

`unsupported`、`contradicted`、`no_citation`、`not_applicable` 都算"不支持"。
其中 `not_applicable` 表示断言过短无法核验，不能当成支持。没有引用任何来源的 support
案例不计为 true positive；它的 precision 为 `n/a`，不能被当成满分。

## 5. 当前实测结果（测试切分 31 例）

命令与退出码：

```bash
cd F:/dev/repos/weekly-hotspot
python weekly-cli/evaluation/holdout.py
# exit 0
```

| 指标 | 数值 | 分子/分母 |
|---|---:|---|
| 支持判定精确率 | 0.773 | 17 / 22 |
| 支持判定召回率 | 0.895 | 17 / 19 |
| F1 | 0.829 | — |
| 准确率 | 0.774 | 24 / 31 |
| 反驳识别 | 0.333 | 1 / 3 |

预测分布：supported 22、unsupported 7、contradicted 2、no_citation 0、not_applicable 0。
测试切分金标：support 19、insufficient 9、refute 3；校准切分金标：support 4、insufficient 1、refute 1。

7 条判定错误全部保留在命令输出里：

- "苹果支付5亿美元和解金"：来源句含"未否认"，否定词被整句匹配误伤，判成 contradicted；
- "TeamPCP…约4000个仓库"：来源写作"4,000"，千分位导致数字匹配失败，判成 unsupported；
- "德里气温达到48.2°C"：引用了班达的来源，共享"气温/48.2"被判成 supported；
- "王健林已全额偿还38.6亿元"：来源是"需支付"，方向相反但词面重叠高，判成 supported；
- "DeepSeek正在大规模招聘数千人"：来源只写下载量，共享实体名被判成 supported；
- "核心诱因是通胀数据低于预期、降息提前"：来源是超预期、降息延后，判成 supported；
- "长鑫科技市值已突破2万亿元"：来源是"有望冲击"，判成 supported。

这些不是待删除的噪声，而是当前词法检查器的真实边界。

## 6. 构造契约样本

`evaluation/holdout/citation_contract_cases.json` 是 9 条独立构造的检查器契约样本，
覆盖直接支持、多来源支持、否定一致、数字缺失、无引用、悬空引用、极性反驳、数字反驳和
过短断言。它用于固定检查器行为，不是新闻语料，也不计入 31 例真实指标。其 9/9 的准确率
只说明检查器符合构造预期，不能当作真实引用质量。

## 7. 复现与运行清单

```bash
# 回放集：66 例，修订后无高风险断言时覆盖率记 n/a
python weekly-cli/evaluation/runner.py

# 引用测试切分：31 例，另读 6 例校准切分，含泄漏检查
python weekly-cli/evaluation/holdout.py

# 相关单测
python -m pytest weekly-cli/tests/test_holdout.py weekly-cli/tests/evidence/test_citation.py weekly-cli/tests/test_evaluation.py -q
```

`holdout.py` 输出的运行清单记录 fixture sha256、测试/校准/回放样本数和 Python 版本；
配合 git commit 可以复现同一次判定。2026-12-07 的清单为
`sha256:1b3eb4a87cea1699 test=31 calibration=6 回放集=66 python=3.14.3`。

## 8. 未覆盖的部分

- 检索没有参与评测：候选来源是预先给定的，无法说明检索召回；
- 抽取与生成没有参与评测：只判断"给定句子 + 给定引用"的支持关系；
- 31 例来自五个历史周，主题集中在中国社会新闻、公司动态和海外科技，不能外推为全领域准确率；
- 单人标注没有一致性系数；换标注者可能改变若干 insufficient/refute 的边界；
- 词法检查器不懂同义改写、跨语言转述和复杂否定作用域，上述错误已给出例子；
- 校准切分只有 6 例，不足以单独估计阈值迁移效果。

下一步要提升证据强度，应优先补第二标注者和真正的时间切分，而不是继续在回放集上调阈值。