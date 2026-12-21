"""Loopback dashboard and workspace API."""
import errno
import json
import secrets
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import import_module
from pathlib import Path
from urllib.parse import unquote, parse_qs, urlsplit
import sqlite3
import re

DASHBOARD = Path(__file__).resolve().parents[1] / "assets" / "dashboard"
STATIC = {"profile.html": "text/html", "index.html": "text/html", "app.js": "text/javascript", "theme.css": "text/css"}
MATERIALS = "/api/materials/"
MAX_BODY = 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass  # Request paths can contain private filenames.

    def headers_for(self, status, mime, size, cookie=False):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if cookie:
            self.send_header("Set-Cookie", self.server.credential +
                             "; Path=/api/commands; HttpOnly; SameSite=Strict")
        self.end_headers()

    def reply(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.headers_for(status, "application/json; charset=utf-8", len(data), status == 200)
        self.wfile.write(data)

    def allowed(self, write=False):
        host = f"127.0.0.1:{self.server.server_port}"
        origins = self.headers.get_all("Origin", [])
        if self.headers.get_all("Host") != [host]:
            return False
        if (write or origins) and origins != ["http://" + host]:
            return False
        if self.headers.get("Sec-Fetch-Site", "none") not in ("none", "same-origin"):
            return False
        if not write:
            return True
        return any(secrets.compare_digest(item.strip().encode(), self.server.credential.encode())
                   for item in self.headers.get("Cookie", "").split(";"))

    def do_GET(self):
        if not self.allowed():
            return self.reply(403, {"error": "forbidden"})
        parts = urlsplit(self.path)
        path = parts.path
        if path == "/api/overview":
            return self.dispatch(overview=True)
        if path.startswith("/api/goals/") and path.endswith("/day"):
            return self.dispatch(goal=path.split("/")[3])
        if path == "/api/state":
            return self.dispatch(goal=parse_qs(parts.query).get("goal_id",[None])[0])
        if path == "/overview" or path.startswith("/goals/"):
            path = "/"
        name = "index.html" if path == "/" else path[1:]
        if path.startswith("/") and name in STATIC:
            return self.file(DASHBOARD, name, STATIC[name] + "; charset=utf-8")
        if path.startswith(MATERIALS):
            name = unquote(path[len(MATERIALS):])
            if (self.server.root/"learnloop.db").exists():
                if not re.fullmatch(r"[\w-][\w.-]*", name):
                    return self.reply(404, {"error":"not found"})
                from scripts.runtime import overview
                ids = [g["id"] for g in overview(self.server.root)["goals"]]
                gid = parse_qs(parts.query).get("goal_id",[ids[0] if len(ids)==1 else None])[0]
                if gid not in ids:
                    return self.reply(404, {"error":"请选择目标"})
                base = self.server.root/"goals"/gid/"materials"
                if base.resolve()!=base:
                    return self.reply(404, {"error":"not found"})
                return self.file(base,name)
            return self.file(self.server.root / "materials", name)
        self.reply(404, {"error": "not found"})

    def file(self, base, name, mime=None):
        try:
            if base.is_symlink() or Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError
            directory = base.resolve(strict=True)
            target = (directory / name).resolve(strict=True)
            target.relative_to(directory)
            if not target.is_file():
                raise ValueError
            stream = target.open("rb")
        except (OSError, RuntimeError, ValueError):
            return self.reply(404, {"error": "not found"})
        with stream:
            # Force downloads so uploaded HTML cannot execute on the API origin.
            self.headers_for(200, mime or "application/octet-stream",
                             target.stat().st_size, mime and name in ("index.html", "profile.html"))
            shutil.copyfileobj(stream, self.wfile)

    def do_POST(self):
        if not self.allowed(write=True):
            return self.reply(403, {"error": "forbidden"})
        if self.path != "/api/commands":
            return self.reply(404, {"error": "not found"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "expected application/json"})
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or "Transfer-Encoding" in self.headers:
                raise ValueError
            size = int(lengths[0])
            if size > MAX_BODY:
                return self.reply(413, {"error": "command too large"})
            if size <= 0:
                raise ValueError
            raw = self.rfile.read(size)
            body = json.loads(raw.decode("utf-8"))
            if len(raw) != size or not isinstance(body, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "invalid JSON command"})
        self.dispatch(body)

    def dispatch(self, body=None, goal=None, overview=False):
        store = import_module("scripts.runtime" if self.server.v2 else "scripts.store")
        try:
            if body is not None:
                if body.get("kind") in ("automation","automation_run","reuse") or (body.get("scope")=="global" and body.get("kind") not in ("budget","note")):
                    raise PermissionError
                result = store.command(self.server.root, body)
                if body.get("scope")=="global":
                    result={k:v for k,v in result.items() if k in ("revision","preview","preview_key","budget")}
            elif overview:
                result = store.overview(self.server.root)
            elif goal:
                result = store.state(self.server.root,goal)
            else:
                result = store.state(self.server.root)
        except PermissionError:
            return self.reply(403, {"error":"目标越界或状态不可写"})
        except sqlite3.Error:
            return self.reply(503, {"error":"数据库忙或不可用，请刷新"})
        except store.Conflict:
            return self.reply(409, {"error": "版本冲突，请刷新后重试"})
        except ValueError as exc:
            return self.reply(400, {"error": str(exc)})
        self.reply(200, result)


def make_server(root: Path, port=8765):
    try:
        http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    http.root = root
    http.v2 = (root/"learnloop.db").is_file()
    http.credential = f"buddy_{http.server_port}={secrets.token_urlsafe(32)}"
    return http


def serve(root: Path, goal=None):
    with make_server(root) as http:
        path = "goals/"+goal if goal else ""
        print(f"http://127.0.0.1:{http.server_port}/{path}", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
