# Phase 1 roadmap: russetleaf.dev

The milestones for building [Phase 1](plan.md), with target dates, and the actual dates once each is reached. The steps, tiers and estimates come from the plan's [progress checklist](plan.md#progress-checklist); day-to-day work is tracked as GitHub Issues (one per step) grouped into these milestones, on a public GitHub Projects board.

## Assumptions (baseline of 2026-12-01)

This baseline replaces the one of 2026-11-13, which is kept in Git history (decision log, 2026-12-01). Since then, steps 0.1 and 0.3 were finished, and step 1.1 grew to include the guardrails, self-hosted Renovate, the Slack subscriptions and the GitHub Actions policy, which took the time the earlier baseline gave to the AWS Organization and the cluster.

- **Start:** building resumes on **Wednesday, December 2, 2026**.
- **Pace:** about **60 hours a week**, worked as **10 hours a day, six days a week**, with **Saturdays off**.
- **Holidays:** no work on **December 24–25** and **December 31–January 1**.
- **Hardware:** all three servers and the ER605 router are on hand, so the cluster starts as soon as the plan reaches it.
- **Remaining work:** every unfinished step counts at its full estimate, including step 1.1, which is already under way; steps 0.1, 0.2 and 0.3 are done and not counted.
- **Order:** the Core tier first (in plan order), then step 9.3 (the post go-live review of the [improvements list](improvements.md)), then the other Extended steps, then the Advanced steps, as the plan recommends.
- **Estimates:** the plan's focused-hour ranges (expect ±50%). **Target** is the date at the midpoint of the estimates; **latest** is the date at the high end. **Start** is the first working day after the previous milestone's target date (M1: the baseline's start); the Projects board's Roadmap view draws each milestone's issues from its start to its latest date.
- **Not included:** days lost to waiting (AWS approvals, DNS), and the drop in pace that long stretches of 10-hour days usually bring. Plan around the **latest** dates.

## Milestones

| Milestone | Steps | Est. hours | Start | Target | Latest | Actual | Actual hours |
|---|---|---|---|---|---|---|---|
| **M1 Foundations** | 0.1–0.3, 1.1, 2.0, 2.1 | 15–27 (0.1–0.3 done) | Wed, Dec 2, 2026 | Fri, Dec 4, 2026 | Fri, Dec 4, 2026 | | |
| **M2 Cluster up** | 2.2 | 13–19 | Sun, Dec 6, 2026 | Sun, Dec 6, 2026 | Mon, Dec 7, 2026 | | |
| **M3 AWS, GitOps and platform services** | 2.0b, 2.3, 2.4, 3.1, 4.1–4.7 | 62–102 | Mon, Dec 7, 2026 | Tue, Dec 15, 2026 | Fri, Dec 18, 2026 | | |
| **M4 WordPress live with staging and promotion** | 5.1–5.7, 5.10, 5.12 | 56–95 | Wed, Dec 16, 2026 | Sun, Dec 27, 2026 | Mon, Jan 4, 2027 | | |
| **M5 Core tier complete and published** | 6.1, 6.3, 9.2 | 33–49 | Mon, Dec 28, 2026 | Sun, Jan 3, 2027 | Sun, Jan 10, 2027 | | |
| **M6 Production hardening and operations** | 9.3, 2.5, 5.8, 5.9, 5.11, 6.2, 6.4, 6.5, 7.1–7.6, 7.8–7.16, 9.1 | 111–195 | Mon, Jan 4, 2027 | Wed, Jan 20, 2027 | Mon, Feb 1, 2027 | | |
| **M7 Advanced practices; Phase 1 complete** | 7.7, 8.1–8.9 | 89–144 | Thu, Jan 21, 2027 | Wed, Feb 3, 2027 | Thu, Feb 18, 2027 | | |
| **Total remaining** | | **379–631** | | | | | |

The whole of Phase 1 is ~389–650 hours, steps 0.1–0.3 included ([plan](plan.md#priorities-and-time-estimates)).

**The first five working days:**

| Day | Work |
|---|---|
| **Wed, Dec 2** | Step 1.1 finished: the issues and the Projects board, and the step's test; step 2.0 begins: the AWS Organization and its accounts ([setup guide](setup/aws-management-account.md)) |
| **Thu, Dec 3** | Step 2.0 continued: IAM Identity Center and the `aws configure sso` profiles |
| **Fri, Dec 4** | Step 2.1: the OpenTofu state bucket and CI roles; step 2.2 begins: the Talos machine configuration in `russetleaf-infra` |
| **Sun, Dec 6** | Step 2.2: getting the cluster up: Talos on all three nodes, etcd, the virtual IP, Cilium and Argo CD |
| **Mon, Dec 7** | Step 2.2: hardening and testing the cluster |

What each milestone shows when it is done:

- **M1:** accounts, tools, budget alert, the server network with WireGuard access, decisions recorded, the repos, the AWS Organization and accounts, and the OpenTofu state bucket.
- **M2:** the three-node, highly available Talos cluster with Cilium and Argo CD, hardened and tested.
- **M3:** the organization's security services, the on-premises AWS and Cloudflare resources, the OpenTofu pipeline, the repos' CI guardrails, Argo CD managing everything; storage, secrets and certificates, ingress through the tunnel, monitoring and alerting, MariaDB and Valkey, logging, and OIDC sign-in.
- **M4:** russetleaf.dev live on the custom image and theme, with ci tests, on-demand staging, promotion and the privacy basics.
- **M5:** Kyverno and network policies enforced, the docs polished, and the project published as a finished Core tier. **First complete release.**
- **M6:** the post go-live review of the improvements list, progressive delivery, sandboxing, runtime security, security detections as code, mail and identity monitoring, cost and tracing, keyless AWS access, and the rollback, node-failure and disaster drills.
- **M7:** SLOs and error budgets, DORA metrics, Backstage and a second service, the threat model and control matrix, chaos and postmortems, strategy documents, fleet management, and knowledge sharing (engineering write-ups).

## Tracking and reporting

- **Issues:** one per step, created from the plan by `tools/plan_to_issues.py` (see its usage notes), labeled by tier and stage, in the milestone above, with the step's substeps as a checklist and its test as acceptance criteria.
- **Step specs:** before starting a step, write its spec with Claude from [`../specs/TEMPLATE.md`](../specs/TEMPLATE.md); the pull request links the issue and the spec.
- **Time tracking:** Timewarrior records every hour of project work, tagged with the plan step (`timew start 2.0`), or `pm` for work that belongs to no step; time spent waiting is not tracked, as the estimates are focused hours. The shell prompt shows the step being tracked, or `[no timew]`.
- **Actuals:** the weekly review sets each step's **Actual hours** on the Projects board from Timewarrior; when a step closes, record its total in the plan's checklist, and fill in this table's **Actual** columns when a milestone closes.
- **Weekly progress review,** every Monday at 09:00 New York time: `tools/progress_report.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs --project 1` (a dry run), checked, then again with `--apply`, which sets the board's Actual hours and posts the board's status update. The status is **on track** when every milestone's forecast is by its target date, **at risk** when one is after its target date, and **off track** when one is after its latest date.
- **Milestone retro:** when a milestone closes, add a short note to the plan's decision log: estimated vs actual hours, what took longer and why, and what changes for the next milestone.
- **Re-baselining:** when the weekly review is off track, re-plan the remaining dates here the same week (keep the original baseline in Git history and say so in the decision log), rather than waiting for a milestone to finish late.
