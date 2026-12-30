# ADR 1043: Database encryption at rest and TLS on every connection

- **Status:** Accepted
- **Date:** 2026-11-03
- **Applies to:** every MariaDB database: russetleaf.dev production and staging (MariaDB Operator), MLflow's metadata (Phase 2), RDS for MariaDB and RDS Proxy (Phase 3), and the database backups
- **Phase:** 1. Phase 2 applies it to MLflow's database; Phase 3 applies it to RDS.

> **Update ([step 4.5 spec](../../specs/phase-1/4.5-database-and-cache.md), 2026-12-26):** MariaDB Operator 26.10.2, read in its documentation and source, meets this ADR on premises without an exception. It writes **`tls_version = TLSv1.3`** into the server's configuration **whenever `tls.enabled` is set**, so the server accepts TLS 1.3 only, stricter than "TLS 1.2 or later" below, and with `tls.required` also `require_secure_transport = true`; replication connects with `MASTER_SSL` and the server's certificate verified; the operator's own connections and its backup and restore Jobs use TLS with the server verified. There is **no backup user:** the operator's backup Job connects as **root**, with root's Secret, so "`REQUIRE SSL` on the backup user" below falls to root's connection, which `require_secure_transport` already forces onto TLS. What only the cluster can confirm is listed under "Open items".

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** once the replica-recovery change built on 2026-12-27 is applied, the database backup bucket also holds **physical backups** (`mariadb-backup`), used only to rebuild a broken replica (the template `mariadb-replica-bootstrap`; [ADR 1020](1020-three-node-ha-onprem-cluster.md)). They are copies of the whole data directory, every user's password hash included, so they sit under their own prefix, `mariadb-physical/`, written and read only by the IAM user `rl-onprem-db-physical-backup`; the backup, restore and staging users are scoped to `mariadb/` and cannot reach them. They are encrypted with the same customer-managed key (SSE-KMS, with the S3 Bucket Key), whose key policy now also names that user; the key policy cannot tell the two prefixes apart, so IAM is the boundary between them. The upload uses TLS, as the logical backups do.

> **Update (2026-12-29):** Talos v1.15.0 was released on 2026-12-23 ([Talos: Release v1.15.0](https://github.com/siderolabs/talos/releases/tag/v1.15.0)); the "Disk Encryption" reference below cites the v1.14 documentation, and is read again against the v1.15 documentation when the nodes move to 1.15. Among its changes, the release makes the container runtime wait for the TPM lock ("CRI Waits for the TPM Lock"), which bears on the encrypted, TPM-sealed volume this ADR relies on.

## Context

The databases were encrypted at rest (Talos disk encryption on premises; RDS encryption on AWS) and TLS was required for WordPress's own connections, but several gaps remained:

- TLS was required **per user** (the `wordpress` user on premises), not by the server, so other connections were not covered:
    - replication between the primary and the replica
    - the backup user
    - the `db-setup` Job's direct connection to RDS
    - MLflow's connection
- RDS encryption was mentioned without a key, and the database backups used S3's default encryption, although the dumps hold commenters' email addresses and the users' password hashes.

Cilium's WireGuard encryption already protects pod traffic between on-premises nodes, but "always TLS" should be enforced by the database, not depend on each client's settings or on the network layer.

## Decision

**In transit: the server refuses anything but TLS.**

- **`require_secure_transport = ON`** on every MariaDB server: russetleaf.dev production and staging (in the `MariaDB` resource's configuration), the MLflow database, and the RDS parameter group. A connection without TLS is refused, whatever user or client makes it.
- **TLS 1.2 or later only** (`tls_version = TLSv1.2,TLSv1.3`).
- **On-premises certificates** from the internal CA (cert-manager), renewed automatically; clients verify the server certificate against that CA.
- **Replication over TLS:** MariaDB Operator's replication connections, and its own management connections, use TLS. Confirm that the installed operator version supports this for replication and backups; if a component cannot use TLS, record the exception here with its compensating control (Cilium WireGuard between nodes).
- **Users also require TLS** (`REQUIRE SSL` on the `wordpress`, backup and MLflow users), as a second layer if the server setting is ever lost.
- **AWS:**
    - RDS Proxy keeps `require_tls = true` for clients.
    - With `require_secure_transport` on the instance, the proxy's own connections to RDS must use TLS too.
    - The `db-setup` Job connects to RDS with TLS, verifying the server against the RDS CA bundle.

**At rest: encrypted everywhere, with keys under the project's control where the data leaves the cluster.**

- **On-premises:** the database volumes come from local-path-provisioner under `/var/mnt/local-path-provisioner`, a Talos user volume on its own **encrypted, TPM-sealed** partition ([ADR 1031](1031-kubernetes-component-hardening.md)). A test confirms this, so a volume cannot end up on an unencrypted disk.
- **RDS:** `storage_encrypted = true` with a **customer-managed KMS key** in russetleaf-aws. Automated backups, final snapshots and instances restored from them are encrypted with the same key.
- **Database backups in S3:** **SSE-KMS with a customer-managed key** and an **S3 Bucket Key** (fewer KMS requests, lower cost). The key policy lets only the backup role (write), the restore and staging-data Jobs (read) and S3 replication use it. The Backup account's copies already use their own customer-managed key.

**Checks**

- A client with TLS turned off (`--ssl=0` or `--skip-ssl`, depending on the client) is refused, on every server.
- `SHOW STATUS LIKE 'Ssl_cipher'` is non-empty for WordPress, replication, backup and MLflow sessions.
- `talosctl` shows the partition holding `/var/mnt/local-path-provisioner` as encrypted.
- Security Hub's RDS encryption check passes.
- Reading a backup object with a role outside the key policy fails.

## Alternatives considered

- **TLS required per user only (the previous design):** misses replication, operator and tooling connections, and depends on each user being created correctly.
- **Relying on Cilium WireGuard instead of database TLS:** encrypts traffic between nodes but not between pods on the same node, and is a network-layer control that the database cannot verify.
- **Client-side encryption of backups** (for example, GPG before upload): protects even against a compromised AWS account, but adds key handling to every restore and staging refresh; the customer-managed key, the separate Backup account and Object Lock cover the realistic threats.
- **S3-managed keys (SSE-S3) for backups:** free and automatic, but any identity with S3 read access can read the dumps; a customer-managed key adds a second, separately controlled permission.

## Consequences

- Every database connection on both sites is encrypted, enforced by the server.
- Backups and snapshots can only be read by roles the key policies name. On premises, the account's administrators can change the backup key's policy or create an access key for a user it names, so the key policy alone does not keep them out; whether that is detected, denied or accepted is decision 6 in the [step 2.5 spec](../../specs/phase-1/2.5-disaster-recovery-copies.md#decisions) ([project review](../../reviews/project-review-2026-12-27.md), finding `7a`).
- About $1 a month per customer-managed key (the backup key on premises; the RDS key in russetleaf-aws, only while it exists).
- A slight TLS handshake cost on new connections, negligible at this scale, and absorbed by RDS Proxy's pooling on AWS.
- Certificate expiry becomes a failure mode; cert-manager renews the certificates, and its certificate-expiry alert covers them.

## When to revisit

- MariaDB Operator gains certificate-based users: consider passwordless `REQUIRE X509` on premises (see the Phase 1 design's [Database access and credentials](../design.md#database-access-and-credentials)).
- A component cannot use TLS: record the exception and its compensating control here.

## Open items

- Phase 1 step 4.5: **answered from MariaDB Operator 26.10.2's documentation and source** (step 4.5 spec, task notes), each still **to be confirmed in the cluster** by the step's acceptance tests ([`platform/mariadb/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/mariadb/README.md)):
    - **Server-wide TLS:** `tls.enabled` makes the operator write `tls_version = TLSv1.3`, and `tls.required` `require_secure_transport = true`; `myCnf` repeats `require_secure_transport = ON`. Cluster test: a connection with `--skip-ssl` is refused, and `require_secure_transport` is `ON`.
    - **Replication and the operator's connections over TLS:** replication runs `CHANGE MASTER TO ... MASTER_SSL=1, MASTER_SSL_VERIFY_SERVER_CERT=1` with the operator's client certificate; the operator, the backup and the restore Jobs connect with `--ssl --ssl-verify-server-cert`. No exception is needed. Cluster test: `Master_SSL_Allowed` and `Master_SSL_Verify_Server_Cert` `Yes` on the replica, and a backup that succeeds while the server refuses connections without TLS.
    - **User requirements:** `REQUIRE SSL` on `wordpress_a` and `wordpress_b`. There is **no backup user:** the backup Job connects as root, whose rotation covers it.
    - **A changed password is applied by the operator:** a Secret labeled `k8s.mariadb.com/watch` triggers `ALTER USER` at once, and every reconcile of a `User` (every 10 hours by default) runs `ALTER USER` with the Secret's value.
    - **Passwords after a restore:** the logical dump holds only the `wordpress` database, not the `mysql` schema, so a restore brings back no user or password; and the operator's periodic `ALTER USER` would re-apply the current passwords anyway. Cluster test: the restore drill.
    - **Root can be rotated:** a new value in `mariadb-root` is applied with `ALTER USER` on `root@localhost` and `root@%`, reverted if it fails, and passed to the members' agents. Cluster test: the rotation run.
    - **The encrypted volume:** `talosctl` shows the volume holding `/var/mnt/local-path-provisioner` as `luks2` with a TPM key, and the StatefulSet keeps its claims (`Retain`). Cluster test.
- Phase 1 step 2.3: the customer-managed key for the database backup bucket.
- Phase 2 step 4.4: TLS for MLflow's database.
- Phase 3 step 1.6: the RDS key, the TLS settings and the tests.

## References

- AWS: ["CreateDBProxy"](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_CreateDBProxy.html) (`RequireTLS`), checked 2026-12-27
- AWS: ["Encrypting Amazon RDS resources"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.Encryption.html), checked 2026-12-27
- AWS: ["Pricing - AWS Key Management Service (KMS)"](https://aws.amazon.com/kms/pricing/), checked 2026-12-27
- AWS: ["RDS Proxy concepts and terminology"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.howitworks.html), checked 2026-12-27
- AWS: ["Reducing the cost of SSE-KMS with Amazon S3 Bucket Keys"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html), checked 2026-12-27
- Cilium: ["WireGuard Transparent Encryption"](https://docs.cilium.io/en/stable/security/network/encryption-wireguard/), checked 2026-12-27
- MariaDB: ["Server System Variables"](https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables) (`require_secure_transport`), checked 2026-12-27
- MariaDB: ["SSL/TLS System Variables"](https://mariadb.com/docs/server/security/securing-mariadb/encryption/data-in-transit-encryption/ssltls-system-variables) (`tls_version`), checked 2026-12-27
- MariaDB Operator: ["TLS"](https://github.com/mariadb-operator/mariadb-operator/blob/main/docs/tls.md), checked 2026-12-27
- Sidero Labs: ["Disk Encryption"](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/storage-and-disk-management/disk-encryption), checked 2026-12-27
