#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for check_agents_size.py. Nothing is run or written outside a temporary folder."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_agents_size as cas


class SizeReportTest(unittest.TestCase):
    def test_at_the_budget_is_within(self):
        over, message = cas.size_report('AGENTS.md', cas.BUDGET_BYTES)
        self.assertFalse(over)
        self.assertIn('24576 bytes (24.0 KiB), within the 24 KiB budget', message)

    def test_one_byte_over_is_over(self):
        over, message = cas.size_report('AGENTS.md', cas.BUDGET_BYTES + 1)
        self.assertTrue(over)
        self.assertIn('1 bytes over the 24 KiB budget', message)


class MainTest(unittest.TestCase):
    def run_main(self, size, *flags):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'AGENTS.md'
            path.write_bytes(b'x' * size)
            out = io.StringIO()
            with redirect_stdout(out):
                code = cas.main([*flags, str(path)])
        return code, out.getvalue()

    def test_within_the_budget_prints_the_size_and_passes(self):
        code, out = self.run_main(1000)
        self.assertEqual(code, 0)
        self.assertIn('1000 bytes', out)

    def test_over_the_budget_only_warns_by_default(self):
        code, out = self.run_main(30000)
        self.assertEqual(code, 0)
        self.assertIn('warning: ', out)
        self.assertIn('30000 bytes', out)

    def test_over_the_budget_fails_with_fail(self):
        code, out = self.run_main(30000, '--fail')
        self.assertEqual(code, 1)
        self.assertIn('error: ', out)

    def test_within_the_budget_passes_with_fail(self):
        self.assertEqual(self.run_main(1000, '--fail')[0], 0)

    def test_a_missing_file_is_skipped(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cas.main(['/nonexistent/AGENTS.md'])
        self.assertEqual((code, out.getvalue()), (0, ''))


if __name__ == '__main__':
    unittest.main()
