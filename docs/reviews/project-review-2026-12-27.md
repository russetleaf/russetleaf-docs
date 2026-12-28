# Project review, 2026-12-27

This page records the project-wide review of December 27, 2026, which checked the RussetLeaf project's completed work and its decisions against industry standards and the vendors' current documentation. It lists every finding with its status, and serves as the tracker for the open ones until each is fixed, recorded as a decision or moved to the [improvements list](../phase-1-russetleaf-dev/improvements.md).

## Purpose and method

The review looked for departures from standards that were never recorded as decisions, factual errors, security and reliability weaknesses, documents and code that disagree, and claims of work done that nothing supports.

- **Reviewers:** 15 read-only verifier reviewers, one per area, each with the same written instructions. They read the four repositories (`russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress`) and changed nothing.
- **Evidence:** each finding was checked against the current text of the standard or the vendor's documentation, read by the reviewer and quoted with its address in the reviewer's report. This page summarizes the findings; it does not repeat the quotes.
- **Scope:** decisions in ADRs, spec Decisions sections, the decision log and the code; facts that vendor documentation contradicts; code that contradicts its own ADR, spec or guide; inconsistencies between documents; and security weaknesses judged against the CIS Benchmarks, the AWS Security Reference Architecture and AWS security best practices, NIST SP 800-53, the NIST Cybersecurity Framework 2.0, NIST SP 800-190, OWASP, SLSA and the vendors' hardening guides. Style-guide wording was out of scope, as were decisions already examined again and decided on December 27, 2026, unless a reviewer found a factual error in them.
- **Rechecks:** the local checkouts of the repositories were behind `origin` for part of the review, so findings about that day's merges were checked again against `origin/main`. Finding `5g`, about the code repositories' Scorecard schedule, was false on that check and is withdrawn.
- **Not reviewed:** the `russetleaf-infra` branch `step-4.6-talos-logging`.

Each finding has one of five severities:

| Severity | Meaning |
|---|---|
| departure | A departure from a standard that is not recorded as a decision; the operator decides |
| error | A factual or technical error |
| risk | A security or reliability weakness |
| inconsistency | Documents or code disagree |
| evidence | A claim with no support |

A dash in the severity column marks a finding recorded without a severity. Where two reviewers reported the same finding, it is listed once, under its first ID, with the other IDs beside it.

## Areas and reviewers

| Reviewer | Area |
|---|---|
| R1 | AWS Organization |
| R2 | AWS identity and access |
| R3 | Network and edge |
| R4 | Cluster |
| R5 | GitOps and CI |
| R6 | Supply chain (step 5.1 branch) |
| R7 | Data and backups |
| R8 | Observability (step 4.6) |
| R9 | Security governance |
| R10 | Accounts and identity |
| R11 | Workstation and scripts |
| R12 | WordPress and privacy (step 5.1 branch and later steps) |
| R13 | Process |
| R14 | Phases 2 and 3 |
| R15 | Consistency across documents |

## Findings

The status of each finding is one of these:

- **Fixed in:** the pull request or commit that fixed it.
- **In progress (step 4.6 branch):** fixed on the step 4.6 branches before that step merges.
- **Correcting (review fixes):** a mechanical correction in one of the two review-fix pull requests.
- **Decided:** the operator's decision is recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log), with the code fix or the hand-off that carries it out named.
- **Built, apply pending; hand-off verified:** the fix is built on a `russetleaf-infra` branch, and its hand-off to the operator is checked by the verifier; it takes effect when the operator applies it.
- **Open: decision:** waits on the operator's decision.
- **Spec updated:** the step's spec carries the fix, which is built with the step.
- **Spec updated; decision pending:** the step's spec carries the fix, with the operator's choice between its options written as a decision there and still pending.
- **Open:** a fix not yet started.

### Security exposures in what is built (group 1)

Most severe first.

| ID | Severity | Finding | Where | Status |
|---|---|---|---|---|
| `2a` (`9p`) | risk | The Renovate app can push, open pull requests and auto-merge on `russetleaf-infra`; any same-repository pull request matches the plan role, which reads the state passphrase and the read-app key, and can upload a crafted plan artifact; the premise of accepted risk B6 is false, and B6 is not in the risk register | `russetleaf-infra/bootstrap/github-roles.tf`, `russetleaf-infra/renovate.json`, [risk register](../security/risk-register.md), [threat model](../security/threat-model.md) | Decided 2026-12-27; fix in russetleaf-infra #87/#88 |
| `2b` | risk | The unused plan and apply roles for `onprem`, `security` and `logs` keep access to the state and its passphrase, so any pull-request job can decrypt the `envs/onprem` state, which holds the Talos secrets; fix with `plan_and_apply = false` | `russetleaf-infra/bootstrap/github-roles.tf` | Decided 2026-12-27; fix in russetleaf-infra #87/#88 |
| `3c` | risk | Urgent: cloudflared 2026.12.2 with `--post-quantum` turns on an ML-DSA beta and needs `api.cftunnel.com:443`; Renovate pull request `russetleaf-gitops` #30 is open without auto-merge; hold it, add an addendum to step 4.3 decision 4, and add the host to step 6.3's egress | `russetleaf-gitops/platform/cloudflared/base/deployment.yaml`, [step 4.3 spec](../specs/phase-1/4.3-gateway-and-tunnel.md), [step 6.3 spec](../specs/phase-1/6.3-network-policies.md) | Open: decision; step 6.3's egress (`api.cftunnel.com:443`) added to the [step 6.3 spec](../specs/phase-1/6.3-network-policies.md) |
| `3a` | risk | Requests from pods, the LAN and WireGuard reach the gateway without Access (`Host: network.russetleaf.dev` returns Hubble UI with status 200); fix with cloudflared `originRequest.access` required, with `audTag`, and a step 6.3 policy that admits ingress only from cloudflared; correct [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md) and the threat model's boundary B2, and add a risk | `russetleaf-gitops/platform/cloudflared/`, [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md), [threat model](../security/threat-model.md), [risk register](../security/risk-register.md) | Built, apply pending; hand-off verified (`review-onprem-batch`: cloudflared checks the Access token); the step 6.3 policy (`network-policies-gateway`) and its test, which close the direct path, are in the [step 6.3 spec](../specs/phase-1/6.3-network-policies.md) (risk R26) |
| `3d` | error | [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md) and [ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md) say Hubble is reachable only through Access, which 3a shows is false | [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md), [ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md) | Fixed in pull request #300 |
| `3b` | risk | The ER605's separation of the server network rests on NAT, which NIST SP 800-41 treats as routing rather than a firewall, and its tests cannot fail; fix with an explicit ACL that blocks the main network's traffic to the servers, and a real test with a static route | [server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md), [ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md) | Open |
| `4a` | error | Disk unlock uses a policy on PCR 7 and a Sidero-signed PCR 11 policy, so any Sidero-signed UKI, older ones included, unseals the disk; the documents say PCR 7 only; [ADR 1067](../phase-1-russetleaf-dev/adr/1067-talos-secure-boot-keys.md) needs a decision on the residual risk | [ADR 1067](../phase-1-russetleaf-dev/adr/1067-talos-secure-boot-keys.md), [cryptography inventory](../security/cryptography.md) | Open: decision |
| `4b` | risk | The API server runs without `--kubelet-certificate-authority` (CIS 1.2.5), and [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md)'s statement that no component skips TLS verification is wrong; add the flag once the kubelet certificate requests are approved, or record the departure | `russetleaf-infra/envs/onprem/talos.tf`, [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md) | Open: decision |
| `4c` | risk | Community support for Talos 1.14 ended on December 23, 2026 (1.15.0 is out, and v1.14.9 is available), and no Renovate rule covers `talos_version`; add an improvements row and a rule | `russetleaf-infra/renovate.json`, `russetleaf-infra/envs/onprem/` | Open |
| `4d` | inconsistency | The planned etcd snapshot CronJob cannot reach `apid` on port 50000 (the firewall and Cilium deny it), and no etcd backup exists since December 15, 2026; decide the design before step 2.5, and take a manual snapshot now | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) (step 2.5) | Interim snapshot taken 2026-12-27 ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log)); the design is Open: decision for step 2.5 |
| `1a` (`15a`) | evidence | The AWS Config aggregator and the CIS conformance pack were never built, yet step 2.1b is marked done | `russetleaf-infra/envs/security/config.tf`, [step 2.1b spec](../specs/phase-1/2.1b-organization-security-services.md), [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) | Open |
| `1c` | departure, risk | No SCP denies `iam:CreateSAMLProvider` or `sso:CreateInstance` | `russetleaf-infra/envs/org/scps.tf` | Built, apply pending; hand-off verified (`russetleaf-infra` branch `review-org-scps`, option A, or `review-org-scps-staged`, option B: a decision pending) |
| `1d` | risk | No SCP protects the Log Archive KMS keys (`ScheduleKeyDeletion` and the like) | `russetleaf-infra/envs/org/scps.tf` | Built, apply pending; hand-off verified (`review-org-scps`); the rollout to the real OUs is [improvement I1-64](../phase-1-russetleaf-dev/improvements.md) |
| `1f` (`2g`) | risk | The break-glass alert covers `ConsoleLogin` only; credentials taken through the CLI or the access portal (`GetRoleCredentials`) raise no alert | `russetleaf-infra/envs/security/alerts.tf` | Built, apply pending; hand-off verified (`review-security-breakglass`, commit `806bd8e`); the test profile's name waits on a naming rule, a decision pending |
| `7b` | risk | The restore, staging and backup IAM permissions cover the whole backup bucket; scope them to `mariadb/*` now, and give etcd snapshots their own prefix and reader in step 2.5 | `russetleaf-infra/envs/onprem/iam.tf` | Built, apply pending; hand-off verified (`review-onprem-batch`) |
| `7a` | risk | Admins can rewrite the backup key's policy or create a restore key; reword the documents' claims, and add detection or an SCP on `PutKeyPolicy` | `russetleaf-infra/envs/onprem/kms.tf` | Open |
| `10c` | risk | The Bitwarden API key is stored in the vault, so the master password and the API key open the vault without a YubiKey; keep it in the break-glass kit only, or accept the risk | [workstation Bitwarden setup guide](../phase-1-russetleaf-dev/setup/workstation-bitwarden.md), [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md) | Decided 2026-12-27; hand-off pending |
| `11c` (`2c`) | risk | `check_plan.py` misses `aws_organizations_policy` (nine uses) and the event bus policy, skips policies unknown at plan time without saying so, and does not pass a resource type to Access Analyzer's policy validation | `russetleaf-infra/tools/check_plan.py` | Open |
| `11d` | risk | The guard hook checks Bash only and misses kubeconfigs, talosconfigs, `.env` files and Bitwarden's data; the Read tool is unguarded, and the prep agent's limits are written in prose only; the proposed `permissions.deny` rules are a settings change for the operator to decide | `tools/claude_guard_hook.py`, `.claude/settings.json` | Decided: `permissions.deny` rules and the guard hook on the file tools (decision log, 2026-12-27) |
| `5b` | risk | The `russetleaf-gitops` `manifests` job is not a required check | `russetleaf-infra/envs/github/rulesets.tf` | Decided 2026-12-27; fix in russetleaf-infra #87/#88 |
| `8b` (`15e`) | error | Alertmanager's security route comes before the critical route without `continue`, so critical security alerts miss `#rl-critical`, and step 4.7's acceptance test would fail | `russetleaf-gitops/platform/monitoring/` | In progress (step 4.6 branch) |

### Design fixes before the step that builds them (group 2)

| ID | Severity | Finding | Where | Status |
|---|---|---|---|---|
| `5c` | error | Step 5.5 decision 5A makes the operator the only bypass actor, but rulesets accept roles, teams and apps as bypass actors, not users | [step 5.5 spec](../specs/phase-1/5.5-self-hosted-runners.md) | Open |
| `6a` | risk | The build, the scan and the repository's code run in the same job as the signing and push credentials; SLSA Build L3 requires signing to be isolated; split the jobs or claim L2 | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Open: decision |
| `6b` | error | The weekly rebuild does not pick up OS patches, since the base image is pinned by digest, and Renovate's digest pull requests are not auto-merged | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Open |
| `6c` | error | Renovate's security updates cover only direct Composer and PyPI dependencies (from OSV), not Docker, Helm, Actions or Terraform; turn on the dependency graph and Dependabot alerts, or record the gap | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md), [Renovate setup guide](../phase-1-russetleaf-dev/setup/renovate.md) | Open: decision |
| `6d` | error | The deadline scan drops KEV entries rated LOW or UNKNOWN, and opens no issues when the build fails | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Open |
| `6f` | risk | The rebuild's `workflow_dispatch` from any ref publishes an immutable version, and `gh attestation verify` runs without `--source-ref` and `--deny-self-hosted-runners` | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Open |
| `6h` | — | The CIS Docker check runs on pull requests only, and keeps no evidence | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Open |
| `7d` | departure | Go-live comes before the off-account, immutable backup copy, which is in step 2.5's Extended tier after go-live; options: move the copy before go-live, an interim SCP, or accept (risk R5) | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) (step 2.5), [risk register](../security/risk-register.md) | Open: decision |
| `8a` | risk | The `SiteDown` inhibit rule mutes every security warning | [step 4.6 spec](../specs/phase-1/4.6-logging.md) | In progress (step 4.6 branch) |
| `8c` | risk | The Alloy syslog receiver on host port 5170 is open on the LAN without authentication, and takes the `app` label from the sender | [step 4.6 spec](../specs/phase-1/4.6-logging.md) | In progress (step 4.6 branch) |
| `8e` | risk | All nodes' audit logs share one stream, so a lagging node's events are rejected once they are more than an hour old | [step 4.6 spec](../specs/phase-1/4.6-logging.md) | In progress (step 4.6 branch) |
| `8f` | risk | `KubeAuditLogMissing` fires only when every node stops sending | [step 4.6 spec](../specs/phase-1/4.6-logging.md) | In progress (step 4.6 branch) |
| `8g` | risk | Nothing watches the path from the Loki ruler to Alertmanager; add a second Healthchecks.io check, which needs the operator, or an alert on the ruler's metrics | [step 4.6 spec](../specs/phase-1/4.6-logging.md) | Open: decision |
| `8i` | evidence | Step 4.7 promises an alert on break-glass use of the talosconfig, which nothing can raise yet; narrow the goal, or check the `apid` logs | [step 4.7 spec](../specs/phase-1/4.7-cluster-access.md) | Open |
| `9o` | risk | `russetleaf.dev` has no `security.txt`, which RFC 9116 expects for each domain | [security policy](../security/policy.md) | Decided: served from step 5.2's image; the Worker reverted on `review-onprem-batch` (`c9fada0`); the gap is Deferred (I1-67) |
| `12a` | error | The `harden-users` plugin blocks the REST users routes, `/users/me` included, for every user who is not an admin, so the block editor breaks for editors; fix with `is_user_logged_in` | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Open |
| `12c` | risk | Personal-data exports are written under `uploads/`, so they are public through CloudFront and stay cached after deletion; move them with the `wp_privacy_exports_dir` filter, or deny the path | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md), [step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md#decisions) (decision 8), [step 5.12 spec](../specs/phase-1/5.12-compliance-and-privacy.md) | Spec updated; decision pending |
| `12d` | risk | The PostSync install hook runs after the public route is live, so `install.php` can be taken over; fix with a PreSync hook or a sync wave, and deny `install.php` | [step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md) | Spec updated |
| `12e` | inconsistency | Step 5.6 counts CSP violations, which cannot be counted without `report-to` (deferred as I1-47) | [step 5.6 spec](../specs/phase-1/5.6-on-demand-staging.md#decisions) (decision 5), [Phase 1 plan](../phase-1-russetleaf-dev/plan.md#step-56-on-demand-staging) | Spec updated; decision pending |
| `14a` | error | Claude Haiku 4.5 on Amazon Bedrock needs a geographic or global inference profile, and the Region SCP blocks its cross-Region routing (`us-east-2`); decide in Phase 2 step 1.2: an SCP exemption by `InferenceProfileArn`, or `bedrock-mantle` | [Phase 2 plan](../phase-2-ai-mlops/plan.md), [ADR 2002](../phase-2-ai-mlops/adr/2002-summary-pipeline-architecture.md) | Open: decision; brief in the [Phase 2 plan](../phase-2-ai-mlops/plan.md), step 1.2 |
| `14c` | risk | A customer-managed RDS key in the demo stack means the final snapshots cannot be restored once the stack is destroyed; keep the key in `aws-edge` with `prevent_destroy` | [ADR 3006](../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md), [ADR 3007](../phase-3-aws-russetleaf-dev/adr/3007-rds-mariadb-with-rds-proxy.md) | Correcting (review fixes): the key in `envs/aws-edge` with `prevent_destroy` (Phase 3 step 1.2, [ADR 3006](../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)) |
| `14f` | risk | Validation of the summary's output is only in the Extended tier, and the Editor role has `unfiltered_html`; move the validation to step 2.3, use a custom role and `esc_html` | [Phase 2 plan](../phase-2-ai-mlops/plan.md) | Open: decision; brief in the [Phase 2 plan](../phase-2-ai-mlops/plan.md), step 2.3 |
| `14h` | risk | The 2026 compromise of LiteLLM's PyPI package is not recorded; pin the image by digest, and add it to the supplier and risk registers | [Phase 2 plan](../phase-2-ai-mlops/plan.md), [supplier register](../security/suppliers.md), [risk register](../security/risk-register.md) | Open: decision; brief in the [Phase 2 plan](../phase-2-ai-mlops/plan.md), step 2.2 |
| `14i` | — | SES SMTP credentials contradict the rule against static keys; use the SES API with EKS Pod Identity | [Phase 3 plan](../phase-3-aws-russetleaf-dev/plan.md), [Phase 3 design](../phase-3-aws-russetleaf-dev/design.md) | Open: decision; brief in the [Phase 3 plan](../phase-3-aws-russetleaf-dev/plan.md), step 1.7 |
| `14k` | — | The isolated pods' limits (user namespaces, port-forwarding, IMDS) are missing from the step 1.4 review | [Phase 3 plan](../phase-3-aws-russetleaf-dev/plan.md) | Correcting (review fixes) |
| `14l` | — | RDS snapshot names have no rule | [naming standard](../standards/naming.md) | Open: decision; brief in the [Phase 3 plan](../phase-3-aws-russetleaf-dev/plan.md), step 1.6 |
| `15b` | error | The documents say etcd snapshots are readable by the backup role and by break-glass, but the key policy allows neither; decide in step 2.5 | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) (step 2.5) | Fixed in pull request #291 for the text; the design is Open: decision for step 2.5 |
| R10 note | — | Cloudflare Access offers only one-time PIN sign-in, which can be phished, until step 5.8; the Google sign-in (OIDC) method could move earlier | [Cloudflare Zero Trust setup guide](../phase-1-russetleaf-dev/setup/cloudflare-zero-trust.md) | Open: decision |

### Departures for the operator to decide (group 3)

| ID | Severity | Finding | Where | Status |
|---|---|---|---|---|
| `1b` | departure | Identity Center administration and root access management are not delegated to a member account, which the AWS Security Reference Architecture says the project should do | [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) | Open: decision |
| `1e` | error, departure | [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) calls the CIS monitoring alarms "older"; CIS v5 CloudWatch.1–14 are manual controls, and only the root and break-glass console alerts exist | [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) | Fixed in pull request #291 for the text; the departure is Open: decision |
| `4e` | departure | CIS manual items are undecided: `DenyServiceExternalIPs`, `EventRateLimit`, `terminated-pod-gc-threshold`, `tlsCipherSuites` and `AlwaysPullImages` | [ADR 1031](../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md) | Open: decision |
| `5a` | departure | The `platform` AppProject can deploy any resource into the `argocd` namespace, which Argo CD documents as admin-level access; a separate `argocd` project, or accept | `russetleaf-gitops/bootstrap/onprem/projects.yaml` | Open: decision |
| `8d` | — | Loki's tenant isolation can be bypassed by host-network pods (Cilium's host entity); options: an authenticating proxy, allowing localhost by policy, or accept; [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md)'s wording needs fixing either way | [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md), [step 4.6 spec](../specs/phase-1/4.6-logging.md) | Open: decision; the brief is decision 7 in the [step 6.3 spec](../specs/phase-1/6.3-network-policies.md) |
| `9a` | departure | Anthropic is missing from the supplier register, and the policy's data classification does not cover the AI tool | [supplier register](../security/suppliers.md), [security policy](../security/policy.md) | Open: decision |
| `9e` | departure | STRIDE is not applied to each trust boundary, and risks R2, R14, R18 and R21 and a denial of service on the tunnel are missing from the threat model | [threat model](../security/threat-model.md) | Open: decision |
| `9h` | departure | Risk P3, rated high, is accepted without an acceptance in the decision log | [risk register](../security/risk-register.md) | Open: decision |
| `9l` | departure | The statement of applicability gives no justification for including each control | [statement of applicability](../security/controls-matrix.md) | Open: decision |
| `10a` | departure | The Google Workspace super admin is the daily account, where Google recommends a separate admin account | [ADR 1059](../phase-1-russetleaf-dev/adr/1059-google-workspace-identity.md), [Google Workspace setup guide](../phase-1-russetleaf-dev/setup/google-workspace.md) | Decided: A, a separate admin-only super administrator `<name>-admin@russetleaf.dev`; one super administrator kept, an accepted departure from Google's "more than one" (option B, decision log 2026-12-27); documents updated, hand-off pending |
| `10b` | departure | The GitHub organization has one owner, where GitHub recommends two; record the choice | [ADR 1060](../phase-1-russetleaf-dev/adr/1060-github-organization-and-gitlab-group.md), [GitHub organization setup guide](../phase-1-russetleaf-dev/setup/github-organization.md) | Open: decision |
| `11a` | error | Secure Boot does not verify Ubuntu's `initramfs` on the unencrypted `/boot`, which leaves an evil-maid gap, and the decision not to set a GRUB password rests on a false claim | [workstation install setup guide](../phase-1-russetleaf-dev/setup/workstation-install.md) | Open: decision |
| `11b` | departure | Membership of the `docker` group equals root, without a YubiKey or `sudo`; options: rootless Docker, `sudo docker`, or accept (risks R11 and R22, boundary B7) | `scripts/workstation/setup-ubuntu.sh`, [risk register](../security/risk-register.md) | Decided: `sudo docker`, no `docker` group (decision log, 2026-12-27); the setup script, `check-tools.sh` and the guides changed with it, and an existing membership is removed by a session hand-off |
| `11i` | departure | The bash standard's `env` shebang and line length differ from Google's shell style guide without a recorded decision; low | [bash script standard](../standards/bash.md) | Open: decision |
| `12b` | departure | The WordPress hardening guide's blocks on PHP files that are only included (`wp-admin/includes`, `wp-includes/*.php`, `theme-compat`) are not implemented | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Open: decision |
| `13a` | departure | [ADR 3001](../phase-3-aws-russetleaf-dev/adr/3001-kube-bench-eks-only.md) was rewritten in place, where Nygard's practice is to supersede an ADR, and sits in the wrong phase folder under [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md)'s rule; supersede it with a new ADR, or record the in-place practice | [ADR 3001](../phase-3-aws-russetleaf-dev/adr/3001-kube-bench-eks-only.md), [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md) | Open: decision |
| `13b` | inconsistency | The plan and [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) differ from the practice of prep and background agents, and "one step at a time" can be read two ways; ask the operator | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md), [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) | Decided: batches of prep steps in parallel, carried out in `AGENTS.md` and `.claude/agents/prep.md` ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-28) |
| `14b` | departure | The Claude GitHub App has write access to contents, workflows and hooks, and zero approvals are required, so agents can merge; use a custom app and one required review, and move the check to Phase 2 step 1.1b | [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md), [Phase 2 plan](../phase-2-ai-mlops/plan.md) | Open: decision; brief in the [Phase 2 plan](../phase-2-ai-mlops/plan.md), step 1.1b |
| `14e` | — | The Phase 3 agent's plan role needs the state passphrase and lock writes, which contradicts [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) and `AGENTS.md` | [Phase 3 plan](../phase-3-aws-russetleaf-dev/plan.md), [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) | Open: decision; brief in the [Phase 3 plan](../phase-3-aws-russetleaf-dev/plan.md), step 0.3 |
| `14g` | departure | Phase 2 has no mapping to the OWASP Top 10 for LLM Applications or NIST AI 600-1 | [Phase 2 plan](../phase-2-ai-mlops/plan.md) | Open: decision; brief in the [Phase 2 plan](../phase-2-ai-mlops/plan.md), step 1.1 |
| `15d` | — | The Prometheus site label is `dev`, where the naming standard says `onprem` | [naming standard](../standards/naming.md) | Open: decision |

### Documentation corrections (group 4)

| ID | Severity | Finding | Where | Status |
|---|---|---|---|---|
| `1g` | inconsistency | [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) and other documents still say CIS v3.0 and focused recording | [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) | Fixed in pull request #291 |
| `1h` | inconsistency | Duplicate decision-log rows dated 2026-12-21 | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) | Fixed in pull request #291 |
| `2d` | inconsistency | Rotating the External Secrets Operator's key leaves a gap, where the spec and the code claim it always works | [step 4.2 spec](../specs/phase-1/4.2-secrets-and-certificates.md) | Fixed in pull request #291; the code comment is built on `review-onprem-batch`, apply pending |
| `2e` | inconsistency | The credential leak runbook expects one key where five exist, and has no rows or severity for the restore key and the others | [credential leak runbook](../runbooks/credential-leak.md) | Fixed in part in pull request #291; the rest Correcting (review fixes) |
| `2f` | — | The Secrets Manager copy of the `#rl-security` webhook is missing from the inventory and from the fix | [credential leak runbook](../runbooks/credential-leak.md) | Fixed in pull request #291 |
| `2h` | — | [ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md) (who reads the passphrase) and [ADR 1050](../phase-1-russetleaf-dev/adr/1050-secrets-manager-and-external-secrets.md) (one static key, where there are now five) are wrong | [ADR 1050](../phase-1-russetleaf-dev/adr/1050-secrets-manager-and-external-secrets.md), [ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md) | Fixed in pull request #291 |
| `3e` | inconsistency | A comment in `talos.tf` says step 6.3 narrows ports 9100 and 9962–9965 to Prometheus; step 6.3's decision 5A covers only 10250 and 4244 | `russetleaf-infra/envs/onprem/talos.tf`, [step 6.3 spec](../specs/phase-1/6.3-network-policies.md) | Fixed in the [step 6.3 spec](../specs/phase-1/6.3-network-policies.md) (decision 5A covers 9100 and 9962–9965, Prometheus exempt); built at step 6.3 |
| `4f` | — | [ADR 1031](../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md)'s copy of R2 needs correcting | [ADR 1031](../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md) | Fixed in pull request #291 |
| `4g` | — | The step 2.2 spec's etcd metrics port (2381) needs correcting | [step 2.2 spec](../specs/phase-1/2.2-talos-cluster.md) | Fixed in pull request #291 |
| `4h` (`15m`) | — | Port 53, since removed, is still described | [ADR 1031](../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md) | Fixed in pull request #291 |
| `4i` | — | The support matrix for Kubernetes 1.32 needs correcting | [ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md) | Fixed in pull request #291 |
| `4j` | — | [ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md)'s link to the v1.11 documentation needs correcting | [ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md) | Fixed in pull request #291 |
| `5d` | evidence | [ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md)'s orphaned-resource warnings to `#rl-security` are not implemented, and have no improvements row | [ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md) | Correcting (review fixes) |
| `5e` | inconsistency | The step 3.1 spec and the AppProjects differ on the bootstrap warning setting, the `kube-system` ignore list and the form of the notifications | [step 3.1 spec](../specs/phase-1/3.1-gitops-argocd.md), `russetleaf-gitops/bootstrap/onprem/projects.yaml` | Correcting (review fixes) |
| `5f` (`13c`, `6e`) | inconsistency | [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)'s catalog, [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md) and plan step 1.1 say platform charts are auto-merged; the Renovate preset does not do so, and high-risk changes conflict with it | [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md), [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) | Correcting (review fixes) |
| `6g` | — | The documents name Syft for the SBOM, and the code uses Trivy, with no recorded decision | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Open |
| `6i` | evidence | `composer.lock` is not pinned by hash (`shasum` is empty) | [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md) | Correcting (review fixes) |
| `6j` | — | [ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md) cites the legacy `verifyImages` page | [ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md) | Correcting (review fixes) |
| `7c` | error | Database dumps are kept about 60 days (noncurrent versions plus 30 days), where the documents and step 5.12's retention say 30 | [step 4.5 spec](../specs/phase-1/4.5-database-and-cache.md), [step 5.12 spec](../specs/phase-1/5.12-compliance-and-privacy.md) | Correcting (review fixes) |
| `7e` | error | Hand-off step 38 and the Valkey README used `DEBUG`, where `CLIENT LIST` is needed | `russetleaf-gitops` Valkey README | Fixed in `russetleaf-gitops` #32 (`ad6d6ef`) and the step 4.5 hand-off |
| `7f` | error | The step 4.5 spec's wording on `force-sync` | [step 4.5 spec](../specs/phase-1/4.5-database-and-cache.md) | Fixed in `7e9b5c1` (pull request #228) |
| `8h` | — | Plan step 4.6's wording, 366 days where 365 is meant, and the I1-49 link | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md), [improvements list](../phase-1-russetleaf-dev/improvements.md) | In progress (step 4.6 branch) |
| `9b` | error | `docs.russetleaf.dev` is served by GitHub Pages, not through Cloudflare, which the cryptography inventory and boundary B1 say | [cryptography inventory](../security/cryptography.md), [threat model](../security/threat-model.md) | Correcting (review fixes) |
| `9c` | — | The threat model and the overview say GPG encrypts the copies kept outside AWS, where `age` does | [threat model](../security/threat-model.md), [overview](../overview.md) | Correcting (review fixes) |
| `9d` | — | The boundary between pods and the API server is missing from the threat model, and its numbering differs from the overview's | [threat model](../security/threat-model.md), [overview](../overview.md) | Open |
| `9f` | — | The statement of applicability's status contradicts itself for 6.8, RS.MA, DE.CM and PR.DS | [statement of applicability](../security/controls-matrix.md) | Correcting (review fixes) |
| `9g` | evidence | The reviews of risks P1–P4 were due on December 14, 2026 and are overdue; add them to the weekly review row | [risk register](../security/risk-register.md) | Open |
| `9i` | — | Residual risk scores are inconsistent, and R22 is rated low | [risk register](../security/risk-register.md) | Correcting (review fixes) in part; the rest Open |
| `9j` | — | The cryptography inventory is missing DNSSEC, NTS and the Kubernetes audit bucket | [cryptography inventory](../security/cryptography.md) | Correcting (review fixes) |
| `9k` | evidence | The check of AWS endpoints' key exchange, due before step 2.0, and the Bitwarden check are still open, and the self-assessment row does not include the cryptography inventory | [cryptography inventory](../security/cryptography.md), [security policy](../security/policy.md) | Correcting (review fixes) in part; the rest Open |
| `9m` | error | [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)'s definition of a problem is narrower than the ITIL definition | [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md) | Correcting (review fixes) |
| `9n` | — | ISO citations | [security policy](../security/policy.md) | Fixed in pull request #287 |
| `10d` | inconsistency | The GitHub organization's base permissions are set neither in code nor in a guide step | [GitHub organization setup guide](../phase-1-russetleaf-dev/setup/github-organization.md) | Correcting (review fixes) |
| `10e` | error | Cloudflare's two-factor setup does not need a password for accounts that sign in with Google | [Cloudflare Zero Trust setup guide](../phase-1-russetleaf-dev/setup/cloudflare-zero-trust.md) | Open |
| `10f` | — | [ADR 1056](../phase-1-russetleaf-dev/adr/1056-aws-root-mfa-two-security-keys.md) still says the personal Google Account holds the root email address | [ADR 1056](../phase-1-russetleaf-dev/adr/1056-aws-root-mfa-two-security-keys.md) | Correcting (review fixes) |
| `10g` | — | The recovery-code check contradicts Bitwarden's own handling of the code | [account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md) | Correcting (review fixes) |
| `10h` | — | Whether Slack's two-factor authentication applies to Google sign-in, and whether an authenticator alone is possible on the Free plan, is unclear | [Slack and outside monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md) | Open |
| `11e` | inconsistency | Plan line 72 gives a 10-minute lock, which is now 60, and references to "step 14" should be 15 | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) | Correcting (review fixes) |
| `11f` | inconsistency | The security policy requires pinned versions with checksums; the setup script installs `@latest` and unpinned uv tools | [security policy](../security/policy.md), `scripts/workstation/setup-ubuntu.sh` | Open |
| `11g` | inconsistency | ClamAV's on-access scan is not recursive: it covers the top level of `Downloads`, on open | [security policy](../security/policy.md) | Correcting (review fixes) |
| `11h` | risk | The reminder timers are not in the repository, so a rebuilt workstation loses them, against the rule that procedures build from scratch | `scripts/workstation/setup-ubuntu.sh` | Open |
| `12f` | — | Step 5.10's `page-privacy.html` differs from step 5.12's `privacy-policy.html`, and the condition on turning comments off is out of date | [step 5.10 spec](../specs/phase-1/5.10-site-design.md), [step 5.12 spec](../specs/phase-1/5.12-compliance-and-privacy.md) | Correcting (review fixes) |
| `12g` | — | The Falco rule, the design and [ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md) watch `/var/www/html`, where the code is in `/usr/src/wordpress`; plan line 684 names `www-data`, where the user is UID 10033 | [ADR 1002](../phase-1-russetleaf-dev/adr/1002-s3-media-not-efs.md), [Phase 1 design](../phase-1-russetleaf-dev/design.md), [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) | Correcting (review fixes) |
| `12h` | — | The ZAP `errorLevel` and `warnLevel` defaults are wrong, and step 5.12's CloudFront logging (decision 7A) is out of date | [step 5.12 spec](../specs/phase-1/5.12-compliance-and-privacy.md) | Correcting (review fixes) |
| `13d` | inconsistency | The pull request template and [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md) differ on hand-made changes; add a checklist item for the security governance | `.github/pull_request_template.md`, [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md) | Correcting (review fixes) |
| `13e` | inconsistency | The break-glass kit setup guide and runbook still describe the retired GPG key, which `age` replaced on December 7, 2026 | [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md), [break-glass kit runbook](../runbooks/break-glass-kit-compromise.md) | Correcting (review fixes) |
| `13f` | inconsistency | Four Core hours in the totals are unexplained, and [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md)'s Update note is out of date | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md), [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md) | Open |
| `13g` | — | [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md) gives a career reason, against the rule of professional reasons only | [ADR 1037](../phase-1-russetleaf-dev/adr/1037-project-phases.md) | Correcting (review fixes) |
| `13h` | — | Roadmap milestones M4 and M5 start on Saturdays; fix the tool that computes them | [roadmap](../phase-1-russetleaf-dev/roadmap.md) | Open |
| `13i` | — | Step 1.2 sits under the Stage 2 heading | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) | Correcting (review fixes) |
| `13j` | — | Deferred improvement rows lack a due step or whether they block go-live, and the I1-49 link is broken on `main` | [improvements list](../phase-1-russetleaf-dev/improvements.md) | Correcting (review fixes) |
| `13k` | evidence | Step 2.3's carried test (reading a backup) has no Deferred row, and the I1-28 note is out of date | [improvements list](../phase-1-russetleaf-dev/improvements.md) | Correcting (review fixes) |
| `13l` | — | Two runbooks marked Written were never rehearsed, and the Cilium rollback runbook's path note needs correcting | [runbook index](../runbooks.md), [Cilium rollback runbook](../runbooks/rollback-cilium.md) | Correcting (review fixes) |
| `13m` | — | ADR titles differ between the H1, the overview and the nav, and the template's comment is incomplete | [overview](../overview.md), [ADR template](../adr/0000-template.md) | Correcting (review fixes) |
| `13n` | — | The style guide's form of an Update note differs from practice, and an Update note in [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) is undated | [documentation style guide](../standards/documentation.md), [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) | Correcting (review fixes) |
| `14d` | — | GuardDuty's EKS protection is described three different ways | [Phase 3 plan](../phase-3-aws-russetleaf-dev/plan.md) | Fixed in pull request #291 (the plan); the design, [ADR 3005](../phase-3-aws-russetleaf-dev/adr/3005-eks-access-and-audit-logs.md) and step 4.1: Correcting (review fixes) |
| `14j` | — | The plan says the `Stack` cost allocation tag is active; it is not | [Phase 3 plan](../phase-3-aws-russetleaf-dev/plan.md) | Fixed in pull request #291 |
| `14m` | — | kagent's egress to Slack, and the callers of the gateway, need designing | [ADR 2006](../phase-2-ai-mlops/adr/2006-ai-operations-assistant.md) | Fixed in pull request #292 |
| `15c` | — | The audit policy logs Secrets at the `Metadata` level, where the plan and design say full detail | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md), [Phase 1 design](../phase-1-russetleaf-dev/design.md) | Fixed in pull request #291 |
| `15f` | — | The promised switch from hand-made Secrets to ExternalSecrets has no Deferred row | [improvements list](../phase-1-russetleaf-dev/improvements.md) | Open |
| `15g` | — | Handing the certificate approver and metrics-server over to Argo CD is not tracked | [improvements list](../phase-1-russetleaf-dev/improvements.md) | Open |
| `15h` | — | Plan step 4.3 says ClusterIP in one place and NodePort in another | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) | Open |
| `15i` | — | Five documents name the modules `s3-media` and others, where the module is `s3-bucket` | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md) | Fixed in pull request #291 |
| `15j` | — | The overview, the design, the plan and [ADR 1052](../phase-1-russetleaf-dev/adr/1052-opentofu-instead-of-terraform.md) still mention tflint, Infracost and a Cloudflare secret in GitHub | [overview](../overview.md), [Phase 1 design](../phase-1-russetleaf-dev/design.md), [ADR 1052](../phase-1-russetleaf-dev/adr/1052-opentofu-instead-of-terraform.md) | Fixed in pull request #291 |
| `15k` | — | Six workflow names differ from their file names, against the naming standard | [naming standard](../standards/naming.md) | Open |
| `15l` | — | `talosctl` is pinned to 1.14.7, where the cluster runs 1.14.8 | `russetleaf-infra/.mise.toml` | Correcting (review fixes) |
| `15n` | — | [ADR 1031](../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md)'s change for port 6443 from the pod subnet has no Update note | [ADR 1031](../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md) | Fixed in pull request #291 |
| `15o` | evidence | The step 2.2 rebuild time was never recorded, so [ADR 1014](../phase-1-russetleaf-dev/adr/1014-availability-levels.md)'s question stays open | [ADR 1014](../phase-1-russetleaf-dev/adr/1014-availability-levels.md) | Open |
| `15p` | — | The credential leak runbook understates what the Cloudflare token can reach | [credential leak runbook](../runbooks/credential-leak.md) | Fixed in pull request #291 |
| `15q` | — | Plan step 4.2 and [ADR 1028](../phase-1-russetleaf-dev/adr/1028-internal-pki.md) describe an out-of-date layout and bootstrap source | [Phase 1 plan](../phase-1-russetleaf-dev/plan.md), [ADR 1028](../phase-1-russetleaf-dev/adr/1028-internal-pki.md) | Fixed in pull request #291 |

## Follow-up

The open findings are worked through as a Deferred row in the [improvements list](../phase-1-russetleaf-dev/improvements.md): group 1 before go-live, and group 2 before each step that builds it. Decisions arising from this review are recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log) as they are made, and each finding's status on this page changes with them.
