# ADR 1065: One naming standard for the whole project

- **Status:** Accepted
- **Date:** 2026-12-09
- **Applies to:** both sites, and everything the project names: accounts, cloud resources, repos and branches, Kubernetes objects, secrets and vault items, alerts, dashboards and channels
- **Phase:** 1 (from step 2.0). Phases 2 and 3 name their resources by the same standard.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27, the operator's decision):** AWS now lets bucket names be scoped to an account, the condition under **When to revisit**. A general purpose bucket can be created in the account's **account regional namespace**: "Only your account can create general purpose buckets in this namespace", and "These buckets can never be re-created by another account". But such a name consists of "a bucket name prefix that you create and a suffix that contains your 12-digit AWS Account ID, the AWS Region code, and ends with `-an`", and "Your account regional suffix counts towards the maximum number of 63-characters allowed in general purpose bucket names" (AWS, "Namespaces for general purpose buckets"). AWS's naming rules now say "We recommend creating buckets in your account regional namespace for assurance that only your account can ever own these bucket names", and for buckets in the shared global namespace "We recommend that you create bucket names that aren't predictable", for example by appending a GUID (AWS, "General purpose bucket naming rules"). The operator reviewed this and **kept bucket names in the shared global namespace with 8 random characters from OpenTofu, as an accepted departure from AWS's recommendation of the account regional namespace** (see **Decision**).

## Context

[ADR 1041](1041-naming-convention.md) named machines, nodes and clusters, and nothing else had a rule. The documentation standard requires every step to give the exact name of what it creates, and to propose a convention where none exists, but without one, names were chosen one at a time: AWS accounts `russetleaf-<name>`, the workstation's profiles and secrets `rl-…`, the Organization policies in PascalCase, a budget named in the console (`RussetLeaf Monthly Cost Budget`), Bitwarden items in several patterns (`AWS Org - State Passphrase`, `AWS Root - russetleaf-management`, `Slack - bot token for russetleaf`), Git branches in others (`step-1.2-operator-tasks`, `envs-org-accounts`), and the names for steps 2.1b and 2.1 were first proposed with both prefixes at once. Many names are hard to change once used: in AWS, renaming a bucket or an IAM role means replacing it, and a Kubernetes namespace, a Grafana dashboard's UID or an alert's name is referenced from code, links and runbooks. The repos are public, so no name may carry an account ID or a personal detail.

## Decision

- **One standard,** the [naming standard](../../standards/naming.md), gives the rule for every kind of named thing in the project, with an example of each; [ADR 1041](1041-naming-convention.md) stays the decision for machines, nodes and clusters, which the standard summarizes. Anything the standard does not cover gets a rule there first, proposed to the operator and recorded in the decision log, and only then a name.
- **Two levels, one project code:** `russetleaf-` names the project's top-level containers and identities, the few names read outside any one system and written out in full (the GitHub organization and repos, the GitLab group, the AWS accounts, the Google groups that receive their root email, the GitHub Apps that act for the project); `rl-` names everything inside them, with [ADR 1041](1041-naming-convention.md)'s project code and for its reason: these names are typed, logged and shown in alerts many times a day.
- **The scope comes first,** `rl-<scope>-<purpose>`, as in [ADR 1041](1041-naming-convention.md)'s `rl-onprem-cp01`: a site code for anything that belongs to one site, even while only one site exists and even inside a container that belongs to that site, so a name stays right when a site is added (a hosted router, a second site); nothing for what serves the whole organization.
- **Inside AWS every name carries a scope:** a site code, the account code of an account that is not a site's, or `org` for the whole organization, because AWS's organization-wide views (the organization trail, the Config aggregator, Cost Explorer, Security Hub) list every account's resources together. A site's workload account has the site's code, so the two scopes agree. **Bucket names end in 8 random characters** from OpenTofu, since bucket names are global across AWS and an account ID would put it in a public repo; account IDs are Internal as defense in depth, not as a control ([security policy](../../security/policy.md#why-account-ids-are-not-published)). This is an **accepted departure from AWS's recommendation** to create buckets in the account regional namespace: that namespace's names end in the account ID, which would then appear in the repos, plans, logs and screenshots, against the project's rule that keeps account IDs out of the public repos; the random suffix follows AWS's own advice for the global namespace, bucket names "that aren't predictable".
- **Objects inside a Kubernetes cluster carry no site:** the same manifests run on both clusters, and namespace names appear in their bases, policies, selectors and in-cluster DNS names; the cluster's name and its `cluster` label carry the site. Names seen across clusters carry it.
- **Exceptions where a system has its own convention:** Organization policies in PascalCase by their effect, like AWS's own; IAM Identity Center permission sets with plain names, from which AWS builds the role names the SCPs match; PascalCase alert names and tag keys; underscores on the router; upper-case GitHub Actions secrets.
- **Names that break the standard are changed** when the standard is adopted, while they are few: the consolidated budget becomes `rl-org-budget` and Cost Anomaly Detection's monitor and subscription `rl-org-anomaly-services` and `rl-org-anomaly-daily` (the AWS provider replaces a budget or a subscription whose name changes, and renames the monitor in place); the Bitwarden items are renamed to its pattern; `#rl-dev-alerts` becomes `#rl-onprem-alerts` and `#rl-staging` `#rl-onprem-staging`; the router's objects take `rl_onprem_` (underscores, because the ER605 refuses hyphens; [naming standard](../../standards/naming.md#systems-that-refuse-hyphens)), and its WireGuard interface and the workstation's connection become `rl_onprem_vpn` and `rl-onprem-vpn`, as `mgmt` is the management account's code. The Organization policies and permission sets already applied fit the exceptions and keep their names.

## Alternatives considered

- **A qualifier only where the same purpose exists more than once** (this ADR's first version, the same day): shorter names, but it fits names to what exists today, so adding a site renames what was already built; and it put the scope first in some names (`rl-org-trail`) and last in others (`rl-budget-org`). Microsoft's Cloud Adoption Framework keeps location and environment in names even where the container implies them, and keeps in a name only "information that remains constant".
- **A site in Kubernetes object names too:** consistent, but every shared base would need a copy per site.

- **A convention per area, written as each step needs one:** what happened so far; each step's names were consistent only with themselves, and the names were proposed by whoever wrote the step.
- **`russetleaf-` everywhere:** clearer to an outsider, but [ADR 1041](1041-naming-convention.md) already turned it down for names used many times a day, and it leaves less of a bucket's 63 characters for the purpose.
- **`rl-` everywhere, accounts and repos included:** shorter, but the accounts are named by their root email's group, an address read outside the project, and the repos are the project's public face.
- **The account ID in bucket names:** unique and readable, but it puts account IDs in public repos.
- **The account code in every AWS resource name:** every ARN, console page and profile already shows the account.

## Consequences

- One document answers "what is this called" for anyone following a procedure, and for any agent writing one; the documentation standard's rule that names are given, never left to the reader, points to it.
- Bucket names are not guessable, which also defeats bucket-name squatting; a bucket's name is read from OpenTofu's outputs, not remembered.
- Bucket names do not get the account regional namespace's assurance that only the project's account can ever own them; an unpredictable name is the protection instead. Moving the existing buckets into that namespace would mean replacing them, since "After you create a general purpose bucket, you can't change its name or Region" (AWS, "General purpose bucket naming rules"), and the Log Archive's Object Lock objects cannot be deleted before their retention ends.
- Renaming the names that broke the standard costs one apply in `envs/org`, renaming a few Bitwarden items and a Slack channel, and updating the documents that mention them.

## When to revisit

- A second organization, or a resource shared with another project: names would need more than `rl` to say whose they are.
- AWS offers account-scoped bucket names that do not contain the account ID, or the project's rule on account IDs changes: the random suffix may become unnecessary.

## References

- Microsoft: ["Define your naming convention"](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/azure-best-practices/resource-naming) (Cloud Adoption Framework), checked 2026-12-27
- AWS: ["General purpose bucket naming rules"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucketnamingrules.html), checked 2026-12-27
- AWS: ["Namespaces for general purpose buckets"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/gpbucketnamespaces.html), checked 2026-12-27
