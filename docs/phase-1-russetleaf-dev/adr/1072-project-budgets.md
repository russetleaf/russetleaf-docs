# ADR 1072: Project budgets: an operating budget and a development budget

- **Status:** Accepted
- **Date:** 2027-01-01
- **Applies to:** both
- **Phase:** 1 (outside a plan step: the operator's budget decisions of 2027-01-01). Phases 2 and 3 add their costs to the budget the classification rule below names, and each phase's closing step reviews the development budget (decision 5).

> **Update (2027-01-02):** the AWS Well-Architected practices are now cited and quoted from the current Well-Architected Framework, since the Cost Optimization Pillar whitepaper first quoted says "This whitepaper is for historical reference only and will be deprecated in the future". The practices were renumbered: budgets and forecasts moved from COST01-BP03 to COST01-BP01, the lifecycle of projects from COST02-BP06 to COST01-BP03, and the cost controls of COST02-BP05 are now under COST02-BP03, "Monitor cost proactively". No decision changed. The current COST01-BP01's desired outcomes include automated alerts on budgets, which the development budget does not have: a departure pending the operator's decision, set out under [Enforcement and review](#enforcement-and-review).

## Context

[ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s Update of 2026-12-29 set "a **ceiling of $85 a month across all suppliers**" and said "Every recurring cost is counted", with Phase 3's demo hours as the variable that keeps the total under it. Two recurring costs were in no cost table, no total and under no ceiling:

- **The Claude plan,** Ultra at $200 a month, which the coding agents run on: the largest recurring cost, more than twice the whole ceiling.
- **`rl-verify`'s plan,** ChatGPT Plus at $20 a month on an account used only by the second verifier ([`rl-verify` spec](../../specs/phase-1/rl-verify.md#decisions), decision 5, answered C), inside the $40 monthly line for AI suppliers set by the AI provider evaluation's decision 1, answered B ([pull request #1159](https://github.com/russetleaf/russetleaf-docs/pull/1159)), which kept the Claude plan outside it.

The two kinds of cost behave differently. The $85 exists to keep the variable running cost in check; the build tools are flat, sized by the build's pace rather than by the running system, and end or shrink when the build ends. One ceiling cannot constrain both: raised to hold the build tools, it no longer limits the demo hours; kept at $85 with the build tools outside it, the largest cost is under no limit.

The standards read for the decision:

- FinOps Foundation, Budgeting capability: "Budgets are allocated to budget owners, responsible for a specific scope of work." and "R&D work, purely internal IT systems, and customer-facing systems may be handled in different ways."
- FinOps Foundation, Allocation capability: "Define the need to share any subsets of cost among allocation targets".
- AWS Well-Architected Framework, [COST01-BP01 Establish cloud budgets and forecasts](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost01-bp01.html): among its desired outcomes, "Your finance and technology teams share a common cost vocabulary and review forecast accuracy on a regular cadence."; "Choose a level of granularity for your forecasting, such as organization, individual accounts, environments, products, or custom groupings tied to business units or cost centers, where someone can act on a variance."; and "Budget in ranges anchored to expected usage, and revise as trends and business events change."
- AWS Well-Architected Framework, [COST02-BP03 Monitor cost proactively](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost02-bp03.html): among its desired outcomes, "Your predictable overruns trigger an automated guardrail, not only an alert."; "An alert still waits for a person to act. For the overruns you can define in advance, attach an automated response."; and "Preventive controls belong earlier. Apply an SCP at the workload's account or organizational unit to deny expensive instance families or restrict Regions before the spend happens."
- AWS Well-Architected Framework, [COST01-BP03 Track project lifecycle](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost01-bp03.html): "Track the lifecycle of projects, teams, and environments so you can decommission or resize resources that no longer serve an active need."; and among its desired outcomes, "You have a defined process and cadence for reviewing workloads and retiring resources that are no longer needed."

## Decision

The operator answered decisions 1 to 6 on 2027-01-01 ([decision log](../plan.md#decision-log), 2027-01-01). The project has **two budgets, each with its own ceiling, its own controls and its own line in the monthly review, and one project total that adds them.**

### The classification rule

A cost belongs to the **operating budget** if it would still be paid, at that amount, when no building is going on: it keeps a delivered system running, secure, backed up, monitored and maintained, or improved through the improvements lists. A cost belongs to the **development budget** if it exists because the plan's build steps are being done, and ends or shrinks when they stop.

- **A new cost is classified by the decision that adds it,** and its decision-log row names its budget (`AGENTS.md`, "Recurring costs").
- **A plan that serves both,** such as a plan sized for the build, is classified by the decision that adds it; the Claude plan's is decision 2 below.
- **One-time purchases,** such as hardware, are decided in their own money brief and sit outside both monthly ceilings; they are recorded in the project's spending ledger, whose form and what of it is published are pending the operator (see Open items); a yearly charge, such as the domain's renewal, stays a recurring cost, shown monthly.

### What belongs where

| Operating budget | Development budget |
|---|---|
| AWS: every account, the always-on services, the security services, backups and DR copies | The Claude plan while it is Ultra, sized for the build ($200) |
| Phase 3's always-on edge and its demo hours | `rl-verify`'s ChatGPT Plus plan while the build runs ($20), within the AI provider evaluation's $40 line |
| Phase 2's Bedrock use and the gateway's budgets, once running | |
| GitHub Team, Google Workspace, the domain, `rl-onprem-cp03`'s electricity | |
| After the build: the Pro-tier AI plans used for maintenance and improvements, Claude Pro ($20) and OpenAI ChatGPT Plus ($20, `rl-verify`'s plan, moved from development) | |

AWS stays wholly in the operating budget and the $50 AWS budget alarm (`rl-org-budget`) does not change. Splitting AWS spend by budget would need the `Env` cost allocation tag and a second AWS budget ([improvement I1-257](../improvements.md#the-list)).

### The ceilings

| Budget | Ceiling | Forecast (20 demo hours) | Set by |
|---|---|---|---|
| Operating, during the build | **$85 a month** | $59–82: Phase 1 always on $38–59, Phase 3's always-on edge ~$3–5, 20 demo hours ~$18 | Decision 3, C |
| Operating, after the build | **$130 a month** | $99–122: the same, plus Claude Pro $20 and ChatGPT Plus $20 | Decision 3, C |
| Development | **$240 a month** | $220: Claude Ultra $200, `rl-verify`'s ChatGPT Plus $20 | Decision 4, A |
| **Project total, during the build** | $325 | $279–302 | The sum of the two |
| **Project total, after the build** | $130 | $99–122 | The development budget closes with the last planned phase (decision 5, A) |

The operating ceiling moves from $85 to $130 in the month the development budget closes and the Pro-tier plans replace Ultra. The $130 rests on the prices read on 2027-01-01 and is checked again at the close.

### Decision 1: two budgets, in a new ADR (answered B)

Two budgets with their own ceilings, recorded in this ADR, rather than one ceiling raised to about $325 (A) or the $85 kept with the AI plans listed as exceptions outside it (C). [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s "$85 a month across all suppliers" becomes the operating ceiling (its Update of 2027-01-01).

### Decision 2: the Claude plan in the development budget (answered A)

The whole $200 of Claude Ultra goes to the development budget while the plan is Ultra; Claude Pro at $20 goes to the operating budget when the development budget closes. One bill maps to one line. Operations done today with Ultra are paid from the development budget, so the operating figure understates by about $20 until then. Options B (a $20 operating and $180 development split) and C (all $200 to operating) were not chosen.

### Decision 3: the operating ceiling (answered C)

$85 during the build, and $130 from the month the Pro-tier plans (Claude Pro and ChatGPT Plus, $20 each) replace Ultra, both written now. Options A ($85 now, a new brief at the transition) and B ($125 now) were not chosen.

### Decision 4: the development ceiling (answered A)

$240 a month: Claude Ultra's $200 plus the AI provider evaluation's $40 line for AI suppliers, of which `rl-verify`'s ChatGPT Plus uses $20. There is no holdback: one-off build spend, such as a fine-tuning run in Phase 2's build or Phase 3's AWS hours before its first demo, goes through its own money brief. Both lines have hard limits, Ultra flat while its usage credits are off and the AI suppliers' hard stop, so the ceiling is one the controls enforce, as COST02-BP03 asks ("Your predictable overruns trigger an automated guardrail, not only an alert."). Options B ($240 plus a $50 holdback for one-off build spend) and C (no development ceiling) were not chosen.

### Decision 5: when the development budget ends (answered A)

The development budget is reviewed at each phase's end, in the phase's closing step (Phase 1 [step 9.3](../plan.md#step-93-post-go-live-improvements), Phase 2 [step 5.3](../../phase-2-ai-mlops/plan.md#step-53-documentation), Phase 3 [step 5.3](../../phase-3-aws-russetleaf-dev/plan.md#step-53-documentation)): whether each development cost still has a build to serve, recorded in the decision log. It closes when the last planned phase closes: Claude Ultra moves down to Claude Pro ($20, operating), and `rl-verify`'s ChatGPT Plus ($20) moves to the operating budget. A phase that runs late keeps Ultra longer, by decision at its review. This ties the build tools to the project's lifecycle, as COST01-BP03 asks. Options B (a fixed end date, Phase 3's forecast finish on Fri, Apr 16, 2027) and C (no end, reviewed yearly with the supplier register) were not chosen.

### Decision 6: the monthly budget review starts during the build, on the first working day (answered A, refined)

The monthly budget review starts now, against both budgets, on the **first working day of each month** (Monday to Friday, not a federal holiday; Monday, January 4 in January 2027), and until it is done it is **always the first open item** (the operator's refinement of answer A, which had put it in the Saturday maintenance window):

- **The plan:** the "Review alerts and costs" row moves out of "Ongoing operations (after the build)" into the plan's [recurring tasks during the build](../plan.md#recurring-tasks-during-the-build).
- **The reminder:** `rl-reminder-budget-review.timer` fires at 08:00 New York time on each weekday from day 1 to day 7 of the month, since a systemd timer's calendar cannot express holidays, and its service shows the notification only when `rl-first-working-day` (`tools/first_working_day.py`, installed by the workstation setup script) says the day is a working day from the month's first working day on and the month's review is not yet recorded, so a day missed with the workstation off still notifies.
- **The open item:** `tools/claude_open_items_hook.py` sends back a reply to the operator whose first Open item, or the first item of `open-items.md`'s Decisions section, is not "Monthly budget review (<Month YYYY>)" from that day until the month is recorded as reviewed in `~/.local/state/russetleaf/budget-review-done`. The agent records it (`rl-first-working-day --record-done`) only after the operator says in chat that the month's review is done, never on its own to clear the check; `CLAUDE.md` states the rule. The development budget's costs fall almost wholly during the build, so a review that started after it would never see them. COST01-BP01's steps ask to "Set a recurring review with finance, technology, and business teams to compare actuals against forecast, adjust for changing business direction, and improve the models based on where they were wrong." Option B (start it at go-live, the development budget reviewed only at phase ends) was not chosen; the refinement takes option C's reminder of its own, at the time the operator set.

### Enforcement and review

| Budget | Hard limits | Alerts | Review |
|---|---|---|---|
| Operating | Flat plans with no overage (GitHub Team, Google Workspace, the domain); after the build, Claude Pro with usage credits off and ChatGPT Plus with no credits bought and automatic reload off | `rl-org-budget` ($50, AWS only), the per-account AWS budgets and Cost Anomaly Detection, unchanged; Phase 2's Bedrock budget alert | Monthly, on the first working day: the AWS figures plus every other supplier's bill against the operating ceiling |
| Development | Ultra is flat while its usage credits are off (the Claude Code evaluation's decision 2, pending the operator, [pull request #1164](https://github.com/russetleaf/russetleaf-docs/pull/1164)); `rl-verify`'s ChatGPT Plus pauses at its limit, with no credits bought and automatic reload off ([`rl-verify` spec](../../specs/phase-1/rl-verify.md#decisions), decision 8) | None automatic: no supplier offers one for a flat plan, so the hard limits are the control | Monthly, on the first working day, beside the operating line (decision 6); at each phase's closing step (decision 5) |

**A departure pending the operator (2027-01-02):** the current [COST01-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost01-bp01.html) gives among its desired outcomes "Your budgets carry defined thresholds and automated alerts that notify the right stakeholders before spend exceeds plan." and among its common anti-patterns "Setting budgets without monitoring or alerts, so overruns are discovered only after the invoice arrives." The development budget's alerts are "None automatic", which departs from that desired outcome. The Cost Optimization Pillar whitepaper first quoted had a step to the same effect, "**Configure alerts and notifications:** Use AWS Budgets alerts and cost anomaly detection to get alerts and notifications.", which this ADR did not quote; the current page makes it a desired outcome, with the anti-pattern above, so the departure came to light with the re-citation, not with a change to this ADR. A decision brief on it is being written for the operator; until the operator answers, nothing here records the departure as accepted.

## Alternatives considered

- **One ceiling across all suppliers, raised to about $325 (decision 1, A):** every cost under one figure and no new rule, but a ceiling $240 higher no longer limits the demo hours, the variable it exists for, and the build tools and the running costs move each other's headroom.
- **The $85 ceiling kept, with the AI plans as exceptions outside it (decision 1, C):** the least work, but $220–240 a month under no ceiling at all, against [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s "Every recurring cost is counted", and each later exception another carve-out.
- **Another Update to [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md) rather than a new ADR:** the budget is project-wide and [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md) is about the demo stack, so the rule has its own ADR and [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md) points to it.

## Consequences

- Every recurring cost is counted and under a ceiling: the build tools under the development ceiling, the running system under the operating ceiling, which keeps limiting the demo hours.
- Each new cost needs a budget named in the decision that adds it, and a plan that serves both the build and operations needs a stated split.
- The Phase 1 design's cost tables, the overview's monthly cost and the Phase 3 design's total show the two budgets and the project total.
- The operating figure understates by about $20 during the build, since the operations done with Ultra are paid from the development budget (decision 2).
- Each phase's closing step gains a short review of the development budget, about 0.5 hours.
- AWS is not split by budget: Phase 3's build hours before its first demo count in the operating AWS figures until I1-257 is done.

## When to revisit

- The last planned phase closes: the move to the Pro-tier plans and the $130 ceiling, with a price check (decision 5).
- A forecast passes its ceiling, as the project's precedent of 2026-12-29 raised the ceiling from $50 to $85 when "the corrected forecast passed $50 at its high end".
- A new AI supplier or a higher Claude tier is proposed: the development ceiling is the test it is put against.
- Phase 3's build applies its first stack: splitting AWS spend by budget (I1-257).

## Open items

- **The Claude plan's usage credits:** decision 4's hard limit on Claude Ultra rests on its usage credits being off, which is the Claude Code evaluation's decision 2, pending the operator ([pull request #1164](https://github.com/russetleaf/russetleaf-docs/pull/1164)). Until it is answered, the development ceiling has no hard limit on that line beyond the monthly review.
- **The spending ledger:** the history of what has been spent, the current month and the one-time purchases, with what of it is published, waits on the operator's answer to the brief on the ledger's publication; a later pull request adds it.

## References

- AWS: ["COST01-BP01 Establish cloud budgets and forecasts"](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost01-bp01.html), checked 2027-01-02
- AWS: ["COST01-BP03 Track project lifecycle"](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost01-bp03.html), checked 2027-01-02
- AWS: ["COST02-BP03 Monitor cost proactively"](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost02-bp03.html), checked 2027-01-02
- Anthropic: ["Plans & pricing"](https://claude.com/pricing) (Pro "$20 if billed monthly", Max "$100", Ultra "$200" a month), checked 2027-01-01
- FinOps Foundation: ["Allocation FinOps Framework Capability"](https://www.finops.org/framework/capabilities/allocation/), checked 2027-01-01
- FinOps Foundation: ["Budgeting FinOps Framework Capability"](https://www.finops.org/framework/capabilities/budgeting/), checked 2027-01-01
- U.S. Office of Personnel Management: ["Federal Holidays"](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/) (the holidays, and their observed days when they fall on a weekend), checked 2027-01-01
