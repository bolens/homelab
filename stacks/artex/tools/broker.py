"""Authenticated, bounded ARTEX homelab tools. No Docker socket or shell execution."""
import argparse
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

MARKER = "Selected origins for this task only:\n"
KEYS = {"homelab_spawn_scoped_task", "homelab_service_inventory", "homelab_bounded_scan", "homelab_tls_ingress"}


def unsafe_address(value):
    address = ipaddress.ip_address(value)
    address = getattr(address, "ipv4_mapped", None) or address
    return address.is_loopback or address.is_link_local or address.is_unspecified or address.is_multicast


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def origin(value):
    if not isinstance(value, str) or len(value) > 512:
        raise ValueError("Expected an exact HTTPS origin")
    u = urlsplit(value)
    if (u.scheme != "https" or not u.hostname or u.username or u.password or u.query
            or u.fragment or u.path not in ("", "/") or "*" in value
            or any(c.isspace() for c in value)):
        raise ValueError("Expected an exact HTTPS origin without paths or credentials")
    host = u.hostname.lower()
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host) or ".." in host:
            raise ValueError("Invalid hostname") from None
    else:
        if unsafe_address(ip):
            raise ValueError("Local control and metadata addresses are excluded")
    port = 443 if u.port is None else u.port
    if not 1 <= port <= 65535:
        raise ValueError("Invalid port")
    authority = f"[{host}]" if ":" in host else host
    return "https://" + authority + (f":{port}" if port != 443 else ""), host, port


def resolve(host, port):
    addresses = sorted({row[4][0] for row in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    if not addresses or len(addresses) > 16:
        raise ValueError("No bounded address set available")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if unsafe_address(ip):
            raise ValueError("Resolved destination includes a local control or metadata address")
    return addresses


class Broker:
    def __init__(self, config, state_dir, api=None):
        self.config = config
        self.state_dir = Path(state_dir)
        self.lock = threading.Lock()
        self.token = None
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.api = api or self.native_api
        self.allowed = {origin(x)[0] for x in config["allowed_origins"]}

    def native_api(self, method, path, body=None):
        if self.token is None:
            self.token = self.native_request("POST", "/api/auth/login", {
                "username": self.config["artex_username"], "password": self.config["artex_password"]}, False)["token"]
        try:
            return self.native_request(method, path, body)
        except HTTPError as error:
            if error.code != 401:
                raise
            self.token = None
            return self.native_api(method, path, body)

    def native_request(self, method, path, body, authenticated=True):
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["Authorization"] = "Bearer " + self.token
        req = Request(self.config["artex_base_url"].rstrip("/") + path,
                      data=None if body is None else json.dumps(body).encode(), headers=headers, method=method)
        with self.opener.open(req, timeout=20) as response:
            return json.load(response)

    def scope(self, payload):
        parent_id = str(payload.get("parent_task_id", ""))
        if not re.fullmatch(r"[1-9][0-9]{0,11}", parent_id):
            raise ValueError("A parent_task_id is required")
        parent = self.api("GET", "/api/tasks/" + parent_id)
        if not parent.get("target_gate"):
            raise ValueError("Parent task must have Target Gate enabled")
        goal = parent.get("goal", "")
        if MARKER not in goal:
            raise ValueError("Parent task needs an explicit selected-origins block from the task request generator")
        selected = {origin(x.strip())[0] for x in goal.rsplit(MARKER, 1)[1].splitlines() if x.strip()}
        if not selected or not selected <= self.allowed:
            raise ValueError("Parent scope exceeds the configured owned origins")
        requested = origin(payload.get("origin", ""))[0]
        if requested not in selected:
            raise ValueError("Origin is outside the exact parent scope")
        # Use the operator-configured origin itself, never the request's copy of it.
        target = next(x for x in sorted(self.allowed) if x == requested)
        return parent_id, parent, target, selected

    def invoke(self, key, payload):
        if key not in KEYS or not isinstance(payload, dict):
            raise ValueError("Unknown tool or malformed payload")
        common = {"parent_task_id", "origin"}
        fields = {"homelab_spawn_scoped_task": {"goal", "execute", "request_id", "timeout_seconds"},
                  "homelab_bounded_scan": {"engine", "execute"},
                  "homelab_tls_ingress": {"execute"}, "homelab_service_inventory": set()}
        if set(payload) - (common | fields[key]):
            raise ValueError("Unsupported parameters")
        if "execute" in payload and type(payload["execute"]) is not bool:
            raise ValueError("execute must be a boolean")
        parent_id, parent, target, selected = self.scope(payload)
        if key == "homelab_service_inventory":
            rows = [x for x in self.config.get("inventory", []) if x["origin"] == target]
            return {"origin": target, "inventory": rows, "captured_at": self.config.get("inventory_captured_at"),
                    "provenance": "Curated host metadata export; refresh explicitly for current image versions"}
        if key == "homelab_spawn_scoped_task":
            return self.spawn(payload, parent_id, parent, target, selected)
        if not payload.get("execute", False):
            result = {"dry_run": True, "origin": target, "parent_task_id": parent_id, "tool": key}
            if key == "homelab_bounded_scan":
                result["command"] = self.scan_command(payload, target, ["192.0.2.1"])
                result["address_note"] = "Placeholder IP only; execution resolves and checks the destination"
            return result
        _, host, port = origin(target)
        addresses = resolve(host, port)
        if key == "homelab_tls_ingress":
            return self.inspect(target, addresses[0])
        return self.run_scan(payload, target, addresses)

    def spawn(self, payload, parent_id, parent, target, selected):
        goal = payload.get("goal", "")
        if not isinstance(goal, str) or not 1 <= len(goal.strip()) <= 8000 or MARKER in goal:
            raise ValueError("A child goal of 1–8000 characters is required")
        budget = payload.get("timeout_seconds", 900)
        if type(budget) is not int or not 60 <= budget <= 1800:
            raise ValueError("Child timeout must be 60–1800 seconds")
        parent_rules = self.api("GET", f"/api/tasks/{parent_id}/intercept-rules")["rules"]
        rules = [{k: r[k] for k in ["enabled", "action", "kind", "pattern", "note"]}
                 for r in parent_rules if r.get("action") == "block"]
        for other in sorted(self.allowed - {target}):
            if origin(other)[1] != origin(target)[1]:
                rules.append({"enabled": True, "action": "block", "kind": "exact_domain",
                              "pattern": origin(other)[1], "note": "Outside selected child origin"})
        for cidr in ["169.254.0.0/16", "fe80::/10"]:
            rules.append({"enabled": True, "action": "block", "kind": "cidr", "pattern": cidr, "note": "Metadata/link-local block"})
        body = {"name": f"Scoped child of task {parent_id}", "description": f"Scoped assessment of {target}",
                "goal": "Stay within the selected origin and inherited block rules. Request approval for state changes.\n"
                        + goal + "\n\n" + MARKER + target,
                "source_task_ids": [parent_id], "company_ids": [], "target_gate": True,
                "seed_first_intent": False, "timeout_seconds": budget, "intercept_rules": rules}
        if parent.get("llm_profile_id"):
            body["llm_profile_id"] = int(parent["llm_profile_id"])
        if not payload.get("execute", False):
            return {"dry_run": True, "request": body, "relationship": "Read-only source-task inheritance"}
        request_id = payload.get("request_id", "")
        if not isinstance(request_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{8,64}", request_id):
            raise ValueError("Execution needs an 8–64 character unique request_id")
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        with self.lock:
            path = self.state_dir / "children.json"
            state = json.loads(path.read_text()) if path.exists() else {}
            if request_id in state:
                previous = state[request_id]
                if previous["digest"] != digest or previous["status"] != "created":
                    raise ValueError("Request ID was used or has an uncertain outcome; review native tasks before retrying")
                return previous
            state[request_id] = {"digest": digest, "status": "uncertain"}
            self.save_state(path, state)
            created = self.api("POST", "/api/tasks", body)
            state[request_id] = {"digest": digest, "status": "created", "task_id": str(created["id"]), "source_task_id": parent_id}
            self.save_state(path, state)
            return state[request_id]

    @staticmethod
    def save_state(path, value):
        fd, name = tempfile.mkstemp(dir=path.parent)
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)

    def scan_command(self, payload, target, addresses):
        # Scanners receive only the re-serialized, validated origin, never raw input.
        target, host, port = origin(target)
        engine = payload.get("engine", "")
        if engine == "nmap":
            flags = ["-6"] if ":" in addresses[0] else []
            return ["nmap", *flags, "-sT", "-sV", "--version-light", "-Pn", "-n", "-T2", "--max-retries", "1",
                    "--host-timeout", "60s", "--max-rate", "10", "-p", str(port), addresses[0]]
        if engine == "httpx":
            return ["httpx", "-u", target, "-status-code", "-title", "-server", "-json", "-silent", "-no-color",
                    "-no-fallback", "-threads", "1", "-rate-limit", "2", "-timeout", "5", "-retries", "0", "-duc"]
        if engine == "nuclei":
            return ["nuclei", "-u", target, "-t", str(Path(__file__).with_name("templates")), "-duc", "-ni", "-jsonl",
                    "-silent", "-no-color", "-rl", "2", "-c", "1", "-bs", "1", "-timeout", "5", "-retries", "0"]
        raise ValueError("engine must be nmap, httpx or nuclei")

    def run_scan(self, payload, target, addresses):
        command = self.scan_command(payload, target, addresses)
        started = time.monotonic()
        # No shell, user flags, template paths or environment passthrough.
        env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"), "HOME": "/tmp/tool-home",
               "LANG": "C.UTF-8", "DISABLE_NUCLEI_TEMPLATES_PUBLIC_DOWNLOAD": "true"}
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=75, env=env, check=False)
        return {"origin": target, "resolved_addresses": addresses, "engine": payload["engine"],
                "exit_code": result.returncode, "elapsed_seconds": round(time.monotonic() - started, 2),
                "output": (result.stdout + result.stderr)[:131072].decode(errors="replace"),
                "truncated": len(result.stdout) + len(result.stderr) > 131072,
                "dns_note": "Nmap uses a checked IP. HTTP scanners resolve the selected hostname themselves; this is not network isolation."}

    @staticmethod
    def inspect(target, address):
        _, host, port = origin(target)
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        with socket.create_connection((address, port), timeout=5) as raw:
            with context.wrap_socket(raw, server_hostname=host) as conn:
                cert = conn.getpeercert()
                tls = {"version": conn.version(), "cipher": conn.cipher()[0], "not_after": cert.get("notAfter"),
                       "subject_alt_names": cert.get("subjectAltName", []), "certificate_verified": True}
                authority = urlsplit(target).netloc
                conn.sendall((f"HEAD / HTTP/1.1\r\nHost: {authority}\r\nUser-Agent: ARTEX-homelab-inspector/1\r\nConnection: close\r\n\r\n").encode())
                response = http.client.HTTPResponse(conn)
                response.begin()
                names = {"server", "location", "strict-transport-security", "content-security-policy", "x-frame-options",
                         "x-content-type-options", "referrer-policy", "permissions-policy", "www-authenticate"}
                headers = {key.lower(): value for key, value in response.getheaders() if key.lower() in names}
                return {"origin": target, "connected_address": address, "tls": tls, "status": response.status,
                        "headers": headers, "redirect_followed": False, "method": "HEAD"}


def serve(config, state_dir, port):
    broker = Broker(config, state_dir)
    permits = threading.BoundedSemaphore(2)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, *args):
            pass

        def reply(self, status, body):
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            self.reply(200 if self.path == "/health" else 404, {"healthy": self.path == "/health"})

        def do_POST(self):
            if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + config["broker_token"]):
                self.reply(401, {"error": "Unauthorized"})
                return
            key = self.path.removeprefix("/tools/")
            if key not in KEYS or not self.path.startswith("/tools/"):
                self.reply(404, {"error": "Unknown tool"})
                return
            if not permits.acquire(blocking=False):
                self.reply(429, {"error": "Tool concurrency limit reached"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 32768:
                    raise ValueError("Payload must be 1–32768 bytes")
                payload = json.loads(self.rfile.read(length))
                self.reply(200, broker.invoke(key, payload))
            except (ValueError, KeyError) as error:
                self.reply(400, {"error": str(error)[:300]})
            except Exception:
                self.reply(502, {"error": "Tool failed; check service health, target applicability or uncertain task outcome"})
            finally:
                permits.release()

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    server.daemon_threads = True
    server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="/run/secrets/tools.json")
    parser.add_argument("--state", default="/state")
    parser.add_argument("--port", type=int, default=8790)
    args = parser.parse_args()
    os.umask(0o077)
    Path("/tmp/tool-home").mkdir(exist_ok=True)
    serve(json.loads(Path(args.config).read_text()), args.state, args.port)


if __name__ == "__main__":
    main()
