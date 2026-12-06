"""Loopback UI for the shared offline builder, with private upload cleanup."""

from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import secrets
import tempfile
import threading
from urllib.parse import parse_qs, unquote, urlsplit

from .builder import BuildCancelled, PROFILES, ROOT, build
from .container import MAX_DAT_SIZE


class BuildSession:
    def __init__(self, output_root):
        self.output_root = Path(output_root).absolute()
        self.temporary = tempfile.TemporaryDirectory(prefix="id52-builder-")
        self.uploads = {}
        self.jobs = {}
        self.lock = threading.Lock()
        self.thread = None
        self.cancel = threading.Event()
        self.active = None
        self.upload_generation = 0

    def upload(self, kind, data, generation):
        if kind not in ("source", "font"):
            raise ValueError("Unknown upload kind")
        with self.lock:
            if generation != self.upload_generation:
                raise ValueError("Upload cancelled")
            if len(self.uploads) >= 8:
                raise ValueError("Too many pending uploads. Restart the local UI to clear them.")
            token = secrets.token_hex(16)
            path = Path(self.temporary.name) / token
            path.write_bytes(data)
            self.uploads[token] = (kind, path)
            return token

    def cancel_pending(self):
        self.cancel.set()
        with self.lock:
            self.upload_generation += 1
            for _, path in self.uploads.values():
                path.unlink(missing_ok=True)
            self.uploads.clear()

    def start(self, options):
        profile = options.get("profile", "current")
        if not isinstance(profile, str) or profile not in PROFILES:
            raise ValueError("Unknown build profile")
        if set(options) - {"source", "font", "profile"}:
            raise ValueError("Unknown build options")
        if not isinstance(options.get("source"), str) or not isinstance(options.get("font"), str):
            raise ValueError("Select and upload both official firmware and the Inter font")
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise ValueError("A build is already running")
            source = self.uploads.get(options.get("source"))
            font = self.uploads.get(options.get("font"))
            if not source or source[0] != "source" or not font or font[0] != "font":
                raise ValueError("Select and upload both official firmware and the Inter font")
            self.uploads.pop(options["source"])
            self.uploads.pop(options["font"])
            identifier = secrets.token_hex(16)
            output = self.output_root / identifier
            self.jobs[identifier] = {"status": "running", "stage": "Starting", "files": []}
            self.active = identifier
            self.cancel = threading.Event()

            def progress(stage, **detail):
                with self.lock:
                    self.jobs[identifier].update(stage=stage, **detail)

            def work():
                try:
                    build(source[1], font[1], output, profile=profile, cancel=self.cancel, progress=progress)
                    files = [p.relative_to(output).as_posix() for p in sorted(output.rglob("*")) if p.is_file()]
                    with self.lock:
                        self.jobs[identifier].update(status="complete", files=files)
                except BuildCancelled:
                    with self.lock:
                        self.jobs[identifier].update(status="cancelled", stage="Cancelled; partial outputs removed")
                except Exception as error:
                    with self.lock:
                        self.jobs[identifier].update(status="failed", stage=str(error))
                finally:
                    source[1].unlink(missing_ok=True)
                    font[1].unlink(missing_ok=True)

            self.thread = threading.Thread(target=work, daemon=True)
            self.thread.start()
            return identifier

    def snapshot(self):
        with self.lock:
            return {"active": self.active, "jobs": {key: value.copy() for key, value in self.jobs.items()}}

    def file(self, identifier, relative):
        with self.lock:
            if self.jobs.get(identifier, {}).get("status") != "complete":
                raise ValueError("Build outputs are available after successful verification")
        if not relative or "\\" in relative or ":" in relative or relative.startswith("/"):
            raise ValueError("Invalid output path")
        if any(part in ("..", ".") for part in relative.split("/")):
            raise ValueError("Invalid output path")
        root = (self.output_root / identifier).resolve()
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("Invalid output path")
        return path

    def close(self):
        self.cancel_pending()
        if self.thread:
            self.thread.join()
        self.temporary.cleanup()


def make_server(output_root, port=8765):
    session = BuildSession(output_root)
    token = secrets.token_hex(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def allowed_host(self):
            return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",
                                                 f"localhost:{self.server.server_port}")

        def authorized(self):
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            value = cookie.get("id52_session")
            return bool(value and secrets.compare_digest(value.value, token))

        def respond(self, code, data, content_type="application/json", *, cookie=False, attachment=None):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if cookie:
                self.send_header("Set-Cookie", f"id52_session={token}; HttpOnly; SameSite=Strict; Path=/")
            if attachment:
                self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):
            if not self.allowed_host():
                self.respond(403, b'{}')
                return
            route = unquote(urlsplit(self.path).path)
            if route == "/":
                html = (ROOT / "builder/index.html").read_text(encoding="utf-8").replace("__TOKEN__", token)
                self.respond(200, html.encode(), "text/html; charset=utf-8", cookie=True)
                return
            if not self.authorized():
                self.respond(403, b'{}')
                return
            try:
                if route == "/api/status":
                    self.respond(200, json.dumps(session.snapshot()).encode())
                elif route.startswith("/files/"):
                    identifier, relative = route.removeprefix("/files/").split("/", 1)
                    path = session.file(identifier, relative)
                    content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
                    attachment = path.name if path.suffix in (".bin", ".zip") else None
                    self.respond(200, path.read_bytes(), content_type, attachment=attachment)
                else:
                    self.respond(404, b'{}')
            except (ValueError, OSError):
                self.respond(404, b'{}')

        def do_POST(self):
            origins = (f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}")
            if (not self.allowed_host() or not self.authorized()
                    or not secrets.compare_digest(self.headers.get("X-ID52-Token", ""), token)
                    or self.headers.get("Origin", origins[0]) not in origins):
                self.respond(403, b'{}')
                return
            try:
                self.connection.settimeout(30)
                parsed = urlsplit(self.path)
                kind = parse_qs(parsed.query).get("kind", [""])[0]
                limit = MAX_DAT_SIZE if parsed.path == "/api/upload" and kind == "source" else 16 * 1024 * 1024
                if parsed.path != "/api/upload":
                    limit = 4096
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= limit:
                    raise ValueError("Request is empty or exceeds the local upload limit")
                generation = session.upload_generation
                data = self.rfile.read(length)
                if len(data) != length:
                    raise ValueError("Incomplete upload")
                if parsed.path == "/api/upload":
                    result = {"token": session.upload(kind, data, generation)}
                elif parsed.path == "/api/build":
                    options = json.loads(data)
                    if not isinstance(options, dict):
                        raise ValueError("Build options must be an object")
                    result = {"id": session.start(options)}
                elif parsed.path == "/api/cancel":
                    session.cancel_pending()
                    result = {"status": "cancelling"}
                else:
                    raise ValueError("Unknown action")
                self.respond(200, json.dumps(result).encode())
            except (ValueError, OSError) as error:
                self.respond(400, json.dumps({"error": str(error)}).encode())

    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except BaseException:
        session.close()
        raise
    server.session = session
    return server


def serve(output_root, port=8765):
    server = make_server(output_root, port)
    print(f"Open http://127.0.0.1:{server.server_port} - local offline builder", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        server.session.close()
