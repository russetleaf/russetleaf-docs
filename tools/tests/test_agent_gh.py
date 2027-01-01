#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for agent_gh.py (rl-agent-gh): Git, gh and the token calls stubbed, no network, no key."""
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# The repository's modules are loaded first, so agent_gh reuses them (load_module()) rather than
# its installed folder's, which these tests never read.
# agent_push_token.py signs with the `cryptography` package (Ubuntu's python3-cryptography), and
# agent_push.py loads it on import. ci.yml installs it, so these tests run there; a job that does
# not (such as the scheduled advisory feed) skips this module instead of failing on the import.
try:
    import agent_push_token as apt  # noqa: E402
    import agent_push as ap  # noqa: E402
    import agent_gh as ag  # noqa: E402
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

ORIGIN = "git@github.com:russetleaf/russetleaf-docs.git"
ALLOWED = ["core.repositoryformatversion", "core.filemode", "core.bare", "core.logallrefupdates",
           "remote.origin.url", "remote.origin.fetch", "branch.main.remote", "branch.main.merge",
           "user.name", "user.email", "user.signingkey", "commit.gpgsign", "gpg.format"]
GH = "/opt/fake/gh"
CREATE = ["pr", "create", "--title", "t", "--body-file", "body.md", "--draft"]
MERGE = ["pr", "merge", "12", "--squash"]


def fake_token():
    return "ghs_" + secrets.token_urlsafe(27)


class FakeRun:
    """Stands in for subprocess.run: answers the Git commands and records the gh call."""

    def __init__(self, origin=ORIGIN, names=None, gh_code=0, gh_out="https://github.com/x/pull/1\n",
                 gh_err="", gh_raises=None):
        self.origin = origin
        self.names = "".join(name + "\0" for name in (ALLOWED if names is None else names))
        self.gh_code, self.gh_out, self.gh_err, self.gh_raises = gh_code, gh_out, gh_err, gh_raises
        self.gh_signal = None  # a signal this process sends itself while gh "runs"
        self.calls = []

    def __call__(self, args, env=None, **kwargs):
        self.calls.append((list(args), dict(env or {}), kwargs))
        if args[0] == ap.GIT:
            if args[1:4] == ["config", "--get", "remote.origin.url"]:
                return subprocess.CompletedProcess(args, 0, self.origin + "\n", "")
            if args[1:3] == ["config", "--list"]:
                return subprocess.CompletedProcess(args, 0, self.names, "")
            return subprocess.CompletedProcess(args, 1, "", "")
        if self.gh_signal is not None:
            os.kill(os.getpid(), self.gh_signal)
        if self.gh_raises:
            raise self.gh_raises
        return subprocess.CompletedProcess(args, self.gh_code, self.gh_out, self.gh_err)

    def gh_calls(self):
        return [call for call in self.calls if call[0][0] != ap.GIT]


class FakeTokenApi:
    """Stands in for agent_push_token: records the permissions asked for and the revocation."""

    def __init__(self, mint_error=None, revoke_error=None):
        self.token = apt.InstallationToken(fake_token(), "russetleaf-docs", "2027-01-15T09:00:00Z")
        self.mint_error, self.revoke_error = mint_error, revoke_error
        self.minted, self.revoked = [], []

    def read_app_ids(self):
        return "123", "456"

    def mint(self, app_id, installation_id, repository, permissions=None):
        self.minted.append((repository, permissions))
        if self.mint_error:
            raise self.mint_error
        return self.token

    def revoke(self, token):
        self.revoked.append(token)
        if self.revoke_error:
            raise self.revoke_error


class SignalTokenApi(FakeTokenApi):
    """FakeTokenApi that sends this process a signal while minting or revoking."""

    def __init__(self, during, signum):
        super().__init__()
        self.during, self.signum = during, signum

    def mint(self, app_id, installation_id, repository, permissions=None):
        token = super().mint(app_id, installation_id, repository, permissions)
        if self.during == "mint":
            os.kill(os.getpid(), self.signum)
        return token

    def revoke(self, token):
        if self.during == "revoke":
            os.kill(os.getpid(), self.signum)
        super().revoke(token)


@needs_cryptography
class AgentGhTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.environ = {"HOME": self.home.name, "GH_TOKEN": "operator", "GITHUB_TOKEN": "operator",
                        "GH_CONFIG_DIR": "/home/operator/.config/gh", "LD_PRELOAD": "/tmp/x.so",
                        "PATH": "/tmp/evil:/usr/bin"}

    def main(self, args, run=None, api=None):
        run = run or FakeRun()
        api = api or FakeTokenApi()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ag.main(["rl-agent-gh", *args], run=run, token_api=api, environ=self.environ, gh=GH)
        return code, out.getvalue(), err.getvalue(), run, api

    def log(self):
        path = Path(self.home.name, ".local", "state", "russetleaf", "agent-gh.log")
        return path.read_text() if path.exists() else ""

    def test_each_command_asks_only_for_its_own_permissions(self):
        cases = {("pr", "create", "--title", "t", "--body-file", "b"): {"pull_requests": "write",
                                                                        "contents": "read"},
                 ("pr", "edit", "12", "--add-label", "x"): {"pull_requests": "write"},
                 ("pr", "comment", "12", "--body-file", "b"): {"pull_requests": "write"},
                 ("pr", "checks", "12"): {"pull_requests": "read", "checks": "read",
                                          "statuses": "read"},
                 ("pr", "merge", "12", "--squash"): {"pull_requests": "write",
                                                     "contents": "write"},
                 ("pr", "view", "12", "--json", "body"): {"pull_requests": "read"},
                 ("pr", "diff", "12", "--name-only"): {"pull_requests": "read"},
                 ("pr", "list", "--state", "open"): {"pull_requests": "read"},
                 ("run", "list", "--branch", "agent/x"): {"actions": "read"},
                 ("run", "view", "123", "--log-failed"): {"actions": "read"},
                 ("issue", "list", "--label", "x"): {"issues": "read"}}
        for args, permissions in cases.items():
            with self.subTest(args=args):
                code, _, _, run, api = self.main(list(args))
                self.assertEqual(code, 0)
                self.assertEqual(api.minted, [("russetleaf-docs", permissions)])
                self.assertEqual(api.revoked, [api.token])
                self.assertEqual(run.gh_calls()[0][0], [GH, *args])

    def test_only_approach_d_and_the_reads_of_decision_10_are_run(self):
        self.assertEqual(set(ag.PERMISSIONS), {
            "pr create", "pr edit", "pr comment", "pr checks", "pr merge",
            "pr view", "pr diff", "pr list", "run list", "run view", "issue list"})

    def test_the_reads_of_decision_10_are_read_only(self):
        for command in ("pr view", "pr diff", "pr list", "pr checks", "run list", "run view",
                        "issue list"):
            with self.subTest(command=command):
                self.assertEqual(set(ag.PERMISSIONS[command].values()), {"read"})

    def test_pr_diff_runs_with_a_number_and_a_pull_requests_read_token_only(self):
        # The reviewer's `gh pr diff` (decision 10 A): a GraphQL lookup, then REST
        # GET /repos/{owner}/{repo}/pulls/{pull_number} with the diff media type.
        for args in (["pr", "diff", "12"], ["pr", "diff", "12", "--patch"],
                     ["pr", "diff", "12", "--name-only"], ["pr", "diff", "12", "-e", "*.lock"]):
            with self.subTest(args=args):
                code, _, _, run, api = self.main(args)
                self.assertEqual(code, 0)
                self.assertEqual(api.minted, [("russetleaf-docs", {"pull_requests": "read"})])
                self.assertEqual(api.revoked, [api.token])
                self.assertEqual(run.gh_calls()[0][0], [GH, *args])

    def test_pr_diff_is_refused_without_a_number_with_a_url_another_repo_or_raw_escapes(self):
        for args in (["pr", "diff"], ["pr", "diff", "agent/x"], ["pr", "diff", "--patch", "12"],
                     ["pr", "diff", "https://github.com/other/repo/pull/1"],
                     ["pr", "diff", "https://evil.ghe.com/o/r/pull/1"],
                     ["pr", "diff", "12", "-R", "russetleaf/russetleaf-infra"],
                     ["pr", "diff", "12", "--repo=russetleaf/russetleaf-infra"],
                     ["pr", "diff", "12", "--web"], ["pr", "diff", "12", "-w"],
                     ["pr", "diff", "12", "--allow-escape-sequences"],
                     ["pr", "diff", "12", "--allow-escape-sequences=true"]):
            with self.subTest(args=args):
                code, _, err, run, api = self.main(args)
                self.assertEqual(code, ag.EXIT_REFUSED)
                self.assertIn("refused", err)
                self.assertEqual(api.minted, [])
                self.assertEqual(run.gh_calls(), [])

    def test_pr_create_reads_contents_and_never_writes_them(self):
        # Decided A, 2026-12-30: the base repository's default branch is read first, which
        # a private repo files under Contents read.
        self.assertEqual(ag.PERMISSIONS["pr create"], {"pull_requests": "write",
                                                       "contents": "read"})
        for command in ("pr edit", "pr comment"):
            with self.subTest(command=command):
                self.assertNotIn("contents", ag.PERMISSIONS[command])

    def test_each_run_logs_its_own_command(self):
        self.main(["run", "view", "123", "--log-failed"])
        line = self.log().strip().split("\t")
        self.assertEqual(line[1:], ["russetleaf-docs", "run view", "123", "done"])

    def test_every_permission_set_is_one_mint_accepts(self):
        for permissions in ag.PERMISSIONS.values():
            apt.check_permissions(permissions)

    def test_no_token_asks_for_checks_or_statuses_write(self):
        # Decision 4 B: never Checks or Commit statuses write, so the App cannot pass its own gate.
        for permissions in ag.PERMISSIONS.values():
            self.assertNotEqual(permissions.get("checks"), "write")
            self.assertNotEqual(permissions.get("statuses"), "write")

    def test_the_token_is_only_in_ghs_environment(self):
        code, out, err, run, api = self.main(CREATE)
        self.assertEqual(code, 0)
        (args, env, kwargs), = run.gh_calls()
        self.assertEqual(env["GH_TOKEN"], api.token.value)
        self.assertNotIn(api.token.value, " ".join(args))
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        for git_args, git_env, _ in run.calls:
            if git_args[0] == ap.GIT:
                self.assertNotIn("GH_TOKEN", git_env)
        self.assertNotIn(api.token.value, out + err + self.log())

    def test_nothing_from_the_callers_environment_passes(self):
        _, _, _, run, _ = self.main(CREATE)
        (_, env, _), = run.gh_calls()
        self.assertNotIn("GITHUB_TOKEN", env)
        self.assertNotIn("LD_PRELOAD", env)
        self.assertEqual(env["PATH"], "/usr/bin:/bin")
        self.assertNotEqual(env["HOME"], self.home.name)
        self.assertEqual(env["GH_CONFIG_DIR"], os.path.join(env["HOME"], "gh"))
        self.assertEqual(env["GH_REPO"], "russetleaf/russetleaf-docs")
        self.assertEqual(env["GH_HOST"], "github.com")
        self.assertEqual(env["GH_PROMPT_DISABLED"], "1")

    def test_the_token_is_revoked_when_gh_fails_or_raises(self):
        for run in (FakeRun(gh_code=1, gh_err="GraphQL: refused"),
                    FakeRun(gh_raises=subprocess.TimeoutExpired("gh", 1)),
                    FakeRun(gh_raises=FileNotFoundError())):
            with self.subTest(run=run):
                code, _, _, _, api = self.main(MERGE, run=run)
                self.assertNotEqual(code, 0)
                self.assertNotEqual(code, ag.EXIT_NOT_REVOKED)
                self.assertEqual(api.revoked, [api.token])

    def test_a_token_gh_repeats_is_masked(self):
        api = FakeTokenApi()
        run = FakeRun(gh_out=f"token {api.token.value}\n", gh_err=f"err {api.token.value}")
        _, out, err, _, _ = self.main(CREATE, run=run, api=api)
        self.assertNotIn(api.token.value, out + err)
        self.assertIn("***", out)

    def test_a_failed_revocation_exits_3_and_says_so(self):
        api = FakeTokenApi(revoke_error=apt.NotRevoked("GitHub did not revoke the token: HTTP 500"))
        code, _, err, _, _ = self.main(CREATE, api=api)
        self.assertEqual(code, ag.EXIT_NOT_REVOKED)
        self.assertIn("NOT revoked", err)
        self.assertIn("revoke failed", self.log())

    def test_a_mint_failure_runs_no_gh(self):
        for error, expected in ((apt.TokenError("HTTP 422"), ag.EXIT_FAILED),
                                (apt.NotRevoked("wider; not revoked"), ag.EXIT_NOT_REVOKED)):
            with self.subTest(error=error):
                code, _, _, run, _ = self.main(CREATE, api=FakeTokenApi(mint_error=error))
                self.assertEqual(code, expected)
                self.assertEqual(run.gh_calls(), [])

    def test_refused_words_mint_nothing(self):
        refused = [
            ["pr", "checkout", "12"], ["api", "repos"], ["pr"], ["repo", "view"],
            ["pr", "review", "12", "--approve"], ["pr", "close", "12"],
            ["run", "rerun", "123"], ["run", "cancel", "123"], ["run", "delete", "123"],
            ["run", "download", "123"], ["run", "watch", "123"], ["workflow", "run", "x"],
            ["issue", "create", "--title", "t"], ["issue", "close", "12"],
            ["issue", "comment", "12"], ["issue", "view", "12"], ["run"], ["issue"],
            ["pr", "view", "12", "--web"], ["pr", "list", "-R", "russetleaf/russetleaf-infra"],
            ["run", "view", "123", "--repo=russetleaf/russetleaf-infra"],
            ["issue", "list", "-w"],
            ["pr", "checks", "12", "-R", "russetleaf/russetleaf-infra"],
            ["pr", "checks", "12", "--repo=russetleaf/russetleaf-infra"],
            ["pr", "checks", "12", "-Rrusset/x"], ["pr", "checks", "12", "--web"],
            ["pr", "comment", "12", "-w", "--body-file", "b"], ["pr", "comment", "12"],
            ["pr", "comment", "12", "--body", "x"],
            ["pr", "create", "--title", "t", "--body-file", "b", "--fill"],
            ["pr", "create", "--title", "t", "-f"], ["pr", "create", "--title", "t"],
            ["pr", "create", "--body-file", "b"],
            ["pr", "merge", "12", "--squash", "--admin"], ["pr", "merge", "12", "--squash", "-d"],
            ["pr", "merge", "12", "--squash", "--delete-branch=true"], ["pr", "merge", "12", "--rebase"],
            ["pr", "merge", "12"], ["pr", "merge", "12", "-sd"], ["pr", "merge", "12", "--merge"],
        ]
        for args in refused + self.URL_FORMS:
            with self.subTest(args=args):
                code, _, err, run, api = self.main(args)
                self.assertEqual(code, ag.EXIT_REFUSED)
                self.assertIn("refused", err)
                self.assertEqual(api.minted, [])
                self.assertEqual(run.gh_calls(), [])

    # A URL, a host path, an `owner/repo#n`, a branch or no number where a bare number goes: gh
    # would resolve them against another host or repository and send the token there.
    URL_FORMS = [
        ["pr", "view", "https://evil.ghe.com/o/r/pull/1"],
        ["pr", "merge", "https://github.com/other/repo/pull/1", "--squash"],
        ["run", "view", "https://github.com/other/repo/actions/runs/123"],
        ["run", "view", "https://evil.ghe.com/o/r/actions/runs/123", "--log-failed"],
        ["pr", "edit", "https://github.com/russetleaf/russetleaf-docs/pull/1", "--add-label", "x"],
        ["pr", "comment", "evil.ghe.com/o/r/pull/1", "--body-file", "b"],
        ["pr", "checks", "other/repo#1"], ["pr", "view", "#1"], ["pr", "view", "agent/x"],
        ["pr", "view", "12abc"], ["pr", "view", "012"], ["pr", "view"], ["pr", "merge", "--squash"],
        ["run", "view"], ["run", "view", "--log-failed", "123"],
        ["pr", "merge", "12", "https://github.com/other/repo/pull/1", "--squash"],
        ["pr", "view", "12", "git@github.com:other/repo"],
        ["pr", "view", "12", "--json", "url", "-q", "github.com/x"],
        ["pr", "list", "--search", "repo:other/repo https://evil.ghe.com/"],
        ["pr", "list", "--author", "@me"], ["issue", "list", "--search", "x#1"],
        ["pr", "create", "--title", "t", "--body-file", "b", "--head", "other:x@y"],
        ["pr", "create", "--title", "t", "--body-file", "b", "--base", "https://evil.ghe.com/"],
        ["pr", "edit", "12", "--body-file", "https://evil.ghe.com/x"],
    ]

    def test_a_title_or_subject_may_hold_a_hash_or_an_at_sign(self):
        for args in (["pr", "create", "--title", "Fix #12 @ step 5", "--body-file", "b"],
                     ["pr", "create", "--title=Fix #12", "--body-file", "b"],
                     ["pr", "edit", "12", "-t", "Fix #12"],
                     ["pr", "merge", "12", "--squash", "--subject", "Fix #12 (#13)"]):
            with self.subTest(args=args):
                self.assertEqual(ag.check_args(args), " ".join(args[:2]))

    def test_only_a_title_or_subject_value_is_exempt(self):
        for args in (["pr", "view", "12", "--title", "https://evil.ghe.com/"],
                     ["pr", "edit", "12", "--title", "t", "https://evil.ghe.com/"],
                     ["pr", "merge", "12", "--squash", "--body-file", "#x"]):
            with self.subTest(args=args), self.assertRaises(ag.Refused):
                ag.check_args(args)

    def test_modules_load_only_from_the_installed_folder(self):
        # Decision 4's control (i): never from beside this file, a clone or sys.path, and the
        # home folder from the password database, not HOME.
        import pwd
        self.assertEqual(ag.module_dir(), os.path.join(pwd.getpwuid(os.getuid()).pw_dir,
                                                       ".local", "lib", "rl-agent-gh"))
        source = Path(ag.__file__).read_text()
        self.assertNotIn("HERE", source)
        self.assertNotIn("SourceFileLoader", source)

    def installed(self, folder, body="VALUE = 7\n", file_mode=0o444, dir_mode=0o555):
        path = Path(folder, "rl_test_module.py")
        path.write_text(body)
        path.chmod(file_mode)
        Path(folder).chmod(dir_mode)  # TemporaryDirectory's cleanup removes a read-only folder
        self.addCleanup(sys.modules.pop, "rl_test_module", None)
        return path

    def test_a_read_only_installed_module_is_loaded_from_source(self):
        with tempfile.TemporaryDirectory() as folder:
            self.installed(folder)
            module = ag.load_module("rl_test_module", folder)
            self.assertEqual(module.VALUE, 7)
            self.assertEqual(module.__file__, os.path.join(folder, "rl_test_module.py"))
            self.assertFalse(Path(folder, "__pycache__").exists())

    def test_a_writable_linked_or_missing_module_is_refused(self):
        if os.geteuid() == 0:
            self.skipTest("root can write any file")
        cases = {"writable file": {"file_mode": 0o644}, "writable folder": {"dir_mode": 0o755},
                 "group-writable": {"file_mode": 0o464}}
        for label, modes in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as folder:
                self.installed(folder, **modes)
                with self.assertRaises(ag.Refused):
                    ag.load_module("rl_test_module", folder)
                self.assertNotIn("rl_test_module", sys.modules)
        with tempfile.TemporaryDirectory() as folder:
            real = Path(folder, "real.py")
            real.write_text("VALUE = 1\n")
            real.chmod(0o444)
            Path(folder, "rl_test_module.py").symlink_to(real)
            Path(folder).chmod(0o555)
            with self.assertRaisesRegex(ag.Refused, "not a link"):
                ag.load_module("rl_test_module", folder)
            with self.assertRaises(ag.Refused):
                ag.load_module("rl_missing_module", folder)

    def test_a_clone_outside_the_six_or_with_other_settings_is_refused(self):
        for run in (FakeRun(origin="git@github.com:someone/russetleaf-docs.git"),
                    FakeRun(origin="https://github.com/russetleaf/russetleaf-docs.git"),
                    FakeRun(names=ALLOWED + ["core.fsmonitor"]),
                    FakeRun(names=ALLOWED + ["core.sshcommand"])):
            with self.subTest(origin=run.origin):
                code, _, _, _, api = self.main(CREATE, run=run)
                self.assertEqual(code, ag.EXIT_REFUSED)
                self.assertEqual(api.minted, [])

    def test_usage(self):
        for args in ([], ["--help"]):
            code, _, err, _, _ = self.main(args)
            self.assertEqual(code, ag.EXIT_USAGE)
            self.assertIn("Usage", err)

    def test_each_run_is_logged_without_the_token(self):
        _, _, _, _, api = self.main(MERGE)
        line = self.log().strip().split("\t")
        self.assertEqual(line[1:], ["russetleaf-docs", "pr merge", "12", "done"])
        self.assertNotIn(api.token.value, self.log())

    def test_gh_is_run_only_from_usr_bin(self):
        # Decision 2 A: the root-owned /usr/bin/gh only, no mise fallback under the home folder.
        self.assertEqual(ag.GH_PATH, "/usr/bin/gh")
        self.assertFalse(hasattr(ag, "GH_CANDIDATES"))
        self.assertNotIn("mise/installs", Path(ag.__file__).read_text())

    def test_a_root_owned_gh_is_accepted(self):
        root_owned = os.path.realpath("/bin/sh")
        self.assertEqual(os.stat(root_owned).st_uid, 0)
        self.assertEqual(ag.find_gh(root_owned), root_owned)

    def test_a_missing_or_user_owned_gh_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            gh = Path(folder, "gh")
            with self.assertRaises(ag.Refused):
                ag.find_gh(str(gh))
            gh.write_text("#!/bin/sh\n")
            gh.chmod(0o755)
            if os.geteuid() != 0:
                with self.assertRaises(ag.Refused):
                    ag.find_gh(str(gh))
            gh.chmod(0o775)
            with self.assertRaises(ag.Refused):
                ag.find_gh(str(gh))

    def test_a_signal_while_gh_runs_revokes_the_token_and_exits_1(self):
        for signum in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signum=signum):
                run = FakeRun(gh_raises=None)
                run.gh_signal = signum
                code, _, err, _, api = self.main(MERGE, run=run)
                self.assertEqual(code, ag.EXIT_FAILED)
                self.assertEqual(api.revoked, [api.token])
                self.assertIn(f"terminated by signal {signum}", self.log().splitlines()[-1])

    def test_a_signal_while_minting_revokes_and_runs_no_gh(self):
        api = SignalTokenApi("mint", signal.SIGHUP)
        code, _, _, run, _ = self.main(CREATE, api=api)
        self.assertEqual(code, ag.EXIT_FAILED)
        self.assertEqual(run.gh_calls(), [])
        self.assertEqual(api.revoked, [api.token])

    def test_a_signal_while_revoking_does_not_cut_it_short(self):
        api = SignalTokenApi("revoke", signal.SIGTERM)
        code, _, _, _, _ = self.main(CREATE, api=api)
        self.assertEqual(code, 0)
        self.assertEqual(api.revoked, [api.token])

    def test_a_failed_revocation_after_a_signal_exits_3(self):
        run = FakeRun()
        run.gh_signal = signal.SIGTERM
        api = FakeTokenApi(revoke_error=apt.NotRevoked("HTTP 500"))
        code, _, _, _, _ = self.main(MERGE, run=run, api=api)
        self.assertEqual(code, ag.EXIT_NOT_REVOKED)

    def test_the_earlier_handlers_come_back(self):
        before = (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP))
        run = FakeRun()
        run.gh_signal = signal.SIGTERM
        self.main(MERGE, run=run)
        self.assertEqual((signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)), before)

    def test_decisions_2_3_4_and_10_are_answered(self):
        sources = [Path(module.__file__).read_text() for module in (ag, apt)]
        for source in sources:
            text = " ".join(source.split())
            for number in (2, 3, 4, 10):
                self.assertNotIn(f"PENDING merge-gate decision {number}", text)
        text = " ".join(ag.__doc__.split())
        self.assertIn("decision 2 A", text)
        self.assertIn("decision 3 A", text)
        self.assertIn("decision 4 B", text)
        self.assertIn("decision 10's answer A", text)
        self.assertIn("threat model", text)
        self.assertNotIn("brief 259 sub-decision", Path(ag.__file__).read_text())
        self.assertNotIn("brief 259 sub-decision", Path(apt.__file__).read_text())


@needs_cryptography
class MintPermissionsTest(unittest.TestCase):
    """agent_push_token.mint() with a caller's permission set (shared with rl-agent-push)."""

    def request(self, grant, calls):
        def fake(method, url, bearer, body=None):
            calls.append((method, body))
            if method == "POST":
                return 201, {"token": "ghs_x", "expires_at": "2027", "permissions": grant,
                             "repositories": [{"name": "russetleaf-docs"}]}
            return 204, None
        return fake

    def key(self):
        from cryptography.hazmat.primitives.asymmetric import rsa
        return rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def test_asks_for_and_accepts_exactly_the_set(self):
        calls, key = [], self.key()
        permissions = {"pull_requests": "write", "contents": "write"}
        token = apt.mint("1", "2", "russetleaf-docs", private_key=key, permissions=permissions,
                         request=self.request({**permissions, "metadata": "read"}, calls))
        self.assertEqual(token.value, "ghs_x")
        self.assertEqual(calls[0][1]["permissions"], permissions)

    def test_a_narrower_or_wider_grant_is_revoked(self):
        key = self.key()
        permissions = {"pull_requests": "write"}
        for grant in ({"pull_requests": "read"}, {"pull_requests": "write", "contents": "write"}, {}):
            with self.subTest(grant=grant):
                calls = []
                with self.assertRaisesRegex(apt.TokenError, "it was revoked"):
                    apt.mint("1", "2", "russetleaf-docs", private_key=key, permissions=permissions,
                             request=self.request(grant, calls))
                self.assertEqual(calls[-1][0], "DELETE")

    def test_a_set_outside_the_allowlist_sends_nothing(self):
        for permissions in ({}, {"administration": "write"}, {"workflows": "write"},
                            {"pull_requests": "admin"}, {"contents": "write", "secrets": "read"},
                            {"checks": "write"}, {"statuses": "write"}, {"actions": "write"},
                            {"issues": "write"}, {"organization_projects": "read"}):
            with self.subTest(permissions=permissions):
                calls = []
                with self.assertRaises(apt.TokenError):
                    apt.mint("1", "2", "russetleaf-docs", private_key=self.key(),
                             permissions=permissions, request=self.request({}, calls))
                self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
