#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for rl_cross_review/classify.py and rl_cross_review/changes.py. Repositories are temporary."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rl_cross_review_helpers import TOOLS, make_repo, write_files
import check_merge_gate
from rl_cross_review import changes, classify

REAL_LIST = (TOOLS.parent / '.github' / 'merge-gate-paths.txt').read_text(encoding='utf-8')
FILLED = '## Summary\n\nx\n\n## Change\n\n- **Type:** normal\n'
NOT_PRODUCTION = '## Summary\n\nx\n\n## Change\n\nNot a production change\n'


class Kind(unittest.TestCase):
    def test_path_kinds(self):
        cases = {
            'tools/x.py': 'code', 'README': 'code', '.github/workflows/ci.yml': 'code',
            'docs/specs/phase-1/rl-cross-review.md': 'spec',
            'docs/phase-1-russetleaf-dev/adr/1068-x.md': 'spec',
            'docs/phase-1-russetleaf-dev/plan.md': 'spec',
            'docs/phase-1-russetleaf-dev/setup/aws.md': 'procedure',
            'docs/runbooks/restore.md': 'procedure', 'docs/runbooks.md': 'procedure',
            'docs/overview.md': 'docs', 'README.md': 'docs', 'AGENTS.md': 'docs',
        }
        for path, kind in cases.items():
            self.assertEqual(classify.path_kind(path), kind, path)

    def test_highest_kind_wins(self):
        self.assertEqual(classify.change_kind(['docs/a.md', 'docs/runbooks.md']), 'procedure')
        self.assertEqual(classify.change_kind(['docs/a.md', 'x.sh', 'docs/specs/a.md']), 'code')


class Classify(unittest.TestCase):
    patterns = check_merge_gate.read_patterns(REAL_LIST)

    def test_a_file_on_the_merge_gate_list_is_production(self):
        result = classify.classify(['tools/rl_cross_review/policy.toml'], self.patterns)
        self.assertTrue(result.production)
        self.assertEqual(result.source, 'paths')
        self.assertIn('/tools/', result.reasons[0])

    def test_a_renames_old_path_counts(self):
        result = classify.classify(['tools/old.py', 'docs/new.md'], self.patterns)
        self.assertTrue(result.production)

    def test_docs_only_is_not_production(self):
        result = classify.classify(['docs/overview.md'], self.patterns)
        self.assertEqual((result.production, result.kind, result.source),
                         (False, 'docs', 'none'))

    def test_filled_change_section_adds_production(self):
        result = classify.classify(['docs/overview.md'], self.patterns, body=FILLED)
        self.assertEqual((result.production, result.source), (True, 'change-section'))
        result = classify.classify(['docs/overview.md'], self.patterns, body=NOT_PRODUCTION)
        self.assertFalse(result.production)

    def test_body_never_removes_production(self):
        result = classify.classify(['tools/x.py'], self.patterns, body=NOT_PRODUCTION)
        self.assertTrue(result.production)

    def test_unreadable_list_fails_closed(self):
        result = classify.classify(['docs/a.md'], None, patterns_error='missing')
        self.assertTrue(result.production)
        self.assertIn('fail closed', result.reasons[0])

    def test_caller_may_raise(self):
        result = classify.classify(['docs/a.md'], self.patterns, caller='production')
        self.assertEqual((result.production, result.source), (True, 'caller'))
        result = classify.classify(['docs/a.md'], self.patterns, caller='spec')
        self.assertEqual((result.production, result.kind), (False, 'spec'))

    def test_caller_may_not_lower(self):
        with self.assertRaises(classify.ClassError):
            classify.classify(['tools/x.py'], self.patterns, caller='docs')
        with self.assertRaises(classify.ClassError):
            classify.classify(['docs/specs/a.md'], self.patterns, caller='procedure')
        with self.assertRaises(classify.ClassError):
            classify.classify(['a.md'], self.patterns, caller='approved')

    def test_production_is_kept_when_the_caller_names_the_same_kind(self):
        result = classify.classify(['tools/x.py'], self.patterns, caller='code')
        self.assertTrue(result.production)


class FromGit(unittest.TestCase):
    def test_list_is_read_from_the_base_not_the_head(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, base, head = make_repo(tmp, {'docs/a.md': 'a\n'},
                                         {'.github/merge-gate-paths.txt': '/nothing/\n',
                                          'tools/x.py': 'x\n'})
            patterns, error = classify.base_patterns(repo, base)
            self.assertIsNone(error)
            result = classify.classify(['tools/x.py'], patterns)
            self.assertTrue(result.production)

    def test_missing_list_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, base, _ = make_repo(tmp, {'a.md': 'a\n'}, {'b.md': 'b\n'}, paths_list=None)
            patterns, error = classify.base_patterns(repo, base)
            self.assertIsNone(patterns)
            self.assertIn('merge-gate-paths.txt', error)

    def test_from_refs_lists_renames_both_ways(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, base, head = make_repo(tmp, {'tools/old.py': 'line\n' * 20}, {},
                                         renames=[('tools/old.py', 'docs/new.py')])
            text, paths, base_sha, head_sha = changes.from_refs(repo, base, head)
            self.assertEqual((base_sha, head_sha), (base, head))
            self.assertEqual(sorted(paths), ['docs/new.py', 'tools/old.py'])
            self.assertIn('rename from tools/old.py', text)

    def test_dirty_tree_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, base, head = make_repo(tmp, {'a.md': 'a\n'}, {'a.md': 'b\n'})
            write_files(repo, {'a.md': 'dirty\n'})
            with self.assertRaises(changes.ChangeError):
                changes.from_refs(repo, base, head)


DIFF = """diff --git a/tools/a.py b/tools/a.py
index 1..2 100644
--- a/tools/a.py
+++ b/tools/a.py
@@ -1 +1 @@
-x
+y
diff --git a/docs/old.md b/docs/new.md
similarity index 100%
rename from docs/old.md
rename to docs/new.md
diff --git a/docs/gone.md b/docs/gone.md
deleted file mode 100644
--- a/docs/gone.md
+++ /dev/null
@@ -1 +0,0 @@
-gone
"""


class DiffText(unittest.TestCase):
    def test_paths_from_diff(self):
        self.assertEqual(changes.paths_from_diff(DIFF),
                         ['tools/a.py', 'docs/old.md', 'docs/new.md', 'docs/gone.md'])

    def test_split_by_file(self):
        parts = changes.split_by_file(DIFF)
        self.assertEqual([path for path, _ in parts],
                         ['tools/a.py', 'docs/new.md', 'docs/gone.md'])
        self.assertEqual(''.join(part for _, part in parts), DIFF)
        self.assertEqual(changes.split_by_file('--- a\n+++ b\n'), [(None, '--- a\n+++ b\n')])

    def test_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'change.diff'
            path.write_text(DIFF, encoding='utf-8')
            text, paths, digest = changes.from_file(path)
            self.assertEqual(len(digest), 64)
            self.assertIn('docs/gone.md', paths)
            path.write_text('not a diff\n', encoding='utf-8')
            with self.assertRaises(changes.ChangeError):
                changes.from_file(path)

    def test_parse_name_status(self):
        text = 'M\0tools/a.py\0R100\0docs/old.md\0docs/new.md\0D\0x\0'
        self.assertEqual(changes.parse_name_status(text),
                         ['tools/a.py', 'docs/old.md', 'docs/new.md', 'x'])


class Scan(unittest.TestCase):
    """The scan runs a stand-in gitleaks written to a temporary folder."""

    def fake(self, tmp, code):
        script = Path(tmp) / 'gitleaks'
        record = Path(tmp) / 'record'
        script.write_text('#!/bin/sh\n'
                          f'pwd > "{record}"\n'
                          f'env | grep -c "^GITLEAKS_" >> "{record}"\n'
                          f'echo "$@" >> "{record}"\n'
                          f'cat > /dev/null\nexit {code}\n', encoding='utf-8')
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        return str(script), record

    def test_clean_diff_passes_from_an_empty_folder_with_no_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            script, record = self.fake(tmp, 0)
            with mock.patch.dict(os.environ, {'GITLEAKS_CONFIG': 'allow-everything.toml'}):
                changes.scan_secrets(DIFF, script)
            cwd, count, args = record.read_text().splitlines()[:3]
            self.assertIn('rl-cross-review-scan-', cwd)
            self.assertEqual(count, '0')
            self.assertIn('--ignore-gitleaks-allow', args)
            self.assertIn('stdin', args)

    def test_a_finding_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            script, _ = self.fake(tmp, 1)
            with self.assertRaisesRegex(changes.ChangeError, 'possible secret'):
                changes.scan_secrets(DIFF, script)

    def test_a_scanner_that_cannot_run_refuses(self):
        with self.assertRaisesRegex(changes.ChangeError, 'could not run'):
            changes.scan_secrets(DIFF, '/nonexistent/gitleaks')
        with tempfile.TemporaryDirectory() as tmp:
            script, _ = self.fake(tmp, 126)
            with self.assertRaisesRegex(changes.ChangeError, 'failed'):
                changes.scan_secrets(DIFF, script)


if __name__ == '__main__':
    unittest.main()
