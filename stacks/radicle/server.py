"""Serve upstream Explorer and the local HTTP daemon; supervise public node."""
import http.client
import json
import os
import signal
import subprocess
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

API_SEGMENT = re.compile(r"[A-Za-z0-9._~:+@-]+")
API_QUERY = re.compile(r"[A-Za-z0-9._~:+@,=&-]{0,2048}")

CHILDREN = []


def upstream_path(raw):
    """Return a canonical local httpd API path, or None for anything else.

    Only /api/v1 paths made of plain, unencoded segments and a plain query are
    forwarded, so a request cannot reach another local route or host.
    """
    if len(raw) > 4096 or any(ord(c) < 0x21 or ord(c) > 0x7e for c in raw):
        return None
    parts = urlsplit(raw)
    if parts.scheme or parts.netloc or parts.fragment or unquote(parts.path) != parts.path:
        return None
    segments = parts.path.split("/")
    if segments[:3] != ["", "api", "v1"]:
        return None
    rest = segments[3:]
    if rest and rest[-1] == "":
        rest = rest[:-1]
    if any(s in {".", ".."} or not API_SEGMENT.fullmatch(s) for s in rest):
        return None
    if not API_QUERY.fullmatch(parts.query):
        return None
    path = "/".join(["", "api", "v1", *rest])
    return path + ("?" + parts.query if parts.query else "")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory="/app/web", **kwargs)

    def do_GET(self):
        if self.path == "/config.json":
            host = os.environ.get("RADICLE_HOSTNAME", "radicle.yourdomain.com")
            body = json.dumps({"nodes": {"fallbackPublicExplorer": "", "defaultHttpdPort": 443,
                "defaultLocalHttpdPort": 8080, "defaultHttpdScheme": "https", "homepage": "node"},
                "source": {"commitsPerPage": 30}, "supportWebsite": "https://radicle.zulipchat.com",
                "preferredSeeds": [{"hostname": host, "port": 443, "scheme": "https"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif self.path.startswith("/api/"):
            self.proxy()
        else:
            path = self.translate_path(urlsplit(self.path).path)
            if not Path(path).is_file():
                self.path = "/index.html"
            super().do_GET()

    def proxy(self):
        path = upstream_path(self.path)
        if path is None:
            self.send_error(404)
            return
        connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=15)
        try:
            connection.request("GET", path, headers={"Host": "localhost:8080"})
            response = connection.getresponse()
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() in {"content-type", "content-length", "cache-control", "etag"}:
                    self.send_header(key, value)
            self.end_headers()
            while chunk := response.read(65536):
                self.wfile.write(chunk)
        finally:
            connection.close()

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        super().end_headers()

    def log_message(self, *_args):
        pass


def main():
    os.umask(0o077)
    secret = Path("/data/passphrase")
    if not secret.is_file() or not Path("/data/keys/radicle").is_file():
        raise SystemExit("Initialize and escrow the node identity before starting.")
    os.environ["RAD_PASSPHRASE"] = secret.read_text().strip()
    CHILDREN.append(subprocess.Popen(["radicle-node", "--listen", "0.0.0.0:8776"]))
    CHILDREN.append(subprocess.Popen(["radicle-httpd", "--listen", "127.0.0.1:8080", "--cache", "50"]))
    server = ThreadingHTTPServer(("0.0.0.0", 8790), Handler)
    def stop(*_args):
        for child in CHILDREN:
            if child.poll() is None:
                child.terminate()
        threading.Thread(target=server.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    def monitor():
        while all(child.poll() is None for child in CHILDREN):
            time.sleep(2)
        stop()
    threading.Thread(target=monitor, daemon=True).start()
    server.serve_forever()
    for child in CHILDREN:
        try:
            child.wait(timeout=20)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
if __name__ == "__main__":
    main()
