#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_doc_hook.py: which files it checks, the checks it runs on them, how it
finds vale, and its exit codes.

The checks themselves (vale and the two style tools) are replaced by a stub, so nothing is run,
and nothing is written outside a temporary folder."""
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
import claude_doc_hook as hook  # noqa: E402


class DocHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / '.vale' / 'styles' / 'Google').mkdir(parents=True)
        (self.root / 'docs').mkdir()
        self.doc = self.root / 'docs' / 'page.md'
        self.doc.write_text('# Page\n')
        self.calls = []
        self.failing = set()

    def tearDown(self):
        self.tmp.cleanup()

    def fake_run(self, command, cwd):
        self.calls.append(command)
        name = command[1] if command[0] == sys.executable else command[0]
        return f'{name} failed' if name in self.failing else None

    def run_main(self, payload, vale='/usr/bin/vale'):
        err = io.StringIO()
        with mock.patch.dict(os.environ, {'CLAUDE_PROJECT_DIR': str(self.root)}), \
                mock.patch.object(hook.sys, 'stdin', io.StringIO(json.dumps(payload))), \
                mock.patch.object(hook, 'find_vale', return_value=vale), \
                mock.patch.object(hook, 'run', side_effect=self.fake_run), \
                contextlib.redirect_stderr(err):
            code = hook.main()
        return code, err.getvalue()

    def test_no_file_path(self):
        self.assertEqual(self.run_main({}), (0, ''))

    def test_file_outside_the_repo(self):
        with tempfile.NamedTemporaryFile(suffix='.md') as outside:
            self.assertEqual(self.run_main({'tool_input': {'file_path': outside.name}})[0], 0)
        self.assertEqual(self.calls, [])

    def test_other_file_types_are_ignored(self):
        script = self.root / 'x.sh'
        script.write_text('')
        self.assertEqual(self.run_main({'tool_input': {'file_path': str(script)}})[0], 0)
        self.assertEqual(self.calls, [])

    def test_generated_and_vendored_folders_are_ignored(self):
        for folder in ('site', '.venv', '.vale'):
            path = self.root / folder / 'x.md'
            path.parent.mkdir(exist_ok=True)
            path.write_text('x')
            self.assertEqual(self.run_main({'tool_input': {'file_path': str(path)}})[0], 0, folder)
        self.assertEqual(self.calls, [])

    def test_missing_vale_blocks_with_a_message(self):
        code, err = self.run_main({'tool_input': {'file_path': str(self.doc)}}, vale=None)
        self.assertEqual(code, 2)
        self.assertIn('documentation checks skipped', err)

    def test_missing_style_package_blocks(self):
        (self.root / '.vale' / 'styles' / 'Google').rmdir()
        self.assertEqual(self.run_main({'tool_input': {'file_path': str(self.doc)}})[0], 2)
        self.assertEqual(self.calls, [])

    def test_runs_the_three_checks(self):
        self.assertEqual(self.run_main({'tool_input': {'file_path': str(self.doc)}}), (0, ''))
        self.assertEqual(self.calls, [
            ['/usr/bin/vale', '--output=line', 'docs/page.md'],
            [sys.executable, 'tools/check_doc_style.py', 'docs/page.md'],
            [sys.executable, 'tools/check_doc_links.py', 'docs/page.md'],
        ])

    def test_path_from_the_tool_response(self):
        self.run_main({'tool_response': {'filePath': str(self.doc)}})
        self.assertEqual(len(self.calls), 3)

    def test_failures_are_reported_with_exit_2(self):
        self.failing = {'tools/check_doc_links.py'}
        code, err = self.run_main({'tool_input': {'file_path': str(self.doc)}})
        self.assertEqual(code, 2)
        self.assertIn('docs/page.md does not pass the documentation checks', err)
        self.assertIn('## references are links\ntools/check_doc_links.py failed', err)
        self.assertNotIn('## vale', err)


class FindValeTest(unittest.TestCase):
    def test_vale_on_the_path(self):
        with mock.patch.object(hook.shutil, 'which', side_effect=lambda t: '/bin/vale' if t == 'vale' else None):
            self.assertEqual(hook.find_vale('/repo'), '/bin/vale')

    def test_vale_through_mise(self):
        found = subprocess.CompletedProcess([], 0, stdout='/mise/vale\n', stderr='')
        with mock.patch.object(hook.shutil, 'which', side_effect=lambda t: '/bin/mise' if t == 'mise' else None), \
                mock.patch.object(hook.subprocess, 'run', return_value=found) as run:
            self.assertEqual(hook.find_vale('/repo'), '/mise/vale')
        self.assertEqual(run.call_args.args[0], ['mise', 'which', 'vale'])

    def test_mise_without_vale(self):
        failed = subprocess.CompletedProcess([], 1, stdout='', stderr='not found')
        with mock.patch.object(hook.shutil, 'which', side_effect=lambda t: '/bin/mise' if t == 'mise' else None), \
                mock.patch.object(hook.subprocess, 'run', return_value=failed):
            self.assertIsNone(hook.find_vale('/repo'))

    def test_neither(self):
        with mock.patch.object(hook.shutil, 'which', return_value=None):
            self.assertIsNone(hook.find_vale('/repo'))


class RunTest(unittest.TestCase):
    def test_success_and_failure(self):
        with mock.patch.object(hook.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')):
            self.assertIsNone(hook.run(['vale'], '/'))
        with mock.patch.object(hook.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', '')):
            self.assertEqual(hook.run(['vale'], '/'), 'vale exited with 1')


if __name__ == '__main__':
    unittest.main()
