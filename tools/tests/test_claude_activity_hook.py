# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_activity_hook.py: the activity file each session writes."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / 'claude_activity_hook.py'


class ActivityHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {**os.environ, 'XDG_STATE_HOME': self.tmp.name}
        self.dir = Path(self.tmp.name) / 'russetleaf' / 'claude-activity'

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, state, payload):
        stdin = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.run([sys.executable, str(HOOK), state], input=stdin, env=self.env,
                              capture_output=True, text=True, timeout=10, check=False)

    def test_busy_then_done_for_a_session(self):
        before = int(time.time())
        res = self.run_hook('busy', {'session_id': 'abc-123'})
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.stdout, '')
        state, epoch = (self.dir / 'abc-123').read_text().split()
        self.assertEqual(state, 'busy')
        self.assertGreaterEqual(int(epoch), before)
        self.run_hook('done', {'session_id': 'abc-123'})
        self.assertEqual((self.dir / 'abc-123').read_text().split()[0], 'done')

    def test_each_session_has_its_own_file(self):
        self.run_hook('busy', {'session_id': 'one'})
        self.run_hook('done', {'session_id': 'two'})
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ['one', 'two'])

    def test_session_id_is_made_safe_for_a_file_name(self):
        self.run_hook('busy', {'session_id': '../../etc/passwd'})
        self.assertEqual([p.name for p in self.dir.iterdir()], ['______etc_passwd'])

    def test_unknown_state_writes_nothing(self):
        res = self.run_hook('maybe', {'session_id': 'abc'})
        self.assertEqual(res.returncode, 0)
        self.assertFalse(self.dir.exists())

    def test_bad_input_still_exits_0(self):
        res = self.run_hook('busy', 'not json')
        self.assertEqual(res.returncode, 0)
        self.assertEqual((self.dir / 'unknown').read_text().split()[0], 'busy')

    def test_files_older_than_a_day_are_removed(self):
        self.dir.mkdir(parents=True)
        old = self.dir / 'old-session'
        old.write_text('done 1\n')
        two_days_ago = time.time() - 2 * 24 * 60 * 60
        os.utime(old, (two_days_ago, two_days_ago))
        self.run_hook('busy', {'session_id': 'new'})
        self.assertFalse(old.exists())
        self.assertTrue((self.dir / 'new').exists())


if __name__ == '__main__':
    unittest.main()
