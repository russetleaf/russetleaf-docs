# This program is licensed under the terms of the GNU General Public License v3.0.
"""The class of a change: production or not, and its kind (the spec's "The scope policy").

Production is the merge gate's own definition (merge-gate decision 6, option A), so the two can
never disagree: a changed path, or a rename's old path, matching the repository's
`.github/merge-gate-paths.txt` read from `origin/main`, or the head's merge base with it, never
the caller's `--base` (engine.list_ref; `git show <commit>:<file>`), with
`tools/check_merge_gate.py`'s matcher, or a filled Change section in the pull request's body by
`change_section_filled()` of `tools/claude_guard_hook.py`, which the gate imports too. A missing
or unreadable list fails closed: the change is classed production.

The kind is the highest any changed path reaches, in the order code, spec, procedure, docs, by
the rules of the provider evaluation's `tools/ai_provider_volume.py`, so its measured volume is
this classifier's: `code` (every file that is not Markdown), `spec` (`docs/specs/`, any ADR
folder `docs/**/adr/`, and a phase plan `docs/phase-*/plan.md`), `procedure` (Markdown under a
`docs/**/setup/` or `docs/**/runbooks/` folder, and `docs/runbooks.md`), then `docs`.

A caller's `--class` may only raise the class, never lower it, as a pull request's body may add
production but never remove it: a lower value is refused.
"""
import re
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_merge_gate  # noqa: E402  (after the path is set)
from claude_guard_hook import change_section_filled  # noqa: E402

from . import changes  # noqa: E402

KINDS = ('code', 'spec', 'procedure', 'docs')  # highest first
CALLER_CLASSES = ('production',) + KINDS
PHASE_PLAN = re.compile(r'docs/phase-[^/]+/plan\.md')


class ClassError(Exception):
    """A class the caller asked for that would lower the worked-out class."""


class ChangeClass(NamedTuple):
    production: bool
    kind: str
    source: str        # paths, change-section, caller or none
    reasons: tuple

    def as_json(self):
        return {'production': self.production, 'kind': self.kind, 'source': self.source,
                'reasons': list(self.reasons)}


def path_kind(path):
    """Return the kind of one changed path: code, spec, procedure or docs."""
    if not path.endswith('.md'):
        return 'code'
    parts = path.split('/')
    folders = parts[:-1]
    if parts[0] == 'docs':
        if path.startswith('docs/specs/') or 'adr' in folders:
            return 'spec'
        if PHASE_PLAN.fullmatch(path):
            return 'spec'
        if 'setup' in folders or 'runbooks' in folders or path == 'docs/runbooks.md':
            return 'procedure'
    return 'docs'


def change_kind(paths):
    """Return the highest kind any of `paths` reaches (`docs` for no paths)."""
    kinds = {path_kind(path) for path in paths}
    return next((kind for kind in KINDS if kind in kinds), 'docs')


def base_patterns(clone, base):
    """Return the merge gate's patterns at commit `base` (engine.list_ref chooses it), or
    (None, reason) when the list is missing or unreadable, which the caller treats as
    production (fail closed)."""
    try:
        text = changes.git(clone, 'show', f'{base}:{check_merge_gate.PATHS_FILE}')
        return check_merge_gate.read_patterns(text), None
    except (changes.ChangeError, check_merge_gate.Unreadable) as error:
        return None, f'{check_merge_gate.PATHS_FILE} could not be read from the base ({error})'


def classify(paths, patterns, body=None, caller=None, patterns_error=None):
    """Return the ChangeClass of a change.

    `patterns` is the compiled paths list, or None with `patterns_error` when it could not be
    read (fail closed: production). `body` is the pull request's body, when --pr gave one.
    `caller` is a --class value, which may raise the class and never lower it."""
    reasons, source = [], 'none'
    if patterns is None:
        reasons.append(f'{patterns_error or "no paths list"}; classed production (fail closed)')
        source = 'paths'
    else:
        for path, line in check_merge_gate.production_paths(paths, patterns):
            reasons.append(f'{path} matches the production path {line}')
        if reasons:
            source = 'paths'
    if body is not None and change_section_filled(body):
        reasons.append('the Change section is filled')
        source = 'paths' if source == 'paths' else 'change-section'
    production = bool(reasons)
    kind = change_kind(paths)
    if caller is not None:
        if caller not in CALLER_CLASSES:
            raise ClassError(f'--class must be one of {", ".join(CALLER_CLASSES)}')
        if caller == 'production':
            if not production:
                reasons.append('raised to production by the caller')
                source = 'caller'
            production = True
        elif KINDS.index(caller) > KINDS.index(kind):
            raise ClassError(f'--class {caller} would lower the kind {kind}; a caller may only '
                             'raise the class')
        elif caller != kind:
            reasons.append(f'kind raised from {kind} to {caller} by the caller')
            kind = caller
            if not production:
                source = 'caller'
    return ChangeClass(production, kind, source, tuple(reasons))
