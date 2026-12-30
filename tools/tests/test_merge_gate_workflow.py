#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for the reusable merge-gate workflow, `.github/workflows/merge-gate.yml`.

Merge-gate decision 16, option B: the step that checks out the gate's tools from
russetleaf-docs takes them at the workflow's own commit, `job.workflow_sha`, so the tool and
the pinned workflow are one commit. Never `github.workflow_sha`, which in a reusable workflow
names the caller's commit, and never a branch such as `main`.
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

    def test_the_tools_are_checked_out_at_the_workflows_own_commit(self):
        self.assertEqual(ref_lines(self.steps[0]), ['${{ job.workflow_sha }}'])

    def test_the_ref_is_neither_the_callers_commit_nor_a_branch(self):
        for ref in ref_lines(self.steps[0]):
            with self.subTest(ref=ref):
                self.assertNotIn('github.workflow_sha', ref)
                self.assertNotIn('github.sha', ref)
                self.assertNotEqual(ref, 'main')
                self.assertNotRegex(ref, r'^(refs/heads/)?[A-Za-z][\w./-]*$')

    def test_a_caller_cannot_choose_the_version(self):
        self.assertRegex(self.text, r'(?m)^  workflow_call:\s*$')
        self.assertNotRegex(self.text, r'(?m)^    inputs:')
        self.assertNotIn('inputs.', self.text)


if __name__ == '__main__':
    unittest.main()
