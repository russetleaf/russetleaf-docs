#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for dora_metrics.py, on fixtures (step 8.2's spec, Tasks): a deployment with and without
a record, a release compare, a squash-merged change, a rollback, an emergency fix, a pull request
from before the labels, and a month with no deployments.

GitHub is replaced by a fake; nothing is fetched."""
import base64
import datetime as dt
import json
import re
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dora_metrics as dm

GITOPS = "russetleaf/russetleaf-gitops"
CODE = "russetleaf/russetleaf-wordpress"
NY = dm.NEW_YORK
CRITICAL = "C0CRIT0001"  # stands for #rl-critical's channel ID
OTHER = "C0DEPL0001"  # stands for another channel, such as #rl-deploys


def opts(**overrides):
    base = dict(dm.DEFAULTS, time_source="record", labels_since=None,
                incident_channel_id=CRITICAL)
    base.update(overrides)
    return base


def fake_get(routes):
    """A getter that answers from `routes`, ignoring the paging parameters."""

    def get(path):
        bare = re.sub(r"[?&]per_page=\d+&page=(\d+)$", "", path)
        page = re.search(r"page=(\d+)$", path)
        if page and page.group(1) != "1":
            return []
        if bare not in routes:
            raise KeyError(bare)
        value = routes[bare]
        if isinstance(value, Exception):
            raise value
        return value

    return get


def commit(sha, date="2027-03-01T00:00:00Z"):
    return {"sha": sha, "commit": {"committer": {"date": date}}}


def kustomization(tag):
    text = f"images:\n  - name: wordpress\n    newTag: \"{tag}\"\n"
    return {"content": base64.b64encode(text.encode()).decode()}


def deployment(number, merged_at, labels=(), title="Promote", body="", record_at=None,
               changes=(), first_commit_at=None, tag="v1.0.0"):
    return {"number": number, "sha": f"sha{number}", "title": title, "body": body,
            "labels": list(labels), "merged_at": merged_at, "record_at": record_at,
            "first_commit_at": first_commit_at, "release_tag": tag, "changes": list(changes)}


class CollectTest(unittest.TestCase):
    """A release compare, a squash-merged change, and a deployment with and without a record."""

    def setUp(self):
        path = "apps/wordpress/overlays/onprem"
        tag_file = "apps/wordpress/overlays/onprem/kustomization.yaml"
        self.routes = {
            # Newest first, as GitHub lists commits.
            f"/repos/{GITOPS}/commits?sha=main&path={path}"
            f"&since=2027-03-01T05:00:00Z": [commit("g2"), commit("g1")],
            # No overlay commit before go-live: the service's first deployment ever.
            f"/repos/{GITOPS}/commits?sha=main&path={path}"
            f"&until=2027-03-01T05:00:00Z&per_page=1": [],
            f"/repos/{GITOPS}/commits/g1/pulls": [
                {"number": 10, "merged_at": "2027-03-02T15:00:00Z", "merge_commit_sha": "g1",
                 "title": "Promote v1.0.0", "body": "", "labels": [{"name": "change"}]}],
            f"/repos/{GITOPS}/commits/g2/pulls": [
                {"number": 11, "merged_at": "2027-03-05T15:00:00Z", "merge_commit_sha": "g2",
                 "title": "Promote v1.1.0", "body": "", "labels": []}],
            f"/repos/{GITOPS}/pulls/10/commits": [commit("p10", "2027-03-02T14:00:00Z")],
            f"/repos/{GITOPS}/pulls/11/commits": [commit("p11", "2027-03-05T14:00:00Z")],
            f"/repos/{GITOPS}/deployments?environment=production&sha=g1": [
                {"created_at": "2027-03-02T15:04:00Z"}],
            f"/repos/{GITOPS}/deployments?environment=production&sha=g2": [],
            f"/repos/{GITOPS}/contents/{tag_file}?ref=g1": kustomization("v1.0.0"),
            f"/repos/{GITOPS}/contents/{tag_file}?ref=g2": kustomization("v1.1.0"),
            # The release compare: three commits, two of them from one pull request.
            f"/repos/{CODE}/compare/v1.0.0...v1.1.0": {"total_commits": 3, "commits": [
                commit("c1"), commit("c2"), commit("c3")]},
            f"/repos/{CODE}/commits/c1/pulls": [{"number": 40, "merged_at": "2027-03-03T00:00:00Z"}],
            f"/repos/{CODE}/commits/c2/pulls": [{"number": 41, "merged_at": "2027-03-04T00:00:00Z"}],
            f"/repos/{CODE}/commits/c3/pulls": [{"number": 41, "merged_at": "2027-03-04T00:00:00Z"}],
            f"/repos/{CODE}/pulls/40/commits": [commit("a", "2027-03-01T10:00:00Z")],
            f"/repos/{CODE}/pulls/41/commits": [commit("b", "2027-03-03T12:00:00Z"),
                                                 commit("c", "2027-03-02T12:00:00Z")],
        }
        go_live = dt.datetime(2027, 3, 1, tzinfo=NY)
        self.records = dm.collect(fake_get(self.routes), opts(), go_live)

    def test_deployments_oldest_first_with_tags(self):
        self.assertEqual([d["number"] for d in self.records], [10, 11])
        self.assertEqual([d["release_tag"] for d in self.records], ["v1.0.0", "v1.1.0"])

    def test_deployment_with_and_without_a_record(self):
        self.assertEqual(self.records[0]["record_at"], "2027-03-02T15:04:00Z")
        self.assertIsNone(self.records[1]["record_at"])
        classified = dm.classify(self.records, opts())
        self.assertEqual([d["time_source"] for d in classified], ["record", "merge"])
        self.assertEqual(dm.iso(classified[1]["time"]), "2027-03-05T15:00:00Z")

    def test_merge_time_only_ignores_records(self):
        classified = dm.classify(self.records, opts(time_source="merge"))
        self.assertEqual([d["time_source"] for d in classified], ["merge", "merge"])

    def test_first_deployment_compares_with_the_tag_before_go_live(self):
        # Production ran v0.9.0 at go-live (overlay commit g0, before it), so the first
        # deployment measured counts the code changes from v0.9.0 to v1.0.0.
        path = "apps/wordpress/overlays/onprem"
        tag_file = "apps/wordpress/overlays/onprem/kustomization.yaml"
        routes = dict(self.routes)
        routes[f"/repos/{GITOPS}/commits?sha=main&path={path}"
               f"&until=2027-03-01T05:00:00Z&per_page=1"] = [commit("g0")]
        routes[f"/repos/{GITOPS}/contents/{tag_file}?ref=g0"] = kustomization("v0.9.0")
        routes[f"/repos/{CODE}/compare/v0.9.0...v1.0.0"] = {"total_commits": 1,
                                                           "commits": [commit("c0")]}
        routes[f"/repos/{CODE}/commits/c0/pulls"] = [
            {"number": 39, "merged_at": "2027-02-27T00:00:00Z"}]
        routes[f"/repos/{CODE}/pulls/39/commits"] = [commit("z", "2027-02-26T12:00:00Z")]
        go_live = dt.datetime(2027, 3, 1, tzinfo=NY)
        records = dm.collect(fake_get(routes), opts(), go_live)
        self.assertEqual(records[0]["changes"],
                         [{"ref": f"{CODE}#39", "first_commit_at": "2027-02-26T12:00:00Z"}])
        self.assertEqual([c["ref"] for c in records[1]["changes"]], [f"{CODE}#40", f"{CODE}#41"])

    def test_release_compare_and_squash_merged_changes(self):
        self.assertEqual(self.records[0]["changes"], [])  # no tag before go-live
        changes = self.records[1]["changes"]
        self.assertEqual([c["ref"] for c in changes], [f"{CODE}#40", f"{CODE}#41"])
        # The earliest committer date of pull request 41's commits.
        self.assertEqual(changes[1]["first_commit_at"], "2027-03-02T12:00:00Z")

    def test_lead_time_from_first_commit(self):
        classified = dm.classify(self.records, opts())
        hours = sorted(s / 3600 for s in dm.lead_times(classified[1]))
        # 40: 03-01 10:00 -> 03-05 15:00; 41: 03-02 12:00 ->; the GitOps pull request: 1 hour.
        self.assertEqual(hours, [1.0, 75.0, 101.0])


class ClassifyTest(unittest.TestCase):
    """A rollback, an emergency fix and a pull request from before the labels."""

    def test_rollback_marks_the_named_deployment_failed(self):
        records = [
            deployment(20, "2027-04-01T12:00:00Z"),
            deployment(21, "2027-04-01T13:30:00Z", labels=["rollback"], title="Revert #20",
                       body="Reverts #20."),
        ]
        first, second = dm.classify(records, opts())
        self.assertTrue(first["failed"])
        self.assertEqual(first["recovery_seconds"], 5400)
        self.assertFalse(second["failed"])
        self.assertFalse(second["rework"])

    def test_emergency_fix_is_rework_and_marks_failure(self):
        body = ("- **Type:** emergency, https://rl.slack.com/archives/C0CRIT0001/p1700000000\n"
                "Fixes the outage from russetleaf-gitops#30.")
        records = [deployment(30, "2027-04-02T12:00:00Z"),
                   deployment(31, "2027-04-02T14:00:00Z", labels=["emergency"], body=body)]
        first, second = dm.classify(records, opts())
        self.assertTrue(first["failed"])
        self.assertEqual(first["recovery_seconds"], 7200)
        self.assertTrue(second["rework"])

    def test_incident_link_alone_is_rework(self):
        records = [deployment(32, "2027-04-03T12:00:00Z",
                              body="See https://rl.slack.com/archives/C0CRIT0001/p1700000001")]
        (only,) = dm.classify(records, opts())
        self.assertTrue(only["rework"])
        self.assertFalse(only["failed"])

    def test_link_to_another_channel_is_not_rework(self):
        records = [deployment(33, "2027-04-03T12:00:00Z",
                              body=f"See https://rl.slack.com/archives/{OTHER}/p1700000002")]
        (only,) = dm.classify(records, opts())
        self.assertFalse(only["rework"])

    def test_channel_id_is_checked(self):
        for bad in ("rl-critical", "C0123", "C0CRIT0001|.*", ""):
            with self.assertRaises(Exception, msg=bad):
                dm.incident_link(bad)

    def test_normal_deployment_ends_the_search(self):
        records = [deployment(40, "2027-04-04T12:00:00Z"),
                   deployment(41, "2027-04-04T13:00:00Z"),
                   deployment(42, "2027-04-04T14:00:00Z", labels=["rollback"], body="Reverts #40")]
        first = dm.classify(records, opts())[0]
        self.assertFalse(first["failed"])

    def test_pull_request_from_before_the_labels(self):
        labels_since = dt.datetime(2027, 4, 10, tzinfo=NY)
        records = [
            deployment(50, "2027-04-05T12:00:00Z"),
            deployment(51, "2027-04-05T12:30:00Z", title='Revert "Promote v1.2.0"',
                       body="Reverts russetleaf/russetleaf-gitops#50"),
            deployment(52, "2027-04-06T12:00:00Z",
                       body="- **Type:** <!-- standard --> emergency (link)"),
            # After the labels exist, a title alone no longer counts.
            deployment(53, "2027-04-11T12:00:00Z", title="Revert something"),
        ]
        classified = dm.classify(records, opts(labels_since=labels_since))
        self.assertEqual([sorted(d["labels"]) for d in classified],
                         [[], ["rollback"], ["emergency"], []])
        self.assertTrue(classified[0]["failed"])
        self.assertTrue(classified[2]["rework"])


class ComputeTest(unittest.TestCase):
    """The monthly periods, the last 30 days, a month with no deployments, and the output."""

    def setUp(self):
        self.records = [
            deployment(60, "2027-03-10T12:00:00Z", first_commit_at="2027-03-10T10:00:00Z"),
            deployment(61, "2027-03-12T12:00:00Z", first_commit_at="2027-03-12T11:00:00Z"),
            deployment(62, "2027-03-12T13:00:00Z", labels=["rollback"], body="Reverts #61",
                       first_commit_at="2027-03-12T12:30:00Z"),
            # April has none.
            deployment(63, "2027-05-03T12:00:00Z", first_commit_at="2027-05-01T12:00:00Z"),
        ]
        self.go_live = dt.datetime(2027, 3, 1, tzinfo=NY)
        self.now = dt.datetime(2027, 5, 20, tzinfo=dt.timezone.utc)
        self.classified = dm.classify(self.records, opts())
        self.periods = dm.compute(self.classified, self.go_live, self.now)

    def test_month_with_no_deployments(self):
        self.assertEqual(self.periods[("month", "2027-04")], {"deployments": 0})

    def test_march(self):
        march = self.periods[("month", "2027-03")]
        self.assertEqual(march["deployments"], 3)
        self.assertEqual(march["failed"], 1)
        self.assertAlmostEqual(march["fail_ratio"], 1 / 3)
        self.assertEqual(march["recovery_median"], 3600)
        self.assertEqual(march["lead_median"], 3600)  # 2 h, 1 h, 0.5 h
        self.assertEqual(march["lead_p90"], 7200)
        self.assertEqual(march["between_median"], (172800 + 3600) / 2)  # 2 days, 1 hour

    def test_may_gap_counts_from_the_last_earlier_deployment(self):
        may = self.periods[("month", "2027-05")]
        self.assertEqual(may["deployments"], 1)
        self.assertEqual(may["between_median"],
                         (dm.parse_time("2027-05-03T12:00:00Z")
                          - dm.parse_time("2027-03-12T13:00:00Z")).total_seconds())

    def test_last_30_days(self):
        window = self.periods[("window", "last_30_days")]
        self.assertEqual(window["deployments"], 1)
        self.assertEqual(window["fail_ratio"], 0)

    def test_month_boundary_in_new_york_time(self):
        # 2027-04-01 02:00 UTC is still March 31 in New York.
        records = [deployment(70, "2027-04-01T02:00:00Z")]
        classified = dm.classify(records, opts())
        periods = dm.compute(classified, self.go_live, self.now)
        self.assertEqual(periods[("month", "2027-03")]["deployments"], 1)
        self.assertEqual(periods[("month", "2027-04")]["deployments"], 0)

    def test_render_names_and_labels(self):
        text = dm.render(self.periods, self.classified, opts(), self.now)
        self.assertIn('rl_dora_deployments{service="wordpress",month="2027-04"} 0', text)
        self.assertIn('rl_dora_deployments{service="wordpress",window="last_30_days"} 1', text)
        self.assertIn('rl_dora_change_lead_time_seconds{service="wordpress",month="2027-03",'
                      'quantile="0.9"} 7200', text)
        self.assertIn('pull_request="russetleaf/russetleaf-gitops#61"', text)
        self.assertIn('time_source="merge"', text)
        self.assertNotIn('month="2027-04"} nan', text.lower())
        self.assertEqual(text.count("# TYPE rl_dora_change_lead_time_seconds gauge"), 1)

    def test_metric_prefix_is_a_parameter(self):
        text = dm.render(self.periods, self.classified, opts(metric_prefix="dora"), self.now)
        self.assertIn("dora_deployments{", text)
        self.assertNotIn("rl_dora_", text)


class ErrorsAndOrderTest(unittest.TestCase):
    """A missing tag file, an API error, a list longer than the page limit, and deployments
    whose record times are in another order than their merge times."""

    TAG_FILE = "apps/wordpress/overlays/onprem/kustomization.yaml"

    def contents_route(self, sha="g1"):
        return f"/repos/{GITOPS}/contents/{self.TAG_FILE}?ref={sha}"

    def http_error(self, code, reason):
        return urllib.error.HTTPError("https://api.github.com/x", code, reason, None, None)

    def test_missing_tag_file_is_no_tag(self):
        get = fake_get({self.contents_route(): self.http_error(404, "Not Found")})
        self.assertIsNone(dm.release_tag_at(get, GITOPS, "g1", self.TAG_FILE,
                                            dm.DEFAULTS["tag_pattern"]))

    def test_rate_limit_raises_rather_than_no_tag(self):
        get = fake_get({self.contents_route(): self.http_error(403, "rate limit exceeded")})
        with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
            dm.release_tag_at(get, GITOPS, "g1", self.TAG_FILE, dm.DEFAULTS["tag_pattern"])

    def test_other_errors_are_not_swallowed(self):
        get = fake_get({})  # an unexpected path raises KeyError in the fake
        with self.assertRaises(KeyError):
            dm.release_tag_at(get, GITOPS, "g1", self.TAG_FILE, dm.DEFAULTS["tag_pattern"])

    def test_paged_stops_on_a_short_page(self):
        pages = {1: [1, 2], 2: [3]}
        get = lambda path: pages[int(path.rsplit("=", 1)[1])]  # noqa: E731
        self.assertEqual(dm.paged(get, "/x", per_page=2, limit=5), [1, 2, 3])

    def test_paged_raises_past_the_page_limit(self):
        get = lambda path: [0, 0]  # noqa: E731 - every page is full
        with self.assertRaisesRegex(RuntimeError, "more than 3 pages"):
            dm.paged(get, "/x", per_page=2, limit=3)

    def test_paged_accepts_a_list_of_exactly_the_limit(self):
        # Three full pages of two, then an empty fourth: the list ended at 6, not cut short.
        pages = {1: [1, 2], 2: [3, 4], 3: [5, 6], 4: []}
        requested = []

        def get(path):
            requested.append(int(path.rsplit("=", 1)[1]))
            return pages[requested[-1]]

        self.assertEqual(dm.paged(get, "/x", per_page=2, limit=3), [1, 2, 3, 4, 5, 6])
        self.assertEqual(requested, [1, 2, 3, 4])

    def compare_pages(self, pages, total):
        """A getter for one compare, answering page n from `pages`, and the pages it was asked."""
        requested = []

        def get(path):
            match = re.fullmatch(rf"/repos/{CODE}/compare/v1\.0\.0\.\.\.v1\.1\.0"
                                 r"\?per_page=(\d+)&page=(\d+)", path)
            self.assertIsNotNone(match, path)  # every request carries per_page and page
            requested.append(int(match.group(2)))
            return {"total_commits": total, "commits": pages.get(requested[-1], [])}

        return get, requested

    def test_compare_pages_through_to_total_commits(self):
        pages = {1: [commit("c1"), commit("c2")], 2: [commit("c3"), commit("c4")],
                 3: [commit("c5")]}
        get, requested = self.compare_pages(pages, total=5)
        commits = dm.compare_commits(get, CODE, "v1.0.0", "v1.1.0", per_page=2)
        self.assertEqual([c["sha"] for c in commits], ["c1", "c2", "c3", "c4", "c5"])
        self.assertEqual(requested, [1, 2, 3])

    def test_compare_stops_at_total_commits_on_a_full_page(self):
        pages = {1: [commit("c1"), commit("c2")], 2: [commit("c3"), commit("c4")]}
        get, requested = self.compare_pages(pages, total=4)
        self.assertEqual(len(dm.compare_commits(get, CODE, "v1.0.0", "v1.1.0", per_page=2)), 4)
        self.assertEqual(requested, [1, 2])

    def test_compare_cut_short_of_total_commits_raises(self):
        # GitHub's cap of 250 commits without paging, or any short list: fewer than total.
        get, _ = self.compare_pages({1: [commit("c1"), commit("c2")], 2: [commit("c3")]},
                                    total=300)
        with self.assertRaisesRegex(RuntimeError, "returned 3 of its 300 commits"):
            dm.compare_commits(get, CODE, "v1.0.0", "v1.1.0", per_page=2)

    def test_compare_past_the_page_limit_raises(self):
        get, _ = self.compare_pages({n: [commit(f"c{n}a"), commit(f"c{n}b")]
                                     for n in range(1, 10)}, total=18)
        with self.assertRaisesRegex(RuntimeError, "returned 6 of its 18 commits"):
            dm.compare_commits(get, CODE, "v1.0.0", "v1.1.0", per_page=2, limit=3)

    def test_compare_without_total_commits_raises(self):
        get = lambda path: {"commits": [commit("c1")]}  # noqa: E731
        with self.assertRaisesRegex(RuntimeError, "no total_commits"):
            dm.compare_commits(get, CODE, "v1.0.0", "v1.1.0")

    def test_changes_between_reads_every_page(self):
        pages = {n: [commit(f"c{n}")] * 100 for n in (1, 2)}
        pages[3] = [commit("c3")]
        get, requested = self.compare_pages(pages, total=201)
        pulls = {f"/repos/{CODE}/commits/c{n}/pulls": [] for n in (1, 2, 3)}

        def routed(path):
            return pulls[path] if path in pulls else get(path)

        changes = dm.changes_between(routed, CODE, "v1.0.0", "v1.1.0")
        self.assertEqual(requested, [1, 2, 3])
        self.assertEqual(len(changes), 201)  # commits with no pull request count one each

    def test_previous_deployment_is_the_latest_by_time(self):
        # Merged 80 then 81, but 81's record comes first: by time, 80 is the last in March.
        records = [
            deployment(80, "2027-03-10T12:00:00Z", record_at="2027-03-20T12:00:00Z"),
            deployment(81, "2027-03-11T12:00:00Z", record_at="2027-03-15T12:00:00Z"),
            deployment(82, "2027-04-05T12:00:00Z"),
        ]
        classified = dm.classify(records, opts())
        periods = dm.compute(classified, dt.datetime(2027, 3, 1, tzinfo=NY),
                             dt.datetime(2027, 4, 30, tzinfo=dt.timezone.utc))
        self.assertEqual(periods[("month", "2027-03")]["between_median"], 5 * 86400)
        self.assertEqual(periods[("month", "2027-04")]["between_median"],
                         (dm.parse_time("2027-04-05T12:00:00Z")
                          - dm.parse_time("2027-03-20T12:00:00Z")).total_seconds())


class MainTest(unittest.TestCase):
    """The command line, from a records file, without GitHub."""

    def test_records_in_to_output(self):
        records = [deployment(80, "2027-03-10T12:00:00Z", record_at="2027-03-10T12:03:00Z"),
                   deployment(79, "2027-02-10T12:00:00Z")]  # before go-live: left out
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp, "records.json"), Path(tmp, "dora.prom")
            source.write_text(json.dumps(records), encoding="utf-8")
            code = dm.main(["--go-live", "2027-03-01", "--incident-channel-id", CRITICAL,
                            "--records-in", str(source),
                            "--output", str(output), "--now", "2027-03-20T00:00:00Z"])
            text = output.read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertIn('rl_dora_deployments{service="wordpress",month="2027-03"} 1', text)
        self.assertIn('time_source="record"', text)
        self.assertNotIn("#79", text)


if __name__ == "__main__":
    unittest.main()
