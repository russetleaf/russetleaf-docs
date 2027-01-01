# Runbook: a credential may have leaked

> [!NOTE]
> The click paths in this runbook come from each provider's documentation, checked on the dates in [References](#references). Providers change their consoles without notice, and their own documentation can lag behind the console. Where the screen differs, follow what the screen shows, and correct this runbook afterwards.

## Summary

A **credential** here is anything that grants access without a person signing in each time: a token, a key, a passphrase, a certificate or a kubeconfig. Short-lived sessions (AWS IAM Identity Center sessions, GitHub Actions' OIDC tokens) are left out, since they expire on their own. Passwords that a person types, with a security key as the second factor, are changed by the rule in [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md), and the root credentials in the break-glass kit by the [break-glass kit compromise runbook](break-glass-kit-compromise.md).

The rule for any leak is **revoke first, then investigate**: a leaked credential is revoked and replaced before the search for what was done with it, because the search takes longer than an attacker needs ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)). The [credential inventory](#credential-inventory) below lists every credential, where it lives, what it reaches, when it is rotated and what breaks while it is replaced; [Fixes](#fixes) has the steps for each.

## Symptoms

- GitHub's secret scanning or push protection reports a token in a commit, pull request, issue or log.
- A credential appears in a file, a shell history, a screenshot, a paste, a chat or a log where it should not be, or on a computer that is not the workstation.
- A provider reports a breach, or emails about an unexpected use of a token (GitHub's "A personal access token was used", GitLab's token notifications, Slack's app notifications).
- GuardDuty, CloudTrail or the cluster's audit logs show a credential used from an address or at a time that does not match the project's own use.
- The workstation is lost, stolen or may be compromised: then every credential stored on it is treated as leaked.

## Impact

| Exposed | Severity |
|---|---|
| A credential that reaches the cluster as an administrator (the Talos secrets bundle, the `os:admin` talosconfig, the break-glass kubeconfig), the OpenTofu state passphrase together with a copy of the state, or the internal CA root's key | SEV1 |
| A credential that can change code or configuration (the Renovate app's key, the GitHub CLI token, a GitLab token, the signing key), or that reads secrets (the External Secrets key, from step 4.2's AWS half), or that reads personal data (the database restore key of `rl-onprem-db-restore`, which reads the database dumps, with commenters' email addresses and password hashes) | SEV2 |
| A credential that can only post messages or report status (the Slack bot token, a webhook, the heartbeat URL), or read the monitoring data behind Cloudflare Access (Grafana's admin password) | SEV3 |

The severities are those of the planned incident response runbook (`docs/runbooks/incident-response.md` in `russetleaf-gitops`).

## Credential inventory

Every credential that is not a short-lived session, in alphabetical order. **Rotation** is the schedule from [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md), or "on events" for a credential replaced only when it may have leaked. A credential that a later step creates is listed with that step; the step fills in its row and its fix when it creates the credential.

| Credential | Where it lives | What it reaches | Rotation | What breaks while it is replaced |
|---|---|---|---|---|
| Bitwarden API key | The break-glass kit only (printed and encrypted copies), never the vault (decision log, 2026-12-27) | Signs the Bitwarden CLI in to the project's account without a YubiKey; the vault still needs the master password to unlock | On events | The CLI on the workstation, until it signs in with the new key |
| Git signing key | The workstation (`~/.ssh/`, its passphrase in `rl-onprem-ws01 - RussetLeaf Git signing key`); its public part on GitHub and GitLab | Commits that show as verified | On events | Signed commits, until the new key is added |
| GitHub CLI token | None between jobs: the operator's own account keeps no `gh` sign-in, and the workstation account `rl-operator` signs in with `gh auth login --web` for each by-hand job and out with `gh auth logout`, which revokes the token ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11, answered D); while a job runs, `~rl-operator/.config/gh/hosts.yml` (mode `0600`, in the `0750` home folder). PENDING: how `rl-operator` stores the token during a job (keyring or plain file) and how the check after sign-out finds every copy is agent merge gate decision 23, pending the operator ([pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136), "Decision 23 of 27: how the account `rl-operator` stores its `gh` token during a by-hand job, and how the check after sign-out finds every copy"); until it is answered, this is the interim | The operator's GitHub account, with the scopes granted at that job's `gh auth login` | Per use: revoked at the end of each job | Nothing: the next job signs in again |
| GitLab personal access tokens, one per repo | Bitwarden items `GitLab russetleaf/<repo> - personal access token`; the `GITLAB_PAT` secret of each repo's `gitlab-sync` environment | Pushing code to that one mirror project | Yearly (they expire after 12 months) | That repo's mirror to GitLab; it catches up at the next push |
| GPG backup key | Bitwarden item `GnuPG russetleaf - backups key`; the break-glass kit | Decrypting the backup copies in Cloudflare R2 and the kit's cloud copies | Its expiry is extended every 2 years | Nothing, until the backups are encrypted to a new key |
| Internal CA root | The Secret `internal-ca-root` in `cert-manager` on `rl-onprem`; Bitwarden item `rl-onprem - internal root CA` | Issuing any certificate that the cluster's internal TLS clients trust | On events; replaced by the CA rotation runbook (step 7.2) | Internal TLS connections, until every certificate is reissued from the new root and every client has the new bundle |
| OpenTofu state passphrase | Bitwarden item `OpenTofu russetleaf - state passphrase`; the Secrets Manager secret `rl/org/opentofu/state-passphrase` in russetleaf-shared-services, read by CI and each folder's `.envrc`; the break-glass kit | Decrypting the OpenTofu state, which holds resource attributes and secrets ([ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md)) | Yearly, and at once after a suspected leak | OpenTofu plans and applies, during the rotation |
| Renovate app private key | Bitwarden item `GitHub russetleaf-renovate - app private key`; the `RENOVATE_APP_PRIVATE_KEY` secret of the `renovate` environment in `russetleaf-docs` | Acting as the `russetleaf-renovate` app on the four repos: contents, pull requests, issues and workflows | Yearly | Renovate's runs, until the new key is saved |
| Slack bot token | Bitwarden item `Slack russetleaf - bot token`; the Secrets Manager secrets `rl/onprem/argocd/slack-bot-token` and, once [improvement I1-106](../phase-1-russetleaf-dev/improvements.md) is applied, `rl/onprem/monitoring/slack-bot-token` in russetleaf-onprem, from which External Secrets writes the Secrets; the Secrets `argocd-notifications-secret` (key `slack-token`) in `argocd` and `monitoring-slack-token` (key `token`) in `monitoring` on `rl-onprem`; from step 5.6, a copy in the Secrets Manager secret `rl/onprem/actions-runner-controller-runners/slack-bot-token` (field `token`), synced into the Secret `staging-test-slack-token` for the staging runner pods; from step 6.2, once [`russetleaf-infra` #169](https://github.com/russetleaf/russetleaf-infra/pull/169) and [`russetleaf-gitops` #121](https://github.com/russetleaf/russetleaf-gitops/pull/121) are applied, a copy in the Secrets Manager secret `rl/onprem/argo-rollouts/slack-bot-token` in russetleaf-onprem, from which External Secrets writes the Secret `argo-rollouts-notification-secret` (key `slack-token`) in `argo-rollouts`, refreshed hourly | Posting to the Slack channels the bot was invited to | On events (a new token is also put in the step 5.6 copy, as the [on-demand staging setup guide](../phase-1-russetleaf-dev/setup/on-demand-staging.md) puts it, and in the step 6.2 copy) | Argo CD's notifications to `#rl-deploys`, Alertmanager's alerts to Slack (the heartbeat and Better Stack still alert), `staging-test`'s result posts and, from step 6.2, Argo Rollouts' notifications; revoking the token also removes the bot's webhooks |
| Slack incoming webhook for `#rl-security` | Bitwarden item `Slack russetleaf #rl-security - incoming webhook`; the `SLACK_WEBHOOK_URL` secret of the `slack-security` environment in `russetleaf-docs`; the Secrets Manager secret `rl/org/slack/security-webhook` in russetleaf-shared-services, read by the `opentofu-drift` workflow in `russetleaf-infra` with its plan role; *once [`russetleaf-infra` #189](https://github.com/russetleaf/russetleaf-infra/pull/189) is applied ([improvement I1-201](../phase-1-russetleaf-dev/improvements.md), pending step 7.9 decisions 1, 3 and 5):* the Secrets Manager secret `rl/onprem/crowdsec/slack-webhook` in russetleaf-onprem, from which External Secrets writes the Secret `crowdsec-slack-webhook` (key `url`) in `crowdsec` on `rl-onprem`, which CrowdSec's Local API reads as `SLACK_WEBHOOK_URL` when it starts | Posting to `#rl-security` | On events | The security advisory feed's posts, `opentofu-drift`'s drift and failure reports to `#rl-security` (GitHub still emails the operator about a failed run) and, once #189 is applied, CrowdSec's posts of its bans (the bans themselves still apply), until the new URL is saved in every place |
| SSH keys (`ed25519-sk`) | The key handles on the workstation (`~/.ssh/`); the keys themselves on `yubikey-primary` and `yubikey-backup` | Git over SSH to GitHub and GitLab, with a touch of the YubiKey | Yearly | Nothing, while the other YubiKey's key is still registered |
| Talos client credentials: the `os:admin` talosconfig and the break-glass kubeconfig | The workstation (`~/.talos/config`, `~/.kube/config`); Bitwarden items `rl-onprem - talosconfig` and `rl-onprem - break-glass kubeconfig` | The Talos API and the Kubernetes API of `rl-onprem` as administrator | **Cannot be revoked:** replaced only by rotating the cluster's CAs (step 7.2) | The cluster's API clients, during the CA rotation |
| Talos secrets bundle | Bitwarden items `rl-onprem - Talos secrets bundle, part <n> of <total>`; the OpenTofu state of `envs/onprem` | Every CA of `rl-onprem`: anyone holding it can create administrator credentials | **Cannot be revoked:** replaced only by rotating the cluster's CAs (step 7.2), or by rebuilding the cluster with new secrets | The cluster, during the rotation or the rebuild |
| WireGuard key of the workstation, and the tunnel's preshared key | The workstation (NetworkManager's keyfile for `rl-onprem-vpn`, readable only by root); the private key's public part, and the preshared key, on the router `rl-onprem-rt01` | The server network, through the router | On events | The tunnel, until both ends have the new keys |
| *From step 4.2's AWS half (with step 2.3):* External Secrets bootstrap key, of the IAM user `rl-onprem-external-secrets` | The Secret `external-secrets-aws-key` in `external-secrets` on `rl-onprem`; the Secrets Manager secret `rl/onprem/external-secrets/aws-access-key` in russetleaf-onprem; the OpenTofu state of `envs/onprem` | Reading every `rl/onprem/*` secret in Secrets Manager in russetleaf-onprem except its own, `rl/onprem/external-secrets/*`, which its policy denies | Every 90 days, until step 9.1 | `ExternalSecret` refreshes, from the old key's end until the new key is in the Secret and each `ExternalSecret` is synced again (minutes, within the fix); existing Kubernetes Secrets keep their values |
| *From step 2.3:* the other scoped IAM access keys, of the users `rl-onprem-db-backup`, `rl-onprem-db-restore`, `rl-onprem-k8s-audit-archive` and `rl-onprem-loki` (each with its own row and fix from step 4.5 or 4.6, the step that uses it) | The Secrets Manager secrets `rl/onprem/wordpress/db-backup-access-key`, `rl/onprem/wordpress/db-restore-access-key`, `rl/onprem/logging-host/k8s-audit-archive-access-key` and `rl/onprem/logging/loki-access-key` in russetleaf-onprem, which External Secrets syncs into the cluster; the OpenTofu state of `envs/onprem` | Each key's policy in `envs/onprem/iam.tf`: writing database backups; reading them; writing the API server's audit log to the Log Archive's archive bucket; Loki's log bucket | Every 90 days, until step 9.1 | Whatever uses the key, until External Secrets syncs the new one |
| *From step 4.5, once the replica-recovery change built on 2026-12-27 is applied:* the IAM access key of the user `rl-onprem-db-physical-backup` | The Secrets Manager secret `rl/onprem/wordpress/db-physical-backup-access-key` in russetleaf-onprem, which External Secrets syncs into the Secret `mariadb-physical-backup-s3` in `wordpress`; the OpenTofu state of `envs/onprem` | Writing and reading the physical backups under the backup bucket's `mariadb-physical/` prefix, which hold every database user's password hash; no delete | Every 90 days, until step 9.1 | MariaDB Operator's replica recovery, until External Secrets syncs the new key |
| *From step 2.3:* Google OAuth client secret for Cloudflare Access | Bitwarden item `Google Workspace russetleaf - rl-onprem-access OAuth client`; the OpenTofu state of `envs/onprem` (the login method's configuration) | Signing in to Cloudflare Access as a russetleaf.dev account, with the client's ID | Yearly | Sign-in with Google Workspace to the admin hostnames, until the new secret is applied |
| *From step 2.3:* Slack incoming webhook for `#rl-onprem-alerts` | Bitwarden item `Slack russetleaf #rl-onprem-alerts - incoming webhook`; the OpenTofu state of `envs/onprem` (Cloudflare's webhook destination `rl-onprem-alerts`) | Posting to `#rl-onprem-alerts` | On events | Cloudflare's notifications, until the new URL is applied |
| *From step 2.4:* the OpenTofu GitHub apps' private keys | Bitwarden items `GitHub russetleaf-opentofu - app private key` and `GitHub russetleaf-opentofu-read - app private key`; the Secrets Manager secrets `rl/org/github/opentofu-app` and `rl/org/github/opentofu-read-app` in russetleaf-shared-services | `russetleaf-opentofu`: changing the organization's Actions policy, rulesets and environments; `russetleaf-opentofu-read`: reading them | Yearly | `envs/github`'s plans (the read app) or applies (the write app), until the new key is in Secrets Manager |
| Cloudflare API token `rl-onprem-opentofu` (from step 4.3) | Bitwarden item `Cloudflare russetleaf - rl-onprem-opentofu API token` (with the account ID); the operator's terminal while OpenTofu runs | In the account: its tunnels, Access applications and policies, Access organizations, identity providers and groups, Access service tokens (from step 5.6), and notification policies with their webhook destinations (each **Edit**), and account rulesets (**Read**); in russetleaf.dev: DNS with DNSSEC, zone settings, WAF rules and transform rules (each **Edit**) ([Cloudflare Zero Trust setup guide](../phase-1-russetleaf-dev/setup/cloudflare-zero-trust.md#part-3-create-the-api-token-once), Part 3) | Yearly (it expires after a year) | OpenTofu's plans and applies for `envs/onprem`, until the new token is saved |
| *From step 4.3:* the tunnel's token | The OpenTofu state of `envs/onprem`; the Secrets Manager secret `rl/onprem/cloudflared/tunnel-token` in russetleaf-onprem, which OpenTofu writes and, once [improvement I1-106](../phase-1-russetleaf-dev/improvements.md) is applied, External Secrets copies into the Secret; the Secret `cloudflared-tunnel-token` in `cloudflared` | Running a connector for the tunnel `rl-onprem`, and so receiving russetleaf.dev's traffic | On events | The site, while cloudflared restarts with the new token |
| Grafana admin password (from step 4.4, until Dex in step 4.7) | Bitwarden item `rl-onprem - Grafana admin login`; once [improvement I1-106](../phase-1-russetleaf-dev/improvements.md) is applied, the Secrets Manager secret `rl/onprem/monitoring/grafana-admin` in russetleaf-onprem, from which External Secrets writes the Secret; the Secret `monitoring-grafana-admin` (keys `admin-user` and `admin-password`) in `monitoring` on `rl-onprem` | Grafana at `monitoring.russetleaf.dev` as its administrator, behind Cloudflare Access's one-time PIN: the dashboards, and queries to Prometheus and Alertmanager | On events | Nothing: Grafana keeps no volume, so it takes the new password when it restarts |
| Heartbeat URL (from step 4.4) | Bitwarden item `Healthchecks.io russetleaf - rl-onprem alertmanager ping URL`; once [improvement I1-106](../phase-1-russetleaf-dev/improvements.md) is applied, the Secrets Manager secret `rl/onprem/monitoring/heartbeat-url` in russetleaf-onprem, from which External Secrets writes the Secret; the Secret `monitoring-heartbeat-url` (key `url`) in `monitoring` on `rl-onprem` | Reporting the cluster alive to the healthchecks.io check `rl-onprem alertmanager`, which hides an outage while someone else pings it | On events | The dead man's switch, which alerts until the new URL is in use |
| *From step 4.5:* the database backup key, of the IAM user `rl-onprem-db-backup` | The Secrets Manager secret `rl/onprem/wordpress/db-backup-access-key` in russetleaf-onprem; the Secret `mariadb-backup-s3` in `wordpress` on `rl-onprem` (from External Secrets, refreshed hourly); the OpenTofu state of `envs/onprem` | Listing the backup bucket and writing to it, with the backup KMS key; not reading or deleting | Every 90 days, until step 9.1 | The 6-hourly backup, if it runs between the old key's end and the Secret's refresh (`MariaDBBackupTooOld` catches a missed one) |
| *From step 4.5:* the database restore key, of the IAM user `rl-onprem-db-restore` | The Secrets Manager secret `rl/onprem/wordpress/db-restore-access-key` in russetleaf-onprem; the Secret `mariadb-restore-s3` in `wordpress` only while a restore test or a restore runs; the OpenTofu state of `envs/onprem` | Listing and reading the backups, with the backup KMS key | Every 90 days, until step 9.1 | Nothing, outside a restore |
| *From step 4.5:* the MariaDB passwords: the users `wordpress_a` and `wordpress_b`, root, and the operator's replication and monitoring users | The Secrets `mariadb-wordpress-a` and `mariadb-wordpress-b` (External Secrets' generator), `wordpress-db-active` (a copy of the active user's), `mariadb-root` and the operator's own generated Secrets, in `wordpress` on `rl-onprem` | The database: WordPress's data with the `wordpress` users; everything with root, which the backup Job also uses | Quarterly, by the CronJob `secret-rotation` (the `wordpress` users and root; [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md)); the replication and monitoring users' on events only ([improvement I1-37](../phase-1-russetleaf-dev/improvements.md)) | Nothing for the `wordpress` users (two alternating users); root's change restarts the members one at a time. Revoked by running the rotation job by hand ([`platform/secret-rotation/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/secret-rotation/README.md)) |
| *From step 4.5:* the Valkey ACL users' passwords (`wordpress`, `exporter`, `admin`) | The Secret `valkey-users` in `wordpress` on `rl-onprem` (External Secrets' generator) | The object cache, each user within its ACL | Quarterly, by the CronJob `secret-rotation` | WordPress runs without its cache between Valkey's restart and its own; revoked by running the rotation job by hand |
| *From step 5.2:* WordPress keys and salts | Secrets Manager, synced into the cluster | WordPress's sessions | Quarterly ([ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md)) | Signed-in sessions end |
| *From steps 4.7 and 5.8:* Google OAuth client secrets | Secrets Manager | Google sign-in for Dex and WordPress | Yearly | Google sign-in, until the new secret is synced |
| *From step 5.5:* the self-hosted runners' GitHub App key | Secrets Manager and the cluster | Registering runners for the organization's repos | On events | CI jobs on the self-hosted runners |
| *From step 5.6:* the Cloudflare Access service token `rl-onprem-staging-test` | The OpenTofu state of `envs/onprem`; the Secrets Manager secret `rl/onprem/wordpress-staging/cloudflare-service-token` (fields `client_id`, `client_secret`), synced into the Secret `staging-zap-service-token` in `wordpress-staging` only while a staging run's WordPress is synced | Passing Cloudflare Access on `staging.russetleaf.dev` only (its Service Auth policy), and so reaching staging's scrubbed, pseudonymous copy during a run | Yearly (refreshed a month before it expires); on a leak, a new secret with `client_secret_version` in `envs/onprem/cloudflare.tf`, or the token deleted ([on-demand staging setup guide](../phase-1-russetleaf-dev/setup/on-demand-staging.md)) | `staging-test`'s ZAP scan, until the new secret is in Secrets Manager (the next run reads it) |
| *From step 5.6:* the Argo CD account `staging-test`'s API token | The Secrets Manager secret `rl/onprem/actions-runner-controller-runners/argocd-staging-test-token` (field `token`), synced into the Secret `staging-test-argocd-token` for the staging runner pods | Getting, syncing and deleting the `staging` project's Applications, nothing else | Every 90 days (it expires); on a leak, the token revoked with `argocd account delete-token` and a new one generated ([on-demand staging setup guide](../phase-1-russetleaf-dev/setup/on-demand-staging.md)) | `staging-test`, until the new token is in Secrets Manager |
| *From step 5.6:* the staging media key, of the IAM user `rl-onprem-staging`, and the restore key's copy | The Secrets Manager secrets `rl/onprem/wordpress-staging/media-access-key` and `rl/onprem/wordpress-staging/db-restore-access-key` (the same key as `rl/onprem/wordpress/db-restore-access-key`, written by the same apply), synced into `wordpress-staging` only during a run; the OpenTofu state of `envs/onprem` | The staging media bucket only (reading, writing and deleting its objects); the restore key reads every production backup | Every 90 days, until step 9.1, with `-replace` on the key (the restore key's copy follows its original in the same apply) | `staging-test`, until External Secrets syncs the new key (the next run) |
| *From steps 6.1 and 7.1:* Policy Reporter's and Falcosidekick's webhooks | Secrets Manager | Posting to their Slack channels | On events | Their alerts |
| *From step 6.3:* the Loki gateway's passwords, one per tenant (`apps`, `security`) | The OpenTofu state of `envs/onprem` (`random_password.loki_gateway`); the Secrets Manager entries `rl/onprem/logging/loki-gateway-credentials`, `rl/onprem/logging-host/loki-gateway-credentials` and `rl/onprem/monitoring/loki-gateway-credentials` (`apps` only); the Secrets synced from them in `logging`, `logging-host` and `monitoring`; the Security organization's Loki data source in Grafana (`security`) | Reading and writing that tenant's logs in Loki through the gateway, and deleting them while decision 10 is pending; `security` holds the API audit log, Argo CD's audit events and the DNS flow log | Interval pending the operator ([step 6.3 spec](../specs/phase-1/6.3-network-policies.md), decision 16); replaced with `tofu apply -replace='random_password.loki_gateway["<tenant>"]'`, then the runbook `LokiIngestionErrors.md`'s fix for the gateway refusing Alloy or Grafana | Log pushes (Alloy retries) and Grafana's Loki queries, until every side holds the new password |
| *From Phase 3:* the ElastiCache AUTH token | Secrets Manager | The demo's cache | Replaced by regenerating it, or by the next `demo-up` | The demo's cache |

## Checks

1. **Record the start:** the date and time the leak was found, which credential, where it was exposed and since when (the commit, the paste, the screenshot), and every action from now on with its time. Keep the record in a file on the workstation, not in the channels a leaked token can post to.
2. **Find the credential in the inventory,** and note its severity from [Impact](#impact). A credential that is not in the inventory is added to it after the incident.
3. **Revoke and replace it now,** with its steps under [Fixes](#fixes), before looking for what was done with it.
4. **Then look for use of it,** from the time it was exposed until it was revoked:
    - **GitHub:** the organization's audit log (the organization's **Settings → Archive → Logs → Audit log**), filtered by the actor or the app.
    - **GitLab:** a token's usage dates and its last five addresses under the avatar, then **Edit profile → Access → Personal access tokens**; browser sign-ins under **Edit profile → Access → Active sessions**; and the mirror project's **Manage → Activity**.
    - **AWS:** CloudTrail's event history for the access key ID, from the account that owns the key, in `us-east-1` and `us-west-2` (`aws cloudtrail lookup-events --region <Region> --lookup-attributes AttributeKey=AccessKeyId,AttributeValue=<key ID>`; it covers management events of the last 90 days), since the `RestrictRegions` SCP denies `cloudtrail:LookupEvents` in every other Region; then the organization trail's logs, for every Region and up to a year back ([searching the organization trail in every Region](#searching-the-organization-trail-in-every-region)); and GuardDuty's findings in the Security Tooling account.
    - **The cluster:** the Kubernetes audit log for the user or service account, and Argo CD's history for unexpected syncs.
    - **Slack:** unexpected messages in the channels the bot can post to.
5. **Remove the exposure** where it can be removed (delete the paste, the message or the file), and for a credential in a commit, leave the history as it is: the credential is revoked, and rewriting a public repo's history does not remove copies already made.

### Searching the organization trail in every region

The organization trail `rl-org-trail` records every account's management events in every Region, the calls the `RestrictRegions` SCP refused included, in the bucket `rl-org-cloudtrail-<suffix>` in russetleaf-log-archive, kept for 365 days. CloudTrail delivers each account's logs under `AWSLogs/<organization ID>/<account ID>/CloudTrail/<Region>/<YYYY>/<MM>/<DD>/` as gzip-compressed JSON files, each holding a `Records` list of events. The search reads them from Security Tooling, the only account that can: the bucket's policy lets Security Tooling's principals list and read the objects (`SecurityToolingReads`), and the objects are encrypted with the trail's key `alias/rl-org-cloudtrail`, whose policy lets Security Tooling's own IAM principals decrypt with it (`AccountRoot`), which the `admin` permission set's `AdministratorAccess` allows; S3 needs `kms:Decrypt` on that key to return each object. Nothing is created: no Athena table, no CloudTrail Lake event data store, and no change to a policy. The logs older than 30 days are in S3 Glacier Instant Retrieval, which is read at once like S3 Standard ([ADR 1042](../phase-1-russetleaf-dev/adr/1042-s3-versioning-lifecycle-and-storage-classes.md)), and the AWS CLI downloads it without a restore; reading a year of one account's logs costs cents in requests and retrieval.

The search finds an IAM user's calls by its name, so that every key the user had in the window is covered, the leaked key and its replacement alike; CloudTrail's `accessKeyId` field "might not be present, or might be displayed as an empty string", while an `IAMUser` event always names the user. It covers the account that owns the key, where CloudTrail records the calls the key made.

In the operator's own terminal, signed in to AWS: if `aws sts get-caller-identity --profile rl-security-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button. The same sign-in serves both profiles the search uses: `rl-security-admin`, russetleaf-security-tooling with the `admin` permission set, and the profile of the account that owns the key, `rl-onprem-admin` (russetleaf-onprem with the `admin` permission set) for the cluster's IAM users.

1. **Check first** (read-only): both sessions, and the trail as Security Tooling sees it:

    ```bash
    aws sts get-caller-identity --profile rl-security-admin --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    aws cloudtrail describe-trails --profile rl-security-admin --region us-east-1 \
      --query "trailList[?Name=='rl-org-trail'].[S3BucketName,IsOrganizationTrail,IsMultiRegionTrail]" --output text
    ```

    Expected: two lines `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_admin_<ID>/<user name>`, then `rl-org-cloudtrail-<suffix>`, `True` and `True` on one line. An `ExpiredToken` or `Error when retrieving token from sso` error means the sign-in above is needed first. An empty third line means the trail is missing or renamed: the search stops there, and the missing trail is handled as an incident of its own, through incident response ([runbook index](../runbooks.md)).

2. **Enter the start of the window,** the time the key was exposed, in UTC, such as `2026-12-20T00:00:00Z`, at the prompt `Start time (UTC):`, in a block of its own, not logged, since `read` waits for the answer and the next pasted line would become it. Skip this step when `start` is already set in the terminal (by step 6 of the [External Secrets bootstrap key](#external-secrets-bootstrap-key) fix):

    ```bash
    read -r -p 'Start time (UTC): ' start
    ```

3. **Download and search the logs,** from the start of the window's month to today, for every Region, into a folder in memory (`/dev/shm`) that the block deletes when it finishes. The block sets its own values: `user` is the IAM user whose key leaked, and `profile` the profile of the account that owns it; for another IAM user, those two lines change.

    ```bash
    (
      user=rl-onprem-external-secrets
      profile=rl-onprem-admin
      [ -n "${start:-}" ] || { echo "start is not set: run step 2"; exit 1; }
      bucket="$(aws cloudtrail describe-trails --profile rl-security-admin --region us-east-1 \
        --query "trailList[?Name=='rl-org-trail'].S3BucketName | [0]" --output text)"
      org="$(aws organizations describe-organization --profile rl-security-admin --query Organization.Id --output text)"
      account="$(aws sts get-caller-identity --profile "${profile}" --query Account --output text)"
      dir="$(mktemp -d /dev/shm/rl-trail-search.XXXXXX)"
      months=()
      m="$(date -u -d "${start%%T*}" +%Y-%m-01)"
      while [ "$(date -u -d "${m}" +%Y%m)" -le "$(date -u +%Y%m)" ]; do
        months+=(--include "*/$(date -u -d "${m}" +%Y/%m)/*")
        m="$(date -u -d "${m} +1 month" +%Y-%m-%d)"
      done
      aws s3 cp "s3://${bucket}/AWSLogs/${org}/${account}/CloudTrail/" "${dir}/" --recursive --only-show-errors \
        --profile rl-security-admin --region us-east-1 --exclude "*" "${months[@]}"
      echo "Log files: $(find "${dir}" -name '*.json.gz' | wc -l)"
      echo "Regions: $(find "${dir}" -mindepth 1 -maxdepth 1 -type d -printf '%f ' | tr ' ' '\n' | sort | tr '\n' ' ')"
      echo "== Calls by ${user} since ${start}"
      find "${dir}" -name '*.json.gz' -exec gzip -dc {} + \
        | jq -r --arg u "${user}" --arg a "${account}" --arg s "${start}" '.Records[]
            | select(.eventTime >= $s and .userIdentity.type == "IAMUser"
                and .userIdentity.userName == $u and .userIdentity.accountId == $a)
            | "\(.awsRegion) \(.sourceIPAddress) \(.eventName) \(.errorCode // "ok")"' \
        | sort | uniq -c
      rm -rf "${dir}"
      echo "Folder removed"
    )
    ```

    (The block runs in a child shell, so its values and the account and organization IDs, which are never printed, do not outlast it; `start` stays set in the terminal, since it is a time, not a secret.) Expected: `Log files:` and a number above zero; `Regions:` and every Region where a call on the account was recorded in the window, `us-east-1` among them; then, under the heading, lines of a count, a Region, an address, an action and a result; and last `Folder removed`. `Log files: 0` means the account or organization ID, or the window, found nothing: the search stops, and the block is checked before it is run again. An `AccessDenied` from `aws s3 cp` means the session is not Security Tooling's `admin`, or the bucket's or the key's policy has changed, which step 1 and the [statement of applicability](../security/controls-matrix.md)'s 8.15 row are then checked against.

    The lines are read as [Checks](#checks) step 4 says: the key's own work (for the External Secrets key, `GetSecretValue` and `DescribeSecret`, `ok`, in `us-east-1`, from the on-premises network's public address) is expected; any other address, any call outside `us-east-1` and `us-west-2` (refused by the SCP, so its result is an error such as `AccessDenied`, and a sign that someone tried the key), and any read of a secret the key's job does not need show use by someone else, and every resource the key could reach since the leak began is then treated as leaked too. The record of the start (Checks step 1) gets the lines and the time the search ran.

## Likely causes

- A credential printed to a terminal, a log or a chat, or pasted into a coding agent's session, against the security rules in `AGENTS.md`.
- A credential written to a file in a repo and committed, which push protection did not catch.
- A workstation lost, stolen or running malware.
- A provider's own breach.

## Fixes

Each fix revokes the old credential first and then replaces it. A Secret in the cluster is replaced with `kubectl replace`, never with a client-side `kubectl apply`, which would also copy the value into the Secret's `kubectl.kubernetes.io/last-applied-configuration` annotation.

**A Secret that an `ExternalSecret` writes is never replaced in the cluster:** its `ExternalSecret` rewrites it from the Secrets Manager entry at its next refresh, within the hour, so a new value written there by hand is undone and the old, leaked value comes back. The new value goes into the Secrets Manager entry instead, and the `ExternalSecret` is then synced at once with the `force-sync` annotation, as the External Secrets bootstrap key's fix does. Once [improvement I1-106](../phase-1-russetleaf-dev/improvements.md) is applied, this covers the tunnel's token, the Slack bot token's two copies, Grafana's admin password and the heartbeat URL, whose fixes below give both ways (CrowdSec's copy of the `#rl-security` webhook, once [`russetleaf-infra` #189](https://github.com/russetleaf/russetleaf-infra/pull/189) is applied, has only the Secrets Manager way): each first checks whether the `ExternalSecret` exists (`kubectl -n <namespace> get externalsecret <name> -o name`) and follows the Secrets Manager way if it does, or the `kubectl replace` way if it does not. Writing to Secrets Manager needs an AWS session with the profile `rl-onprem-admin`: if `aws sts get-caller-identity --profile rl-onprem-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set. Each value is piped into `aws secretsmanager put-secret-value --secret-string file:///dev/stdin`, so it never reaches a command line.

After any fix that changes a Bitwarden item, refresh the break-glass kit ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md#keeping-the-kit-current)).

Commands that read from Bitwarden need the CLI unlocked in the project's data folder, once per terminal. First check whether it already is:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
```

Expected: `project vault: yes` (the CLI's data folder is signed in to the project's account, whose address is at `russetleaf.dev`; only yes or no is printed, never the address), then `Bitwarden unlocked`. A hand-off logs this block in a child shell, so its `export` does not last: each later block that reads Bitwarden sets the data folder itself. Unlock it only if it prints `Bitwarden LOCKED`, in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so the unlock is the project's vault and both variables last in the terminal:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
export BW_SESSION="$(bw unlock --raw)"
```

and once the fix is done, lock it, in a block of its own:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw lock
```

Expected: `Your vault is locked.` Then clear the session from the shell, in a block of its own, not logged, since `unset` must act on the terminal itself:

```bash
unset BW_SESSION
```

### GitHub CLI jobs in `rl-operator`

> [!IMPORTANT]
> **Rewritten on 2026-12-31 and not yet run:** the operator's own account keeps no GitHub CLI sign-in ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11, answered D on 2026-12-30), so every `gh` command in these fixes runs as the workstation account `rl-operator`, signed in for the job and signed out at its end. Before this runbook is used, the verifier checks `gh auth login --web` inside a `sudo -iu rl-operator` terminal (the one-time code, the browser that terminal cannot open, and where the token is kept), as [Part 7 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#a-rare-gh-job-in-rl-operator) sets it out, and the scopes each fix adds with `--scopes`.

`rl-operator` cannot read the operator's home folder, so `bw`, `git`, `kubectl`, `aws`, `ssh-keygen` and the key files stay in the operator's own terminal, and only values that are not secret, such as a key's fingerprint compared by eye, cross between the terminals; no secret is typed or pasted into the second terminal. That terminal is opened, signed in and signed out with these steps; nothing is stored between jobs. No block in that terminal is logged: a log written there lands in `/home/rl-operator` (mode `0750`), which the agent's account cannot read, so each block there runs without the logging wrapper, and the operator reports its result, or the **Expected** line seen, in the reply. PENDING: whether and how these blocks are logged is agent merge gate decision 27, pending the operator ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), written there as "Decision 27 of 27: how blocks run in the `rl-operator` terminal are logged and checked"); until it is answered, this is the interim.

1. **Open a terminal as `rl-operator`,** in a new terminal window, in a block of its own and not logged, since `sudo` asks first for a touch of a YubiKey (`Please touch the device.`) and then for the workstation login password (`[sudo] password for <user>:`), from the Bitwarden item `rl-onprem-ws01 - login`, in that order as checked on the machine on 2026-12-31 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), agent merge gate spec, from `/etc/pam.d/sudo-i`):

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** `Please touch the device.` (touch the YubiKey), then `[sudo] password for <user>:`, then the prompt changes to `rl-operator@` and the workstation's host name.

2. **Check the terminal** (read-only; not logged):

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login`. If `gh` reports a sign-in, an earlier job was not signed out: carry out steps 5 and 6 first.

3. **Sign `gh` in as the operator.** `gh` always requests `repo`, `read:org` and `gist`, its fixed minimum; the jobs themselves need `repo`, which GitHub's REST pages for the endpoints these fixes call each require: [Create a workflow dispatch event](https://docs.github.com/en/rest/actions/workflows) (`gh workflow run`), [variables](https://docs.github.com/en/rest/actions/variables) (`gh variable set`) and [secrets](https://docs.github.com/en/rest/actions/secrets) (`gh secret set`), each "...need the repo scope to use this endpoint." A fix that needs more names it, added to this command as `--scopes <scope>` (for example `--scopes read:ssh_signing_key`; Not verified: GitHub's [OAuth scopes page](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps) does not list `read:ssh_signing_key`, though the REST page for SSH signing keys requires it, so step 4's `Token scopes` line is the check that it was granted; `gh auth status` prints that line only for a token that starts `ghp_` or `gho_`, so if it is absent, the success or error of the `gh api` call in that fix is the check instead):

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
    ```

    The block is its own and not logged: `gh` waits for Enter, and under the logging wrapper's `tee` it does not wait. `gh` prints `! First copy your one-time code: XXXX-XXXX` (eight characters with a hyphen in the middle, which expire after 15 minutes: "The default is 900 seconds or 15 minutes", GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps)) and `Press Enter to open github.com/login/device in your browser...` (the address may show in full, as `https://github.com/login/device`); press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, signed in on `https://github.com` as the operator's personal GitHub account, open `https://github.com/login/device`, enter the code, and authorize **GitHub CLI**: GitHub's device flow names no buttons, so the button is **Not documented**; it is the one on the page that names **GitHub CLI** and grants it access, not the one that cancels (check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** the terminal prints `✓ Authentication complete.`, `- gh config set -h github.com git_protocol ssh`, `✓ Configured git protocol`, `! Authentication credentials saved in plain text` (the sign that `gh` used its file store, `~/.config/gh/hosts.yml`, rather than a keyring) and `✓ Logged in as` the operator's login (Not verified: these lines come from `gh`'s source code, not its manual). If the code expires before it is entered, press Ctrl+C and run the block again. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

4. **Check the sign-in** (not logged); the file's contents are never shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    stat -c '%U %a %n' ~/.config/gh/hosts.yml
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)`, with the scopes asked for on a `Token scopes:` line (`gh auth status` prints that line only for a token that starts `ghp_` or `gho_`; if it is absent, the success or error of the `gh api` call in the fix that asked for a scope is the check that it was granted); `rl-operator 600 /home/rl-operator/.config/gh/hosts.yml`; then `login:` and the operator's own login, and `id:` and the operator's numeric account ID, the same as the `operator_github_id` of `envs/github/actions.tf` that [Part 4, **Apply the variable**, step 1 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#apply-the-variable) reads. If another login or ID is shown, `gh` is signed in as the wrong account: sign out (step 5) and stop. Not verified: the `Token scopes` line comes from `gh`'s source code, not its manual, and may differ for an expiring credential (see step 6). PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

5. **Sign out** once the job is done (not logged); this revokes the token on GitHub. The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` (each host's accounts, with their `login` and `active` fields), not from a call to the API:

    ```bash
    gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login, possibly after a line `✓ Revoked GitHub CLI OAuth token for <login> (github.com)`. `gh` revokes only a token that starts `gho_`: for any other token it removes the local copy, warns with one of the lines "GitHub App token was not revoked.", "Personal access token was not revoked." or "Authentication token was not revoked.", and still exits 0 ([`gh auth logout` source](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/auth/logout/logout.go)). Any line that ends "was not revoked." means the token is still live on GitHub: stop, and before going on, deal with it by the line shown, in the browser signed in on `https://github.com` as the operator's personal GitHub account:

    - **"Personal access token was not revoked."** (`gh` then prints `  Revoke it at https://github.com/settings/tokens`): delete the token, as GitHub's [page on managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) sets out ("click your profile picture, then click **Settings**", "In the left sidebar, click **Developer settings**", "under **Personal access tokens**, click either **Fine-grained tokens** or **Tokens (classic)**", "To the right of the personal access token you want to delete, click **Delete**."): click the profile picture, then **Settings**; in the left sidebar, **Developer settings**; under **Personal access tokens**, **Tokens (classic)** (`https://github.com/settings/tokens`) or **Fine-grained tokens** (`https://github.com/settings/personal-access-tokens`), looking in both when unsure which kind the token was; to the right of the token used for this job, click **Delete**. The confirmation dialog is **Not documented**: its final button is the one that names deleting the token, not the one that cancels (check on the screen). **Expected:** the token is listed on neither page.
    - **"GitHub App token was not revoked."** (`gh` then prints "Revoke it through the app that issued it."): a user token, which starts `ghu_`, ends when the app's authorization is revoked, as GitHub's [page on reviewing and revoking authorization of GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-revoking-authorization-of-github-apps) sets out ("click your profile picture, then click **Settings**", "In the "Integrations" section of the sidebar, click **Applications**", "Click the **Authorized GitHub Apps** tab", "click **Revoke**"): click the profile picture, then **Settings**; in the "Integrations" section of the sidebar, **Applications** (`https://github.com/settings/applications`); the **Authorized GitHub Apps** tab; next to the app the sign-in went through, click **Revoke**. A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking the app's access, not the one that cancels (check on the screen). **Expected:** the app is no longer listed on the tab. An installation token, which starts `ghs_`, is not revoked from that page: if no app the sign-in went through is listed there, change nothing, stop and reply `check` in the session.
    - **"Authentication token was not revoked."**: change nothing, stop and reply `check` in the session.

    If the command exits with an error instead, the token was not revoked and is still stored: check the network and run the block again. If it fails again, revoke the GitHub CLI's OAuth token in the browser: open `https://github.com/settings/applications` (**Settings → Applications → Authorized OAuth Apps**); if **GitHub CLI** is listed, select the horizontal kebab icon (the **…** menu) next to it, then **Revoke** (GitHub: "click [the horizontal kebab icon], then click **Revoke**", GitHub's [page on reviewing authorized OAuth apps](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps)). A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking access for **GitHub CLI**, not the one that cancels. **Expected:** **GitHub CLI** is not listed. The local copy is then still stored: stop and reply `check` in the session; never use `--no-revoke` here (with it, `gh` warns "Authentication token was not revoked." and the token stays valid on GitHub; a token already revoked on GitHub, in the [GitHub CLI token](#github-cli-token) fix, is the one proposed exception, PENDING agent merge gate decision 23), and do not type `exit` until this step succeeds. If the login comes back empty, `gh` runs as if no account were named (`--user ""`): with one account signed in, it logs that account out, with the output above; with no sign-in at all, it prints `not logged in to any hosts` (it prints `not logged in to github.com` only when other hosts are signed in), and there is nothing to revoke, so go on to step 6; with several accounts, it prompts for one: choose the operator's login with the arrow keys and Enter. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

6. **Check that nothing is stored** (not logged); no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` and `hosts.yml: no token`. If a token is left, run step 5 again. Not verified: `gh` now requests expiring credentials by default ("By default, `gh` requests expiring credentials and refreshes them automatically. Use `--no-expiring` to prefer a non-expiring token", [`gh auth login` manual](https://cli.github.com/manual/gh_auth_login)), so the credential stored may be an access token with a refresh token, which this check may not catch (the decision 23 brief reads in `gh`'s source that the file keeps the pair under `refreshable_oauth_token`, which the `oauth_token` match also finds, but that a keyring keeps it under `gh:_refreshable:github.com`, which no step here looks at), and the `Token scopes` line (step 4) and the sign-out output (step 5) may differ from those shown; whether to pass `--no-expiring` is left to agent merge gate decision 23 (token storage), pending the operator. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)). Then type `exit`. **Expected:** the prompt returns to the operator's own account.

### Bitwarden API key

The key is kept only in the break-glass kit, never in the vault (decision log, 2026-12-27), so the fix ends with a refreshed kit and no Bitwarden item changes. The old key is checked to be refused **before** the old kit's copies are replaced, since they are then its only copy.

> [!IMPORTANT]
> This fix was rewritten on 2026-12-27 for the key's move out of the vault, and reordered after the verifier reviewed it the same day; it has not yet been carried out in this form. It goes through the verifier, as `AGENTS.md` requires, before it is followed.

1. **Keep a copy of the old kit:** in Firefox's `personal` profile, download the encrypted kit, `russetleaf-break-glass-kit.txt.gpg`, from the kit's Google Drive folder to `~/Downloads`, before anything is replaced; step 4 reads the old key from it. After a theft of the safe this cloud copy is the only one ([break-glass kit compromise runbook](break-glass-kit-compromise.md)).
2. **Revoke:** in the Bitwarden web app, signed in to the project's account, open **Settings → Security → Keys** and select **Rotate API Key**. Bitwarden: "Rotating your key will invalidate your previous key and all active sessions using that key"; only the `client_secret` changes, and the `client_id` "does not change". Bitwarden's documentation names no dialog after **Rotate API Key**: if one appears, follow it (a master password prompt takes the master password of the project's account, typed from memory), note its labels, and correct this step with them.
3. **Sign the CLI in with the new key:** select **View API key**, which asks for the master password of the project's account, typed from memory, and shows the `client_id` and the new `client_secret`. In the project's data folder, log the CLI out:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw logout
    unset BW_SESSION
    bw status | jq -r .status
    ```

    Expected: `You have logged out.`, then `unauthenticated`. Then, in a block of its own, since it prompts: `bw login --apikey` asks `? client_id:`, then `? client_secret:` (the CLI's own text, its prompts `client_id:` and `client_secret:` in [`apps/cli/src/auth/commands/login.command.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/auth/commands/login.command.ts), shown with the `?` its prompt library adds); paste each from the **View API key** dialog:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw login --apikey
    ```

    Expected: `You are logged in!`. Copy any harmless text, so the secret does not stay on the clipboard. Then check it, and unlock with `bw unlock` as above when Bitwarden is next needed ([workstation Bitwarden setup guide](../phase-1-russetleaf-dev/setup/workstation-bitwarden.md#part-2-the-cli)):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", .status'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `locked`. The new key **works**, as pasted from the page; step 5 checks the kit's copy.
4. **Check that the old key is refused,** read from the old kit downloaded in step 1 and tried in a throwaway data folder in memory, so the project's own sign-in is not touched and the key is never typed or shown. `gpg` opens a passphrase window, **Enter passphrase**: the kit passphrase, from memory:

    ```bash
    (
      kit="$(gpg --decrypt ~/Downloads/russetleaf-break-glass-kit.txt.gpg)"
      BW_CLIENTID="$(sed -n 's/^Bitwarden API key client_id: //p' <<<"${kit}" | tr -d '[:space:]')"
      BW_CLIENTSECRET="$(sed -n 's/^Bitwarden API key client_secret: //p' <<<"${kit}" | tr -d '[:space:]')"
      unset kit BW_SESSION
      export BW_CLIENTID BW_CLIENTSECRET
      export BITWARDENCLI_APPDATA_DIR="$(mktemp -d -p /dev/shm bw-key-check.XXXXXX)"
      [ -n "${BW_CLIENTSECRET}" ] && echo "Old client_secret read" || echo "Old client_secret NOT read"
      out="$(bw login --apikey --nointeraction 2>&1)" && echo "Old key: login accepted" || printf 'Old key: login refused: %s\n' "${out}"
      bw status | jq -r '"Old key: \(.status)"'
      bw logout >/dev/null 2>&1
      rm -rf "${BITWARDENCLI_APPDATA_DIR}"
    )
    rm ~/Downloads/russetleaf-break-glass-kit*.gpg
    ls -d /dev/shm/bw-key-check.* 2>&1
    ```

    Expected: `Old client_secret read`; `Old key: login refused: client_id or client_secret is incorrect. Try again.`; `Old key: unauthenticated`; then `No such file or directory`. If it prints `login accepted`, the old key still signs in: rotate again (step 2). Bitwarden may email the account about a log-in from a new device: expected.
5. **Put the new key in the kit:** refresh the break-glass kit, pasting the new `client_id` and `client_secret` from the **View API key** dialog at Part 2, step 2 of the [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md#part-2-the-kit-file-and-the-printed-copy) ("Add Bitwarden's own recovery details"), as that guide's [keeping the kit current](../phase-1-russetleaf-dev/setup/break-glass-kit.md#keeping-the-kit-current) sets out, which also checks the kit's copy; the refreshed kit replaces the old printed pages, which are shredded, and both cloud copies.

### Cloudflare API token `rl-onprem-opentofu`

1. **Revoke:** in the Cloudflare dashboard, **Manage account → Settings**, then, under **Account settings**, **Access management → Account API tokens** (Cloudflare's "Account API tokens" page: "Go to Manage account > Settings", then "go to Access management > Account API tokens"); next to the token, select the three-dot icon, then **Roll**, then **Confirm**, which "generate[s] a new API token" and invalidates the old value, or **Delete** to revoke it. Cloudflare documents **Roll** and **Confirm** only on its page for user tokens (**My Profile → API Tokens**); if the account token list differs, use the API's Roll Token or Delete Token for account tokens. **Expected:** after **Roll**, the new value shown once; after **Delete**, the token gone from the list.
2. **Replace:** after a roll, save the new value in the item; after a delete, create a new token as in the [Cloudflare Zero Trust setup guide](../phase-1-russetleaf-dev/setup/cloudflare-zero-trust.md#part-3-create-the-api-token-once) (Parts 3 and 4).
3. **Check:** run Part 4 of that guide, which finds the item and shows the new token **works** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)); then check that the **old token is refused**, read from the item's password history and sent in a header, never printed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Cloudflare russetleaf - rl-onprem-opentofu API token'
    bw sync
    item="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)]')"
    old="$(jq -r '(.[0].passwordHistory // [])[0].password // ""' <<<"${item}")"
    account_id="$(jq -r '.[0].fields[]? | select(.name == "Account ID") | .value' <<<"${item}")"
    [ -n "${old}" ] && printf 'Authorization: Bearer %s\n' "${old}" \
      | curl -s "https://api.cloudflare.com/client/v4/accounts/${account_id}/tokens/verify" --header @- | jq '{success}' \
      || echo "Old token not in the item's password history"
    unset n item old account_id
    ```

    Expected: `"success": false`, or an error; never `"success": true`. After a delete and a new item, the old token is not in the new item's history: Cloudflare's token list no longer shows it. Then search the account's audit log (**Manage account → Audit Logs**) for actions by the token since the leak: actor type `account`, with the token's ID.
4. **Move the reminder:** set `rl-reminder-renew-cloudflare-token` to a month before the new token's expiry date, as in the plan's [moving a dated reminder](../phase-1-russetleaf-dev/plan.md#moving-a-dated-reminder).

### The tunnel's token

The token lets anyone run a connector for the tunnel `rl-onprem` and so receive russetleaf.dev's traffic. A new tunnel replaces it, which also changes the DNS records' target; the site is down for the few minutes between the apply and cloudflared's restart.

1. **Check first** (read-only), with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`) and the operator's kubeconfig:

    ```bash
    git -C ~/GitHub/russetleaf-infra branch --show-current
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem sh -c '[ -n "${TF_VAR_state_passphrase}" ]' && echo "Passphrase set" || echo "Passphrase NOT set"
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem tofu -chdir="${HOME}/GitHub/russetleaf-infra/envs/onprem" state list | grep -E 'cloudflare_zero_trust_tunnel_cloudflared|tunnel_token'
    kubectl -n cloudflared get deployment cloudflared
    ```

    Expected: `main` (if not, commit or set aside the work in that clone, run `git -C ~/GitHub/russetleaf-infra switch main` and `git -C ~/GitHub/russetleaf-infra pull`, then run this step again); `Passphrase set` (if not, `direnv` prints the `.envrc`'s own error, such as an expired AWS sign-in, signed in again as in step 3 below); the tunnel `cloudflare_zero_trust_tunnel_cloudflared.this`, its configuration, the token's data source and `aws_secretsmanager_secret_version.tunnel_token` in the state; and the Deployment `cloudflared` with `READY` `2/2`.
2. **Stop cloudflared,** so the old tunnel has no connections when it is deleted:

    ```bash
    kubectl -n cloudflared scale deployment/cloudflared --replicas=0
    kubectl -n cloudflared get deployment cloudflared
    ```

    Expected: `deployment.apps/cloudflared scaled`, then `READY` `0/0` once the pods have stopped. The site is down from here until step 4.
3. **Revoke and replace** the tunnel with OpenTofu, in `russetleaf-infra/envs/onprem`, with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`) and signed in to AWS: if `aws sts get-caller-identity --profile rl-onprem-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set, which the AWS provider uses.

    Change to the folder, on a line of its own, so that direnv loads its `.envrc` (the state passphrase) when the prompt returns:

    ```bash
    cd ~/GitHub/russetleaf-infra/envs/onprem
    ```

    Then check whether the Bitwarden CLI is already unlocked in this terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. Unlock it only if it prints `Bitwarden LOCKED`, in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then load the Cloudflare token, the Cloudflare account's and zone's IDs, the operator's address, the Google OAuth client and the Slack webhook, without showing them. The exports must last in the terminal for the plan and the apply, so this block is copied on its own and not logged (a logged block runs in a child shell); it prints only `Syncing complete.`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    cf_item='Cloudflare russetleaf - rl-onprem-opentofu API token'
    export CLOUDFLARE_API_TOKEN="$(bw get password "${cf_item}")"
    export TF_VAR_cloudflare_account_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
    export TF_VAR_cloudflare_zone_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Zone ID") | .value')"
    export TF_VAR_operator_email="$(bw get username 'Google Workspace russetleaf - operator login')"
    export TF_VAR_google_oauth_client_id="$(bw get username 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_google_oauth_client_secret="$(bw get password 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_slack_onprem_alerts_webhook_url="$(bw get notes 'Slack russetleaf #rl-onprem-alerts - incoming webhook')"
    unset cf_item
    ```

    Then check that each is set, and initialize:

    ```bash
    for v in TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url; do
      [ -n "${!v}" ] && echo "${v} set" || echo "${v} EMPTY"
    done
    ls onprem.auto.tfvars
    tofu init
    ```

    Expected: each of the eight names followed by `set`; `onprem.auto.tfvars`; and `OpenTofu has been successfully initialized!`. Then plan the tunnel's replacement, save the plan as text for review, and check it with `tools/check_plan.py`, whose JSON input holds sensitive values in clear, so it is written to memory, never shown, and deleted at once:

    ```bash
    tofu plan -replace=cloudflare_zero_trust_tunnel_cloudflared.this -out=onprem.tfplan
    tofu show -no-color onprem.tfplan > /dev/shm/onprem-plan.txt
    tofu show -json onprem.tfplan > /dev/shm/onprem-plan.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/onprem-plan.json; rm -f /dev/shm/onprem-plan.json
    ```

    Expected: in the saved plan, the tunnel `cloudflare_zero_trust_tunnel_cloudflared.this` and its configuration replaced, the four `CNAME` records replaced or updated in place, and `aws_secretsmanager_secret_version.tunnel_token` replaced, since its `secret_string`, the new tunnel's token, is unknown until the apply and the AWS provider replaces a version whose `secret_string` changes; nothing else; then `0 problem(s)`. Then apply it; deleting the old tunnel ends its token:

    ```bash
    tofu apply onprem.tfplan
    rm onprem.tfplan /dev/shm/onprem-plan.txt
    ```

    Expected: `Apply complete!`, with the changes the plan showed.
4. **Put the new token in the cluster** and start cloudflared again. The apply has already written the new token to the Secrets Manager entry `rl/onprem/cloudflared/tunnel-token`. First check how the Secret is made:

    ```bash
    kubectl -n cloudflared get externalsecret cloudflared-tunnel-token -o name 2>/dev/null || echo "No ExternalSecret"
    ```

    If it prints `externalsecret.external-secrets.io/cloudflared-tunnel-token` ([improvement I1-106](../phase-1-russetleaf-dev/improvements.md) applied), sync it from the entry at once, never writing the Secret by hand:

    ```bash
    kubectl -n cloudflared annotate externalsecret cloudflared-tunnel-token force-sync="$(date +%s)" --overwrite
    sleep 15
    date -u +%Y-%m-%dT%H:%M:%SZ
    kubectl -n cloudflared get externalsecret cloudflared-tunnel-token -o jsonpath='{.status.refreshTime}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
    kubectl -n cloudflared scale deployment/cloudflared --replicas=2
    kubectl -n cloudflared rollout status deployment/cloudflared --timeout=120s
    ```

    Expected: `externalsecret.external-secrets.io/cloudflared-tunnel-token annotated`; the current time, then a refresh time less than a minute before it and `True`; `deployment.apps/cloudflared scaled`, then `deployment "cloudflared" successfully rolled out`. If it printed `No ExternalSecret`, put the token in the Secret from the state, in the same terminal:

    ```bash
    tofu output -raw tunnel_token \
      | kubectl -n cloudflared create secret generic cloudflared-tunnel-token --from-file=token=/dev/stdin \
          --dry-run=client -o yaml | kubectl replace -f -
    kubectl -n cloudflared scale deployment/cloudflared --replicas=2
    kubectl -n cloudflared rollout status deployment/cloudflared --timeout=120s
    ```

    Expected: `secret/cloudflared-tunnel-token replaced`, `deployment.apps/cloudflared scaled`, then `deployment "cloudflared" successfully rolled out`. Either way, then lock Bitwarden and clear the secrets from the shell, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    Expected: `Your vault is locked.`

5. **Check:** `https://russetleaf.dev` loads, and the Cloudflare dashboard shows the new tunnel healthy and no old one.

### External Secrets bootstrap key

The key of the IAM user `rl-onprem-external-secrets` in russetleaf-onprem reads every `rl/onprem/*` secret, the tunnel token and the Slack bot token among them, except its own entry under `rl/onprem/external-secrets/`, which its IAM policy denies. After a leak it is deactivated at once, before OpenTofu replaces it; on the 90-day schedule ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md)), step 2 is skipped. The key is created by OpenTofu (`aws_iam_access_key.cluster["external-secrets"]` in `russetleaf-infra/envs/onprem`), which writes it to the Secrets Manager secret `rl/onprem/external-secrets/aws-access-key`; the cluster's Secret `external-secrets-aws-key` is copied from there by hand (`platform/external-secrets/README.md` in `russetleaf-gitops`). The store's status does not show a revoked key: with a static key, External Secrets' check of the store only reads the Secret, so `kubectl get clustersecretstore external-secrets-aws` stays `Valid` while every `ExternalSecret` fails; the checks below use the key itself and the `ExternalSecret`s.

In the operator's own terminal, with the tunnel up (`nmcli connection up rl-onprem-vpn`), the operator's kubeconfig and an AWS sign-in: if `aws sts get-caller-identity --profile rl-onprem-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set.

1. **Check first** (read-only):

    ```bash
    aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    aws iam list-access-keys --profile rl-onprem-admin --user-name rl-onprem-external-secrets \
      --query 'AccessKeyMetadata[].[Status,CreateDate]' --output text
    kubectl get externalsecrets -A
    git -C ~/GitHub/russetleaf-infra branch --show-current
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem sh -c '[ -n "${TF_VAR_state_passphrase}" ]' && echo "Passphrase set" || echo "Passphrase NOT set"
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem tofu -chdir="${HOME}/GitHub/russetleaf-infra/envs/onprem" state list | grep aws_iam_access_key
    ```

    Expected:

    - `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_admin_<suffix>/<session name>`;
    - one key, `Active`, with its creation date;
    - every `ExternalSecret` `SecretSynced` `True`;
    - `main`, the branch the key's replacement is applied from (if not, commit or set aside the work in that clone and run `git -C ~/GitHub/russetleaf-infra switch main` and `git -C ~/GitHub/russetleaf-infra pull`, then run this step again);
    - `Passphrase set` (if not, `direnv` prints the `.envrc`'s own error, such as an expired AWS sign-in, or `direnv allow` has not been given for the folder);
    - five access keys, the instances of `aws_iam_access_key.cluster` for `db-backup`, `db-restore`, `external-secrets`, `k8s-audit-archive` and `loki` (six, with `db-physical-backup`, once the replica-recovery change built on 2026-12-27 is applied), of which this fix replaces only `aws_iam_access_key.cluster["external-secrets"]`.

    With two keys in IAM, a replacement was left half done: stop, and decide in the session which key the Secret holds before going on.

2. **Revoke:** deactivate the key the cluster's Secret holds (its `access-key` is the key's ID), then check that AWS refuses it, with the key read from the Secret into a child shell's environment, never shown. IAM is eventually consistent: if the check still prints the user's ARN, run the lines in parentheses again after a minute.

    ```bash
    old_id="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.access-key}' | base64 -d)"
    [ -n "${old_id}" ] && aws iam update-access-key --profile rl-onprem-admin --user-name rl-onprem-external-secrets \
      --access-key-id "${old_id}" --status Inactive && echo "Key deactivated" || echo "Key NOT deactivated"
    unset old_id
    aws iam list-access-keys --profile rl-onprem-admin --user-name rl-onprem-external-secrets \
      --query 'AccessKeyMetadata[].Status' --output text
    (
      AWS_ACCESS_KEY_ID="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.access-key}' | base64 -d)"
      AWS_SECRET_ACCESS_KEY="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.secret-access-key}' | base64 -d)"
      export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
      unset AWS_PROFILE AWS_SESSION_TOKEN
      aws sts get-caller-identity --region us-east-1 --query Arn --output text 2>&1 | sed -E 's/::[0-9]{12}:/::<account>:/'
    )
    ```

    Expected: `Key deactivated`; `Inactive`; then an error (usually `InvalidClientTokenId`; AWS does not document which code an inactive key returns), never `arn:aws:iam::<account>:user/rl-onprem-cluster/rl-onprem-external-secrets`. From here `ExternalSecret` refreshes fail, and the Secrets they made keep their values.

3. **Replace** the key with OpenTofu, in `russetleaf-infra/envs/onprem`. Change to the folder, on a line of its own, so that direnv loads its `.envrc` (the state passphrase) when the prompt returns:

    ```bash
    cd ~/GitHub/russetleaf-infra/envs/onprem
    ```

    Then check whether the Bitwarden CLI is already unlocked in this terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. Unlock it only if it prints `Bitwarden LOCKED`, in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then load the Cloudflare token, the Cloudflare account's and zone's IDs, the operator's address, the Google OAuth client and the Slack webhook, without showing them. The exports must last in the terminal for the plan and the apply, so this block is copied on its own and not logged (a logged block runs in a child shell); it prints only `Syncing complete.`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    cf_item='Cloudflare russetleaf - rl-onprem-opentofu API token'
    export CLOUDFLARE_API_TOKEN="$(bw get password "${cf_item}")"
    export TF_VAR_cloudflare_account_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
    export TF_VAR_cloudflare_zone_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Zone ID") | .value')"
    export TF_VAR_operator_email="$(bw get username 'Google Workspace russetleaf - operator login')"
    export TF_VAR_google_oauth_client_id="$(bw get username 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_google_oauth_client_secret="$(bw get password 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_slack_onprem_alerts_webhook_url="$(bw get notes 'Slack russetleaf #rl-onprem-alerts - incoming webhook')"
    unset cf_item
    ```

    Then check that each is set, and initialize:

    ```bash
    for v in TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url; do
      [ -n "${!v}" ] && echo "${v} set" || echo "${v} EMPTY"
    done
    ls onprem.auto.tfvars
    tofu init
    ```

    Expected: each of the eight names followed by `set`; `onprem.auto.tfvars`; and `OpenTofu has been successfully initialized!`. Then plan the key's replacement, save the plan as text for review, and check it with `tools/check_plan.py`, whose JSON input holds sensitive values in clear, so it is written to memory, never shown, and deleted at once:

    ```bash
    tofu plan -replace='aws_iam_access_key.cluster["external-secrets"]' -out=onprem.tfplan
    tofu show -no-color onprem.tfplan > /dev/shm/onprem-plan.txt
    tofu show -json onprem.tfplan > /dev/shm/onprem-plan.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/onprem-plan.json; rm -f /dev/shm/onprem-plan.json
    ```

    Expected: in the saved plan, two resources replaced and nothing else: `aws_iam_access_key.cluster["external-secrets"]`, created before it is destroyed, and `aws_secretsmanager_secret_version.external_secrets_key`, which the AWS provider replaces when `secret_string` changes (the old version stays in Secrets Manager as `AWSPREVIOUS`); then `0 problem(s)`. Then apply it:

    ```bash
    tofu apply onprem.tfplan
    rm onprem.tfplan /dev/shm/onprem-plan.txt
    aws iam list-access-keys --profile rl-onprem-admin --user-name rl-onprem-external-secrets \
      --query 'AccessKeyMetadata[].[Status,CreateDate]' --output text
    ```

    Expected: `Apply complete! Resources: 2 added, 0 changed, 2 destroyed.`; then one key, `Active`, created today. The apply deletes the old key, inactive or not. Then check that the old key, still in the cluster's Secret, is refused; on the 90-day schedule this is the first check of it:

    ```bash
    (
      AWS_ACCESS_KEY_ID="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.access-key}' | base64 -d)"
      AWS_SECRET_ACCESS_KEY="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.secret-access-key}' | base64 -d)"
      export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
      unset AWS_PROFILE AWS_SESSION_TOKEN
      aws sts get-caller-identity --region us-east-1 --query Arn --output text 2>&1 | sed -E 's/::[0-9]{12}:/::<account>:/'
    )
    ```

    Expected: an error (usually `InvalidClientTokenId`), never the user's ARN; if the ARN appears, run it again after a minute. On the schedule, `ExternalSecret` refreshes fail from the apply until step 4. Then lock Bitwarden and clear the secrets from the shell, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    Expected: `Your vault is locked.`

4. **Put the new key in the cluster,** piped from Secrets Manager so it never reaches a file, the screen or a command line, then sync every `ExternalSecret` at once rather than at its next refresh. `kubectl replace` keeps the key out of the `last-applied-configuration` annotation that a client-side `kubectl apply` adds:

    ```bash
    key="$(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
      --secret-id rl/onprem/external-secrets/aws-access-key --query SecretString --output text)" \
      && [ -n "$(jq -r '.access_key_id // empty' <<<"${key}")" ] \
      && [ -n "$(jq -r '.secret_access_key // empty' <<<"${key}")" ] \
      && kubectl -n external-secrets create secret generic external-secrets-aws-key \
        --from-file=access-key=<(jq -j '.access_key_id' <<<"${key}") \
        --from-file=secret-access-key=<(jq -j '.secret_access_key' <<<"${key}") \
        --dry-run=client -o yaml | kubectl replace -f - \
      && echo "Key saved" || echo "Key not saved"
    unset key
    kubectl get externalsecrets -A -o json \
      | jq -r '.items[] | "\(.metadata.namespace) \(.metadata.name)"' \
      | while read -r ns name; do kubectl -n "${ns}" annotate externalsecret "${name}" force-sync="$(date +%s)" --overwrite; done
    ```

    Expected: `secret/external-secrets-aws-key replaced`, `Key saved`, and one `annotated` line for each `ExternalSecret`.

5. **Check that the new key works:** the check of step 2, now with the new key, and every `ExternalSecret` synced:

    ```bash
    (
      AWS_ACCESS_KEY_ID="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.access-key}' | base64 -d)"
      AWS_SECRET_ACCESS_KEY="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.secret-access-key}' | base64 -d)"
      export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
      unset AWS_PROFILE AWS_SESSION_TOKEN
      aws sts get-caller-identity --region us-east-1 --query Arn --output text 2>&1 | sed -E 's/::[0-9]{12}:/::<account>:/'
    )
    kubectl get clustersecretstore external-secrets-aws
    kubectl get externalsecrets -A
    ```

    Expected: `arn:aws:iam::<account>:user/rl-onprem-cluster/rl-onprem-external-secrets`; the store `Valid` `True`; and every `ExternalSecret` `SecretSynced` `True`, its `LAST SYNC` an age shorter than the time since step 4. An `ExternalSecret` still `SecretSyncedError` after a minute is examined with `kubectl -n <namespace> describe externalsecret <name>`. The time from step 2 (on the schedule, from the apply in step 3) to step 4 is how long refreshes failed, recorded with the fix.

6. **Then investigate,** as [Checks](#checks) step 4 says, searching CloudTrail's event history in russetleaf-onprem by the user rather than by one key's ID, so that the old key and the new one are both covered, from the time the key was exposed, and counting the calls by address, action and result. First enter that time, in UTC, such as `2026-12-20T00:00:00Z`, at the prompt `Start time (UTC):`, in a block of its own, not logged, since `read` waits for the answer and the next pasted line would become it:

    ```bash
    read -r -p 'Start time (UTC): ' start
    ```

    Then:

    ```bash
    for r in us-east-1 us-west-2; do
      echo "== ${r}"
      aws cloudtrail lookup-events --profile rl-onprem-admin --region "${r}" \
        --lookup-attributes AttributeKey=Username,AttributeValue=rl-onprem-external-secrets \
        --start-time "${start}" --query 'Events[].CloudTrailEvent' --output json \
        | jq -r '.[] | fromjson | "\(.sourceIPAddress) \(.eventName) \(.errorCode // "ok")"' | sort | uniq -c
    done
    ```

    (`start` is left set: an `unset` in this logged block would not reach the terminal, and the value is a time, not a secret.) Expected: under each Region's heading, lines of a count, an address, an action and a result. The cluster's calls (`GetSecretValue` and `DescribeSecret`, `ok`) come from the on-premises network's public address, and the checks of steps 2, 3 and 5 (`GetCallerIdentity`) may appear from the workstation's. Any other address, or reads of secrets that no `ExternalSecret` names, show use by someone else; every secret the key could read since the leak began is then treated as leaked too, and replaced by its own fix.

    The loop covers only `us-east-1` and `us-west-2`, because the `RestrictRegions` SCP denies `cloudtrail:LookupEvents`, like every action not on its list, in every other Region, the operator's roles included. A call the leaked key made in another Region was refused by the same SCP, and is recorded in that Region's event history and in the organization trail `rl-org-trail`. Then search the organization trail's logs, for every Region, with `start` still set from this step, as [searching the organization trail in every Region](#searching-the-organization-trail-in-every-region) sets out, whose block already names `rl-onprem-external-secrets` and `rl-onprem-admin`.
7. **Move the reminder:** set `rl-reminder-rotate-iam-keys` to two weeks before the next due date, 90 days from today, as in the plan's [moving a dated reminder](../phase-1-russetleaf-dev/plan.md#moving-a-dated-reminder).

### Database backup and restore keys

The keys of the IAM users `rl-onprem-db-backup` (lists and writes the backup bucket, never reads or deletes) and `rl-onprem-db-restore` (lists and reads it), in russetleaf-onprem. Both can use the backup KMS key, so a leaked restore key exposes the dumps, which hold commenters' email addresses and the users' password hashes; a leaked backup key can only add objects. Each is created by OpenTofu (`aws_iam_access_key.cluster["db-backup"]` and `["db-restore"]` in `russetleaf-infra/envs/onprem`), which writes it to the Secrets Manager secret `rl/onprem/wordpress/db-backup-access-key` or `rl/onprem/wordpress/db-restore-access-key` (`aws_secretsmanager_secret_version.db_keys`); the cluster reads the backup key through the `ExternalSecret` `mariadb-backup-s3` in `wordpress`, refreshed hourly, and the restore key only during a restore, through `mariadb-restore-s3`. After a leak the key is deactivated at once; on the 90-day schedule ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md)), step 2 is skipped. The steps name the key in the shell variable `job`, set in step 1 to `db-backup` or `db-restore`.

In the operator's own terminal, with the tunnel up (`nmcli connection up rl-onprem-vpn`), the operator's kubeconfig and an AWS sign-in: if `aws sts get-caller-identity --profile rl-onprem-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set.

1. **Choose the key and check first** (read-only). Set `job` to the key being replaced, `db-backup` or `db-restore`, on a line of its own, then run the checks:

    ```bash
    job=db-backup
    ```

    ```bash
    aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    aws iam list-access-keys --profile rl-onprem-admin --user-name "rl-onprem-${job}" \
      --query 'AccessKeyMetadata[].[Status,CreateDate]' --output text
    kubectl -n wordpress get externalsecrets
    git -C ~/GitHub/russetleaf-infra branch --show-current
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem sh -c '[ -n "${TF_VAR_state_passphrase}" ]' && echo "Passphrase set" || echo "Passphrase NOT set"
    ```

    Expected: the `admin` role's ARN; one key, `Active`, with its creation date; `mariadb-backup-s3` `SecretSynced` (and no `mariadb-restore-s3` outside a restore); `main` (if not, commit or set aside the work in that clone, `git -C ~/GitHub/russetleaf-infra switch main` and `git -C ~/GitHub/russetleaf-infra pull`, then this step again); `Passphrase set`. With two keys in IAM, a replacement was left half done: stop, and decide in the session which key is in use.

2. **Revoke:** deactivate the user's one key, read from IAM, and check that IAM shows it inactive:

    ```bash
    old_id="$(aws iam list-access-keys --profile rl-onprem-admin --user-name "rl-onprem-${job}" --query 'AccessKeyMetadata[0].AccessKeyId' --output text)"
    [ -n "${old_id}" ] && aws iam update-access-key --profile rl-onprem-admin --user-name "rl-onprem-${job}" \
      --access-key-id "${old_id}" --status Inactive && echo "Key deactivated" || echo "Key NOT deactivated"
    unset old_id
    aws iam list-access-keys --profile rl-onprem-admin --user-name "rl-onprem-${job}" --query 'AccessKeyMetadata[].Status' --output text
    ```

    Expected: `Key deactivated`, then `Inactive`. From here a backup (or restore) with the old key fails; `MariaDBBackupTooOld` fires if one is missed for 7 hours.

3. **Replace** the key with OpenTofu, in `russetleaf-infra/envs/onprem`. Change to the folder, on a line of its own, so that direnv loads its `.envrc` when the prompt returns:

    ```bash
    cd ~/GitHub/russetleaf-infra/envs/onprem
    ```

    Then check whether the Bitwarden CLI is already unlocked in this terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    Unlock it only if it prints `Bitwarden LOCKED`, in a block of its own, since `bw unlock` asks for `Master password`: the Bitwarden master password of the project's account, typed from memory:

    ```bash
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then load the Cloudflare token, the Cloudflare account's and zone's IDs, the operator's address, the Google OAuth client and the Slack webhook, without showing them, and initialize:

    ```bash
    bw sync
    cf_item='Cloudflare russetleaf - rl-onprem-opentofu API token'
    export CLOUDFLARE_API_TOKEN="$(bw get password "${cf_item}")"
    export TF_VAR_cloudflare_account_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
    export TF_VAR_cloudflare_zone_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Zone ID") | .value')"
    export TF_VAR_operator_email="$(bw get username 'Google Workspace russetleaf - operator login')"
    export TF_VAR_google_oauth_client_id="$(bw get username 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_google_oauth_client_secret="$(bw get password 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_slack_onprem_alerts_webhook_url="$(bw get notes 'Slack russetleaf #rl-onprem-alerts - incoming webhook')"
    unset cf_item
    for v in TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url; do
      [ -n "${!v}" ] && echo "${v} set" || echo "${v} EMPTY"
    done
    ls onprem.auto.tfvars
    tofu init
    ```

    Expected: each of the eight names followed by `set`; `onprem.auto.tfvars`; and `OpenTofu has been successfully initialized!`. Then plan the key's replacement, save the plan as text for review, and check it with `tools/check_plan.py`, whose JSON input holds sensitive values in clear, so it is written to memory, never shown, and deleted at once:

    ```bash
    tofu plan -replace="aws_iam_access_key.cluster[\"${job}\"]" -out=onprem.tfplan
    tofu show -no-color onprem.tfplan > /dev/shm/onprem-plan.txt
    tofu show -json onprem.tfplan > /dev/shm/onprem-plan.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/onprem-plan.json; rm -f /dev/shm/onprem-plan.json
    ```

    Expected: in the saved plan, two resources replaced and nothing else: `aws_iam_access_key.cluster["<job>"]` and `aws_secretsmanager_secret_version.db_keys["<job>"]` (the old version stays as `AWSPREVIOUS`); then `0 problem(s)`. Then apply it, check IAM, lock Bitwarden and clear the shell:

    ```bash
    tofu apply onprem.tfplan
    rm onprem.tfplan /dev/shm/onprem-plan.txt
    aws iam list-access-keys --profile rl-onprem-admin --user-name "rl-onprem-${job}" \
      --query 'AccessKeyMetadata[].[Status,CreateDate]' --output text
    bw lock
    unset BW_SESSION TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    Expected: `Apply complete! Resources: 2 added, 0 changed, 2 destroyed.`; one key, `Active`, created today; `Your vault is locked.`

4. **The cluster takes the new key:** for `db-backup`, sync `mariadb-backup-s3` now rather than at its hourly refresh, then run a backup by hand; for `db-restore`, nothing in the cluster holds the key outside a restore:

    ```bash
    [ "${job}" = db-backup ] && kubectl -n wordpress annotate externalsecret mariadb-backup-s3 force-sync="$(date +%s)" --overwrite
    [ "${job}" = db-backup ] && b="wordpress-6h-manual-$(date -u +%Y%m%d%H%M)" \
      && kubectl -n wordpress create job --from=cronjob/wordpress-6h "${b}" \
      && kubectl -n wordpress wait "job/${b}" --for=condition=Complete --timeout=600s
    unset b job
    ```

    Expected, for `db-backup`: `annotated`, the Job `created`, and `condition met`; for `db-restore`, no output. A Job that fails is examined with [`MariaDBBackupTooOld`'s runbook](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/MariaDBBackupTooOld.md).

5. **Then investigate** as [Checks](#checks) step 4 says, with the External Secrets key's CloudTrail search (its step 6) and the user name `rl-onprem-db-backup` or `rl-onprem-db-restore`. For the restore key, `GetObject` calls from any address but the on-premises network's mean the dumps were read: follow the personal-data breach runbook.

### Grafana admin password

The password is behind Cloudflare Access, so using it also needs a one-time PIN sent to the operator's address; replacing it is enough.

1. **Replace:** in Bitwarden, open the item `rl-onprem - Grafana admin login`, select **Edit**, generate a new password ([account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases): 24 characters, `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), and **Save**. **Check the item** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): searched by name, exactly one item is found, with **Username** `admin`, the new password, and the old one under **Password history**.
2. **Put it in the cluster** and restart Grafana, which reads it only when it starts, piped from Bitwarden so it is never on a command line. First check how the Secret is made:

    ```bash
    kubectl -n monitoring get externalsecret monitoring-grafana-admin -o name 2>/dev/null || echo "No ExternalSecret"
    ```

    If it prints `externalsecret.external-secrets.io/monitoring-grafana-admin` ([improvement I1-106](../phase-1-russetleaf-dev/improvements.md) applied), write the item's user name and new password to the entry `rl/onprem/monitoring/grafana-admin` as JSON, sync the `ExternalSecret` and restart Grafana, signed in to AWS as in the introduction to these fixes:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    item="$(bw get item 'rl-onprem - Grafana admin login')" \
      && jq -e '(.login.username // "") != "" and (.login.password // "") != ""' <<<"${item}" >/dev/null \
      && jq -cj '{"admin-user": .login.username, "admin-password": .login.password}' <<<"${item}" \
      | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id rl/onprem/monitoring/grafana-admin --secret-string file:///dev/stdin --query Name --output text \
      || echo "Password NOT saved"
    unset item
    kubectl -n monitoring annotate externalsecret monitoring-grafana-admin force-sync="$(date +%s)" --overwrite
    sleep 15
    date -u +%Y-%m-%dT%H:%M:%SZ
    kubectl -n monitoring get externalsecret monitoring-grafana-admin -o jsonpath='{.status.refreshTime}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
    kubectl -n monitoring rollout restart deployment/monitoring-grafana
    kubectl -n monitoring rollout status deployment/monitoring-grafana --timeout=180s
    ```

    Expected: `Syncing complete.`; `rl/onprem/monitoring/grafana-admin` and no `NOT saved`; `externalsecret.external-secrets.io/monitoring-grafana-admin annotated`; the current time, then a refresh time less than a minute before it and `True`; `deployment.apps/monitoring-grafana restarted`, then `deployment "monitoring-grafana" successfully rolled out`. If it printed `No ExternalSecret`, put it in the Secret instead:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    pw="$(bw get password 'rl-onprem - Grafana admin login')" && [ -n "${pw}" ] \
      && printf '%s' "${pw}" | kubectl -n monitoring create secret generic monitoring-grafana-admin \
           --from-literal=admin-user=admin --from-file=admin-password=/dev/stdin \
           --dry-run=client -o yaml | kubectl replace -f - \
      && echo "Password saved" || echo "Password not saved"
    unset pw
    kubectl -n monitoring rollout restart deployment/monitoring-grafana
    kubectl -n monitoring rollout status deployment/monitoring-grafana --timeout=180s
    ```

    Expected: `secret/monitoring-grafana-admin replaced`, `Password saved`, `deployment.apps/monitoring-grafana restarted`, then `deployment "monitoring-grafana" successfully rolled out`.

3. **Check that the new password works and the old one is refused** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): sign in at `https://monitoring.russetleaf.dev`, which asks, in order, for Cloudflare Access's one-time PIN, sent to the operator's address and read from that mailbox, then Grafana's user name, `admin`, and its password, copied from the item `rl-onprem - Grafana admin login`; sign out, and sign in with the old one, copied from the item's **Password history**, which Grafana refuses.

### Heartbeat URL

Anyone with the URL can report the cluster alive, which would hide an outage. A check's URL cannot be changed, so a new check replaces it.

1. **Replace:** in healthchecks.io, create the check again as in the [Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-6-the-heartbeat-check-rl-onprem-alertmanager), and save its URL in the item `Healthchecks.io russetleaf - rl-onprem alertmanager ping URL`, checked as that guide's Part 6 checks it (found by name, and the same URL as the new check's **How To Ping**) ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)).
2. **Put it in the cluster,** piped from Bitwarden. First check how the Secret is made:

    ```bash
    kubectl -n monitoring get externalsecret monitoring-heartbeat-url -o name 2>/dev/null || echo "No ExternalSecret"
    ```

    If it prints `externalsecret.external-secrets.io/monitoring-heartbeat-url` ([improvement I1-106](../phase-1-russetleaf-dev/improvements.md) applied), write the new URL to the entry `rl/onprem/monitoring/heartbeat-url` and sync the `ExternalSecret`, signed in to AWS as in the introduction to these fixes:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    url="$(bw get password 'Healthchecks.io russetleaf - rl-onprem alertmanager ping URL')" && [ -n "${url}" ] \
      && printf '%s' "${url}" | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id rl/onprem/monitoring/heartbeat-url --secret-string file:///dev/stdin --query Name --output text \
      || echo "URL NOT saved"
    unset url
    kubectl -n monitoring annotate externalsecret monitoring-heartbeat-url force-sync="$(date +%s)" --overwrite
    sleep 15
    date -u +%Y-%m-%dT%H:%M:%SZ
    kubectl -n monitoring get externalsecret monitoring-heartbeat-url -o jsonpath='{.status.refreshTime}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
    ```

    Expected: `Syncing complete.`; `rl/onprem/monitoring/heartbeat-url` and no `NOT saved`; `externalsecret.external-secrets.io/monitoring-heartbeat-url annotated`; the current time, then a refresh time less than a minute before it and `True`. If it printed `No ExternalSecret`, put it in the Secret instead:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    url="$(bw get password 'Healthchecks.io russetleaf - rl-onprem alertmanager ping URL')" && [ -n "${url}" ] \
      && printf '%s' "${url}" | kubectl -n monitoring create secret generic monitoring-heartbeat-url \
           --from-file=url=/dev/stdin --dry-run=client -o yaml | kubectl replace -f - \
      && echo "URL saved" || echo "URL not saved"
    unset url
    ```

    Expected: `secret/monitoring-heartbeat-url replaced` and `URL saved`. Either way, Alertmanager reads the file on each notification, and the kubelet updates the mounted Secret within its sync period (one minute by default) plus a short delay.
3. **Revoke:** once the new check shows **up**, delete the old one (its page, **Danger Zone**, **Remove**, then **Remove** in the dialog); its URL then finds no check. **Check that the old URL is refused,** read from the item's password history, never printed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Healthchecks.io russetleaf - rl-onprem alertmanager ping URL'
    old="$(bw list items --search "${n}" | jq -r --arg n "${n}" '.[] | select(.name == $n) | (.passwordHistory // [])[0].password // ""')"
    [ -n "${old}" ] && printf 'url = "%s"\n' "${old}" | curl -s -o /dev/null -w 'Old URL: HTTP %{http_code}\n' -K - \
      || echo "Old URL not in the item's password history"
    unset n old
    ```

    Expected: `Old URL: HTTP 404`: no check answers to it.

### Git signing key

The key file is `~/.ssh/id_ed25519_russetleaf_git_signing`, its passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`, registered as a signing key on GitHub and GitLab ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5).

1. **Keep the old public key** in memory, for the check in step 5 that it is refused, and remove the old key from the SSH agent (public keys only; nothing secret is copied):

    ```bash
    cp ~/.ssh/id_ed25519_russetleaf_git_signing.pub /dev/shm/rl-old-signing-key.pub
    ssh-add -d ~/.ssh/id_ed25519_russetleaf_git_signing.pub 2>&1
    cut -d' ' -f1,3- /dev/shm/rl-old-signing-key.pub
    ```

    **Expected:** `Identity removed: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing.pub (<hostname> russetleaf git signing)` (or `Could not remove identity`, when it was not loaded), then `ssh-ed25519 <hostname> russetleaf git signing`.
2. **Revoke:** on GitHub, the avatar, then **Settings → SSH and GPG keys**, and **Delete** the signing key in its list of keys (under **Signing keys**). GitHub keeps the **Verified** mark on commits it verified before, including any signed with the leaked key before the deletion, so check the commits made since the leak. On GitLab, the avatar, then **Edit profile → Access → SSH keys**, select **Revoke** next to the key, then **Revoke** in the dialog: GitLab then marks every commit the key signed as **Unverified**, which is the point after a leak (**Remove** would leave them verified). **Expected:** GitHub lists no key under **Signing keys**, and GitLab's **SSH keys** page no longer lists `<hostname> russetleaf git signing`.
3. **Replace the passphrase in Bitwarden, then create the new key:** in the Bitwarden desktop app, open the item `rl-onprem-ws01 - RussetLeaf Git signing key`, select **Edit**, generate a new [passphrase](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) in its **Password** (six words, separated by `-`, capitalized, with a number), and **Save**; the old one stays under **Password history**. Then check that the item is **found** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)), with the CLI unlocked as at the top of [Fixes](#fixes):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    n='rl-onprem-ws01 - RussetLeaf Git signing key'
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "password: \(if (.login.password // "") == "" then "empty" else "set" end); password history: \((.passwordHistory // []) | length)")'
    ```

    **Expected:** `Syncing complete.`, `1 item(s) named rl-onprem-ws01 - RussetLeaf Git signing key`, then `password: set; password history: <n>`, where `<n>` is at least `1`. Then delete the old key and create the new one; `ssh-keygen` asks `Enter passphrase (empty for no passphrase):` and `Enter same passphrase again:`: the new passphrase, copied from the item's **Password**:

    ```bash
    rm ~/.ssh/id_ed25519_russetleaf_git_signing ~/.ssh/id_ed25519_russetleaf_git_signing.pub
    ssh-keygen -t ed25519 -C "$(hostname) russetleaf git signing" -f ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Your identification has been saved in /home/<user>/.ssh/id_ed25519_russetleaf_git_signing`, and the public key saved beside it. The passphrase **works** when the key unlocks with it, copied from the item:

    ```bash
    ssh-keygen -y -f ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** it asks `Enter passphrase:`, then prints a line starting `ssh-ed25519`.
4. **Register the new key and trust it locally:** print it with `cat ~/.ssh/id_ed25519_russetleaf_git_signing.pub` and copy the whole line. On GitHub, the avatar, **Settings → SSH and GPG keys → New SSH key**, the **Title** `<hostname> russetleaf git signing`, the key type for **signing**, the line in **Key**, then **Add SSH key**. On GitLab, the avatar, **Edit profile → Access → SSH keys → Add new key**, the line in **Key**, the same **Title**, **Usage type** **Signing**, the **Expiration date** cleared, then **Add key**. **Expected:** GitHub lists the new key under **Signing keys**, and GitLab lists it with the usage type **Signing** and no expiry date. Then replace the old key's line in `~/.config/git/allowed_signers` with the new key, and load the new key into the agent; `ssh-add` asks `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`: the new passphrase, from the same item:

    ```bash
    old="$(cut -d' ' -f2 /dev/shm/rl-old-signing-key.pub)"
    new="$(cut -d' ' -f1,2 ~/.ssh/id_ed25519_russetleaf_git_signing.pub)"
    email="$(git config --file ~/.config/git/russetleaf.gitconfig user.email)"
    grep -v -F "${old}" ~/.config/git/allowed_signers > /dev/shm/rl-allowed-signers && printf '%s namespaces="git" %s\n' "${email}" "${new}" >> /dev/shm/rl-allowed-signers && mv /dev/shm/rl-allowed-signers ~/.config/git/allowed_signers
    echo "old key lines: $(grep -c -F "${old}" ~/.config/git/allowed_signers), new key lines: $(grep -c -F "${new#* }" ~/.config/git/allowed_signers)"
    ```

    **Expected:** `old key lines: 0, new key lines: 1`. Then, on its own, since it prompts:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`.
5. **Check that the new key works and the old one is refused:** in a RussetLeaf repo, sign an empty test commit on a throwaway branch, verify it, and print the fingerprints of the new and old keys, in the operator's own terminal; the branch is deleted, never pushed:

    ```bash
    cd ~/GitHub/russetleaf-docs
    start="$(git branch --show-current)"
    git switch -c pm-signing-key-check >/dev/null 2>&1 && git commit --allow-empty -S -m "Signing key check (not pushed)" >/dev/null && git verify-commit HEAD 2>&1 | grep -E 'Good|BAD|No principal'
    git switch "${start}" >/dev/null 2>&1 && git branch -D pm-signing-key-check
    echo "new key: $(ssh-keygen -lf ~/.ssh/id_ed25519_russetleaf_git_signing.pub | cut -d' ' -f2)"
    echo "old key: $(ssh-keygen -lf /dev/shm/rl-old-signing-key.pub | cut -d' ' -f2)"
    ```

    **Expected:** a line starting `Good` and naming the Workspace address and `ED25519 key SHA256:<fingerprint>`, which shows the new key **works**; `Deleted branch pm-signing-key-check`; then `new key: SHA256:<fingerprint>` and `old key: SHA256:<fingerprint>`, two different values; keep them on screen. Then compare them with the signing keys GitHub holds, from the `rl-operator` terminal, opened and checked by steps 1 and 2 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator). Sign it in with this command in place of step 3's, since it adds the scope `read:ssh_signing_key`, which the `gh api` call needs ("OAuth app tokens and personal access tokens (classic) need the read:ssh_signing_key scope to use this endpoint", [REST API endpoints for SSH signing keys](https://docs.github.com/en/rest/users/ssh-signing-keys)); the block is its own and not logged, for the reason step 3 gives:

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web --scopes read:ssh_signing_key
    ```

    **Expected:** the one-time code and the browser steps of step 3, with the same output, ending `✓ Logged in as` the operator's login. Then check the sign-in by step 4, whose `Token scopes` line lists `read:ssh_signing_key` with `repo`, `read:org` and `gist`. `gh auth status` prints that line only for a token that starts `ghp_` or `gho_`; if it is absent, the next block's `gh api` call is the check: a count means the scope was granted, and an error from `gh api` instead means it was not (sign out by step 5 and stop). Then, in that terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

    ```bash
    echo "GitHub signing keys: $(gh api user/ssh_signing_keys --jq 'length')"
    gh api user/ssh_signing_keys --jq '.[].key' | while read -r k; do ssh-keygen -lf - <<<"${k}" | cut -d' ' -f2; done
    ```

    **Expected:** `GitHub signing keys: 1`, then one `SHA256:<fingerprint>` line, the same as the operator's terminal showed for `new key:` and not the one for `old key:`: GitHub no longer holds the old key, so a commit it signs is not shown as **Verified**, and the local `allowed_signers` no longer trusts it, so the old key is **refused**. Only the keys' fingerprints, which are public, are compared by eye. Then sign out, by steps 5 and 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator), and, in the operator's own terminal, delete the old key's copy:

    ```bash
    rm /dev/shm/rl-old-signing-key.pub
    ```

    **Expected:** no output.

### GitHub CLI token

> [!IMPORTANT]
> **Rewritten on 2026-12-31 and not yet run:** under the [agent merge gate spec](../specs/phase-1/agent-merge-gate.md)'s decision 11 (answered D on 2026-12-30), no `gh` token is kept between jobs: `rl-operator` signs in for each by-hand job and out at its end, and the operator's own account keeps no sign-in. A leaked token is one that a job's sign-out did not revoke, or one taken while a job ran, so the fix revokes every **GitHub CLI** authorization and checks that none is left; there is nothing to replace, since the next job signs in again. The verifier checks the **Authorized OAuth Apps** click path before this fix is used.

1. **Revoke:** on GitHub, open `https://github.com/settings/applications` (the avatar, then **Settings → Applications → Authorized OAuth Apps**); next to **GitHub CLI**, select the horizontal kebab icon (the **…** menu), then **Revoke** (GitHub: "click [the horizontal kebab icon], then click **Revoke**", GitHub's [page on reviewing authorized OAuth apps](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps)). A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking access for **GitHub CLI**, not the one that cancels. **Expected:** **GitHub CLI** is gone from **Authorized OAuth Apps**. That page does not say which of GitHub CLI's tokens the revocation ends (not documented); the check that the leaked token is **refused** is that no **GitHub CLI** authorization is left, and that step 2 finds no token still signed in. If **GitHub CLI** is not listed, no token is authorized: go on to step 2. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).
2. **Check `rl-operator`:** open its terminal by steps 1 and 2 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator), without signing in (not logged, the interim until decision 27 is answered; the operator reports the result in the reply). **Expected:** step 2's `You are not logged into any GitHub hosts. To log in, run: gh auth login`. If `gh` reports a sign-in instead (a job that was not signed out), carry out steps 5 and 6. Step 1 has already revoked that token, so step 5's sign-out may exit with an error when it tries to revoke it again. **PENDING: clearing the revoked token locally with `--no-revoke` is not settled.** The [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#a-rare-gh-job-in-rl-operator)'s Part 7, step 6 says "do not use `--no-revoke`"; this exception to it is part of agent merge gate decision 23 (how `rl-operator`'s token is stored and checked after sign-out), pending the operator, and is not carried out until that decision allows it or the operator approves it in the session. The proposed block clears the token the way `gh` documents: "Use `--no-revoke` for local-only logout, without a network request." ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)); it still warns that the token was not revoked, which would be expected here, since step 1 revoked it. Read the login from step 2's `gh auth status` line and type it in place of `<login>`, in a block of its own and not logged:

    ```bash
    gh auth logout --hostname github.com --user <login> --no-revoke
    ```

    **Expected:** the warning that the token was not revoked, and the account logged out (the exact lines are on screen; not in the manual); then step 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator) shows `hosts.yml: no token`. If decision 23 allows it, `--no-revoke` is used only here, after step 1's revocation, never in a job's own sign-out. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)). If `gh` reports no sign-in, type `exit`. **Expected:** the prompt back in the operator's own account.
3. **Check the operator's own account,** in the operator's own terminal; no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    secret-tool lookup service gh:github.com >/dev/null 2>&1 && echo "login keyring: gh token FOUND" || echo "login keyring: no gh token"
    env | grep -cE '^(GH_TOKEN|GITHUB_TOKEN|GH_ENTERPRISE_TOKEN)='
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login`, `login keyring: no gh token` and `0`, as the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md)'s Part 7 leaves the account. If the keyring holds a token, run `gh auth logout --hostname github.com` in the operator's own terminal and check again. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).
4. **Nothing to replace:** the next by-hand job signs `rl-operator` in with a new token, by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator). **Expected:** at that job's step 4, the new token **works**.

### GitLab personal access tokens

1. **Revoke:** on GitLab, the avatar, then **Edit profile → Access → Personal access tokens**; next to the token named after the repo, select the vertical ellipsis (**⋮**), then **Revoke**, and **Revoke** again in the dialog.
2. **Replace:** create a new token as in the [GitLab group setup guide](../phase-1-russetleaf-dev/setup/gitlab-group.md#part-4-create-the-token-for-each-repo) (Part 4), and update the Bitwarden item with the token and its expiry date. Then save it in the repo's environment: **PENDING: how the value reaches `rl-operator` is agent merge gate decision 25 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), its "Decision 25 of 27"), pending the operator.** The secret is set with `gh secret set`, signed in as `rl-operator` ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator)), which cannot reach the operator's Bitwarden, and the token is never typed or pasted across; until decision 25 is answered, this is not carried out, and the [break-glass kit compromise runbook](break-glass-kit-compromise.md#part-12-machine-credentials)'s Part 12, step 1 keeps the earlier command, commented out, as the placeholder. (The GitLab group setup guide's Part 5 is not rewritten for decision 11 yet.)
3. **Check:** once the secret is set (PENDING decision 25, step 2), run the mirror workflow, in the `rl-operator` terminal, opened and signed in by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator), with the repo's name in place of `<repo>` (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

    ```bash
    gh workflow run gitlab-sync.yml -R russetleaf/<repo>
    ```

    **Expected:** `✓ Created workflow_dispatch event for gitlab-sync.yml at main`, then the run's address (what `gh workflow run` prints on a terminal, by [`pkg/cmd/workflow/run/run.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/workflow/run/run.go)). Then sign out, by steps 5 and 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator), and check that GitLab's copy of `main` matches GitHub's, which shows the new token **works**. Until the secret is set, do not run the workflow: the environment still holds the revoked token, so the run would use that token and show nothing about the new one; the new token is then checked only by the Bitwarden check below. Then **check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)) with the commands of the [break-glass kit compromise runbook](break-glass-kit-compromise.md#part-12-machine-credentials), Part 12, step 1, after its workflow run: the item found once, `new token: HTTP 403` (accepted, though not allowed to describe itself) and `old token: HTTP 401` (refused).

### Google OAuth client secret `rl-onprem-access`

The client `rl-onprem-access` in the Google Cloud project `russetleaf`; its secret is in the Bitwarden item `Google Workspace russetleaf - rl-onprem-access OAuth client` and reaches Cloudflare only through `envs/onprem` (`TF_VAR_google_oauth_client_secret`). A client holds at most two secrets, and both work until one is disabled, so the new secret goes in before the old one is turned off ([Google Cloud, "Manage OAuth Clients"](https://support.google.com/cloud/answer/15549257)). The steps need the project's Owner role, or OAuth Config Editor.

1. **Check first** (read-only): signed in to the Google Cloud console as the Workspace administrator, with the project `russetleaf` selected, open the Google Auth Platform's **Clients** page (`https://console.cloud.google.com/auth/clients`) and select `rl-onprem-access`. Expected: one client secret, enabled. If it already has two, stop: one must be disabled and deleted first, which is decided in the session.
2. **Add the new secret:** on the client details page, **Add Secret** on the right side. Google shows the full secret only "once, at the time of its creation"; copy it straight into the next step, and do not download it. Expected: two secrets, the new one **Enabled**.
3. **Replace it in the item:** in the Bitwarden desktop app, edit the item's **Password** to the new secret and **Save**; the old value stays in its password history. Check the item ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): found once by its exact name with the password `set` (`bw list items --search '<name>' | jq` for that one item, no value shown); step 4 shows it **works**.
4. **Apply it:** plan and apply `envs/onprem` with `TF_VAR_google_oauth_client_secret` read from the item (its README). Expected: the plan updates `cloudflare_zero_trust_access_identity_provider.google_workspace` in place and nothing else. Then, in a private window, the Google Workspace row's **Test** under **Zero Trust → Integrations → Identity providers** signs in with the Workspace account, which shows the new secret **works** (while [improvement I1-28](../phase-1-russetleaf-dev/improvements.md) is open, the Test signs in and then fails only at fetching groups, as before the rotation).
5. **Disable the old secret:** on the client details page, **Disable** on the right side of the old secret, recognized by its last four characters. Google says it "will be invalid shortly", with no time given, and that a disabled secret "will be rejected in OAuth flows"; wait an hour, then repeat step 4's Test, which still signs in with the new secret. The old one cannot be tried without configuring Cloudflare with it again, so its **Disabled** state is the check. **Enable** reinstates it if something still used it.
6. **Delete the old secret** with the delete button next to it, which "cannot be undone". Expected: one secret, whose last four characters match the new value's.
7. **Move the reminder:** set `rl-reminder-rotate-google-oauth` to two weeks before the next due date, a year from today, as in the plan's [moving a dated reminder](../phase-1-russetleaf-dev/plan.md#moving-a-dated-reminder).

### GPG backup key

The key decrypts every backup copy, so its leak is handled as a break-glass kit compromise: follow the [break-glass kit compromise runbook](break-glass-kit-compromise.md), which replaces the key and re-encrypts the copies.

### Internal CA root

The root cannot be revoked: internal clients trust it until their bundle no longer holds it. Until the CA rotation runbook exists (step 7.2), issue a new root, intermediate and certificates, so the leaked key no longer signs anything trusted:

1. **Issue a new root, then a new intermediate from it:** with the tunnel up (`nmcli connection up rl-onprem-vpn`) and the operator's kubeconfig. Deleting the root's Secret is the only way to give it a new key, since its `rotationPolicy: Never` keeps the key on any other renewal; cert-manager generates a key only when none exists. The intermediate is deleted after the new root exists, so its request does not fail against a missing CA:

    ```bash
    kubectl -n cert-manager delete secret internal-ca-root
    kubectl -n cert-manager wait --for=create secret/internal-ca-root --timeout=120s
    kubectl -n cert-manager get secret internal-ca-root -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -fingerprint -sha256
    kubectl -n cert-manager delete secret internal-ca-intermediate
    kubectl -n cert-manager wait --for=create secret/internal-ca-intermediate --timeout=120s
    kubectl -n cert-manager get certificates
    ```

    Expected: the root's Secret deleted and created again, with a fingerprint different from the one in the Bitwarden item's `SHA-256 fingerprint` field; then the intermediate's Secret deleted and created again; then every certificate `READY` `True`. trust-manager sends the new root to every labeled namespace by itself.

2. **Reissue every certificate from `internal-ca`:** a new CA certificate does not reissue the certificates it signed. cert-manager recommends `cmctl renew` for this, which the workstation does not install; deleting each certificate's Secret makes cert-manager issue it again as well, from the new intermediate:

    ```bash
    kubectl get certificates -A -o json \
      | jq -r '.items[] | select(.spec.issuerRef.name == "internal-ca" and .spec.issuerRef.kind == "ClusterIssuer") | "\(.metadata.namespace) \(.spec.secretName)"' \
      | while read -r ns secret; do kubectl -n "${ns}" delete secret "${secret}"; done
    ```

    Then restart the workloads that read those Secrets only at start-up.

3. **Replace the Bitwarden item** with the new root, with the **A new root** commands of the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#bootstrap-order-from-zero), written out here. Check the Bitwarden CLI first, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    **Expected:** `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then save the cluster's new root as a new item and only then move the old one to the trash, where Bitwarden keeps it for 30 days; nothing prints the key:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync      # without it, a stale copy of the vault can miss the old item
    old_id="$(bw list items --search 'rl-onprem - internal root CA' | jq -r '.[] | select(.name == "rl-onprem - internal root CA") | .id')"
    crt="$(kubectl -n cert-manager get secret internal-ca-root -o jsonpath='{.data.tls\.crt}' | base64 -d)"
    key="$(kubectl -n cert-manager get secret internal-ca-root -o jsonpath='{.data.tls\.key}' | base64 -d)"
    fp="$(printf '%s\n' "${crt}" | openssl x509 -noout -fingerprint -sha256 | cut -d= -f2)"
    notes="$(umask 077 && mktemp -p /dev/shm)"
    printf '%s\n%s' "${crt}" "${key}" >"${notes}"
    created=no
    [ -n "${crt}" ] && [ -n "${key}" ] && [ -n "${fp}" ] && bw get template item \
      | jq --rawfile notes "${notes}" --arg fp "${fp}" \
        '.type = 2 | .secureNote = {type: 0} | .name = "rl-onprem - internal root CA"
         | .notes = $notes | .fields = [{name: "SHA-256 fingerprint", value: $fp, type: 0}] | .login = null' \
      | bw encode | bw create item >/dev/null && created=yes
    shred -u "${notes}"
    echo "Item created: ${created}"
    [ "${created}" = yes ] && for id in ${old_id}; do bw delete item "${id}" && echo "Old item deleted"; done
    bw sync
    n='rl-onprem - internal root CA'
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
    [ "$(bw list items --search "${n}" | jq -r --arg n "${n}" '.[] | select(.name == $n) | .fields[]? | select(.name == "SHA-256 fingerprint") | .value')" = "${fp}" ] \
      && echo "Fingerprint matches the cluster's root" || echo "Fingerprint differs from the cluster's root"
    unset old_id id crt key fp n notes created
    ```

    **Expected:** `Syncing complete.`, `Item created: yes`, then `Old item deleted` (`Item created: no` keeps the old item and its key, and the block is run again once the cause is fixed), then `Syncing complete.`; the check of the new item ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): `1 item(s) named rl-onprem - internal root CA`, `notes: set` and `fields: SHA-256 fingerprint`, then `Fingerprint matches the cluster's root`, which shows the saved root **works** as the one in use. The key reaches `jq` from a file in `/dev/shm` (`--rawfile`), never on a command line, and the file is shredded at once; `bw create item` prints the item, key included, so its output goes to `/dev/null`. The old root is **refused** once its item is in the trash and step 1's fingerprint differs: no certificate is issued from it any more. Then lock Bitwarden, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    **Expected:** `Your vault is locked.`

### MariaDB and Valkey passwords

The passwords the cluster generates for itself: the MariaDB users `wordpress_a` and `wordpress_b`, root (which the backup Job also uses), and Valkey's ACL users ([ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md)). Nothing outside the cluster holds them, so a leak means a copy left the cluster: through a pod, a log, or someone who could read Secrets in `wordpress`. The fix is the rotation job, run by hand, which replaces all of them without downtime ([`platform/secret-rotation/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/secret-rotation/README.md)). With the tunnel up (`nmcli connection up rl-onprem-vpn`) and the operator's kubeconfig:

```bash
kubectl -n wordpress get cronjob secret-rotation
job="secret-rotation-manual-$(date -u +%Y%m%d%H%M)"
kubectl -n wordpress create job --from=cronjob/secret-rotation "${job}"
kubectl -n wordpress logs -f --pod-running-timeout=2m "job/${job}"
```

Expected: the CronJob listed with `SUSPEND` `False`; the Job `created`; a log ending with `Rotated: wordpress users (wordpress_<a or b> now active) root valkey`. If it fails, follow [`SecretRotationFailed`'s runbook](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/SecretRotationFailed.md). Then find how the copy left the cluster (the Kubernetes audit log's Secret reads, step 4.6). The operator's replication and monitoring users are not rotated by the job; their replacement is not yet a written procedure ([improvement I1-37](../phase-1-russetleaf-dev/improvements.md)), and after a leak it is planned in the incident's session.

### OpenTofu GitHub apps' private keys

For one app after a leak, or both on the yearly schedule. Run the terminal steps in one terminal, signed in to AWS (`aws sts get-caller-identity --profile rl-shared-admin` succeeds) with the Bitwarden CLI unlocked (`bw status | jq -r .status` prints `unlocked`).

1. **Add a new key:** in the [GitHub organization setup guide](../phase-1-russetleaf-dev/setup/github-organization.md#part-13-the-opentofu-apps-step-24), Part 13, step 4 (**Credentials** → **Key pairs** → **New key**); the browser downloads it.
2. **After a leak, revoke the old key at once:** under **Key pairs**, select **Delete** to the right of the old key, recognized by its fingerprint. `envs/github`'s plans or applies fail until step 4. On the yearly schedule, leave it until step 5.
3. **Replace the Bitwarden item:** note the old item's ID (`bw list items --search 'GitHub <app> - app private key' | jq -r '.[] | select(.name == "GitHub <app> - app private key") | .id'`), save the new key as the guide's Part 13, step 6, which creates a new item, and check it as its step 7; then move the old item to the trash with `bw delete item <old ID>`, so only one item has the name, and `shred -u` the downloaded file.
4. **Replace the Secrets Manager secret:** the guide's Part 13, step 9, for that app. Expected: the secret's name, then `match`.
5. **Check the new keys work, then remove the old ones:** start `opentofu-drift` by hand, which plans with the read app, and, for the write app, `opentofu-apply` by hand, in the `rl-operator` terminal, opened and signed in by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator) (run only the line for the app whose key changed, or both; not logged, and the operator reports the result in the reply):

    ```bash
    gh workflow run opentofu-drift.yml -R russetleaf/russetleaf-infra
    gh workflow run opentofu-apply.yml -R russetleaf/russetleaf-infra
    ```

    **Expected:** for each line, `✓ Created workflow_dispatch event for <workflow> at main` and the run's address. Then sign out, by steps 5 and 6 of that section. The runs are listed at `https://github.com/russetleaf/russetleaf-infra/actions/workflows/opentofu-drift.yml` and `https://github.com/russetleaf/russetleaf-infra/actions/workflows/opentofu-apply.yml`. The `opentofu-apply` run is approved in `apply` on GitHub, its refresh-only apply ending `Apply complete! Resources: 0 added, 0 changed, 0 destroyed.` Both succeed, which shows the new keys **work**; then delete the old key on GitHub (step 2), if not done already. Under **Key pairs**, each app then lists one key, the new fingerprint, so the old key is refused.
6. **Move the reminder:** set `rl-reminder-rotate-opentofu-app-keys` to two weeks before the next due date, a year from today, as in the plan's [moving a dated reminder](../phase-1-russetleaf-dev/plan.md#moving-a-dated-reminder).

### OpenTofu state passphrase

Rotate it at once as [ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md) sets out, following the [OpenTofu state runbook](https://github.com/russetleaf/russetleaf-infra/blob/main/docs/runbooks/opentofu-state.md) (in `russetleaf-infra`), Part 4, whose steps the hand-off writes out in full: the old passphrase kept in Bitwarden as `OpenTofu russetleaf (retired v<n>) - state passphrase`, a new [state passphrase](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) (64 characters: `A-Z`, `a-z` and `0-9`) generated in `OpenTofu russetleaf - state passphrase`, a vault export holding both, both put into Secrets Manager (`rl/org/opentofu/state-passphrase` and `rl/org/opentofu/state-passphrase-previous`), the new key added with the old one as its `fallback`, every state re-encrypted by a refresh-only apply, and the fallback removed. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): each item found once by its exact name, the two values different, every state's metadata naming only the new key, the new passphrase **working** alone (`tofu plan` shows `No changes.` in every root module), and the old one **refused** (`decryption failed`). The old passphrase still opens the state copies made before the rotation; it stays in the kit for 12 months, as the ADR requires, and the copies made with it are the part of the leak that cannot be undone. Its last step moves `rl-reminder-rotate-state-passphrase` to two weeks before the next due date, a year from today, and `rl-reminder-retired-state-passphrase` to the retired item's deletion date, 12 months from today, as in the plan's [moving a dated reminder](../phase-1-russetleaf-dev/plan.md#moving-a-dated-reminder).

### Renovate app private key

1. **Add a new key first** (GitHub refuses to delete an app's only key): in the organization's **Settings → Developer settings → Registered GitHub Apps**, select **Edit** next to `russetleaf-renovate`, then **Credentials** in the left sidebar, then **Key pairs**, then **New key**; the browser downloads it.
2. **Revoke the old key:** under **Key pairs**, select **Delete** to the right of the old key, recognized by its fingerprint.
3. **Replace:** note the old Bitwarden item's ID:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw list items --search 'GitHub russetleaf-renovate - app private key' \
      | jq -r '.[] | select(.name == "GitHub russetleaf-renovate - app private key") | .id'
    ```

    Then save the new key as in Part 2 of the [Renovate setup guide](../phase-1-russetleaf-dev/setup/renovate.md#part-2-the-private-key-in-bitwarden-once), which creates a new item; move the old item to the trash with `bw delete item <old ID>`, so only one item has the name; then set the environment's secret, and `shred -u` the downloaded file. **PENDING: how the value reaches `rl-operator` is agent merge gate decision 25 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), its "Decision 25 of 27"), pending the operator.** The secret is set with `gh secret set`, signed in as `rl-operator` ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator)), which cannot reach the operator's Bitwarden, and the key is never typed or pasted across; until decision 25 is answered, setting the secret is not carried out, and the [break-glass kit compromise runbook](break-glass-kit-compromise.md#part-12-machine-credentials)'s Part 12, step 2.3 keeps the earlier command, commented out, as the placeholder. (The Renovate setup guide's Part 4 is not rewritten for decision 11 yet.)
4. **Check:** once the secret is set (PENDING decision 25, step 3), run the Renovate workflow by hand, in the `rl-operator` terminal, opened and signed in by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator) (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

    ```bash
    gh workflow run renovate.yml -R russetleaf/russetleaf-docs
    ```

    **Expected:** `✓ Created workflow_dispatch event for renovate.yml at main` and the run's address. Then sign out, by steps 5 and 6 of that section, and check at that address (the workflow's runs are listed at `https://github.com/russetleaf/russetleaf-docs/actions/workflows/renovate.yml`) that the run succeeds, which shows the new key **works**; the setup guide's Part 2 has already checked the item and that its note matches the key file ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)). The old key is not tried: GitHub deleted it in step 2, and its file was shredded. Until the secret is set, do not run the workflow: the environment still holds the deleted key, so the run would use that key and show nothing about the new one.
5. **Move the reminder:** set `rl-reminder-rotate-renovate-key` to two weeks before the next due date, a year from today, as in the plan's [moving a dated reminder](../phase-1-russetleaf-dev/plan.md#moving-a-dated-reminder).

### Slack bot token

1. **Revoke** with Slack's `auth.revoke` method, the token read from Bitwarden and sent in a header, never printed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && printf 'Authorization: Bearer %s\n' "${token}" \
      | curl -s -X POST https://slack.com/api/auth.revoke --header @- | jq '{ok, revoked}'
    unset token
    ```

    Expected: `"ok": true` and `"revoked": true`. Revoking deactivates the bot user, removes it from every channel, and removes the app's incoming webhooks; the app itself stays installed.
2. **Replace:** at `https://api.slack.com/apps`, select `russetleaf-bot`, reinstall it to the workspace from **Install App**, copy the new bot token (it starts with `xoxb-`) into the item `Slack russetleaf - bot token`, and add the bot to every channel again ([Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-2-the-bot-russetleaf-bot), steps 2 and 3). Then put the token in the cluster, piped from Bitwarden so it is never on a command line. First check how the two Secrets are made:

    ```bash
    kubectl -n argocd get externalsecret argocd-notifications-secret -o name 2>/dev/null || echo "No ExternalSecret in argocd"
    kubectl -n monitoring get externalsecret monitoring-slack-token -o name 2>/dev/null || echo "No ExternalSecret in monitoring"
    ```

    If it prints both `ExternalSecret`s' names ([improvement I1-106](../phase-1-russetleaf-dev/improvements.md) applied), write the token to both Secrets Manager entries, `rl/onprem/argocd/slack-bot-token` and `rl/onprem/monitoring/slack-bot-token`, and sync both `ExternalSecret`s, signed in to AWS as in the introduction to these fixes:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && for id in rl/onprem/argocd/slack-bot-token rl/onprem/monitoring/slack-bot-token; do
        printf '%s' "${token}" | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id "${id}" --secret-string file:///dev/stdin --query Name --output text || echo "${id} NOT saved"
      done
    unset token id
    kubectl -n argocd annotate externalsecret argocd-notifications-secret force-sync="$(date +%s)" --overwrite
    kubectl -n monitoring annotate externalsecret monitoring-slack-token force-sync="$(date +%s)" --overwrite
    sleep 15
    date -u +%Y-%m-%dT%H:%M:%SZ
    kubectl -n argocd get externalsecret argocd-notifications-secret -o jsonpath='{.status.refreshTime}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
    kubectl -n monitoring get externalsecret monitoring-slack-token -o jsonpath='{.status.refreshTime}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
    ```

    Expected: `Syncing complete.`; the two entries' names and no `NOT saved`; two `annotated` lines; the current time, then for each `ExternalSecret` a refresh time less than a minute before it and `True`. If it printed `No ExternalSecret`, put the token in the Secrets instead:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && printf '%s' "${token}" | kubectl -n argocd create secret generic argocd-notifications-secret \
           --from-file=slack-token=/dev/stdin --dry-run=client -o yaml | kubectl replace -f - \
      && echo "Token saved" || echo "Token not saved"
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && printf '%s' "${token}" | kubectl -n monitoring create secret generic monitoring-slack-token \
           --from-file=token=/dev/stdin --dry-run=client -o yaml | kubectl replace -f - \
      && echo "Token saved" || echo "Token not saved"
    unset token
    ```

    Expected: `Token saved` twice. Either way, Alertmanager reads its copy on each notification, so it needs no restart. From step 6.2, once [`russetleaf-infra` #169](https://github.com/russetleaf/russetleaf-infra/pull/169) and [`russetleaf-gitops` #121](https://github.com/russetleaf/russetleaf-gitops/pull/121) are applied, also write the token to Argo Rollouts' copy, `rl/onprem/argo-rollouts/slack-bot-token`, whichever way the two Secrets above are made, and sync its `ExternalSecret`, signed in to AWS as in the introduction to these fixes:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && printf '%s' "${token}" | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
        --secret-id rl/onprem/argo-rollouts/slack-bot-token --secret-string file:///dev/stdin --query Name --output text \
      || echo "rl/onprem/argo-rollouts/slack-bot-token NOT saved"
    unset token
    kubectl -n argo-rollouts annotate externalsecret argo-rollouts-notification-secret force-sync="$(date +%s)" --overwrite
    sleep 15
    date -u +%Y-%m-%dT%H:%M:%SZ
    kubectl -n argo-rollouts get externalsecret argo-rollouts-notification-secret -o jsonpath='{.status.refreshTime}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
    ```

    Expected: `Syncing complete.`; the entry's name and no `NOT saved`; one `annotated` line; the current time, then a refresh time less than a minute before it and `True`. Without the forced sync, the `ExternalSecret`'s hourly refresh would bring the new token within the hour. Then **check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item is found once, the new token **works** with Slack's `auth.test`, and the old one, from the item's password history, is **refused**:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Slack russetleaf - bot token'
    item="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)]')"
    jq -r --arg n "${n}" 'length | "\(.) item(s) named \($n)"' <<<"${item}"
    for which in new old; do
      if [ "${which}" = new ]; then t="$(jq -r '.[0].login.password // ""' <<<"${item}")"; else t="$(jq -r '(.[0].passwordHistory // [])[0].password // ""' <<<"${item}")"; fi
      [ -n "${t}" ] && printf 'Authorization: Bearer %s\n' "${t}" \
        | curl -s -X POST https://slack.com/api/auth.test --header @- | jq -c --arg w "${which}" '{token: $w, ok, error}' \
        || echo "${which} token: not in the item"
    done
    unset n item which t
    ```

    Expected: `1 item(s) named Slack russetleaf - bot token`, then `{"token":"new","ok":true,"error":null}` and, for the old token, `"ok":false` with any error (Slack documents `account_inactive` and `invalid_auth` among them); `"ok":true` for the old token means it still works.

3. **Replace every webhook** on the app, since the revocation removed them all: today the `#rl-security` webhook below, and from steps 6.1 and 7.1 those of Policy Reporter and Falcosidekick.

### Slack incoming webhook for `#rl-onprem-alerts`

Create a new webhook and replace the Bitwarden item, as in the [Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-9-cloudflare-notifications-in-rl-onprem-alerts) (Part 9, steps 1 and 2); step 2 checks the item and that the new URL **works** with a test message ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)). Then apply `envs/onprem` with the new URL in `TF_VAR_slack_onprem_alerts_webhook_url` (its README's plan and apply). Expected: the plan updates `cloudflare_notification_policy_webhooks.onprem_alerts` in place and nothing else. Then remove the old URL on the **Incoming Webhooks** page with the trash icon at the end of its row (**Not documented** by Slack; recorded from the screen); the page then lists one URL for `rl-onprem-alerts`, which shows the old one is refused.

### Slack incoming webhook for `#rl-security`

The URL has two copies in Secrets Manager, and a rotation updates both: `rl/org/slack/security-webhook` in russetleaf-shared-services, for `opentofu-drift` (steps 2 and 3), and, once [`russetleaf-infra` #189](https://github.com/russetleaf/russetleaf-infra/pull/189) is applied, `rl/onprem/crowdsec/slack-webhook` in russetleaf-onprem, for CrowdSec's Local API (step 4). The old URL is removed only after both hold the new one (step 5).

1. **Replace the webhook in Slack and Bitwarden,** by the steps of the [Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-5-security-advisories-in-rl-security)'s Part 5, steps 4 and 5, given here for a replacement. First create the new webhook on `russetleaf-bot` (the operator must be a member of `#rl-security`, which is private): open `https://api.slack.com/apps`. If Slack asks to sign in, sign in to the RussetLeaf workspace with Google sign-in (OIDC) as the Workspace account (the button labeled **Sign in with Google** or **Continue with Google**): Google asks for the Workspace account's password, from the Bitwarden item `Google Workspace russetleaf - operator login`, then a touch of a YubiKey; if Slack then asks for its authenticator code, enter the code for Slack from Google Authenticator on the phone ([account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md#the-rule)). Select `russetleaf-bot`, then **Incoming Webhooks** in the sidebar, where **Activate Incoming Webhooks** is already on. Select **Add New Webhook to Workspace** (Slack's label, [sending messages using incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/); the [Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-5-security-advisories-in-rl-security), Part 5, step 4, recorded it from the screen as **Add New Webhook**), pick `#rl-security`, and select **Authorize** (Slack's label; recorded from the screen in the same guide as **Allow**). **Expected:** a new URL under **Webhook URLs for Your Workspace**, beside the old one, which stays until step 5; the list's **Channel** column, showing `rl-security`, is **Not documented** by Slack and was recorded from the screen, and Slack's page does not document the list's order either: the new URL is the one that differs from the item's note. The page's **Sample curl request to post to a channel** panel, also **Not documented** by Slack and recorded from the screen, shows a webhook URL in full, so the page is never captured in a screenshot or shared. The URL is a secret (it posts to the channel without any other sign-in): in the Bitwarden desktop app (if it is locked, it asks for the master password of the project's account, typed from memory), with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), open the **Note** item `Slack russetleaf #rl-security - incoming webhook`, select **Edit**, replace the whole note with the new URL, and select **Save**. **Expected:** the item shows the new URL as its note. <!-- style: allow -->

    Then, in a terminal, check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then check the item ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Slack russetleaf #rl-security - incoming webhook'
    bw sync
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
    ```

    Expected: `Syncing complete.`, then `1 item(s) named Slack russetleaf #rl-security - incoming webhook`, then `notes: set`. Anything else: fix the item before going on. Then check that the new URL **works**: one test message posted with the URL from the item, which is passed to `curl` on its standard input, so it is never on a command line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    url="$(bw get notes 'Slack russetleaf #rl-security - incoming webhook')" && [ -n "${url}" ] \
      && printf 'url = "%s"\n' "${url}" \
        | curl -s -K - -X POST -H 'Content-type: application/json' --data '{"text":"[test] Webhook check (Slack setup guide, Part 5)"}'
    echo
    unset url
    ```

    Expected: `ok`, and the test message in `#rl-security`.

    The guide's next block, which puts the URL in the `slack-security` environment with `gh`, is not part of this step, so the environment keeps the old URL for now: it runs `gh` in the operator's own account, which keeps no `gh` sign-in under decision 11 ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator)), and the guide's Part 5 is not rewritten for decision 11 yet. **PENDING: how the value reaches `rl-operator` is agent merge gate decision 25 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), its "Decision 25 of 27"), pending the operator.** The webhook URL is a secret, never typed or pasted across; the environment's copy is replaced only once decision 25 is answered. When step 5 runs against that is pending the operator too (step 5). `opentofu-drift` reads the Secrets Manager copy of step 2 instead, which step 3 checks. The Bitwarden CLI stays unlocked for steps 2 and 4, which read the item, and is locked at the start of step 5.
2. **Put the new URL in Secrets Manager** for `opentofu-drift`, piped from the item so it is never shown or on a command line. In the same terminal, with the Bitwarden CLI still unlocked, signed in to AWS: if `aws sts get-caller-identity --profile rl-shared-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-shared-admin` is russetleaf-shared-services with the `admin` permission set, the one session the secret's key lets put a value:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    aws secretsmanager describe-secret --profile rl-shared-admin --region us-east-1 \
      --secret-id rl/org/slack/security-webhook --query Name --output text \
      && url="$(bw get notes 'Slack russetleaf #rl-security - incoming webhook')" && [ -n "${url}" ] \
      && printf '%s' "${url}" | aws secretsmanager put-secret-value --profile rl-shared-admin --region us-east-1 \
        --secret-id rl/org/slack/security-webhook --secret-string file:///dev/stdin --query Name --output text
    unset url
    ```

    Expected: `rl/org/slack/security-webhook` twice (from `describe-secret`, then `put-secret-value`). Only the plan role can read the value back (`bootstrap/ci-secrets.tf`), so the next step checks it from CI.

3. **Check that `opentofu-drift` reads the new value:** start it by hand and wait for its result, in the `rl-operator` terminal, opened and signed in by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator), then sign out by its steps 5 and 6 (not logged, the interim until decision 27 is answered; the operator reports the result in the reply). The run's ID is taken from the runs started by hand (`-e workflow_dispatch`, "Filter runs by which event triggered the run", [`gh run list`](https://cli.github.com/manual/gh_run_list)), so a scheduled run of the same workflow is not picked up:

    ```bash
    gh workflow run opentofu-drift.yml -R russetleaf/russetleaf-infra
    sleep 10
    id="$(gh run list -R russetleaf/russetleaf-infra --workflow opentofu-drift.yml -e workflow_dispatch --limit 1 --json databaseId -q '.[0].databaseId')"
    echo "run: ${id:-NONE}"
    gh run watch "${id}" -R russetleaf/russetleaf-infra --exit-status >/dev/null && echo "opentofu-drift passed" || echo "opentofu-drift FAILED"
    gh run view "${id}" -R russetleaf/russetleaf-infra --json jobs -q '.jobs[].steps[] | select(.name == "Read the passphrase, the read app'"'"'s key and the webhook") | .conclusion'
    ```

    Expected: `✓ Created workflow_dispatch event for opentofu-drift.yml at main` and the run's address; `run: <id>`, the same number as at the end of that address (if it is `NONE` or another number, the list had not caught up: type `id=` followed by the number from the address, then run the block's last two lines again); then `opentofu-drift passed`, then `success`: the plan role read the new value. The workflow posts to the webhook only when it finds drift or fails, so the URL itself was checked by the test message in step 1.
4. **Put the new URL in CrowdSec's copy,** `rl/onprem/crowdsec/slack-webhook` in russetleaf-onprem. *This step applies once [`russetleaf-infra` #189](https://github.com/russetleaf/russetleaf-infra/pull/189) is applied ([improvement I1-201](../phase-1-russetleaf-dev/improvements.md), pending step 7.9 decisions 1, 3 and 5);* until then the entry does not exist and the step is skipped. Its `ExternalSecret` `crowdsec-slack-webhook` writes the Secret of the same name, so the Secret is never replaced in the cluster (the introduction to these fixes): the value goes into Secrets Manager, piped from the item so it is never shown or on a command line, the `ExternalSecret` is synced at once, and the Local API, which reads `SLACK_WEBHOOK_URL` only when it starts, is restarted. In the same terminal, with the Bitwarden CLI still unlocked, signed in to AWS: if `aws sts get-caller-identity --profile rl-onprem-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set. First check, read-only, that the entry and the `ExternalSecret` exist:

    ```bash
    aws secretsmanager describe-secret --profile rl-onprem-admin --region us-east-1 \
      --secret-id rl/onprem/crowdsec/slack-webhook --query Name --output text 2>&1 | tail -n 1
    kubectl -n crowdsec get externalsecret crowdsec-slack-webhook -o name 2>/dev/null || echo "No ExternalSecret in crowdsec"
    ```

    Expected: `rl/onprem/crowdsec/slack-webhook`, then `externalsecret.external-secrets.io/crowdsec-slack-webhook`. An error containing `ResourceNotFoundException` together with `No ExternalSecret in crowdsec` means #189 and CrowdSec are not applied yet: skip to step 5. An `ExpiredToken` or `Error when retrieving token from sso` error means the sign-in above is needed first. The entry without the `ExternalSecret` (#189 applied, CrowdSec not yet synced) still takes the new URL, so a later sync never brings back the leaked one: run only the block's lines from `export` to `unset url`, and skip the check. The `ExternalSecret` without the entry cannot sync, so it holds no URL: skip to step 5. Otherwise write the value, sync the `ExternalSecret` and restart the Local API:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    url="$(bw get notes 'Slack russetleaf #rl-security - incoming webhook')" && [ -n "${url}" ] \
      && printf '%s' "${url}" | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
        --secret-id rl/onprem/crowdsec/slack-webhook --secret-string file:///dev/stdin --query Name --output text \
      || echo "rl/onprem/crowdsec/slack-webhook NOT saved"
    unset url
    kubectl -n crowdsec annotate externalsecret crowdsec-slack-webhook force-sync="$(date +%s)" --overwrite
    sleep 15
    date -u +%Y-%m-%dT%H:%M:%SZ
    kubectl -n crowdsec get externalsecret crowdsec-slack-webhook -o jsonpath='{.status.refreshTime}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
    kubectl -n crowdsec rollout restart deployment crowdsec-lapi
    kubectl -n crowdsec rollout status deployment crowdsec-lapi --timeout=300s
    ```

    Expected: `Syncing complete.`, then `rl/onprem/crowdsec/slack-webhook` and no `NOT saved`; `externalsecret.external-secrets.io/crowdsec-slack-webhook annotated`; the current time, then a refresh time less than a minute before it and `True`; `deployment.apps/crowdsec-lapi restarted`, then `deployment "crowdsec-lapi" successfully rolled out`. Then **check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the Secret holds the item's URL byte for byte, and that URL **works**, with one test message posted with the URL read from the Secret, passed to `curl` on its standard input, never on a command line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    cmp -s <(bw get notes 'Slack russetleaf #rl-security - incoming webhook' | tr -d '\n') \
      <(kubectl -n crowdsec get secret crowdsec-slack-webhook -o jsonpath='{.data.url}' | base64 -d | tr -d '\n') \
      && echo "Secret matches item" || echo "Secret DIFFERS"
    url="$(kubectl -n crowdsec get secret crowdsec-slack-webhook -o jsonpath='{.data.url}' | base64 -d)" && [ -n "${url}" ] \
      && printf 'url = "%s"\n' "${url}" \
      | curl -s -K - -X POST -H 'Content-type: application/json' --data '{"text":"[test] CrowdSec webhook rotation check"}'
    echo
    unset url
    ```

    Expected: `Secret matches item`, then `ok`, and the test message in `#rl-security`. On `Secret DIFFERS`, run the write block again: the `ExternalSecret` has not yet read the new value.
5. **Remove the old URL.** First lock the Bitwarden CLI in the terminal of steps 1, 2 and 4, whether step 4 ran or was skipped, since no later step reads the item, in a block of its own:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    ```

    Expected: `Your vault is locked.` Then clear the session from the shell, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    unset BW_SESSION
    ```

    Expected: the prompt returns with no output. Then remove the old URL on the **Incoming Webhooks** page of `russetleaf-bot` (at `https://api.slack.com/apps`, select `russetleaf-bot`, then **Incoming Webhooks** in the sidebar) with the trash icon at the end of its row under **Webhook URLs for Your Workspace** (the icon is **Not documented** by Slack; recorded from the screen), in the order the operator chooses below. **PENDING THE OPERATOR: when this step runs is decision 29 of the [agent merge gate spec](../specs/phase-1/agent-merge-gate.md) (its brief on [pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132); [improvement I1-245](../phase-1-russetleaf-dev/improvements.md)), not yet answered.** While the `slack-security` environment still holds the old URL (step 1, until decision 25 is answered), the two orders trade one exposure for another, and they are decision 29's pending options: **option A**, wait, and remove the old URL only once the environment's copy is replaced, so every workflow that reads the environment keeps posting to `#rl-security`, while whoever holds the leaked URL can still post there until then; or **option B**, remove it now, straight after step 4, which refuses the leaked URL at once, while every workflow that reads the environment cannot post its alerts to `#rl-security` until the copy is replaced. The brief also lists an option C (remove now, and replace the environment's copy by pasting the URL in the browser), which answers part of decision 25 and is not written here. This runbook picks neither order: until decision 29 is answered, the operator chooses between options A and B at the time, with decision 29's brief in front of them, and the step follows that choice. Once decision 29 is answered, this step follows the answer; once decision 25 is answered and step 1 replaces the environment's copy, there is no gap and the step runs straight after step 4. A note keeps no history, so the old URL cannot be tried from the item; once it is removed, the **Incoming Webhooks** page lists only the new URL under **Webhook URLs for Your Workspace**, which shows the old one is refused. <!-- style: allow -->

### SSH keys

A key handle alone is useless without its YubiKey. A lost or stolen YubiKey is handled by the [break-glass kit compromise runbook](break-glass-kit-compromise.md) (its YubiKey steps), which removes the key from GitHub and GitLab. Then check, with the remaining YubiKey plugged in. First the keys GitHub holds, in the `rl-operator` terminal, opened and checked by steps 1 and 2 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator), and signed in with the command below in place of step 3's, since it adds the scopes `read:public_key` and `read:ssh_signing_key`: `gh ssh-key list` lists both the authentication keys, whose endpoint needs `read:public_key`, and the signing keys, whose endpoint needs `read:ssh_signing_key` ("OAuth app tokens and personal access tokens (classic) need the read:public_key scope to use this endpoint", [REST API endpoints for SSH keys](https://docs.github.com/en/rest/users/keys); the same sentence with `read:ssh_signing_key`, [REST API endpoints for SSH signing keys](https://docs.github.com/en/rest/users/ssh-signing-keys)), and without the second scope it prints a `warning:` line on standard error for the signing keys it could not list (`printError` in GitHub CLI's [`pkg/cmd/ssh-key/list/list.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/ssh-key/list/list.go)). The block is its own and not logged, for the reason step 3 gives:

```bash
gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web --scopes read:public_key,read:ssh_signing_key
```

**Expected:** the one-time code and the browser steps of step 3, with the same output, ending `✓ Logged in as` the operator's login. Then check the sign-in by step 4, whose `Token scopes` line lists `read:public_key` and `read:ssh_signing_key` with `repo`, `read:org` and `gist`. `gh auth status` prints that line only for a token that starts `ghp_` or `gho_`; if it is absent, the next block is the check: a table with no `warning:` line means both scopes were granted, and an error or a `warning:` line means one was not. Then, in that terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

```bash
gh ssh-key list
```

**Expected:** a table with the columns `TITLE`, `ID`, `KEY`, `TYPE` and `ADDED`, with no `warning:` line, and no key whose title names the lost YubiKey (`<hostname> yubikey-primary <year>` or `<hostname> yubikey-backup <year>`), which shows its key is **refused**. A `warning:` line means the signing keys were not listed: sign out, and sign in again with both scopes. Then sign out by steps 5 and 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator). Then, in the operator's own terminal:

```bash
ssh -T git@github.com
```

**Expected:** a touch of the remaining YubiKey, then `Hi <user>! You've successfully authenticated, but GitHub does not provide shell access.`, which shows the remaining key **works**. GitLab's **SSH keys** page (the avatar, then **Edit profile → Access → SSH keys**) likewise lists no key of the lost YubiKey.

### Talos client credentials and the secrets bundle

These cannot be revoked. Until the CA rotation runbook exists (step 7.2), a leak of the talosconfig or the break-glass kubeconfig is a SEV1: treat the cluster as possibly compromised, follow the **On-premises cluster compromised** row of the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#scenarios), and rebuild with new Talos secrets if there is any sign of use. A leak of the secrets bundle needs that rebuild in any case.

### WireGuard key of the workstation

1. **Revoke:** on the router `rl-onprem-rt01`, remove the workstation's peer, or replace its public key ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)). **Expected:** under **VPN → Site-to-Site VPN**, the tunnel `rl_onprem_vpn` lists no peer `rl_onprem_ws01` with the old public key; on the workstation, `nmcli connection up rl-onprem-vpn` followed by `ping -c 3 10.10.0.1` gets `100% packet loss`, and `sudo wg show rl-onprem-vpn` (a YubiKey touch, then the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`) shows no new `latest handshake`: the old key is **refused**.
2. **Replace:** on the workstation, generate a new key pair as in that guide, give the router the new public key, and check the tunnel with `nmcli connection up rl-onprem-vpn` and `ping -c 3 10.10.0.1`; then add a new preshared key (the guide's Part 4, step 8). A leaked preshared key alone is replaced the same way: the fallback of step 8 removes it from both ends, then step 8 adds a new one. **Expected:** `Connection successfully activated (D-Bus active path: ...)`, then three replies from `10.10.0.1`, which shows the new key **works**; after step 8, `sudo wg show rl-onprem-vpn` shows `preshared key: (hidden)` with a `latest handshake` a few seconds ago.

## Escalation

- A leak that reached the cluster's administrator credentials, the state passphrase with a copy of the state, or the internal CA root: SEV1, handled by the operator at once, with the incident thread in `#rl-critical`.
- A provider's own breach: follow the provider's notice, and rotate every credential with that provider.
- If a revocation fails or the provider's console is unreachable: the provider's support, with the account's recovery details from the break-glass kit.

## Related

- [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md): when credentials change.
- [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md): incident response and the runbook index.
- [Break-glass kit compromise](break-glass-kit-compromise.md).
- [Disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md).
- `docs/runbooks/rotate-cluster-ca.md` in `russetleaf-gitops` (step 7.2).

## References

- Bitwarden: ["CLI Authentication via API Key"](https://bitwarden.com/help/personal-api-key/), checked 2026-12-27; the CLI's source, [`apps/cli/src/auth/commands/login.command.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/auth/commands/login.command.ts) (the prompts `client_id:` and `client_secret:`), checked 2026-12-29
- Cloudflare: ["Account API tokens"](https://developers.cloudflare.com/fundamentals/api/get-started/account-owned-tokens/) ("Go to Manage account > Settings", then "go to Access management > Account API tokens") and ["Roll API token"](https://developers.cloudflare.com/fundamentals/api/how-to/roll-token/) (the three-dot icon, **Roll** and **Confirm**, for user tokens), checked 2026-12-29
- GitHub: ["Reviewing your authorized OAuth apps"](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps), checked 2026-12-17
- GitHub: ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) (the device flow, `https://github.com/login/device`); GitHub CLI: ["gh auth login"](https://cli.github.com/manual/gh_auth_login) (`--web`, `--scopes`, the minimum scopes) and ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) (revocation by default, `--no-revoke`), as the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#references) cites them, checked 2026-12-30; GitHub: the device flow's `expires_in` ("The default is 900 seconds or 15 minutes.") in ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps), ["Reviewing your authorized OAuth apps"](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps) (the horizontal kebab icon, then **Revoke**; no confirmation dialog named, and nothing on which tokens a revocation ends), and the REST pages ["REST API endpoints for SSH keys"](https://docs.github.com/en/rest/users/keys) ("need the read:public_key scope") and ["REST API endpoints for SSH signing keys"](https://docs.github.com/en/rest/users/ssh-signing-keys) ("need the read:ssh_signing_key scope"); GitHub CLI: ["gh auth status"](https://cli.github.com/manual/gh_auth_status) (`--json hosts`, `--active`, `--hostname`) and its source, [`pkg/cmd/auth/status/status.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/auth/status/status.go) (the `hosts` object, keyed by host, each account with `login` and `active`); ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) ("Use `--no-revoke` for local-only logout, without a network request."); ["gh run list"](https://cli.github.com/manual/gh_run_list) (`-e`, `--event`: "Filter runs by which event triggered the run"); the source files [`pkg/cmd/workflow/run/run.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/workflow/run/run.go) (what `gh workflow run` prints on a terminal) and [`pkg/cmd/ssh-key/list/list.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/ssh-key/list/list.go) (the table's columns, and the `warning:` line for keys it could not list), checked 2026-12-31
- OpenSSH: ["OpenSSH 7.2 release notes"](https://www.openssh.org/txt/release-7.2) ("ssh-keygen(1): allow fingerprinting from standard input, e.g. "ssh-keygen -lf -""), checked 2026-12-31
- GitHub: ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), checked 2026-12-17
- GitHub: ["Reviewing the audit log for your organization"](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/reviewing-the-audit-log-for-your-organization), checked 2026-12-17
- GitLab: ["Personal access tokens"](https://docs.gitlab.com/user/profile/personal_access_tokens/), ["Active sessions"](https://docs.gitlab.com/user/profile/active_sessions/), ["Use SSH keys to communicate with GitLab"](https://docs.gitlab.com/user/ssh/) and ["Sign commits with SSH keys"](https://docs.gitlab.com/user/project/repository/signed_commits/ssh/), checked 2026-12-17
- Slack: ["auth.revoke"](https://docs.slack.dev/reference/methods/auth.revoke), ["Installing with OAuth"](https://docs.slack.dev/authentication/installing-with-oauth) (revoking tokens removes their webhooks) and ["Token types"](https://docs.slack.dev/authentication/tokens/), checked 2026-12-17
- AWS: ["lookup-events"](https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/lookup-events.html) (AWS CLI), checked 2026-12-17
- AWS: ["Getting and viewing your CloudTrail log files"](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-find-log-files.html) ("CloudTrail publishes log files to your S3 bucket in a gzip archive"; for organization trails, `AWSLogs/<O-ID>/<Account ID>/CloudTrail/<Region>/<YYYY>/<MM>/<DD>/`) and ["CloudTrail userIdentity element"](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-event-reference-user-identity.html) (`accessKeyId` "might not be present, or might be displayed as an empty string"), checked 2026-12-28
- AWS: ["describe-trails"](https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/describe-trails.html) (shadow trails, "the replication of an organization trail in member accounts", are included by default), ["describe-organization"](https://docs.aws.amazon.com/cli/latest/reference/organizations/describe-organization.html) ("You can call this operation from any account in a organization"), ["s3"](https://docs.aws.amazon.com/cli/latest/reference/s3/) ("Use of Exclude and Include Filters": "the filters that appear later in the command take precedence", each "evaluated against the source directory") and ["s3 cp"](https://docs.aws.amazon.com/cli/latest/reference/s3/cp.html) (`--recursive`, `--only-show-errors`) (AWS CLI), checked 2026-12-28
- AWS: ["Using server-side encryption with AWS KMS keys (SSE-KMS)"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html) ("To download an object encrypted with an AWS KMS key, you need `kms:Decrypt` permissions for the key"), checked 2026-12-28
- AWS CLI source: [`awscli/customizations/s3/fileinfo.py`](https://github.com/aws/aws-cli/blob/v2/awscli/customizations/s3/fileinfo.py) (only `GLACIER` and `DEEP_ARCHIVE` objects are treated as needing a restore, so `GLACIER_IR` downloads directly), checked 2026-12-28
- AWS: ["Configuring IAM Identity Center authentication with the AWS CLI"](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html) ("The sign in process might prompt you to allow the AWS CLI access to your data"), checked 2026-12-26
- AWS: ["update-access-key"](https://docs.aws.amazon.com/cli/latest/reference/iam/update-access-key.html), ["list-access-keys"](https://docs.aws.amazon.com/cli/latest/reference/iam/list-access-keys.html), ["get-secret-value"](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/get-secret-value.html) and ["get-caller-identity"](https://docs.aws.amazon.com/cli/latest/reference/sts/get-caller-identity.html) ("No permissions are required to perform this operation") (AWS CLI), checked 2026-12-26
- External Secrets: ["AWS Secrets Manager"](https://external-secrets.io/latest/provider/aws-secrets-manager/), and its source at v2.15.0, `providers/v1/aws/secretsmanager/secretsmanager.go` (the store's `Validate` only retrieves the static credentials, so a revoked key leaves the store `Valid`), checked 2026-12-26
- GitHub: ["About commit signature verification"](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification) (persistent verification), checked 2026-12-17
- cert-manager: ["Certificate resource"](https://cert-manager.io/docs/usage/certificate/) and ["CA"](https://cert-manager.io/docs/configuration/ca/) (a new CA certificate does not reissue leaf certificates), checked 2026-12-17
