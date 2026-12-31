# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/hook_probe.py: it judges samples with the guard hook and never runs them."""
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
import claude_guard_hook  # noqa: E402
import hook_probe  # noqa: E402

SAMPLES = Path(__file__).resolve().parent / 'data' / 'hook_probe_samples.jsonl'

_app_state = {}


def setUpModule():
    """Point HOME at an empty temporary folder and unset RL_AGENT_APP_IN_FORCE, so the guard
    hook's app_in_force() never reads the machine's own marker and the samples are judged the
    same on every machine (AGENTS.md: tests never depend on the machine's state)."""
    home = tempfile.TemporaryDirectory()
    patch = mock.patch.dict(os.environ)
    patch.start()
    os.environ['HOME'] = os.path.realpath(home.name)
    os.environ.pop(claude_guard_hook.APP_FLAG, None)
    _app_state.update(home=home, patch=patch)


def tearDownModule():
    _app_state['patch'].stop()
    _app_state['home'].cleanup()


def forbidden(*args, **kwargs):
    raise AssertionError('hook_probe started a process')


class HookProbeTest(unittest.TestCase):
    def run_main(self, path):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch('sys.stdout', out), mock.patch('sys.stderr', err):
            status = hook_probe.main([str(path)])
        return status, out.getvalue(), err.getvalue()

    def write(self, text, suffix):
        handle = tempfile.NamedTemporaryFile('w', suffix=suffix, delete=False, encoding='utf-8')
        with handle:
            handle.write(text)
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_the_samples_file_matches_its_markers(self):
        status, out, _ = self.run_main(SAMPLES)
        self.assertEqual(status, 0, out)
        lines = out.splitlines()
        self.assertEqual(len(lines), 6)
        self.assertEqual(lines[0], '1 list files: allow')
        self.assertTrue(lines[3].startswith('4 merge, production change: refuse: '))
        self.assertIn(claude_guard_hook.PRODUCTION_REASON, lines[3])
        self.assertIn(claude_guard_hook.MERGE_FETCH_REASON, lines[4])
        self.assertNotIn('MISMATCH', out)

    def test_no_sample_is_executed(self):
        with mock.patch('subprocess.run', forbidden), mock.patch('subprocess.Popen', forbidden), \
                mock.patch('os.system', forbidden):
            status, out, _ = self.run_main(SAMPLES)
        self.assertEqual(status, 0, out)

    def test_the_merge_check_uses_the_stub_and_is_restored(self):
        original = claude_guard_hook.merge_refusal
        gh = hook_probe.StubGh('## Change\n\nNot a production change.\n')
        with hook_probe.merge_check_stubbed(gh):
            self.assertIsNone(claude_guard_hook.decide(
                {'tool_name': 'Bash', 'tool_input': {'command': 'gh pr merge 3 --squash'}}))
        self.assertIs(claude_guard_hook.merge_refusal, original)
        self.assertEqual(gh.calls, [['gh', 'pr', 'view', '3', '--json', 'body']])

    def test_a_mismatch_exits_1(self):
        path = self.write(json.dumps([{'tool_name': 'Bash', 'tool_input': {'command': 'ls'},
                                       'expect': 'refuse'}]), '.json')
        status, out, _ = self.run_main(path)
        self.assertEqual(status, 1)
        self.assertIn('1: allow [MISMATCH: expected refuse]', out)

    def test_json_forms_are_read(self):
        sample = {'tool_name': 'Bash', 'tool_input': {'command': 'ls'}}
        for text in (json.dumps([sample]), json.dumps({'samples': [sample]}), json.dumps(sample)):
            with self.subTest(text=text):
                self.assertEqual(hook_probe.load_samples(text), [sample])

    def test_malformed_input_exits_2(self):
        for text in ('{"tool_name": "Bash"}\nnot json\n', json.dumps([{'tool_input': {}}]),
                     json.dumps([{'tool_name': 'Bash', 'tool_input': {}, 'expect': 'maybe'}]),
                     json.dumps([{'tool_name': 'Bash', 'tool_input': {}, 'environment': {'A': 1}}]),
                     json.dumps({'other': 1})):
            with self.subTest(text=text):
                status, out, err = self.run_main(self.write(text, '.jsonl'))
                self.assertEqual(status, 2)
                self.assertEqual(out, '')
                self.assertIn('hook_probe:', err)
        status, _, _ = self.run_main('/nonexistent/probe-samples.jsonl')
        self.assertEqual(status, 2)

    def test_the_environment_is_set_and_restored(self):
        seen = {}

        def decide(event):
            seen['home'] = os.environ.get('HOME')
            seen['event'] = event
            return None

        before = os.environ.get('HOME')
        with mock.patch.object(claude_guard_hook, 'decide', decide):
            hook_probe.judge({'tool_name': 'Read', 'tool_input': {'file_path': 'x'}, 'cwd': '/w',
                              'environment': {'HOME': '/tmp/probe-home'}})
        self.assertEqual(seen['home'], '/tmp/probe-home')
        self.assertEqual(seen['event'], {'tool_name': 'Read', 'tool_input': {'file_path': 'x'}, 'cwd': '/w'})
        self.assertEqual(os.environ.get('HOME'), before)

    def test_the_docstring_states_the_settled_rule(self):
        doc = ' '.join(hook_probe.__doc__.split())
        self.assertIn("it is the sanctioned way to test the hook's decisions", doc)
        self.assertIn('brief 286, answered E', doc)
        self.assertNotIn('pending the operator', doc)

    def test_stub_reports_an_unreadable_body(self):
        result = hook_probe.StubGh(None)(['gh'])
        self.assertIsInstance(result, subprocess.CompletedProcess)
        self.assertEqual(result.returncode, 1)


if __name__ == '__main__':
    unittest.main()
