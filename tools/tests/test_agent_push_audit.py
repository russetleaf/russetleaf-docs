#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for agent_push_audit.py: the keyring, GitHub's API, Slack and healthchecks.io are
stubbed; no network, no keyring, no key."""
import contextlib
import datetime as dt
import io
import json
import os
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_push_audit as audit
import agent_push_token as apt

NOW = dt.datetime(2027, 1, 15, 11, 0, tzinfo=dt.timezone.utc)
SINCE = NOW - dt.timedelta(days=1)
BOT = "russetleaf-agent-push[bot]"
COMMIT = "a" * 40
OTHER = "b" * 40
ZERO = "0" * 40
WEBHOOK = "https://hooks.slack.com/services/T000/B000/" + "x" * 24
PING = "https://hc-ping.com/00000000-0000-0000-0000-000000000000"


def activity(ref="refs/heads/agent/prep-test", kind="push", after=COMMIT, actor=BOT,
             hours_ago=2):
    """One entry of GET /repos/{owner}/{repo}/activity, as GitHub's schema gives it."""
    when = NOW - dt.timedelta(hours=hours_ago)
    return {"id": 1, "node_id": "x", "before": OTHER, "after": after, "ref": ref,
            "timestamp": when.strftime("%Y-%m-%dT%H:%M:%SZ"), "activity_type": kind,
            "actor": None if actor is None else {"login": actor, "type": "Bot"}}


def log_line(repository="russetleaf-docs", branch="agent/prep-test", commit=COMMIT,
             result="pushed"):
    return "\t".join(["2027-01-15T09:00:00Z", repository, branch, commit, result])


def fake_token():
    return "ghs_" + secrets.token_urlsafe(27)


class FakeTokens:
    """Stands in for agent_push_token: records each mint and revocation."""

    TokenError, NotRevoked = apt.TokenError, apt.NotRevoked
    READ_PERMISSIONS = apt.READ_PERMISSIONS
    REPOSITORIES = apt.REPOSITORIES

    def __init__(self, mint_error=None, revoke_error=None):
        self.minted, self.revoked, self.permissions = [], [], []
        self.mint_error, self.revoke_error = mint_error, revoke_error

    def read_app_ids(self):
        return "987654", "12345678"

    def mint(self, app_id, installation_id, repository, permissions=None):
        if self.mint_error:
            raise self.mint_error
        self.permissions.append(permissions)
        token = apt.InstallationToken(fake_token(), repository, "2027-01-15T12:00:00Z")
        self.minted.append(token)
        return token

    def revoke(self, token):
        self.revoked.append(token)
        if self.revoke_error:
            raise self.revoke_error


class FakeActivity:
    """Stands in for audit.get_activity_page: answers per repository, records the bearer."""

    def __init__(self, pages=None, status=200):
        self.pages = pages or {}
        self.status = status
        self.calls = []

    def __call__(self, url, bearer):
        self.calls.append((url, bearer))
        repository = url.split("/repos/russetleaf/")[1].split("/")[0] if "/repos/" in url else ""
        if self.status != 200:
            return self.status, {"message": "Not Found"}, None
        page = self.pages.get(repository, [[]])
        index = int(url.split("page-cursor=")[1]) if "page-cursor=" in url else 0
        following = None
        if index + 1 < len(page):
            following = f"https://api.github.com/repos/russetleaf/{repository}/activity?page-cursor={index + 1}"
        return 200, page[index], following


class FakeSender:
    """Stands in for audit.send: records each POST to Slack or healthchecks.io."""

    def __init__(self, status=200):
        self.status, self.calls = status, []

    def __call__(self, url, data, content_type):
        self.calls.append((url, data, content_type))
        return self.status


def keyring(values=None, returncode=0):
    """A stub for subprocess.run that answers `secret-tool lookup` for the audit's two items."""
    values = {"slack-webhook": WEBHOOK, "healthchecks-ping-url": PING} if values is None else values

    def run(command, **kwargs):
        kind = command[command.index("kind") + 1]
        out = values.get(kind, "").encode()
        return subprocess.CompletedProcess(command, returncode if out else 1, out, b"")
    return mock.Mock(side_effect=run)


class AllowedRef(unittest.TestCase):
    def test_agent_branches_are_allowed_in_every_repository(self):
        for ref in ("refs/heads/agent/prep-6.1-kyverno", "refs/heads/agent/wip/pm-x", "agent/pm-x"):
            with self.subTest(ref=ref):
                self.assertTrue(audit.allowed_ref("russetleaf-docs", ref))

    def test_main_is_allowed_only_in_the_agent_state_repository(self):
        self.assertTrue(audit.allowed_ref("russetleaf-agent-state", "refs/heads/main"))
        self.assertFalse(audit.allowed_ref("russetleaf-docs", "refs/heads/main"))

    def test_other_branches_tags_and_lookalikes_are_not(self):
        for ref in ("refs/heads/prep-x", "refs/tags/v1", "refs/tags/agent/x", "refs/heads/agent",
                    "refs/heads/agent/", "refs/heads/agents/x", "refs/heads/main2", ""):
            with self.subTest(ref=ref):
                self.assertFalse(audit.allowed_ref("russetleaf-agent-state", ref))


class ReadLog(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "agent-push.log")
            Path(path).write_text(text, encoding="utf-8")
            return audit.read_log(path)

    def test_pushed_lines_are_kept_and_failed_ones_are_not(self):
        logged = self.read("\n".join([
            log_line(), log_line(commit=OTHER, result="failed: git push exit 1"),
            log_line(branch="agent/b", result="pushed; revoke failed"), "garbage line", ""]))
        self.assertEqual(logged, {("russetleaf-docs", "agent/prep-test", COMMIT),
                                  ("russetleaf-docs", "agent/b", COMMIT)})

    def test_a_missing_log_is_an_empty_one(self):
        self.assertEqual(audit.read_log("/nonexistent/agent-push.log"), set())


class Findings(unittest.TestCase):
    LOGGED = {("russetleaf-docs", "agent/prep-test", COMMIT)}

    def find(self, entries, repository="russetleaf-docs", logged=None):
        return audit.findings(repository, entries, self.LOGGED if logged is None else logged, SINCE)

    def test_a_logged_push_to_an_agent_branch_is_no_finding(self):
        self.assertEqual(self.find([activity(), activity(kind="branch_creation")]), [])

    def test_other_actors_and_older_entries_are_ignored(self):
        self.assertEqual(self.find([activity(ref="refs/heads/main", actor="operator"),
                                    activity(ref="refs/heads/main", actor=None),
                                    activity(ref="refs/heads/main", hours_ago=30)]), [])

    def test_a_push_outside_agent_branches_is_a_finding(self):
        found = self.find([activity(ref="refs/heads/main")])
        self.assertEqual(len(found), 1)
        self.assertIn("outside agent/**/*", found[0])
        self.assertIn("russetleaf-docs", found[0])

    def test_a_tag_is_a_finding(self):
        self.assertEqual(len(self.find([activity(ref="refs/tags/v1", kind="branch_creation")])), 1)

    def test_a_deletion_or_a_force_push_is_a_finding_even_on_an_agent_branch(self):
        deletion = self.find([activity(kind="branch_deletion", after=ZERO)])
        force = self.find([activity(kind="force_push")])
        self.assertIn("branch_deletion", deletion[0])
        self.assertNotIn("not in the local push log", deletion[0])
        self.assertIn("force_push", force[0])

    def test_a_push_missing_from_the_log_is_a_finding(self):
        found = self.find([activity(after=OTHER)])
        self.assertIn("not in the local push log", found[0])
        self.assertEqual(len(self.find([activity()], logged=set())), 1)
        self.assertEqual(len(self.find([activity()], repository="russetleaf-infra")), 1)

    def test_a_merge_by_the_app_is_a_finding(self):
        for kind in ("pr_merge", "merge_queue_merge"):
            with self.subTest(kind=kind):
                self.assertEqual(len(self.find([activity(ref="refs/heads/main", kind=kind)])), 1)

    def test_main_in_the_agent_state_repository_needs_its_log_line(self):
        logged = {("russetleaf-agent-state", "main", COMMIT)}
        self.assertEqual(self.find([activity(ref="refs/heads/main")], "russetleaf-agent-state",
                                   logged), [])
        self.assertEqual(len(self.find([activity(ref="refs/heads/main", after=OTHER)],
                                       "russetleaf-agent-state", logged)), 1)

    def test_one_finding_per_entry_names_every_problem(self):
        found = self.find([activity(ref="refs/heads/prep-x", kind="force_push", after=OTHER)])
        self.assertEqual(len(found), 1)
        for problem in ("force_push", "outside agent/**/*", "not in the local push log"):
            self.assertIn(problem, found[0])


class ListActivity(unittest.TestCase):
    def test_follows_the_next_links_and_stops_at_the_window(self):
        pages = {"russetleaf-docs": [[activity(hours_ago=1)], [activity(hours_ago=3)],
                                     [activity(hours_ago=40)], [activity(hours_ago=50)]]}
        fake = FakeActivity(pages)
        token = apt.InstallationToken(fake_token(), "russetleaf-docs", None)
        entries = audit.list_activity("russetleaf-docs", token, SINCE, get_page=fake)
        self.assertEqual(len(entries), 2)
        self.assertEqual(len(fake.calls), 3)
        first = fake.calls[0][0]
        self.assertTrue(first.startswith("https://api.github.com/repos/russetleaf/russetleaf-docs/activity?"))
        self.assertIn("per_page=100", first)
        self.assertIn("time_period=week", first)
        self.assertIn("direction=desc", first)
        self.assertNotIn("actor=", first)
        self.assertTrue(all(bearer == token.value for _, bearer in fake.calls))

    def test_an_error_names_the_status_and_not_the_token(self):
        fake = FakeActivity(status=404)
        token = apt.InstallationToken(fake_token(), "russetleaf-docs", None)
        with self.assertRaisesRegex(audit.AuditError, "HTTP 404: Not Found") as caught:
            audit.list_activity("russetleaf-docs", token, SINCE, get_page=fake)
        self.assertNotIn(token.value, str(caught.exception))

    def test_a_page_that_is_not_a_list_is_an_error(self):
        fake = mock.Mock(return_value=(200, {"message": "odd"}, None))
        token = apt.InstallationToken(fake_token(), "russetleaf-docs", None)
        with self.assertRaises(audit.AuditError):
            audit.list_activity("russetleaf-docs", token, SINCE, get_page=fake)

    def test_too_many_pages_is_an_error_not_a_silent_cut(self):
        pages = {"russetleaf-docs": [[activity(hours_ago=1)]] * (audit.MAX_PAGES + 2)}
        token = apt.InstallationToken(fake_token(), "russetleaf-docs", None)
        with self.assertRaisesRegex(audit.AuditError, "pages"):
            audit.list_activity("russetleaf-docs", token, SINCE, get_page=FakeActivity(pages))


class GetActivityPage(unittest.TestCase):
    def test_only_github_api_addresses_are_requested(self):
        with self.assertRaises(audit.AuditError):
            audit.get_activity_page("https://example.com/repos/x/activity", "t")

    def test_the_next_link_is_read_from_the_link_header(self):
        header = ('<https://api.github.com/repositories/1/activity?after=abc>; rel="next", '
                  '<https://api.github.com/repositories/1/activity?before=def>; rel="prev"')
        self.assertEqual(audit.next_link(header), "https://api.github.com/repositories/1/activity?after=abc")
        self.assertIsNone(audit.next_link('<https://api.github.com/x>; rel="prev"'))
        self.assertIsNone(audit.next_link(""))


class ReadSecret(unittest.TestCase):
    def test_reads_each_item_by_its_attributes_with_secret_tool(self):
        run = keyring()
        self.assertEqual(audit.read_secret("slack-webhook", audit.WEBHOOK_PREFIX, run=run), WEBHOOK)
        args, kwargs = run.call_args
        self.assertEqual(args[0], ["/usr/bin/secret-tool", "lookup", "service", "rl-agent-push-audit",
                                   "kind", "slack-webhook"])
        self.assertIs(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(kwargs["env"]["PATH"], "/usr/bin:/bin")

    def test_never_the_app_private_key(self):
        run = keyring()
        audit.read_secret("healthchecks-ping-url", audit.PING_PREFIX, run=run)
        self.assertNotIn("russetleaf-agent-push", run.call_args[0][0])
        self.assertNotIn("private-key", run.call_args[0][0])

    def test_a_missing_item_or_another_address_is_refused_without_showing_it(self):
        with self.assertRaisesRegex(audit.AuditError, "no keyring item"):
            audit.read_secret("slack-webhook", audit.WEBHOOK_PREFIX, run=keyring({}))
        with self.assertRaises(audit.AuditError) as caught:
            audit.read_secret("slack-webhook", audit.WEBHOOK_PREFIX,
                              run=keyring({"slack-webhook": "https://evil.example/hook-secret"}))
        self.assertNotIn("hook-secret", str(caught.exception))
        with self.assertRaisesRegex(audit.AuditError, "libsecret-tools"):
            audit.read_secret("slack-webhook", audit.WEBHOOK_PREFIX,
                              run=mock.Mock(side_effect=FileNotFoundError))


class Message(unittest.TestCase):
    def test_names_the_findings_the_window_and_the_runbook(self):
        text = audit.message(["russetleaf-docs: push to refs/heads/main"], [], SINCE, NOW)
        self.assertIn("1 finding", text)
        self.assertIn("russetleaf-agent-push", text)
        self.assertIn("revoke-agent-push-credential", text)
        self.assertIn("2027-01-14 11:00 UTC", text)

    def test_slack_control_characters_are_escaped(self):
        text = audit.message(["russetleaf-docs: push to refs/heads/agent/<!channel>&x"], [], SINCE, NOW)
        self.assertNotIn("<!channel>", text)
        self.assertIn("&lt;!channel&gt;&amp;x", text)

    def test_errors_are_listed_apart_from_findings(self):
        text = audit.message([], ["russetleaf-infra: HTTP 500"], SINCE, NOW)
        self.assertIn("could not check", text)
        self.assertIn("russetleaf-infra: HTTP 500", text)


class Send(unittest.TestCase):
    def test_only_slack_webhooks_and_healthchecks_pings_are_sent_to(self):
        with self.assertRaises(audit.AuditError):
            audit.send("https://example.com/x", b"{}", "application/json")


class Main(unittest.TestCase):
    def run_main(self, argv=(), tokens=None, activity_pages=None, sender=None, run=None,
                 log_text=None, state_text=None, activity_status=200):
        tokens = tokens or FakeTokens()
        sender = sender or FakeSender()
        get_page = FakeActivity(activity_pages, activity_status)
        run = run or keyring()
        with tempfile.TemporaryDirectory() as home:
            state = Path(home, ".local", "state", "russetleaf")
            state.mkdir(parents=True)
            if log_text is not None:
                (state / "agent-push.log").write_text(log_text, encoding="utf-8")
            if state_text is not None:
                (state / "agent-push-audit.last").write_text(state_text, encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = audit.main(list(argv), tokens=tokens, get_page=get_page, sender=sender,
                                  run=run, environ={"HOME": home}, now=NOW)
            last = state / "agent-push-audit.last"
            saved = last.read_text(encoding="utf-8") if last.exists() else None
            mode = oct(last.stat().st_mode & 0o777) if last.exists() else None
        return code, out.getvalue(), err.getvalue(), tokens, sender, get_page, saved, mode

    def test_a_clean_day_posts_nothing_pings_success_and_saves_the_time(self):
        pages = {"russetleaf-docs": [[activity()]]}
        code, out, err, tokens, sender, get_page, saved, mode = self.run_main(
            activity_pages=pages, log_text=log_line() + "\n")
        self.assertEqual(code, 0, err)
        self.assertEqual([call[0] for call in sender.calls], [PING])
        self.assertEqual(saved.strip(), "2027-01-15T11:00:00Z")
        self.assertEqual(mode, "0o600")
        self.assertEqual(len(tokens.minted), 5)
        self.assertEqual(tokens.revoked, tokens.minted)
        self.assertEqual(tokens.permissions, [apt.READ_PERMISSIONS] * 5)

    def test_a_finding_is_posted_to_slack_and_still_pings_success(self):
        pages = {"russetleaf-gitops": [[activity(ref="refs/heads/main")]]}
        code, out, err, tokens, sender, *_ = self.run_main(activity_pages=pages)
        self.assertEqual(code, 2)
        self.assertEqual([call[0] for call in sender.calls], [WEBHOOK, PING])
        body = json.loads(sender.calls[0][1])
        self.assertIn("russetleaf-gitops", body["text"])
        self.assertIn("outside agent/**/*", body["text"])

    def test_the_window_starts_at_the_last_successful_run_at_most_seven_days_back(self):
        old = activity(ref="refs/heads/main", hours_ago=60)
        pages = {"russetleaf-docs": [[old]]}
        code, *_ = self.run_main(activity_pages=pages, state_text="2027-01-12T11:00:00Z\n")
        self.assertEqual(code, 2)
        code, *_ = self.run_main(activity_pages=pages)
        self.assertEqual(code, 0)
        code, *_ = self.run_main(activity_pages={"russetleaf-docs": [[activity(ref="refs/heads/main",
                                                                               hours_ago=200)]]},
                                 state_text="2026-12-01T00:00:00Z\n")
        self.assertEqual(code, 0)

    def test_an_api_error_posts_it_pings_fail_and_keeps_the_last_time(self):
        code, out, err, tokens, sender, get_page, saved, _ = self.run_main(
            activity_status=500, state_text="2027-01-14T11:00:00Z\n")
        self.assertEqual(code, 1)
        self.assertEqual([call[0] for call in sender.calls], [WEBHOOK, PING + "/fail"])
        self.assertEqual(saved.strip(), "2027-01-14T11:00:00Z")
        self.assertEqual(tokens.revoked, tokens.minted)

    def test_a_token_that_cannot_be_minted_is_an_error(self):
        code, out, err, tokens, sender, *_ = self.run_main(tokens=FakeTokens(
            mint_error=apt.TokenError("GitHub refused the token: HTTP 401")))
        self.assertEqual(code, 1)
        self.assertEqual(sender.calls[-1][0], PING + "/fail")

    def test_a_token_not_revoked_exits_3_and_says_so(self):
        code, out, err, tokens, sender, *_ = self.run_main(tokens=FakeTokens(
            revoke_error=apt.NotRevoked("GitHub did not revoke the token: HTTP 500")))
        self.assertEqual(code, 3)
        self.assertIn("not revoked", json.loads(sender.calls[0][1])["text"])
        self.assertEqual(sender.calls[-1][0], PING + "/fail")

    def test_a_slack_failure_pings_fail(self):
        pages = {"russetleaf-docs": [[activity(ref="refs/heads/main")]]}
        code, out, err, tokens, sender, *_ = self.run_main(activity_pages=pages,
                                                           sender=FakeSender(status=500))
        self.assertEqual(code, 1)
        self.assertEqual(sender.calls[-1][0], PING + "/fail")

    def test_without_the_ping_url_nothing_is_minted(self):
        code, out, err, tokens, sender, *_ = self.run_main(run=keyring({"slack-webhook": WEBHOOK}))
        self.assertEqual(code, 1)
        self.assertEqual(tokens.minted, [])
        self.assertEqual(sender.calls, [])

    def test_dry_run_prints_and_sends_nothing_reads_no_url_and_saves_nothing(self):
        pages = {"russetleaf-docs": [[activity(ref="refs/heads/main")]]}
        run = keyring()
        code, out, err, tokens, sender, get_page, saved, _ = self.run_main(
            ["--dry-run"], activity_pages=pages, run=run)
        self.assertEqual(code, 2)
        self.assertEqual(sender.calls, [])
        run.assert_not_called()
        self.assertIsNone(saved)
        self.assertIn("outside agent/**/*", out)

    def test_no_token_or_url_is_ever_printed_or_posted(self):
        pages = {"russetleaf-docs": [[activity(ref="refs/heads/main")]]}
        code, out, err, tokens, sender, *_ = self.run_main(activity_pages=pages)
        posted = "".join(call[1].decode() for call in sender.calls)
        for token in tokens.minted:
            for text in (out, err, posted):
                self.assertNotIn(token.value, text)
        for text in (out, err, posted):
            self.assertNotIn(WEBHOOK, text)
            self.assertNotIn(PING, text)

    def test_usage_errors_exit_64(self):
        code, *_ = self.run_main(["--bogus"])
        self.assertEqual(code, 64)


if __name__ == "__main__":
    unittest.main()
