"""Run Veilid and expose only selected fields from its fixed GetState request."""
import json
import os
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path
from panel import Handler, ThreadingHTTPServer


def safe_status(raw):
    attachment = raw.get("attachment", {})
    network = raw.get("network", {})
    return {"service": "Veilid", "version": "0.5.8",
            "attachment": {k: attachment[k] for k in ("state", "public_internet_ready", "local_network_ready") if k in attachment},
            "network": {k: network[k] for k in ("started", "bps_down", "bps_up") if k in network},
            "peer_count": len(network.get("peers", []))}


def status():
    with socket.create_connection(("127.0.0.1", 5959), timeout=4) as client:
        client.sendall(b'{"id":1,"op":"GetState"}\n')
        stream = client.makefile("rb")
        for _ in range(30):
            line = stream.readline(1048577)
            if not line or len(line) > 1048576:
                raise ValueError("Invalid node response")
            message = json.loads(line)
            if message.get("id") == 1 and message.get("op") == "GetState":
                return safe_status(message["value"])
        raise ValueError("No matching node response")


def main():
    os.umask(0o077)
    target = Path("/data/veilid-server.conf")
    if not target.exists():
        with target.open("x") as f:
            f.write(Path("/app/veilid-server.conf.example").read_text())
    child = subprocess.Popen(["veilid-server", "--config-file", str(target)])
    Handler.get_status = staticmethod(status)
    server = ThreadingHTTPServer(("0.0.0.0", 8789), Handler)
    def stop(*_args):
        if child.poll() is None:
            child.terminate()
        threading.Thread(target=server.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    def monitor():
        while child.poll() is None:
            time.sleep(2)
        stop()
    threading.Thread(target=monitor, daemon=True).start()
    server.serve_forever()
    try:
        child.wait(timeout=20)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
if __name__ == "__main__":
    main()
