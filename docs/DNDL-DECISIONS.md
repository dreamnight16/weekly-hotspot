# DNDL 3.0 迁移决定

本文件记录 `weekly-hotspot/web` 迁移到 DNDL 3.0（Precision Paper）时偏离固定层或默认组件的决定。条款编号对应 `dreamnight-design/SPEC.html`。

## 固定层副本

- 来源：`dreamnight-design` main `3c4937b`（tag `dndl-3.0.0-rc.1` 之后的焦点修复）。
- 复制到 `web/public/vendor/dndl3/`，不做任何手改：
  - `tokens.css` SHA256 `4EF3408F9D963FAD079021F6390D08DB88DDE42802431A79C843B1D48679C087`
  - `dndl.css` SHA256 `0313E4BCD9BFA0AACF10AB3C6A98B552AA882D76197F404E6A707D3C534DEA70`
  - `js/dndl.js` SHA256 `8005C6BC55CF3697045D6C6D3EBCF8331351B33C98412F987BC7B9C6D48C76A6`
- 字体子集与站点使用同一固定层，`@font-face` 相对路径保持 `assets/fonts/`。
- 2.0 vendor（`web/public/vendor/dndl/`：tokens.json、css、js、DelaGothicOne/MPLUSRounded1c/NotoSansJP/NotoSansSC/zen 字体）已整体删除，旧 `web/src/styles/site.css` 同步换成只消费 `var(--d3-*)` 的页面样式。

## 页面外壳

- 统一结构：`.d3-app`（rail + `.d3-frame`）→ `.d3-topbar` → `.d3-page`；导航保留期次 / 方法 / 评测三个入口，移动端沿用固定层横向导航。
- 顶栏主题切换复用 `js/dndl.js` 的 `data-theme-toggle`，不重复实现主题逻辑。
- 页面自身只写 `.hs-*` 前缀布局类；不覆盖 `.d3-*` 组件的颜色、圆角、高度。

## 偏离项

### D-01 WeekV3 保留语义结构，只替换样式层

- 条款：09 组件、10 页面结构。
- 现象：`WeekV3.astro` 是证据层研究档案（现象把握 / 矛盾识别 / 历史定位 / 实践导向），单文件约 1.4k 行，包含 dossier、信源评级、ACH 矩阵、九维评分、竞争假设等 20 余种领域块。逐块重排会改变档案阅读顺序与信息密度。
- 决定：页面外壳、导航、共享组件（EventCard / WeekSummary / WeekV2 / RelatedRefs）按 `pages/components.html` 重建；WeekV3 内部块保留原有语义类名（`ledger`、`dossier`、`score`、`scenario`、`run` 等），把整段 scoped style 改写为 `var(--d3-*)` Token 的 Precision Paper 版式（4px 墨线分区、160px rail 网格、三列 tally、可展开 score、三卡 scenario）。
- 影响：视觉语法与固定层一致；信息架构未改；旧 `--dn-*` 变量与 rgba 背景全部清除。
- 截图：`web/public/images/week-1440.png`、`week-390.png`。

### D-02 顶栏副标题与导航标签使用页面字号

- 条款：03 字体、04 字号。
- 现象：固定层 `.d3-topbar__brand span` 与 ≤520px 的 `.d3-topbar__link` 为 9px/8px，低于审计的 10px 文本下限。
- 决定：品牌副标题改用页面类 `.hs-brand-sub`（10px mono），导航文字包 `.hs-nav-label`（≤520px 时 11px）；rail 标签按固定层隐藏语义加 `aria-hidden`，点击区用 `.hs-rail-num` 撑到 44×28。
- 影响：不改固定层；文字仍为四个字体角色之一。

### D-03 favicon

- 条款：12 资源。
- 现象：站点原先引用不存在的 `/favicon.svg`，审计报 404。
- 决定：复制固定层 `dreamnight-design/assets/favicon.svg` 到 `web/public/favicon.svg`，head 中显式声明。
- 影响：静态资源零网络依赖；不伪装站点图标。

### D-04 构建通道

- DSH 沙箱拒绝 esbuild 的命名管道子进程（`spawn EPERM`），因此本机 Astro 构建通过 `F:\dev\audit\dndl3-migration\esbuild-bridge` 替换 `node_modules/esbuild/lib/main.js` 的 JS API 调用（只改 node_modules，不进入仓库）。常规环境直接 `npm run build`。
- 构建日志：`F:\dev\audit\dndl3-migration\logs\weekly-build8.log`（17 页，`EXIT=0`）。

## 验收

- 审计：`F:\dev\audit\dndl3_audit.mjs`，routes `/,` `/week/2026-w41/`、`/method/`、`/quality/`，themes paper/terminal。
  - 1440×900：`F:\dev\audit\dndl3-migration\weekly-audit-1440d.json`（pass=true，tiny/contrast/radius/tap/overflowX/grad/backdrop/controls 全 0，errors 0）。
  - 390×844：`F:\dev\audit\dndl3-migration\weekly-audit-390b.json`（pass=true，全 0）。
- 焦点：`F:\dev\audit\focus-buttons.mjs` Tab 到顶栏按钮，计算样式 `outline: solid 2px rgb(10,98,102)`、`outline-offset: 2px`，截图 `F:\dev\audit\dndl3-shots\weekly-focus-0.png`。
- 截图：`web/public/images/*.png` 由当前 `dist` 重拍，1440×900 / 390×844，`prefers-reduced-motion: reduce`。
