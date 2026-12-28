# ADR 1015: Process allow-listing with Falco; containerd's default AppArmor profile on Talos; Tetragon and custom seccomp as optional extras

- **Status:** Accepted; updated by [ADR 1020](1020-three-node-ha-onprem-cluster.md) and by the operator's decision of 2026-12-27 ([decision log](../plan.md#decision-log))
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1 (WordPress's allow-list; the default AppArmor profile on Talos in step 6.1). Later: Phase 2 adds the summarizer, gateway and llama.cpp lists; Phase 3 tries Tetragon enforcement on EKS.

> **Update ([ADR 1020](1020-three-node-ha-onprem-cluster.md), 2026-11-01):** With the three-node on-premises cluster's extra memory, **Tetragon enforcement is realistic on premises** after its EKS trial.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** Talos no longer lacks AppArmor entirely. Since Talos 1.8, "Talos Linux can now apply the default AppArmor profiles to all workloads started via containerd, if the machine is installed with the AppArmor LSM enforced via the extraKernelArgs" (`security=apparmor`) ([Talos 1.8.0 release notes](https://github.com/siderolabs/talos/releases/tag/v1.8.0)), and Talos's SELinux page says "SELinux also needs to be disabled if you are enabling AppArmor, because both security modules cannot be enabled at the same time" ([Talos: SELinux](https://docs.siderolabs.com/talos/v1.14/security/selinux)). SELinux on Talos is still "in an experimental state", in permissive mode by default. The Context's "Talos does not ship AppArmor" and the alternative's "not available on Talos" are therefore out of date: the default AppArmor profile for containerd workloads is available on Talos at the cost of SELinux, though custom per-workload profiles are not documented. Whether this changes the decision is for the operator.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** **The decision changed.** The operator decided to turn on containerd's default AppArmor profile on the Talos nodes (kernel arguments `security=apparmor -selinux selinux=0` in the Image Factory schematic), delivered in Phase 1 [step 6.1](../plan.md#step-61-kyverno), before go-live; Falco stays the process allow-list, and custom AppArmor profiles and custom SELinux policies are still not used. The reasons: it adds the mandatory access control layer that Docker and containerd apply by default on most Linux distributions, at no runtime cost, while SELinux on Talos is experimental and permissive by default, so turning it off enforces nothing less; step 6.1 is the place because no other step before go-live upgrades the nodes. Talos's v1.14 documentation has no AppArmor page, so the feature rests on the 1.8.0 release notes and the SELinux page, and the rollout starts on one node. The sections below are rewritten to match.

> **Update (Phase 1 [step 7.1 spec](../../specs/phase-1/7.1-falco.md), 2026-12-28):** The WordPress list as first written would alert on every restart: the base image's `docker-entrypoint.sh` runs `basename`, `id` and, depending on the volume, `stat`, `find`, `tar` and `chown`, and `apache2-foreground` runs `rm`, `dirname`, `readlink` and `mkdir` before it starts Apache ([docker-entrypoint.sh](https://raw.githubusercontent.com/docker-library/wordpress/master/latest/php8.5/apache/docker-entrypoint.sh), [apache2-foreground](https://raw.githubusercontent.com/docker-library/php/master/8.5/trixie/apache/apache2-foreground)). The list therefore also allows the programs those two scripts start, only when their parent process is one of the scripts; anything else, including the same programs started any other way, still alerts. Step 5.1's `apache_exporter` sidecar gets its own list. The intent of the decision is unchanged.

## Context

Process allow-listing means only expected programs may run in a container, so an attacker who gets code execution cannot run shells, download tools or miners. On Linux it is usually built from mandatory access control profiles (**AppArmor** or **SELinux**), **seccomp** system-call filters, or runtime tools that watch or block process execution.

The project already has: seccomp `RuntimeDefault` required by Kyverno ([ADR 1009](1009-gvisor-sandboxing.md)), a read-only root filesystem and non-root user for its own workloads, gVisor for CI runners, Falco runtime detection (including shells in pods and writes to WordPress code), and Cilium on both clusters.

Platform constraints:

- **Talos** can apply containerd's default AppArmor profile to every workload since 1.8: "Talos Linux can now apply the default AppArmor profiles to all workloads started via containerd, if the machine is installed with the AppArmor LSM enforced via the extraKernelArgs" ([Talos 1.8.0 release notes](https://github.com/siderolabs/talos/releases/tag/v1.8.0)). It cannot run alongside SELinux: "SELinux also needs to be disabled if you are enabling AppArmor, because both security modules cannot be enabled at the same time", which takes `-selinux selinux=0` in the Image Factory schematic's `customization.extraKernelArgs`; SELinux on Talos is experimental and permissive by default ([Talos: SELinux](https://docs.siderolabs.com/talos/v1.14/security/selinux)). Talos's v1.14 documentation has no AppArmor page and does not document custom profiles.
- **Secure Boot:** the nodes boot a signed unified kernel image (UKI), and "When SecureBoot is enabled, the UKI image ignores any kernel command line arguments passed to it, but rather uses the kernel command line arguments embedded into the UKI image itself"; "If kernel command line arguments need to be changed, the UKI image needs to be rebuilt with the new kernel command line arguments", and the nodes are then upgraded "using the new installer image" ([Talos: SecureBoot](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/bare-metal-platforms/secureboot)). The kernel arguments therefore go in the schematic, and turning them on is a rolling upgrade of the nodes.
- **EKS** nodes run Amazon Linux 2023, which does not use AppArmor and typically runs SELinux in permissive mode; the control plane is AWS-managed.

## Decision

- **Keep seccomp `RuntimeDefault`** everywhere (already enforced).
- **Add Falco process allow-list rules** per workload: WordPress (`apache2`, `php`, plus **`bash` only as the container's first process running the image's entrypoint scripts**, `docker-entrypoint.sh` and `apache2-foreground`, and the programs those scripts start, only as their children; any other shell alerts), the summarizer (`python`), the LiteLLM gateway (`python`), llama.cpp (`llama-server`); any other process alerts `#rl-security`. The lists live in Git and are tested.
- **Keep the images lean:** no download tools or package managers in final images where practical (the official WordPress image's startup script still needs its shell), checked by container-structure-test.
- **Turn on containerd's default AppArmor profile on Talos:** the kernel arguments `security=apparmor -selinux selinux=0` in the Image Factory schematic (`talos_image_factory_schematic` in `russetleaf-infra`), rolled out in Phase 1 [step 6.1](../plan.md#step-61-kyverno) by `talosctl upgrade` to the schematic's Secure Boot installer image, one node at a time and starting with one node that is checked before the others. Every container that does not ask for another profile then runs under containerd's `cri-containerd.apparmor.d` profile in enforce mode, and Pod Security `baseline` (Kubernetes admission and Kyverno, step 6.1) refuses overrides other than `RuntimeDefault` and `Localhost` outside the exceptions.
- **No custom AppArmor profiles and no custom SELinux policies;** SELinux is turned off on Talos, since the two cannot run together.
- **EKS unchanged:** the Amazon Linux 2023 nodes do not use AppArmor, and keep their SELinux default.
- **Optional extras:**
    - **Tetragon** enforcement (kill unlisted processes), tried on EKS during a demo first, and on premises only if memory allows.
    - **Custom seccomp profiles** recorded with the **Security Profiles Operator** for WordPress and the summarizer.

## Alternatives considered

- **Keep AppArmor off (the decision before 2026-12-27):** no rolling upgrade and SELinux stays on in permissive mode, but the mandatory access control layer most container platforms apply by default stays absent, for no gain, since permissive SELinux enforces nothing.
- **Turn on the default AppArmor profile after go-live** (as an improvement, Phase 1 step 9.3): the same change later, but nothing guarantees it is done, and go-live would ship without it.
- **Custom per-workload AppArmor profiles:** tighter than the default profile, but not documented on Talos, which gives no way to load a profile; not available on the EKS nodes used here.
- **Custom SELinux policies instead of AppArmor:** large effort, Talos's SELinux support is experimental and permissive by default, and AL2023's default is permissive mode; little gain over seccomp, Falco, the default AppArmor profile and the read-only, non-root containers.
- **KubeArmor:** enforcement through AppArmor, SELinux or BPF-LSM; depends on kernel features not guaranteed on Talos, and duplicates Tetragon, which fits the existing Cilium stack.
- **Tetragon enforcement everywhere now:** blocks rather than detects, but costs memory on `rl-onprem-cp01` and can break workloads if an allow-list is wrong; better proven on EKS first.
- **Detection only through the existing "shell in pod" rule:** catches shells but not other unexpected programs (for example, `curl`, a miner).

## Consequences

- Any unexpected program in a project workload is reported within seconds, on both sites, at no extra memory cost.
- Detection, not prevention: a short-lived malicious process may run before the alert is acted on (Tetragon would close that gap).
- Allow-lists must be updated when images legitimately add a program; the release pull request does this, and the tests catch omissions.
- On Talos, every container runs under containerd's default AppArmor profile, which denies writes to sensitive parts of `/proc` and `/sys`, mounts and similar actions, as a second layer beside seccomp, at no runtime cost.
- Turning it on is a rolling upgrade of the three nodes in step 6.1 (an etcd snapshot first, one node at a time, `talosctl rollback` if a node fails), and every later schematic change keeps the kernel arguments.
- SELinux is off on Talos; in its default permissive mode it enforced nothing, so no enforcement is lost.
- The feature rests on Talos's 1.8.0 release notes and its SELinux page, not on a page of its own, so a later Talos release could change it without much notice; step 6.1's test checks the profile on a running pod, and each Talos upgrade repeats that check.
- Privileged agents that need to run without the profile (Cilium, Alloy and Falco, if their charts ask for `Unconfined`) need a Pod Security exception, recorded in step 6.1's spec.
- Custom AppArmor profiles and custom SELinux policies stay out of scope, with the reasons recorded.

## When to revisit

- Tetragon proves stable on EKS: consider enforcement for WordPress on premises too.
- Talos documents custom AppArmor profiles, or its SELinux support leaves the experimental state; or the EKS nodes move to Bottlerocket (which enforces SELinux).
- A Talos release changes or removes the workload AppArmor profile.
- A compliance requirement mandates mandatory access control profiles.

## Open items

- Phase 1 step 6.1: the schematic's kernel arguments, the rolling upgrade, and the check of the profile on a running pod.
- Phase 1 step 7.1: write and test the allow-list rules.
- Phase 1 step 7.7 (optional): Security Profiles Operator recordings for WordPress (Phase 2 adds the summarizer).
- Phase 3 step 4.4 (optional): Tetragon enforcement trial during a demo; record memory use and any false blocks.

## References

- AWS: ["Setting SELinux modes for AL2023"](https://docs.aws.amazon.com/linux/al2023/ug/selinux-modes.html) (enabled, in permissive mode, by default), checked 2026-12-27
- Bottlerocket: ["Security Features"](https://github.com/bottlerocket-os/bottlerocket/blob/develop/SECURITY_FEATURES.md) (SELinux in enforcing mode), checked 2026-12-27
- Falco: ["Basic Elements of Falco Rules"](https://falco.org/docs/concepts/rules/basic-elements/) (lists and macros of process names), checked 2026-12-27
- KubeArmor: ["KubeArmor"](https://docs.kubearmor.io/kubearmor) (enforcement through AppArmor, SELinux or BPF-LSM), checked 2026-12-27
- Kubernetes: ["Pod Security Standards"](https://kubernetes.io/docs/concepts/security/pod-security-standards/) (the `baseline` AppArmor control), checked 2026-12-27
- Kubernetes: ["The Kubernetes Security Profiles Operator"](https://github.com/kubernetes-sigs/security-profiles-operator) (recording seccomp profiles), checked 2026-12-27
- Sidero Labs: ["Release v1.8.0"](https://github.com/siderolabs/talos/releases/tag/v1.8.0) (the workload AppArmor profile), checked 2026-12-27
- Sidero Labs: ["SecureBoot"](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/bare-metal-platforms/secureboot) (kernel arguments embedded in the UKI), checked 2026-12-27
- Sidero Labs: ["SELinux"](https://docs.siderolabs.com/talos/v1.14/security/selinux), checked 2026-12-27
- Tetragon: ["Enforcement"](https://tetragon.io/docs/concepts/enforcement/) (`SIGKILL` and return-value override), checked 2026-12-27
