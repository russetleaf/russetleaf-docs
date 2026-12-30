# ADR 1012: OpenCost for in-cluster allocation, AWS billing for actual costs, and how cost alerts flow

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** both sites and the AWS account
- **Phase:** 1 (OpenCost on premises, AWS Budgets, anomaly detection). Later: Phase 2 adds Bedrock spend and cost per summary; Phase 3 adds the per-demo cost report and the demo safety net.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27, the operator's decision):** OpenCost's AWS page now describes **Cloud Costs**: "Cloud Costs reads your AWS Cost and Usage Report (CUR) through Amazon Athena", and needs a Cost and Usage Report delivered to S3, "An Athena database and table over that bucket" and "An S3 bucket for Athena query results", read by an identity with the page's Cloud Costs IAM policy; to read a report in another account, the `AWSAssumeRole` authorizer "assumes roleARN using another authorizer" ([OpenCost: "Installing on Amazon Web Services (AWS)"](https://opencost.io/docs/configuration/aws)). Without it, OpenCost prices nodes from AWS's public on-demand prices, as the context below says. The operator **kept this decision unchanged in Phase 1**: AWS billing (Budgets, Cost Anomaly Detection, Cost Explorer) stays the source of truth for actual costs, and OpenCost allocates in-cluster costs. In Phase 1 the only Kubernetes cluster is on premises and its costs are not on an AWS bill, so Cloud Costs would show AWS charges unconnected to any workload, at the price of a Cost and Usage Report export, an S3 bucket, an Athena table and a cross-account IAM credential for the on-premises OpenCost, a new credential and trust boundary. Adding Cloud Costs when Phase 3's EKS demos run, whose costs it would join to their workloads, is [I1-55](../improvements.md#the-list), reviewed before Phase 3 step 4.2 builds the per-demo cost report.

> **Update (step 7.3, 2026-12-29; built in [`russetleaf-gitops` pull request #72](https://github.com/russetleaf/russetleaf-gitops/pull/72), a draft until the operator's readings):** OpenCost on premises is the chart `opencost` 2.5.37 (OpenCost 1.122.0, images pinned by digest) in the namespace `opencost`, reading step 4.4's Prometheus with no persistence ([step 7.3 spec](../../specs/phase-1/7.3-opencost.md)).
>
> - **Prices** (decision 1, option A: electricity only): OpenCost's custom prices are one CPU and one RAM price for the whole cluster. The cluster's hourly electricity cost C (the three nodes' average draw in watts divided by 1000, times the rate per kWh) is split in the ratio of OpenCost's default prices (CPU 0.031611, RAM 0.004237) over the cluster's 14 vCPUs and 32 GiB: k = C / (14 × 0.031611 + 32 × 0.004237) = C / 0.578138, CPU = 0.031611 × k per vCPU-hour, RAM = 0.004237 × k per GiB-hour. Storage and network prices are 0, since the disks' electricity is in the two prices and the internet connection is flat-rate. The figures in the pull request are **provisional**, from an assumed 15 W per node and USD 0.15 per kWh (CPU 0.000369, RAM 0.0000495, about USD 4.93 a month); the operator's readings replace them, and this note then records the readings and the final prices.
> - **`NamespaceDailyCostSpike`:** fires when a namespace's cost over the last 24 hours (the recording rule `namespace:opencost_hourly_cost:sum`, OpenCost's "Cost by Namespace" query, averaged and times 24) is more than **twice** its daily average over the 7 days before, and more than **5%** of the cluster's running cost over the same 24 hours, for 1 hour; routed by `team: cost` to `#rl-costs`. The floor is a share rather than a dollar figure, so it does not move when the prices change; both numbers are reviewed after the first fortnight's data.
> - **The weekly summary:** its mechanism is decision 2 of the step 7.3 spec, still pending with the operator; the spec recommends an in-cluster `CronJob` in `opencost` (option B), which would replace this ADR's "scheduled workflow on the in-cluster runners".

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "More memory on premises: Kubecost becomes affordable if its extra features are wanted" is met for memory: `rl-onprem-cp03` has 16 GB ([ADR 1020](1020-three-node-ha-onprem-cluster.md)). Whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands.

## Context

The design used OpenCost on both clusters (with Kubecost as an optional alternative on EKS) and AWS Budgets and Cost Anomaly Detection for the account, but:

- OpenCost has **no alerting** of its own, and nothing produced the "weekly OpenCost summary" listed for `#rl-costs`.
- OpenCost estimates costs from **list prices**, not the actual bill, and on EKS its data is **lost at every `demo-down`**, since it lives in the demo cluster's Prometheus.
- The AWS side and the cluster side were not connected: nothing compared estimated demo costs with what AWS actually charged.
- The project's tags (`Project`, `Site`, `Env`, `Stack`) were not **activated as cost allocation tags**, so Budgets and Cost Explorer could not filter by them.

## Decision

- **OpenCost on both sites** for allocation (per namespace, workload and node), using each cluster's Prometheus.
- **AWS billing** (Budgets, Cost Anomaly Detection, Cost Explorer) as the source of truth for **actual** costs.
- **Alerts to `#rl-costs`:**
    - AWS Budgets, Cost Anomaly Detection and the Bedrock budget, through SNS and Amazon Q Developer
    - the demo safety-net workflow (also `#rl-critical`)
    - OpenCost-based Prometheus alerts, routed by Alertmanager like all other alerts: `NamespaceDailyCostSpike` (both sites)
- **Reports:**
    - a **weekly OpenCost allocation summary** for the on-premises cluster, from a scheduled workflow on the in-cluster runners
    - a **per-demo actual-cost report** from **Cost Explorer** (grouped by `Site` and `Stack`), run daily because of Cost Explorer's ~24-hour lag, comparing actual cost per demo hour with the ~$0.90/hour estimate (~$0.80 until WordPress's dedicated node pool, decided the same day; ~$0.70 until the demo's three NAT gateways, [Phase 3 decision log](../../phase-3-aws-russetleaf-dev/plan.md#decision-log), 2026-12-29)
- **Activate the cost allocation tags** with OpenTofu (`aws_ce_cost_allocation_tag`) in `russetleaf-infra/envs/org/`, in the management account (where they apply organization-wide).

## Alternatives considered

- **Kubecost (free tier or the EKS bundle):** adds billing reconciliation and built-in budget alerts, but runs more components (memory `rl-onprem-cp01` cannot spare) and would differ between sites; the Cost Explorer report covers reconciliation more simply.
- **AWS billing only:** exact, but cannot show which workload in a cluster drives cost, and does not cover the on-premises cluster's hardware.
- **OpenCost only:** shows allocation but not the actual bill, and misses everything outside Kubernetes (NAT Gateways, RDS, S3, Bedrock).
- **Long-term storage for EKS OpenCost data** (for example, remote-writing Prometheus to the on-premises cluster or a managed service): keeps per-demo allocation history, but adds plumbing for a cluster that runs a few hours at a time; the Cost Explorer report keeps the important number (actual cost per demo).

## Consequences

- Every cost signal ends up in `#rl-costs`, whether it comes from AWS or the clusters.
- Estimates and actual costs are compared after every demo, so the cost tables in the Phase 1 design stay honest.
- Per-workload allocation history on EKS is not kept between demos; only the actual totals are.
- Cost Explorer API calls cost about $0.01 each; a daily report costs pennies a month.

## When to revisit

- aws.russetleaf.dev becomes always-on: keep OpenCost data continuously and consider Kubecost's billing reconciliation.
- More memory on premises: Kubecost becomes affordable if its extra features are wanted.
- Costs grow enough to justify a dedicated FinOps tool.

## Pending revisit (2026-12-29)

**Decision 1 of 1: does OpenCost, not Kubecost, stand now that a node has 16 GB?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** Kubecost was rejected for its memory and for differing between sites. `rl-onprem-cp03` now has 16 GB, of which the design budgets about 11–14 GB, so the memory part of the trigger is met; its condition, "if its extra features are wanted", is not: no step asks for Kubecost's billing reconciliation or budget alerts, which the Cost Explorer report and the `NamespaceDailyCostSpike` alert (step 7.3) cover, and the on-premises cluster has no cloud bill to reconcile. Judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:** No industry standard found for choosing a cost allocation tool; the NIST SP 800-53 controls read for the other briefs of this review (CA-7, CP-10, RA-5) set no cost requirement. No vendor guidance was read in this session for Kubecost's memory use or license; its license would need checking against [ADR 1053](1053-open-source-tools-by-default.md) before any adoption, a decision the operator holds.

**Options:**

- **A: the decision stands:** OpenCost for allocation, AWS billing for actual costs; the trigger recorded as met for memory with no extra feature wanted. What gets built: this ADR's text. Cost: about 0.25 hours, $0. Risk: none new. Work later: none. Departure: none.
- **B: evaluate Kubecost on premises.** What gets built: a license check against [ADR 1053](1053-open-source-tools-by-default.md), a trial in the kind cluster, and, if kept, its chart in place of OpenCost and step 7.3 redone (about 6–10 hours). Cost: the hours, and any license fee. Risk: more components on the main node; the two sites' cost tools differ again. Work later: one more component to update. Departure: from step 7.3's spec, and possibly from [ADR 1053](1053-open-source-tools-by-default.md).

**Recommendation: A.** The trigger asks for both memory and a wanted feature, and only the memory is there; the features Kubecost would add are already covered or have nothing to act on in Phase 1.

## Open items

- Phase 1 step 2.0: activate the cost allocation tags (they must already exist on a resource).
- Phase 1 step 7.3: OpenCost alerts and the weekly summary workflow.
- Phase 3 step 4.2: the per-demo Cost Explorer report; record actual cost per demo hour; first review [I1-55](../improvements.md#the-list) (OpenCost Cloud Costs for the EKS demos).

## References

- AWS: ["Activating user-defined cost allocation tags"](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/activating-tags.html) (the management account activates them, once the tag keys exist on resources), checked 2026-12-27
- AWS: ["AWS Cost Explorer Pricing"](https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/) ($0.01 per API request), checked 2026-12-27
- AWS: ["Exploring your data using Cost Explorer"](https://docs.aws.amazon.com/cost-management/latest/userguide/ce-exploring-data.html) (costs reflect usage up to the previous day), checked 2026-12-27
- HashiCorp: ["Resource: aws_ce_cost_allocation_tag"](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/ce_cost_allocation_tag.html.markdown), checked 2026-12-27
- OpenCost: ["Installing on Amazon Web Services (AWS)"](https://opencost.io/docs/configuration/aws) (public on-demand prices by default; Cloud Costs reads the Cost and Usage Report through Athena), checked 2026-12-27
- OpenCost: ["OpenCost Specification"](https://opencost.io/docs/specification), checked 2026-12-27
