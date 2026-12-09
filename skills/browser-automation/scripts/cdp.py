#!/usr/bin/env python3
"""Client for cdp_broker.py (file-queue IPC).

Examples:
    python cdp.py -b edge pages
    python cdp.py -b edge --target deepseek eval "document.title"
    python cdp.py -b edge --target deepseek navigate "https://example.com"
    python cdp.py -b edge call Target.getTargets
    python cdp.py -b edge --start pages        # auto-start the broker if needed

Global options go before the subcommand.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid


def default_dir(browser: str) -> str:
    return os.path.join(tempfile.gettempdir(), "cdp-broker", browser)


def daemon_alive(root: str) -> bool:
    ready = os.path.join(root, "ready.json")
    heartbeat = os.path.join(root, "heartbeat")
    try:
        if not os.path.exists(ready) or not os.path.exists(heartbeat):
            return False
        return (time.time() - os.path.getmtime(heartbeat)) < 30
    except OSError:
        return False


def start_daemon(browser: str, root: str) -> bool:
    broker = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cdp_broker.py")
    os.makedirs(root, exist_ok=True)
    log_path = os.path.join(root, "daemon.log")
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    print(f"starting cdp broker for {browser}; approve the browser prompt if it appears...", file=sys.stderr)
    with open(log_path, "ab") as logf:
        subprocess.Popen(
            [sys.executable, broker, "-b", browser, "--dir", root],
            stdin=subprocess.DEVNULL,
            stdout=logf,
            stderr=logf,
            creationflags=flags,
            close_fds=True,
        )
    deadline = time.time() + 150
    while time.time() < deadline:
        if daemon_alive(root):
            return True
        time.sleep(0.2)
    return False


def _atomic_write_json(path: str, obj) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def send_request(root: str, payload: dict, timeout: float) -> dict:
    if not daemon_alive(root):
        raise SystemExit(
            f"cdp broker is not running for {root}\n"
            f"start it with: python {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cdp_broker.py')} -b <browser> --dir {root}\n"
            "or re-run this command with --start"
        )
    request_id = uuid.uuid4().hex
    req_dir = os.path.join(root, "req")
    resp_dir = os.path.join(root, "resp")
    os.makedirs(req_dir, exist_ok=True)
    os.makedirs(resp_dir, exist_ok=True)

    body = dict(payload)
    body["id"] = request_id
    body["timeoutMs"] = max(1000, int((timeout - 2) * 1000))
    _atomic_write_json(os.path.join(req_dir, f"req-{request_id}.json"), body)

    resp_path = os.path.join(resp_dir, f"resp-{request_id}.json")
    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.exists(resp_path):
            for _ in range(50):
                try:
                    with open(resp_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    try:
                        os.remove(resp_path)
                    except OSError:
                        pass
                    return data
                except (OSError, json.JSONDecodeError):
                    time.sleep(0.01)
        if not daemon_alive(root):
            raise SystemExit("cdp broker died while waiting for the response")
        time.sleep(0.05)
    raise SystemExit(f"timeout after {timeout:.0f}s waiting for the broker response")


def print_pages(out: dict) -> None:
    if not out.get("ok"):
        raise SystemExit(json.dumps(out.get("error", out), ensure_ascii=False))
    infos = (out.get("result") or {}).get("targetInfos") or []
    pages = [t for t in infos if t.get("type") in ("page", "tab")]
    if not pages:
        print("no page targets")
        return
    for i, t in enumerate(pages, 1):
        title = (t.get("title") or "").strip()
        url = (t.get("url") or "").strip()
        print(f"{i}. {t.get('targetId')}  {title[:70]}")
        print(f"   {url[:140]}")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="Send commands through the persistent CDP broker")
    parser.add_argument("-b", "--browser", choices=["chrome", "edge"], default="edge")
    parser.add_argument("--dir", default=None, help="IPC directory (default: %%TEMP%%/cdp-broker/<browser>)")
    parser.add_argument("--start", action="store_true", help="start the broker if it is not running")
    parser.add_argument("--timeout", type=float, default=35.0)
    parser.add_argument("--target", default=None, help="page selector (url/title substring or targetId)")
    parser.add_argument("--target-id", dest="target_id", default=None)
    parser.add_argument("--session", dest="session_id", default=None)
    parser.add_argument("--json", action="store_true", help="print the raw broker response")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pages", help="list page targets (Target.getTargets)")
    p_eval = sub.add_parser("eval", help="Runtime.evaluate in a page")
    p_eval.add_argument("expression")
    p_nav = sub.add_parser("navigate", help="Page.navigate in a page")
    p_nav.add_argument("url")
    p_call = sub.add_parser("call", help="send an arbitrary CDP method")
    p_call.add_argument("method")
    p_call.add_argument("--params", default="{}", help="JSON object of params")
    args = parser.parse_args()

    root = args.dir or default_dir(args.browser)
    if args.start and not daemon_alive(root):
        if not start_daemon(args.browser, root):
            raise SystemExit(f"broker failed to start; see {os.path.join(root, 'daemon.log')}")

    page_command = args.cmd in ("eval", "navigate")
    if args.cmd == "call":
        page_command = not args.method.startswith(("Target.", "Browser.", "SystemInfo.", "Schema."))
    common = {}
    if page_command:
        if args.target:
            common["target"] = args.target
        if args.target_id:
            common["targetId"] = args.target_id
        if args.session_id:
            common["sessionId"] = args.session_id

    if args.cmd == "pages":
        payload = {"method": "Target.getTargets", "params": {}}
    elif args.cmd == "eval":
        payload = {
            "method": "Runtime.evaluate",
            "params": {
                "expression": args.expression,
                "returnByValue": True,
                "awaitPromise": True,
            },
        }
    elif args.cmd == "navigate":
        payload = {"method": "Page.navigate", "params": {"url": args.url}}
    elif args.cmd == "call":
        try:
            params = json.loads(args.params)
        except json.JSONDecodeError as e:
            raise SystemExit(f"invalid --params JSON: {e}")
        payload = {"method": args.method, "params": params}
    else:
        raise SystemExit("unknown command")

    payload.update(common)
    out = send_request(root, payload, args.timeout)

    if args.json:
        print(json.dumps(out, ensure_ascii=False))
        return 0

    if not out.get("ok"):
        print(json.dumps(out.get("error", out), ensure_ascii=False))
        return 1

    if args.cmd == "pages":
        print_pages(out)
        return 0

    if args.cmd == "eval":
        result = out.get("result") or {}
        if "exceptionDetails" in result:
            print(json.dumps(result, ensure_ascii=False))
            return 1
        remote = result.get("result") or {}
        if "value" in remote:
            value = remote["value"]
            print(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
        elif remote.get("type") == "undefined":
            print("undefined")
        else:
            print(json.dumps(remote, ensure_ascii=False))
        return 0

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
