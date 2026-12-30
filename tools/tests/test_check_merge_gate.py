#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for check_merge_gate.py. Nothing is run or written outside a temporary folder."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_merge_gate as gate

HEAD = 'a' * 40
OLDER = 'b' * 40
APPROVER = 'operator-login'
APPROVER_ID = 1001

NOT_PRODUCTION = """## Summary

Docs only.

## Change

Not a production change

## Checklist
"""

PRODUCTION = """## Summary

A workflow change.

## Change

- **Type:** normal
- **Risk:** medium, it changes a required check

## Checklist
"""


def review(state, commit=HEAD, login=APPROVER, user_id=APPROVER_ID):
    return {'user': {'login': login, 'id': user_id}, 'state': state, 'commit_id': commit}


def pull(body, head=HEAD):
    return {'number': 7, 'body': body, 'head': {'sha': head}}


class GateTest(unittest.TestCase):
    def test_not_production_passes_without_any_review(self):
        code, message = gate.gate(NOT_PRODUCTION, HEAD, [], APPROVER)
        self.assertEqual(code, 0)
        self.assertIn('not a production change', message)

    def test_not_production_passes_with_no_approver_set(self):
        self.assertEqual(gate.gate(NOT_PRODUCTION, HEAD, None, '')[0], 0)

    def test_production_with_no_approval_fails(self):
        code, message = gate.gate(PRODUCTION, HEAD, [review('COMMENTED')], APPROVER)
        self.assertEqual(code, 1)
        self.assertIn('no approving review', message)

    def test_production_approved_at_the_head_passes(self):
        self.assertEqual(gate.gate(PRODUCTION, HEAD, [review('APPROVED')], APPROVER)[0], 0)

    def test_approval_by_numeric_id_passes(self):
        self.assertEqual(gate.gate(PRODUCTION, HEAD, [review('APPROVED')], str(APPROVER_ID))[0], 0)

    def test_approval_on_an_older_commit_fails(self):
        code, message = gate.gate(PRODUCTION, HEAD, [review('APPROVED', commit=OLDER)], APPROVER)
        self.assertEqual(code, 1)
        self.assertIn('a push came after it', message)

    def test_approval_by_someone_else_fails(self):
        other = review('APPROVED', login='someone-else', user_id=2002)
        code, message = gate.gate(PRODUCTION, HEAD, [other], APPROVER)
        self.assertEqual(code, 1)
        self.assertIn('no approving review', message)

    def test_approval_then_dismissed_fails(self):
        # GitHub lists a dismissed approval with the state DISMISSED.
        code, message = gate.gate(PRODUCTION, HEAD, [review('DISMISSED')], APPROVER)
        self.assertEqual(code, 1)
        self.assertIn('dismissed', message)

    def test_approval_then_changes_requested_fails(self):
        reviews = [review('APPROVED'), review('CHANGES_REQUESTED')]
        self.assertEqual(gate.gate(PRODUCTION, HEAD, reviews, APPROVER)[0], 1)

    def test_a_comment_after_the_approval_keeps_it(self):
        reviews = [review('APPROVED'), review('COMMENTED')]
        self.assertEqual(gate.gate(PRODUCTION, HEAD, reviews, APPROVER)[0], 0)

    def test_production_with_no_approver_set_is_unreadable(self):
        with self.assertRaises(gate.Unreadable):
            gate.gate(PRODUCTION, HEAD, [review('APPROVED')], '')

    def test_an_untouched_template_counts_as_production(self):
        template = '## Change\n\n- **Type:** <!-- standard -->\n'
        self.assertEqual(gate.gate(template, HEAD, [], APPROVER)[0], 1)


class MainTest(unittest.TestCase):
    def run_main(self, pull_text, reviews_text=None, approver=APPROVER, env=None):
        with tempfile.TemporaryDirectory() as folder:
            pull_path = Path(folder) / 'pull.json'
            pull_path.write_text(pull_text, encoding='utf-8')
            argv = ['--pull', str(pull_path)]
            if reviews_text is not None:
                reviews_path = Path(folder) / 'reviews.json'
                reviews_path.write_text(reviews_text, encoding='utf-8')
                argv += ['--reviews', str(reviews_path)]
            if approver is not None:
                argv += ['--approver', approver]
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.dict('os.environ', env or {}, clear=True), \
                    redirect_stdout(out), redirect_stderr(err):
                code = gate.main(argv)
        return code, out.getvalue() + err.getvalue()

    def test_api_pull_and_paginated_reviews_pass(self):
        pages = json.dumps([review('APPROVED', commit=OLDER)]) + '\n' + json.dumps([review('APPROVED')])
        code, output = self.run_main(json.dumps(pull(PRODUCTION)), pages)
        self.assertEqual(code, 0, output)

    def test_event_payload_is_read(self):
        event = {'action': 'submitted', 'pull_request': pull(PRODUCTION), 'review': {}}
        code, _ = self.run_main(json.dumps(event), json.dumps([]))
        self.assertEqual(code, 1)

    def test_combined_object_is_read(self):
        combined = {'body': PRODUCTION, 'head_sha': HEAD, 'reviews': [review('APPROVED')]}
        self.assertEqual(self.run_main(json.dumps(combined))[0], 0)

    def test_approver_from_the_environment(self):
        code, _ = self.run_main(json.dumps(pull(PRODUCTION)), json.dumps([review('APPROVED')]),
                                approver=None, env={'MERGE_GATE_APPROVER': APPROVER})
        self.assertEqual(code, 0)

    def test_null_body_is_not_production(self):
        self.assertEqual(self.run_main(json.dumps(pull(None)), approver=None)[0], 0)

    def test_unreadable_json_fails_closed(self):
        code, output = self.run_main('{not json', json.dumps([]))
        self.assertEqual(code, 2)
        self.assertIn('fail closed', output)

    def test_empty_input_fails_closed(self):
        self.assertEqual(self.run_main('', json.dumps([]))[0], 2)

    def test_missing_body_fails_closed(self):
        self.assertEqual(self.run_main(json.dumps({'head': {'sha': HEAD}}), json.dumps([]))[0], 2)

    def test_missing_head_commit_fails_closed(self):
        self.assertEqual(self.run_main(json.dumps({'body': PRODUCTION}), json.dumps([]))[0], 2)

    def test_reviews_that_are_not_a_list_fail_closed(self):
        self.assertEqual(self.run_main(json.dumps(pull(PRODUCTION)), '{"state": "APPROVED"}')[0], 2)

    def test_unreadable_reviews_fail_closed(self):
        self.assertEqual(self.run_main(json.dumps(pull(PRODUCTION)), '[{')[0], 2)

    def test_production_without_reviews_fails_closed(self):
        self.assertEqual(self.run_main(json.dumps(pull(PRODUCTION)))[0], 2)

    def test_missing_pull_file_fails_closed(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = gate.main(['--pull', '/nonexistent/pull.json', '--approver', APPROVER])
        self.assertEqual(code, 2)


if __name__ == '__main__':
    unittest.main()
