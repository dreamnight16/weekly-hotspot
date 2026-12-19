# weekly-hotspot · DNDL 4.0 迁移决策

本文件记录 `weekly-hotspot/web` 迁移到 DNDL 4.0 的实现决定。固定层来自 dreamnight-design 的 `dndl-4.0` 分支提交 `44ae52b45343494d5b753aaa8998d95a7e852852`（在 `5a03c98` 基础上仅修复 `dndl.css` 中 ink 抽屉头部关闭按钮样式），只读复制，未手改。

## 固定层

`web/public/vendor/dndl4/` 原样复制，未改数值：

| 文件 | SHA256 |
| --- | --- |
| `tokens.css` | `211673D5C41E0CCF4B546F543DA29C0EF545FFD0CB921155BA00BD0A17AC8F92` |
| `dndl.css` | `CDA01DD2A4ED6D01903EBDD8DBE315F8796F58C682C1B96A26F600B6B605042D` |
| `js/dndl.js` | `C8F1EF54DA518A1460E7A276F2950AF12F0931C38D8F42AFB0E36B30C9631072` |
| `assets/icons.svg` | `C6A77DF5D0B39CB6FB1B8E24C5A587D76E7739EDA8D99EEACB05C2939380B96B` |
| `assets/mark.svg` | `81618F582BB6B98E4CD802165E7B9FC94C03370322F2F91BC2694F05E08AD8D7` |
| `assets/favicon.svg` | `AA6D92781A7E2C8735AC80CBFBB49B6813B71B9A1C4FF3B4F2FA170FF60B48EB` |
| `assets/fonts/noto-sans-sc-sub.woff2` | `3703DDD96FE3A7948D046B0D48BB2E55B40C806C5EC04612E0352D5182920F53` |
| `assets/fonts/saira-var.ttf` | `9D050FC5A01C85F74C4257C207D50B55D1E40C37308C642F974A2C5003231DDE` |
| `assets/fonts/plex-mono.woff2` | `2BDD073C4BA28C8E97B1375F387FA5D874D85A2579AD2D83D3C1363F9BA49644` |
| `assets/fonts/Saira-OFL.txt` | `F2665D4718B452B3818A877191355AC884A6B9B419D35408FE7EE487E9E8F30F` |

`js/dndl.js` 只加载一次（defer，自初始化），页面不写第二份运行时。旧固定层目录、旧 `web/public/favicon.svg`、旧构建截图 `web/public/images/` 与旧对象映射文档 `web/docs/dndl-object-map.md` 已删除；站点图标改用固定层 `/vendor/dndl4/assets/favicon.svg`。

## 结构与信息架构

路由保持不变，仍为 4 类页面：`/`、`/week/{id}/`、`/method/`、`/quality/`，静态生成 16 期（2026-W21 至 2026-W51，按 `web/src/data/weekly/*.json` 实际文件数），连首页、方法页与评测页共 19 页。

`web/src/layouts/BaseLayout.astro` 重写为 DNDL 4.0 外壳：`dndl-topbar[data-surface="ink"]` 顶栏（内联品牌标志、格物 · Dianalyze、期次 / 方法 / 评测导航、移动端抽屉按钮）、`dialog.dndl-drawer#mobile-menu`、`.dndl-skip-link`、`main#main`、`.dndl-footer[data-surface="ink"]` 三栏页脚与底栏、`dialog#dn-reader` 专注阅读对话框。旧侧栏、顶栏与主题切换按钮已删除。保留的原生脚本行为：`details.hs-ev` 展开时把对应面板移入专注阅读对话框、关闭时移回原位置；Esc 关闭当前展开的事件与对话框并把焦点归还到 `summary`；地址栏 hash 指向折叠事件时自动展开。

各页面按内容类型选择构图：

- 首页：`data-surface="ink"` 深色指令头部（最新一期、日期、两个入口与博客链接）+ 4 项统计条（分析事件 / 候选排除 / 已覆盖天数 / 期次总数）+ 本期入选事件面板 + 五阶段流程 + 更早期次索引。
- 期次页：纸面文档式页头（返回期次档案、周次与日期范围、摘要、右侧数据事实与博客入口）+ 目录（本期综合 / 分析事件 / 阶段锚点 / 生成记录）+ `WeekSummary` 本期综合 + `EventCard` 事件列表 + `WeekV3` 证据层五阶段 + `WeekV2` 五阶段综合 + 上一期/下一期导航。
- 方法页：文档页头（方法 · 证据层）+ 证据链闭环、五个阶段、核验评级与审查、两代数据结构、本站的取舍。
- 评测页：文档页头（评测 · 留出集）+ 三套样本、引用测试分子分母表、七条错误、泄漏检查与复现命令、不覆盖范围。

`web/src/components/WeekV3.astro` 的整段 scoped `<style>` 已移除，领域块改为页面 CSS 中的自有 `hs-` 类，语义与顺序保持不变（现象把握 / 矛盾识别 / 历史定位 / 实践导向 / 生成记录）。以下数据钩子与锚点全部保留：`#phase1`、`#phase2`、`#phase4`、`#phase5`、`#run`、`#summary`、`#events`、`#synthesis`、`#evt-{id}`、`#evid-{eventId}-{ref}`、`#excluded-{id}`、`data-hs-zoom`、`data-dn-panel`。

## 令牌与样式

`web/src/styles/site.css` 整体重写为仅消费 `var(--dndl-*)` 语义令牌与自有 `hs-` 前缀布局类：页面 CSS 无十六进制 / rgb / hsl 颜色、无 `!important`、无渐变 / 模糊 / 阴影 / 圆角字面量，间距取自 `--dndl-space-*`，控件高度取自固定层按钮与表单组件，中文不小于 12px。响应式断点 900px 与 639px，`prefers-reduced-motion` 下关闭过渡与状态位移动画。状态同时用文字与色块表达；图标全部来自 `assets/icons.svg` 符号；装饰性英文 kicker 与箭头字符已移除。旧版令牌变量与类名已清零。

## 未改动

业务逻辑、数据文件 `web/src/data/weekly/*.json`、`web/src/lib/weeks.ts`、抓取/分析/评测管线、Python 代码与测试、路由、URL 参数、评测数字与文案事实均未改动。旧设计说明文档与旧截图已替换；Git 历史未重写，仅本地提交，不推送。

## 验收

- 构建：源文件逐文件哈希比对一致后在独立构建目录执行 `npm ci` 与 `npm run build`，退出码 0，生成 19 页（16 期 + 首页 + 方法 + 评测）。固定层更新到 44ae52b 后重新构建，退出码 0，仍为 19 页。
- 真实浏览器：本地静态服务访问构建产物，在 1440×900 与 390×844 下截图取证。共 8 张：`home-1440`、`week-1440`、`method-1440`、`quality-1440`、`home-390`、`week-390`、`method-390`、`quality-390`（图片均在 `docs/screenshots/dndl4/`）。每页 `scrollWidth` 等于视口宽度、无横向溢出，Noto Sans SC / Saira / IBM Plex Mono 均 loaded，404 与 console error 均为 0，超宽元素列表为空。已逐张打开检查构图、裁切与移动端折叠。
- 溢出修复：390 宽的 `/week/2026-w51/` 首轮截图出现 `scrollWidth=807`；定位到九维评分摘要中较长的 `.hs-chip` 被 `white-space: nowrap` 撑开。将 `.hs-chip` 改为 `min-width: 0; white-space: normal; overflow-wrap: anywhere` 后重建重拍，`scrollWidth=390`。
- 交互与无障碍：390 宽移动端抽屉可打开，关闭按钮在 ink 抽屉头部透明可见（固定层 44ae52b 修复，本仓库未写覆盖样式）；`data-hs-zoom`、`data-dn-panel` 与各阶段锚点、专注阅读对话框脚本保留。
- 静态审计：用 DNDL 4.0 离线审计脚本检查本仓库，退出码 0，error 0、warning 0；旧前缀、旧固定层目录与旧设计文档引用的手工检索结果均为 0。
- 后续验证（2026-12-20）：`python -m pytest -q` 617 passed, 11 skipped；`runner.py` 与 `holdout.py` 退出码 0；在源码哈希一致的独立目录执行 `npm ci && npm run build`，退出码 0，19 页。迁移时未重跑 Python 管线（未配置 API Key，不需要真实模型调用）。
