#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for check_workflow_triggers.py, on sample workflow files in a temporary folder."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_workflow_triggers as cwt

CALLER = '''name: runner test
on:
  workflow_dispatch:
jobs:
  dispatch:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    environment: dispatch
    steps:
      - name: Dispatch
        env:
          SHA: ${{ github.sha }}
        run: echo "${SHA}"
'''

RECEIVER = '''name: runner test
on:
  workflow_dispatch:
    inputs:
      caller_sha:
        type: string
jobs:
  test:
    if: github.ref == 'refs/heads/main'
    runs-on: rl-onprem
    steps:
      - env:
          CALLER_SHA: ${{ inputs.caller_sha }}
        run: echo "${CALLER_SHA}"
'''

CI = '''name: ci
on:
  push:
    branches: [main]
  pull_request:
jobs:
  checks:
    runs-on: ubuntu-24.04
    steps:
      - run: echo ok
'''


class Rules(unittest.TestCase):
    def problems(self, text, private=False):
        return cwt.check_workflow('w.yml', cwt.yaml.safe_load(text), private)

    def test_the_planned_workflows_pass(self):
        self.assertEqual(self.problems(CALLER), [])
        self.assertEqual(self.problems(RECEIVER, private=True), [])
        self.assertEqual(self.problems(CI), [])
        self.assertEqual(self.problems(CI, private=True), [])

    def test_public_self_hosted_label_fails(self):
        for runs_on in ('rl-onprem', 'rl-onprem-staging', '[self-hosted, linux]', '{group: rl-onprem}'):
            with self.subTest(runs_on=runs_on):
                text = f'on: push\njobs:\n  j:\n    runs-on: {runs_on}\n    steps: []\n'
                self.assertIn('self-hosted runner in a public repository', ' '.join(self.problems(text)))

    def test_dispatch_from_pull_request_target_fails(self):
        text = CALLER.replace('  workflow_dispatch:', '  pull_request_target:')
        self.assertIn('triggered by pull_request_target', ' '.join(self.problems(text)))

    def test_dispatch_from_workflow_run_and_pull_request_fail(self):
        for event in ('workflow_run', 'pull_request', 'workflow_call'):
            with self.subTest(event=event):
                text = CALLER.replace('  workflow_dispatch:', f'  {event}:')
                self.assertIn(f'triggered by {event}', ' '.join(self.problems(text)))

    def test_dispatch_from_push_to_another_branch_fails(self):
        text = CALLER.replace('  workflow_dispatch:', '  push:\n    branches: [main, dev]')
        self.assertIn('push not limited', ' '.join(self.problems(text)))
        text = CALLER.replace('  workflow_dispatch:', '  push:')
        self.assertIn('push not limited', ' '.join(self.problems(text)))

    def test_dispatch_from_push_to_main_and_schedule_pass(self):
        text = CALLER.replace('  workflow_dispatch:', "  push:\n    branches: [main]\n  schedule:\n    - cron: '0 6 * * 1'")
        self.assertEqual(self.problems(text), [])

    def test_dispatch_environment_as_a_mapping(self):
        text = CALLER.replace('environment: dispatch', 'environment:\n      name: dispatch').replace(
            '  workflow_dispatch:', '  workflow_run:')
        self.assertIn('triggered by workflow_run', ' '.join(self.problems(text)))

    def test_dispatch_with_checkout_of_another_ref_fails(self):
        text = CALLER + '''      - uses: actions/checkout@0000000000000000000000000000000000000000
        with:
          ref: ${{ github.event.pull_request.head.sha }}
'''
        self.assertIn('checks out another ref', ' '.join(self.problems(text)))

    def test_private_self_hosted_without_main_guard_fails(self):
        text = RECEIVER.replace("    if: github.ref == 'refs/heads/main'\n", '')
        self.assertIn('without exactly if:', ' '.join(self.problems(text, private=True)))

    def test_private_self_hosted_on_pull_request_fails(self):
        text = RECEIVER.replace('  workflow_dispatch:', '  pull_request:\n  workflow_dispatch:')
        self.assertIn('triggered by pull_request', ' '.join(self.problems(text, private=True)))

    def test_private_forbidden_triggers_fail_on_any_workflow(self):
        for event in ('pull_request_target', 'workflow_run'):
            with self.subTest(event=event):
                text = CI.replace('  pull_request:', f'  {event}:')
                self.assertIn(f'triggered by {event}, which the private', ' '.join(self.problems(text, private=True)))

    def test_direct_input_expansion_in_run_fails(self):
        for expr in ('${{ inputs.caller_sha }}', '${{ github.event.inputs.caller_sha }}'):
            with self.subTest(expr=expr):
                text = RECEIVER.replace('echo "${CALLER_SHA}"', f'echo "{expr}"')
                self.assertIn('expands inputs directly', ' '.join(self.problems(text, private=True)))

    def test_weakened_main_guard_fails(self):
        for guard in ("github.ref == 'refs/heads/main' || true", "always() || github.ref == 'refs/heads/main'"):
            with self.subTest(guard=guard):
                text = RECEIVER.replace("if: github.ref == 'refs/heads/main'", f'if: {guard}')
                self.assertIn('without exactly if:', ' '.join(self.problems(text, private=True)))

    def test_main_guard_in_an_expression_passes(self):
        text = RECEIVER.replace("if: github.ref == 'refs/heads/main'", "if: ${{ github.ref == 'refs/heads/main' }}")
        self.assertEqual(self.problems(text, private=True), [])

    def test_self_hosted_label_in_another_case_fails(self):
        for label in ('RL-ONPREM', 'Self-Hosted'):
            with self.subTest(label=label):
                text = CI.replace('runs-on: ubuntu-24.04', f'runs-on: {label}')
                self.assertIn('self-hosted runner in a public', ' '.join(self.problems(text)))

    def test_expression_runs_on_fails(self):
        text = CI.replace('    runs-on: ubuntu-24.04', "    strategy:\n      matrix:\n        r: [rl-onprem]\n    runs-on: ${{ matrix.r }}")
        self.assertIn('runs-on is an expression', ' '.join(self.problems(text)))

    def test_expression_environment_fails(self):
        text = CALLER.replace('environment: dispatch', "environment: ${{ 'dispatch' }}")
        self.assertIn('environment is an expression', ' '.join(self.problems(text)))

    def test_input_expansion_in_github_script_fails(self):
        text = RECEIVER + '''      - uses: actions/github-script@0000000000000000000000000000000000000000
        with:
          script: console.log("${{ inputs.caller_sha }}")
'''
        self.assertIn('expands inputs directly', ' '.join(self.problems(text, private=True)))

    def test_on_as_a_string_and_a_list(self):
        self.assertEqual(cwt.triggers({True: 'push'}), {'push': None})
        self.assertEqual(cwt.triggers({'on': ['push', 'schedule']}), {'push': None, 'schedule': None})


class Main(unittest.TestCase):
    def run_main(self, files, *args):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                Path(tmp, name).write_text(text)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cwt.main([*args, tmp])
            return code, out.getvalue()

    def test_clean_directory_exits_zero(self):
        code, out = self.run_main({'ci.yml': CI, 'runner-test.yml': CALLER})
        self.assertEqual(code, 0)
        self.assertIn('0 problem(s)', out)

    def test_problem_exits_one(self):
        code, out = self.run_main({'bad.yaml': RECEIVER})
        self.assertEqual(code, 1)
        self.assertIn('1 problem(s)', out)

    def test_private_flag(self):
        code, _ = self.run_main({'runner-test.yml': RECEIVER}, '--private')
        self.assertEqual(code, 0)

    def test_missing_directory(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cwt.main(['/nonexistent-workflows-dir']), 1)


if __name__ == '__main__':
    unittest.main()
