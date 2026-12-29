# ADR 1033: Identity and access to the clusters

- **Status:** Accepted; updated by [ADR 1059](1059-google-workspace-identity.md)
- **Date:** 2026-11-02
- **Applies to:** both clusters and their admin tools (the EKS-specific parts are tracked in [ADR 3005](../../phase-3-aws-russetleaf-dev/adr/3005-eks-access-and-audit-logs.md))
- **Phase:** 1. EKS: [ADR 3005](../../phase-3-aws-russetleaf-dev/adr/3005-eks-access-and-audit-logs.md) (Phase 3).

> **Update ([ADR 3005](../../phase-3-aws-russetleaf-dev/adr/3005-eks-access-and-audit-logs.md), 2026-11-02):** the project is now built in three phases ([ADR 1037](1037-project-phases.md)). This ADR is Phase 1's. **EKS access** (Identity Center permission sets mapped to access entries) and the **EKS audit-log archive** are recorded in [ADR 3005](../../phase-3-aws-russetleaf-dev/adr/3005-eks-access-and-audit-logs.md) (Phase 3).

> **Update ([ADR 1059](1059-google-workspace-identity.md), 2026-11-10):** Dex's Google connector accepts only russetleaf.dev accounts and reads the user's groups from Google Workspace, so the cluster roles bind to Workspace groups.

> **Update ([step 4.7 spec](../../specs/phase-1/4.7-cluster-access.md), 2026-12-27):** the API server's structured authentication trusts Dex without a `certificateAuthority`, since Dex is reached through Cloudflare at `https://login.russetleaf.dev` and presents Cloudflare's public certificate, not one from the internal CA; Talos renders the configuration as `apiserver.config.k8s.io/v1beta1`.

> **Update ([step 4.7 spec](../../specs/phase-1/4.7-cluster-access.md#decisions), decision 16, 2026-12-28):** the `operator` role restarts workloads through Argo CD's restart action, not `kubectl rollout restart`: it holds no `patch` on Deployments, StatefulSets or DaemonSets, since `patch` can rewrite a pod template's ServiceAccount and volumes ([decision log](../plan.md#decision-log)).

> **Update ([step 4.7 spec](../../specs/phase-1/4.7-cluster-access.md#decisions), decision 12, 2026-12-29):** use of the `os:admin` talosconfig is detected as well as kept rare: Alloy routes Talos's `apid` lines to Loki's `security` tenant, a ruler rule, `TalosAdminRoleUsed`, fires in `#rl-security` on any request with an `os:admin` certificate (planned changes fire it too and are acknowledged against their pull requests), and `TalosLogsMissing` fires when a node's Talos service logs stop, so the first alert's silence is not taken for safety. Both are built in step 4.7, which grows by 4 hours ([decision log](../plan.md#decision-log)).

## Context

Workload identity was well covered (projected service-account tokens off by default, Pod Identity on EKS, scoped keys on premises), and the admin UIs sat behind Cloudflare Access with Google. But for **people**:

- the on-premises cluster was used through Talos's generated **admin kubeconfig**: a long-lived **cluster-admin client certificate** that **cannot be revoked**
- day-to-day Talos API access used the full admin role
- there were no defined **human roles**; cluster-admin was the default
- Argo CD, Grafana and Backstage relied on the edge login, without their own SSO and roles
- **audit logs** were kept only 7 days (Loki on premises) or briefly (CloudWatch on EKS), and Argo CD's audit trail was not collected
- **platform namespaces** had no default-deny network policies
- the on-premises External Secrets bootstrap key remained a static key until an optional later step

## Decision

- **OIDC sign-in for people on the on-premises cluster:** **Dex** (in `russetleaf-gitops/platform/dex/`) as the OIDC provider, with a **Google** connector; the API server trusts Dex through Kubernetes' **structured authentication configuration** (issuer, audience, claim mappings and the internal CA from [ADR 1028](1028-internal-pki.md)); people use **kubelogin** to get short-lived tokens. Check the Talos version's support for structured authentication configuration (or use the older `--oidc-*` API server flags).
- **Break-glass:** the Talos-generated admin kubeconfig is kept **only in the break-glass kit**, never used day to day, and an **audit alert** (`KubeBreakGlassAdminUsed`) fires whenever its identity makes a request. If Dex is down, the break-glass kubeconfig is the documented way in.
- **Talos API roles:** day-to-day talosconfig uses the **`os:reader`** role; `os:admin` is break-glass and change-time only.
- **Human RBAC roles** (`russetleaf-gitops/platform/rbac/`): **`platform-admin`**, **`operator`** (deploy, restart, view logs; no RBAC or Secret changes) and **`read-only`** ClusterRoles, bound to Dex groups (or, for a single person, specific users); **no day-to-day cluster-admin**. Argo CD's service account remains the identity that changes production.
- **EKS:** see [ADR 3005](../../phase-3-aws-russetleaf-dev/adr/3005-eks-access-and-audit-logs.md).
- **SSO inside the admin tools:** Argo CD (OIDC through Dex, with its RBAC mapping groups to roles), Grafana (OIDC with Viewer, Editor and Admin roles) and Backstage, all behind Cloudflare Access as well.
- **Audit-log retention:** Kubernetes audit logs are also shipped to an **S3 bucket with Object Lock in the Log Archive account**, kept **1 year** (Alloy writes a copy; EKS: [ADR 3005](../../phase-3-aws-russetleaf-dev/adr/3005-eks-access-and-audit-logs.md)); Argo CD's audit events (who synced or changed what) are collected into Loki and the same archive.
- **Default-deny network policies for platform namespaces** too (Argo CD, monitoring, logging, External Secrets, Kyverno, cert-manager, Dex, KEDA, Argo Rollouts and others), with least-privilege egress per component (for example, Argo CD → GitHub and GHCR and the API server; External Secrets → Secrets Manager; cert-manager → the API server), tested in CI.
- **Pod Security Admission version pinned** on every namespace (`enforce-version`), so Kubernetes upgrades do not silently change enforcement.
- **Keyless AWS access for the on-premises cluster** (Phase 1 step 9.1) moves into the **Extended** tier (it was optional), removing the last static AWS keys.

## Alternatives considered

- **Admin client certificates for everyday use:** simple, but cannot be revoked and grant full control.
- **API server OIDC directly against Google:** fewer components, but Google's tokens carry no groups for personal accounts and Google's audience rules make kubectl setup awkward; Dex adds groups and a single issuer for all tools.
- **Pinniped or a hosted identity provider (for example, Okta, Auth0):** capable; Dex is lighter and self-hosted.
- **Cloudflare Access alone for the admin tools:** strong edge protection, but every signed-in person gets the same rights inside each tool.
- **Short audit retention only:** cheaper, but too short for investigating incidents found later.

## Consequences

- Day-to-day cluster access is short-lived, personal and revocable; full admin is break-glass, alerted and audited.
- One more critical component (Dex); if it fails, the break-glass path is needed.
- Platform default-deny policies take effort to get right (each operator's API and webhook traffic must be allowed), but close a real lateral-movement path.
- A year of tamper-evident audit history for a few cents a month.

## When to revisit

- More people or teams: use identity-provider groups (for example, Google Workspace groups through Dex) rather than per-user bindings.
- Talos or Kubernetes changes the authentication configuration interface.

## Open items

- Phase 1 step 4.7: Dex, OIDC sign-in, roles, tool SSO, the break-glass alert, Talos `os:reader`.
- Phase 1 step 4.6: audit-log archive and Argo CD audit events.
- Phase 1 step 6.3: platform default-deny policies; step 6.1: PSA version pins.
- EKS: see [ADR 3005](../../phase-3-aws-russetleaf-dev/adr/3005-eks-access-and-audit-logs.md).

## References

- AWS: ["Locking objects with Object Lock"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html), checked 2026-12-27
- Dex: ["Authentication Through Google"](https://dexidp.io/docs/connectors/google/) (`hostedDomains`, and a service account to fetch Google Workspace groups), checked 2026-12-27
- Google: ["OpenID Connect"](https://developers.google.com/identity/openid-connect/openid-connect) (the ID token's claims, with no groups claim), checked 2026-12-27
- kubelogin: ["int128/kubelogin: kubectl plugin for Kubernetes OpenID Connect authentication (kubectl oidc-login)"](https://github.com/int128/kubelogin), checked 2026-12-27
- Kubernetes: ["Authenticating"](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) (structured authentication configuration "Stable since Kubernetes v1.34"; "Kubernetes 1.38 does not support certificate revocation. Any certificate that is issued remains valid until it expires."), checked 2026-12-27
- Kubernetes: ["Pod Security Admission"](https://kubernetes.io/docs/concepts/security/pod-security-admission/) (`pod-security.kubernetes.io/<MODE>-version`), checked 2026-12-27
- Sidero Labs: ["Role-based access control (RBAC)"](https://docs.siderolabs.com/talos/v1.12/security/rbac) (`os:reader` "grants access to 'safe' methods"; `os:admin` "grants access to all methods"), checked 2026-12-27
