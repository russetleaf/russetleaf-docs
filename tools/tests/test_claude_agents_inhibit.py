# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_agents_inhibit.py: the unit that keeps the workstation awake.

Every system command is replaced by a mock, so the tests never start a unit or take a
lock on the machine they run on.
"""
import io
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claude_agents_inhibit as hook  # noqa: E402


def completed(code):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout='', stderr='')


class AgentsInhibitTest(unittest.TestCase):
    def setUp(self):
        which = mock.patch.object(hook.shutil, 'which', return_value='/usr/bin/x')
        self.which = which.start()
        self.addCleanup(which.stop)

    def run_main(self, codes):
        """Run main() with each command returning the next code; return calls and stderr."""
        stderr = io.StringIO()
        with mock.patch.object(hook.subprocess, 'run',
                               side_effect=[completed(c) for c in codes]) as run, \
                mock.patch.object(sys, 'stdin', io.StringIO('{"source": "startup"}')), \
                mock.patch.object(sys, 'stderr', stderr):
            self.assertEqual(hook.main(), 0)
        return [c.args[0] for c in run.call_args_list], stderr.getvalue()

    def test_the_lock_blocks_sleep_and_idle_for_twelve_hours(self):
        cmd = hook.inhibit_command()
        self.assertEqual(cmd[:2], ['systemd-run', '--user'])
        self.assertIn('--unit=rl-agents-inhibit.service', cmd)
        inhibit = cmd[cmd.index('systemd-inhibit'):]
        self.assertEqual(inhibit, [
            'systemd-inhibit', '--what=sleep:idle', '--who=russetleaf-agents',
            '--why=Background agents running', '--mode=block', '--no-ask-password',
            'sleep', '12h'])
        self.assertNotIn('sudo', cmd)

    def test_a_running_unit_is_stopped_then_started_again(self):
        calls, stderr = self.run_main([0, 0, 0])
        self.assertEqual(calls[0], ['systemctl', '--user', 'stop', 'rl-agents-inhibit.service'])
        self.assertEqual(calls[1],
                         ['systemctl', '--user', 'reset-failed', 'rl-agents-inhibit.service'])
        self.assertEqual(calls[2], hook.inhibit_command())
        self.assertEqual(stderr, '')

    def test_no_unit_yet_still_starts_one_without_a_warning(self):
        # systemctl stop and reset-failed fail (exit 5) when the unit is not loaded
        calls, stderr = self.run_main([5, 1, 0])
        self.assertEqual(len(calls), 3)
        self.assertEqual(stderr, '')

    def test_a_failed_start_warns_and_still_exits_0(self):
        _, stderr = self.run_main([0, 0, 1])
        self.assertIn('was not taken (systemd-run exited 1)', stderr)

    def test_without_systemd_it_warns_and_runs_nothing(self):
        self.which.return_value = None
        calls, stderr = self.run_main([])
        self.assertEqual(calls, [])
        self.assertIn('systemd-run or systemctl not found', stderr)

    def test_a_command_that_hangs_counts_as_a_failure(self):
        with mock.patch.object(hook.subprocess, 'run',
                               side_effect=subprocess.TimeoutExpired('x', 10)):
            self.assertIsNone(hook.run(['systemctl']))
            self.assertEqual(hook.refresh(), 'systemd-run exited None')


if __name__ == '__main__':
    unittest.main()
