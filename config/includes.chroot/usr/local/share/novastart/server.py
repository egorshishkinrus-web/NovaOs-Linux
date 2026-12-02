#!/usr/bin/env python3
"""Локальный сервер Nova OS: запускает программы из apps.json и хранит данные «Досок».
Слушает только 127.0.0.1."""
import json, os, re, subprocess, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("NOVA_PORT", "8765"))
DRY = os.environ.get("NOVA_DRYRUN") == "1"
DATA_DIR = os.environ.get("NOVA_DATA") or os.path.expanduser("~/NovaData")
TITLE = "Nova Launchpad"

with open(os.path.join(HERE, "apps.json"), encoding="utf-8") as f:
    APPS = json.load(f)
TILES = {t["id"]: t for t in APPS["apps"]}
ACTIONS = {"poweroff": ["systemctl", "poweroff"], "reboot": ["systemctl", "reboot"],
           "logout": ["xfce4-session-logout", "--logout"]}
STATIC = {"/": ("index.html", "text/html; charset=utf-8"), "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/boards.html": ("boards.html", "text/html; charset=utf-8"), "/apps.json": ("apps.json", "application/json; charset=utf-8")}
NAME_RE = re.compile(r"^/api/data/([a-z0-9_-]{1,40})$")


def run(cmd):
    if DRY:
        print("RUN", cmd, flush=True)
        return
    subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def hide_launchpad():
    run(["xdotool", "search", "--name", TITLE, "windowminimize"])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def host_ok(self):
        return self.headers.get("Host") in ("127.0.0.1:%d" % PORT, "localhost:%d" % PORT)

    def post_ok(self):
        origin = self.headers.get("Origin")
        return self.host_ok() and origin in (None, "http://127.0.0.1:%d" % PORT, "http://localhost:%d" % PORT) \
            and self.headers.get("X-Nova") == "1"

    def do_GET(self):
        if not self.host_ok():
            return self.send(403, b"forbidden")
        if self.path in STATIC:
            name, ctype = STATIC[self.path]
            with open(os.path.join(HERE, name), "rb") as f:
                return self.send(200, f.read(), ctype)
        m = NAME_RE.match(self.path)
        if m:
            p = os.path.join(DATA_DIR, m.group(1) + ".json")
            if os.path.exists(p):
                with open(p, "rb") as f:
                    return self.send(200, f.read(), "application/json; charset=utf-8")
            return self.send(200, b"null", "application/json")
        self.send(404, b"not found")

    def do_POST(self):
        if not self.post_ok():
            return self.send(403, b"forbidden")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(min(n, 1_000_000))
        except ValueError:
            return self.send(400, b"bad request")
        m = NAME_RE.match(self.path)
        if m:
            try:
                json.loads(raw)
            except ValueError:
                return self.send(400, b"bad json")
            os.makedirs(DATA_DIR, exist_ok=True)
            tmp = os.path.join(DATA_DIR, m.group(1) + ".json.tmp")
            with open(tmp, "wb") as f:
                f.write(raw)
            os.replace(tmp, os.path.join(DATA_DIR, m.group(1) + ".json"))
            return self.send(200, b"saved")
        if self.path != "/api":
            return self.send(404, b"not found")
        try:
            tid = json.loads(raw or b"{}").get("id")
        except ValueError:
            return self.send(400, b"bad request")
        if tid == "hide":
            hide_launchpad()
        elif tid in ACTIONS:
            run(ACTIONS[tid])
        elif tid in TILES and isinstance(TILES[tid].get("cmd"), list):
            run(TILES[tid]["cmd"])
            threading.Timer(0.9, hide_launchpad).start()
        else:
            return self.send(404, b"unknown")
        self.send(200, b"ok")


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
