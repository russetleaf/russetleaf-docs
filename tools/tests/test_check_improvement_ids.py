#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for check_improvement_ids.py. Nothing is run or written outside a temporary folder."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_improvement_ids as cii

UNIQUE = """# Phase 1 improvements

| ID | Kind | Item |
|---|---|---|
| I1-1 | Improvement | One |
| I1-2 | Deferred | Two, which mentions I1-1 |
"""

DUPLICATE = UNIQUE + "| I1-2 | Improvement | A second row with the same ID |\n"


class DuplicatesTest(unittest.TestCase):
    def test_unique_ids_pass(self):
        self.assertEqual(cii.duplicates(UNIQUE), {})

    def test_a_reused_id_is_found_with_its_lines(self):
        self.assertEqual(cii.duplicates(DUPLICATE), {'I1-2': [6, 7]})

    def test_a_mention_inside_a_row_is_not_a_row_id(self):
        self.assertNotIn('I1-1', cii.duplicates(UNIQUE + "| I1-3 | Improvement | See I1-1 |\n"))


class MainTest(unittest.TestCase):
    def run_main(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'improvements.md'
            path.write_text(text, encoding='utf-8')
            out = io.StringIO()
            with redirect_stdout(out):
                code = cii.main([str(path)])
        return code, out.getvalue()

    def test_exit_zero_when_unique(self):
        self.assertEqual(self.run_main(UNIQUE), (0, ''))

    def test_exit_one_and_names_the_duplicate(self):
        code, out = self.run_main(DUPLICATE)
        self.assertEqual(code, 1)
        self.assertIn('I1-2 is used by 2 rows (lines 6, 7)', out)


if __name__ == '__main__':
    unittest.main()
