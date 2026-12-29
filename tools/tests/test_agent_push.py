#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for agent_push.py (rl-agent-push): Git and the token stubbed, no network, no real key."""
import contextlib
import io
import os
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_push as ap
import agent_push_token as apt

SCRIPT = Path(__file__).resolve().parents[1] / "agent_push.py"
ORIGIN = "git@github.com:russetleaf/russetleaf-docs.git"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
# The keys the operator's clones have (checked 2026-12-29), and the signing keys a clone may set.
ALLOWED = ["core.repositoryformatversion", "core.filemode", "core.bare", "core.logallrefupdates",
           "remote.origin.url", "remote.origin.fetch", "branch.main.remote", "branch.main.merge",
           "branch.Agent/Prep-6.1.remote", "user.name", "user.email", "user.signingkey",
           "commit.gpgsign", "gpg.format", "extensions.worktreeconfig"]


def fake_token():
    return "ghs_" + secrets.token_urlsafe(27)


class FakeGit:
    """Stands in for subprocess.run: answers the Git commands rl-agent-push runs."""

    def __init__(self, origin=ORIGIN, dirty="", names=None, push_code=0, push_stderr=""):
        self.origin, self.dirty = origin, dirty
        self.names = "".join(name + "\0" for name in (ALLOWED if names is None else names))
        self.push_code, self.push_stderr = push_code, push_stderr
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
        elif args[1] == "rev-parse":
            out = COMMIT + "\n"
        elif args[1] == "push":
            code = self.push_code
            err = self.push_stderr.replace("TOKEN", env.get(ap.TOKEN_VARIABLE, ""))
        return subprocess.CompletedProcess(args, code, out, err)

    def pushes(self):
        return [call for call in self.calls if call[0][1] == "push"]


class FakeTokens:
    """Stands in for agent_push_token.installation_token: records mints and revocations."""

    def __init__(self, mint_error=None, revoke_error=None):
        self.value, self.events = fake_token(), []
        self.mint_error, self.revoke_error = mint_error, revoke_error

    @contextlib.contextmanager
    def __call__(self, client_id, installation_id, repository):
        if self.mint_error:
            raise apt.TokenError(self.mint_error)
        self.events.append(("mint", client_id, installation_id, repository))
        try:
            yield apt.InstallationToken(self.value, repository, "2027-01-15T09:00:00Z")
        finally:
            self.events.append(("revoke",))
            if self.revoke_error:
                raise apt.TokenError(self.revoke_error)


class Base(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.home)], check=False))
        config = self.home / ".config" / "russetleaf"
        config.mkdir(parents=True)
        (config / "agent-push.json").write_text('{"client_id": "Iv23liTEST", "installation_id": "42"}')
        self.log = self.home / ".local" / "state" / "russetleaf" / "agent-push.log"
        self.environ = {"HOME": str(self.home), "PATH": "/usr/bin:/bin",
                        "GIT_DIR": "/elsewhere", "XDG_CONFIG_HOME": "/elsewhere"}

    def run_main(self, argv, git=None, tokens=None):
        self.git, self.tokens = git or FakeGit(), tokens or FakeTokens()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ap.main(["rl-agent-push", *argv], run=self.git, token_context=self.tokens,
                           environ=self.environ)
        self.out, self.err = out.getvalue(), err.getvalue()
        return code


class Pushes(Base):
    def test_pushes_head_to_the_agent_branch_over_https_and_revokes(self):
        self.assertEqual(self.run_main(["agent/prep-6.1-kyverno"]), ap.EXIT_PUSHED)
        (args, env, kwargs), = self.git.pushes()
        self.assertEqual(args[:4], ["git", "push", "--no-verify", "--no-recurse-submodules"])
        self.assertEqual(args[4], ap.push_address("russetleaf-docs"))
        self.assertTrue(args[4].endswith("@github.com/russetleaf/russetleaf-docs.git"))
        self.assertEqual(args[5], "HEAD:refs/heads/agent/prep-6.1-kyverno")
        self.assertEqual(len(args), 6)
        self.assertIs(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(self.tokens.events,
                         [("mint", "Iv23liTEST", "42", "russetleaf-docs"), ("revoke",)])
        self.assertIn("pushed", self.out)

    def test_git_runs_with_an_empty_home_no_system_file_and_no_outside_git_variables(self):
        self.run_main(["agent/x"])
        for _, env, _ in self.git.calls:
            self.assertNotEqual(env["HOME"], str(self.home))
            self.assertTrue(os.path.basename(env["HOME"]).startswith("rl-agent-push-"))
            self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
            self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
            self.assertNotIn("GIT_DIR", env)
            self.assertNotIn("XDG_CONFIG_HOME", env)
        self.assertFalse(os.path.exists(self.git.calls[0][1]["HOME"]))  # removed afterwards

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
        self.assertEqual(self.tokens.events[-1], ("revoke",))
        self.assertTrue(self.log.read_text().rstrip().endswith("failed: git push exit 1"))
        self.assertIn("rejected", self.err)

    def test_a_token_that_cannot_be_minted_sends_no_push_and_is_logged(self):
        code = self.run_main(["agent/x"], tokens=FakeTokens(mint_error="GitHub refused the token: HTTP 401"))
        self.assertEqual(code, ap.EXIT_FAILED)
        self.assertEqual(self.git.pushes(), [])
        self.assertIn("failed: GitHub refused the token: HTTP 401", self.log.read_text())

    def test_a_revocation_that_fails_after_a_push_exits_3_and_is_logged(self):
        code = self.run_main(["agent/x"], tokens=FakeTokens(revoke_error="GitHub did not revoke"))
        self.assertEqual(code, ap.EXIT_NOT_REVOKED)
        self.assertEqual(code, 3)
        self.assertTrue(self.log.read_text().rstrip().endswith("pushed; revoke failed"))
        self.assertIn("did not revoke", self.err)
        self.assertIn("NOT revoked", self.err)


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

    def test_a_repository_outside_the_five_or_another_owner_or_host_is_refused(self):
        for origin in ("git@github.com:russetleaf/russetleaf-onprem-jobs.git",
                       "git@github.com:someone/russetleaf-docs.git",
                       "git@gitlab.com:russetleaf/russetleaf-docs.git"):
            with self.subTest(origin=origin):
                self.assert_refused(["agent/x"], FakeGit(origin=origin), "origin is not")

    def test_a_dirty_tree_is_refused(self):
        self.assert_refused(["agent/x"], FakeGit(dirty=" M README.md\n"), "uncommitted")

    def test_every_allowlisted_setting_passes(self):
        self.assertEqual(self.run_main(["agent/x"], git=FakeGit(names=ALLOWED)), ap.EXIT_PUSHED)

    def test_a_setting_outside_the_allowlist_is_refused_whatever_it_is(self):
        for name in ("rltest.example", "core.rltest", "remote.upstream.url", "remote.origin.rltest",
                     "branch.main.rltest", "user.rltest", "commit.rltest"):
            with self.subTest(name=name):
                self.assert_refused(["agent/x"], FakeGit(names=ALLOWED + [name]), name)

    def test_a_missing_configuration_file_is_refused(self):
        (self.home / ".config" / "russetleaf" / "agent-push.json").unlink()
        self.assert_refused(["agent/x"], reason="client ID")

    def test_usage(self):
        for argv in ([], ["agent/x", "extra"], ["--force"]):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_main(argv), ap.EXIT_USAGE)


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


class Askpass(unittest.TestCase):
    PROMPT = "Password for '" + ap.push_address("russetleaf-docs").rsplit("/", 2)[0] + "': "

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
                     ["-C", self.repo, "commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "t"]):
            self.git(*args)
        cwd = os.getcwd()
        os.chdir(self.repo)
        self.addCleanup(os.chdir, cwd)

    def git(self, *args):
        subprocess.run(["git", *args], env=self.env, check=True, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=30)

    def test_a_clean_clone_passes_and_gives_the_repository_and_commit(self):
        with tempfile.TemporaryDirectory() as home:
            repository, commit = ap.preflight("agent/x", home)
        self.assertEqual(repository, "russetleaf-docs")
        self.assertRegex(commit, r"^[0-9a-f]{40}$")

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


if __name__ == "__main__":
    unittest.main()
