"""Read-only, allowlisted status view for a native Yggdrasil admin socket."""
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SOCKET_PATH = os.environ.get("YGGDRASIL_SOCKET", "/run/yggdrasil.sock")
MAX_RESPONSE = 1024 * 1024
PAGE = b'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Yggdrasil status</title><link rel="stylesheet" href="/style.css"><main><h1>Yggdrasil</h1><p>Native router status</p><p id="state" role="status">Loading...</p><dl id="summary"></dl><h2>Peers</h2><p id="peers"></p><button id="refresh" type="button">Refresh</button><p>Management remains available through the native yggdrasilctl command.</p></main><script src="/app.js" defer></script></html>'''
STYLE = b'''body{font:17px system-ui;background:#101819;color:#e8f1ee;line-height:1.6;margin:0}main{max-width:56rem;margin:3rem auto;padding:1.5rem}h1{font-size:2.5rem}dt{color:#a9c7bd;margin-top:1rem}dd{margin:0;overflow-wrap:anywhere}button{font:inherit;padding:.5rem 1rem;border-radius:.4rem;border:1px solid #77af9b;background:#224236;color:inherit}button:focus-visible{outline:3px solid #96e8cf}'''
SCRIPT = b'''async function refresh(){const state=document.querySelector('#state');try{const r=await fetch('/api/status',{cache:'no-store'});if(!r.ok)throw new Error('Router status unavailable');const d=await r.json();const dl=document.querySelector('#summary');dl.replaceChildren();for(const [label,value] of Object.entries(d.self)){const dt=document.createElement('dt');dt.textContent=label;const dd=document.createElement('dd');dd.textContent=String(value);dl.append(dt,dd)}document.querySelector('#peers').textContent=d.peer_count+' configured or connected peer entries';state.textContent='Updated '+new Date().toLocaleTimeString()}catch(e){state.textContent=e.message}}document.querySelector('#refresh').addEventListener('click',refresh);refresh();setInterval(()=>{if(!document.hidden)refresh()},30000);'''


def query(command):
    if command not in {"getself", "getpeers"}:
        raise ValueError("Unsupported status query")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(3)
        client.connect(SOCKET_PATH)
        client.sendall(json.dumps({"request": command}).encode() + b"\n")
        data = bytearray()
        result = None
        while len(data) <= MAX_RESPONSE:
            chunk = client.recv(min(65536, MAX_RESPONSE + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            try:
                result = json.loads(data)
                break
            except json.JSONDecodeError:
                continue
        else:
            raise ValueError("Status response too large")
    if not isinstance(result, dict) or result.get("status") != "success":
        raise ValueError("Status query failed")
    return result["response"]


def status():
    own = query("getself")
    peers = query("getpeers")
    if isinstance(peers, dict):
        peers = peers.get("peers", [])
    return {
        "self": {k: own[k] for k in ("build_name", "build_version", "address", "subnet", "routing_entries") if k in own},
        "peer_count": len(peers),
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        routes = {"/": (PAGE, "text/html; charset=utf-8"), "/app.js": (SCRIPT, "text/javascript; charset=utf-8"), "/style.css": (STYLE, "text/css; charset=utf-8")}
        if self.path == "/api/status":
            try:
                body, kind = json.dumps(status()).encode(), "application/json"
            except (OSError, ValueError, KeyError):
                self.send_error(503, "Router status unavailable")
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


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8787), Handler).serve_forever()
