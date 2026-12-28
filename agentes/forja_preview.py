"""Serve a read-only copy of a project view on loopback with bounded lifetime."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit

TYPES = {".html", ".css", ".js", ".mjs", ".json", ".png", ".jpg", ".jpeg", ".gif",
         ".webp", ".svg", ".woff", ".woff2", ".ico", ".txt"}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data:; font-src 'self'; connect-src 'self'; media-src 'self'; "
       "form-action 'none'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'")


def server_for(directory):
    root = Path(directory).resolve(strict=True)
    prefix = "/" + secrets.token_urlsafe(24) + "/"

    class Preview(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            path = unquote(urlsplit(self.path).path)
            if not path.startswith(prefix) or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                self.send_error(404)
                return
            relative = path.removeprefix(prefix) or "index.html"
            if any(not part or part.startswith(".") for part in relative.split("/")):
                self.send_error(404)
                return
            content = (root / relative).resolve()
            if root not in content.parents or content.suffix.lower() not in TYPES or not content.is_file():
                self.send_error(404)
                return
            if content.stat().st_size > 2_000_000:
                self.send_error(413)
                return
            data = content.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(content.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Preview)
    return server, f"http://127.0.0.1:{server.server_port}{prefix}index.html"


def main():
    server, url = server_for(sys.argv[1])
    sys.path.insert(0,str(Path.home()/'.local/share/nimbo-centro'))
    from enlace import send
    opened=send('OpenWeb',url)
    process = subprocess.Popen(['/usr/bin/true'] if opened else ["/usr/bin/xdg-open", url], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if process.wait(timeout=.65):
            return 1
    except subprocess.TimeoutExpired:
        pass
    print("abierto", flush=True)
    server.timeout = 3
    deadline = time.monotonic() + 1800
    with server:
        while time.monotonic() < deadline:
            server.handle_request()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
