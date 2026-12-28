#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Check that each improvement ID in a phase's improvements list is used by one row only.

The list's own rule: IDs are "numbered in order and never reused". Fails (exit 1) when two table
rows start with the same ID (for example two `| I1-72 |` rows), printing each duplicate with the
line numbers of its rows.

Usage: tools/check_improvement_ids.py [files...]
       (default: every docs/phase-*/improvements.md tracked in the repo)
"""
import re
import subprocess
import sys
from pathlib import Path

ROW_ID = re.compile(r'^\|\s*(I\d+-\d+)\s*\|')


def improvement_files():
    out = subprocess.run(['git', 'ls-files', 'docs/phase-*/improvements.md'],
                         capture_output=True, text=True, check=True).stdout
    return [Path(p) for p in out.split()]


def duplicates(text):
    """Return {id: [line numbers]} for every ID that starts more than one table row."""
    seen = {}
    for number, line in enumerate(text.splitlines(), start=1):
        match = ROW_ID.match(line)
        if match:
            seen.setdefault(match.group(1), []).append(number)
    return {key: lines for key, lines in seen.items() if len(lines) > 1}


def main(argv):
    files = [Path(a) for a in argv] if argv else improvement_files()
    problems = 0
    for path in files:
        if path.name != 'improvements.md' or not path.is_file():
            continue
        for key, lines in sorted(duplicates(path.read_text(encoding='utf-8')).items()):
            problems += 1
            print(f'{path}: {key} is used by {len(lines)} rows (lines {", ".join(map(str, lines))});'
                  ' give the later row the next free ID')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
