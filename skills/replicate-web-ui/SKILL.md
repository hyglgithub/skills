---
name: replicate-web-ui
description: 用 Playwright 探索浏览器里能访问的网页，把它的布局、样式、图标一比一复刻成自己项目能用的静态页面。当用户说"复刻这个页面""抄这个 UI""还原这个页面""照着这个网页做""把这个界面搬过来"时使用。强调先探页面清单交用户圈定范围，再动手。
---

# 网页 UI 复刻

把别人做好的网页，变成自己项目能用的布局与样式。

## 前提认知

- 好的前端大多闭源或协议受限，但**浏览器能访问到的页面就是可以被测量的**。
  复刻靠测量，不靠猜。
- 复刻的是**布局与样式** —— DOM 结构、CSS 值、图标、字体。不是对方的业务逻辑。
- **网络请求来的数据不属于页面本身**。列表项、消息内容、用户名、数字 —— 全部抽成
  mock，和布局代码分开放。不要把真实数据写死进样式里。
- 复刻是手段不是目的：用户要的是**能适配自己项目的壳子**。

---

## 铁律

### 1. 先探页面清单，交用户圈定，再动手

页面探索像一张网，你不知道有多深。点一个按钮可能弹出抽屉，抽屉里还有按钮。

**先把"有哪些页面"探出来，交给用户圈定要做哪些**，然后才动第一个字符的代码。

不要自己决定做多少。不要"边做边发现"——那是用实现倒推需求，会做出用户不想要的东西。

**例外**：用户已经指名要复刻哪几个页面时，跳过清单环节，只探那几个 —— 不要顺手把
整个应用铺开。探得越多，交付越晚，而多探的部分多半用不上。

### 2. 页面必须"点"到，禁止从代码里搜路由

**禁止**：扒 JS bundle 找路由字符串，然后改 URL 直接访问。

**必须**：从用户给的入口出发，一路点进去。没给入口，就从首页开始。

原因：
- bundle 里的路径字符串**混着 API 端点**、废弃页面、只在特定状态下才存在的页。
  直接访问会拿到线上并不存在的界面，或者残缺态，复刻出来是错的。
- 点进去才知道**真实入口在哪、返回路径是什么** —— 这才是要复刻的导航结构。
- 直接访问会绕过前置条件（登录态、某个开关），页面可能残缺

> 这条是踩过坑的：曾从 bundle 搜出 `/sign_in`、`/mfa/*`、`/share/invalid` 等一堆路径
> 直接访问，结果大半是 API 端点不是页面。清单看着很全，其实不可信。
> 用户明确纠正过这一点。

### 3. 按钮抄样式；页面之间的切换途径也要抄

点一个按钮，三种后果，处理方式不同：

| 点击的后果 | 复刻 | 记进文档 |
|---|---|---|
| 按钮**自身**变化（hover / 选中 / 按下 / 禁用） | ✅ | ✅ |
| 跳到**要复刻的另一个页面** | ✅ **切换途径一并复刻** | ✅ |
| 弹出**不在复刻范围内的新组件**（抽屉、弹窗、新面板） | ❌ 除非点名 | ✅ |

关键在中间那条：**范围内的页面跳转，本身就是要复刻的东西**。
复刻了首页和会话页，那"点会话列表 → 进会话页 → 返回"这条路径就得真能走通，
不能两个页面各做各的、点不动。**切换途径（入口在哪、怎么进来、怎么返回）要一起记。**

而点开一个你根本没打算复刻的抽屉，就没必要为它做入口。

**但还是每一步都要点过一遍** —— 即使不复刻，也要知道点下去发生什么。
**凡探索过的，一律落进文档**：用户后面改主意说"那个抽屉也做了"时，不用二次探索。
探索的代价在点开的那一刻，记录的代价只有几行字 —— 别省后者。

默认忽略：点开后的浮层内容。
默认要做：按钮自身的变化，以及**范围内页面之间的通路**。

### 4. 验证：日常截图，严格 diff 清零（两级验收）

复刻/转码完成后，打开原页面与产物各截一张图，并排对比布局、颜色、间距。
**验收分两级，按用户要求选**：
- **日常**：大致相同即可，细节明显偏差时回提取阶段补测。
- **严格（用户要"一比一 / diff 清零"时必用）**：走 [references/verification.md](references/verification.md)
  的全量 DOM 采集对比 + 像素兜底，**差异表清零才算收工**；截图只作确认，不作通过依据。
  DeepSeek 这类用户反复要求像素级一致的项目，直接上严格级。

---

## 流程

### 阶段 0 · 准备

```bash
PLAYWRIGHT_MCP_DEVICE="iPhone 15" playwright-cli -s=main open "<url>" \
  --profile="<已登录的 profile 路径>" --headed
```

三个立刻要确认的量：

```bash
playwright-cli -s=main --raw eval 'JSON.stringify({iw:innerWidth,ih:innerHeight,dpr:devicePixelRatio,touch:navigator.maxTouchPoints})'
```

- `PLAYWRIGHT_MCP_DEVICE` 给的是真设备模拟（DPR + touch + UA），`resize` 给不了
- **headed 窗口会把视口压小**（iPhone 15 的 852 高会被压到 659）。
  必须 `playwright-cli -s=main resize 393 852` 撑满，否则整个布局的高度基准是错的
- 设备尺寸要去查（iPhone 15 = 393×852），别照搬别的机型
- **需要登录时交给用户处理**。把登录页开出来，让用户自己扫码/输密码，
  不要猜账号、不要试密码。登录态会存进 profile，后续会话直接复用

**先锁定目标视口再动手**（响应式 SPA 随窗口宽度显示不同布局，PC 桌面 1440 和窄屏/收起态
完全是两套壳子）。开工前确认用户要 **PC 桌面（具体多少宽）还是移动端**，锁定后**只在该
视口下提取/复刻**，别跨视口拼数据。

**技术栈默认 Next.js**（App Router + TypeScript + TailwindCSS 4 + shadcn/ui）。
React+Vite 只用于"确定永远不需要服务端能力、且极度在意开发启动速度"的极简纯前端；
其余完整产品一律默认 Next.js（选型判断见 architecture.md §4.1）。

### 阶段 1 · 探页面 → 交用户圈定

从入口出发点进去，边点边记：

- 每到一个新页面：长什么样、从哪进来的、怎么返回
- **同路由下的浮层**（模态 / 抽屉 / 菜单）单独列 —— 它们算不算"一个页面"由用户定
- **页内组件状态**（折叠、选中、空态、错误态）也单独列

产出 `page-inventory.md`，每项标证据等级：

| 等级 | 含义 |
|---|---|
| ✅ 已实测 | 真点进去看过 |
| ⚠️ 仅见入口 | 知道从哪进，没进去 |
| ⚠️ API 推断 | 只从接口名猜到，**不可信，不要拿去给用户选** |

只把 ✅ 的交给用户圈定，其余说明为什么没进去（比如需要登出、需要特定状态）。

**这一阶段不要开始提取数值。** 用户圈完再动手。

### 阶段 2 · 探按钮 → 再交用户圈定

对圈定的每个页面，**判定与执行口径一律以阶段 2.5 为准**（此处只留骨架）：

1. 枚举**一级按钮**（直接可见/悬浮可见 + 一次点击可触发；列表/同型组只点代表）
2. 对每个一级按钮做两件事：
   - **hover** → 记录样式变化 → 默认复刻进代码
   - **点击** → 记录作用 → 写进 `interactions.md`；是否复刻交用户圈定
3. 产出 `interactions.md`（**固定模板**，见阶段 2.5），再让用户圈一次

### 阶段 2.5 · 高效探按钮（避坑，实测 50min → 目标 ≤15min）

> 血泪教训：探一套按钮交互曾跑 50 分钟，几乎全耗在"用错误假设反复试错"上。
> 下面是把它压下来的定义与清单，按序做。

**A. 探索理论：改变页面状态，基本只有几种方式**

页面初始拿到的是**静态元素**。要看到更多状态，靠改变页面——方式就四种，处理分级不同：

| 方式 | 页面变化幅度 | 处理 |
|---|---|---|
| **悬浮 hover** | 小（按钮自身样式 / 小浮层） | **默认记录样式变化 → 默认复刻进代码** |
| **滑动 scroll** | 小（懒加载内容 / 虚拟列表换渲染） | **默认记录产生的新元素与变化 → 默认复刻** |
| **点击 click** | 大（跳转 / 弹浮层 / 折叠 / 开关） | **只记录作用进文档，是否复刻由人工确认** |
| 拖拽 drag | 很少见 | 默认不探，遇到再说 |

所以总则：**悬浮、滑动带来的变化默认记下来、默认复刻**（页面变化小、成本低、是壳子的基本盘）；
**点击带来的变化只记录、是否复刻交人工**（变化大、影响面广）。下面的细则都从这个理论推导。

**B. 一级按钮判定（只探它）**

- **一级按钮（要探的）**：满足以下**全部**条件的可交互元素——
  1. **直接可见**（打开页面在视口内直接能看到），**或悬浮可见**（鼠标 hover 到某个区域/消息后才出现的按钮，如 hover 消息才显示的操作组）；
  2. **一次鼠标点击即可触发**动作（不需要长按/拖拽/多步组合）。
- **排除（不逐个点）**：列表项（会话列表、结果列表——同类只点一个代表）；同型操作组（如一组「点赞·点踩·复制·朗读·更多」，点 1 个代表即可）；需要多步才能触发的元素。

**C. 对每个一级按钮，做两件事，去向不同**

1. **hover 它 → 记录按钮自身样式变化 → 默认复刻进代码。**
   hover/active 态（背景色、边框、阴影、图标变色）是按钮的"皮肤"，**AI 直接抄进壳子，不用等人工确认**。
2. **点击它 → 记录交互作用 → 写进 `interactions.md` 文档；要不要复刻进代码，由人工逐条确认。**
   点击作用只归入：**跳转页面 / 弹出浮层 / 折叠展开 / 开关切换 / 仅按钮自身态 / 无反应**，AI 不自行决定复刻与否。

**D. 点击一级按钮后的探索边界**

- 点击一级按钮后**不管出现什么变化**（浮层、新按钮、状态切换），**除「返回/关闭」按钮外，其他一律默认点击无效、不继续探索**。「返回/关闭」是导航通路，要记录（回到哪、怎么关）。
- **二级按钮（浮层里的按钮）一定不复刻点击交互**：只在展开浮层时**记录其样式**（class / 结构 / 文本），无论人工怎么圈定一级按钮，二级都默认不带点击。

**E. 操作步骤（按序做）**

1. **开工前先侦查页面结构（5 分钟，省下后面所有定位坑）**
   用一个脚本 dump 全部可交互元素的 `tagName / className / rect / text`。
   **别假设按钮是 `<button>`** —— 常见站点是 `div.ds-button`、`span[role=button]` 等。
   同时摸清：滚动容器（`scrollHeight > clientHeight` 的元素）、列表是否虚拟滚动。
   ```js
   // dump 可交互元素，确认真实 tag 与 class 形态
   document.querySelectorAll('button,a[href],[role=button],input,textarea,[class*="btn"],[class*="button"],[class*="tab"]').forEach(el => {
     const r = el.getBoundingClientRect();
     if (r.width > 0) console.log(el.tagName, (el.className||'').toString().slice(0,50), Math.round(r.x), Math.round(r.y), (el.textContent||'').trim().slice(0,12));
   });
   ```
   **注意**：悬浮可见按钮要 hover 对应区域后才出现在 dump 里——先 hover 再 dump，别漏。

2. **按页面类型选定位策略，别来回切换**
   - **静态/传统页** → 文本或 CSS 选择器定位
   - **SPA + 虚拟滚动 + 随机类名**（React/CSS-in-JS）→ 优先 **snapshot 的 ref 点击**，或
     **点击前实时读 `getBoundingClientRect` 再 mouse.click**（不能拿固定坐标，页面会滚动漂移）。
     文本定位在这种页面会因"祖先容器 textContent 包含整页文本"而命中错误元素。

3. **监控粒度固定三样，别只靠 `innerText.length`**
   `length` 在虚拟滚动页会**自己波动**（懒渲染/自动滚动），会被误判成"按钮行为"。
   每次点击前后对比：`URL` + **滚动位置 scrollTop** + **浮层集合** + **按钮自身 class/aria**。
   只有这些都稳定、`length` 才可信。

4. **产出 `interactions.md`，必须用固定模板，交给人类圈定**
   每个一级按钮一行：**位置 + hover 样式变化（已复刻）+ 点击作用（仅记录，未复刻）**。
   **格式必须套用固定模板**（列名/分组/状态标记不许改）——模板见
   [references/interactions-template.md](references/interactions-template.md)，含：
   - 头部元信息 + `状态：`三态标记（待圈定/已圈定/已复刻）
   - 「一级按钮交互表」：hover样式（已复刻）+ 点击作用（仅记录）+ 点击是否复刻（人工勾选）
   - 「二级按钮样式」表（一律不带点击，只记样式）
   - 「返回/关闭通路」表
   - 「待人工圈定」区
   把清单连同"哪些建议还原、哪些依赖后端"交给人类，由人工逐条确认**哪些点击效果要复刻进代码**；AI 不自行拍板，二级按钮一律不带点击。

5. **时间盒止损**
   同一条定位/点击技术路径**连续失败 2 次就换策略**（ref ↔ 坐标 ↔ DOM 事件），
   不要在同一路径上反复调试。已多次踩坑说明：换的是执行通道，不是交付标准。

6. **把"定位→点击→监控→复位"封成一个脚本跑一组**
   每次 CLI 往返都有成本；能一次脚本测完一组按钮就一次做完，别一轮轮手点。

7. **扫一级按钮时顺手产「定位档案」`locators.json`（存储换时间，避免每次都重新定位）**
   用户明确问过"每次都要打开 playwright 重新定位点击，能否用存储换时间"。**可以**：
   扫一级按钮时，为每个按钮生成多候选定位符（按优先级），存 `locators.json`，
   之后的任何交互探测/复刻验证直接读档案 `resolve` 命中即用，不用重新 dump 定位。
   ```bash
   # 扫描（登录页带 --profile）
   python scripts/gen_locators.py scan "<url>" locators.json --profile "$HOME/.pw/main" --state 收起
   # 复用：读档案解析某 id 命中
   python scripts/gen_locators.py resolve locators.json "<id>"
   ```
   **存储边界（决定存了会不会失效）**：
   - **能存**：稳定语义类（`ds-` 前缀 / 语义名 `the-header` `ds-modal-content` 等）、
     role、唯一文本、结构谓词（tag+宽高圆角组合）
   - **不能存**：绝对像素坐标（窗口/滚动会漂移）、hash 类名（`e5bf614e` 随机会变）、
     不稳定的 aria-label（DeepSeek 部分按钮 aria 取不到）
   - 每个候选定位符必须满足**当前页面唯一命中**才有效（命中不唯一会误点别的按钮）。
     脚本自动验证唯一性，命中的存、命不中的降级/跳过。
   **边界（诚实标注）**：纯图标按钮若既是 hash 类又无唯一文本（DeepSeek 大量这种），
   没有任何稳定 CSS 选择器可存——这类只能临时定位，或补一个「相对锚点」候选
   （相对稳定容器 `ds-button--primary` 等 + 相对几何），命中不唯一则标低优先级待复核。
   实测：展开态侧栏 `ds-dropdown-menu-option`、发送钮 `ds-button--primary` 这类
   ds- 语义类按钮能被稳定存档并复用命中；hash 图标按钮采不到是真实限制，不是脚本 bug。

### 阶段 3 · 提取

默认用 `scripts/extract.py` 一键抓取：`python scripts/extract.py "<url>" <outdir>`（DOM+CSS+截图+交互+图片资源，可复现，产物见 [references/architecture.md](references/architecture.md) §5）。
需要「先进入某状态（展开抽屉/切换 tab）再提取」时，先操作到该状态再跑脚本（或用手动 probe，见 [references/extraction.md](references/extraction.md) §6）。

四样东西，细节见 [references/extraction.md](references/extraction.md)：

1. **设计 token** —— CSS 自定义属性。这类站点通常有完整色板体系
   （原子色 + 语义别名 + 明暗两套），**整套照抓**，不要只挑几个
2. **布局几何** —— 每个元素的 `getBoundingClientRect` + computed style
3. **图标** —— 真实 SVG 的 `outerHTML`。别手搓，别用图标库近似
4. **字体** —— 自托管 webfont 要下载下来。不下载的话**文字度量全偏**，
   换行位置、气泡宽度、标题宽度都会错

### 阶段 3.5 · 直接产出 Next.js（默认，不再必经单 HTML）

提取素材后**直接转成 Next.js 工程**（默认不生成独立 `master_ui.html`）。提取素材
（`rendered_dom.html` / 截图 / `dom_tree.json`）本身充当"准确视觉基准"供核对；
仅当需要像素级 diff 对照时才生成可选 `master_ui.html`（见输出物）。

**Next.js 工程骨架**（App Router + TypeScript + TailwindCSS 4 + shadcn/ui）：

```
project/
├── app/globals.css                # @import "tailwindcss" + @import theme
├── app/layout.tsx / page.tsx      # 路由外壳
├── src/
│   ├── styles/theme.css           # @theme 设计令牌（值从提取素材 computed 抓，写解析后具体值）
│   ├── data/mock.json             # 会话/消息/用户（与视图分离）
│   ├── core/                      # 框架无关：路由 / 收起展开 / 切换逻辑
│   ├── components/                # sidebar / topbar / chat-input / message
│   └── views/                     # chat / home 等（每页只写独有部分）
```

要点（与旧"建基准"同源，只是直接落成 Next.js）：
- 真实 DOM + 真实 CSS 值作为依据，**不手工重写**（实测丢图标细节）；token 原样进 `@theme`，
  不"翻译"成自己的命名体系；图标用提取的 `outerHTML` 原样内联，勿手抄（同 id 冲突见 pitfalls）
- 布局代码和 mock 数据分开放
- **把范围内页面之间的通路接上**，别做成几张点不动的静态图 —— 能"从首页点进会话页再返回"才算可用
- 默认栈就是 Next.js；仅当用户点名要 Vue / React+Vite / Tailwind 时才走阶段 4
- 细节见 [references/architecture.md](references/architecture.md) §4.1

### 阶段 4 · 其他目标栈（可选；默认已在 3.5 产出 Next.js）

仅在用户点名要 Vue / React+Vite / Tailwind 等**非 Next.js** 栈时才做；默认 Next.js 已在阶段 3.5 完成。

- 保留全部语义结构与样式值，**不得改动颜色/间距/字体/布局**
- 拆成该框架组件，重复结构用 v-for / map
- 交互元素（链接/输入/下拉/按钮）用该框架的事件/受控写法占位
- 样式：Vue→scoped / React→CSS Module / Tailwind→工具类（值不一致时保留自定义色值）
- 通用转码 Prompt 见 [references/architecture.md](references/architecture.md) §4；细节不确定回查阶段 3 素材

### 阶段 5 · 验证（两级，见铁律 4）

- **日常**：截图并排对比，布局、颜色、间距**大致相同**即可；有明显偏差回阶段 3 补测。
- **严格（用户要一比一 / diff 清零）**：按 [references/verification.md](references/verification.md) 做
  全量 DOM 采集对比，**diff 清零才收工**；像素工具作兜底。

**验收必须以真实视觉为据**：拿线上对应状态的真实截图（或用户提供的截图）和复刻页并排对照，
`getBoundingClientRect`/class 监控只作定位手段、不作"通过"依据（结构对不代表图标/标题/间距渲染对）。
线上某状态拿不到时如实说明，或换视口/入口让状态稳定出现（见 references/pitfalls.md「验收」区），
不要自说自话"验证通过"。

---

## 输出物

一个复刻任务有四类产物，**用途不同、不并列**（都放项目根或 `<项目>/` 下）：

### 1. 探索文档（阶段 1/2 产出，交用户圈定用，每个任务都产）
```
<项目>/
  page-inventory.md    页面清单 + 用户圈定的范围
  interactions.md      一级按钮交互清单（固定模板）
  locators.json        可选：按钮定位档案（存储换时间，见阶段 2.5 第 7 条）
```

### 2. 提取素材（阶段 3，`output/` = 视觉基准，不参与构建、不交付）
```
<项目>/output/
  rendered_dom.html  dom_tree.json  page_css.css  interactive.json
  assets/  fullpage.png  assets_map.json
```

### 3. 默认交付物（阶段 3.5 = Next.js 工程，**默认只交这套**）
```
<项目>/<nextjs工程>/   App Router + TS + Tailwind 4 + shadcn/ui
  app/ + src/（styles/theme.css @theme、data/mock.json、core/、components/、views/）
  master_ui.html   可选：核对用单文件，仅需要像素级 diff 对照时才用 build_master.py 生成
```

### 4. 其他目标栈（阶段 4，仅用户点名非 Next.js 时才产）
```
<目标技术栈代码>       Vue / React+Vite / Tailwind 等
```

> **旧版"手动建单文件基准"链路（index.template.html + build.js 手工内联图标 + icons.json）已废弃**：
> 已被阶段 3.5 + `build_master.py` 取代——`build_master.py` 一条命令即可从提取素材归一化出
> 核对用单文件（= 上面的 `master_ui.html`），不需要再手动维护 build.js/icons.json。
> 只在用户点名要"单文件 HTML 基准"这种特殊核对场景才考虑复刻这套旧链路。
> 对照关系一句话：**默认交付 Next.js 工程；`output/` 只当核对基准；`master_ui.html` 仅像素对照时生成。**

---

## 参考

- [references/extraction.md](references/extraction.md) —— 提取技巧（token / 几何 / 图标 / 字体）
- [references/architecture.md](references/architecture.md) —— 从素材到壳子（复刻/转码规则）
- [references/verification.md](references/verification.md) —— 像素比对（进阶，可选）
- [references/pitfalls.md](references/pitfalls.md) —— 踩过的坑，照着躲
