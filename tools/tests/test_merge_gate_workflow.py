#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for the reusable merge-gate workflow, `.github/workflows/merge-gate.yml`.

Merge-gate decision 16, option B: in the other four repositories, the step that checks out the
gate's tools from russetleaf-docs takes them at the workflow's own commit, `job.workflow_sha`,
so the tool and the pinned workflow are one commit. Merge-gate decision 18, option B: on
russetleaf-docs' own pull requests, it takes them at the base branch's commit,
`github.event.pull_request.base.sha`, so a pull request never runs its own edited tool. Neither
branch is `github.workflow_sha`, which in a reusable workflow names the caller's commit, nor a
branch such as `main`. Merge-gate decision 8, answered A: the tool runs with
`--operator-prs pass`, once decision 2's account and the `agent-branches` ruleset are in force.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github' / 'workflows' / 'merge-gate.yml'


def checkout_steps(text):
    """Return the text of each step that uses actions/checkout."""
    steps = re.split(r'\n(?=\s*- name:)', text)
    return [step for step in steps if re.search(r'^\s*uses:\s*actions/checkout@', step, re.M)]


def ref_lines(step):
    """Return the value of each `ref:` key in a step, comments dropped."""
    return [match.group(1).strip()
            for match in re.finditer(r'^\s*ref:\s*(.+?)\s*(?:#.*)?$', step, re.M)]


class MergeGateWorkflowTest(unittest.TestCase):

    def setUp(self):
        self.text = WORKFLOW.read_text(encoding='utf-8')
        self.steps = checkout_steps(self.text)

    def test_there_is_one_checkout_of_russetleaf_docs(self):
        self.assertEqual(len(self.steps), 1)
        self.assertRegex(self.steps[0], r'(?m)^\s*repository:\s*russetleaf/russetleaf-docs\s*$')

    def ref_branches(self):
        """Return (condition, docs branch, other branch) of the ref's `a && b || c` expression."""
        refs = ref_lines(self.steps[0])
        self.assertEqual(len(refs), 1)
        match = re.fullmatch(r'\$\{\{\s*(.+?)\s*&&\s*(.+?)\s*\|\|\s*(.+?)\s*\}\}', refs[0])
        self.assertIsNotNone(match, refs[0])
        return match.groups()

    def test_the_ref_is_the_documented_expression(self):
        self.assertEqual(
            ref_lines(self.steps[0]),
            ["${{ github.repository == 'russetleaf/russetleaf-docs'"
             " && github.event.pull_request.base.sha || job.workflow_sha }}"])

    def test_the_condition_names_russetleaf_docs(self):
        condition, _, _ = self.ref_branches()
        self.assertEqual(condition, "github.repository == 'russetleaf/russetleaf-docs'")

    def test_russetleaf_docs_takes_the_tools_from_the_base_branchs_commit(self):
        _, docs_ref, _ = self.ref_branches()
        self.assertEqual(docs_ref, 'github.event.pull_request.base.sha')

    def test_the_other_repositories_take_the_tools_at_the_workflows_own_commit(self):
        _, _, other_ref = self.ref_branches()
        self.assertEqual(other_ref, 'job.workflow_sha')

    def test_neither_branch_is_the_callers_commit_nor_a_branch_name(self):
        _, docs_ref, other_ref = self.ref_branches()
        for ref in (docs_ref, other_ref):
            with self.subTest(ref=ref):
                self.assertNotIn('github.workflow_sha', ref)
                self.assertNotEqual(ref, 'github.sha')
                self.assertNotIn('head', ref)
                self.assertNotIn('base.ref', ref)
                self.assertNotIn('head_ref', ref)
                self.assertNotIn('base_ref', ref)
                self.assertNotEqual(ref, 'main')
                self.assertNotRegex(ref, r'^(refs/heads/)?[A-Za-z][\w/-]*$')
                self.assertRegex(ref, r'(^|\.)(workflow_sha|sha)$')

    def test_the_operators_own_pull_requests_pass(self):
        """Merge-gate decision 8, answered A: the tool runs with `--operator-prs pass`."""
        self.assertRegex(self.text, r'(?m)^\s*--operator-prs pass\s*$')
        self.assertNotRegex(self.text, r'(?m)^\s*--operator-prs gate\s*$')

    def test_a_caller_cannot_choose_the_version(self):
        self.assertRegex(self.text, r'(?m)^  workflow_call:\s*$')
        self.assertNotRegex(self.text, r'(?m)^    inputs:')
        self.assertNotIn('inputs.', self.text)


if __name__ == '__main__':
    unittest.main()
