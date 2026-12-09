# -*- coding: utf-8 -*-
"""从 dom_tree.json 聚合设计令牌（证明 Step2 建基准可复现）
用法：python analyze_tokens.py [dom_tree.json路径] [输出json路径]
"""
import json, os, sys
from collections import Counter

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "output_real", "dom_tree.json")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "output_real", "design_tokens.json")

with open(SRC, encoding="utf-8") as f:
    tree = json.load(f)

color_c = Counter(); bg_c = Counter(); font_c = Counter()
fsize_c = Counter(); pad_c = Counter(); gap_c = Counter(); rad_c = Counter()

def walk(node):
    if not node: return
    st = node.get("styles") or {}
    c = st.get("color"); b = st.get("backgroundColor")
    # 忽略默认/透明，保留语义色
    if c and c not in ("rgb(0, 0, 0)",):
        color_c[c] += 1
    if b and b not in ("rgba(0, 0, 0, 0)",):
        bg_c[b] += 1
    ff = st.get("fontFamily")
    if ff and "Times New Roman" not in ff and "Arial" not in ff:
        font_c[ff] += 1
    fz = st.get("fontSize")
    if fz and fz.endswith("px") and fz != "16px":
        fsize_c[fz] += 1
    if st.get("padding") and st["padding"] != "0px":
        pad_c[st["padding"]] += 1
    if st.get("gap") and st["gap"] != "normal":
        gap_c[st["gap"]] += 1
    if st.get("borderRadius") and st["borderRadius"] != "0px":
        rad_c[st["borderRadius"]] += 1
    for ch in node.get("children", []):
        walk(ch)

walk(tree)

tokens = {
    "colors": [{"value": v, "count": n} for v, n in color_c.most_common(15)],
    "backgrounds": [{"value": v, "count": n} for v, n in bg_c.most_common(15)],
    "fonts": [{"value": v, "count": n} for v, n in font_c.most_common(5)],
    "fontSizes_px": [{"value": v, "count": n} for v, n in fsize_c.most_common(12)],
    "paddings": [{"value": v, "count": n} for v, n in pad_c.most_common(12)],
    "gaps": [{"value": v, "count": n} for v, n in gap_c.most_common(8)],
    "borderRadius": [{"value": v, "count": n} for v, n in rad_c.most_common(8)],
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(tokens, f, ensure_ascii=False, indent=2)

print("=== 提取到的高频设计令牌 ===")
for k, items in tokens.items():
    print(f"\n[{k}]")
    for it in items[:6]:
        print(f"  {it['value']}  x{it['count']}")
