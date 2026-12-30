#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for this repository's merge-gate paths list, `.github/merge-gate-paths.txt`.

The list (merge-gate decision 6, option A) is read through the matcher of
tools/check_merge_gate.py, so these tests check what the gate itself will decide: the shared
tooling, the CI workflows, the Renovate preset, the list itself and the agents' controls
(.claude/settings.json and .claude/agents/, decision 12) are production; documents, the agents'
prose rules (AGENTS.md, CLAUDE.md, the skills) and the repo's other scripts are not, and every pattern is anchored to the root. Each repository
keeps its own copy of this file for its own list; tools/tests/test_check_merge_gate.py is the
shared, identical copy.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import check_merge_gate as gate  # noqa: E402

PATTERNS = gate.read_patterns((ROOT / gate.PATHS_FILE).read_text(encoding='utf-8'))


class PathsListTest(unittest.TestCase):

    def test_shared_tooling_is_production(self):
        for path in ('tools/check_merge_gate.py', '.github/workflows/ci.yml', gate.PATHS_FILE,
                     'scripts/lib/common.sh', 'renovate/default.json'):
            with self.subTest(path=path):
                self.assertIsNotNone(gate.deciding_pattern(path, PATTERNS))

    def test_agent_controls_are_production(self):
        # Merge-gate decision 12, option A: the guard hook's wiring and the agent definitions.
        for path in ('.claude/settings.json', '.claude/agents/reviewer.md'):
            with self.subTest(path=path):
                self.assertIsNotNone(gate.deciding_pattern(path, PATTERNS))

    def test_agent_prose_rules_are_not_production(self):
        # Merge-gate decision 12, option A: the prose rules stay off the list.
        for path in ('AGENTS.md', 'CLAUDE.md', '.agents/skills/x/SKILL.md',
                     '.claude/settings.local.json', 'docs/.claude/settings.json'):
            with self.subTest(path=path):
                self.assertIsNone(gate.deciding_pattern(path, PATTERNS))

    def test_the_list_is_anchored(self):
        for path in ('docs/overview.md', 'docs/tools/index.md', 'scripts/aws/bootstrap.sh'):
            with self.subTest(path=path):
                self.assertIsNone(gate.deciding_pattern(path, PATTERNS))


if __name__ == '__main__':
    unittest.main()
