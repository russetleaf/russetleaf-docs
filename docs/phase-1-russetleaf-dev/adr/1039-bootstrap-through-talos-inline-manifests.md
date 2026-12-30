# ADR 1039: Bootstrap Cilium and Argo CD through Talos inline manifests, then hand off to Argo CD

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** the on-premises Talos cluster's bootstrap (`russetleaf-infra/envs/onprem`, `russetleaf-gitops/platform/`)
- **Phase:** 1. Phase 3 bootstraps EKS differently ([ADR 3003](../../phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md)).

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** removing an inline manifest no longer leaves its resources in place through the next Kubernetes upgrade. Talos itself "never edits or deletes resources, even if they are modified or removed from the machine configuration" ([Talos: inline and extra manifests](https://docs.siderolabs.com/kubernetes-guides/advanced-guides/inlinemanifests)), but since Talos 1.13 `talosctl upgrade-k8s` prunes them: "If any services were deleted or disabled, the resources associated with them will be pruned", and "Pruning can be disabled by passing the `--manifests-no-prune` flag" ([Talos: Upgrading Kubernetes](https://docs.siderolabs.com/kubernetes-guides/advanced-guides/upgrading-kubernetes)). The hand-off below, followed by a plain `upgrade-k8s`, would therefore delete Cilium and Argo CD. The [step 3.1 spec](../../specs/phase-1/3.1-gitops-argocd.md) (decision 4) takes this into account with Talos's documented hand-over procedure; the decision to hand off to Argo CD is unchanged.

> **Update (2026-12-29, pending the operator):** Talos v1.15.0 was released on 2026-12-23, and this ADR's references cite the v1.14 documentation. Its release notes name no change to inline manifests, `KubeInlineManifestConfig` or the pruning by `talosctl upgrade-k8s`, but the **When to revisit** trigger "Talos changes how inline manifests are reconciled on upgrade" calls for a look at each release. Whether the trigger is met, and what check the upgrade to 1.15 needs, is a decision for the operator, in [Pending decisions](#pending-decisions-2026-12-29-talos-115) below; until it is answered, this ADR's decision stands unchanged.

> **Update ([decision log](../plan.md#decision-log), 2026-12-29), pending the operator:** improvement I1-107 hands the kubelet serving-certificate approver and metrics-server from Talos's inline manifests to Argo CD, by the same procedure step 3.1 used for Cilium and Argo CD: `russetleaf-gitops` #58 adds them as Applications in the `platform` project (sync waves -4 and -3), and `russetleaf-infra` #109 removes their rendering from `envs/onprem`, so `bootstrap_inline_manifests = true` no longer brings the approver back on a rebuild. Until Argo CD syncs the approver on a new cluster, kubelet serving certificate requests wait, and `kubectl logs` and `kubectl exec` fail. This departs from the Decision's "OpenTofu renders ... the kubelet serving-certificate approver", so both pull requests stay drafts until the operator answers the decision in the [step 3.1 spec](../../specs/phase-1/3.1-gitops-argocd.md#pending-decisions-2026-12-29-i1-107-and-i1-63); with option B there, the approver stays behind `bootstrap_inline_manifests` for a rebuild.

## Context

A new Talos cluster has no network plugin (Talos's default Flannel and kube-proxy are turned off for Cilium, [ADR 1027](1027-cilium-cni.md)), so nothing can run until Cilium is installed, including Argo CD, which is meant to manage everything afterwards. The plan installed Cilium with OpenTofu's Helm provider right after bootstrap, then Argo CD with Helm by hand, and only then handed both to GitOps. That is three tools and a manual step before the cluster is usable.

Talos images cannot contain Kubernetes applications: Image Factory only adds system extensions and kernel settings. But Talos's machine config can carry **inline manifests**, which Talos applies while it creates the cluster.

## Decision

- **OpenTofu renders** the Cilium chart, the Argo CD chart, a root **Application** pointing at `russetleaf-gitops/bootstrap/onprem`, and the kubelet serving-certificate approver ([ADR 1035](1035-platform-security.md)) into the machine config's inline manifests (**`KubeInlineManifestConfig`** documents since Talos 1.14; `cluster.inlineManifests` before), with pinned chart versions and the values Talos documents for Cilium.
- **Talos applies them during bootstrap**, so the cluster comes up with networking, GitOps and its root Application already running.
- **Hand-off:** Phase 1 step 3.1 adds `platform/cilium/` and `platform/argocd/` with the same versions and values, so Argo CD adopts both without changing them; then the Cilium and Argo CD inline manifests are **removed** from the machine config, so later `talosctl upgrade-k8s` runs never roll back versions Argo CD has upgraded. (Before relying on it, confirm in a local Talos-in-Docker cluster that removing an inline manifest leaves its resources in place.)
- **Fresh bootstraps after the hand-off:** a OpenTofu variable in `envs/onprem` (`bootstrap_inline_manifests`, default `false` once the hand-off is done) puts the inline manifests back for any new cluster: a rebuild, the yearly disaster drill or a local rehearsal. Without it, a rebuilt cluster would come up with no network plugin. After Argo CD has adopted Cilium and itself again, the variable is set back to `false`. (Joining a replacement node to the existing cluster does not need it.)
- The Cilium Application stays on **manual sync**, with the [Cilium rollback runbook](../../runbooks/rollback-cilium.md) ([ADR 1016](1016-rollback-strategy.md)).

## Alternatives considered

- **OpenTofu's Helm provider for Cilium, Helm by hand for Argo CD** (the earlier plan): works, but needs the Kubernetes API reachable from OpenTofu in the same run that creates the cluster, plus a manual install, before GitOps takes over.
- **Keeping Cilium and Argo CD as inline manifests permanently:** simplest, but then Talos and Argo CD both manage them, and Kubernetes upgrades through Talos would reset whatever Argo CD had upgraded.
- **A custom Talos image with the applications baked in:** not possible; Talos images carry system extensions only.
- **The Cilium CLI or a one-off Job:** documented by Talos too, but an extra manual or imperative step, with nothing left in Git.

## Consequences

- One `tofu apply` produces a cluster that is already running Argo CD and syncing from Git, including after a rebuild (with `bootstrap_inline_manifests = true`).
- A short, deliberate hand-off in step 3.1, with a check that nothing changes during it.
- The machine config temporarily holds large rendered manifests; they are removed after the hand-off.

## When to revisit

- Talos changes how inline manifests are reconciled on upgrade.
- A full rebuild (the disaster-recovery drill) should bootstrap the same way; if the hand-off step proves fragile there, keep Cilium as an inline manifest and let Talos own its upgrades instead.

## Open items

- Phase 1 step 2.2: render the inline manifests and bootstrap; step 3.1: the hand-off and its check.

## Pending decisions (2026-12-29): Talos 1.15

1. **Decision 1 of 1: whether Talos 1.15 meets the trigger on inline manifests.**

    **The problem.** Talos v1.15.0 (2026-12-23) is the first release since this ADR's hand-off was planned against Talos 1.13's pruning. Its release notes have no section on inline manifests or `upgrade-k8s`; the only manifest change is to extra manifests: "Credentials in the URLs of extra manifests (`KubeExternalManifestConfig`," … "are now redacted for `os:reader` clients and in the logs: the user info is replaced whole," ([Talos: Release v1.15.0](https://github.com/siderolabs/talos/releases/tag/v1.15.0)). The project uses inline manifests, not extra manifests from URLs. Silence in the notes is not proof that reconciliation is unchanged, and judging that a met trigger leaves the decision unchanged is the operator's.

    **The standard.** NIST SP 800-53 Rev. 5 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf)), CM-4 (page 101): "Analyze changes to the system to determine potential security and privacy impacts prior to change implementation." CM-2 b. (page 97): "Review and update the baseline configuration of the system: … 3. When system components are installed or upgraded." Sidero Labs, for the behavior this ADR depends on: "If any services were deleted or disabled, the resources associated with them will be pruned" ([Talos: Upgrading Kubernetes](https://docs.siderolabs.com/kubernetes-guides/advanced-guides/upgrading-kubernetes), quoted in the Update of 2026-12-27).

    **Options:**

    - **A: the trigger is not met; nothing more is done before the upgrade.** What gets built: a decision-log row and this ADR's Update closed. Cost: about 0.25 hours, $0. Risk: an undocumented change to reconciliation would be found only on the cluster, during the first `upgrade-k8s` on 1.15. Work later: none. Departure: none.
    - **B: the trigger is not met, and the hand-off is rehearsed on 1.15 before the cluster moves to it:** in a local Talos-in-Docker cluster (`rl-local`) on 1.15, the bootstrap with inline manifests, the hand-off of the [step 3.1 spec](../../specs/phase-1/3.1-gitops-argocd.md) (decision 4) and a `talosctl upgrade-k8s`, checking that Cilium and Argo CD stay in place. What gets built: the rehearsal and its record in the upgrade's pull request. Cost: about 2–3 hours, $0. Risk: none to production. Work later: the same rehearsal at each minor Talos release, in the upgrade runbook of step 7.8. Departure: none; it is the check this ADR's Decision already asks for before relying on the hand-off.

    **Recommendation: B.** CM-4 asks for the impact to be analyzed before the change, and release notes that say nothing are not an analysis; the rehearsal is the check the Decision already names, and CM-2 b. 3. ties it to the upgrade.

## References

- Sidero Labs: ["Deploy Cilium CNI"](https://docs.siderolabs.com/kubernetes-guides/cni/deploying-cilium) (the inline manifest and Cilium CLI methods), checked 2026-12-27
- Sidero Labs: ["Image Factory"](https://docs.siderolabs.com/talos/v1.14/learn-more/image-factory) (schematics carry system extensions, kernel arguments, META and overlays only), checked 2026-12-27
- Sidero Labs: ["inlineManifests and extraManifests"](https://docs.siderolabs.com/kubernetes-guides/advanced-guides/inlinemanifests) (additive only; `KubeInlineManifestConfig` from Talos 1.14), checked 2026-12-27
- Sidero Labs: ["KubeInlineManifestConfig"](https://docs.siderolabs.com/talos/v1.14/reference/configuration/kubernetes/kubeinlinemanifestconfig), checked 2026-12-27
- Sidero Labs: ["Release v1.13.0"](https://github.com/siderolabs/talos/releases/tag/v1.13.0) (bootstrap manifests applied with inventory-backed server-side apply), checked 2026-12-27
- Sidero Labs: ["Upgrading Kubernetes"](https://docs.siderolabs.com/kubernetes-guides/advanced-guides/upgrading-kubernetes) (pruning and `--manifests-no-prune`), checked 2026-12-27
