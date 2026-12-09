#!/usr/bin/env python
"""Launch chrome-devtools-mcp against the currently running Microsoft Edge.

Edge's legacy /json/version endpoint returns 404 on current builds, so the MCP
server cannot use --browserUrl. Instead we read the browser's DevToolsActivePort
file (port + browser WebSocket path) and pass --wsEndpoint. This also survives
Edge restarts, which change the browser UUID.
"""
import os
import subprocess
import sys


def main() -> int:
    local = os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local"))
    port_file = os.path.join(local, "Microsoft", "Edge", "User Data", "DevToolsActivePort")
    try:
        with open(port_file, "r", encoding="utf-8") as f:
            port = f.readline().strip()
            path = f.readline().strip()
    except OSError as e:
        print(f"Edge DevToolsActivePort not found ({port_file}): {e}", file=sys.stderr)
        print("Start Edge and enable remote debugging (edge://inspect/#remote-debugging).", file=sys.stderr)
        return 1

    if not port or not path:
        print(f"Edge DevToolsActivePort is empty: {port_file}", file=sys.stderr)
        return 1

    ws_url = f"ws://127.0.0.1:{port}{path}"
    cmd = ["cmd", "/c", "npx", "-y", "chrome-devtools-mcp@latest", "--wsEndpoint", ws_url]
    return subprocess.call(cmd)


if __name__ == "__main__":
    sys.exit(main())
