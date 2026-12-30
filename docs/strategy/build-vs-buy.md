# Build-versus-buy analysis

For each part of the platform the project runs itself, the managed service that could replace it, that service's price at the project's scale, what the project would gain and lose, and a recommendation. The aim is that each self-hosted part is kept because it is the better trade, on cost, operation, security or the design's requirements, rather than by default.

> [!WARNING]
> **Draft.** Written on 2026-12-29 for [Phase 1 step 8.7](../phase-1-russetleaf-dev/plan.md#step-87-strategy-documents), ahead of the step, from the [step 8.7 spec](../specs/phase-1/8.7-strategy-documents.md). Several inputs do not exist yet, and each is named where it is missing rather than estimated: the observability stack's measured volumes, the hours of steps 7.1 to 7.5 (not started), step 7.3's on-premises cost a month, and the AWS prices for the EKS and RDS rows, whose method waits on the spec's **decision 2, pending the operator**; the EKS row also depends on the migration plan's subject, the spec's **decision 1, pending the operator**. The recommendations below are therefore provisional and are checked again when the inputs are in. None of them adopts a managed service: any change it suggests becomes its own decision brief for the operator, and once decided an ADR and a plan step.

## Recommendations

1. **Observability:** keep Prometheus, Loki, Tempo and Grafana self-hosted; price Grafana Cloud again once a week of Loki's volume and Prometheus's active series are measured.
2. **Argo CD:** keep it self-hosted; a managed Argo CD service costs more each month than the hours it would save.
3. **Cost allocation:** keep OpenCost; Kubecost's free tier adds nothing the project needs that justifies its extra components and its license, as [ADR 1012](../phase-1-russetleaf-dev/adr/1012-opencost-and-aws-billing.md) found.
4. **Security tools:** keep Prowler, Falco, Trivy Operator and Kubescape; Security Hub and GuardDuty Runtime Monitoring cover the AWS side but not the on-premises cluster, and Security Hub is already in use for what it covers.
5. **The cluster:** keep the Talos cluster on premises for russetleaf.dev; EKS stays the Phase 3 demo platform, and whether russetleaf.dev ever moves to it is the migration plan's question, pending the operator.
6. **The database:** keep MariaDB under MariaDB Operator on premises; RDS for MariaDB is the Phase 3 database and the target of any migration, not a replacement on premises.

## Constraint: open-source tools by default

[ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) is a constraint this analysis works within, not one of its findings: "prefer tools under an OSI-approved open-source license", and a tool that is not "is either replaced by an open-source alternative or added to the exceptions" with its reason. A managed service this analysis recommended would need to be either compatible with the open-source tool it replaces (the same software, hosted) or an exception recorded in that ADR. AWS's own services are already a recorded exception ("The platform is built on them by design").

## Summary table

Prices were read from each vendor's public pricing page on 2026-12-29, in dollars (USD), before tax. **Build hours** are the hours Timewarrior recorded under the plan step that builds each part, on 2026-12-29; steps under way are marked, and steps not started show none. The project has no Timewarrior tag for operating a part once it is built, so the operating hours after go-live are not yet measured (see [Assumptions](#assumptions)).

| Self-hosted part | Managed alternative | Managed price at the project's scale (read 2026-12-29) | Build hours so far (step) | Recommendation |
|---|---|---|---|---|
| Prometheus, Loki, Tempo and Grafana | Grafana Cloud | Free tier: 10k active series, 50 GB logs and 50 GB traces a month, 14-day retention, 3 users; Pro: $19 a month plus usage. The project's usage is not yet measured | 7.9 (4.4); 3.2 (4.6, under way); none (7.4, not started) | Keep (1) |
| Argo CD | Akuity Platform (managed Argo CD) | Pro "starts at $495/month", for 50 Argo CD applications | 4.9 (3.1) | Keep (2) |
| OpenCost | Kubecost (IBM) | Foundations, "Always free": "up to 250 cores", "15-day metric retention"; paid plans "Contact sales" | none (7.3, not started) | Keep (3) |
| Prowler, Falco, Trivy Operator, Kubescape | Security Hub on its own, and GuardDuty Runtime Monitoring | Security Hub: per resource unit (the page's example uses $3.75 a unit a month), 30-day trial; GuardDuty Runtime Monitoring for EKS: $1.50 per vCPU a month for the first 500, about $15 a month for the Phase 3 nodes' 10 vCPUs | none (7.1, 7.2 and 7.5, not started) | Keep (4) |
| The Talos cluster on premises | Amazon EKS | Control plane $0.10 per cluster an hour (about $73 a month); worker nodes about $91–$120 a month at the Phase 3 size (the [Phase 3 design](../phase-3-aws-russetleaf-dev/design.md#estimated-monthly-aws-costs)'s figure, to be re-read) | 13.9 (2.2) | Keep (5) |
| MariaDB under MariaDB Operator | Amazon RDS for MariaDB | About $95–$97 a month for db.t4g.medium Multi-AZ, plus about $12 for 50 GB of storage and about $22 for RDS Proxy (the Phase 3 design's figures; AWS's price table did not render on 2026-12-29, so they are re-read by decision 2's method) | 4.6 (4.5, under way; estimate 26–40) | Keep (6) |

## Evidence

### 1. Observability

- **Price** ([Grafana pricing](https://grafana.com/pricing/), read 2026-12-29): the Free tier is "Limited to 10k active series per month" for metrics, "Limited to 50 GB ingested per month" for logs and for traces, each with "14 day retention", and "Limited to 3 active users per month". The Pro tier has a "Platform fee of $19 per month", with metrics that start "at $6.50/ 1k series", logs and traces that start at $0.05 a GB to process, $0.40 a GB to write and $0.10 a GB to retain, and users from "$8/ active user".
- **The free tier's retention does not meet the design:** the security logs are kept 90 days ([ADR 1058](../phase-1-russetleaf-dev/adr/1058-security-detections-as-code.md); step 7.1 sets the `security` tenant's 90-day retention), and the Free tier keeps 14. So the comparison is with Pro, whose cost depends on volumes the project has not measured yet.
- **Missing input:** Loki's daily log volume, a week after step 4.6 (a row in the Phase 1 roadmap's [lead times](../phase-1-russetleaf-dev/roadmap.md#lead-times), not started), and Prometheus's active series (`prometheus_tsdb_head_series`, step 4.4). Once both are known, the Pro price at that volume goes into the table.
- **What the project would gain:** no Loki, Tempo or Prometheus storage to run on the cluster's nodes, and dashboards and alerts that stay reachable when the cluster is down.
- **What it would lose:** a new supplier holding the logs, which include security events, outside the project's AWS accounts; a recurring cost that grows with volume; and the same stack on both sites, since Phase 3 runs it on EKS at no extra charge ([Phase 3 design](../phase-3-aws-russetleaf-dev/design.md#estimated-monthly-aws-costs): "run on the existing worker nodes", $0). Outside monitoring when the cluster is down is already covered by Better Stack's external checks ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s exceptions).
- **License:** Grafana, Loki and Tempo are AGPLv3 ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s references); Grafana Cloud hosts the same software, so it would be compatible with the open-source rule as a hosted service, but would still be a new supplier.

### 2. Argo CD

- **Price** ([Akuity pricing](https://akuity.io/pricing), read 2026-12-29): the Pro plan "Starts at $ 495/month", including "1 Argo CD Instance, 1 Kargo Instance, Insights and Dashboards" and starting "at 50 Argo CD Applications"; there is no free plan, and the Enterprise plan is "Contact sales for pricing".
- **Hours:** step 3.1 (the structure and the Argo CD bootstrap) took 4.9 hours by Timewarrior, against $5,940 a year for the managed plan.
- **What the project would gain:** Argo CD's upgrades and its high availability run by the vendor.
- **What it would lose:** a hosted control plane that reaches into the on-premises cluster from outside, a new trust boundary for the [threat model](../security/threat-model.md); and a proprietary platform around the open-source Argo CD, which would be an exception under [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md).

### 3. Cost allocation

- **Price** ([IBM Kubecost](https://www.ibm.com/products/kubecost), read 2026-12-29; `kubecost.com/pricing` redirects there): Foundations is "Always free", with "Unlimited clusters up to 250 cores", "15-day metric retention" and "Unlimited users"; the Enterprise plans list no price ("Contact sales").
- **The earlier decision:** [ADR 1012](../phase-1-russetleaf-dev/adr/1012-opencost-and-aws-billing.md) rejected Kubecost because it "runs more components (memory `rl-onprem-cp01` cannot spare) and would differ between sites; the Cost Explorer report covers reconciliation more simply". The price adds nothing to that: the free tier costs nothing, so the trade is the same one the ADR made.
- **Hours:** step 7.3 has not started.
- **License:** OpenCost is the open-source project; Kubecost's own product is IBM's, so it would need an exception under [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md).

### 4. Security tools

- **Security Hub price** ([AWS Security Hub pricing](https://aws.amazon.com/security-hub/pricing/), read 2026-12-29): the page prices the Essentials plan per "Resource unit / mo", with no unit price in its table; its "Small to medium account" example uses "$3.75/resource unit", with threat detection analytics at "$4.00/M" events and security data processing at "$0.55/GB (first 1,000 GB tier)". "Try the AWS Security Hub Essentials plan at no cost with a 30-day free trial."
- **GuardDuty price** ([Amazon GuardDuty pricing](https://aws.amazon.com/guardduty/pricing/), read 2026-12-29; the page's price table did not render, so the figures come from its examples, in US East (N. Virginia)): EKS Runtime Monitoring at "$1.50 per vCPU (for first 500 vCPUs)", after "a free 30-day trial". At the Phase 3 node pools' size (2 × t3.medium in the managed node group and about 3 × t3.medium in Karpenter's pool, about 10 vCPUs), that is about $15 a month, in line with the Phase 3 design's "roughly $10–$20/month".
- **Coverage:** the Security Hub CSPM standards already run organization-wide (Phase 1 step 2.1b), so "Security Hub on its own" means dropping the other four tools. The pricing pages price GuardDuty Runtime Monitoring for workloads on AWS; whether it can monitor a cluster outside AWS is not stated there, and is checked by the verifier when the step is built. Falco, Trivy Operator and Kubescape watch and scan the on-premises cluster, which neither service is priced for, and Prowler's checks complement Security Hub's in the AWS accounts.
- **Hours:** steps 7.1, 7.2 and 7.5 have not started.
- **For Phase 3:** the Phase 3 design runs Falco on EKS at no extra charge and names GuardDuty Runtime Monitoring as the alternative at about $10–$20 a month; a change there is a Phase 3 decision, not this document's.

### 5. The cluster

- **Price** ([Amazon EKS pricing](https://aws.amazon.com/eks/pricing/), read 2026-12-29): "$0.10 per cluster per hour" with standard Kubernetes version support, and "$0.60 per cluster per hour" with extended support. At standard support, about $73 a month for the control plane. The worker nodes are about $91–$120 a month at the Phase 3 size ([Phase 3 design](../phase-3-aws-russetleaf-dev/design.md#estimated-monthly-aws-costs)), a figure from when the design was written, which the capacity plan re-reads by decision 2's method.
- **Hours:** step 2.2 (the Talos cluster) took 13.9 hours by Timewarrior.
- **Missing input:** the on-premises cluster's running cost a month, from step 7.3's OpenCost figures, not started; until then the comparison is hours against the AWS bill only.
- **What the project would gain:** no control plane to upgrade (Talos 1.14's community support ended on 2026-12-23, [improvements list](../phase-1-russetleaf-dev/improvements.md) row I1-108), and nodes that scale.
- **What it would lose:** a recurring bill for capacity the project already owns, and the on-premises design the whole of Phase 1 is built around ([ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md)).
- **Pending:** moving russetleaf.dev onto EKS is a migration, which the migration plan describes and the operator decides (the step 8.7 spec's decision 1, pending); this row does not recommend one.

### 6. The database

- **Price:** [Amazon RDS for MariaDB pricing](https://aws.amazon.com/rds/mariadb/pricing/) did not render its price tables when read on 2026-12-29; the only figure shown was "CPU credits are charged at $0.075 per vCPU-hour" for T4g and T3 classes. The table above uses the [Phase 3 design](../phase-3-aws-russetleaf-dev/design.md#estimated-monthly-aws-costs)'s figures (db.t4g.medium, Multi-AZ, about $95–$97 a month; 50 GB gp3 storage about $12; RDS Proxy about $22), which are re-read by decision 2's method (pending).
- **Hours:** step 4.5 had 4.6 hours on 2026-12-29 and is under way, against an estimate of 26–40 that includes the replica recovery, the secret rotation and a second failover run ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-28). Those hours are the cost of building on premises what Multi-AZ RDS provides.
- **What the project would gain:** failover, backups and point-in-time restore run by AWS.
- **What it would lose:** RDS runs in AWS, not beside the on-premises cluster, so every query would cross the internet or the WireGuard tunnel; a managed database for russetleaf.dev only makes sense as part of a migration, which is decision 1's subject.

## Assumptions

- Prices are list prices on 2026-12-29, on demand, in `us-east-1` for AWS, before tax and without Savings Plans, Reserved Instances or negotiated discounts.
- **Build hours** are Timewarrior's hours under each step's tag on 2026-12-29 (`timew summary :all <step>`). They include specs, guides and checks done under that tag, and exclude `pm`, so they understate the full cost of building each part.
- **Operating hours** after go-live are not yet recorded per part: Timewarrior's tags name plan steps, not components. Until they are, the cost of running each part is the update and incident work its steps and runbooks describe, not a measured figure.
- The project's scale is that of the Phase 1 design: one operator, one site, a three-node cluster.

## When to revisit

- Step 7.3 closes, with the on-premises cluster's running cost a month (rows 5 and 6).
- A week after step 4.6, with Loki's daily volume, and once Prometheus's active series are read (row 1).
- Steps 7.1, 7.2 and 7.5 close, with their hours (row 4).
- The operator answers the step 8.7 spec's decision 1 or 2 (rows 5 and 6).
- Phase 3 step 5.4 measures EKS costs, which replace every AWS estimate here.
- A vendor changes its pricing or its license, or a second operator joins, which changes the hours side of every row.
- At each quarterly review of the [improvements list](../phase-1-russetleaf-dev/improvements.md).

## References

- Amazon EKS: ["Amazon EKS pricing"](https://aws.amazon.com/eks/pricing/), checked 2026-12-29
- Amazon GuardDuty: ["Amazon GuardDuty pricing"](https://aws.amazon.com/guardduty/pricing/), checked 2026-12-29
- Amazon RDS: ["Amazon RDS for MariaDB pricing"](https://aws.amazon.com/rds/mariadb/pricing/), checked 2026-12-29 (price tables not rendered)
- AWS Security Hub: ["AWS Security Hub pricing"](https://aws.amazon.com/security-hub/pricing/), checked 2026-12-29
- Akuity: ["Pricing"](https://akuity.io/pricing), checked 2026-12-29
- Grafana Labs: ["Grafana pricing"](https://grafana.com/pricing/), checked 2026-12-29
- IBM: ["IBM Kubecost"](https://www.ibm.com/products/kubecost), checked 2026-12-29
