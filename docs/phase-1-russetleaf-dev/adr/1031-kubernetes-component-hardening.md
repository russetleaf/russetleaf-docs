# ADR 1031: Kubernetes component hardening

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** both clusters (the EKS-specific parts are tracked in [ADR 3004](../../phase-3-aws-russetleaf-dev/adr/3004-eks-component-hardening.md))
- **Phase:** 1. EKS: [ADR 3004](../../phase-3-aws-russetleaf-dev/adr/3004-eks-component-hardening.md) (Phase 3).

> **Update ([ADR 3004](../../phase-3-aws-russetleaf-dev/adr/3004-eks-component-hardening.md), 2026-11-02):** the project is now built in three phases ([ADR 1037](1037-project-phases.md)). This ADR is Phase 1's: the Talos cluster and the controls shared by both clusters. The **EKS-specific controls** (envelope encryption with a customer-managed key, API endpoint access, kube-bench on the nodes, the checks in the AWS security review) are recorded in [ADR 3004](../../phase-3-aws-russetleaf-dev/adr/3004-eks-component-hardening.md) (Phase 3). The EKS entries in the table below are kept for comparison.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** two rows of the table below differ from what was built or planned since:
>
> - **kube-apiserver:** port 6443 also admits the **pod subnet**, besides the server subnet and WireGuard clients, so that pods reach the API server through the host firewall ([step 2.2 spec](../../specs/phase-1/2.2-talos-cluster.md), decision 5).
> - **etcd:** snapshots are stored in the KMS-encrypted backup bucket and its Backup-account copy, **and also as an `age`-encrypted copy in Cloudflare R2** ([plan](../plan.md), step 2.5), not "only" in the bucket. The backup key's policy as built ([step 2.3 spec](../../specs/phase-1/2.3-aws-and-cloudflare-resources.md), decision 11) lets the backup user write but not read, the restore and staging users read and decrypt every object in the bucket, and the account's administrators, the operator's `admin` and `break-glass` sessions among them, manage the key but not decrypt with it as the policy is written (managing it includes `kms:PutKeyPolicy`, and they can create access keys for the restore and staging users, so they can still reach the snapshots: decision 6 in the [step 2.5 spec](../../specs/phase-1/2.5-disaster-recovery-copies.md#decisions), [project review](../../reviews/project-review-2026-12-27.md) finding `7a`), so "readable only by the backup role and break-glass access" does not describe it; who may read etcd snapshots is decided in step 2.5's spec.

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "Talos or EKS defaults change" is met by Talos 1.15.0 (released 2026-12-23; the cluster runs v1.14): "Secure Boot images no longer have `lockdown=confidentiality` enabled by default", and "Talos now defaults kubelet `imageGCHighThresholdPercent` to 75 and `imageGCLowThresholdPercent` to 65" ([Talos v1.15.0 release notes](https://github.com/siderolabs/talos/releases/tag/v1.15.0), read 2026-12-29). The image garbage-collection thresholds are not a control in the table below, so step 7.2's checks only record the new values after the upgrade. Which kernel lockdown mode the nodes keep is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands.

## Context

A review of the design against the Kubernetes components (API server, controller-manager, scheduler, kubelet, container runtime, kube-proxy, etcd, Pod Security Admission and Standards, network and storage) found strong coverage for the network, runtime, admission and kubelet layers, but gaps in: per-namespace **Pod Security Admission**; the full **`restricted`** Pod Security Standard for application namespaces; **encryption at rest** (Secrets in etcd, the on-premises disks, etcd snapshots); **verification** of the control-plane components' settings; **service-account tokens** mounted in every pod; and access to the Talos and Kubernetes API ports on the main network.

On the on-premises cluster, Talos manages the control-plane components and their settings; on EKS, AWS manages the control plane (shared responsibility), and the project controls the nodes, add-ons and workloads.

## Decision

| Component | Controls | How it is checked |
|---|---|---|
| **kube-apiserver** | Node and RBAC authorization only; audit logging with alert rules; NodeRestriction and PodSecurity admission plugins; **Secrets encrypted at rest** (Talos's built-in encryption on premises; EKS **envelope encryption** with a **customer-managed KMS key**); API reachable only from the server subnet and WireGuard clients, on the virtual IP (on-premises) or from the site's public address (EKS); a **Talos host firewall** limiting ports 6443 and 50000 to the server subnet and WireGuard clients | `talosctl` reads of the API server arguments and authorization config; an EKS `describe-cluster` check of encryption and endpoint access; a firewall test from outside the allowed range |
| **kube-controller-manager** | Profiling off; listening only locally (secure port); per-controller service-account credentials; kubelet server-certificate rotation | `talosctl` read of its arguments; kube-bench on EKS nodes; AWS-managed control plane on EKS |
| **kube-scheduler** | Profiling off; listening only locally | `talosctl` read of its arguments |
| **kubelet** | Anonymous access off; webhook authorization; **read-only port (10255) off**; certificate rotation; **`seccompDefault: true`** (RuntimeDefault for every pod even if it does not ask); system and kubelet reservations | `talosctl` read of `kubelet.yaml`; anonymous request to 10250 returns 401; connection to 10255 refused; kube-bench on EKS |
| **Container runtime** | containerd on immutable Talos (or the EKS AMI); no access to the containerd socket (host paths blocked by Pod Security and Kyverno); seccomp RuntimeDefault; gVisor for CI runners; signed, attested images pinned by digest | Kyverno policy tests; Falco rules |
| **kube-proxy** | Replaced by Cilium on Talos; AWS-managed on EKS | `cilium status` (kube-proxy replacement) on premises |
| **etcd** | Mutual TLS between members and clients (Talos default); three members; Secrets encrypted at rest; **snapshots stored only in the KMS-encrypted backup bucket** (and its Object Lock copy), readable only by the backup role and break-glass access; health alerts | `talosctl etcd members` and status; bucket policy review; Security Hub and Prowler bucket checks |
| **Pod Security Admission** | Per-namespace labels on **both clusters** (EKS does not enforce by default): **`restricted`** for application namespaces (WordPress, summarizer, gateway, model server, staging, tenants), **`baseline`** for most platform services, **`privileged`** only for node agents (Cilium, Falco, Alloy, the storage provisioner); `warn` and `audit` set to `restricted` everywhere | A pod violating `restricted` is rejected in an application namespace; namespace labels checked by a Kyverno rule |
| **Pod Security Standards** | Kyverno's **`restricted`** policy set for application namespaces (non-root, no privilege escalation, all capabilities dropped, seccomp, read-only root filesystem) and `baseline` elsewhere, alongside PSA (two independent enforcement points) | Kyverno CLI tests in CI; Policy Reporter |
| **Service accounts** | **Token mounting off by default** (`automountServiceAccountToken: false`, Kyverno mutate rule), enabled only for workloads that call the Kubernetes API (operators, Argo CD, KEDA, External Secrets); least-privilege RBAC for those | Kubescape RBAC review; a test pod has no token mounted |
| **Container network** | Cilium default-deny CiliumNetworkPolicies, DNS-name egress, layer-7 rules, WireGuard, Hubble ([ADR 1027](1027-cilium-cni.md)) | Connectivity and policy tests; Hubble drop alerts |
| **Storage** | **Talos disk encryption** for the system-state and data partitions on every node, **sealed to the TPM** (TPM 2.0 required); host paths only for the storage provisioner; EBS, RDS and S3 encrypted on AWS; S3 TLS-only; Object Lock backups | `talosctl get volumestatus` (or equivalent) shows encrypted partitions; Security Hub checks on AWS |

## Alternatives considered

- **Relying on Talos and EKS defaults without verification:** the defaults are good, but unverified claims do not hold up in an audit or review; the checks make them evidence.
- **Kyverno only (no PSA labels):** one enforcement point; adding PSA gives a second, built-in one at almost no cost.
- **PSA only (no Kyverno restricted set):** the built-in controller cannot produce reports or CI tests, and cannot express project-specific rules.
- **Disk encryption with a static key or node ID instead of the TPM:** works on hardware without a TPM, but the key is less protected; TPM sealing is preferred where available.

## Consequences

- Every component has explicit controls and a repeatable check, recorded in the Talos hardening document and the security review.
- Workloads that need API access must opt in to a token, and anything new must meet `restricted` in application namespaces.
- Disk encryption depends on each node's TPM; replacing a node's TPM or motherboard needs the documented recovery procedure.

## When to revisit

- A node lacks TPM 2.0: use Talos's static-key option and record the weaker protection.
- Talos or EKS defaults change (re-run the checks after upgrades).

## Pending revisit (2026-12-29)

**Decision 1 of 1: which kernel lockdown mode the Secure Boot nodes run after the upgrade to Talos 1.15** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** The nodes boot Talos's Secure Boot images ([ADR 1067](1067-talos-secure-boot-keys.md)). From Talos 1.15.0, those images no longer set `lockdown=confidentiality` by default and run in integrity mode instead, and Image Factory can still add the argument to the kernel command line. The cluster's eBPF users are Cilium, Falco and step 7.7's seccomp profile recorder, whose spec already plans a read-only check of `/sys/kernel/security/lockdown` because confidentiality mode may stop it. The mode the nodes run today on v1.14 is not yet recorded. [ADR 1067](1067-talos-secure-boot-keys.md)'s pending brief on the same mode (pull request #751) asks the same question from the Secure Boot side: one answer settles both, and is recorded in each ADR. A kernel setting that is a security control, and any departure from the most restrictive setting, is the operator's to decide.

**The standard:**

- NIST SP 800-53 Rev. 5, CM-6 Configuration Settings ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-6/), read 2026-12-29): "a. Establish and document configuration settings for components employed within the system that reflect the most restrictive mode consistent with operational requirements using [Assignment: organization-defined common secure configurations];" and "c. Identify, document, and approve any deviations from established configuration settings".
- Linux, [kernel_lockdown(7)](https://man7.org/linux/man-pages/man7/kernel_lockdown.7.html), read 2026-12-29: the feature protects against "unauthorized modification of the kernel image" and prevents "access to security and cryptographic data located in kernel memory"; among what it restricts are "/dev/mem", "/dev/kmem", "/dev/kcore", "BPF" and "kprobes".
- Sidero Labs, [Talos v1.15.0 release notes](https://github.com/siderolabs/talos/releases/tag/v1.15.0), read 2026-12-29: "Secure Boot images no longer have `lockdown=confidentiality` enabled by default." and "This change was made to improve compatibility with eBPF tooling under default schematic."

**Options:**

- **A: take Talos 1.15's default,** recorded as a controlled deviation from CM-6's "most restrictive mode": the requirement is the eBPF agents that confidentiality mode can stop (Cilium's data path and Hubble, Falco, step 7.7's recorder), used only for them, limited by integrity mode itself (which still protects the running kernel from modification), Secure Boot, the signed and immutable Talos image, and no shell or SSH on the nodes. What gets built: step 7.2's checks read and record the mode after the upgrade; the hardening document and the statement of applicability record the deviation. Cost: about 1 hour, $0. Risk: a root process on a node could read kernel memory that confidentiality mode would hide. Work later: none. Departure: from the most restrictive mode of CM-6 item a, recorded under item c.
- **B: keep `lockdown=confidentiality`,** added as a kernel argument to the Image Factory schematic. What gets built: the schematic's kernel arguments, a new installer image, and tests that Cilium, Hubble, Falco and step 7.7's recorder still work (about 3–5 hours, the upgrade hand-off included). Cost: the hours, $0. Risk: the vendor changed the default because eBPF tooling breaks under it; if an agent fails, the cluster loses networking visibility, runtime detection or profile recording until the argument is removed. Work later: the argument carried through every upgrade. Departure: none from CM-6; from the vendor's default.

**Recommendation: A.** CM-6 asks for the most restrictive mode *consistent with operational requirements*, and the cluster's networking and detection depend on eBPF, the reason Sidero Labs gives for the change; A records the deviation as CM-6 c asks, with the controls that limit it, while B risks the very agents that watch the nodes.

## Open items

- Phase 1 step 2.2: disk encryption, host firewall, `seccompDefault`, PSA defaults.
- Phase 1 step 6.1: PSA namespace labels, Kyverno `restricted` set, service-account token default.
- Phase 1 step 7.2: the verification checks, recorded in `docs/talos-hardening.md`.
- EKS: see [ADR 3004](../../phase-3-aws-russetleaf-dev/adr/3004-eks-component-hardening.md).

## References

- AWS: ["Default envelope encryption for all Kubernetes API Data"](https://docs.aws.amazon.com/eks/latest/userguide/envelope-encryption.html) (the optional customer managed key), checked 2026-12-27
- Kubernetes: ["Configure Service Accounts for Pods"](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) (`automountServiceAccountToken: false`), checked 2026-12-27
- Kubernetes: ["Pod Security Admission"](https://kubernetes.io/docs/concepts/security/pod-security-admission/) (the `enforce`, `audit` and `warn` namespace labels), checked 2026-12-27
- Kubernetes: ["Pod Security Standards"](https://kubernetes.io/docs/concepts/security/pod-security-standards/) (the `restricted` profile), checked 2026-12-27
- Kubernetes: ["Restrict a Container's Syscalls with seccomp"](https://kubernetes.io/docs/tutorials/security/seccomp/) (`seccompDefault`), checked 2026-12-27
- Linux: ["kernel_lockdown(7)"](https://man7.org/linux/man-pages/man7/kernel_lockdown.7.html), checked 2026-12-29
- NIST: ["CM-6: Configuration Settings"](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-6/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
- Sidero Labs: ["Release v1.15.0"](https://github.com/siderolabs/talos/releases/tag/v1.15.0) (the lockdown and image garbage-collection defaults), checked 2026-12-29
- Sidero Labs: ["Deploy Cilium CNI"](https://docs.siderolabs.com/kubernetes-guides/cni/deploying-cilium) (without kube-proxy), checked 2026-12-27
- Sidero Labs: ["Disk Encryption"](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/storage-and-disk-management/disk-encryption) (keys derived from the TPM), checked 2026-12-27
- Sidero Labs: ["Ingress Firewall"](https://docs.siderolabs.com/talos/v1.14/networking/ingress-firewall), checked 2026-12-27
- Sidero Labs: ["Talos Default Hardening and CIS Compliance"](https://docs.siderolabs.com/talos/v1.14/security/talos-default-hardening-and-cis-compliance) (the defaults the checks verify), checked 2026-12-27
