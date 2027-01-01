# Spec: Chart baseline deviations with no requirement found

> [!IMPORTANT]
> Drafted on 2026-12-29 without the operator, from the 22 rows marked "requirement not found" in the statement of applicability's [third-party charts' deviations](../../security/controls-matrix.md#accepted-configuration-deviations-third-party-charts), two of them (S4 and R3) from [`russetleaf-gitops` pull request #58](https://github.com/russetleaf/russetleaf-gitops/pull/58). Every decision below is pending. The passages were read on 2026-12-29, and the verifier checked the briefs on 2026-12-29.

- **Issue:** none (work outside a plan step, part of [improvement I1-133](../../phase-1-russetleaf-dev/improvements.md)'s sweep)
- **Plan:** the rule "Accepted deviations are recorded as controlled" in `AGENTS.md`, and "A departure from a standard is the operator's decision"
- **Tier / estimate:** not a plan step / 0.5 to 6 hours, depending on the answers
- **Status:** Draft
- **Dates:** started 2026-12-29; finished YYYY-MM-DD

## Goal

Each of the 22 rows of Checkov findings in `russetleaf-gitops`' `.checkov-manifests.baseline` that has no requirement found is either fixed or accepted by the operator with a reason and its controls, so that the statement of applicability holds no deviation without a decision.

## Context

- **The rows:** the [third-party charts' deviations](../../security/controls-matrix.md#accepted-configuration-deviations-third-party-charts) list the rows by group: no network policy (C22, M4, E4, D6, K9, T4, V4, P3, CoreDNS's N3 from [`russetleaf-gitops` pull request #64](https://github.com/russetleaf/russetleaf-gitops/pull/64), and Trivy Operator's Q2 from [`russetleaf-gitops` pull request #85](https://github.com/russetleaf/russetleaf-gitops/pull/85), step 7.2), no probe in the chart (C16, M3, D5, T3), Cilium's node agents (C4, C7, C8, C10, C19, C20, C21), Argo CD's Redis password (A10), no network policy for the kubelet serving-certificate approver and metrics-server (S4, R3), which [improvement I1-107](../../phase-1-russetleaf-dev/improvements.md) moves to Argo CD, and Falco's node agent, tokens and host access (J2, J4, J6, J9), from step 7.1's [`russetleaf-gitops` pull request #84](https://github.com/russetleaf/russetleaf-gitops/pull/84), whose network-policy row J8 joins decision 1.
- **The controls deployed on `russetleaf-gitops`' `main`:** Pod Security labels on most namespaces, the AppProjects, CI's Checkov job and the Argo CD chart's own ingress policies. Kyverno (step 6.1) and the Cilium network policies (step 6.3) are planned, not deployed.
- **Depends on:** nothing. The decisions are ordered by the number of findings each settles.

## Scope

- **In:** one answer per group, written into the rows of the statement of applicability, with a decision-log row; any fix the answer chooses, as its own pull request.
- **Out:** the rows that already state a requirement, and the values fixes already listed as improvements I1-151 to I1-156.

## Approach

Each answer rewrites its rows' "Why it is required" and "Controls that limit it" cells, or removes the rows and their baseline entries once a fix lands. A finding accepted for good stays in the baseline with its reason in the table.

## Decisions

All six are pending. Decision 6 was added on 2026-12-29 for the Falco rows of step 7.1.

### Decision 1 of 6: network policies (9 rows, 27 findings)

Quotes verified 2026-12-30.

**The problem.** Checkov's `CKV2_K8S_6` fails for every pod that no Kubernetes `NetworkPolicy` selects. On `main`, no network policy of either kind selects the pods of Cilium, cert-manager, External Secrets, MariaDB Operator, the monitoring charts, trust-manager, Valkey, `cloudflared`, `smoke`, local-path-provisioner or the control-plane agent, so their traffic is not limited. CoreDNS (row N3) is added to this list by the operator's answer to the step 4.5 spec's CoreDNS decision (2026-12-29, option B), once [`russetleaf-gitops` pull request #64](https://github.com/russetleaf/russetleaf-gitops/pull/64) moves it to Argo CD; step 6.3's branch has its `CiliumNetworkPolicy` `coredns`, not merged. Trivy Operator (row Q2, step 7.2) joins the list once [`russetleaf-gitops` pull request #85](https://github.com/russetleaf/russetleaf-gitops/pull/85) merges, outside the counts in this decision's title; its pod needs the API server, `mirror.gcr.io` and Prometheus, and its scan Jobs the registries of the images they scan. Loki's gateway (step 6.3, decision 7B, [`russetleaf-gitops` pull request #140](https://github.com/russetleaf/russetleaf-gitops/pull/140)) joins it too, outside the counts: its pod, `Pod.logging.logging-loki-gateway`, is limited by the `CiliumNetworkPolicy` `logging-loki-gateway`, and its finding is held out of the baseline until this decision is answered. Step 6.3 plans Cilium's policies (default-deny with least-privilege rules), which Checkov cannot see, because its check reads only Kubernetes `NetworkPolicy` objects.

**The standard:**

- NIST SP 800-190, section 4.4.2 "Unbounded network access from containers" ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-190.pdf), p. 24): "Organizations should control the egress network traffic sent by containers." and "Thus, ideally, organizations should use a combination of existing network level devices and more app-aware network filtering."
- CIS Kubernetes Benchmark 1.10, 5.3.2 "Ensure that all Namespaces have NetworkPolicies defined (Manual)", remediation ([kube-bench `policies.yaml`](https://raw.githubusercontent.com/aquasecurity/kube-bench/main/cfg/cis-1.10/policies.yaml)): "Follow the documentation and create NetworkPolicy objects as you need them."
- Kubernetes, [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): "By default, a pod is non-isolated for ingress; all inbound connections are allowed. A pod is isolated for ingress if there is any NetworkPolicy that both selects the pod and has "Ingress" in its `policyTypes`", and "Network policies are implemented by the network plugin."

**Options:**

- **A: Leave the 27 findings open until step 6.3, then accept each with the component's Cilium policy as its control.** What gets built: nothing now. Step 6.3 writes each row's reason ("limited by the CiliumNetworkPolicy `<name>`; Checkov reads only `NetworkPolicy`"). Cost: about 0.5 hours inside step 6.3, $0. Risk: the pods have no network control until step 6.3. Work later: step 6.3 as planned. Departure: none (5.3.2 is met by Cilium's policies, which implement the same isolation).
- **B: Add the charts' own Kubernetes `NetworkPolicy` objects now, where a chart has them (cert-manager, External Secrets, the monitoring charts, Valkey), and write the others by hand.** What gets built: values changes and about 6 policies. Cost: about 4 to 6 hours, $0. Risk: two policy engines kept in step once step 6.3's Cilium policies arrive; a wrong policy drops traffic. Work later: removing or reconciling them in step 6.3. Departure: from step 6.3's plan of Cilium policies only.

**Recommendation: A.** SP 800-190 asks for app-aware filtering, which step 6.3's Cilium policies give (they filter by identity and DNS name, which Kubernetes policies cannot), and Kubernetes leaves enforcement to the network plugin, here Cilium; a second set of policies now would be rewritten within the same phase.

**What changed (2026-12-31).** The problem now adds Loki's gateway (step 6.3, decision 7B, [`russetleaf-gitops` pull request #140](https://github.com/russetleaf/russetleaf-gitops/pull/140)), outside the counts in this decision's title, whose `CKV2_K8S_6` finding is held out of the baseline until this decision is answered. The recommendation was checked again and is unchanged: the gateway's pod is already limited by the `CiliumNetworkPolicy` `logging-loki-gateway`, which is option A's control as it stands (the row's reason names that policy and that Checkov reads only `NetworkPolicy`), so A gains one row and no new work; under B the gateway would need one more Kubernetes `NetworkPolicy` beside its Cilium policy, which adds to B's cost and to the two engines kept in step, the risk that already weighs against B. The decision stays pending.

### Decision 2 of 6: probes missing from the charts (4 rows, 9 findings)

Quotes verified 2026-12-30.

**The problem.** `CKV_K8S_8` and `CKV_K8S_9` fail where a container has no liveness or readiness probe. The Hubble UI's backend, cert-manager's controller (readiness) and CA injector, MariaDB Operator's controller and webhook (liveness), and trust-manager (liveness) have none, and their charts' templates offer no value to add one.

**The standard:**

- No industry standard found. Searched: the CIS Kubernetes Benchmark 1.10 items in [kube-bench's `policies.yaml`](https://raw.githubusercontent.com/aquasecurity/kube-bench/main/cfg/cis-1.10/policies.yaml) (no item on probes) and NIST SP 800-190 (no passage on probes). The NSA and CISA Kubernetes Hardening Guidance could not be read: its PDF at `media.defense.gov` refused the request with HTTP 403.
- Kubernetes, [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): "Liveness probes determine when to restart a container." and "Readiness probes determine when a container is ready to accept traffic."

**Options:**

- **A: Accept the four rows, each with the chart's design as the reason and its existing controls.** The controls are the replicas, the probes the chart does have, and the alerts `CertificateNotReady` and `MariaDBDown`. What gets built: the rows' reasons. Cost: 0.5 hours, $0. Risk: a hung controller is noticed by its alert rather than restarted. Work later: none. Departure: none from an industry standard; Checkov's practice check stays failing, accepted.
- **B: Add the probes by patching the rendered charts.** This means changing each Application from a Helm source to Kustomize with Helm inflation, so that a patch can add a probe. What gets built: four Applications rebuilt, with their probes. Cost: about 4 hours, $0. Risk: probes on endpoints the upstream projects do not document as health checks may restart healthy pods; the Applications leave the pattern every other chart follows. Work later: keeping the patches through each chart upgrade. Departure: from the project's pattern of Helm sources with value files (step 3.1).

**Recommendation: A.** No standard asks for probes, the upstream charts leave them out by design, and the alerts already report a stalled controller; B adds patches whose health endpoints are not documented upstream.

### Decision 3 of 6: Cilium's node agents

This decision covers 7 rows and 20 findings.

Quotes verified 2026-12-30.

**The problem.** The Cilium agent runs as root with an unconfined seccomp profile and a writable root file system (C4). Envoy runs on the host network, as root, with no seccomp profile (C7, C8). The operator runs on the host network (C10), and the certificate job runs as root (C19). Two `cilium-secrets` RoleBindings exist that no current feature uses (C20, C21). Neither Cilium's chart and pages nor Talos's guide states a requirement for these. Separately, nothing limits `kube-system` to Cilium: the namespace is exempt from Pod Security admission, and the AppProject `platform` admits every one of its Applications into `kube-system` with any kind (`bootstrap/onprem/projects.yaml`). This affects the controls of the accepted rows C2, C3 and C6.

**The standard:**

- CIS Kubernetes Benchmark 1.10, remediation of 5.2.2 "Minimize the admission of privileged containers (Manual)" ([kube-bench `policies.yaml`](https://raw.githubusercontent.com/aquasecurity/kube-bench/main/cfg/cis-1.10/policies.yaml)): "Add policies to each namespace in the cluster which has user workloads to restrict the admission of privileged containers."; of 5.2.5: "Add policies to each namespace in the cluster which has user workloads to restrict the admission of `hostNetwork` containers."
- Kubernetes, [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): the Privileged profile is "Unrestricted policy, providing the widest possible level of permissions. This policy allows for known privilege escalations.", and "The Privileged policy is purposely-open, and entirely unrestricted. This type of policy is typically aimed at system- and infrastructure-level workloads managed by privileged, trusted users."
- Talos, [Pod Security](https://docs.siderolabs.com/kubernetes-guides/security/pod-security): Talos "applies the `baseline` profile to all namespaces" and exempts `kube-system`.

**Options:**

- **A: Accept the seven rows as infrastructure workloads, and add a control: a separate AppProject `cilium`, the only project that may deploy to `kube-system`.** Accepting means the scope of the CIS remediation text, "namespace in the cluster which has user workloads", leaves out `kube-system`, and the Pod Security Standards aim the privileged level at infrastructure workloads. What gets built: the rows' reasons; in `russetleaf-gitops`, the AppProject `cilium` (destination `kube-system` and `cilium-secrets`, source `https://helm.cilium.io` and the repository), with `kube-system` removed from `platform`. Its other users, `gateway-api` and `prometheus-operator-crds`, apply only cluster-scoped CRDs and move to the new project or keep a CRD-only destination. Cost: about 2 hours, $0. Risk: an Application left out of the new project fails to sync until it is moved. Work later: none. Departure: none.
- **B: Try to remove each deviation.** That means `seccompProfile: RuntimeDefault` for the agent and Envoy, `operator.hostNetwork: false`, a non-root certificate job and no `cilium-secrets` RoleBindings, by values where they exist and by patches where they do not. What gets built: the changes and a test of each on the cluster. Cost: about 6 hours, $0. Risk: high. Cilium is the cluster's network, its changes are synced by hand, and a wrong setting stops every pod's networking; none of these settings is documented by Cilium as supported on Talos. Work later: keeping the patches through upgrades. Departure: from Talos's documented values.
- **C: Accept the seven rows with no new control.** Cost: 0.5 hours. Risk: any Application in `platform` can still deploy privileged pods to `kube-system`. Work later: none. Departure: none.

**Recommendation: A.** The CIS remediation text scopes its policies to namespaces with user workloads, and the Pod Security Standards place infrastructure agents at the privileged level. The gap is that nothing limits who may deploy there, and a dedicated AppProject closes it at little cost. B puts the cluster's network at risk for settings no vendor documents.

### Decision 4 of 6: Argo CD's cache password in the environment (1 row, 4 findings)

Quotes verified 2026-12-30.

**The problem.** Argo CD's application controller, repo server, server and Redis receive the Redis password as environment variables (`CKV_K8S_35`). Argo CD itself can read it from files (`REDIS_CREDS_DIR_PATH`, [`cache.go`](https://github.com/argoproj/argo-cd/blob/v3.6.6/util/cache/cache.go)), but the argo-cd chart 10.20.12 always sets the variables, and no value removes them.

**The standard:**

- CIS Kubernetes Benchmark 1.10, 5.4.1 "Prefer using Secrets as files over Secrets as environment variables (Manual)", remediation ([kube-bench `policies.yaml`](https://raw.githubusercontent.com/aquasecurity/kube-bench/main/cfg/cis-1.10/policies.yaml)): "If possible, rewrite application code to read Secrets from mounted secret files, rather than from environment variables."
- Kubernetes, [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): "Use separate namespaces to isolate access to mounted secrets."

**Options:**

- **A: Accept the row.** The reason is that the chart sets the variables. The controls are that the Secret `argocd-redis` is made in-cluster by the chart's job and never stored in Git, and that Redis's ingress `NetworkPolicy` admits only Argo CD's components. What gets built: the row's reason. Cost: 0.25 hours, $0. Risk: the password can be read from the processes' environment by anyone who can `exec` into those pods. Work later: none. Departure: from 5.4.1, accepted.
- **B: Accept the row for now, and ask the `argo-helm` project for a value that mounts the credentials as files, using `REDIS_CREDS_DIR_PATH`.** What gets built: the row's reason, with the upstream issue linked; once the chart has the value, a values change that removes the finding. Cost: about 1 hour, $0. Risk: as A until the chart changes. Work later: the values change when the chart adds the value. Departure: from 5.4.1 until then. An issue in a public upstream project is published under the organization's name.

**Recommendation: B.** The application already does what 5.4.1's remediation asks; only the chart lacks the setting, so asking upstream is the cheapest path to meeting the item, and the row is accepted with its controls meanwhile.

### Decision 5 of 6: network policies for the approver and metrics-server

This decision covers 2 rows (S4, R3) and 2 findings.

Quotes verified 2026-12-30.

**The problem.** [`russetleaf-gitops` pull request #58](https://github.com/russetleaf/russetleaf-gitops/pull/58) ([improvement I1-107](../../phase-1-russetleaf-dev/improvements.md)) moves the kubelet serving-certificate approver and metrics-server from Talos's inline manifests to Argo CD, and adds their findings to the baseline. Checkov's `CKV2_K8S_6` fails for both pods, since no network policy selects them, and no requirement for leaving them open was found. They differ from decision 1's components in where their traffic goes. The approver only calls the API server. metrics-server is called by the API server, which runs on the control-plane nodes' own addresses, and it calls every node's kubelet. A pod policy can allow node addresses only by IP range or, in Cilium, by entity. Decision 1's answer does not settle these two rows on its own, because they were not in its list.

**The standard:**

- NIST SP 800-190, section 4.4.2 "Unbounded network access from containers" ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-190.pdf), p. 24): "Organizations should control the egress network traffic sent by containers." and "Thus, ideally, organizations should use a combination of existing network level devices and more app-aware network filtering."
- CIS Kubernetes Benchmark 1.10, 5.3.2 "Ensure that all Namespaces have NetworkPolicies defined (Manual)", remediation ([kube-bench `policies.yaml`](https://raw.githubusercontent.com/aquasecurity/kube-bench/main/cfg/cis-1.10/policies.yaml)): "Follow the documentation and create NetworkPolicy objects as you need them."
- Kubernetes, [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): "When a pod is isolated for ingress, the only allowed connections into the pod are those from the pod's node and those allowed by the `ingress` list of some NetworkPolicy that applies to the pod for ingress.", and "Network policies are implemented by the network plugin."
- metrics-server's [README at `v0.9.0`](https://github.com/kubernetes-sigs/metrics-server/blob/v0.9.0/README.md), the traffic it needs: "Control plane node needs to reach Metrics Server's pod IP and port 10250" and "Metrics server needs to reach node address and Kubelet port."
- Cilium 1.20.5, [Layer 3 policies](https://github.com/cilium/cilium/blob/v1.20.5/Documentation/security/policy/layer3.rst), entities: "The kube-apiserver entity represents the kube-apiserver in a Kubernetes cluster.", "host": "The host entity includes the local host. This also includes all containers running in host networking mode on the local host.", and "remote-node": "Any node in any of the connected clusters other than the local host."

**Options:**

- **A: Take decision 1's approach for these two rows: leave them open until step 6.3, which writes a CiliumNetworkPolicy for each, then accept each with its policy as the control.** The approver gets egress to the API server only. metrics-server gets ingress on port 10250 from the API server and egress to the kubelets' port. Cost: about 1 hour inside step 6.3, $0. Risk: neither pod has a network control until step 6.3, and a wrong metrics-server policy stops `kubectl top` and the `metrics.k8s.io` API. Work later: two policies in step 6.3, whose per-component list does not yet name them. Departure: none.
- **B: Add Kubernetes `NetworkPolicy` objects now in `russetleaf-gitops`.** The approver gets a policy that denies all ingress; the pod's own node still reaches its probes. metrics-server gets ingress on port 10250 from the nodes' address range. Neither chart nor manifest has a policy value, so both are new files. Cost: about 2 hours, $0. Risk: the nodes' address range is written into the policy, and a wrong range stops the metrics API. Work later: replacing both in step 6.3. Departure: from the Phase 1 design's [CiliumNetworkPolicies, not plain NetworkPolicies](../../phase-1-russetleaf-dev/design.md#policies-ciliumnetworkpolicies-not-plain-networkpolicies) and from step 6.3's plan.

**Recommendation: A.** SP 800-190 asks for app-aware filtering. Cilium's policies can name the API server as an entity rather than an address range, which Kubernetes policies cannot. Kubernetes leaves enforcement to the network plugin, which here is Cilium. B departs from the design for policies that step 6.3 would replace within the same phase.

### Decision 6 of 6: Falco's node agent and the Falco tokens

This decision covers 4 rows (J2, J4, J6 and J9): 10 Checkov findings, and J9's two settings that Checkov does not report (the writable `/run/containerd` mount and the AppArmor profile `unconfined`), from [`russetleaf-gitops` pull request #84](https://github.com/russetleaf/russetleaf-gitops/pull/84) (step 7.1). Falco's other rows are settled elsewhere: J1 and J5 state their requirements and wait on the operator under the [step 7.1 spec](7.1-falco.md#decisions)'s note on them, J3 is a values fix or goes with step 7.1's decision 2, J7 is I1-155's, and J8 joins decision 1.

Quotes verified 2026-12-30.

**The problem.** The `falco` container runs as root, with no seccomp profile, a writable root file system, privilege escalation not denied and `NET_RAW` not dropped (J2); it has only the four capabilities the modern eBPF probe needs added to the runtime's default set. The chart offers one value for the container's security context, `containerSecurityContext`, and a value given there replaces the chart's own (the four capabilities included) rather than adding to it. Separately, Falco's and Falcosidekick's pods mount their ServiceAccounts' tokens: Falco's ServiceAccount has no binding in this render (J4), and Falcosidekick's has a Role allowing `get` on `endpoints` that no configured output was found to use (J6). Neither chart has a value to stop mounting the token, and the Applications render the charts with Helm alone, so no patch can add `automountServiceAccountToken: false`. Last, the `falco` container mounts `/run/containerd`, the folder of Talos's CRI socket, writable, so that its container plugin can connect to the socket for the pods' metadata, and the chart sets its AppArmor profile to `unconfined` in least-privileged mode (J9); whether the probe needs `unconfined` on Talos is unverified.

**The standard:**

- CIS Kubernetes Benchmark 1.10, remediation of 5.2.7 "Minimize the admission of root containers (Manual)" ([kube-bench `policies.yaml`](https://raw.githubusercontent.com/aquasecurity/kube-bench/main/cfg/cis-1.10/policies.yaml)): "Create a policy for each namespace in the cluster, ensuring that either `MustRunAsNonRoot` or `MustRunAs` with the range of UIDs not including 0, is set."; of 5.2.8: "Add policies to each namespace in the cluster which has user workloads to restrict the admission of containers with the `NET_RAW` capability."; of 5.2.10: "Review the use of capabilites in applications running on your cluster. Where a namespace contains applications which do not require any Linux capabities to operate consider adding a PSP which forbids the admission of containers which do not drop all capabilities."
- Kubernetes, [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): "The Privileged policy is purposely-open, and entirely unrestricted. This type of policy is typically aimed at system- and infrastructure-level workloads managed by privileged, trusted users."
- Falco, [kernel event sources](https://falco.org/docs/concepts/event-sources/kernel/), "Least privileged mode": "The minimal set of capabilities required by Falco to run the modern eBPF probe is the following: CAP_SYS_BPF CAP_SYS_PERFMON CAP_SYS_RESOURCE CAP_SYS_PTRACE", and "Please note: we will try to do our best to keep this as the minimum required set but due to some issues with CO-RE relocations it is possible that this changes in the future." The page says nothing on the user, the seccomp profile or the root file system.
- CIS Kubernetes Benchmark 1.10, 5.2.12 "Minimize the admission of HostPath volumes (Manual)", remediation ([kube-bench `policies.yaml`](https://raw.githubusercontent.com/aquasecurity/kube-bench/main/cfg/cis-1.10/policies.yaml)): "Add policies to each namespace in the cluster which has user workloads to restrict the admission of containers with `hostPath` volumes."
- Kubernetes, [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/), Baseline, "AppArmor": "On supported hosts, the `RuntimeDefault` AppArmor profile is applied by default. The baseline policy should prevent overriding or disabling the default AppArmor profile, or restrict overrides to an allowed set of profiles."
- Linux, [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html): "On Linux, connecting to a stream socket object requires write permission on that socket;"
- Falco, [container setup](https://falco.org/docs/setup/container/): `--security-opt apparmor:unconfined` is asked for only in the kernel module's least-privileged mode ("If you are running Falco on a system with the AppArmor LSM enabled (e.g., Ubuntu)", "you must also pass `--security-opt apparmor:unconfined` to the `docker run` command above."); nothing is said for the modern eBPF probe.

**How comparable systems handle it:** Tetragon, Cilium's eBPF runtime security agent, in its chart 1.8.0 (`https://helm.cilium.io`, `values.yaml`, `tetragon.securityContext`, read on 2026-12-29), runs its node agent unprivileged by default with `capabilities.drop: [ALL]` and adds back only `SYS_ADMIN`, `SYS_PTRACE`, `SYS_RESOURCE`, `DAC_OVERRIDE` and `SYSLOG`, with `allowPrivilegeEscalation: false`, as root (no `runAsUser` on the agent), and with the AppArmor profile `Unconfined`, the chart's comment saying "The runtime default profile denies mount and cross-profile ptrace." It sets no seccomp profile and no read-only root file system for the agent. That is option B's shape, short of the seccomp profile and the read-only root, which B tests; Tetragon's chart also keeps AppArmor `Unconfined`, as J9's profile does. No other comparable agent's settings were read.

**Options:**

- **A: Accept the four rows as an infrastructure agent's, with step 6.1's Kyverno exception as the added control.** The rows' reasons: Falco is a node-level security agent in its own privileged namespace, in least-privileged mode; the tokens grant nothing beyond discovery (J4) and `get` on `endpoints` in `falco` (J6); the CRI socket needs write permission to connect (unix(7)), and the chart sets `unconfined` (J9). The control: the `PolicyException` `falco-host-access` (step 7.1, once step 6.1's Kyverno is on `main`) names the four capabilities, the host paths and the AppArmor profile, so any other pod asking for them is refused. Cost: about 0.5 hours, $0. Risk: a process that takes over the `falco` container runs as root with `NET_RAW` and no seccomp or AppArmor filter, besides the four capabilities, and can start or stop any container on its node through the CRI socket. Work later: none. Departure: from CIS 5.2.7 and 5.2.8 for this one workload, accepted.
- **B: Tighten the container by `containerSecurityContext`, tested on one node first.** What gets built: `containerSecurityContext` with `capabilities.drop: [ALL]` and `add` the four, `allowPrivilegeEscalation: false`, `seccompProfile: RuntimeDefault` and `readOnlyRootFilesystem: true` (with `emptyDir`s for what Falco writes), keeping root; on the same test node, the AppArmor profile `RuntimeDefault` in place of the chart's `unconfined` (through `podAnnotations`, if the chart's own annotation can be overridden, which the test also shows), kept only if the probe loads under it; J4, J6 and J9's `/run/containerd` mount accepted as in A. Cost: about 3.5 hours, including a test on a node that the probe loads, rules fire and nothing is dropped, $0. Risk: the runtime's default seccomp or AppArmor profile or a read-only root may stop the probe or Falco's writes, which shows as `FalcoNotRunning` on the test node; a Falco upgrade may need the settings revisited, as the vendor warns the set may change. Work later: re-checking the settings at each Falco minor upgrade. Departure: none for J2's `NET_RAW`, privilege escalation and seccomp findings, nor for J9's profile, if the test passes; root and the writable socket mount stay, accepted.
- **C: As B, and also run Falco as a non-root user.** Cost: about 5.5 hours, $0. Risk: higher than B: Falco reads `/proc/<pid>/environ` and other processes' state, which the vendor's page ties to `CAP_SYS_PTRACE`, and no Falco page documents a non-root deployment. Work later: as B. Departure: none if it works.

**Recommendation: B.** The CIS items ask to restrict root and `NET_RAW` where a workload does not need them, and Falco's own page lists only four capabilities as needed, so dropping the rest and adding the runtime's seccomp profile follows both, provided the test on one node shows the probe still loads; root stays, since nothing read documents Falco without it, and the tokens are accepted with their narrow grants. For J9, the Pod Security baseline asks that the default AppArmor profile not be disabled, and nothing read says the modern probe needs `unconfined`, so B tests the default profile; the socket mount stays, since unix(7) makes write permission the condition for connecting.

## Pending decisions (2026-12-29): the kind of improvements I1-151 to I1-156

The values fixes listed as improvements I1-151 to I1-156 (Argo CD, Cilium, the two webhooks, `kube-prometheus-stack`, the render tool with Valkey's exporter, and metrics-server) carry the Kind "Pending the operator: Improvement or Deferred" in the [improvements list](../../phase-1-russetleaf-dev/improvements.md). `AGENTS.md` ("Record deferred work") makes a row **Improvement** when go-live does not need it, and **Deferred** when it is required work, with the step it is due by; whether these fixes are required before go-live adds work to the plan's path to go-live, which is the operator's decision (scope and schedule).

1. **Improvements decision (I1-151 to I1-156), apart from decisions 1 to 6 above: whether the chart values fixes are required before go-live.**

    **The problem.** Each fix removes Checkov findings that the statement of applicability's [third-party charts' deviations](../../security/controls-matrix.md#accepted-configuration-deviations-third-party-charts) record as "Fixable by a values change" or "Fixable by another change", on Argo CD (52 findings), Cilium (31), the charts rendered without their namespace and Valkey (25), External Secrets, MariaDB Operator, the monitoring stack and metrics-server, among them Dex's RoleBinding that can read Secrets (A4) and the admission webhook's ClusterRole and patch jobs (K1). Each is a values change to a running component, tested on the cluster in its own pull request, 11.5–17 hours in all. Until it is made, each row stays in the table as a deviation without a requirement.

    **The standard:**
    - NIST SP 800-53 Rev. 5 ([NIST's OSCAL catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)), CA-5 Plan of Action and Milestones: "Develop a plan of action and milestones for the system to document the planned remediation actions of the organization to correct weaknesses or deficiencies noted during the assessment of the controls and to reduce or eliminate known vulnerabilities in the system".
    - The same catalog, CM-6 Configuration Settings: "Establish and document configuration settings for components employed within the system that reflect the most restrictive mode consistent with operational requirements" and "Identify, document, and approve any deviations from established configuration settings".
    - Comparable production systems: no source found on how other teams class chart-hardening work against a launch; CA-5's plan with milestones is the closest practice.

    Quotes verified 2026-12-30.

    **Options:**
    - **A: all six Deferred, due by step 8.5 (threat model and control matrix), blocking go-live.**
        - What gets built: the six fixes, each in its own pull request, before step 8.5 reviews the statement of applicability; each row's Kind becomes **Deferred** with that due step.
        - Cost: 11.5–17 hours, $0, on the path to go-live.
        - Risk: a values change can break a running component; each is tested on the cluster first.
        - Work later: none for these rows.
        - Departure: adds work to the plan's path to go-live, recorded in the plan and the roadmap.
    - **B: all six Improvement, done at each chart's next upgrade or by the step 9.3 review.**
        - What gets built: nothing before go-live; each row's Kind becomes **Improvement**, and its rows stay deviations without a requirement until then.
        - Cost: none before go-live.
        - Risk: the deviations, including A4's Secrets read and K1's ClusterRole, run in production until the fixes are made.
        - Work later: the six fixes after go-live.
        - Departure: from CM-6's "most restrictive mode consistent with operational requirements", since no operational requirement keeps these settings, until the fixes land.
    - **C: split by what the finding exposes.**
        - What gets built: I1-151 (Argo CD, with A4) and I1-154 (`kube-prometheus-stack`, with K1) **Deferred**, due by step 8.5 and blocking go-live; I1-152, I1-153, I1-155 and I1-156 **Improvement**.
        - Cost: 5–7 hours before go-live; 6.5–10 after.
        - Risk: the remaining rows (resources, probes, image digests, UIDs) run in production as deviations until fixed.
        - Work later: four fixes after go-live.
        - Departure: as B, for the four rows left.

    **Recommendation: A.** CA-5 asks for a plan with milestones to correct the weaknesses an assessment finds, and CM-6 for the most restrictive settings that operations allow; every one of these rows is fixable with no operational cost, so each gets a due step rather than an open date, and step 8.5, which reviews the statement of applicability, is the natural milestone.

## Pending decision (2026-12-30): other baseline entries of the approver and metrics-server

[`russetleaf-gitops` pull request #58](https://github.com/russetleaf/russetleaf-gitops/pull/58) ([improvement I1-107](../../phase-1-russetleaf-dev/improvements.md)) adds 10 findings on 6 resources to `.checkov-manifests.baseline`. Decision 5 above covers the two `CKV2_K8S_6` findings (S4, R3). Decision 1's subject is network policies, so the other entries do not fit under it. These entries are the statement of applicability's rows S1, S2, S3, R1 and R2 under [the approver and metrics-server](../../security/controls-matrix.md#the-kubelet-serving-certificate-approver-and-metrics-server-improvement-i1-107). CI's Checkov job takes a baseline entry as accepted, so merging #58 accepts them. They wait here for the operator, and #58 is not merged before this decision is answered. metrics-server's `CKV_K8S_11` (no CPU limit) is not part of this decision, since [ADR 1026](../../phase-1-russetleaf-dev/adr/1026-cpu-limits.md) already decides it.

1. **Decision 1 of 1: the baseline entries for the RBAC and tokens of the approver and the settings of metrics-server (rows S1, S2, S3, R1, R2)** (pending the operator; added 2026-12-30).

    **The problem.** The approver needs a ClusterRole that approves certificate signing requests (S1, `CKV_K8S_156`), its ServiceAccount token (S2, `CKV_K8S_38`) and a RoleBinding in `default` to record events (S3, `CKV_K8S_21`). metrics-server needs its token (R2, `CKV_K8S_38`). Each of these rows states a requirement, a limited use and its controls. metrics-server also has no memory limit, an empty pod security context and UID 1000 (R1: `CKV_K8S_13`, `CKV_K8S_29`, `CKV_K8S_40`). The statement of applicability records R1 as "Fixable by a values change" (I1-156), which no requirement keeps. Whether to accept these rows, and whether R1 is fixed before #58 merges, changes what a security control allows, so the operator decides.

    **The standard,** read on 2026-12-30:

    - NIST SP 800-53 Rev. 5 ([NIST's OSCAL catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)), AC-6 Least Privilege: "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks."
    - The same catalog, CM-6 Configuration Settings, c.: "Identify, document, and approve any deviations from established configuration settings".
    - Kubernetes, [TLS bootstrapping](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-tls-bootstrapping/): "The CSR approving controllers implemented in core Kubernetes do not approve node serving certificates for security reasons. To use `RotateKubeletServerCertificate` operators need to run a custom approving controller, or manually approve the serving certificate requests."
    - The CIS items behind the checks are quoted by title in rows S1 to R2: 5.1.11, 5.1.6, 5.7.4 and 5.7.3.
    - How comparable systems handle it: Sidero Labs' [Deploy the Metrics Server](https://docs.siderolabs.com/kubernetes-guides/monitoring-and-observability/deploy-metrics-server), quoted in the [step 3.1 spec](3.1-gitops-argocd.md#pending-decisions-2026-12-29-i1-107-and-i1-63)'s decision 1, installs the same approver manifest and metrics-server unchanged, with the same RBAC.

    Quotes verified 2026-12-30.

    **Options:**

    - **A: accept S1, S2, S3 and R2 as the rows state them, and keep R1 in the baseline until I1-156.** What gets built: nothing in #58. The decision log records the four accepted rows with their requirement, use and controls, and R1 waits on I1-156, whose Kind is the improvements decision above. Cost: about 0.5 hours, $0. Risk: S1's approval right and the tokens are held to their rows' controls. metrics-server runs without a memory limit and as UID 1000 until I1-156. Work later: I1-156. Departure: from CM-6's approved deviations for R1 until I1-156, since no requirement keeps it.
    - **B: as A, and fix R1 in #58.** What gets built: in `platform/metrics-server/overlays/onprem/values.yaml`, `resources.limits.memory` (no CPU limit, [ADR 1026](../../phase-1-russetleaf-dev/adr/1026-cpu-limits.md)), `podSecurityContext` (`runAsNonRoot: true`, `seccompProfile: RuntimeDefault`) and `securityContext.runAsUser: 65532`. Its three findings leave the baseline, and I1-156 closes. Cost: about 1 hour, $0. Risk: a memory limit set too low restarts metrics-server. The pod already restarts once at adoption (step 3.1 decision 2), so no extra restart is added. Work later: none. Departure: from step 3.1's "without changing them" for these settings, which step 3.1 decision 2 already departs from for the image.
    - **C: accept none yet, and keep #58 waiting until step 6.1's RBAC review reads S1 to S3 and R2.** Cost: none now. Risk: I1-107 waits, and the approver and metrics-server stay Talos inline manifests. Work later: the review. Departure: none.

    **Recommendation: B.** Each of S1, S2, S3 and R2 grants only what its row shows the component needs: Kubernetes requires the custom approver, and the approver needs its token and its events binding. That is AC-6's "necessary to accomplish assigned organizational tasks". R1 has no such need, so CM-6 gives no ground to approve it. Fixing it in #58 costs about an hour and no extra restart. S3 also depends on the [step 3.1 spec](3.1-gitops-argocd.md#pending-decisions-2026-12-29-i1-107-and-i1-63)'s decision 3. Under its option B the RoleBinding is dropped and S3 leaves the baseline.

## Tasks

- [ ] Record the six answers in the decision log and rewrite the 29 rows: the 22 first drafted, CoreDNS's N3, Trivy Operator's Q2 and Falco's J2, J4, J6, J8 and J9.
- [ ] Under decision 6, record the AppArmor test's result in row J9 and in the comment on the profile in `russetleaf-gitops` (`platform/falco/overlays/onprem/values.yaml`), which marks the need for `unconfined` unverified.
- [ ] Carry out the fixes the answers choose, each in its own pull request.

## Acceptance criteria

- [ ] No row in the [third-party charts' deviations](../../security/controls-matrix.md#accepted-configuration-deviations-third-party-charts) says "requirement not found".

## Risks and rollback

- An answer that changes Cilium or the AppProjects is a change to the running cluster, rolled back by reverting its pull request.

## Outcome

Pending.
