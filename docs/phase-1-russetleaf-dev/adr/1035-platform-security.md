# ADR 1035: Platform security: admission resilience, cluster PKI, registry, observability access and VEX

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** both clusters, GHCR, the observability stack
- **Phase:** 1. Later: Phase 2 adds the summarizer's signing identity; Phase 3 adds the EKS checks.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** two facts this ADR rests on have changed; this note records them, and the decision stands until the operator reviews them:
>
> - **CEL can now mutate:** Kubernetes' MutatingAdmissionPolicy is "Stable since Kubernetes v1.36; enabled by default" ([Kubernetes: Mutating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/mutating-admission-policy/)), so "CEL cannot … mutate", under the alternatives, no longer holds; CEL policies still cannot verify signatures or attestations or generate resources, which keeps Kyverno in place. This touches the first trigger under "When to revisit".
> - **The kubelet serving-certificate setting in Talos 1.14:** Sidero Labs' metrics-server guide now sets `rotate-server-certificates: true` in the `extraArgs` of a `KubeletConfig` document, and gives `machine.kubelet.extraConfig.serverTLSBootstrap: true` as "the older deprecated configuration field" for "Talos versions 1.13 and earlier" ([Sidero Labs: Deploy the Metrics Server](https://docs.siderolabs.com/kubernetes-guides/monitoring-and-observability/deploy-metrics-server)). What that guide calls deprecated is the `v1alpha1` field, not the kubelet setting: Talos's 1.14 `KubeletConfig` reference shows `serverTLSBootstrap: true` under `config` and says of `extraArgs` that "It is preferable to use `config` field to provide configuration overrides" ([Sidero Labs: KubeletConfig](https://docs.siderolabs.com/talos/v1.14/reference/configuration/kubernetes/kubeletconfig)), and the guide's own note calls the command-line flag "deprecated by the kubelet in favor of the config-file field". The project's `serverTLSBootstrap: true` in the `KubeletConfig` document's `config` ([step 2.2 spec](../../specs/phase-1/2.2-talos-cluster.md)) therefore stays, and the decision below, kubelet serving certificates signed by the cluster CA with an approver, is unchanged.

> **Update ([project review](../../reviews/project-review-2026-12-27.md), 2026-12-27, finding `4b`):** "No component skips TLS verification to talk to the kubelet", under the Consequences, does not hold until step 6.1's window is applied: the API server runs without `--kubelet-certificate-authority`, and Kubernetes says "By default, the API server does not verify the kubelet's serving certificate" ([Kubernetes: Communication between Nodes and the Control Plane](https://kubernetes.io/docs/concepts/architecture/control-plane-node-communication/)). The operator decided on 2026-12-27 to set it ([decision log](../plan.md#decision-log)); the statement becomes true when the window applies it.

> **Update ([project review](../../reviews/project-review-2026-12-27.md), 2026-12-27, findings `3a` and `3d`):** "Hubble UI is reachable only through Cloudflare Access (on-premises)", under the Decision, does not hold as built. The review sent a request with `Host: network.russetleaf.dev` from a pod straight to the gateway's Service and received the Hubble UI with status 200: Cloudflare Access sees only requests that come through Cloudflare's edge and the tunnel, so a pod, a host on the server network or a WireGuard client reaches Hubble UI, which has no sign-in of its own, directly. Two changes close the gap. cloudflared's `access` origin parameter on each admin hostname, which "Requires `cloudflared` to validate the Cloudflare Access JWT prior to proxying traffic to your origin" ([Cloudflare: origin parameters](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/cloudflared-parameters/origin-parameters/)), is built and takes effect when the change is applied; it checks requests through the tunnel only. Step 6.3's policy admitting ingress to the gateway from cloudflared only ([step 6.3 spec](../../specs/phase-1/6.3-network-policies.md)) closes the direct path. Until step 6.3, the sentence reads: Hubble UI is reachable from the internet only through Cloudflare Access, and from the cluster, the server network and WireGuard directly ([risk register](../../security/risk-register.md), R26).

> **Update ([decision log](../plan.md#decision-log), 2026-12-28; [step 6.3 spec](../../specs/phase-1/6.3-network-policies.md), decision 7B; [project review](../../reviews/project-review-2026-12-27.md), finding `8d`):** for Loki, "network policies are their access control", under the Decision, no longer holds. Loki takes the tenant from the `X-Scope-OrgID` header as the client sends it, and Cilium admits the local host to every local pod whatever the policy says, so a pod in the host network on Loki's node could read the `security` tenant. Loki's own guidance is that "Grafana Loki does not come with any included authentication layer. You must run an authenticating reverse proxy in front of your services" ([Grafana Labs: Authentication](https://grafana.com/docs/loki/latest/operations/authentication/)). The operator chose option B of the [step 6.3 spec](../../specs/phase-1/6.3-network-policies.md)'s decision 7, a proxy Deployment that sets `X-Scope-OrgID` from each client's credential, and it is built as the Loki chart's nginx gateway with Basic Auth per tenant: each client authenticates as the tenant it may use (`apps` or `security`), the gateway sets `X-Scope-OrgID` from that user and replaces any header the client sends, and Loki's port admits only the gateway, Prometheus (for its metrics), Loki itself and the node. Prometheus's access is a residual: a port rule admits every path on port 3100, so Prometheus, or anything that takes it over, can still query Loki directly with any `X-Scope-OrgID`, the `security` tenant included (decision 8, pending). The node's path remains, and **Baseline Pod Security admission is its control:** the Baseline standard says "Sharing the host namespaces must be disallowed" ([Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)), so only the named privileged namespaces (`kube-system`, `logging-host`, `monitoring-host`, `local-path-storage`) can run a pod in the host network. The alternative "Authentication in front of Loki and Prometheus (an auth proxy)" is therefore adopted for Loki; Prometheus, Tempo and Alertmanager keep network policies as their access control. One credential per tenant both reads and writes, since the chart's nginx gateway uses the Basic Auth user name as the tenant ([step 6.3 spec](../../specs/phase-1/6.3-network-policies.md), decision 9, pending). The same credential can also delete the tenant's entries through Loki's log deletion API, which the gateway passes and which Loki enables by default once retention is on, a tampering and repudiation threat to the audit trail (decision 10, pending).

## Context

The design was checked against the common platform security topics: supply chain security, the image repository, observability, service mesh, Kubernetes PKI, mutual TLS and admission controllers.

Supply chain security was strong (signed images with SBOM and SLSA provenance verified at admission, signed charts pinned by digest, mirrored upstream images). Service mesh and mTLS were covered by [ADR 1001](1001-no-service-mesh.md) (no mesh; WireGuard plus TLS on every sensitive connection, with the lack of per-service identity stated). The rest had gaps:

- **Admission controllers:** Kyverno's replica count, failure behavior and webhook timeouts were not decided; if Kyverno was down or misconfigured, nothing built into Kubernetes backed up its most important rules; the enabled admission plugins were not checked on EKS.
- **Kubernetes PKI:** Talos manages the cluster CAs and rotates leaf certificates, but the kubelets' **serving certificates are self-signed** by default, so metrics-server and Prometheus would skip verification (`--kubelet-insecure-tls`); there was no **CA rotation** procedure, no expiry alerts for Talos- and Kubernetes-managed certificates, and the **talosconfig client certificate expires after a year** with nothing to remind anyone.
- **Image repository:** GHCR package permissions and a cleanup policy were not set down; a careless cleanup could delete an image needed for rollback.
- **Observability:** Loki holds the API audit log, Falco events and Argo CD audit events, and Grafana's free edition cannot restrict data sources, so any Grafana user could read them. Loki, Prometheus, Tempo and Alertmanager have no authentication inside the cluster.
- **Supply chain (small):** accepted vulnerabilities were recorded only in `.trivyignore`, which other tools cannot read.

## Decision

- **Admission controllers:**
    - Kyverno's **admission controller runs three replicas**, spread across the three nodes (topology spread constraints), with a PodDisruptionBudget; the background, reports and cleanup controllers stay at one replica each.
    - Security policies **fail closed** (`failurePolicy: Fail`): if Kyverno cannot answer, the request is rejected rather than admitted unchecked. The existing namespace exclusions (`kube-system`, `kyverno`, `argocd`) and the emergency runbook keep recovery possible. Webhook timeouts are short (for example, 5 seconds) so a slow Kyverno fails fast.
    - **Built-in backstop:** a few critical rules are also written as Kubernetes **ValidatingAdmissionPolicies** (CEL, evaluated in the API server, no webhook): images only from the allowed registries, no bindings to `cluster-admin` outside the allow-list, and no long-lived service-account token Secrets. They still apply if Kyverno is down or its webhooks are deleted in an emergency.
    - The **enabled admission plugins** are checked on both clusters (on-premises: the API server's arguments through `talosctl`; EKS: AWS's documented list for the version) and recorded in `docs/talos-hardening.md` and the EKS security review: NodeRestriction, PodSecurity and the validating and mutating webhook plugins on; `AlwaysAdmit` off.
- **Kubernetes PKI:**
    - **kubelet serving certificates** signed by the cluster CA: the kubelet's `serverTLSBootstrap` setting in Talos's `KubeletConfig` plus a CSR approver for kubelet serving certificates (installed with the cluster), so metrics-server runs **without** `--kubelet-insecure-tls` and Prometheus verifies the kubelet's certificate. (EKS already signs them.)
    - **Expiry alerts:** kubelet client and serving certificate lifetimes (kubelet metrics) and the API server's client-certificate expiry alerts from `kube-prometheus-stack`, alongside cert-manager's alerts for the internal CA ([ADR 1028](1028-internal-pki.md)).
    - **talosconfig renewal:** the day-to-day and break-glass talosconfigs are renewed every year, before their client certificates expire; a desktop reminder (the systemd user timer `rl-reminder-talosconfig-renewal`, as the [agent instructions](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md) require for reminders) and a check in the 6-monthly break-glass kit review.
    - **CA rotation runbook** (`docs/runbooks/rotate-cluster-ca.md`): rotating the Talos and Kubernetes CAs with `talosctl rotate-ca`, rehearsed on a local Talos-in-Docker cluster and then once on the real cluster; the service-account signing key (Talos's documented procedure, if the version supports it; otherwise the manual steps); and the internal CA's intermediate and root (overlapping bundles through trust-manager). Used if a CA key may have been exposed, for example, a lost break-glass kit.
    - On EKS, the cluster PKI is AWS's responsibility; this is stated in the security review.
- **Image repository (GHCR):**
    - Each package is **linked to its repo**, with write access only for that repo's Actions; no personal access tokens with `write:packages`; only the account owner can delete packages.
    - A monthly **cleanup workflow** deletes untagged versions older than 90 days, but **never** a digest referenced anywhere in `russetleaf-gitops` in the last 90 days or one of the last 10 releases; signatures and attestations are kept with their images. It runs in dry-run mode first.
    - The mirrored upstream images follow the same rules.
- **Observability access:**
    - Loki runs with **two tenants**: `apps` (application and platform logs) and `security` (API audit log, Argo CD audit events, Falco and Tetragon events). Grafana gets a separate **Security organization** holding the `security` data source and security dashboards; only the **platform-admin** group is a member (mapped from Dex groups).
    - Loki, Prometheus, Tempo and Alertmanager have no login inside the cluster; **network policies are their access control** (only Grafana, Alloy, Prometheus and the ruler can reach them), and none is exposed outside the cluster. Hubble UI is reachable only through Cloudflare Access (on-premises) or port-forward (AWS).
- **Supply chain: VEX:** accepted vulnerabilities are recorded as **OpenVEX** statements (`.vex/` in `russetleaf-wordpress` and `russetleaf-llm-summarizer`), each with a justification and a review date, read by Trivy in CI (`--vex`) and attached to the image as a signed attestation; `.trivyignore` stays only for secret and misconfiguration findings.

## Alternatives considered

- **Kyverno fail-open:** keeps deployments flowing when Kyverno is down, but admits unchecked workloads; the exclusions and runbook already make fail-closed safe to recover from.
- **Replacing Kyverno with ValidatingAdmissionPolicies:** no webhook to fail, but CEL cannot verify signatures or attestations, generate resources or mutate; used as a backstop only.
- **Grafana Enterprise data-source permissions:** solves observability access directly, but is not free.
- **Authentication in front of Loki and Prometheus (an auth proxy):** stronger inside the cluster, but more moving parts; network policies already restrict who can connect.
- **Immutable tags in the registry:** GHCR does not offer them; digests in Git achieve the same for deployments.

## Consequences

- Kyverno is no longer a single point of failure for admission, and its most critical rules hold even without it.
- No component skips TLS verification to talk to the kubelet; CA compromise has a rehearsed answer.
- GHCR storage stays bounded without risking rollback images.
- Security logs are visible only to platform admins.
- About **200–300 MB** more memory for the extra Kyverno replicas, spread across nodes.
- About **9–12 hours** more across the two plans.

## When to revisit

- ValidatingAdmissionPolicy gains features that let it replace more Kyverno rules, or Kyverno generates them automatically for the rules used here.
- More people need Grafana: consider an auth proxy for Loki and Prometheus, or Grafana Enterprise features.
- GHCR adds tag immutability or retention policies.

## Open items

- Phase 1 step 2.2: kubelet serving certificates and the approver; metrics-server without insecure TLS.
- Phase 1 step 4.4: Prometheus verifies the kubelet's certificate; certificate expiry alerts.
- Phase 1 step 4.6: Loki tenants and the Grafana Security organization.
- Phase 1 step 5.1: GHCR package access, the cleanup workflow, VEX.
- Phase 1 step 6.1: Kyverno replicas, failure policy, timeouts, ValidatingAdmissionPolicy backstop.
- Phase 1 step 7.2: admission plugin check; CA rotation runbook and rehearsal.
- Phase 3 step 4.1: the same checks on EKS.

## References

- GitHub: ["Configuring a package's access control and visibility"](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility), checked 2026-12-27
- GitHub: ["Deleting and restoring a package"](https://docs.github.com/en/packages/learn-github-packages/deleting-and-restoring-a-package), checked 2026-12-27
- GitHub: ["Working with the Container registry"](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry), checked 2026-12-27
- Grafana Labs: ["Data source management"](https://grafana.com/docs/grafana/latest/administration/data-source-management/), checked 2026-12-27
- Grafana Labs: ["Manage tenant isolation"](https://grafana.com/docs/loki/latest/operations/multi-tenancy/), checked 2026-12-27
- Kubernetes: ["Admission Control in Kubernetes"](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/), checked 2026-12-27
- Kubernetes: ["Mutating Admission Policy"](https://kubernetes.io/docs/reference/access-authn-authz/mutating-admission-policy/), checked 2026-12-27
- Kubernetes: ["Validating Admission Policy"](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/), checked 2026-12-27
- Kyverno: ["High Availability"](https://kyverno.io/docs/guides/high-availability/), checked 2026-12-27
- Kyverno: ["Installation"](https://kyverno.io/docs/installation/methods/), checked 2026-12-27
- Sidero Labs: ["CA Rotation"](https://docs.siderolabs.com/talos/v1.14/security/ca-rotation), checked 2026-12-27
- Sidero Labs: ["Deploy the Metrics Server"](https://docs.siderolabs.com/kubernetes-guides/monitoring-and-observability/deploy-metrics-server), checked 2026-12-27
- Sidero Labs: ["How to manage PKI and certificate lifetimes with Talos Linux"](https://docs.siderolabs.com/talos/v1.14/security/cert-management), checked 2026-12-27
- Trivy: ["Local VEX Files"](https://trivy.dev/latest/docs/supply-chain/vex/file/), checked 2026-12-27
- Trivy: ["Overview"](https://trivy.dev/latest/docs/supply-chain/vex/) (VEX), checked 2026-12-27
