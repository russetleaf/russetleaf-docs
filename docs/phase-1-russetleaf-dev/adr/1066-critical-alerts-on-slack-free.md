# ADR 1066: Critical alerts through Slack's free plan, with a one-minute daily gap

- **Status:** Accepted
- **Date:** 2026-12-09
- **Applies to:** both sites
- **Phase:** 1 (step 0.1). Phase 3's alerts reach `#rl-critical` the same way.

## Context

Critical alerts from both sites, from the heartbeat service (healthchecks.io) and from the uptime checker (Better Stack) post to `#rl-critical`, the only Slack channel that notifies the operator's phone ([Slack and outside monitoring](../setup/slack-and-monitoring.md#part-1-the-slack-workspace)). A critical alert has to wake the operator at any hour.

Slack holds every notification, `#rl-critical` included, outside the member's **notification schedule**: "Outside of those times, notifications will be paused" (Slack, "Pause your Slack notifications"). The schedule offers **Every day**, **Weekdays** or **Custom**, each with a start and an end time. Slack documents no way to turn the schedule off or to allow the full 24 hours, and on the phone an end time of 12:00 AM changes to 12:30 AM, so the widest window the app accepts is 12:00 AM to 11:59 PM. Slack does not document whether a notification held outside the schedule is sent once the window opens; it says only that the member "can review any messages" afterwards, which reads as the message waiting unread with no notification. It does not say whether the end time includes the last minute's seconds.

The only documented way past the schedule for an app's messages is a **VIP**: "specific people, apps, and workflows" whose notifications are always delivered. VIPs are "Available on paid plans" (Slack, "Add contacts as VIPs"); the workspace is on the free plan. A sender's override for an urgent message applies only to direct messages from people.

The heartbeat service and the uptime checker each send one alert when a check changes state, so an alert that raises no notification is seen only when the operator next opens Slack.

## Decision

- **The schedule allows every day from 12:00 AM to 11:59 PM,** the widest the app accepts, and mobile notifications are sent immediately, even while Slack is active on the workstation; the phone lets Slack through its do-not-disturb mode ([setup guide](../setup/slack-and-monitoring.md#part-1-the-slack-workspace)).
- **The remaining gap is accepted:** a critical alert posted between 11:59 PM and 12:00 AM may raise no phone notification, and is then seen when the operator next opens Slack. At one minute in 1,440, about 0.07% of alerts fall in it, on average.
- **Slack Pro, with the bot and the alerting integrations as VIPs,** is recorded as an improvement to consider after go-live ([I1-18](../improvements.md)), and the gap as risk R19 in the [risk register](../../security/risk-register.md).

## Alternatives considered

- **Slack Pro now, with the bot and the integrations as VIPs:** closes the gap with the documented mechanism, but adds a recurring per-member cost for one minute a day before the platform runs any workload; considered again after go-live.
- **A second alert path outside Slack** (for example ntfy, open source, which healthchecks.io supports, and Alertmanager through a webhook): closes the gap and removes Slack as the only path to the phone, but adds a service, an app on the phone, a topic whose name must stay secret on a public server, and a new trust boundary, for the same minute.
- **The uptime checker's own critical phone alerts,** which sound through do-not-disturb: Better Stack's free plan lists only Slack and email alerts; phone and SMS alerts need a paid responder licence.
- **Pushover's emergency priority through healthchecks.io:** repeats until acknowledged, but is a paid app and not open source ([ADR 1053](1053-open-source-tools-by-default.md)), and covers only the heartbeat service.

## Consequences

- Critical alerts notify the phone 23 hours and 59 minutes a day, through the phone's do-not-disturb mode.
- An alert in the last minute of the day may wait until the operator next opens Slack. The step 0.1 check tests the phone notification with do-not-disturb on, outside that minute.
- Any change to the operator's Slack schedule, or a pause, silences `#rl-critical` too; the setup guide says so.

## When to revisit

- At the post-go-live review of the improvements list (step 9.3), with I1-18.
- An alert missed in the gap, or Slack documenting what happens to notifications held outside the schedule.
- Slack offering a schedule that can be turned off, or VIPs on the free plan.
- A second operator, or alerts that must be acknowledged within a set time: a paging service with escalation replaces a single Slack channel.

## References

- Slack: ["Pause your Slack notifications"](https://slack.com/help/articles/214908388-Pause-notifications-with-Do-Not-Disturb), checked 2026-12-09
- Slack: ["Configure your Slack notifications"](https://slack.com/help/articles/201355156-Configure-your-Slack-notifications), checked 2026-12-09
- Slack: ["Add contacts as VIPs"](https://slack.com/help/articles/34963579361683-Add-contacts-as-VIPs), checked 2026-12-09
- Better Stack: ["Pricing"](https://betterstack.com/pricing), checked 2026-12-09
- Healthchecks.io: ["Configuring notifications"](https://healthchecks.io/docs/configuring_notifications/), checked 2026-12-09
