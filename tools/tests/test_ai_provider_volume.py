#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for ai_provider_volume.py. Git runs only in a temporary repository."""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ai_provider_volume as volume
import check_merge_gate

PATTERNS = check_merge_gate.read_patterns('/.github/\n/tools/\n')


class PathKindTest(unittest.TestCase):
    def test_kinds(self):
        cases = {
            'tools/x.py': 'code',
            'mkdocs.yml': 'code',
            'docs/specs/phase-1/rl-verify.md': 'spec',
            'docs/phase-1-russetleaf-dev/adr/1053-x.md': 'spec',
            'docs/adr/0000-template.md': 'spec',
            'docs/phase-1-russetleaf-dev/plan.md': 'spec',
            'docs/phase-1-russetleaf-dev/setup/aws.md': 'procedure',
            'docs/runbooks/rollback-cilium.md': 'procedure',
            'docs/runbooks.md': 'procedure',
            'docs/security/policy.md': 'docs',
            'README.md': 'docs',
            'docs/phase-1-russetleaf-dev/roadmap.md': 'docs',
        }
        for path, kind in cases.items():
            with self.subTest(path=path):
                self.assertEqual(volume.path_kind(path), kind)


class ClassifyTest(unittest.TestCase):
    def test_production_by_paths_list(self):
        self.assertEqual(volume.classify(['README.md', '.github/workflows/a.yml'], PATTERNS),
                         'production')

    def test_highest_kind(self):
        self.assertEqual(volume.classify(['README.md', 'docs/specs/a.md'], PATTERNS), 'spec')
        self.assertEqual(volume.classify(['docs/specs/a.md', 'x.py'], PATTERNS), 'code')
        self.assertEqual(volume.classify(['README.md'], PATTERNS), 'docs')

    def test_old_path_of_rename_counts(self):
        self.assertEqual(volume.classify(['tools/old.py', 'scripts/new.py'], PATTERNS),
                         'production')


class ParseNumstatTest(unittest.TestCase):
    def test_plain_rename_and_binary(self):
        text = '3\t1\ta.md\0' '2\t2\t\0old.py\0new.py\0' '-\t-\timg.png\0'
        paths, lines, binary = volume.parse_numstat(text)
        self.assertEqual(paths, ['a.md', 'old.py', 'new.py', 'img.png'])
        self.assertEqual(lines, 8)
        self.assertEqual(binary, 1)

    def test_empty(self):
        self.assertEqual(volume.parse_numstat(''), ([], 0, 0))


class StatisticsTest(unittest.TestCase):
    def test_p90_nearest_rank(self):
        self.assertEqual(volume.p90(list(range(1, 11))), 9)
        self.assertEqual(volume.p90([5]), 5)

    def test_row_median_even(self):
        records = [{'lines': 1}, {'lines': 4}]
        self.assertEqual(volume.row('x', records), '| x | 2 | 5 | 2.5 | 4 |')


class RepositoryTest(unittest.TestCase):
    """A small repository: squash-merge marks, first parent and New York midnight."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.run_git('init', '--quiet', '--initial-branch=main')
        self.run_git('config', 'user.name', 'Test')
        self.run_git('config', 'user.email', 'test@example.invalid')
        self.run_git('config', 'commit.gpgsign', 'false')
        self.commit('.github/merge-gate-paths.txt', '/tools/\n', 'Paths list (#1)',
                    '2026-11-30T12:00:00-05:00')
        self.commit('tools/a.py', 'x\n', 'Tool (#2)', '2026-12-01T00:30:00-05:00')
        self.commit('docs/specs/s.md', 'a\nb\n', 'Spec (#3)', '2026-12-15T12:00:00-05:00')
        self.commit('README.md', 'r\n', 'Direct push, no mark', '2026-12-16T12:00:00-05:00')
        # 2026-12-31 23:30 New York is 2027-01-01 04:30 UTC: still in December.
        self.commit('README.md', 'r\ns\n', 'Docs (#4)', '2027-01-01T04:30:00+00:00')
        self.commit('README.md', 'r\ns\nt\n', 'January (#5)', '2027-01-01T12:00:00-05:00')

    def tearDown(self):
        self.tmp.cleanup()

    def run_git(self, *args, env=None):
        subprocess.run(['git', '-C', str(self.repo), *args], check=True, capture_output=True,
                       env=env, stdin=subprocess.DEVNULL)

    def commit(self, path, text, subject, date):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        self.run_git('add', path)
        env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        self.run_git('commit', '--quiet', '-m', subject, env=env)

    def test_measure(self):
        records = volume.measure(self.repo, 'main', '2026-12-01', '2027-01-01')
        self.assertEqual([r['class'] for r in records], ['production', 'spec', 'docs'])
        self.assertEqual([r['lines'] for r in records], [1, 2, 1])

    def test_main_prints_tiers(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = volume.main(['--ref', 'main', str(self.repo)])
        self.assertEqual(code, 0)
        self.assertIn('| small | 1 | 1 | 1 | 1 |', out.getvalue())
        self.assertIn('| full | 3 | 4 | 1 | 2 |', out.getvalue())

    def test_missing_paths_list_fails(self):
        self.run_git('rm', '--quiet', '.github/merge-gate-paths.txt')
        self.run_git('commit', '--quiet', '-m', 'Remove list')
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            self.assertEqual(volume.main(['--ref', 'main', str(self.repo)]), 1)
        self.assertIn('merge-gate-paths.txt', err.getvalue())


if __name__ == '__main__':
    unittest.main()
