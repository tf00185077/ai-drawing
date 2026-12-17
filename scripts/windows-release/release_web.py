"""Loopback Workbench and API proxy. Routing follows the production browser contract."""

from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import shutil
from threading import Thread
import time
from urllib.parse import unquote, urlsplit

from release_store import _OBJECT, _matches

_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
        "te", "trailer", "transfer-encoding", "upgrade", "host", "expect"}


class WorkbenchHandler(BaseHTTPRequestHandler):
    timeout = 30
    server_version = "Workbench"
    sys_version = ""

    def log_message(self, *args):
        # API requests may contain private media URLs.
        pass

    def _serve(self):
        try:
            port = self.server.server_port
            if self.headers.get("Host", "").lower() not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
                return self.send_error(403)
            parts = urlsplit(self.path)
            if parts.scheme or parts.netloc or not parts.path.startswith("/"):
                return self.send_error(400)
            if parts.path.startswith("/api/") or re.match(r"/gallery/.+", parts.path):
                return self._proxy()
            if self.command not in ("GET", "HEAD"):
                return self.send_error(405)
            state = json.loads(self.server.state_file.read_bytes())
            commit = state.get("commit")
            if not _matches(_OBJECT, commit) or state.get("bundle_verified") is not True:
                return self.send_error(503)
            if parts.path == "/__release/workbench":
                if (self.command != "GET" or self.headers.get_all("X-AI-Drawing-Commit") != [commit]
                        or self.headers.get_all("X-AI-Drawing-Epoch") != [state["epoch"]]):
                    return self.send_error(409)
                self.server.browser = (commit, state["epoch"], time.time())
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            dist = self.server.clients / commit / "dist"
            name = unquote(parts.path).lstrip("/")
            if any(c in name for c in ("\\", ":", "\0")) or ".." in name.split("/"):
                return self.send_error(400)
            file = (dist / name).resolve()
            if not file.is_relative_to(dist.resolve()):
                return self.send_error(403)
            if not file.is_file():
                if name.startswith("assets/"):
                    return self.send_error(404)
                file = dist / "index.html"
            with file.open("rb") as f:
                self.send_response(200)
                self.send_header("Cache-Control", "no-store")
                content_type = "text/javascript" if file.suffix == ".js" else mimetypes.guess_type(file.name)[0]
                self.send_header("Content-Type", content_type or "application/octet-stream")
                self.send_header("Content-Length", str(file.stat().st_size))
                self.send_header("X-AI-Drawing-Commit", commit)
                self.end_headers()
                if self.command != "HEAD":
                    shutil.copyfileobj(f, self.wfile)
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except (OSError, ValueError, HTTPException):
            self.send_error(502)

    def _proxy(self):
        lengths = self.headers.get_all("Content-Length", [])
        if "Transfer-Encoding" in self.headers or len(lengths) > 1:
            return self.send_error(400)
        if lengths and not re.fullmatch("[0-9]{1,12}", lengths[0]):
            return self.send_error(400)
        length = int(lengths[0]) if lengths else 0

        def chunks(remaining):
            while remaining:
                block = self.rfile.read(min(remaining, 65536))
                if not block:
                    raise ConnectionError("incomplete request")
                remaining -= len(block)
                yield block

        conn = HTTPConnection("127.0.0.1", self.server.backend_port, timeout=120)
        try:
            headers = {k: v for k, v in self.headers.items()
                       if k.lower() not in _HOP and k.lower() != "x-forwarded-for"}
            forwarded = self.headers.get_all("X-Forwarded-For", [])
            headers["X-Forwarded-For"] = ", ".join([*forwarded, self.client_address[0]])
            conn.request(self.command, self.path, chunks(length) if length else None, headers)
            response = conn.getresponse()
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() not in _HOP:
                    self.send_header(key, value)
            self.end_headers()
            if self.command != "HEAD":
                shutil.copyfileobj(response, self.wfile)
        finally:
            conn.close()

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _serve


def start_server(clients: Path, state_file: Path, port=5173, backend_port=8001):
    server = ThreadingHTTPServer(("127.0.0.1", port), WorkbenchHandler)
    server.clients = clients
    server.browser = None
    server.state_file = state_file
    server.backend_port = backend_port
    Thread(target=server.serve_forever, daemon=True, name="workbench").start()
    return server
