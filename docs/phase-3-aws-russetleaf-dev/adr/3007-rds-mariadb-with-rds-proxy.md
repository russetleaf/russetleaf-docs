# ADR 3007: RDS for MariaDB behind RDS Proxy, with IAM authentication

- **Status:** Accepted; credential hardening added 2026-11-03
- **Date:** 2026-11-02
- **Applies to:** aws.russetleaf.dev's database, `russetleaf-wordpress`'s `db.php` drop-in, `russetleaf-infra/envs/aws`
- **Phase:** 3

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27):** three facts behind this decision have changed:
>
> - **IAM authentication's connection rate:** the RDS user guide's page on IAM database authentication no longer recommends it only for low connection rates, and since June 30, 2026 "IAM database authentication performance now scales with available instance resources" for RDS for MariaDB, MySQL and PostgreSQL ([Amazon RDS Enhances IAM Database Authentication with Connection Rate Scaling](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-rds-iam/), [IAM database authentication for MariaDB, MySQL, and PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html), read 2026-12-27). For throttling, AWS still advises "connection pooling using RDS Proxy in order to reuse established connections" ([Troubleshooting for IAM DB authentication](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.Troubleshooting.html)), so the proxy keeps its pooling and failover reasons; the second alternative below no longer rests on an AWS limit.
> - **End-to-end IAM authentication through RDS Proxy:** since September 12, 2025 the proxy can connect to the database with IAM authentication "instead of retrieving credentials from Secrets Manager" ([Configuring IAM authentication for RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-iam-setup.html)). The announcement names MySQL and PostgreSQL only ([Amazon RDS Proxy announces support for end-to-end IAM authentication](https://aws.amazon.com/about-aws/whats-new/2025/09/amazon-rds-proxy-end-to-end-iam-authentication)), and the RDS Proxy page's MariaDB limitations neither list nor exclude it ([Amazon RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html)). If it works for MariaDB, the proxy's `wordpress` password, its secret and its rotation would no longer be needed; whether to test it in Phase 3 step 1.6 is open. (2026-12-29: AWS's page on creating a proxy now says of the IAM default authentication scheme, "This option is supported for MySQL, PostgreSQL, and MariaDB engine families only" ([Creating a proxy for Amazon RDS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-creating.html)); the test and the secret's removal are a pending brief in the [step 1.6 spec](../../specs/phase-3/1.6-database-and-cache.md#decisions), decision 2.)
> - **OpenTofu versions:** ephemeral resources and write-only attributes both arrived in OpenTofu 1.11 ([OpenTofu v1.11.0](https://opentofu.org/blog/opentofu-1-11-0/), December 9, 2025), not ephemeral resources in 1.10 as this ADR first said (corrected below on 2026-12-29, with the second alternative's connection-rate reason); the 1.10 release notes list neither ([OpenTofu 1.10.0: A Well-Seasoned Release](https://opentofu.org/blog/opentofu-1-10-0/)). The minimum version is 1.11.

## Context

On premises, MariaDB runs in the cluster with operator-generated passwords (Phase 1). The AWS design should show the managed equivalent and the cloud's stronger option: an application with **no database password at all**. WordPress opens a new connection on almost every request, and the site's backups must move between the two sites without conversion.

## Decision

- **RDS for MariaDB, Multi-AZ** (same engine as on premises, so russetleaf.dev's logical backups restore directly), in private subnets, TLS required, restored from the final snapshot each demo.
- **RDS Proxy** in front of it, with **IAM authentication required**: WordPress's `db.php` drop-in signs a 15-minute **IAM auth token** with its Pod Identity role (`rds-db:connect` on the proxy's `wordpress` user); the proxy logs in to RDS with a password from Secrets Manager that only the proxy can read. The proxy also pools connections and keeps failovers to seconds. Its engine family is `MYSQL`: RDS Proxy has no MariaDB value (the CLI's `--engine-family` takes `MYSQL`, `POSTGRESQL` or `SQLSERVER`), and the RDS API says "For Aurora MySQL, RDS for MariaDB, and RDS for MySQL databases, specify `MYSQL`" ([CreateDBProxy](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_CreateDBProxy.html), [Creating a proxy for Amazon RDS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-creating.html), read 2026-12-29). The [step 1.6 spec](../../specs/phase-3/1.6-database-and-cache.md) and `russetleaf-infra` pull request #129 (`modules/rds-mariadb`, `engine_family = "MYSQL"`) use the same value.
- **The master password** is managed and rotated by RDS (`manage_master_user_password`); a small `db-setup` Job creates the `wordpress` user.
- **Early test, with a fallback:** confirm PHP's MariaDB client can send IAM tokens to RDS Proxy before building on it (Phase 3 step 1.6). If it cannot, use password login to the proxy with a **Secrets Manager-rotated** password (alternating users), synced by External Secrets; the chart's `database.auth` setting switches between the two.
- **ElastiCache Valkey** as the object cache, matching Valkey on premises.

### Credential hardening

- **The proxy's `wordpress` password is rotated:** Secrets Manager automatic rotation for MariaDB (for example, every 30 days). Only RDS Proxy uses this password, and the proxy reads the new value from the secret, so WordPress is unaffected.
- **No database password in OpenTofu state:** OpenTofu creates the `wordpress` secret with an **ephemeral** random password (the ephemeral `aws_secretsmanager_random_password` resource) written through the secret's **write-only** `secret_string_wo` argument, so the value is never saved in state or plan files; a version number is bumped to set a new value. OpenTofu never reads the secret back: the `db-setup` Job reads it from Secrets Manager when it runs. Letting Secrets Manager generate the value is not enough on its own, because a non-ephemeral data source or a read-back would still save it in state. (Ephemeral resources and write-only arguments both need OpenTofu 1.11 or later ([OpenTofu v1.11.0](https://opentofu.org/blog/opentofu-1-11-0/)); confirm the AWS provider's support when building.)
- **The `db-setup` Job is tightly scoped:** its own Pod Identity role may read only the master secret and the `wordpress` secret; a CiliumNetworkPolicy allows it to reach only the RDS endpoint; it is deleted after it succeeds (Argo CD hook delete policy `HookSucceeded`); it runs only during syncs, so the master credential is never held by a long-running pod.
- **Passwords as files, never environment variables:** wherever WordPress uses a password (the fallback on aws.russetleaf.dev and the on-premises sites), it is mounted from a Kubernetes Secret as a file and read through `WORDPRESS_DB_PASSWORD_FILE`, not `WORDPRESS_DB_PASSWORD`, in line with the Kyverno rule from [ADR 1032](../../phase-1-russetleaf-dev/adr/1032-defense-in-depth.md).
- **The Valkey AUTH token is regenerated on every `demo-up`** (ephemeral, write-only, never in OpenTofu state), so it changes each demo without a rotation job.
- **The early PHP IAM token test stays first** (Phase 3 step 1.6): it is the one open risk in the design.

## Alternatives considered

- **Aurora MySQL:** Aurora does not offer MariaDB; switching engines would break the shared backups.
- **Direct IAM authentication to RDS, without a proxy:** since June 30, 2026, "IAM database authentication performance now scales with available instance resources" ([Amazon RDS Enhances IAM Database Authentication with Connection Rate Scaling](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-rds-iam/)), so the connection rate is no longer an AWS limit against it (the Update of 2026-12-27); the proxy is kept for its connection pooling, which AWS still advises against IAM authentication's throttling, and for failovers in seconds, since WordPress opens a new connection on almost every request.
- **MariaDB in the EKS cluster** (as on premises): cheaper, but gives up the managed database's Multi-AZ failover, automated backups and IAM authentication, which the AWS design relies on.

## Consequences

- In the cloud, the application holds no database secret; on premises, secrets are minimized, generated and isolated instead.
- RDS Proxy adds about $0.03 an hour during demos.
- The IAM token path is the one uncertain part of the design, with a tested fallback.
- Every remaining password is machine-generated, kept out of Git and OpenTofu state, readable only by the component that needs it, and rotated.

## When to revisit

- The early test fails: adopt the rotated-password fallback and record it here.
- aws.russetleaf.dev becomes always-on: review instance size, Multi-AZ cost and Reserved Instances.

## Open items

- Phase 3 step 1.6: the PHP IAM token test, RDS, RDS Proxy and Valkey; step 3.1: WordPress on the proxy; step 3.2: the seed and snapshot cycle.

## References

- AWS: ["IAM database authentication for MariaDB, MySQL, and PostgreSQL"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html), checked 2026-12-27
- AWS: ["Troubleshooting for IAM DB authentication"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.Troubleshooting.html), checked 2026-12-27
- AWS: ["Amazon RDS Enhances IAM Database Authentication with Connection Rate Scaling"](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-rds-iam/), checked 2026-12-27
- AWS: ["Amazon RDS Proxy"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html), checked 2026-12-27
- AWS: ["Configuring IAM authentication for RDS Proxy"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-iam-setup.html), checked 2026-12-27
- AWS: ["Amazon RDS Proxy announces support for end-to-end IAM authentication"](https://aws.amazon.com/about-aws/whats-new/2025/09/amazon-rds-proxy-end-to-end-iam-authentication), checked 2026-12-27
- AWS: ["CreateDBProxy"](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_CreateDBProxy.html) (`EngineFamily`: `MYSQL` for RDS for MariaDB), checked 2026-12-29
- AWS: ["Creating a proxy for Amazon RDS"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-creating.html) (the CLI's `--engine-family` values), checked 2026-12-29
- AWS: ["Amazon RDS Proxy Pricing"](https://aws.amazon.com/rds/proxy/pricing/), checked 2026-12-27
- AWS: ["What is Amazon Aurora?"](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/CHAP_AuroraOverview.html), checked 2026-12-27
- AWS: ["Password management with Amazon RDS and AWS Secrets Manager"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html), checked 2026-12-27
- AWS: ["Lambda function rotation strategies"](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotation-strategy.html), checked 2026-12-27
- AWS: ["Learn how EKS Pod Identity grants pods access to AWS services"](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html), checked 2026-12-27
- OpenTofu: ["OpenTofu v1.11.0"](https://opentofu.org/blog/opentofu-1-11-0/), checked 2026-12-27
- OpenTofu: ["OpenTofu 1.10.0: A Well-Seasoned Release"](https://opentofu.org/blog/opentofu-1-10-0/), checked 2026-12-27
- HashiCorp: ["Ephemeral: aws_secretsmanager_random_password"](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/ephemeral-resources/secretsmanager_random_password.html.markdown), checked 2026-12-27
- HashiCorp: ["Resource: aws_secretsmanager_secret_version"](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/secretsmanager_secret_version.html.markdown), checked 2026-12-27
