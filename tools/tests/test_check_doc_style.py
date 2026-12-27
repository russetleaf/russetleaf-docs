#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for check_doc_style.py's References rule for setup guides, ADRs, security documents and
runbooks, and its rule that notes and warnings are GitHub-style alerts.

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

    def test_paid_standard_phrase_fails_even_when_dated(self):
        text = ADR_PASS + '- ISO: *ISO/IEC 27001:2022* (a paid standard; not quoted here), checked 2026-12-27\n'
        msgs = self.run_check('docs/phase-1-x/adr/1999-example.md', text)
        self.assertTrue(any('sold standard' in m for m in msgs))

    def test_security_document_dated_references_pass(self):
        text = '# Policy\n\nText.\n\n## References\n\n- NIST: ["A page"](https://csrc.nist.gov/x), checked 2026-12-27\n'
        self.assertEqual(self.run_check('docs/security/policy.md', text), [])

    def test_security_document_without_references_passes(self):
        self.assertEqual(self.run_check('docs/security/threat-model.md', '# Threat model\n\nText.\n'), [])

    def test_security_document_undated_item_fails(self):
        text = '# Policy\n\n## References\n\n- NIST: ["A page"](https://csrc.nist.gov/x)\n'
        msgs = self.run_check('docs/security/policy.md', text)
        self.assertTrue(any('checked YYYY-MM-DD' in m for m in msgs))

    def test_security_document_paid_standard_fails(self):
        text = '# Policy\n\n## References\n\n- ISO/IEC 27001:2022, Annex A control 5.1 (a paid standard; not quoted here)\n'
        msgs = self.run_check('docs/security/policy.md', text)
        self.assertTrue(any('sold standard' in m for m in msgs))
        self.assertTrue(any('checked YYYY-MM-DD' in m for m in msgs))

    def test_runbook_undated_item_fails(self):
        text = '# Runbook\n\n## References\n\n- Sidero Labs: ["A page"](https://docs.siderolabs.com/x)\n\n## Other\n\n- Not a reference\n'
        msgs = self.run_check('docs/runbooks/rollback-cilium.md', text)
        self.assertEqual(sum('checked YYYY-MM-DD' in m for m in msgs), 1)

    def test_runbook_paid_standard_outside_references_fails(self):
        text = '# Runbook\n\nAs ISO/IEC 27001 says (not quoted here).\n'
        msgs = self.run_check('docs/runbooks/dispose-equipment.md', text)
        self.assertTrue(any('sold standard' in m for m in msgs))

    def test_runbook_index_is_not_checked(self):
        text = '# Runbooks\n\n## References\n\n- Undated item\n'
        self.assertEqual(self.run_check('docs/runbooks.md', text), [])

    def test_template_is_not_checked(self):
        self.assertEqual(self.run_check('docs/adr/0000-template.md', '# T\n'), [])

    def test_setup_guide_still_checked(self):
        msgs = self.run_check('docs/phase-1-x/setup/guide.md', '# Guide\n\n## Steps\n')
        self.assertTrue(any('setup guide has no' in m for m in msgs))


if __name__ == '__main__':
    unittest.main()


class NotesTest(unittest.TestCase):
    def run_check(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'page.md'
            path.write_text(text)
            return [msg for _, msg in cds.check(path, cds.load_vocab())]

    def test_alerts_pass(self):
        for kind in cds.ALERT_TYPES:
            with self.subTest(kind=kind):
                self.assertEqual(self.run_check(f'# Page\n\n> [!{kind}]\n> Text of the note.\n'), [])

    def test_indented_alert_in_list_passes(self):
        self.assertEqual(self.run_check('# Page\n\n1. Step.\n\n    > [!NOTE]\n    > Text.\n'), [])

    def test_zensical_admonition_fails(self):
        msgs = self.run_check('# Page\n\n!!! note\n    Text of the note.\n')
        self.assertTrue(any('Zensical admonition' in m for m in msgs))

    def test_bold_label_fails(self):
        for label in ('Note', 'Warning', 'Important', 'Tip'):
            with self.subTest(label=label):
                msgs = self.run_check(f'# Page\n\n**{label}:** text of the note.\n')
                self.assertTrue(any('bold' in m for m in msgs))

    def test_other_alert_types_and_lowercase_fail(self):
        for marker in ('[!TIP]', '[!CAUTION]', '[!note]'):
            with self.subTest(marker=marker):
                msgs = self.run_check(f'# Page\n\n> {marker}\n> Text.\n')
                self.assertTrue(any('alert' in m for m in msgs))

    def test_adr_update_note_passes(self):
        self.assertEqual(self.run_check('# Page\n\n> **Update (2026-12-27):** text.\n'), [])

    def test_admonition_in_code_block_passes(self):
        self.assertEqual(self.run_check('# Page\n\n```markdown\n!!! note\n**Note:** x\n```\n'), [])

    def test_other_bold_labels_pass(self):
        self.assertEqual(self.run_check('# Page\n\n**Expected:** text.\n\n- **Notes:** a field.\n'), [])


class QuotedTextTest(unittest.TestCase):
    """Quoted text stays verbatim: a standard's own words may say "you"."""

    def run_check(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'page.md'
            path.write_text(text)
            return [msg for _, msg in cds.check(path, cds.load_vocab())]

    def test_quote_on_one_line_passes(self):
        self.assertEqual(self.run_check('Google says "you should add a key".\n'), [])

    def test_quote_over_two_lines_passes(self):
        text = 'Google says "your organization should have\nmore than one account, so you can recover".\n'
        self.assertEqual(self.run_check(text), [])

    def test_curly_quote_over_two_lines_passes(self):
        self.assertEqual(self.run_check('It says “you can’t\nundo this”.\n'), [])

    def test_text_after_a_closed_quote_is_checked(self):
        msgs = self.run_check('It says "a key"\nand then you add it.\n')
        self.assertTrue(any('second person' in m for m in msgs))

    def test_open_quote_ends_at_the_paragraph(self):
        msgs = self.run_check('An unclosed "quote\n\nThen you write.\n')
        self.assertTrue(any('second person' in m for m in msgs))

    def test_blockquote_passes(self):
        self.assertEqual(self.run_check('> If you lose the key, you can recover it.\n'), [])

    def test_alert_text_is_still_checked(self):
        msgs = self.run_check('> [!NOTE]\n> Then you run the command.\n')
        self.assertTrue(any('second person' in m for m in msgs))

    def test_plain_text_still_checked(self):
        msgs = self.run_check('Then you can\'t stop.\n')
        self.assertTrue(any('second person' in m for m in msgs))
        self.assertTrue(any('contraction' in m for m in msgs))
