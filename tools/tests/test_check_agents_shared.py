#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for check_agents_shared.py. Nothing is run or written outside a temporary folder.

The fixtures in fixtures/agents_shared/ are the AGENTS.md files of the other four repos as they
were on their main branches on 2026-12-30, saved as .txt so the Markdown checks skip them.
"""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_agents_shared as cas

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / 'docs' / 'agents' / 'README.md'
SHARED = ROOT / 'AGENTS.md'
FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'agents_shared'
REPOS = ['russetleaf-gitops', 'russetleaf-infra', 'russetleaf-llm-summarizer',
         'russetleaf-wordpress']

SMALL_README = """# Agent setup

## Shared rules for the other repos

```markdown
See [the shared rules](https://example.org/AGENTS.md); read them first.
```

| Section (anchor) | Shared rules |
|---|---|
| Never (`#never`) | Never push to `main` directly; Never print a file (`ls` only), the caches |
| Working in the repo (`#working-in-the-repo`) | Fix related gaps in the same change; Record decisions |

## Layers

| Layer | Where |
|---|---|
| Ignored (`#ignored`) | Not a shared rule |
"""

SMALL_SHARED = """# Instructions

## Never

- **Never push to `main` directly:** use a pull request.
- **Never print a file that can hold a credential.**

## Always

### Working in the repo

- **Fix related gaps in the same change:** fix them now.
- **Record decisions** in the decision log.
- **Commit after each finished file or step,** and push.
"""

POINTER = 'See [the shared rules](https://example.org/AGENTS.md); read them first.'


def run_main(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cas.main([str(arg) for arg in args])
    return code, out.getvalue(), err.getvalue()


class ParseReadmeTest(unittest.TestCase):
    def test_reads_the_pointer_and_the_table_only(self):
        pointer, sections = cas.parse_readme(SMALL_README)
        self.assertEqual(pointer, POINTER)
        self.assertEqual([anchor for _s, anchor, _e in sections], ['never', 'working-in-the-repo'])
        self.assertEqual(sections[0][2], ['Never push to `main` directly',
                                          'Never print a file (`ls` only), the caches'])

    def test_a_readme_without_the_section_is_an_input_error(self):
        with self.assertRaises(cas.InputError):
            cas.parse_readme('# Agent setup\n')

    def test_the_real_readme_lists_every_section(self):
        pointer, sections = cas.parse_readme(README.read_text(encoding='utf-8'))
        self.assertIn('russetleaf-docs/blob/main/AGENTS.md', pointer)
        self.assertIn('license', [anchor for _s, anchor, _e in sections])


class RuleKeyTest(unittest.TestCase):
    def test_drops_parentheses_and_cuts_at_the_first_comma(self):
        self.assertEqual(cas.rule_key('Decision briefs (`#decision-briefs`), the full form'),
                         'Decision briefs')
        self.assertEqual(cas.rule_key('The bash script standard (template, bats, checks)'),
                         'The bash script standard')

    def test_split_keeps_semicolons_inside_parentheses(self):
        self.assertEqual(cas.split_top('A (b; c); D', ';'), ['A (b; c)', 'D'])


class RepoModeTest(unittest.TestCase):
    def setUp(self):
        self.pointer, sections = cas.parse_readme(SMALL_README)
        self.keys = cas.shared_keys(sections, SMALL_SHARED)

    def problems(self, body):
        return cas.check_repo_file(f'# Repo\n\n{POINTER}\n\n{body}', self.pointer, self.keys)

    def test_repo_specific_rules_pass(self):
        self.assertEqual(self.problems('## Layout\n\n- **Pins:** by digest.\n'
                                       '- **Never committed:** state files.\n'
                                       '- **Record of builds** is kept in CI.\n'), [])

    def test_a_missing_pointer_fails(self):
        problems = cas.check_repo_file('# Repo\n\n## Layout\n', self.pointer, self.keys)
        self.assertEqual(len(problems), 1)
        self.assertIn('pointer line', problems[0][1])

    def test_a_repeated_lead_in_fails(self):
        problems = self.problems('- **Never push to `main` directly:** never.\n')
        self.assertEqual(len(problems), 1)
        self.assertIn('Never push to `main` directly', problems[0][1])

    def test_older_wording_sharing_five_words_fails(self):
        problems = self.problems('- **Fix related gaps in the same piece of work.** Now.\n')
        self.assertEqual(len(problems), 1)

    def test_a_lead_in_from_the_shared_file_fails(self):
        problems = self.problems('- **Commit after each finished file or step.**\n')
        self.assertEqual(len(problems), 1)

    def test_a_repeated_heading_fails(self):
        self.assertEqual(len(self.problems('### Record decisions\n')), 1)

    def test_a_rule_cited_in_the_text_passes(self):
        self.assertEqual(self.problems('- **Skips:** meet the shared rule "Record decisions".\n'),
                         [])

    def test_code_blocks_are_skipped(self):
        self.assertEqual(self.problems('```markdown\n- **Record decisions** here\n```\n'), [])


class SourceModeTest(unittest.TestCase):
    def setUp(self):
        _pointer, self.sections = cas.parse_readme(SMALL_README)

    def test_a_file_holding_every_listed_rule_passes(self):
        self.assertEqual(cas.check_source_file(SMALL_SHARED, self.sections), [])

    def test_a_missing_anchor_fails(self):
        text = SMALL_SHARED.replace('### Working in the repo', '### Working here')
        problems = cas.check_source_file(text, self.sections)
        self.assertEqual(len(problems), 1)
        self.assertIn('#working-in-the-repo', problems[0][1])

    def test_a_renamed_rule_fails(self):
        text = SMALL_SHARED.replace('**Record decisions**', '**Log decisions**')
        problems = cas.check_source_file(text, self.sections)
        self.assertEqual(len(problems), 1)
        self.assertIn('Record decisions', problems[0][1])


class RealFilesTest(unittest.TestCase):
    """The real README, russetleaf-docs' AGENTS.md and the four repos' files, passed in-process."""

    def test_the_shared_agents_md_holds_every_rule_the_readme_lists(self):
        code, out, err = run_main('--readme', README, '--source', SHARED)
        self.assertEqual((code, out, err), (0, '', ''))

    def test_each_other_repo_passes(self):
        for repo in REPOS:
            with self.subTest(repo=repo):
                code, out, _err = run_main('--readme', README, '--shared-agents', SHARED,
                                           FIXTURES / f'{repo}.AGENTS.txt')
                self.assertEqual((code, out), (0, ''))

    def test_the_shared_agents_md_fails_as_a_repo_file(self):
        code, out, _err = run_main('--readme', README, '--shared-agents', SHARED, SHARED)
        self.assertEqual(code, 1)
        self.assertIn('pointer line', out)
        self.assertIn('repeats the shared rule', out)

    def test_a_fixture_with_a_shared_rule_pasted_in_fails(self):
        text = (FIXTURES / 'russetleaf-infra.AGENTS.txt').read_text(encoding='utf-8')
        text += '\n- **Fix related gaps in the same piece of work.** Fix them now.\n'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'AGENTS.txt'
            path.write_text(text, encoding='utf-8')
            code, out, _err = run_main('--readme', README, '--shared-agents', SHARED, path)
        self.assertEqual(code, 1)
        self.assertIn('Fix related gaps', out)

    def test_a_missing_input_exits_2(self):
        code, _out, err = run_main('--readme', '/nonexistent/README.txt', SHARED)
        self.assertEqual(code, 2)
        self.assertIn('error:', err)


if __name__ == '__main__':
    unittest.main()
