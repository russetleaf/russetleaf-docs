# Phase 2 roadmap: AI post summaries and MLOps

The milestones for building [Phase 2](plan.md), with target dates, and the actual dates once each is reached. The steps, tiers and estimates come from the plan's [progress checklist](plan.md#progress-checklist); day-to-day work is tracked as GitHub Issues (one per step) grouped into these milestones, on the public GitHub Projects board.

**A draft:** the milestones, their steps and the lead times are written; the dates wait on the operator's answer to [decision 1](#pending-decision) below, so the milestone table shows no dates yet. `tools/plan_to_issues.py` reads each milestone's start and latest dates, so the phase's issues and milestones are created only once the dates are set.

## Assumptions (draft, 2026-12-29)

- **Start:** pending the operator ([decision 1](#pending-decision)). The plan needs "Phase 1's Core tier finished" (milestone M5 of the [Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#milestones)) before Phase 2's first step.
- **Pace:** about **58 hours a week**, about 9⅔ hours a day over **six days**, with **Saturdays off**, as in the [Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#assumptions-re-baselined-2026-12-28-at-about-58-hours-a-week). The weekly progress review measures the real pace.
- **Holidays:** no work on Thanksgiving (Thursday, November 25, 2027), **December 24–25** and **December 31–January 1**, each year.
- **Remaining work:** every unfinished step at its estimate midpoint (the **target**) or its high end (the **latest**), times the performance factor, less the hours already tracked for a step under way.
- **Performance factor: 1.0** in the draft dates. The Phase 1 roadmap's rule keeps the factor at 1.0 until three steps whose first tracked hour is on or after the baseline date are finished (decision log, 2026-12-07); Phase 2 has finished none, and is built with agents ([ADR 2004](adr/2004-agentic-ai-delivery.md)), which Phase 1's factor (0.64 on 2026-12-28) did not measure. The brief below gives what Phase 1's factor would change.
- **Order:** the Core tier first, then the Extended steps, then the Advanced steps, as the plan's [recommended order](plan.md#priorities-and-time-estimates) says: Stage 1, then the Core steps of Stages 2 and 4, then steps 5.1 and 5.3; the fine-tuning steps (4.8–4.10) come last.
- **Estimates:** the plan's focused-hour ranges, not yet re-estimated. The [overview](../overview.md#build-plans-priorities-and-effort) says "Phases 2 and 3 are re-estimated the same way before they start, so their figures here are likely low", and each step's estimate is checked against its spec when the spec is written. **Start** is the first working day after the previous milestone's target date.
- **Waiting:** work that waits on someone else (an AWS review, a provider's approval, data that has to build up) is started early enough to be ready when the step that needs it begins; the [lead times](#lead-times) table lists each one. The estimates count no waiting.

## Milestones

| Milestone | Steps | Est. hours | Start | Target | Latest | Actual | Actual hours |
|---|---|---|---|---|---|---|---|
| **M1 Foundations** | 1.1–1.4 | 13–22 | Pending (decision 1) | Pending (decision 1) | Pending (decision 1) | | |
| **M2 Summaries on russetleaf.dev** | 2.1–2.5 | 21–36 | Pending (decision 1) | Pending (decision 1) | Pending (decision 1) | | |
| **M3 Core tier complete: evaluated and secured** | 4.1–4.3, 5.1, 5.3 | 16–28 | Pending (decision 1) | Pending (decision 1) | Pending (decision 1) | | |
| **M4 Extended: self-hosted model and MLOps lifecycle** | 2.6, 3.1, 3.2, 4.4–4.6, 5.2 | 33–54 | Pending (decision 1) | Pending (decision 1) | Pending (decision 1) | | |
| **M5 Advanced practices; Phase 2 complete** | 4.7–4.10, 5.2b, 5.2c | 64–104 | Pending (decision 1) | Pending (decision 1) | Pending (decision 1) | | |
| **Total** | | **147–244** | | | | | |

The whole of Phase 2 is ~147–244 hours ([plan](plan.md#priorities-and-time-estimates)): the Core tier (M1 to M3) ~50–86, the Extended tier (M4) ~33–54 and the Advanced tier (M5) ~64–104. **Est. hours** are the plan's raw ranges for the milestone's steps.

What each milestone shows when it is done:

- **M1:** the public `russetleaf-llm-summarizer` repo with its checks, the agents' workspace and guardrails, the queues, Bedrock access and budget, `rl-onprem-cp02` as the LLM node, and the WordPress side of the pipeline (the queue plugin, the `wordpress_posts_without_summary` metric and the summary box).
- **M2:** KEDA, the LiteLLM gateway, the summarizer released through staging and promoted, AI summaries appearing on russetleaf.dev's posts within minutes, and the LLM dashboard and alerts.
- **M3:** the evaluation set and scorers, runners for the new repo, the evaluation gate on every pull request and release, the security controls for the AI components, and the Phase 2 documents. **The Core tier, a working, evaluated and secured summary pipeline.**
- **M4:** the burst test, llama.cpp on `rl-onprem-cp02` with the gateway's fallback and canary split, MLflow tracking and registry, guardrails, online evaluation and drift monitoring, and tracing, cost, SLOs and drills for the AI components.
- **M5:** the feedback loop and DVC, fine-tuning on a rented spot GPU, a fine-tuned challenger, drift-triggered retraining pull requests, the AI operations assistant (kagent), and AI diagnosis with remediation proposed as pull requests.

## Pending decision

The milestones and their order above follow the plan; when they start is a schedule decision, which the operator makes (`AGENTS.md`, "The operator decides", category 5). The answer is recorded in the plan's [decision log](plan.md#decision-log), the dates go into the milestone table, and the schedule is frozen as the phase's first baseline (`baselines/<date>.md`, as the [Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#tracking-and-reporting) does).

**Decision 1 of 1: When Phase 2's milestones start**

**The problem:** Phase 2 needs Phase 1's Core tier (Phase 1 milestone M5, target Fri, Jan 22, 2027; latest Thu, Jan 28, 2027), and Phase 1's Extended and Advanced milestones follow it (M6, target Tue, Feb 16, 2027; M7, target Wed, Mar 3, 2027 and latest Thu, Mar 18, 2027). One operator works on both phases, so a Phase 2 milestone placed before Phase 1 finishes moves Phase 1's later milestones by the same working days. The roadmap cannot be dated, nor the phase's issues created, until it is known which comes first.

**The standard:** the Schedule Assessment Guide of the GAO (GAO-16-89G), Best Practice 3: "The schedule should reflect the resources (labor, materials, travel, facilities, equipment, and the like) needed to do the work, whether they will be available when needed, and any funding or time constraints." On resource leveling: "Leveling can be as simple as reassigning work from overallocated resources to underallocated resources or delaying the start date of activities until the required resources are available." ([GAO-16-89G](https://www.gao.gov/assets/d1689G.pdf), read 2026-12-29). The project's own priority, in the [overview](../overview.md#build-plans-priorities-and-effort): "A finished Phase 1 is worth more than three unfinished phases." With one operator, no work can be reassigned, so leveling here means delaying one phase's start until the operator is free.

**Options** (dates at the 58-hour week, six days, Saturdays off, factor 1.0, each milestone starting the first working day after the previous target; at Phase 1's factor of 0.64 each milestone would take about a third less):

- **A. Phase 2 after Phase 1 is complete.** Phase 2 starts the first working day after Phase 1's M7 target. Phase 1's dates do not change. Cost: no extra hours, and Phase 2's running costs (about $3–7 a month for Bedrock tokens, SQS and the power for `rl-onprem-cp02`, from the [design](design.md#running-costs)) start in March 2027. Risk: if Phase 1 runs to its latest dates (M7 latest Thu, Mar 18, 2027), every Phase 2 date moves about 13 working days later; the weekly review shows it. Leaves for later: nothing. Departure: none.

    | Milestone | Start | Target | Latest |
    |---|---|---|---|
    | M1 | Thu, Mar 4, 2027 | Fri, Mar 5, 2027 | Sun, Mar 7, 2027 |
    | M2 | Sun, Mar 7, 2027 | Tue, Mar 9, 2027 | Wed, Mar 10, 2027 |
    | M3 | Wed, Mar 10, 2027 | Fri, Mar 12, 2027 | Fri, Mar 12, 2027 |
    | M4 | Sun, Mar 14, 2027 | Thu, Mar 18, 2027 | Fri, Mar 19, 2027 |
    | M5 | Fri, Mar 19, 2027 | Mon, Mar 29, 2027 | Wed, Mar 31, 2027 |

- **B. All of Phase 2 straight after Phase 1's Core tier.** Phase 2 starts the first working day after Phase 1's M5 target, and Phase 1's M6 and M7 move about 22 working days (about three and a half weeks) later, M7's target to about the end of March 2027. Cost: no extra hours; the running costs start in late January 2027; Phase 1 needs a re-baseline. Risk: step 9.3's review of the Phase 1 improvements list after go-live, and Phase 1's production hardening (runtime security, detections, drills), wait about three and a half weeks more while the site is live. Leaves for later: Phase 1's M6 and M7. Departure: from the [Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#assumptions-re-baselined-2026-12-28-at-about-58-hours-a-week)'s order ("the Core tier first (in plan order), then step 9.3 ..., then the other Extended steps, then the Advanced steps") and its baseline of 2026-12-28.

    | Milestone | Start | Target | Latest |
    |---|---|---|---|
    | M1 | Sun, Jan 24, 2027 | Mon, Jan 25, 2027 | Tue, Jan 26, 2027 |
    | M2 | Tue, Jan 26, 2027 | Thu, Jan 28, 2027 | Fri, Jan 29, 2027 |
    | M3 | Fri, Jan 29, 2027 | Mon, Feb 1, 2027 | Mon, Feb 1, 2027 |
    | M4 | Tue, Feb 2, 2027 | Sun, Feb 7, 2027 | Mon, Feb 8, 2027 |
    | M5 | Mon, Feb 8, 2027 | Wed, Feb 17, 2027 | Fri, Feb 19, 2027 |

- **C. Phase 2's Core tier after Phase 1's Core tier, the rest after Phase 1.** Phase 2's M1 to M3 start the first working day after Phase 1's M5 target; Phase 1's M6 and M7 then move about 8 working days later (M7's target to about Fri, Mar 12, 2027), and Phase 2's M4 and M5 follow M7. Cost: no extra hours; the running costs start in late January 2027; Phase 1 needs a re-baseline. Risk: as B, for 8 working days instead of 22. Leaves for later: Phase 2's Extended and Advanced tiers, which end on the same dates as in A. Departure: from the Phase 1 roadmap's order and its baseline of 2026-12-28, as B.

    | Milestone | Start | Target | Latest |
    |---|---|---|---|
    | M1 | Sun, Jan 24, 2027 | Mon, Jan 25, 2027 | Tue, Jan 26, 2027 |
    | M2 | Tue, Jan 26, 2027 | Thu, Jan 28, 2027 | Fri, Jan 29, 2027 |
    | M3 | Fri, Jan 29, 2027 | Mon, Feb 1, 2027 | Mon, Feb 1, 2027 |
    | M4 | Sun, Mar 14, 2027 | Thu, Mar 18, 2027 | Fri, Mar 19, 2027 |
    | M5 | Fri, Mar 19, 2027 | Mon, Mar 29, 2027 | Wed, Mar 31, 2027 |

**Recommendation: A.** With one operator, leveling as the GAO describes it means "delaying the start date of activities until the required resources are available", and A does that without moving any Phase 1 date or departing from its baseline, in keeping with the overview's priority on a finished Phase 1. Every option finishes both phases at about the same time, the end of March 2027, so B and C buy only an earlier start for Phase 2, at the cost of Phase 1's hardening of a live site. The dates are re-estimated with the plan's steps before the phase starts, as the overview says, and recalculated at each weekly review.

## Baseline comparison

None yet: the first baseline is frozen as `baselines/<date>.md`, with its assumptions, milestone dates and a Gantt chart, once the operator has answered decision 1, and a comparison table like the [Phase 1 roadmap's](../phase-1-russetleaf-dev/roadmap.md#baseline-comparison) is added here.

## Lead times

Anything that takes time outside the project's hours, such as an approval, a review by a provider or data that has to build up, is started by the step that first makes it possible, not by the step that needs it. Each one is listed here with the step that starts it and the step that needs it, and a spec's "Check first" list adds a row for any new one it finds. These rows were moved from the [plan](plan.md#priorities-and-time-estimates), as it asked once the roadmap was written.

Every **weekly progress review** recalculates each open row from that week's forecast, as in the [Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#lead-times): the wait is ready on its start step's forecast finish (or on the date it was requested) plus its lead time, and it must be ready by the forecast start of the step that needs it. A row that no longer fits is reported as late and makes the review's status at least **at risk**. For the review to read them, "Starts in" and "Needed by" begin with the step (`Step 1.2, …`), and "Lead time" begins with a number of hours, days or weeks, the longest the wait is expected to take (an assumption where the provider gives none, and said so).

| Item | Starts in | Needed by | Lead time | Status |
|---|---|---|---|---|
| Anthropic's first-time use case details for Claude Haiku on Bedrock: AWS says "Anthropic requires first-time customers to submit use case details before invoking a model earlier than Claude Opus 4.7, once per account or once at the organization's management account" ([Bedrock model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html)) | Step 1.1, from the management account, so every account inherits it | Step 1.2's test (`aws bedrock-runtime converse`) | 1 day, assumed: usually granted at once; otherwise the agreement stays pending until AWS emails, with no time given | Not started |
| The G and VT Spot vCPU quota in russetleaf-onprem (AWS's default is **0**) | Step 1.2 | Step 4.8, the first fine-tuning run | 7 days, assumed: an AWS review ("larger requests are submitted to Support"), with no time given | Not started |
| Meta's approval for Llama 3.2 3B on Hugging Face, if it is the chosen model (the model is gated, with each request reviewed by hand; Qwen2.5-3B is not gated) | Step 1.1, when the model is chosen | Step 3.1 | 7 days, assumed: Meta's review, with no time given | Not started; not needed if another model is chosen |
| A week of online evaluation before a challenger is promoted (step 4.9, and each retrained challenger of step 4.10) | Step 4.9, when the challenger is deployed | Step 4.9, its promotion | 1 week | Not started |

## Tracking and reporting

- **Issues:** one per step, created from the plan by `tools/plan_to_issues.py --phase-dir docs/phase-2-ai-mlops --repo russetleaf/russetleaf-docs` (a dry run first), labeled by tier and stage, in the milestones above, once their dates are set.
- **Step specs:** before starting a step, write its spec from [`../specs/TEMPLATE.md`](../specs/TEMPLATE.md) in `docs/specs/phase-2/`; the pull request links the issue and the spec.
- **Time tracking, actual hours, the weekly progress review, milestone retros and re-baselining:** as in the [Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#tracking-and-reporting), with `tools/progress_report.py --phase-dir docs/phase-2-ai-mlops`. Phase 2's step numbers repeat Phase 1's (both have steps 1.1 to 5.3), so how Phase 2's hours are tagged in Timewarrior is settled before its first tracked hour ([improvement I2-6](improvements.md)). The plan's progress checklist adds **Done by** and **Review findings** for the agents ([ADR 2004](adr/2004-agentic-ai-delivery.md)), and each milestone retro has a short section on them.
- **Improvements:** the weekly review checks the **Deferred** rows of the Phase 2 [improvements list](improvements.md) against their **Due** steps and dates.
