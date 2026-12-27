# Spec: Phase N step X.Y <step title>

<!--
Write this with Claude at the start of the step, before any code, and keep it short (one or two screens).
Save it as docs/specs/phase-N/X.Y-<short-name>.md, link it from the step's GitHub issue, and update it in
the same pull request if the work turns out differently. Delete these comments.
-->

- **Issue:** #<number>
- **Plan:** <link to the step in the phase plan, for example, `../../phase-1-russetleaf-dev/plan.md#step-41-storage`>
- **Tier / estimate:** <Core | Extended | Advanced> / <low–high> hours
- **Status:** Draft | In progress | Done
- **Dates:** started YYYY-MM-DD; finished YYYY-MM-DD

## Goal

One or two sentences: what exists when this step is done, and why it matters.

## Context

- Design: the sections of the phase design this step implements (links).
- Decisions: the ADRs it implements or depends on (for example, [ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md)), and any open items it resolves.
- Depends on: earlier steps that must be done, and anything to check first (versions, quotas, access). **Lead times:** anything the step needs that waits on someone else or on time passing (a quota or limit compared with the design, a provider's review, a delivery, data that has to build up before a test can pass), each started by the earliest step that allows it and added to the phase's lead-time table. **AWS security coverage:** for each new kind of AWS resource the step adds (an EC2 instance, a cluster, a database, a function, a new service), which GuardDuty protection plan, Security Hub controls and AWS Config recording cover it; a plan turned on or left off is decided in the step and recorded in the decision log.

## Scope

- **In:** what this step builds.
- **Out:** what it deliberately leaves for later steps or phases.

## Approach

How it is built: the components, files and repos touched, key settings, and anything decided now
that is not already in an ADR. If a decision is significant or hard to reverse, write or update an ADR
instead of deciding it here.

## Decisions

Each choice the step needs from the operator, written as `AGENTS.md` asks of every decision brief: the problem in plain terms; the industry standard (what the vendor documents and what comparable production systems do, quoted with its source); each option with what it means in practice (what gets built, cost, risk, work now and later, any departure from a standard, the plan or an ADR); and the recommendation with its reason. Once answered, the line above the list records the date and the answers.

1. **<the choice, as a question>** <the problem>. <the industry standard, with its source>.
    - **A:** <the option>: <what it means in practice>.
    - **B:** <the other option>: <what it means in practice>.
    - **Recommendation:** <the option>, because <the reason>. When the recommendation is checked again and changes, say what changed and why.

## Tasks

Small enough to finish and check in a sitting each (roughly 1–3 hours).

- [ ] <criterion>
- [ ] <criterion>

## Acceptance criteria

Copied from the step's **Test** in the plan, made specific (commands, expected output).

- [ ] <criterion>

## Risks and rollback

- What could go wrong, and how to tell.
- How to undo it (see the rollback strategy and its runbooks).
- Runbooks this step writes or changes; update their entries in the runbook index.
- Scripts this step writes or changes follow the bash script standard, with tests.

## Outcome

Filled in when the step is done.

- **Actual hours:** <hours> (estimate <low–high>); why it differed, if it did.
- **What changed from this spec, and why.**
- **Follow-ups:** issues opened, ADRs or design sections updated, decision-log entries.
