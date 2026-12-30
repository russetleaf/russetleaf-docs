# ADR 1034: Kubernetes threat model coverage

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** both clusters
- **Phase:** 1. Later: Phase 3 adds the EKS kubelet limits and the CloudWatch persistence alarms.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** the orphaned-resource warnings are shown in the Argo CD UI only; their route to `#rl-security` through Argo CD Notifications was never built and is recorded as deferred work (I1-62), so the Decision below is corrected to match.

> **Update (2026-12-29, improvement I1-62):** the route is built in `russetleaf-gitops` #104, not yet merged: Argo CD Notifications' trigger `on-orphaned-resources`, true while an Application has the condition `OrphanedResourceWarning` and sent again whenever the count of orphaned resources changes, the template `app-orphaned-resources` and a global subscription to `#rl-security` for that trigger alone. Merging it is a production change, made by the operator; until it is merged and a test orphan's message is seen in `#rl-security`, the warnings stay in the Argo CD UI only. The bot `russetleaf-bot` is already a member of `#rl-security`, which is private ([Slack and outside monitoring](../setup/slack-and-monitoring.md), Part 2).

## Context

The design was checked against the common Kubernetes threat model, which groups threats into eight areas: trust boundaries and data flow, persistence, denial of service, malicious code execution, compromised applications in containers, attacker on the network, access to sensitive data, and privilege escalation.

Four areas were well covered: malicious code execution (signed images, Falco, gVisor, seccomp), compromised applications (non-root, read-only, no service-account token, Pod Security `restricted`, default-deny networking), attacker on the network (Cilium policies, WireGuard, internal TLS, server VLAN) and access to sensitive data (encryption at rest, Secret access limited and alerted).

Four had gaps:

- **Trust boundaries and data flow:** described only in the Advanced-tier threat model (Phase 1 step 8.5), late in the build and not mapped to these areas.
- **Persistence:** nodes cannot be changed (Talos), and Argo CD self-heal reverts changes to what it manages, but nothing flagged **new** objects created outside Argo CD (a CronJob, DaemonSet or admission webhook left behind by an attacker), and long-lived service-account token Secrets were not blocked.
- **Denial of service:** quotas, memory limits and edge rate limits existed, but there was **no per-pod process (PID) limit** (a fork bomb could exhaust a node), no explicit eviction thresholds, no ephemeral-storage limits, and nothing watched the API server's request throttling.
- **Privilege escalation through RBAC:** Pod Security blocks container-based escalation, but nothing checked roles for **risky permissions** (`escalate`, `bind`, `impersonate`, `nodes/proxy`, wildcards, or `create pods` where powerful service accounts run), especially in third-party charts.

## Decision

- **Trust boundaries and data flows** are drawn now in the overview ([Kubernetes threat model coverage](../../overview.md#kubernetes-threat-model-coverage)), with a table mapping each of the eight areas to its controls and tests. The STRIDE threat model (Phase 1 step 8.5) adds a cross-check against the eight areas.
- **Persistence:**
    - Argo CD **AppProjects warn about orphaned resources** (objects in managed namespaces that Argo CD does not own), shown in the UI only until a step adds an Argo CD Notifications trigger that sends them to `#rl-security` (I1-62 in the [improvements list](../improvements.md)).
    - New audit alerts: **`KubeWorkloadCreatedOutsideArgoCD`** (Pods, Deployments, DaemonSets, StatefulSets, Jobs or CronJobs created in production or platform namespaces by anyone other than Argo CD and the expected controllers), **`KubeAdmissionWebhookChanged`** (validating or mutating webhook configurations created, changed or deleted by anyone other than Argo CD and the components that manage their own webhooks, such as Kyverno and cert-manager's CA injector) and **`KubeTokenSecretCreated`** (a long-lived service-account token Secret).
    - Kyverno **blocks** Secrets of type `kubernetes.io/service-account-token` outside an allow-list (none expected).
- **Denial of service:**
    - **kubelet limits** on every node: `podPidsLimit` (for example, 4096; tuned after measuring), and **hard eviction thresholds** for memory, disk and inodes, alongside the existing `systemReserved` and `kubeReserved`.
    - **Ephemeral storage:** the namespace LimitRange sets default ephemeral-storage requests and limits, and the ResourceQuota caps the namespace total.
    - **API server throttling:** keep Kubernetes' **API Priority and Fairness** defaults, and alert (`KubeAPIRequestsRejected`) when the API server rejects requests because of it.
- **Privilege escalation through RBAC:**
    - A Kyverno policy **rejects** Roles and ClusterRoles that grant `escalate`, `bind` or `impersonate`, access to `nodes/proxy`, or wildcard verbs or resources, and bindings to `cluster-admin`, except for a named allow-list (Kubernetes' own roles, Argo CD, the `platform-admin` role, and third-party components that genuinely need them, each with a reason).
    - **CI:** `russetleaf-gitops` runs Kubescape's RBAC controls on the rendered manifests, so a chart upgrade that adds a risky permission fails the pull request or needs an accepted-finding entry.
    - **Live review:** the monthly Kubescape scan lists who can create pods, read Secrets or reach nodes in each namespace; accepted findings are recorded in `docs/security/rbac-accepted.yaml`.
- **Exfiltration test:** the network-policy tests include trying to send data from each application pod to an unlisted destination (blocked, and visible in Hubble).

## Alternatives considered

- **Leave it to the Advanced-tier threat model:** the gaps are small, cheap controls; waiting until the end leaves them open for most of the build.
- **OPA Gatekeeper for RBAC rules:** works, but adds a second policy engine; Kyverno already validates any resource kind.
- **Blocking all objects not created by Argo CD:** strongest against persistence, but breaks controllers (operators, KEDA, the HPA) that create objects legitimately; detecting and alerting is enough here.
- **Custom API Priority and Fairness levels:** not needed at this scale; the defaults already protect the API server from one noisy client.

## Consequences

- Each of the eight threat areas has named controls, a detection, and a test.
- A few more audit alerts to tune: controllers that create objects (operators, KEDA, Argo Rollouts, the MariaDB Operator) go on the expected-identity list.
- Third-party charts with broad RBAC need allow-list entries with reasons; some upgrades need a review.
- The PID limit must be high enough for PHP-FPM or Apache workers and the model server; it is measured before enforcing.
- About **8–9 hours** more across the two plans.

## When to revisit

- A workload legitimately needs more processes than the PID limit allows.
- Kubernetes adds built-in protections that make a custom rule redundant (for example, stricter defaults for token Secrets).
- The cluster gets other users or tenants: consider custom API Priority and Fairness levels per tenant.

## Open items

- Phase 1 step 2.2: kubelet PID limit and eviction thresholds.
- Phase 1 step 3.1: orphaned-resource warnings in Argo CD AppProjects.
- Phase 1 step 4.6: the three persistence alerts.
- Phase 1 step 4.4: `KubeAPIRequestsRejected`.
- Phase 1 step 6.1: RBAC policy, token-Secret block, ephemeral-storage defaults, Kubescape RBAC check in CI.
- Phase 1 steps 6.3 and 7.2: exfiltration test; RBAC review and accepted findings.
- Phase 1 step 8.5: map the threat model to the eight areas.
- Phase 3 steps 1.4 and 2.3: kubelet limits on EKS nodes; the persistence alerts from the EKS audit log; step 4.1: the checks in the security review.

## References

- The Linux Foundation: ["Kubernetes and Cloud Native Security Associate (KCSA)"](https://training.linuxfoundation.org/certification/kubernetes-and-cloud-native-security-associate-kcsa/) (the published curriculum's Kubernetes Threat Model domain, whose topics are the eight areas, with malicious code execution and compromised applications in containers listed together), checked 2026-12-27
- Kubernetes: ["Process ID Limits And Reservations"](https://kubernetes.io/docs/concepts/policy/pid-limiting/) (a per-pod PID limit "helps to prevent simple fork bombs from affecting operation of an entire cluster"), checked 2026-12-27
- Kubernetes: ["Node-pressure Eviction"](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) (hard eviction thresholds and their defaults), checked 2026-12-27
- Kubernetes: ["API Priority and Fairness"](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/) (`apiserver_flowcontrol_rejected_requests_total`), checked 2026-12-27
- Kubernetes: ["Role Based Access Control Good Practices"](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) (the `escalate`, `bind` and `impersonate` verbs, `nodes/proxy`, wildcards and workload creation), checked 2026-12-27
- Kubernetes: ["Secrets"](https://kubernetes.io/docs/concepts/configuration/secret/) (a `kubernetes.io/service-account-token` Secret "is a legacy mechanism that provides long-lived ServiceAccount credentials"), checked 2026-12-27
- Argo CD: ["Orphaned Resources Monitoring"](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/) (`spec.orphanedResources.warn` in the AppProject), checked 2026-12-27
