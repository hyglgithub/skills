---
name: browser-automation
description: "Browser automation on this machine, playwright-cli first. Probe for a running, attachable Chrome/Edge first (DevToolsActivePort + live port) and attach to use the user's login state — opening a new browser is the fallback. Supports human+agent baton-passing: pause and hand back for logins, CAPTCHAs, SMS/QR verification or payments. MCP and the CDP broker are optional. Use for navigating, clicking, forms, JS, screenshots, scraping, testing, debugging; 浏览器自动化、控制 Chrome/Edge、网页截图、抓取页面."
---

# Browser Automation

`playwright-cli` first; MCP / CDP broker only when already set up or for raw CDP. Helpers live in `scripts/`.

## 1. Pick the browser — probe first, never open blindly

The user runs **Chrome and Edge** on Windows. Before opening anything, check for a live, attachable browser: it carries the user's logins, and guest vs. logged-in sessions often return different content (search results, feeds).

```bash
bash ~/.claude/skills/browser-automation/scripts/probe_browsers.sh
#   edge    LIVE   ws://127.0.0.1:9222/devtools/browser/<uuid>
#   chrome  stale  port 53532 not listening (ignore)
```

Manually: `DevToolsActivePort` lives in `%LOCALAPPDATA%\Google\Chrome\User Data\` and `%LOCALAPPDATA%\Microsoft\Edge\User Data\` — line 1 = port, line 2 = `/devtools/browser/<uuid>`. The file can be stale; confirm the port is LISTENING (`netstat -ano | grep -E ':<port>\s'`).

- File + port live → attach (Route A). Default and most flexible.
- File but dead port → stale; not attachable.
- Both live and the task touches account state → ask which browser.
- Nothing attachable, or the user wants a clean browser → Route B (say why).

## 2. Route A — attach to the user's browser (default)

```bash
playwright-cli -s=live attach --cdp=ws://127.0.0.1:<port>/devtools/browser/<uuid>
playwright-cli -s=live tab-list
playwright-cli -s=live eval "document.title"
playwright-cli -s=live detach        # leaves the browser running
```

- Attach needs the explicit `ws://` endpoint; `--cdp=chrome` / `http://...` rely on `/json/*`, which is disabled here.
- Keep one connection for the whole task; `detach` (not `close`) at the end.
- Announce which browser you're driving. Do your own work in **new background tabs**; never navigate or close the user's own tabs.
- If a consent dialog appears, the user clicks **允许** — never automate it.

### Human + agent baton-passing (default for account tasks)

The user and agent share one browser and take turns — a relay, not fire-and-forget.

1. **User leg** — human-only steps: login, QR scan, CAPTCHA, SMS/2FA, payment, consent.
2. **Hand-off to you** — take over the same tabs, re-read state first (`tab-list` + fresh snapshot); refs from before the hand-off are invalid.
3. **Your leg** — work autonomously; the user stays hands-off meanwhile.
4. **Hand back on a blocker** — login wall, CAPTCHA, verification, payment, unexpected permission dialog: stop (no loop-retry), say exactly what the user must do, then re-verify state and resume after they finish.
5. **Hand back when done** — report status and what's left for the user.

If unsure whether the user finished, ask — don't guess.

## 3. Route B — agent-owned browser (fallback only)

```bash
playwright-cli -s=agent open https://example.com --browser=chrome --headed --profile="$HOME/.pw/main"
```

- `--profile` persists cookies/logins (must not be open in another browser). A separate profile has separate cookies — may render guest state.
- `--headed` for QR login; `--persistent` = default profile; omit both for in-memory.

## 4. playwright-cli essentials

```bash
snapshot                       # refs e1, e2...
click e5
fill e7 "text" --submit
press Enter
tab-new https://... ; tab-list ; tab-select N
eval "document.title"
screenshot --filename=page.png
```

- `-s=<name>` selects a session; `playwright-cli list` shows sessions; `detach` (user browser) or `close` (agent-owned) ends it.
- Storage/network: `cookie-*`, `localstorage-*`, `state-save/load`, `route`, `console`, `requests`, `tracing-start/stop`, `video-start/stop`, `show --annotate`.

## 5. Python / Node Playwright (tests, engineering)

```python
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(os.path.expanduser("~/.pw/main"), channel="chrome", headless=False)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://example.com")
    ctx.close()
```

- Existing browser: `p.chromium.connect_over_cdp(ws_url)`; never `browser.close()` the user's browser.
- Playwright 1.64 + pytest 9.1 installed (no `pytest-playwright` plugin). Node: use the project's `playwright-core` / `@playwright/test` if present; don't add deps unasked. Reusable tests go in the project repo, not here.

## 6. Safety

- Probe before opening (section 1); never spawn a browser behind the user's back.
- Never automate consent, CAPTCHA, or login verification — human-only (section 2).
- One connection per task; close test tabs; don't kill or reconfigure other services unless asked.

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| attach hangs | Consent dialog — user clicks 允许, retry |
| handshake 403 | `Origin` header sent — send none |
| `/json/*` 404 | Disabled by design — use the ws:// endpoint |
| attach refused, port dead | Stale DevToolsActivePort — treat as not attachable |
| login / CAPTCHA / SMS blocks | Human-only — pause, tell user, re-read state after |
| page changed under you | User used the tab — re-read snapshot before acting |
| MCP times out / Edge MCP missing | Use `playwright-cli attach`; restart Claude Code |
| broker fails | Not running — start it (appendix) |

## Appendix — optional MCP / CDP broker

- MCP: `mcp__chrome-devtools__*` / `mcp__chrome-devtools-edge__*` (Edge wrapper: `scripts/edge-devtools-mcp.py`). Use when already connected: `list_pages` → `take_snapshot` → click/fill by `uid` → `evaluate_script`; also Lighthouse/perf/emulation/memory.
- Broker (raw CDP): `python ~/.claude/skills/browser-automation/scripts/cdp_broker.py -b edge`, then `python ~/.claude/skills/browser-automation/scripts/cdp.py -b edge pages` or `.../cdp.py -b edge --target <host> eval "document.title"`. One broker per browser; stop via `taskkill //PID <pid> //F`.
