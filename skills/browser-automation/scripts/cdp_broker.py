#!/usr/bin/env python3
"""Persistent CDP broker: one browser-level WebSocket, flat sessions, file-queue IPC.

Usage:
    python cdp_broker.py -b edge
    python cdp_broker.py -b chrome --dir C:\\temp\\cdp-chrome

The broker connects once (the browser may show a remote-debugging consent
prompt; approve it once) and keeps the connection open. Commands are picked up
from <dir>/req/*.json and responses are written to <dir>/resp/resp-<id>.json.
Page commands are multiplexed over the single WebSocket with flat sessions
(Target.attachToTarget {flatten: true}).
"""
import argparse
import base64
import json
import os
import queue
import re
import socket
import struct
import sys
import tempfile
import threading
import time
import traceback
from urllib.parse import urlparse

BROWSER_PORT_PATHS = {
    "chrome": ("Google", "Chrome", "User Data"),
    "edge": ("Microsoft", "Edge", "User Data"),
}
BROWSER_LEVEL_PREFIXES = ("Target.", "Browser.", "SystemInfo.", "Schema.")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


class CDPError(Exception):
    pass


class _Pending:
    __slots__ = ("event", "result", "error")

    def __init__(self):
        self.event = threading.Event()
        self.result = None
        self.error = None

    def resolve(self, result, error):
        self.result = result
        self.error = error
        self.event.set()


class CDPConnection:
    """Minimal dependency-free CDP WebSocket client (no Origin header)."""

    def __init__(self, host, port, path, connect_timeout=120.0):
        self.host = host
        self.port = port
        self.path = path
        self.connect_timeout = connect_timeout
        self.sock = None
        self.buf = b""
        self.send_lock = threading.Lock()
        self.pending = {}
        self.pending_lock = threading.Lock()
        self._id = 0
        self._id_lock = threading.Lock()
        self.closed = threading.Event()
        self.on_event = None
        self.recv_thread = None

    # -- handshake ---------------------------------------------------------
    def connect(self):
        sock = socket.create_connection((self.host, self.port), timeout=self.connect_timeout)
        sock.settimeout(self.connect_timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET {self.path} HTTP/1.1\r\nHost: {self.host}:{self.port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(req.encode())
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = sock.recv(4096)
            if not chunk:
                raise CDPError("connection closed during WebSocket handshake")
            data += chunk
        head, _, rest = data.partition(b"\r\n\r\n")
        status = head.split(b"\r\n")[0]
        if b"101" not in status:
            raise CDPError(f"WebSocket handshake failed: {status.decode(errors='replace')}")
        self.sock = sock
        self.buf = rest
        sock.settimeout(1.0)
        self.closed.clear()
        self.recv_thread = threading.Thread(target=self._recv_loop, name="cdp-recv", daemon=True)
        self.recv_thread.start()

    # -- frame I/O ---------------------------------------------------------
    def _send_frame(self, opcode: int, payload: bytes):
        with self.send_lock:
            hdr = bytearray([0x80 | opcode])
            n = len(payload)
            if n < 126:
                hdr.append(0x80 | n)
            elif n < 65536:
                hdr.append(0x80 | 126)
                hdr += struct.pack(">H", n)
            else:
                hdr.append(0x80 | 127)
                hdr += struct.pack(">Q", n)
            mask = os.urandom(4)
            hdr += mask
            masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            self.sock.sendall(bytes(hdr) + masked)

    def send_text(self, text: str):
        self._send_frame(0x1, text.encode("utf-8"))

    def _read_exact(self, n: int) -> bytes:
        while len(self.buf) < n:
            try:
                chunk = self.sock.recv(65536)
            except socket.timeout:
                if self.closed.is_set():
                    raise CDPError("connection closed")
                continue
            except OSError as e:
                raise CDPError(f"socket error: {e}")
            if not chunk:
                raise CDPError("socket closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _recv_loop(self):
        cur_opcode = None
        cur_payload = bytearray()
        try:
            while not self.closed.is_set():
                b1, b2 = self._read_exact(2)
                fin = b1 & 0x80
                opcode = b1 & 0x0F
                masked = b2 & 0x80
                length = b2 & 0x7F
                if length == 126:
                    length = struct.unpack(">H", self._read_exact(2))[0]
                elif length == 127:
                    length = struct.unpack(">Q", self._read_exact(8))[0]
                payload = self._read_exact(length)
                if masked:
                    mask = self._read_exact(4)
                    payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
                if opcode == 0x9:  # ping -> pong
                    self._send_frame(0xA, payload)
                    continue
                if opcode == 0xA:  # pong
                    continue
                if opcode == 0x8:  # close
                    raise CDPError("server closed the WebSocket")
                if opcode == 0x0:  # continuation
                    if cur_opcode is None:
                        continue
                    cur_payload += payload
                    if fin:
                        data = bytes(cur_payload)
                        cur_opcode, cur_payload = None, bytearray()
                        self._dispatch(opcode_override=0x1, data=data)
                    continue
                cur_opcode = opcode
                cur_payload = bytearray(payload)
                if fin:
                    data = bytes(cur_payload)
                    cur_opcode, cur_payload = None, bytearray()
                    self._dispatch(opcode_override=opcode, data=data)
        except CDPError as e:
            self._fail_all(e)
        except Exception as e:  # noqa: BLE001 - keep the broker alive
            self._fail_all(CDPError(str(e)))

    def _dispatch(self, opcode_override, data: bytes):
        if opcode_override != 0x1:
            return
        try:
            msg = json.loads(data.decode("utf-8"))
        except Exception:
            return
        if "id" in msg:
            with self.pending_lock:
                pending = self.pending.pop(msg["id"], None)
            if pending:
                pending.resolve(msg.get("result"), msg.get("error"))
        elif "method" in msg:
            cb = self.on_event
            if cb:
                try:
                    cb(msg)
                except Exception:
                    pass

    def _fail_all(self, exc: Exception):
        if self.closed.is_set():
            return
        self.closed.set()
        with self.pending_lock:
            pending = list(self.pending.values())
            self.pending.clear()
        for p in pending:
            p.resolve(None, {"message": str(exc)})

    # -- commands ----------------------------------------------------------
    def call(self, method: str, params=None, session_id: str = None, timeout: float = 30.0):
        if self.closed.is_set():
            raise CDPError("connection is closed")
        with self._id_lock:
            self._id += 1
            cid = self._id
        pending = _Pending()
        with self.pending_lock:
            self.pending[cid] = pending
        msg = {"id": cid, "method": method, "params": params or {}}
        if session_id:
            msg["sessionId"] = session_id
        try:
            self.send_text(json.dumps(msg, ensure_ascii=False))
        except Exception as e:
            with self.pending_lock:
                self.pending.pop(cid, None)
            raise CDPError(f"send failed: {e}")
        if not pending.event.wait(timeout):
            with self.pending_lock:
                self.pending.pop(cid, None)
            raise CDPError(f"timeout after {timeout:.0f}s waiting for {method}")
        if pending.error:
            err = pending.error
            if isinstance(err, dict):
                raise CDPError(f"{method}: {err.get('message', json.dumps(err))}")
            raise CDPError(f"{method}: {err}")
        return pending.result or {}

    def close(self):
        self.closed.set()
        try:
            self._send_frame(0x8, b"")
        except Exception:
            pass
        try:
            if self.sock:
                self.sock.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            if self.sock:
                self.sock.close()
        except Exception:
            pass


def read_ws_target(browser: str):
    local = os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local"))
    parts = BROWSER_PORT_PATHS[browser]
    port_file = os.path.join(local, *parts, "DevToolsActivePort")
    try:
        with open(port_file, "r", encoding="utf-8") as f:
            port = f.readline().strip()
            path = f.readline().strip()
    except OSError as e:
        raise CDPError(f"cannot read {port_file}: {e}") from e
    if not port or not path:
        raise CDPError(f"DevToolsActivePort is empty: {port_file}")
    return "127.0.0.1", int(port), path


class Broker:
    def __init__(self, browser, root, connect_timeout=120.0,
                 reconnect_attempts=3, reconnect_delay=3.0, workers=4):
        self.browser = browser
        self.root = root
        self.req_dir = os.path.join(root, "req")
        self.resp_dir = os.path.join(root, "resp")
        self.work_dir = os.path.join(root, "work")
        self.events_path = os.path.join(root, "events.jsonl")
        self.ready_path = os.path.join(root, "ready.json")
        self.heartbeat_path = os.path.join(root, "heartbeat")
        for d in (self.req_dir, self.resp_dir, self.work_dir):
            os.makedirs(d, exist_ok=True)
        self.connect_timeout = connect_timeout
        self.reconnect_attempts = reconnect_attempts
        self.reconnect_delay = reconnect_delay
        self.workers = workers
        self.conn = None
        self.sessions = {}
        self.sess_lock = threading.Lock()
        self.event_lock = threading.Lock()
        self.work_q = queue.Queue()
        self.stop = threading.Event()

    # -- ready / heartbeat -------------------------------------------------
    def _atomic_write(self, path, text):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)

    def _write_ready(self):
        data = {
            "pid": os.getpid(),
            "browser": self.browser,
            "ws": f"ws://{self.conn.host}:{self.conn.port}{self.conn.path}",
            "startedAt": time.time(),
        }
        self._atomic_write(self.ready_path, json.dumps(data, ensure_ascii=False))

    def _remove_ready(self):
        try:
            os.remove(self.ready_path)
        except OSError:
            pass

    def _heartbeat_loop(self):
        while not self.stop.is_set():
            try:
                self._atomic_write(self.heartbeat_path, str(time.time()))
            except OSError:
                pass
            time.sleep(5)

    # -- events ------------------------------------------------------------
    def _on_event(self, msg):
        method = msg.get("method")
        params = msg.get("params") or {}
        if method == "Target.detachedFromTarget":
            sid = params.get("sessionId")
            with self.sess_lock:
                for tid, cached in list(self.sessions.items()):
                    if cached == sid:
                        self.sessions.pop(tid, None)
        elif method == "Target.targetDestroyed":
            with self.sess_lock:
                self.sessions.pop(params.get("targetId"), None)
        try:
            record = {
                "ts": time.time(),
                "method": method,
                "sessionId": msg.get("sessionId") or params.get("sessionId"),
                "params": params,
            }
            with self.event_lock:
                with open(self.events_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            pass

    # -- connect / serve ---------------------------------------------------
    def _connect(self):
        host, port, path = read_ws_target(self.browser)
        log(f"connecting to {self.browser} ws://{host}:{port}{path} (approve the browser prompt if shown)")
        conn = CDPConnection(host, port, path, connect_timeout=self.connect_timeout)
        conn.on_event = self._on_event
        conn.connect()
        self.conn = conn
        log("connected")
        try:
            conn.call("Target.setDiscoverTargets", {"discover": True}, timeout=10)
        except CDPError as e:
            log(f"setDiscoverTargets ignored: {e}")
        # Requeue any work left over from a previous run.
        try:
            for name in os.listdir(self.work_dir):
                if name.endswith(".json"):
                    self.work_q.put(os.path.join(self.work_dir, name))
        except OSError:
            pass

    def _scan_requests(self):
        try:
            names = os.listdir(self.req_dir)
        except OSError:
            return
        for name in names:
            if not name.endswith(".json"):
                continue
            src = os.path.join(self.req_dir, name)
            dst = os.path.join(self.work_dir, name)
            try:
                os.replace(src, dst)
            except OSError:
                continue
            self.work_q.put(dst)

    def _serve(self):
        while not self.stop.is_set():
            if self.conn is None or self.conn.closed.is_set():
                return
            self._scan_requests()
            time.sleep(0.05)

    # -- request handling --------------------------------------------------
    def _attach(self, target_id: str) -> str:
        with self.sess_lock:
            cached = self.sessions.get(target_id)
        if cached:
            return cached
        result = self.conn.call(
            "Target.attachToTarget",
            {"targetId": target_id, "flatten": True},
            timeout=15,
        )
        session_id = result.get("sessionId")
        if not session_id:
            raise CDPError("attachToTarget returned no sessionId")
        with self.sess_lock:
            self.sessions[target_id] = session_id
        return session_id

    def _find_target(self, selector: str) -> str:
        targets = self.conn.call("Target.getTargets", {}, timeout=15).get("targetInfos", [])
        pages = [t for t in targets if t.get("type") in ("page", "tab")]
        if re.fullmatch(r"[0-9A-Fa-f]{16,}", selector):
            for t in pages:
                if t.get("targetId", "").lower() == selector.lower():
                    return t["targetId"]
        needle = selector.lower()
        # Prefer URL matches over title matches (a title may mention another page).
        for field in ("url", "title"):
            for t in pages:
                if needle in (t.get(field) or "").lower():
                    return t["targetId"]
        raise CDPError(f"no page target matching {selector!r}")

    def _resolve_session(self, req):
        session_id = req.get("sessionId")
        if session_id:
            return session_id, None
        target_id = req.get("targetId")
        selector = req.get("target")
        method = req.get("method", "")
        if not target_id and selector:
            target_id = self._find_target(selector)
        if target_id:
            return self._attach(target_id), target_id
        if method.startswith(BROWSER_LEVEL_PREFIXES):
            return None, None
        raise CDPError("page command needs --target or --target-id (or pass --session)")

    def _handle(self, path: str):
        request_id = os.path.basename(path)[4:-5] if os.path.basename(path).startswith("req-") else None
        try:
            with open(path, "r", encoding="utf-8") as f:
                req = json.load(f)
            request_id = str(req.get("id") or request_id or "unknown")
            if not re.fullmatch(r"[0-9A-Za-z_-]{1,64}", request_id):
                raise CDPError("invalid request id")
            method = req.get("method")
            if not method:
                raise CDPError("missing method")
            timeout_ms = int(req.get("timeoutMs") or 30000)
            started = time.time()
            session_id, target_id = self._resolve_session(req)
            params = req.get("params") or {}
            result = self.conn.call(
                method, params, session_id=session_id, timeout=timeout_ms / 1000.0
            )
            out = {
                "id": request_id,
                "ok": True,
                "result": result,
                "elapsedMs": int((time.time() - started) * 1000),
            }
            if session_id:
                out["sessionId"] = session_id
            if target_id:
                out["targetId"] = target_id
            if method == "Target.createTarget":
                new_target = result.get("targetId")
                if new_target:
                    out["targetId"] = new_target
                    try:
                        out["sessionId"] = self._attach(new_target)
                    except CDPError:
                        pass
            if method == "Target.closeTarget":
                closed_id = params.get("targetId") or target_id
                with self.sess_lock:
                    self.sessions.pop(closed_id, None)
        except Exception as e:  # noqa: BLE001 - always answer the client
            out = {
                "id": request_id or "unknown",
                "ok": False,
                "error": {"message": str(e)},
                "elapsedMs": 0,
            }
        try:
            resp_path = os.path.join(self.resp_dir, f"resp-{out['id']}.json")
            tmp = resp_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False)
            os.replace(tmp, resp_path)
        except OSError as e:
            log(f"failed to write response: {e}")

    def _worker(self):
        while not self.stop.is_set():
            try:
                path = self.work_q.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self._handle(path)
            except Exception:
                log(traceback.format_exc())
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass

    # -- main loop ---------------------------------------------------------
    def run(self):
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()
        for _ in range(self.workers):
            threading.Thread(target=self._worker, daemon=True).start()

        attempts = 0
        while not self.stop.is_set():
            try:
                self._connect()
                attempts = 0
                self._write_ready()
                self._serve()
                if self.stop.is_set():
                    break
                raise CDPError("connection closed")
            except KeyboardInterrupt:
                break
            except Exception as e:  # noqa: BLE001
                log(f"connection error: {e}")
            finally:
                self._remove_ready()
                conn, self.conn = self.conn, None
                if conn:
                    conn.close()
            attempts += 1
            if attempts > self.reconnect_attempts:
                log("reconnect attempts exhausted; exiting")
                break
            log(f"reconnecting in {self.reconnect_delay:.0f}s ({attempts}/{self.reconnect_attempts})")
            time.sleep(self.reconnect_delay)
        self.stop.set()
        self._remove_ready()
        log("broker stopped")


def main() -> int:
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="Persistent CDP broker")
    parser.add_argument("-b", "--browser", choices=sorted(BROWSER_PORT_PATHS), default="edge")
    parser.add_argument("--dir", default=None, help="IPC directory (default: %%TEMP%%/cdp-broker/<browser>)")
    parser.add_argument("--ws", default=None, help="Optional explicit ws://host:port/devtools/browser/<id>")
    parser.add_argument("--connect-timeout", type=float, default=120.0)
    parser.add_argument("--reconnect-attempts", type=int, default=3)
    parser.add_argument("--reconnect-delay", type=float, default=3.0)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    if args.ws:
        u = urlparse(args.ws)
        if u.scheme != "ws" or not u.hostname or not u.port:
            parser.error("--ws must look like ws://host:port/devtools/browser/<id>")
        os.environ.setdefault("CDP_WS_OVERRIDE", args.ws)

    root = args.dir or os.path.join(tempfile.gettempdir(), "cdp-broker", args.browser)
    broker = Broker(
        args.browser, root,
        connect_timeout=args.connect_timeout,
        reconnect_attempts=args.reconnect_attempts,
        reconnect_delay=args.reconnect_delay,
        workers=args.workers,
    )
    if args.ws:
        # Monkey-patch the port lookup for an explicit endpoint.
        u = urlparse(args.ws)

        def _override(browser):  # noqa: ARG001
            return u.hostname, int(u.port), u.path

        broker._connect = lambda: _connect_override(broker, _override)
    broker.run()
    return 0


def _connect_override(broker: Broker, resolver):
    host, port, path = resolver(broker.browser)
    log(f"connecting to ws://{host}:{port}{path} (approve the browser prompt if shown)")
    conn = CDPConnection(host, port, path, connect_timeout=broker.connect_timeout)
    conn.on_event = broker._on_event
    conn.connect()
    broker.conn = conn
    log("connected")
    try:
        conn.call("Target.setDiscoverTargets", {"discover": True}, timeout=10)
    except CDPError as e:
        log(f"setDiscoverTargets ignored: {e}")
    try:
        for name in os.listdir(broker.work_dir):
            if name.endswith(".json"):
                broker.work_q.put(os.path.join(broker.work_dir, name))
    except OSError:
        pass


if __name__ == "__main__":
    sys.exit(main())
