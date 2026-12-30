# ADR 3008: Karpenter for EKS nodes

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** the EKS cluster's nodes
- **Phase:** 3

> **Update ([decision log](../plan.md#decision-log), 2026-12-29):** the node operating system is **Bottlerocket**, not AL2023 (the operator's answer to decision 5 of the [step 0.2 spec](../../specs/phase-3/0.2-decisions.md#decisions)), confirmed by a spike at the start of step 1.4; if the spike fails, AL2023 stays. The `EC2NodeClass` below takes Bottlerocket's AMI family, a pinned Bottlerocket AMI version tracked by Renovate, and the kubelet limits in Bottlerocket's TOML user data where the `EC2NodeClass`'s kubelet settings do not cover them.

> **Update ([decision log](../plan.md#decision-log), 2026-12-29):** a second Karpenter NodePool, `web`, with its own `EC2NodeClass` `web`, runs WordPress apart from the platform services (the operator's answer to decision 2 of the [step 1.4 spec](../../specs/phase-3/1.4-eks-cluster.md#decisions): **C**, host pinning by sensitivity under NIST SP 800-190 §4.3.4). Its nodes carry the `Name` tag `rl-use1-web`, the label `workload=wordpress` and the taint `dedicated=wordpress:NoSchedule`; step 2.3 builds the pool, and step 3.1's WordPress AWS overlay adds the node affinity and toleration. The general NodePool below keeps the platform services. The pool's spot nodes raise the demo stack's cost from about $0.80 to about **$0.90 an hour**, the figure under Consequences.

## Context

EKS nodes cost money by the hour, demos are short, and traffic during a load test varies widely. Fixed managed node groups would sit partly idle and cannot pick cheaper instance types or spot capacity flexibly.

## Decision

- **A small managed node group** (two nodes) runs Karpenter itself, CoreDNS and other system pods.
- **Karpenter** creates all other nodes from a **general NodePool** (spot and on-demand, several instance families) for platform services, and WordPress's nodes from the tainted NodePool `web` (see the second Update above), each with **consolidation** to remove idle or underused nodes and a disruption budget.
- **Spot interruption handling** through an SQS queue fed by EventBridge, so pods move before AWS reclaims a node.
- **Node settings** in the `EC2NodeClass`: Bottlerocket (AL2023 if step 1.4's spike fails; see the Update above) with a pinned AMI version tracked by Renovate, IMDSv2 with hop limit 1, encrypted root volumes, kubelet limits ([ADR 3004](3004-eks-component-hardening.md)), and the Cilium startup taint ([ADR 3003](3003-cilium-chaining-on-eks.md)).

## Alternatives considered

- **Cluster Autoscaler with managed node groups:** the older, widely used option, but slower, tied to node group definitions, and weaker at mixing instance types and spot.
- **EKS Auto Mode:** AWS manages Karpenter-style provisioning itself; simpler, but moves node configuration (instance families, spot use, consolidation) out of the project's code and review, and adds a per-node management fee.
- **Fargate:** no nodes to manage, but no DaemonSets (Falco, Cilium, Alloy), and less control.

## Consequences

- Nodes appear for load and disappear afterwards; spot keeps the demo cost near $0.90 an hour (the [design](../design.md#estimated-monthly-aws-costs)'s figure since 2026-12-29).
- Spot interruptions are part of normal operation and are tested.
- Karpenter is installed by OpenTofu and its NodePools by Argo CD, so both repos change when node settings change.

## When to revisit

- EKS Auto Mode's fees and flexibility change, or the cluster grows enough that its managed upgrades are worth more than the visible configuration.

## Open items

- Phase 3 step 1.5: Karpenter's infrastructure; step 2.3: the NodePools; step 5.4: scaling behavior under load.

## References

- Karpenter: ["Disruption"](https://karpenter.sh/docs/concepts/disruption/), checked 2026-12-27
- Karpenter: ["NodePools"](https://karpenter.sh/docs/concepts/nodepools/), checked 2026-12-27
- Karpenter: ["NodeClasses"](https://karpenter.sh/docs/concepts/nodeclasses/), checked 2026-12-27
- AWS: ["Amazon EKS Pricing"](https://aws.amazon.com/eks/pricing/), checked 2026-12-27
- AWS: ["Simplify compute management with AWS Fargate"](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html), checked 2026-12-27
