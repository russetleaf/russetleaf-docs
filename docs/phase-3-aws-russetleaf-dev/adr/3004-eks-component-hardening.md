# ADR 3004: EKS component hardening

- **Status:** Accepted (split from [ADR 1031](../../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md))
- **Date:** 2026-11-02
- **Applies to:** the EKS cluster, its nodes and the russetleaf-aws account
- **Phase:** 3

## Context

[ADR 1031](../../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md) sets explicit controls and checks for every Kubernetes component on the on-premises Talos cluster, and the controls shared by both clusters (Pod Security Admission labels, Kyverno's `restricted` set, service-account tokens off by default, network policies). On EKS, AWS manages the control plane under the shared-responsibility model; the project controls encryption settings, endpoint access, the nodes, add-ons and workloads. EKS does not enforce Pod Security by default.

## Decision

- **Secrets envelope encryption** with a **customer-managed KMS key** (not the AWS-owned default).
- **API endpoint:** public but **restricted to the main network's address**, with private access on for the nodes; the demo workflows run on the on-premises ARC runners so they come from that address.
- **Nodes:** AL2023 with a pinned AMI version; **IMDSv2 required with a hop limit of 1**; kubelet `seccompDefault`, system and kubelet reservations, hard eviction thresholds and a per-pod PID limit ([ADR 1034](../../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md)) through the managed node group's launch template and Karpenter's node configuration; encrypted gp3 root volumes.
- **Pod Security Admission labels** on every namespace, as on premises, with the version pinned.
- **Add-on versions pinned** in OpenTofu, checked monthly by the version-age workflow.
- **Checks:** kube-bench with the EKS profile on every demo ([ADR 3001](3001-kube-bench-eks-only.md)), `aws eks describe-cluster` for encryption and endpoint access, and the EKS items of the security review (Phase 3 step 4.1); the review states that the control plane is AWS's responsibility.

## Alternatives considered

- **AWS-owned keys for envelope encryption:** the default and free, but the SRA prefers customer-managed keys for control and audit.
- **A private-only API endpoint:** stronger, but needs a VPN or bastion for the workstation and the on-premises runners; the site's public address restriction is enough for a demo cluster.
- **Bottlerocket nodes:** a hardened, minimal OS like Talos; a good option, but AL2023 is simpler to configure with Karpenter and the managed node group.

## Consequences

- A KMS key (about $1/month while the account has it).
- The EKS hardening evidence matches the on-premises cluster's: each control has a check and a recorded result per demo.

## When to revisit

- aws.russetleaf.dev becomes always-on: consider a private endpoint and Bottlerocket nodes.

## Open items

- Phase 3 step 1.4: envelope encryption, endpoint access, node settings; step 2.5: kube-bench; step 4.1: the review.

## References

- AWS: ["Default envelope encryption for all Kubernetes API Data"](https://docs.aws.amazon.com/eks/latest/userguide/envelope-encryption.html) ("By default, this KEK is owned by AWS, but you can optionally bring your own from AWS KMS"), checked 2026-12-27
- AWS: ["Cluster API server endpoint"](https://docs.aws.amazon.com/eks/latest/userguide/cluster-endpoint.html) (public access CIDRs; with private access on, node traffic uses the private endpoint), checked 2026-12-27
- AWS: ["Identity and access management"](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html) (block pods from instance metadata "by requiring the instance to use IMDSv2 only and updating the hop count to 1"), checked 2026-12-27
- AWS: ["Pod security"](https://docs.aws.amazon.com/eks/latest/best-practices/pod-security.html) (Pod Security Admission modes set by namespace labels), checked 2026-12-27
- AWS: ["Best practices for security"](https://docs.aws.amazon.com/eks/latest/best-practices/security.html) ("AWS is responsible for managing of the EKS managed Kubernetes control plane"), checked 2026-12-27
- AWS: ["AWS Key Management Service Pricing"](https://aws.amazon.com/kms/pricing/) ($1 a month per customer managed key in US East (N. Virginia), read from AWS's Price List API offer file for the Region), checked 2026-12-27
- Karpenter: ["NodeClasses"](https://karpenter.sh/docs/concepts/nodeclasses/) (kubelet `systemReserved`, `kubeReserved` and `evictionHard`; metadata defaults `httpTokens: required` and `httpPutResponseHopLimit: 1`), checked 2026-12-27
- Aqua Security: ["aquasecurity/kube-bench: Checks whether Kubernetes is deployed according to security best practices"](https://github.com/aquasecurity/kube-bench) (the `job-eks.yaml` job for EKS), checked 2026-12-27
