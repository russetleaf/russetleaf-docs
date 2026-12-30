#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Merge gate: a production change needs the operator's approving review of its last commit.

A required check (decision brief 259, option D, part (b)): it fails while a pull request is a
production change under ADR 1063 and no approving review by the configured approver covers the
pull request's head commit. GitHub then refuses the merge however it is attempted, so the line
between agents' merges and the operator's no longer rests only on the guard hook reading the
agent's own command (OWASP LLM06, prevention 7: "Implement authorization in downstream
systems").

Production is decided in two ways (merge-gate decision 6, option A, answered by the operator
2026-12-30; docs/specs/phase-1/agent-merge-gate.md):
  - the paths: any changed file, or a rename's old path, matching a pattern of the repository's
    `.github/merge-gate-paths.txt` counts as production whatever the body says. The list is read
    through the GitHub API from the pull request's BASE branch (`base.ref`), never from the pull
    request's head or a checkout, so a pull request cannot change the list that judges it, as
    GitHub reads CODEOWNERS. The changed files are listed through the API with pagination. A
    missing or unreadable list, or a list with no patterns, fails closed;
  - the body: a filled Change section, by the guard hook's own function,
    `change_section_filled()` in tools/claude_guard_hook.py, imported here so the two never
    disagree. The body can only add production, never take it away.

A production change in a path the list misses still passes on the body's word; the lists are
kept in step with ADR 1063 and are themselves on the lists, so changing one needs the approval.

The approver (PENDING merge-gate decision 7) is one numeric GitHub user ID, the spec's
recommended option A; a CODEOWNERS file or any admin's approval (options B and C) is not built.

The operator's own pull requests (PENDING merge-gate decision 8): GitHub does not let an author
approve their own pull request, so without a way through, the operator's production changes
would fail the gate forever. The default is `--operator-prs gate` (fail closed): until decision 8
is answered, the operator's pull requests go through the gate like any other and need an
approval (options B and C let the operator through with a ruleset bypass instead). With
`--operator-prs pass` (PENDING merge-gate decision 8, the spec's recommended option A, never the
default), a pull request whose author's ID is the approver's and whose head branch does not
start with `agent/` passes as the operator's own change: the agent push App is held to `agent/`
branches by the `agent-branches` ruleset, so it cannot add commits to such a branch. A pull
request read without its author's ID or head branch is gated.

WEAKNESS of `--operator-prs pass` (why it is not the default): it recognizes the operator's own
pull request by the author's ID and a head branch outside `agent/`, and neither proves the
operator made it. Until merge-gate decision 2 is answered, agents open pull requests with the
operator's own `gh` sign-in, so every agent pull request carries the operator's author ID; and
until the agent push App and its rulesets are in force, agents push over SSH to any branch name,
so the branch name, which the agent chooses, decides the test. The check also never asks who
pushed the head commit. The option is safe only once decision 2's option A and the
`agent-branches` ruleset hold.

The check passes when:
  - the pull request is not a production change by either test; or
  - with `--operator-prs pass` (not the default), the approver authored it from a branch outside
    `agent/`; or
  - the approver's latest review that approves, requests changes or was dismissed is an
    approval whose commit is the head commit of the event that started the run. A comment-only
    or pending review changes nothing; a later push, a request for changes or a dismissal ends
    the approval.

Input, as JSON:
  --pull FILE     the pull request: `gh api repos/<owner>/<repo>/pulls/<n>`, or a GitHub event
                  payload holding it under "pull_request"; "-" (the default) reads stdin. Its
                  author's ID ("user"."id") and head branch ("head"."ref") are read for
                  --operator-prs. An object with "body", "head_sha", "reviews", "number",
                  "base_ref" and "changed_files" (and optionally "author_id" and "head_ref") is
                  read as all of them at once.
  --head-sha SHA  the head commit from the event (`github.event.pull_request.head.sha`). An
                  approval counts only for this commit, and the run fails when the pull request
                  read has a different head (a push came after the event; its own run judges it).
                  Default: the head commit in --pull.
  --reviews FILE  the reviews: `gh api --paginate repos/<owner>/<repo>/pulls/<n>/reviews` (its
                  pages, one JSON array after another, are joined).
  --approver ID   PENDING merge-gate decision 7. The approver's numeric GitHub user ID (a login
                  is refused, since logins can be renamed and reused); default: the environment
                  variable MERGE_GATE_APPROVER. Nothing is hard-coded.
  --operator-prs gate|pass
                  "gate" (the default, fail closed): the operator's pull request needs an
                  approval like any other (also options B and C, where a ruleset bypass lets the
                  operator through). "pass" (PENDING merge-gate decision 8, option A; see the
                  WEAKNESS above): a pull request the approver authored from a branch outside
                  `agent/` passes.
  --repo OWNER/NAME
                  the repository, for the two API reads (default: the environment variable
                  GITHUB_REPOSITORY); required. The pull request's number ("number") and base
                  branch ("base"."ref"; "base_ref" in a combined object) come from --pull.
                  1. `gh api repos/<repo>/contents/.github/merge-gate-paths.txt?ref=<base ref>`:
                     the production paths, in .gitignore form, one per line (blank lines and `#`
                     comments skipped): `*` matches within one path segment, `**` across
                     segments, `?` one character, and a pattern ending in `/` matches everything
                     under that folder.
                  2. `gh api --paginate repos/<repo>/pulls/<n>/files?per_page=100`: the changed
                     files (each file's "filename" and, for a rename, "previous_filename").
                     GitHub's endpoint lists at most 3000 files, so the number read must equal
                     the pull request's "changed_files", or the gate fails closed.
                  The token needs `contents: read` and `pull-requests: read` only.

Exit 0: the gate passes. Exit 1: a production change without the approval, or a head commit that
differs from the event's. Exit 2: input or configuration that cannot be read (fail closed):
unreadable JSON, a missing body, head commit, number or base branch, no repository, an API read
that fails, a missing or unreadable paths list or one with no patterns, reviews or files that are
not a list, a number of changed files read that differs from (or has no) the pull request's
"changed_files", an approver that is not a numeric ID, or no approver set for a production
change.

Usage: tools/check_merge_gate.py --repo <owner>/<name> [--approver <user-id>] [--pull <file>]
                                 [--head-sha <sha>] [--reviews <file>] [--operator-prs gate|pass]
"""
import argparse
import base64
import binascii
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_guard_hook import change_section_filled  # noqa: E402  (after the path is set)

# PENDING merge-gate decision 7: the approver is one numeric user ID (option A).
APPROVER_ENV = 'MERGE_GATE_APPROVER'
# The operator's pull requests are gated by default (fail closed); "pass" is PENDING merge-gate
# decision 8 (option A), and weak until decision 2 A and the agent-branches ruleset hold.
OPERATOR_PRS_PASS = 'pass'
OPERATOR_PRS_GATE = 'gate'
OPERATOR_PRS_DEFAULT = OPERATOR_PRS_GATE
AGENT_BRANCH_PREFIX = 'agent/'
REPO_ENV = 'GITHUB_REPOSITORY'
# Merge-gate decision 6, option A: the production paths, read from the base branch only.
PATHS_FILE = '.github/merge-gate-paths.txt'
REPO = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
API_TIMEOUT_SECONDS = 120
SHA = re.compile(r'[0-9a-f]{40}')
USER_ID = re.compile(r'[1-9][0-9]*')
# Review states that decide the approver's position; COMMENTED and PENDING do not.
DECISIVE = {'APPROVED', 'CHANGES_REQUESTED', 'DISMISSED'}


class Unreadable(Exception):
    """Input or configuration the gate cannot read; it fails closed."""


def load_json_values(text):
    """Return every JSON value in `text`, which may hold several one after another."""
    decoder, values, position = json.JSONDecoder(), [], 0
    while True:
        while position < len(text) and text[position].isspace():
            position += 1
        if position == len(text):
            break
        try:
            value, position = decoder.raw_decode(text, position)
        except ValueError as error:
            raise Unreadable(f'the input is not JSON ({error})') from None
        values.append(value)
    if not values:
        raise Unreadable('the input is empty')
    return values


def read_pull(value):
    """Return (body, head_sha, reviews or None, author_id or None, head_ref or None) from a pull
    request, an event or a combined object."""
    if not isinstance(value, dict):
        raise Unreadable('the pull request is not a JSON object')
    if 'head_sha' in value:
        body, head, reviews = value.get('body', ...), value['head_sha'], value.get('reviews')
        author_id, head_ref = value.get('author_id'), value.get('head_ref')
    else:
        pull = value.get('pull_request', value)
        if not isinstance(pull, dict):
            raise Unreadable('the event has no pull request object')
        head_obj = pull.get('head')
        head = head_obj.get('sha') if isinstance(head_obj, dict) else None
        head_ref = head_obj.get('ref') if isinstance(head_obj, dict) else None
        user = pull.get('user')
        author_id = user.get('id') if isinstance(user, dict) else None
        body, reviews = pull.get('body', ...), None
    if body is ...:
        raise Unreadable("the pull request has no body field")
    if body is None:  # GitHub sends null for an empty body
        body = ''
    if not isinstance(body, str):
        raise Unreadable('the pull request body is not text')
    if not isinstance(head, str) or not SHA.fullmatch(head):
        raise Unreadable('the pull request head commit is missing or not a commit SHA')
    # A missing or malformed author or branch is not unreadable: the pull request is then
    # simply not recognized as the operator's own, and is gated (decision 8).
    if isinstance(author_id, bool) or not isinstance(author_id, int):
        author_id = None
    if not isinstance(head_ref, str) or not head_ref:
        head_ref = None
    return body, head, reviews, author_id, head_ref


def read_pages(values, what):
    """Join pages (each a JSON array of objects) into one list."""
    items = []
    for page in values:
        if not isinstance(page, list):
            raise Unreadable(f'the {what} are not a JSON array')
        items.extend(page)
    if not all(isinstance(item, dict) for item in items):
        raise Unreadable(f'one of the {what} is not a JSON object')
    return items


def read_reviews(values):
    """Join the review pages into one list of review objects."""
    reviews = read_pages(values, 'reviews')
    for review in reviews:
        if not isinstance(review.get('user'), (dict, type(None))):
            raise Unreadable('a review has a user that is not a JSON object')
    return reviews


def changed_files_count(value):
    """Return the pull request's "changed_files" from a pull request, an event or a combined
    object, or None when it has none."""
    pull = value.get('pull_request', value) if isinstance(value, dict) else None
    count = pull.get('changed_files') if isinstance(pull, dict) else None
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        return None
    return count


def read_files(values, expected=None):
    """Return every path a pull request changes, renames' old paths included.

    GitHub's list of a pull request's files stops at 3000, so the number of files read must equal
    `expected`, the pull request's "changed_files"; a missing count or a different number is
    unreadable (fail closed), since an unlisted file could be a production path."""
    items = read_pages(values, 'changed files')
    if expected is None:
        raise Unreadable('the pull request has no changed_files count to check the file list '
                         'against')
    if len(items) != expected:
        raise Unreadable(f'{len(items)} changed files were read but the pull request has '
                         f'{expected} (GitHub lists at most 3000)')
    paths = []
    for item in items:
        name = item.get('filename')
        if not isinstance(name, str) or not name:
            raise Unreadable('a changed file has no filename')
        paths.append(name)
        previous = item.get('previous_filename')
        if isinstance(previous, str) and previous:
            paths.append(previous)
    return paths


def gh_api(path, paginate=False):
    """Return the text of a GitHub API read through `gh api`; a failed read is unreadable."""
    command = ['gh', 'api', '-H', 'Accept: application/vnd.github+json']
    if paginate:
        command.append('--paginate')
    command.append(path)
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False,
                                stdin=subprocess.DEVNULL, timeout=API_TIMEOUT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Unreadable(f'the API read of {path} could not run ({error})') from None
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[-1:] or ['no message']
        raise Unreadable(f'the API read of {path} failed ({detail[0][:200]})')
    return result.stdout


def read_base(value):
    """Return (number, base_ref) from a pull request, an event or a combined object."""
    if not isinstance(value, dict):
        raise Unreadable('the pull request is not a JSON object')
    if 'head_sha' in value:
        number, base_ref = value.get('number'), value.get('base_ref')
    else:
        pull = value.get('pull_request', value)
        pull = pull if isinstance(pull, dict) else {}
        base = pull.get('base')
        number = pull.get('number')
        base_ref = base.get('ref') if isinstance(base, dict) else None
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise Unreadable('the pull request has no number')
    if not isinstance(base_ref, str) or not base_ref:
        raise Unreadable('the pull request has no base branch')
    return number, base_ref


def read_base_patterns(repo, base_ref):
    """Return the production patterns of PATHS_FILE on the base branch, read through the API.

    Merge-gate decision 6, option A: never from the pull request's head or a checkout. A missing
    file, a reply that is not one base64 file, or a file with no patterns is unreadable."""
    values = load_json_values(gh_api(f'repos/{repo}/contents/{PATHS_FILE}'
                                     f'?ref={quote(base_ref, safe="")}'))
    value = values[0] if len(values) == 1 else None
    if (not isinstance(value, dict) or value.get('type') != 'file'
            or value.get('encoding') != 'base64' or not isinstance(value.get('content'), str)):
        raise Unreadable(f'{PATHS_FILE} on {base_ref} is not a readable file')
    try:
        text = base64.b64decode(value['content']).decode('utf-8')
    except (binascii.Error, ValueError):
        raise Unreadable(f'{PATHS_FILE} on {base_ref} could not be decoded') from None
    return read_patterns(text)


def fetch_files(repo, number, expected):
    """Return the changed files of pull request `number`, every page read."""
    text = gh_api(f'repos/{repo}/pulls/{number}/files?per_page=100', paginate=True)
    return read_files(load_json_values(text), expected)


def pattern_regex(pattern):
    """Translate a path pattern (`*`, `**`, `?`, a trailing `/` for a folder) into a regex."""
    folder = pattern.endswith('/')
    pattern = pattern.strip('/')
    out, index = [], 0
    while index < len(pattern):
        if pattern.startswith('**/', index):
            out.append('(?:.*/)?')
            index += 3
        elif pattern.startswith('**', index):
            out.append('.*')
            index += 2
        elif pattern[index] == '*':
            out.append('[^/]*')
            index += 1
        elif pattern[index] == '?':
            out.append('[^/]')
            index += 1
        else:
            out.append(re.escape(pattern[index]))
            index += 1
    return re.compile(''.join(out) + ('/.*' if folder else ''))


def read_patterns(text):
    """Return the compiled patterns of a production paths list; none at all is unreadable."""
    patterns = [line.strip() for line in text.splitlines()]
    patterns = [line for line in patterns if line and not line.startswith('#')]
    if not patterns:
        raise Unreadable(f'{PATHS_FILE} has no patterns')
    return [(line, pattern_regex(line)) for line in patterns]


def production_paths(files, patterns):
    """Return the changed files that match a production pattern, each with its pattern."""
    return [(path, line) for path in files for line, regex in patterns if regex.fullmatch(path)]


def by_approver(review, approver):
    """Return True if the review's author is the approver, by numeric user ID.

    PENDING merge-gate decision 7: the approver is matched by one numeric user ID (option A)."""
    user_id = (review.get('user') or {}).get('id')
    return isinstance(user_id, int) and not isinstance(user_id, bool) and str(user_id) == approver


def approved(reviews, head, approver):
    """Return (passes, reason): whether the approver's standing review approves the head commit.

    Reviews are taken in the order GitHub lists them (oldest first); the approver's last decisive
    review (approved, changes requested or dismissed) is the standing one."""
    standing = None
    for review in reviews:
        if by_approver(review, approver) and review.get('state') in DECISIVE:
            standing = review
    if standing is None:
        return False, f'no approving review by user {approver}'
    state, commit = standing.get('state'), standing.get('commit_id')
    if state == 'DISMISSED':
        return False, f"user {approver}'s approval was dismissed"
    if state != 'APPROVED':
        return False, f'user {approver} requested changes'
    if commit != head:
        return False, (f"user {approver}'s approval is of commit {str(commit)[:12]}, not the "
                       f'head commit {head[:12]}')
    return True, f'approved by user {approver} at the head commit {head[:12]}'


def production_reasons(body, files=None, patterns=None):
    """Return why a pull request is a production change (empty when it is not)."""
    reasons = []
    if patterns is not None:
        if files is None:
            raise Unreadable('the production paths need the changed files')
        for path, line in production_paths(files, patterns):
            reasons.append(f'{path} matches the production path {line}')
    if change_section_filled(body):
        reasons.append('the Change section is filled')
    return reasons


def operators_own(author_id, head_ref, approver):
    """Return True if the approver authored the pull request from a branch outside `agent/`.

    PENDING merge-gate decision 8, option A, used only with `--operator-prs pass`. The agent push
    App is held to `agent/` branches by the `agent-branches` ruleset, so it cannot add commits to
    such a pull request. Weak until merge-gate decision 2 A and that ruleset hold: agents author
    as the operator and choose the branch name, and who pushed the head is not checked. An
    unknown author or branch is never the operator's own."""
    if author_id is None or head_ref is None:
        return False
    return str(author_id) == approver and not head_ref.startswith(AGENT_BRANCH_PREFIX)


def gate(body, head, reviews, approver, files=None, patterns=None, read_head=None,
         author_id=None, head_ref=None, operator_prs=OPERATOR_PRS_DEFAULT):
    """Return (exit code, message) for a pull request's body, head commit, reviews and approver."""
    if read_head is not None and read_head != head:
        return 1, (f"Merge gate failed: the pull request's head is now {read_head[:12]}, not the "
                   f"event's {head[:12]}; a push came after the event, and its own run judges it.")
    reasons = production_reasons(body, files, patterns)
    if not reasons:
        return 0, 'Merge gate passed: not a production change.'
    if not approver:
        raise Unreadable(f'no approver is set (--approver or {APPROVER_ENV}), so a production '
                         'change cannot be checked')
    if not USER_ID.fullmatch(approver):
        raise Unreadable('the approver must be a numeric GitHub user ID, not a login')
    if operator_prs not in (OPERATOR_PRS_PASS, OPERATOR_PRS_GATE):
        raise Unreadable(f'--operator-prs must be {OPERATOR_PRS_PASS} or {OPERATOR_PRS_GATE}')
    why = '; '.join(reasons)
    if operator_prs == OPERATOR_PRS_PASS and operators_own(author_id, head_ref, approver):
        return 0, (f'Merge gate passed: a production change ({why}) authored by user {approver} '
                   f'from the branch {head_ref}, outside {AGENT_BRANCH_PREFIX}, so the '
                   "operator's own change (merge-gate decision 8, option A).")
    if reviews is None:
        raise Unreadable('no reviews were given (--reviews)')
    passes, reason = approved(reviews, head, approver)
    if passes:
        return 0, f'Merge gate passed: a production change ({why}), {reason}.'
    return 1, (f'Merge gate failed: this is a production change (ADR 1063: {why}), and it needs '
               f'an approving review by user {approver} of the head commit {head[:12]}; found '
               f'{reason}. The operator reviews and approves it, then this check runs again.')


def read_file(path):
    try:
        return sys.stdin.read() if path == '-' else Path(path).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as error:
        raise Unreadable(f'{path} could not be read ({error})') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--approver', default=os.environ.get(APPROVER_ENV, ''),
                        help=f"the approver's numeric user ID (default: ${APPROVER_ENV})")
    parser.add_argument('--pull', default='-', help='the pull request or event JSON ("-": stdin)')
    parser.add_argument('--head-sha', help='the head commit from the event')
    parser.add_argument('--reviews', help='the reviews JSON, from gh api --paginate')
    parser.add_argument('--operator-prs', default=OPERATOR_PRS_DEFAULT,
                        choices=(OPERATOR_PRS_GATE, OPERATOR_PRS_PASS),
                        help='gate (default, fail closed): the operator\'s pull requests need an '
                             'approval; pass (PENDING merge-gate decision 8): one the approver '
                             'authored from a branch outside agent/ passes')
    parser.add_argument('--repo', default=os.environ.get(REPO_ENV, ''),
                        help=f'the repository, OWNER/NAME, for the API reads of {PATHS_FILE} '
                             f'from the base branch and of the changed files (default: '
                             f'${REPO_ENV})')
    args = parser.parse_args(argv)
    try:
        values = load_json_values(read_file(args.pull))
        if len(values) != 1:
            raise Unreadable('the pull request input holds more than one JSON value')
        body, read_head, reviews, author_id, head_ref = read_pull(values[0])
        head = read_head
        if args.head_sha is not None:
            head = args.head_sha.strip()
            if not SHA.fullmatch(head):
                raise Unreadable('--head-sha is not a commit SHA')
        if args.reviews:
            reviews = read_reviews(load_json_values(read_file(args.reviews)))
        elif reviews is not None:
            reviews = read_reviews([reviews])
        # Merge-gate decision 6, option A: the list from the base branch and every changed file,
        # both through the API; a missing list or repository fails closed.
        repo = args.repo.strip()
        if not REPO.fullmatch(repo):
            raise Unreadable(f'no repository (OWNER/NAME) is set (--repo or {REPO_ENV}), so '
                             f'{PATHS_FILE} cannot be read from the base branch')
        number, base_ref = read_base(values[0])
        patterns = read_base_patterns(repo, base_ref)
        files = fetch_files(repo, number, changed_files_count(values[0]))
        code, message = gate(body, head, reviews, args.approver.strip(), files, patterns,
                             read_head, author_id, head_ref, args.operator_prs)
    except Unreadable as error:
        print(f'Merge gate failed (fail closed): {error}.', file=sys.stderr)
        return 2
    print(message, file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == '__main__':
    sys.exit(main())
