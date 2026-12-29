#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/check_bash_style.py: the bash script standard's file header, function header
blocks, and the rules for scripts and libraries.

The script template is the passing example, copied into a temporary folder; nothing is run or
written outside it."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_bash_style as cbs  # noqa: E402

TEMPLATE = Path(__file__).resolve().parents[2] / 'scripts' / 'templates' / 'script-template.sh'
RULE = '#' * 40
LICENSE = cbs.LICENSE

LIBRARY = f"""# shellcheck shell=bash
# helpers.bash
#
# Helpers.
#
{LICENSE}

{RULE}
# Say hello
{RULE}
function hello() {{
  echo hello
}}
"""


class TemplateTest(unittest.TestCase):
    """A copy of the script template, renamed, with its test beside it, passes every check."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / 'scripts' / 'area'
        (self.dir / 'tests').mkdir(parents=True)
        self.script = self.dir / 'example.sh'
        self.text = TEMPLATE.read_text().replace('# script-template.sh', '# example.sh', 1)
        self.write(self.text)
        (self.dir / 'tests' / 'example.bats').write_text('#!/usr/bin/env bats\n')

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        self.script.write_text(text)
        self.script.chmod(0o755)

    def messages(self):
        return [msg for _, msg in cbs.check(self.script)]

    def test_template_passes(self):
        self.assertEqual(cbs.check(self.script), [])

    def test_file_header_must_name_the_file(self):
        self.write(TEMPLATE.read_text())
        self.assertIn('the file header must name the file ("# example.sh")', self.messages())

    def test_license_line_is_required(self):
        self.write(self.text.replace(LICENSE, '# Licensed somehow.'))
        self.assertTrue(any('license line' in m for m in self.messages()))

    def test_shebang_and_strict_mode(self):
        self.write(self.text.replace('#!/usr/bin/env bash', '#!/bin/bash', 1).replace('set -Eeuo pipefail', 'set -e', 1))
        msgs = self.messages()
        self.assertIn('line 1 must be `#!/usr/bin/env bash`', msgs)
        self.assertIn('`set -Eeuo pipefail` must be in the first 3 lines', msgs)

    def test_main_must_be_called_last(self):
        self.write(self.text.rstrip() + '\necho trailing\n')
        self.assertIn('the last line must be `main "$@"`', self.messages())

    def test_required_options_and_exit_codes(self):
        self.write(self.text.replace('-n | --no-color)', '--no-colour)').replace('Exit codes:', 'Codes:'))
        msgs = self.messages()
        self.assertIn('parse_params must handle -n|--no-color', msgs)
        self.assertIn('usage must list the exit codes ("Exit codes:")', msgs)

    def test_common_library_and_traps(self):
        lines = [line for line in self.text.splitlines()
                 if 'lib/common.sh"' not in line and line.strip() != 'install_traps']
        self.write('\n'.join(lines) + '\n')
        msgs = self.messages()
        self.assertIn('must source lib/common.sh', msgs)
        self.assertIn('must call install_traps', msgs)

    def test_must_be_executable(self):
        self.script.chmod(0o644)
        self.assertIn('must be executable (git update-index --chmod=+x)', self.messages())

    def test_needs_a_test(self):
        (self.dir / 'tests' / 'example.bats').unlink()
        self.assertIn(f"needs a test: {self.dir / 'tests' / 'example.bats'}", self.messages())

    def test_a_script_inside_tests_needs_no_test(self):
        helper = self.dir / 'tests' / 'example.sh'
        helper.write_text(self.text)
        helper.chmod(0o755)
        self.assertEqual(cbs.check(helper), [])

    def test_missing_required_function(self):
        self.write(self.text.replace('function usage() {', 'function show_usage() {'))
        self.assertIn('missing the usage function', self.messages())


class HeaderBlockTest(unittest.TestCase):
    def test_complete_block_passes(self):
        lines = [RULE, '# Describe it', RULE, 'function f() {', '}']
        self.assertEqual(cbs.check_header_blocks(lines), [])

    def test_bare_function_definition(self):
        self.assertEqual(cbs.check_header_blocks(['f() {', '}']), [(1, 'write functions as `function name() {`')])

    def test_no_block_above(self):
        self.assertEqual(cbs.check_header_blocks(['# comment', 'function f() {']),
                         [(2, 'function f has no header block directly above it')])

    def test_function_on_the_first_line(self):
        self.assertEqual(cbs.check_header_blocks(['function f() {']),
                         [(1, 'function f has no header block directly above it')])

    def test_block_without_a_description(self):
        problems = cbs.check_header_blocks([RULE, RULE, 'function f() {'])
        self.assertEqual(len(problems), 1)
        self.assertIn('needs an opening', problems[0][1])

    def test_block_without_an_opening_line(self):
        problems = cbs.check_header_blocks(['# Describe it', RULE, 'function f() {'])
        self.assertIn('needs an opening', problems[0][1])

    def test_indented_function_is_checked(self):
        self.assertEqual(cbs.check_header_blocks(['  g() {'])[0][1], 'write functions as `function name() {`')


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'helpers.bash'

    def tearDown(self):
        self.tmp.cleanup()

    def test_library_passes_without_script_rules(self):
        self.path.write_text(LIBRARY)
        self.assertEqual(cbs.check(self.path), [])

    def test_library_first_line_and_no_main(self):
        self.path.write_text(LIBRARY.replace('# shellcheck shell=bash', '#!/usr/bin/env bash') + 'main "$@"\n')
        msgs = [m for _, m in cbs.check(self.path)]
        self.assertIn('line 1 of a library must be `# shellcheck shell=bash`', msgs)
        self.assertIn('a library is sourced, so it must not call main', msgs)

    def test_kinds_of_file(self):
        self.assertTrue(cbs.is_library(Path('scripts/lib/common.sh')))
        self.assertTrue(cbs.is_library(Path('scripts/lib/bats-helpers.bash')))
        self.assertFalse(cbs.is_library(Path('scripts/area/x.sh')))
        self.assertTrue(cbs.is_test(Path('scripts/area/tests/x.sh')))
        self.assertFalse(cbs.is_test(Path('scripts/area/x.sh')))


class MainTest(unittest.TestCase):
    def test_only_shell_files_are_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp) / 'helpers.bash'
            lib.write_text(LIBRARY)
            other = Path(tmp) / 'notes.txt'
            other.write_text('x')
            with mock.patch.object(sys, 'argv', ['check_bash_style.py', str(lib), str(other)]), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cbs.main(), 0)
        self.assertIn('Checked 1 shell files', out.getvalue())

    def test_problems_exit_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp) / 'helpers.bash'
            lib.write_text('echo no header\n')
            with mock.patch.object(sys, 'argv', ['check_bash_style.py', str(lib)]), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cbs.main(), 1)
        self.assertIn('helpers.bash:1: the file header must name the file', out.getvalue())


class ToolLicenseHeaderTest(unittest.TestCase):
    """Every Python tool and test in tools/ carries the GPL v3.0 line in its header (AGENTS.md,
    "License"), as a comment in its first two lines, not only somewhere in its text."""

    def test_every_tool_has_the_license_line_in_its_header(self):
        tools = Path(__file__).resolve().parents[1]
        files = sorted(tools.glob('*.py')) + sorted(tools.glob('tests/*.py'))
        self.assertTrue(files)
        missing = [str(f.relative_to(tools)) for f in files
                   if LICENSE not in f.read_text().splitlines()[:2]]
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
