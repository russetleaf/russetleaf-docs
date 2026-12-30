# ADR 1037: Build the project in three phases

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** the whole project and its documents
- **Phase:** all (recorded in Phase 1)

> **Update ([decision log](../plan.md#decision-log), 2026-12-01):** Phase 1 was re-estimated step by step after its first steps took several times their estimates, and the project became part-time at about 20 hours a week: Phase 1 is now about 819–1,313 hours (445–702 for the Core tier; step 1.2's advisory feed added 4–6 on 2026-12-01), and its Core tier is expected around mid-2027. The reasons for three phases are unchanged.

> **Update ([decision log](../plan.md#decision-log), 2026-12-28):** the operator now works about 58 hours a week, and the roadmap was re-baselined with the performance factor measured since 2026-12-01: Phase 1 is about 841–1,342 hours (463–725 for the Core tier, step 4.5 raised by 8–12), its Core tier is forecast for late January 2027 and all of Phase 1 for March 2027. The reasons for three phases are unchanged.

> **Update ([decision log](../plan.md#decision-log), 2026-12-29):** step 4.7 was raised by 4 hours for the Talos alerts `TalosAdminRoleUsed` and `TalosLogsMissing` (its [spec](../../specs/phase-1/4.7-cluster-access.md#decisions), decision 12B): Phase 1 is about 845–1,346 hours (467–729 for the Core tier). In the [roadmap](../roadmap.md), milestone M3's latest date moves by one day, and the Core tier and Phase 1 forecasts are unchanged.

## Context

The project had grown to two sites and one design document: russetleaf.dev on premises and aws.russetleaf.dev on EKS, with AI post summaries and an MLOps lifecycle running through both. Effort was estimated at roughly 525–875 focused hours. Built in one go, that is a year or more of evenings with nothing finished in between, and much of it (the EKS demo stack, GPU fine-tuning) adds less to the core platform than the time it takes. The on-premises environment alone already shows most of the platform work: infrastructure as code, GitOps, security, observability, delivery and operations.

## Decision

Build in **three phases**, each complete and usable on its own, with its own design, build plan and decisions:

| Phase | Builds | Needs |
|---|---|---|
| **1. russetleaf.dev** | WordPress on the three-node Talos cluster on premises, with the AWS Organization it uses, GitOps, platform services, security, observability, staging and promotion, DR, and the Advanced-tier practices | — |
| **2. AI summaries and MLOps** | The summary pipeline (SQS, KEDA, LiteLLM, Bedrock, the self-hosted model on `rl-onprem-cp02`), the evaluation gate, MLflow, guardrails, online evaluation, drift, feedback and DVC | Phase 1 |
| **3. aws.russetleaf.dev** | The EKS demo site (Karpenter, RDS with RDS Proxy, ElastiCache, CloudFront, ALB, WAF, the always-on edge) | Phase 1 |

- **Documents:** the [overview](../../overview.md) holds what is shared (the phases, how the two sites compare, security views, effort, repositories, the ADR index); each phase has a folder with `design.md`, `plan.md` and `adr/`.
- **ADR numbers start with the phase:** Phase 1's decisions are numbered 1001 upwards, Phase 2's 2001 upwards and Phase 3's 3001 upwards, so each phase's set is contiguous and complete on its own, and a number shows its phase at a glance. Numbers are unique across the project and do not change once used. Each ADR lives in the `adr/` folder of the phase that first implements it. (The ADRs were renumbered into this scheme on 2026-11-02, before any were published; earlier commits use the old 0001–0048 numbers.) Where a decision has a substantial later-phase part, that part is a separate ADR in the later phase (3002–3005); smaller later-phase parts are noted in the ADR's **Phase** line.
- **Plans group steps into stages** ("Phase" always means one of the three project phases); step references across phases name the phase ("Phase 1 step 4.6").
- **Phase 1 stands alone:** nothing in it waits for AI or EKS. `rl-onprem-cp02` is an ordinary third node until Phase 2; fleet management uses a local spoke cluster until Phase 3; the capacity plan uses on-premises load tests until Phase 3.

## Alternatives considered

- **One plan, tiers only (Core, Extended, Advanced):** tiers rank steps by value, but the AI and EKS work was interleaved through every stage, so no subset was complete without the rest.
- **Two phases (on-premises with AI, then EKS):** keeps the AI pipeline in the first build, but delays a finished site by a few months, and the AI work is the part furthest from the platform's core.
- **Separate documents per site:** duplicates the shared platform design, which is most of it.

## Consequences

- A complete, publishable project after Phase 1 (about 845–1,346 hours, or 467–729 for its Core tier, as re-estimated on 2026-12-01, raised for step 2.0 on 2026-12-07, for steps 6.1, 7.2 and 8.2 on 2026-12-27, for step 4.5 on 2026-12-28, and for step 4.7 on 2026-12-29).
- Phases 2 and 3 can be skipped, reordered or done years apart without leaving half-built work.
- Some integration work is repeated per phase (policies, network rules, monitoring for new components), adding roughly 15–25 hours overall.
- Phase 1's design mentions later phases only in short notes; the details live in their own design documents.

## When to revisit

- The AI pipeline's requirements or the EKS site's become more pressing than the other's: do that phase next (Phase 2 for the AI pipeline, Phase 3 for the EKS site).
- A phase turns out too large to finish: split it further rather than leaving it half done.

## Open items

- ~~Phase 1 step 1.1: move the `docs/` tree into `russetleaf-gitops`~~: the docs stay in their own repo ([ADR 1038](1038-documentation-repo-and-site.md)).

## References

- None: this decision rests on the project's own reasoning, checked 2026-12-27.
