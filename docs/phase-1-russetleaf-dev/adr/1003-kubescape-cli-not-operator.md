# ADR 1003: Kubescape as an on-demand CLI scan, not an in-cluster operator

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1. Later: Phase 3 scans EKS once per demo.

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "More memory on the on-premises nodes, making the operator affordable" is met: `rl-onprem-cp03` has 16 GB ([ADR 1020](1020-three-node-ha-onprem-cluster.md)). Whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands.

## Context

Kubescape (a CNCF project) assesses a Kubernetes cluster's security posture. It can scan manifests and Helm charts in CI, run inside the cluster as an operator (with vulnerability scanning, a per-node agent and its own storage), score clusters against recognized frameworks (NSA-CISA Kubernetes hardening guidance, MITRE ATT&CK for Kubernetes, CIS), and analyze RBAC for risky permissions.

Most of this is already covered by tools in the design:

| Kubescape feature | Already covered by |
|---|---|
| Scanning manifests and Helm charts in CI | Checkov (rendered manifests, charts) and the Kyverno CLI |
| Admission-time policy | Kyverno |
| Vulnerability scanning of running images | Trivy Operator |
| CIS benchmark, node and control-plane level | kube-bench on both sites (the EKS profile; on Talos with Sidero Labs' skip list, [ADR 3001](../../phase-3-aws-russetleaf-dev/adr/3001-kube-bench-eks-only.md)), plus Talos hardening notes and Trivy Operator on premises |
| Runtime threat detection | Falco |
| Network policy suggestions | Hand-written CiliumNetworkPolicies, debugged with Hubble |
| **Framework scores (NSA-CISA, MITRE ATT&CK) and RBAC risk analysis** | **Nothing (the gap)** |

`rl-onprem-cp01` of the on-premises environment has 8 GB of RAM and already uses about 6–7 GB.

## Decision

- **Do not install the Kubescape operator** in either cluster.
- **Run the Kubescape CLI on demand** against each live cluster, from the workstation or the in-cluster CI runners, with nothing installed in the cluster:
    - frameworks: **NSA-CISA** and **MITRE ATT&CK**, plus the **RBAC** analysis
    - **monthly** on the on-premises cluster, and **once per AWS demo** on EKS
    - reports saved in `russetleaf-gitops/docs/` (for example, `docs/security/kubescape-<site>-<date>.json` with a short Markdown summary), next to the kube-bench and Trivy reports; accepted findings explained in the summary

## Alternatives considered

- **Kubescape operator in the cluster:** continuous scanning and in-cluster reports, but several components using roughly 0.5–1 GB of memory, most of it duplicating Trivy Operator and Falco. Does not fit `rl-onprem-cp01`.
- **Kubescape manifest scanning in CI:** largely duplicates Checkov and the Kyverno CLI; adds framework labels but little new coverage.
- **Not using Kubescape at all:** leaves no framework-based posture score or RBAC risk review.

## Consequences

- Fills the gap (framework scores, RBAC risks) at no memory or money cost.
- Scans are periodic, not continuous: a posture regression between scans is found at the next monthly scan (Kyverno, Checkov and Trivy Operator still catch most issues continuously).
- The CLI reads the cluster through the Kubernetes API only, so it **does not replace kube-bench**: kube-bench checks the node and control-plane configuration (kubelet flags, file permissions, API server settings) by reading the nodes directly; Kubescape checks workloads and permissions through the API. They complement each other.

## When to revisit

- More memory on the on-premises nodes, making the operator affordable for continuous posture monitoring.
- A requirement for continuous compliance reporting (for example, an audit).
- Trivy Operator or Falco being removed, leaving the operator's other features uncovered.

## Pending revisit (2026-12-29)

**Decision 1 of 1: does the on-demand Kubescape CLI stand now that a node has 16 GB?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** This ADR kept the Kubescape operator out of the cluster because `rl-onprem-cp01` had no memory for it. `rl-onprem-cp03` now has 16 GB, of which the design budgets about 11–14 GB, so the trigger "More memory on the on-premises nodes" is met. The other triggers (a requirement for continuous compliance reporting, Trivy Operator or Falco removed) are not. Judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:**

- NIST SP 800-53 Rev. 5, CA-7 Continuous Monitoring ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ca/ca-7/), read 2026-12-29): "Develop a system-level continuous monitoring strategy and implement continuous monitoring in accordance with the …", including "Ongoing monitoring of system and organization-defined metrics in accordance with the continuous monitoring strategy;". The frequency of each check is the organization's to set.
- Kubescape, the [operator installation page](https://kubescape.io/docs/install-operator/), read 2026-12-29: "The defaults of 500 MiB of memory and 500m CPU work well for clusters up to 1250 total resources when running Kubescape."; the install runs `kubescape`, `kubevuln`, `operator` and `storage` pods, the storage needing a 5Gi PersistentVolumeClaim.

**Options:**

- **A: the decision stands:** the CLI monthly and once per demo, with Kyverno, Trivy Operator and Falco monitoring continuously. What gets built: this ADR's text. Cost: about 0.25 hours, $0. Risk: a posture regression in framework scores or RBAC waits for the next monthly scan. Work later: none. Departure: none.
- **B: the Kubescape operator on `rl-onprem-cp03`.** What gets built: its chart pinned by digest, its namespace, network policies and Kyverno exceptions, a 5Gi volume, and reports routed to Policy Reporter or Slack (about 6–10 hours). Cost: the hours, $0, and about 0.5–1 GB of memory. Risk: its `kubevuln` component duplicates Trivy Operator's image scanning, and it takes most of `rl-onprem-cp03`'s remaining headroom before Phase 2. Work later: one more component to update. Departure: none from a standard; a change to step 7.2.

**Recommendation: A.** CA-7 leaves the frequency to the organization's strategy, and the continuous parts of that strategy (admission, image vulnerabilities, runtime) already run continuously; the operator would add continuous framework scores at the cost of most of the remaining memory on the main node, with one of its four components, `kubevuln`, duplicating Trivy Operator.

## Open items

- First on-premises cluster scan (Phase 1 step 7.2): record the baseline scores and any accepted findings.
- First EKS scan (Phase 3 step 2.5).

## References

- Aqua Security: ["aquasecurity/kube-bench"](https://github.com/aquasecurity/kube-bench), checked 2026-12-27
- CNCF: ["Kubescape"](https://www.cncf.io/projects/kubescape/), checked 2026-12-27
- Kubescape: ["Frameworks"](https://kubescape.io/docs/frameworks-and-controls/frameworks/), checked 2026-12-27
- Kubescape: ["Installing in your cluster"](https://kubescape.io/docs/install-operator/) (500 MiB and 500m CPU by default; a 5Gi volume for its storage), checked 2026-12-29
- NIST: ["CA-7: Continuous Monitoring"](https://csf.tools/reference/nist-sp-800-53/r5/ca/ca-7/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
- Kubescape: ["Scanning your environment"](https://kubescape.io/docs/scanning/), checked 2026-12-27
