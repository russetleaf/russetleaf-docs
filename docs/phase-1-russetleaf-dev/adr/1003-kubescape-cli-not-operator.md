# ADR 1003: Kubescape as an on-demand CLI scan, not an in-cluster operator

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1. Later: Phase 3 scans EKS once per demo.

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

## Open items

- First on-premises cluster scan (Phase 1 step 7.2): record the baseline scores and any accepted findings.
- First EKS scan (Phase 3 step 2.5).

## References

- Aqua Security: ["aquasecurity/kube-bench"](https://github.com/aquasecurity/kube-bench), checked 2026-12-27
- CNCF: ["Kubescape"](https://www.cncf.io/projects/kubescape/), checked 2026-12-27
- Kubescape: ["Frameworks"](https://kubescape.io/docs/frameworks-and-controls/frameworks/), checked 2026-12-27
- Kubescape: ["Installing in your cluster"](https://kubescape.io/docs/install-operator/), checked 2026-12-27
- Kubescape: ["Scanning your environment"](https://kubescape.io/docs/scanning/), checked 2026-12-27
