#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Measure the merged pull requests an AI reviewer would see, for the AI provider evaluation.

The projection method of docs/security/ai-provider-evaluation.md runs this tool; its rules are
set out here and repeated in that page, so the figures can be reproduced.

What is counted:
  - the commits on the first-parent line of `--ref` (default `origin/main`) of each repository
    given, committed from `--since` to `--until` (dates, midnight New York time: Git's date
    filters are run with TZ=America/New_York, ADR 1062), whose subject ends with "(#N)", the
    mark GitHub gives a squash merge. Every such commit is one merged pull request; a commit
    without the mark (a direct push before the rulesets, the agent-state repository's own
    commits) is left out;
  - the files of each commit against its first parent, with rename detection (`-M`). A renamed
    file is classed by both its old and its new path, as the merge gate does, and its lines are
    those Git reports for the rename. A binary file counts toward the class but adds no lines;
    the number of binary files is reported.

How a pull request is classed (the rl-verify spec's classifier, docs/specs/phase-1/rl-verify.md,
"The scope policy"):
  - production: a changed path matches the repository's `.github/merge-gate-paths.txt`, read
    from `--ref` (today's list, applied to the whole period), with the merge gate's own matcher
    (tools/check_merge_gate.py). A filled Change section also makes a change production, but the
    pull request's body is not in the Git history, so this count is a lower bound;
  - otherwise its kind, the highest any changed path reaches: `code` (every file that is not
    Markdown), `spec` (docs/specs/, any ADR folder `docs/**/adr/`, and a phase plan
    `docs/phase-*/plan.md`, which holds the decision log), `procedure` (Markdown under a
    `docs/**/setup/` or `docs/**/runbooks/` folder, and `docs/runbooks.md`), then `docs` (every
    other Markdown file). Docs pull requests that touch `docs/security/` are counted apart, as
    a subset of `docs`.

A pull request's size is its lines added plus deleted. The median is the middle value (the mean
of the two middle values for an even count); the p90 is the nearest-rank 90th percentile, the
smallest size at or above which 10 percent of the pull requests lie.

The tiers (the rl-verify spec's names): `small` is production only, `standard` adds `code`,
`spec` and `procedure`, and `full` is every pull request.

`--fetch` runs `git fetch origin` in each repository first; without it the figures are as of
each repository's last fetch, whose ref commit and date are printed.

Usage: ai_provider_volume.py [--since 2026-12-01] [--until 2027-01-01] [--ref origin/main]
                             [--fetch] REPOSITORY...
Exit codes: 0 figures printed; 1 a repository could not be read (no paths list, a git error).
"""
import argparse
import math
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_merge_gate  # noqa: E402  (the merge gate's matcher, so the two never disagree)

PATHS_FILE = '.github/merge-gate-paths.txt'
TIME_ZONE = 'America/New_York'
MERGE_MARK = re.compile(r'\(#\d+\)$')
KINDS = ('code', 'spec', 'procedure', 'docs')  # highest first
CLASSES = ('production',) + KINDS
TIERS = {'small': ('production',),
         'standard': ('production', 'code', 'spec', 'procedure'),
         'full': CLASSES}


class ReadError(Exception):
    """A repository could not be read."""


def git(repo, *args):
    """Run git in `repo` with New York time for its date filters; return standard output."""
    env = dict(os.environ, TZ=TIME_ZONE)
    result = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True,
                            env=env, stdin=subprocess.DEVNULL, check=False)
    if result.returncode != 0:
        raise ReadError(f'git {" ".join(args)} in {repo}: {result.stderr.strip()}')
    return result.stdout


def path_kind(path):
    """Return the kind of one changed path: code, spec, procedure or docs."""
    if not path.endswith('.md'):
        return 'code'
    parts = path.split('/')
    folders = parts[:-1]
    if parts[0] == 'docs':
        if path.startswith('docs/specs/') or 'adr' in folders:
            return 'spec'
        if re.fullmatch(r'docs/phase-[^/]+/plan\.md', path):
            return 'spec'
        if 'setup' in folders or 'runbooks' in folders or path == 'docs/runbooks.md':
            return 'procedure'
    return 'docs'


def classify(paths, patterns):
    """Return the class of a pull request from its changed paths (old and new)."""
    if check_merge_gate.production_paths(paths, patterns):
        return 'production'
    kinds = {path_kind(path) for path in paths}
    return next(kind for kind in KINDS if kind in kinds)


def parse_numstat(text):
    """Parse `git show --numstat -z` output into (paths, lines, binary files).

    A plain entry is "added<TAB>deleted<TAB>path<NUL>"; a rename is
    "added<TAB>deleted<TAB><NUL>old<NUL>new<NUL>"; a binary file has "-" for both counts."""
    tokens = text.split('\0')
    paths, lines, binary, index = [], 0, 0, 0
    while index < len(tokens):
        token = tokens[index].lstrip('\n')
        index += 1
        if not token:
            continue
        added, deleted, path = token.split('\t', 2)
        if path == '':
            paths.extend(tokens[index:index + 2])
            index += 2
        else:
            paths.append(path)
        if added == '-':
            binary += 1
        else:
            lines += int(added) + int(deleted)
    return paths, lines, binary


def merged_pulls(repo, ref, since, until):
    """Return (sha, subject) for each squash-merged pull request in the period, oldest first."""
    out = git(repo, 'log', ref, '--first-parent', '--reverse', '--format=%H%x1f%s',
              f'--since={since} 00:00:00', f'--until={until} 00:00:00')
    pulls = []
    for line in out.splitlines():
        sha, _, subject = line.partition('\x1f')
        if MERGE_MARK.search(subject.strip()):
            pulls.append((sha, subject))
    return pulls


def measure(repo, ref, since, until):
    """Return the records of one repository: a list of dicts with class, lines, binary and
    security (a docs pull request that touches docs/security/)."""
    try:
        patterns = check_merge_gate.read_patterns(git(repo, 'show', f'{ref}:{PATHS_FILE}'))
    except check_merge_gate.Unreadable as error:
        raise ReadError(f'{repo}: {error}') from error
    records = []
    for sha, _ in merged_pulls(repo, ref, since, until):
        text = git(repo, 'show', '--format=', '--numstat', '-z', '-M', '--first-parent', sha)
        paths, lines, binary = parse_numstat(text)
        if not paths:
            continue
        kind = classify(paths, patterns)
        security = kind == 'docs' and any(p.startswith('docs/security/') for p in paths)
        records.append({'class': kind, 'lines': lines, 'binary': binary,
                        'security': security})
    return records


def p90(values):
    """Return the nearest-rank 90th percentile of `values`."""
    ordered = sorted(values)
    return ordered[max(1, math.ceil(0.9 * len(ordered))) - 1]


def row(name, records):
    """Return one Markdown table row for a set of records."""
    sizes = [record['lines'] for record in records]
    if not sizes:
        return f'| {name} | 0 | 0 | - | - |'
    median = statistics.median(sizes)
    median_text = f'{median:g}' if median == int(median) else f'{median:.1f}'
    return f'| {name} | {len(sizes):,} | {sum(sizes):,} | {median_text} | {p90(sizes):,} |'


def report(records):
    """Return the Markdown tables for a set of records: classes, then tiers."""
    lines = ['| Class | Pull requests | Lines changed | Median lines | p90 lines |',
             '|---|---|---|---|---|']
    for name in CLASSES:
        lines.append(row(name, [r for r in records if r['class'] == name]))
    lines.append(row('of docs: docs/security/', [r for r in records if r['security']]))
    lines.append(row('**Total**', records))
    lines += ['', '| Tier | Pull requests | Lines changed | Median lines | p90 lines |',
              '|---|---|---|---|---|']
    for tier, classes in TIERS.items():
        lines.append(row(tier, [r for r in records if r['class'] in classes]))
    binary = sum(record['binary'] for record in records)
    lines += ['', f'Binary files counted without lines: {binary}']
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--since', default='2026-12-01')
    parser.add_argument('--until', default='2027-01-01')
    parser.add_argument('--ref', default='origin/main')
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('repositories', nargs='+')
    args = parser.parse_args(argv)
    everything = []
    try:
        for repo in args.repositories:
            if args.fetch:
                git(repo, 'fetch', '--quiet', 'origin')
            head = git(repo, 'log', '-1', '--format=%h %cI', args.ref).strip()
            records = measure(repo, args.ref, args.since, args.until)
            everything += records
            print(f'## {Path(repo).name} ({args.ref} at {head})\n')
            print(report(records) + '\n')
    except ReadError as error:
        print(f'ai_provider_volume: {error}', file=sys.stderr)
        return 1
    print(f'## All repositories, {args.since} to {args.until} ({TIME_ZONE})\n')
    print(report(everything))
    return 0


if __name__ == '__main__':
    sys.exit(main())
