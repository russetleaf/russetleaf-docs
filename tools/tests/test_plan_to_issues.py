#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/plan_to_issues.py: parsing a plan and a roadmap, building issue bodies, and
the dry run, which runs no gh command.

Nothing is run or written outside a temporary folder, and GitHub is never called."""
import contextlib
import datetime as dt
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plan_to_issues as pti  # noqa: E402

TOOL = Path(__file__).resolve().parents[1] / 'plan_to_issues.py'
REPO = Path(__file__).resolve().parents[2]

PLAN = """# Phase 9 plan

## Stage 1: Start

### Step 1.1: Repos and the organization

**Do:** Create the repos.

- Create the docs repo
- Create the gitops repo

**Test:** both repos exist; CI passes on each.

### Step 1.2 (optional): Extra work

**Do (if time allows):** Something optional.

**Test:** it works.

### Step 1.2b: A lettered step

**Do:** More work.

**Test:** done.

## Progress checklist

| Step | Tier | Est. hours | Done | Date |
|---|---|---|---|---|
| 1.1 Repos and the organization | Core | 4–6 | | |
| 1.2 Extra work | Extended | 1–2 | | |
"""

ROADMAP = """# Phase 9 roadmap

| Milestone | Steps | Est. hours | Start | Target | Latest | Actual | Actual hours |
|---|---|---|---|---|---|---|---|
| **M1 Foundations** | 1.1–1.2 | 5–8 | Wed, Dec 2, 2026 | Tue, Dec 29, 2026 | Wed, Jan 6, 2027 | | |
| **M2 Later** | 1.2b | 1–2 | Thu, Jan 7, 2027 | Fri, Jan 8, 2027 | Mon, Jan 11, 2027 | | |
"""


class SlugTest(unittest.TestCase):
    def test_matches_the_heading_anchor(self):
        self.assertEqual(pti.slug('Step 1.1: Repos and the organization'), 'step-11-repos-and-the-organization')

    def test_keeps_hyphens_and_drops_other_punctuation(self):
        self.assertEqual(pti.slug(' Step 2.1b (optional): Talos, on-prem '), 'step-21b-optional-talos-on-prem')


class ParsePlanTest(unittest.TestCase):
    def setUp(self):
        self.steps = pti.parse_plan(PLAN)

    def test_finds_every_step_in_order(self):
        self.assertEqual([s['num'] for s in self.steps], ['1.1', '1.2', '1.2b'])

    def test_optional_marker_is_not_part_of_the_title(self):
        self.assertEqual(self.steps[1]['title'], 'Extra work')
        self.assertEqual(self.steps[1]['anchor'], 'step-12-optional-extra-work')

    def test_do_and_test_paragraphs(self):
        first = self.steps[0]
        self.assertTrue(first['do'].startswith('Create the repos.'))
        self.assertIn('- Create the gitops repo', first['do'])
        self.assertNotIn('**Test:**', first['do'])
        self.assertEqual(first['test'], 'both repos exist; CI passes on each.')

    def test_do_with_a_qualifier(self):
        self.assertEqual(self.steps[1]['do'], 'Something optional.')

    def test_tier_and_estimate_from_the_checklist(self):
        self.assertEqual((self.steps[0]['tier'], self.steps[0]['estimate']), ('Core', '4–6'))
        self.assertEqual((self.steps[1]['tier'], self.steps[1]['estimate']), ('Extended', '1–2'))

    def test_step_missing_from_the_checklist(self):
        self.assertEqual((self.steps[2]['tier'], self.steps[2]['estimate']), ('Unknown', '?'))

    def test_step_without_do_uses_its_whole_body(self):
        steps = pti.parse_plan('### Step 3.1: Bare\n\nJust text.\n')
        self.assertEqual(steps[0]['do'], 'Just text.')
        self.assertEqual(steps[0]['test'], '')


class ExpandTest(unittest.TestCase):
    ORDER = ['0.1', '0.2', '0.3', '1.1', '2.1', '2.1b', '2.2']

    def test_single_steps_and_ranges(self):
        self.assertEqual(pti.expand('0.1–0.3, 2.2', self.ORDER), ['0.1', '0.2', '0.3', '2.2'])

    def test_range_follows_plan_order_including_lettered_steps(self):
        self.assertEqual(pti.expand('2.1–2.2', self.ORDER), ['2.1', '2.1b', '2.2'])

    def test_empty_items_are_ignored(self):
        self.assertEqual(pti.expand('1.1, , ', self.ORDER), ['1.1'])

    def test_unknown_range_end_raises(self):
        with self.assertRaises(ValueError):
            pti.expand('0.1–9.9', self.ORDER)


class ParseRoadmapTest(unittest.TestCase):
    def test_milestones_with_dates_and_steps(self):
        ms = pti.parse_roadmap(ROADMAP, ['1.1', '1.2', '1.2b'])
        self.assertEqual([m['title'] for m in ms], ['M1 Foundations', 'M2 Later'])
        self.assertEqual(ms[0]['steps'], ['1.1', '1.2'])
        self.assertEqual(ms[0]['start'], dt.date(2026, 12, 2))
        self.assertEqual(ms[0]['due'], dt.date(2027, 1, 6))
        self.assertEqual(ms[0]['target'], 'Tue, Dec 29, 2026')
        self.assertEqual(ms[1]['steps'], ['1.2b'])

    def test_other_tables_are_ignored(self):
        self.assertEqual(pti.parse_roadmap('| M1 | 1.1 | x | y | z |\n', ['1.1']), [])


class IssueBodyTest(unittest.TestCase):
    def setUp(self):
        self.step = pti.parse_plan(PLAN)[0]

    def test_checklist_from_bullets(self):
        self.assertEqual(pti.checklist('Intro\n- one\n- two\n'), '- [ ] one\n- [ ] two')

    def test_checklist_without_bullets(self):
        self.assertEqual(pti.checklist('No bullets.'), '- [ ] Complete the work described above.')

    def test_first_line_holds_the_estimate(self):
        body = pti.issue_body(self.step, 'Phase 9', 'https://x/plan.md')
        self.assertEqual(body.partition('\n')[0], '**Phase 9, step 1.1** · tier: **Core** · estimate: **4–6 h**')
        self.assertIn('Plan: https://x/plan.md#step-11-repos-and-the-organization', body)

    def test_tasks_and_acceptance_criteria(self):
        body = pti.issue_body(self.step, 'Phase 9', '')
        work = body.split('## Work', 1)[1].split('## Tasks', 1)[0]
        self.assertNotIn('- Create', work)
        self.assertIn('- [ ] Create the docs repo', body)
        self.assertIn('- [ ] both repos exist\n- [ ] CI passes on each', body)
        self.assertNotIn('Plan:', body)
        self.assertTrue(body.endswith('\n'))

    def test_step_without_a_test(self):
        step = dict(self.step, test='')
        self.assertIn('- [ ] See the plan', pti.issue_body(step, 'Phase 9', ''))


class GhTest(unittest.TestCase):
    def test_dry_run_prints_and_runs_nothing(self):
        out = io.StringIO()
        with mock.patch.object(pti.subprocess, 'run') as run, contextlib.redirect_stdout(out):
            self.assertEqual(pti.gh(['label', 'create', 'a b', '--repo', 'o/r', '--color', 'x'], False), '')
        run.assert_not_called()
        self.assertEqual(out.getvalue(), "  would run: gh label create 'a b' --repo o/r --color ...\n")

    def test_apply_returns_output(self):
        done = subprocess.CompletedProcess([], 0, stdout='ok', stderr='')
        with mock.patch.object(pti.subprocess, 'run', return_value=done) as run:
            self.assertEqual(pti.gh(['api', 'x'], True), 'ok')
        self.assertEqual(run.call_args.args[0], ['gh', 'api', 'x'])

    def test_apply_failure_exits(self):
        failed = subprocess.CompletedProcess([], 1, stdout='', stderr='boom')
        with mock.patch.object(pti.subprocess, 'run', return_value=failed), self.assertRaises(SystemExit) as cm:
            pti.gh(['api', 'x'], True)
        self.assertEqual(str(cm.exception), 'gh failed: boom')


class CreateIssueTest(unittest.TestCase):
    def test_retry_stops_when_the_issue_was_created_anyway(self):
        failed = subprocess.CompletedProcess([], 1, stdout='', stderr='Something went wrong')
        found = subprocess.CompletedProcess([], 0, stdout='[{"title": "T"}]', stderr='')
        with mock.patch.object(pti.subprocess, 'run', side_effect=[failed, found]) as run, \
                mock.patch.object(pti.time, 'sleep'), contextlib.redirect_stdout(io.StringIO()):
            pti.create_issue(['issue', 'create'], 'body', 'T', 'o/r')
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[1].args[0][:3], ['gh', 'issue', 'list'])


class DryRunTest(unittest.TestCase):
    def run_tool(self, phase_dir):
        return subprocess.run([sys.executable, str(TOOL), '--phase-dir', str(phase_dir), '--repo', 'o/r'],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False,
                              env={'PATH': '/nonexistent'})

    def test_dry_run_on_a_small_phase(self):
        with tempfile.TemporaryDirectory() as tmp:
            phase = Path(tmp) / 'phase-9-test'
            phase.mkdir()
            (phase / 'plan.md').write_text(PLAN)
            (phase / 'roadmap.md').write_text(ROADMAP)
            res = self.run_tool(phase)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn('Dry run: 2 milestones, 3 issues for o/r', res.stdout)
        self.assertIn('would run: gh label create stage:1', res.stdout)
        self.assertIn('Example issue body:', res.stdout)

    def test_missing_roadmap(self):
        with tempfile.TemporaryDirectory() as tmp:
            phase = Path(tmp) / 'phase-9-test'
            phase.mkdir()
            (phase / 'plan.md').write_text(PLAN)
            res = self.run_tool(phase)
        self.assertEqual(res.returncode, 1)
        self.assertIn('roadmap.md not found', res.stderr)

    def test_step_in_no_milestone(self):
        with tempfile.TemporaryDirectory() as tmp:
            phase = Path(tmp) / 'phase-9-test'
            phase.mkdir()
            (phase / 'plan.md').write_text(PLAN)
            (phase / 'roadmap.md').write_text(ROADMAP.replace('| **M2 Later** | 1.2b |', '| **M2 Later** | 1.2 |'))
            res = self.run_tool(phase)
        self.assertEqual(res.returncode, 1)
        self.assertIn("steps not in any roadmap milestone: ['1.2b']", res.stderr)


class RealPlanTest(unittest.TestCase):
    """The Phase 1 plan and roadmap still parse: every step has a checklist row and a milestone."""

    def test_phase_1_plan_and_roadmap(self):
        phase = REPO / 'docs' / 'phase-1-russetleaf-dev'
        steps = pti.parse_plan((phase / 'plan.md').read_text())
        self.assertTrue(steps)
        self.assertEqual([s['num'] for s in steps if s['tier'] == 'Unknown'], [])
        order = [s['num'] for s in steps]
        milestones = pti.parse_roadmap((phase / 'roadmap.md').read_text(), order)
        covered = {n for m in milestones for n in m['steps']}
        self.assertEqual([n for n in order if n not in covered], [])


if __name__ == '__main__':
    unittest.main()
