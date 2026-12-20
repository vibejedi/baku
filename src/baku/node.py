"""Naga Node inside Baku: this machine's wallet, its standing on peaqOS, and the DePIN apps.

Naga Node is JavaScript (peaq's SDK is JavaScript only) and lives in `naga-node/`. Baku starts it as a child process
with `naga-node service`, which listens on 127.0.0.1 on a free port and prints its address and token once. Baku's page
never talks to it directly: Baku's server checks its own token, then passes on only the routes listed here. Closing
Baku closes the child's stdin, which locks the wallet and stops it.

Baku never stores a passphrase, a recovery phrase or a private key. They pass through to Naga Node and are not kept.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

# Baku route (after /api/node/) -> Naga Node route. Nothing else is passed on: in particular no route can say which
# program a network starts (`trial set` stays on the command line).
GET_ROUTES = {"": "/api/state", "trial": "/api/trial", "trial/gpu": "/api/trial/gpu"}
POST_ROUTES = {name: "/api/" + name for name in (
    "refresh", "setup", "unlock", "lock", "phrase", "preview", "activate", "clear-pending", "on", "off",
    "trial/start", "trial/stop", "trial/earn")}
SLOW = {"/api/activate", "/api/refresh", "/api/preview", "/api/on", "/api/off", "/api/unlock", "/api/setup"}

REPO_NODE = Path(__file__).resolve().parents[2] / "naga-node"


class Unavailable(RuntimeError):
    """Naga Node is not in this build, or Node.js is missing."""


def command() -> list[str] | None:
    """How to start Naga Node here: the packaged copy first, then the source tree next to Baku."""
    bundle = Path(getattr(sys, "_MEIPASS", "")) / "naga-node"
    if getattr(sys, "frozen", False) and (bundle / "naga-node.mjs").exists():
        exe = bundle / ("node.exe" if sys.platform == "win32" else "node")
        return [str(exe), str(bundle / "naga-node.mjs")]
    node = shutil.which("node")
    script = REPO_NODE / "bin" / "naga-node.js"
    if node and script.exists() and (REPO_NODE / "node_modules").exists():
        return [node, str(script)]
    return None


class Service:
    """One Naga Node child process, started on first use."""

    def __init__(self, cmd: list[str] | None = None):
        self.cmd = cmd
        self.proc: subprocess.Popen | None = None
        self.url = self.token = None
        self.lock = threading.Lock()

    def _start(self) -> None:
        cmd = self.cmd or command()
        if not cmd:
            raise Unavailable("Naga Node is not set up on this PC. In the naga-node folder, run: npm ci")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(cmd + ["service"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, creationflags=flags)
        line: list[bytes] = []
        reader = threading.Thread(target=lambda: line.append(self.proc.stdout.readline()), daemon=True)
        reader.start()
        reader.join(30)
        try:
            info = json.loads(line[0])
            self.url, self.token = info["url"], info["token"]
        except (IndexError, ValueError, KeyError):
            self.stop()
            raise Unavailable("Naga Node did not start. Try again, or run naga-node status in a terminal.")

    def ensure(self) -> None:
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()

    def call(self, method: str, route: str, body: dict | None = None, query: str = "") -> tuple[int, dict]:
        self.ensure()
        headers = {"Content-Type": "application/json"}
        if method == "POST":
            headers["X-Naga-Token"] = self.token
        data = json.dumps(body or {}).encode() if method == "POST" else None
        req = urllib.request.Request(self.url + route + (("?" + query) if query else ""), data=data,
                                     headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=240 if route in SLOW else 30) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                return e.code, {"error": "Naga Node answered " + str(e.code)}
        except (urllib.error.URLError, TimeoutError, OSError):
            return 504, {"error": "Naga Node did not answer in time. Check again in a minute."}

    def stop(self) -> None:
        proc, self.proc = self.proc, None
        if not proc:
            return
        try:
            proc.stdin.close()  # Naga Node locks the wallet and exits
            proc.wait(5)
        except Exception:
            proc.kill()


service = Service()


def handle(method: str, path: str, body: dict | None = None, query: str = "") -> tuple[int, dict]:
    """Pass one request from Baku's page to Naga Node. path is what follows /api/node (e.g. '', '/trial')."""
    key = path.strip("/")
    routes = GET_ROUTES if method == "GET" else POST_ROUTES
    if key not in routes:
        return 404, {"error": "not found"}
    if key == "trial":  # only the electricity price is passed on
        kwh = query.removeprefix("kwh=")
        query = "kwh=" + kwh if kwh.replace(".", "", 1).isdigit() else ""
    else:
        query = ""
    try:
        return service.call(method, routes[key], body, query)
    except Unavailable as e:
        return 503, {"error": str(e), "unavailable": True}

