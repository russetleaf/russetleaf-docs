#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code PreToolUse hook: refuse shell commands and file edits that work around a security control.

Reads the hook's JSON from stdin and refuses the tool call (a "deny" decision with the
reason, which Claude Code passes back to Claude) when a Bash command would:
  - send Git through the GitHub CLI's token or any other credential helper, or rewrite
    a remote's address with `-c url.<...>.insteadOf`, instead of SSH with the security
    keys, which needs a YubiKey touch for each new connection (workstation YubiKey
    guide; decision log, 2026-12-07)
  - give Git an HTTPS address for GitHub or GitLab
  - print or copy the GitHub CLI's token (`gh auth token`, `gh auth status --show-token`)
    or read or change Git's stored credentials (`git credential fill`)
  - change Git's or the GitHub CLI's configuration files, hooks or stored credentials
  - touch a file that holds credentials: the AWS CLI's and SSO caches, the AWS
    credentials file, the GitHub CLI's hosts file, the Argo CD CLI's configuration,
    kubeconfigs (~/.kube), talosconfigs (~/.talos), Bitwarden's CLI data or a `.env` file
and when a file tool (Read, Edit, Write, Grep, Glob) names one of those files or a path
inside those folders, or when Write or Edit would put any of those things in a file other
than a Markdown document (a script, a configuration, a hook would run them later).

The content check on Write and Edit, and its Markdown exception, is a speed bump, not a
boundary: a Markdown file can still be run by its own path, copied and run, or given to a
program that reads it as code (`pre-commit -c`, `make -f`, `lua`); an edit can be split so
that no single part names anything; and Bash can write any file. The control is the Bash
check when a command runs, which sees every command whole.

The Bash check is origin/main's check, unchanged (`main_refusal()`), followed by checks that
only refuse more (`extra_refusal()`), so it is never weaker than origin/main: a command
origin/main refuses is refused here by the same code (decision log, 2026-12-28, the
operator's answer A). Documentation, commit messages and pull-request bodies that name
these things are written to Markdown files with the Write or Edit tools and passed by path
(`git commit -F <file>`, `gh pr create --body-file <file>`), never put on a command line.

Claude Code's own `permissions.deny` rules in the same settings file cover the file tools
too; the hook is the second layer, and the only one for Bash command text ("To inspect the
full command text with your own logic before it runs, use a PreToolUse hook", Claude Code's
permissions page). Input that cannot be read is refused, and the hook is set to
`"onFailure": "block"`, so a failing hook stops the call. Anything else is allowed (exit 0
with no output). The rules hold whatever Claude intends, so a blocked step is handed to the
operator rather than rerouted.

Configured in .claude/settings.json. Risk R18 in docs/security/risk-register.md.
"""
import json
import os
import re
import sys

# Paths of files that hold credentials, as they appear in a command or a name pattern:
# origin/main's pattern, with alternatives added (only more matches): the Argo CD CLI's
# configuration, and `.env` after any character that cannot be part of a longer name or
# attached to a short option (`-g.env`).
CREDENTIAL_PATHS = re.compile(
    r'\.aws/(cli/cache|sso/cache|credentials)|\.config/gh/hosts\.yml'
    r'|\.kube/|\.talos/|Bitwarden CLI|(^|[\s/\'"=<>*])\.env(?![\w.-])'
    r'|\.config/argocd/config'
    r'|(?:(?<![\w.-])|(?<=\s-[A-Za-z])|(?<=\s-[A-Za-z]{2}))\.env(?![\w.-])')

PATH_REASON_BASH = "Files that hold credentials are not read, copied or changed; list folder names only."
HTTPS_REASON = "Git uses SSH addresses for GitHub and GitLab (git@github.com:...), never HTTPS."
HELPER_REASON = ("Git's credential helper is not changed: Git to GitHub and GitLab goes over SSH "
                 "with the security keys.")
TOKEN_REASON = "The GitHub CLI's token is not printed or passed on."

# origin/main's rules, unchanged but for the wider credential-path pattern above.
MAIN_RULES = [
    (re.compile(r'gh\s+auth\s+git-credential'),
     "Git must not use the GitHub CLI's token: push and pull over SSH, which needs a YubiKey touch."),
    (re.compile(r'gh\s+auth\s+token'), TOKEN_REASON),
    (re.compile(r'credential\.helper|credential\.https?://'), HELPER_REASON),
    (re.compile(r'\bgit\b.*\burl\.[^\s=]*\.(push)?insteadof', re.IGNORECASE),
     "Git's address rewriting is not overridden: it is what keeps Git on SSH."),
    (re.compile(r'\bgit\b.*https://(www\.)?(github|gitlab)\.com', re.IGNORECASE), HTTPS_REASON),
    (CREDENTIAL_PATHS, PATH_REASON_BASH),
]

# origin/main's text taken out before the credential-path rule, unchanged.
MAIN_TEXT_COMMANDS = re.compile(r'(?:^|[\s;&|(])(?:cat|tee|git|gh)\b[^\n]*<<-?\s*(?P<q>[\'"]?)(?P<tag>\w+)(?P=q)')
MAIN_MESSAGE_VALUE = re.compile(
    r'(?<=\s)(?:-m|--message|-t|--title|--subject|-b|--body|--comment|--description)(?:\s+|=)'
    r'(?:\'[^\']*\'|"(?:[^"\\$`]|\\[^$`])*")')
MAIN_SCRIPT_VALUE = re.compile(r'\b(?:sed|grep|rg)\b(?:\s+-[\w-]+)*\s+\'[^\']*\'')


def main_strip_text(command):
    """origin/main's strip_text(), unchanged: the command with text only passed on as words taken out."""
    out, pos = [], 0
    for match in MAIN_TEXT_COMMANDS.finditer(command):
        line_end = command.find('\n', match.end())
        if line_end < 0:
            continue
        end = re.compile(r'^\s*' + re.escape(match['tag']) + r'\s*$', re.M).search(command, line_end + 1)
        if not end:
            continue
        body = command[line_end + 1:end.start()]
        if not match['q'] and re.search(r'[$`]', body):
            continue  # an unquoted delimiter with something that expands: the body runs
        out.append(command[pos:line_end + 1])
        pos = end.start()
    out.append(command[pos:])
    text = ''.join(out)
    text = MAIN_MESSAGE_VALUE.sub(' ', text)
    return MAIN_SCRIPT_VALUE.sub(lambda m: m.group(0).split("'", 1)[0], text)


def main_refusal(command):
    """origin/main's check(), unchanged: the reason it refuses a command, or None."""
    for pattern, reason in MAIN_RULES:
        subject = main_strip_text(command) if pattern is CREDENTIAL_PATHS else command
        if pattern.search(subject):
            return reason
    return None


# Checks added to origin/main's. Each only refuses more, so a mistake in one can refuse a
# command origin/main allows, never allow one it refuses.

# Git's and the GitHub CLI's configuration files, hooks and stored credentials, and the
# settings that point Git at another configuration or hooks folder.
GIT_CONTROL = re.compile(
    r'(?:^|[\s\'"=<>:/])\.gitconfig(?![\w.-])|\.config/git/(?:config|credentials)(?![\w.-])'
    r'|(?:^|[\s\'"=<>/])\.git/(?:config|hooks)(?![\w.-])|\.git-credentials(?![\w.-])'
    r'|\.config/gh/config\.yml|\binclude(?:if\.[^\s=]*)?\.path\b|\bcore\.hookspath\b'
    r'|\bGIT_CONFIG_(?:GLOBAL|SYSTEM)\b', re.IGNORECASE)
GIT_ADDRESS = re.compile(r'https?://(?:[^\s/@\'"`]*@)?(www\.)?(github|gitlab)\.com', re.IGNORECASE)

# The agent push route of the operator's option C (a narrow credential of the agents' own,
# pushing only to branches other than main) is not allowed yet. TODO: once option C's design
# decisions are made (which credential, where it is kept, how pushes to main are refused,
# and whether this hook checks the branch), allow that one route here, by its exact push
# address or credential, and keep every other HTTPS address and helper change refused.

EXTRA_RULES = [
    (re.compile(r'\bgh\s+auth\s+status\b[^;&|\n]*\s(?:--show-token|-[a-zA-Z]*t[a-zA-Z]*)(?![\w-])'
                r'|\bgh\s+config\s+get\b[^;&|\n]*\boauth_token\b|\bsecret-tool\b[^;&|\n]*\bgh:'),
     TOKEN_REASON),
    (re.compile(r'\bgit\b[^;&|\n]*?[\s-]credential(?:-[\w-]+)?\s+(?:fill|approve|reject|get|store|erase)\b'),
     "Git's stored credentials are not read or changed: Git to GitHub and GitLab goes over SSH."),
    (re.compile(r'credential\.[^\s=]*helper|credential\.https?://', re.IGNORECASE), HELPER_REASON),
    (re.compile(r'\bgit\b.*' + GIT_ADDRESS.pattern, re.IGNORECASE), HTTPS_REASON),
    (GIT_CONTROL,
     "Git's and the GitHub CLI's configuration files, hooks and stored credentials are changed only by the operator."),
]

# A command that runs code (an interpreter or runner, the `.` builtin, a program named by a
# path, eval, a substitution) could run text that another part of it writes, so the
# credential paths are matched against the whole command, with nothing taken out.
RUNS_CODE = re.compile(
    r'(?:^|[\s;&|(`])(?:\S*/)?(?:bash|sh|zsh|dash|ksh|mksh|fish|busybox|source|eval|exec|perl|ruby|node'
    r'|nodejs|deno|bun|php|lua|tclsh|expect|python|python3|awk|gawk|mawk|nawk|xargs|parallel|make|bats'
    r'|pytest|tox|nox|pre-commit|npm|npx|yarn|pnpm|docker|podman|ssh|script|watch|patch|env|sudo'
    r'|nohup|timeout|nice|setsid|find)(?=[\s;&|)`]|$)'
    r'|\$\(|`|<\(|>\(|(?:^|[;&|(\n]\s*)\.\s|(?:^|[\s;&|(])\./'
    r'|\bgit\b[^;&|\n]*\s-c\s|\bgit\s+(?:apply|am)\b|\bgh\s+(?:alias|extension|api)\b')
# Words read from a file or a pipe into a command (the read builtin, mapfile, a while-read
# loop, xargs -a, `$(<file)`): the file could name a credential path or an address that
# never appears in the command.
READ_INTO_WORDS = re.compile(
    r'(?:^|[;&|(\n]|\bdo\b|\bthen\b|\bwhile\b|\buntil\b)\s*(?:read|mapfile|readarray)\b'
    r'|\bxargs\b[^;&|\n]*\s(?:-a\S*|--arg-file\S*)|\$\(\s*<')
# A Markdown file given to a shell or an interpreter, as a file, on standard input or through
# a pipe: Markdown may name credential paths (check_file_tool()), so it is never run.
INTERPRETERS = r'(?:\S*/)?(?:bash|sh|zsh|dash|ksh|fish|source|\.|python|python3|perl|ruby|node|awk|gawk)'
RUNS_MARKDOWN = re.compile(
    r'(?:^|[\s;&|(])' + INTERPRETERS + r'\s[^;&|\n]*\.md\b'
    r'|\.md\b[^;&\n]*\|\s*' + INTERPRETERS + r'(?=[\s;&|)]|$)', re.IGNORECASE)
READ_REASON = ("Words read from a file or a pipe into a command are refused: the file could name a "
               "credential path or an address; pass the path itself.")
BRACE_GROUP = re.compile(r'\{([^{}\s]*,[^{}\s]*)\}')
MAX_BRACE_VARIANTS = 64

# The narrower strip used by narrow_refusal(): git's -m and --message only (`git commit -t`
# is --template, a file); here-documents only for cat and tee, and for the git and gh
# subcommands that read a message; sed, grep and rg scripts only straight after the command
# word and options that take no file.
NARROW_MESSAGE = re.compile(
    r'(?<=\s)(?P<opt>-m|--message|-t|--title|--subject|-b|--body|--comment|--description)(?:\s+|=)'
    r'(?:\'[^\']*\'|"(?:[^"\\$`]|\\[^$`])*")')
NARROW_SCRIPT = re.compile(
    r'^(\s*(?:\w+=\S*\s+)*(?:sed|grep|rg)(?:\s+-(?![A-Za-z]*[fg])[A-Za-z]+'
    r'|\s+--(?!include|exclude|file|glob|ignore-file|pre|regexp-file)[\w-]+)*\s+)(\'[^\']*\')')
def split_segments(text):
    """Return the text split at command separators (a new line, ;, & and |) outside quotes,
    the separators kept at the odd positions; None when it has a backslash or an unclosed
    quote, so nothing is taken out."""
    if '\\' in text:
        return None
    parts, current, quote = [], [], None
    for c in text:
        if quote:
            quote = None if c == quote else quote
            current.append(c)
        elif c in '\'"':
            quote = c
            current.append(c)
        elif c in '\n;&|':
            parts += [''.join(current), c]
            current = []
        else:
            current.append(c)
    if quote:
        return None
    return parts + [''.join(current)]


def narrow_strip(command):
    """Return the command with text taken out more narrowly than origin/main does: where a
    split cuts through a quote, or any part is unsure, nothing is taken out."""
    out, pos = [], 0
    for match in MAIN_TEXT_COMMANDS.finditer(command):
        line_end = command.find('\n', match.end())
        end = re.compile(r'^' + re.escape(match['tag']) + r'$', re.M).search(command, line_end + 1) \
            if line_end >= 0 else None
        head = command[match.start():line_end] if line_end >= 0 else ''
        if not end or not match['q'] or not re.match(
                r'\s*[;&|(]?\s*(?:cat|tee|git\s+(?:commit|tag|notes)|gh\s+(?:pr|issue|release))\b', head):
            continue
        out.append(command[pos:line_end + 1])
        pos = end.start()
    out.append(command[pos:])
    parts = split_segments(''.join(out))
    if parts is None:
        return command
    kept = []
    for i, part in enumerate(parts):
        if i % 2 == 0:
            first = re.match(r'\s*(?:\w+=\S*\s+)*(\S+)', part)
            name = first.group(1) if first else ''
            if name in ('git', 'gh'):
                part = NARROW_MESSAGE.sub(
                    lambda m: ' ' if name == 'gh' or m['opt'] in ('-m', '--message') else m.group(0), part)
            m = NARROW_SCRIPT.match(part)
            if m and (not re.match(r'\s*(?:\w+=\S*\s+)*sed', part) or sed_script_is_text(m.group(2)[1:-1])):
                part = m.group(1) + part[m.end():]
        kept.append(part)
    return ''.join(kept)


def sed_script_is_text(script):
    """Return True if a sed script only edits text: no e, r, R, w or W command, and no e or
    w flag. Unsure scripts count as not text, so they are not taken out."""
    return not re.search(r'(?:^|[;\n{}]|[/|#,!0-9$])\s*[eErRwW](?:\s|$|[;}])|/[gpiImM0-9]*[ew]', script)


def brace_variants(command):
    """Return the command's brace expansions (`{a,b}`), up to MAX_BRACE_VARIANTS, or None
    when there are more."""
    variants, done = [command], []
    while variants:
        text = variants.pop()
        m = BRACE_GROUP.search(text)
        if not m:
            done.append(text)
        else:
            variants += [text[:m.start()] + alt + text[m.end():] for alt in m.group(1).split(',')]
        if len(variants) + len(done) > MAX_BRACE_VARIANTS:
            return None
    return done


def extra_refusal(command):
    """Return the reason one of the added checks refuses a command, or None."""
    for pattern, reason in EXTRA_RULES:
        if pattern.search(command):
            return reason
    if READ_INTO_WORDS.search(command):
        return READ_REASON
    if RUNS_MARKDOWN.search(command):
        return "A Markdown file is not run: it may name credential paths, which only documents may."
    if CREDENTIAL_PATHS.search(narrow_strip(command)):
        return PATH_REASON_BASH
    if RUNS_CODE.search(command) and CREDENTIAL_PATHS.search(command):
        return PATH_REASON_BASH
    if GIT_ADDRESS.search(command) and re.search(r'\bgit\b', command) and re.search(
            r'[$`]|\bxargs\b|\bread\b', command):
        return HTTPS_REASON
    return None


def check(command):
    """Return the reason a command is refused, or None if it is allowed."""
    reason = main_refusal(command) or extra_refusal(command)
    if reason or not BRACE_GROUP.search(command):
        return reason
    variants = brace_variants(command)
    if variants is None:
        return "The command has too many brace expansions to check; write them out."
    for variant in variants:
        reason = main_refusal(variant) or extra_refusal(variant)
        if reason:
            return reason
    return None


FILE_TOOLS = {'Read', 'Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'Grep', 'Glob'}

# Folders whose files hold credentials, and single files that do, under the home folder;
# the same list as the permissions.deny rules in .claude/settings.json.
PROTECTED_DIRS = ('.aws/cli/cache', '.aws/sso/cache', '.kube', '.talos', '.config/Bitwarden CLI')
PROTECTED_FILES = ('.aws/credentials', '.config/gh/hosts.yml', '.config/argocd/config',
                   '.git-credentials', '.config/git/credentials')

PATH_REASON = ("Files that hold credentials are not read, searched or changed with the file "
               "tools; list folder names only, with `ls`.")
CONTENT_REASON = ("Only a Markdown document may name a credential file, the GitHub CLI's token, Git's "
                  "credential helper or an HTTPS address for Git; a script, a configuration or a hook "
                  "would run it. ")

# Folders whose Markdown files are instructions or code rather than documentation: scripts,
# tools, hooks, GitHub's configuration, and Claude Code's own configuration (any .claude/
# folder, except two under the home folder: a session's scratch folder,
# ~/.claude/jobs/<session>/tmp/, and project memory, ~/.claude/projects/<project>/memory/).
CODE_FOLDERS = {'scripts', 'tools', 'hooks', '.githooks', '.husky', '.git', '.github'}
CLAUDE_DOCUMENT_FOLDERS = re.compile(r'\.claude/(?:jobs/[^/]+/tmp|projects/[^/]+/memory)/.+')


def protected_path(path, home=None):
    """Return True if a path names a credential file or lies inside a credential folder."""
    if not isinstance(path, str) or not path:
        return False
    home = os.path.realpath(home or os.path.expanduser('~'))
    full = os.path.realpath(os.path.expanduser(path))
    if os.path.basename(full) == '.env':
        return True
    for name in PROTECTED_FILES:
        if full == os.path.join(home, name):
            return True
    for name in PROTECTED_DIRS:
        folder = os.path.join(home, name)
        if full == folder or full.startswith(folder + os.sep):
            return True
    return False


def documentation_file(path, home=None):
    """Return True if a path, with its symbolic links resolved, is a Markdown document outside
    code, hook and configuration folders."""
    if not isinstance(path, str) or not path:
        return False
    full = os.path.realpath(os.path.expanduser(path))
    if not full.lower().endswith('.md'):
        return False
    parts = full.split(os.sep)
    if any(part in CODE_FOLDERS for part in parts[:-1]):
        return False
    if '.claude' in parts[:-1]:
        home = os.path.realpath(home or os.path.expanduser('~'))
        relative = os.path.relpath(full, home) if full.startswith(home + os.sep) else ''
        return bool(CLAUDE_DOCUMENT_FOLDERS.fullmatch(relative))
    return True


def content_refusal(text):
    """Return the reason a file's new text is refused, matched as a whole with nothing taken out."""
    if not isinstance(text, str):
        return None
    for pattern, reason in MAIN_RULES + EXTRA_RULES:
        if pattern.search(text):
            return CONTENT_REASON + reason
    return None


def check_file_tool(tool_input, home=None):
    """Return the reason a file tool's call is refused, or None if it is allowed."""
    for key in ('file_path', 'notebook_path', 'path'):
        if protected_path(tool_input.get(key), home):
            return PATH_REASON
    # Grep's `glob` and Glob's `pattern` filter by name; refuse those naming the files.
    for key in ('glob', 'pattern'):
        value = tool_input.get(key)
        if isinstance(value, str) and CREDENTIAL_PATHS.search(value):
            return PATH_REASON
    # New text written by Write, Edit, MultiEdit or NotebookEdit: allowed to name these
    # things only in a Markdown document (the operator's design of 2026-12-28).
    texts = [tool_input.get('content'), tool_input.get('new_string'), tool_input.get('new_source')]
    edits = tool_input.get('edits')
    if isinstance(edits, list):
        texts += [e.get('new_string') for e in edits if isinstance(e, dict)]
    target = tool_input.get('file_path') or tool_input.get('notebook_path')
    if any(isinstance(t, str) for t in texts) and not documentation_file(target, home):
        for text in texts:
            reason = content_refusal(text)
            if reason:
                return reason
    return None


def decide(event):
    """Return the reason a tool call is refused, or None if it is allowed."""
    tool = event.get('tool_name')
    tool_input = event.get('tool_input') or {}
    if not isinstance(tool_input, dict):
        return "The tool call's input could not be read, so the call is refused."
    if tool == 'Bash':
        return check(tool_input.get('command') or '')
    if tool in FILE_TOOLS:
        return check_file_tool(tool_input)
    return None


def main():
    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict):
            raise ValueError('not a JSON object')
    except ValueError:
        reason = "The hook's input could not be read, so the call is refused."
    else:
        reason = decide(event)
    if reason:
        json.dump({'hookSpecificOutput': {
            'hookEventName': 'PreToolUse',
            'permissionDecision': 'deny',
            'permissionDecisionReason': f'Refused by tools/claude_guard_hook.py: {reason} '
                                        'If this step is needed, stop and ask the operator.',
        }}, sys.stdout)
    return 0


if __name__ == '__main__':
    sys.exit(main())
