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

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "Talos or Kubernetes changes the authentication configuration interface" is met by Talos 1.15.0 (released 2026-12-23): "Webhook authorization and webhook token authentication can now be configured with the Kubernetes configuration documents," and "The new `KubeAuthenticationWebhookConfig` document configures webhook token authentication" ([Talos v1.15.0 release notes](https://github.com/siderolabs/talos/releases/tag/v1.15.0), read 2026-12-29). Whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands.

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

## Pending revisit (2026-12-29)

**Decision 1 of 1: does OIDC through Dex and structured authentication configuration stand, now that Talos 1.15 configures webhook token authentication?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** People sign in to the on-premises cluster with Dex's OIDC tokens, which the API server trusts through Kubernetes' structured authentication configuration (step 4.7). Talos 1.15.0 adds a machine configuration document, `KubeAuthenticationWebhookConfig`, for a different mechanism, webhook token authentication, in which the API server asks an outside service to validate each token. The trigger is met because the interface changed; the mechanism this ADR uses did not. Judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:**

- NIST SP 800-53 Rev. 5, IA-2 Identification and Authentication (Organizational Users) ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-2/), read 2026-12-29): "Uniquely identify and authenticate organizational users and associate that unique identification with processes acting on behalf of those users."
- Kubernetes, [Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/), read 2026-12-29: the authentication configuration file is "Stable since Kubernetes v1.34" and "You can no longer disable or opt out of this feature or behavior (it is locked)"; "Kubernetes *webhook authentication* is a mechanism to make an HTTP callout for verifying bearer tokens."
- Sidero Labs, [Talos v1.15.0 release notes](https://github.com/siderolabs/talos/releases/tag/v1.15.0), read 2026-12-29: "The new `KubeAuthenticationWebhookConfig` document configures webhook token authentication".

**Options:**

- **A: the decision stands:** Dex and structured authentication configuration, the new document not used; step 4.7 checks after the upgrade that Talos 1.15 still writes the same authentication configuration. What gets built: that check in step 4.7's upgrade notes. Cost: about 0.5 hours, $0. Risk: none new. Work later: none. Departure: none.
- **B: move to webhook token authentication,** with a token-review service (for example, the one Pinniped provides) behind the new document. What gets built: the service, its certificates and network policies, the document, and step 4.7 redone (about 10–16 hours). Cost: the hours, $0. Risk: every API request's authentication then depends on one more in-cluster service, an outage of which locks people out until the break-glass path is used. Work later: one more component to update. Departure: from this ADR and step 4.7's spec.

**Recommendation: A.** IA-2 is met by personal, short-lived OIDC tokens that the API server validates itself; structured authentication configuration is stable and locked on in Kubernetes, while the webhook adds a network call and a dependency on every request for no added identification.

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
- NIST: ["IA-2: Identification and Authentication (Organizational Users)"](https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-2/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
- Sidero Labs: ["Release v1.15.0"](https://github.com/siderolabs/talos/releases/tag/v1.15.0) (`KubeAuthenticationWebhookConfig`), checked 2026-12-29
- Sidero Labs: ["Role-based access control (RBAC)"](https://docs.siderolabs.com/talos/v1.14/security/rbac) (`os:reader` "grants access to "safe" methods"; `os:admin` "grants access to all methods"), checked 2026-12-29
