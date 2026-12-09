# 提取技巧

## 0. 快捷通道：extract.py（推荐先试）

`scripts/extract.py` 一条命令抓取单页全部素材，不用手写 probe：

```bash
python scripts/extract.py "<url>" <outdir>
# 产物：rendered_dom.html / dom_tree.json / page_css.css /
#       interactive.json / fullpage.png / assets_map.json + assets/（图片已下载）
```

- **优点**：可复现、图片自动下载（按原 URL 目录结构存 `assets/`）、懒加载自动滚动、免登录页直接抓
- **局限**：跨域样式表 `cssRules` 读不到（脚本标记跳过，要原文走网络抓包）；需要「先进入某状态再提取」时仍用手动 probe（见 §6）
- **后续**：`build_master.py` 把 DOM+CSS 归一化成语义化原生 HTML 基准（见 architecture.md）

---

## 1. 怎么跑脚本

`playwright-cli --raw run-code --filename=probe.js`，文件内容是单个函数表达式：

```js
async page => {
  return await page.evaluate(() => {
    /* 这里才是页面上下文 */
    return JSON.stringify(result);
  });
}
```

**坑**：`run-code` 的函数体跑在 **Node** 里，不是页面里。`document` / `location` 在
外层拿不到，必须包进 `page.evaluate`。写在函数外会报 `location is not defined`。

返回 JSON 字符串最省事。用 `--raw` 去掉 CLI 的包装，直接管道给 node 处理：

```bash
playwright-cli -s=x --raw run-code --filename=probe.js \
  | node -e "let d='';process.stdin.on('data',c=>d+=c).on('end',()=>{let o=JSON.parse(d);if(typeof o==='string')o=JSON.parse(o);/* ... */})"
```

（`--raw` 有时返回的是「被 JSON 编码过的字符串」，所以解析两次是常态。）

---

## 2. 设计 token

这类站点通常把整套色板放在某个根元素上。**先找到它挂在哪**：

```js
// 别假设在 documentElement 上 —— 常常挂在 body 或 #root
for (const el of [document.documentElement, document.body, document.querySelector('#root')]) {
  let n = 0;
  for (const p of getComputedStyle(el)) if (p.startsWith('--')) n++;
  console.log(el.tagName, n);
}
```

**要整套抓，不要只挑几个**：

- **原子色**（`--x-static-*` 之类）—— 原始色值
- **语义别名**（`--x-alias-*`）—— 指向原子色的引用
- **明暗两套** —— 通常在 CSS 里是两段独立的声明块，`body[data-dark]` 之类

别名指向原子的**间接层是有价值的**：它告诉你设计系统怎么分层的。照抄这个结构，
不要拍平成一套色值。

从 CSS 文件里抠那两段声明块最准（`getComputedStyle` 拿到的是解析后的值，
会丢掉间接关系）：

```bash
curl -s -o main.css "<stylesheet url>"
# 明色块：从第一个 --alias-bg-base:var(--static-...00) 开始到 }
# 暗色块：body[data-theme]{...} —— 注意可能有多个同名块，取最大的那个
```

**当心哨兵值**：见过站点在 `body` 上写 `color: purple`，作用是让"忘了设颜色"的元素
显形。别把它当设计色收进色板。

---

## 3. 布局几何

一次探整个子树，输出可读的树：

```js
const brief = (el) => {
  const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
  return { rect: [r.x, r.y, r.width, r.height].map(v => Math.round(v * 100) / 100),
    bg: cs.backgroundColor, color: cs.color, font: cs.fontSize + '/' + cs.lineHeight + ' w' + cs.fontWeight,
    radius: cs.borderRadius, pad: cs.padding, margin: cs.margin, gap: cs.gap,
    display: cs.display, pos: cs.position, shadow: cs.boxShadow, border: cs.border };
};
```

**三个必须避开的坑**：

1. **零高度的容器要跳过打印、但要继续递归**。SPA 里 `#root` 常常高 0、
   靠绝对定位的子元素撑开。递归里 `return` 早了就什么都探不到。
2. **`getBoundingClientRect()` 对换行的内联元素返回的是所有行盒的并集**，
   不是它的推进宽度。想量一段文字的真实宽度，把它 clone 进一个
   `white-space: nowrap` 的容器再量。
3. **测量会受当前状态影响**。要探抽屉就把抽屉打开再探，探折叠态就折叠了再探。
   静态页面探出来的值只对那个状态有效。

**判断"这块该多高"时，用文档坐标而不是屏幕坐标**：
`docY = rect.y + scroller.scrollTop`。滚动位置不同的两次测量没法直接比。

---

## 4. 图标

抓**真实的 `outerHTML`**，别用图标库近似 —— 形状差一点点就不是那个味道了。

```js
const svg = document.querySelector(sel).querySelector('svg');
svg.outerHTML
```

按**内容去重**，不要按"上下文 + 尺寸"去重（不同图标常常同名同尺寸，会被合并掉）。

```js
const seen = new Set();
document.querySelectorAll('svg').forEach(s => {
  if (s.getBoundingClientRect().width === 0) return;
  if (seen.has(s.outerHTML)) return;
  seen.add(s.outerHTML);
  /* 记录 */
});
```

**两个坑**：

- **有的图标没有 `width`/`height` 属性**，靠 CSS 定尺寸。直接内联会撑满父容器。
  构建时补回实测尺寸。
- **Lottie 导出的图标带 `style="width:100%;height:100%"`**，原站靠外层固定尺寸容器
  约束。要照着加一层容器。
- **Lottie 图标的 `<clipPath id="...">` 是全局 id**。同一个图标内联两次会互相覆盖
  裁剪路径，图形会串。构建时必须给每次内联加独立前缀：

```js
svg.replace(/\bid="([^"]+)"/g, (_, id) => `id="${ns}_${id}"`)
   .replace(/url\(#([^)]+)\)/g, (_, id) => `url(#${ns}_${id})`)
   .replace(/((?:xlink:)?href)="#([^"]+)"/g, (_, a, id) => `${a}="#${ns}_${id}"`);
```

**用构建脚本内联**（模板里写 `<!--@iconName-->`），不要手抄进 HTML ——
手抄会漏 `viewBox`、会改错 path。

---

## 5. 字体

**先查有没有自托管 webfont**：

```bash
grep -o '@font-face{[^}]*}' main.css | head
```

```js
[...document.fonts].map(f => f.family + ' ' + f.weight + ' ' + f.status)
```

有的话**下载下来**，连 `unicode-range` 一起抄：

- 不下载 → 回落系统字体 → **所有西文度量偏移** → 换行位置、气泡宽度、
  标题宽度全错。实测过：一个标题能差 4px，一段正文能在换行临界处少折一行。
- `unicode-range` 要照抄。子集字体常常只覆盖拉丁，中日韩字符照原样回落到系统字体
  —— 这正是线上行为，抄了才对。

---

## 6. 深挖一个状态

要探"点完之后"的样子，顺序是：**先进入那个状态，再跑提取脚本**。

```bash
playwright-cli -s=x click "<selector>"
sleep 1
playwright-cli -s=x --raw run-code --filename=probe.js
```

脚本里同时给多个候选选择器（原站和你复刻页的类名不一样），方便两边跑同一个脚本对比：

```js
document.querySelector('.orig-class, .replica-class')
```
