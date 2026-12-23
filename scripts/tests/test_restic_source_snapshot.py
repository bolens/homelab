"""Run the real snapshot script against stubbed host commands."""
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / 'stacks/restic/source-snapshot/restic-source-snapshot.sh'

DOCKER = r'''#!/bin/bash
echo "docker $*" >> "$LOG"
case "$1" in
    inspect) echo true ;;
    top)
        [ "${TOP_FAILS:-}" ] && exit 1
        n=$(grep -c '^docker top' "$LOG")
        echo 'PID COMMAND'; echo '10 go-cron'
        [ "${ZOMBIE:-}" ] && echo '12 restic <defunct>'
        [ "$n" -ge "${BUSY_FROM:-99}" ] && echo '11 restic'
        exit 0 ;;
    exec)
        case "$*" in
            *backup.lock) [ "${LOCKED:-}" ] ;;
            *) stat -c %d "$RESTIC_SOURCE_SNAPSHOT_ROOT/appdata" ;;
        esac ;;
esac
'''
BTRFS = r'''#!/bin/bash
echo "btrfs $*" >> "$LOG"
case "$*" in
    *'subvolume snapshot'*) mkdir -p "${@: -1}/docker-volumes" ;;
    *'subvolume delete'*) rm -rf "${@: -1}" ;;
esac
'''
FINDMNT = '#!/bin/bash\ncase "$*" in *FSTYPE*) echo btrfs ;; *) echo "$RESTIC_SOURCE_SNAPSHOT_FS" ;; esac\n'


class SourceSnapshot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.fs = base / 'srv'
        (self.fs / 'docker-volumes').mkdir(parents=True)
        self.log = base / 'log'
        self.log.touch()
        commands = base / 'bin'
        commands.mkdir()
        stubs = {'docker': DOCKER, 'btrfs': BTRFS, 'findmnt': FINDMNT, 'mountpoint': '#!/bin/bash\nexit 1\n'}
        stubs.update({name: '#!/bin/bash\n' for name in ('mount', 'umount', 'sync')})
        for name, body in stubs.items():
            (commands / name).write_text(body)
            (commands / name).chmod(0o755)
        self.env = {'PATH': f'{commands}:/usr/bin:/bin', 'LOG': str(self.log),
                    'RESTIC_SOURCE_SNAPSHOT_FS': str(self.fs),
                    'RESTIC_SOURCE_SNAPSHOT_ROOT': str(self.fs / '.restic-source'),
                    'RESTIC_SOURCE_SNAPSHOT_LOCK': str(base / 'lock')}
        self.stamp = self.fs / '.restic-source/state/snapshot.env'

    def go(self, **env):
        result = subprocess.run(['bash', str(SCRIPT)], env={**self.env, **env}, capture_output=True, text=True)
        return result, self.log.read_text()

    def test_idle_container_is_restarted_on_the_new_snapshot(self):
        result, log = self.go()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('docker restart restic', log)
        self.assertTrue(self.stamp.exists())

    def test_scheduled_backup_or_exec_restic_blocks_the_snapshot(self):
        for env in ({'LOCKED': '1'}, {'BUSY_FROM': '1'}, {'TOP_FAILS': '1'}):
            with self.subTest(env=env):
                self.log.write_text('')
                result, log = self.go(**env)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('docker restart', log)
                self.assertNotIn('subvolume snapshot', log)
                self.assertFalse(self.stamp.exists())

    def test_unreaped_restic_does_not_count_as_busy(self):
        result, log = self.go(ZOMBIE='1')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('docker restart restic', log)
        self.assertTrue(self.stamp.exists())

    def test_restic_started_during_the_snapshot_blocks_the_restart(self):
        result, log = self.go(BUSY_FROM='2')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('subvolume snapshot', log)
        self.assertNotIn('docker restart', log)
        # No stamp, so the in-container guard refuses the scheduled backup.
        self.assertFalse(self.stamp.exists())


if __name__ == '__main__':
    unittest.main()
