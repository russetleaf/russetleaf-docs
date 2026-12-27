# ADR 1062: Time zones: UTC for machine time, New York time for schedules people set

- **Status:** Accepted
- **Date:** 2026-11-30
- **Applies to:** both
- **Phase:** 1, and every later phase

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** GitHub Actions' `schedule` no longer accepts only UTC: "By default, scheduled workflows run in UTC", and a schedule can "optionally specify a timezone using an IANA timezone string for timezone-aware scheduling", as in `timezone: "America/New_York"` beside the `cron` line; in the spring change, a run in a skipped hour moves to the next valid time ([Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), read 2026-12-27). By the operator's decision (1062: A), the weekly workflow schedules in the four repos are written in New York time with that field, at the same local time as their earlier UTC times in winter: OpenSSF Scorecard on Mondays at 01:30, the OpenTofu drift check at 01:00 and the workstation scripts' test at 01:17. Schedules that run at an interval (Renovate every four hours, the advisory feed every hour) need no time zone. GitHub Actions is no longer named as an example of a tool that accepts only UTC.

## Context

Time zones come up in many places: server and node clocks, logs, database timestamps, scheduled jobs (backups, scans, reports, Kubernetes CronJobs, GitHub Actions), update and maintenance windows (Renovate), the workstation, dashboards, and times written in the documents. Without one rule, each is set differently, and times in logs, schedules and documents cannot be compared without converting them. The operator and the site's expected readers are in the eastern United States, whose clocks follow `America/New_York`: Eastern Standard Time (UTC−5) in winter and Eastern Daylight Time (UTC−4) from March to November.

Standard practice separates two questions. Machine time (clocks, logs, timestamps) is kept in UTC almost everywhere, because UTC has no daylight saving changes, so times are never repeated or skipped and sort correctly across systems. For schedules, two practices are common: defining every schedule in UTC, or defining windows that follow people's or users' hours in their local time zone, by its IANA name, which tools such as Renovate, Kubernetes CronJobs and Grafana support for that reason.

## Decision

- **Machine time is UTC:** server and node clocks (Talos, the cluster, AWS), logs, metrics, traces, database timestamps, and timestamps in files and API data. Nothing changes a server's time zone from UTC.
- **Schedules people set are in New York time, `America/New_York`:** update windows (Renovate), backups, maintenance windows, scans, reports, Kubernetes CronJobs (their `timeZone` field), and Slack reminders, so a window stays at the same local time all year. Always the IANA name `America/New_York`, never a fixed offset or "EST", which is UTC−5 all year and so wrong in summer.
- **Where a tool accepts only UTC,** the schedule is written in UTC with a comment giving its New York time, and the window is chosen wide enough that the one-hour shift at each daylight saving change does not matter.
- **What people read is shown in New York time:** the workstation's time zone (set in the [workstation install guide](../setup/workstation-install.md)), Grafana's dashboards (which convert the stored UTC timestamps), and times written in the documents, given as New York time (for example, "Mondays 00:00 to 06:00 New York time"). A time copied from a log or an API stays in UTC and says so.

## Alternatives considered

- **UTC for everything, schedules included:** one time zone with no conversions, common in large and global organizations. But a fixed UTC window moves by an hour in local time twice a year (03:00 to 06:00 EST is 08:00 to 11:00 UTC, which is 04:00 to 07:00 EDT in summer), and every schedule needs converting before people can read it, for a project whose operator and readers are in one time zone.
- **New York time for everything, machine time included:** consistent with what people read, but logs and timestamps would repeat an hour every November and skip one every March, logs from AWS (which uses UTC) and the cluster would not line up, and several systems (Talos, AWS) use UTC regardless.
- **A fixed offset (EST, UTC−5) for schedules:** never changes, but is an hour off local time for most of the year.

## Consequences

- Logs, metrics and data sort and compare correctly across AWS and on premises; nothing in them changes with daylight saving.
- Windows people care about stay at the same local time all year, without editing them twice a year.
- Two time zones are in use, so every time written down says which it is: New York time for schedules and documents, UTC for logs and data.
- A schedule in a tool that accepts only UTC shifts by an hour in local time at each daylight saving change; its comment says so.

## When to revisit

- The site's readers or the people running it move mainly to another time zone: change `America/New_York` to theirs.
- The project gains people in several time zones: consider UTC for every schedule.

## References

- IANA: ["Time Zones"](https://www.iana.org/time-zones), checked 2026-12-27
- Kubernetes: ["CronJob"](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/), checked 2026-12-27
- Renovate: ["Configuration Options"](https://docs.renovatebot.com/configuration-options/#timezone), checked 2026-12-27
- GitHub: ["Events that trigger workflows"](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), checked 2026-12-27
- Grafana Labs: ["Modify dashboard settings"](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/), checked 2026-12-27
