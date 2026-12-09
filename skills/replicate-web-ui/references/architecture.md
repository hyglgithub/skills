# 从素材到工程：提取与转码

> 流程：**提取素材 → 直接产出 Next.js 工程（默认）**。不再必经单文件 `master_ui.html`；
> 提取素材（`rendered_dom.html` / 截图 / `dom_tree.json`）本身充当"准确视觉基准"供核对。
> 仅当用户点名要非 Next.js 栈时才走 §4 的通用转码。

## 1. 核心思想

浏览器只能拿到「运行结果」，不是工程源码。产物要「准确」（样式值来自实测）又「可转」（随时换技术栈）：

1. **提取素材**（`<outdir>/`）：浏览器真实输出的原样记录 —— 准确、可追溯，任何疑问回查它。
2. **产出工程（默认 Next.js）**：从提取素材直接转成 Next.js 工程 —— 必做，是交付物。
3. **核对**：用提取素材的截图 / `dom_tree.json` 做视觉基准；需要像素对照时才生成可选 `master_ui.html`。

## 2. 三种策略对比（为什么不用"手工重写"）

| 策略 | 保真 | 可转 | 结论 |
|---|---|---|---|
| A 纯副本（真实 DOM+CSS 直接内联） | ★★★★★ | ★★ | 噪声多（站点类名/冗余 CSS/运行时属性），只适合核对 |
| B 手工 / LLM 语义化重写 | ★★☆ | ★★★★★ | 干净但**不准确**（实测丢图标/样式细节），不能叫准确基准 |
| **C 程序化归一化** | ★★★★☆ | ★★★★☆ | **用这个**：从真实素材派生，样式值全来自真实 computed/CSS，结构清理但不重写 |

> **默认产出 = Next.js 工程**（App Router + TS + Tailwind 4 + shadcn/ui）。策略 C 的"从真实素材派生、不手工重写"原则照旧，只是落点从单 HTML 变成 Next.js 工程；`master_ui.html` 仅作核对可选件。

## 3. 提取→工程的归一化规则（Next.js 直接落；`build_master.py` 仅作可选单文件基准）

1. 保留真实 DOM 结构——框架打包类名通常已语义化（`.app/.topbar/.tool-btn` 等），SVG 图标、真实文本全保留。
2. 剥离运行时噪声：`<script>`、`<next-route-announcer>`、RSC 占位等非视觉元素。
3. 真实 CSS 值作为依据（保证准确），把 CSS 的 `:root` 变量提取为显式「设计令牌」→ 写进 `@theme`（供组件引用，勿手改值）。
4. 若 CSS 无 `:root` 变量，用 `analyze_tokens.py` 从 `dom_tree.json` 自动聚合令牌补充。
5. 若提供 `assets_map.json`：把 `<img src>` 改写为本地相对路径（离线核对时图片正常）。
6. 不手工重写结构 / 样式（策略 B 已被实测否定）。

## 4. 通用转码 Prompt（仅当用户点名非 Next.js 栈）

> **默认已是 Next.js（§4.1）**。本节只在用户点名 Vue / React+Vite / Tailwind 等时才用。

转码输入 = 阶段 3 提取素材（`rendered_dom.html` / `dom_tree.json` / 截图 / `assets_map.json`）；细节不确定时回查素材。

```text
任务：把这份「无框架的准确UI素材」(HTML+CSS) 转成 {目标栈}。
规则：
1. 保留全部语义结构与样式值，不得改动颜色/间距/字体/布局。
2. 拆成该框架的组件，重复结构用 v-for / map。
3. 交互元素（链接/输入/下拉/按钮）用该框架的事件/受控写法占位。
4. 样式：Vue->scoped / React->CSS Module / 原生->内联 <style> /
   Tailwind->工具类(值不一致时保留自定义色值)。
输入基准见附件。
```

| 目标栈 | 关键点 |
|---|---|
| Vue | `v-for` 渲染列表，样式 `scoped` |
| React | 函数组件 + JSX，样式 CSS Module |
| 原生 | 单个 `index.html`，内联 `<style>` |
| Tailwind | 精确值映射工具类可能不准 → 把准确色值定义为自定义色再引用 |
| **Next.js + Tailwind 4** | **真实 AI 产品首选；见 §4.1** |

## 4.1 Next.js 产出（默认路径，真实 AI 产品首选）

> 适用：要把复刻壳子**长成能真实对话的 AI 产品**（服务端调模型 / 藏密钥 / 流式输出）。
> 纯静态原型/内部工具则用 React+Vite 更轻——按 skill 阶段 0 的选型判断。

**技术栈**：Next.js（App Router）+ TypeScript + TailwindCSS 4 + shadcn/ui。

**四层分离不变**（这是"换框架不难"的根基）：

| 层 | Next.js 落法 |
|---|---|
| 样式 | `@theme` 自定义 token（见下），框架无关 |
| 结构 | 语义化 HTML → JSX 组件，重复结构用 map |
| 数据 | `src/data/mock.json`，与视图分离 |
| 逻辑 | 路由 / 收起展开 / 切换写成框架无关纯 TS 模块，组件只做薄接线 |

**Tailwind 4 用 `@theme` 精确保留线上 token（不靠工具类猜）**：

```css
/* src/styles/theme.css */
@import "tailwindcss";

@theme {
  --color-brand-primary: #4d6bfe;   /* = 线上 var(--dsw-alias-brand-primary) 解析值 */
  --color-text-base: #1f2329;
  --color-text-soft: #81858c;
  --color-line: rgba(0, 0, 0, 0.1);
  --radius-capsule: 100px;          /* 胶囊容器 */
  --radius-btn: 4096px;             /* 圆形按钮 */
  --spacing-pill: 2px;              /* 组内 gap */
}
```

要点：
- **写解析后的具体色值**（`#4d6bfe`/`rgba(0,0,0,.1)`），不要写 `var(--dsw-alias-*)` 引用——工具类要能直接解析。值从提取素材 / 线上探针的 computed style 抓，明暗两套都要。
- 组件里用生成的工具类：`bg-brand-primary` / `text-text-base` / `rounded-capsule` / `gap-pill`，值精确等于线上。
- 任意值精确表达胶囊细节：`border-[0.67px]`、`h-[34px]`、`w-[16px]`。

**Next.js 工程骨架**：

```
project/
├── app/globals.css                # @import "tailwindcss"; + @import theme
├── app/layout.tsx / page.tsx      # 路由外壳
├── src/
│   ├── styles/theme.css           # @theme 设计令牌
│   ├── data/mock.json             # 会话/消息/用户（与视图分离）
│   ├── core/                      # 框架无关：路由、收起/展开、切换逻辑
│   ├── components/                # sidebar / topbar / chat-input / message
│   └── views/                     # chat / home 等（每页只写独有部分）
└── master_ui.html                 # 视觉基准（不参与构建，diff 对照用）
```

**验收不变**：每写一个组件仍用「双侧探针 + 逐字段 diff」对照 master_ui.html / 线上截图，
`@theme` 保证色值/间距精确，diff 只查结构布局。

## 5. 常用命令

```bash
# 1) 提取素材（含图片资源自动下载到 <outdir>/assets/）—— 必做，素材即视觉基准
python scripts/extract.py "<url>" <outdir>

# 2) 产出 Next.js 工程 —— 默认路径（从提取素材直接转，见 §4.1）
#    （结构 = app/ + src/styles/theme.css(@theme) + src/data/mock.json + src/core/ + components/ + views/）

# 3) 可选：需要像素级核对时，才生成单文件基准（不参与构建）
python scripts/build_master.py <outdir>/rendered_dom.html <outdir>/page_css.css <master>.html <outdir>/assets_map.json

# 4) CSS 无 :root 时补设计令牌
python scripts/analyze_tokens.py <outdir>/dom_tree.json <outdir>/design_tokens.json

# 5) 核验：打开基准截图（选做，有 master 时）
python scripts/verify_master.py <master>.html <预览>.png
```

## 6. 与手动 probe 的分工

默认用 `extract.py` 一键抓取（单页/批量、可复现、图片自动下载）；需要「先进入某个状态（展开抽屉/切换 tab）再提取」时，先操作到该状态再跑脚本，或用手动 probe 补测该状态（见 extraction.md §6）。
