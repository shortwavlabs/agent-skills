#!/usr/bin/env python3
"""The fixture's local server: serves the page, relays the page's requests to the shell, and keeps the evidence.

Not run by hand: qualify.py starts it for one run. It listens on 127.0.0.1 only, serves three fixed folders, and
writes only inside the run's folder. It records the SHA-256 of every file it actually served.

  page  -> POST /rpc {op, ...}            blocks until the shell has done it; capture stores a PNG in the run folder
  shell -> GET  /shell/next               the next request, or {"op": "wait"} after a pause
  shell -> POST /shell/result?id=N        the result: JSON, or a PNG for a capture
  page  -> POST /evidence?name=x.json     written to the run folder
  page  -> GET  /plan                     the oracle's plan for this run
"""
from __future__ import annotations

import hashlib
import json
import queue
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
TYPES = {".html": "text/html", ".js": "text/javascript", ".json": "application/json"}


class Run:
    def __init__(self, fixture: Path, three: Path, out: Path, variant: str, plan: dict | None, overlay: Path | None = None):
        self.roots = {"three": three.resolve(), "": fixture.resolve()}
        self.overlay = overlay.resolve() if overlay else None    # an editor under test: its files first, the measuring page never
        self.out, self.variant, self.plan = out, variant, plan
        self.served, self.pending, self.results, self.marks, self.ready = {}, queue.Queue(), {}, [], 0
        self.lock, self.counter, self.done = threading.Lock(), 0, threading.Event()
        out.mkdir(parents=True, exist_ok=True)

    def file(self, path: str):
        if path == "/variant.js":
            return f"export const VARIANT = {json.dumps(self.variant)};\n".encode(), ".js", "variant.js"
        first, _, rest = path.lstrip("/").partition("/")
        root, rel = (self.roots["three"], rest) if first == "three" else (self.roots[""], path.lstrip("/") or "index.html")
        if self.overlay and first != "three" and rel not in ("scenario.js", "index.html") and (self.overlay / rel).is_file():
            root = self.overlay
        target = (root / rel).resolve()
        if root not in target.parents or not target.is_file():
            return None
        return target.read_bytes(), target.suffix, ("three/" + rel if first == "three" else rel)


def handler(run: Run):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, body: bytes, kind="application/json", status=200):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/plan":
                return self.reply(json.dumps(run.plan).encode())
            if url.path == "/shell/next":
                try:
                    return self.reply(json.dumps(run.pending.get(timeout=5)).encode())
                except queue.Empty:
                    return self.reply(json.dumps({"op": "quit" if run.done.is_set() else "wait"}).encode())
            found = run.file(url.path)
            if found is None:
                return self.reply(b"not found", "text/plain", 404)
            body, suffix, name = found
            run.served[name] = hashlib.sha256(body).hexdigest()
            self.reply(body, TYPES.get(suffix, "application/octet-stream"))

        def do_POST(self):
            url, query = urlparse(self.path), parse_qs(urlparse(self.path).query)
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if url.path == "/evidence":
                name = query.get("name", [""])[0]
                if not NAME.match(name) or not name.endswith(".json"):
                    return self.reply(b"bad name", "text/plain", 400)
                (run.out / name).write_bytes(body)
                return self.reply(b"{}")
            if url.path == "/shell/result":
                waiting = run.results.get(int(query["id"][0]))
                if waiting is not None:                             # a request of the harness itself has nobody waiting
                    waiting.put(body)
                return self.reply(b"{}")
            if url.path != "/rpc":
                return self.reply(b"not found", "text/plain", 404)
            request = json.loads(body)
            if request["op"] == "ready":                           # one of several pages says its editor is ready
                with run.lock:
                    run.ready += 1
                return self.reply(b"{}")
            with run.lock:
                run.counter += 1
                request["id"] = run.counter
                run.results[request["id"]] = queue.Queue()
            if request["op"] == "quit":
                run.done.set()
            run.pending.put(request)
            if request["op"] == "quit":
                return self.reply(b"{}")
            try:
                result = run.results[request["id"]].get(timeout=60)
            except queue.Empty:
                return self.reply(b"the shell did not answer", "text/plain", 504)
            if request["op"] == "capture":
                name = request["name"]
                if not NAME.match(name) or not result.startswith(b"\x89PNG"):
                    return self.reply(b"bad capture", "text/plain", 400)
                (run.out / f"{name}.png").write_bytes(result)
                return self.reply(json.dumps({"file": f"{name}.png"}).encode())
            return self.reply(result or b"{}")
    return Handler


def start(run: Run):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(run))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
