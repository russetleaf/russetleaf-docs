# ADR 1027: Cilium as the network plugin on both clusters

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1. EKS: [ADR 3003](../../phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md) (Phase 3).

> **Update ([ADR 3003](../../phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md), 2026-11-02):** the project is now built in three phases ([ADR 1037](1037-project-phases.md)). This ADR covers the decision to use Cilium and its use on Talos (Phase 1). **Cilium on EKS, in chaining mode with the VPC CNI,** is recorded in [ADR 3003](../../phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md) (Phase 3).

> **Update ([ADR 1039](1039-bootstrap-through-talos-inline-manifests.md), 2026-11-02):** on premises, Cilium is installed at bootstrap through Talos's inline manifests, then adopted by Argo CD.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** two facts this ADR rests on have changed; this note records them, and the decision stands until the operator reviews them:
>
> - **Flannel on Talos can now enforce network policies:** "Starting with Talos 1.13, Flannel can be configured to support Network Policies", through kube-network-policies, once `kubeNetworkPoliciesEnabled: true` is set; without it, "NetworkPolicy resources are accepted but not enforced" ([Sidero Labs: Flannel CNI](https://docs.siderolabs.com/kubernetes-guides/cni/flannel)). The Context and the Flannel alternative below say it enforces none. The page shows standard layer 3 and layer 4 policies only, with no rules by DNS name or at layer 7, no flow visibility and no node-to-node encryption, which this design needs.
> - **The VPC CNI has gained DNS-based policies, on EKS Auto Mode only:** AWS's announcement says "DNS-based policies are only supported in EKS Auto Mode-launched EC2 instances", while ClusterNetworkPolicy "is available in all EKS cluster launch modes using VPC CNI v1.21.1 or later" ([Amazon EKS introduces enhanced network security policies](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-eks-enhanced-network-security-policies/)). This touches the trigger under "When to revisit" for EKS, which [ADR 3003](../../phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md) covers.

## Context

The network plugin (CNI) is one of the most consequential and hardest-to-change cluster decisions: it determines whether network policies are enforced, how traffic is observed and encrypted, and how services are load-balanced. Talos defaults to **Flannel**, which does not enforce network policies; EKS defaults to the **Amazon VPC CNI**, which gives pods VPC IP addresses and can enforce standard network policies.

The design needs: enforced default-deny policies, **outbound rules by DNS name** (AWS service IPs change constantly), some **layer-7** rules, flow visibility, encryption between nodes, and the same policy model on both clusters.

## Decision

- **Cilium** on both clusters, with **CiliumNetworkPolicies** (and a cluster-wide default-deny baseline), **Hubble** for flow visibility and metrics, and **WireGuard** transparent encryption.
- **Talos:** Cilium as the full CNI, replacing Flannel **and kube-proxy**.
- **EKS:** see [ADR 3003](../../phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md).

## Alternatives considered

- **Flannel (Talos default):** simple, but no network policy enforcement at all.
- **Calico:** mature, enforces standard and its own policies, supports DNS-based rules in some editions and WireGuard; a credible choice. Cilium was preferred for its eBPF data path (replacing kube-proxy), Hubble's built-in flow visibility and metrics, layer-7 policies, and its strong fit with Tetragon.
- EKS-specific alternatives (the VPC CNI alone, Cilium in ENI mode): see [ADR 3003](../../phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md).

## Consequences

- One policy model, one observability tool and one set of alerts across both clusters.
- DNS-name outbound rules make "WordPress may only reach S3, SQS, SES and STS" enforceable.
- More moving parts than the defaults: Cilium upgrades are high-risk ([ADR 1016](1016-rollback-strategy.md)'s Cilium recovery path), and Talos requires specific Cilium settings.

## When to revisit

- A managed alternative (for example, AWS adding DNS-based policies to the VPC CNI) closes the gap.

## Open items

- Phase 1 step 2.2: install and connectivity tests (EKS: [ADR 3003](../../phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md)).

## References

- AWS: ["Amazon EKS introduces enhanced network security policies"](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-eks-enhanced-network-security-policies/), checked 2026-12-27
- AWS: ["Limit Pod traffic with Kubernetes network policies"](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html), checked 2026-12-27
- AWS: ["Using network policies with EKS Auto Mode"](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html), checked 2026-12-27
- Calico: ["DNS policy"](https://docs.tigera.io/calico-cloud/network-policy/domain-based-policy) (Calico Cloud), checked 2026-12-27
- Calico: ["Encrypt in-cluster pod traffic"](https://docs.tigera.io/calico/latest/network-policy/encrypt-cluster-pod-traffic) (Calico Open Source), checked 2026-12-27
- Cilium: ["Kubernetes Without kube-proxy"](https://docs.cilium.io/en/stable/network/kubernetes/kubeproxy-free/), checked 2026-12-27
- Cilium: ["Locking Down External Access with DNS-Based Policies"](https://docs.cilium.io/en/stable/security/dns/), checked 2026-12-27
- Cilium: ["Network Observability with Hubble"](https://docs.cilium.io/en/stable/observability/hubble/), checked 2026-12-27
- Cilium: ["Policy Enforcement Modes"](https://docs.cilium.io/en/stable/security/policy/intro/) (layer 7 policies), checked 2026-12-27
- Cilium: ["WireGuard Transparent Encryption"](https://docs.cilium.io/en/stable/security/network/encryption-wireguard/), checked 2026-12-27
- Sidero Labs: ["Deploy Cilium CNI"](https://docs.siderolabs.com/kubernetes-guides/cni/deploying-cilium), checked 2026-12-27
- Sidero Labs: ["Flannel CNI"](https://docs.siderolabs.com/kubernetes-guides/cni/flannel), checked 2026-12-27
