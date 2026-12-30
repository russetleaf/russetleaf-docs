# ADR 3001: kube-bench on both sites, on Talos with Sidero Labs' skip list

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1 (kube-bench on the Talos cluster, in step 7.2, with Trivy Operator, Kubescape and the Talos hardening checks of [ADR 1031](../../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md)); Phase 3 adds kube-bench with the EKS profile on every demo.

> **Update (2026-12-29):** the second "When to revisit" trigger is met: CIS lists the CIS Kubernetes Benchmark 2.1.0 ([CIS Kubernetes Benchmarks](https://www.cisecurity.org/benchmark/kubernetes)), and kube-bench v0.17.0 ships `cis-1.11`, `cis-1.12` and `cis-2.0`, while Sidero Labs still maps "1.31 and later" to `cis-1.10`. Which benchmark kube-bench runs on Talos is a pending decision brief, decision 5 in the [Phase 1 step 7.2 spec](../../specs/phase-1/7.2-trivy-kubescape-hardening.md#decisions); until the operator answers it, the decision below is unchanged and `cis-1.10` stays as written.

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27):** two facts behind the Talos half of this decision have changed, and they touch its first "When to revisit" trigger. Sidero Labs now documents running kube-bench on Talos, as Jobs with `--benchmark cis-1.10` and a published `--skip` list for the checks that do not apply, so that "A clean run on Talos should produce" `[PASS]`, `[INFO]` for the skipped checks, `[WARN]` for manual ones and "`0 checks FAIL` in the summary" ([Talos: Talos Default Hardening and CIS Compliance](https://docs.siderolabs.com/talos/v1.14/security/talos-default-hardening-and-cis-compliance)); the noisy report described below is what a run without that list produces. CIS also publishes a **CIS Talos Linux Benchmark** (version 2.0.0), "secure configuration guidelines developed for Talos Linux" ([CIS Talos Linux Benchmarks](https://www.cisecurity.org/benchmark/talos_linux)); its page does not say whether it covers Kubernetes. Whether to run kube-bench on Talos as well is for the operator.

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27):** the first "When to revisit" trigger is met, and the decision has changed: the operator decided to run kube-bench on the Talos cluster too, in Phase 1 step 7.2, by Sidero Labs' documented method, and to keep Trivy Operator and the `talosctl` checks. The title, **Decision**, **Consequences** and **When to revisit** below are rewritten; the earlier decision, kube-bench on EKS only, is kept under **Alternatives considered**.

## Context

**kube-bench** checks a cluster against the **CIS Kubernetes Benchmark** by running on a node and inspecting configuration files, file permissions and process arguments (kubelet, API server, etcd) in the locations used by standard Linux distributions and kubeadm-style installs.

- **EKS (aws.russetleaf.dev):** AWS manages the control plane, and kube-bench has an **EKS profile** that checks the worker nodes (kubelet settings, file permissions) and some policy items; the control plane is AWS's responsibility under the shared-responsibility model.
- **Talos (russetleaf.dev):** Talos has no shell or SSH, an immutable read-only system, API-only management, and keeps its configuration in different locations. Run without changes, some of kube-bench's checks look for files and processes that do not exist there and fail, producing a noisy report that says little about Talos's real security. Talos is hardened by default (only Node and RBAC authorization, no anonymous kubelet access, webhook kubelet authorization, Pod Security `baseline`). Sidero Labs, Talos's maker, documents how to run kube-bench on Talos ([Talos Default Hardening and CIS Compliance](https://docs.siderolabs.com/talos/v1.14/security/talos-default-hardening-and-cis-compliance)): the benchmark for "1.31 and later" is `cis-1.10`; kube-bench "requires elevated host privileges", so it runs as a `batch/v1` Job with `hostPID: true` in a namespace labeled `pod-security.kubernetes.io/enforce=privileged`, the control-plane Job with the node selector `node-role.kubernetes.io/control-plane` and a toleration for its taint; and a `--skip` list removes the checks whose paths do not exist on Talos or that read the wrong configuration path: `1.1.1`–`1.1.8`, `1.1.11`–`1.1.19` and `1.2.5`–`1.2.8` on the control plane, and `4.1.1`, `4.1.5`, `4.1.6`, `4.1.9`, `4.1.10`, `4.2.1`, `4.2.2` and `4.2.3` on the nodes. Skipped checks print `[INFO]`, and a clean run shows "`0 checks FAIL`"; the page says the method was "validated against a live cluster running Kubernetes 1.35 with benchmark `cis-1.10`". All three on-premises nodes are control-plane nodes (`rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`), so both the control-plane checks and the node checks (section 4) apply to each.

Both sites run **Trivy Operator**, which produces **CIS compliance reports** continuously from inside the cluster and can publish them as Prometheus metrics.

## Decision

- **EKS:** run kube-bench with the EKS profile on **every demo**, as a step in the `demo-up` workflow (not a CronJob or an Argo CD Application, since the cluster only exists for a few hours):
    - **one Job per node pool** (the managed node group and Karpenter's general pool), using node selectors; each Job cleans itself up (`ttlSecondsAfterFinished`)
    - **JSON and text output**: the JSON lands in **Loki** automatically through Alloy (for a Grafana panel of pass/fail/warn counts per demo and node pool); both are kept as workflow artifacts
    - a summary committed to `docs/security/kube-bench-eks-<date>.md`, compared with an **accepted-findings file** (`docs/security/kube-bench-accepted.yaml`, each with a reason) so only new failures stand out
    - pass/fail/warn counts posted to `#rl-security`, flagging new failures
- **Talos:** run kube-bench by Sidero Labs' documented method, from Phase 1 step 7.2:
    - **when:** a **monthly CronJob**, and a run **after every Talos or Kubernetes upgrade**, started from the upgrade runbook ([`docs/runbooks/upgrade-talos-kubernetes.md`](../../runbooks/upgrade-talos-kubernetes.md)) once the last node is upgraded
    - **where:** the namespace `kube-bench`, labeled `pod-security.kubernetes.io/enforce=privileged` (with `warn` and `audit` the same), as Sidero Labs requires; the Jobs are short-lived (`ttlSecondsAfterFinished`), and the namespace's Kyverno exception, `kube-bench-host-access`, names exactly what the Job needs: the host PID namespace, and any other control the step 7.2 spec finds the image needs (such as running as root)
    - **how:** one CronJob per node, pinned with `nodeName` (`kube-bench-rl-onprem-cp01`, `kube-bench-rl-onprem-cp02` and `kube-bench-rl-onprem-cp03`), whose Job runs both of Sidero Labs' targets, `master` and `node`, with `--benchmark cis-1.10`, the published skip list for each target and JSON output; the image pinned by digest (Sidero Labs' example uses `:latest`), from a registry allowed by the step 6.1 policies
    - **results:** the JSON reaches **Loki** through Alloy; each run is compared with the **accepted-findings file**, `docs/security/kube-bench-accepted.yaml`, which has one section per site (`onprem` from Phase 1 step 7.2, `eks` from Phase 3 step 2.5), so both sites keep one file in one format; pass/fail/warn counts are posted to `#rl-security`, flagging new failures; a summary is committed to `docs/security/kube-bench-onprem-<date>.md` after the first run and whenever the results change
    - **kept alongside:** **Trivy Operator's CIS compliance report**, reviewed monthly, and the **`talosctl` checks** in `docs/talos-hardening.md` (API server authorization config, the kubelet configuration on each node, and an anonymous kubelet request that must return 401), which now cover only what kube-bench skips: the file and path checks of the skip list, mapped to Talos's own settings
- **Both sites:** Trivy Operator's **compliance metrics in Prometheus**, a **Grafana "Compliance" dashboard** covering both clusters, and an alert to `#rl-security` when the number of failing controls rises.

## Alternatives considered

- **No kube-bench on Talos, only the `talosctl` checks and Trivy Operator (this ADR's decision from 2026-11-01 to 2026-12-27):** chosen when kube-bench's default run on Talos reported many failures for files and processes Talos does not have, and custom path settings looked like configuration to maintain for little signal. Replaced once Sidero Labs documented the method and the skip list, which give a clean, comparable run without project-maintained configuration.
- **Trivy Operator only, on both sites:** continuous and consistent, but less detailed on node-level configuration than kube-bench on EKS.
- **Kubescape's CIS framework:** reads the cluster through the Kubernetes API only, so it cannot inspect node files; used instead for NSA-CISA, MITRE ATT&CK and RBAC ([ADR 1003](../../phase-1-russetleaf-dev/adr/1003-kubescape-cli-not-operator.md)).
- **OpenSCAP for operating-system compliance (CIS or DISA STIG content):** it scans a conventional Linux host's packages and configuration files and does not cover the CIS Kubernetes Benchmark, so it would add to, not replace, the tools above. On **Talos** it has nothing to run on: there is no shell, SSH or package manager, the system is read-only, no SCAP content exists for Talos, and most checks (packages, PAM, sshd) do not apply. On the **EKS nodes** it has the same problem as on Talos once they run Bottlerocket (decided 2026-12-29, Phase 3 step 0.2: no shell or package manager on the host); on Amazon Linux 2023, the fallback if step 1.4's spike fails, it could run, but the nodes are short-lived (Karpenter replaces them and the cluster is destroyed after each demo), so scanning the AMI before use would make more sense than scanning running nodes. Amazon Inspector's CIS scans are the AWS-native option if operating-system evidence is ever needed ([ADR 1019](../../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) lists Inspector as a later addition; confirm its support for EKS nodes first). OpenSCAP fits clusters on RHEL or Ubuntu nodes, such as kubeadm or OpenShift (through its Compliance Operator), or work that requires STIG or FedRAMP evidence; neither applies here.
- **kube-bench results pushed to Prometheus (Pushgateway):** a once-per-demo result fits poorly in Prometheus, and the EKS Prometheus is destroyed at every `demo-down`; Loki (whose bucket survives teardown) and the committed summary hold the results instead.

## Consequences

- Both sites are checked against the CIS Kubernetes Benchmark by the same tool, so their reports compare directly, with one accepted-findings file.
- Node-level evidence on premises is automatic: a monthly kube-bench report per node, and one after every upgrade, with the `talosctl` checks only for what the skip list removes.
- The on-premises cluster has one more privileged namespace, `kube-bench`, limited to a short-lived Job with the host PID namespace and covered by a named Kyverno exception.
- The skip list is Sidero Labs', so a Talos or kube-bench release can change it; the run after each upgrade shows a change as new failures or new skipped checks.
- Every demo produces a kube-bench report per node pool automatically, with new failures highlighted.
- One Grafana dashboard shows continuous CIS compliance trends for both clusters.

## When to revisit

- Sidero Labs changes the skip list or the method, or a Talos or Kubernetes upgrade makes checks fail that the skip list does not cover.
- CIS publishes a CIS Kubernetes Benchmark newer than `cis-1.10`, or kube-bench adds one for the cluster's Kubernetes version.
- The CIS Talos Linux Benchmark turns out to cover checks kube-bench does not ([improvement I1-54](../../phase-1-russetleaf-dev/improvements.md)).
- aws.russetleaf.dev moves to an always-on cluster: switch kube-bench to a scheduled CronJob with results also kept continuously.
- A compliance requirement demands the same tool on every cluster.

## Open items

- Phase 1 step 7.2: the `kube-bench` namespace, the per-node CronJobs, the accepted-findings file's `onprem` section and the first results; the run added to the upgrade runbook; confirm Trivy Operator's compliance metrics appear in Prometheus and the Compliance dashboard works.
- Phase 3 step 2.5: create the per-node-pool Job templates and the accepted-findings file's `eks` section; record the first results.

## References

- Aqua Security: ["CIS Kubernetes Benchmark support"](https://github.com/aquasecurity/kube-bench/blob/main/docs/platforms.md) (the `eks-1.x` benchmarks), checked 2026-12-27
- Aqua Security: ["ClusterComplianceReport"](https://aquasecurity.github.io/trivy-operator/latest/docs/crds/clustercompliance-report/) (Trivy Operator's CIS report), checked 2026-12-27
- Aqua Security: ["Running kube-bench"](https://github.com/aquasecurity/kube-bench/blob/main/docs/running.md) (`job-eks.yaml` for the node checks on EKS), checked 2026-12-27
- AWS: ["Center for Internet Security (CIS) scans for Amazon EC2 instance operating systems"](https://docs.aws.amazon.com/inspector/latest/user/scanning-cis.html), checked 2026-12-27
- CIS: ["CIS Talos Linux Benchmarks"](https://www.cisecurity.org/benchmark/talos_linux), checked 2026-12-27
- OpenSCAP: ["Getting Started"](https://www.open-scap.org/getting-started/) (scans a host against SCAP content), checked 2026-12-27
- Sidero Labs: ["Talos Default Hardening and CIS Compliance"](https://docs.siderolabs.com/talos/v1.14/security/talos-default-hardening-and-cis-compliance) (Talos's defaults, and kube-bench on Talos with its skip list), checked 2026-12-27
