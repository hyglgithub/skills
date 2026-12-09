# -*- coding: utf-8 -*-
"""
gen_locators.py — 扫页面可交互元素，为每个元素生成「定位档案」存 locators.json。
用途：存储换时间。扫一级按钮时顺手产定位档案，之后任何交互探测/验证直接读档案
校验命中即用，不再重新 dump 定位。

定位符生成优先级（能存 vs 不能存）：
  能存：稳定语义类(ds-前缀/语义词)、role、唯一文本、结构谓词(tag+文本)
  不能存：绝对像素坐标、hash 类名、不稳定的 aria
每个候选定位符必须「当前页面唯一命中」才有效（命中不唯一会误点别的按钮）。

实现要点：collect 用【一次 evaluate】在页面内遍历并生成全部定位档案，
不逐元素往返（逐元素往返慢且易卡，已被实测）。

用法：
  python gen_locators.py scan "<url>" <out.json> [--profile 路径] [--state 状态]
  python gen_locators.py resolve <locators.json> "<id>" [--profile 路径]
"""
import sys, json, os
from playwright.sync_api import sync_playwright

def find_chrome():
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright")
    if not os.path.isdir(base): return None
    vers = sorted(d for d in os.listdir(base) if d.startswith("chromium-"))
    if not vers: return None
    for sub in ("chrome-win64", "chrome-win", "chrome-mac", "chrome-linux"):
        exe = os.path.join(base, vers[-1], sub, "chrome.exe" if os.name == "nt" else "chrome")
        if os.path.exists(exe): return exe
    return None

# 一次 evaluate：遍历可见可交互元素，为每个生成多候选定位符（页面内验证唯一性）
COLLECT_JS = """()=>{
  const SEL='button,a[href],input,textarea,[role=button],[role=menuitem],[aria-haspopup],div[class*="button"],div[class*="option"]';
  const semantic=/^(ds-|ds_|the-|app-)/;
  const word=/header|tool|panel|menu|sidebar|input|button|option|modal|overlay|search|topbar/;
  const nodes=[...document.querySelectorAll(SEL)].filter(e=>{
    if(!(e instanceof Element))return false;
    const r=e.getBoundingClientRect(); return r.width>0&&r.height>0;
  });
  const allText=[...document.querySelectorAll('*')].filter(e=>
    e.childNodes.length===1&&e.childNodes[0].nodeType===3).map(e=>(e.textContent||'').trim());
  const out=[];
  nodes.forEach((el,idx)=>{
    const cls=(el.className&&el.className.toString?el.className.toString():'').split(/\\s+/).filter(Boolean);
    const tag=el.tagName.toLowerCase();
    const role=el.getAttribute('role');
    const text=(el.childNodes.length===1&&el.childNodes[0].nodeType===3)?(el.textContent||'').trim().slice(0,20):'';
    const r=el.getBoundingClientRect();
    const cands=[];
    // P1 稳定语义类（唯一命中才存）
    for(const k of cls){
      if(semantic.test(k)||word.test(k)){
        const sel='.'+k.replace(/[:[\\]]./g,'');
        let cnt=0; try{cnt=document.querySelectorAll(sel).length;}catch(e){cnt=0;}
        if(cnt===1){cands.push({priority:1,type:'class',value:sel});break;}
      }
    }
    // P2 role + 语义类（组合唯一）
    if(role){
      for(const k of cls){
        if(semantic.test(k)||word.test(k)){
          const sel='[role="'+role+'"].'+k.replace(/[:[\\]]./g,'');
          let cnt=0; try{cnt=document.querySelectorAll(sel).length;}catch(e){cnt=0;}
          if(cnt===1){cands.push({priority:2,type:'role+class',value:sel});break;}
        }
      }
    }
    // P3 唯一文本（短 + 全页唯一）
    if(text&&text.length>=2&&text.length<=20){
      if(allText.filter(t=>t===text).length===1){
        cands.push({priority:3,type:'text',value:text});
      }
    }
    // P4 结构谓词 fallback（tag+文本）
    if(text) cands.push({priority:9,type:'structure',value:tag+' 含文本「'+text+'」'});
    // 去重保序
    const seen={},final=[];
    cands.sort((a,b)=>a.priority-b.priority).forEach(x=>{if(!seen[x.value]){seen[x.value]=1;final.push(x);}});
    if(!final.length)return;
    out.push({id:'el'+idx,text:text,rect:[Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)],locators:final});
  });
  return out;
}"""

RESOLVE_JS = """(entry)=>{
  for(const l of entry.locators){
    if(l.type==='class'||l.type==='role+class'){
      const e=document.querySelector(l.value);
      if(e&&e.getBoundingClientRect().width>0)return {hit:true,type:l.type,value:l.value};
    }
    if(l.type==='text'){
      const m=[...document.querySelectorAll('*')].filter(e=>e.childNodes.length===1&&e.childNodes[0].nodeType===3&&(e.textContent||'').trim()===l.value);
      if(m.length)return {hit:true,type:l.type,value:l.value};
    }
  }
  return {hit:false};
}"""

def collect(page):
    return page.evaluate(COLLECT_JS)

def resolve(page, entry):
    return page.evaluate(RESOLVE_JS, entry)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "scan"
    chrome = find_chrome()
    if cmd == "scan":
        url = sys.argv[2]
        out = sys.argv[3] if len(sys.argv) > 3 else "locators.json"
        profile = None; state = ""
        i = 4
        while i < len(sys.argv):
            if sys.argv[i] == "--profile" and i+1 < len(sys.argv): profile = sys.argv[i+1]; i += 2
            elif sys.argv[i] == "--state" and i+1 < len(sys.argv): state = sys.argv[i+1]; i += 2
            else: i += 1
        with sync_playwright() as p:
            if profile:
                ctx = p.chromium.launch_persistent_context(profile, headless=True, executable_path=chrome)
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            else:
                ctx = p.chromium.launch(headless=True, executable_path=chrome)
                pg = ctx.new_page(viewport={"width":1707,"height":960})
            pg.goto(url, wait_until="domcontentloaded", timeout=60000); pg.wait_for_timeout(4000)
            entries = collect(pg) or []
            ctx.close()
        json.dump({"url": url, "state": state, "count": len(entries), "entries": entries},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"locators written: {out} ({len(entries)} elements)")
    elif cmd == "resolve":
        loc = json.load(open(sys.argv[2], encoding="utf-8"))
        target = sys.argv[3]
        profile = None
        if "--profile" in sys.argv: profile = sys.argv[sys.argv.index("--profile")+1]
        with sync_playwright() as p:
            if profile:
                ctx = p.chromium.launch_persistent_context(profile, headless=True, executable_path=chrome)
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            else:
                ctx = p.chromium.launch(headless=True, executable_path=chrome)
                pg = ctx.new_page(viewport={"width":1707,"height":960})
            pg.goto(loc["url"], wait_until="domcontentloaded", timeout=60000); pg.wait_for_timeout(4000)
            for e in loc["entries"]:
                if e["id"] == target:
                    r = resolve(pg, e)
                    print("target:", target, "text:", e["text"], "->",
                          ("HIT via " + r["type"] + "=" + r["value"]) if r["hit"] else "MISS")
            ctx.close()
