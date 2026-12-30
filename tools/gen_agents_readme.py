#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Regenerate the generated sections of the agent setup README from the files they describe.

The README (`docs/agents/README.md`) is "generated in part from the files so it cannot drift"
(`AGENTS.md` restructure spec, decision 6: A). Each generated section sits between two HTML
comments, which render as nothing on GitHub and the docs site:

    <!-- BEGIN GENERATED <name>: tools/gen_agents_readme.py; do not edit -->
    ...
    <!-- END GENERATED <name> -->

The sections, and the files each is built from:

- `agents`: the table of agents, from the frontmatter (`name`, `description`, `tools`) of
  `.claude/agents/*.md`;
- `hooks`: the table of hooks, from `.claude/settings.json` (each hook's event, matcher and
  command, and the status line), with the first line of the docstring of the `tools/*.py`
  module the command runs;
- `skills`: the table of skills, from the frontmatter (`name`, `description`) of
  `.agents/skills/*/SKILL.md`, noting the `.claude/skills/<name>` link where it exists.

The text outside the markers is written by hand and kept as it is. A marker that is missing,
repeated or unknown is an error, so a section is never dropped in silence.

With `--check`, nothing is written: the tool exits 1 when the README differs from what it would
generate (it is stale), and says how to bring it up to date. Without it, the README is rewritten
when it differs. Only the standard library is used.

Usage: tools/gen_agents_readme.py [--check] [--root <repo>]
"""
import argparse
import ast
import json
import re
import sys
from pathlib import Path

README = Path('docs/agents/README.md')
TOOL = 'tools/gen_agents_readme.py'
SECTIONS = ('agents', 'hooks', 'skills')
# The order hooks appear in the table: the order Claude Code meets the events in a session.
EVENT_ORDER = ('SessionStart', 'UserPromptSubmit', 'PreToolUse', 'PostToolUse', 'Stop',
               'SubagentStop', 'Notification', 'PreCompact', 'SessionEnd')
MARKER = re.compile(r'<!-- (BEGIN|END) GENERATED (\S+?)(?::[^>]*)? -->')


class GenerateError(Exception):
    """The README or a source file cannot be read as expected."""


def begin_marker(name):
    return f'<!-- BEGIN GENERATED {name}: {TOOL}; do not edit -->'


def end_marker(name):
    return f'<!-- END GENERATED {name} -->'


def parse_frontmatter(text, source):
    """Return the `key: value` pairs of a file's YAML frontmatter, as strings.

    The frontmatter of agent and skill files is one `key: value` per line, so a full YAML parser
    is not needed; a value is taken as written, after the first colon and space.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != '---':
        raise GenerateError(f'{source}: no frontmatter (the first line is not ---)')
    fields = {}
    for line in lines[1:]:
        if line.strip() == '---':
            return fields
        if not line.strip() or line.startswith((' ', '\t', '#')):
            continue
        key, sep, value = line.partition(':')
        if not sep:
            raise GenerateError(f'{source}: frontmatter line is not key: value: {line!r}')
        fields[key.strip()] = value.strip().strip('"\'')
    raise GenerateError(f'{source}: the frontmatter is not closed with ---')


def cell(text):
    """Make text safe for one Markdown table cell."""
    return ' '.join(str(text).split()).replace('|', '\\|')


def code(text):
    """Format text as inline code, safe in a table cell."""
    return f'`{cell(text)}`'


def table(header, rows):
    lines = ['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    lines += ['| ' + ' | '.join(row) + ' |' for row in rows]
    return '\n'.join(lines)


def agents_section(root):
    paths = sorted((root / '.claude' / 'agents').glob('*.md'))
    if not paths:
        raise GenerateError('.claude/agents/: no agent definitions found')
    rows = []
    for path in paths:
        source = path.relative_to(root)
        fields = parse_frontmatter(path.read_text(encoding='utf-8'), source)
        for key in ('name', 'description'):
            if not fields.get(key):
                raise GenerateError(f'{source}: the frontmatter has no {key}')
        tools = fields.get('tools') or 'All tools (no tools field)'
        rows.append((fields['name'], [code(fields['name']), cell(tools),
                                      cell(fields['description'])]))
    rows.sort()
    return table(['Agent', 'Tools', 'Description'], [row for _, row in rows])


def module_summary(root, command):
    """Return the first line of the docstring of the `tools/*.py` module a command runs."""
    match = re.search(r'tools/[\w.-]+\.py', command)
    if not match:
        return ''
    path = root / match.group(0)
    if not path.is_file():
        raise GenerateError(f'.claude/settings.json: the command runs {match.group(0)},'
                            ' which does not exist')
    docstring = ast.get_docstring(ast.parse(path.read_text(encoding='utf-8'))) or ''
    return docstring.strip().splitlines()[0] if docstring.strip() else ''


def matcher_cell(matcher):
    """Format a hook's matcher: `All` when empty, else each alternative as inline code.

    A matcher's alternatives are split on `|` and joined with commas, since an escaped pipe
    inside inline code renders differently on GitHub and in Python-Markdown's tables.
    """
    if not matcher:
        return 'All'
    return ', '.join(code(part) for part in matcher.split('|'))


def hooks_section(root):
    path = root / '.claude' / 'settings.json'
    try:
        settings = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise GenerateError(f'.claude/settings.json: cannot be read: {error}') from error
    hooks = settings.get('hooks', {})
    events = sorted(hooks, key=lambda e: (EVENT_ORDER.index(e) if e in EVENT_ORDER
                                          else len(EVENT_ORDER), e))
    rows = []
    for event in events:
        for group in hooks[event]:
            matcher = group.get('matcher', '')
            for hook in group.get('hooks', []):
                command = hook.get('command', '')
                rows.append([code(event), matcher_cell(matcher),
                             code(command), cell(module_summary(root, command))])
    status_line = settings.get('statusLine')
    if status_line and status_line.get('command'):
        command = status_line['command']
        rows.append([code('statusLine'), 'None', code(command),
                     cell(module_summary(root, command))])
    if not rows:
        raise GenerateError('.claude/settings.json: no hooks found')
    return table(['Event', 'Matcher', 'Command', 'What the module says it does'], rows)


def skills_section(root):
    paths = sorted((root / '.agents' / 'skills').glob('*/SKILL.md'))
    if not paths:
        raise GenerateError('.agents/skills/: no skills found')
    rows = []
    for path in paths:
        source = path.relative_to(root)
        fields = parse_frontmatter(path.read_text(encoding='utf-8'), source)
        for key in ('name', 'description'):
            if not fields.get(key):
                raise GenerateError(f'{source}: the frontmatter has no {key}')
        where = code(source.as_posix())
        link = root / '.claude' / 'skills' / path.parent.name
        if link.exists():
            where += f', linked as {code(link.relative_to(root).as_posix())}'
        rows.append((fields['name'], [code(fields['name']), where,
                                      cell(fields['description'])]))
    rows.sort()
    return table(['Skill', 'Where', 'Used when'], [row for _, row in rows])


BUILDERS = {'agents': agents_section, 'hooks': hooks_section, 'skills': skills_section}


def regenerate(readme_text, root):
    """Return the README text with every generated section rebuilt from the files."""
    found = [(m.group(1), m.group(2)) for m in MARKER.finditer(readme_text)]
    for kind, name in found:
        if name not in BUILDERS:
            raise GenerateError(f'{README}: unknown generated section {name!r}')
    for name in SECTIONS:
        if found.count(('BEGIN', name)) != 1 or found.count(('END', name)) != 1:
            raise GenerateError(f'{README}: the {name} section needs exactly one BEGIN and one'
                                f' END marker: {begin_marker(name)} ... {end_marker(name)}')
    text = readme_text
    for name in SECTIONS:
        pattern = re.compile(r'<!-- BEGIN GENERATED ' + re.escape(name) + r'(?::[^>]*)? -->'
                             r'.*?<!-- END GENERATED ' + re.escape(name) + r' -->', re.S)
        block = f'{begin_marker(name)}\n\n{BUILDERS[name](root)}\n\n{end_marker(name)}'
        text, count = pattern.subn(lambda _m, b=block: b, text)
        if count != 1:
            raise GenerateError(f'{README}: the {name} section END marker comes before BEGIN')
    return text


def main(argv):
    parser = argparse.ArgumentParser(
        description='Regenerate the generated sections of docs/agents/README.md.')
    parser.add_argument('--check', action='store_true',
                        help='write nothing; exit 1 when the README is stale')
    parser.add_argument('--root', default='.', help='the top of the repo (default: .)')
    args = parser.parse_args(argv)
    root = Path(args.root)
    path = root / README
    try:
        current = path.read_text(encoding='utf-8')
        wanted = regenerate(current, root)
    except (OSError, GenerateError) as error:
        print(f'error: {error}', file=sys.stderr)
        return 2
    if current == wanted:
        print(f'{README}: generated sections are current')
        return 0
    if args.check:
        print(f'error: {README} is stale: its generated sections differ from'
              f' .claude/agents/, .claude/settings.json or .agents/skills/;'
              f' run python3 {TOOL} and commit the result', file=sys.stderr)
        return 1
    path.write_text(wanted, encoding='utf-8')
    print(f'{README}: generated sections rewritten')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
