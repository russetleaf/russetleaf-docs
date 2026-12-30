# Disaster recovery plan (russetleaf.dev, and aws.russetleaf.dev in Phase 3)

This plan covers recovering from losses bigger than a single bad change or failed component. Rolling back changes is covered by the [rollback strategy](design.md#rollback-strategy) ([ADR 1016](adr/1016-rollback-strategy.md)), and everyday availability by [ADR 1014](adr/1014-availability-levels.md). The decisions behind this plan are recorded in [ADR 1018](adr/1018-disaster-recovery.md).

**Principle:** everything that can be rebuilt is rebuilt from code (OpenTofu, GitOps, image builds). Everything that cannot (data, secrets that cannot be regenerated, account access) has a copy **outside the main AWS account and region**, in storage that cannot be deleted or overwritten for 30 days (and monthly copies kept for 12 months), plus a **break-glass kit** for access.

## Recovery objectives

| What is lost | Data lost (at most) | Time to recover |
|---|---|---|
| One on-premises node | Seconds (database replication lag) | About a minute for the site; hours to replace the node |
| The database, or data in it | 6 hours (backup interval) | Up to an hour |
| The whole on-premises environment | 6 hours | 1–2 days (new hardware) |
| An AWS workload account | Up to the last replicated copy (minutes) | 1–3 days |
| Damage found more than 35 days later | Up to a month (the monthly copies) | Days |

Everyday availability targets are in [ADR 1014](adr/1014-availability-levels.md). Every scenario below is an incident: declare it (normally a SEV1) and keep its timeline as the [incident process](../runbooks.md#start-here) describes ([ADR 1046](adr/1046-incident-response-and-runbook-index.md)).

## What exists, and where its copies are

| Asset | Primary location | Independent copy | Retention of the copy | Rebuildable instead? |
|---|---|---|---|---|
| Infrastructure | `russetleaf-infra` (GitHub) | Repo mirror in the backup account; **mirrored to GitLab** on every push | Daily bundles for 35 days; monthly bundles for 12 months; GitLab always current | Yes, from OpenTofu |
| Deployed configuration | `russetleaf-gitops` (GitHub) | Repo mirror in the backup account; **mirrored to GitLab** on every push | Daily for 35 days; monthly for 12 months; GitLab always current | Yes, from GitOps |
| Application code | `russetleaf-wordpress` (and `russetleaf-llm-summarizer` from Phase 2) (GitHub) | Repo mirrors in the backup account; **mirrored to GitLab** on every push | Daily for 35 days; monthly for 12 months; GitLab always current | Yes |
| Documentation and planning | `russetleaf-docs` (GitHub; issues and the Projects board stay on GitHub) | Repo mirror in the backup account; **mirrored to GitLab** on every push | Daily for 35 days; monthly for 12 months; GitLab always current | The documents, yes; issues only from GitHub |
| Images and charts | GHCR | None needed | — | Yes, rebuilt from the mirrored source |
| OpenTofu state (encrypted by OpenTofu with the state passphrase; [ADR 1054](adr/1054-opentofu-state-and-plan-encryption.md)) | S3 state bucket (`us-east-1`, **russetleaf-shared-services** account) | **Replicated** to the backup account (`us-west-2`, Object Lock); the source bucket also keeps old versions for 90 days | 30-day lock, deleted after 35 days; monthly copies for 12 months | Partly (state can be re-imported, but slowly) |
| russetleaf.dev database | MariaDB backups in S3 (`us-east-1`), every 6 hours | **Replicated** to the backup account (Object Lock), plus a daily **copy in Cloudflare R2** encrypted with the `age` backup key (bucket lock), outside AWS | 30-day lock, deleted after 35 days; monthly copies for 12 months | No |
| aws.russetleaf.dev database *(Phase 3)* | RDS snapshots (`us-east-1`) | A **logical dump** taken at every `demo-down`, written to the aws.russetleaf.dev backup bucket and **replicated** to the backup account; the replication starts with step 2.5, and until then the dumps and the aws.russetleaf.dev media stay in russetleaf-aws only, in versioned buckets ([Phase 3 step 1.2 spec](../specs/phase-3/1.2-always-on-edge.md#decisions), decision 5; [risk register](../security/risk-register.md), R39) | 30-day lock | No (or re-seed from russetleaf.dev) |
| Media (both sites) | S3 media buckets (`us-east-1`) | **Replicated** to the backup account (Object Lock), plus a daily **copy in Cloudflare R2** (bucket lock), outside AWS, from step 2.5, in its own bucket, unencrypted and under the same paths, so the site can serve its media from it (decision log, 2026-12-20) | 30-day lock, deleted after 35 days; monthly copies for 12 months; in R2, kept while the file exists (the way it is kept is set by step 2.5's spec) | No |
| CloudTrail logs | Organization trail in the **Log Archive** account's Object Lock bucket (separate from every workload account) | Already isolated; optionally replicated to `us-west-2` | 365-day lock in governance mode, matching the lifecycle rule: moved to S3 Glacier Instant Retrieval after 30 days, deleted after 365 days (`russetleaf-infra/envs/security/cloudtrail.tf`) | No |
| Cluster state (etcd snapshots; contain every Secret) | Weekly snapshots in the KMS-encrypted backup bucket (russetleaf-onprem); who may read them is decided in step 2.5's spec (the bucket's key today lets the restore and staging users decrypt, and the backup user write but not read) | **Replicated** to the Backup account (Object Lock), plus a **copy in Cloudflare R2** encrypted with the `age` backup key (bucket lock) | 30-day lock, deleted after 35 days; **no** monthly copies (each holds every Secret, and an old snapshot is no use for recovery) | Not needed for a rebuild, which uses GitOps; used only to recover a lost control plane (`etcd-recovery.md`), never after a compromise |
| Talos machine secrets, talosconfig and the break-glass kubeconfig | OpenTofu state (the secrets, imported from the bundle); the workstation (`~/.talos/config`, `~/.kube/config`) | Bitwarden: the bundle in parts, `rl-onprem - Talos secrets bundle, part <n> of <total>`, and `rl-onprem - talosconfig` and `rl-onprem - break-glass kubeconfig`; the encrypted vault exports kept with the break-glass kit | Until rotated | No (losing them means rebuilding the cluster from scratch). There is no recovery for a node's disk encryption: a node whose TPM no longer unlocks is reinstalled |
| The internal CA root (certificate and key; [ADR 1028](adr/1028-internal-pki.md)) | The Secret `internal-ca-root` in the `cert-manager` namespace of `rl-onprem` | Bitwarden: `rl-onprem - internal root CA` (the certificate, then the key, in PEM; its SHA-256 fingerprint in a field), and so the break-glass kit's vault exports | Until the root is replaced (the CA rotation runbook, step 7.2) | **Yes**, but restoring it keeps every client's trust unchanged; a new root is issued if it is not restored, and trust-manager sends it to the namespaces that verify internal certificates |
| Secrets in Secrets Manager | The workload accounts (russetleaf-onprem; russetleaf-aws in Phase 3) | Most are **regenerated** rather than copied (see below) | — | Mostly yes |
| Account access (root logins, recovery codes, MFA device notes) | Bitwarden (the password manager) | The root credentials in the break-glass kit (a printed copy in the safe, and a GPG-encrypted copy in Google Drive and OneDrive); all of them in the encrypted vault exports kept with it | Until changed | No |
| Logs and traces (Loki, Tempo) | S3 | None (short-lived operational data) | — | Not needed |
| Kubernetes objects (everything Argo CD deploys) | The cluster | `russetleaf-gitops` and its mirror (above) | 90 days | **Yes**, re-synced by Argo CD; no cluster-level backup tool ([ADR 1018](adr/1018-disaster-recovery.md)) |
| Metrics (Prometheus, 15 days) | Local volume on `rl-onprem-cp03` | None | — | Not needed (history is lost on a rebuild) |
| Backstage database *(step 8.3)* | CloudNativePG PostgreSQL | None | — | **Yes**: the catalog is read again from Git and TechDocs are rebuilt; only template run history and user preferences are lost |
| MLflow metadata and model registry *(Phase 2)* | MariaDB (MariaDB Operator) | Backups to the backup bucket, **replicated** to the Backup account (Object Lock) | 30-day lock, deleted after 35 days; monthly copies for 12 months | **No**: it records which model versions were approved and the evaluations behind them |
| MLflow artifacts and DVC data *(Phase 2)*: model files including fine-tuned weights; the evaluation set, adversarial cases and training data | Versioned S3 buckets (russetleaf-onprem) | **Replicated** to the Backup account (Object Lock) | 30-day lock, deleted after 35 days; monthly copies for 12 months | **No**: fine-tuned weights cost GPU time to recreate, and the datasets are curated by hand; the registry backup is useless without them |
| AI knowledge base *(Phase 2)* | PostgreSQL with pgvector (CloudNativePG) | None | — | **Yes**: re-run the embedding job (costs its embedding budget) |

**Secrets that are regenerated, not copied:** database and Valkey passwords (generated in the cluster, [ADR 1047](adr/1047-in-cluster-credentials-and-rotation.md); RDS manages its own), the Cloudflare Tunnel token, the Slack bot token, Google OAuth client secrets, scoped IAM keys, the WordPress application passwords. The break-glass kit holds only what cannot be regenerated (account access, the Talos secrets bundle and the internal CA root).

## Backup account and immutable copies

- A separate **Backup** account in the **Infrastructure OU** of the AWS Organization (whose **dedicated management account** runs nothing; see [ADR 1019](adr/1019-aws-multi-account-sra.md) and the Phase 1 design's [AWS account structure](design.md#aws-account-structure-and-best-practices-security-reference-architecture)). Nothing runs in it; it only holds copies.
- Its buckets are in a **second region (`us-west-2`)** with **S3 Object Lock** (30-day retention, governance mode at first, compliance mode once proven), versioning and encryption; copies are deleted after 35 days, once their lock ends ([ADR 1042](adr/1042-s3-versioning-lifecycle-and-storage-classes.md)).
- Buckets in **russetleaf-onprem**, **russetleaf-shared-services** and (in Phase 3) **russetleaf-aws** **replicate** into them (S3 replication with roles that can only write, not delete); SCPs stop any account from deleting or weakening them.
- **Encrypted with keys the Backup account owns.** S3 replication skips KMS-encrypted objects unless told otherwise, so every replication rule explicitly replicates them (`SseKmsEncryptedObjects`) and **re-encrypts each copy with a KMS key in the Backup account** (`ReplicaKmsKeyID`). The copies therefore stay readable if a workload account, or its keys, are lost or compromised. The replication roles may decrypt with the source key and encrypt with the destination key, and nothing else; the destination keys' policies allow decryption only to the Backup account's restore role and break-glass access.
- **Monthly copies kept for 12 months:** on the first of each month, a workflow assumes a role **in the Backup account** that can read its daily copies and write, but not delete, to a separate monthly bucket (Object Lock for **365 days**, **Glacier Instant Retrieval**, Backup-account key). It copies the latest database dumps, OpenTofu state, repo bundles, media and, from Phase 2, the MLflow and DVC data, but **not** etcd snapshots. Because it copies from the Backup account's own buckets, it works even when every workload account is gone. These copies hold personal data for up to a year, which the retention schedule records ([ADR 1036](adr/1036-compliance-frameworks-and-privacy.md)); a restore from one re-applies the erasure log.
- Access to the backup account is through a separate login (IAM Identity Center permission set), kept in Bitwarden, so a compromise of a workload account does not reach it.
- **Cost:** a few cents a month at this data size, plus replication requests.

## Watching the copies

A copy that silently stopped arriving is found only when it is needed, so each one is checked:

- **Replication failures:** S3 replication metrics and failure events on every replicated bucket, sent through EventBridge to `#rl-critical`.
- **A freshness check from the Backup account's side:** a daily scheduled workflow, with a read-only role in the Backup account, checks the newest object in each place against its schedule (database dumps within 7 hours, etcd snapshots within 8 days, repo bundles within 2 days, the monthly copies within 32 days; for OpenTofu state, which changes only when something is applied, that the newest version in the source bucket has a copy) and the newest R2 object (within 2 days). Anything late posts **`BackupCopiesStale`** to `#rl-critical`.
- **At the source:** the database backup-age alert (step 4.5), the etcd snapshot-age alert, and a failure alert for the R2 copy CronJob and the repo-mirror workflow.

## Repo mirrors

A scheduled GitHub Actions workflow (daily) creates a `git bundle` of each of the five repos (including `russetleaf-docs`) and uploads it to a bucket in the backup account, using an OIDC role that can only **write** new objects. Images and charts are not copied: they are rebuilt from the mirrored source.

Every repo is also **mirrored to GitLab on every push** to `main`, by a `gitlab-sync` workflow with a per-repo GitLab token. That copy sits outside both GitHub and AWS and is never more than one push behind, so it is the first place to restore from if GitHub is lost. A rewrite of `main` on GitHub (a force-push) does not reach it: the workflow never force-pushes, and GitLab's default protection of `main` refuses force-pushes, so the sync fails and GitLab keeps the earlier history ([GitLab group setup guide](setup/gitlab-group.md#part-6-test-the-mirror)). The bundles in the backup account are the fallback if a GitLab project itself is lost.

## Break-glass kit

Kept in three places, so that losing any two of them still leaves a way back in (decision log, 2026-11-05); how the copies are made and kept current is in the [break-glass kit setup guide](setup/break-glass-kit.md): If the kit may be exposed, or the safe is stolen, follow the [break-glass kit compromise runbook](../runbooks/break-glass-kit-compromise.md).

- **Bitwarden** (the project's password manager), the working copy.
- A **printed copy** of the kit file in the **safe**, with the **YubiKey** (the AWS root user's backup MFA device) and a **USB stick** holding the project's `age` backup key. The safe therefore holds the root password and an MFA device together, which is accepted for a safe.
- A **GPG-encrypted copy** of the kit file in **Google Drive** and **OneDrive**, encrypted with a **passphrase only** (not to the backup key, whose copies in the safe could be lost with it). The operator memorizes the passphrase and keeps it out of Bitwarden and the cloud; a sealed copy with a trusted person is optional. This copy covers losing the safe and Bitwarden access together.

The kit file is **generated from Bitwarden**, and holds only the **root credentials**: the ones that recover everything else. They are seven items, found by name ([break-glass kit setup guide](setup/break-glass-kit.md#part-2-the-kit-file-and-the-printed-copy)), written out as text, plus Bitwarden's own recovery details, which are kept out of the vault they unlock. Every other credential is reached through Bitwarden once it is open again, so it is never printed, and the printed kit changes only when a root credential changes (decision log, 2026-11-23). All of them, root or not, are kept in Bitwarden as text (in the item's fields or notes, not as an attachment).

**In the kit file (the root credentials):**

- AWS: the **management account's** account ID, root email and password, and its **MFA devices** (two YubiKeys: `yubikey-primary` and `yubikey-backup`; [ADR 1056](adr/1056-aws-root-mfa-two-security-keys.md)). AWS has no recovery codes for root MFA: with both devices lost, its recovery checks the root email address and calls the account's phone number, so both must stay current ([setup guide](setup/aws-management-account.md#if-something-goes-wrong)). Member accounts have no root credentials (centralized root access management)
- **Bitwarden's own recovery details:** the account email, the **two-step login recovery code** and the account's personal **API key**, which signs the `bw` CLI in on a new workstation; the recovery code and the API key are kept only in the kit, never in the vault, since each gets past the YubiKeys (decision log, 2026-12-27). The **master password** is not in the kit: it is memorized, like the kit passphrase, so a stolen safe does not open the vault; a forgotten master password is the scenario below. Bitwarden's optional **emergency access** (a paid feature) can also let a trusted person reach the vault after a waiting period.
- Google Workspace (the project's identity, mail and Google sign-in; [ADR 1059](adr/1059-google-workspace-identity.md)): the daily account's login, with its **administrator-generated backup codes**, and the **super administrator** account's login (`<name>-admin@russetleaf.dev`, used only for administration; decision log, 2026-12-27), whose codes are not kept: it is in Advanced Protection, and codes an administrator generates work only during the one-day grace period; its recovery email is the personal Google Account. It receives the AWS root email, so losing it affects AWS's root recovery path too ([ADR 1056](adr/1056-aws-root-mfa-two-security-keys.md))
- The personal Google Account (the Workspace account's recovery email, the Cloudflare sign-in and the Google Drive copy of this kit): in **Advanced Protection**, so its two security keys are its recovery path and Google's own recovery takes several days
- The personal Microsoft account: the OneDrive copy of this kit
- The project's **backup key**, an `age` identity with a post-quantum hybrid key (ML-KEM-768 with X25519; [cryptography inventory](../security/cryptography.md)), which decrypts the backup copies in Cloudflare R2. It is kept **only in the kit**, never on the workstation or in the cluster, which holds only its recipient (the public key): the identity, encrypted with its passphrase, on the USB stick and inside the encrypted copy, a printout in the safe, and its recipient and passphrase in Bitwarden. It is loaded into memory only for a restore or a drill ([break-glass kit setup guide](setup/break-glass-kit.md))
- The **YubiKeys' FIDO2 PINs** (both keys), so a key can still be used, rather than reset, if its PIN is forgotten

**Kept with the kit, for when Bitwarden itself is lost:**

- **Encrypted exports of the whole Bitwarden vault and of the `Shared accounts` collection** (plain JSON encrypted with GPG and the kit passphrase; a vault export does not include organization items), so the whole vault, with each item's password history and saved passkeys, can be read without Bitwarden and imported in one step into a new password manager account; renewed after each piece of work that adds or changes items (a plan step, an improvement, a rotation, a new subsystem's credentials: one export at its end, however many items changed), and quarterly regardless, and with every kit refresh ([break-glass kit setup guide](setup/break-glass-kit.md#part-4-the-encrypted-export-of-the-bitwarden-vault))

**In Bitwarden only, and so in the vault exports** (reached through the kit, never printed):

- AWS: the IAM Identity Center admin and break-glass logins
- GitHub: account login and **recovery codes**
- GitLab (the mirrors of every repo): account login and **recovery codes**
- Cloudflare: Google sign-in (OIDC) with the personal Google Account, and password sign-in; both need a YubiKey (Cloudflare's own second factor), and its **backup codes** are the recovery
- Domain registrar: **russetleaf.dev** at Cloudflare Registrar (the Cloudflare login above), with auto-renew and transfer lock on ([account sign-in setup guide](setup/account-sign-in.md))
- The **OpenTofu state passphrase** ([ADR 1054](adr/1054-opentofu-state-and-plan-encryption.md)), and each previous one for **12 months** after it is replaced, until the last monthly state copy made with it has expired
- The **server network router** (ER605) admin login, and its configuration backup, a file encrypted with the kit passphrase and kept next to the vault exports (the workstation's WireGuard key is not kept: a new one is generated and its public key replaces the old one on the ER605)
- Talos secrets bundle (`secrets.yaml`, in parts: `rl-onprem - Talos secrets bundle, part <n> of <total>`), the `os:admin` talosconfig (`rl-onprem - talosconfig`), and the Talos-generated **break-glass admin kubeconfig** (`rl-onprem - break-glass kubeconfig`; use of it raises an alert)
- Slack workspace owner: Google sign-in (OIDC) with the Workspace account; password sign-in and the **backup codes** are the fallback
- The **internal CA root** (certificate and key) from cert-manager, `rl-onprem - internal root CA` ([ADR 1028](adr/1028-internal-pki.md))
- The **workstation's** login (user name and password) and its **disk encryption passphrase**: the workstation is dedicated to the project, holds the signing key and the YubiKey SSH key handles, and is the machine the recovery is run from
- Logins for the **outside monitoring services** (the heartbeat service behind the dead man's switch, and the uptime checker), so monitoring can be repaired when the cluster is down

Where every backup is, and the order of recovery, are in this document

## Scenarios

The step-by-step runbooks for these scenarios (etcd recovery, node replacement, cold start, credential leaks and others) are listed in the [runbook index](../runbooks.md).

| Scenario | Data lost (at most) | Time to recover | Procedure |
|---|---|---|---|
| **Any one node fails** (disk or hardware) | Seconds of database changes (replication lag) | About a minute for the site (failover); hours to replace the node | Nothing urgent: etcd keeps quorum, the virtual IP moves, MariaDB fails over to its replica, and WordPress, ingress and cloudflared keep running on the other nodes. If it was `rl-onprem-cp02` (with Phase 2), the LLM gateway falls back to Bedrock. Repair or replace the node, prepare it with the [Talos nodes setup guide](setup/talos-nodes.md) (firmware settings, erasing the disk, Secure Boot setup mode, starting the Talos ISO and enrolling the keys), re-apply `russetleaf-infra/envs/onprem` for it, and let it rejoin etcd and Kubernetes from the other two; MariaDB rebuilds its replica. A node whose TPM no longer unlocks its disks is handled the same way, since Talos documents no recovery for it. |
| **Two nodes fail at once** | Up to 6 hours of database changes, if the remaining node does not hold a current database copy | Hours to a day | etcd loses quorum, so the cluster stops. Repair one node to restore quorum (or, if two are lost for good, recover etcd from the latest snapshot with `talosctl` on the remaining node, then rejoin new nodes); restore MariaDB from replication or the latest S3 backup. |
| **All three nodes lose power** (power cut, no UPS) | Writes in flight at the moment of the cut | Minutes to an hour after power returns | The nodes power on by themselves (BIOS setting) and unlock their disks with the TPM. Follow the cold-start checks in order (etcd and the virtual IP, Cilium, Argo CD, then MariaDB: exactly one primary, the replica replicating), then the remaining services and the uptime check. |
| **Whole on-premises environment destroyed** (fire, theft, flood) | 6 hours of database changes | 1–2 days (new hardware) | Using only the break-glass kit and the backups: get new hardware; follow the **bootstrap order** below. In Phase 3, aws.russetleaf.dev can be brought up as a temporary replacement in the meantime (`demo-up` and seed from the latest russetleaf.dev backup). |
| **Site internet connection or server network router down** | None | Until the connection or router is back | The site is unreachable (Cloudflare shows an error) while everything keeps running on premises; nothing is lost. A failed router is replaced and its configuration restored from the break-glass kit. For a long outage, aws.russetleaf.dev (Phase 3) can stand in, as for a destroyed on-premises environment. A backup internet connection is an option in [ADR 1014](adr/1014-availability-levels.md). |
| **Workstation lost** | None | Hours | Set up a new workstation ([workstation setup](plan.md#local-workstation-setup-ubuntu-2404)); restore talosconfig, kubeconfig and logins from Bitwarden (signing the `bw` CLI in with the API key from the break-glass kit); the setup script reinstalls the desktop reminders from `scripts/workstation/reminders/`, and the dated ones are checked against their credentials' next due dates; rotate anything that was stored only on the old machine. The private key of the GitHub App `russetleaf-agent-push`, kept only in the old machine's GNOME keyring and never in Bitwarden, is regenerated: a new key stored and checked, then the old key deleted on GitHub ([agent push App setup guide](setup/agent-push-app.md), "If something goes wrong"). The setup script also creates the second account `rl-operator` (the name pending the [naming standard](../standards/naming.md)'s rule) and installs `gh` root-owned at `/usr/bin/gh` ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md#decisions), decisions 2 and 11, answered A and D); the operator then revokes the old machine's `gh` token on GitHub, keeps the daily account signed out of `gh`, approves and merges in the browser, and uses `rl-operator` only for rare by-hand `gh` jobs, each signed in with `gh auth login --web` and out with `gh auth logout`, so no token is stored, as Part 7 of the merge gate setup guide sets out (`docs/phase-1-russetleaf-dev/setup/agent-merge-gate.md`, in draft). |
| **A workload account compromised** (russetleaf-onprem or russetleaf-aws) | Up to the last replicated copy | 1–3 days | From the management and Security Tooling accounts: move the account into the **Suspended OU** (a deny-all SCP), revoke its sessions and keys, review the organization CloudTrail (Log Archive) and GuardDuty/Security Hub findings. If data was deleted or encrypted, restore from the **Backup** account. Rotate every secret and key; re-create Secrets Manager entries; re-apply OpenTofu. The logs, backups and security tools are in other accounts, so they are intact. |
| **A workload account lost** (closed, locked) | Up to the last replicated copy | Days | Create a replacement account in the Organization (`envs/org`); re-apply `bootstrap/` and the environment; restore data from the Backup account; regenerate secrets. |
| **Management account compromised or lost** | Up to the last replicated copy if the management account is recovered; otherwise the age of the copies in Cloudflare R2 About an hour for the site, which keeps serving its pages from the cluster throughout, once its media URL points at the R2 copy; days to weeks for the AWS side ([ADR 1014](adr/1014-availability-levels.md)), which affects only the backups, the logs and the security accounts. AWS gives no response time for account recovery or for a new Organization's account quota, which can start below 10 (12 days for this project's request), so a rebuild starts with the accounts that fit under it: the management account, russetleaf-onprem and russetleaf-shared-services. A standby Organization is improvement I1-26 | The worst case, because the management account is the only way into the member accounts: they have no root credentials (centralized root access), IAM Identity Center and each account's `OrganizationAccountAccessRole` are reached only through the management account, and the SCPs deny the member root users and `organizations:LeaveOrganization`. Recovery therefore always starts with the management account's root user: through the root user's account recovery for lost security keys (see the [setup guide](setup/aws-management-account.md#if-something-goes-wrong)), or else through AWS Support's account and billing support form, using the break-glass kit (the root email address, the phone number and the account ID). While the management account is only lost, the member accounts, logs and backups keep running; while it is compromised, no SCP or RCP limits what it can do to them, so after recovery replace the root password and security keys, review the organization CloudTrail in the Log Archive account, and reopen any member account that was closed (within the 90-day post-closure period). If the recovered Organization cannot be trusted, move the member accounts from the recovered management account into a new Organization: detach `DenyLeaveAndCloseAccount`, deregister russetleaf-security-tooling as a delegated administrator, wait until the new Organization is seven days old, invite each account from the new management account, and accept each invitation in the account with the one-time code AWS sends to its root email address. If the management account cannot be recovered, the member accounts and the data in them cannot be reached either: first switch the site's media URL to the media's copy in Cloudflare R2 (a change in `russetleaf-gitops`, through the R2 bucket's custom domain), so the site is whole again within about an hour; then rebuild in new accounts, and restore the media, and if the cluster is lost too the database and etcd, from the **copies in Cloudflare R2** (the `age` backup key is in the break-glass kit). In Phase 1 the site keeps serving pages from the cluster throughout, with its live database; what stops is everything it keeps in AWS (the media, the backups, Loki's and Tempo's storage, External Secrets and SES). |
| **AWS region outage** (`us-east-1`) | None, or up to the last replicated copy | Hours to wait, or a day to move | Usually wait it out (russetleaf.dev keeps running on premises, though S3 media calls fail, and with Phase 2 also SQS and Bedrock). For a long outage, re-point the on-premises site's buckets and queue to `us-west-2` using the replicated copies. |
| **GitHub account or repos lost** | None (every repo is mirrored to GitLab on every push; the daily bundles are the fallback) | Hours | Restore the repos from their GitLab mirrors (or, if those are lost too, from the bundles in the backup account) to a new GitHub account, or keep working from GitLab; update Argo CD's repo URLs, the OIDC trust (new repo identities) and Kyverno's signing identities; rebuild and re-sign images. |
| **Cloudflare account lost** | None | Hours | New account; re-apply the Cloudflare parts of `envs/onprem` (tunnel, DNS, Access, rules); move russetleaf.dev's name servers. |
| **Domain lost or expired** | None | Days (registrar process) | Recover through the registrar; keep auto-renew on and the registrar login in Bitwarden to prevent this. |
| **Google Workspace account lost** (both keys lost, or the subscription lapses) | None (mail sent while it is down may bounce) | Hours to days | For the daily account, a backup code from the kit; otherwise Google's account recovery through the personal Google Account. For the single super administrator (no kit codes; Advanced Protection), Google's self-recovery to its recovery email or phone, kept on and checked each quarter, and, failing that, Google's support-assisted administrator recovery, which can take days and proves ownership of russetleaf.dev with a CNAME record at Cloudflare ([procedure](setup/google-workspace.md#recovering-the-super-administrator)) (Cloudflare uses Google sign-in with the personal Google Account, or its own password sign-in, so it stays reachable). Meanwhile Slack's owner password, the AWS root password with its YubiKeys, and IAM Identity Center keep working ([Google Workspace setup guide](setup/google-workspace.md#if-something-goes-wrong)). |
| **Bitwarden master password forgotten** | Vault changes since the last export (at most one piece of work, or a quarter) | Hours | Bitwarden cannot reset it. Create a new Bitwarden account with a new address (an alias of the Workspace account, since the old account still holds the Workspace address), and import the latest encrypted vault export and `Shared accounts` export, decrypted in memory with the kit passphrase ([break-glass kit setup guide](setup/break-glass-kit.md#part-4-the-encrypted-export-of-the-bitwarden-vault)); then redo what changed since that export, register both YubiKeys, and make a new kit. |
| **A namespace, volume or resource deleted by mistake** | Up to 6 hours of database changes, if a database volume was deleted | Minutes (objects); up to an hour (data) | Let Argo CD recreate the objects from Git; restore any lost data from its backup; **do not** restore an etcd snapshot, which would rewind the whole cluster. Follow `restore-deleted-resources.md`. |
| **On-premises cluster compromised** (cluster-admin or root on a node) | Changes since the last backup **from before** the compromise | 1–2 days | Contain and preserve evidence first (`compromised-container.md`). Then **rebuild from zero** with **new** Talos secrets (the bootstrap order below), not by repair: do **not** restore an etcd snapshot, which holds the attacker's changes and every Secret. Do **not** restore the internal CA root either: let the rebuilt cluster issue a new one, and replace the Bitwarden item with it (the steps under the bootstrap order). Restore data from a backup taken before the compromise began, rotate every credential in the inventory (`credential-leak.md`), and check the repos and images for tampering (`supply-chain-compromise.md`). Follow `cluster-compromise.md`. |
| **Damage found more than 35 days later** (slow corruption, a late-discovered compromise) | Up to a month | Days | The daily copies have expired; restore from the newest **monthly copy** from before the damage, re-apply the erasure log, then replay anything since that can be recovered (posts from the repos or exports). |
| **Ransomware or malicious deletion of backups** | Up to the last locked copy | 1–2 days | The Object Lock copies cannot be deleted or overwritten for 30 days; restore from them. |

## Bootstrap order from zero

1. **Access:** Bitwarden (opened with the break-glass kit if needed, or rebuilt from the encrypted vault export if Bitwarden itself is lost) → AWS (management account, then IAM Identity Center into the others), GitHub, Cloudflare, Google, registrar.
2. **Code:** restore the five repos (including `russetleaf-docs`) (from GitHub, or the mirrors in the backup account).
3. **OpenTofu state:** use the russetleaf-shared-services state bucket, or copy it back from the Backup account, and open it with the **state passphrase** from Bitwarden or the break-glass kit; on the workstation each folder's `.envrc` reads it from Secrets Manager once `bootstrap/` exists (the `bootstrap/` README, "State").
4. **Account foundations:** apply `russetleaf-infra/envs/org/` (Organization, accounts, SCPs, Identity Center), then `bootstrap/` (state bucket, state passphrase secret, CI roles), then `envs/security/` (CloudTrail, GuardDuty, Security Hub, Config), whose state uses the bucket. If the bucket itself is lost, `bootstrap/` is applied from local state without its `backend` block, with import blocks for what still exists, and its state, then `envs/org`'s, moved into the new bucket (`tofu init -migrate-state`), as step 2.1 did.
5. **On-premises infrastructure:** restore the server network router's configuration (or redo step 0.3), connect over WireGuard, prepare the nodes with the [Talos nodes setup guide](setup/talos-nodes.md), import the Talos secrets bundle from Bitwarden into the state (the restore at the end of Part 2 of `envs/onprem`'s README), then apply `russetleaf-infra/envs/onprem` with **`bootstrap_inline_manifests = true`** (Talos on all three nodes with Cilium, Argo CD and the root Application as inline manifests, Cloudflare, the AWS resources used from the on-premises cluster; [ADR 1039](adr/1039-bootstrap-through-talos-inline-manifests.md)).
6. **Secrets:** create or regenerate the entries in Secrets Manager, and set the entries whose values OpenTofu does not know from Bitwarden (`envs/onprem`'s README, "The values set by hand in Secrets Manager"). Create the External Secrets bootstrap credential, the Secret `external-secrets-aws-key`, from the Secrets Manager secret `envs/onprem` wrote, as soon as `envs/onprem`'s apply has finished (`platform/external-secrets/README.md` in `russetleaf-gitops`, "The bootstrap secret"). Until it exists, the `external-secrets-aws` Application, the `ClusterSecretStore` in wave 1, is `Degraded`, and every Application in wave 2 or later waits for it: the database and the cache (`mariadb`, `valkey`, `secret-rotation`) and, once [improvement I1-106](improvements.md) is applied, the site's tunnel (`cloudflared`), monitoring and alerting (`monitoring`) and Argo CD's notifications (`argocd-secrets`), so the site stays offline until the key is in place. The Cloudflare Tunnel's token then reaches the cluster from the entry `rl/onprem/cloudflared/tunnel-token`, which the apply writes, through its `ExternalSecret`, with no step by hand (the README's "The tunnel token in the cluster"). Until I1-106 is applied, the token is put in the cluster by hand from `envs/onprem`'s state, piping `tofu output -raw tunnel_token` into `kubectl -n cloudflared create secret generic cloudflared-tunnel-token --from-file=token=/dev/stdin`.

    **The internal CA root,** restored before Argo CD syncs the `internal-ca` Application, which waits for cert-manager and so comes a few minutes after the cluster's API answers. Restoring it keeps the root that every client already trusts; if cert-manager has already issued a new root by then, keep the new one and replace the Bitwarden item with it, as after a compromise. In the operator's own terminal, with the tunnel up and the new cluster's kubeconfig:

    First check that cert-manager has not issued a root yet; this changes nothing:

    ```bash
    kubectl -n cert-manager get secret internal-ca-root
    kubectl -n cert-manager get certificate internal-ca-root
    ```

    Expected: `Error from server (NotFound)` for both (or, for the second, that the server has no resource type `certificate`, while cert-manager is still being installed). If either exists, cert-manager has already issued a root: skip the restore and follow **A new root** below. Otherwise check the Bitwarden CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    n="$(bw list items --search 'rl-onprem - internal root CA' | jq '[.[] | select(.name == "rl-onprem - internal root CA")] | length')"
    echo "${n} item(s) named rl-onprem - internal root CA"
    item="$(bw list items --search 'rl-onprem - internal root CA' | jq -r '.[] | select(.name == "rl-onprem - internal root CA") | .notes')"
    [ "${n}" = 1 ] && [ -n "${item}" ] && printf '%s\n' "${item}" | grep -q 'BEGIN EC PRIVATE KEY' && echo "Item found" || echo "Item not found: stop here"
    unset n item
    ```

    Expected: `Syncing complete.` (the CLI works from its own copy of the vault, which does not include items added since its last sync), `1 item(s) named rl-onprem - internal root CA`, then `Item found`. Two items with the name would put two keys into the Secret, so anything but `1` stops here too. If it prints `Item not found: stop here`, lock Bitwarden with the last block below and follow **A new root** once cert-manager has issued one. Then restore the Secret; the block reads the item again itself, since a logged block's variables do not reach the next one:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    item="$(bw list items --search 'rl-onprem - internal root CA' | jq -r '[.[] | select(.name == "rl-onprem - internal root CA")] | if length == 1 then .[0].notes else empty end')"
    if [ -n "${item}" ]; then
      kubectl get namespace cert-manager >/dev/null 2>&1 || kubectl create namespace cert-manager
      kubectl -n cert-manager create secret generic internal-ca-root --type=kubernetes.io/tls \
        --from-file=tls.crt=<(printf '%s\n' "${item}" | awk '/BEGIN CERTIFICATE/,/END CERTIFICATE/') \
        --from-file=ca.crt=<(printf '%s\n' "${item}" | awk '/BEGIN CERTIFICATE/,/END CERTIFICATE/') \
        --from-file=tls.key=<(printf '%s\n' "${item}" | awk '/BEGIN EC PRIVATE KEY/,/END EC PRIVATE KEY/')
      kubectl -n cert-manager annotate secret internal-ca-root cert-manager.io/issuer-name=internal-ca-selfsigned \
        cert-manager.io/issuer-kind=ClusterIssuer cert-manager.io/issuer-group=cert-manager.io
    else
      echo "not exactly one item named rl-onprem - internal root CA: nothing restored"
    fi
    unset item
    ```

    Then lock Bitwarden, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    The issuer annotations are what cert-manager checks before it accepts a Secret it did not write; without them, it issues a new root. Once Argo CD has synced `internal-ca`, `kubectl -n cert-manager get secret internal-ca-root -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -fingerprint -sha256` shows the fingerprint in the item's `SHA-256 fingerprint` field.

    **A new root** (after a compromise, or when the restore came too late) replaces the item. Check and unlock Bitwarden as above (the check block, then the unlock block only if it prints `Bitwarden LOCKED`), then save the cluster's root as a new item and only then move the old one to the trash, where Bitwarden keeps it for 30 days; nothing prints the key:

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

    Then lock Bitwarden with the lock block above (its own block, not logged).

    Expected of the main block: `Syncing complete.`, `Item created: yes`, then `Old item deleted` (nothing, when there was no old item; `Item created: no` keeps the old item and its key, and the block is run again once the cause is fixed), then `Syncing complete.`; the key reaches `jq` from a file in `/dev/shm` (`--rawfile`), never on a command line, and the file is shredded at once; the check of the new item ([check of a new Bitwarden item](setup/account-sign-in.md#checking-a-new-bitwarden-item)): `1 item(s) named rl-onprem - internal root CA`, `notes: set` and `fields: SHA-256 fingerprint`, then `Fingerprint matches the cluster's root`, which shows the saved root **works** as the one in use; the lock block then prints `Your vault is locked.` The same commands, without the `old_id` lines, made the first copy after step 4.2's first sync. `bw create item` prints the item, key included, so its output goes to `/dev/null`.
7. **GitOps:** Talos creates the inline manifests' objects but never changes existing ones, so a manifest changed on a running cluster is synced with `talosctl upgrade-k8s --to <the Kubernetes version>`. Argo CD is already running from the inline manifests and syncs `russetleaf-gitops/bootstrap/onprem`; let the platform come up in sync-wave order. Cilium starts with its Gateway API on before Argo CD has installed the Gateway API CRDs, so once the `gateway-api` Application is synced, restart Cilium's operator and agents (`kubectl -n kube-system rollout restart deployment/cilium-operator`, then `kubectl -n kube-system rollout restart ds/cilium`); until then the `ingress` Application stays `Progressing` and the later waves wait. Once Argo CD has adopted Cilium and itself, set `bootstrap_inline_manifests` back to `false` and apply again. Grafana starts (wave -1) before External Secrets' AWS store exists, so its Dex client secret, synced by the `dex` Application in a later wave, and its Loki password for the gateway (step 6.3), synced by the `logging` Application, are both missing at its first start, and Grafana reads them only when it starts; once the `dex` Application is synced and the `logging` Application is `Healthy`, restart Grafana once (`kubectl -n monitoring rollout restart deployment/monitoring-grafana`), so that Google sign-in through Dex works (step 4.7) and its Loki data source has its password (`russetleaf-gitops/bootstrap/onprem/README.md`, "Grafana's Loki password on a fresh build"); then create the organization **Security**'s data source by hand (the runbook `grafana-security-org-missing.md` in `russetleaf-gitops`).
8. **Data:** restore MariaDB from the latest backup (from russetleaf-onprem or the Backup account; after a compromise, the latest from **before** it), and in Phase 2 MLflow's database, artifacts and DVC data; then **re-apply the erasure log** so people who asked to be erased stay erased ([ADR 1036](adr/1036-compliance-frameworks-and-privacy.md)); **re-apply the current passwords** by running the rotation job, since the restore brought back old user accounts ([ADR 1047](adr/1047-in-cluster-credentials-and-rotation.md)); **flush the object cache**; confirm media is present (or copy it back).
9. **Images:** if GHCR is unavailable, rebuild and re-sign the images from source, and update the version pins.
10. **Checks:** site, admin sign-in, the summarizer (Phase 2), monitoring and alerts, backups running again.
11. **aws.russetleaf.dev** (Phase 3, if needed): re-apply `envs/aws-edge`, then `demo-up` when wanted.

## Drills

The drills that prove this plan (restores from each copy, the full disaster drill, control-plane recovery, the cold start, the late-copy alert, the GitLab clone, and the break-glass kit check with its compromise tabletop) are scheduled, run and reported by the [exercise program](../exercises.md#calendar). Each drill ends with an after-action report in `docs/postmortems/`, and this document is updated whenever a drill finds something wrong.
