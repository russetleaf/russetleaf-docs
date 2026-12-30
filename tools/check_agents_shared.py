#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Check that a repo's AGENTS.md repeats no shared rule and points to the shared file.

The shared rules live once, in russetleaf-docs' AGENTS.md (the AGENTS.md restructure spec,
decision 6, option A). The one source of the list is the agent setup README,
`docs/agents/README.md`, section "Shared rules for the other repos": its `markdown` code block
holds the pointer line every other repo's AGENTS.md carries, and its table lists each section of
the shared AGENTS.md (with its anchor) and the shared rules in it, separated by semicolons.

Repo mode (the default), for the AGENTS.md of `russetleaf-gitops`, `russetleaf-infra`,
`russetleaf-llm-summarizer` and `russetleaf-wordpress`, fails when:

- the pointer line is missing (it must appear as a line of its own, exactly as in the README); or
- a heading or a bold lead-in (`**...**` at the start of a paragraph or list item) repeats a
  shared rule: its words, with links reduced to their text and code marks removed, start with
  the rule's name, or the rule's name starts with them (when they are at least three words, or
  the whole name), or the two share their first five words.

A rule's name is its README entry with any parenthesized part removed and cut at its first comma.
The bold lead-ins and the headings of three words or more in the shared AGENTS.md's listed
sections are added as names too, so a rule copied word for word is found by its own lead-in.
Repo-specific rules pass, including one that cites a shared rule in its text.

Source mode (`--source`), for russetleaf-docs' own AGENTS.md, fails when an anchor in the
README's table is not a heading of the file, or a rule the table lists cannot be found in its
section, as a heading, a bold lead-in or a run of words in the section's text, so the README's
list cannot drift from the file it indexes.

Usage: tools/check_agents_shared.py [--readme PATH] [--shared-agents PATH] [--source] FILE...
       (the defaults are docs/agents/README.md and AGENTS.md beside this tool's folder, so a
       repo that checks out russetleaf-docs as `.standard` runs
       `python3 .standard/tools/check_agents_shared.py AGENTS.md`)

Exit status: 0 when every file passes, 1 when a check fails, 2 when an input cannot be read.
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_README = ROOT / 'docs' / 'agents' / 'README.md'
DEFAULT_SHARED = ROOT / 'AGENTS.md'
SHARED_HEADING = 'Shared rules for the other repos'
PREFIX_WORDS = 5
MIN_DERIVED_WORDS = 3

LINK = re.compile(r'!?\[([^\]]*)\]\([^)]*\)')
WORD = re.compile(r"[a-z0-9]+(?:[.'/_-][a-z0-9]+)*")
HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
LEAD_IN = re.compile(r'^\s*(?:[-*+]\s+|\d+\.\s+)?\*\*(.+?)\*\*')
FENCE = re.compile(r'^\s*(```|~~~)')
ANCHOR_CELL = re.compile(r'^(.*?)\s*\(`#([a-z0-9-]+)`\)\s*$')


class InputError(Exception):
    """An input file is missing or not in the expected form."""


def words(text):
    """Return the lower-case words of Markdown `text`: links reduced to their text, marks dropped."""
    text = LINK.sub(r'\1', text).replace('’', "'").lower()
    return WORD.findall(text)


def strip_code(lines):
    """Yield (number, line) for the lines outside fenced code blocks."""
    fenced = False
    for number, line in enumerate(lines, 1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            yield number, line


def slug(heading):
    """Return GitHub's anchor for a heading's text."""
    text = LINK.sub(r'\1', heading).lower().replace('`', '')
    text = re.sub(r'[^\w\- ]', '', text)
    return text.replace(' ', '-')


def split_top(text, separator):
    """Split `text` at `separator` outside parentheses and code spans."""
    parts, depth, code, start, i = [], 0, False, 0, 0
    while i < len(text):
        char = text[i]
        if char == '`':
            code = not code
        elif not code and char == '(':
            depth += 1
        elif not code and char == ')':
            depth = max(depth - 1, 0)
        elif not code and depth == 0 and text.startswith(separator, i):
            parts.append(text[start:i])
            start = i + len(separator)
            i = start
            continue
        i += 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


def rule_key(entry):
    """Return a rule's name: its README entry without parenthesized parts, cut at its first comma."""
    out, depth, code = [], 0, False
    for char in entry:
        if char == '`':
            code = not code
        if not code and char == '(':
            depth += 1
            continue
        if not code and char == ')' and depth:
            depth -= 1
            continue
        if depth == 0:
            out.append(char)
    plain = ''.join(out)
    return re.sub(r'\s+', ' ', split_top(plain, ',')[0] if plain.strip() else '').strip()


def parse_readme(text):
    """Return (pointer line, [(section, anchor, [rule entries])]) from the README's shared section."""
    lines = text.splitlines()
    start = None
    for number, line in enumerate(lines):
        match = HEADING.match(line)
        if match and match.group(2) == SHARED_HEADING:
            start = number + 1
            break
    if start is None:
        raise InputError(f'no "## {SHARED_HEADING}" section')
    end = next((n for n in range(start, len(lines)) if HEADING.match(lines[n])), len(lines))
    body = lines[start:end]
    pointer, sections, fenced = None, [], False
    for line in body:
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced and line.strip() and pointer is None:
            pointer = line.strip()
            continue
        if fenced or not line.startswith('|'):
            continue
        cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
        if len(cells) != 2 or set(cells[0]) <= set('-: '):
            continue
        match = ANCHOR_CELL.match(cells[0])
        if not match:
            continue
        sections.append((match.group(1), match.group(2), split_top(cells[1], ';')))
    if pointer is None:
        raise InputError(f'no pointer line in a code block under "{SHARED_HEADING}"')
    if not sections:
        raise InputError(f'no table of sections and rules under "{SHARED_HEADING}"')
    return pointer, sections


def items(text):
    """Return [(line number, kind, text)] for the headings below H1 and the bold lead-ins."""
    found = []
    for number, line in strip_code(text.splitlines()):
        heading = HEADING.match(line)
        if heading:
            if len(heading.group(1)) > 1:
                found.append((number, 'heading', heading.group(2)))
            continue
        lead = LEAD_IN.match(line)
        if lead:
            found.append((number, 'lead-in', lead.group(1).strip().rstrip('.:,;')))
    return found


def section_lines(text, anchor):
    """Return the lines of the section whose heading's anchor is `anchor`, or None."""
    lines = text.splitlines()
    level, start = None, None
    fenced = False
    for number, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = HEADING.match(line)
        if not match:
            continue
        if start is None and slug(match.group(2)) == anchor:
            level, start = len(match.group(1)), number + 1
        elif start is not None and len(match.group(1)) <= level:
            return lines[start:number]
    return lines[start:] if start is not None else None


def matches(item_words, key_words):
    """Return True when an item's words repeat a rule's name (see the module's docstring)."""
    if not item_words or not key_words:
        return False
    if item_words[:len(key_words)] == key_words:
        return True
    if (key_words[:len(item_words)] == item_words
            and (len(item_words) >= MIN_DERIVED_WORDS or item_words == key_words)):
        return True
    common = 0
    for left, right in zip(item_words, key_words):
        if left != right:
            break
        common += 1
    return common >= PREFIX_WORDS


def contains(haystack, needle):
    """Return True when the word list `needle` is a run of words in `haystack`."""
    size = len(needle)
    return size > 0 and any(haystack[i:i + size] == needle for i in range(len(haystack) - size + 1))


def shared_keys(sections, shared_text=None):
    """Return [(name, words)] for every shared rule, with the shared file's lead-ins if given."""
    keys, seen = [], set()

    def add(name, minimum=1):
        name_words = tuple(words(name))
        if len(name_words) >= minimum and name_words not in seen:
            seen.add(name_words)
            keys.append((name, list(name_words)))

    for _section, anchor, entries in sections:
        for entry in entries:
            add(rule_key(entry))
        if shared_text is not None:
            body = section_lines(shared_text, anchor)
            if body:
                for _number, _kind, text in items('\n'.join(body)):
                    add(text, MIN_DERIVED_WORDS)
    return keys


def check_repo_file(text, pointer, keys):
    """Return the problems in a repo's AGENTS.md: a missing pointer line, repeated shared rules."""
    problems = []
    if pointer not in (line.strip() for line in text.splitlines()):
        problems.append((0, f'the pointer line to the shared rules is missing; add it as a line'
                            f' of its own: {pointer}'))
    for number, kind, item in items(text):
        item_words = words(item)
        for name, key_words in keys:
            if matches(item_words, key_words):
                problems.append((number, f'{kind} "{item}" repeats the shared rule "{name}";'
                                         ' remove it and rely on the pointer line, or cite the'
                                         ' rule by its section anchor in russetleaf-docs\''
                                         ' AGENTS.md'))
                break
    return problems


def check_source_file(text, sections):
    """Return the problems in the shared AGENTS.md: README anchors or rules it does not hold."""
    problems = []
    for section, anchor, entries in sections:
        body = section_lines(text, anchor)
        if body is None:
            problems.append((0, f'the README lists section "{section}" with anchor #{anchor},'
                                ' which is no heading of this file'))
            continue
        body_text = '\n'.join(body)
        body_items = [words(item) for _n, _k, item in items(body_text)]
        prose = words('\n'.join(line for _n, line in strip_code(body)).replace('**', ''))
        for entry in entries:
            key_words = words(rule_key(entry))
            if any(matches(item, key_words) for item in body_items) or contains(prose, key_words):
                continue
            problems.append((0, f'the README lists the rule "{rule_key(entry)}" under #{anchor},'
                                ' but the section has no heading, lead-in or text with that name;'
                                ' rename the README entry or the rule so they match'))
    return problems


def read(path):
    try:
        return Path(path).read_text(encoding='utf-8')
    except OSError as error:
        raise InputError(f'{path}: {error.strerror}') from error


def main(argv):
    parser = argparse.ArgumentParser(
        description="Check that a repo's AGENTS.md repeats no shared rule and points to the"
                    ' shared file.')
    parser.add_argument('--readme', default=str(DEFAULT_README),
                        help='the agent setup README with the shared list (default: %(default)s)')
    parser.add_argument('--shared-agents', default=str(DEFAULT_SHARED),
                        help="russetleaf-docs' AGENTS.md, whose lead-ins are added as rule names"
                             ' (default: %(default)s)')
    parser.add_argument('--source', action='store_true',
                        help="check russetleaf-docs' own AGENTS.md against the README's list")
    parser.add_argument('files', nargs='+')
    args = parser.parse_args(argv)
    try:
        pointer, sections = parse_readme(read(args.readme))
        keys = None
        if not args.source:
            shared_path = Path(args.shared_agents)
            keys = shared_keys(sections, read(shared_path) if shared_path.is_file() else None)
        failed = False
        for name in args.files:
            text = read(name)
            if args.source:
                problems = check_source_file(text, sections)
            else:
                problems = check_repo_file(text, pointer, keys)
            for number, message in problems:
                failed = True
                print(f'{name}:{number}: {message}' if number else f'{name}: {message}')
    except InputError as error:
        print(f'error: {error}', file=sys.stderr)
        return 2
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
