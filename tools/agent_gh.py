#!/usr/bin/python3 -I
# This program is licensed under the terms of the GNU General Public License v3.0.
"""rl-agent-gh: run one `gh pr`, `gh run` or `gh issue` command as the App russetleaf-agent-push.

Decision brief 259, option D (the operator's answer of 2026-12-30): agents open, edit and merge
pull requests as a GitHub App, never through the operator's own `gh` sign-in, so the operator is
no longer the author of an agent's pull request, can approve it, and GitHub itself can refuse an
agent's merge of a production change (a required check and rulesets, built separately). This
command is the brief's `gh` wrapper for agents, part (d); the guard hook's refusal of the
operator's sign-in for the same commands is part (e) (tools/claude_guard_hook.py, once the App
is in force).

The operator's answers of 2026-12-30 (agent-merge-gate spec): decision 2 A, the operator's own
gh sign-in leaves the agents' session, and gh runs only from the root-owned /usr/bin/gh;
decision 3 A, this App and its keyring item are reused, with no second App; decision 4 B, the App
gains Pull requests: Read and write and Checks: Read-only, and never Checks or Commit statuses
write. Until the operator adds those permissions to the App and accepts them for the
installation (the agent push App setup guide), GitHub refuses the tokens below that name
`pull_requests` or `checks`, and this command fails before running gh.

Modeled on tools/agent_push.py (rl-agent-push), whose code it shares rather than copies: it loads
rl-agent-push's module (agent_push.py beside it in the repository, or the installed
rl-agent-push) and agent_push_token.py from its own folder by path, never through sys.path, and
uses their clone checks, isolated environment, token minting, revocation and log. Usage, inside a
clone of one of the App's five repositories:

  rl-agent-gh pr create --title <title> --body-file <file> [--draft] [--base <b>] [--head <h>]
  rl-agent-gh pr edit <number> [gh pr edit flags]
  rl-agent-gh pr comment <number> --body-file <file>
  rl-agent-gh pr checks <number> [gh pr checks flags]
  rl-agent-gh pr merge <number> --squash [--auto] [--subject <s>] [--body-file <file>]
  rl-agent-gh pr view [<number>] [gh pr view flags]
  rl-agent-gh pr list [gh pr list flags]
  rl-agent-gh run list [gh run list flags]
  rl-agent-gh run view <run-id> [--log-failed] [gh run view flags]
  rl-agent-gh issue list [gh issue list flags]

The first five are the commands the agent-merge-gate spec's Approach (d) names; the reads after
them are decision 10's answer A (2026-12-30): agents' reads, which decision 2's answer A takes
out of the operator's sign-in, run here with read-only tokens minted per call. Any other
command is refused. The organization-level read for tools/plan_to_issues.py's dry run
(organization_projects read) is not covered: that tool calls GitHub itself, not through gh pr,
run or issue, and an organization token is outside this wrapper's per-repository tokens.

It refuses, minting nothing, unless the command is one of those ten; the clone's `origin` is
the SSH address of one of the five repositories and its own Git configuration holds only
rl-agent-push's allowlisted settings (gh runs Git, and the token is in Git's environment, so no
setting may run a program); and no word names another repository (-R/--repo), opens a browser
(-w/--web), groups short flags (`-sd`), or, by command: for `pr create`, fills the body from the
commits (--fill, -f and the like: the pull-request template is the body) or has no --title and
--body-file; for `pr comment`, has no --body-file; for `pr merge`, bypasses the branch rules (--admin), deletes the branch (-d,
--delete-branch: deleting agent branches is left to the operator) or uses another method than a
squash (--merge, --rebase), or names no --squash. Then it:

  1. mints an installation token for that one repository with only the permissions the command
     needs (PERMISSIONS, decisions 4 B and 10 A): Pull requests write for `pr create`,
     `pr edit` and `pr comment`; Pull requests read, Checks read and Commit statuses read for
     `pr checks`; Contents write for `pr merge`, with Pull requests write added only if the
     build's test of a merge with a Contents-only token shows `gh pr merge` needs it; Pull
     requests read for `pr view` and `pr list`; Actions read for `run list` and `run view`;
     Issues read for `issue list`;
  2. runs gh, only at the root-owned path GH_PATH (decision 2 A), never through PATH, with
     GH_TOKEN set only in that child's environment, never on a command line or in a file; the
     environment is rl-agent-push's allowlist (an empty temporary HOME, PATH=/usr/bin:/bin, the
     C.UTF-8 locale, no system Git configuration, no terminal prompt) plus GH_CONFIG_DIR in that
     empty home (so
     no alias, extension or stored sign-in of the operator's is read), GH_HOST=github.com,
     GH_REPO=russetleaf/<repository>, GH_PROMPT_DISABLED, the update notifiers off and NO_COLOR;
     nothing else from the caller passes;
  3. revokes the token (DELETE /installation/token), whatever gh's result;
  4. appends one line to ~/.local/state/russetleaf/agent-gh.log: the time (UTC), the
     repository, the command (such as `pr merge` or `run view`), its first operand and the result, never the
     token.

GitHub, "Permissions required for GitHub Apps"
(https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps), read
2026-12-30: under "Repository permissions for 'Pull requests'", "`POST /repos/{owner}/{repo}/pulls`
| write", "`PATCH /repos/{owner}/{repo}/pulls/{pull_number}` | write" and
"`GET /repos/{owner}/{repo}/pulls` | read"; under "Repository permissions for 'Contents'",
"`PUT /repos/{owner}/{repo}/pulls/{pull_number}/merge` | write". The GitHub CLI manual
(https://cli.github.com/manual/gh_help_environment), read 2026-12-30: GH_TOKEN, "an
authentication token that will be used when a command targets `github.com`, a subdomain of
`ghe.com`" and "takes precedence over previously stored credentials"; GH_REPO, "specify the
GitHub repository in the `[HOST/]OWNER/REPO` format for commands that otherwise operate on a
local repository."; GH_CONFIG_DIR, "the directory where gh will store configuration files.";
GH_PROMPT_DISABLED, "set to any value to disable interactive prompting in the terminal."

gh runs only from /usr/bin/gh, installed root-owned by setup-ubuntu.sh from GitHub's package
repository, which an agent cannot write (decision 2 A, decision 4's control (i)): a gh under the
home folder (mise's) is never run, so no binary an agent could replace sees the token. If
/usr/bin/gh is missing, or is not owned by root, or is writable by its group or others, the
command is refused before a token is minted. The risk register's row and the threat model's
rows for this are recorded in the documents pull request of the spec's Approach (f).

SIGTERM and SIGHUP revoke the token before the command exits: rl-agent-push's
terminate_on_signals() and with_token() stop gh (subprocess.run kills its child on the
exception) and run the same revocation as any other end, with the signals deferred while the
token is minted or revoked. SIGKILL cannot be caught: the token then stays valid until it
expires, at most an hour.

A copied or re-created wrapper cannot be caught by the guard hook (tools/claude_guard_hook.py),
which reads only the command's text: a copy of this file, or any program that mints the App's
token or runs gh with the operator's stored sign-in under another name, passes it, and no
attempt is made to detect one. This, like the hook's other residual routes, is why the
operator's own gh sign-in leaves the agents' reach (decision 2 A: it moves to a second
workstation account), so a copy holds only what the App's per-call tokens allow.

Exit codes: gh's own exit code once it ran and the token was revoked; 1 the token could not be
minted, or a signal stopped the run; 2 refused before anything was sent; 3 a token was minted
but could not be revoked, whatever gh's result (it stays valid until it expires, at most an
hour: the agent reports it to the operator); 64 usage.
"""
import datetime
import importlib.machinery
import importlib.util
import os
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))


def load_module(name, candidates):
    """Load a module from the first of `candidates` (file names in this file's own folder) that
    exists, by path, never through sys.path."""
    if name in sys.modules:
        return sys.modules[name]
    for candidate in candidates:
        path = os.path.join(HERE, candidate)
        if os.path.isfile(path):
            loader = importlib.machinery.SourceFileLoader(name, path)
            spec = importlib.util.spec_from_loader(name, loader)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            loader.exec_module(module)
            return module
    raise ImportError(f"{name} is not beside {os.path.basename(__file__)} ({', '.join(candidates)})")


apt = load_module("agent_push_token", ("agent_push_token.py",))
ap = load_module("agent_push", ("agent_push.py", "rl-agent-push"))

OWNER = ap.OWNER
# The permissions each command's token asks for, and nothing else: the five commands of the
# agent-merge-gate spec's Approach (d), as the operator answered decision 4 (B, 2026-12-30), and
# the reads of decision 10 (A, 2026-12-30), each read-only. The merge token holds Contents write
# only; Pull requests write is added to it only if the build's test shows `gh pr merge` needs
# it. Never Checks or Commit statuses write.
PERMISSIONS = {
    "pr create": {"pull_requests": "write"},
    "pr edit": {"pull_requests": "write"},
    "pr comment": {"pull_requests": "write"},
    "pr checks": {"pull_requests": "read", "checks": "read", "statuses": "read"},
    "pr merge": {"contents": "write"},
    "pr view": {"pull_requests": "read"},
    "pr list": {"pull_requests": "read"},
    "run list": {"actions": "read"},
    "run view": {"actions": "read"},
    "issue list": {"issues": "read"},
}
# gh only at the root-owned path setup-ubuntu.sh installs from GitHub's package repository,
# never found through PATH and never under the home folder (decision 2 A).
GH_PATH = "/usr/bin/gh"
GH_TIMEOUT = 300  # seconds
# Words refused in every command, and the prefixes of their attached forms.
REFUSED_ALWAYS = {"-R", "--repo", "-w", "--web"}
REFUSED_PREFIXES = ("--repo=", "--web=")
REFUSED_BY_COMMAND = {
    "pr create": {"-f", "--fill", "--fill-first", "--fill-verbose"},
    "pr merge": {"--admin", "-d", "--delete-branch", "-m", "--merge", "-r", "--rebase"},
}
REQUIRED_BY_COMMAND = {
    "pr create": ({"-t", "--title"}, {"-F", "--body-file"}),
    "pr comment": ({"-F", "--body-file"},),
    "pr merge": ({"-s", "--squash"},),
}

EXIT_FAILED, EXIT_REFUSED, EXIT_NOT_REVOKED, EXIT_USAGE = 1, 2, 3, 64
USAGE = ("Usage: rl-agent-gh pr create --title <title> --body-file <file> [flags]\n"
         "       rl-agent-gh pr edit <number> [flags]\n"
         "       rl-agent-gh pr comment <number> --body-file <file>\n"
         "       rl-agent-gh pr checks <number> [flags]\n"
         "       rl-agent-gh pr merge <number> --squash [flags]\n"
         "       rl-agent-gh pr view [<number>] [flags]\n"
         "       rl-agent-gh pr list [flags]\n"
         "       rl-agent-gh run list [flags]\n"
         "       rl-agent-gh run view <run-id> [--log-failed] [flags]\n"
         "       rl-agent-gh issue list [flags]")


class Refused(Exception):
    """The command is refused before anything is sent."""


def check_args(args):
    """Check a command's words; return its command, such as `pr merge`. Raises Refused."""
    command = " ".join(args[:2])
    if len(args) < 2 or command not in PERMISSIONS:
        raise Refused("only " + ", ".join(f"`{name}`" for name in PERMISSIONS) + " are run")
    subcommand, words = command, args[2:]
    flags = set()
    for word in words:
        name = word.split("=", 1)[0] if word.startswith("--") else word
        if name in REFUSED_ALWAYS or word.startswith(REFUSED_PREFIXES) \
                or (word.startswith("-R") and not word.startswith("--")):
            raise Refused(f"{word!r}: the repository is the clone's own, and no browser is opened")
        if len(word) > 2 and word[0] == "-" and word[1] != "-":
            raise Refused(f"{word!r}: give each short flag and its value as separate words")
        if name in REFUSED_BY_COMMAND.get(subcommand, ()):
            raise Refused(f"{word!r} is not used with `{subcommand}`")
        flags.add(name)
    for required in REQUIRED_BY_COMMAND.get(subcommand, ()):
        if not flags & required:
            raise Refused(f"`{subcommand}` needs {' or '.join(sorted(required))}")
    return subcommand


def find_gh(path=None):
    """Return the real path of gh at GH_PATH if it is a root-owned executable file that neither
    its group nor others can write, or raise Refused."""
    path = path or GH_PATH
    real = os.path.realpath(path)
    try:
        info = os.stat(real)
    except OSError:
        raise Refused(f"gh is not installed at {path}") from None
    if not stat.S_ISREG(info.st_mode) or not os.access(real, os.X_OK):
        raise Refused(f"gh is not installed at {path}")
    if info.st_uid != 0 or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise Refused(f"{real} is not owned by root, or its group or others can write it")
    return real


def gh_env(home, repository, token):
    """Return gh's environment: rl-agent-push's allowlist, gh's own settings in the empty home,
    and the token, only here."""
    env = ap.isolated_env(home)
    env.update({"GH_CONFIG_DIR": os.path.join(home, "gh"), "GH_HOST": ap.PUSH_HOST,
                "GH_REPO": f"{OWNER}/{repository}", "GH_PROMPT_DISABLED": "1",
                "GH_NO_UPDATE_NOTIFIER": "1", "GH_NO_EXTENSION_UPDATE_NOTIFIER": "1",
                "GH_SPINNER_DISABLED": "1", "NO_COLOR": "1", "GH_TOKEN": token})
    return env


def preflight(home, run=subprocess.run):
    """Check the clone as rl-agent-push does (origin, allowlisted settings); return the
    repository. Raises Refused."""
    env = ap.isolated_env(home)
    try:
        repository = ap.origin_repository(env, run)
        names = ap.git(["config", "--list", "--name-only", "-z"], env, run).split("\0")
    except ap.Refused as error:
        raise Refused(str(error)) from None
    other = sorted({name for name in names if name and not ap.ALLOWED_SETTING.fullmatch(name.lower())})
    if other:
        raise Refused("the clone's Git configuration has settings outside the allowlist: "
                      + ", ".join(other))
    return repository


def run_gh(gh, args, home, repository, token, run=subprocess.run):
    """Run gh with the token in its environment only; return (code, stdout, stderr, result)."""
    try:
        result = run([gh, *args], env=gh_env(home, repository, token), stdin=subprocess.DEVNULL,
                     capture_output=True, text=True, timeout=GH_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return 124, "", "", "failed: gh timed out"
    except OSError as error:
        return 127, "", "", f"failed: gh did not run ({type(error).__name__})"
    out, err = ap.scrub(result.stdout or "", token), ap.scrub(result.stderr or "", token)
    return result.returncode, out, err, "done" if result.returncode == 0 else \
        f"failed: gh exit {result.returncode}"


def gh_with_token(gh, args, subcommand, home, repository, token_api, run):
    """Mint a token with the command's permissions, run gh, and revoke it, through
    rl-agent-push's with_token() (a SIGTERM or SIGHUP included); return
    (code, stdout, stderr, result, revoked)."""
    def mint():
        app_id, installation_id = token_api.read_app_ids()
        return token_api.mint(app_id, installation_id, repository,
                              permissions=PERMISSIONS[subcommand])

    def use(token):
        code, out, err, result = run_gh(gh, args, home, repository, token.value, run)
        return (code, out, err), result

    payload, result, revoked, error = ap.with_token(mint, use, token_api.revoke,
                                                    "failed: gh did not run")
    code, out, err = payload if payload is not None else (EXIT_FAILED, "", "")
    if error is not None:
        err = (err + "\n" if err else "") + f"rl-agent-gh: {error}"
    return code, out, err, result, revoked


def first_operand(args):
    """Return the first word after the subcommand that is not a flag, for the log, or '-'."""
    return next((word for word in args[2:] if not word.startswith("-")), "-")


def main(argv=None, run=subprocess.run, token_api=None, environ=None, gh=None):
    """Run rl-agent-gh; return the exit code."""
    environ = os.environ if environ is None else environ
    argv = sys.argv if argv is None else argv
    token_api = apt if token_api is None else token_api
    args = argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr)
        return EXIT_USAGE
    user_home = environ.get("HOME") or os.path.expanduser("~")
    log_path = os.path.join(user_home, ".local", "state", "russetleaf", "agent-gh.log")
    try:
        subcommand = check_args(args)
        gh = gh or find_gh()
    except Refused as error:
        print(f"rl-agent-gh: refused: {error}", file=sys.stderr)
        return EXIT_REFUSED
    try:
        with ap.terminate_on_signals():
            return run_command(args, subcommand, gh, log_path, run, token_api)
    except ap.Terminated as stop:
        print(f"rl-agent-gh: {stop}", file=sys.stderr)
        return EXIT_FAILED


def run_command(args, subcommand, gh, log_path, run, token_api):
    """Check the clone, run gh with a token, and log it; return the exit code."""
    with tempfile.TemporaryDirectory(prefix="rl-agent-gh-") as home:
        try:
            repository = preflight(home, run)
        except Refused as error:
            print(f"rl-agent-gh: refused: {error}", file=sys.stderr)
            return EXIT_REFUSED
        code, out, err, result, revoked = EXIT_FAILED, "", "", "failed: not run", True
        try:
            code, out, err, result, revoked = gh_with_token(gh, args, subcommand, home, repository,
                                                            token_api, run)
        finally:
            ap.append_log(log_path, repository, subcommand, first_operand(args), result,
                          now=datetime.datetime.now(datetime.timezone.utc))
    if out:
        sys.stdout.write(out if out.endswith("\n") else out + "\n")
    if err:
        print(err.rstrip(), file=sys.stderr)
    if not revoked:
        print("rl-agent-gh: the token was NOT revoked: it stays valid until it expires (at most "
              "an hour). Report this to the operator.", file=sys.stderr)
        return EXIT_NOT_REVOKED
    return code


if __name__ == "__main__":
    sys.exit(main())
