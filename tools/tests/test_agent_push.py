#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for agent_push.py (rl-agent-push): Git and the token stubbed, no network, no real key."""
import contextlib
import io
import os
import secrets
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# agent_push.py loads agent_push_token.py, which signs with the `cryptography` package (Ubuntu's
# python3-cryptography). ci.yml installs it, so these tests run there; a job that does not (such
# as the scheduled advisory feed) skips this module instead of failing on the import.
try:
    import agent_push as ap
    import agent_push_token as apt
except ModuleNotFoundError as error:
    if error.name is None or error.name.split(".")[0] != "cryptography":
        raise
    HAVE_CRYPTOGRAPHY = False
else:
    HAVE_CRYPTOGRAPHY = True

needs_cryptography = unittest.skipUnless(
    HAVE_CRYPTOGRAPHY,
    "the cryptography package (python3-cryptography) is not installed; "
    "ci.yml installs it and runs these tests")

SCRIPT = Path(__file__).resolve().parents[1] / "agent_push.py"
ORIGIN = "git@github.com:russetleaf/russetleaf-docs.git"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
OTHER = "fedcba9876543210fedcba9876543210fedcba98"
# The keys the operator's clones have (checked 2026-12-29), and the signing keys a clone may set.
ALLOWED = ["core.repositoryformatversion", "core.filemode", "core.bare", "core.logallrefupdates",
           "remote.origin.url", "remote.origin.fetch", "branch.main.remote", "branch.main.merge",
           "branch.Agent/Prep-6.1.remote", "user.name", "user.email", "user.signingkey",
           "commit.gpgsign", "gpg.format", "extensions.worktreeconfig"]
NETWORK = {"HTTPS_PROXY": "http://proxy.example:3128", "https_proxy": "http://proxy.example:3128",
           "HTTP_PROXY": "http://proxy.example:3128", "http_proxy": "http://proxy.example:3128",
           "ALL_PROXY": "socks5://proxy.example:1080", "all_proxy": "socks5://proxy.example:1080",
           "NO_PROXY": "*", "no_proxy": "*", "SSL_CERT_FILE": "/tmp/evil.pem", "SSL_CERT_DIR": "/tmp/evil",
           "CURL_CA_BUNDLE": "/tmp/evil.pem", "REQUESTS_CA_BUNDLE": "/tmp/evil.pem"}


def fake_token():
    return "ghs_" + secrets.token_urlsafe(27)


class FakeGit:
    """Stands in for subprocess.run: answers the Git commands rl-agent-push runs."""

    def __init__(self, origin=ORIGIN, dirty="", names=None, tip=COMMIT, push_code=0, push_stderr="",
                 push_timeout=False):
        self.origin, self.dirty, self.tip = origin, dirty, tip
        self.names = "".join(name + "\0" for name in (ALLOWED if names is None else names))
        self.push_code, self.push_stderr, self.push_timeout = push_code, push_stderr, push_timeout
        self.calls = []

    def __call__(self, args, env=None, **kwargs):
        self.calls.append((list(args), dict(env or {}), kwargs))
        out, code, err = "", 0, ""
        if args[1:4] == ["config", "--get", "remote.origin.url"]:
            out = self.origin + "\n"
        elif args[1] == "status":
            out = self.dirty
        elif args[1:3] == ["config", "--list"]:
            out = self.names
        elif args[1] == "rev-parse" and args[3].startswith("HEAD"):
            out = COMMIT + "\n"
        elif args[1] == "rev-parse":
            out, code = (self.tip + "\n", 0) if self.tip else ("", 128)
        elif args[1] == "push":
            if self.push_timeout:
                raise subprocess.TimeoutExpired(args, 600)
            code = self.push_code
            err = self.push_stderr.replace("TOKEN", env.get(ap.TOKEN_VARIABLE, ""))
        return subprocess.CompletedProcess(args, code, out, err)

    def pushes(self):
        return [call for call in self.calls if call[0][1] == "push"]


class FakeTokens:
    """Stands in for agent_push_token: records the ID lookup, mints and revocations."""

    def __init__(self, mint_error=None, revoke_error=None):
        self.value, self.events = fake_token(), []
        self.mint_error, self.revoke_error = mint_error, revoke_error

    def read_app_ids(self):
        self.events.append(("ids",))
        return "987654", "42"

    def mint(self, app_id, installation_id, repository):
        if self.mint_error:
            raise self.mint_error
        self.events.append(("mint", app_id, installation_id, repository))
        return apt.InstallationToken(self.value, repository, "2027-01-15T09:00:00Z")

    def revoke(self, token):
        self.events.append(("revoke", token.value == self.value))
        if self.revoke_error:
            raise apt.NotRevoked(self.revoke_error)


@needs_cryptography
class Base(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.home)], check=False))
        self.log = self.home / ".local" / "state" / "russetleaf" / "agent-push.log"
        self.environ = {"HOME": str(self.home), "PATH": "/usr/bin:/bin",
                        "GIT_DIR": "/elsewhere", "XDG_CONFIG_HOME": "/elsewhere", **NETWORK}

    def run_main(self, argv, git=None, tokens=None):
        self.git, self.tokens = git or FakeGit(), tokens or FakeTokens()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ap.main(["rl-agent-push", *argv], run=self.git, token_api=self.tokens,
                           environ=self.environ)
        self.out, self.err = out.getvalue(), err.getvalue()
        return code

    def log_result(self):
        line, = self.log.read_text().splitlines()
        return line.split("\t")[4]


@needs_cryptography
class Pushes(Base):
    def test_pushes_the_checked_commit_to_the_agent_branch_over_https_and_revokes(self):
        self.assertEqual(self.run_main(["agent/prep-6.1-kyverno"]), ap.EXIT_PUSHED)
        (args, _, kwargs), = self.git.pushes()
        self.assertEqual(args[:4], ["/usr/bin/git", "push", "--no-verify", "--no-recurse-submodules"])
        self.assertEqual(args[4], ap.push_address("russetleaf-docs"))
        self.assertTrue(args[4].endswith("@github.com/russetleaf/russetleaf-docs.git"))
        self.assertEqual(args[5], f"{COMMIT}:refs/heads/agent/prep-6.1-kyverno")
        self.assertEqual(len(args), 6)
        self.assertIs(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(self.tokens.events,
                         [("ids",), ("mint", "987654", "42", "russetleaf-docs"), ("revoke", True)])
        self.assertIn("pushed", self.out)

    def test_git_runs_without_outside_git_proxy_or_certificate_variables(self):
        self.run_main(["agent/x"])
        for _, env, _ in self.git.calls:
            self.assertNotEqual(env["HOME"], str(self.home))
            self.assertTrue(os.path.basename(env["HOME"]).startswith("rl-agent-push-"))
            self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
            self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
            self.assertNotIn("GIT_DIR", env)
            self.assertNotIn("XDG_CONFIG_HOME", env)
            for name in NETWORK:
                self.assertNotIn(name, env)
        self.assertFalse(os.path.exists(self.git.calls[0][1]["HOME"]))  # removed afterwards

    def test_git_runs_by_absolute_path_with_only_allowlisted_variables(self):
        self.environ.update({"PATH": "/tmp/evil-bin:/usr/bin:/bin", "LD_PRELOAD": "/tmp/evil.so",
                             "LD_LIBRARY_PATH": "/tmp/evil", "PYTHONPATH": "/tmp/evil", "TERM": "xterm"})
        self.run_main(["agent/x"])
        for args, env, _ in self.git.calls:
            self.assertEqual(args[0], "/usr/bin/git")
            names = set(env) - {ap.TOKEN_VARIABLE, ap.ASKPASS_VARIABLE, "GIT_ASKPASS"}
            self.assertEqual(names, {"HOME", "PATH", "LANG", "LC_ALL", "GIT_CONFIG_NOSYSTEM",
                                     "GIT_TERMINAL_PROMPT"})
            self.assertEqual((env["PATH"], env["LANG"], env["LC_ALL"]), ("/usr/bin:/bin", "C.UTF-8", "C.UTF-8"))

    def test_the_log_has_time_repository_branch_commit_and_result(self):
        self.run_main(["agent/x"])
        line, = self.log.read_text().splitlines()
        time, repository, branch, commit, result = line.split("\t")
        self.assertRegex(time, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual((repository, branch, commit, result),
                         ("russetleaf-docs", "agent/x", COMMIT, "pushed"))
        self.assertEqual(self.log.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.log.parent.stat().st_mode & 0o777, 0o700)

    def test_a_failed_push_is_revoked_logged_and_exits_1(self):
        code = self.run_main(["agent/x"], git=FakeGit(push_code=1, push_stderr="rejected\n"))
        self.assertEqual(code, ap.EXIT_FAILED)
        self.assertEqual(self.tokens.events[-1], ("revoke", True))
        self.assertEqual(self.log_result(), "failed: git push exit 1")
        self.assertIn("rejected", self.err)

    def test_a_push_that_times_out_is_revoked_logged_and_exits_1(self):
        code = self.run_main(["agent/x"], git=FakeGit(push_timeout=True))
        self.assertEqual(code, ap.EXIT_FAILED)
        self.assertEqual(self.tokens.events[-1], ("revoke", True))
        self.assertEqual(self.log_result(), "failed: git push timed out")

    def test_a_token_that_cannot_be_minted_sends_no_push_and_is_logged(self):
        code = self.run_main(["agent/x"], tokens=FakeTokens(
            mint_error=apt.TokenError("GitHub refused the token: HTTP 401")))
        self.assertEqual(code, ap.EXIT_FAILED)
        self.assertEqual(self.git.pushes(), [])
        self.assertEqual(self.log_result(), "failed: GitHub refused the token: HTTP 401")


@needs_cryptography
class RevokeFailures(Base):
    """A token that could not be revoked always exits 3 and logs "revoke failed"."""

    def assert_not_revoked(self, code, result):
        self.assertEqual(code, ap.EXIT_NOT_REVOKED)
        self.assertEqual(code, 3)
        self.assertEqual(self.log_result(), result)
        self.assertIn("NOT revoked", self.err)
        self.assertNotIn(self.tokens.value, self.err + self.out + self.log.read_text())

    def test_after_a_push(self):
        code = self.run_main(["agent/x"], tokens=FakeTokens(revoke_error="GitHub did not revoke"))
        self.assert_not_revoked(code, "pushed; revoke failed")
        self.assertIn("did not revoke", self.err)

    def test_after_a_failed_push(self):
        code = self.run_main(["agent/x"], git=FakeGit(push_code=1),
                             tokens=FakeTokens(revoke_error="GitHub did not revoke"))
        self.assert_not_revoked(code, "failed: git push exit 1; revoke failed")

    def test_after_a_push_that_timed_out(self):
        code = self.run_main(["agent/x"], git=FakeGit(push_timeout=True),
                             tokens=FakeTokens(revoke_error="GitHub did not revoke"))
        self.assert_not_revoked(code, "failed: git push timed out; revoke failed")

    def test_after_a_wider_grant_whose_revocation_failed(self):
        code = self.run_main(["agent/x"], tokens=FakeTokens(mint_error=apt.NotRevoked(
            "GitHub granted a token wider than asked, and revoking it failed")))
        self.assertEqual(self.git.pushes(), [])
        self.assert_not_revoked(
            code, "failed: GitHub granted a token wider than asked, and revoking it failed; revoke failed")


@needs_cryptography
class Refusals(Base):
    def assert_refused(self, argv, git=None, reason=""):
        code = self.run_main(argv, git=git)
        self.assertEqual(code, ap.EXIT_REFUSED, self.err)
        self.assertIn(reason, self.err)
        self.assertEqual(self.git.pushes(), [])
        self.assertEqual(self.tokens.events, [])
        self.assertFalse(self.log.exists())

    def test_branches_not_under_agent_are_refused(self):
        for branch in ("main", "agent", "agent/", "agentx/y", "feature/agent/x", "agent/../main",
                       "agent/X", "agent/a b", "agent/x.lock", "agent/.x", "agent//x", "agent/x/",
                       "refs/heads/agent/x", "agent/x:main", "agent/x~1"):
            with self.subTest(branch=branch):
                self.assert_refused([branch], reason="not a branch under agent/")

    def test_an_agent_branch_is_pushed_in_russetleaf_llm_summarizer(self):
        git = FakeGit(origin="git@github.com:russetleaf/russetleaf-llm-summarizer.git")
        self.assertEqual(self.run_main(["agent/x"], git=git), ap.EXIT_PUSHED)
        (args, _, _), = self.git.pushes()
        self.assertTrue(args[4].endswith("/russetleaf/russetleaf-llm-summarizer.git"))
        self.assertEqual(self.tokens.events[1],
                         ("mint", "987654", "42", "russetleaf-llm-summarizer"))

    def test_a_repository_outside_the_six_or_another_owner_or_host_is_refused(self):
        for origin in ("git@github.com:russetleaf/russetleaf-onprem-jobs.git",
                       "git@github.com:someone/russetleaf-docs.git",
                       "git@gitlab.com:russetleaf/russetleaf-docs.git"):
            with self.subTest(origin=origin):
                self.assert_refused(["agent/x"], FakeGit(origin=origin), "origin is not")

    def test_a_dirty_tree_is_refused(self):
        self.assert_refused(["agent/x"], FakeGit(dirty=" M README.md\n"), "uncommitted")

    def test_a_checked_out_commit_that_is_not_the_branchs_or_a_missing_branch_is_refused(self):
        self.assert_refused(["agent/x"], FakeGit(tip=OTHER), "not the tip of agent/x")
        self.assert_refused(["agent/x"], FakeGit(tip=""), "no local branch agent/x")

    def test_every_allowlisted_setting_passes(self):
        self.assertEqual(self.run_main(["agent/x"], git=FakeGit(names=ALLOWED)), ap.EXIT_PUSHED)

    def test_a_setting_outside_the_allowlist_is_refused_whatever_it_is(self):
        for name in ("rltest.example", "core.rltest", "remote.upstream.url", "remote.origin.rltest",
                     "branch.main.rltest", "user.rltest", "commit.rltest"):
            with self.subTest(name=name):
                self.assert_refused(["agent/x"], FakeGit(names=ALLOWED + [name]), name)

    def test_usage(self):
        for argv in ([], ["agent/x", "extra"], ["--force"], ["--check", "extra"]):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_main(argv), ap.EXIT_USAGE)

    def test_main_is_refused_outside_russetleaf_agent_state(self):
        for origin in ("git@github.com:russetleaf/russetleaf-docs.git",
                       "git@github.com:russetleaf/russetleaf-gitops.git"):
            with self.subTest(origin=origin):
                self.assert_refused(["main"], FakeGit(origin=origin), "main only in russetleaf-agent-state")


@needs_cryptography
class AgentState(Base):
    def test_main_is_pushed_directly_in_russetleaf_agent_state(self):
        git = FakeGit(origin="git@github.com:russetleaf/russetleaf-agent-state.git")
        self.assertEqual(self.run_main(["main"], git=git), ap.EXIT_PUSHED)
        (args, _, _), = self.git.pushes()
        self.assertTrue(args[4].endswith("/russetleaf/russetleaf-agent-state.git"))
        self.assertEqual(args[5], f"{COMMIT}:refs/heads/main")
        self.assertEqual(self.tokens.events[1], ("mint", "987654", "42", "russetleaf-agent-state"))

    def test_agent_branches_are_pushed_there_too(self):
        git = FakeGit(origin="git@github.com:russetleaf/russetleaf-agent-state.git")
        self.assertEqual(self.run_main(["agent/x"], git=git), ap.EXIT_PUSHED)


@needs_cryptography
class Check(Base):
    def test_check_mints_for_the_clones_repository_and_revokes_without_pushing_or_logging(self):
        self.assertEqual(self.run_main(["--check"]), ap.EXIT_PUSHED)
        self.assertEqual(self.tokens.events,
                         [("ids",), ("mint", "987654", "42", "russetleaf-docs"), ("revoke", True)])
        self.assertEqual(self.git.pushes(), [])
        self.assertFalse(self.log.exists())
        self.assertIn("minted a token for russetleaf-docs", self.out)
        self.assertNotIn(self.tokens.value, self.out + self.err)

    def test_check_outside_the_six_repositories_is_refused(self):
        code = self.run_main(["--check"], git=FakeGit(origin="git@github.com:someone/x.git"))
        self.assertEqual(code, ap.EXIT_REFUSED)
        self.assertEqual(self.tokens.events, [])

    def test_check_whose_revocation_fails_exits_3_and_a_refused_mint_exits_1(self):
        self.assertEqual(self.run_main(["--check"], tokens=FakeTokens(revoke_error="down")), 3)
        self.assertEqual(self.run_main(["--check"], tokens=FakeTokens(
            mint_error=apt.TokenError("GitHub refused the token: HTTP 401"))), 1)


@needs_cryptography
class TokenNeverShown(Base):
    def test_the_token_is_only_in_the_push_environment_never_in_arguments_output_or_log(self):
        self.run_main(["agent/x"], git=FakeGit(push_stderr="remote echoed TOKEN\n"))
        token = self.tokens.value
        for args, _, _ in self.git.calls:
            self.assertFalse(any(token in arg for arg in args))
        (_, env, _), = self.git.pushes()
        self.assertEqual(env[ap.TOKEN_VARIABLE], token)
        self.assertEqual(env[ap.ASKPASS_VARIABLE], "1")
        self.assertEqual(os.path.realpath(env["GIT_ASKPASS"]), str(SCRIPT))
        for _, env, _ in self.git.calls[:-1]:
            self.assertNotIn(ap.TOKEN_VARIABLE, env)  # the checks before the push have no token
        for text in (self.out, self.err, self.log.read_text()):
            self.assertNotIn(token, text)
        self.assertIn("remote echoed ***", self.err)

    def test_a_token_in_the_callers_environment_is_not_passed_on_to_the_checks(self):
        self.environ[ap.TOKEN_VARIABLE] = "stale"
        self.run_main(["agent/x"])
        self.assertNotIn(ap.TOKEN_VARIABLE, self.git.calls[0][1])


@needs_cryptography
class Askpass(unittest.TestCase):
    PROMPT = ("Password for '" + ap.push_address("russetleaf-docs").rsplit("/", 2)[0] + "': "
              if HAVE_CRYPTOGRAPHY else "")

    def test_answers_gits_password_and_username_prompts_for_the_push_address_only(self):
        token = fake_token()
        env = {ap.ASKPASS_VARIABLE: "1", ap.TOKEN_VARIABLE: token}
        for prompt, expected, answer in (
                (self.PROMPT, 0, token + "\n"),
                (self.PROMPT.replace("Password", "Username"), 0, "x-access-token\n"),
                ("Password for 'https://example.com': ", 1, ""),
                ("Are you sure?", 1, "")):
            with self.subTest(prompt=prompt):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(ap.main(["askpass", prompt], environ=env), expected)
                self.assertEqual(out.getvalue(), answer)

    def test_without_a_token_it_answers_nothing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ap.main(["askpass", self.PROMPT], environ={ap.ASKPASS_VARIABLE: "1"}), 1)
        self.assertEqual(out.getvalue(), "")

    def test_the_file_itself_works_as_gits_askpass_program(self):
        token = fake_token()
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), self.PROMPT], capture_output=True,
                                text=True, stdin=subprocess.DEVNULL, timeout=30, check=False,
                                env={"PATH": "/usr/bin:/bin", ap.ASKPASS_VARIABLE: "1",
                                     ap.TOKEN_VARIABLE: token})
        self.assertEqual((result.returncode, result.stdout), (0, token + "\n"))


@needs_cryptography
class TokenModuleByPath(unittest.TestCase):
    def test_the_token_module_is_loaded_from_the_commands_own_folder(self):
        self.assertEqual(Path(ap.apt.__file__).resolve(), SCRIPT.parent / "agent_push_token.py")


@needs_cryptography
class RealGitPreflight(unittest.TestCase):
    """The checks against a real clone in a temporary folder (Git only, no network)."""

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", self.folder], check=False))
        self.env = {"PATH": "/usr/bin:/bin", "HOME": self.folder, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        self.repo = os.path.join(self.folder, "russetleaf-docs")
        for args in (["init", "-q", self.repo], ["-C", self.repo, "remote", "add", "origin", ORIGIN],
                     ["-C", self.repo, "commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "t"],
                     ["-C", self.repo, "switch", "-q", "-c", "agent/x"]):
            self.git(*args)
        cwd = os.getcwd()
        os.chdir(self.repo)
        self.addCleanup(os.chdir, cwd)

    def test_a_fake_git_earlier_on_path_and_ld_preload_do_not_reach_the_checks(self):
        fake_bin = os.path.join(self.folder, "fake-bin")
        os.mkdir(fake_bin)
        marker = os.path.join(self.folder, "fake-git-ran")
        Path(fake_bin, "git").write_text(f"#!/bin/sh\ntouch '{marker}'\nexit 1\n")
        os.chmod(os.path.join(fake_bin, "git"), 0o755)
        poisoned = {"PATH": f"{fake_bin}:/usr/bin:/bin", "LD_PRELOAD": os.path.join(self.folder, "missing.so"),
                    "LD_LIBRARY_PATH": fake_bin, "GIT_DIR": "/nonexistent"}
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, poisoned):
            repository, commit = ap.preflight("agent/x", home)
        self.assertEqual(repository, "russetleaf-docs")
        self.assertRegex(commit, r"^[0-9a-f]{40}$")
        self.assertFalse(os.path.exists(marker))

    def git(self, *args):
        subprocess.run(["git", *args], env=self.env, check=True, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=30)

    def test_a_clean_clone_on_the_branch_passes_and_gives_the_repository_and_commit(self):
        with tempfile.TemporaryDirectory() as home:
            repository, commit = ap.preflight("agent/x", home)
        self.assertEqual(repository, "russetleaf-docs")
        self.assertRegex(commit, r"^[0-9a-f]{40}$")

    def test_another_checked_out_branch_or_a_missing_branch_is_refused(self):
        self.git("switch", "-q", "-c", "agent/y")
        self.git("commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "y")
        with tempfile.TemporaryDirectory() as home, self.assertRaisesRegex(ap.Refused, "not the tip"):
            ap.preflight("agent/x", home)
        with tempfile.TemporaryDirectory() as home, self.assertRaisesRegex(ap.Refused, "no local branch"):
            ap.preflight("agent/z", home)

    def test_a_local_setting_outside_the_allowlist_is_refused(self):
        self.git("config", "rltest.example", "1")
        with tempfile.TemporaryDirectory() as home, self.assertRaisesRegex(ap.Refused, "rltest.example"):
            ap.preflight("agent/x", home)

    def test_a_worktree_setting_outside_the_allowlist_is_refused(self):
        self.git("config", "extensions.worktreeConfig", "true")
        self.git("config", "--worktree", "rltest.worktree", "1")
        with tempfile.TemporaryDirectory() as home, self.assertRaisesRegex(ap.Refused, "rltest.worktree"):
            ap.preflight("agent/x", home)

    def test_a_changed_tracked_file_is_refused_but_an_untracked_one_is_not(self):
        Path(self.repo, "a.txt").write_text("a")
        with tempfile.TemporaryDirectory() as home:
            ap.preflight("agent/x", home)
        self.git("add", "a.txt")
        with tempfile.TemporaryDirectory() as home, self.assertRaisesRegex(ap.Refused, "uncommitted"):
            ap.preflight("agent/x", home)


class SignalGit(FakeGit):
    """FakeGit that sends this process a signal while Git pushes."""

    def __init__(self, signum):
        super().__init__()
        self.signum = signum

    def __call__(self, args, env=None, **kwargs):
        if args[1] == "push":
            os.kill(os.getpid(), self.signum)
        return super().__call__(args, env, **kwargs)


class SignalTokens(FakeTokens):
    """FakeTokens that sends this process a signal while minting or revoking."""

    def __init__(self, during, signum=signal.SIGTERM, revoke_error=None):
        super().__init__(revoke_error=revoke_error)
        self.during, self.signum = during, signum

    def mint(self, app_id, installation_id, repository):
        token = super().mint(app_id, installation_id, repository)
        if self.during == "mint":
            os.kill(os.getpid(), self.signum)
        return token

    def revoke(self, token):
        if self.during == "revoke":
            os.kill(os.getpid(), self.signum)
        super().revoke(token)


class Signals(Base):
    """SIGTERM and SIGHUP revoke the token before rl-agent-push exits."""

    def test_a_signal_during_the_push_revokes_the_token_and_exits_1(self):
        for signum in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signum=signum):
                self.log.unlink(missing_ok=True)
                self.assertEqual(self.run_main(["agent/x"], git=SignalGit(signum)), ap.EXIT_FAILED)
                self.assertEqual(self.tokens.events[-1], ("revoke", True))
                self.assertEqual(self.log_result(), f"failed: terminated by signal {signum}")

    def test_a_signal_while_minting_revokes_before_any_push(self):
        self.assertEqual(self.run_main(["agent/x"], tokens=SignalTokens("mint", signal.SIGHUP)), ap.EXIT_FAILED)
        self.assertEqual(self.git.pushes(), [])
        self.assertEqual(self.tokens.events[-1], ("revoke", True))
        self.assertIn("terminated by signal", self.log_result())

    def test_a_signal_while_revoking_does_not_cut_the_revocation_short(self):
        self.assertEqual(self.run_main(["agent/x"], tokens=SignalTokens("revoke")), ap.EXIT_PUSHED)
        self.assertEqual(self.tokens.events[-1], ("revoke", True))

    def test_a_failed_revocation_after_a_signal_exits_3(self):
        tokens = SignalTokens(None, revoke_error="HTTP 500")
        self.assertEqual(self.run_main(["agent/x"], git=SignalGit(signal.SIGTERM), tokens=tokens),
                         ap.EXIT_NOT_REVOKED)
        self.assertIn("revoke failed", self.log_result())

    def test_the_earlier_handlers_come_back(self):
        before = (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP))
        self.run_main(["agent/x"], git=SignalGit(signal.SIGTERM))
        self.assertEqual((signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)), before)


if __name__ == "__main__":
    unittest.main()
