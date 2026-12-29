#!/usr/bin/python3 -I
# This program is licensed under the terms of the GNU General Public License v3.0.
"""rl-agent-push-audit: the daily check of the GitHub App russetleaf-agent-push's pushes.

The agent push credential spec's decision 6, answered A by the operator on 2026-12-29, and its
Approach, item 5: each morning at 06:00 New York time the systemd user timer
rl-agent-push-audit.timer runs this command, which

  1. lists, for each of the App's five repositories, the activity since the last successful run
     (at most seven days, one day on the first run) with GitHub's "List repository activities"
     endpoint, GET /repos/{owner}/{repo}/activity, using a token from the same App limited to
     that one repository and to Contents and Metadata read (agent_push_token.READ_PERMISSIONS),
     revoked as soon as the repository is listed;
  2. keeps the entries whose actor is russetleaf-agent-push[bot], and compares them with the
     local push log that rl-agent-push writes, ~/.local/state/russetleaf/agent-push.log;
  3. posts to Slack's #rl-security, through an incoming webhook, one message listing every
     entry that is a push outside agent/**/* (outside agent/**/* and main in
     russetleaf-agent-state), a deletion or a force push, or a push missing from the log, and
     any repository it could not check; it posts nothing when there is nothing to report;
  4. pings a healthchecks.io check: its plain URL when every repository was checked and the
     message, if any, was posted, its /fail URL otherwise, so a check that stops running, or
     fails, raises healthchecks.io's alert (the dead man's switch).

GitHub, "List repository activities" (https://docs.github.com/en/rest/repos/repos#list-repository-activities),
read 2026-12-29: "Lists a detailed history of changes to a repository, such as pushes, merges,
force pushes, and branch changes,"; activity_type is one of push, force_push, branch_creation,
branch_deletion, pr_merge and merge_queue_merge; `time_period` is one of day, week, month,
quarter and year; `per_page` "max 100"; the cursors come from the Link header. The page names
no permission for an App's token, and does not say whether `actor` takes an App's bot name, so
the command does not use `actor` and filters the entries itself (the spec, decision 6).
Healthchecks.io, "Pinging API" (https://healthchecks.io/docs/http_api/): "HEAD|GET|POST
https://hc-ping.com/<uuid>", and /fail "Signals to Healthchecks.io that the job has failed."

What it reads, and nothing more: the App ID and the installation ID (the keyring item's
attributes) and, through agent_push_token.mint, the App's private key to sign the JWT that asks
for each read-only token, both by the reviewed token module installed beside this file; the
audit's own two keyring items, by `secret-tool lookup service rl-agent-push-audit kind
slack-webhook` and `... kind healthchecks-ping-url`; the push log; its own state file,
~/.local/state/russetleaf/agent-push-audit.last (the time of the last successful run). This
file has no code that reads the App's key: it calls mint() only. No token, webhook URL or ping
URL is ever printed, logged, posted or written to a file; messages name a repository, a ref, a
short commit and an HTTP status only. Requests go only to GitHub's API, Slack's incoming
webhooks (https://hooks.slack.com/services/) and healthchecks.io's pings (https://hc-ping.com/),
through the token module's opener: no proxy from the environment, no redirect, and the system's
own certificates.

Installed by scripts/workstation/setup-ubuntu.sh to ~/.local/bin/rl-agent-push-audit (mode
0555), beside agent_push_token.py, which it loads from its own folder by path.

Usage:
  rl-agent-push-audit              # the timer's run: post findings, ping, save the time
  rl-agent-push-audit --dry-run    # print what it would post; post, ping and save nothing,
                                   # and read neither the webhook nor the ping URL

Exit codes: 0 checked, nothing to report; 1 a repository could not be checked, or the message
or the ping could not be sent; 2 checked, and findings were reported; 3 a token was minted but
could not be revoked (it stays valid until it expires, at most an hour); 64 usage.
"""
import argparse
import datetime as dt
import importlib.util
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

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

OWNER = "russetleaf"
ACTOR = "russetleaf-agent-push[bot]"
MAIN_REPOSITORY = "russetleaf-agent-state"
AGENT_PREFIX = "refs/heads/agent/"
# Entries that change a branch's tip, so that a matching line must be in the push log.
NEEDS_LOG = frozenset({"push", "branch_creation", "force_push", "pr_merge", "merge_queue_merge"})
ALWAYS_REPORTED = frozenset({"branch_deletion", "force_push"})
KEYRING_SERVICE = "rl-agent-push-audit"
WEBHOOK_KIND, PING_KIND = "slack-webhook", "healthchecks-ping-url"
WEBHOOK_PREFIX = "https://hooks.slack.com/services/"
PING_PREFIX = "https://hc-ping.com/"
RUNBOOK = "https://docs.russetleaf.dev/runbooks/revoke-agent-push-credential/"
DEFAULT_WINDOW = dt.timedelta(days=1)
MAX_WINDOW = dt.timedelta(days=7)   # GitHub's time_period=week
PAGE_SIZE = 100                     # the endpoint's maximum
MAX_PAGES = 20
HTTP_TIMEOUT = 30                   # seconds
LOOKUP_TIMEOUT = 30                 # seconds
EXIT_CLEAN, EXIT_ERROR, EXIT_FINDINGS, EXIT_NOT_REVOKED, EXIT_USAGE = 0, 1, 2, 3, 64


class AuditError(Exception):
    """A step of the audit failed. The message never holds a secret."""


def allowed_ref(repository, ref):
    """Whether the App may push this ref: agent/**/* everywhere, and main in the agent-state
    repository (decision 3, and the step 1.2 spec's decision 1)."""
    ref = ref if ref.startswith("refs/") else "refs/heads/" + ref
    if ref.startswith(AGENT_PREFIX) and len(ref) > len(AGENT_PREFIX) and not ref.endswith("/"):
        return True
    return repository == MAIN_REPOSITORY and ref == "refs/heads/main"


def branch_name(ref):
    """Return the branch name of a refs/heads/ ref, as the push log records it."""
    return ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ref


def read_log(path):
    """Return the set of (repository, branch, commit) that rl-agent-push logged as pushed."""
    logged = set()
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                fields = line.rstrip("\n").split("\t")
                if len(fields) == 5 and fields[4].split(";")[0].strip() == "pushed":
                    logged.add((fields[1], fields[2], fields[3]))
    except FileNotFoundError:
        pass
    return logged


def parse_time(value):
    """Return an aware datetime from GitHub's ISO 8601 time, or None."""
    try:
        when = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=dt.timezone.utc)


def findings(repository, entries, logged, since):
    """Return one line per entry by the App since `since` that is a deletion, a force push, a
    push outside the allowed branches or a push missing from the log."""
    found = []
    for entry in entries:
        actor = entry.get("actor") or {}
        when = parse_time(entry.get("timestamp"))
        if actor.get("login") != ACTOR or when is None or when < since:
            continue
        kind, ref, after = entry.get("activity_type", ""), entry.get("ref") or "", entry.get("after") or ""
        problems = []
        if kind in ALWAYS_REPORTED:
            problems.append(kind)
        if not allowed_ref(repository, ref):
            problems.append("outside agent/**/*" + (" and main" if repository == MAIN_REPOSITORY else ""))
        if kind in NEEDS_LOG and (repository, branch_name(ref), after) not in logged:
            problems.append("not in the local push log")
        if problems:
            found.append(f"{repository}: {kind} to {ref} ({after[:12]}) at "
                         f"{when.strftime('%Y-%m-%d %H:%M UTC')}: {'; '.join(problems)}")
    return found


def next_link(header):
    """Return the rel="next" address of a Link header, or None."""
    match = re.search(r'<([^>]+)>\s*;\s*rel="next"', header or "")
    return match.group(1) if match else None


def get_activity_page(url, bearer):
    """GET one page of activity from GitHub's API; return (status, parsed JSON, next address)."""
    if not url.startswith(apt.API + "/"):
        raise AuditError("requests go to GitHub's API only")
    request = urllib.request.Request(url, method="GET", headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {bearer}",
        "X-GitHub-Api-Version": apt.API_VERSION,
        "User-Agent": KEYRING_SERVICE,
    })
    try:
        with apt.OPENER.open(request, timeout=HTTP_TIMEOUT) as response:
            status, raw, link = response.status, response.read(), response.headers.get("Link", "")
    except urllib.error.HTTPError as error:
        status, raw, link = error.code, error.read(), ""
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise AuditError(f"GET activity failed: {type(error).__name__}") from None
    try:
        parsed = json.loads(raw) if raw else None
    except ValueError:
        parsed = None
    return status, parsed, next_link(link)


def list_activity(repository, token, since, get_page=get_activity_page):
    """Return the repository's activity entries back to `since`, newest first, following the
    Link header's next pages; stop at the first entry older than `since`."""
    query = urllib.parse.urlencode({"direction": "desc", "per_page": PAGE_SIZE, "time_period": "week"})
    url = f"{apt.API}/repos/{OWNER}/{repository}/activity?{query}"
    entries = []
    for _ in range(MAX_PAGES):
        status, parsed, following = get_page(url, token.value)
        if status != 200:
            raise AuditError(f"{repository}: GitHub refused the activity list: "
                             f"HTTP {status}{apt.github_message(parsed)}")
        if not isinstance(parsed, list):
            raise AuditError(f"{repository}: the activity list is not a list")
        for entry in parsed:
            when = parse_time(entry.get("timestamp")) if isinstance(entry, dict) else None
            if when is not None and when < since:
                return entries
            if isinstance(entry, dict):
                entries.append(entry)
        if not following:
            return entries
        url = following
    raise AuditError(f"{repository}: more than {MAX_PAGES} pages of activity")


def read_secret(kind, prefix, run=None, environ=None):
    """Return one of the audit's two keyring items (service rl-agent-push-audit), checked to
    start with its service's address; never shown in a message."""
    run = subprocess.run if run is None else run
    command = [apt.SECRET_TOOL, "lookup", "service", KEYRING_SERVICE, "kind", kind]
    try:
        result = run(command, env=apt.secret_tool_env(environ), stdin=subprocess.DEVNULL,
                     capture_output=True, timeout=LOOKUP_TIMEOUT, check=False)
    except FileNotFoundError as error:
        raise AuditError("secret-tool is not installed (package libsecret-tools)") from error
    except subprocess.TimeoutExpired as error:
        raise AuditError("secret-tool did not answer: is the login keyring locked?") from error
    value = (result.stdout or b"").decode("utf-8", "replace").strip()
    if result.returncode != 0 or not value:
        raise AuditError(f"no keyring item with the attributes service={KEYRING_SERVICE} kind={kind}")
    if not value.startswith(prefix) or any(ch.isspace() for ch in value):
        raise AuditError(f"the keyring item kind={kind} is not an address under {prefix}")
    return value


def send(url, data, content_type):
    """POST to a Slack incoming webhook or a healthchecks.io ping; return the HTTP status."""
    if not (url.startswith(WEBHOOK_PREFIX) or url.startswith(PING_PREFIX)):
        raise AuditError("posts go to Slack's webhooks and healthchecks.io's pings only")
    request = urllib.request.Request(url, data=data, method="POST", headers={
        "Content-Type": content_type, "User-Agent": KEYRING_SERVICE})
    try:
        with apt.OPENER.open(request, timeout=HTTP_TIMEOUT) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0


def slack_escape(text):
    """Escape the three characters Slack's message text gives a meaning to."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def message(found, errors, since, now):
    """Return the #rl-security message for the findings and the repositories not checked."""
    window = f"{since.strftime('%Y-%m-%d %H:%M UTC')} to {now.strftime('%Y-%m-%d %H:%M UTC')}"
    lines = [f"Agent push audit, {window}: the GitHub App russetleaf-agent-push"]
    if found:
        lines.append(f"{len(found)} finding(s) in its pushes:")
        lines += [f"- {slack_escape(line)}" for line in found]
    if errors:
        lines.append("The audit could not check:")
        lines += [f"- {slack_escape(line)}" for line in errors]
    lines.append(f"Runbook: {RUNBOOK}")
    return "\n".join(lines)


def read_since(path, now):
    """Return the start of the window: the last successful run, at most seven days back."""
    try:
        with open(path, encoding="utf-8") as handle:
            last = parse_time(handle.read().strip())
    except FileNotFoundError:
        last = None
    if last is None or last > now:
        return now - DEFAULT_WINDOW
    return max(last, now - MAX_WINDOW)


def save_since(path, now):
    """Record this run's time as the next window's start (mode 600, folder 700)."""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(now.strftime("%Y-%m-%dT%H:%M:%SZ") + "\n")


def audit_repositories(tokens, since, logged, get_page):
    """Check each repository with its own read-only token; return (findings, errors, revoked)."""
    found, errors, revoked = [], [], True
    try:
        app_id, installation_id = tokens.read_app_ids()
    except tokens.TokenError as error:
        return [], [f"the App's IDs: {error}"], True
    for repository in sorted(tokens.REPOSITORIES):
        try:
            token = tokens.mint(app_id, installation_id, repository,
                                permissions=tokens.READ_PERMISSIONS)
        except tokens.NotRevoked as error:
            errors.append(f"{repository}: {error}; token not revoked")
            revoked = False
            continue
        except tokens.TokenError as error:
            errors.append(f"{repository}: {error}")
            continue
        try:
            found += findings(repository, list_activity(repository, token, since, get_page),
                              logged, since)
        except AuditError as error:
            errors.append(str(error))
        finally:
            try:
                tokens.revoke(token)
            except tokens.TokenError as error:
                errors.append(f"{repository}: {error}; token not revoked")
                revoked = False
    return found, errors, revoked


def main(argv=None, tokens=None, get_page=get_activity_page, sender=send, run=None,
         environ=None, now=None):
    """Run the audit; return the exit code."""
    parser = argparse.ArgumentParser(prog="rl-agent-push-audit",
                                     description="The daily check of russetleaf-agent-push's pushes.")
    parser.add_argument("--dry-run", action="store_true",
                        help="print what would be posted; post, ping and save nothing")
    try:
        args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit:
        return EXIT_USAGE
    tokens = apt if tokens is None else tokens
    environ = os.environ if environ is None else environ
    now = now or dt.datetime.now(dt.timezone.utc)
    home = environ.get("HOME") or os.path.expanduser("~")
    state_dir = os.path.join(home, ".local", "state", "russetleaf")
    state_path = os.path.join(state_dir, "agent-push-audit.last")
    webhook = ping = None
    if not args.dry_run:
        try:
            ping = read_secret(PING_KIND, PING_PREFIX, run, environ)
            webhook = read_secret(WEBHOOK_KIND, WEBHOOK_PREFIX, run, environ)
        except AuditError as error:
            print(f"rl-agent-push-audit: {error}", file=sys.stderr)
            if ping:
                sender(ping + "/fail", str(error).encode(), "text/plain")
            return EXIT_ERROR
    since = read_since(state_path, now)
    logged = read_log(os.path.join(state_dir, "agent-push.log"))
    found, errors, revoked = audit_repositories(tokens, since, logged, get_page)
    summary = (f"rl-agent-push-audit: {len(found)} finding(s), {len(errors)} error(s) since "
               f"{since.strftime('%Y-%m-%d %H:%M UTC')}")
    if args.dry_run:
        for line in found + errors:
            print(line)
        print(summary)
    else:
        print(summary)
        if found or errors:
            text = message(found, errors, since, now)
            status = sender(webhook, json.dumps({"text": text}).encode(), "application/json")
            if status != 200:
                errors.append(f"Slack refused the message: HTTP {status}")
                print(f"rl-agent-push-audit: Slack refused the message: HTTP {status}", file=sys.stderr)
        suffix = "/fail" if errors else ""
        status = sender(ping + suffix, summary.encode(), "text/plain")
        if status != 200:
            print(f"rl-agent-push-audit: healthchecks.io refused the ping: HTTP {status}", file=sys.stderr)
            errors.append("ping refused")
        if not errors:
            save_since(state_path, now)
    for line in errors:
        print(f"rl-agent-push-audit: {line}", file=sys.stderr)
    if not revoked:
        return EXIT_NOT_REVOKED
    if errors:
        return EXIT_ERROR
    return EXIT_FINDINGS if found else EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(main())
