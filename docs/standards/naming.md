# Naming standard

Every name the project chooses, for anything anyone creates, follows this standard ([ADR 1065](../phase-1-russetleaf-dev/adr/1065-naming-standard.md)). Machines, nodes and clusters follow [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md), summarized here. A step that creates something named gives its exact name from this standard ([documentation style guide](documentation.md)); something this standard does not cover gets a rule here first, proposed to the operator and recorded in the decision log, and only then a name.

A rule for a kind of thing names every provider it applies to; a new provider's thing of the same kind follows the existing rule, or a new rule is proposed to the operator before it is named.

## General rules

- **Lower case, words joined by hyphens,** ASCII letters, digits and hyphens only, unless the system requires otherwise (then its own convention, said in its section below; a system that refuses hyphens follows [systems that refuse hyphens](#systems-that-refuse-hyphens)).
- **A name says what the thing is for,** not what runs it, who made it or what hardware it is on, so it stays true when the implementation changes ([ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md)'s rule for machines, for everything).
- **No secrets, account IDs, personal names or personal email addresses** in a name: the repos are public, and account IDs are Internal ([why account IDs are not published](../security/policy.md#why-account-ids-are-not-published)). A personal account's own sign-in name is the one exception, and stays out of the repos.
- **Numbers are never reused:** a replacement gets the next number, so old logs and records keep pointing at the old thing.
- **The project code:** `russetleaf` names the project's top-level containers and identities, the few names read outside any one system (the GitHub organization and repos, the GitLab group and its projects, the AWS accounts, the Google Cloud project, the Cloudflare Zero Trust team name, the internal Google groups); `rl` names everything inside them. The short code is defined once, in [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md).
- **Site codes** ([ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md)): `onprem` (the on-premises environment, russetleaf.dev), `use1` and `usw2` (the AWS Regions), and `aws` for aws.russetleaf.dev as a whole. "dev" in russetleaf.dev is part of the domain, never a site or environment code.
- **Environment codes:** `prod`, `staging`, `shared`, as the `Env` tag already uses.
- **Scope comes first:** a name's scope follows the project code, `rl-<scope>-<purpose>[-<detail>]`, as in [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md)'s `rl-onprem-cp01`. The scope is a site code for anything that belongs to one site, even while only one site exists and even inside a container that belongs to that site; names for things that serve the whole organization carry no site. Inside AWS every name carries a scope (below). The one exception is objects inside a Kubernetes cluster (below).

## Across providers

Rules for a kind of thing that more than one provider has. A provider's section below refers to them rather than repeating them.

- **Organizational units,** in AWS Organizations and in the Google Admin console, are named in plain words for what they hold, each word capitalized, as the vendor's own guidance names them, without the project code: AWS's keep the Security Reference Architecture's names (`Security`, `Infrastructure`, `Workloads`, `Policy Staging`, `Suspended`) word for word; Google's follow its examples (`Finance`, `Human Resources`), such as `Service Users` (step 4.7 decision 20).
- **A person's user account** is their Workspace address, `<name>@russetleaf.dev` ([Google Workspace](#google-workspace), below), in Google Workspace and in AWS IAM Identity Center, where it is the **Username** ([AWS management account setup guide](../phase-1-russetleaf-dev/setup/aws-management-account.md)).

## Systems that refuse hyphens

A system that takes only letters, digits and underscores in a name gets the general form with underscores in place of the hyphens, `rl_<scope>_<purpose>[_<detail>]`, so the name still reads as the project code, the scope and the purpose. Every row of this standard, and every place in the documents that gives such a name, says why it uses underscores: that the system refuses hyphens, quoting or citing the vendor's rule (at its first use on a page, "(underscores, because the <system> refuses hyphens; [naming standard](#systems-that-refuse-hyphens))"). The systems:

- **The ER605 router:** every name takes only letters, digits and underscores ([the router](#the-router), below; [server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)).
- **Route 53 key-signing keys:** AWS's CreateKeySigningKey reads "`Name` can include numbers, letters, and underscores (_)." ([CreateKeySigningKey](https://docs.aws.amazon.com/Route53/latest/APIReference/API_CreateKeySigningKey.html)); the row is in the [AWS](#aws) table (Phase 3 step 1.2, decision 2).
- **Cloudflare lists:** "The name uses only lowercase letters, numbers, and the underscore ( `_`) character in the name", at most 50 characters ([Cloudflare, list names](https://developers.cloudflare.com/waf/tools/lists/#list-names)); a list is `rl_<scope>_<purpose>`, such as `rl_onprem_crowdsec_bans`, proposed in the [step 7.9 spec](../specs/phase-1/7.9-crowdsec.md) (decision 1, option B).

Identifiers inside a programming or configuration language are not names in this sense and follow that language's own rules rather than this section: OpenTofu's labels, variables and outputs ([OpenTofu](#opentofu), below), Python's identifiers, shell variables, and environment variables (upper case with underscores, as for [Actions secrets and variables](#git-and-github)). They need no note.

## Machines, nodes and clusters

`rl-<site>-<role><nn>`, for example `rl-onprem-cp03`; clusters `rl-<site>` (`rl-onprem`, `rl-use1`); a throwaway kind cluster that a CI run creates and deletes belongs to no site and is `rl-ci`. Other throwaway resources a CI run creates are `rl-ci-<purpose>-test` (`rl-ci-media-test` for a test bucket, `rl-ci-admin-test` for a test site's administrator). The roles, rules and inventory are in [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md).

## AWS

**Accounts** are `russetleaf-<name>`, each with a code used in profiles and as a qualifier:

| Account | Code | Workstation profiles |
|---|---|---|
| `russetleaf-management` | `mgmt` | `rl-mgmt-admin`, `rl-mgmt-readonly` |
| `russetleaf-security-tooling` | `security` | `rl-security-admin`, `rl-security-readonly` |
| `russetleaf-log-archive` | `logs` | `rl-logs-admin`, `rl-logs-readonly` |
| `russetleaf-backup` | `backup` | `rl-backup-admin`, `rl-backup-readonly` |
| `russetleaf-shared-services` | `shared` | `rl-shared-admin`, `rl-shared-readonly` |
| `russetleaf-onprem` | `onprem` | `rl-onprem-admin`, `rl-onprem-readonly` |
| `russetleaf-policy-test` | `policytest` | `rl-policytest-admin`, `rl-policytest-readonly` |
| `russetleaf-aws` (Phase 3) | `aws` | `rl-aws-admin`, `rl-aws-readonly` |

**Resources** are `rl-<scope>-<purpose>[-<detail>]`, at most 63 characters and within the service's own limit, and **every one carries a scope**, because AWS's organization-wide views (the organization trail, the Config aggregator, Cost Explorer, Security Hub) list every account's resources together:

- **a site code** for anything that belongs to one site: `onprem` for the resources russetleaf.dev uses from AWS (its buckets, secrets, mail and queues, in russetleaf-onprem), `aws` for aws.russetleaf.dev's (Phase 3); resources tied to one Region there (the network, the cluster, its nodes) take the Region's site code from [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md) instead (`use1`);
- **an account code** for anything that belongs to one account that is not a site's (`security`, `logs`, `backup`, `shared`, `mgmt`, `policytest`);
- **`org`** for anything that serves the whole organization: the Organization's foundations, guardrails, security services, cost controls and OpenTofu state.

A site's workload account has the site's own code (`russetleaf-onprem` is `onprem`), so a name scoped to that account and one scoped to that site are the same.

| Resource | Format | Example |
|---|---|---|
| S3 bucket | `rl-<scope>-<purpose>-<suffix>`: 8 random lowercase letters and digits from OpenTofu's `random_string`, kept in state; the name is read from OpenTofu's outputs; the shared global namespace rather than AWS's recommended account regional namespace, whose names contain the account ID, is an accepted departure ([ADR 1065](../phase-1-russetleaf-dev/adr/1065-naming-standard.md)) | `rl-org-opentofu-state-k3x9q2ab`, `rl-onprem-db-backups-<suffix>` |
| KMS key alias | `alias/rl-<scope>-<purpose>` | `alias/rl-org-opentofu-state` |
| IAM role or customer-managed policy | `rl-<scope>-<who uses it>-<purpose>` | `rl-shared-github-plan`, `rl-shared-github-apply` |
| Secrets Manager secret | `rl/<scope>/<area>/<name>`; a cluster's secrets `rl/<site>/<namespace>/<name>` | `rl/org/opentofu/state-passphrase`, `rl/onprem/wordpress/rest-api` |
| CloudWatch log group | `/rl/<scope>/<area>/<name>` (`/aws/…` is AWS's) | `/rl/org/alerts/sign-in` |
| SNS topic, SQS queue, EventBridge rule, CloudTrail trail, Config aggregator and conformance pack, Access Analyzer analyzer, Security Hub CSPM configuration policy | `rl-<scope>-<purpose>` | `rl-org-security-findings`, `rl-org-trail`, `rl-onprem-post-summaries` |
| Budget | `rl-<scope>-budget`: the consolidated one `rl-org-budget`, each account's `rl-<account code>-budget` | `rl-org-budget`, `rl-onprem-budget`, `rl-security-budget` |
| Cost Anomaly Detection monitor and subscription | `rl-org-anomaly-<what it watches, or how often it alerts>` | `rl-org-anomaly-services`, `rl-org-anomaly-daily` |
| CloudFront distribution (its comment) and origin access control | `rl-<scope>-<purpose>` | `rl-policytest-rcp-test` |
| Well-Architected Tool workload | `rl-<scope>-<purpose>` | `rl-org-platform-review` |
| RDS DB instance, RDS Proxy, DB subnet group and DB parameter group; ElastiCache replication group | `rl-<site>-<purpose>`: the site code, since the database holds the site's data ([Phase 3 decision log](../phase-3-aws-russetleaf-dev/plan.md#decision-log), 2026-12-29) | `rl-aws-wordpress`, `rl-aws-valkey` |
| RDS final DB snapshot | `<instance>-final-<yyyymmddthhmmssz>`, all in lower case, since RDS stores identifiers in lower case; the time, in UTC, is when the instance was created (the demo's start), because OpenTofu sets the final snapshot's name at creation with `plantimestamp()`, so later demos still sort later and the restore logic matches `<instance>-final-*` and takes the last by name | `rl-aws-wordpress-final-20261227t150000z` |
| Route 53 key-signing key (DNSSEC) | `rl_<scope>_ksk`, and `rl_<scope>_ksk_<YYYYMMDD>` (the date it is created) for the second key during a rotation: underscores, because Route 53 refuses hyphens ("`Name` can include numbers, letters, and underscores (_)", [CreateKeySigningKey](https://docs.aws.amazon.com/Route53/latest/APIReference/API_CreateKeySigningKey.html); [systems that refuse hyphens](#systems-that-refuse-hyphens)) | `rl_aws_ksk`, `rl_aws_ksk_20271229` |
| A resource created by hand for a test and deleted in the same procedure | `rl-<account code>-<purpose>-test`; a bucket adds 8 random lowercase letters and digits generated in the procedure (`tr -dc 'a-z0-9' </dev/urandom \| head -c 8`), and a resource with no name of its own takes it as its `Name` tag with the Region site code (`rl-<Region site code>-<purpose>-test`); a cluster's test secret in Secrets Manager is `rl/<site>/<namespace>/<purpose>`, its namespace ending `-test`, since the cluster's key may read only `rl/<site>/*`, except `rl/onprem/external-secrets/*`, its own entries; a test namespace is therefore never named `external-secrets` | `rl-policytest-rcp-test-k3x9q2ab`, `rl-policytest-rcp-test` (OAC), `rl-use1-tag-policy-test`, `rl/onprem/external-secrets-test/refresh` |
| A resource with no name of its own (VPC, subnet, security group, EC2 instance) | Its `Name` tag: [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md) for a machine, otherwise `rl-<Region site code>-<purpose>` | `rl-use1-wk`, `rl-use1-private-a` |

**Exceptions:** organizational units follow the rule [across providers](#across-providers); Organization policies (SCPs, RCPs, declarative, tag, AI services opt-out, chat applications, GuardDuty, S3 and Security Hub CSPM policies) are named in PascalCase by their effect (`DenyIAMUsers`), like AWS's own (`FullAWSAccess`); IAM Identity Center permission sets keep plain names (`admin`, `break-glass`, `read-only`), which the access portal shows and from which AWS builds the role names (`AWSReservedSSO_admin_…`). Tag keys are PascalCase (`Project`, `Site`, `Env`, `ManagedBy`, `Stack`), as the tag policy enforces.

## Bitwarden

- **Items:** `<subject> - <purpose>`, the purpose in lower case except for proper nouns. The subject is a machine's or device's name (`rl-onprem-cp01`, `YubiKeys`), or, for an account, `<provider> <account>`, **always with the account**, as the provider writes its name: `personal` for the operator's own accounts, `russetleaf` for the project's own account, organization or workspace, or the account's exact name where the provider shows one (an AWS account, a GitLab project, a GitHub App), or, where the project holds more than one account at the provider, the project tool that holds it (`OpenAI rl-cross-review - login`) (decision log, 2027-01-01). A retired account keeps `(retired)` after its name until it is deleted. A Slack channel's item adds the channel after the account.

    | Kind | Example |
    |---|---|
    | A machine's or device's | `rl-onprem-cp01 - firmware administrator`, `YubiKeys - PINs` |
    | An account's sign-in | `GitHub personal - operator login`, `Slack russetleaf - operator login`, `AWS russetleaf-management - root login`, `AWS Identity Center russetleaf - operator login` |
    | A key file on a machine, named the way its comment names the key (the comment `rl-onprem-ws01 russetleaf git signing`, also its title on GitHub and GitLab) | `rl-onprem-ws01 - RussetLeaf Git signing key` |
    | A token or key | `Slack russetleaf - bot token`, `Slack russetleaf #rl-security - incoming webhook`, `GitHub russetleaf-renovate - app private key`, `GitLab russetleaf/russetleaf-infra - personal access token` |
    | A project secret used with a tool | `OpenTofu russetleaf - state passphrase`, `GnuPG russetleaf - backups key` |
    | A retired account | `AWS russetleaf-management (retired) - root login` |
    | A retired key or passphrase | `OpenTofu russetleaf (retired v1) - state passphrase` |

- **Collections** in the project's Bitwarden organization: sentence case, by what they hold (`Shared accounts`).
- **Retired keys and passphrases** (a rotated key or passphrase kept until the last copy it protects has expired) add `(retired v<n>)` after the account, `<n>` being the generation it was, with the date it was retired and the date to delete it in the item's notes: `OpenTofu russetleaf (retired v1) - state passphrase`. A dated name would not do, since the date is in the notes and every rotation would otherwise invent a format; the generation matches the key provider's name in OpenTofu (`key_provider.pbkdf2.v1`). The current item's name is part of the retired one's, so a script reads either by its exact name (`bw list items --search '<name>'`, then the one item whose `.name` equals it), never with `bw get <field> '<name>'`, which searches and refuses when two items match.
- **The break-glass kit** is generated from the vault by these names ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md)), so a kit item is renamed in Bitwarden and in that guide together; a rename alone needs no new printed copy.

## Git and GitHub

- **Repos:** `russetleaf-<what it holds>` (`russetleaf-infra`), with a site scope for what belongs to one site (`russetleaf-onprem-jobs`, the private repository of the jobs that need the on-premises network, the only repository the self-hosted runners serve); the GitLab mirrors keep the same names.
- **Branches:** `<step>-<short description>` for plan-step work and `pm-<short description>` for work that belongs to no step, the same tags as Timewarrior's (`2.1b-specs`, `pm-naming-standard`), at most 50 characters. The prep agent's branches add `prep-` in front (`prep-6.1-kyverno-policies`). Every background agent's branch, the prep agent's included, adds `agent/` in front of that name, `agent/<task>` (`agent/prep-6.1-kyverno-policies`, `agent/pm-guard-hook-v3`), and work that cannot take a fast-forward goes to `agent/wip/<task>`; the prefix is not counted in the 50 characters, and it is what the rulesets of the agents' GitHub App match, as `agent/**/*` ([agent push credential spec](../specs/phase-1/agent-push-credential.md), decision 3, 2026-12-29). Renovate's are its own (`renovate/…`), and the promotion bot's are `promote/<image>-<version>` (`promote/wordpress-v1.4.0`).
- **Pull request titles:** `Step <n>: <what changed>`, or the change alone for work outside a step.
- **Releases and tags:** `v<major>.<minor>.<patch>` ([Semantic Versioning](https://semver.org/)) for the repos that release something (the WordPress chart and image, the summarizer); the other repos are not tagged.
- **Issue labels** come from `tools/plan_to_issues.py`: `phase-<n>`, `tier:<tier>`, `stage:<n>`. Release labels on a code repo's pull requests are `release:<part>` (`release:minor`, `release:major`), raising that part of the next version. Change-management labels are single lowercase words ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)): `change` (a change made by hand that changes no document), `problem` (a recurring cause) and, from Phase 1 step 8.2, `emergency` (on the pull request of an emergency change, counted in the deployment rework rate).
- **Environments:** by what they guard, in lower case (`apply`, `promote-prod`).
- **Actions secrets and variables:** upper case with underscores, the service first (`CLOUDFLARE_API_TOKEN`, `AWS_ROLE_PLAN`).
- **Workflow files:** `<what it does>.yml` in lower case with hyphens (`doc-checks.yml`, `staging-test.yml`); the workflow's `name:` is the file name without `.yml` (`opentofu-drift`), since AWS trust policies match it through GitHub's `workflow` claim; a job's ID likewise.
- **GitHub Apps:** `russetleaf-<purpose>` (`russetleaf-renovate`, `russetleaf-bot`): they act for the project as a whole.

## OpenTofu

- **Root modules:** `bootstrap/` and `envs/<target>` (`envs/org`, `envs/security`, `envs/onprem`); **modules** `modules/<kind>-<purpose>` (`s3-bucket`); **files** by concern (`scps.tf`, `budgets.tf`).
- **Resource labels, variables and outputs:** snake case; `this` for the only one of its type in a module, otherwise what it is (`aws_budgets_budget.monthly`).
- **State keys:** the root module's path, `<path>/terraform.tfstate` (`envs/org/terraform.tfstate`).
- **Encryption key names:** generations, `v1`, `v2` ([ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md)).

## Cloudflare

- **Tunnels:** the cluster's name (`rl-onprem`).
- **Public hostnames** under russetleaf.dev name the service, not the software behind it (`docs`, `staging`, `aws`, `origin.aws`).
- **API tokens:** `rl-<scope>-<who uses it>` (`rl-onprem-opentofu`).
- **Access applications:** the hostname they protect.
- **Admin hostnames** follow the public hostname rule: `deploy` (Argo CD), `network` (the Hubble UI), `monitoring` (Grafana).
- **The Zero Trust team name:** the account's name (`russetleaf`, so the sign-in page is `russetleaf.cloudflareaccess.com`).
- **Access policies:** whom they allow (`operator`).
- **Notification destinations:** the channel they post to (`rl-onprem-alerts`); **notification policies:** `rl-<site>-<what they watch>` (`rl-onprem-tunnel-health`).

## Outside monitoring services

- **Heartbeat checks** (healthchecks.io): `<cluster> <component that pings>` (`rl-onprem alertmanager`).
- **Uptime monitors** (Better Stack): the address they check (`https://russetleaf.dev`).

## Kubernetes and Argo CD

**The exception to the scope rule:** objects inside a cluster carry no site. The same manifests run on both clusters (one base per component, with small per-site overlays), and namespace names appear in those bases, in NetworkPolicies, RBAC bindings, Kyverno exceptions, ServiceMonitor selectors and in-cluster DNS names (`grafana.monitoring.svc.cluster.local`); a site in them would mean a copy of every base per site. The cluster's own name (`rl-onprem`) and the `cluster` label on every metric and log carry the site instead. Names seen across clusters, such as Argo CD Applications deployed from one Argo CD to several clusters, carry the site first.

- **Namespaces:** the directory name in `russetleaf-gitops` (`platform/monitoring/` → `monitoring`), or the namespace the upstream manifests fix (`platform/storage/` → `local-path-storage`); a component that must run in another's namespace has none of its own (`platform/trust-manager/` in `cert-manager`, where its sources are read); a staging copy adds `-staging` (`wordpress-staging`); a temporary test `-test` (`wordpress-test`), and a second test namespace `<namespace>-<purpose>-test` (`wordpress-deps-test`, for the stand-ins that cannot run at the `restricted` level). A backing service whose Secrets only one application reads runs in that application's namespace, since Secrets cannot be read across namespaces (`platform/mariadb/` and `platform/valkey/` in `wordpress`). A component that needs a second namespace, for a different Pod Security level, names it `<directory name>-<purpose>` (`monitoring-host`, for the monitoring pods that need the host).
- **Argo CD Applications:** the directory name (`platform/monitoring/` → `monitoring`), since each cluster has its own Argo CD; the root Application `root`; projects `platform`, `apps` and one per tenant. An Application that a hub Argo CD generates for another cluster carries that site first (`aws-monitoring`). A component whose objects must sync after its own controller is ready has a second directory and Application named `<directory name>-<purpose>` (`platform/kyverno-policies/` → `kyverno-policies`).
- **Helm releases:** the Application's name.
- **Labels:** `app.kubernetes.io/name`, `app.kubernetes.io/part-of` and `env`, which Kyverno requires; placement labels as [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md) gives them (`role=main`, `workload=llm`). A label key the project defines is `russetleaf.dev/<purpose>`, with the value `"true"` for an opt-in (`russetleaf.dev/internal-ca: "true"` on a namespace that receives the internal CA's bundle).
- **ServiceAccounts, Secrets, ConfigMaps:** `<app>-<purpose>` (`wordpress-db`), where a platform component's `<app>` is its directory name (`internal-ca-root`); an ExternalSecret has its Secret's name.
- **Gateway API objects:** a `Gateway`, a `CiliumGatewayClassConfig` and a `ReferenceGrant` are `<directory name>-<purpose>` (`ingress-public`, `ingress-nodeport`, `ingress-hubble-ui`); an `HTTPRoute` is named after the app it routes to (`smoke`, `argocd`, `hubble-ui`); the namespace label that lets a namespace's routes attach to the public `Gateway` is `russetleaf.dev/gateway`.
- **Cluster-scoped objects a component defines** (ClusterIssuers, trust-manager Bundles, ClusterSecretStores, GatewayClasses and the like): `<directory name>-<purpose>` (`internal-ca-root`, `external-secrets-aws`), or the directory name alone for the component's main one (the ClusterIssuer `internal-ca`, the GatewayClass `ingress`).
- **ClusterRoles for people:** `platform-admin`, `operator`, `read-only`, bound to the Workspace groups `russetleaf-platform-admin@`, `russetleaf-operator@` and `russetleaf-read-only@russetleaf.dev` (as `oidc:<address>`); a role's added rules, in separate ClusterRoles that aggregate into it, are `<role>-extra` (`operator-extra`).
- **Network policies:** a `CiliumNetworkPolicy` is named after the component it selects (`wordpress`, `mariadb`, `loki`); the cluster-wide ones follow the rule for cluster-scoped objects, in `platform/network-policies/` (`network-policies-baseline`, `network-policies-node-ports`, `network-policies-node-control-ports`).
- **Admission policies:** a Kyverno policy adapted from the official policy library keeps the library's name (`disallow-latest-tag`); the project's own is `<subject>-<rule>` (`externalsecret-key-prefix`); a Kyverno `PolicyException` is `<workload>-<policy group>` (`alloy-host-access`); a `ValidatingAdmissionPolicy` and its binding are `backstop-<rule>` (`backstop-allowed-registries`).
- **Database backups:** a scheduled MariaDB Operator `Backup` is named by its database and schedule (`wordpress-6h`); a `Backup` or `PhysicalBackup` used only as a template, which never runs on its own, is `<app>-<purpose>` (`mariadb-replica-bootstrap`, the template the operator copies to rebuild a replica) (decision log, 2026-12-27).
- **etcd snapshot files:** `rl-<site>-etcd-<YYYYMMDDTHHMMSSZ>.snapshot` (`rl-onprem-etcd-20261227T150000Z.snapshot`): the site code, since the file is kept outside the cluster, what the file holds, and the time it was taken in UTC, the machine time of [ADR 1062](../phase-1-russetleaf-dev/adr/1062-time-zones.md); the interim snapshots kept on the workstation and step 2.5's CronJob use the same name.
- **Temporary test pods:** a pod that a procedure creates for a test and deletes in the same procedure is `<purpose>-test` (`mariadb-client-test`), in the namespace of the component it tests; a pod that tests the node itself runs in a temporary namespace of the same name, created and deleted in the same step (`apparmor-test` in the namespace `apparmor-test`), never in `default`, since the CIS Kubernetes Benchmark's control 5.7.4 reads "The default namespace should not be used" and asks "that all new resources are created in a specific namespace" (CIS Kubernetes Benchmark v1.10, as reproduced in kube-bench's `cfg/cis-1.10/policies.yaml`).

## Container images and Helm charts

- **Images:** `ghcr.io/russetleaf/<repo>` ([ADR 1004](../phase-1-russetleaf-dev/adr/1004-ghcr-not-ecr.md)), or `ghcr.io/russetleaf/rl-<purpose>` for an image with no repo of its own (`rl-forensics`); tagged with the release (`v1.4.0`) and the commit (`sha-<7 characters>`), and always deployed by digest.
- **Charts:** the repo's name (`russetleaf-wordpress`).
- **Users inside an image:** the application's name (`wordpress`, UID 10033), as the official images name theirs (`postgres`, `redis`).

## WordPress

- **Users:** `rl-<role>` (`rl-admin`), named by the role, never the person, since WordPress can expose login names (author archives, the REST API's users), and hardening guidance says never to use the default `admin`.

## Observability and detection

- **Alerts:** PascalCase, the component then the condition (`FalcoNotRunning`, `KubeBreakGlassAdminUsed`); each alert's runbook is `docs/runbooks/<alert>.md` ([runbook index](../runbooks.md)).
- **Recording rules:** Prometheus's `level:metric:operations` form.
- **Grafana:** folders by area (`Platform`, `Applications`, `Security`, `SLOs`, `Costs`); dashboard titles in sentence case naming the subject, with a fixed UID `rl-<subject>` so links do not break; data sources by backend (`Prometheus`, `Loki`, `Tempo`). Organizations, beside the main one, are named in sentence case by who uses them (`Security`, holding the `security` log tenant for platform administrators; Phase 1 step 4.6); each organization's data sources keep their backend names, so the same name may appear once per organization.
- **Loki tenants:** by the kind of data, one word (`security`).
- **Sigma rules:** the file `<log source>-<what it detects>.yml`, a sentence-case title, and the UUID Sigma requires as its ID.
- **Falco rules:** a sentence-case title in Falco's own style, the project's custom rules tagged `russetleaf`.

## Google Workspace

- **Groups:** named by their address, the part before the `@` ([ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md)'s Update of 2026-12-07). A **public contact address** (published for people outside the project) uses RFC 2142's or a common role name, without the project code (`security@`, `privacy@`, `postmaster@`, `webmaster@`); an **internal group**, never published, keeps the `russetleaf-` prefix (`russetleaf-wordpress-admin@`, `russetleaf-platform-admin@`) (decision log, 2026-12-27).
- **Tool accounts at a supplier:** an account that one project tool holds at a supplier signs in with its own internal group, `russetleaf-<tool>-<supplier>@russetleaf.dev`, the tool named without its `rl-` prefix, as in `russetleaf-cross-review-openai@russetleaf.dev` for `rl-cross-review`'s OpenAI API account. The operator is the group's member, as for every group that receives a service's mail ([Google Workspace setup guide](../phase-1-russetleaf-dev/setup/google-workspace.md#part-4-groups)), so the account is not tied to one mailbox and can gain a second member later. The real address is kept in the account's Bitwarden item, and documents write it as a placeholder (decision log, 2027-01-01).
- **User accounts:** a person's daily account is `<name>@russetleaf.dev`, the same address as in AWS IAM Identity Center ([across providers](#across-providers)); a person who is a super administrator has a second account, used only for administration, `<name>-admin@russetleaf.dev`, as Google's own examples name one, with its Bitwarden item `Google Workspace russetleaf - super admin login` beside `Google Workspace russetleaf - operator login` (decision log, 2026-12-27). An account is never shared by two people, since Google asks for each super administrator account to be "managed by a separate individual". A Workspace user that only a service uses, never a person, is `russetleaf-<app>-<purpose>@russetleaf.dev`, as internal addresses keep the project code; for example `russetleaf-dex-groups@russetleaf.dev`, the user Dex reads groups as (step 4.7 decision 19; decision log, 2026-12-28).
- **Drive files** the project keeps: `rl-<purpose>`, as `rl-spending-ledger` (agent naming brief, answered B; decision log, 2027-01-01).
- **Organizational units** follow the rule [across providers](#across-providers) (`Service Users`).
- **OAuth clients and service accounts:** `rl-<site>-<app>` (`rl-onprem-wordpress`, `rl-onprem-dex`).
- **Google Cloud projects:** `russetleaf`, the project that holds the OAuth clients; the project ID is the one Google suggests from the name, since project IDs are global.

## Slack

- **Channels:** `#rl-<site>-<topic>` for a channel whose messages come from one site (`#rl-onprem-alerts`, `#rl-onprem-staging`, `#rl-aws-alerts`), and `#rl-<topic>` for one that serves the whole project (`#rl-security`, `#rl-critical`, `#rl-costs`).
- **Apps and webhooks:** named in Bitwarden by their channel (`Slack russetleaf #rl-security - incoming webhook`).

## The router

The ER605 refuses hyphens in every name, taking only letters, digits and underscores ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)), and limits an access-control rule's name to 50 characters; so its names are the general form with underscores, `rl_<site>_<purpose>`, as for every [system that refuses hyphens](#systems-that-refuse-hyphens):

- **IP address entries:** `rl_<site>_<network>_net` (`rl_onprem_main_net`, `rl_onprem_server_net`).
- **IP groups:** `rl_<site>_<network>` (`rl_onprem_main`, `rl_onprem_servers`).
- **Access-control rules:** `rl_<site>_<from>_to_<to>_<action>` (`rl_onprem_servers_to_main_deny`).
- **WireGuard interfaces:** the workstation's connection name with underscores (`rl_onprem_vpn` for `rl-onprem-vpn`).
- **WireGuard peers:** the machine's hostname with underscores (`rl_onprem_ws01`).

With firmware 2.4.10, the names of IP address entries, IP groups and access-control rules cannot be edited once saved, so a rename means a new object that replaces the old one; a WireGuard tunnel's and its peers' names can be edited ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md#part-3-the-firewall-and-remote-access)).

## The workstation

- **systemd user units:** `rl-<purpose>.service` and `.timer`; reminders `rl-reminder-<subject>`.
- **WireGuard connections:** `rl-<site>-vpn`, the profile file `~/.config/wireguard/rl-<site>-vpn.conf` (`rl-onprem-vpn`).
- **Sessions of `tmux`:** the operator's console is opened by `scripts/workstation/rl-console.sh`, and its session is `rl-console` ([operator console setup guide](../phase-1-russetleaf-dev/setup/operator-console.md)); quiet-interface decision 4 (answered A, 2026-12-31; [decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-31). No general rule for other `tmux` sessions has been approved. Pending the operator: the name of the console's `tmux` server socket (`tmux -L`), proposed as `rl-console`, the same as the session name; the script uses the proposed name until the operator decides.
- **Scripts** follow the [bash script standard](bash.md); **SSH keys** carry the year ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md)); **YubiKeys** are `yubikey-primary` and `yubikey-backup`.
- **Second user accounts:** a workstation user account that holds one role apart from the operator's daily account is `rl-<role>`, named by the role, never the person, such as `rl-operator`, the account where the operator runs rare by-hand GitHub CLI jobs out of agents' reach, signed in only for each job; proposed with the [agent merge gate spec](../specs/phase-1/agent-merge-gate.md#decisions)'s decision 2 (answered A, 2026-12-30) and approved by the operator as that spec's decision 17 (answered A, 2026-12-30; decision log, 2026-12-30).
- **Installed workstation commands:** `rl-<purpose>`, with no scope, since a workstation command belongs to no site and serves the whole organization, as `rl-agent-push`, `rl-agent-gh` and `rl-cross-review`; approved by the operator as the [`rl-cross-review` spec](../specs/phase-1/rl-cross-review.md#decisions)'s decision 10 (answered A, 2027-01-01; decision log, 2027-01-01).
- **Keyring items** the project names in the GNOME keyring: `<service> <name> - <what it holds>`, as `GitHub russetleaf-agent-push - app private key` and `OpenAI rl-cross-review - api key`; an item a tool creates and names itself keeps the tool's name (the same decision).

## Agents and their tools

The coding agents the project defines, the commands that run with their credential, and the tools they and the operator run, named by the operator's answer B to the agent naming brief (decision log, 2027-01-01):

| Thing | Format | Example |
|---|---|---|
| A defined agent (the `name:` field of its file in `.claude/agents/`, which Claude Code passes to the hooks as `agent_type`) | `rl-agent-<role>` | `rl-agent-scanner`, `rl-agent-verifier`, `rl-agent-prep`, `rl-agent-reviewer` |
| A second defined agent in a role an agent already holds | `rl-agent-<focus>-<role>`, the focus saying what it looks at that the first does not | `rl-agent-security-reviewer` |
| A command that runs with the agents' own credential (the GitHub App `russetleaf-agent-push`) | `rl-agent-<purpose>`, kept for those commands and the agents only | `rl-agent-push`, `rl-agent-gh` |
| A tool the operator also runs, whatever credential it uses | `rl-<purpose>`, outside the `rl-agent-` family, by the rule for [installed workstation commands](#the-workstation) | `rl-cross-review` |
| A tool's account at a supplier | `russetleaf-<tool>-<supplier>@russetleaf.dev`, the tool named without its `rl-` prefix ([tool accounts at a supplier](#google-workspace)); its Bitwarden item follows the [Bitwarden](#bitwarden) **Items** rule, which names the tool in the subject only where the project holds more than one account at the provider | `russetleaf-cross-review-openai@russetleaf.dev`, `OpenAI rl-cross-review - login` |
| An organization that a tool's account holds at a supplier, the top-level container there | `russetleaf-<tool>`, the tool named without its `rl-` prefix, as its account's group is | `russetleaf-cross-review` |
| A project inside that organization | The tool's name | `rl-cross-review` |
| An API key of that project | `<tool>-<YYYY>`, the year the key is created, as SSH keys carry the year, so a key replaced each year is told apart from the one it replaces; a second key created in the same year takes a letter, from `b` | `rl-cross-review-2027`, `rl-cross-review-2027b` |

- **A supplier's organization, project and key:** the last three rows are approved by the operator as the [`rl-cross-review` spec](../specs/phase-1/rl-cross-review.md#decisions-21-to-23)'s decision 21 (answered B, 2027-01-02; decision log, 2027-01-02), by [ADR 1065](../phase-1-russetleaf-dev/adr/1065-naming-standard.md)'s two levels: `russetleaf-` for the top-level container at the supplier, `rl-` for what is inside it. The keyring item that holds the key keeps the name the [workstation](#the-workstation) rule gives it (`OpenAI rl-cross-review - api key`), since it holds whichever key is current.
- **A second provider gets no new tool name:** a tool that can call more than one provider keeps one name, and each provider is an entry in its configuration; only the provider's account carries the supplier, in its address and its Bitwarden item.
- **No instance numbers,** except for copies that are interchangeable, such as the nodes of [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md): an agent or tool that does something different gets a name that says what, never `-1` or `-2`.

## Documents and tracking

Documents follow the [documentation style guide](documentation.md) (a file is its title in lower case with hyphens); ADRs are `<number>-<title>.md`; specs `docs/specs/phase-<n>/<step>-<short name>.md`; Well-Architected review summaries `docs/reviews/well-architected-<YYYY-MM-DD>.md`; project-wide reviews of the decisions against standards `docs/reviews/project-review-<YYYY-MM-DD>.md`; screenshots `docs/assets/screenshots/<tool>-<view>.png`; runbooks are listed in the [runbook index](../runbooks.md); Timewarrior tags are the plan step, or `pm`, plus `rework` or `agents` ([roadmap](../phase-1-russetleaf-dev/roadmap.md#tracking-and-reporting)).

## Phase 2

- **MLflow** runs in the cluster, so its names follow the Kubernetes exception: experiments by what is trained or evaluated (`post-summarizer`), registered models `rl-<purpose>` (`rl-post-summarizer`).
- **DVC remotes:** the bucket's name without its suffix (`rl-onprem-training-data`); the bucket follows the AWS rule.
