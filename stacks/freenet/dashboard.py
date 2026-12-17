"""Dashboard-only paint compatibility shim; native APIs keep their original route."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

MAX_HTML = 8 * 1024 * 1024
UPSTREAM = "http://127.0.0.1:7509/"
QUERY = re.compile(r"[A-Za-z0-9._~:+@,=&%-]{0,4096}")
STYLE = b'''<style id="local-paint-compat">
/* Avoid WebKit compositor failures from blurred panels over fixed overlays. */
header,.card,.toast,.modal-overlay{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
body::before,body::after{display:none!important}
html{height:100%;overflow:hidden}
body{height:100%;overflow-y:auto;overflow-x:hidden;-webkit-overflow-scrolling:touch}
</style>'''


def patch(html):
    marker = b"</head>"
    if html.count(marker) != 1:
        raise ValueError("Unexpected dashboard document")
    return html.replace(marker, STYLE + marker, 1)


def upstream_url(raw):
    """Return the fixed dashboard URL with a plain query, or None."""
    parts = urlsplit(raw)
    if parts.scheme or parts.netloc or parts.fragment or parts.path != "/":
        return None
    if not QUERY.fullmatch(parts.query):
        return None
    return UPSTREAM + ("?" + parts.query if parts.query else "")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = upstream_url(self.path)
        if url is None:
            self.send_error(404)
            return
        try:
            request = Request(url, headers={"Host": "localhost:7509"})
            with urlopen(request, timeout=10) as response:
                if response.headers.get_content_type() != "text/html":
                    raise ValueError("Unexpected content type")
                body = response.read(MAX_HTML + 1)
                if len(body) > MAX_HTML:
                    raise ValueError("Dashboard too large")
                body = patch(body)
        except (OSError, ValueError):
            self.send_error(502, "Dashboard temporarily unavailable")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Freenet-Paint-Compatibility", "enabled")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 7510), Handler).serve_forever()
