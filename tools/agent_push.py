#!/usr/bin/python3 -I
# This program is licensed under the terms of the GNU General Public License v3.0.
"""rl-agent-push: push the current clone's HEAD to an agent/ branch with the App russetleaf-agent-push.

The background agents' one route for pushing while the operator's SSH connection is closed
(the agent push credential spec, option C; the operator's answers of 2026-12-29: decisions 1,
2, 4 and 5 A). Every other push, and every pull, goes over SSH with the security keys. The
enforcing control is on GitHub's side: the App's permissions (Contents write and Metadata on
five repositories, decision 2) and the rulesets that hold it to `agent/` branches (decision 3);
this command's checks and the guard hook are a second, workstation-side layer.

Installed by scripts/workstation/setup-ubuntu.sh, with agent_push_token.py beside it, to
~/.local/libexec/russetleaf/ (mode 0555), outside every clone, and linked from
~/.local/bin/rl-agent-push. Run inside a clone of one of the five repositories:

  rl-agent-push agent/<name>

It refuses, sending nothing, unless the branch is `agent/<name>` (lower-case letters, digits,
dots, underscores and hyphens, in parts joined by `/`), the clone's `origin` is the SSH address
of one of the five repositories, every setting in the clone's own configuration (local and
worktree; the global and system files are not read) is on a short allowlist, and no tracked file
has uncommitted changes. The allowlist (ALLOWED_SETTING) holds only the keys the operator's five
clones have (checked 2026-12-29: four `core` keys, `remote.origin.url` and `.fetch`, and
`branch.<name>.remote` and `.merge`) and the signing and identity keys a clone may set
(`user.name`, `user.email`, `user.signingkey`, `commit.gpgsign`, `gpg.format`,
`extensions.worktreeconfig`). Any other setting, known or not, is refused, so no setting in the
clone can rewrite the push address, add a header or a proxy, or run a program. Then it:

  1. mints an installation token for that one repository with Contents write only
     (agent_push_token.py: the App's key from the GNOME keyring, a JWT, then
     POST /app/installations/{id}/access_tokens);
  2. runs `git push --no-verify --no-recurse-submodules <address> HEAD:refs/heads/agent/<name>`
     to https://x-access-token@github.com/russetleaf/<repo>.git, without a force: the token
     reaches Git only through the environment, as the password that Git asks GIT_ASKPASS for,
     and GIT_ASKPASS is this same installed file, which in that mode prints the token from the
     variable RL_AGENT_PUSH_TOKEN to Git and nothing else; Git runs with an empty temporary
     HOME and GIT_CONFIG_NOSYSTEM=1, so no global or system setting (the HTTPS-to-SSH rewrite,
     a credential helper, a hooks folder) applies, and with --no-verify, so no pre-push hook
     runs with the token in its environment;
  3. revokes the token (DELETE /installation/token), whatever the push's result;
  4. appends one line to ~/.local/state/russetleaf/agent-push.log, for decision 6's daily
     check: the time (UTC), the repository, the branch, the commit and the result. Never the
     token.

GitHub, "Authenticating as a GitHub App installation"
(https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation):
"You can also use an installation access token to authenticate for HTTP-based Git access." and
"You can then use the installation access token as the HTTP password." Git, "gitcredentials"
(https://git-scm.com/docs/gitcredentials): "If the GIT_ASKPASS environment variable is set,
the program specified by the variable is invoked."

The App's client ID and installation ID, which are not secret, are read from
~/.config/russetleaf/agent-push.json ({"client_id": "...", "installation_id": "..."}), which
the setup guide writes.

Exit codes: 0 pushed; 1 the push or the token failed; 2 refused before anything was sent;
3 pushed, but the token could not be revoked (it stays valid until it expires, at most an hour:
the agent reports it, and the log line shows it to the daily check); 64 usage.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)  # agent_push_token.py, installed beside this file

import agent_push_token as apt  # noqa: E402

TOKEN_VARIABLE = "RL_AGENT_PUSH_TOKEN"
ASKPASS_VARIABLE = "RL_AGENT_PUSH_ASKPASS"
USERNAME = "x-access-token"
PUSH_HOST = "github.com"
OWNER = "russetleaf"
BRANCH = re.compile(r"agent(?:/[a-z0-9][a-z0-9._-]*)+")
ORIGIN = re.compile(r"git@github\.com:russetleaf/(?P<repo>[a-z0-9-]+?)(?:\.git)?")
# The only settings the clone's own configuration may hold (an allowlist, matched on the
# lower-cased name): anything else is refused before a token is minted.
ALLOWED_SETTING = re.compile(
    r"core\.(?:repositoryformatversion|filemode|bare|logallrefupdates)"
    r"|remote\.origin\.(?:url|fetch)|branch\..+\.(?:remote|merge)"
    r"|user\.(?:name|email|signingkey)|commit\.gpgsign|gpg\.format|extensions\.worktreeconfig",
    re.DOTALL)
PUSH_TIMEOUT = 600  # seconds
GIT_TIMEOUT = 60    # seconds

EXIT_PUSHED, EXIT_FAILED, EXIT_REFUSED, EXIT_NOT_REVOKED, EXIT_USAGE = 0, 1, 2, 3, 64
NOT_REVOKED = "pushed; revoke failed"


class Refused(Exception):
    """The push is refused before anything is sent."""


def push_address(repository):
    """Return the HTTPS address a token push goes to: the user name only, never the token."""
    return f"https://{USERNAME}@{PUSH_HOST}/{OWNER}/{repository}.git"


def askpass(argv, environ):
    """GIT_ASKPASS mode: answer Git's prompt for this command's push; return the exit code."""
    prompt = argv[1] if len(argv) == 2 else ""
    token = environ.get(TOKEN_VARIABLE, "")
    expected = f"'https://{USERNAME}@{PUSH_HOST}'"  # Git's prompt: protocol, user and host
    if not token or expected not in prompt:
        return 1
    if prompt.startswith("Username"):
        sys.stdout.write(USERNAME + "\n")
        return 0
    if prompt.startswith("Password"):
        sys.stdout.write(token + "\n")
        return 0
    return 1


def check_branch(branch):
    """Refuse a branch that is not agent/<name>, or that Git would not take as a branch name."""
    if not BRANCH.fullmatch(branch or "") or ".." in branch or branch.endswith((".", ".lock")) \
            or "/." in branch:
        raise Refused(f"{branch!r} is not a branch under agent/ (agent/<name>, lower case)")


def git(args, env=None, run=subprocess.run, timeout=GIT_TIMEOUT):
    """Run one Git command in the current folder; return its standard output, stripped."""
    result = run(["git", *args], env=env, stdin=subprocess.DEVNULL, capture_output=True,
                 text=True, timeout=timeout, check=False)
    if result.returncode != 0:
        raise Refused(f"git {args[0]} failed (exit {result.returncode})")
    return result.stdout.strip()


def isolated_env(home, token=None, environ=None):
    """Return Git's environment: no GIT_* variables from outside, an empty HOME, no system file."""
    environ = os.environ if environ is None else environ
    env = {name: value for name, value in environ.items()
           if not name.startswith("GIT_") and name not in (TOKEN_VARIABLE, ASKPASS_VARIABLE,
                                                             "SSH_ASKPASS", "XDG_CONFIG_HOME")}
    env.update({"HOME": home, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
                "LC_ALL": "C"})
    if token is not None:
        env.update({"GIT_ASKPASS": os.path.join(HERE, os.path.basename(__file__)),
                    ASKPASS_VARIABLE: "1", TOKEN_VARIABLE: token})
    return env


def preflight(branch, home, run=subprocess.run):
    """Check the branch and the clone; return (repository, commit). Raises Refused."""
    check_branch(branch)
    env = isolated_env(home)
    origin = git(["config", "--get", "remote.origin.url"], env, run)
    match = ORIGIN.fullmatch(origin)
    if not match or match["repo"] not in apt.REPOSITORIES:
        raise Refused("origin is not the SSH address of one of the App's five repositories")
    names = git(["config", "--list", "--name-only", "-z"], env, run).split("\0")
    other = sorted({name for name in names if name and not ALLOWED_SETTING.fullmatch(name.lower())})
    if other:
        raise Refused("the clone's Git configuration has settings outside the allowlist: "
                      + ", ".join(other))
    if git(["status", "--porcelain", "--untracked-files=no"], env, run):
        raise Refused("tracked files have uncommitted changes")
    return match["repo"], git(["rev-parse", "--verify", "HEAD^{commit}"], env, run)


def load_config(path):
    """Return (client ID, installation ID) from the configuration file."""
    try:
        with open(path, encoding="utf-8") as handle:
            config = json.load(handle)
        return str(config["client_id"]), str(config["installation_id"])
    except (OSError, ValueError, KeyError, TypeError):
        raise Refused(f"cannot read the client ID and installation ID from {path}") from None


def scrub(text, token):
    """Return text with the token masked, should Git ever repeat it."""
    return text.replace(token, "***") if token else text


def append_log(path, repository, branch, commit, result, now=None):
    """Append one line to the push log (mode 600, folder 700): never the token."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fields = [now.strftime("%Y-%m-%dT%H:%M:%SZ"), repository, branch, commit, result]
    line = "\t".join(" ".join(str(field).split()) for field in fields)  # one line, tab-separated
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def push(branch, home, repository, token, run=subprocess.run):
    """Push HEAD to agent/<name> with the token in the environment only; return (code, output)."""
    args = ["git", "push", "--no-verify", "--no-recurse-submodules", push_address(repository),
            f"HEAD:refs/heads/{branch}"]
    try:
        result = run(args, env=isolated_env(home, token), stdin=subprocess.DEVNULL,
                     capture_output=True, text=True, timeout=PUSH_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return 124, "git push timed out"
    return result.returncode, scrub((result.stdout or "") + (result.stderr or ""), token)


def main(argv=None, run=subprocess.run, token_context=apt.installation_token, environ=None):
    """Run rl-agent-push; return the exit code."""
    environ = os.environ if environ is None else environ
    argv = sys.argv if argv is None else argv
    if environ.get(ASKPASS_VARIABLE) == "1":
        return askpass(argv, environ)
    if len(argv) != 2 or argv[1].startswith("-"):
        print("Usage: rl-agent-push agent/<name>", file=sys.stderr)
        return EXIT_USAGE
    branch = argv[1]
    user_home = environ.get("HOME") or os.path.expanduser("~")
    config_path = os.path.join(user_home, ".config", "russetleaf", "agent-push.json")
    log_path = os.path.join(user_home, ".local", "state", "russetleaf", "agent-push.log")
    with tempfile.TemporaryDirectory(prefix="rl-agent-push-") as home:
        try:
            repository, commit = preflight(branch, home, run)
            client_id, installation_id = load_config(config_path)
        except Refused as error:
            print(f"rl-agent-push: refused: {error}", file=sys.stderr)
            return EXIT_REFUSED
        code, output, result = EXIT_FAILED, "", "failed: no token"
        try:
            with token_context(client_id, installation_id, repository) as token:
                code, output = push(branch, home, repository, token.value, run)
                result = "pushed" if code == 0 else f"failed: git push exit {code}"
        except apt.TokenError as error:
            print(f"rl-agent-push: {error}", file=sys.stderr)
            if code == 0:
                result = NOT_REVOKED
            elif not output:
                result = f"failed: {error}"
        finally:
            append_log(log_path, repository, branch, commit, result)
    if output:
        print(output.rstrip(), file=sys.stderr)
    print(f"rl-agent-push: {repository} {branch} {commit[:12]}: {result}")
    if result == NOT_REVOKED:
        print("rl-agent-push: the push succeeded, but the token was NOT revoked: it stays valid "
              "until it expires (at most an hour). Report this to the operator.", file=sys.stderr)
        return EXIT_NOT_REVOKED
    return EXIT_PUSHED if result == "pushed" else EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main())
