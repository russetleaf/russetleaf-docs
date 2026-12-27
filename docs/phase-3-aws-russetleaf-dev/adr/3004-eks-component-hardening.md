# ADR 3004: EKS component hardening

- **Status:** Accepted (split from [ADR 1031](../../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md))
- **Date:** 2026-11-02
- **Applies to:** the EKS cluster, its nodes and the russetleaf-aws account
- **Phase:** 3

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27):** the **customer-managed KMS key** for Secrets envelope encryption is kept (the operator's decision, 3004: C). This ADR gave the reason for it as "the SRA prefers customer-managed keys for control and audit", but no passage of the AWS Security Reference Architecture says that, and the SRA does not mention EKS. The alternative below now quotes what the AWS KMS Developer Guide and the SRA do say, and records the risk the key brings. Phase 3 step 1.4 also checks the CIS Amazon EKS Benchmark's current recommendation on Secrets encryption and cites it here.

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

- **AWS-owned keys for envelope encryption:** the default and free. Since Kubernetes 1.28, EKS envelope-encrypts all Kubernetes API data with an AWS owned key unless a customer managed key is given, and Security Hub CSPM retires its control EKS.3 for that reason ("Starting with Kubernetes version 1.28, Amazon EKS clusters have Kubernetes secrets protected with envelope encryption by default."), so no control the project runs requires a customer managed key. The AWS KMS Developer Guide sets out the choice: for AWS owned keys "you cannot change their policies, you cannot audit activities on these keys, and you cannot delete them", whereas with a customer managed key the owner can "audit usage in AWS CloudTrail logs"; its advice is "Use customer managed keys when control is important, but use AWS owned keys when convenience is most important." The AWS SRA does not mention EKS. Its general key guidance is that "the AWS KMS keys SHOULD reside locally within the account where they are used", that in the Application account "Key policies SHOULD grant usage permissions only to application roles. Key policies SHOULD restrict key administration to key custodians.", and, for Secrets Manager, that "Secrets SHOULD be encrypted with a customer managed KMS key."; it also uses a customer managed key for Audit Manager "to provide greater control over logical access". Applying these passages to the EKS cluster's Secrets is the project's own reading, not an SRA recommendation. Rejected because control matters here: the key's use is visible in the account's CloudTrail, its key policy limits use to the cluster's role and administration to the key custodians, and it follows the same pattern as the RDS key ([ADR 1043](../../phase-1-russetleaf-dev/adr/1043-database-encryption.md)) and as the SRA SHOULD for secrets in Secrets Manager. The risk this brings is recorded: per the EKS User Guide, "If the CMK is disabled, the cluster will be immediately placed in an unhealthy/degraded state", and "Deleting the CMK key associated with your EKS cluster will degrade its health beyond recovery". The risk is limited because the key lives with the cluster in the demo stack (`envs/aws`, which holds everything but the always-on edge; [Phase 3 design](../design.md)): each demo creates a new cluster and key, and `demo-down` destroys the cluster and schedules the key's deletion, so a lost key costs at most the running demo, which is rebuilt from code.
- **A private-only API endpoint:** stronger, but needs a VPN or bastion for the workstation and the on-premises runners; the site's public address restriction is enough for a demo cluster.
- **Bottlerocket nodes:** a hardened, minimal OS like Talos; a good option, but AL2023 is simpler to configure with Karpenter and the managed node group.

## Consequences

- A KMS key per demo stack ($1 a month to store it, which the KMS Developer Guide says is "pro-rated hourly"), created with the cluster and scheduled for deletion when the stack is destroyed.
- A disabled or deleted key makes the running cluster unrecoverable; the cluster is then destroyed and rebuilt with a new key.
- The EKS hardening evidence matches the on-premises cluster's: each control has a check and a recorded result per demo.

## When to revisit

- aws.russetleaf.dev becomes always-on: consider a private endpoint and Bottlerocket nodes.

## Open items

- Phase 3 step 1.4: envelope encryption, endpoint access, node settings, and the CIS Amazon EKS Benchmark's current recommendation on Secrets encryption, cited in this ADR; step 2.5: kube-bench; step 4.1: the review.

## References

- AWS: ["Default envelope encryption for all Kubernetes API Data"](https://docs.aws.amazon.com/eks/latest/userguide/envelope-encryption.html) ("By default, this KEK is owned by AWS, but you can optionally bring your own from AWS KMS"; "If the CMK is disabled, the cluster will be immediately placed in an unhealthy/degraded state"; "Deleting the CMK key associated with your EKS cluster will degrade its health beyond recovery"; "You pay $1 per month to store any custom key that you create or import to KMS"), checked 2026-12-27
- AWS: ["AWS KMS keys"](https://docs.aws.amazon.com/kms/latest/developerguide/concepts.html) (customer managed keys: "Monthly fee for existence of keys (pro-rated hourly)"; "Use customer managed keys when control is important, but use AWS owned keys when convenience is most important."; AWS owned keys: "you cannot change their policies, you cannot audit activities on these keys"; customer managed keys: "audit usage in AWS CloudTrail logs"), checked 2026-12-27
- AWS: ["Security OU – Security Tooling account"](https://docs.aws.amazon.com/prescriptive-guidance/latest/security-reference-architecture/security-tooling.html) ("AWS SRA recommends a distributed key management model in which the AWS KMS keys SHOULD reside locally within the account where they are used."; Audit Manager: "The AWS SRA uses a customer managed key for encryption to provide greater control over logical access."), checked 2026-12-27
- AWS: ["Workloads OU – Application account"](https://docs.aws.amazon.com/prescriptive-guidance/latest/security-reference-architecture/application.html) ("Key policies SHOULD grant usage permissions only to application roles. Key policies SHOULD restrict key administration to key custodians."; Secrets Manager: "Secrets SHOULD be encrypted with a customer managed KMS key."; the page does not mention EKS), checked 2026-12-27
- AWS: ["Change log for Security Hub CSPM controls"](https://docs.aws.amazon.com/securityhub/latest/userguide/controls-change-log.html) (June 5, 2026: EKS.3 to be retired after August 10, 2026; "Starting with Kubernetes version 1.28, Amazon EKS clusters have Kubernetes secrets protected with envelope encryption by default."), checked 2026-12-27
- AWS: ["Cluster API server endpoint"](https://docs.aws.amazon.com/eks/latest/userguide/cluster-endpoint.html) (public access CIDRs; with private access on, node traffic uses the private endpoint), checked 2026-12-27
- AWS: ["Identity and access management"](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html) (block pods from instance metadata "by requiring the instance to use IMDSv2 only and updating the hop count to 1"), checked 2026-12-27
- AWS: ["Pod security"](https://docs.aws.amazon.com/eks/latest/best-practices/pod-security.html) (Pod Security Admission modes set by namespace labels), checked 2026-12-27
- AWS: ["Best practices for security"](https://docs.aws.amazon.com/eks/latest/best-practices/security.html) ("AWS is responsible for managing of the EKS managed Kubernetes control plane"), checked 2026-12-27
- AWS: ["AWS Key Management Service Pricing"](https://aws.amazon.com/kms/pricing/) ($1 a month per customer managed key in US East (N. Virginia), read from AWS's Price List API offer file for the Region), checked 2026-12-27
- Karpenter: ["NodeClasses"](https://karpenter.sh/docs/concepts/nodeclasses/) (kubelet `systemReserved`, `kubeReserved` and `evictionHard`; metadata defaults `httpTokens: required` and `httpPutResponseHopLimit: 1`), checked 2026-12-27
- Aqua Security: ["aquasecurity/kube-bench: Checks whether Kubernetes is deployed according to security best practices"](https://github.com/aquasecurity/kube-bench) (the `job-eks.yaml` job for EKS), checked 2026-12-27
