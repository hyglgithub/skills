# -*- coding: utf-8 -*-
"""
通用采集脚本：抓取任意网页的
「渲染后 DOM + computed 样式 + 页面 CSS + 交互元素 + 整页截图 + 图片资源」
用法：
    python extract.py <url> [输出目录，默认 output]
说明：图片会下载到 <输出目录>/assets/，并记录 assets_map.json（url -> 本地相对路径），
      build_master.py 据此改写 <img src>，使基准离线打开图片正常。
"""
import json, os, sys, urllib.parse
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"
OUT = sys.argv[2] if len(sys.argv) > 2 else "output"
os.makedirs(OUT, exist_ok=True)

def find_chrome():
    """自动定位 %LOCALAPPDATA%/ms-playwright/ 下最新的 chromium 内核（免重新下载）"""
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright")
    if not os.path.isdir(base):
        return None
    vers = sorted(d for d in os.listdir(base) if d.startswith("chromium-"))
    if not vers:
        return None
    for sub in ("chrome-win64", "chrome-win", "chrome-mac", "chrome-linux"):
        exe = os.path.join(base, vers[-1], sub, "chrome.exe" if os.name == "nt" else "chrome")
        if os.path.exists(exe):
            return exe
    return None

CHROME_EXE = find_chrome()

DOM_WALK_JS = """() => {
  const walk = (el, depth=0) => {
    if (depth > 15 || !el.tagName) return null;
    const cs = window.getComputedStyle(el);
    const isTextOnly = el.childNodes.length===1 && el.childNodes[0].nodeType===3;
    return {
      tag: el.tagName.toLowerCase(),
      id: el.id || undefined,
      classes: el.classList ? [...el.classList].slice(0,8) : undefined,
      styles: {
        display:cs.display, position:cs.position, width:cs.width, height:cs.height,
        padding:cs.padding, margin:cs.margin, fontSize:cs.fontSize, fontFamily:cs.fontFamily,
        fontWeight:cs.fontWeight, lineHeight:cs.lineHeight, color:cs.color,
        backgroundColor:cs.backgroundColor, border:cs.border, borderRadius:cs.borderRadius,
        flexDirection:cs.flexDirection, justifyContent:cs.justifyContent,
        alignItems:cs.alignItems, gap:cs.gap, gridTemplateColumns:cs.gridTemplateColumns
      },
      text: isTextOnly ? (el.textContent||'').trim().slice(0,100) : undefined,
      children: [...el.children].map(c=>walk(c, depth+1)).filter(Boolean)
    };
  };
  return walk(document.body);
}"""

CSS_TEXT_JS = """() => {
  const res=[];
  for(const sheet of document.styleSheets){
    try{ res.push(Array.from(sheet.cssRules).map(r=>r.cssText).join('\\n')); }
    catch(e){ res.push('/* cross-origin sheet skipped */'); }
  }
  return res.join('\\n');
}"""

INTERACTIVE_JS = """() => {
  const res=[];
  document.querySelectorAll('button,a[href],input,select,textarea,[role="button"],[aria-haspopup],details,dialog').forEach(el=>{
    res.push({tag:el.tagName.toLowerCase(), type:el.type||el.getAttribute('role')||'interactive',
      text:(el.textContent||'').trim().slice(0,80), href:el.href||undefined,
      name:el.getAttribute('name')||el.getAttribute('placeholder')||undefined,
      isVisible:el.offsetParent!==null});
  });
  return res;
}"""

def count_nodes(node):
    if not node: return 0
    return 1 + sum(count_nodes(c) for c in node.get("children", []))

# ---- 图片资源抓包 ----
ASSETS_DIR = os.path.join(OUT, "assets")
os.makedirs(ASSETS_DIR, exist_ok=True)
assets_map = {"base_url": None, "files": {}}

with sync_playwright() as p:
    if CHROME_EXE:
        browser = p.chromium.launch(headless=True, executable_path=CHROME_EXE)
    else:
        browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width":1280,"height":900})
    page.set_default_timeout(30000)

    def on_response(resp):
        try:
            ct = resp.headers.get("content-type", "")
            if resp.status == 200 and ct.startswith("image/"):
                url = resp.url
                path = urllib.parse.urlparse(url).path.lstrip("/")
                safe = path.replace("..", "_")          # 防路径穿越
                if not safe:
                    return
                local = os.path.join(ASSETS_DIR, safe)
                os.makedirs(os.path.dirname(local), exist_ok=True)
                with open(local, "wb") as f:
                    f.write(resp.body())
                assets_map["files"][url] = safe
        except Exception:
            pass
    page.on("response", on_response)

    resp = page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    assets_map["base_url"] = resp.url if resp else URL
    page.wait_for_timeout(3000)                 # 等 JS 渲染
    # 滚动到底触发懒加载（图片随滚动加载）
    try:
        page.evaluate("async()=>{ for(let y=0;y<document.body.scrollHeight;y+=600){ window.scrollTo(0,y); await new Promise(r=>setTimeout(r,80)); } window.scrollTo(0,0); }")
    except Exception:
        pass
    page.wait_for_timeout(1500)                 # 等图片响应收尾

    with open(os.path.join(OUT,"rendered_dom.html"),"w",encoding="utf-8") as f:
        f.write(page.content())
    with open(os.path.join(OUT,"dom_tree.json"),"w",encoding="utf-8") as f:
        json.dump(page.evaluate(DOM_WALK_JS), f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT,"page_css.css"),"w",encoding="utf-8") as f:
        f.write(page.evaluate(CSS_TEXT_JS))
    with open(os.path.join(OUT,"interactive.json"),"w",encoding="utf-8") as f:
        json.dump(page.evaluate(INTERACTIVE_JS), f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT,"assets_map.json"),"w",encoding="utf-8") as f:
        json.dump(assets_map, f, ensure_ascii=False, indent=2)
    try:
        page.screenshot(path=os.path.join(OUT,"fullpage.png"), full_page=True)
    except Exception:
        pass

    print("URL      :", resp.url if resp else URL)
    print("title    :", page.title())
    print("output   :", os.path.abspath(OUT))
    print("images   :", len(assets_map["files"]), "个已下载到", ASSETS_DIR)
    print("HTML bytes:", os.path.getsize(os.path.join(OUT,"rendered_dom.html")))
    browser.close()
