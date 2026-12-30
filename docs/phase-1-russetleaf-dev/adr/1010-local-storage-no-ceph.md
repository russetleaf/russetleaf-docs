# ADR 1010: Local storage with S3 backups; no Ceph (Rook) or Longhorn

- **Status:** Accepted; updated by [ADR 1020](1020-three-node-ha-onprem-cluster.md)
- **Date:** 2026-11-01
- **Applies to:** russetleaf.dev (on-premises environment). aws.russetleaf.dev uses AWS's managed EBS and S3.
- **Phase:** 1.

> **Update ([ADR 1020](1020-three-node-ha-onprem-cluster.md), 2026-11-01):** The on-premises cluster now has three nodes. Still no Ceph (memory per storage daemon) and no Longhorn (unnecessary): **database availability now comes from MariaDB primary–replica replication with automatic failover** (primary on `rl-onprem-cp03`, replica on `rl-onprem-cp01`), so a node or disk loss costs seconds of data, not hours. The 6-hourly S3 backups remain for disasters.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** Ceph's documentation now asks more memory for its monitors than the "roughly 1–2 GB each" under Alternatives considered: "Minimum Hardware per Daemon" gives `ceph-mon` ">= 5 GB per daemon", and "CPU and Memory Sizing" recommends 32 GiB for the monitor and manager of very small clusters ([References](#references)). The decision stands: the higher figures make Rook-Ceph less workable on these nodes, not more.

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "A third node (or more) with spare disks and enough memory" is met for the node only: `rl-onprem-cp03` exists ([ADR 1020](1020-three-node-ha-onprem-cluster.md)) with 16 GB and one disk. Whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands.

## Context

**Ceph** is a distributed storage system that pools several servers' disks into replicated block, file and S3-compatible object storage, healing itself when a disk or server fails. **Rook** is the Kubernetes operator that runs Ceph inside a cluster, and Rook-Ceph is a standard choice for on-premises Kubernetes needing resilient storage. **Longhorn** is a lighter distributed block storage system for Kubernetes. Earlier versions of the design listed "local-path-provisioner or Longhorn" for on-premises storage.

*[Original two-node state; see [ADR 1020](1020-three-node-ha-onprem-cluster.md) for the current three-node cluster.]* The on-premises cluster has two nodes with 8 GB of RAM each (`rl-onprem-cp01` already uses about 6–7 GB; `rl-onprem-cp02` is dedicated to the LLM), and probably one disk per node, used by Talos. The design keeps state **out of the cluster** on purpose: media, logs, traces and database backups are in S3, and code is in the image. Only MariaDB, Valkey and a few caches use local disk.

## Decision

- Use **local-path-provisioner** for all on-premises persistent volumes.
- Protect the one important piece of in-cluster state, the **MariaDB database**, with **logical backups to S3 every 6 hours** (instead of daily), giving a **recovery point of at most 6 hours** of lost posts and settings, and an alert if the last successful backup is more than 7 hours old.
- Recover from a lost node by rebuilding from Git (OpenTofu, Argo CD) and restoring MariaDB from the latest backup.
- **Do not use Ceph (Rook) or Longhorn.**

## Alternatives considered

- **Rook-Ceph:** needs at least three nodes for a healthy cluster (monitor quorum, three data copies), spare disks for Ceph to manage, and a lot of memory: each storage daemon (OSD) defaults to about 4 GB, plus monitors and a manager at roughly 1–2 GB each. The on-premises cluster has none of this to spare.
- **Longhorn:** lighter than Ceph, but also wants three nodes to replicate volumes, and still adds memory and disk overhead on `rl-onprem-cp01`.
- **Daily backups only (the previous plan):** simpler, but up to a day of posts could be lost.
- ~~**MariaDB replication to a second instance:** would need `rl-onprem-cp02`'s memory, which is reserved for the model.~~ **Superseded by [ADR 1020](1020-three-node-ha-onprem-cluster.md):** with a third node, the replica runs on `rl-onprem-cp01` (`rl-onprem-cp03` took over the main workloads), so replication is now used.

## Consequences

- No storage system to run, upgrade or debug; no memory spent on storage daemons.
- A failure of `rl-onprem-cp01`'s disk means rebuilding the cluster and restoring the database, losing up to **6 hours** of changes, with some downtime while restoring. Acceptable for one small site with frequent backups.
- Backup storage grows (four backups a day, kept about 60 days by the bucket's lifecycle rule); still only a few MB each, so cost stays under $1/month.

## When to revisit

- A third node (or more) with spare disks and enough memory (for example, three mini PCs with 32 GB each): Rook-Ceph or Longhorn becomes realistic.
- A requirement for a recovery point of minutes rather than hours: add MariaDB binary-log shipping to S3 (point-in-time recovery) or replication.
- Workloads that need shared (read-write-many) volumes in the cluster.

## Pending revisit (2026-12-29)

**Decision 1 of 1: does local storage without Ceph or Longhorn stand with three nodes?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** The cluster now has three nodes ([ADR 1020](1020-three-node-ha-onprem-cluster.md)): `rl-onprem-cp03` with 16 GB, `rl-onprem-cp01` and `rl-onprem-cp02` with 8 GB each, about 32 GB in all, and one disk each, used by Talos. The trigger asks for three nodes "with spare disks and enough memory (for example, three mini PCs with 32 GB each)"; the node count is met, the disks and memory are not. The design's budget for `rl-onprem-cp03` is about 11–14 GB of its 16 GB, and `rl-onprem-cp02` becomes the model's node in Phase 2. Judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:**

- NIST SP 800-53 Rev. 5, CP-10 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/cp/cp-10/), read 2026-12-29): "Provide for the recovery and reconstitution of the system to a known state within [Assignment: organization-defined time period consistent with recovery time and recovery point objectives] after a disruption, compromise, or failure."
- Ceph, [Minimum Hardware per Daemon](https://docs.ceph.com/en/latest/start/minimum-hardware/), read 2026-12-29: `ceph-osd` ">= 4 GiB per OSD"; `ceph-mon` ">= 5 GB per daemon (large / production clusters need more)". Three monitors and three OSD daemons alone would ask at least 27 GB, most of the cluster's 32 GB.

**Options:**

- **A: the decision stands:** local-path-provisioner, MariaDB replication ([ADR 1020](1020-three-node-ha-onprem-cluster.md)) and the 6-hourly S3 backups; the trigger recorded as met for the node count only. What gets built: nothing beyond this ADR's text. Cost: about 0.25 hours, $0. Risk: unchanged; a disk loss costs seconds of MariaDB data and the other volumes are caches. Work later: none. Departure: none.
- **B: Longhorn on three nodes,** with a second disk bought for each. What gets built: three disks, Longhorn's chart, a StorageClass and a migration of the volumes (about 10–16 hours). Cost: the disks (a purchase) and the hours. Risk: Longhorn's manager and engines on every node take memory from `rl-onprem-cp03`'s remaining few GB and from the 8 GB nodes; one more system to upgrade. Work later: Longhorn upgrades and backups. Departure: from this ADR and the plan (new scope).
- **C: Rook-Ceph.** As B, with Ceph's daemons. Risk: Ceph's documented minimums (above) exceed the memory the three nodes have. Departure: as B.

**Recommendation: A.** CP-10 asks for recovery within the organization's objectives, and with MariaDB replication the recovery point for a node or disk loss is already seconds; Ceph's minimums alone would take most of the cluster's memory, and Longhorn would add memory and a purchase to protect volumes the design keeps unimportant on purpose.

## Open items

- Phase 1 step 4.5: confirm the 6-hourly backups run within their window and record the backup size.
- ~~Phase 1 step 4.1: confirm local-path-provisioner is the only StorageClass~~: done 2026-12-16 ([step 4.1 spec](../../specs/phase-1/4.1-storage.md#outcome)).

## References

- Ceph: ["CPU and Memory Sizing"](https://docs.ceph.com/en/latest/start/hardware-cpu-memory/) ("`osd_memory_target` defaults to 4 GiB per BlueStore OSD"; 32 GiB for the monitor and manager of very small clusters), checked 2026-12-27
- Ceph: ["Minimum Hardware per Daemon"](https://docs.ceph.com/en/latest/start/minimum-hardware/) (`ceph-mon`: ">= 5 GB per daemon"; `ceph-osd`: ">= 4 GiB per OSD"), checked 2026-12-29
- NIST: ["CP-10: System Recovery and Reconstitution"](https://csf.tools/reference/nist-sp-800-53/r5/cp/cp-10/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
- Rook: ["CephCluster CRD"](https://rook.io/docs/rook/latest-release/CRDs/Cluster/ceph-cluster-crd/) (the monitor count: "The recommended value is most commonly 3"; `allowMultiplePerNode` "Should only be set to true in test environments"), checked 2026-12-27
- Longhorn: ["Settings"](https://longhorn.io/docs/latest/references/settings/) (Default Replica Count: 3), checked 2026-12-27
- Rancher: ["rancher/local-path-provisioner: Dynamically provisioning persistent local storage with Kubernetes"](https://github.com/rancher/local-path-provisioner) ("a way for the Kubernetes users to utilize the local storage in each node"), checked 2026-12-27
- AWS: ["S3 Pricing"](https://aws.amazon.com/s3/pricing/) (S3 Standard $0.023 per GB-month for the first 50 TB in US East (N. Virginia), read from AWS's Price List API offer file for the Region), checked 2026-12-27
