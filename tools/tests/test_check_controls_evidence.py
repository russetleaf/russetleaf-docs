#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for check_controls_evidence.py. Nothing is run or written outside a temporary folder,
and no network request is made: the online check is given a stub in place of the fetcher."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_controls_evidence as cce

STATEMENT = """# Statement of applicability

| Control | Applies | Implemented by | Evidence | Status |
|---|---|---|---|---|
| 5.1 Policies | Yes | [Security policy](policy.md) | [Policy](policy.md) | Evidenced |
| 5.2 Roles | Yes | The policy's roles | | Implemented |
| 6.1 Screening | No | No staff: one operator | | Not applicable |
"""

MAPPING = """# Appendix

| ID | Countermeasure | Status | Implemented by | Evidence |
|---|---|---|---|---|
| 4.1.1 | Image vulnerabilities | **Met** | Trivy | [Workflow](https://github.com/russetleaf/russetleaf-docs/blob/main/a.yml) |
| 4.1.2 | Image configuration | **Partly met** | Some of it; the rest in step 6.1 | |
| 4.6 | Hardware | Not met | Step 2.2 | |
| 4.2.2 | Stale images | Not applicable | No registry of its own | |
"""


class ParseTest(unittest.TestCase):
    def test_rows_of_a_table_with_a_status_column(self):
        tables = cce.parse_tables(STATEMENT)
        self.assertEqual(len(tables), 1)
        header, rows = tables[0]
        self.assertEqual(header, ['Control', 'Applies', 'Implemented by', 'Evidence', 'Status'])
        self.assertEqual([number for number, _ in rows], [5, 6, 7])
        self.assertEqual(rows[0][1]['Status'], 'Evidenced')

    def test_an_escaped_pipe_stays_in_its_cell(self):
        header, rows = cce.parse_tables('| A | Status |\n|---|---|\n| x \\| y | Met |\n')[0]
        self.assertEqual(rows[0][1]['A'], 'x \\| y')

    def test_bold_is_removed_from_the_status(self):
        self.assertEqual(cce.status_of('**Partly met**'), 'Partly met')

    def test_a_caveat_in_brackets_after_the_status_is_allowed(self):
        self.assertEqual(cce.status_of('Implemented (in force once the rulesets are applied)'), 'Implemented')
        self.assertEqual(cce.status_of('**Met** (see row 4.3.4)'), 'Met')


class CheckTextTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        (self.root / 'policy.md').write_text('# Policy\n', encoding='utf-8')

    def tearDown(self):
        self.folder.cleanup()

    def check(self, text, name='controls-matrix.md'):
        path = self.root / name
        path.write_text(text, encoding='utf-8')
        return cce.check_file(path)

    def test_a_valid_statement_passes(self):
        self.assertEqual(self.check(STATEMENT), [])

    def test_a_valid_mapping_passes(self):
        self.assertEqual(self.check(MAPPING, 'controls-matrix-sp800-190.md'), [])

    def test_a_row_with_no_status_fails(self):
        problems = self.check(STATEMENT.replace('| Implemented |\n', '| |\n'))
        self.assertEqual(len(problems), 1)
        self.assertIn('line 6', problems[0])
        self.assertIn('no status', problems[0])

    def test_a_status_with_a_caveat_passes_and_an_unknown_one_with_a_caveat_fails(self):
        caveat = '| Implemented (in force once the rulesets are applied) |\n'
        self.assertEqual(self.check(STATEMENT.replace('| Implemented |\n', caveat)), [])
        problems = self.check(STATEMENT.replace('| Implemented |\n', '| Done (mostly) |\n'))
        self.assertIn("status 'Done' is not one of", problems[0])

    def test_a_status_outside_the_list_fails(self):
        problems = self.check(STATEMENT.replace('| Implemented |\n', '| Done |\n'))
        self.assertIn("status 'Done' is not one of", problems[0])

    def test_a_mapping_status_in_the_statement_fails(self):
        problems = self.check(STATEMENT.replace('| Implemented |\n', '| Met |\n'))
        self.assertIn("status 'Met' is not one of", problems[0])

    def test_an_evidenced_row_with_no_link_fails(self):
        problems = self.check(STATEMENT.replace('[Policy](policy.md) | Evidenced', 'The policy | Evidenced'))
        self.assertEqual(len(problems), 1)
        self.assertIn('Evidenced but its Evidence cell has no link', problems[0])

    def test_a_met_row_with_no_link_fails(self):
        text = MAPPING.replace('[Workflow](https://github.com/russetleaf/russetleaf-docs/blob/main/a.yml)', '')
        problems = self.check(text, 'controls-matrix-ssdf.md')
        self.assertIn('Met but its Evidence cell has no link', problems[0])

    def test_an_evidenced_row_in_a_table_without_an_evidence_column_fails(self):
        text = ('| Control | Implemented by | Status |\n|---|---|---|\n'
                '| GV.PO | [Policy](policy.md) | Evidenced |\n')
        self.assertIn('has no Evidence column', self.check(text)[0])

    def test_a_relative_link_to_a_missing_file_fails(self):
        problems = self.check(STATEMENT.replace('[Policy](policy.md)', '[Policy](missing.md#part)'))
        self.assertEqual(len(problems), 1)
        self.assertIn('missing.md', problems[0])
        self.assertIn('does not exist', problems[0])

    def test_an_anchor_alone_and_absolute_links_are_not_files(self):
        text = STATEMENT.replace('[Policy](policy.md) |', '[Here](#top), [Web](https://example.org/x.md) |')
        self.assertEqual(self.check(text), [])

    def test_a_not_applicable_row_with_no_reason_fails(self):
        problems = self.check(STATEMENT.replace('No staff: one operator', ''))
        self.assertEqual(len(problems), 1)
        self.assertIn('Not applicable but gives no reason', problems[0])

    def test_a_dash_is_not_a_reason(self):
        problems = self.check(MAPPING.replace('No registry of its own', '—'), 'controls-matrix-asvs.md')
        self.assertIn('Not applicable but gives no reason', problems[0])

    def test_a_table_without_a_status_column_is_not_checked(self):
        self.assertEqual(self.check('| A | B |\n|---|---|\n| x | |\n'), [])


class OnlineTest(unittest.TestCase):
    def test_broken_links_are_reported_and_each_address_fetched_once(self):
        asked = []

        def fetch(url):
            asked.append(url)
            return 404 if url.endswith('gone.yml') else 200

        text = MAPPING + ('| 4.2.1 | Registries | Met | TLS | '
                          '[A](https://github.com/russetleaf/russetleaf-docs/blob/main/gone.yml), '
                          '[B](https://github.com/russetleaf/russetleaf-docs/blob/main/a.yml) |\n')
        problems = cce.online_problems({Path('x.md'): text}, fetch)
        self.assertEqual(len(problems), 1)
        self.assertIn('gone.yml answered 404', problems[0])
        self.assertEqual(len(asked), 2)

    def test_only_evidence_cells_are_fetched(self):
        asked = []
        cce.online_problems({Path('x.md'): STATEMENT.replace('No staff', '[Web](https://example.org)')},
                            lambda url: asked.append(url) or 200)
        self.assertEqual(asked, [])


class MainTest(unittest.TestCase):
    def run_main(self, text, *flags):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'controls-matrix.md'
            path.write_text(text, encoding='utf-8')
            (Path(folder) / 'policy.md').write_text('# Policy\n', encoding='utf-8')
            out = io.StringIO()
            with redirect_stdout(out):
                code = cce.main([*flags, str(path)])
        return code, out.getvalue()

    def test_exit_zero_and_a_count_when_clean(self):
        code, out = self.run_main(STATEMENT)
        self.assertEqual(code, 0)
        self.assertIn('0 problem(s)', out)

    def test_exit_one_when_a_row_fails(self):
        code, out = self.run_main(STATEMENT.replace('| Implemented |\n', '| |\n'))
        self.assertEqual(code, 1)
        self.assertIn('1 problem(s)', out)

    def test_online_reports_zero_broken_links(self):
        original = cce.fetch_status
        cce.fetch_status = lambda url: 200
        try:
            code, out = self.run_main(STATEMENT, '--online')
        finally:
            cce.fetch_status = original
        self.assertEqual(code, 0)
        self.assertIn('0 broken link(s)', out)

    def test_the_default_files_exist_and_pass(self):
        files = cce.default_files()
        self.assertIn('controls-matrix.md', [path.name for path in files])
        problems = [problem for path in files for problem in cce.check_file(path)]
        self.assertEqual(problems, [])


if __name__ == '__main__':
    unittest.main()
