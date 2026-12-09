#!/usr/bin/env bash
# Probe for attachable Chrome/Edge (CDP) on this machine.
# Prints one line per browser: name, LIVE|stale|none, ws:// endpoint (if live).
for entry in "chrome|$LOCALAPPDATA/Google/Chrome/User Data" "edge|$LOCALAPPDATA/Microsoft/Edge/User Data"; do
  name=${entry%%|*}; dir=${entry#*|}
  f="$dir/DevToolsActivePort"
  if [ ! -f "$f" ]; then
    echo "$name  none   no DevToolsActivePort"
    continue
  fi
  port=$(sed -n '1p' "$f" | tr -d '[:space:]')
  ws=$(sed -n '2p' "$f" | tr -d '[:space:]')
  if netstat -ano 2>/dev/null | grep -qE "127\.0\.0\.1:$port[[:space:]].*LISTENING"; then
    echo "$name  LIVE   ws://127.0.0.1:$port$ws"
  else
    echo "$name  stale  port $port not listening (ignore)"
  fi
done
