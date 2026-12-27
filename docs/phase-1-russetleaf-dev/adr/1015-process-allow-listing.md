# ADR 1015: Process allow-listing with Falco; AppArmor and SELinux not used; Tetragon and custom seccomp as optional extras

- **Status:** Accepted; updated by [ADR 1020](1020-three-node-ha-onprem-cluster.md)
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1 (WordPress's allow-list). Later: Phase 2 adds the summarizer, gateway and llama.cpp lists; Phase 3 tries Tetragon enforcement on EKS.

> **Update ([ADR 1020](1020-three-node-ha-onprem-cluster.md)):** With the three-node on-premises cluster's extra memory, **Tetragon enforcement is realistic on premises** after its EKS trial.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** Talos no longer lacks AppArmor entirely. Since Talos 1.8, "Talos Linux can now apply the default AppArmor profiles to all workloads started via containerd, if the machine is installed with the AppArmor LSM enforced via the extraKernelArgs" (`security=apparmor`) ([Talos 1.8.0 release notes](https://github.com/siderolabs/talos/releases/tag/v1.8.0)), and Talos's SELinux page says "SELinux also needs to be disabled if you are enabling AppArmor, because both security modules cannot be enabled at the same time" ([Talos: SELinux](https://docs.siderolabs.com/talos/v1.14/security/selinux)). SELinux on Talos is still "in an experimental state", in permissive mode by default. The Context's "Talos does not ship AppArmor" and the alternative's "not available on Talos" are therefore out of date: the default AppArmor profile for containerd workloads is available on Talos at the cost of SELinux, though custom per-workload profiles are not documented. Whether this changes the decision is for the operator.

## Context

Process allow-listing means only expected programs may run in a container, so an attacker who gets code execution cannot run shells, download tools or miners. On Linux it is usually built from mandatory access control profiles (**AppArmor** or **SELinux**), **seccomp** system-call filters, or runtime tools that watch or block process execution.

The project already has: seccomp `RuntimeDefault` required by Kyverno ([ADR 1009](1009-gvisor-sandboxing.md)), a read-only root filesystem and non-root user for its own workloads, gVisor for CI runners, Falco runtime detection (including shells in pods and writes to WordPress code), and Cilium on both clusters.

Platform constraints:

- **Talos** does not ship AppArmor, and its SELinux support is limited.
- **EKS** nodes run Amazon Linux 2023, which does not use AppArmor and typically runs SELinux in permissive mode; the control plane is AWS-managed.

## Decision

- **Keep seccomp `RuntimeDefault`** everywhere (already enforced).
- **Add Falco process allow-list rules** per workload: WordPress (`apache2`, `php`, plus **`bash` only as the container's first process running the image's entrypoint scripts**, `docker-entrypoint.sh` and `apache2-foreground`; any other shell alerts), the summarizer (`python`), the LiteLLM gateway (`python`), llama.cpp (`llama-server`); any other process alerts `#rl-security`. The lists live in Git and are tested.
- **Keep the images lean:** no download tools or package managers in final images where practical (the official WordPress image's startup script still needs its shell), checked by container-structure-test.
- **Do not use AppArmor or custom SELinux policies.**
- **Optional extras:**
    - **Tetragon** enforcement (kill unlisted processes), tried on EKS during a demo first, and on premises only if memory allows.
    - **Custom seccomp profiles** recorded with the **Security Profiles Operator** for WordPress and the summarizer.

## Alternatives considered

- **AppArmor profiles:** not available on Talos or the EKS nodes used here.
- **Custom SELinux policies:** large effort, limited Talos support, and AL2023's default permissive mode; little gain over seccomp, Falco and the read-only, non-root containers.
- **KubeArmor:** enforcement through AppArmor, SELinux or BPF-LSM; depends on kernel features not guaranteed on Talos, and duplicates Tetragon, which fits the existing Cilium stack.
- **Tetragon enforcement everywhere now:** blocks rather than detects, but costs memory on `rl-onprem-cp01` and can break workloads if an allow-list is wrong; better proven on EKS first.
- **Detection only through the existing "shell in pod" rule:** catches shells but not other unexpected programs (for example, `curl`, a miner).

## Consequences

- Any unexpected program in a project workload is reported within seconds, on both sites, at no extra memory cost.
- Detection, not prevention: a short-lived malicious process may run before the alert is acted on (Tetragon would close that gap).
- Allow-lists must be updated when images legitimately add a program; the release pull request does this, and the tests catch omissions.
- AppArmor and SELinux are explicitly out of scope, with the reasons recorded.

## When to revisit

- Tetragon proves stable on EKS: consider enforcement for WordPress on premises too.
- Talos adds AppArmor or full SELinux support, or the EKS nodes move to Bottlerocket (which enforces SELinux).
- A compliance requirement mandates mandatory access control profiles.

## Open items

- Phase 1 step 7.1: write and test the allow-list rules.
- Phase 1 step 7.7 (optional): Security Profiles Operator recordings for WordPress (Phase 2 adds the summarizer).
- Phase 3 step 4.4 (optional): Tetragon enforcement trial during a demo; record memory use and any false blocks.

## References

- AWS: ["Setting SELinux modes for AL2023"](https://docs.aws.amazon.com/linux/al2023/ug/selinux-modes.html) (enabled, in permissive mode, by default), checked 2026-12-27
- Bottlerocket: ["Security Features"](https://github.com/bottlerocket-os/bottlerocket/blob/develop/SECURITY_FEATURES.md) (SELinux in enforcing mode), checked 2026-12-27
- Falco: ["Basic Elements of Falco Rules"](https://falco.org/docs/concepts/rules/basic-elements/) (lists and macros of process names), checked 2026-12-27
- KubeArmor: ["KubeArmor"](https://docs.kubearmor.io/kubearmor) (enforcement through AppArmor, SELinux or BPF-LSM), checked 2026-12-27
- Kubernetes: ["The Kubernetes Security Profiles Operator"](https://github.com/kubernetes-sigs/security-profiles-operator) (recording seccomp profiles), checked 2026-12-27
- Sidero Labs: ["Release v1.8.0"](https://github.com/siderolabs/talos/releases/tag/v1.8.0) (the workload AppArmor profile), checked 2026-12-27
- Sidero Labs: ["SELinux"](https://docs.siderolabs.com/talos/v1.14/security/selinux), checked 2026-12-27
- Tetragon: ["Enforcement"](https://tetragon.io/docs/concepts/enforcement/) (`SIGKILL` and return-value override), checked 2026-12-27
