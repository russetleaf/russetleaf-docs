# ADR 3003: Cilium on EKS in chaining mode with the VPC CNI

- **Status:** Accepted (split from [ADR 1027](../../phase-1-russetleaf-dev/adr/1027-cilium-cni.md))
- **Date:** 2026-11-02
- **Applies to:** the EKS cluster
- **Phase:** 3

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27):** the VPC CNI's network policies now go beyond standard NetworkPolicies. From VPC CNI 1.21.0 it also enforces the cluster-wide `ClusterNetworkPolicy`, in admin and baseline tiers, at layers 3 and 4 ([AWS: "Limit Pod traffic with Kubernetes network policies"](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)); DNS-based egress rules (`ApplicationNetworkPolicy` with `domainNames`) also exist, but "are only applicable to workloads running in EC2 instances launched by EKS Auto Mode" ([AWS: "Using network policies with EKS Auto Mode"](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html)), and "Amazon EKS Auto Mode does not support alternate CNI plugins or network policy plugins" ([AWS: "Alternate CNI plugins for Amazon EKS clusters"](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html)). The **When to revisit** trigger "AWS adds DNS-based policies to the VPC CNI" is therefore met for EKS Auto Mode only. This design uses a managed node group and Karpenter, not Auto Mode, and the VPC CNI still has no HTTP rules or Hubble, so the decision stands until it is reviewed. The same AWS page states that Cilium is "not validated for isolated and confidential pods that run in Nitro Sandboxes at launch".

> **Update ([Phase 3 decision log](../plan.md#decision-log), 2026-12-29):** the revisit was held as decision 1 of the [step 1.4 spec](../../specs/phase-3/1.4-eks-cluster.md#decisions), which compared EKS Auto Mode with the VPC CNI's network policies (option A) against this decision (option B). The operator chose **B**, and this decision stands: the trigger "AWS adds DNS-based policies to the VPC CNI" is met only for nodes launched by EKS Auto Mode, which "does not support alternate CNI plugins or network policy plugins"; Auto Mode's policies give DNS-based rules but no HTTP rules and no Hubble flow visibility, which NIST SP 800-190 §4.4.2's detection of traffic flows asks for; and Auto Mode's nodes allow no SSH or SSM access, which the EKS forensics of Phase 3 step 5.1c needs. The trigger is reviewed again if AWS brings DNS-based policies to the VPC CNI on nodes outside Auto Mode, or if chaining proves fragile.

## Context

[ADR 1027](../../phase-1-russetleaf-dev/adr/1027-cilium-cni.md) chose Cilium on both clusters so they share one policy model (CiliumNetworkPolicies with DNS-name and layer-7 rules), Hubble and WireGuard. On EKS, the **Amazon VPC CNI** is the default and gives pods VPC IP addresses, which security groups, the ALB's `ip` targets and VPC endpoints rely on.

## Decision

- **Cilium in chaining mode** on top of the VPC CNI: the VPC CNI keeps assigning VPC addresses; Cilium adds policy enforcement, Hubble and (if supported) WireGuard. The VPC CNI's own network policy enforcement is **off**.
- **Installed by OpenTofu's Helm provider** right after the cluster and managed node group exist (`cni.chainingMode: aws-cni`, `cni.exclusive: false`, `enableIPv4Masquerade: false`, `routingMode: native`), then managed by Argo CD from `platform/cilium/overlays/aws`.
- **Karpenter NodePools add the startup taint** `node.cilium.io/agent-not-ready=true:NoExecute`, so no pod lands on a new node before Cilium is ready.
- **WireGuard:** turned on only if the installed Cilium version supports it in chaining mode; otherwise left off and recorded, relying on the TLS already on every sensitive connection ([ADR 1001](../../phase-1-russetleaf-dev/adr/1001-no-service-mesh.md)).

## Alternatives considered

- **VPC CNI alone** (with its network policy support): AWS-native and simplest, but standard NetworkPolicies only (no DNS-name or layer-7 rules), no Hubble, and a different model from the on-premises cluster.
- **Cilium replacing the VPC CNI entirely (ENI mode):** possible, but further from what AWS supports out of the box; chaining keeps EKS close to its defaults.

## Consequences

- The same base policies, dashboards and alerts work on both clusters.
- Two CNI components to keep compatible on EKS; upgrades are rehearsed during a demo session.
- Encryption between EKS nodes depends on the Cilium version.

## When to revisit

- Chaining proves fragile: fall back to the VPC CNI's policies on EKS only.
- AWS adds DNS-based policies to the VPC CNI on nodes outside EKS Auto Mode (met for Auto Mode nodes only; reviewed 2026-12-29, decision kept).

## Open items

- Phase 3 step 1.4: install, connectivity tests and the WireGuard check; step 2.3: the startup taint.

## References

- AWS: ["Alternate CNI plugins for Amazon EKS clusters"](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html) ("The Amazon VPC CNI plugin for Kubernetes is the only CNI plugin supported by Amazon EKS with Amazon EC2 nodes."), checked 2026-12-27
- AWS: ["Limit Pod traffic with Kubernetes network policies"](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html), checked 2026-12-27
- AWS: ["Using network policies with EKS Auto Mode"](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html), checked 2026-12-27
- Cilium: ["AWS VPC CNI plugin"](https://docs.cilium.io/en/stable/installation/cni-chaining-aws-cni/) (`cni.chainingMode=aws-cni`, `cni.exclusive=false`, `enableIPv4Masquerade=false`, `routingMode=native`), checked 2026-12-27
- Cilium: ["Considerations on Node Pool Taints and Unmanaged Pods"](https://docs.cilium.io/en/stable/installation/taints/), checked 2026-12-27
- Cilium: ["WireGuard Transparent Encryption"](https://docs.cilium.io/en/stable/security/network/encryption-wireguard/) (with CNI chaining, set `cni.enableRouteMTUForCNIChaining` to `true`), checked 2026-12-27
- Karpenter: ["NodePools"](https://karpenter.sh/docs/concepts/nodepools/) (`startupTaints`, with Cilium's `node.cilium.io/agent-not-ready=true:NoExecute` as the example), checked 2026-12-27
