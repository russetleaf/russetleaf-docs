# Technical roadmap

What comes after the work in progress, in what order, and why. The [ADRs](../overview.md) record single decisions and each phase's plan and roadmap hold its steps and dates; this document sets the order between them and the reasons for it, and links to those documents rather than copying their steps, so every date has one source.

> [!WARNING]
> **Draft.** Written on 2026-12-29 for [Phase 1 step 8.7](../phase-1-russetleaf-dev/plan.md#step-87-strategy-documents), ahead of the step, from the [step 8.7 spec](../specs/phase-1/8.7-strategy-documents.md). Two of its inputs do not exist yet: step 7.6's version-age report (recommendation 3, itself pending the operator) and the other strategy documents, the capacity and cost plan and the migration plan, whose method and subject wait on the spec's **decisions 1 and 2, both pending the operator** (recommendation 6). This document orders no migration and no new spending; where a recommendation would change the scope or the schedule, it names the decision that would, and that decision stays the operator's.

## Recommendations

1. **Finish Phase 1 in its roadmap's order before starting another phase:** the Core tier first, then step 9.3's review of the improvements list after go-live, then the other Extended steps, then the Advanced steps. The one possible exception is an early start of Phase 2 step 1.1, the summarizer repository only and private first, proposed in [pull request #645](https://github.com/russetleaf/russetleaf-docs/pull/645), pending the operator; if the operator approves it, setting up one repository ahead of its phase leaves no Phase 1 step waiting and moves no milestone.
2. **Phase 2 next, then Phase 3,** as the phases' roadmaps date them: the Phase 2 roadmap's decision 1, answered A on 2026-12-29, starts Phase 2 after all of Phase 1.
3. **Pending the operator: when end-of-support components are brought back into support.** Talos 1.14's community support ended on 2026-12-23, and the improvements list's row I1-108 dates its upgrade to step 9.1, after go-live, in line with recommendation 1's order; whether to move it, and later end-of-support work, ahead of the remaining Core-tier steps is a schedule decision, briefed under [evidence 3](#3-end-of-support-pending-the-operator). Until the operator answers, I1-108's **Due** stands, and step 7.6's version-age report, once it exists, finds the other components.
4. **Work the improvements list by its Due column:** the **Deferred** rows by the step or date each names, go-live blockers first, and the **Improvement** rows only at the reviews the list sets (step 9.3 and each quarter), grouped by theme so related rows are done in one change.
5. **Plan Phases 2 and 3 with the lessons of Phase 1's re-baselines:** each step's estimate checked against its spec when the spec is written, every hour tracked (including `pm`) counted in the performance factor, and the factor applied once three of the phase's steps are finished.
6. **Treat a migration of russetleaf.dev as a later, separate decision:** the migration plan describes one, with its triggers and costs, but nothing moves until the operator decides, after Phase 3 has built and tested the target.

## Evidence

### 1. Phase 1 first, in roadmap order

- [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md): "Phase 1 stands alone: nothing in it waits for AI or EKS", and "Phases 2 and 3 can be skipped, reordered or done years apart without leaving half-built work." Phase 1 is the only phase that delivers a live site, and both later phases list it under **Needs**.
- The [Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#assumptions-re-baselined-2026-12-28-at-about-58-hours-a-week) sets the order ("the Core tier first (in plan order), then step 9.3 (the post go-live review of the improvements list), then the other Extended steps, then the Advanced steps") and, at the baseline of 2026-12-28, forecasts the Core tier complete (M5) on Fri, Jan 22, 2027 (latest Thu, Jan 28) and Phase 1 complete (M7) on Wed, Mar 3, 2027 (latest Thu, Mar 18).
- Step 9.3 comes straight after the Core tier because the [improvements list](../phase-1-russetleaf-dev/improvements.md) holds the work deliberately put off before go-live; reviewing it while the site is new keeps those rows from aging past their triggers.

### 2. Phase 2, then Phase 3

- The [Phase 2 roadmap](../phase-2-ai-mlops/roadmap.md#milestones) starts on Thu, Mar 4, 2027, the first working day after Phase 1's M7 target, and ends (M5) on Mon, Mar 29, 2027 (latest Wed, Mar 31), about 147–244 hours. Its [decision 1](../phase-2-ai-mlops/roadmap.md#pending-decisions), whether Phase 2 starts after all of Phase 1 (option A) or after Phase 1's Core tier (options B and C, which would move Phase 1's M6 and M7 later), was answered A on 2026-12-29 ([Phase 2 decision log](../phase-2-ai-mlops/plan.md#decision-log)), and these dates follow from it. The early start of step 1.1's repository (recommendation 1) is a set-up ahead of the phase, not a start of its milestones.
- The [Phase 3 roadmap](../phase-3-aws-russetleaf-dev/roadmap.md#milestones) is provisional and follows Phase 2: it starts on Tue, Mar 30, 2027, and ends (M3) on Fri, Apr 16, 2027, about 106–173 hours.
- Phase 2 before Phase 3 costs less to run: Phase 2's running costs are about $3–7 a month ([Phase 2 design](../phase-2-ai-mlops/design.md#running-costs)), while the Phase 3 demo stack is about $510–$555 a month if left running and about $0.70 an hour during demos ([Phase 3 design](../phase-3-aws-russetleaf-dev/design.md#estimated-monthly-aws-costs)), so the phase whose costs depend on demo hours comes last and is run in short sessions.
- Phase 3 has lead times that start before its first step: the Phase 3 roadmap's [lead times](../phase-3-aws-russetleaf-dev/roadmap.md#lead-times) show the EC2 vCPU quota increase not fitting at the current pace, with starting step 0.1 before the phase pending the operator. The order here does not change that decision; it only places it before Phase 3's start.
- [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md)'s "When to revisit" applies unchanged: if the EKS site's requirements become more pressing than the AI pipeline's, Phase 3 goes next. No such requirement is known on 2026-12-29.

### 3. End of support, pending the operator

- The [improvements list](../phase-1-russetleaf-dev/improvements.md)'s row I1-108 (**Deferred**): "Community support for Talos 1.14 ended on 2026-12-23 and 1.15.0 is out"; the upgrade is node by node through the planned runbook `docs/runbooks/upgrade-talos-kubernetes.md`, after checking that Cilium 1.20 is tested on it.
- Row I1-11 (**Deferred**): the workstation's upgrade to Ubuntu 26.04 LTS, after porting the setup script, its tests and the CI test container.
- A component out of support receives no security fixes, so every later feature built on it inherits that exposure; bringing it back into support first keeps the fixes flowing to everything built afterwards. The update deadlines themselves are [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md)'s.
- **Missing input:** step 7.6's version-age report, which lists every component's end-of-support date, does not exist yet ([Phase 1 plan](../phase-1-russetleaf-dev/plan.md#progress-checklist)). Until it does, this section lists only the rows already in the improvements list; once it exists, its dates are added here as the order in which components are upgraded.

#### Decision: when end-of-support components are upgraded

**The problem:** the draft recommended bringing end-of-support components back into support "before adding features", starting with Talos. That conflicts with row I1-108's **Due** on `main` (step 9.1, after go-live, the agent's choice of 2026-12-28, which the operator may move) and with recommendation 1, which finishes the Core tier in the roadmap's order first. Moving the Talos upgrade (3–5 hours) ahead of the remaining Core-tier steps moves work across milestones, a schedule decision that `AGENTS.md` reserves to the operator (category 5), so this document recommends neither order on its own.

**The standard:** NIST SP 800-53 Rev. 5, SA-22, Unsupported System Components (the csf.tools copy of the catalog, <https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-22/>): "Replace system components when support for the components is no longer available from the developer, vendor, or manufacturer; or Provide the following options for alternative sources for continued support for unsupported components"; its discussion: "An example of unsupported components includes when vendors no longer provide critical software patches or product updates, which can result in an opportunity for adversaries to exploit weaknesses in the installed components." The control sets no deadline; the project's update deadlines are [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md)'s.

**Options:**

- **A: keep I1-108's Due (step 9.1, after go-live).** What changes: nothing; this document records the order. Cost: none now; 3–5 hours at step 9.1. Risk: the cluster runs a Talos minor version without community security fixes until after go-live, about four weeks at the current forecast (M5 on Fri, Jan 22, 2027). Work later: the upgrade at step 9.1. Departure: from SA-22 for that period, to be recorded as an accepted deviation with its requirement and controls.
- **B: upgrade Talos before the remaining Core-tier steps, and put later end-of-support work first,** as the draft recommended. What changes: I1-108's **Due** moves before go-live and blocks it; the Phase 1 roadmap's M5 moves by about 3–5 hours. Cost: 3–5 hours now; no money. Risk: an upgrade on the production cluster before go-live, node by node by the planned runbook, which is not yet written. Work later: none. Departure: from recommendation 1's order and the Phase 1 roadmap's dates (moving a milestone).

**Recommendation: B, pending the operator.** SA-22 asks that unsupported components be replaced, and every Core-tier step built on Talos 1.14 inherits the missing fixes; the cost is a few hours against a four-week exposure. A stays defensible if the operator prefers the dated milestone, with the deviation recorded.

### 4. The improvements list, by theme

The [improvements list](../phase-1-russetleaf-dev/improvements.md) had 101 rows on 2026-12-29, most of them open. Its own rules set when each is done: a **Deferred** row by its **Due** step or date, reviewed at every weekly review, and an **Improvement** row at step 9.3 and each quarter. Grouped by theme, the open rows are:

| Theme | Open rows (examples) | When |
|---|---|---|
| Go-live blockers | I1-57 (the project review's group 1 findings: "security exposures in what is built") | Before go-live; blocks it |
| End of support and updates | I1-108 (Talos), I1-11 (Ubuntu 26.04), I1-52, I1-69, I1-72 (pins waiting on upstream releases) | By each row's Due; I1-108's Due pending the operator (recommendation 3) |
| Infrastructure as code coverage | I1-17, I1-27, I1-29, I1-30, I1-32, I1-169, I1-20 | By each Deferred row's Due; the rest at step 9.3 |
| Security hardening | I1-13, I1-21, I1-60, I1-64, I1-107, I1-129 | By each Deferred row's Due; the rest at step 9.3 |
| Identity and accounts | I1-26, I1-113, I1-114, I1-127 | By each Deferred row's Due; the rest at step 9.3 |
| Observability and cost | I1-24, I1-31, I1-36, I1-39, I1-46, I1-55, I1-71, I1-166 | I1-71 after 28 days of SLO data; the rest by Due or at step 9.3 |
| Phase 3 preparation | I1-45, I1-160, I1-167, I1-172, I1-176, I1-182, I1-183 | Before the Phase 3 step each names |
| Naming briefs and reviews pending the operator | I1-134 to I1-141, I1-147, I1-148, I1-180 | When the operator answers each brief |
| Process and drills | I1-50, I1-120, I1-121, I1-133, I1-175 | By each Deferred row's Due; the rest at step 9.3 |

Doing a theme's rows in one change reduces the overhead each change carries (a pull request, its checks, the governance documents it updates), which the [documentation style guide](../standards/documentation.md) and [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md)'s rule "Fix related gaps in the same piece of work" both favor. The table gives examples, not the list: the list itself stays the one source of each row's status.

### 5. Estimates for the later phases

- On 2026-12-01, every remaining Phase 1 step was re-estimated from its current scope, and "the estimates rose about 2.1 times for Core, 2.0 for Extended and 1.6 for Advanced" ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-01). The lesson is that estimates written before a step's scope is known run low; the remedy the project adopted is that "each step's estimate is checked against its spec when the spec is written" ([Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#assumptions-re-baselined-2026-12-28-at-about-58-hours-a-week)).
- On 2026-12-28, the roadmap was re-baselined with an all-in performance factor of **0.64**: every hour tracked under a step or `pm` since 2026-12-01 (146.4) over the estimate midpoints of the 12 steps started and finished since then (230.5). Counting only step-tagged hours had given 0.45, leaving out the 17% of hours spent on `pm` ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-28). The GAO Cost Estimating and Assessment Guide warns that a factor measured this way "tends to generate a best-case EAC" ([Project Future Performance](https://gaoinnovations.gov/cost-guide/project-future-performance.html)), so latest dates use the high ends.
- Phases 2 and 3 use a factor of 1.0 until three of their own steps are finished, by the weekly review's rule ([Phase 1 roadmap](../phase-1-russetleaf-dev/roadmap.md#tracking-and-reporting); decision log, 2026-12-07). Phase 1's factor is not carried over: the later phases' estimates were written per step, after the re-estimate, against specs drafted ahead, so their error differs from the one Phase 1's factor measures.
- Phase 2's step numbers repeat Phase 1's, so how Phase 2's hours are told apart in Timewarrior is pending the operator ([Phase 2 roadmap](../phase-2-ai-mlops/roadmap.md#pending-decisions), decision 2); the factor cannot be measured for Phase 2 until that is settled.

### 6. A migration is a separate decision

- The step 8.7 spec's [decision 1](../specs/phase-1/8.7-strategy-documents.md#decisions) (**pending the operator**) chooses which migration the migration plan describes in depth: moving russetleaf.dev fully into AWS (option A, recommended), or a second site in AWS as a standby (option B). Its [decision 2](../specs/phase-1/8.7-strategy-documents.md#decisions) (**pending**) sets how the capacity plan's AWS prices are worked out. Both documents are written once those are answered.
- Either migration would run the site on AWS at a recurring cost of the order of the Phase 3 design's $510–$555 a month, against the on-premises cluster's power and hardware, so it is a money decision and a scope change, which [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md) reserves to the operator.
- AWS Prescriptive Guidance recommends "rehosting, relocating, or replatforming the application and then modernizing the application after the migration is complete" ([About the migration strategies](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-guide/migration-strategies.html)); Phase 3 builds and tests the target such a replatform would move to, so the earliest point at which a migration rests on a tested design is after Phase 3.

## Assumptions

- The pace and dates are those of the phases' roadmaps on 2026-12-29: about 58 hours a week, six days, with Phase 1 re-baselined on 2026-12-28 and Phases 2 and 3 provisional.
- No requirement from outside the project (a user, a contract, a compliance audit) changes the order of the phases.
- The improvements list's counts and statuses are those of 2026-12-29; the list, not this document, is the source of each row's status.

## When to revisit

- The weekly progress review is off track and a phase's roadmap is re-baselined.
- The operator answers the Phase 2 roadmap's decision 2 or 3, or the step 8.7 spec's decision 1 or 2.
- Step 7.6's version-age report is first produced (recommendation 3), and then at each quarterly review of the improvements list.
- [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md)'s "When to revisit" is met: the EKS site's requirements become more pressing than the AI pipeline's, or a phase turns out too large to finish.
- Phase 1 step 9.3 closes, since its review reorders the improvements list.

## References

- AWS Prescriptive Guidance: ["About the migration strategies"](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-guide/migration-strategies.html), checked 2026-12-28 (the step 8.7 spec's facts)
- GAO: ["Project Future Performance"](https://gaoinnovations.gov/cost-guide/project-future-performance.html), checked 2026-12-28 (the Phase 1 decision log of that date)
