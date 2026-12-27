# ADR 3005: EKS access through Identity Center, and the EKS audit-log archive

- **Status:** Accepted (split from [ADR 1033](../../phase-1-russetleaf-dev/adr/1033-identity-and-access.md))
- **Date:** 2026-11-02
- **Applies to:** the EKS cluster, IAM Identity Center, the Log Archive account
- **Phase:** 3

## Context

[ADR 1033](../../phase-1-russetleaf-dev/adr/1033-identity-and-access.md) gives people short-lived, personal, revocable access to the on-premises cluster (Dex OIDC, group-based roles, an alerted break-glass path) and keeps a year of audit logs in the Log Archive account. EKS authenticates people through IAM, and its audit logs go to CloudWatch, so the same goals need AWS-specific mechanisms.

## Decision

- **Access entries only** (authentication mode API, no `aws-auth` ConfigMap), with the cluster creator's automatic admin access turned off.
- **IAM Identity Center permission sets** mapped to EKS access policies: **view** (`AmazonEKSViewPolicy`) for day-to-day, **edit** (`AmazonEKSEditPolicy`) for operating, **cluster-admin** (`AmazonEKSClusterAdminPolicy`) only through a separate, break-glass permission set; plus the CI apply role scoped to what OpenTofu needs.
- **Audit logs:** control-plane audit logging on with short CloudWatch retention, plus a **subscription filter → Firehose → the Log Archive account's Object Lock bucket**, kept **1 year**.
- **Persistence alerts** ([ADR 1034](../../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md)) from the audit log as CloudWatch Logs metric filters and alarms to `#rl-security`, created and destroyed with the demo stack; GuardDuty's EKS audit-log monitoring only if the decision on EKS Protection in Phase 3 step 1.4 turns it on (it is off organization-wide until then).

## Alternatives considered

- **Dex OIDC on EKS too:** one identity model for both clusters, but EKS's IAM-based access is what EKS users are expected to know, and Identity Center already holds the logins.
- **The `aws-auth` ConfigMap:** the older mechanism; access entries are managed through the API and OpenTofu and cannot be broken by a bad ConfigMap edit.
- **CloudWatch retention only:** simpler, but logs would stay in the workload account, and long retention there costs more.

## Consequences

- People never hold long-lived EKS credentials; cluster-admin needs a separate, auditable sign-in.
- EKS and on-premises audit logs end up in the same tamper-evident archive.

## When to revisit

- aws.russetleaf.dev becomes always-on, or more people need access: add per-team permission sets and namespace-scoped access policies.

## Open items

- Phase 3 step 1.4: access entries and audit-log archive; step 4.1: verify both in the security review.

## References

- AWS: ["Change authentication mode to use access entries"](https://docs.aws.amazon.com/eks/latest/userguide/setting-up-access-entries.html), checked 2026-12-27
- AWS: ["Create access entries"](https://docs.aws.amazon.com/eks/latest/userguide/creating-access-entries.html), checked 2026-12-27
- AWS: ["CreateAccessConfigRequest"](https://docs.aws.amazon.com/eks/latest/APIReference/API_CreateAccessConfigRequest.html) (`bootstrapClusterCreatorAdminPermissions`), checked 2026-12-27
- AWS: ["Cross-account cross-Region log data sharing using Firehose"](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CrossAccountSubscriptions-Firehose.html), checked 2026-12-27
- AWS: ["Grant IAM users access to Kubernetes with EKS access entries"](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html), checked 2026-12-27
- AWS: ["GuardDuty EKS Protection"](https://docs.aws.amazon.com/guardduty/latest/ug/kubernetes-protection.html), checked 2026-12-27
- AWS: ["Review access policy permissions"](https://docs.aws.amazon.com/eks/latest/userguide/access-policy-permissions.html), checked 2026-12-27
- AWS: ["Send control plane logs to CloudWatch Logs"](https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html), checked 2026-12-27
