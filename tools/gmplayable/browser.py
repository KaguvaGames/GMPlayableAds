"""A headless Chrome or Edge that can reach nothing but this program, driven through its DevTools socket. Standard library only."""
import base64
import glob
import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PLACES = {
    "chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
               "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser"],
    "edge": [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "microsoft-edge", "microsoft-edge-stable"],
}


def open_browser(path):
    """A browser with WebGL: on computers without a usable graphics card (servers, SSH) it draws in software."""
    b = Browser(path)
    t = b.page()
    works = t.eval("!!document.createElement('canvas').getContext('webgl')")
    t.close()
    if works:
        return b
    b.close()
    return Browser(path, software=True)


def find_browser(name=""):
    if name and name not in PLACES:
        if os.path.isfile(name):
            return name
        raise SystemExit("playable: no browser at " + name)
    for k in ([name] if name else ["chrome", "edge"]):
        for p in PLACES[k]:
            f = p if os.path.isfile(p) else shutil.which(p)
            if f:
                return f
    raise SystemExit("playable: no Chrome or Edge found; give one with --browser")


class Socket:
    """The little of RFC 6455 that DevTools needs."""

    def __init__(self, url):
        host, path = url[5:].split("/", 1)
        name, port = host.split(":")
        self.s = socket.create_connection((name, int(port)), 60)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(("GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, host, key)).encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            self.buf += self.s.recv(4096)
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head:
            raise OSError("the browser refused the connection")
        self.s.settimeout(None)
        self.lock = threading.Lock()

    def send(self, text, op=1):
        d = text if isinstance(text, bytes) else text.encode("utf-8")
        n, mask = len(d), os.urandom(4)
        head = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n))
        keys = (mask * (n // 4 + 1))[:n]
        body = (int.from_bytes(d, "big") ^ int.from_bytes(keys, "big")).to_bytes(n, "big") if n else b""
        with self.lock:
            self.s.sendall(head + mask + body)

    def take(self, n):
        while len(self.buf) < n:
            got = self.s.recv(1 << 16)
            if not got:
                raise EOFError
            self.buf += got
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def receive(self):
        parts = []
        while True:
            a, b = self.take(2)
            n = b & 127
            if n == 126:
                n = struct.unpack(">H", self.take(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self.take(8))[0]
            body, op = self.take(n), a & 15
            if op == 8:
                raise EOFError
            if op == 9:
                self.send(body, 10)
            elif op in (0, 1, 2):
                parts.append(body)
                if a & 0x80:
                    return b"".join(parts).decode("utf-8", "replace")


class Server:
    """Serves the files of one ad on 127.0.0.1 and remembers what else was asked for."""

    def __init__(self, files):
        self.files, self.log = files, []
        me = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                p = self.path.split("?")[0].lstrip("/")
                body = me.files.get(p)
                if p != "favicon.ico":
                    me.log.append((p, body is not None))
                kind = "text/html; charset=utf-8" if p.endswith(".html") else "text/javascript" if p.endswith(".js") else "application/octet-stream"
                self.send_response(200 if body is not None else 404)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body or b"")))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body or b"")

            def do_HEAD(self):
                self.send_response(200 if self.path.split("?")[0].lstrip("/") in me.files else 404)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_POST(self):
                me.log.append(("POST " + self.path, False))
                self.send_error(404)

            def log_message(self, *a):
                pass
        class Quiet(ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, request, client_address):      # the browser hung up: nothing to tell
                pass
        self.http = Quiet(("127.0.0.1", 0), Handler)
        self.port = self.http.server_address[1]
        self.url = "http://127.0.0.1:%d/" % self.port
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()


class Browser:
    def __init__(self, path, webgl=True, software=False):
        self.software = software
        self.profile = tempfile.mkdtemp(prefix="gmplayable_browser")
        flags = ["--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + self.profile, "--no-first-run", "--no-default-browser-check", "--disable-sync",
                 "--disable-extensions", "--disable-component-update", "--disable-background-networking", "--disable-default-apps", "--mute-audio",
                 "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", "--autoplay-policy=no-user-gesture-required", "--allow-file-access-from-files=false",
                 "--disable-features=IsolateSandboxedIframes,IsolateOrigins,site-per-process,Translate", "--disable-site-isolation-trials",
                 "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--window-size=1000,1000"]
        flags += ["--enable-unsafe-swiftshader"] + (["--use-gl=angle", "--use-angle=swiftshader"] if software else []) if webgl else ["--disable-gpu", "--disable-software-rasterizer", "--disable-3d-apis"]
        if sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0:
            flags.append("--no-sandbox")
        kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        self.p = subprocess.Popen([path] + flags + ["about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
        port_file, port = os.path.join(self.profile, "DevToolsActivePort"), None
        for _ in range(300):
            time.sleep(0.1)
            try:
                with open(port_file) as f:
                    port = int(f.readline())
                break
            except (OSError, ValueError):
                pass
        if port is None:
            self.close()
            raise SystemExit("playable: the browser didn't start")
        self.base, self.port = "http://127.0.0.1:%d" % port, port
        with urllib.request.urlopen(self.base + "/json/version", timeout=60) as r:
            info = json.loads(r.read())
        self.version, self.main = info["Browser"], info["webSocketDebuggerUrl"]

    def page(self):
        q = urllib.request.Request(self.base + "/json/new?about:blank", method="PUT")
        with urllib.request.urlopen(q, timeout=60) as r:
            return Tab(self, json.loads(r.read()))

    def close(self):
        try:
            s = Socket(self.main)
            s.send('{"id":1,"method":"Browser.close"}')
            self.p.wait(6)
        except Exception:
            pass
        if self.p.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(self.p.pid), "/T", "/F"], capture_output=True)
            else:
                try:
                    os.killpg(self.p.pid, signal.SIGKILL)
                except OSError:
                    pass
        for _ in range(10):
            shutil.rmtree(self.profile, ignore_errors=True)
            if not os.path.exists(self.profile):
                break
            time.sleep(0.3)


class Tab:
    def __init__(self, browser, info):
        self.browser, self.target = browser, info["id"]
        self.ws = Socket(info["webSocketDebuggerUrl"])
        self.n, self.wait, self.contexts = 0, {}, {}
        self.console, self.errors, self.requests, self.stubs = [], [], [], {}
        self.dead = False
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            while True:
                m = json.loads(self.ws.receive())
                if "id" in m:
                    slot = self.wait.pop(m["id"], None)
                    if slot:
                        slot[1] = m
                        slot[0].set()
                else:
                    self._event(m["method"], m.get("params", {}))
        except Exception:
            self.dead = True
            for slot in list(self.wait.values()):
                slot[0].set()

    def _event(self, name, p):
        if name == "Runtime.consoleAPICalled":
            line = " ".join(str(a.get("value", a.get("description", a.get("unserializableValue", "")))) for a in p["args"])
            self.console.append((p["type"], line))
            if p["type"] in ("error", "assert"):
                self.errors.append(line)
        elif name == "Runtime.exceptionThrown":
            d = p["exceptionDetails"]
            self.errors.append("exception: " + str(d.get("exception", {}).get("description") or d.get("text")))
        elif name == "Log.entryAdded":
            e = p["entry"]
            self.console.append(("browser " + e["level"], e["text"] + " " + e.get("url", "")))
            if e["level"] == "error" and "favicon.ico" not in e.get("url", ""):
                self.errors.append(e["text"] + " " + e.get("url", ""))
        elif name == "Network.requestWillBeSent":
            u = p["request"]["url"]
            if not u.startswith(("data:", "blob:", "about:")):
                self.requests.append(u)
        elif name == "Network.webSocketCreated":
            self.requests.append(p["url"])
        elif name == "Runtime.executionContextCreated":
            c = p["context"]
            if c.get("auxData", {}).get("isDefault"):
                self.contexts[c["id"]] = c["auxData"].get("frameId")
        elif name == "Runtime.executionContextDestroyed":
            self.contexts.pop(p.get("executionContextId"), None)
        elif name == "Runtime.executionContextsCleared":
            self.contexts.clear()
        elif name == "Page.javascriptDialogOpening":
            self.errors.append("the page opened a dialog: " + p.get("message", ""))
            self.post("Page.handleJavaScriptDialog", accept=True)
        elif name == "Fetch.requestPaused":
            body = self.stubs.get(p["request"]["url"], "")
            self.post("Fetch.fulfillRequest", requestId=p["requestId"], responseCode=200, responseHeaders=[{"name": "Content-Type", "value": "text/javascript"}], body=base64.b64encode(body.encode()).decode())

    def post(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        return self.n

    def send(self, method, **params):
        slot = [threading.Event(), None]
        self.n += 1
        n = self.n
        self.wait[n] = slot
        self.ws.send(json.dumps({"id": n, "method": method, "params": params}))
        if not slot[0].wait(40) or slot[1] is None:
            raise RuntimeError("the browser stopped answering (%s)" % method)
        if "error" in slot[1]:
            raise RuntimeError("%s: %s" % (method, slot[1]["error"].get("message")))
        return slot[1].get("result", {})

    def eval(self, code, inner=False):
        extra = {}
        if inner:                      # the ad is in a frame of the page
            own = [c for c, f in list(self.contexts.items()) if f != self.target]
            if not own:
                return None
            extra["contextId"] = own[-1]
        r = self.send("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True, **extra)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise RuntimeError("in the page: " + str(d.get("exception", {}).get("description") or d.get("text")))
        return r.get("result", {}).get("value")

    def shot(self):
        return base64.b64decode(self.send("Page.captureScreenshot", format="png")["data"])

    def close(self):
        try:
            self.send("Page.close")
        except Exception:
            pass
