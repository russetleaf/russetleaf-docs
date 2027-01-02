# This program is licensed under the terms of the GNU General Public License v3.0.
"""Run rl-cross-review: `python3 -I <folder>/rl_cross_review` or `python3 -m rl_cross_review` (see cli.py).

When the folder is run as a script, its parent (the folder holding `rl_cross_review/`,
`check_merge_gate.py` and `claude_guard_hook.py`) is put on the module path first.
"""
import sys
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rl_cross_review.cli import main  # noqa: E402  (after the path is set)

if __name__ == '__main__':
    sys.exit(main())
