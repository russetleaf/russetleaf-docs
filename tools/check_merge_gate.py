#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Merge gate: a production change needs the operator's approving review of its last commit.

A required check (decision brief 259, option D, part (b)): it fails while a pull request's
Change section is filled, which makes it a production change under ADR 1063, and no approving
review by the configured approver covers the pull request's head commit. GitHub then refuses the
merge however it is attempted, so the line between agents' merges and the operator's no longer
rests only on the guard hook reading the agent's own command (OWASP LLM06, prevention 7:
"Implement authorization in downstream systems").

"Filled" is decided by the guard hook's own function, `change_section_filled()` in
tools/claude_guard_hook.py, imported here so the two never disagree.

The check passes when:
  - the Change section is not filled (its one line is "Not a production change"); or
  - the approver's latest review that approves, requests changes or was dismissed is an
    approval whose commit is the pull request's head commit. A comment-only or pending review
    changes nothing; a later push, a request for changes or a dismissal ends the approval.

Input, as JSON:
  --pull FILE     the pull request: `gh api repos/<owner>/<repo>/pulls/<n>`, or a GitHub event
                  payload holding it under "pull_request"; "-" (the default) reads stdin. An
                  object with "body", "head_sha" and "reviews" is read as all three at once.
  --reviews FILE  the reviews: `gh api --paginate repos/<owner>/<repo>/pulls/<n>/reviews` (its
                  pages, one JSON array after another, are joined).
  --approver ID   the approver's GitHub login or numeric user ID; default: the environment
                  variable MERGE_GATE_APPROVER. Nothing is hard-coded.

Exit 0: the gate passes. Exit 1: a production change without the approval. Exit 2: input or
configuration that cannot be read (fail closed): unreadable JSON, a missing body or head commit,
reviews that are not a list, or no approver set for a production change.

Usage: tools/check_merge_gate.py [--approver <login-or-id>] [--pull <file>] [--reviews <file>]
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_guard_hook import change_section_filled  # noqa: E402  (after the path is set)

APPROVER_ENV = 'MERGE_GATE_APPROVER'
SHA = re.compile(r'[0-9a-f]{40}')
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
    """Return (body, head_sha, reviews or None) from a pull request, an event or a combined object."""
    if not isinstance(value, dict):
        raise Unreadable('the pull request is not a JSON object')
    if 'head_sha' in value:
        body, head, reviews = value.get('body', ...), value['head_sha'], value.get('reviews')
    else:
        pull = value.get('pull_request', value)
        if not isinstance(pull, dict):
            raise Unreadable('the event has no pull request object')
        head_obj = pull.get('head')
        head = head_obj.get('sha') if isinstance(head_obj, dict) else None
        body, reviews = pull.get('body', ...), None
    if body is ...:
        raise Unreadable("the pull request has no body field")
    if body is None:  # GitHub sends null for an empty body
        body = ''
    if not isinstance(body, str):
        raise Unreadable('the pull request body is not text')
    if not isinstance(head, str) or not SHA.fullmatch(head):
        raise Unreadable('the pull request head commit is missing or not a commit SHA')
    return body, head, reviews


def read_reviews(values):
    """Join the review pages (each a JSON array) into one list of review objects."""
    reviews = []
    for page in values:
        if not isinstance(page, list):
            raise Unreadable('the reviews are not a JSON array')
        reviews.extend(page)
    for review in reviews:
        if not isinstance(review, dict) or not isinstance(review.get('user'), (dict, type(None))):
            raise Unreadable('a review is not a JSON object with a user')
    return reviews


def by_approver(review, approver):
    """Return True if the review's author is the approver, by login or numeric ID."""
    user = review.get('user') or {}
    login, user_id = user.get('login'), user.get('id')
    if isinstance(login, str) and login.lower() == approver.lower():
        return True
    return approver.isdigit() and isinstance(user_id, int) and str(user_id) == approver


def approved(reviews, head, approver):
    """Return (passes, reason): whether the approver's standing review approves the head commit.

    Reviews are taken in the order GitHub lists them (oldest first); the approver's last decisive
    review (approved, changes requested or dismissed) is the standing one."""
    standing = None
    for review in reviews:
        if by_approver(review, approver) and review.get('state') in DECISIVE:
            standing = review
    if standing is None:
        return False, f'no approving review by {approver}'
    state, commit = standing.get('state'), standing.get('commit_id')
    if state == 'DISMISSED':
        return False, f"{approver}'s approval was dismissed"
    if state != 'APPROVED':
        return False, f'{approver} requested changes'
    if commit != head:
        return False, (f"{approver}'s approval is of commit {str(commit)[:12]}, not the head "
                       f'commit {head[:12]}: a push came after it')
    return True, f'approved by {approver} at the head commit {head[:12]}'


def gate(body, head, reviews, approver):
    """Return (exit code, message) for a pull request's body, head commit, reviews and approver."""
    if not change_section_filled(body):
        return 0, 'Merge gate passed: not a production change (the Change section is not filled).'
    if not approver:
        raise Unreadable(f'no approver is set (--approver or {APPROVER_ENV}), so a production '
                         'change cannot be checked')
    if reviews is None:
        raise Unreadable('no reviews were given (--reviews)')
    passes, reason = approved(reviews, head, approver)
    if passes:
        return 0, f'Merge gate passed: a production change, {reason}.'
    return 1, ('Merge gate failed: the Change section is filled, so this is a production change '
               f'(ADR 1063), and it needs an approving review by {approver} of the head commit '
               f'{head[:12]}; found {reason}. The operator reviews and approves it, then this check '
               'runs again.')


def read_file(path):
    try:
        return sys.stdin.read() if path == '-' else Path(path).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as error:
        raise Unreadable(f'{path} could not be read ({error})') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--approver', default=os.environ.get(APPROVER_ENV, ''),
                        help=f'the approver\'s login or numeric ID (default: ${APPROVER_ENV})')
    parser.add_argument('--pull', default='-', help='the pull request or event JSON ("-": stdin)')
    parser.add_argument('--reviews', help='the reviews JSON, from gh api --paginate')
    args = parser.parse_args(argv)
    try:
        values = load_json_values(read_file(args.pull))
        if len(values) != 1:
            raise Unreadable('the pull request input holds more than one JSON value')
        body, head, reviews = read_pull(values[0])
        if args.reviews:
            reviews = read_reviews(load_json_values(read_file(args.reviews)))
        elif reviews is not None:
            reviews = read_reviews([reviews])
        code, message = gate(body, head, reviews, args.approver.strip())
    except Unreadable as error:
        print(f'Merge gate failed (fail closed): {error}.', file=sys.stderr)
        return 2
    print(message, file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == '__main__':
    sys.exit(main())
