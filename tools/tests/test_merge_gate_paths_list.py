#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for this repository's merge-gate paths list, `.github/merge-gate-paths.txt`.

The list (merge-gate decision 6, option A) is read through the matcher of
tools/check_merge_gate.py, so these tests check what the gate itself will decide: the shared
tooling, the CI workflows, the Renovate preset and the list itself are production; documents and
the repo's other scripts are not, and every pattern is anchored to the root. Each repository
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

    def test_the_list_is_anchored(self):
        for path in ('docs/overview.md', 'docs/tools/index.md', 'scripts/aws/bootstrap.sh'):
            with self.subTest(path=path):
                self.assertIsNone(gate.deciding_pattern(path, PATTERNS))


if __name__ == '__main__':
    unittest.main()
