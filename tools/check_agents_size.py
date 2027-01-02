#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Check that AGENTS.md stays within its size budget of 24 KiB (ADR 1068).

The budget leaves room under Codex's `project_doc_max_bytes` (32 KiB by default), after which
Codex stops adding instruction files, for nested AGENTS.md files and the user's own; it also keeps
the file well under the 40,000 characters at which Claude Code warns about a large memory file.

Prints each file's size in bytes. With `--fail`, which the pre-commit hook passes since AGENTS.md
came under the budget (decision log, 2026-12-30), a file over the budget prints an error and exits
1; without it, a warning and exit 0. A file that does not exist is skipped.

Usage: tools/check_agents_size.py [--fail] [files...]
       (default: AGENTS.md at the top of the repo)
"""
import argparse
import sys
from pathlib import Path

BUDGET_BYTES = 24 * 1024


def size_report(path, size, budget=BUDGET_BYTES):
    """Return (over the budget, message) for a file of `size` bytes."""
    over = size > budget
    kib = size / 1024
    if over:
        return True, (f'{path}: {size} bytes ({kib:.1f} KiB), {size - budget} bytes over the'
                      f' {budget // 1024} KiB budget; move rules to the layer where they apply'
                      ' (ADR 1068)')
    return False, f'{path}: {size} bytes ({kib:.1f} KiB), within the {budget // 1024} KiB budget'


def main(argv):
    parser = argparse.ArgumentParser(description='Check the size of AGENTS.md against its budget.')
    parser.add_argument('--fail', action='store_true',
                        help='exit 1 when a file is over the budget (default: warn only)')
    parser.add_argument('files', nargs='*', default=['AGENTS.md'])
    args = parser.parse_args(argv)
    over_any = False
    for name in args.files:
        path = Path(name)
        if not path.is_file():
            continue
        over, message = size_report(path, path.stat().st_size)
        if over:
            over_any = True
            message = ('error: ' if args.fail else 'warning: ') + message
        print(message)
    return 1 if over_any and args.fail else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
