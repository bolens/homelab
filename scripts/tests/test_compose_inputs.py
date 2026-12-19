"""Exercise the recorded Compose input guard against a fake Docker CLI."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[2] / "scripts/check-compose-inputs.py"

FAKE_DOCKER = r"""#!/usr/bin/env python3
import json, os, sys
state = json.load(open(os.environ["FAKE_STATE"]))
args = sys.argv[1:]
if args[0] == "ps":
    print("\n".join(c["Id"] for c in state["containers"]
                    if "--all" in args or c["State"]["Running"]))
elif args[0] == "inspect":
    print(json.dumps([c for c in state["containers"] if c["Id"] in args[1:]]))
elif args[0] == "compose":
    project = args[args.index("-p") + 1]
    for service, value in state["owner_hashes"].get(project, {}).items():
        print(service, value)
else:
    sys.exit(3)
"""


def container(cid, project, service, config_files, env_files="", running=True,
              config_hash="h1", image="example/app:1", mounts=()):
    labels = {
        "com.docker.compose.project": project,
        "com.docker.compose.service": service,
        "com.docker.compose.config-hash": config_hash,
    }
    if config_files is not None:
        labels["com.docker.compose.project.config_files"] = config_files
    if env_files:
        labels["com.docker.compose.project.environment_file"] = env_files
    return {
        "Id": cid,
        "Name": f"/{project}-{service}",
        "State": {"Running": running, "Status": "running" if running else "exited"},
        "Config": {"Image": image, "Labels": labels},
        "Mounts": list(mounts),
    }


class ComposeInputGuardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.docker = self.root / "docker"
        self.docker.write_text(FAKE_DOCKER)
        self.docker.chmod(0o755)
        self.state = self.root / "state.json"
        self.present = self.root / "present.yml"
        self.present.write_text("services: {}\n")
        self.arcane_data = self.root / "arcane-data"
        (self.arcane_data / "projects").mkdir(parents=True)

    def run_guard(self, containers, *extra, owner_hashes=None):
        self.state.write_text(json.dumps({"containers": containers, "owner_hashes": owner_hashes or {}}))
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--docker", str(self.docker), "--json", *extra],
            capture_output=True, text=True, env={"FAKE_STATE": str(self.state), "PATH": "/usr/bin:/bin"},
        )
        report = json.loads(result.stdout) if result.stdout.strip().startswith("{") else None
        return result.returncode, report, result

    def arcane_manager(self):
        return container(
            "arcane", "arcane", "arcane", str(self.present), image="ghcr.io/getarcaneapp/manager:v3",
            mounts=[{"Destination": "/app/data", "Source": str(self.arcane_data)}],
        )

    def test_present_inputs_pass(self):
        code, report, _ = self.run_guard([container("a", "app", "web", str(self.present))])
        self.assertEqual(code, 0)
        self.assertEqual(report["problems"], 0)

    def test_missing_input_fails_and_names_path(self):
        missing = str(self.root / "gone" / "compose.json")
        code, report, _ = self.run_guard([container("a", "app", "web", f"{self.present},{missing}")])
        self.assertEqual(code, 1)
        inputs = report["projects"][0]["inputs"]
        self.assertIn({"kind": "config", "recorded": missing, "host": missing, "status": "missing"}, inputs)

    def test_stopped_containers_only_with_all(self):
        missing = str(self.root / "gone.yml")
        stopped = container("a", "app", "web", missing, running=False)
        self.assertEqual(self.run_guard([stopped])[0], 0)
        self.assertEqual(self.run_guard([stopped], "--all")[0], 1)

    def test_unrecorded_project_fails(self):
        code, report, _ = self.run_guard([container("a", "app", "web", None)])
        self.assertEqual(code, 1)
        self.assertEqual(report["projects"][0]["inputs"][0]["status"], "unrecorded")

    def test_arcane_paths_map_through_manager_mount(self):
        project = self.arcane_data / "projects" / "app"
        project.mkdir()
        (project / "compose.yaml").write_text("services: {}\n")
        code, report, _ = self.run_guard([
            self.arcane_manager(),
            container("a", "app", "web", "/app/data/projects/app/compose.yaml"),
        ])
        self.assertEqual(code, 0, report)
        entry = [p for p in report["projects"] if p["project"] == "app"][0]
        self.assertEqual(entry["inputs"][0]["host"], str(project / "compose.yaml"))

    def test_other_app_data_mounts_are_not_used_for_mapping(self):
        other = container("o", "other", "svc", str(self.present),
                          mounts=[{"Destination": "/app/data", "Source": str(self.root / "elsewhere")}])
        code, report, _ = self.run_guard([other, container("a", "app", "web", "/app/data/x.yml")])
        self.assertEqual(code, 1)
        self.assertEqual(report["maps"], [])

    def test_owner_directory_covers_stale_labels(self):
        owner = self.arcane_data / "projects" / "app"
        owner.mkdir()
        (owner / "compose.yaml").write_text("services: {}\n")
        stale = container("a", "app", "web", str(self.root / "old" / "compose.json"), config_hash="h1")
        code, report, _ = self.run_guard([self.arcane_manager(), stale])
        self.assertEqual(code, 0, report)
        entry = [p for p in report["projects"] if p["project"] == "app"][0]
        self.assertEqual(entry["owner"], str(owner / "compose.yaml"))
        self.assertEqual(entry["owner_hash"], "unchecked")

    def test_verify_hash_accepts_matching_owner_and_rejects_drift(self):
        owner_root = self.root / "standalone"
        (owner_root / "app").mkdir(parents=True)
        (owner_root / "app" / "compose.yaml").write_text("services: {}\n")
        stale = container("a", "app", "web", str(self.root / "old.json"), config_hash="h1")
        args = ("--owner-root", str(owner_root), "--verify-hash", "--no-auto-map")
        code, report, _ = self.run_guard([stale], *args, owner_hashes={"app": {"web": "h1"}})
        self.assertEqual(code, 0, report)
        code, report, _ = self.run_guard([stale], *args, owner_hashes={"app": {"web": "other"}})
        self.assertEqual(code, 1)
        self.assertEqual(report["projects"][0]["owner_hash"], "drift")

    def bind_args(self, fstab_points=(), mounted=()):
        fstab = self.root / "fstab"
        fstab.write_text("".join(f"share:/x {p} nfs defaults 0 0\n" for p in fstab_points))
        mountinfo = self.root / "mountinfo"
        mountinfo.write_text("".join(f"1 2 0:1 / {p} rw - nfs share:/x rw\n" for p in mounted))
        return ("--fstab", str(fstab), "--mountinfo", str(mountinfo))

    @staticmethod
    def bind(source, target="/app/secret"):
        return {"Type": "bind", "Source": str(source), "Destination": target}

    def test_present_bind_source_passes(self):
        app = container("a", "app", "web", str(self.present), mounts=[self.bind(self.present)])
        code, report, _ = self.run_guard([app], *self.bind_args())
        self.assertEqual(code, 0, report)
        self.assertNotIn("binds", report["projects"][0])

    def test_missing_bind_source_fails_even_with_owner(self):
        owner = self.arcane_data / "projects" / "app"
        owner.mkdir()
        (owner / "compose.yaml").write_text("services: {}\n")
        gone = self.root / "op-20261106" / ".secret"
        stale = container("a", "app", "web", str(self.root / "old.json"), mounts=[self.bind(gone)])
        code, report, _ = self.run_guard([self.arcane_manager(), stale], *self.bind_args())
        self.assertEqual(code, 1)
        entry = [p for p in report["projects"] if p["project"] == "app"][0]
        self.assertEqual(entry["binds"], [{"source": str(gone), "target": "/app/secret", "status": "missing"}])

    def test_missing_source_under_unmounted_share_is_reported_as_unmounted(self):
        share = self.root / "nas"
        share.mkdir()
        media = share / "media" / "library"
        app = container("a", "app", "web", str(self.present), mounts=[self.bind(media, "/data")])
        code, report, _ = self.run_guard([app], *self.bind_args(fstab_points=[share]))
        self.assertEqual(code, 1)
        self.assertEqual(report["projects"][0]["binds"][0]["status"], "unmounted")
        code, report, _ = self.run_guard([app], *self.bind_args(fstab_points=[share], mounted=[share]))
        self.assertEqual(report["projects"][0]["binds"][0]["status"], "missing")

    def test_dated_operation_folders_warn_and_fail_only_when_strict(self):
        dated = self.root / "infisical-rollout-20261106"
        dated.mkdir()
        (dated / "app.env").write_text("A=1\n")
        (dated / ".secret").write_text("x")
        app = container("a", "app", "web", str(self.present), env_files=str(dated / "app.env"),
                        mounts=[self.bind(dated / ".secret")])
        code, report, _ = self.run_guard([app], *self.bind_args())
        self.assertEqual(code, 0, report)
        self.assertEqual(report["warnings"], 1)
        self.assertEqual({d["kind"] for d in report["projects"][0]["dated"]}, {"env", "bind"})
        code, report, _ = self.run_guard([app], "--strict", *self.bind_args())
        self.assertEqual(code, 1)

    def test_owned_project_stale_labels_are_not_dated_warnings(self):
        owner = self.arcane_data / "projects" / "app"
        owner.mkdir()
        (owner / "compose.yaml").write_text("services: {}\n")
        dated = self.root / "old-20261106"
        dated.mkdir()
        (dated / "compose.json").write_text("{}")
        (self.root / "old-20261106" / "x.yml").write_text("")
        stale = container("a", "app", "web", f"{dated / 'compose.json'},{self.root / 'gone.yml'}")
        code, report, _ = self.run_guard([self.arcane_manager(), stale], *self.bind_args())
        self.assertEqual(code, 0, report)
        self.assertEqual(report["warnings"], 0)
        current = container("a", "app", "web", str(dated / "compose.json"))
        code, report, _ = self.run_guard([self.arcane_manager(), current], *self.bind_args())
        self.assertEqual(report["warnings"], 0, report)

    def test_skip_binds_checks_only_compose_inputs(self):
        app = container("a", "app", "web", str(self.present), mounts=[self.bind(self.root / "gone")])
        self.assertEqual(self.run_guard([app], "--skip-binds")[0], 0)

    def test_ignore_skips_project(self):
        missing = str(self.root / "gone.yml")
        code, report, _ = self.run_guard([container("a", "minio", "minio", missing)], "--ignore", "minio")
        self.assertEqual(code, 0)
        self.assertEqual(report["projects"], [])


if __name__ == "__main__":
    unittest.main()
