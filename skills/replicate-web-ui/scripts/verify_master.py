# -*- coding: utf-8 -*-
"""打开复刻出的原生 HTML 壳子（master），截图并与原页面对比核验
用法：python verify_master.py [master.html路径] [截图输出路径] [关键词,逗号,分隔(可选)]
  关键词不传时只截图，不做文本核对（通用）；传了则逐项打印 OK/MISS。
"""
import os, sys
from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.abspath(__file__))
MASTER = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "master_ui.html")
SHOT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BASE, "master_preview.png")
CHECKS = [k.strip() for k in sys.argv[3].split(",")] if len(sys.argv) > 3 else []
MASTER_URL = "file:///" + MASTER.replace("\\", "/")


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


with sync_playwright() as p:
    chrome = find_chrome()
    if chrome:
        browser = p.chromium.launch(headless=True, executable_path=chrome)
    else:
        browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(MASTER_URL)
    page.wait_for_timeout(800)
    page.screenshot(path=SHOT, full_page=True)
    if CHECKS:
        body_text = page.locator("body").inner_text()
        for k in CHECKS:
            print(("OK " if k in body_text else "MISS "), k)
    else:
        print("(未传关键词，跳过文本核对；只出截图)")
    print("master screenshot saved:", SHOT)
    browser.close()
