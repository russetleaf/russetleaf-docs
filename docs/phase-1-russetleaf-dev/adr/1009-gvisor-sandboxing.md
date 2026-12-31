# ADR 1009: seccomp everywhere; gVisor for CI runners (and WordPress if performance allows); Kata not used

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** seccomp on both sites; gVisor on the on-premises cluster only
- **Phase:** 1. Later: Phase 2 runs the evaluation jobs on the sandboxed runners; Phase 3 does not use gVisor on EKS.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** Amazon EKS now offers a managed sandboxed runtime: **isolated pods**, each run in its own Nitro Sandbox, "a lightweight virtual machine (a Firecracker microVM)", chosen per pod with `runtimeClassName: isolated-sandbox`, on clusters that run Kubernetes 1.36 or later and on supported instance types ([AWS: "Sandboxing on Amazon EKS with isolated and confidential pods"](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing.html)). This meets the **When to revisit** trigger "AWS offering a managed sandboxed runtime for EKS", and replaces "EKS offers neither as a managed option" and "historically bare-metal instances only" below. The decision stands until it is reviewed: the runners still run only on premises, and AWS lists limits that apply here, with no GPU passthrough and no `hostNetwork` ([AWS: "Considerations"](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-limitations.html)), and alternate CNI plugins such as Cilium "are not validated for isolated and confidential pods that run in Nitro Sandboxes at launch" ([AWS: "Alternate CNI plugins for Amazon EKS clusters"](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html)).

> **Update (Phase 1 [step 7.1 spec](../../specs/phase-1/7.1-falco.md), 2026-12-28):** Falco no longer has a gVisor event source: its changelog for v0.43.0 reads "chore(userspace): deprecate legacy eBPF probe, gVisor engine and gRPC", and for v0.44.0 "chore!: drop gVisor engine support" ([Falco changelog](https://github.com/falcosecurity/falco/blob/master/CHANGELOG.md)); the last release with it is v0.43.1. The Decision's, Consequences' and Open items' "gVisor event source" can no longer be built on a supported Falco. How the sandboxed pods are watched instead is pending as decision 1 of the step 7.1 spec.

> **Update (Phase 3 [decision log](../../phase-3-aws-russetleaf-dev/plan.md#decision-log), 2026-12-29):** the review that the 2026-12-27 Update called for is done ([Phase 3 step 1.4 spec](../../specs/phase-3/1.4-eks-cluster.md#decisions), decision 2: **C**). Isolated pods are not used for WordPress on EKS. Instead, WordPress runs on a dedicated, tainted Karpenter node pool (NodePool `web`, nodes tagged `rl-use1-web`), with a node affinity and a toleration in the WordPress AWS overlay, so its pods share a kernel only with other WordPress pods and the node agents: host pinning by sensitivity, as NIST SP 800-190 §4.3.4 describes it: "Orchestrators should be configured to isolate deployments to specific sets of hosts by sensitivity levels." and "This can be accomplished through the use of host 'pinning' within the orchestrator" ([NIST SP 800-190](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-190.pdf)). Isolated pods were not chosen for three reasons. They need a custom Nitro Sandbox AMI, whose kernel support is "Built in to Amazon Linux 2023 on kernel 6.18.51 or later" ([AWS: the Nitro Sandbox AMI build steps](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-ami-create-update.html)), beside the Bottlerocket nodes of the Phase 3 step 0.2 spec's decision 5. Cilium is "not validated for isolated and confidential pods that run in Nitro Sandboxes at launch" ([AWS: "Alternate CNI plugins for Amazon EKS clusters"](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html)). And the supported instance types are larger than the demo's nodes. The node pool leaves one risk: a kernel escape from WordPress still reaches its own node and that node's credentials, though no platform pod. The decision is made with Phase 3 step 2.3 (the pool) and step 3.1 (the overlay). The rewording of the **When to revisit** trigger for EKS below, to the two events under which isolated pods become the better choice, is the agent's wording and is pending the operator as decision 12 of the [Phase 3 step 1.4 spec](../../specs/phase-3/1.4-eks-cluster.md#decisions); decision 2's answer, C, does not depend on it.

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "More memory on the on-premises nodes, or a need for VM-level isolation: reconsider Kata" is met for memory: `rl-onprem-cp03` has 16 GB ([ADR 1020](1020-three-node-ha-onprem-cluster.md)). Whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands.

## Context

Containers on a node share its Linux kernel, so a kernel exploit from inside one container could compromise the whole node. The design already limits what containers can do (Pod Security `baseline`, non-root, read-only root filesystem, dropped capabilities, CiliumNetworkPolicies, Falco), but did not require a **seccomp** profile and had no **sandboxed runtime**.

Two workloads run code that is not fully trusted:

- the **ARC self-hosted CI runners**, which run code from pull requests
- **WordPress**, internet-facing PHP whose plugins are its most common attack route

Constraints: on-premises nodes have 8 GB of RAM; Talos offers official system extensions for **gVisor** and **Kata Containers**; EKS offers neither as a managed option.

## Decision

- **Require seccomp `RuntimeDefault`** for every workload on both sites (Kyverno), with narrow exceptions only for third-party components that need a different profile.
- **gVisor on the on-premises cluster:** add Talos's gVisor system extension to all nodes (three since [ADR 1020](1020-three-node-ha-onprem-cluster.md)) and a `gvisor` RuntimeClass.
    - **ARC runners:** run under gVisor, **enforced** by a Kyverno rule in their namespace.
    - **WordPress:** **trial** under gVisor with a before-and-after load test; keep it only if response times stay acceptable (record the numbers here).
    - Falco's **gVisor event source** turned on, so detection still covers sandboxed pods.
- **EKS:** no gVisor (custom AMIs are not worth it for a demo cluster, and the runners only run on premises); seccomp `RuntimeDefault` still applies.
- **Kata Containers:** not used.

## Alternatives considered

- **Kata Containers:** a lightweight VM per pod, the strongest isolation. Each pod's VM needs its own memory, which 8 GB nodes cannot spare, and on AWS it needs hardware virtualization inside the instance (historically bare-metal instances only). **AWS Fargate** also uses microVMs, but does not support DaemonSets (Cilium, Falco, Alloy) or GPUs.
- **gVisor everywhere:** slows system-call-heavy workloads and is not compatible with node agents that need host access; little benefit for trusted project code.
- **gVisor on EKS via a custom AMI or node user data:** possible, but adds AMI maintenance for a cluster that only exists during demos.
- **seccomp only:** a strong, free baseline, but does not isolate pull-request code from the host kernel.

## Consequences

- Every container runs with the default seccomp filter at no cost.
- Code from pull requests runs in a user-space kernel sandbox, separated from `rl-onprem-cp02`'s host kernel.
- gVisor adds some CPU overhead and a little memory per sandboxed pod, and some programs that rely on unusual system calls may not work under it (test before enforcing).
- Falco needs its gVisor event source configured to keep visibility inside sandboxed pods.
- The two sites differ: gVisor is on-premises only, documented here.

## When to revisit

- WordPress under gVisor proves too slow: run it with seccomp only, and record the load-test results.
- More memory on the on-premises nodes, or a need for VM-level isolation: reconsider Kata.
- AWS validating an alternate CNI plugin, such as Cilium, for pods in Nitro Sandboxes, or Bottlerocket gaining Nitro Sandbox support (from AWS or Bottlerocket): reconsider isolated pods for WordPress on EKS, in place of its dedicated node pool (Update of 2026-12-29). This wording is the agent's and is pending the operator as decision 12 of the [Phase 3 step 1.4 spec](../../specs/phase-3/1.4-eks-cluster.md#decisions), whose option B keeps the ADR's original trigger, "AWS offering a managed sandboxed runtime for EKS, or running untrusted code on EKS: reconsider gVisor there." Running untrusted code on EKS: reconsider a sandboxed runtime there.

## Pending revisit (2026-12-29)

**Decision 1 of 1: does gVisor, not Kata, stand for the sandboxed workloads now that a node has 16 GB?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** Kata Containers was rejected because each pod's virtual machine needs its own memory, which 8 GB nodes could not spare. `rl-onprem-cp03` now has 16 GB, so the memory part of the trigger is met; the other part, "a need for VM-level isolation", is not: no requirement names it. The workloads that run untrusted code, the ARC runners, run on `rl-onprem-cp02`, which keeps 8 GB and becomes the model's node in Phase 2; `rl-onprem-cp03`'s 16 GB are budgeted at about 11–14 GB for the main workloads. Judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:**

- NIST SP 800-53 Rev. 5, SC-39 Process Isolation ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-39/), read 2026-12-29): "Maintain a separate execution domain for each executing system process." Both gVisor's user-space kernel and Kata's virtual machines give a sandboxed pod an execution domain apart from the host kernel; the control does not choose between them.
- No vendor guidance read in this session ranks gVisor against Kata for CI runners; the comparison rests on this ADR's own Alternatives.

**Options:**

- **A: the decision stands:** gVisor for the runners (and WordPress if its load test allows), Kata not used; the trigger recorded as met for memory on a node that runs neither sandboxed workload. What gets built: this ADR's text. Cost: about 0.25 hours, $0. Risk: unchanged; a gVisor escape reaches the host kernel, which a virtual machine boundary would make harder. Work later: none. Departure: none.
- **B: Kata Containers for the runners,** moved to `rl-onprem-cp03` for its memory. What gets built: Talos's `kata-containers` extension (extra tier) on that node, a RuntimeClass, the runners' scheduling and Kyverno rule changed, and step 6.5 redone (about 8–12 hours). Cost: the hours, $0, and a virtual machine's memory per runner pod on the node that carries the main workloads. Risk: untrusted pull-request code moves onto the node with the MariaDB primary and Argo CD, which the design keeps apart on purpose; nested virtualization and Secure Boot interplay to test. Work later: one more runtime to update. Departure: from the design's node roles and step 6.5's spec.

**Recommendation: A.** SC-39's separate execution domain is met by gVisor, the memory gained is on the node that should not run untrusted code, and no requirement for VM-level isolation exists; B would trade the design's separation of untrusted code from the main workloads for a stronger sandbox.

## Open items

- Phase 1 step 6.5: load-test WordPress with and without gVisor; record response times and the decision.
- Phase 1 step 6.5: confirm the ARC runner jobs (evaluation, staging tests) all work under gVisor.
- Phase 1 step 7.1: confirm Falco's gVisor event source detects a shell in a sandboxed pod.

## References

- AWS: ["Alternate CNI plugins for Amazon EKS clusters"](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html), checked 2026-12-27
- AWS: [the Nitro Sandbox AMI build steps](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-ami-create-update.html) (kernel support "Built in to Amazon Linux 2023 on kernel 6.18.51 or later."), checked 2026-12-29
- AWS: ["Considerations"](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-limitations.html) (Nitro Sandboxes on EKS: "GPU and other device passthrough are not supported at launch"; pods with `hostNetwork: true` "fail to start"), checked 2026-12-27
- AWS: ["Sandboxing on Amazon EKS with isolated and confidential pods"](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing.html), checked 2026-12-27
- AWS: ["Simplify compute management with AWS Fargate"](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html) ("Daemonsets aren’t supported on Fargate"; "GPUs aren’t currently available on Fargate"), checked 2026-12-27
- gVisor: ["Configuring Falco with gVisor"](https://gvisor.dev/docs/tutorials/falco/), checked 2026-12-27
- gVisor: ["What is gVisor?"](https://gvisor.dev/docs/) ("may provide poor performance for system call heavy workloads"; "gVisor does not presently implement every system call"), checked 2026-12-27
- NIST: ["SC-39: Process Isolation"](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-39/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
- NIST: [SP 800-190, "Application Container Security Guide"](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-190.pdf) (§4.3.4, host pinning by sensitivity), checked 2026-12-29
- Kubernetes: ["Restrict a Container's Syscalls with seccomp"](https://kubernetes.io/docs/tutorials/security/seccomp/), checked 2026-12-27
- Sidero Labs: ["siderolabs/extensions: Talos Linux System Extensions"](https://github.com/siderolabs/extensions) (`gvisor`, core tier, and `kata-containers`, extra tier), checked 2026-12-27
