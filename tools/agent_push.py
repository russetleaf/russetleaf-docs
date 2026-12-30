#!/usr/bin/python3 -I
# This program is licensed under the terms of the GNU General Public License v3.0.
"""rl-agent-push: push the checked-out agent/ branch with the GitHub App russetleaf-agent-push.

The background agents' one route for pushing while the operator's SSH connection is closed
(the agent push credential spec, option C; the operator's answers of 2026-12-29: decisions 1,
2, 4 and 5 A). Every other push, and every pull, goes over SSH with the security keys. The
enforcing control is on GitHub's side: the App's permissions (Contents write and Metadata on
six repositories, decision 2 and the merge gate's decision 9 A) and the rulesets that hold it to `agent/` branches (decision 3);
this command's checks and the guard hook are a second, workstation-side layer.

Installed by scripts/workstation/setup-ubuntu.sh to ~/.local/bin/rl-agent-push (mode 0555),
outside every clone, with agent_push_token.py beside it (mode 0444), which it loads from its own
folder by path. Run inside a clone of one of the six repositories, on the branch to push:

  rl-agent-push agent/<name>
  rl-agent-push main          (in russetleaf-agent-state only)
  rl-agent-push --check       (the setup guide's check: mints a token for the clone's
                               repository and revokes it at once; pushes nothing)

It refuses, sending nothing, unless the branch is `agent/<name>` (lower-case letters, digits,
dots, underscores and hyphens, in parts joined by `/`), or `main` in russetleaf-agent-state (the
step 1.2 spec's decision 1, answered A: a direct push to main there, held by its ruleset), the
checked-out commit is that branch's
(HEAD and refs/heads/agent/<name> are the same commit), the clone's `origin` is the SSH address
of one of the six repositories, every setting in the clone's own configuration (local and
worktree; the global and system files are not read) is on a short allowlist, and no tracked file
has uncommitted changes. The allowlist (ALLOWED_SETTING) holds only the keys the operator's five
clones have (checked 2026-12-29: four `core` keys, `remote.origin.url` and `.fetch`, and
`branch.<name>.remote` and `.merge`) and the signing and identity keys a clone may set
(`user.name`, `user.email`, `user.signingkey`, `commit.gpgsign`, `gpg.format`,
`extensions.worktreeconfig`). Any other setting, known or not, is refused, so no setting in the
clone can rewrite the push address, add a header or a proxy, or run a program. Then it:

  1. reads the App ID and the installation ID from the keyring item's attributes and mints an
     installation token for that one repository with Contents write only (agent_push_token.py);
  2. runs `git push --no-verify --no-recurse-submodules <address> <commit>:refs/heads/agent/<name>`
     to https://x-access-token@github.com/russetleaf/<repo>.git, without a force, with the commit
     read in the checks; the token reaches Git only through the environment, as the password Git
     asks GIT_ASKPASS for, and GIT_ASKPASS is this same installed file, which in that mode prints
     the token from the variable RL_AGENT_PUSH_TOKEN to Git and nothing else (the spec's
     decision 9, answered A on 2026-12-29); Git is
     /usr/bin/git, never found through PATH, and every Git command runs in an environment built
     from an allowlist: the empty temporary HOME, PATH=/usr/bin:/bin, LANG and LC_ALL=C.UTF-8,
     GIT_CONFIG_NOSYSTEM=1, GIT_TERMINAL_PROMPT=0 and, in the push, the askpass variables;
     nothing else from the caller passes (no GIT_*, proxy or certificate variable, no LD_PRELOAD
     or LD_LIBRARY_PATH), so no global or system setting (the HTTPS-to-SSH rewrite, a credential
     helper, a hooks folder) and nothing in the environment can send the push or the token
     elsewhere or load other code into Git; and with --no-verify, so no pre-push hook runs with
     the token in its environment;
  3. revokes the token (DELETE /installation/token), whatever the push's result;
  4. appends one line to ~/.local/state/russetleaf/agent-push.log, for decision 6's daily
     check: the time (UTC), the repository, the branch, the commit and the result, never the
     token; a result ending "revoke failed" means the token stays valid until it expires.

GitHub, "Authenticating as a GitHub App installation"
(https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation):
"You can also use an installation access token to authenticate for HTTP-based Git access." and
"You can then use the installation access token as the HTTP password." Git, "gitcredentials"
(https://git-scm.com/docs/gitcredentials): "If the GIT_ASKPASS environment variable is set,
the program specified by the variable is invoked."

Exit codes: 0 pushed; 1 the push or the token failed, and no token is left valid; 2 refused
before anything was sent; 3 a token was minted but could not be revoked, whatever the push's
result (it stays valid until it expires, at most an hour: the agent reports it to the operator,
and the log line shows it to the daily check); 64 usage.

SIGTERM and SIGHUP (a stopped agent, a closed terminal) do not leave a token valid: while the
command runs, either signal raises Terminated, which stops Git (subprocess.run kills its child on
an exception) and goes through the same revocation as any other end; the two signals are blocked
while a token is minted and while it is revoked, so neither can cut those calls short, and one
that arrives then is handled right after (`terminate_on_signals()`, `block_signals()`). The run
ends with exit 1 (or 3 if the revocation failed) and the log line says "terminated by signal".
SIGKILL cannot be caught: the token then stays valid until it expires, at most an hour.
"""
import contextlib
import datetime
import importlib.util
import os
import re
import signal
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))


def load_token_module():
    """Load agent_push_token.py from this file's own folder by path, never through sys.path."""
    spec = importlib.util.spec_from_file_location("agent_push_token",
                                                  os.path.join(HERE, "agent_push_token.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("agent_push_token", module)
    spec.loader.exec_module(module)
    return sys.modules["agent_push_token"]


apt = sys.modules.get("agent_push_token") or load_token_module()

TOKEN_VARIABLE = "RL_AGENT_PUSH_TOKEN"
ASKPASS_VARIABLE = "RL_AGENT_PUSH_ASKPASS"
USERNAME = "x-access-token"
PUSH_HOST = "github.com"
OWNER = "russetleaf"
BRANCH = re.compile(r"agent(?:/[a-z0-9][a-z0-9._-]*)+")
# main is pushed directly only in this repository (the step 1.2 spec's decision 1, answered A:
# a direct push to main there, protected by its ruleset; agent push credential decision 3).
MAIN_REPOSITORY = "russetleaf-agent-state"
# Git by its absolute path, never found through PATH, and the fixed PATH its children get.
GIT = "/usr/bin/git"
SAFE_PATH = "/usr/bin:/bin"
ORIGIN = re.compile(r"git@github\.com:russetleaf/(?P<repo>[a-z0-9-]+?)(?:\.git)?")
COMMIT = re.compile(r"[0-9a-f]{40}")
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
REVOKE_FAILED = "revoke failed"
TERMINATING_SIGNALS = (signal.SIGTERM, signal.SIGHUP)


class Terminated(BaseException):
    """SIGTERM or SIGHUP arrived: the run stops, and a minted token is revoked on the way out.
    A BaseException, so no `except Exception` or TokenError handler swallows it."""

    def __init__(self, signum):
        super().__init__(f"terminated by signal {signum}")
        self.signum = signum


_SIGNALS = {"deferring": 0, "pending": []}


def raise_terminated(signum, frame):
    """The handler of TERMINATING_SIGNALS: raise Terminated, or, while a token is being minted
    or revoked (deferred_signals()), only record the signal, so the call is not cut short."""
    del frame
    if _SIGNALS["deferring"]:
        _SIGNALS["pending"].append(signum)
        return
    raise Terminated(signum)


@contextlib.contextmanager
def terminate_on_signals():
    """While the block runs, SIGTERM and SIGHUP raise Terminated; the earlier handlers come back
    afterwards."""
    _SIGNALS["pending"].clear()
    previous = {signum: signal.signal(signum, raise_terminated) for signum in TERMINATING_SIGNALS}
    try:
        yield
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


@contextlib.contextmanager
def deferred_signals():
    """While the block runs, SIGTERM and SIGHUP are recorded (pending_signal()) instead of
    raising."""
    _SIGNALS["deferring"] += 1
    try:
        yield
    finally:
        _SIGNALS["deferring"] -= 1


def pending_signal():
    """Return the first signal recorded while deferred, or None."""
    return _SIGNALS["pending"][0] if _SIGNALS["pending"] else None


def terminated_result(signum):
    """Return the log's result for a run stopped by a signal."""
    return f"failed: terminated by signal {signum}"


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


def check_branch(branch, repository=None):
    """Refuse a branch that is not agent/<name> (or main in russetleaf-agent-state), or that
    Git would not take as a branch name. Without a repository, main passes the first check and
    is checked again once the repository is known."""
    if branch == "main" and repository in (None, MAIN_REPOSITORY):
        return
    if not BRANCH.fullmatch(branch or "") or ".." in branch or branch.endswith((".", ".lock")) \
            or "/." in branch:
        raise Refused(f"{branch!r} is not a branch under agent/ (agent/<name>, lower case; main "
                      f"only in {MAIN_REPOSITORY})")


def git(args, env=None, run=subprocess.run, timeout=GIT_TIMEOUT):
    """Run one Git command, /usr/bin/git, in the current folder; return its standard output."""
    result = run([GIT, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True,
                 text=True, timeout=timeout, check=False)
    if result.returncode != 0:
        raise Refused(f"git {args[0]} {args[1] if len(args) > 1 else ''} failed (exit {result.returncode})")
    return result.stdout.strip()


def isolated_env(home, token=None, environ=None):
    """Return Git's environment, built from an allowlist: the empty temporary HOME, PATH
    /usr/bin:/bin, the C.UTF-8 locale, no system file and no terminal prompt, and in the push
    only the askpass variables. Nothing else from the caller's environment passes: no GIT_*,
    proxy or certificate variable, and no LD_PRELOAD or LD_LIBRARY_PATH."""
    del environ  # nothing is taken from the caller's environment
    env = {"HOME": home, "PATH": SAFE_PATH, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
    if token is not None:
        env.update({"GIT_ASKPASS": os.path.join(HERE, os.path.basename(__file__)),
                    ASKPASS_VARIABLE: "1", TOKEN_VARIABLE: token})
    return env


def origin_repository(env, run=subprocess.run):
    """Return the repository whose SSH address the clone's origin is, one of the six."""
    origin = git(["config", "--get", "remote.origin.url"], env, run)
    match = ORIGIN.fullmatch(origin)
    if not match or match["repo"] not in apt.REPOSITORIES:
        raise Refused("origin is not the SSH address of one of the App's six repositories")
    return match["repo"]


def preflight(branch, home, run=subprocess.run):
    """Check the branch and the clone; return (repository, commit). Raises Refused."""
    check_branch(branch)
    env = isolated_env(home)
    repository = origin_repository(env, run)
    check_branch(branch, repository)
    match = {"repo": repository}
    names = git(["config", "--list", "--name-only", "-z"], env, run).split("\0")
    other = sorted({name for name in names if name and not ALLOWED_SETTING.fullmatch(name.lower())})
    if other:
        raise Refused("the clone's Git configuration has settings outside the allowlist: "
                      + ", ".join(other))
    if git(["status", "--porcelain", "--untracked-files=no"], env, run):
        raise Refused("tracked files have uncommitted changes")
    head = git(["rev-parse", "--verify", "HEAD^{commit}"], env, run)
    try:
        tip = git(["rev-parse", "--verify", f"refs/heads/{branch}^{{commit}}"], env, run)
    except Refused:
        raise Refused(f"there is no local branch {branch}") from None
    if not COMMIT.fullmatch(head) or head != tip:
        raise Refused(f"the checked-out commit is not the tip of {branch}")
    return match["repo"], head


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


def push(branch, commit, home, repository, token, run=subprocess.run):
    """Push the commit to agent/<name> with the token in the environment only; return
    (code, output, result)."""
    args = [GIT, "push", "--no-verify", "--no-recurse-submodules", push_address(repository),
            f"{commit}:refs/heads/{branch}"]
    try:
        result = run(args, env=isolated_env(home, token), stdin=subprocess.DEVNULL,
                     capture_output=True, text=True, timeout=PUSH_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return 124, "", "failed: git push timed out"
    output = scrub((result.stdout or "") + (result.stderr or ""), token)
    return result.returncode, output, "pushed" if result.returncode == 0 else \
        f"failed: git push exit {result.returncode}"


def with_token(mint, use, revoke, not_run):
    """Mint a token with `mint()`, call `use(token)`, which returns (payload, result), and
    revoke it with `revoke(token)` whatever happened, a SIGTERM or SIGHUP included (Terminated).
    Minting and revoking run with those signals deferred, so neither is cut short, and a signal
    recorded while minting stops the run before the token is used. Return (payload, result,
    revoked, revoke_error); payload is None when `use` did not finish. Shared by rl-agent-push
    and rl-agent-gh."""
    try:
        with deferred_signals():
            token = mint()
    except apt.NotRevoked as error:
        return None, f"failed: {error}; {REVOKE_FAILED}", False, None
    except apt.TokenError as error:
        return None, f"failed: {error}", True, None
    payload, result, revoked, revoke_error = None, not_run, False, None
    try:
        if pending_signal() is not None:
            raise Terminated(pending_signal())
        payload, result = use(token)
    except Terminated as stop:
        result = terminated_result(stop.signum)
    finally:
        with deferred_signals():
            try:
                revoke(token)
            except apt.TokenError as error:
                result, revoke_error = f"{result}; {REVOKE_FAILED}", error
            else:
                revoked = True
    return payload, result, revoked, revoke_error


def push_with_token(branch, commit, home, repository, token_api, run):
    """Mint a token, push, and revoke it; return (output, result, revoked)."""
    def mint():
        app_id, installation_id = token_api.read_app_ids()
        return token_api.mint(app_id, installation_id, repository)

    def use(token):
        _, output, result = push(branch, commit, home, repository, token.value, run)
        return output, result

    output, result, revoked, error = with_token(mint, use, token_api.revoke,
                                                "failed: git push did not run")
    output = output or ""
    if error is not None:
        output = (output + "\n" if output else "") + f"rl-agent-push: {error}"
    return output, result, revoked


def check(run=subprocess.run, token_api=None):
    """`rl-agent-push --check`: the check of the keyring item that the setup guide runs. In a
    clone of one of the six repositories, mint a token for it and revoke it at once, printing
    only the repository and the expiry; push nothing and log nothing."""
    token_api = apt if token_api is None else token_api
    with tempfile.TemporaryDirectory(prefix="rl-agent-push-") as home:
        try:
            repository = origin_repository(isolated_env(home), run)
        except Refused as error:
            print(f"rl-agent-push: refused: {error}", file=sys.stderr)
            return EXIT_REFUSED
    try:
        app_id, installation_id = token_api.read_app_ids()
        token = token_api.mint(app_id, installation_id, repository)
        print(f"rl-agent-push: minted a token for {token.repository}, expiring {token.expires_at}")
        token_api.revoke(token)
        print("rl-agent-push: revoked it")
    except apt.TokenError as error:
        print(f"rl-agent-push: {error}", file=sys.stderr)
        return EXIT_NOT_REVOKED if isinstance(error, apt.NotRevoked) else EXIT_FAILED
    return EXIT_PUSHED


def main(argv=None, run=subprocess.run, token_api=None, environ=None):
    """Run rl-agent-push; return the exit code."""
    environ = os.environ if environ is None else environ
    argv = sys.argv if argv is None else argv
    token_api = apt if token_api is None else token_api
    if environ.get(ASKPASS_VARIABLE) == "1":
        return askpass(argv, environ)
    if argv[1:] == ["--check"]:
        return check(run, token_api)
    if len(argv) != 2 or argv[1].startswith("-"):
        print("Usage: rl-agent-push agent/<name>   (or main in russetleaf-agent-state)\n"
              "       rl-agent-push --check", file=sys.stderr)
        return EXIT_USAGE
    try:
        with terminate_on_signals():
            return push_branch(argv[1], run, token_api, environ)
    except Terminated as stop:
        print(f"rl-agent-push: {stop}", file=sys.stderr)
        return EXIT_FAILED


def push_branch(branch, run, token_api, environ):
    """Check the clone, push the branch with a token, and log it; return the exit code."""
    user_home = environ.get("HOME") or os.path.expanduser("~")
    log_path = os.path.join(user_home, ".local", "state", "russetleaf", "agent-push.log")
    with tempfile.TemporaryDirectory(prefix="rl-agent-push-") as home:
        try:
            repository, commit = preflight(branch, home, run)
        except Refused as error:
            print(f"rl-agent-push: refused: {error}", file=sys.stderr)
            return EXIT_REFUSED
        output, result, revoked = "", "failed: not run", True
        try:
            output, result, revoked = push_with_token(branch, commit, home, repository, token_api, run)
        finally:
            append_log(log_path, repository, branch, commit, result)
    if output:
        print(output.rstrip(), file=sys.stderr)
    print(f"rl-agent-push: {repository} {branch} {commit[:12]}: {result}")
    if not revoked:
        print("rl-agent-push: the token was NOT revoked: it stays valid until it expires (at most "
              "an hour). Report this to the operator.", file=sys.stderr)
        return EXIT_NOT_REVOKED
    return EXIT_PUSHED if result == "pushed" else EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main())
