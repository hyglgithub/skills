# 严格验收：全量 DOM 对比 + 像素兜底

> 定位：日常快速核对按 SKILL.md 铁律 4 截图并排即可；**本章是用户要求"像素级一致 / diff 清零"时的
> 进阶方法**。核心是 §1 全量 DOM 采集对比；像素工具（§5）只作几何/结构都对上之后的兜底。
>
> **验收铁律（反反复复被用户纠正）**：**diff 表清零才算收工**。截图只作最后整体确认，
> 不作"通过"依据 —— 结构对不代表渲染对，`getBoundingClientRect`/class 是定位手段不是验收依据。

---

## 1. 全量 DOM 采集对比（主方法，比像素更早暴露结构差异）

**为什么不全用点采样/截图（实测踩坑）**：只采样几个点（textarea/toggle/标题）或只截图像素比对，
会漏掉**结构差异**——输入框内部元素、圆角、主色、字号、用户消息样式。这类差异恰恰是
"输入框/聊天区看起来不一样"的根因，点采样和像素叠加都发现不了。

**推荐顺序**：全量 DOM 采集对比 → 几何比对（§5.2）→ 像素比对（§5）。结构对不上，像素做了也白做。

### 1.1 方法：目标区域全量 dump + 语义对齐 diff

1. **按坐标区域全量 dump**：取目标区域（输入区/对话区/顶栏/侧栏）内**每一个元素**，
   采集 `rect + computed(color/bg/fontSize/lineHeight/fontWeight/radius/padding/gap/border) + text + SVG outerHTML`。

   ```js
   const info=(el)=>{ const r=el.getBoundingClientRect(); const cs=getComputedStyle(el);
     const svg=el.querySelector('svg');
     const isText=el.childNodes.length===1&&el.childNodes[0].nodeType===3;
     return { tag:el.tagName.toLowerCase(), cls:(el.className||'').toString().slice(0,30),
       rect:[Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)],
       color:cs.color, bg:cs.backgroundColor, fs:cs.fontSize, lh:cs.lineHeight, fw:cs.fontWeight,
       radius:cs.borderRadius, pad:cs.padding, gap:cs.gap, border:cs.border,
       text: isText?(el.textContent||'').trim().slice(0,30):null,
       svg: svg?svg.outerHTML.slice(0,160):null }; };
   const all=[...document.querySelectorAll('*')].filter(e=>{const r=e.getBoundingClientRect();return r.height>0&&r.width>0;});
   const target=all.filter(e=>{const r=e.getBoundingClientRect();return r.y>=700&&r.y<1000;}).map(info); // 按目标区域改
   ```

2. **两侧跑同一采集**（真实侧用已登录 profile / 复刻侧本地），落 `real_full.json` / `clone_full.json`。

3. **diff**：按**语义对齐**（文本/角色/层级匹配），输出：
   - 元素级差异：rect 几何差、color/字号/圆角/主色 全等检查
   - 结构差异：真实有而复刻缺失的元素、子元素数量
   - 缺失/多余元素清单

4. **判读**：结构差异优先修，修完重跑直到 diff 清零。

**实测收获**：全量采集暴露了 8 个点采样漏掉的结构差异（toggle 在框内、发送圆钮主色、输入框圆角、
用户消息左对齐灰字、AI 16px/28px 等），全部按真实修正。

### 1.2 三个对比维度（漏一个就是盲区，逐个确认）

| 维度 | 抓什么 | 漏掉会怎样 |
|---|---|---|
| **A 文本叶子 + 纯样式容器** | 有 text/svg 的叶子 **和** `hasBg`/`hasBorder` 的容器 | 选中项浅蓝背景、胶囊圆角、容器高度抓不到 |
| **B 静态态 + hover 态** | 两侧都先 hover 到同一元素再 dump，比 hover 后 bg/边框/阴影/图标色 | hover 皮肤没复刻，用户一移上去就露馅 |
| **C 集合对比** | 分组集合 / 会话项集合 / 账号，以及"该一比一 vs 可mock"两类数据 | 分组"今天 vs 昨天"、账号、会话列表不同全漏 |

**维度 A —— 纯样式容器（hasBg/hasBorder）**：
只输出"有 text/svg 的叶子"会漏掉**纯样式元素**——选中项的背景层、胶囊圆角、容器高度、分组容器
（用户拍板级踩坑：真实选中会话项是**浅蓝 #e4edfe 高亮块**+圆角12+高40，复刻只是文字变蓝没背景，
点采样/文本叶子 diff 全看不出来）。
```js
// dump 时标记：bg 不是透明的容器也纳入对比
hasBg   = cs.backgroundColor!=='rgba(0,0,0,0)'
hasBorder = cs.border 非 0/none
```
分工：text 叶子比文字样式（color/fs/fw/位置）；**容器比 bg/radius/height/padding/gap/border**。

**维度 B —— hover 态**：真实按钮 hover 变背景/边框/图标色，复刻没做 hover 皮肤，静态 diff 全过、
移上去才露馅。对比时两侧**都先 hover 到同一元素再 dump**（或 hover 态单独采一版），逐项比
hover 后的背景/边框/阴影/图标色。

**维度 C —— 集合对比 + 两类数据判定**：
全量 DOM 对比只比"两侧**按文本配对**的元素"。当两侧文本本身不同（分组名"今天"vs"昨天"、账号、
会话标题）时配对不上，易被当成"内容差异"放过——**这正是 diff 没抓到"分组集合/账号/会话列表不同"的根因**。
补救：显式对比 分组集合 / 每组会话项集合 / 底部账号，集合不一致=必须修。
```text
判定铁律：开工先分清两类——
- 该一比一的数据：账号、分组结构、会话标题、按钮文本、列表项标题 → 必须与真实一致
- 可自由 mock 的内容：消息正文、思考内容、历史轮次深度 → 允许差异
> 陷阱：真实侧边栏数据是账号私有的。profile 账号 A ≠ 用户浏览器账号 B 的会话列表。
> 复刻 mock 用哪个账号的数据，必须先和用户确认，否则用户拿自己账号一比就"全不一样"。
```

---

## 2. 差异分类与验收纪律

### 2.1 两类差异（先分清再动手）

- **布局差异**（几何/样式/图标/元素有无）→ **必须修**
- **内容/历史深度差异**（真实是多轮+分页，复刻 mock 只有一轮，如"已思考在顶部、分页<2/2>"）→
  不是布局错误，如实说明，不伪造历史去迁就

### 2.2 验收纪律

1. **修几个点不叫"一致"**：每轮把 diff 表清零才算收工。用户用截图一对比就知道你糊没糊弄——
   修了 5 项就说"结构一致"，下一轮必被打脸。
2. **布局框架先确认再比内部**：先确定整页是「侧栏列 + 内容列」还是「顶栏全宽」这类列结构，
   再比列内元素。框架错，内部坐标全偏。
3. **截图 OCR 坐标不可信**：OCR 会把侧栏选中项和顶栏标题混读、坐标偏几十像素。**任何坐标
   判定以 `getBoundingClientRect` 实测为准**（曾因此差点误改正确的标题）。
4. **文字/mock 不同没关系，只比布局样式**（用户反复强调）——别把精力耗在数据对齐上。
5. **图标逐个按钮映射**：图标不能靠记忆/占位/借用。每个按钮的真实 SVG `outerHTML` 从真实 DOM
   提取后逐一对到组件；lottie 图标带 `style="width:100%"` 要靠外层 14px 容器定尺寸。
6. **探针自身要自检**：过滤条件（rect/去重 key）可能误伤漏报（曾误报"胶囊只有2按钮"，实际3个）。
   疑点用 `querySelectorAll('button').map(b=>b.getAttribute('aria-label'))` dump 完整清单复核。

### 2.3 不一致根因清单（对照检查）

| 根因 | 表现 | 防法 |
|---|---|---|
| 点采样漏结构 | 只比几个点 | 全量区域 dump |
| **只比文本叶子，漏纯样式容器** | 选中高亮/胶囊圆角/容器高抓不到 | 加 hasBg/hasBorder 过滤纳入容器 |
| **只比静态态，漏 hover 皮肤** | 移上去才露馅 | 两侧先 hover 再 dump 对比 |
| **按钮容器形状错（方形 vs 圆形）** | hover 圆形背景一出现就露馅 | hover 后 dump 新增背景层，radius 逐值比 |
| **Tailwind 变体不生效** | group-hover/opacity 一直显示 | hover 态用 React state 控制 |
| **表单/容器内 textarea 用 inline-block** | 容器高度多 ~6px、输入框整体偏移 | textarea 显式 `display:block`（inline 基线会在 block 容器底部留 descender 空间） |
| 输入区容器结构没逐层对齐 | 容器高/y 偏几 px，内部按钮跟着偏 | 按真实逐层：容器 border、textarea 距容器顶、底部行 `pad 12px`（上下）、右侧按钮组 gap |
| 图标未逐映射 | 占位/借用 | 逐按钮提取 outerHTML |
| 截图 OCR 误报 | 坐标偏差 | 以 DOM rect 为准 |
| 框架未先确认 | 坐标全偏 | 先定列结构 |
| 草率宣称一致 | 修几个就说对 | diff 清零才收工 |
| 内容/历史混淆 | 误当布局错 | 区分两类差异 |
| 探针 bug | 漏报/误报 | dump 完整清单自检 |

---

## 3. 环境对齐（同 profile + 同视口 + query 钉状态）

**同一个视口、同一个 DPR。** 差一样就没法比：
```bash
# 两个会话都要确认
playwright-cli -s=orig    --raw eval 'JSON.stringify({iw:innerWidth,ih:innerHeight,dpr:devicePixelRatio})'
playwright-cli -s=replica --raw eval 'JSON.stringify({iw:innerWidth,ih:innerHeight,dpr:devicePixelRatio})'
```

① **用同一个登录 profile 打开两侧**：保证浏览器环境彻底一致（视口、DPR、语言、时区、字体渲染、登录态）。
省去手动设 viewport，真实侧免登录墙。

② **但 profile 只管环境，管不了页面自身状态（关键坑）**：真实页和复刻页是**两个域名**，
profile 里的 cookie / localStorage（侧栏收起、选中会话、主题）只对真实域名生效，复刻页读不到。
实测：真实 profile 记住"侧栏收起"，复刻页仍是"默认展开"——用同一个 profile 打开**不会自动对齐**，
因为复刻页 UI 状态由它自己的 React state 决定。

③ **复刻页加"状态钉死参数"**：`?sidebar=open|collapsed&theme=light&screen=chat`，复刻页从 query 参数
初始化自己的 UI 状态。两侧各自传参/点一下就能锁到同一状态，比"各自手动点"可复现、可脚本化。
一句话：**profile 管环境，query 管状态**。

④ **视口用用户实际屏幕尺寸，别固定死**：对比前查用户屏幕分辨率
（Windows：`[System.Windows.Forms.Screen]::PrimaryScreen.Bounds`），两侧都用 `屏幕宽×高` 打开，
不要拍脑袋写 1440×900。

⑤ **headless 探测同样必须 `set_viewport_size(用户屏幕)`**（新坑，实测踩过）：
Playwright `launch(headless=True)` 默认视口是 **1280×720**，和用户屏幕（如 1707×960）差很远——
拿到的布局、滚动条位置、聊天区高度全是错的（实测 headless 默认下聊天滚动条只到 y717、
输入区 y573，真实 1707×960 下滚动条贯穿到 y954、输入区贴底）。**任何 headless 探测脚本
第一行都先 `page.set_viewport_size({width:屏幕宽,height:屏幕高})`**，再 goto。headless 不影响
DOM/几何实测，但视口必须跟真机一致，否则"滚动条贯穿到底"这类以绝对坐标判断的结论全错。

⑥ **底部组件（输入框等）必须"固定视口底部"，不能硬编码高度对齐坐标（关键坑）**：
真实 DeepSeek 的输入框**始终贴在视口底部**（`flex-col` + 对话区 `flex-1` 滚动 + 输入区 auto 贴底），
任何窗口高度都可见。复刻也必须是同一结构。**不要**为了把输入框对齐到某视口下的真实坐标（如 y753）
而给对话区硬编码 `min-height: 693` —— 换个窗口高度输入框就被推出屏幕。
正确做法：让输入区高度 = 真实输入区高度（容器+提示条），由 flex 布局自然贴底，y 自动随视口。

> 对比前先确认两侧状态一致（都展开或都收起）。状态不同，坐标天然不可比，先锁态再跑 diff。

**embed 模式**（移动端视口对齐）：复刻页加 `embed`，去掉留白和控制条，让 393×852 视口正好等于手机屏。
```css
body.embed { padding: 0; }
body.embed .toolbar { display: none; }
```
```text
?embed=1&screen=chat&drawer=1&theme=dark
```
**`file://` 协议被 playwright-cli 拦**，起本地服务：`node serve.js reference 8099`。

---

## 4. 用户反馈差异时的定位修复流程（别再瞎猜反复改）

用户一句"还是不对/有差异"，按序做，每步都有产出：

1. **先让用户指认差异区域**（截图或描述哪块），锁定目标区域；用户贴了对比图就先看图里明显的样式差异
   （选中高亮、圆角、间距、图标有无）。
2. **明确"文字/mock 不管，只比布局样式"**（用户常这么强调）——别把精力耗在数据对齐上。
3. **该区域全量 dump 两侧**：含 `hasBg`/`hasBorder` 容器，且**静态态 + hover 态各采一版**，落两侧 JSON。
4. **先比结构/集合**（元素有无、分组/账号/会话集合），**再比样式字段**（bg/radius/height/pad/color/fs），
   逐字段列差异表（真实 / 复刻 / 差几px），定位到具体属性。
5. **按差异表修**，改完重跑同一探针，直到差异表清零。
6. **最后截图并排**作整体确认——截图只作确认，不作通过依据（结构/样式字段 diff 清零才算过）。

### 4.1 按钮 hover/形状 不一致专项（用户点名修复的高发区）

按钮的 **hover 皮肤 + 圆角/阴影/容器形状** 是复刻的重要一环，用户常单独点名。修复套路：

1. **hover 前后各采一次**，用同一探针取 `bg / border / shadow / radius`，两侧对比。真实按钮 hover 常见三类变化，逐类认：
   - **背景色**：常为半透明灰（实测 DeepSeek 顶部搜索/面板/会话项 hover = `rgba(38,49,72,0.06)`）
   - **阴影加深**：多层 `box-shadow` 数组逐层照抄（实测"开启新对话"hover 三层 shadow 上下 4/6px）
   - **边框/图标变色**：border 或 svg 的 `color` 变化
2. **hover 元素可能是"新出现的背景层"，不是按钮本身**：hover 后才渲染的圆形背景 div（如 34×34
   `radius:4096px`）不是按钮的 inline 变化。要 **hover 后全量 dump 该区域新增的带 bg 元素**，别只读按钮
   本身的 computed（复刻常漏这层圆形高亮）。
3. **同页 hover 语言通常相通**：全局/同型按钮 hover 背景往往共用一个值（搜索、面板、会话项都是
   `rgba(38,49,72,0.06)`）。定位一个，推广到所有同型按钮，别逐个重采。
4. **容器形状先查**：真实按钮可能是**圆形**（`radius:4096px`/rounded-full），复刻却是方形（rounded-lg）。
   形状不对，hover 的圆形背景一出现就露馅。
5. **Tailwind 变体可能不生效**：`opacity-0 group-hover:opacity-100` 实测不生效（一直显示）。hover 态改用
   **React `onMouseEnter/Leave` + state** 控制更稳，或显式 CSS。已两次踩坑（三点按钮显隐、阴影/背景切换）。
6. **分层修复清单**：hover 背景色 → hover 阴影 → 按钮容器形状（圆角）→ 图标 hover 变色。每项都重跑探针确认 diff 清零。

### 4.8 聊天区/消息气泡专项（DeepSeek 实测）

复刻消息列表按该会话真实 DOM 实测逐项对齐（DeepSeek 深色/浅色皮肤气泡样式不同，以当前会话实测为准）：

1. **消息区居中、内容宽 752px**：消息区左缘 x608、右缘 x1360（中心 x984 = 屏幕中心 1707/2），容器内左右对称各 347px 留白。
2. **用户消息 = 右侧气泡**：`bg #EDF3FE`、`borderRadius 22px`、`padding 10px 16px`、`fontSize 16px #0F1115`，靠右贴右缘 x1360，`maxWidth 366px` 换行。**不是**左对齐灰字。
3. **assistant = 左侧 markdown 白底**：`16px #0F1115` 无气泡，宽 752（x608），`lineHeight 28px`，`white-space:pre-wrap`。
4. **思考折叠**：assistant 顶部紫色标签「已思考（用时X秒）」`#800080` `14px`，**默认折叠**；点击展开思考内容 = `#61666b` 灰字 `14px`、`padding 5px 0 0 22px`（左缩进 22px）。思考块无背景（透明）。
5. **底部备注**：「内容由 AI 生成，请仔细甄别」`11px #81858c`、`padding 6px 0`，居中。
6. **验证**：同探针双侧跑，比 user 气泡（x/宽/radius/pad/fs/color）、思考标签 fs/color、assistant 内容 fs/color/rect、备注 fs/color。文字行数差异（mock 文字长度不同导致气泡高 44↔68）属 mock 差异，布局样式对齐即算过。
7. **采思考折叠**：默认折叠时标签 rect 高约 34 宽整行（可点区域），但视觉只有文字；点击后思考内容才出现——要采展开态必须先 click。

### 4.2 输入区/表单容器专项（逐层对齐真实结构，一个属性都不少）

输入区（输入框容器 + 底部按钮区 + 提示条）是"复刻了还是差一点"最常露馅的区域，用户会逐 px 比。
按真实 DOM 逐层对：

1. **先 dump 真实输入区全部带 bg/边框/高的容器**（含 textarea 区、底部行、提示条），拿它们的
   `rect + border + padding`。实测 DeepSeek 输入容器 `776×124 r24 border 1px rgba(0,0,0,0.1)`。
2. **textarea 必须 `display:block`（关键坑）**：默认 inline-block 会在 block 容器内留约 6px 的
   inline 基线空间，导致容器高度+6、输入框位置整体偏移——容器、发送按钮 y 全跟着错，diff 怎么比都对不上。
   改成 block 后容器高/y、textarea 位置一次全对齐。
3. **textarea 距容器顶要对**（真实约 5px，由滚动区 margin 产生）；textarea 自身 `padding` 上/右/下/左照抄。
4. **底部行用真实 padding（上下都算）**：真实底部行 `pad 12px`（上下各12），不是只加下 padding。
   只加 `pb-4` 会让 toggle/发送 y 偏。底部行高 = 内容 + 上12 + 下12。
5. **右侧按钮组 gap 要对**：发送/语音等按钮间距用真实 gap（实测 DeepSeek mic→发送 `gap:10px`）。
   gap 错 2px 会让右侧按钮整体左右偏移。
6. **图标尺寸逐按钮对**：toggle 等图标尺寸（14 vs 16）决定按钮宽度，icon 尺寸错按钮宽就错。
7. **容器底与提示条/底部对齐后，再比容器顶**：容器是贴底的（flex-col + flex-1 滚动），先保证
   容器底、内部按钮 y 对齐，再回头查容器顶多出的 gap（多是上述 inline-block 或底部行 padding 引起）。

### 4.3 弹层方向要自适应，别固定向下（实测踩坑）

弹出菜单/浮层在**下方空间不足时会上翻**（向上弹），不是永远向下。实测 DeepSeek 会话项三点菜单：
锚点在列表中部（下方空间够）→ 向下弹；锚点在列表底部（下方不足）→ 向上弹，`bottom` 贴着锚点上方。
**判定**：渲染时算 `下方剩余 = innerHeight - (锚点.bottom + gap)`，若 `< 菜单高` 则向上
（`top = 锚点.top - 菜单高 - gap`），否则向下。别写死 `top = 锚点.bottom + gap`，否则列表底部
弹层会超出屏幕。其他"贴边不溢出"的浮层同理（左/右空间不足翻转）。

### 4.4 flex-1 滚动容器要 `min-h-0`，否则底部被挤出（实测踩坑）

`flex-col` 里 `flex-1` 的滚动容器默认 `min-height:auto`——内容长时会**撑高容器**，把后面的底部组件
（如账户条）挤出视口（实测：头像被挤到屏幕下方）。**必须在 flex-1 滚动容器上加 `min-h-0`**，
它才能收缩让内部 `overflow-y-auto` 生效；底部组件才稳定贴底。

### 4.5 列表"不能滚动"先查 scrollH==clientH（mock 数据太短）

用户报"列表滚不动"，先测 `scrollHeight` vs `clientHeight`：若相等说明**内容不够长没有超出量**
（mock 会话只有几条，恰好填满容器），不是结构 bug。补足 mock 数据让 `scrollH > clientH` 才会
出现滚动条并可滚。

### 4.6 图标容器必须居中：缺居中 → svg 偏上、图标与文字不同线（实测踩坑）

`Icon` 组件外层 span 若只 `inline-flex` 不加 `items-center justify-center`，内部 svg 会排在上边缘，
图标中线比相邻文字高，toggle 图标与文字"不在同一直线"。
**修复**：图标容器统一 `inline-flex items-center justify-center`（全局生效，不只修单个按钮）。
验证：对比 iconCenterY 与 textCenterY（中线，±1px 次像素可接受）。

### 4.7 按钮 hover 文字说明（tooltip）也是皮肤，别漏复刻

真实 web 纯图标按钮 hover 大多浮出文字说明（tooltip），复刻漏掉会被用户追问"这怎么没复刻"。
**实测 DeepSeek**：`ds-tooltip` 背景 `#2C2C2E`、白字 12px、圆角 10、高 26，方向**自适应**（下方空间不足向上弹）。
各按钮提示文字（实测）：toggle「深度思考」="先思考后回答，解决推理问题"、toggle「智能搜索」="按需搜索网页"、
发送按钮="请输入你的问题"、侧栏搜索="搜索 Ctrl K"（含快捷键）。
**复刻**：做一个统一 Tooltip 组件（hover 显示，`#2C2C2E` 白 12 r10），支持 `side`（近视口底部向上弹用 `side="top"`）。
纯图标按钮 + toggle + 发送都要按真实加 tooltip；**输入区右侧那个按钮图标是麦克风**（用户称它为"上传附件"，以用户指认与实测为准——图标用 mic 就还原 mic，别想当然换图标）。
**多行 tooltip 两个坑**：①探测时长文本别用短长度过滤（曾因 `t.length>25` 过滤把真实长 tooltip"上传文件，支持各类文档和图片\n最多 50 个，每个 100 MB"误判为无）；②复刻多行 tooltip 用 JSX `<br/>` 显式分行 + `whiteSpace:nowrap` + `maxWidth`，别用 `white-space:pre-line`（绝对定位下实测竖排成每行 2 字符）；多行 tooltip 文字**左对齐**（`textAlign:left`，非居中）。上传附件按钮 tooltip 真实两行 184×44、左对齐、近视口底部向上弹。

### 4.9 消息 hover 操作组：assistant 6 个 / user 2 个（实测踩坑）

真实聊天区鼠标悬停消息时，消息块下方/旁会浮现一排圆形操作按钮（DeepSeek 实测）：
- **assistant** 6 个，28×28、`radius:4096px` 圆形、图标 16px 初始 `#81858c` hover 变 `#0F1115` + 圆形浅底 `rgba(0,0,0,0.05)`；横向排列于消息左下方，**间距 38px**（x 步进 38，gap 实际 10 + 按钮宽 28）。图标顺序：复制 / 分享 / 点赞 / 点踩 / 朗读 / 更多。
- **user** 2 个（复制 / 编辑铅笔），在气泡**下方右侧**。
- **真实"hover 才出现"的底层机制 = DOM 常驻 + 父容器 opacity 控制（关键，两次都因理解错被否）**：
  1. 操作组按钮**无 hover 时 DOM 就存在**（采 `.ds-button--iconLabelTertiary` 无 hover 也在，rect 规整 28×28，子按钮 opacity:1、色 `#81858c`）——不是 hover 才创建。
  2. 视觉隐藏靠**父容器 opacity:0**（子元素 computed opacity 仍 1，直接采子按钮的 opacity/color 会误判"可见"）。hover 消息块时父容器 opacity→1。
  3. **因此它"占文档流位置、不占视觉位、不推挤后续消息"**——若用"hover 时条件渲染插入 div"复刻，会把后续消息下推，用户一眼看出"按钮占据对话原有位置"。正确做法：**操作组 DOM 常驻渲染（占位），用父容器 opacity 0↔1 显隐，不用条件渲染**。
  4. **最后一条消息操作组固定显示**（不靠 hover，父容器恒 opacity:1）。
  5. **点击任一操作按钮后该条操作组消失**（真实点击后收起）。
- 复刻用 React `onMouseEnter/Leave` + state 控制父容器 opacity（`group-hover` 变体实测不可靠，两次踩坑）；hover 消息块时同时 `setHover(true)` 并 `setDismissed(false)`（重 hover 恢复），点击按钮 `setDismissed(true)`。

### 4.10 思考折叠：图标是「蓝色旋转循环 + 灰色文字16px + 灰色下拉箭头」（实测，修正旧"蓝眼紫字"）

> ⚠️ 旧版误记"蓝色眼睛 + 紫色文字"，被用户实测否掉。**真实**如下（登录 profile 采 innerHTML + 双 svg outerHTML + 文本真实色确认）：

assistant 顶部「已思考（用时X秒）」折叠标签（整行高 34，内容靠左）：
- **图标 = 蓝色旋转循环图标** 16×16 `#3964FE`（fill currentColor；中心小圆 + 双环形箭头，**不是眼睛**）。取真实 svg outerHTML 内联，勿手搓。
- **文字 = 灰色 `#61666B` 16px**（外层容器元素 color 才是紫 `#800080`，但**实际文字节点用灰色 #61666B 覆盖**——探针要采文本 span 的 computed color，不是容器 color，否则误判紫色）。文字带空格："已思考（用时 1 秒）"。
- **右侧还有一个灰色下拉箭头** 14×14 `#61666B`，位于文字右侧（x780 附近）；点击展开时箭头 `rotate(180deg)` 朝上。
- 默认折叠；点击展开思考内容（灰字 `#61666b` 14px、`padding 5px 0 0 22px` 左缩进 22px）。
- 展开态思考内容**左侧有一条 1px 竖线**（真实 x616 = 容器左缘 +8，线在 pad-left 22px 的留白内，贯穿思考内容高度）。复刻用绝对定位 1px span（`left:8, top:0, bottom:0`），色 `rgba(0,0,0,0.12)`。
- 验证：图标色 `rgb(57,100,254)`、文字色 `rgb(97,102,107)`、文字 fs 16px、箭头色 `rgb(97,102,107)`。

### 4.12 最右侧消息导航区（真实是"导航浮层"，不是裸滚动条）

真实聊天区最右侧（x1657 起）有一**固定竖排导航浮层**，不是只有滚动条：
- 外框 `_189b4a0` fixed [1657,330,34,300]，内部背景 `_6ffc3c9` `rgba(255,255,255,0.8)` 高约 292（半透明白底浮层）。
- 内部**竖排消息锚点**（`_6ffc3c9` 内 16×20 小图标块，竖排，间距约 30）：数量对应当前可见/会话消息，**滚动时高亮当前命中的消息**（最上锚点蓝色高亮）。
- 锚点点击跳转到对应消息。
- 复刻：`fixed` 竖条（right 约 16、top 330、宽 34）+ 半透明白底 + 竖排锚点（`16×20`、圆角、当前消息蓝色高亮）+ 点击滚动到对应消息（用 `data-msg-index` 定位）。**别把它当裸滚动条复刻**（用户"最右侧导航线没复刻"指的是这个浮层，不是滚动条）。

### 4.11 自定义滚动条 thumb 不可见根因：mount 时 scroll 值未初始化（实测）

复刻自定义滚动条 thumb（`clientH²/scrollH` 高、随 scrollTop 移动）若初始 `clientH/scrollH` 是 1（state 默认值），**thumb 只有 30px 高且被"高度≥80"的探针过滤掉**，用户报"最右侧导航线没有"。
**修复**：`useEffect` 在 mount 后调一次滚动更新函数（读真实 `clientHeight/scrollHeight` 写回 state），thumb 才会按真实容器尺寸渲染。
**thumb 大小与 mock 高度强相关**：`thumbH = clientH²/scrollH`。要与真实一致，**mock 内容高度（scrollH）必须接近真实**——真实该会话 scrollH≈2187 → thumb≈368；mock 太短则 thumb 过长（如 scrollH 1084 → thumb 747，整条灰带不像"导航线"）。内容不够就加长 mock 撑高（文字 mock 无关，高度属布局需对齐）。

---

## 5. 像素兜底工具 + 几何先查

几何/结构都对上之后，若仍要像素级核验才用这些（放进 `reference/_cmp/`）。

### 5.1 `quant.html` —— 多阈值统计（最常用）

同一张图，按不同阈值各算一次差异像素占比：

| 阈值 | 说明 |
|---|---|
| `>30` | 抗锯齿、次像素——**这个数大不一定是错** |
| `>60` | 轻微位移 |
| `>120` | 明显位移 |
| `>200` | **强差异。这个数大就是真错了** |

判读：
- `>30` 大但 `>200` 很小 → 基本都是抗锯齿，可以接受
- `>200` 占比大 → 真的错位。文字整体偏 1px 就会让约 12% 的像素落到这一档
- **每一行都有差异**（不是集中在某几行）→ 多半是**浮层透明度**不对，不是布局问题
  （整屏均匀偏色 = 遮罩浓度错）

### 5.2 从几何先查，比从像素查快

像素差大了，**先比几何**，不要一上来就盯图：
```js
// 两边跑同一个脚本，用文档坐标
const doc = (sel) => {
  const e = document.querySelector(sel);
  const r = e.getBoundingClientRect();
  return { y: Math.round(r.y + scroller.scrollTop), h: Math.round(r.height) };
};
```
输出每个块的位置和高度，逐项比。**阈值 1px**。
几何全过、像素还差 → 是字体或抗锯齿，基本没救，记录为已知差异。
几何有差 → 按差值大小顺藤摸瓜，通常是一个 margin 或 padding。
**真实例子**：像素差 19.7%，几何查下来是正文整体偏 8px。根因是复刻给消息容器多加了 8px `padding-bottom`、
外加少一个 10px 块间距 —— 净差 2px，但滚动到底视觉偏移放大成 8px。改完降到 3.4%。

### 5.3 `crop.html`（局部放大）与 `diff.html`（差异热力图）

- `crop.html`：把可疑区域裁出 4× 放大，原站和复刻上下并排。定位"到底哪一行不同"最快。
- `diff.html`：把差异像素标红，并输出**差异集中的行区间**。判断整块位移还是零散差异。

---

## 6. 常见残差（可以接受，但要写进 README）

- **占位图 vs 真实图片**：原站图片常带鉴权 token，用同尺寸占位块代替
- **favicon / 外链头像**：用灰底圆代替
- **滚动条**：原站有自定义滚动条，复刻页没有
- **文字抗锯齿**：同字体同位置也会有 1-2% 的次像素差

把这些**写进 README 的"已知差异"**，不要含糊过去。

---

## 7. 参考数值

一个做扎实的复刻，三个屏的实测：

| 屏 | `>30` | `>200` |
|---|---|---|
| 首页 | 2.5% | 1.3% |
| 会话页 | 3.4% | 1.3% |
| 侧边栏 | 4.9% | 1.3% |

`>200` 稳定在 1.3% 左右就是"占位图 + 抗锯齿"的量级，到顶了。
如果 `>200` 超过 5%，基本还有真错位没找出来。

---

## 8. 用户说"和实际不一致，别瞎猜"：必须回测真实 DOM（本次实证）

用户反复否一次交互（搜索对话框、账户菜单），说明我在"猜"，没在"复刻"。**此时不准凭印象改**，
必须用登录 profile 实测真实 DOM 拿到具体值，再改复刻侧。

**本次实证的真实值（DeepSeek 会话页，登录 profile 实测）：**

### 8.1 搜索对话框（#2）
- 遮罩 `ds-modal-overlay`：全屏 `rgba(0,0,0,0.36)`
- 主体 `ds-modal-content ds-elevated`：**[524,134,660,60] r20px** 白底，初始只一条 660 宽×60 高搜索条（无结果区，输入后才展开）
- 输入框 16px，`placeholder="搜索对话内容..."`，**距对话框左 44px**（左侧是搜索图标区：24px 图标起点 + 20px 图标 = input 距左 44）
- 触发：**Ctrl+K** 与顶栏搜索按钮等价；`ds-modal-content` 右侧还留 ~69px（input 不是全宽）

### 8.2 账户菜单（#8）
- **向上弹出**（账号条在上方），不是向下。菜单容器 `[12,738,128,160]`，距账号条顶 8px gap
- 菜单项 `ds-dropdown-menu-option`：**x12 宽128 高40 r8px fs14 色 #0f1115**，4 项连续无分隔（下载手机应用/系统设置/帮助与反馈/退出登录）
- label `ds-dropdown-menu-option__label` 距项左 34px（padding-left 34）
- **退出登录也是黑色 #0f1115，不是红色**（我当初"猜"成红色被否）
- 账号条本体：头像 32×32 bg rgba(0,0,0,0.04)、账号文字 17px、三点 16px

### 8.3 通用教训
- **浮层弹出方向、有无 padding、退出项颜色，全是"猜"的重灾区**，必须实测
- 菜单/对话框容器 padding 会影响项坐标（有 padding 项就 x+padding、宽-2padding）；复刻容器与真实一样**不带 padding**，项直接贴容器
- 真实值拿到后复刻，再跑同一探针逐项 diff，直到坐标一致（1px 边框差可接受，90% 对齐即可）
