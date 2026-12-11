#!/usr/bin/env python3
"""Phantom Pack -- Ticket #021 service.

GET  /                 landing page
GET  /download         the stripped artifact
GET  /health           build/service JSON
POST /submit           answer=<phrase> -> flag on success
"""
import json
import os
import subprocess
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ARTIFACT = Path("/app/artifact")
FLAG_KEYS = ("FLAG", "ADWA_FLAG", "CHALLENGE_FLAG")
FLAG_FILES = (Path("/flag"), Path("/flag.txt"), Path("/app/flag.txt"))
PLACEHOLDER = "AdwaCTF{local_test_flag_phantom_pack}"
MAX_BODY = 4096
MAX_ANSWER = 128
TIMEOUT = 5
PORT = int(os.environ.get("PORT", "8093"))
BUILD = "2026.10.5"
SLUG = "phantom-pack"
SEM = threading.BoundedSemaphore(8)


def get_flag():
    for key in FLAG_KEYS:
        value = os.environ.get(key)
        if value and value.strip():
            return value.strip()
    candidates = []
    flag_path = os.environ.get("FLAG_PATH")
    if flag_path:
        candidates.append(Path(flag_path))
    candidates.extend(FLAG_FILES)
    for path in candidates:
        try:
            value = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if value:
            return value
    return PLACEHOLDER


def child_env():
    env = {k: v for k, v in os.environ.items()
           if k not in FLAG_KEYS and k != "FLAG_PATH"}
    env["PATH"] = "/usr/bin:/bin"
    return env


class Handler(BaseHTTPRequestHandler):
    server_version = "nightfall-rev/1.0"

    def _send(self, code, body, ctype="application/json", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/":
            self._send(200, f"""<!doctype html>
<h1>nightfall / {SLUG}</h1>
<p>Artifact: <a href="/download">/download</a></p>
<p>Submit: <code>POST /submit</code> with <code>answer=&lt;phrase&gt;</code>.</p>
<p>The artifact is a stripped static ELF. Recover the 20-character unlock phrase.</p>
""", "text/html; charset=utf-8")
        elif path == "/download":
            try:
                data = ARTIFACT.read_bytes()
            except OSError:
                self._send(404, {"error": "artifact missing"})
                return
            self._send(200, data, "application/octet-stream", {
                "Content-Disposition": 'attachment; filename="phantom-pack"',
            })
        elif path == "/health":
            self._send(200, {"build": BUILD, "service": SLUG, "port": PORT})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path != "/submit":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send(400, {"error": "bad length"})
            return
        if length <= 0 or length > MAX_BODY:
            self._send(400, {"error": "bad body"})
            return
        raw = self.rfile.read(length)
        try:
            form = urllib.parse.parse_qs(raw.decode("utf-8"), keep_blank_values=True)
        except UnicodeDecodeError:
            self._send(400, {"error": "bad encoding"})
            return
        answer = (form.get("answer") or [""])[0]
        if not answer or len(answer) > MAX_ANSWER:
            self._send(400, {"error": "missing or overlong answer"})
            return
        if "\x00" in answer:
            self._send(400, {"error": "bad answer"})
            return

        if not SEM.acquire(timeout=2):
            self._send(429, {"error": "busy"})
            return
        try:
            proc = subprocess.run(
                [str(ARTIFACT), answer],
                capture_output=True, text=True, timeout=TIMEOUT,
                env=child_env(), cwd="/app",
            )
        except subprocess.TimeoutExpired:
            self._send(408, {"error": "checker timeout"})
            return
        except (OSError, ValueError):
            self._send(500, {"error": "checker failed"})
            return
        finally:
            SEM.release()

        if proc.returncode == 0:
            self._send(200, {"ok": True, "flag": get_flag()})
        else:
            self._send(403, {"ok": False, "error": "rejected"})

    def log_message(self, fmt, *args):
        # Keep the service log quiet and never log submitted answers.
        pass


def main():
    if not ARTIFACT.is_file():
        raise SystemExit(f"missing artifact: {ARTIFACT}")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"[serve] {SLUG} on :{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
