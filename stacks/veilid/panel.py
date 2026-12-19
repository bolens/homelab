"""Small same-origin, read-only node status page."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer as ThreadingHTTPServer
PAGE = b'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Node status</title><link rel="stylesheet" href="/style.css"><main><h1 id="title">Node status</h1><p>Read-only status. Network clients use the native application protocol.</p><p id="state" role="status">Loading...</p><pre id="summary"></pre><button id="refresh" type="button">Refresh</button></main><script src="/app.js" defer></script></html>'''
STYLE = b'''body{font:17px system-ui;background:#101819;color:#e8f1ee;line-height:1.6;margin:0}main{max-width:56rem;margin:3rem auto;padding:1.5rem}h1{font-size:2.5rem}pre{white-space:pre-wrap;overflow-wrap:anywhere}button{font:inherit;padding:.5rem 1rem;border-radius:.4rem;border:1px solid #77af9b;background:#224236;color:inherit}button:focus-visible{outline:3px solid #96e8cf}'''
SCRIPT = b'''async function refresh(){const state=document.querySelector('#state');try{const r=await fetch('/api/status',{cache:'no-store'});if(!r.ok)throw new Error('Node status unavailable');const d=await r.json();document.querySelector('#title').textContent=d.service;document.title=d.service;document.querySelector('#summary').textContent=JSON.stringify(d,null,2);state.textContent='Updated '+new Date().toLocaleTimeString()}catch(e){state.textContent=e.message}}document.querySelector('#refresh').addEventListener('click',refresh);refresh();setInterval(()=>{if(!document.hidden)refresh()},30000);'''
class Handler(BaseHTTPRequestHandler):
    get_status = None
    def do_GET(self):
        routes = {"/": (PAGE, "text/html; charset=utf-8"), "/app.js": (SCRIPT, "text/javascript; charset=utf-8"), "/style.css": (STYLE, "text/css; charset=utf-8")}
        if self.path == "/api/status":
            try:
                body, kind = json.dumps(self.get_status()).encode(), "application/json"
            except (OSError, ValueError, KeyError, TimeoutError):
                self.send_error(503, "Node status unavailable")
                return
        elif self.path in routes:
            body, kind = routes[self.path]
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *_args):
        pass
