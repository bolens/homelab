#!/usr/bin/env python3
"""Build and roll out locally patched Woodpecker images.

Unprivileged steps of the upgrade runbook in ../README.md:

  prepare   Port ../patches onto an upstream tag, run the affected Go tests and
            build static server/agent binaries plus Docker image contexts.
  set-image Replace one service's image line in a Compose override file.
  runner    Stage, switch, roll back or inspect the agent inside a libvirt
            runner guest through the QEMU guest agent.

Root-only Docker, database and Restic steps live in host.sh.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import gzip
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATCHES = HERE.parent / "patches"
UPSTREAM = "https://github.com/woodpecker-ci/woodpecker.git"
GITHUB_API = "https://api.github.com/repos/woodpecker-ci/woodpecker"
SERVER_REPO = "woodpeckerci/woodpecker-server"
AGENT_REPO = "woodpeckerci/woodpecker-agent"
SERVER_TAGS = "netgo osusergo grpcnotrace sqlite sqlite_unlock_notify"
GO_PKG = "go.woodpecker-ci.org/woodpecker/v3"
ARCHIVE_LIMIT = 200 * 1024 * 1024
DEFAULT_UNIT = "/etc/systemd/system/woodpecker-agent.service"
DEFAULT_CONTAINER = "woodpecker-agent"
GUEST_STAGE = "/var/lib/woodpecker-agent-update"
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")


def log(*parts: object) -> None:
    print(time.strftime("[%H:%M:%S]"), *parts, flush=True)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- pure helpers

def touched_go_packages(patch_texts: list[str]) -> list[str]:
    """Return ./dir/... test patterns for Go files a patch series changes."""
    dirs = set()
    for text in patch_texts:
        for match in re.finditer(r"^\+\+\+ b/(\S+\.go)$", text, re.M):
            dirs.add(str(Path(match.group(1)).parent))
    return sorted(f"./{d}/..." for d in dirs)


def release_asset_digest(release: dict, name: str) -> tuple[str, int]:
    """Return (sha256 hex, size) for a GitHub release asset."""
    for asset in release.get("assets", []):
        if asset.get("name") == name:
            digest = asset.get("digest") or ""
            if not digest.startswith("sha256:"):
                raise ValueError(f"release asset {name} has no sha256 digest")
            return digest.removeprefix("sha256:"), int(asset["size"])
    raise ValueError(f"release asset {name} not found")


def set_service_image(text: str, service: str, image: str) -> tuple[str, str]:
    """Replace services.<service>.image in Compose YAML text.

    Only the image key directly under the named top-level service changes;
    comments, ordering and other services are preserved. Returns
    (new_text, old_image). Raises if the service or its image key is absent.
    """
    lines = text.splitlines(keepends=True)

    def content(i: int) -> tuple[int, str] | None:
        stripped = lines[i].strip()
        if not stripped or stripped.startswith("#"):
            return None
        return len(lines[i]) - len(lines[i].lstrip(" ")), stripped

    services = next((i for i in range(len(lines)) if content(i) == (0, "services:")), None)
    if services is None:
        raise ValueError("no top-level services key")
    block_end = next((i for i in range(services + 1, len(lines)) if (c := content(i)) and c[0] == 0), len(lines))
    entries = [(i, c) for i in range(services + 1, block_end) if (c := content(i))]
    if not entries:
        raise ValueError("services is empty")
    service_indent = entries[0][1][0]
    heads = [i for i, (indent, stripped) in entries if indent == service_indent]
    target = next((i for i in heads if content(i)[1].split(":", 1)[0].strip("'\"") == service), None)
    if target is None:
        raise ValueError(f"service {service} not found")
    stop = next((i for i in heads if i > target), block_end)
    body = [(i, c) for i, c in entries if target < i < stop]
    if not body:
        raise ValueError(f"service {service} has no keys")
    key_indent = body[0][1][0]
    images = [i for i, (indent, stripped) in body if indent == key_indent and re.match(r"image:(\s|$)", stripped)]
    if len(images) != 1:
        raise ValueError(f"service {service} has {len(images)} image keys")
    index = images[0]
    old = re.match(r"image:\s*(.*?)\s*(#.*)?$", content(index)[1]).group(1).strip("'\"")
    newline = "\n" if lines[index].endswith("\n") else ""
    lines[index] = " " * key_indent + f'image: "{image}"' + newline
    return "".join(lines), old


def unit_image_pin(unit_text: str) -> str:
    """Return the image reference at the end of the unit's ExecStart line."""
    pins = re.findall(r"^ExecStart=.*\s(\S+)\s*$", unit_text, re.M)
    if len(pins) != 1:
        raise ValueError("expected exactly one ExecStart line")
    return pins[0]


def repin_unit(unit_text: str, new_image: str) -> str:
    old = unit_image_pin(unit_text)
    return re.sub(rf"^(ExecStart=.*\s){re.escape(old)}(\s*)$",
                  lambda m: m.group(1) + new_image + m.group(2), unit_text, count=1, flags=re.M)


def chunks(data: bytes, size: int):
    for offset in range(0, len(data), size):
        yield data[offset:offset + size]


# ---------------------------------------------------------------- prepare

def http_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def registry_digest(repository: str, tag: str) -> str:
    token_url = ("https://auth.docker.io/token?service=registry.docker.io"
                 f"&scope=repository:{repository}:pull")
    token = http_json(token_url)["token"]
    request = urllib.request.Request(
        f"https://registry-1.docker.io/v2/{repository}/manifests/{tag}", method="HEAD",
        headers={"Authorization": f"Bearer {token}", "Accept": ", ".join([
            "application/vnd.oci.image.index.v1+json",
            "application/vnd.docker.distribution.manifest.list.v2+json",
            "application/vnd.oci.image.manifest.v1+json",
            "application/vnd.docker.distribution.manifest.v2+json"])})
    with urllib.request.urlopen(request, timeout=60) as response:
        digest = response.headers["Docker-Content-Digest"]
    if not digest or not digest.startswith("sha256:"):
        raise ValueError(f"no digest for {repository}:{tag}")
    return digest


def git(src: Path, *args: str, capture: bool = True) -> str:
    env = dict(os.environ, GIT_COMMITTER_NAME="woodpecker-upgrade", GIT_COMMITTER_EMAIL="woodpecker-upgrade@localhost")
    result = subprocess.run(["git", "-C", str(src), *args], check=True, text=True, env=env,
                            stdout=subprocess.PIPE if capture else None)
    return (result.stdout or "").strip()


def port_patches(src: Path, version: str, patches: list[Path], upstream: str) -> str:
    tag = f"v{version}"
    if not src.exists():
        log("clone", tag)
        subprocess.run(["git", "clone", "--quiet", "--branch", tag, "--single-branch", upstream, str(src)], check=True)
        git(src, "switch", "--quiet", "-c", f"local-patches-{version}")
        if patches:
            try:
                git(src, "am", "--quiet", "--3way", *map(str, patches), capture=False)
            except subprocess.CalledProcessError:
                sys.exit(f"patch conflict in {src}: resolve it, run `git am --continue`, "
                         f"rerun prepare, then refresh the stored patches with `export-patches`.")
    if git(src, "status", "--porcelain", "--untracked-files=all"):
        sys.exit(f"{src} has uncommitted changes")
    git(src, "merge-base", "--is-ancestor", tag, "HEAD")
    commits = int(git(src, "rev-list", "--count", f"{tag}..HEAD"))
    if commits != len(patches):
        sys.exit(f"{src} has {commits} commits on {tag}; expected {len(patches)} patches")
    return git(src, "rev-parse", "HEAD")


def go_env(work: Path, go: str) -> dict:
    env = dict(os.environ, GOTOOLCHAIN="local", GOFLAGS="-mod=readonly -buildvcs=false -trimpath",
               GOCACHE=str(work / "cache/go-build"), GOOS="linux", GOARCH="amd64")
    env["PATH"] = str(Path(shutil.which(go) or go).parent) + os.pathsep + env.get("PATH", "")
    return env


def fetch_release_archive(work: Path, version: str, expected_sha: str | None) -> Path:
    name = "woodpecker-src.tar.gz"
    if expected_sha:
        sha, size = expected_sha, None
    else:
        sha, size = release_asset_digest(http_json(f"{GITHUB_API}/releases/tags/v{version}"), name)
    archive = work / "cache" / f"woodpecker-src-{version}.tar.gz"
    archive.parent.mkdir(parents=True, exist_ok=True)
    if not archive.exists():
        url = f"https://github.com/woodpecker-ci/woodpecker/releases/download/v{version}/{name}"
        log("download", url)
        partial = archive.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=300) as response, partial.open("wb") as out:
            total = 0
            while block := response.read(1 << 20):
                total += len(block)
                if total > ARCHIVE_LIMIT:
                    raise ValueError("release archive exceeds size limit")
                out.write(block)
        partial.rename(archive)
    data = archive.read_bytes()
    if sha256(data) != sha or (size is not None and len(data) != size):
        archive.unlink()
        raise ValueError("release archive digest mismatch")
    return archive


def server_build_tree(work: Path, src: Path, head: str, archive: Path) -> Path:
    """Patched source plus the release archive's prebuilt web UI."""
    tree = work / "cache/server-src"
    shutil.rmtree(tree, ignore_errors=True)
    tree.mkdir(parents=True)
    source = subprocess.run(["git", "-C", str(src), "archive", "--format=tar", head],
                            check=True, stdout=subprocess.PIPE).stdout
    with tarfile.open(fileobj=io.BytesIO(source)) as tar:
        tar.extractall(tree, filter="data")
    must_match = {"go.mod", "go.sum", "cmd/server/openapi/docs.go"}
    matched, ui = set(), 0
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            name = member.name.removeprefix("./")
            if name in must_match and member.isfile():
                if tar.extractfile(member).read() != (tree / name).read_bytes():
                    raise ValueError(f"release archive differs from patched tree: {name}")
                matched.add(name)
            elif name.startswith("web/dist/") and member.isfile():
                target = tree / name
                if ".." in Path(name).parts:
                    raise ValueError(f"unsafe archive path {name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(tar.extractfile(member).read())
                ui += 1
    if matched != must_match or not (tree / "web/dist/index.html").exists():
        raise ValueError("release archive lacks expected sources or web UI")
    log("server tree ready; ui files", ui)
    return tree


def build_binary(cwd: Path, env: dict, out: Path, package: str, version: str, cgo: bool) -> str:
    out.parent.mkdir(parents=True, exist_ok=True)
    ldflags = f'-s -w -extldflags "-static" -X {GO_PKG}/version.Version={version}'
    command = ["go", "build"]
    if cgo:
        command += ["-tags", SERVER_TAGS]
        ldflags = "-linkmode external " + ldflags
    command += ["-ldflags", ldflags, "-o", str(out), f"{GO_PKG}/cmd/{package}"]
    subprocess.run(command, cwd=cwd, check=True, env=dict(env, CGO_ENABLED="1" if cgo else "0"))
    elf = subprocess.run(["readelf", "-l", str(out)], check=True, text=True, stdout=subprocess.PIPE).stdout
    if "INTERP" in elf:
        raise ValueError(f"{out.name} is not statically linked")
    reported = subprocess.run([str(out), "--version"], check=True, text=True, stdout=subprocess.PIPE).stdout.strip()
    if version not in reported:
        raise ValueError(f"{out.name} reports {reported!r}")
    return sha256(out.read_bytes())


def write_context(ctx: Path, base: str, binary: str, version_label: str, head: str, binary_sha: str) -> None:
    (ctx / "Dockerfile").write_text(
        f"FROM {base}\n"
        f"COPY --chmod=0755 dist/{binary} /bin/{binary.removesuffix('-linux-amd64')}\n"
        f'LABEL org.opencontainers.image.version="{version_label}" \\\n'
        f'      io.bolens.woodpecker.source-revision="{head}" \\\n'
        f'      io.bolens.woodpecker.binary-sha256="{binary_sha}"\n')


def cmd_prepare(args: argparse.Namespace) -> None:
    if not VERSION_RE.match(args.version):
        sys.exit("--version must look like 3.21.0")
    work = Path(args.workdir).expanduser().resolve()
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    patches = sorted(Path(args.patches).glob("*.patch"))
    src = work / "src"
    head = port_patches(src, args.version, patches, args.upstream)
    log("source", head, f"({len(patches)} patches)")
    env = go_env(work, args.go)
    packages = touched_go_packages([p.read_text() for p in patches])
    if packages and not args.skip_tests:
        log("go test", *packages)
        subprocess.run(["go", "test", "-count=1", *packages], cwd=src, check=True, env=env)
    archive = fetch_release_archive(work, args.version, args.archive_sha256)
    tree = server_build_tree(work, src, head, archive)
    short = head[:12]
    agent_version = f"{args.version}+local.{head[:7]}"
    server_sha = build_binary(tree, env, work / "server-ctx/dist/woodpecker-server-linux-amd64",
                              "server", args.version, cgo=True)
    agent_sha = build_binary(src, env, work / "agent-ctx/dist/woodpecker-agent-linux-amd64",
                             "agent", agent_version, cgo=False)
    server_base = args.server_base or f"docker.io/{SERVER_REPO}:v{args.version}@{registry_digest(SERVER_REPO, 'v' + args.version)}"
    agent_base = args.agent_base or f"docker.io/{AGENT_REPO}:v{args.version}@{registry_digest(AGENT_REPO, 'v' + args.version)}"
    write_context(work / "server-ctx", server_base, "woodpecker-server-linux-amd64",
                  f"{args.version}+local.{head[:7]}", head, server_sha)
    write_context(work / "agent-ctx", agent_base, "woodpecker-agent-linux-amd64", agent_version, head, agent_sha)
    receipt = {
        "version": args.version, "source_revision": head, "patches": [p.name for p in patches],
        "go": subprocess.run(["go", "version"], check=True, text=True, stdout=subprocess.PIPE, env=env).stdout.strip(),
        "release_archive_sha256": sha256(archive.read_bytes()),
        "server_image": f"localhost/woodpecker-server:{args.version}-local-{short}", "server_base": server_base,
        "server_binary_sha256": server_sha,
        "agent_image": f"localhost/woodpecker-agent:{args.version}-local-{short}", "agent_base": agent_base,
        "agent_binary_sha256": agent_sha, "agent_version": agent_version,
    }
    (work / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    shutil.rmtree(tree, ignore_errors=True)
    log("prepared", work / "receipt.json")
    print(json.dumps(receipt, indent=2))


def cmd_export_patches(args: argparse.Namespace) -> None:
    src = Path(args.src).expanduser().resolve()
    out = Path(args.patches)
    tag = f"v{args.version}"
    for old in out.glob("*.patch"):
        old.unlink()
    git(src, "format-patch", "--quiet", "--zero-commit", "--no-signature", "-o", str(out), f"{tag}..HEAD")
    if args.author:
        for patch in out.glob("*.patch"):
            patch.write_text(re.sub(r"^From: .*$", f"From: {args.author}", patch.read_text(), count=1, flags=re.M))
    log("exported", *sorted(p.name for p in out.glob("*.patch")))


def cmd_set_image(args: argparse.Namespace) -> None:
    path = Path(args.file)
    text, old = set_service_image(path.read_text(), args.service, args.image)
    mode = path.stat().st_mode & 0o7777
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w") as stream:
        stream.write(text)
    os.chmod(temp, mode)
    with contextlib.suppress(AttributeError, PermissionError):
        st = path.stat()
        os.chown(temp, st.st_uid, st.st_gid)
    os.replace(temp, path)
    print(f"{args.service}: {old} -> {args.image}")


# ---------------------------------------------------------------- runner guests

class Guest:
    """Commands in a libvirt guest through the QEMU guest agent."""

    def __init__(self, uri: str, domain: str):
        self.uri, self.domain = uri, domain
        self.env = dict(os.environ)
        self._mux = None
        if uri.startswith("qemu+ssh://"):
            # One multiplexed SSH connection; per-call connections trip sshd rate limits.
            self._mux = tempfile.mkdtemp(prefix="wp-runner-ssh-")
            wrapper = Path(self._mux) / "ssh"
            wrapper.write_text("#!/bin/sh\nexec %s -o ControlMaster=auto -o ControlPath=%s/cm-%%C "
                               "-o ControlPersist=10m \"$@\"\n" % (shutil.which("ssh"), self._mux))
            wrapper.chmod(0o700)
            self.env["PATH"] = self._mux + os.pathsep + self.env["PATH"]

    def close(self) -> None:
        if self._mux:
            host = re.match(r"qemu\+ssh://([^/]+)/", self.uri)
            if host:
                subprocess.run([str(Path(self._mux) / "ssh"), "-O", "exit", host.group(1)],
                               env=self.env, stderr=subprocess.DEVNULL, check=False)
            shutil.rmtree(self._mux, ignore_errors=True)

    def agent(self, payload: dict, timeout: int = 60):
        out = subprocess.run(["virsh", "-c", self.uri, "qemu-agent-command", self.domain, "--timeout", str(timeout),
                              json.dumps(payload)], check=True, text=True, stdout=subprocess.PIPE,
                             env=self.env, timeout=timeout + 30).stdout
        return json.loads(out)["return"]

    def sh(self, command: str, timeout: int = 600, check: bool = True) -> str:
        pid = self.agent({"execute": "guest-exec", "arguments": {
            "path": "/bin/sh", "arg": ["-c", command], "capture-output": True}})["pid"]
        deadline = time.time() + timeout
        while True:
            status = self.agent({"execute": "guest-exec-status", "arguments": {"pid": pid}})
            if status.get("exited"):
                break
            if time.time() > deadline:
                raise TimeoutError(f"guest command timed out: {command[:60]}")
            time.sleep(1.5)
        out = base64.b64decode(status.get("out-data", "")).decode(errors="replace")
        err = base64.b64decode(status.get("err-data", "")).decode(errors="replace")
        if check and status.get("exitcode") != 0:
            raise RuntimeError(f"guest command failed ({status.get('exitcode')}): {command[:80]}\n{out[-600:]}{err[-600:]}")
        return out.strip()

    def put(self, path: str, data: bytes, size: int = 48 * 1024) -> None:
        handle = self.agent({"execute": "guest-file-open", "arguments": {"path": path, "mode": "w"}})
        try:
            for block in chunks(data, size):
                self.agent({"execute": "guest-file-write", "arguments": {
                    "handle": handle, "buf-b64": base64.b64encode(block).decode()}})
        finally:
            self.agent({"execute": "guest-file-close", "arguments": {"handle": handle}})


def runner_stage(guest: Guest, receipt: dict, work: Path) -> str:
    binary = (work / "agent-ctx/dist/woodpecker-agent-linux-amd64").read_bytes()
    if sha256(binary) != receipt["agent_binary_sha256"]:
        raise ValueError("local agent binary does not match receipt")
    stage = f"{GUEST_STAGE}-{receipt['version']}"
    guest.sh(f"rm -rf {stage}/ctx && install -d -m 700 {stage}/ctx/dist")
    guest.put(f"{stage}/agent.gz", gzip.compress(binary, 9))
    guest.sh(f"gunzip -c {stage}/agent.gz > {stage}/ctx/dist/woodpecker-agent-linux-amd64 && rm {stage}/agent.gz")
    got = guest.sh(f"sha256sum {stage}/ctx/dist/woodpecker-agent-linux-amd64 | cut -c1-64")
    if got != receipt["agent_binary_sha256"]:
        raise ValueError("guest copy of agent binary is corrupt")
    guest.put(f"{stage}/ctx/Dockerfile", (work / "agent-ctx/Dockerfile").read_bytes())
    log("build in guest", receipt["agent_image"])
    guest.sh(f"cd {stage}/ctx && docker build -q -t {receipt['agent_image']} . >/dev/null", timeout=900)
    image = guest.sh(f"docker image inspect {receipt['agent_image']} --format '{{{{.Id}}}}'")
    container = guest.sh(f"docker create {image}")
    inside = guest.sh(f"docker cp {container}:/bin/woodpecker-agent - | tar -xO | sha256sum | cut -c1-64; "
                      f"docker rm {container} >/dev/null")
    if inside != receipt["agent_binary_sha256"]:
        raise ValueError("guest image contains an unexpected agent binary")
    log("staged", image, guest.sh(f"docker run --rm --network none --entrypoint /bin/woodpecker-agent {image} --version"))
    guest.sh(f"rm -rf {stage}/ctx")
    return image


def runner_wait_idle(guest: Guest, minutes: int) -> None:
    deadline, idle = time.time() + minutes * 60, 0
    while time.time() < deadline:
        running = int(guest.sh("docker ps -q --filter name=^wp_ | wc -l"))
        idle = idle + 1 if running == 0 else 0
        if idle >= 2:
            return
        time.sleep(10)
    raise TimeoutError("runner still has workflow containers; pause scheduling on the server first")


def runner_restart(guest: Guest, unit: str, container: str, image: str) -> bool:
    guest.sh(f"systemctl daemon-reload && systemctl restart {shlex.quote(Path(unit).name)}")
    for _ in range(40):
        time.sleep(3)
        state = guest.sh(f"docker inspect {container} --format '{{{{.Image}}}} {{{{.State.Status}}}} "
                         f"{{{{if .State.Health}}}}{{{{.State.Health.Status}}}}{{{{else}}}}none{{{{end}}}}' 2>/dev/null || true",
                         check=False).split()
        if len(state) == 3 and state[0] == image and state[1] == "running" and state[2] in ("healthy", "none"):
            return True
    return False


def cmd_runner(args: argparse.Namespace) -> None:
    work = Path(args.workdir).expanduser().resolve() if args.workdir else None
    receipt = json.loads((work / "receipt.json").read_text()) if work else None
    guest = Guest(args.uri, args.domain)
    try:
        unit_text = guest.sh(f"cat {shlex.quote(args.unit)}")
        current = unit_image_pin(unit_text)
        version = guest.sh(f"docker image inspect {current} --format "
                           "'{{index .Config.Labels \"org.opencontainers.image.version\"}}'", check=False)
        log(args.domain, "pinned", current[:19], version or "?")
        if args.action == "status":
            log(guest.sh(f"docker ps --filter name=^{args.container}$ --format '{{{{.Image}}}} {{{{.Status}}}}'"))
            return
        backup = f"{GUEST_STAGE}-{receipt['version'] if receipt else 'rollback'}/unit.before"
        if args.action == "rollback":
            path = args.backup or backup
            guest.sh(f"test -s {path} && cp -p {path} {args.unit}")
            restored = unit_image_pin(guest.sh(f"cat {shlex.quote(args.unit)}"))
            ok = runner_restart(guest, args.unit, args.container, restored)
            log("rolled back to", restored[:19], "healthy" if ok else "NOT HEALTHY")
            sys.exit(0 if ok else 1)
        if receipt is None:
            sys.exit("--workdir is required for stage/switch")
        if args.action == "stage" or not guest.sh(
                f"docker image inspect {receipt['agent_image']} --format '{{{{.Id}}}}' 2>/dev/null || true", check=False):
            image = runner_stage(guest, receipt, work)
        else:
            image = guest.sh(f"docker image inspect {receipt['agent_image']} --format '{{{{.Id}}}}'")
        if args.action == "stage":
            return
        if image == current:
            log("already on", image[:19])
            return
        runner_wait_idle(guest, args.drain_minutes)
        guest.sh(f"install -d -m 700 {Path(backup).parent} && cp -p {args.unit} {backup}")
        guest.put(f"{args.unit}.new", repin_unit(unit_text, image).encode())
        guest.sh(f"chmod --reference={args.unit} {args.unit}.new && mv {args.unit}.new {args.unit}")
        if runner_restart(guest, args.unit, args.container, image):
            log("switched", current[:19], "->", image[:19],
                guest.sh(f"docker logs --since 2m {args.container} 2>&1 | grep -m1 -o '\"version\":\"[^\"]*\"'", check=False))
            return
        log("agent unhealthy on new image; restoring", current[:19])
        guest.sh(f"cp -p {backup} {args.unit}")
        runner_restart(guest, args.unit, args.container, current)
        sys.exit(1)
    finally:
        guest.close()


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="port patches, test and build binaries and image contexts")
    prep.add_argument("--version", required=True, help="upstream release without v, e.g. 3.21.0")
    prep.add_argument("--workdir", required=True, help="private operation directory (created mode 0700)")
    prep.add_argument("--patches", default=str(PATCHES))
    prep.add_argument("--upstream", default=UPSTREAM)
    prep.add_argument("--go", default="go", help="Go toolchain binary satisfying upstream go.mod")
    prep.add_argument("--archive-sha256", help="override the GitHub release digest lookup")
    prep.add_argument("--server-base", help="override the resolved official server image reference")
    prep.add_argument("--agent-base", help="override the resolved official agent image reference")
    prep.add_argument("--skip-tests", action="store_true")
    prep.set_defaults(func=cmd_prepare)

    export = sub.add_parser("export-patches", help="write a resolved source tree back to ../patches")
    export.add_argument("--version", required=True)
    export.add_argument("--src", required=True)
    export.add_argument("--patches", default=str(PATCHES))
    export.add_argument("--author", help='replace patch authors, e.g. "name <id+name@users.noreply.github.com>"')
    export.set_defaults(func=cmd_export_patches)

    image = sub.add_parser("set-image", help="replace a service image in a Compose file")
    image.add_argument("file")
    image.add_argument("service")
    image.add_argument("image")
    image.set_defaults(func=cmd_set_image)

    runner = sub.add_parser("runner", help="manage the agent inside a libvirt runner guest")
    runner.add_argument("action", choices=["status", "stage", "switch", "rollback"])
    runner.add_argument("--domain", required=True, help="libvirt domain name")
    runner.add_argument("--uri", default="qemu:///system", help="libvirt URI, e.g. qemu+ssh://host/system")
    runner.add_argument("--workdir", help="operation directory from prepare")
    runner.add_argument("--unit", default=DEFAULT_UNIT)
    runner.add_argument("--container", default=DEFAULT_CONTAINER)
    runner.add_argument("--drain-minutes", type=int, default=10)
    runner.add_argument("--backup", help="unit backup path for rollback")
    runner.set_defaults(func=cmd_runner)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
