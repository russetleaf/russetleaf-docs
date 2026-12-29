#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_timew_hook.py: the Timewarrior line it adds to Claude's context, the
resume after the idle job's stop, and the end of a hold.

Timewarrior is replaced by a stub, so it is never run, and the state files live in a temporary
folder."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claude_timew_hook as hook  # noqa: E402

HOOK = Path(__file__).resolve().parents[1] / 'claude_timew_hook.py'


class FakeTimew:
    """Answers `timew get ...` from a dict and records every call; None means the command failed."""

    def __init__(self, answers=None, start_ok=True):
        self.answers = answers or {}
        self.start_ok = start_ok
        self.calls = []

    def __call__(self, *args):
        self.calls.append(args)
        if args[0] == 'start':
            return '' if self.start_ok else None
        return self.answers.get(args[1]) if args[0] == 'get' else None


class TimewHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        state = Path(self.tmp.name)
        self.state_file = state / 'timew-idle-stopped'
        self.hold_file = state / 'timew-idle-hold'
        patches = [mock.patch.object(hook, 'STATE_FILE', self.state_file),
                   mock.patch.object(hook, 'HOLD_FILE', self.hold_file)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def context(self, fake, installed=True):
        out = io.StringIO()
        with mock.patch.object(hook, 'timew', fake), \
                mock.patch.object(hook.shutil, 'which', return_value='/usr/bin/timew' if installed else None), \
                contextlib.redirect_stdout(out):
            hook.main()
        data = json.loads(out.getvalue())
        self.assertEqual(data['hookSpecificOutput']['hookEventName'], 'UserPromptSubmit')
        return data['hookSpecificOutput']['additionalContext']

    def test_not_installed(self):
        self.assertIn('Timewarrior: not installed', self.context(FakeTimew(), installed=False))

    def test_no_database(self):
        self.assertIn('Timewarrior: no database yet', self.context(FakeTimew()))

    def test_tracking(self):
        fake = FakeTimew({'dom.active': '1', 'dom.active.tag.1': '7.8', 'dom.active.start': '2026-12-29T09:00:00'})
        ctx = self.context(fake)
        self.assertIn("Timewarrior: tracking '7.8' since 2026-12-29T09:00:00 (New York time)", ctx)
        self.assertFalse(any(c[0] == 'start' for c in fake.calls))

    def test_tracking_without_a_tag(self):
        ctx = self.context(FakeTimew({'dom.active': '1'}))
        self.assertIn("tracking 'untagged' since an unknown time", ctx)

    def test_nothing_tracked(self):
        self.assertIn('Timewarrior: nothing is being tracked', self.context(FakeTimew({'dom.active': '0'})))

    def test_hold_ends_with_the_message(self):
        self.hold_file.write_text('')
        ctx = self.context(FakeTimew({'dom.active': '0'}))
        self.assertFalse(self.hold_file.exists())
        self.assertTrue(ctx.startswith('Timewarrior: the hold for work away from the keyboard ended'))

    def test_resume_after_the_idle_stop(self):
        self.state_file.write_text('2026-12-29T09:15:00\n7.8\nagents\n')
        fake = FakeTimew({'dom.active': '0'})
        ctx = self.context(fake)
        self.assertIn(('start', '7.8', 'agents', ':quiet'), fake.calls)
        self.assertFalse(self.state_file.exists())
        self.assertIn("the idle job stopped '7.8 agents' at 2026-12-29T09:15:00", ctx)

    def test_no_resume_when_started_again_by_hand(self):
        self.state_file.write_text('2026-12-29T09:15:00\n7.8\n')
        fake = FakeTimew({'dom.active': '1', 'dom.active.tag.1': '7.8'})
        ctx = self.context(fake)
        self.assertFalse(self.state_file.exists())
        self.assertFalse(any(c[0] == 'start' for c in fake.calls))
        self.assertNotIn('idle job', ctx)

    def test_failed_start_keeps_the_saved_tags(self):
        self.state_file.write_text('2026-12-29T09:15:00\n7.8\n')
        self.context(FakeTimew({'dom.active': '0'}, start_ok=False))
        self.assertTrue(self.state_file.exists())

    def test_saved_file_without_tags_starts_nothing(self):
        self.state_file.write_text('2026-12-29T09:15:00\n')
        fake = FakeTimew({'dom.active': '0'})
        self.context(fake)
        self.assertFalse(any(c[0] == 'start' for c in fake.calls))

    def test_no_resume_when_timew_is_missing(self):
        self.state_file.write_text('2026-12-29T09:15:00\n7.8\n')
        self.context(FakeTimew(), installed=False)
        self.assertTrue(self.state_file.exists())


class TimewTest(unittest.TestCase):
    def test_output_on_success(self):
        done = subprocess.CompletedProcess([], 0, stdout='1\n', stderr='')
        with mock.patch.object(hook.subprocess, 'run', return_value=done) as run:
            self.assertEqual(hook.timew('get', 'dom.active'), '1')
        self.assertEqual(run.call_args.args[0], ['timew', 'get', 'dom.active'])
        self.assertIs(run.call_args.kwargs['stdin'], subprocess.DEVNULL)

    def test_none_on_failure_or_error(self):
        failed = subprocess.CompletedProcess([], 255, stdout='', stderr='no db')
        with mock.patch.object(hook.subprocess, 'run', return_value=failed):
            self.assertIsNone(hook.timew('get', 'dom.active'))
        with mock.patch.object(hook.subprocess, 'run', side_effect=subprocess.TimeoutExpired('timew', 5)):
            self.assertIsNone(hook.timew('get', 'dom.active'))
        with mock.patch.object(hook.subprocess, 'run', side_effect=OSError):
            self.assertIsNone(hook.timew('get', 'dom.active'))


class ProcessTest(unittest.TestCase):
    def test_without_timew_on_the_path_it_still_exits_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = subprocess.run([sys.executable, str(HOOK)], stdin=subprocess.DEVNULL,
                                 env={'PATH': tmp, 'XDG_STATE_HOME': tmp, 'HOME': tmp},
                                 capture_output=True, text=True, timeout=10, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn('not installed', json.loads(res.stdout)['hookSpecificOutput']['additionalContext'])


if __name__ == '__main__':
    unittest.main()
