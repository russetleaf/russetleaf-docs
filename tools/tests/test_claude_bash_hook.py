#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_bash_hook.py: which files it checks, the checks it runs on them, and
its exit codes.

The checks themselves (shellcheck, shfmt, bats) are replaced by a stub, so nothing is run, and
nothing is written outside a temporary folder."""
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
import claude_bash_hook as hook  # noqa: E402

HOOK = Path(__file__).resolve().parents[1] / 'claude_bash_hook.py'


class BashHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / 'scripts' / 'area' / 'tests').mkdir(parents=True)
        self.script = self.root / 'scripts' / 'area' / 'example.sh'
        self.script.write_text('#!/usr/bin/env bash\n')
        self.calls = []
        self.failing = set()

    def tearDown(self):
        self.tmp.cleanup()

    def fake_run(self, command, cwd):
        self.calls.append(command)
        return f'{command[0]} failed' if command[0] in self.failing else None

    def run_main(self, payload, which=lambda tool: f'/usr/bin/{tool}'):
        err = io.StringIO()
        with mock.patch.dict(os.environ, {'CLAUDE_PROJECT_DIR': str(self.root)}), \
                mock.patch.object(hook.sys, 'stdin', io.StringIO(json.dumps(payload))), \
                mock.patch.object(hook.shutil, 'which', side_effect=which), \
                mock.patch.object(hook, 'run', side_effect=self.fake_run), \
                contextlib.redirect_stderr(err):
            code = hook.main()
        return code, err.getvalue()

    def test_no_file_path(self):
        self.assertEqual(self.run_main({'tool_input': {}}), (0, ''))
        self.assertEqual(self.calls, [])

    def test_file_outside_the_repo(self):
        with tempfile.NamedTemporaryFile(suffix='.sh') as outside:
            self.assertEqual(self.run_main({'tool_input': {'file_path': outside.name}})[0], 0)
        self.assertEqual(self.calls, [])

    def test_other_file_types_are_ignored(self):
        doc = self.root / 'notes.md'
        doc.write_text('# Notes\n')
        self.assertEqual(self.run_main({'tool_input': {'file_path': str(doc)}})[0], 0)
        self.assertEqual(self.calls, [])

    def test_deleted_file_is_ignored(self):
        missing = self.root / 'gone.sh'
        self.assertEqual(self.run_main({'tool_input': {'file_path': str(missing)}})[0], 0)
        self.assertEqual(self.calls, [])

    def test_missing_tools_block_with_a_message(self):
        code, err = self.run_main({'tool_input': {'file_path': str(self.script)}},
                                  which=lambda tool: None if tool == 'shfmt' else f'/usr/bin/{tool}')
        self.assertEqual(code, 2)
        self.assertIn('bash checks skipped: shfmt not installed', err)
        self.assertEqual(self.calls, [])

    def test_script_runs_the_three_checks_and_its_bats_test(self):
        (self.root / 'scripts' / 'area' / 'tests' / 'example.bats').write_text('')
        code, err = self.run_main({'tool_input': {'file_path': str(self.script)}})
        self.assertEqual((code, err), (0, ''))
        rel = 'scripts/area/example.sh'
        self.assertEqual(self.calls, [
            ['shellcheck', '-x', rel],
            ['shfmt', '-d', '-i', '2', '-ci', rel],
            [sys.executable, 'tools/check_bash_style.py', rel],
            ['bats', 'scripts/area/tests/example.bats'],
        ])

    def test_script_without_a_test_runs_no_bats(self):
        self.run_main({'tool_input': {'file_path': str(self.script)}})
        self.assertNotIn('bats', [c[0] for c in self.calls])

    def test_bats_file_runs_only_itself(self):
        bats = self.root / 'scripts' / 'area' / 'tests' / 'example.bats'
        bats.write_text('')
        self.assertEqual(self.run_main({'tool_input': {'file_path': str(bats)}})[0], 0)
        self.assertEqual(self.calls, [['bats', 'scripts/area/tests/example.bats']])

    def test_path_from_the_tool_response(self):
        self.run_main({'tool_response': {'filePath': str(self.script)}})
        self.assertEqual(self.calls[0][0], 'shellcheck')

    def test_failures_are_reported_with_exit_2(self):
        (self.root / 'scripts' / 'area' / 'tests' / 'example.bats').write_text('')
        self.failing = {'shellcheck', 'bats'}
        code, err = self.run_main({'tool_input': {'file_path': str(self.script)}})
        self.assertEqual(code, 2)
        self.assertIn('scripts/area/example.sh does not pass the bash checks', err)
        self.assertIn('## shellcheck\nshellcheck failed', err)
        self.assertIn('## bats (scripts/area/tests/example.bats)\nbats failed', err)
        self.assertNotIn('## shfmt', err)


class RunTest(unittest.TestCase):
    def test_success_returns_none(self):
        done = subprocess.CompletedProcess([], 0, stdout='fine', stderr='')
        with mock.patch.object(hook.subprocess, 'run', return_value=done):
            self.assertIsNone(hook.run(['x'], '/'))

    def test_failure_returns_its_output(self):
        failed = subprocess.CompletedProcess([], 1, stdout='out\n', stderr='err\n')
        with mock.patch.object(hook.subprocess, 'run', return_value=failed):
            self.assertEqual(hook.run(['x'], '/'), 'out\nerr')

    def test_silent_failure_names_the_command(self):
        failed = subprocess.CompletedProcess([], 3, stdout='', stderr='')
        with mock.patch.object(hook.subprocess, 'run', return_value=failed):
            self.assertEqual(hook.run(['shfmt', '-d'], '/'), 'shfmt exited with 3')


class ProcessTest(unittest.TestCase):
    def test_runs_as_a_hook_and_ignores_a_markdown_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Path(tmp) / 'a.md'
            doc.write_text('x')
            res = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({'tool_input': {'file_path': str(doc)}}),
                                 env={**os.environ, 'CLAUDE_PROJECT_DIR': tmp}, capture_output=True, text=True,
                                 timeout=10, check=False)
        self.assertEqual((res.returncode, res.stderr), (0, ''))


if __name__ == '__main__':
    unittest.main()
