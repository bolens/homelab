"""Supervise canonical daemons and expose a fixed read-only status endpoint."""
import json
import os
import signal
import subprocess
import threading
import time
from panel import Handler, ThreadingHTTPServer
from pathlib import Path

CHILDREN = []
STARTED = time.monotonic()
RNS_CONFIG = """[reticulum]
  enable_transport = Yes
  share_instance = Yes
[logging]
  loglevel = 3
[interfaces]
  [[Public TCP]]
    type = TCPClientInterface
    enabled = Yes
    target_host = reticulum.thecryptosquid.com
    target_port = 4242
  [[Container clients]]
    type = TCPServerInterface
    enabled = Yes
    listen_ip = 0.0.0.0
    listen_port = 4242
"""
LXMF_CONFIG = """[lxmf]
  display_name = Personal LXMF
  announce_at_start = Yes
  announce_interval = 360
[propagation]
  enable_node = Yes
  autopeer = Yes
  max_peers = 4
  message_storage_limit = 256
  announce_at_start = Yes
  announce_interval = 360
[logging]
  loglevel = 3
"""


def safe_status(raw):
    """Keep only documented counters, never RPC keys or raw configuration."""
    result = {k: raw[k] for k in ("rxb", "txb", "transport_uptime") if isinstance(raw.get(k), (int, float))}
    result["interfaces"] = [
        {k: row[k] for k in ("name", "status", "rxb", "txb", "bitrate", "clients")
         if k in row and isinstance(row[k], (str, bool, int, float))}
        for row in raw.get("interfaces", []) if isinstance(row, dict)
    ]
    return result


def status():
    result = {"service": "Reticulum / LXMF", "rns_version": "1.6.0", "lxmf_version": "1.3.0",
              "uptime_seconds": int(time.monotonic() - STARTED),
              "daemons_running": len(CHILDREN) == 2 and all(p.poll() is None for p in CHILDREN)}
    try:
        proc = subprocess.run(["rnstatus", "--config", "/data/reticulum", "--json"],
                              capture_output=True, text=True, timeout=8, check=True)
        result.update(safe_status(json.loads(proc.stdout)))
    except (subprocess.SubprocessError, ValueError, OSError):
        result["status_pending"] = True
    return result



def main():
    os.umask(0o077)
    for directory, config in (("reticulum", RNS_CONFIG), ("lxmf", LXMF_CONFIG)):
        target = Path("/data") / directory
        target.mkdir(exist_ok=True)
        try:
            with (target / "config").open("x") as f:
                f.write(config)
        except FileExistsError:
            pass
    CHILDREN.append(subprocess.Popen(["rnsd", "--config", "/data/reticulum"]))
    time.sleep(3)
    CHILDREN.append(subprocess.Popen(["lxmd", "--config", "/data/lxmf", "--rnsconfig", "/data/reticulum", "--propagation-node"]))
    Handler.get_status = staticmethod(status)
    server = ThreadingHTTPServer(("0.0.0.0", 8788), Handler)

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
            child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


if __name__ == "__main__":
    main()
