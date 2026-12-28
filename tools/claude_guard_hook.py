#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code PreToolUse hook: refuse shell commands that work around a security control.

Reads the hook's JSON from stdin and refuses the tool call (a "deny" decision with the
reason, which Claude Code passes back to Claude) when a Bash command would:
  - send Git through the GitHub CLI's token or any other credential helper, or rewrite
    a remote's address with `-c url.<...>.insteadOf`, instead of SSH with the security
    keys, which needs a YubiKey touch for each new connection (workstation YubiKey
    guide; decision log, 2026-12-07)
  - give Git an HTTPS address for GitHub or GitLab
  - print or copy the GitHub CLI's token (`gh auth token`)
  - touch a file that holds credentials: the AWS CLI's and SSO caches, the AWS
    credentials file, the GitHub CLI's hosts file, kubeconfigs (~/.kube), talosconfigs
    (~/.talos), Bitwarden's CLI data or a `.env` file
and when a file tool (Read, Edit, Write, Grep, Glob) names one of those files or a path
inside those folders. Claude Code's own `permissions.deny` rules in the same settings file
cover the file tools too; the hook is the second layer, and the only one for Bash command
text ("To inspect the full command text with your own logic before it runs, use a
PreToolUse hook", Claude Code's permissions page). Input that cannot be read is refused,
and the hook is set to `"onFailure": "block"`, so a failing hook stops the call.
Anything else is allowed (exit 0 with no output). The rules hold whatever Claude intends,
so a blocked step is handed to the operator rather than rerouted.

Configured in .claude/settings.json. Risk R18 in docs/security/risk-register.md.
"""
import json
import os
import re
import sys

# Paths of files that hold credentials, as they appear in a command or a name pattern.
CREDENTIAL_PATHS = re.compile(
    r'\.aws/(cli/cache|sso/cache|credentials)|\.config/gh/hosts\.yml'
    r'|\.kube/|\.talos/|Bitwarden CLI|(^|[\s/\'"=<>*])\.env(?![\w.-])')

RULES = [
    (re.compile(r'gh\s+auth\s+git-credential'),
     "Git must not use the GitHub CLI's token: push and pull over SSH, which needs a YubiKey touch."),
    (re.compile(r'gh\s+auth\s+token'),
     "The GitHub CLI's token is not printed or passed on."),
    (re.compile(r'credential\.helper|credential\.https?://'),
     "Git's credential helper is not changed: Git to GitHub and GitLab goes over SSH with the security keys."),
    (re.compile(r'\bgit\b.*\burl\.[^\s=]*\.(push)?insteadof', re.IGNORECASE),
     "Git's address rewriting is not overridden: it is what keeps Git on SSH."),
    (re.compile(r'\bgit\b.*https://(www\.)?(github|gitlab)\.com', re.IGNORECASE),
     "Git uses SSH addresses for GitHub and GitLab (git@github.com:...), never HTTPS."),
    (CREDENTIAL_PATHS,
     "Files that hold credentials are not read, copied or changed; list folder names only."),
]

FILE_TOOLS = {'Read', 'Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'Grep', 'Glob'}

# Folders whose files hold credentials, and single files that do, under the home folder;
# the same list as the permissions.deny rules in .claude/settings.json.
PROTECTED_DIRS = ('.aws/cli/cache', '.aws/sso/cache', '.kube', '.talos', '.config/Bitwarden CLI')
PROTECTED_FILES = ('.aws/credentials', '.config/gh/hosts.yml')

PATH_REASON = ("Files that hold credentials are not read, searched or changed with the file "
               "tools; list folder names only, with `ls`.")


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
    return None


# Text that a command only passes on as words, never runs or opens, is taken out before the
# credential-path rule is applied, so a commit message or a documentation edit that names a
# credential folder is not refused; the path itself, wherever the command would open it, is
# still matched (decision log, 2026-12-28, the operator's answer A).
#
# 1. A here-document fed to a command that only reads it as text (cat, tee, git, gh), when its
#    body cannot expand anything: the delimiter is quoted, or the body has no `$` or backtick.
#    The first line, with any redirect target, stays.
TEXT_COMMANDS = re.compile(r'(?:^|[\s;&|(])(?:cat|tee|git|gh)\b[^\n]*<<-?\s*(?P<q>[\'"]?)(?P<tag>\w+)(?P=q)')
# 2. The value of a message option (a commit message, a pull request's title, body or
#    comment), in single quotes, or in double quotes with nothing that expands.
MESSAGE_VALUE = re.compile(
    r'(?<=\s)(?:-m|--message|-t|--title|--subject|-b|--body|--comment|--description)(?:\s+|=)'
    r'(?:\'[^\']*\'|"(?:[^"\\$`]|\\[^$`])*")')
# 3. The first argument of sed, grep or rg when it is single-quoted: the script or pattern.
SCRIPT_VALUE = re.compile(r'\b(?:sed|grep|rg)\b(?:\s+-[\w-]+)*\s+\'[^\']*\'')


def strip_text(command):
    """Return the command with text that is only passed on as words taken out."""
    out, pos = [], 0
    for match in TEXT_COMMANDS.finditer(command):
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
    text = MESSAGE_VALUE.sub(' ', text)
    return SCRIPT_VALUE.sub(lambda m: m.group(0).split("'", 1)[0], text)


def check(command):
    """Return the reason a command is refused, or None if it is allowed."""
    for pattern, reason in RULES:
        subject = strip_text(command) if pattern is CREDENTIAL_PATHS else command
        if pattern.search(subject):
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
