# Postmortem: <what happened>, <YYYY-MM-DD>

<!--
The blameless incident postmortem of ADR 1023 (docs/phase-1-russetleaf-dev/adr/1023-reliability-practice.md),
with the severity and the incident thread of ADR 1046 (docs/phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md).

When one is written (the triggers, set before any incident):
- every SEV1 and SEV2, as ADR 1046 requires;
- every notable drill outside the exercise program's calendar, as ADR 1023 asks (an exercise on the
  calendar is reported with the exercise program's after-action report template instead, docs/exercises.md);
- PENDING the operator (step 8.6 spec, decision 6): any data loss, any manual intervention to restore
  service and any monitoring failure, whatever the severity.

Copy this file to docs/postmortems/<YYYY-MM-DD>-<what-happened>.md, the date the incident started
(New York time) and a few lowercase words joined by hyphens, as the exercise program's
<date>-exercise-<name>.md reports in the same folder are named; for example,
2026-12-27-dns-lookups-after-node-stop.md. Write it within a week of the incident's close, from the
incident thread in #rl-critical, which ADR 1046 makes the timeline. Keep the blameless note below in
every postmortem, and delete these comments.
-->

> [!IMPORTANT]
> This postmortem is blameless. In the words of Google's SRE book, "For a postmortem to be truly blameless, it must focus on identifying the contributing causes of the incident without indicting any individual or team for bad or inappropriate behavior." ([Postmortem Culture](https://sre.google/sre-book/postmortem-culture/)). The causes are looked for in the system, its procedures, its tools and its documents, whether the action that met them was the operator's or a coding agent's.

- **Severity:** SEV1 | SEV2 | drill ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)'s severity levels)
- **Trigger:** <which trigger in the template's list made this postmortem required>
- **Status:** Draft | Final, action items open | Final, action items done
- **Started, detected, resolved:** <YYYY-MM-DD HH:MM>, <HH:MM>, <HH:MM>, New York time ([ADR 1062](../phase-1-russetleaf-dev/adr/1062-time-zones.md)); duration <minutes>
- **Incident thread:** <the Slack permalink to the declaration in `#rl-critical`>
- **Runbooks followed:** <links to the runbooks in `russetleaf-gitops` `docs/runbooks/`, or "none">
- **Written by:** <the operator, and the coding agent if it drafted the text>, on <YYYY-MM-DD>

## Summary

Two or three sentences: what failed, what users saw, how it was detected, how service was restored.

## Impact

- **Users:** what visitors to the site saw (errors, slowness, nothing), and for how long.
- **Data:** any data lost or exposed, or "none"; for personal data, the hand-off to the breach runbook.
- **Error budget:** the share of the month's error budget the incident used, from the SLO dashboards (step 8.1), or "not yet measured" before step 8.1.
- **Redundancy:** what was running without its spare (a node, a database replica, a CoreDNS pod), and for how long.

## Timeline

New York time, from the incident thread; the first row is the first sign of the fault, which may come before the detection.

| Time | Event | Source |
|---|---|---|
| <HH:MM> | <what happened, was found or was decided> | <the thread message, an alert, a log, a dashboard> |

## Root causes

Each contributing cause, with the evidence for it (a log line, a metric, an upstream issue), and why the defenses that should have caught it did not. A cause is a property of the system, a procedure, a tool or a document, never a person.

1. <cause>: <evidence>.

## What went well

- <what worked: an alert that fired, a runbook step that held, redundancy that carried the load>

## What went wrong

- <what did not work, or worked only by chance>

## Action items

Each action has an owner and a due date, and is tracked as an issue or a row in the [improvements list](../phase-1-russetleaf-dev/improvements.md); **Kind** is **prevent** (removes a cause), **detect** (finds it sooner) or **mitigate** (limits its effect).

| Action | Kind | Owner | Due | Tracked in | Status |
|---|---|---|---|---|---|
| <action> | <prevent, detect or mitigate> | <the operator or the coding agent> | <YYYY-MM-DD> | <issue or improvement ID> | <open or done, with the pull request> |

## Changes made

The pull requests that fixed the system, a runbook or another document as a result of this postmortem, and the decision-log rows it led to.
