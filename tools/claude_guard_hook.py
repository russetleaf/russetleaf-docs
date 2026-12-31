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
and when a file tool (Read, Edit, Write, MultiEdit, NotebookEdit, Grep, Glob) names one of
those files or a path inside those folders, or when Write or Edit would put any of those
things in a file other than a Markdown document (a script, a configuration, a hook would run
them later).

The refused paths, the same list as the `permissions.deny` rules in .claude/settings.json
(AGENTS.md, "Never print a file that can hold a credential"): under the home folder, the
folders of the AWS CLI's cache, the AWS SSO cache, kubeconfigs, talosconfigs and Bitwarden's
CLI data, and the files of the AWS credentials, the GitHub CLI's hosts, the Argo CD CLI's
configuration and Git's stored credentials (the one in the home folder and the one in Git's
own configuration folder); and any file named dot-env, wherever it is. A file tool's path is
matched after its symbolic links are resolved (`protected_path()`), and Grep's glob and Glob's
pattern by the same name pattern as a Bash command (`CREDENTIAL_PATHS`). On a Bash command
line, Git's stored-credentials files are refused by the Git-control rule (`GIT_CONTROL`), and
text that names any of these files is refused wherever it stands, except where it is only
passed on as words (a quoted here-document body given to cat, tee, git or gh; the value of a
commit or pull-request message option; a sed, grep or rg pattern) in a command that runs no
code (`RUNS_CODE`): to see what a tool recorded there, list file names or JSON keys only.

The credential-text rule (AGENTS.md, Never: "Never put text that names a credential on a
command line"): the Bash check reads the whole of every command, and Write, Edit,
MultiEdit and NotebookEdit refuse new text that names a credential file, the GitHub CLI's
token, Git's credential helper or an HTTPS address for Git, unless the target is a Markdown
document outside code, hook and configuration folders (`documentation_file()`): its path,
resolved through symbolic links, ends in .md and has no folder named scripts, tools, hooks,
.githooks, .husky, .git or .github, and no .claude folder other than a session's scratch
folder (the home folder's .claude/jobs/<session>/tmp/) or project memory
(.claude/projects/<project>/memory/). Only the new text is checked, matched whole.

The path allowlist (decision brief 299, answered A, 2026-12-30): the file tools' credential-file
and credential-name checks skip a file inside one of the five repositories' clones
(~/GitHub/russetleaf-docs, -gitops, -infra, -llm-summarizer and -wordpress) or a session's scratch
folder (~/.claude/jobs/<session>/tmp/), its path resolved through symbolic links, unless the file
is on the credential list (`protected_path()`, `CREDENTIAL_PATHS`) or, in a clone, inside its Git
folder or its own .claude folder (its hooks and the agents' settings); a worktree under
.claude/worktrees/<name>/ is read as a clone of its own (`allowlisted_file()`). So test fixtures,
scripts and pull-request body files in a clone may name these things; and Grep's content pattern
is not checked when its path is on the allowlist (its glob, and Glob's pattern, still are). A real
credential written into a repository file is then left to the secret scanning in CI and
pre-commit. The allowlist also lets a script, a hook or a workflow inside a clone name a
credential path, the GitHub CLI's token or Git's credential helper; a later Bash command that runs
it (`bash scripts/x.sh`, a pre-commit hook, `make`) does not name the path, so the Bash check does
not see it, and secret scanning does not catch it, since the text names a path, not a secret. This
residual route comes with brief 299's answer A: nothing in the hook stops it, an agent can run such
a script in its own worktree before any review, and reading the pull request is the only check
before it runs from `main`.

The content check on Write and Edit, and its Markdown exception, is a speed bump, not a
boundary: a Markdown file can still be copied and run under another name; an edit can be
split so that no single part names anything; and Bash can write any file. The control is the
Bash check when a command runs, which sees every command whole. That check refuses a command
that runs a Markdown file (an interpreter given it as a file, on standard input or through a
pipe; its own path as the command; `make -f`, `pre-commit -c`; sed given it with a script
file). Two forms are exempt. The first, whatever words its pattern or program holds: a single simple
command (no list, subshell, substitution, glob, variable, assignment prefix or redirection but
one `>>` append to a Markdown document outside code folders), or a pipe of such commands with
the append, if any, on the last, each from a fixed allowlist with fixed options
(`markdown_read()`): cat; head or tail with `-n N`; grep or rg with listed short flags
(`-c` among them); `sed -n` with addresses (line numbers, `$`, or regular expressions between
slashes with no slash, backslash or bracket inside) and `p` only; `git show <rev>:<path>.md`;
and the filters wc, sort and uniq with listed short flags (no `sort -o`, no second operand to
uniq). The pipe, the filters and the regular-expression addresses come from brief 286
(answered E, 2026-12-30): they widen reads only, of files the Read and Grep tools already
reach. awk and
every interpreter are not on the list: their programs cannot be checked safely. Any other
command is checked as before, so a form not listed fails closed. A second form is exempt
(decision brief 299, answered A): exactly one simple `gh pr create`, `gh pr edit`, `rl-agent-gh
pr create` or `rl-agent-gh pr edit` (the client by its bare name; no pipe, list, substitution,
variable, glob, assignment prefix or redirection), with only listed options, each once, whose
--title value is one quoted argument and whose --body-file value is a .md file
(`pr_body_command()`): gh sends the body file to GitHub as text and never runs it, so an
interpreter's name in the title (PHP, source, node) no longer refuses it.

The Bash check is origin/main's check, unchanged (`main_refusal()`), followed by checks that
only refuse more (`extra_refusal()`), so it is never weaker than origin/main: a command
origin/main refuses is refused here by the same code (decision log, 2026-12-28, the
operator's answer A). Documentation, commit messages and pull-request bodies that name
these things are written to Markdown files with the Write or Edit tools and passed by path
(`git commit -F <file>`, `gh pr create --body-file <file>`), never put on a command line.

After those checks, a Bash command that runs `gh pr merge` (with a number, a URL, a branch or
none; gh named by any path, such as /usr/bin/gh) is refused when the pull request is a
production change: its body, read with `gh pr view <ref> --json body` (a subprocess with a
timeout of GH_VIEW_TIMEOUT seconds, in the session's folder), has a Change section (a
`Change` heading, ATX or setext, with or without more words) with any content beyond the
pull-request template's own instruction, empty labels and <!-- --> placeholders, a line that
is "Not a production change" whole (a trailing period aside) excepted (`merge_refusal()`,
`change_section_filled()`). Production changes are merged by the operator (ADR 1063; the
AGENTS.md restructure's decision 5, answer A). Every gh at a command's place is read as gh
reads its words (`gh_command()`): the flags gh takes before a command (-R/--repo and its
value, --help, --version) are skipped, and the repository they name is the one checked. The
check fails closed: when the body cannot be read (gh missing or failing, no such pull
request, a timeout, output that is not JSON), or the command's form cannot be read for
certain (any other command on the line, before or after it, since an earlier one could
change the repository, the branch or the environment, such as `export GH_REPO=...`, `git
switch` or `gh pr checkout`; quoted words; any other flag before the command; an assignment
or other prefix; a substitution, variable or redirection; more than one merge; text naming it
in a command that runs code; `xargs gh`), the merge is refused: `gh pr merge` is checked only
as the only command on the line. Refused outright: a gh command that is not one of gh's
built-ins (an alias or an extension could run `pr merge` under another name), `gh alias
import`, `gh extension exec` and `gh copilot`; a `gh api` call that is not a GET (-X/--method,
or a field or --input, which make gh send POST) to a merge endpoint (`/pulls/<n>/merge`,
`/merges`, percent-decoded), to a percent-encoded path under /pulls/, or to an endpoint that is
not plain (a `$`, backtick, glob or brace character); a merge mutation (`mergePullRequest`,
`enablePullRequestAutoMerge`, `enqueuePullRequest`); a `gh api` call whose own segment cannot be
read for certain (`gh_api_call()`: each call is read from its own segment only, up to its first
separator, so a backslash or a jq string elsewhere on the line does not count, and a line
continuation or a backslash inside single quotes is read; a `$`, backtick, parenthesis, an input
redirection, a glob that starts a word or a flag, or a brace other than gh's {owner}, {repo} and
{branch} placeholders is not); a read-only `gh api` call (a GET, whatever its endpoint) passes
(decision brief 299, answered A); `gh api graphql`
whose query is not an inline literal (a `$`, a backtick, `@file`, `--input`, a redirection,
or no inline query); every curl, wget or HTTPie call to api.github.com (any host form, path
or method; agents use gh for GitHub), one with ANSI-C or locale quoting (`$'...'`,
`$"..."`) in its own arguments, and one that reads its URLs from a file (-K/--config,
-i/--input-file) on a line that mentions github. A Change section left as the untouched
template, or empty, is unanswered and refused; a body with no Change section is allowed.
Other gh commands are untouched, and gh is not called.

The merge check is a denylist and defense in depth, not a complete control: it refuses the
routes to a merge that it knows, and any route it does not know passes. The known residual
class is any program that can make HTTP requests (python, node or any other interpreter or
binary the agent writes or runs) and any other host or proxy that reaches the API, along
with a merge by `gh pr merge` of a pull request whose body has no Change section (Renovate's
bodies). No other technical control stands behind it today: the `main` ruleset requires no
approval (`required_approving_review_count: 0`). The complete control is a separate identity
for agents that cannot merge, or an approval rule on `main` (decision brief 259, the
operator's decision).

Agents' own GitHub identity (decision brief 259, option D, part (e)): once the App
russetleaf-agent-push is in force for pull requests, agents open, edit and merge pull requests
only with rl-agent-gh (tools/agent_gh.py), as the App, never through the operator's own `gh`
sign-in. The App is in force when the marker file APP_MARKER
(~/.config/russetleaf/agent-app-in-force, created by the operator once the App holds Pull
requests write and its rulesets apply) exists, or when the hook's environment has
RL_AGENT_APP_IN_FORCE=1 (`app_in_force()`). Before either exists, nothing here changes. Once
it does, `agent_app_refusal()` refuses, before the merge check:
  - `gh pr create`, `edit`, `merge`, `review` (any form, `--approve` included), `close`,
    `ready` and `comment` at a command's place (read by `gh_command()`, so global flags such as
    -R are skipped, gh named by any path, with or without an assignment prefix), and the same
    words as text in a command that runs code; and likewise `gh issue close`, `comment` and
    `edit`, which act on a pull request too;
  - `gh api` with a write method (-X/--method POST, PUT, PATCH or DELETE, or a field or
    --input, which make gh send POST) to `repos/<o>/<r>/pulls` and anything under it (reviews,
    merge) or to anything under `repos/<o>/<r>/issues/` (closing a pull request through the
    issues API, its comments, comments by ID), percent-decoded, and any `gh api graphql` whose
    text holds `mutation` (`gh_api_write_refusal()`); a call whose own segment cannot be read
    (`gh_api_call()`, as for the merge check) is refused, and a GET passes, so the main session's
    reads of rulesets and pull-request state pass (decision brief 299, answered A);
  - a command that names the marker; rm, mv, unlink, rmdir, shred or a find that deletes on
    ~/.config/russetleaf, a path inside it or a folder above it, relative paths taken from the
    folder the command's own cd, pushd or popd leave (`removal_refusal()`). Caught: an operand
    that is a plain path, a glob that could match the folder or a folder above it, an operand
    holding another variable or a substitution, and any removal after a cd, pushd or popd whose
    target cannot be read (`cd -`, popd, a variable, a glob). Not caught: paths the remover
    takes from elsewhere than its own words (see the residual routes below); and a file tool
    that names the marker.
An `rl-agent-gh pr merge` gets the same production-change check as `gh pr merge`
(`merge_refusal()`, read as if it were gh), so the operator still merges production changes
while the required check of option D is built. Its body is read with `rl-agent-gh pr view <n>
--json body` (with --repo only when the command gave one), the installed ~/.local/bin/rl-agent-gh
named by its path (AGENT_GH_CLIENT), run in the hook input's folder with the same GH_VIEW_TIMEOUT,
since the operator's plain gh holds no sign-in for agents (decision brief 299, answered A); every
fail-closed path stays: a body that cannot be read (rl-agent-gh refusing or failing, a timeout,
output that is not JSON) or a filled Change section refuses the merge. Each such merge mints one
App token for the read. On a timeout the client gets SIGTERM, on which rl-agent-gh revokes its
token, and CLIENT_GRACE seconds before SIGKILL (`run_client()`); rl-agent-gh's exit code 3 (a
token minted and not revoked), or a kill after the grace, refuses the merge with a reason that
tells the operator a token was, or may have been, left unrevoked.

All of this is defense in depth, not a boundary: the hook reads the agent's own command text,
and nothing more. It cannot catch a copied or re-created wrapper: any program that reads the
App's key, or that runs gh with the operator's stored sign-in, under a name or in a form this
hook does not know, passes, and so does any program the agent writes (python, node or another
binary) that calls GitHub's API or deletes a file. Removals whose paths or folder the hook
does not see in the remover's own words pass too, such as `... | xargs rm` (the paths come
from standard input) and `env -C <dir> rm <path>` (env changes the folder, so a relative path
is checked against the wrong one). No attempt is made to detect copies or close these. These
residual routes are why the operator's own gh sign-in leaves the agents' reach (agent-merge-gate
spec, decision 2 A, 2026-12-30: it moves to a second workstation account); until that is done,
the control is on GitHub's side: the agents act as the App, which holds no bypass, and the
required check of option D.

The installed commands that hold the App's token, and the gh they run (agent push credential
spec, item 4; agent-merge-gate spec, decision 4's control (i), answered 2026-12-30: the file-tool
refusal on ~/.local/bin/rl-agent-push "extends to the wrapper and the chosen `gh` path"), are
changed only by setup-ubuntu.sh, run by the operator, whatever the App's state: ~/.local/bin/rl-agent-push,
~/.local/bin/rl-agent-gh, rl-agent-push's token module ~/.local/bin/agent_push_token.py,
rl-agent-gh's module folder ~/.local/lib/rl-agent-gh and anything in it, and /usr/bin/gh, each
also with its symbolic links resolved. Refused:
  - Edit, Write, MultiEdit and NotebookEdit on one of them, named directly, with ~ or through a
    symbolic link (`installed_file_refusal()`); reading them is allowed;
  - a Bash command (`installed_write_refusal()`) that runs code (`RUNS_CODE`) and names one by
    its path; or a writer whose operand, or a redirection whose target, is one of them or inside
    the module folder, as a plain path or a glob, relative paths taken from the folder the
    command's own cd, pushd or popd leave: mv, rm, rmdir, unlink, shred, cp, install, ln, link,
    rsync, tar, unzip, cpio, chmod, chown, chgrp, chattr and setfacl, which also refuse a folder
    above one (~/.local, ~/.local/bin, /usr/bin, the home folder), and touch, truncate, tee, dd
    (`of=`), mkdir, curl, wget and sed or perl with -i; and such an operand the hook cannot read
    (a variable, a substitution), or a relative one after a cd it cannot follow, in a command that
    names an installed command, ~/.local/bin, ~/.local/lib, /usr/bin or gh. Running them
    (`rl-agent-push <branch>`, `rl-agent-gh pr view 12`) and reading them are allowed: a command
    that is one simple command, or a pipe of them, from a fixed read list (ls, stat, cmp,
    sha256sum, file but its -C, and an installed command given only --version or --help, each
    optionally after `timeout <duration>`), with no redirection, list, substitution, variable or
    glob, is not refused (`installed_read()`; decision brief 299, answered A), and any other form
    is checked as above, so every write refusal stays.
Like the rest of the hook, this reads only the command's text: a program that builds the path at
run time, or a writer the lists do not name, passes. It is the second layer behind the files'
modes (0555 and 0444, the module folder 0555) and rl-agent-gh's own check of its modules
(tools/agent_gh.py, check_module()); `permissions.deny` rules for the same paths follow in
.claude/settings.json in a later change.

Claude Code's own `permissions.deny` rules in the same settings file cover the file tools
too; the hook is the second layer, and the only one for Bash command text ("To inspect the
full command text with your own logic before it runs, use a PreToolUse hook", Claude Code's
permissions page). Input that cannot be read is refused, and the hook is set to
`"onFailure": "block"`, so a failing hook stops the call. Anything else is allowed (exit 0
with no output). The rules hold whatever Claude intends, so a blocked step is handed to the
operator rather than rerouted.

Configured in .claude/settings.json. Risk R18 in docs/security/risk-register.md.
"""
import fnmatch
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import urllib.parse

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

# The agents' own push route is decided (agent push credential spec, decisions 1 to 9): the
# installed command rl-agent-push mints a short-lived GitHub App token and hands it to Git
# for one push without naming it on a command line or in a file, so this hook needs no
# exception for it. GitHub enforces its limits (the App's permissions and the rulesets that
# hold it to agent/ branches); this hook stays a second layer, and every HTTPS address and
# helper change remains refused.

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
INTERPRETERS = (r'(?:\S*/)?(?:bash|sh|zsh|dash|ksh|mksh|fish|busybox|source|eval|\.|python|python3|perl'
                r'|ruby|node|nodejs|deno|bun|php|lua|luajit|tclsh|expect|awk|gawk|mawk|nawk)')
# Where a word is a command: the start of a segment, a substitution, a shell keyword, or after
# a program that runs the next word (exec, env, sudo, xargs and the like).
COMMAND_START = (r'(?:^|[;&|(\n`]|\$\(|\b(?:do|then|else|exec|env|sudo|nohup|nice|setsid|xargs|time'
                 r'|command|builtin|watch|timeout\s+\S+)\s)\s*(?:\w+=\S*\s+)*')
RUNS_MARKDOWN = re.compile(
    r'(?:^|[\s;&|(])' + INTERPRETERS + r'\s[^;&|\n]*\.md\b'
    r'|\.md\b[^;&\n]*\|\s*' + INTERPRETERS + r'(?=[\s;&|)]|$)'
    # v3.1: a pipe after a redirection whose & is not a separator (`2>&1 |`, `&> f |`),
    r'|\.md\b(?:[^;&\n]|(?<=[<>])&|&(?=>))*\|\s*' + INTERPRETERS + r'(?=[\s;&|)]|$)'
    # a Markdown file run by its path, read by make or pre-commit as their own
    # configuration, or given to sed as its file of scripts.
    r'|' + COMMAND_START + r'["\']?[^\s;&|()]*/[^\s;&|()]*\.md\b'
    r'|(?:^|[\s;&|(])(?:\S*/)?g?make\s[^;&|\n]*(?:-f\s*|--file[=\s]|--makefile[=\s])["\']?[^\s;&|]*\.md\b'
    r'|(?:^|[\s;&|(])(?:\S*/)?pre-commit\s[^;&|\n]*(?:-c\s*|--config[=\s])["\']?[^\s;&|]*\.md\b'
    r'|(?:^|[\s;&|(])(?:\S*/)?sed\s[^;&|\n]*(?:-[A-Za-z]*f\s*|--file[=\s])["\']?[^\s;&|]*\.md\b',
    re.IGNORECASE)
# v3.1: a read of a Markdown file is exempt from RUNS_MARKDOWN only when the whole command is
# one simple command from this allowlist, with only these options, and nothing else: no pipe,
# list, subshell, substitution, glob, escape, variable, assignment prefix or redirection but
# one `>>` append to a Markdown document. Anything else is checked exactly as by v3 (fail
# closed: a form not listed here is never exempt).
READ_FLAGS = {
    'grep': ('nichHlLvwxoEFrRsq', 'mABCe'),  # flags; options that take the next word
    'rg': ('nicHlvwxoFsq', 'mABCe'),
}
NUMERIC_OPTIONS = set('mABC')
# Brief 286 (answered E, the wider read allowlist): filters that may stand at any stage
# of a pipe of readers, with only these flags (no option that takes a value, no long option:
# sort -o, sort -T and uniq's second operand write files, so they are off the list).
FILTER_FLAGS = {
    'wc': 'lwcm',
    'sort': 'nrufb',
    'uniq': 'cdui',
}
# A sed address: a line number, `$`, or (brief 286) a regular expression between
# slashes holding no slash, backslash, bracket or new line, so that sed and this pattern end
# it at the same slash (an escaped `\/` or a `[/]` could hide a w or e command from the
# pattern). Each address or range is followed by p alone; no w, e, s, r or ! is ever matched.
SED_ADDRESS = r'(?:\d+|\$|/[^/\\\[\]\n]+/)'
SED_PRINT = re.compile(
    SED_ADDRESS + r'(?:,' + SED_ADDRESS + r')?p(?:;' + SED_ADDRESS + r'(?:,' + SED_ADDRESS + r')?p)*')
# awk is not on the list: no pattern for its programs can be both useful and safe, since awk
# reads `p /x/ p` as a division, so `p /system("...")/ p` passes a regular-expression check
# and still calls system() (the re-review of 2026-12-29). grep, sed -n, head, tail and cat read.
GIT_BLOB = re.compile(r'[A-Za-z0-9_][\w./~^-]*:[\w./-]+\.md')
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


def simple_command(command):
    """Return (words, append_target) when the command is one simple command: outside single
    quotes nothing but words, spaces and at most one ` >> ` near the end (no pipe, list,
    subshell, substitution, glob, escape, variable, other redirection or new line), double
    quotes holding none of $ ` \\; otherwise None."""
    stripped = command.strip()
    append, quote = None, None
    for i, c in enumerate(stripped):
        if quote:
            if c == quote:
                quote = None
            elif quote == '"' and c in '$`\\':
                return None
            continue
        if c in '\'"':
            quote = c
        elif c == '>' and append is None and stripped[i:i + 2] == '>>' and stripped[i - 1:i] == ' ' \
                and stripped[i + 2:i + 3] == ' ':
            append = i
        elif c == '>' and append is not None and i == append + 1:
            continue
        elif c in '|;&()<>`$\\*?[]{}!#\n\t':
            return None
    if quote:
        return None
    left, target = (stripped[:append], stripped[append + 2:]) if append is not None else (stripped, None)
    try:
        words = shlex.split(left, posix=True)
        targets = shlex.split(target, posix=True) if target is not None else None
    except ValueError:
        return None
    if not words or re.match(r'\w+=', words[0]) or (targets is not None and len(targets) != 1):
        return None
    return words, (targets[0] if targets else None)


def options_allowed(words, flags, takes_value):
    """Return True if words (after the command name) hold only the given single-letter flags,
    alone or combined, and the options in takes_value each alone and followed by its value
    (a number for -m, -A, -B, -C); no long option, and `--` only before operands."""
    rest = iter(words)
    for word in rest:
        if word == '--':
            return True
        if not word.startswith('-') or word == '-':
            continue
        letters = word[1:]
        if len(letters) == 1 and letters in takes_value:
            value = next(rest, None)
            if value is None or (letters in NUMERIC_OPTIONS and not value.isdigit()):
                return False
        elif not letters or word.startswith('--') or any(c not in flags for c in letters):
            return False
    return True


def pipe_stages(command):
    """Return the command split at each `|` outside quotes, or None when a stage is empty
    (`||`, a leading or trailing `|`) or a quote is not closed. Brief 286."""
    stages, current, quote = [], [], None
    for c in command:
        if quote:
            quote = None if c == quote else quote
            current.append(c)
        elif c in '\'"':
            quote = c
            current.append(c)
        elif c == '|':
            stages.append(''.join(current))
            current = []
        else:
            current.append(c)
    stages.append(''.join(current))
    if quote or any(not stage.strip() for stage in stages):
        return None
    return stages


def markdown_read(command):
    """Return True if the command is one simple command, or (brief 286) a pipe of
    simple commands, each of which only reads or filters from the allowlist (READ_FLAGS,
    SED_PRINT, GIT_BLOB, FILTER_FLAGS), the last optionally appending its output to a
    Markdown document outside code folders; such a command does not run a Markdown file."""
    stages = pipe_stages(command)
    if stages is None:
        return False
    for i, stage in enumerate(stages):
        parsed = simple_command(stage)
        if parsed is None:
            return False
        words, target = parsed
        if target is not None and (i < len(stages) - 1 or not documentation_file(target)):
            return False
        if not stage_reads(words):
            return False
    return True


def stage_reads(words):
    """Return True if one simple command's words are a reader or a filter from the allowlist,
    with only its listed options."""
    name, args = words[0], words[1:]
    if name in FILTER_FLAGS:
        if '--' in args:
            return False  # operands after `--` could look like options; never needed here
        operands = [a for a in args if not a.startswith('-') or a == '-']
        if name == 'uniq' and len(operands) > 1:
            return False  # uniq's second operand is a file it writes
        return options_allowed(args, FILTER_FLAGS[name], '')
    if name == 'cat':
        return all(not a.startswith('-') for a in args)
    if name in ('head', 'tail'):
        if args[:1] == ['-n']:
            if len(args) < 2 or not args[1].isdigit():
                return False
            args = args[2:]
        return all(not a.startswith('-') for a in args)
    if name in READ_FLAGS:
        return options_allowed(args, *READ_FLAGS[name])
    if name == 'sed':
        return len(args) >= 2 and args[0] == '-n' and bool(SED_PRINT.fullmatch(args[1])) \
            and all(not a.startswith('-') for a in args[2:])
    if name == 'git':
        return len(args) == 2 and args[0] == 'show' and bool(GIT_BLOB.fullmatch(args[1]))
    return False


# Decision brief 299 (answered A): `gh pr create` and `gh pr edit`, and the same through
# rl-agent-gh, send a body file to GitHub as text and never run it, so the form AGENTS.md
# prescribes (`--body-file <file>.md`) is exempt from RUNS_MARKDOWN, whatever words its title
# holds, when the whole command is that one simple command with only these options
# (pr_body_command()); for each subcommand, the options that take a value and the flags.
PR_BODY_CLIENTS = ('gh', 'rl-agent-gh')
PR_BODY_OPTIONS = {
    'create': ({'--title', '-t', '--body-file', '-F', '--head', '-H', '--base', '-B', '--label', '-l'},
               {'--draft', '-d'}),
    'edit': ({'--title', '-t', '--body-file', '-F', '--base', '-B', '--add-label', '--remove-label'}, set()),
}


def pr_body_command(command):
    """Return True if the command is exactly one simple `gh pr create`, `gh pr edit`,
    `rl-agent-gh pr create` or `rl-agent-gh pr edit` (the client by its bare name), with no pipe,
    list, substitution, variable, glob or redirection (simple_command()), whose words are only
    the options PR_BODY_OPTIONS lists, each given once with its value as the next word, for
    `edit` one pull-request number, whose --title value is one quoted argument and whose
    --body-file value is a .md file. Fail closed: any other form is checked by RUNS_MARKDOWN."""
    parsed = simple_command(command)
    if parsed is None or parsed[1] is not None:
        return False
    words = parsed[0]
    try:
        raw = shlex.split(command.strip(), posix=False)
    except ValueError:
        return False
    if len(raw) != len(words) or len(words) < 3 or words[0] not in PR_BODY_CLIENTS \
            or words[1] != 'pr' or words[2] not in PR_BODY_OPTIONS or raw[:3] != words[:3]:
        return False
    takes_value, flags = PR_BODY_OPTIONS[words[2]]
    seen, title, body, operands, i = set(), None, None, [], 3
    while i < len(words):
        word = words[i]
        if raw[i] != word:
            return False  # an option or operand that is quoted
        if word in takes_value:
            if word in seen or i + 1 >= len(words):
                return False
            value, raw_value = words[i + 1], raw[i + 1]
            if word in ('--title', '-t'):
                if title is not None or len(raw_value) < 2 or raw_value[0] not in '\'"' \
                        or raw_value[-1] != raw_value[0] or raw_value[0] in raw_value[1:-1]:
                    return False
                title = value
            elif value.startswith('-'):
                return False
            elif word in ('--body-file', '-F'):
                if body is not None or not value.lower().endswith('.md'):
                    return False
                body = value
            seen.add(word)
            i += 2
        elif word in flags and word not in seen:
            seen.add(word)
            i += 1
        elif words[2] == 'edit' and not operands and word.isdigit():
            operands.append(word)
            i += 1
        else:
            return False
    return title is not None and body is not None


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
    if not markdown_read(command) and not pr_body_command(command) and RUNS_MARKDOWN.search(command):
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


# Decision brief 299 (answered A): the path allowlist. The credential-file and credential-name
# checks of the file tools skip files inside the five repositories' clones, under the home
# folder's GitHub folder (GitHub organization setup guide), and a session's scratch folder
# (~/.claude/jobs/<session>/tmp/), unless the file is on the credential list (CREDENTIAL_PATHS,
# protected_path()). In a clone, its Git folder and its own .claude folder stay checked (they
# hold its hooks and the agents' settings), but a worktree in .claude/worktrees/<name>/ is read
# as a clone of its own.
CLONES_FOLDER = 'GitHub'
CLONES = frozenset({'russetleaf-docs', 'russetleaf-gitops', 'russetleaf-infra', 'russetleaf-llm-summarizer',
                    'russetleaf-wordpress'})
SCRATCH_FOLDER = re.compile(r'\.claude/jobs/[^/]+/tmp/.+')
WORKTREE_PATH = re.compile(r'\.claude/worktrees/[^/]+(?:/(?P<rest>.*))?')
CLONE_CONFIG = frozenset({'.git', '.claude'})


def allowlisted_file(path, home=None):
    """Return True if a path, with its symbolic links resolved, lies inside one of the five
    clones (or is one) or inside a session's scratch folder, is not on the credential list, and
    in a clone is not in its Git folder or its own .claude folder (a worktree under
    .claude/worktrees/ read as a clone)."""
    if not isinstance(path, str) or not path:
        return False
    home = os.path.realpath(home or os.path.expanduser('~'))
    full = os.path.realpath(os.path.expanduser(path))
    if not full.startswith(home + os.sep) or protected_path(full, home) or CREDENTIAL_PATHS.search(full):
        return False
    relative = os.path.relpath(full, home)
    if SCRATCH_FOLDER.fullmatch(relative):
        return True
    parts = relative.split(os.sep)
    if len(parts) < 2 or parts[0] != CLONES_FOLDER or parts[1] not in CLONES:
        return False
    rest = os.sep.join(parts[2:])
    while True:
        worktree = WORKTREE_PATH.fullmatch(rest)
        if not worktree:
            break
        rest = worktree['rest'] or ''
    return rest.split(os.sep)[0] not in CLONE_CONFIG


def content_refusal(text):
    """Return the reason a file's new text is refused, matched as a whole with nothing taken out."""
    if not isinstance(text, str):
        return None
    for pattern, reason in MAIN_RULES + EXTRA_RULES:
        if pattern.search(text):
            return CONTENT_REASON + reason
    return None


def check_file_tool(tool_input, home=None, tool=None):
    """Return the reason a file tool's call is refused, or None if it is allowed."""
    for key in ('file_path', 'notebook_path', 'path'):
        if protected_path(tool_input.get(key), home):
            return PATH_REASON
    # Grep's `glob` and Glob's `pattern` filter by name; refuse those naming the files. Grep's
    # `pattern` is a regular expression over the content of the files its path reaches, so it is
    # not checked when that path is on the allowlist (decision brief 299, answered A).
    for key in ('glob', 'pattern'):
        if key == 'pattern' and tool == 'Grep' and allowlisted_file(tool_input.get('path'), home):
            continue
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
    if any(isinstance(t, str) for t in texts) and not documentation_file(target, home) \
            and not allowlisted_file(target, home):
        for text in texts:
            reason = content_refusal(text)
            if reason:
                return reason
    return None


# Production changes are merged by the operator (AGENTS.md restructure, decision 5, answer A;
# ADR 1063): `gh pr merge` is refused when the pull request's body has a filled Change section.
GH_PR_MERGE = re.compile(r'(?:\S*/)?gh\s+pr\s+merge(?![\w-])')
# gh at a command's place (the start of a segment, a substitution, after a program that runs the
# next word, a path such as /usr/bin/gh), and the words that follow it up to a separator.
GH_AT_COMMAND = re.compile(COMMAND_START + r'(?P<gh>(?:[^\s;&|()`]*/)?gh)(?=[\s;&|)`]|$)')
GH_WORD = re.compile(r'[ \t]*(?P<word>[^\s;&|()<>`]+)')
UNREADABLE_WORD = re.compile(r'[\'"$`\\*?{}\[\]]')
# gh's built-in commands (`gh help`, gh 2.106): anything else is an alias or an extension, which
# can run `pr merge` under another name. `copilot` is left out: it runs another agent, which can
# merge, and no planned step uses it.
GH_BUILTINS = frozenset({
    'agent-task', 'alias', 'api', 'attestation', 'auth', 'browse', 'cache', 'codespace',
    'completion', 'config', 'discussion', 'event', 'extension', 'gist', 'gpg-key', 'help',
    'issue', 'label', 'licenses', 'org', 'pr', 'preview', 'project', 'release', 'repo',
    'ruleset', 'run', 'search', 'secret', 'skill', 'ssh-key', 'status', 'variable', 'version',
    'workflow'})
# Subcommands refused outright: `gh alias import` (a file of aliases, unseen) and `gh extension
# exec` (runs an extension by name).
GH_REFUSED_SUBCOMMANDS = {'alias': {'import'}, 'extension': {'exec'}}
# The same command named in text (a quoted script for a shell, a pipe into one), with any words
# between gh and `merge`, such as global flags.
MERGE_TEXT = re.compile(r'(?:^|[^\w./-])(?:\S*/)?gh\s[^;&|\n]*?\bmerge(?![\w-])')
# Other ways to merge a pull request through `gh api`: GraphQL mutations and a `gh` alias. The
# command is matched as written, with its quotes taken out, and percent-decoded (merge_routes()).
# The REST merge endpoints are refused only to a call that is not a GET (decision brief 299,
# answered A: the merge check matches `gh pr merge` and a write to the merge endpoint, so a
# read-only `gh api` call passes), read from the call's own segment (gh_api_call()).
MERGE_ELSEWHERE = re.compile(
    r'\bgh\s[^;&|\n]*\bapi\b[^;&|\n]*(?:mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest)'
    r'|\bgh\s+alias\s+set\b[^;&|\n]*\bmerge\b', re.IGNORECASE)
# The REST merge endpoints (`/pulls/<n>/merge`, `/merges`), in a decoded endpoint.
MERGE_ENDPOINT = re.compile(r'(?:^|/)merges?(?:[/?#]|$)', re.IGNORECASE)
# gh's own placeholders in an endpoint, which it fills from the clone (`gh help api`).
GH_PLACEHOLDER = re.compile(r'\{(?:owner|repo|branch)\}')
# A `gh api` call whose words cannot be read for certain (gh_api_call()).
UNREADABLE = 'unreadable'
# curl, wget and HTTPie: agents use gh for GitHub, so any call of theirs to api.github.com (any
# host form, path or method) is refused; so is one with ANSI-C or locale quoting ($'...',
# $"...") in its own arguments, which can spell the host with escapes, and one that reads its
# URLs from a file (-K/--config, -i/--input-file) on a line that mentions github.
HTTP_TOOL = re.compile(r'(?:^|[\s;&|(`])(?:\S*/)?(?:curl|wget|https?|xh)(?=\s|$)')
GITHUB_API_HOST = re.compile(r'api\.github\.com', re.IGNORECASE)
SHELL_QUOTING = re.compile(r'\$[\'"]')
HTTP_URL_FILE = re.compile(r'(?:^|\s)(?:-K\S*|--config\b|-i\b|--input-file\b)')
# `gh api`: its endpoint (the first word that is not a flag or a flag's value) must be plain,
# with no `$`, backtick, glob or brace character (`*?[]{}`), since the shell or gh could turn it
# into a merge endpoint.
GH_API_CALL = re.compile(r'\bgh\s[^;&|\n]*?\bapi\b')
GH_API_VALUE_FLAGS = {'-X', '--method', '-H', '--header', '-f', '--raw-field', '-F', '--field',
                      '--input', '-q', '--jq', '-t', '--template', '--hostname', '--cache', '-p',
                      '--preview', '-R', '--repo'}
GH_API_UNREADABLE_PATH = re.compile(r'[$`*?\[\]{}]')
# `gh api graphql`: its query must be given inline as a literal (`-f`/`-F`/`--field`/
# `--raw-field` query=...), with no `$`, backtick, `@file`, `--input` or redirection anywhere
# in the command, since a query that cannot be read could be a merge mutation.
GRAPHQL_CALL = re.compile(r'\bgh\s[^;&|\n]*?\bapi\b[^;&|\n]*?\bgraphql\b', re.IGNORECASE)
GRAPHQL_INLINE_QUERY = re.compile(r'(?:^|\s)(?:-[fF]|--(?:raw-)?field)(?:\s+|=)?[\'"]?query=(?!@)')
GRAPHQL_UNREADABLE = re.compile(r'[$`<]|--input\b|query=@|\\')
MERGE_VALUE_OPTIONS = {'-A', '--author-email', '-b', '--body', '-F', '--body-file',
                       '--match-head-commit', '-t', '--subject', '-R', '--repo'}
PR_URL = re.compile(r'https://github\.com/[\w.-]+/[\w.-]+/pull/\d+/?')
GH_VIEW_TIMEOUT = 6  # seconds; the hook's own timeout in .claude/settings.json is 10
# After GH_VIEW_TIMEOUT, the client gets SIGTERM and CLIENT_GRACE seconds to revoke its token and
# exit, then SIGKILL and CLIENT_KILL_WAIT seconds (run_client()): 6 + 2 + 0.5 stays under 10.
CLIENT_GRACE = 2
CLIENT_KILL_WAIT = 0.5
# rl-agent-gh's exit code for a token minted but not revoked (tools/agent_gh.py, EXIT_NOT_REVOKED).
EXIT_NOT_REVOKED = 3
# The Change heading, with or without more words after it, as an ATX heading (`## Change ...`)
# or a setext heading (its text over a line of = or -).
CHANGE_HEADING = re.compile(r'\s{0,3}(?P<level>#{1,6})\s+[*_]*change\b.*', re.IGNORECASE)
CHANGE_TEXT = re.compile(r'\s{0,3}[*_]*change\b.*', re.IGNORECASE)
SETEXT_UNDERLINE = re.compile(r'\s{0,3}(?:=+|-+)\s*')
ANY_HEADING = re.compile(r'\s{0,3}(?P<level>#{1,6})(?:\s|$)')
# The template's own lines (.github/pull_request_template.md in each repo): its instruction,
# ending `write "Not a production change" and delete the list.`, and the list's labels left
# empty once their <!-- --> placeholders are taken out.
TEMPLATE_INSTRUCTION = re.compile(r'write\s+["“]Not a production change["”]\s+and delete the list\.$')
EMPTY_LABEL = re.compile(r'[-*+]\s+\*\*[\w ]+:\*\*')
NOT_PRODUCTION = re.compile(r'not a production change\.?', re.IGNORECASE)

PRODUCTION_REASON = ("The pull request's Change section is filled, so it is a production change "
                     "(ADR 1063), and production changes are merged by the operator; report it to "
                     "the operator instead of merging it.")
MERGE_FETCH_REASON = ("The pull request's body could not be read with `gh pr view` to check its "
                      "Change section, so the merge is refused (fail closed): production changes "
                      "are merged by the operator.")
TOKEN_UNREVOKED_REASON = ("rl-agent-gh, reading the pull request's body to check its Change section, "
                          "exited with code 3: an App token was minted and left unrevoked. Report it "
                          "to the operator now (AGENTS.md: an exit code 3 goes to the operator); the "
                          "merge is refused (fail closed).")
TOKEN_MAYBE_UNREVOKED_REASON = ("rl-agent-gh, reading the pull request's body to check its Change "
                                "section, did not finish or answer SIGTERM in time and was killed, so "
                                "an App token may have been left unrevoked. Report it to the operator "
                                "now; the merge is refused (fail closed).")
MERGE_FORM_REASON = ("`gh pr merge` is checked only as the only command on the line: no other "
                     "command before or after it (an earlier one could change the repository, the "
                     "branch or the environment), one merge, its words unquoted, no prefix, "
                     "substitution, variable or redirection; run it on its own. Production changes "
                     "are merged by the operator.")
MERGE_ELSEWHERE_REASON = ("Pull requests are merged only with `gh pr merge`, which checks for a "
                          "production change, never through `gh api` (its endpoint must be plain), "
                          "a GraphQL query that is not an inline literal, curl, wget or HTTPie to "
                          "api.github.com (use gh for GitHub), a percent-encoded pull-request path "
                          "or a `gh` alias: production "
                          "changes are merged by the operator.")
GH_FORM_REASON = ("gh is run only with one of its built-in commands, named in plain words, with no "
                  "flag before the command but -R/--repo, --help and --version (an alias, an "
                  "extension, `gh alias import` or `gh extension exec` could hide a merge, and "
                  "production changes are merged by the operator).")


def change_section_filled(body):
    """Return True if a pull request's body has a Change section with any content beyond the
    template's own instruction, empty labels and <!-- --> placeholders. The Change heading may
    have more words after it, and be an ATX or a setext heading. The section ends at the next
    ATX heading of the same or a higher level; a setext heading inside it is counted as content
    (fail closed). The section counts as not filled only when its one line of content is "Not a
    production change" whole (a trailing period and spaces aside), the template's answer for any
    other change. Anything else counts as filled: content, an untouched template (its
    instruction and empty labels only) or an empty section, which are unanswered (fail closed),
    and an unclosed comment."""
    text = re.sub(r'<!--.*?-->', '', body, flags=re.S)
    if '<!--' in text:
        return True
    lines = text.splitlines()
    for start, line in enumerate(lines):
        heading = CHANGE_HEADING.fullmatch(line)
        if heading:
            level, first = len(heading['level']), start + 1
        elif (CHANGE_TEXT.fullmatch(line) and start + 1 < len(lines)
              and SETEXT_UNDERLINE.fullmatch(lines[start + 1])):
            level, first = (1 if '=' in lines[start + 1] else 2), start + 2
        else:
            continue
        content = []
        for rest in lines[first:]:
            other = ANY_HEADING.match(rest)
            if other and len(other['level']) <= level:
                break
            rest = rest.strip()
            if rest and not TEMPLATE_INSTRUCTION.search(rest) and not EMPTY_LABEL.fullmatch(rest):
                content.append(rest)
        if not (len(content) == 1 and NOT_PRODUCTION.fullmatch(content[0])):
            return True
    return False


def segment_words(text):
    """Return (words, end) for the simple command at the start of `text`, read only up to its
    first separator (a new line, ;, | or an & that is not part of a redirection) outside quotes:
    its words as the shell splits them, with quotes taken out and redirections and their targets
    dropped, and the index where the segment ends. None when the segment cannot be read for
    certain (fail closed): a backslash outside single quotes but a line continuation, a `$` or a
    backtick outside single quotes, a parenthesis, a glob character (`*`, `?`, `[`, `]`) outside
    quotes at the start of a word or in a word that starts with `-` (either could match a file
    named like a flag), a brace other than gh's placeholders {owner}, {repo} and {branch}, a `#`
    that starts a word, an input redirection or a here-document, or a quote left open. What stands after
    the segment is not read (decision brief 299, answered A)."""
    words, current, started, quote, skip_target = [], [], False, None, False
    i, n = 0, len(text)

    def flush():
        nonlocal current, started, skip_target
        if started:
            if skip_target:
                skip_target = False
            else:
                words.append(''.join(current))
        current, started = [], False

    while i < n:
        c = text[i]
        if quote == "'":
            if c == "'":
                quote = None
            else:
                current.append(c)
            i += 1
            continue
        if quote == '"':
            if c == '"':
                quote = None
            elif c == '\\' and text[i + 1:i + 2] == '\n':
                i += 1
            elif c in '$`\\':
                return None
            else:
                current.append(c)
            i += 1
            continue
        if c == '\\':
            if text[i + 1:i + 2] != '\n':
                return None
            i += 2  # a line continuation: the shell takes both characters out
            continue
        if c in '\'"':
            quote, started = c, True
        elif c in ' \t':
            flush()
        elif c in '\n;|' or (c == '&' and text[i + 1:i + 2] != '>' and text[i - 1:i] != '>'):
            break
        elif c in '<>&':
            if current and all(ch.isdigit() for ch in current) and not skip_target:
                current, started = [], False  # a file descriptor before the redirection
            flush()
            op_end = i
            while op_end < n and text[op_end] in '<>&|':
                op_end += 1
            if '<' in text[i:op_end] or text[op_end:op_end + 1] == '(':
                return None
            skip_target, i = True, op_end
            continue
        elif c in '$`()}':
            return None
        elif c == '{':
            placeholder = GH_PLACEHOLDER.match(text, i)
            if not placeholder:
                return None
            current.append(placeholder.group(0))
            started, i = True, placeholder.end()
            continue
        elif c in '*?[]' and (not started or current[:1] == ['-']):
            return None  # a glob that could match a file named like a flag
        elif c == '#' and not started:
            return None
        else:
            current.append(c)
            started = True
        i += 1
    if quote:
        return None
    flush()
    if skip_target:
        return None
    return words, i


def gh_api_call(text):
    """Read the `gh api` call at the start of `text` (which starts at the word gh), from its own
    segment only (segment_words()). Return None when the segment is not a `gh api` call (gh's
    command, after its global flags, is another word), UNREADABLE when it cannot be read for
    certain (or a flag before the command is not one gh takes there), or a dict with the
    method (-X/--method, or POST when a field or --input is given, else GET), the endpoint
    (percent-decoded until it no longer changes; None when there is none), the raw endpoint and
    the raw segment."""
    read = segment_words(text)
    if read is None:
        return UNREADABLE
    words, end = read
    index = 1
    while index < len(words) and words[index].startswith('-'):
        flag = words[index]
        if flag in ('-R', '--repo'):
            index += 2
        elif flag.startswith(('--repo=', '-R')) or flag in ('-h', '--help', '--version'):
            index += 1
        else:
            return UNREADABLE
    if index >= len(words) or words[index] != 'api':
        return None
    method, fields, endpoint = None, False, None
    rest = iter(words[index + 1:])
    for word in rest:
        if word in ('-X', '--method'):
            method = (next(rest, '') or '').upper()
        elif word.startswith('--method='):
            method = word.split('=', 1)[1].upper()
        elif word.startswith('-X') and len(word) > 2:
            method = word[2:].upper()
        elif word in GH_API_FIELD_FLAGS or word.startswith(
                tuple(f + '=' for f in GH_API_FIELD_FLAGS if f.startswith('--'))) \
                or (word[:2] in ('-f', '-F') and len(word) > 2):
            fields = True
            if word in GH_API_FIELD_FLAGS:
                next(rest, None)
        elif word in GH_API_VALUE_FLAGS:
            next(rest, None)
        elif word.startswith('-') and word != '-':
            continue
        elif endpoint is None:
            endpoint = word
    decoded = endpoint
    for _ in range(5):
        if decoded is None or urllib.parse.unquote(decoded) == decoded:
            break
        decoded = urllib.parse.unquote(decoded)
    return {'method': method or ('POST' if fields else 'GET'), 'endpoint': decoded, 'raw_endpoint': endpoint,
            'graphql': graphql_endpoint(endpoint), 'segment': text[:end]}


def graphql_endpoint(endpoint):
    """Return True only when a raw `gh api` endpoint, as written and before any decoding, is the
    GraphQL endpoint itself: it holds no `%`, and its path, split on a raw `?` or `#`, is
    `graphql`, with any leading or trailing slash, in any letter case, or the full address on
    api.github.com. Any other endpoint, even one that holds the word (a query `?graphql`, a
    repository named for it, an encoded `graphql%23/../repos/o/r/pulls/1/merge` or `%3F`, a `..`
    path), is read as REST, so its merge and pull-request write checks apply."""
    if endpoint is None or '%' in endpoint:
        return False
    path = re.split(r'[?#]', endpoint, maxsplit=1)[0]
    path = re.sub(r'^https?://api\.github\.com\.?(?::443)?(?=/)', '', path, flags=re.IGNORECASE)
    return path.strip('/').lower() == 'graphql'


def gh_api_calls(command):
    """Return every `gh api` call in a command, read by gh_api_call(), with UNREADABLE added
    when taking out quotes and backslashes shows more `gh api` calls than the command as written
    (`g''h api`, `"gh" api`, `g\\h api`), since those could not be read."""
    calls = [gh_api_call(command[m.start():]) for m in GH_API_CALL.finditer(command)]
    unquoted = re.sub(r'[\'"\\]', '', command)
    if len(GH_API_CALL.findall(unquoted)) > len(calls):
        calls.append(UNREADABLE)
    return [call for call in calls if call is not None]


def merge_routes(command):
    """Return True when a command merges, or could merge, through another route than `gh pr
    merge`: MERGE_ELSEWHERE, matched on the command as written, without quotes and
    percent-decoded; curl, wget or HTTPie to api.github.com, with ANSI-C or locale quoting in
    their own arguments, or reading URLs from a file on a line that mentions github; a `gh api`
    endpoint that is not plain (gh_api_path_unreadable()); or `gh api graphql` with a query that
    is not an inline literal."""
    unquoted = re.sub(r'[\'"\\]', '', command)
    forms = (command, unquoted, urllib.parse.unquote(command), urllib.parse.unquote(unquoted))
    if any(MERGE_ELSEWHERE.search(form) for form in forms):
        return True
    for form in (command, unquoted):
        for match in HTTP_TOOL.finditer(form):
            parts = split_segments(form[match.start():])
            segment = parts[0] if parts is not None else form[match.start():]
            if (GITHUB_API_HOST.search(segment) or GITHUB_API_HOST.search(urllib.parse.unquote(segment))
                    or (form is command and SHELL_QUOTING.search(segment))
                    or (HTTP_URL_FILE.search(segment) and re.search('github', command, re.IGNORECASE))):
                return True
    for call in gh_api_calls(command):
        if call is UNREADABLE:
            return True
        if call['graphql']:
            segment = call['segment']
            if GRAPHQL_UNREADABLE.search(segment) or not GRAPHQL_INLINE_QUERY.search(segment):
                return True
        elif call['method'] != 'GET' and call['endpoint'] is not None and (
                MERGE_ENDPOINT.search(call['endpoint']) or GH_API_UNREADABLE_PATH.search(call['endpoint'])
                or (re.search(r'pulls', call['endpoint'], re.IGNORECASE) and '%' in call['raw_endpoint'])):
            return True
    return False


def gh_command(command, position):
    """Read the gh command whose words start at `position` (just after the word gh), as gh
    reads them: global flags (-R/--repo and its value, --help, --version), the command, and for
    `gh pr` its flags and subcommand. Return (kind, repo, end): kind is 'unreadable' (a word
    that is quoted, holds a variable, glob or escape, or a flag gh would not take there),
    'refused' (not a built-in command, `gh alias import`, `gh extension exec`), 'bare' (no
    command, or `gh pr` with no subcommand), 'merge' (`gh pr merge`, end where its own words
    start), 'pr' (any other `gh pr` subcommand, whose name is returned in place of end),
    'issue' (`gh issue`, its subcommand's name, or None, in place of end) or 'other'; repo is the -R/--repo value given before the subcommand."""
    words = []
    while True:
        word = GH_WORD.match(command, position)
        if not word:
            break
        words.append((word['word'], word.end()))
        position = word.end()
    repo = None

    def skip_flags(index):
        nonlocal repo
        while index < len(words) and words[index][0].startswith('-'):
            flag = words[index][0]
            if UNREADABLE_WORD.search(flag):
                return None
            if flag in ('-R', '--repo'):
                if index + 1 >= len(words) or UNREADABLE_WORD.search(words[index + 1][0]):
                    return None
                repo, index = words[index + 1][0], index + 2
            elif flag.startswith('--repo='):
                repo, index = flag.split('=', 1)[1], index + 1
            elif flag.startswith('-R') and not flag.startswith('-R-'):
                repo, index = flag[2:], index + 1
            elif flag in ('-h', '--help', '--version') or flag.startswith(('--help=', '--version=')):
                index += 1
            else:
                return None
        return index

    index = skip_flags(0)
    if index is None:
        return 'unreadable', None, None
    if index >= len(words):
        return 'bare', repo, None
    name = words[index][0]
    if UNREADABLE_WORD.search(name):
        return 'unreadable', None, None
    if name not in GH_BUILTINS:
        return 'refused', None, None
    if name in GH_REFUSED_SUBCOMMANDS:
        following = words[index + 1][0] if index + 1 < len(words) else ''
        if UNREADABLE_WORD.search(following):
            return 'unreadable', None, None
        if following in GH_REFUSED_SUBCOMMANDS[name]:
            return 'refused', None, None
    if name == 'issue':
        # Read for agent_app_refusal() only; merge_refusal() treats it as 'other'.
        sub = skip_flags(index + 1)
        return 'issue', repo, (words[sub][0] if sub is not None and sub < len(words) else None)
    if name != 'pr':
        return 'other', repo, None
    index = skip_flags(index + 1)
    if index is None:
        return 'unreadable', None, None
    if index >= len(words):
        return 'bare', repo, None
    if UNREADABLE_WORD.search(words[index][0]):
        return 'unreadable', None, None
    if words[index][0] == 'merge':
        return 'merge', repo, words[index][1]
    return 'pr', repo, words[index][0]


def merge_target(tail):
    """Return (ref, repo) from the words after `gh pr merge`, or None when they cannot be
    read for certain: a substitution, variable, redirection, glob or a second operand."""
    if re.search(r'[$`<>*?\\]', tail):
        return None
    try:
        words = shlex.split(tail, posix=True)
    except ValueError:
        return None
    refs, repo, rest = [], None, iter(words)
    for word in rest:
        if word in MERGE_VALUE_OPTIONS:
            value = next(rest, None)
            if value is None:
                return None
            if word in ('-R', '--repo'):
                repo = value
        elif word.startswith('--repo='):
            repo = word.split('=', 1)[1]
        elif word.startswith('-R') and len(word) > 2:
            repo = word[2:]
        elif word.startswith('-') and word != '-':
            continue
        else:
            refs.append(word)
    if len(refs) > 1:
        return None
    return (refs[0] if refs else None), repo


class ClientTimedOut(subprocess.SubprocessError):
    """The client ran past GH_VIEW_TIMEOUT and exited within CLIENT_GRACE of SIGTERM."""

    def __init__(self, returncode):
        super().__init__(f'stopped with SIGTERM, exit code {returncode}')
        self.returncode = returncode


class ClientKilled(subprocess.SubprocessError):
    """The client ran past GH_VIEW_TIMEOUT and CLIENT_GRACE after SIGTERM, and was killed."""


def run_client(args, timeout=GH_VIEW_TIMEOUT, cwd=None, popen=subprocess.Popen, **_):
    """Run the client that reads a pull request's body, as subprocess.run would, but stop it
    gently on a timeout (decision brief 299's review): subprocess.run kills it with SIGKILL,
    which would leave rl-agent-gh's token unrevoked, so here SIGTERM goes first (rl-agent-gh
    revokes its token on SIGTERM), then a bounded wait of CLIENT_GRACE seconds, and only then
    SIGKILL, with a last wait of CLIENT_KILL_WAIT. GH_VIEW_TIMEOUT + CLIENT_GRACE +
    CLIENT_KILL_WAIT stays inside the hook's own 10-second limit. Returns a CompletedProcess, or
    raises ClientTimedOut (stopped by SIGTERM, with its exit code) or ClientKilled; OSError
    when the client cannot be started."""
    process = popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, cwd=cwd)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        return subprocess.CompletedProcess(args, process.returncode, stdout=stdout, stderr=stderr)
    except subprocess.TimeoutExpired:
        pass
    process.send_signal(signal.SIGTERM)
    try:
        process.communicate(timeout=CLIENT_GRACE)
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.communicate(timeout=CLIENT_KILL_WAIT)
        except subprocess.TimeoutExpired:
            pass
        raise ClientKilled() from None
    raise ClientTimedOut(process.returncode)


def merge_refusal(command, cwd=None, run=run_client, client=None):
    """Return the reason a `gh pr merge` in a command is refused, or None.

    Every gh at a command's place is read as gh reads its words (gh_command()): global flags
    and their values are skipped, and a form that cannot be read, a command that is not one of
    gh's built-ins (an alias or an extension), `gh alias import` and `gh extension exec` are
    refused. A merge through `gh api`, a GraphQL query that is not an inline literal, a direct
    call to the API's merge or GraphQL endpoint, or a percent-encoded pull-request path is
    refused outright (merge_routes()).

    The pull request is the one `gh pr merge` would merge: the number, URL or branch given,
    or, with none, the current branch's, read in the session's folder (the hook input's
    `cwd`). Its body is read with `<client> pr view <ref> --json body`, and the merge is refused
    when its Change section is filled (change_section_filled()). The client is gh, or, for an
    `rl-agent-gh pr merge` (agent_app_refusal()), the installed rl-agent-gh, since the operator's
    plain gh holds no sign-in for agents (decision brief 299, answered A). Fail closed: when the
    body cannot be read (the client missing, an error, no pull request, a timeout after
    GH_VIEW_TIMEOUT seconds, output that is not JSON) or the command's form cannot be read for
    certain, the merge is refused, since an unread body could be a production change. The
    client runs through run_client(), which stops it with SIGTERM before SIGKILL; for
    rl-agent-gh, an exit code 3, or a kill after the grace, gives TOKEN_UNREVOKED_REASON or
    TOKEN_MAYBE_UNREVOKED_REASON, so the operator hears of a token left unrevoked. A command
    that does not run `gh pr merge` is otherwise untouched, and no client is called."""
    unquoted = re.sub(r'[\'"\\]', '', command)
    if merge_routes(command):
        return MERGE_ELSEWHERE_REASON
    merges = []
    for match in GH_AT_COMMAND.finditer(command):
        kind, repo, end = gh_command(command, match.end())
        if kind in ('unreadable', 'refused'):
            return GH_FORM_REASON
        if kind == 'bare' and RUNS_CODE.search(command) and not installed_read(command):
            # `xargs gh` or `xargs gh pr` takes its command from standard input, unseen.
            return GH_FORM_REASON
        if kind == 'merge':
            merges.append((match, repo, end))
    if not merges:
        # Only text naming it, such as a grep pattern: refused if the command can run text. A
        # `gh api` call, each read and checked by merge_routes() above, does not count as running
        # text here, so a read of the merge endpoint passes (decision brief 299, answered A).
        if MERGE_TEXT.search(unquoted) and RUNS_CODE.search(re.sub(r'\bgh\s+api\b', 'gh', command)):
            return MERGE_FORM_REASON
        return None
    if len(merges) != 1 or len(MERGE_TEXT.findall(unquoted)) > 1:
        return MERGE_FORM_REASON
    match, global_repo, end = merges[0]
    if command[:match.start('gh')].strip():
        return MERGE_FORM_REASON
    parts = split_segments(command[end:])
    if parts is not None and any(part.strip() for part in parts[1:]):
        return MERGE_FORM_REASON
    target = merge_target(parts[0]) if parts is not None else None
    if target is None:
        return MERGE_FORM_REASON
    ref, repo = target
    if global_repo and repo and global_repo != repo:
        return MERGE_FORM_REASON
    repo = repo or global_repo
    args = [client or 'gh', 'pr', 'view'] + ([ref] if ref else []) + (['--repo', repo] if repo else []) \
        + ['--json', 'body']
    try:
        result = run(args, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                     timeout=GH_VIEW_TIMEOUT,
                     cwd=cwd if isinstance(cwd, str) and os.path.isdir(cwd) else None)
        if client and result.returncode == EXIT_NOT_REVOKED:
            return TOKEN_UNREVOKED_REASON
        body = json.loads(result.stdout)['body'] if result.returncode == 0 else None
    except ClientKilled:
        return TOKEN_MAYBE_UNREVOKED_REASON if client else MERGE_FETCH_REASON
    except ClientTimedOut as stopped:
        return TOKEN_UNREVOKED_REASON if client and stopped.returncode == EXIT_NOT_REVOKED \
            else MERGE_FETCH_REASON
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        body = None
    if not isinstance(body, str):
        return MERGE_FETCH_REASON
    return PRODUCTION_REASON if change_section_filled(body) else None


# Agents' own GitHub identity (decision brief 259, option D, part (e)). The marker the operator
# creates once the App russetleaf-agent-push holds Pull requests write and its rulesets apply
# (agent-merge-gate spec, decisions 3 A and 4 B, 2026-12-30), and the environment flag that does
# the same.
APP_MARKER = '.config/russetleaf/agent-app-in-force'
APP_FLAG = 'RL_AGENT_APP_IN_FORCE'
APP_MARKER_NAME = re.compile(r'agent-app-in-force')
# The folder that holds the marker: no rm, mv or find -delete on it, inside it or on a folder
# above it.
APP_MARKER_FOLDER = '.config/russetleaf'
REMOVERS = frozenset({'rm', 'mv', 'unlink', 'rmdir', 'shred'})
CHANGES_FOLDER = frozenset({'cd', 'pushd', 'popd'})
# The gh pr subcommands that write as the signed-in account (open, change, approve, close, mark
# ready, comment, merge): agents run the ones they need with rl-agent-gh, as the App.
PR_WRITES = frozenset({'create', 'edit', 'merge', 'review', 'close', 'ready', 'comment'})
PR_WRITE_TEXT = re.compile(r'(?:^|[^\w./-])(?:\S*/)?gh\s[^;&|\n]*?\bpr\s+'
                           r'(?:create|edit|merge|review|close|ready|comment)(?![\w-])')
# The gh issue subcommands that act on a pull request too (GitHub treats a pull request as an
# issue): closing it, commenting on it, editing it.
ISSUE_WRITES = frozenset({'close', 'comment', 'edit'})
ISSUE_WRITE_TEXT = re.compile(r'(?:^|[^\w./-])(?:\S*/)?gh\s[^;&|\n]*?\bissue\s+(?:close|comment|edit)(?![\w-])')
# `gh api` writes to pull requests, their reviews and merges, and to anything under an issue
# (closing a pull request through the issues API, its comments, its labels), and issue comments
# by ID; matched on the endpoint once percent-decoded; and GraphQL mutations.
PR_WRITE_ENDPOINT = re.compile(
    r'(?:^|/)repos/[^/]+/[^/]+/(?:pulls(?:[/?#]|$)|issues/[^?#\s]+)', re.IGNORECASE)
GH_API_FIELD_FLAGS = ('-f', '-F', '--field', '--raw-field', '--input')
# rl-agent-gh at a command's place, read as gh for the production-change check.
AGENT_GH_AT_COMMAND = re.compile('(' + COMMAND_START + r')(?:[^\s;&|()`]*/)?rl-agent-gh(?=[\s;&|)`]|$)')
# The installed rl-agent-gh, under the home folder, that reads the body of the pull request an
# `rl-agent-gh pr merge` names (decision brief 299, answered A): named by its installed path, not
# found through PATH, so a program of the same name earlier on PATH is not run.
AGENT_GH_CLIENT = '.local/bin/rl-agent-gh'

AGENT_GH_REASON = ("The agents' GitHub App is in force: pull requests are opened, edited, commented "
                   "on and merged with rl-agent-gh (tools/agent_gh.py, installed as "
                   "rl-agent-gh), as the App, never through the operator's own gh sign-in, and "
                   "never approved by an agent (decision brief 259, option D).")
APP_MARKER_REASON = ("The marker that puts the agents' GitHub App in force, and its folder "
                     "~/.config/russetleaf, are created and removed only by the operator.")


def command_segments(command):
    """Return each simple command's words (separators taken out), shell-split where possible."""
    parts = split_segments(command)
    texts = parts[0::2] if parts is not None else [command]
    out = []
    for text in texts:
        try:
            out.append(shlex.split(text, posix=True))
        except ValueError:
            out.append(text.split())
    return out


def expand_word(word, home, cwd):
    """Return a word as an absolute path, with ~, $HOME and ${HOME} expanded and a relative path
    taken from `cwd`; None when it holds another variable or a substitution."""
    for prefix in ('${HOME}', '$HOME', '~'):
        if word == prefix or word.startswith(prefix + '/'):
            word = home + word[len(prefix):]
            break
    if '$' in word or '`' in word:
        return None
    return os.path.normpath(os.path.join(cwd, word))


def removal_targets(words):
    """Return the words a segment removes or moves, or None when it removes nothing: the
    operands after rm, mv, unlink, rmdir or shred (after any wrapper such as sudo), and the
    start folders of a find that deletes (-delete, or -exec/-execdir/-ok with a remover; `.`
    when none is given)."""
    names = [os.path.basename(word) for word in words]
    if 'find' in names:
        start = names.index('find')
        if '-delete' in words[start + 1:] or any(name in REMOVERS for name in names[start + 1:]):
            folders = []
            for word in words[start + 1:]:
                if word.startswith(('-', '(', '!')) or word in ('-H', '-L', '-P'):
                    break
                folders.append(word)
            return folders or ['.']
    start = next((i for i, name in enumerate(names) if name in REMOVERS), None)
    if start is None:
        return None
    return [word for word in words[start + 1:] if not (word.startswith('-') and word != '-')]


def removal_refusal(command, home, cwd):
    """Return APP_MARKER_REASON when rm, mv, unlink, rmdir, shred or a find that deletes names
    the marker's folder, a path inside it or a folder above it, by a plain path, a glob or a word
    that cannot be read (another variable, a substitution). Relative paths are taken from the
    folder that the command's own cd, pushd or popd leave; after a change of folder that cannot
    be read (`cd -`, popd, a variable or a glob), any removal at all is refused."""
    folder = os.path.join(home, APP_MARKER_FOLDER)
    parts = folder.split(os.sep)
    current = cwd
    for words in command_segments(command):
        # A subshell's or group's brackets, attached to its first or last word, are not part of it.
        words = [w for w in (w.lstrip('({') if i == 0 else w for i, w in enumerate(words)) if w]
        if words:
            words[-1] = words[-1].rstrip(')}') or words[-1]
        if words and os.path.basename(words[0]) in CHANGES_FOLDER:
            operands = [w for w in words[1:] if w == '-' or not w.startswith('-')]
            if words[0] == 'popd' or operands[:1] == ['-'] or len(operands) > 1:
                current = None
            elif not operands:
                current = home
            else:
                path = expand_word(operands[0], home, current or '/')
                current = None if current is None or path is None or re.search(r'[*?\[]', path) else path
            continue
        targets = removal_targets(words)
        if targets is None:
            continue
        if current is None:
            return APP_MARKER_REASON
        for word in targets:
            path = expand_word(word, home, current)
            if path is None:
                return APP_MARKER_REASON
            if os.path.commonpath([path, folder]) in (path, folder):
                return APP_MARKER_REASON  # the folder, a path inside it or a folder above it
            if re.search(r'[*?\[]', path):
                pattern = path.split(os.sep)
                depth = min(len(pattern), len(parts))
                # The glob names the folder or a folder above it, or its first parts name the
                # folder (a path inside it).
                if fnmatch.fnmatchcase(os.sep.join(parts[:depth]), os.sep.join(pattern[:depth])):
                    return APP_MARKER_REASON
    return None


def gh_api_write_refusal(command):
    """Return AGENT_GH_REASON when a `gh api` call writes to a pull request, its reviews or
    merge, or a comment (PR_WRITE_ENDPOINT) with a method other than GET (-X/--method, or a
    field or --input, which make gh send POST), or sends a GraphQL mutation; a call whose words
    cannot be read is refused too (fail closed). Each call is read from its own segment only
    (gh_api_call()), so a backslash or a jq string elsewhere on the line does not refuse it, and
    a GET passes, whatever its endpoint (decision brief 299, answered A)."""
    for call in gh_api_calls(command):
        if call is UNREADABLE:
            return AGENT_GH_REASON
        if call['graphql']:
            if re.search(r'mutation', call['segment'], re.IGNORECASE):
                return AGENT_GH_REASON
        elif call['endpoint'] is not None and call['method'] != 'GET' \
                and PR_WRITE_ENDPOINT.search(call['endpoint']):
            return AGENT_GH_REASON
    return None


def app_in_force(environ=None, home=None):
    """Return True when the agents' App is in force for pull requests: the marker file
    ~/.config/russetleaf/agent-app-in-force exists, or RL_AGENT_APP_IN_FORCE=1 is set in the
    hook's environment."""
    environ = os.environ if environ is None else environ
    if environ.get(APP_FLAG) == '1':
        return True
    home = home or environ.get('HOME') or os.path.expanduser('~')
    return os.path.lexists(os.path.join(home, APP_MARKER))


def agent_app_refusal(command, cwd=None, run=run_client, home=None):
    """Return the reason a Bash command is refused while the agents' App is in force, or None:
    a `gh pr` write (PR_WRITES: create, edit, merge, review, close, ready, comment) or a `gh
    issue` close, comment or edit through the operator's sign-in, at a command's place or as
    text in a command that runs code; a `gh api` write to pull requests, reviews, merges or
    anything under an issue, or a GraphQL mutation (gh_api_write_refusal()); the marker named,
    or rm, mv or find -delete on its folder (removal_refusal()); or an `rl-agent-gh pr merge` of a
    production change (merge_refusal(), with rl-agent-gh read as gh, and the body read with the
    installed rl-agent-gh, AGENT_GH_CLIENT, in the hook input's `cwd`). Called only when
    app_in_force() is true. Defense in depth, not a boundary: see the module's docstring."""
    home = os.path.realpath(home or os.path.expanduser('~'))
    cwd = cwd if isinstance(cwd, str) and os.path.isdir(cwd) else os.getcwd()
    if APP_MARKER_NAME.search(command):
        return APP_MARKER_REASON
    reason = removal_refusal(command, home, cwd)
    if reason:
        return reason
    for match in GH_AT_COMMAND.finditer(command):
        kind, _, detail = gh_command(command, match.end())
        if kind == 'merge' or (kind == 'pr' and detail in PR_WRITES) \
                or (kind == 'issue' and detail in ISSUE_WRITES):
            return AGENT_GH_REASON
    unquoted = re.sub(r'[\'"\\]', '', command)
    if (PR_WRITE_TEXT.search(unquoted) or ISSUE_WRITE_TEXT.search(unquoted)) and RUNS_CODE.search(command):
        return AGENT_GH_REASON
    reason = gh_api_write_refusal(command)
    if reason:
        return reason
    as_gh = AGENT_GH_AT_COMMAND.sub(lambda m: m.group(1) + 'gh', command)
    if as_gh != command:
        return merge_refusal(as_gh, cwd, run=run, client=os.path.join(home, AGENT_GH_CLIENT))
    return None


def marker_refusal(tool_input):
    """Return the reason a file tool's call that names the App's marker is refused, or None."""
    for key in ('file_path', 'notebook_path', 'path', 'glob', 'pattern'):
        value = tool_input.get(key)
        if isinstance(value, str) and APP_MARKER_NAME.search(value):
            return APP_MARKER_REASON
    return None


# The installed commands that hold the App's token, their modules and the root-owned gh they run
# (agent push credential spec, item 4; agent-merge-gate spec, decision 4's control (i), the
# operator's answer of 2026-12-30: "The guard hook's refusal of the file tools on
# ~/.local/bin/rl-agent-push extends to the wrapper and the chosen gh path"). Changed only by
# setup-ubuntu.sh, which the operator runs.
INSTALLED_FILES = ('.local/bin/rl-agent-push', '.local/bin/rl-agent-gh',
                   '.local/bin/agent_push_token.py')
INSTALLED_DIRS = ('.local/lib/rl-agent-gh',)
SYSTEM_FILES = ('/usr/bin/gh',)
WRITE_TOOLS = frozenset({'Edit', 'Write', 'MultiEdit', 'NotebookEdit'})
# Commands that change a file or folder they name: these refuse the installed paths, a path
# inside the module folder and any folder above them (moving, removing or copying over a folder
# above replaces what is in it) ...
WRITERS_ABOVE = frozenset({'mv', 'rm', 'rmdir', 'unlink', 'shred', 'cp', 'install', 'ln', 'link',
                           'rsync', 'tar', 'unzip', 'cpio', 'chmod', 'chown', 'chgrp', 'chattr',
                           'setfacl'})
# ... and these the installed paths and a path inside the module folder only.
WRITERS_DIRECT = frozenset({'touch', 'truncate', 'tee', 'dd', 'mkdir', 'curl', 'wget'})
IN_PLACE = frozenset({'sed', 'perl'})  # writers only with -i or --in-place
REDIRECTION = re.compile(r'(?:[0-9]*|&)>>?[|&]?(?P<target>.*)')
# The installed paths as text, for a command that runs code (which could write them in any way).
INSTALLED_TEXT = re.compile(r'\.local/bin/(?:rl-agent-push|rl-agent-gh|agent_push_token)'
                            r'|\.local/lib/rl-agent-gh|/usr/bin/gh(?![\w.-])')
# Names that make a word the hook cannot read (a variable, a substitution) or a write after a
# change of folder it cannot follow suspect.
INSTALLED_NAMES = re.compile(r'rl-agent-|agent_push|\.local/(?:bin|lib)\b|/usr/bin\b|(?:^|/)gh$')
INSTALLED_REASON = ("rl-agent-push, rl-agent-gh, their modules (~/.local/lib/rl-agent-gh) and "
                    "/usr/bin/gh are changed only by setup-ubuntu.sh, which the operator runs.")
# Decision brief 299 (answered A): the reads the docstring allows, which installed_write_refusal()
# lets pass when the whole command is one simple command, or a pipe of them, from this list
# (installed_read()): the readers with any of their options but file's -C (which writes a
# compiled magic file), and the installed commands run with --version or --help alone, each
# optionally after `timeout <duration>`.
INSTALLED_READERS = frozenset({'ls', 'stat', 'cmp', 'sha256sum', 'file'})
INSTALLED_COMMANDS = frozenset({'gh', 'rl-agent-gh', 'rl-agent-push'})
TIMEOUT_DURATION = re.compile(r'\d+(?:\.\d+)?[smhd]?')


def installed_read(command, home=None):
    """Return True if the command is one simple command, or a pipe of them, each a read from the
    fixed list (INSTALLED_READERS, or an installed command named by its name or its installed
    path and given only --version or --help), with no redirection, list, substitution, variable
    or glob (simple_command(), pipe_stages()); fail closed: any other form is not a read here."""
    home = os.path.realpath(home or os.path.expanduser('~'))
    stages = pipe_stages(command)
    if stages is None:
        return False
    installed = {path for path, folder in installed_paths(home) if not folder}
    for stage in stages:
        parsed = simple_command(stage)
        if parsed is None or parsed[1] is not None:
            return False
        words = parsed[0]
        if words[0] == 'timeout' and len(words) > 2 and TIMEOUT_DURATION.fullmatch(words[1]):
            words = words[2:]
        if words[0] in INSTALLED_READERS:
            if words[0] == 'file' and any(w == '--compile' or (w.startswith('-') and not w.startswith('--')
                                                              and 'C' in w) for w in words[1:]):
                return False
            continue
        name = words[0]
        path = expand_word(name, home, '/') if '/' in name else None
        if (name in INSTALLED_COMMANDS or path in installed) and words[1:] in (['--version'], ['--help']):
            continue
        return False
    return True


def installed_paths(home):
    """Return the installed paths as (path, is_folder) pairs, each also with its symbolic links
    resolved."""
    pairs = [(os.path.join(home, name), False) for name in INSTALLED_FILES]
    pairs += [(os.path.join(home, name), True) for name in INSTALLED_DIRS]
    pairs += [(name, False) for name in SYSTEM_FILES]
    resolved = [(os.path.realpath(path), folder) for path, folder in pairs]
    return list(dict.fromkeys(pairs + resolved))


def installed_match(path, home, above):
    """Return True if an absolute path (or glob) is an installed path, lies inside the module
    folder, or, with `above`, is a folder above one of them."""
    globbed = bool(re.search(r'[*?\[]', path))
    candidates = {os.path.normpath(path)}
    if not globbed:
        candidates.add(os.path.realpath(path))
    for target, folder in installed_paths(home):
        parts = target.split(os.sep)
        for candidate in candidates:
            if not globbed:
                if candidate == target or (folder and candidate.startswith(target + os.sep)):
                    return True
                if above and os.path.commonpath([candidate, target]) == candidate:
                    return True
                continue
            pattern = candidate.split(os.sep)
            if len(pattern) == len(parts) or (above and len(pattern) < len(parts)):
                if fnmatch.fnmatchcase(os.sep.join(parts[:len(pattern)]), candidate):
                    return True
            elif folder and len(pattern) > len(parts):
                if fnmatch.fnmatchcase(target, os.sep.join(pattern[:len(parts)])):
                    return True
    return False


def write_operands(words):
    """Return (operands, above) for the words of one simple command: the words a writer names
    (its operands, an attached `--option=` or dd's `of=` value) and whether folders above count;
    plus every redirection's target. (None, False) when it writes nothing."""
    names = [os.path.basename(word) for word in words]
    operands, above, writer = [], False, False
    start = next((i for i, name in enumerate(names) if name in WRITERS_ABOVE | WRITERS_DIRECT
                  or (name in IN_PLACE and any(w.startswith(('-i', '--in-place')) for w in words))),
                 None)
    if start is not None:
        writer, above = True, names[start] in WRITERS_ABOVE
        for word in words[start + 1:]:
            if REDIRECTION.fullmatch(word):
                continue
            if word.startswith('-'):
                if '=' in word:
                    operands.append(word.split('=', 1)[1])
                continue
            operands.append(word.split('=', 1)[1] if re.match(r'of=', word) else word)
    for i, word in enumerate(words):
        match = REDIRECTION.fullmatch(word)
        if match:
            target = match['target'] or (words[i + 1] if i + 1 < len(words) else '')
            if target:
                writer = True
                operands.append(target)
    return (operands, above) if writer else (None, False)


def installed_write_refusal(command, home, cwd):
    """Return INSTALLED_REASON when a Bash command could change an installed path: a command that
    runs code and names one (INSTALLED_TEXT); a writer (WRITERS_ABOVE, WRITERS_DIRECT, sed or perl
    with -i) or a redirection whose operand is one, lies inside the module folder or, for
    WRITERS_ABOVE, is a folder above one, as a plain path or a glob, relative paths taken from the
    folder the command's own cd, pushd or popd leave; or such an operand the hook cannot read (a
    variable, a substitution), or a relative one after a change of folder it cannot follow, in a
    command that names an installed command, its folder or gh (INSTALLED_NAMES). A command that
    is only a read from the fixed list (installed_read()) passes (decision brief 299, answered A)."""
    if installed_read(command, home):
        return None
    if RUNS_CODE.search(command) and INSTALLED_TEXT.search(command):
        return INSTALLED_REASON
    current = cwd
    for words in command_segments(command):
        words = [w for w in (w.lstrip('({') if i == 0 else w for i, w in enumerate(words)) if w]
        if words:
            words[-1] = words[-1].rstrip(')}') or words[-1]
        if words and os.path.basename(words[0]) in CHANGES_FOLDER:
            operands = [w for w in words[1:] if w == '-' or not w.startswith('-')]
            if words[0] == 'popd' or operands[:1] == ['-'] or len(operands) > 1:
                current = None
            elif not operands:
                current = home
            else:
                path = expand_word(operands[0], home, current or '/')
                current = None if current is None or path is None or re.search(r'[*?\[]', path) else path
            continue
        operands, above = write_operands(words)
        for word in operands or ():
            relative = not word.startswith(('/', '~', '$HOME', '${HOME}'))
            path = expand_word(word, home, current or '/')
            if path is None or (current is None and relative):
                if INSTALLED_NAMES.search(command):
                    return INSTALLED_REASON
                continue
            if installed_match(path, home, above):
                return INSTALLED_REASON
    return None


def installed_file_refusal(tool, tool_input, home=None):
    """Return INSTALLED_REASON when Edit, Write, MultiEdit or NotebookEdit names an installed
    path or a path inside the module folder, before or after its symbolic links are resolved."""
    if tool not in WRITE_TOOLS:
        return None
    home = os.path.realpath(home or os.path.expanduser('~'))
    for key in ('file_path', 'notebook_path'):
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            path = os.path.abspath(os.path.expanduser(value))
            if installed_match(path, home, above=False):
                return INSTALLED_REASON
    return None


def decide(event):
    """Return the reason a tool call is refused, or None if it is allowed."""
    tool = event.get('tool_name')
    tool_input = event.get('tool_input') or {}
    if not isinstance(tool_input, dict):
        return "The tool call's input could not be read, so the call is refused."
    if tool == 'Bash':
        command = tool_input.get('command') or ''
        cwd = event.get('cwd')
        cwd = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else os.getcwd()
        home = os.path.realpath(os.path.expanduser('~'))
        return check(command) or installed_write_refusal(command, home, cwd) \
            or (app_in_force() and agent_app_refusal(command, event.get('cwd'))) \
            or merge_refusal(command, event.get('cwd'))
    if tool in FILE_TOOLS:
        return check_file_tool(tool_input, tool=tool) or installed_file_refusal(tool, tool_input) \
            or (app_in_force() and marker_refusal(tool_input)) or None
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
