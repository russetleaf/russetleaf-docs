#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for `.github/workflows/merge-gate-rerun.yml` and the triggers of `merge-gate.yml`.

I1-230, answered B by the operator on 2026-12-30 (agent merge gate spec, decision 19): only the
pull_request runs of `merge-gate.yml` report the required check `merge-gate`, and a review runs
`merge-gate-rerun.yml`, whose one job, `merge-gate-rerun`, re-runs them. GitHub reports a job
skipped by a condition as "Success" even when it is a required check, so the review must not
start `merge-gate.yml` at all. The re-run job holds `actions: write` only, on the job; the
workflow grants nothing at its top level. Decision 20 (answered C plus E by the operator on
2026-12-30): every pull_request run of the head commit is re-run, whatever its conclusion, with
the endpoint that re-runs a whole run (C), and the gate's concurrency group holds the head commit
(E).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / '.github' / 'workflows'
GATE = WORKFLOWS / 'merge-gate.yml'
RERUN = WORKFLOWS / 'merge-gate-rerun.yml'


def uncommented(text):
    """Return the text with comment-only lines dropped."""
    return '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('#'))


def block(text, key, indent):
    """Return the lines under `key:` at `indent` spaces, up to the next key at that indent."""
    lines = uncommented(text).splitlines()
    pattern = re.compile(rf'^ {{{indent}}}{re.escape(key)}:')
    for start, line in enumerate(lines):
        if pattern.match(line):
            body = []
            for following in lines[start + 1:]:
                if following.strip() and len(following) - len(following.lstrip()) <= indent:
                    break
                body.append(following)
            return '\n'.join(body)
    return None


class MergeGateTriggersTest(unittest.TestCase):

    def setUp(self):
        self.text = uncommented(GATE.read_text(encoding='utf-8'))

    def test_a_review_does_not_start_the_gate(self):
        self.assertNotIn('pull_request_review', block(self.text, 'on', 0))

    def test_the_gate_still_runs_on_pull_request_and_when_called(self):
        triggers = block(self.text, 'on', 0)
        self.assertRegex(triggers, r'(?m)^  pull_request:\s*$')
        self.assertRegex(triggers, r'(?m)^    types: \[opened, synchronize, reopened, edited\]$')
        self.assertRegex(triggers, r'(?m)^  workflow_call:\s*$')

    def test_the_gate_stays_read_only(self):
        self.assertEqual(block(self.text, 'permissions', 0).split(),
                         ['contents:', 'read', 'pull-requests:', 'read'])
        self.assertNotIn('write', self.text)

    def test_each_head_commit_has_its_own_concurrency_group(self):
        """Decision 20, option E: a re-run of an older commit's run cannot cancel a newer one."""
        concurrency = block(self.text, 'concurrency', 0)
        self.assertIsNotNone(concurrency)
        self.assertRegex(
            concurrency,
            r'(?m)^  group: merge-gate-\$\{\{ github\.repository \}\}'
            r'-\$\{\{ github\.event\.pull_request\.number \}\}'
            r'-\$\{\{ github\.event_name \}\}'
            r'-\$\{\{ github\.event\.pull_request\.head\.sha \}\}$')
        self.assertRegex(concurrency, r'(?m)^  cancel-in-progress: true$')


class MergeGateRerunWorkflowTest(unittest.TestCase):

    def setUp(self):
        self.text = uncommented(RERUN.read_text(encoding='utf-8'))
        self.job = block(self.text, 'merge-gate-rerun', 2)

    def test_it_runs_on_reviews_and_when_called(self):
        triggers = block(self.text, 'on', 0)
        self.assertRegex(triggers, r'(?m)^  pull_request_review:\s*$')
        self.assertRegex(triggers, r'(?m)^    types: \[submitted, edited, dismissed\]$')
        self.assertRegex(triggers, r'(?m)^  workflow_call:\s*$')
        self.assertNotRegex(triggers, r'(?m)^  pull_request:')
        self.assertNotIn('inputs', triggers)

    def test_the_workflow_grants_nothing_at_its_top_level(self):
        self.assertRegex(self.text, r'(?m)^permissions: \{\}\s*$')

    def test_its_one_job_is_merge_gate_rerun(self):
        jobs = block(self.text, 'jobs', 0)
        self.assertEqual(re.findall(r'(?m)^  ([\w-]+):', jobs), ['merge-gate-rerun'])
        self.assertNotRegex(self.job, r'(?m)^    name:')

    def test_no_job_named_merge_gate_runs_on_a_review(self):
        self.assertNotRegex(self.text, r'(?m)^  merge-gate:')

    def test_the_job_holds_actions_write_only(self):
        permissions = re.sub(r'\s*#.*', '', block(self.job, 'permissions', 4))
        self.assertEqual(permissions.split(), ['actions:', 'write'])

    def test_it_checks_out_no_code(self):
        self.assertNotIn('actions/checkout', self.text)
        self.assertNotRegex(self.job, r'(?m)^\s*(- )?uses:')

    def test_no_expression_is_written_into_the_script(self):
        script = block(self.job, 'run', 8)
        self.assertIsNotNone(script)
        self.assertNotIn('${{', script)

    def test_it_finds_the_gates_pull_request_runs_of_the_head_commit(self):
        self.assertIn('actions/workflows/merge-gate.yml/runs', self.text)
        self.assertIn('-f event=pull_request', self.text)
        self.assertIn('-f head_sha="${HEAD_SHA}"', self.text)
        self.assertIn('HEAD_SHA: ${{ github.event.pull_request.head.sha }}', self.text)

    def test_it_re_runs_whole_runs_whatever_their_conclusion(self):
        """Decision 20, option C: the rerun endpoint, never only on a failure."""
        self.assertRegex(self.text, r'--method POST "repos/\$\{REPO\}/actions/runs/\$\{id\}/rerun"')
        self.assertNotIn('rerun-failed-jobs', self.text)
        self.assertNotRegex(self.text, r'conclusion.*==\s*"?failure')

    def test_waits_are_bounded(self):
        self.assertRegex(self.job, r'(?m)^    timeout-minutes: \d+$')
        self.assertIn('deadline', self.text)

    def test_all_waits_together_end_inside_the_timeout(self):
        """The budget ends before timeout-minutes, and every wait is capped by it."""
        minutes = int(re.search(r'(?m)^    timeout-minutes: (\d+)$', self.job).group(1))
        budget = int(re.search(r'budget_end=\$\(\(SECONDS \+ (\d+)\)\)', self.text).group(1))
        self.assertLess(budget, minutes * 60)
        self.assertNotRegex(self.text, r'deadline=\$\(\(SECONDS')
        self.assertIn('deadline="$(deadline_in 300)"', self.text)
        self.assertIn('deadline="$(deadline_in "$3")"', self.text)
        self.assertIn('wanted < budget_end ? wanted : budget_end', self.text)
        self.assertRegex(self.text, r'if \(\(SECONDS >= budget_end\)\); then\s+printf')

    def test_a_newer_review_never_cancels_re_runs_part_way(self):
        concurrency = block(self.text, 'concurrency', 0)
        self.assertIn('cancel-in-progress: false', concurrency)


if __name__ == '__main__':
    unittest.main()
