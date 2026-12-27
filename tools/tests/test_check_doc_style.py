#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for check_doc_style.py's References rule for setup guides and ADRs.

Nothing is run or written outside a temporary folder."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_doc_style as cds

ADR_PASS = """# ADR 1999: Example

## Decision

Text.

## References

- AWS: ["Some page"](https://docs.aws.amazon.com/x/), checked 2026-12-27
"""

ADR_NONE = """# ADR 1999: Example

## Decision

Text.

## References

- None: this decision rests on the project's own reasoning, checked 2026-12-27.
"""


class ReferencesTest(unittest.TestCase):
    def run_check(self, rel, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / rel
            path.parent.mkdir(parents=True)
            path.write_text(text)
            return [msg for _, msg in cds.check_references(path, text.splitlines())]

    def test_adr_with_dated_references_passes(self):
        self.assertEqual(self.run_check('docs/phase-1-x/adr/1999-example.md', ADR_PASS), [])

    def test_adr_none_form_passes(self):
        self.assertEqual(self.run_check('docs/phase-1-x/adr/1999-example.md', ADR_NONE), [])

    def test_adr_missing_section_fails(self):
        text = ADR_PASS.split('## References')[0]
        msgs = self.run_check('docs/phase-1-x/adr/1999-example.md', text)
        self.assertTrue(any('no "## References"' in m for m in msgs))

    def test_adr_undated_item_fails(self):
        text = ADR_PASS.replace(', checked 2026-12-27', '')
        msgs = self.run_check('docs/phase-1-x/adr/1999-example.md', text)
        self.assertTrue(any('checked YYYY-MM-DD' in m for m in msgs))

    def test_adr_references_not_last_fails(self):
        text = ADR_PASS + '\n## Open items\n\nSomething.\n'
        msgs = self.run_check('docs/phase-1-x/adr/1999-example.md', text)
        self.assertTrue(any('last section' in m for m in msgs))

    def test_adr_empty_references_fails(self):
        text = ADR_PASS.split('- AWS')[0]
        msgs = self.run_check('docs/phase-1-x/adr/1999-example.md', text)
        self.assertTrue(any('lists nothing' in m for m in msgs))

    def test_paid_standard_undated_fails(self):
        text = ADR_PASS + '- ISO: *ISO/IEC 27001:2022* (a paid standard; not quoted here)\n'
        msgs = self.run_check('docs/phase-1-x/adr/1999-example.md', text)
        self.assertTrue(any('checked YYYY-MM-DD' in m for m in msgs))

    def test_template_is_not_checked(self):
        self.assertEqual(self.run_check('docs/adr/0000-template.md', '# T\n'), [])

    def test_setup_guide_still_checked(self):
        msgs = self.run_check('docs/phase-1-x/setup/guide.md', '# Guide\n\n## Steps\n')
        self.assertTrue(any('setup guide has no' in m for m in msgs))


if __name__ == '__main__':
    unittest.main()
