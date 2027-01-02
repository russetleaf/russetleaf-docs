#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for gen_agents_readme.py. Nothing is written outside a temporary folder."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_agents_readme as gen

REPO = Path(__file__).resolve().parents[2]

AGENT = """---
name: {name}
description: Does {name} things | with a pipe.
tools: Read, Bash
---

Body text.
"""

SKILL = """---
name: handoff
description: Use whenever giving the operator steps.
---

# Hand-off protocol
"""

SETTINGS = {
    'hooks': {
        'Stop': [{'hooks': [{'type': 'command',
                             'command': 'python3 "$CLAUDE_PROJECT_DIR/tools/stop_hook.py"'}]}],
        'PreToolUse': [{'matcher': 'Bash|Read',
                        'hooks': [{'type': 'command',
                                   'command': 'python3 "$CLAUDE_PROJECT_DIR/tools/guard.py"'}]}],
    },
    'statusLine': {'type': 'command', 'command': 'python3 "$CLAUDE_PROJECT_DIR/tools/stop_hook.py"'},
}

README = """# Agent setup

Hand-written introduction.

<!-- BEGIN GENERATED agents: tools/gen_agents_readme.py; do not edit -->
stale agents
<!-- END GENERATED agents -->

Hand-written middle.

<!-- BEGIN GENERATED hooks: tools/gen_agents_readme.py; do not edit -->
<!-- END GENERATED hooks -->

<!-- BEGIN GENERATED skills: tools/gen_agents_readme.py; do not edit -->
<!-- END GENERATED skills -->

Hand-written end.
"""


class Fixture:
    """A small repo in a temporary folder with agents, settings, skills and a README."""

    def __init__(self, folder, readme=README):
        self.root = Path(folder)
        agents = self.root / '.claude' / 'agents'
        agents.mkdir(parents=True)
        for role in ('verifier', 'prep'):
            (agents / f'{role}.md').write_text(AGENT.format(name=f'rl-agent-{role}'),
                                               encoding='utf-8')
        (self.root / '.claude' / 'settings.json').write_text(json.dumps(SETTINGS),
                                                             encoding='utf-8')
        tools = self.root / 'tools'
        tools.mkdir()
        (tools / 'stop_hook.py').write_text('"""Stop hook: check the reply.\n\nMore."""\n',
                                            encoding='utf-8')
        (tools / 'guard.py').write_text('"""Guard hook: refuse unsafe calls."""\n',
                                        encoding='utf-8')
        skill = self.root / '.agents' / 'skills' / 'handoff'
        skill.mkdir(parents=True)
        (skill / 'SKILL.md').write_text(SKILL, encoding='utf-8')
        (self.root / '.claude' / 'skills').mkdir()
        os.symlink('../../.agents/skills/handoff', self.root / '.claude' / 'skills' / 'handoff')
        self.readme = self.root / gen.README
        self.readme.parent.mkdir(parents=True)
        self.readme.write_text(readme, encoding='utf-8')

    def run(self, *flags):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = gen.main([*flags, '--root', str(self.root)])
        return code, out.getvalue(), err.getvalue()


class FrontmatterTest(unittest.TestCase):
    def test_reads_key_value_pairs_with_colons_in_the_value(self):
        fields = gen.parse_frontmatter('---\nname: a\ndescription: x: y\n---\nbody\n', 'f')
        self.assertEqual(fields, {'name': 'a', 'description': 'x: y'})

    def test_missing_frontmatter_is_an_error(self):
        with self.assertRaises(gen.GenerateError):
            gen.parse_frontmatter('# Title\n', 'f')

    def test_unclosed_frontmatter_is_an_error(self):
        with self.assertRaises(gen.GenerateError):
            gen.parse_frontmatter('---\nname: a\n', 'f')


class GenerateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_write_fills_the_sections_and_keeps_the_hand_written_text(self):
        code, out, _ = self.fixture.run()
        self.assertEqual(code, 0)
        self.assertIn('rewritten', out)
        text = self.fixture.readme.read_text(encoding='utf-8')
        for line in ('Hand-written introduction.', 'Hand-written middle.', 'Hand-written end.'):
            self.assertIn(line, text)
        self.assertNotIn('stale agents', text)
        # Agents sorted by name, pipes escaped, tools listed.
        self.assertLess(text.index('| `rl-agent-prep` |'), text.index('| `rl-agent-verifier` |'))
        self.assertIn('Does rl-agent-prep things \\| with a pipe.', text)
        self.assertIn('| `rl-agent-prep` | Read, Bash |', text)
        # Hooks in event order, matcher alternatives split, docstring first line, status line.
        self.assertLess(text.index('| `PreToolUse` |'), text.index('| `Stop` |'))
        self.assertIn('| `PreToolUse` | `Bash`, `Read` |', text)
        self.assertIn('| Stop hook: check the reply. |', text)
        self.assertIn('| `statusLine` | None |', text)
        # Skills with the .claude/skills link.
        self.assertIn('`.agents/skills/handoff/SKILL.md`, linked as `.claude/skills/handoff`',
                      text)
        # Blank lines around each table, so it renders.
        self.assertIn('do not edit -->\n\n| Agent |', text)

    def test_check_fails_when_stale_and_writes_nothing(self):
        code, _, err = self.fixture.run('--check')
        self.assertEqual(code, 1)
        self.assertIn('is stale', err)
        self.assertEqual(self.fixture.readme.read_text(encoding='utf-8'), README)

    def test_check_passes_once_generated(self):
        self.fixture.run()
        code, out, _ = self.fixture.run('--check')
        self.assertEqual(code, 0)
        self.assertIn('current', out)

    def test_check_fails_after_a_source_changes(self):
        self.fixture.run()
        agent = self.fixture.root / '.claude' / 'agents' / 'prep.md'
        agent.write_text(AGENT.format(name='rl-agent-prep').replace('Read, Bash', 'Read'),
                         encoding='utf-8')
        code, _, _ = self.fixture.run('--check')
        self.assertEqual(code, 1)

    def test_regenerating_is_stable(self):
        self.fixture.run()
        first = self.fixture.readme.read_text(encoding='utf-8')
        self.fixture.run()
        self.assertEqual(self.fixture.readme.read_text(encoding='utf-8'), first)


class MarkerErrorTest(unittest.TestCase):
    def run_with(self, readme):
        with tempfile.TemporaryDirectory() as folder:
            return Fixture(folder, readme).run('--check')

    def test_missing_section_is_an_error(self):
        readme = README.replace('<!-- BEGIN GENERATED skills: tools/gen_agents_readme.py;'
                                ' do not edit -->\n<!-- END GENERATED skills -->\n', '')
        code, _, err = self.run_with(readme)
        self.assertEqual(code, 2)
        self.assertIn('skills section', err)

    def test_repeated_section_is_an_error(self):
        block = ('<!-- BEGIN GENERATED hooks: tools/gen_agents_readme.py; do not edit -->\n'
                 '<!-- END GENERATED hooks -->\n')
        code, _, err = self.run_with(README + '\n' + block)
        self.assertEqual(code, 2)
        self.assertIn('hooks section', err)

    def test_unknown_section_is_an_error(self):
        code, _, err = self.run_with(README + '\n<!-- BEGIN GENERATED other -->\n'
                                     '<!-- END GENERATED other -->\n')
        self.assertEqual(code, 2)
        self.assertIn("unknown generated section 'other'", err)

    def test_end_before_begin_is_an_error(self):
        readme = README.replace(
            '<!-- BEGIN GENERATED skills: tools/gen_agents_readme.py; do not edit -->\n'
            '<!-- END GENERATED skills -->',
            '<!-- END GENERATED skills -->\n'
            '<!-- BEGIN GENERATED skills: tools/gen_agents_readme.py; do not edit -->')
        code, _, err = self.run_with(readme)
        self.assertEqual(code, 2)
        self.assertIn('END marker comes before BEGIN', err)


class RepoTest(unittest.TestCase):
    def test_the_repo_readme_is_current(self):
        """The committed README matches the committed agents, settings and skills."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = gen.main(['--check', '--root', str(REPO)])
        self.assertEqual(code, 0, err.getvalue())


if __name__ == '__main__':
    unittest.main()
