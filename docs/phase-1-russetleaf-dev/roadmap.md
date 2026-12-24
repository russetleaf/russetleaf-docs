# Phase 1 roadmap: russetleaf.dev

The milestones for building [Phase 1](plan.md), with target dates, and the actual dates once each is reached. The steps, tiers and estimates come from the plan's [progress checklist](plan.md#progress-checklist); day-to-day work is tracked as GitHub Issues (one per step) grouped into these milestones, on a public GitHub Projects board.

## Assumptions (baseline of 2026-12-01, part-time)

This baseline replaces the earlier one of 2026-12-01, at 60 hours a week, which is kept in Git history (decision log, 2026-12-01). The remaining steps were re-estimated one by one after the first steps took several times their estimates, a new Core step 1.2 was added, and the project became part-time.

- **Start:** **Wednesday, December 2, 2026**.
- **Pace:** about **20 hours a week**, about 3⅓ hours a day over **six days**, with **Saturdays off**; the weekly progress review measures the real pace.
- **Holidays:** no work on Thanksgiving (Thursday, November 25, 2027), **December 24–25** and **December 31–January 1**, each year.
- **Hardware:** all three servers and the ER605 router are on hand, so the cluster starts as soon as the plan reaches it.
- **Remaining work:** every unfinished step counts at its estimate, less the hours already tracked for a step under way (step 1.1: 29–33 estimated, 25 tracked, so 4–8 remain); steps 0.1, 0.2 and 0.3 are done and not counted.
- **Order:** the Core tier first (in plan order), then step 9.3 (the post go-live review of the [improvements list](improvements.md)), then the other Extended steps, then the Advanced steps, as the plan recommends.
- **Estimates:** the plan's focused-hour ranges, as re-estimated on 2026-12-01 (step 2.0 raised by 4 hours on 2026-12-07). **Target** is the date at the midpoint of the estimates; **latest** is the date at the high end. **Start** is the first working day after the previous milestone's target date (M1: the baseline's start); the Projects board's Roadmap view draws each milestone's issues from its start to its latest date.
- **Waiting:** work that waits on someone else (an AWS review, a delivery) is started early enough to be ready when the step that needs it begins; the [lead times](#lead-times) table lists each one. The estimates count no waiting, so a lead time started late costs calendar days the dates above do not show.

## Milestones

| Milestone | Steps | Est. hours | Start | Target | Latest | Actual | Actual hours |
|---|---|---|---|---|---|---|---|
| **M1 Foundations** | 0.1–0.3, 1.1, 1.2, 2.0, 2.1 | 56–88 (0.1–0.3 done) | Wed, Dec 2, 2026 | Tue, Dec 29, 2026 | Wed, Jan 6, 2027 | | |
| **M2 Cluster up** | 2.2 | 30–45 | Wed, Dec 30, 2026 | Wed, Jan 13, 2027 | Thu, Jan 21, 2027 | | |
| **M3 AWS, GitOps and platform services** | 2.1b, 2.3, 2.4, 3.1, 4.1–4.7 | 144–230 | Thu, Jan 14, 2027 | Fri, Mar 19, 2027 | Mon, Apr 12, 2027 | | |
| **M4 WordPress live with staging and promotion** | 5.1–5.7, 5.10, 5.12 | 122–198 | Sat, Mar 20, 2027 | Fri, May 14, 2027 | Mon, Jun 21, 2027 | | |
| **M5 Core tier complete and published** | 6.1, 6.3, 9.2 | 66–105 | Sat, May 15, 2027 | Mon, Jun 14, 2027 | Tue, Jul 27, 2027 | | |
| **M6 Production hardening and operations** | 6.5, 7.1, 9.3, 2.5, 5.8, 5.9, 5.11, 6.2, 6.4, 7.2–7.6, 7.8–7.16, 9.1 | 228–380 | Tue, Jun 15, 2027 | Tue, Sep 28, 2027 | Wed, Dec 8, 2027 | | |
| **M7 Advanced practices; Phase 1 complete** | 7.7, 8.1–8.9 | 146–231 | Wed, Sep 29, 2027 | Sat, Dec 4, 2027 | Tue, Feb 29, 2028 | | |
| **Total remaining** | | **792–1,277** | | | | | |

The whole of Phase 1 is ~827–1,321 hours, steps 0.1–0.3 and the hours already spent on 1.1 included ([plan](plan.md#priorities-and-time-estimates)).

**The first weeks** (at the midpoint of the estimates):

| Dates | Work |
|---|---|
| **Wed, Dec 2 to Thu, Dec 3** | Step 1.1 finished: the step's test, and its issue closed |
| **Thu, Dec 3 to Tue, Dec 15** | Step 1.2: the security policy, risk register, statement of applicability, threat model and supplier register, and the advisory feed |
| **Tue, Dec 15 to Wed, Dec 23** | Step 2.0: the AWS Organization and its accounts ([setup guide](setup/aws-management-account.md)), and IAM Identity Center |
| **Wed, Dec 23 to Tue, Dec 29** | Step 2.1: the OpenTofu state bucket and CI roles |
| **Tue, Dec 29 to Wed, Jan 13** | Step 2.2: Talos on all three nodes, etcd, the virtual IP, Cilium and Argo CD, then hardening and tests |

What each milestone shows when it is done:

- **M1:** accounts, tools, budget alert, the server network with WireGuard access, decisions recorded, the repos, security and risk governance, the AWS Organization and accounts, and the OpenTofu state bucket.
- **M2:** the three-node, highly available Talos cluster with Cilium and Argo CD, hardened and tested.
- **M3:** the organization's security services, the on-premises AWS and Cloudflare resources, the OpenTofu pipeline, the repos' CI guardrails, Argo CD managing everything; storage, secrets and certificates, ingress through the tunnel, monitoring and alerting, MariaDB and Valkey, logging, and OIDC sign-in.
- **M4:** russetleaf.dev live on the custom image and theme, with ci tests, on-demand staging, promotion and the privacy basics.
- **M5:** Kyverno and network policies enforced, the docs polished, and the project published as a finished Core tier. **First complete release.**
- **M6:** the post go-live review of the improvements list, progressive delivery, sandboxing, runtime security, security detections as code, mail and identity monitoring, cost and tracing, keyless AWS access, and the rollback, node-failure and disaster drills.
- **M7:** SLOs and error budgets, DORA metrics, Backstage and a second service, the threat model and control matrix, chaos and postmortems, strategy documents, fleet management, and knowledge sharing (engineering write-ups).

## Lead times

Anything that takes time outside the project's hours, such as an approval, a review by a provider, a delivery or data that has to build up, is started by the step that first makes it possible, not by the step that needs it, as materials are ordered to arrive when the work reaches them. Each one is listed here with the step that starts it and the step that needs it, and a spec's "Check first" list adds a row for any new one it finds.

The dates are not fixed: a faster pace, a re-estimate or a re-baseline can leave too little time between the two steps. So every **weekly progress review** recalculates each open row from that week's forecast, the same one that dates the milestones: the wait is ready on its start step's forecast finish (or on the date it was requested) plus its lead time, and it must be ready by the forecast start of the step that needs it. A row that no longer fits is reported as late, with the days missing, and makes the review's status at least **at risk**; it is then moved to an earlier step, or started at once. For the review to read them, "Starts in" and "Needed by" begin with the step (`Step 7.1, …`), or "Needed by" with "A follow-up" for a reading taken after a step closes, and "Lead time" begins with a number of hours, days or weeks, the longest the wait is expected to take (an assumption where the provider gives none, and said so).

| Item | Starts in | Needed by | Lead time | Status |
|---|---|---|---|---|
| The AWS Organization's account quota raised to 10 ([AWS management account setup guide](setup/aws-management-account.md), Part 1, step 19) | Step 0.1, once the Organization exists | Step 2.0, creating the member accounts | 7 days, assumed: larger requests go to AWS Support, which gives no time | Requested 2026-12-07, a support case open; should have started at step 0.1 (decision log, 2026-12-08). Followed up 2026-12-15; on 2026-12-16 AWS Support replied that it had chased the team handling the request, with no date given; still open on 2026-12-18. On 2026-12-19, with the request still `CASE_OPENED` and Service Quotas showing 10, the Organization accepted all six member accounts (decision log, 2026-12-19); no longer waited on. The support case was resolved on 2026-12-21: the request shows `CASE_CLOSED`, and the applied value stays 10 |
| SES production access for russetleaf.dev in russetleaf-onprem: a new account's SES "sandbox" sends only to verified addresses, per Region | Step 2.3, once the domain identity shows **Verified**, which AWS says gets a request "approved faster" | Step 5.2, before WordPress sends mail to readers | 7 days: "up to 72 hours" for the domain to verify, then AWS Support's "initial response … within 96 hours" | **Done:** requested 2026-12-23 at 13:20 New York time (the domain verified within minutes of its DKIM records), **granted** the same afternoon: 50,000 messages a day, 14 a second, in `us-east-1` |
| The Workspace's Google Cloud organization `russetleaf.dev`, which the OAuth clients' internal audience needs (step 2.3 for Access, then the Dex and WordPress clients) | Step 0.1, once the Workspace exists: "the organization resource will be created for you when you log in to the Google Cloud console" ([Cloudflare Zero Trust setup guide](setup/cloudflare-zero-trust.md), Part 5) | Step 2.3, the Google sign-in for Access | Not documented: "The resource will be provisioned at different times depending on your account status" | Started 2026-12-23 in step 2.3 (missed at step 0.1); **done** the same afternoon: the console reported "Created russetleaf.dev organization and granted" the operator "the organization admin role" at 16:20 New York time, minutes after the first sign-in |
| The first Security Hub CSPM scores, for step 2.1b's test | Step 2.1b, its first session: the standards enabled first, after AWS Config recording, by the AWS CLI until the provider accepts the policy type ([improvement I1-27](improvements.md)) | Step 2.1b's test, the next day | 1 day: checks start "within two hours"; findings can take "up to 24 hours" | Started 2026-12-21 at 22:25 New York time: the policy `SecurityHubCspmStandards` attached to the root; all six other accounts members of Security Tooling in both Regions within minutes, their standards `PENDING`; read on 2026-12-22 (decision log): done |
| Loki's memory and daily log volume, a week after step 4.6 | Step 4.6, when Loki runs | A follow-up a week later, recorded in [ADR 1005](adr/1005-loki-alloy-for-logs.md); step 4.6 closes without it | 7 days of logs | Not started |
| 30 days of events in Loki's `security` tenant, for step 7.15's test ("a security event from 30 days earlier is still searchable") | Step 7.1, which sets the tenant's 90-day retention and sends Falco's events to it | Step 7.15's test | 30 days | Not started |
| The `security` tenant's daily volume and Loki's memory, a week after step 7.15 | Step 7.15 | A follow-up a week later, recorded in [ADR 1058](adr/1058-security-detections-as-code.md); step 7.15 closes without it | 7 days of events | Not started |
| DMARC reports showing only Google and SES as senders, before tightening the policy ([improvement I1-5](improvements.md)) | Step 5.2, when WordPress starts sending through SES | Step 9.3, the post go-live review | 14 days of daily reports | Not started |
| The cost allocation tags activated in the management account (a tag must exist on a resource first) | Step 2.0, where the OUs, policies and permission sets already carry `Env`, `ManagedBy`, `Project` and `Site` | Step 7.3, costs by tag | 1 day: activation can take up to a day to show ([design](design.md)) | Done 2026-12-08 for those four (russetleaf-infra #17); `Stack`, first used in Phase 3, is in that plan's lead times |

## Tracking and reporting

- **Issues:** one per step, created from the plan by `tools/plan_to_issues.py` (see its usage notes), labeled by tier and stage, in the milestone above, with the step's substeps as a checklist and its test as acceptance criteria.
- **Step specs:** before starting a step, write its spec with Claude from [`../specs/TEMPLATE.md`](../specs/TEMPLATE.md); the pull request links the issue and the spec.
- **Time tracking:** Timewarrior records every hour of project work, tagged with the plan step (`timew start 2.0`), or `pm` for work that belongs to no step; time spent waiting is not tracked, as the estimates are focused hours. Two extra tags mark how the hours were spent: `agents` for work done with the prep agent (`timew start 6.1 agents`), and `rework` for redoing something handed over wrong (`timew start 2.0 rework`). The shell prompt shows the step being tracked, or `[no timew]`. Time Claude spends working is project work whether or not the operator is at the keyboard, and time spent waiting for the operator is not: after **15 minutes without keyboard or mouse input and without Claude working**, `scripts/workstation/timew-idle.sh` (run every minute by the systemd user timer `rl-timew-idle.timer`) stops the timer at the later of the last input and the moment Claude finished, and saves its tags. Claude Code's hook `tools/claude_activity_hook.py` records each session as busy (on each message from the operator and each tool call) or done (when Claude ends its reply); a busy session heard from in the last 30 minutes keeps the timer running, and one silent for longer counts as finished at its last activity, so a crashed session cannot keep it running. After a stop, the Claude Code hook starts the saved tags again with the operator's next message; a timer stopped by hand is not resumed with its old tags. When nothing is being tracked and the operator sends Claude project work, the hook has Claude start the timer for the step the work is on and say which tags it started; the operator starts it by hand (`timew start <step>`) only for work that does not involve Claude. For work away from the keyboard, such as building a server, a **hold** keeps the timer running: `scripts/workstation/timew-idle.sh --hold 3h` (at most 12 hours), ended early by `--release` or by the operator's next message.
- **Actuals:** the weekly review sets each step's **Actual hours** on the Projects board from Timewarrior; when a step closes, record its total in the plan's checklist, and fill in this table's **Actual** columns when a milestone closes.
- **Weekly progress review,** every Monday at 09:00 New York time: `tools/progress_report.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs --project 1` (a dry run), checked, then again with `--apply`, which sets the board's Actual hours and posts the board's status update. The report also shows the share of hours tagged `rework`, and compares the performance factor of finished steps that used the prep agent with those that did not, stating how many steps each figure rests on. The **performance factor** counts only the finished steps whose first tracked hour is on or after the baseline date, so each estimate was set before work on it began, and stays 1.0 until three such steps are finished (decision log, 2026-12-07). It also recalculates the open [lead times](#lead-times) from that week's forecast and reports any that no longer fit; the status of each request (a support case, a review) is still checked by hand. The status is **on track** when every milestone's forecast is by its target date, **at risk** when one is after its target date or a lead time no longer fits, and **off track** when one is after its latest date.
- **Milestone retro:** when a milestone closes, add a short note to the plan's decision log: estimated vs actual hours, what took longer and why, and what changes for the next milestone.
- **Re-baselining:** when the weekly review is off track, re-plan the remaining dates here the same week (keep the original baseline in Git history and say so in the decision log), rather than waiting for a milestone to finish late.
