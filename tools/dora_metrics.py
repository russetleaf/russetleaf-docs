#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""DORA's five software delivery metrics for one service, as a Prometheus text file (step 8.2).

Prep build of Phase 1 step 8.2 (docs/specs/phase-1/8.2-dora-metrics.md). The definitions are
DORA's (https://dora.dev/guides/dora-metrics/), as the spec's "Approach" sets them out:
  - a deployment is a merged pull request on the GitOps repo's `main` that changes the service's
    production overlay; its time is its deployment record (a GitHub deployment in environment
    `production`) or, without one, its merge time, marked `time_source="merge"`
  - its changes are the code repo's pull requests between the release tag the previous
    deployment ran and the one it runs (GitHub's compare of the two tags; with squash merges each
    commit is one pull request), plus the GitOps pull request itself; the first deployment
    measured compares with the tag production ran at --go-live (the last overlay commit before
    it), and only the service's first deployment ever, with no earlier tag, counts no code changes
  - change lead time: from a change's first commit (committer date) to its deployment's time;
    the month's median and 90th percentile
  - deployment frequency: the month's deployments, and the median time between them
  - change fail rate: the share of deployments followed, before the next normal deployment, by a
    deployment labeled `rollback` or `emergency` that names the failed one
  - failed deployment recovery time: from a failed deployment to the one that rolled it back or
    fixed it; the month's median
  - deployment rework rate: the share of deployments labeled `emergency` or linking an incident
    thread (a Slack permalink to `#rl-critical`, where ADR 1046 opens every SEV1 and SEV2;
    Slack's permalinks carry the channel's ID, not its name, so --incident-channel-id is required)
Each run recomputes the whole history from go-live, per calendar month in New York time
(ADR 1062), plus the last 30 days (`window="last_30_days"`); nothing is accumulated.

Pull requests merged before the labels existed (--labels-since) are classified from their
**Type** line ("emergency") and from "Revert" titles instead of labels.

PENDING the operator (spec decisions 1 to 4); each is a parameter, so no answer needs a rewrite:
  - decision 1, where the script runs and how Prometheus gets the file: the script only writes
    --output; the workflow, ScrapeConfig or exporter around it is not built
  - decision 2, the deployment records: --time-source record reads GitHub deployments (2A);
    --time-source merge uses merge times only (2B)
  - decision 3, which services are measured: one service per run (--service, --overlay-path,
    --code-repo); the WordPress site is the default, and B or C would add runs
  - decision 4, the metric names: --metric-prefix (`rl_dora` under 4A, `dora` under 4B)
Also open until step 5.7 merges: where the overlay names the release tag (--tag-file, --tag-pattern).

Reads GitHub's REST API, with a token from GITHUB_TOKEN when set (public repositories need none,
at 60 requests an hour). --records-out saves the collected records as JSON, and --records-in
computes from such a file without calling GitHub.

Usage:
  tools/dora_metrics.py --go-live 2027-03-01 --incident-channel-id <channel-id> --output dora.prom
  tools/dora_metrics.py --go-live 2027-03-01 --incident-channel-id <channel-id> \
      --records-in records.json --output dora.prom
"""
import argparse
import base64
import datetime as dt
import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
API = "https://api.github.com"
WINDOW_DAYS = 30

DEFAULTS = {
    "gitops_repo": "russetleaf/russetleaf-gitops",
    "code_repo": "russetleaf/russetleaf-wordpress",
    "service": "wordpress",
    "overlay_path": "apps/wordpress/overlays/onprem",
    "tag_file": "apps/wordpress/overlays/onprem/kustomization.yaml",
    "tag_pattern": r"newTag:\s*[\"']?(v\d+\.\d+\.\d+)",
    "metric_prefix": "rl_dora",
}

TYPE_LINE = re.compile(r"\*\*Type:\*\*\s*(?:<!--.*?-->\s*)?([A-Za-z]+)")


def parse_time(value):
    """An ISO 8601 time from GitHub (`2027-03-01T12:00:00Z`) as an aware datetime."""
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def iso(value):
    return value.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- Collection from GitHub -------------------------------------------------------------------


def github_getter(token=None):
    """A function that GETs an API path (with query) and returns the decoded JSON."""

    def get(path):
        request = urllib.request.Request(API + path)
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("X-GitHub-Api-Version", "2022-11-28")
        if token:
            request.add_header("Authorization", "Bearer " + token)
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)

    return get


def paged(get, path, per_page=100, limit=50):
    """Every item of a list endpoint, page by page; raises rather than return a list cut short
    when the endpoint still has items after `limit` pages. When every one of the `limit` pages
    is full, one more page is fetched: an empty one confirms the list ended at exactly
    `limit` × `per_page` items."""
    items = []
    joiner = "&" if "?" in path else "?"
    for page in range(1, limit + 1):
        batch = get(f"{path}{joiner}per_page={per_page}&page={page}")
        items.extend(batch)
        if len(batch) < per_page:
            return items
    if not get(f"{path}{joiner}per_page={per_page}&page={limit + 1}"):
        return items
    raise RuntimeError(f"{path}: more than {limit} pages of {per_page} items; the list would be "
                       f"incomplete, so no metrics are computed from it")


def pull_for_commit(get, repo, sha):
    """The merged pull request that introduced a commit on the default branch, or None."""
    pulls = get(f"/repos/{repo}/commits/{sha}/pulls")
    merged = [p for p in pulls if p.get("merged_at")]
    return merged[0] if merged else None


def first_commit_time(get, repo, number):
    """The committer date of a pull request's first commit ("committed to version control")."""
    commits = paged(get, f"/repos/{repo}/pulls/{number}/commits")
    times = [parse_time(c["commit"]["committer"]["date"]) for c in commits]
    return iso(min(times)) if times else None


def release_tag_at(get, repo, sha, tag_file, tag_pattern):
    """The release tag the overlay names at a commit (PENDING step 5.7's overlay layout)."""
    path = urllib.parse.quote(tag_file)
    try:
        content = get(f"/repos/{repo}/contents/{path}?ref={sha}")
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None  # the file does not exist at that commit: no tag
        raise RuntimeError(f"{repo}: reading {tag_file} at {sha} failed with HTTP {error.code} "
                           f"({error.reason}); a rate limit or a token without access gives "
                           f"403") from error
    text = base64.b64decode(content.get("content", "")).decode("utf-8", "replace")
    match = re.search(tag_pattern, text)
    return match.group(1) if match else None


def record_time(get, repo, sha):
    """The earliest GitHub deployment in environment `production` on a commit (decision 2A)."""
    records = get(f"/repos/{repo}/deployments?environment=production&sha={sha}")
    times = [parse_time(r["created_at"]) for r in records]
    return iso(min(times)) if times else None


def compare_commits(get, repo, base, head, per_page=100, limit=50):
    """Every commit of GitHub's compare of two refs, page by page.

    GitHub's "Compare two commits" endpoint limits its list to 250 commits when called without
    `per_page` or `page`, and says to "use a query parameter (per_page or page) to paginate the
    results"; its response is an object whose `total_commits` gives the whole count. So every
    request carries both parameters, pages are read until `total_commits` commits are in hand,
    and a list that ends short of `total_commits`, or a response without it, raises rather than
    return changes cut short."""
    commits, total = [], None
    for page in range(1, limit + 1):
        compare = get(f"/repos/{repo}/compare/{base}...{head}?per_page={per_page}&page={page}")
        if total is None:
            total = compare.get("total_commits")
            if not isinstance(total, int):
                raise RuntimeError(f"{repo}: the compare of {base}...{head} gave no "
                                   f"total_commits, so its commit list cannot be checked whole")
        batch = compare.get("commits", [])
        commits.extend(batch)
        if len(commits) >= total or len(batch) < per_page:
            break
    if len(commits) != total:
        raise RuntimeError(f"{repo}: the compare of {base}...{head} returned {len(commits)} of "
                           f"its {total} commits; the changes would be incomplete, so no metrics "
                           f"are computed from them")
    return commits


def changes_between(get, code_repo, previous_tag, tag):
    """The code repo's pull requests between two release tags, each with its first commit."""
    if not tag or not previous_tag or previous_tag == tag:
        return []
    changes, seen = [], set()
    for commit in compare_commits(get, code_repo, previous_tag, tag):
        pull = pull_for_commit(get, code_repo, commit["sha"])
        if pull is None:
            # A commit with no pull request counts as its own change.
            changes.append({"ref": f"{code_repo}@{commit['sha'][:12]}",
                            "first_commit_at": commit["commit"]["committer"]["date"]})
            continue
        if pull["number"] in seen:
            continue
        seen.add(pull["number"])
        changes.append({"ref": f"{code_repo}#{pull['number']}",
                        "first_commit_at": first_commit_time(get, code_repo, pull["number"])})
    return changes


def release_tag_before(get, opts, since):
    """The release tag production ran at `since`: the tag the overlay names at the last commit
    on the GitOps repo's `main` that changed it before `since`, or None when there is none (the
    service's first deployment ever, which has no earlier release to compare with).

    The spec counts a deployment's changes from "the release tag the previous production
    deployment ran", so the first deployment measured compares with the last one before
    --go-live rather than counting none of its code changes."""
    repo = opts["gitops_repo"]
    path = urllib.parse.quote(opts["overlay_path"])
    commits = get(f"/repos/{repo}/commits?sha=main&path={path}&until={iso(since)}&per_page=1")
    if not commits:
        return None
    return release_tag_at(get, repo, commits[0]["sha"], opts["tag_file"], opts["tag_pattern"])


def collect(get, opts, since):
    """The records of every deployment since `since`, oldest first, as plain JSON-ready dicts."""
    repo = opts["gitops_repo"]
    path = urllib.parse.quote(opts["overlay_path"])
    commits = paged(get, f"/repos/{repo}/commits?sha=main&path={path}&since={iso(since)}")
    deployments, seen = [], set()
    for commit in reversed(commits):
        pull = pull_for_commit(get, repo, commit["sha"])
        if pull is None or pull["number"] in seen:
            continue
        seen.add(pull["number"])
        sha = pull.get("merge_commit_sha") or commit["sha"]
        deployments.append({
            "number": pull["number"],
            "sha": sha,
            "title": pull.get("title") or "",
            "body": pull.get("body") or "",
            "labels": sorted(label["name"] for label in pull.get("labels", [])),
            "merged_at": pull["merged_at"],
            "first_commit_at": first_commit_time(get, repo, pull["number"]),
            "record_at": record_time(get, repo, sha) if opts["time_source"] == "record" else None,
            "release_tag": release_tag_at(get, repo, sha, opts["tag_file"], opts["tag_pattern"]),
        })
    previous_tag = release_tag_before(get, opts, since) if deployments else None
    for deployment in deployments:
        deployment["changes"] = changes_between(get, opts["code_repo"], previous_tag,
                                                deployment["release_tag"])
        previous_tag = deployment["release_tag"] or previous_tag
    return deployments


# --- Classification and computation -----------------------------------------------------------


def effective_labels(deployment, labels_since):
    """`rollback` and `emergency` from labels, or, before the labels existed, from the
    **Type** line and a "Revert" title."""
    labels = set(deployment.get("labels", [])) & {"rollback", "emergency"}
    merged = parse_time(deployment["merged_at"])
    if labels_since is not None and merged < labels_since:
        match = TYPE_LINE.search(deployment.get("body", ""))
        if match and match.group(1).lower() == "emergency":
            labels.add("emergency")
        if deployment.get("title", "").startswith("Revert"):
            labels.add("rollback")
    return labels


def channel_id(value):
    """A Slack channel ID (`C0123ABCD`), checked so it can go into a pattern as it is."""
    if not re.fullmatch(r"[CG][A-Z0-9]{6,}", value):
        raise argparse.ArgumentTypeError(f"not a Slack channel ID: {value!r}")
    return value


def incident_link(incident_channel_id):
    """A pattern matching permalinks to messages in #rl-critical only (ADR 1046's incident
    threads); a link to any other channel is not an incident thread."""
    return re.compile(rf"https://[a-z0-9-]+\.slack\.com/archives/"
                      rf"{re.escape(channel_id(incident_channel_id))}/p\d+")


def references(deployment, number, gitops_repo):
    """Whether a deployment's pull request names the GitOps pull request `number`."""
    body = deployment.get("body", "") + "\n" + deployment.get("title", "")
    name = re.escape(gitops_repo.split("/")[-1])
    patterns = [
        rf"(?<![\w/])#{number}\b",
        rf"{name}#{number}\b",
        rf"{name}/pull/{number}\b",
    ]
    return any(re.search(p, body) for p in patterns)


def classify(deployments, opts):
    """Each deployment with its time, time source, labels, and failure and rework facts."""
    labels_since = opts.get("labels_since")
    incident = incident_link(opts["incident_channel_id"])
    out = []
    for d in sorted(deployments, key=lambda x: x["merged_at"]):
        use_record = opts["time_source"] == "record" and d.get("record_at")
        out.append({
            "source": d,
            "number": d["number"],
            "time": parse_time(d["record_at"] if use_record else d["merged_at"]),
            "time_source": "record" if use_record else "merge",
            "labels": effective_labels(d, labels_since),
            "release_tag": d.get("release_tag") or "",
            "failed": False,
            "recovery_seconds": None,
        })
    for i, d in enumerate(out):
        d["rework"] = ("emergency" in d["labels"]
                       or bool(incident.search(d["source"].get("body", ""))))
        for later in out[i + 1:]:
            if not later["labels"]:
                break  # the next normal deployment ends the search
            if references(later["source"], d["number"], opts["gitops_repo"]):
                d["failed"] = True
                d["recovery_seconds"] = (later["time"] - d["time"]).total_seconds()
                break
    return out


def lead_times(deployment):
    """Seconds from each change's first commit to the deployment's time."""
    sources = list(deployment["source"].get("changes", []))
    if deployment["source"].get("first_commit_at"):
        sources.append({"first_commit_at": deployment["source"]["first_commit_at"]})
    return [(deployment["time"] - parse_time(c["first_commit_at"])).total_seconds()
            for c in sources if c.get("first_commit_at")]


def percentile(values, fraction):
    """The nearest-rank percentile of a non-empty list."""
    ordered = sorted(values)
    rank = max(1, -(-int(fraction * 100) * len(ordered) // 100))
    return ordered[rank - 1]


def summarize(selected, previous=None):
    """The five metrics (and their counts) over a list of classified deployments."""
    result = {"deployments": len(selected)}
    if not selected:
        return result
    leads = [s for d in selected for s in lead_times(d)]
    if leads:
        result["lead_median"] = statistics.median(leads)
        result["lead_p90"] = percentile(leads, 0.9)
    times = ([previous["time"]] if previous else []) + [d["time"] for d in selected]
    gaps = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
    if gaps:
        result["between_median"] = statistics.median(gaps)
    failed = [d for d in selected if d["failed"]]
    rework = [d for d in selected if d["rework"]]
    result["failed"] = len(failed)
    result["rework"] = len(rework)
    result["fail_ratio"] = len(failed) / len(selected)
    result["rework_ratio"] = len(rework) / len(selected)
    if failed:
        result["recovery_median"] = statistics.median(d["recovery_seconds"] for d in failed)
    return result


def months_between(start, end):
    """Each `YYYY-MM` from `start`'s month to `end`'s month, in New York time."""
    year, month = start.astimezone(NEW_YORK).year, start.astimezone(NEW_YORK).month
    last = end.astimezone(NEW_YORK)
    months = []
    while (year, month) <= (last.year, last.month):
        months.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def month_of(moment):
    local = moment.astimezone(NEW_YORK)
    return f"{local.year:04d}-{local.month:02d}"


def compute(classified, go_live, now):
    """Every month since go-live, and the last 30 days, as {period label: summary}."""
    # Sorted by the time compared below: a deployment record can put deployments in another
    # order than their merge times, which `classify` sorts by.
    ordered = sorted(classified, key=lambda d: d["time"])
    periods = {}
    for month in months_between(go_live, now):
        selected = [d for d in ordered if month_of(d["time"]) == month]
        earlier = [d for d in ordered if month_of(d["time"]) < month]
        periods[("month", month)] = summarize(selected, earlier[-1] if earlier else None)
    start = now - dt.timedelta(days=WINDOW_DAYS)
    selected = [d for d in ordered if start <= d["time"] <= now]
    earlier = [d for d in ordered if d["time"] < start]
    periods[("window", "last_30_days")] = summarize(selected, earlier[-1] if earlier else None)
    return periods


# --- Output -----------------------------------------------------------------------------------

METRICS = [
    # (key in a summary, name after the prefix, extra labels, help)
    ("deployments", "deployments", "", "Deployments to production in the period."),
    ("between_median", "time_between_deployments_seconds", "",
     "Median time between deployments in the period."),
    ("lead_median", "change_lead_time_seconds", 'quantile="0.5"',
     "Change lead time, first commit to production."),
    ("lead_p90", "change_lead_time_seconds", 'quantile="0.9"', None),
    ("fail_ratio", "change_fail_ratio", "",
     "Share of deployments that required immediate intervention (0-1)."),
    ("failed", "failed_deployments", "", "Failed deployments in the period."),
    ("recovery_median", "failed_deployment_recovery_time_seconds", "",
     "Median time from a failed deployment to its rollback or fix."),
    ("rework_ratio", "deployment_rework_ratio", "",
     "Share of deployments that were unplanned, from an incident (0-1)."),
    ("rework", "rework_deployments", "", "Rework deployments in the period."),
]


def number(value):
    """A sample value in full precision: an integer when it is whole."""
    value = float(value)
    return str(int(value)) if value.is_integer() else repr(value)


def escape(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def render(periods, classified, opts, now):
    """The Prometheus text exposition (format 0.0.4) of every period and deployment."""
    prefix, service = opts["metric_prefix"], escape(opts["service"])
    lines, described = [], set()
    for key, name, extra, help_text in METRICS:
        metric = f"{prefix}_{name}"
        if metric not in described:
            lines.append(f"# HELP {metric} {help_text}")
            lines.append(f"# TYPE {metric} gauge")
            described.add(metric)
        for (kind, period), summary in periods.items():
            if key not in summary:
                continue
            labels = [f'service="{service}"', f'{kind}="{period}"'] + ([extra] if extra else [])
            lines.append(f"{metric}{{{','.join(labels)}}} {number(summary[key])}")
    info = f"{prefix}_deployment_info"
    lines.append(f"# HELP {info} One series per deployment, with the records it was computed from.")
    lines.append(f"# TYPE {info} gauge")
    for d in classified:
        labels = {
            "service": service,
            "month": month_of(d["time"]),
            "pull_request": f"{opts['gitops_repo']}#{d['number']}",
            "release_tag": escape(d["release_tag"]),
            "time": iso(d["time"]),
            "time_source": d["time_source"],
            "labels": ",".join(sorted(d["labels"])),
            "failed": str(d["failed"]).lower(),
            "rework": str(d["rework"]).lower(),
        }
        text = ",".join(f'{k}="{v}"' for k, v in labels.items())
        lines.append(f"{info}{{{text}}} 1")
    stamp = f"{prefix}_last_run_timestamp_seconds"
    lines.append(f"# HELP {stamp} When the metrics were last computed.")
    lines.append(f"# TYPE {stamp} gauge")
    lines.append(f'{stamp}{{service="{service}"}} {int(now.timestamp())}')
    return "\n".join(lines) + "\n"


# --- Command line -----------------------------------------------------------------------------


def parse_date(value):
    """A date (YYYY-MM-DD) as midnight New York time."""
    return dt.datetime.combine(dt.date.fromisoformat(value), dt.time(), NEW_YORK)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--go-live", required=True, type=parse_date,
                        help="the first day measured (YYYY-MM-DD, New York time)")
    parser.add_argument("--labels-since", type=parse_date,
                        help="the day the emergency and rollback labels were created; earlier "
                             "pull requests are classified from their Type line and title")
    parser.add_argument("--time-source", choices=["record", "merge"], default="record",
                        help="PENDING decision 2: deployment records (2A) or merge times (2B)")
    parser.add_argument("--metric-prefix", default=DEFAULTS["metric_prefix"],
                        help="PENDING decision 4: rl_dora (4A) or dora (4B)")
    parser.add_argument("--service", default=DEFAULTS["service"],
                        help="PENDING decision 3: the service measured in this run")
    parser.add_argument("--gitops-repo", default=DEFAULTS["gitops_repo"])
    parser.add_argument("--code-repo", default=DEFAULTS["code_repo"])
    parser.add_argument("--overlay-path", default=DEFAULTS["overlay_path"])
    parser.add_argument("--tag-file", default=DEFAULTS["tag_file"])
    parser.add_argument("--tag-pattern", default=DEFAULTS["tag_pattern"])
    parser.add_argument("--incident-channel-id", required=True, type=channel_id,
                        help="the Slack channel ID of #rl-critical; only permalinks to it count "
                             "as incident threads")
    parser.add_argument("--now", type=parse_time, help="for tests: the time of the run (ISO 8601)")
    parser.add_argument("--records-in", help="compute from this JSON file instead of GitHub")
    parser.add_argument("--records-out", help="also save the collected records as JSON")
    parser.add_argument("--output", required=True,
                        help="the Prometheus text file to write (PENDING decision 1: how it is "
                             "published)")
    args = parser.parse_args(argv)

    opts = {k: getattr(args, k) for k in (
        "gitops_repo", "code_repo", "service", "overlay_path", "tag_file", "tag_pattern",
        "incident_channel_id", "metric_prefix", "time_source", "labels_since")}
    now = args.now or dt.datetime.now(dt.timezone.utc)

    if args.records_in:
        with open(args.records_in, encoding="utf-8") as handle:
            deployments = json.load(handle)
    else:
        get = github_getter(os.environ.get("GITHUB_TOKEN"))
        deployments = collect(get, opts, args.go_live)
    if args.records_out:
        with open(args.records_out, "w", encoding="utf-8") as handle:
            json.dump(deployments, handle, indent=2)
            handle.write("\n")

    deployments = [d for d in deployments if parse_time(d["merged_at"]) >= args.go_live]
    classified = classify(deployments, opts)
    text = render(compute(classified, args.go_live, now), classified, opts, now)
    with open(args.output, "w", encoding="utf-8") as handle:
        handle.write(text)
    print(f"{len(classified)} deployments since {args.go_live.date()}; wrote {args.output}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
