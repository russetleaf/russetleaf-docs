#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/check_doc_links.py: unlinked ADR references and code-formatted paths to
existing documents.

Nothing is run or written outside a temporary folder."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_doc_links as cdl  # noqa: E402


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_cwd = os.getcwd()
        os.chdir(self.tmp.name)
        Path('docs/guide').mkdir(parents=True)
        Path('docs/guide/existing.md').write_text('# Existing\n')

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.tmp.cleanup()

    def check(self, text, rel='docs/page.md'):
        path = Path(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return cdl.check(path)

    def test_plain_adr_reference_is_reported(self):
        problems = self.check('# Page\n\nSee ADR 1032 for the reason.\n')
        self.assertEqual(len(problems), 1)
        self.assertEqual(problems[0][0], 3)
        self.assertIn('unlinked ADR reference "ADR 1032"', problems[0][1])

    def test_linked_adr_reference_passes(self):
        self.assertEqual(self.check('See [ADR 1032](adr/1032-x.md) and [ADRs 1004 and 1030](x.md).\n'), [])

    def test_list_of_adrs_is_one_problem(self):
        problems = self.check('ADRs 1004, 1030, and 1031 apply; so do ADRs 1001–1003.\n')
        self.assertEqual(len(problems), 2)
        self.assertIn('"ADRs 1004, 1030, and 1031"', problems[0][1])
        self.assertIn('"ADRs 1001–1003"', problems[1][1])

    def test_headings_code_blocks_and_comments_are_skipped(self):
        text = ('# ADR 1032: Title\n\n## About ADR 1033\n\n```text\nADR 1034\n```\n\n'
                '<!-- ADR 1035 -->\n<!--\nADR 1036\n-->\nPlain text.\n')
        self.assertEqual(self.check(text), [])

    def test_text_after_a_closed_comment_block_is_checked(self):
        problems = self.check('<!--\nnote\n-->\nADR 1037 here.\n')
        self.assertEqual([n for n, _ in problems], [4])

    def test_text_after_a_comment_closed_on_its_line_is_checked(self):
        problems = self.check('<!--\nnote\n--> ADR 1038 here.\n<!-- a --> ADR 1039 too.\n')
        self.assertEqual([n for n, _ in problems], [3, 4])

    def test_text_before_a_comment_is_checked(self):
        problems = self.check('ADR 1040 here. <!-- note -->\nADR 1041 again <!--\nADR 1042\n-->\n')
        self.assertEqual([n for n, _ in problems], [1, 2])

    def test_text_between_two_comments_on_a_line_is_checked(self):
        problems = self.check('<!-- a --> ADR 1043 <!-- ADR 1044 -->\n')
        self.assertEqual(len(problems), 1)
        self.assertIn('"ADR 1043"', problems[0][1])

    def test_a_fence_inside_a_comment_is_not_a_fence(self):
        problems = self.check('<!--\n```\n-->\nADR 1045 here.\n')
        self.assertEqual([n for n, _ in problems], [4])

    def test_tilde_fences_are_skipped(self):
        text = '~~~text\nADR 1046\n~~~\nPlain text.\n  ~~~~bash\nADR 1047\n  ~~~~\n'
        self.assertEqual(self.check(text), [])

    def test_text_after_a_tilde_fence_is_checked(self):
        problems = self.check('~~~text\nADR 1046\n~~~\nADR 1048 here.\n')
        self.assertEqual([n for n, _ in problems], [4])

    def test_a_fence_closes_only_with_its_own_kind_and_length(self):
        text = ('~~~text\n```\nADR 1049\n~~~\nADR 1050 here.\n'
                '````text\n```\nADR 1051\n````\nADR 1052 here.\n')
        self.assertEqual([n for n, _ in self.check(text)], [5, 10])

    def test_a_fence_line_with_text_after_it_does_not_close(self):
        problems = self.check('```text\n```bash\nADR 1053\n```\nADR 1054 here.\n')
        self.assertEqual([n for n, _ in problems], [5])

    def test_an_adr_may_name_its_own_number(self):
        self.assertEqual(self.check('# ADR 1032: Title\n\nADR 1032 decides this.\n', 'docs/adr/1032-title.md'), [])

    def test_own_number_does_not_excuse_another(self):
        problems = self.check('ADRs 1032 and 1040 apply.\n', 'docs/adr/1032-title.md')
        self.assertEqual(len(problems), 1)

    def test_own_number_applies_only_inside_an_adr_folder(self):
        self.assertEqual(len(self.check('ADR 1032 decides this.\n', 'docs/notes/1032-title.md')), 1)

    def test_code_path_to_an_existing_document_is_reported(self):
        problems = self.check('Read `docs/guide/existing.md` first.\n')
        self.assertEqual(len(problems), 1)
        self.assertIn('repo path `docs/guide/existing.md` to an existing document', problems[0][1])

    def test_code_path_to_a_future_document_passes(self):
        self.assertEqual(self.check('Later: `docs/runbooks/not-yet.md`.\n'), [])

    def test_code_path_to_an_excluded_draft_passes(self):
        Path('docs/runbooks').mkdir(parents=True)
        Path('docs/runbooks/draft.md').write_text('# Draft\n')
        Path('mkdocs.yml').write_text(
            'site_name: Test\nexclude_docs: |\n  !.well-known/\n  # a draft\n  runbooks/draft.md\n  *.tmp\nnav:\n  - x.md\n')
        self.assertEqual(cdl.excluded_docs(), {'docs/runbooks/draft.md'})
        self.assertEqual(self.check('Draft: `docs/runbooks/draft.md`.\n'), [])
        self.assertEqual(len(self.check('Read `docs/guide/existing.md` first.\n')), 1)

    def test_no_mkdocs_config_excludes_nothing(self):
        self.assertEqual(cdl.excluded_docs(), set())

    def test_linked_code_path_passes(self):
        self.assertEqual(self.check('Read [`docs/guide/existing.md`](guide/existing.md).\n'), [])

    def test_main_exit_codes(self):
        good = Path('good.md')
        good.write_text('Fine.\n')
        bad = Path('bad.md')
        bad.write_text('ADR 1032.\n')
        with mock.patch.object(sys, 'argv', ['check_doc_links.py', str(good)]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cdl.main(), 0)
        self.assertIn('Checked 1 Markdown files', out.getvalue())
        with mock.patch.object(sys, 'argv', ['check_doc_links.py', str(good), str(bad)]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cdl.main(), 1)
        self.assertIn('bad.md:1: unlinked ADR reference', out.getvalue())
        self.assertIn('1 reference(s) to fix', out.getvalue())


if __name__ == '__main__':
    unittest.main()
