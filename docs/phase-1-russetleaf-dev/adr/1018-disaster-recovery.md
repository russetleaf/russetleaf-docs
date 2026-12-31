# ADR 1018: Disaster recovery with off-account immutable copies and a break-glass kit

- **Status:** Accepted; updated by [ADR 1019](1019-aws-multi-account-sra.md); Kubernetes backup approach, Backup-account keys, monitoring and monthly copies added 2026-11-03; encryption changed from `age` to GPG, and the kit's storage set, 2026-11-05; the R2 copies encrypted with `age` and a post-quantum key, 2026-12-07
- **Date:** 2026-11-01
- **Applies to:** both sites, the AWS accounts, and the supporting services (GitHub, Cloudflare, Google, the domain registrar)
- **Phase:** 1. Later: Phase 3 adds aws.russetleaf.dev's logical dump at `demo-down` and its restore drill.

> **Update ([ADR 1019](1019-aws-multi-account-sra.md), 2026-11-01):** The Organization now has a **dedicated management account** that runs nothing (rather than the workload account acting as management), and the Backup account sits in the **Security OU** alongside **Security Tooling** and **Log Archive**. CloudTrail logs are in the Log Archive account's locked buckets rather than replicated from a workload account. Member accounts have no root credentials (centralized root access management), so the break-glass kit holds only the management account's root access plus the Identity Center logins.

> **Update ([decision log](../plan.md#decision-log), 2026-11-05):** the copy outside AWS is encrypted with **GPG** instead of `age`, so one tool covers every encryption job; the private key is kept only in the break-glass kit, and can move onto a YubiKey later. The break-glass kit is kept in Bitwarden, as a printed copy in a safe, and as a passphrase-encrypted copy in Google Drive and OneDrive ([break-glass kit setup guide](../setup/break-glass-kit.md)).

> **Update ([decision log](../plan.md#decision-log), 2026-12-07):** the copies in Cloudflare R2 are encrypted with **`age`** (1.3 or later) to a **post-quantum hybrid key** (ML-KEM-768 with X25519) instead of the GPG key, because they hold every Secret and could be recorded and decrypted once elliptic-curve cryptography is broken, and GnuPG's post-quantum keys are not yet in a stable release ([cryptography inventory](../../security/cryptography.md)). The cluster holds only the public key (the recipient); the private key (the identity) is kept only in the break-glass kit. The break-glass kit and the vault exports keep `gpg --symmetric` with the kit passphrase, which is not affected.

> **Update ([step 2.5's spec](../../specs/phase-1/2.5-disaster-recovery-copies.md), 2026-12-31):** the Decision section's wording now matches the 2026-12-07 update above: the R2 copies are encrypted with `age`, and only the kit's own copy in the cloud uses `gpg --symmetric`.

> **Update ([decision log](../plan.md#decision-log), 2026-12-20):** the **media** are copied to Cloudflare R2 too, from step 2.5, because losing the AWS management account for good loses every member account and every copy in them (risk R21), and the media, unlike the database, have no other copy outside AWS. The way they are kept there, since the dumps' 35-day expiry cannot apply to files still in use, is set by step 2.5's spec.

> **Update ([ADR 1054](1054-opentofu-state-and-plan-encryption.md), 2026-11-06):** OpenTofu encrypts its state before writing it, so the state copies in the Backup account are opened with the **state passphrase from the break-glass kit**, still without any access to the russetleaf-shared-services account or its keys.

> **Update ([decision log](../plan.md#decision-log), 2026-11-23):** the printed and encrypted copies of the break-glass kit hold only the **root credentials** (AWS root, Bitwarden's recovery details and API key, the two Google Accounts, Microsoft, the GPG key and the YubiKeys - PINs). Every other secret that cannot be regenerated, the Talos secrets bundle and the state passphrase among them, is kept in Bitwarden, the kit's working copy, and in the encrypted vault exports kept with the kit ([break-glass kit setup guide](../setup/break-glass-kit.md)).

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** Veeam's pricing page no longer lists the free edition of Kasten for small clusters that Alternatives considered names: its only free offer is a 60-day Enterprise Trial, and the editions after it are paid subscriptions ([References](#references)). The decision stands: Kasten was set aside for its weight and its overlap with GitOps and the database dumps, and a paid license only adds to that.

## Context

The design could already rebuild most things from code (OpenTofu, GitOps, image builds), back up the databases (MariaDB to S3 every 6 hours; RDS snapshots), version media, and roll back changes ([ADR 1016](1016-rollback-strategy.md)). But:

- **All recovery material was in one AWS account and one region**: backups, OpenTofu state, Secrets Manager, CloudTrail. An account compromise, a closed account, or a long regional outage could take the backups with it.
- **No scenarios were written down** beyond single-component failures.
- **Recovery depended on unbacked-up access**: AWS root and MFA recovery, GitHub and Cloudflare recovery codes, Google access, registrar logins, Talos secrets.
- **No bootstrap order from zero**, and no full-scale drill.

## Decision

- **A separate backup AWS account** (in an AWS Organization), holding **S3 Object Lock** buckets in **`us-west-2`** (30-day retention; governance mode first, compliance mode once proven), receiving **S3 replication** from the main account's backup, OpenTofu state, media and CloudTrail buckets through a write-only replication role. Access through a separate login kept in the break-glass kit.
- **aws.russetleaf.dev's database:** a logical dump at every `demo-down`, stored in its backup bucket and replicated (instead of cross-account snapshot copies, which would need KMS key sharing).
- **Daily repo mirrors** (`git bundle`) of every repo (the four code repos and `russetleaf-docs`) into the backup account, through a write-only OIDC role. Images and charts are rebuilt rather than copied.
- **A copy outside AWS:** a daily job on the on-premises cluster encrypts the latest MariaDB dump and etcd snapshot with **`age`** to a post-quantum hybrid key (the cluster holds only the recipient, the public key; the identity, the private key, is kept only in the break-glass kit) and uploads them with `rclone` to a **Cloudflare R2** bucket with a **bucket lock** rule of 30 days (objects deleted after 35). It covers the worst case, losing or compromising the AWS management account and with it the whole Organization. The project already has a Cloudflare account, R2 has no download charges, and data this small fits its free tier (check current terms); the bucket and its lock rule are managed with OpenTofu's Cloudflare provider where supported. The R2 token is limited to that bucket and kept in Secrets Manager.
- **The copies do not depend on the accounts they protect against:** replication explicitly includes KMS-encrypted objects and re-encrypts each copy with a **key owned by the Backup account**, so losing a workload account, or its keys, leaves the copies readable. The quarterly restore drill proves it by signing in only to the Backup account.
- **Every copy is watched:** replication failure events, a daily freshness check run from the Backup account's side (`BackupCopiesStale`), and failure alerts on each copy job, so a copy that stopped arriving is found within a day, not during a disaster.
- **Monthly copies kept for 12 months,** made inside the Backup account from its own daily copies (Object Lock 365 days, Glacier Instant Retrieval), for damage found after the 35-day copies have expired. They include everything that cannot be rebuilt except etcd snapshots, which hold every Secret. They keep personal data for up to a year, recorded in the retention schedule and covered by the erasure log ([ADR 1036](1036-compliance-frameworks-and-privacy.md)).
- **No cluster-level backup tool:** Kubernetes objects are restored by **Argo CD from Git**, and data from **its own application-consistent backups** (MariaDB logical dumps, S3 versions and replicas). The weekly **etcd snapshots** are only for losing the control plane: restoring one rewinds the whole cluster, so they are never used to recover a single namespace or resource. Every stateful component is listed in the [disaster recovery plan](../disaster-recovery.md) as either backed up or rebuildable, and recovering deleted resources has its own runbook (`restore-deleted-resources.md`).
- **Regenerate secrets rather than copy them**, except those that cannot be regenerated (account access, the Talos secrets bundle), which go in the **break-glass kit**: the password manager, a printed copy of the essentials in a safe, and a copy encrypted with `gpg --symmetric` and the kit passphrase in Google Drive and OneDrive.
- **A written plan** (the [disaster recovery plan](../disaster-recovery.md)): an asset inventory, scenarios with data-loss and recovery-time targets and procedures, and the bootstrap order from zero.
- **Drills:** monthly restore; quarterly restore from the backup account; a yearly full "on-premises environment destroyed" rebuild using only the kit and backups; a once-then-yearly aws.russetleaf.dev restore; a 6-monthly break-glass kit check.

## Alternatives considered

- **Cross-region copies in the same account:** protects against a regional outage, but not against an account compromise or loss.
- **AWS Backup with a logically air-gapped vault:** a managed option for immutable cross-account backups, but adds cost and setup for data that is mostly plain S3 objects; S3 replication with Object Lock achieves the same here.
- **Other providers for the off-AWS copy** (Backblaze B2 with Object Lock, Google Cloud Storage or Azure Blob with retention locks): equally suitable; R2 was chosen because the Cloudflare account already exists.
- **AWS DataSync to Azure or Google Cloud Storage:** supports those destinations, but is built for large migrations, charges per GB and, for some locations, needs an agent instance; heavy machinery for a few MB of dumps, and it runs inside the AWS account whose loss the copy is meant to survive.
- **Copying every secret:** simpler restores, but spreads secrets across more places; regenerating is safer and the plan lists what to regenerate.
- **Velero** (backs up Kubernetes objects, and volumes through CSI snapshots or file-level copies with Kopia, to S3): the usual tool for cluster backups and namespace-level restores, but most of what it captures is already in Git (and restoring it can conflict with Argo CD); local-path-provisioner has no snapshot support, so volume backups would be file copies of a running database, which are not consistent without freeze hooks, whereas the logical dumps are; and it adds a server, a per-node agent (roughly 100–300 MB per node) and a second backup system to monitor and drill. Worth adopting if stateful workloads without their own backup tools appear, or if the cluster moves to storage with snapshots.
- **Kasten K10** (Veeam): application-aware backups with a policy UI; free for small clusters, but heavier than Velero, with the same overlap with GitOps and the database dumps.
- **Copies encrypted with the source accounts' keys** (the replication default when SSE-KMS objects are included without a destination key): simpler key policies, but a lost or compromised workload account, or a key scheduled for deletion, would make its copies unreadable.
- **Longer retention for the daily copies instead of monthly ones** (for example, 1 year of daily copies): finer recovery points for old damage, but about twelve times the storage and the same personal-data trade-off; monthly is enough for damage found late.
- **No copies older than 35 days:** minimizes how long personal data is kept, but leaves nothing to restore from if corruption or a compromise is found late.
- **Mirroring images to a second registry:** unnecessary, since images are reproducible from the mirrored source and re-signed on rebuild.

## Consequences

- Backups survive an account compromise, an account loss, and malicious deletion (for 30 days), not just hardware failures.
- One more AWS account to secure (root login with MFA, no day-to-day use), and an AWS Organization to manage.
- A few cents a month for storage and replication.
- **Security Hub backup findings:** AWS Backup is not used, so Security Hub may report resources (for example, RDS instances, S3 buckets) as not covered by a backup plan. These findings are **suppressed with a recorded reason** pointing to this ADR (S3 replication with Object Lock, MariaDB Operator backups, RDS automated backups, final snapshots and logical dumps cover them), rather than left open; the weekly Security Hub review checks no new kind of backup finding appears.
- Recovery is documented and rehearsed; a full rebuild's real duration is known.
- The break-glass kit becomes critical: it must be kept current and its printed copy stored safely.

## When to revisit

- aws.russetleaf.dev becomes always-on or holds user data: consider a warm standby in `us-west-2` and AWS Backup.
- The data grows enough that the off-AWS copy leaves R2's free tier, or more than the database and etcd need a copy outside AWS (for example, the media).
- Data grows enough that replication or Object Lock costs matter.

## Open items

- Phase 1 steps 2.0 and 2.5: create the Organization and accounts, including the Backup account (2.0); create the locked buckets, replication and repo mirrors (2.5); test a restore from the backup account.
- Phase 1 step 0.1: assemble the break-glass kit.
- Phase 1 step 2.5: the encrypted R2 copy and its restore test; a quarterly restore from R2.
- Phase 1 step 7.10: the first full disaster drill; record the time in the [disaster recovery plan](../disaster-recovery.md).
- Phase 3 step 5.1: the logical dump at `demo-down`; restore it once from the backup account.
- Phase 1 step 7.8: `restore-deleted-resources.md` and its drill (a deleted staging namespace recovered from Git and backups).
- Phase 2 step 4.4: backups for MLflow's database (the model registry).
- Phase 1 step 2.5: Backup-account keys on every replication rule, replication monitoring, the freshness check and the monthly copies; Phase 2 steps 4.4 and 4.7 add the MLflow and DVC buckets to replication and the monthly copies.
- Phase 1 step 7.14: `cluster-compromise.md` and its tabletop.

## References

- AWS: ["Locking objects with Object Lock"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) (governance and compliance modes; "Object Lock works only in buckets that have S3 Versioning enabled"), checked 2026-12-27
- AWS: ["Object Lock considerations"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html) (Object Lock "does not protect against losing access to the encryption keys or encryption keys being deleted"), checked 2026-12-27
- AWS: ["Replicating encrypted objects (SSE-S3, SSE-KMS, DSSE-KMS, SSE-C)"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-config-for-kms-objects.html) ("By default, Amazon S3 doesn't replicate objects that are encrypted with SSE-KMS"; `ReplicaKmsKeyID` sets the key for the replicas; cross-account replication needs a customer managed key in the destination account), checked 2026-12-27
- AWS: ["Logically air-gapped vault"](https://docs.aws.amazon.com/aws-backup/latest/devguide/logicallyairgappedvault.html) (a vault with Vault Lock's compliance mode that can be shared with other accounts), checked 2026-12-27
- AWS: ["Transferring to or from other cloud storage with AWS DataSync"](https://docs.aws.amazon.com/datasync/latest/userguide/transferring-other-cloud-storage.html) (Google Cloud Storage and Microsoft Azure Blob Storage locations), checked 2026-12-27
- AWS: ["S3 Pricing"](https://aws.amazon.com/s3/pricing/) (S3 Standard $0.023 and Glacier Instant Retrieval $0.004 per GB-month in US East (N. Virginia), read from AWS's Price List API offer file for the Region), checked 2026-12-27
- Cloudflare: ["Pricing"](https://developers.cloudflare.com/r2/pricing/) ("There are no charges for egress for any storage class"; the free tier includes 10 GB-month of Standard storage), checked 2026-12-27
- Cloudflare: ["Bucket locks"](https://developers.cloudflare.com/r2/buckets/bucket-locks/) ("Bucket locks prevent the deletion and overwriting of objects in an R2 bucket for a specified period"), checked 2026-12-27
- The `age` project: ["FiloSottile/age: A simple, modern and secure encryption tool (and Go library)"](https://github.com/FiloSottile/age) ("Support for post-quantum keys is built into age v1.3.0 and later"), checked 2026-12-27
- Velero: ["File System Backup"](https://velero.io/docs/main/file-system-backup/) (the node agent DaemonSet and Kopia; file system backups are "less consistent than the snapshot approaches"; `hostPath` volumes are not supported), checked 2026-12-27
- Veeam: ["Veeam pricing: plans, editions, and ways to buy"](https://veeam.com/products/cloud/kubernetes-backup/pricing.html) (Kasten: a 60-day Enterprise Trial, then paid subscriptions), checked 2026-12-27
