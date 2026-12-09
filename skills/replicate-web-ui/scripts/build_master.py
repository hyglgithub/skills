# -*- coding: utf-8 -*-
"""
build_master.py — 从提取素材「程序化归一化」生成原生 HTML 壳子（复刻）
输入：
  [1] rendered_dom.html   （提取素材，必填）
  [2] page_css.css        （提取素材，必填）
  [3] 输出 master 路径     （默认 ./master_ui.html）
  [4] assets_map.json     （可选；extract.py 生成，用于把 <img src> 改写为本地资源）
归一化规则：
  1. 保留真实 DOM 结构（框架打包类名通常已语义化，SVG/文本保留）
  2. 剥离运行时噪声（<script>/<next-route-announcer>/RSC占位）
  3. CSS 原样内联（保证准确），并把真实 CSS 的 :root 变量提取为显式「设计令牌」块
  4. 若提供 assets_map.json：把图片 src 改写为本地相对路径（基准离线图片可用）
  5. 不手工重写结构/样式（已验证手工仿写会与原页面不一致）
用法：
  python build_master.py output/rendered_dom.html output/page_css.css master_ui.html output/assets_map.json
"""
import os, re, sys, json, urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
DOM = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "output", "rendered_dom.html")
CSS = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BASE, "output", "page_css.css")
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(BASE, "master_ui.html")
MAP = sys.argv[4] if len(sys.argv) > 4 else ""

with open(DOM, encoding="utf-8") as f:
    html = f.read()
with open(CSS, encoding="utf-8") as f:
    css = f.read()

# 提取真实 CSS 中的 :root 设计变量 -> 显式设计令牌块（供转码复用）
tokens_block = ""
m = re.search(r":root\s*\{([^}]*)\}", css, re.S)
if m:
    pairs = [p.strip() for p in m.group(1).split(";") if ":" in p and p.strip()]
    lines = "\n".join(f"  {p};" for p in pairs)
    tokens_block = f"/* ===== 设计令牌（从真实 CSS :root 提取，勿手改值） ===== */\n:root {{\n{lines}\n}}"

body_inner = re.search(r"<body[^>]*>(.*?)</body>", html, re.S).group(1)
# 剥离运行时噪声（非视觉内容）
body_inner = re.sub(r"<script\b.*?</script>", "", body_inner, flags=re.S | re.I)
body_inner = re.sub(r"<next-route-announcer.*?</next-route-announcer>", "", body_inner, flags=re.S | re.I)
body_inner = re.sub(r'<div hidden="?">.*?</div>', "", body_inner, flags=re.S)

# 图片 src 改写为本地资源（离线可用）
img_fixed = 0
if MAP and os.path.exists(MAP):
    with open(MAP, encoding="utf-8") as f:
        amap = json.load(f)
    base_url = amap.get("base_url") or ""
    files = amap.get("files", {})
    map_dir = os.path.dirname(MAP)
    out_dir = os.path.dirname(os.path.abspath(OUT))

    def to_local(src):
        global img_fixed
        if not src or src.startswith("data:"):
            return src
        abs_url = urllib.parse.urljoin(base_url, src)
        safe = files.get(abs_url)
        if not safe:
            return src
        local = os.path.join(map_dir, "assets", safe)
        if not os.path.exists(local):
            return src
        rel = os.path.relpath(local, out_dir).replace("\\", "/")
        img_fixed += 1
        return rel

    body_inner = re.sub(
        r'(src=)(["\'])(.*?)\2',
        lambda mm: mm.group(1) + mm.group(2) + to_local(mm.group(3)) + mm.group(2),
        body_inner, flags=re.S | re.I)

master = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>准确UI基准（语义化原生HTML）</title>
<style>
{tokens_block}

{css}
</style>
</head>
<body>
{body_inner}
</body>
</html>
"""
with open(OUT, "w", encoding="utf-8") as f:
    f.write(master)

print("master written:", OUT)
print("bytes:", len(master))
print("design tokens extracted:", "yes" if tokens_block else "no (CSS无:root变量，可用 analyze_tokens.py 补)")
print("img src rewritten to local:", img_fixed)
