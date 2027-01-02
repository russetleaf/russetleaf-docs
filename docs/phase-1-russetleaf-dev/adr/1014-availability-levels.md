# ADR 1014: Availability levels: on-premises environment without HA; AWS designed for HA but run as a demo

- **Status:** Accepted; updated by [ADR 1020](1020-three-node-ha-onprem-cluster.md); the AWS management account's loss added 2026-12-20; the demo's NAT cut removed and the always-on cost updated 2026-12-29
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1 (the on-premises cluster). Later: Phase 3 adds aws.russetleaf.dev's availability while running.

> **Update ([ADR 1020](1020-three-node-ha-onprem-cluster.md), 2026-11-01):** The on-premises environment now has **three control-plane nodes** with a virtual IP, replicated MariaDB with automatic failover, and spread workloads, so it **survives any single node failure** (recovery point: seconds; recovery time: about a minute). Power and internet remain single points of failure; a UPS is recommended. The "Future changes" items 1, 3 and 4 for the on-premises environment are now done; the table below describes the original two-node state.

> **Update ([Phase 3 decision log](../../phase-3-aws-russetleaf-dev/plan.md#decision-log), 2026-12-29, later the same day):** WordPress runs on a dedicated Karpenter node pool ([Phase 3 step 1.4 spec](../../specs/phase-3/1.4-eks-cluster.md#decisions), decision 2: C), about three `large` spot nodes during a demo, which raises the demo hour to about $0.90 and the full design left running to about $586–748 a month (the [Phase 3 design](../../phase-3-aws-russetleaf-dev/design.md#estimated-monthly-aws-costs)'s cost table); future change 2 for AWS and the alternative "Running aws.russetleaf.dev always-on" below give the new figure. The availability levels are unchanged.
>
> **Update ([Phase 3 decision log](../../phase-3-aws-russetleaf-dev/plan.md#decision-log), 2026-12-29):** **the demo now runs the production NAT design.** The operator chose three zonal NAT gateways, one per availability zone, for the demo VPC ([Phase 3 step 1.3 spec](../../specs/phase-3/1.3-network.md#decisions), decision 1: B; the [step 0.2 spec](../../specs/phase-3/0.2-decisions.md#decisions)'s decision 4), so the single NAT Gateway is **no longer a demo cut**, and aws.russetleaf.dev has no deliberate cut to high availability while it runs: an availability zone's outage during a demo no longer cuts the other zones' internet egress. AWS's guidance is met: "To improve resiliency, create a NAT gateway in each Availability Zone, and configure your routing to ensure that resources use the NAT gateway in the same Availability Zone" ([NAT gateway basics](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-basics.html)). The two extra gateways and their addresses add about $0.10 to the demo hour, now about $0.80. The table's "Deliberate demo cuts" row, the decision's "one deliberate demo cut", future change 1 for AWS and the alternative "Removing the demo cut" are struck through below. Whether the production design documented here moves to a regional NAT gateway is decision 8 of the step 0.2 spec, pending the operator.

> **Update ([decision log](../plan.md#decision-log), 2026-12-20):** **Losing the AWS management account for good** (risk R21 in the [risk register](../../security/risk-register.md)) loses every member account with it, and is now a recovery target of its own (below). The site is whole again within about an hour, since it serves from the cluster and its media are served from their copy in Cloudflare R2; the rebuild of the AWS side takes 1–3 days, up to 12 or more, and that time affects only the backups, the logs and the security accounts. The time is partly AWS's account quota for a new Organization, and partly the choice of AWS's free Basic support plan over a paid one, made for its cost.

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "A third on-premises node (with spare disks and memory) becomes available" is met in part: `rl-onprem-cp03` exists ([ADR 1020](1020-three-node-ha-onprem-cluster.md)), with 16 GB and one 256 GB disk, so the third node is there but the spare disks are not. Whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands.

## Context

High availability (HA) means a site keeps working when a single component (a node, a disk, a zone, a database instance) fails. It usually means running more than one of everything, which costs money and hardware. The two sites differ:

*[The table below describes the **original two-node** on-premises environment. Current state ([ADR 1020](1020-three-node-ha-onprem-cluster.md)): three control-plane nodes with a virtual IP, MariaDB primary–replica replication with automatic failover, and WordPress, the ingress and cloudflared spread across nodes; the on-premises environment now survives any single node failure, with power and internet still single points of failure.]*

| | russetleaf.dev (Talos, on-premises) | aws.russetleaf.dev (EKS, AWS) |
|---|---|---|
| Kubernetes control plane | **Single node** (`rl-onprem-cp01`): if it fails, the cluster is down | **HA by default**: AWS runs the EKS control plane across three availability zones |
| Worker nodes | Two boxes with distinct roles; losing either loses its workloads | Karpenter nodes across three zones; WordPress has 3+ replicas spread across zones |
| Database | Single MariaDB on local disk; backups every 6 hours | **RDS Multi-AZ** behind RDS Proxy (failover in seconds) |
| Cache | Single Valkey | ElastiCache primary + replica in different zones |
| Storage | Local disks, no replication ([ADR 1010](1010-local-storage-no-ceph.md)) | EBS and S3 (replicated by AWS) |
| Network path | One site internet connection and power supply; cloudflared has 2 replicas, but on the same box | CloudFront and a multi-zone ALB |
| Deliberate demo cuts | — | ~~**One NAT Gateway** instead of three~~ None since 2026-12-29: three NAT Gateways, one per zone (Update above) |
| Availability over time | Up 24/7, with single points of failure everywhere | **Only during demos**; the always-on edge serves an offline page otherwise |
| Region | One on-premises | One AWS region (`us-east-1`) |

## Decision

- ~~**russetleaf.dev: no high availability.**~~ **Superseded by [ADR 1020](1020-three-node-ha-onprem-cluster.md)** (highly available for a single node failure; the rest of this bullet describes the original on-premises environment). Single points of failure were accepted because the hardware (two 8 GB nodes) and the budget do not allow redundancy. Protection comes from **recovery**, not redundancy: everything is rebuilt from Git (OpenTofu, Argo CD), and the database is restored from S3 backups.
- **aws.russetleaf.dev: a highly available design, run in demo mode.** It is HA *within one region while running* (EKS control plane, nodes across zones, RDS Multi-AZ, ElastiCache replica, multi-zone ALB, CloudFront), ~~with one deliberate demo cut (one NAT Gateway),~~ with a NAT Gateway in each zone since 2026-12-29 (Update above), and it is not always running.
- **Recovery targets** (recovery point = how much data can be lost; recovery time = how long until the site is back):

| | Recovery point | Recovery time |
|---|---|---|
| russetleaf.dev, single node or disk loss (**current**, three nodes; [ADR 1020](1020-three-node-ha-onprem-cluster.md)) | Seconds (MariaDB replication lag) | About a minute (database failover; other workloads already on other nodes) |
| ~~russetleaf.dev, node or disk loss (original two-node on-premises environment)~~ | ~~≤ 6 hours (MariaDB backup interval); media, logs and traces are in S3~~ | ~~A few hours: rebuild the node or cluster from Git, restore the latest backup~~ |
| russetleaf.dev, disaster (data corrupted or on-premises environment lost) | ≤ 6 hours (MariaDB backup interval) | 1–2 days with new hardware (see the [disaster recovery plan](../disaster-recovery.md)) |
| russetleaf.dev, site outage (power, internet) | None (data is intact) | Until power or internet returns; the external uptime check alerts |
| russetleaf.dev, the AWS management account lost for good (risk R21) | None for the site, whose database is on the cluster; the media back to their last daily copy in Cloudflare R2 | **About an hour for the site:** its pages never stop, and its media URL is switched to their copy in R2. **1–3 days, up to 12 or more, for the AWS side,** which affects only the backups, the logs (Loki, Tempo, CloudTrail) and the security accounts (see below) |
| aws.russetleaf.dev, node, zone or database failure (while running) | Seconds (RDS Multi-AZ, synchronous replication) | Seconds to minutes (Kubernetes rescheduling, RDS failover, Karpenter replacing nodes) |
| aws.russetleaf.dev, between demos | Content kept in the final RDS snapshot and the media bucket | The next `demo-up` (about 20–30 minutes) |
| aws.russetleaf.dev, regional outage | Last snapshot or backup | Not covered: single region |

**Why the AWS side takes days after the management account is lost for good.** The member accounts cannot be reached or moved without their management account (the [disaster recovery plan](../disaster-recovery.md#scenarios), "Management account compromised or lost"), so the AWS side is rebuilt in a new Organization from OpenTofu, in two parts:

- **Within 1–3 days:** a new management account, then the accounts that fit under the new Organization's first account quota (the management account, russetleaf-onprem and russetleaf-shared-services), which bring back the media bucket, the backups, External Secrets, SES and the state bucket.
- **Up to 12 days or more:** the other accounts (Security Tooling, Log Archive, Backup and the policy test account) wait for AWS to raise that quota. AWS's [Organizations quotas](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_reference_limits.html) page says "Newly created accounts and organizations might experience a quota below the default of 10 accounts", and [Service Quotas](https://docs.aws.amazon.com/servicequotas/latest/userguide/request-quota-increase.html) says "Larger increase requests take time to review, process, approve, and deploy", with no time given; this project's Organization started at 5, and its increase took 12 days (2026-12-07 to 2026-12-19). Until then the security services and the Backup account's copies are missing, while the copies in R2 stay.

**No paid AWS Support plan, for its cost.** Every account is on **Basic**, which is free and "offers assistance for account and billing questions and service quota increases" ([AWS Support plans](https://docs.aws.amazon.com/awssupport/latest/user/aws-support-plans.html)), with no response times. The cheapest paid plan, **Business Support+**, costs the greater of "$29/month per account" or a share of the monthly AWS charges ([AWS Support pricing](https://aws.amazon.com/premiumsupport/pricing/)), so about $200 a month for the Organization's seven accounts, more than twice the project's $85 monthly ceiling across all suppliers; **Enterprise Support** starts at "$5k/month". A paid plan answers a "Production system down" case within "1 hour" and a "Business-critical system down" case in "Less than 30 minutes" on Business Support+ ([AWS Support case management](https://docs.aws.amazon.com/awssupport/latest/user/case-management.html)), so a person at AWS would work on an account recovery or the quota sooner. AWS does not say that a paid plan speeds up a quota increase or an account recovery itself, so the days could shrink but are not promised to; for a site with no paying users, whose pages do not stop, that is not worth its cost.

**Against common practice.** AWS's whitepaper [Disaster Recovery of Workloads on AWS](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html) (Figure 6, "Disaster recovery strategies") gives recovery points and times of "Hours" for backup and restore, "10s of minutes" for a pilot light, "Minutes" for a warm standby and "Real-time" for multi-site active/active. A mission-critical application would need minutes, with a paid support plan and a standby that does not depend on one management account. russetleaf.dev's site meets about an hour through the R2 copy; its AWS side is at the backup-and-restore end, by choice.

## Future changes that would enable HA

**On-premises (russetleaf.dev):**

1. ~~**A third node, and three control-plane nodes** (Talos supports control-plane nodes that also run workloads), with Talos's **shared virtual IP** for the Kubernetes API. Roughly **$150–300** for a used mini PC.~~ **Done ([ADR 1020](1020-three-node-ha-onprem-cluster.md)).**
2. **Replicated storage** (Rook-Ceph or Longhorn) once three nodes with spare disks and memory exist ([ADR 1010](1010-local-storage-no-ceph.md)).
3. ~~**MariaDB replication** (MariaDB Operator supports replicated and Galera clusters)~~ **Done ([ADR 1020](1020-three-node-ha-onprem-cluster.md)):** primary–replica replication with automatic failover. ~~and **Valkey with Sentinel**~~ Not planned: Valkey stays single, since it is a cache and WordPress falls back to the database ([ADR 1020](1020-three-node-ha-onprem-cluster.md)).
4. ~~**Spread workloads** (cloudflared, ingress-nginx, WordPress) across nodes with anti-affinity and PodDisruptionBudgets.~~ **Done ([ADR 1020](1020-three-node-ha-onprem-cluster.md)).**
5. A **UPS** for all three nodes and the router (roughly **$100–200**), and optionally a **backup internet connection** (a 4G/5G failover router, roughly **$15–30/month** for a data plan).

**AWS (aws.russetleaf.dev):**

1. ~~**Three NAT Gateways** (one per zone): about **+$65/month** if running 24/7.~~ **Done (2026-12-29, Update above):** the demo runs three, about $0.10 more per demo hour.
2. **Always-on operation:** the full **~$586–748/month** in the Phase 3 design's cost table.
3. **Multi-region disaster recovery:** cross-region copies of RDS snapshots and S3 data (backup-and-restore costs little more than storage), or a warm standby in a second region with **Route 53 failover** (roughly doubles the cost).

## Alternatives considered

- **A paid AWS Support plan** (Business Support+, about $200 a month for seven accounts): faster answers from AWS after the management account is lost, without a promise that the quota or the recovery itself is faster; rejected for its cost (above).
- **A standby AWS Organization**, kept empty with its quota already raised: improvement I1-26 in the [improvements list](../improvements.md), deferred to Phase 3.
- **Building HA on premises now:** needs a third node, more memory and replicated storage; not affordable with the current hardware, and recovery from Git plus backups is adequate for a small site with no paying users.
- **Running aws.russetleaf.dev always-on with full HA:** about $586–748/month, far over the operating budget's $85/month ceiling during the build ([ADR 1072](1072-project-budgets.md)).
- ~~**Removing the demo cut (three NAT Gateways) during demos:** adds cost for every demo hour, for resilience that a demo rarely needs; documented as "production would use three" instead.~~ Chosen on 2026-12-29 (Update above).

## Consequences

- Both sites' limits are explicit, with numbers, rather than implied.
- russetleaf.dev has outages when the site power or the internet fails (since [ADR 1020](1020-three-node-ha-onprem-cluster.md), not when a single node or disk fails); the uptime check and dead man's switch alert on them.
- aws.russetleaf.dev runs the full HA design only when it is needed, without paying for it around the clock.
- Recovery depends on the backups, OpenTofu and GitOps working, which makes the monthly restore test and occasional rebuild rehearsal important.

## When to revisit

- aws.russetleaf.dev starts serving real users, or must be always-on.
- A third on-premises node (with spare disks and memory) becomes available.
- Site outages become frequent enough to justify a UPS or backup internet connection.
- A requirement for regional disaster recovery appears.
- aws.russetleaf.dev serves real users from AWS (Phase 3), so losing the management account stops a site: a paid AWS Support plan and the standby Organization (improvement I1-26) are reconsidered.

## Pending revisit (2026-12-29)

**Decision 1 of 1: do the on-premises availability levels stand now that the third node exists?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** The trigger "A third on-premises node (with spare disks and memory) becomes available" is met for the node: `rl-onprem-cp03` (Intel Core i5-8500T, 16 GB, one 256 GB NVMe disk) joined as the third control-plane node ([ADR 1020](1020-three-node-ha-onprem-cluster.md)), which already moved the on-premises site to surviving any single node failure. What the trigger named beyond that, future change 2 (replicated storage once three nodes "with spare disks and memory exist"), is not met: each node has one disk, used by Talos, and the design's memory budget for `rl-onprem-cp03` is about 11–14 GB of its 16 GB. Judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:**

- NIST SP 800-53 Rev. 5, CP-10 System Recovery and Reconstitution ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/cp/cp-10/), read 2026-12-29): "Provide for the recovery and reconstitution of the system to a known state within [Assignment: organization-defined time period consistent with recovery time and recovery point objectives] after a disruption, compromise, or failure." The control leaves the objectives to the organization; this ADR's recovery-targets table sets them.
- Ceph, [Minimum Hardware per Daemon](https://docs.ceph.com/en/latest/start/minimum-hardware/), read 2026-12-29: `ceph-osd` ">= 4 GiB per OSD", `ceph-mon` ">= 5 GB per daemon (large / production clusters need more)".

**Options:**

- **A: the levels stand as [ADR 1020](1020-three-node-ha-onprem-cluster.md) updated them;** the trigger is recorded as met for the node and not for spare disks, and future change 2 stays with [ADR 1010](1010-local-storage-no-ceph.md)'s own revisit brief. What gets built: this ADR's trigger reworded to "spare disks on all three nodes". Cost: about 0.25 hours, $0. Risk: none new; the recovery targets (seconds of data, about a minute) already meet CP-10 as the table sets them. Work later: none. Departure: none.
- **B: plan replicated storage now,** buying a second disk for each node and adding a step for Longhorn or Rook-Ceph. What gets built: a new plan step (about 12–20 hours), three disks bought, and [ADR 1010](1010-local-storage-no-ceph.md) reversed. Cost: the disks (a purchase) and the hours. Risk: storage daemons take memory that `rl-onprem-cp03` does not have to spare (Ceph alone asks at least 4 GiB per OSD and 5 GB per monitor). Work later: a storage system to run and upgrade. Departure: from the plan (new scope) and [ADR 1010](1010-local-storage-no-ceph.md).

**Recommendation: A.** CP-10 asks for recovery within the organization's own objectives, and MariaDB's replication already meets this ADR's (seconds and about a minute) for a node or disk loss; replicated storage would protect state that the design keeps out of the cluster on purpose, at a memory cost the third node cannot carry.

## Open items

- Phase 1 step 2.2: rehearse a full rebuild of the cluster from Git and record the actual recovery time.
- Phase 1 step 4.5: confirm the 6-hour recovery point with the backup schedule.
- Phase 3 step 3.1: test a forced RDS failover (already planned) and a node loss; record recovery times.

## References

- AWS: ["Quotas and service limits for AWS Organizations"](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_reference_limits.html), checked 2026-12-27
- AWS: ["Requesting a quota increase"](https://docs.aws.amazon.com/servicequotas/latest/userguide/request-quota-increase.html), checked 2026-12-27
- AWS: ["AWS Support Plans"](https://docs.aws.amazon.com/awssupport/latest/user/aws-support-plans.html), checked 2026-12-27
- AWS: ["AWS Support Plan Pricing"](https://aws.amazon.com/premiumsupport/pricing/), checked 2026-12-27
- AWS: ["Case management"](https://docs.aws.amazon.com/awssupport/latest/user/case-management.html), checked 2026-12-27
- AWS: ["Disaster recovery options in the cloud"](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html), checked 2026-12-27
- Ceph: ["Minimum Hardware per Daemon"](https://docs.ceph.com/en/latest/start/minimum-hardware/), checked 2026-12-29
- NIST: ["CP-10: System Recovery and Reconstitution"](https://csf.tools/reference/nist-sp-800-53/r5/cp/cp-10/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
