# ADR 1016: Rollback strategy: Git revert by default, automatic canary rollback, back up before schema changes

- **Status:** Accepted; updated by [ADR 1046](1046-incident-response-and-runbook-index.md)
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1. Later: Phase 2 adds model-routing rollback and re-summarizing; Phase 3 adds the demo-stack and edge rollbacks.

> **Update (step 3.1, 2026-12-15):** Argo CD uses Helm only to render charts and keeps no Helm release, so `helm rollback` does not apply to Cilium or Argo CD. The recovery path from the workstation is `kubectl rollout undo` of their workloads, then a revert in Git synced once Argo CD works ([Cilium rollback runbook](../../runbooks/rollback-cilium.md)).

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** CoreDNS joins Cilium on manual sync with a workstation recovery path, for the same reason this ADR gives for Cilium: a broken component that Argo CD itself depends on "can prevent the fix from being deployed". With CoreDNS broken, Argo CD's repo server cannot resolve GitHub to fetch the revert, and Argo CD states that "Rollback cannot be performed against an application with automated sync enabled" ([Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)). Its runbook is the [CoreDNS rollback runbook](../../runbooks/rollback-coredns.md), planned in the [runbook index](../../runbooks.md) until its first rehearsal.

> **Update ([ADR 1046](1046-incident-response-and-runbook-index.md), 2026-11-03):** when the Git path is unavailable (GitHub down, Argo CD broken) or too slow to contain an attack, a **SEV1** may change the cluster directly through the `emergency-change.md` runbook: auto-sync off for the affected apps, every command recorded in the incident thread, and a pull request that records or reverts the change within 24 hours.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** Kubernetes has offered compatibility versions since v1.32: control-plane components take an `--emulated-version` flag that "allows the component to emulate the behavior (APIs, features, ...) of an earlier version of Kubernetes" ([Kubernetes](https://kubernetes.io/docs/concepts/cluster-administration/compatibility-version/)), and Google describes this as "Kubernetes control-plane minor-version rollback" from Kubernetes 1.33 ([Google Cloud](https://cloud.google.com/blog/products/containers-kubernetes/kubernetes-gets-minor-version-rollback)). Talos's upgrade guides do not describe this path, so the decision below stands: a Talos cluster goes back a Kubernetes minor version by restoring the pre-upgrade etcd snapshot.

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "A third node (or more memory) makes blue/green deployments affordable" is met: `rl-onprem-cp03` exists, with 16 GB ([ADR 1020](1020-three-node-ha-onprem-cluster.md)). Whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands.

## Context

Rollback mechanisms existed in pieces (Argo Rollouts canaries, Git reverts, `talosctl rollback`, database backups and snapshots, staging gates), but there was no single strategy. Several cases were not covered:

- **Database schema changes:** WordPress core upgrades change the database structure on first run, so rolling back the image afterwards can break the site.
- **Argo CD auto-sync:** a manual `argocd app rollback` is immediately overwritten by auto-sync.
- **Components that rollback depends on:** a broken Cilium (networking) or Kyverno (admission) can prevent the fix from being deployed.
- **OpenTofu:** a revert can still destroy or replace stateful resources.
- **AI summaries:** reverting a prompt or model leaves bad summaries already saved.
- **Secrets:** a bad rotation needs a quick path back.
- No decision rules, and no practice.

## Decision

- **Rules:** roll back first and investigate after (user-facing errors not clearing within 5 minutes); fix forward only when rollback is riskier or the fix is trivial and ships within 15 minutes; record every rollback.
- **Default mechanism: Git revert**, synced by Argo CD (applications, platform, configuration, model routing, OpenTofu).
- **Automatic rollback** for application releases through **Argo Rollouts** canary analysis.
- **Schema changes:** CI labels releases that change WordPress's database version; the promotion workflow takes an **on-demand backup** (a manual RDS snapshot on AWS) before such a release can be merged; recovery is restore-and-roll-back or fix forward, decided within 15 minutes.
- **High-risk components:** Cilium on manual sync with a workstation recovery path (`kubectl rollout undo`, then a revert in Git); Kyverno's webhooks exclude `kube-system`, `kyverno` and `argocd`, with an emergency webhook-removal procedure; Argo CD recoverable from the workstation the same way.
- **OpenTofu:** `prevent_destroy` on stateful resources; reverts go through a reviewed saved plan, stopping on any destructive change to stateful resources.
- **Talos:** `talosctl rollback`; Kubernetes minor downgrades are not supported, so restore from the pre-upgrade etcd snapshot.
- **EKS demo stack:** rebuild with previous versions; RDS point-in-time restore for data mistakes.
- **Secrets:** fall back to Secrets Manager's `AWSPREVIOUS` version.
- **AI summaries:** a re-summarize job re-queues posts summarized by a bad prompt or model version.
- **Drills:** monthly in staging, quarterly locally for Talos, Cilium and Kyverno, and once on EKS, with timings recorded.

## Alternatives considered

- **`argocd app rollback` as the default:** quick, but conflicts with auto-sync and leaves Git out of step with the cluster.
- **Always fixing forward:** avoids schema-rollback problems, but keeps users on a broken site while the fix is written and tested.
- **Blue/green deployments for every release:** cleaner cut-overs, but doubles the running workload; `rl-onprem-cp01` cannot afford it, and canaries achieve most of the benefit.
- **Database migration tooling with down-migrations:** WordPress core does not provide reversible migrations, so backups are the practical safety net.

## Consequences

- Rollback is mostly a Git revert, so it is fast, reviewable and leaves Git as the record of what runs.
- Schema-changing releases take a few extra minutes (the backup) before promotion.
- Cilium upgrades need a manual sync and a little more care.
- `prevent_destroy` means deleting a protected resource on purpose requires a deliberate two-step change.
- Runbooks and drills need maintaining; drills also catch broken backups and recovery paths early.

## When to revisit

- A third node (or more memory) makes blue/green deployments affordable.
- aws.russetleaf.dev becomes always-on: add blue/green or regional failover to its rollback options.
- WordPress or a plugin adopts reversible migrations.

## Pending revisit (2026-12-29)

**Decision 1 of 1: do canary releases stay the default now that blue/green could fit?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** This ADR rejected blue/green deployments because they double the running workload, which the original `rl-onprem-cp01` could not carry. With the third node, `rl-onprem-cp03` (16 GB), the trigger "A third node (or more memory) makes blue/green deployments affordable" is met: a second full set of WordPress pods for the length of a release (the design budgets the MariaDB primary and a WordPress replica together at about 1.3 GB) would likely fit. Argo Rollouts supports both strategies, and the plan's steps 6.2 and 5.7 are built on canaries with automatic analysis. Judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:**

- NIST SP 800-53 Rev. 5, CP-10 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/cp/cp-10/), read 2026-12-29): "Provide for the recovery and reconstitution of the system to a known state within [Assignment: organization-defined time period consistent with recovery time and recovery point objectives] after a disruption, compromise, or failure."
- Argo Rollouts, [BlueGreen Deployment Strategy](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/), read 2026-12-29: "A Blue Green Deployment allows users to reduce the amount of time multiple versions are running at the same time." Its [Analysis & Progressive Delivery](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/) page (this ADR's References) applies analysis to both strategies.

**Options:**

- **A: canaries stay the default;** blue/green not adopted, and the trigger recorded as met with the decision unchanged. What gets built: this ADR's text. Cost: about 0.25 hours, $0. Risk: unchanged; a bad release reaches a share of the traffic before analysis rolls it back. Work later: none. Departure: none.
- **B: blue/green for WordPress,** with pre-promotion analysis on the preview Service and an instant switch back. What gets built: step 6.2's Rollout changed to the `blueGreen` strategy with its preview Service and analysis, and its runbook and drills changed (about 4–6 hours). Cost: the hours, $0, and a second set of WordPress pods during each release. Risk: all traffic moves at once, so a fault the preview analysis misses reaches every user until the switch back; the schema-change backup of this ADR is still needed, since both versions share one database. Work later: none. Departure: from this ADR and step 6.2's spec.

**Recommendation: A.** CP-10 is met either way, since both strategies return to the earlier version within minutes; the canary's gradual exposure with automatic analysis limits how many users see a bad release, which blue/green's all-at-once switch does not, and the shared database means neither strategy removes the backup before a schema change.

## Open items

- Phase 1 step 5.7: the `schema-change` label and the pre-promotion backup.
- Phase 1 step 6.1: Kyverno webhook exclusions and the emergency procedure, tested.
- Phase 1 step 3.1: Cilium on manual sync, and the recovery path from the workstation tested locally.
- Phase 2 step 2.4: the re-summarize job.
- Phase 1 step 7.8: the first set of rollback drills, with timings.

## References

- Argo CD: ["Automated Sync Policy"](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) ("Rollback cannot be performed against an application with automated sync enabled."), checked 2026-12-27
- Argo CD: ["Helm"](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/) ("The lifecycle of the application is handled by Argo CD instead of Helm."), checked 2026-12-27
- Argo Rollouts: ["Analysis & Progressive Delivery"](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/), checked 2026-12-27
- Argo Rollouts: ["BlueGreen Deployment Strategy"](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/), checked 2026-12-29
- AWS: ["What's in a Secrets Manager secret?"](https://docs.aws.amazon.com/secretsmanager/latest/userguide/whats-in-a-secret.html) (the `AWSPREVIOUS` staging label), checked 2026-12-27
- Google Cloud: ["Upgrading Kubernetes versions just got safer with minor version rollback"](https://cloud.google.com/blog/products/containers-kubernetes/kubernetes-gets-minor-version-rollback), checked 2026-12-27
- Kubernetes: ["Compatibility Version For Kubernetes Control Plane Components"](https://kubernetes.io/docs/concepts/cluster-administration/compatibility-version/), checked 2026-12-27
- NIST: ["CP-10: System Recovery and Reconstitution"](https://csf.tools/reference/nist-sp-800-53/r5/cp/cp-10/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
- OpenTofu: ["Resource Behavior"](https://opentofu.org/docs/language/resources/behavior/) (`prevent_destroy`), checked 2026-12-27
- Sidero Labs: ["Upgrading Talos Linux"](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/lifecycle-management/upgrading-talos) ("Talos may be manually rolled back via API (or `talosctl rollback`), which will update the boot reference and reboot."), checked 2026-12-29
