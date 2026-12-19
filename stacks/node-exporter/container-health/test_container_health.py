"""container-health.sh fixtures with a fake docker binary; no daemon needed."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("container-health.sh")
FAKE = """#!/bin/sh
[ "$1" = info ] && exit {info}
printf '%s\\n' {lines}
exit 1
"""


class ContainerHealthTests(unittest.TestCase):
    def run_script(self, lines, names, *markers, info=0):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (tmp / "bin").mkdir()
        (tmp / "out").mkdir()
        docker = tmp / "bin" / "docker"
        docker.write_text(FAKE.format(info=info, lines=" ".join(f"'{l}'" for l in lines)))
        docker.chmod(0o755)
        (tmp / "list").write_text("\n".join(names) + "\n")
        env = dict(os.environ, PATH=f"{tmp / 'bin'}:{os.environ['PATH']}")
        proc = subprocess.run(["bash", str(SCRIPT), str(tmp / "list"), str(tmp / "out"),
                               *[m.format(tmp=tmp) for m in markers]],
                              env=env, capture_output=True, text=True, check=False)
        prom = tmp / "out" / "container_health.prom"
        return proc, prom.read_text() if prom.exists() else None

    def test_running_healthy_or_no_healthcheck_is_up(self):
        proc, out = self.run_script(["/a running healthy", "/b running none", "/c exited none",
                                     "/d running unhealthy", "/e paused none"],
                                    ["a", "b # note", "c", "d", "e", "f"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for name, value in dict(a=1, b=1, c=0, d=0, e=0, f=0).items():
            self.assertIn(f'homelab_container_up{{container="{name}"}} {value}\n', out)
        self.assertIn('state="missing",health="unknown"', out)
        self.assertIn("homelab_container_report_timestamp_seconds ", out)

    def test_markers_report_presence(self):
        proc, out = self.run_script(["/a running none"], ["a"],
                                    "present={tmp}/list", "absent={tmp}/nothing")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('homelab_marker_present{marker="present"} 1', out)
        self.assertIn('homelab_marker_present{marker="absent"} 0', out)

    def test_unreachable_daemon_leaves_no_fresh_file(self):
        proc, out = self.run_script([], ["a"], info=1)
        self.assertEqual(proc.returncode, 1)
        self.assertIsNone(out)

    def test_bad_marker_and_empty_list_refused(self):
        proc, out = self.run_script(["/a running none"], ["a"], "Bad-Name={tmp}/list")
        self.assertEqual(proc.returncode, 2)
        self.assertIsNone(out)
        proc, out = self.run_script([], ["# only a comment"])
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
