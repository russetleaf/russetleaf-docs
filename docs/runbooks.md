# Runbooks

Every runbook in the project, in one place: what each one is for, the build step that writes it, and how it is rehearsed. Runbooks are step-by-step procedures for when something is wrong. The reasons behind them are in the [architecture decision records](overview.md#architecture-decision-records), and this index is defined in [ADR 1046](phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md).

> [!IMPORTANT]
> In an incident, start with **`incident-response.md`**: set the severity, open the incident thread in `#rl-critical`, and follow the runbook listed below for the situation. For anything security-related, preserve evidence before deleting or rebuilding anything.

## How runbooks are kept

- **Where they live:** with the code they operate, mostly in `russetleaf-gitops/docs/runbooks/` ([ADR 1038](phase-1-russetleaf-dev/adr/1038-documentation-repo-and-site.md)). That folder's `README.md` points back to this page, which is the only list.
- **Format:** every runbook follows `docs/runbooks/TEMPLATE.md` in `russetleaf-gitops`: Summary, Symptoms, Impact, Checks, Likely causes, Fixes, Escalation and Related ([Phase 1 step 4.4](phase-1-russetleaf-dev/plan.md#step-44-monitoring)).
- **Status:** **Planned** runbooks appear as plain paths. The step that writes a runbook turns its path into a link, sets its status to **Written**, and records the date of its first rehearsal; later drills update that date.
- **Alert runbooks** are named after their alert (`docs/runbooks/<alert>.md`) and linked from the alert's `runbook_url`. They are listed [by group](#alert-runbooks) rather than one by one.
- **Exercises:** each runbook's **Rehearsed** cadence comes from the [exercise program](exercises.md), which holds the calendar of every drill and tabletop, the procedure for running one, and the rule that every **Written** runbook is exercised at least once a year.
- **Review:** quarterly, check this page against the runbooks folders, and check that every alert has a runbook ([Ongoing operations](phase-1-russetleaf-dev/plan.md#ongoing-operations-after-the-build)).

All paths below are in `russetleaf-gitops` unless stated otherwise.

## Start here

| Runbook | Use it when | Sites | Written in | Rehearsed | Status |
|---|---|---|---|---|---|
| [`docs/runbooks/incident-response.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/incident-response.md) | Anything is wrong: sets the severity (SEV1–3), the incident thread, the order of work and the hand-offs | Both | [Phase 1 step 4.4](phase-1-russetleaf-dev/plan.md#step-44-monitoring) | Tabletop twice a year | Written; first rehearsed 2026-12-18, a tabletop ([after-action report](postmortems/2026-12-18-exercise-incident-tabletop.md)) |
| `docs/runbooks/emergency-change.md` | A SEV1 needs a cluster change and GitHub or Argo CD is down, or too slow to contain an attack | Both | [Phase 1 step 7.14](phase-1-russetleaf-dev/plan.md#step-714-incident-runbooks-and-tabletop-drills) | In staging, step 7.14; tabletop yearly | Planned; draft in [`russetleaf-gitops` pull request 69](https://github.com/russetleaf/russetleaf-gitops/pull/69) |

## Security incidents

| Runbook | Use it when | Sites | Written in | Rehearsed | Status |
|---|---|---|---|---|---|
| [`docs/runbooks/break-glass-kit-compromise.md`](runbooks/break-glass-kit-compromise.md) (in this repo) | The break-glass kit may be exposed, or the safe is stolen: secure Bitwarden and every account in order, remove the stolen YubiKey, replace the GPG key and make a new kit | Both | [Phase 1 step 0.1](phase-1-russetleaf-dev/plan.md#step-01-accounts-tools-and-budget-alert) | Tabletop twice a year, with the 6-monthly kit check; not yet rehearsed | Written |
| `docs/runbooks/compromised-container.md` | A container is suspected compromised: freeze, contain, capture memory and files, export logs | Both | [Phase 1 step 7.13](phase-1-russetleaf-dev/plan.md#step-713-compromised-container-runbook-and-forensics-drill); EKS section in [Phase 3 step 5.1c](phase-3-aws-russetleaf-dev/plan.md#step-51c-forensic-hold-and-forensics-drill-on-eks) | Drill in staging, then yearly; once on EKS | Planned; drafted on `russetleaf-gitops` branch `prep-7.13-compromised-container` (2026-12-28), corrected after the first passes of the verifier and the reviewer, not yet checked by the verifier again, not rehearsed |
| `docs/runbooks/wordpress-compromise.md` | A rogue admin account, injected content or defacement: a compromise in the database (and the object cache), not the container | Both | [Phase 1 step 7.14](phase-1-russetleaf-dev/plan.md#step-714-incident-runbooks-and-tabletop-drills) | In staging, step 7.14 | Planned; draft in [`russetleaf-gitops` pull request 69](https://github.com/russetleaf/russetleaf-gitops/pull/69) |
| `docs/runbooks/emergency-vulnerability.md` | A vulnerability is being exploited and no fix exists yet: a WAF rule to block it, remove the plugin, maintenance mode | Both | [Phase 1 step 7.14](phase-1-russetleaf-dev/plan.md#step-714-incident-runbooks-and-tabletop-drills); AWS WAF steps in [Phase 3 step 4.1](phase-3-aws-russetleaf-dev/plan.md#step-41-security-review) | In staging, step 7.14; once on EKS | Planned |
| [`docs/runbooks/credential-leak.md`](runbooks/credential-leak.md) (in this repo) | A credential (token, key, kubeconfig) may have leaked: the credential inventory, then revoke, replace and check for use | Both | [Phase 1 step 4.2](phase-1-russetleaf-dev/plan.md#step-42-secrets-and-internal-certificates); LiteLLM keys added in [Phase 2 step 2.2](phase-2-ai-mlops/plan.md#step-22-litellm-gateway) | One credential revoked and replaced yearly | Written; first rehearsed 2026-12-26 (the External Secrets key revoked and replaced, step 4.2) |
| `docs/runbooks/supply-chain-compromise.md` | A CI workflow, runner, dependency or the signing identity may be compromised | Both | [Phase 1 step 7.14](phase-1-russetleaf-dev/plan.md#step-714-incident-runbooks-and-tabletop-drills) | Tabletop, step 7.14 | Planned; draft in [`russetleaf-gitops` pull request 69](https://github.com/russetleaf/russetleaf-gitops/pull/69) |
| `docs/runbooks/cluster-compromise.md` | The on-premises cluster itself is compromised (cluster-admin, or root on a node): preserve, rebuild from zero with new Talos secrets, restore data from before the compromise | On-premises | [Phase 1 step 7.14](phase-1-russetleaf-dev/plan.md#step-714-incident-runbooks-and-tabletop-drills) | Tabletop, step 7.14 | Planned; draft in [`russetleaf-gitops` pull request 69](https://github.com/russetleaf/russetleaf-gitops/pull/69) |
| `docs/runbooks/under-attack.md` | A bot flood or DDoS: Cloudflare's "I'm Under Attack" level, tighter rate limits, CrowdSec, AWS WAF | Both | [Phase 1 step 7.14](phase-1-russetleaf-dev/plan.md#step-714-incident-runbooks-and-tabletop-drills); AWS WAF steps in [Phase 3 step 4.1](phase-3-aws-russetleaf-dev/plan.md#step-41-security-review) | In staging, step 7.14 | Planned |
| `docs/runbooks/personal-data-breach.md` | Personal data may have been exposed: assess, contain, record, notify within 72 hours if required | Both | [Phase 1 step 5.12](phase-1-russetleaf-dev/plan.md#step-512-compliance-scope-and-privacy-gdpr-basics) | Tabletop with the incident tabletops | Planned |

## Access

| Runbook | Use it when | Sites | Written in | Rehearsed | Status |
|---|---|---|---|---|---|
| [`docs/runbooks/lost-access.md`](runbooks/lost-access.md) (in this repo) | Sign-in fails (Dex, Google or Cloudflare Access down): using break-glass, and what to rotate afterwards | On-premises | [Phase 1 step 4.7](phase-1-russetleaf-dev/plan.md#step-47-cluster-access-oidc-sign-in-roles-and-sso) | Step 4.7, then with the break-glass kit check every 6 months | Written (drafted 2026-12-28, not yet checked by the verifier); not yet rehearsed, first in step 4.7's acceptance tests |
| `docs/runbooks/wordpress-admin-access.md` | No one can sign in to WordPress's admin area: recover access with a one-off `wp-cli` Job, without passwords | Both | [Phase 1 step 5.8](phase-1-russetleaf-dev/plan.md#step-58-google-sign-in-for-admins) | Step 5.8 | Planned; draft in [russetleaf-gitops #80](https://github.com/russetleaf/russetleaf-gitops/pull/80) |
| `docs/runbooks/wordpress-oidc-client-rotation.md` | The client secret of the Google OAuth client `rl-onprem-wordpress` is due for its yearly replacement or may have leaked: add a new one, sync it, test it, then delete the old one | On-premises | [Phase 1 step 5.8](phase-1-russetleaf-dev/plan.md#step-58-google-sign-in-for-admins) | On staging, step 5.8, then with each yearly rotation | Planned; draft in [russetleaf-gitops #80](https://github.com/russetleaf/russetleaf-gitops/pull/80) |
| `docs/runbooks/rotate-cluster-ca.md` | The Talos or Kubernetes CAs, the service-account key or the internal CA must be replaced (including after a break-glass credential leaks) | On-premises | [Phase 1 step 7.2](phase-1-russetleaf-dev/plan.md#step-72-trivy-operator-kubescape-scan-and-talos-hardening-notes) | Locally, then once on the real cluster | Planned |

## Recovery and maintenance

| Runbook | Use it when | Sites | Written in | Rehearsed | Status |
|---|---|---|---|---|---|
| `docs/runbooks/etcd-recovery.md` | etcd has lost quorum (two control-plane nodes down for good): recover from a snapshot | On-premises | [Phase 1 step 7.10](phase-1-russetleaf-dev/plan.md#step-710-first-full-disaster-drill) | Talos-in-Docker, step 7.10, then yearly | Planned |
| `docs/runbooks/replace-node.md` | A node must be repaired, reset or replaced, and rejoined to the cluster | On-premises | [Phase 1 step 7.11](phase-1-russetleaf-dev/plan.md#step-711-node-failure-drills) | Step 7.11 | Planned |
| `docs/runbooks/cold-start.md` | All three nodes lost power, or are being shut down for planned power work | On-premises | [Phase 1 step 7.11](phase-1-russetleaf-dev/plan.md#step-711-node-failure-drills) | Full power cut, step 7.11, then yearly | Planned |
| `docs/runbooks/restore-deleted-resources.md` | A namespace, volume or resource was deleted by mistake: Argo CD recreates the objects, backups restore the data (never an etcd snapshot) | Both | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Deleted staging namespace, quarterly | Planned |
| `docs/runbooks/upgrade-talos-kubernetes.md` | Upgrading Talos or Kubernetes: backups, rehearsal, one node at a time, when to stop, and the kube-bench run afterwards | On-premises | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Every upgrade | Planned |
| [`docs/runbooks/dispose-equipment.md`](runbooks/dispose-equipment.md) (in this repo) | A node, the workstation, the router, a drive, a USB stick or a YubiKey leaves the project or is reused: remove it from the cluster and accounts, purge or destroy its drives, record it | On-premises | [Phase 1 step 1.2](phase-1-russetleaf-dev/plan.md#step-12-security-and-risk-governance) | At the first disposal, or with the node-failure drills of step 7.11 | Written |
| [`docs/runbooks/opentofu-state.md`](https://github.com/russetleaf/russetleaf-infra/blob/main/docs/runbooks/opentofu-state.md) (in `russetleaf-infra`) | A state lock is stuck, drift is found, an earlier state version must be restored, or the state passphrase must be rotated | Both | [Phase 1 step 2.4](phase-1-russetleaf-dev/plan.md#step-24-russetleaf-infra-ci) | 2026-12-25: a lock left by a killed plan released, and an earlier version of `envs/org`'s state restored into a scratch key and planned clean; 2026-12-25: the state passphrase rotated, `v1` to `v2`, in all five root modules (Part 4) | Written |

The scenarios these runbooks recover from, with data-loss and recovery-time targets, are in the [disaster recovery plan](phase-1-russetleaf-dev/disaster-recovery.md), which also has the bootstrap order for a rebuild from nothing.

## Rollback

One runbook per layer, from the [rollback strategy](phase-1-russetleaf-dev/design.md#rollback-strategy) ([ADR 1016](phase-1-russetleaf-dev/adr/1016-rollback-strategy.md)).

| Runbook | Layer | Written in | Rehearsed | Status |
|---|---|---|---|---|
| `docs/runbooks/rollback-applications.md` | WordPress and, from Phase 2, the summarizer | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Monthly in staging | Planned |
| `docs/runbooks/rollback-platform.md` | Platform components (such as Loki and Argo CD) | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Monthly in staging | Planned |
| `docs/runbooks/rollback-configuration.md` | Overlays, policies, routing | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Monthly in staging | Planned |
| `docs/runbooks/rollback-opentofu.md` | OpenTofu changes | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Monthly in staging | Planned |
| `docs/runbooks/rollback-talos.md` | Talos upgrades | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Quarterly, locally | Planned |
| `docs/runbooks/rollback-kubernetes.md` | Kubernetes upgrades (restore from the pre-upgrade etcd snapshot) | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Quarterly, locally | Planned |
| `docs/runbooks/rollback-secrets.md` | A rotation broke a service (`AWSPREVIOUS`) | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Monthly in staging | Planned |
| `docs/runbooks/rollback-data.md` | Data loss or corruption: MariaDB, RDS and S3 restores, each followed by re-applying the current passwords and an object cache flush | [Phase 1 step 7.8](phase-1-russetleaf-dev/plan.md#step-78-rollback-runbooks-and-drills) | Monthly restore test | Planned |
| [`docs/runbooks/rollback-cilium.md`](runbooks/rollback-cilium.md) (in this repo) | A broken Cilium change (a revert in Git and a manual sync, or `kubectl rollout undo` from the workstation when Argo CD cannot sync) | [Phase 1 step 3.1](phase-1-russetleaf-dev/plan.md#step-31-structure-and-argo-cd-bootstrap) | Quarterly, locally | Written; first rehearsed 2026-12-15, locally |
| [`docs/runbooks/rollback-coredns.md`](runbooks/rollback-coredns.md) (in this repo) | A broken CoreDNS change (a revert in Git and a manual sync, or `kubectl rollout undo` from the workstation when Argo CD cannot resolve GitHub; the Corefile ConfigMap reverted separately, since a rollback restores only the Deployment's Pod template) | [Phase 1 step 4.5](phase-1-russetleaf-dev/plan.md#step-45-database-and-cache), with the CoreDNS changeover hand-off | Quarterly, locally | Planned; drafted 2026-12-27, not yet rehearsed |
| [`docs/runbooks/rollback-kyverno.md`](runbooks/rollback-kyverno.md) (in this repo) | Kyverno blocking deployments (a revert in Git, or in an emergency its resource webhooks and generated admission policies deleted, the backstop left in place) | [Phase 1 step 6.1](phase-1-russetleaf-dev/plan.md#step-61-kyverno) | Quarterly, locally | Planned; drafted 2026-12-28; four verifier passes applied, not yet rehearsed |
| `docs/runbooks/rollback-models.md` | A bad prompt or model (routing revert, re-summarize job) | [Phase 2 step 5.2](phase-2-ai-mlops/plan.md#step-52-observability-and-operations-for-the-ai-components) | With the Phase 2 drills | Planned |

## Privacy

| Runbook | Use it when | Written in | Status |
|---|---|---|---|
| `docs/runbooks/data-subject-request.md` | Someone asks for a copy of their data, or for it to be erased | [Phase 1 step 5.12](phase-1-russetleaf-dev/plan.md#step-512-compliance-scope-and-privacy-gdpr-basics) | Planned |

A personal-data breach is handled by `docs/runbooks/personal-data-breach.md`, listed under [security incidents](#security-incidents).

## aws.russetleaf.dev demo

| Runbook | Use it when | Written in | Rehearsed | Status |
|---|---|---|---|---|
| `docs/runbooks/demo-teardown-stuck.md` (in `russetleaf-infra`) | `demo-down` hangs or leaves resources behind (and costs) | [Phase 3 step 5.1](phase-3-aws-russetleaf-dev/plan.md#step-51-demo-workflows) | Step 5.1 | Planned; drafted 2026-12-29 ([`russetleaf-infra` pull request 113](https://github.com/russetleaf/russetleaf-infra/pull/113)), not yet rehearsed |
| [`docs/runbooks/rollback-drill-eks.md`](runbooks/rollback-drill-eks.md) (in this repo) | Drilling every AWS rollback path on a live demo: the canary abort, an RDS point-in-time restore behind RDS Proxy with the object cache flushed, the `schema-change` snapshot, and the restore from the latest logical dump | [Phase 3 step 5.1b](phase-3-aws-russetleaf-dev/plan.md#step-51b-rollback-drill-on-eks) | Step 5.1b, then yearly | Planned; drafted 2026-12-29; open points pending the operator in the [step 5.1b spec](specs/phase-3/5.1b-rollback-drill-on-eks.md#decisions) |
| [`docs/runbooks/forensics-drill-eks.md`](runbooks/forensics-drill-eks.md) (in this repo) | Drilling the compromised-container procedure on a live demo: the node held from Karpenter and `demo-down`, whole-node memory with AVML through Session Manager, EBS snapshots, the node isolated, the kubelet checkpoint API tried, then the release | [Phase 3 step 5.1c](phase-3-aws-russetleaf-dev/plan.md#step-51c-forensic-hold-and-forensics-drill-on-eks) | Step 5.1c, then yearly | Planned; drafted 2026-12-29; decisions 1 to 5 are pending the operator in the [step 5.1c spec](specs/phase-3/5.1c-forensic-hold-and-forensics-drill-on-eks.md#decisions) |
| `docs/runbooks/aws-end-to-end-check.md` (in `russetleaf-infra`) | Verifying the whole AWS stack after bringing it up: delivery, tracing, policy, runtime security, cost and teardown | [Phase 3 step 5.2](phase-3-aws-russetleaf-dev/plan.md#step-52-full-rehearsal-and-end-to-end-verification) | Step 5.2; then after significant changes to the AWS stack | Planned; drafted 2026-12-29 ([`russetleaf-infra` pull request 113](https://github.com/russetleaf/russetleaf-infra/pull/113)), not yet rehearsed |

The shared runbooks above gain EKS sections where aws.russetleaf.dev differs (forensics, AWS WAF).

## Alert runbooks

One runbook per alert, named after it. Each group is written in the step that adds its alerts:

| Group | Examples | Written in |
|---|---|---|
| Platform health, Cilium and Hubble ([written](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/)) | `ArgoCDAppOutOfSync`, `CertificateExpiringSoon`, `CertificateNotReady`, `CiliumAgentNotReady`, `CiliumEndpointRegenerationFailing`, `ControlPlaneAgentSamplesFailing`, `HubbleDNSErrors`, `HubblePolicyDropsSpike`, `KubeAPIRequestsRejected`, `SiteDown`, `TunnelDown` (with `CloudflaredConnectionsLow` in the same runbook); etcd's and the chart's other default alerts link to the upstream runbooks at `runbooks.prometheus-operator.dev` | [Phase 1 step 4.4](phase-1-russetleaf-dev/plan.md#step-44-monitoring) |
| Database, cache and backups ([written](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/)) | `MariaDBBackupTooOld`, `MariaDBDown`, `MariaDBReplicationBroken` (its recovery of a replica from a physical backup is Planned: drafted in [`russetleaf-gitops` pull request #90](https://github.com/russetleaf/russetleaf-gitops/pull/90), not yet merged or rehearsed), `MariaDBConnectionsNearLimit`, `MariaDBSlowQueriesRising`, `ValkeyDown`, `ValkeyMemoryNearLimit`, `SecretRotationFailed` | [Phase 1 step 4.5](phase-1-russetleaf-dev/plan.md#step-45-database-and-cache) |
| Logging and Kubernetes audit | `LokiIngestionErrors`, `KubeExecIntoProdPod`, `KubeUnexpectedSecretRead`, `KubeAuditLogMissing` | [Phase 1 step 4.6](phase-1-russetleaf-dev/plan.md#step-46-logging-loki--alloy) |
| Break-glass and the Talos API | `KubeBreakGlassAdminUsed`; `TalosAdminRoleUsed`, use of an `os:admin` Talos certificate (decision 12B in the [step 4.7 spec](specs/phase-1/4.7-cluster-access.md#decisions)), and `TalosLogsMissing`, a node's Talos service logs not reaching Loki (Planned: drafted 2026-12-29 in [`russetleaf-gitops` pull request #67](https://github.com/russetleaf/russetleaf-gitops/pull/67), not yet merged or rehearsed; `TalosAdminRoleUsed` is rehearsed with the break-glass rehearsal of the [lost-access runbook](runbooks/lost-access.md)) | [Phase 1 step 4.7](phase-1-russetleaf-dev/plan.md#step-47-cluster-access-oidc-sign-in-roles-and-sso) |
| WordPress | `WordPressCronBacklog` and the chart's other alerts | [Phase 1 step 5.2](phase-1-russetleaf-dev/plan.md#step-52-wordpress-chart-and-deployment-russetleaf-gitopsappswordpress) |
| On-demand staging | `StagingLeftRunning` (in `russetleaf-gitops`, written on the step's branch, not yet merged) | [Phase 1 step 5.6](phase-1-russetleaf-dev/plan.md#step-56-on-demand-staging) |
| AWS security detections (drafted 2026-12-29 in [`russetleaf-gitops` pull request #123](https://github.com/russetleaf/russetleaf-gitops/pull/123), not yet merged or rehearsed) | `AwsBreakGlassSession`, `AwsCloudTrailChanged`, `AwsConfigChanged`, `AwsRootUserActivity`, `AwsUnauthorizedApiCalls` and the other `Aws*` alerts from the organization's CloudTrail events, with the procedures they share (the sign-ins, a root module's plan and apply, revoking an identity) in `docs/runbooks/aws-procedures.md` | [Phase 1 step 7.15](phase-1-russetleaf-dev/plan.md#step-715-security-detections-as-code-sigma) |
| Runtime security (Falco's health runbooks drafted 2026-12-29 in [`russetleaf-gitops` pull request #84](https://github.com/russetleaf/russetleaf-gitops/pull/84), not yet merged) | `FalcoNotRunning`, `FalcosidekickOutputErrors`, `FalcoEventsDropped`; Falco's own rules (shell, allow-list and code-write alerts, routed by Falcosidekick to `#rl-security`) are explained in `platform/falco/README.md` | [Phase 1 step 7.1](phase-1-russetleaf-dev/plan.md#step-71-falco) |
| Compliance (drafted 2026-12-29 in [`russetleaf-gitops` pull request #85](https://github.com/russetleaf/russetleaf-gitops/pull/85), not yet merged) | `ComplianceFailuresIncreased` | [Phase 1 step 7.2](phase-1-russetleaf-dev/plan.md#step-72-trivy-operator-kubescape-scan-and-talos-hardening-notes) |
| Cost (drafted 2026-12-29 in [`russetleaf-gitops` pull request #72](https://github.com/russetleaf/russetleaf-gitops/pull/72), not yet merged) | `NamespaceDailyCostSpike` | [Phase 1 step 7.3](phase-1-russetleaf-dev/plan.md#step-73-opencost) |
| SLOs and error budgets (the site's drafted 2026-12-29 in [`russetleaf-gitops` pull request #102](https://github.com/russetleaf/russetleaf-gitops/pull/102), not yet merged) | `SiteAvailabilityBudgetBurn`, `SiteAvailabilityBudgetExhausted`, `SiteLatencyBudgetBurn`, `SiteLatencyBudgetExhausted`; `KubeAPIAvailabilityBudgetBurn` and `KubeAPIAvailabilityBudgetExhausted` once the step's decision 2 is answered | [Phase 1 step 8.1](phase-1-russetleaf-dev/plan.md#step-81-slos-and-error-budgets) |
| AI components | Summarizer, gateway and model alerts: `LlamaCppDown` with its alert in [Phase 2 step 3.2](phase-2-ai-mlops/plan.md#step-32-gateway-routing-to-the-local-model) (drafted 2026-12-29 in [`russetleaf-gitops` pull request #99](https://github.com/russetleaf/russetleaf-gitops/pull/99), not yet merged or rehearsed), `SummarizerGuardrailSpike` in [Phase 2 step 4.5](phase-2-ai-mlops/plan.md#step-45-guardrails), the rest in step 5.2 | [Phase 2 step 5.2](phase-2-ai-mlops/plan.md#step-52-observability-and-operations-for-the-ai-components) |
| EKS and AWS | The persistence alarms from the EKS audit log, the demo safety net | [Phase 3 step 1.4](phase-3-aws-russetleaf-dev/plan.md#step-14-eks-cluster), [Phase 3 step 5.1](phase-3-aws-russetleaf-dev/plan.md#step-51-demo-workflows) |
