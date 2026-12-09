# ADR 1065: One naming standard for the whole project

- **Status:** Accepted
- **Date:** 2026-12-09
- **Applies to:** both sites, and everything the project names: accounts, cloud resources, repos and branches, Kubernetes objects, secrets and vault items, alerts, dashboards and channels
- **Phase:** 1 (from step 2.0). Phases 2 and 3 name their resources by the same standard.

## Context

[ADR 1041](1041-naming-convention.md) named machines, nodes and clusters, and nothing else had a rule. The documentation standard requires every step to give the exact name of what it creates, and to propose a convention where none exists, but without one, names were chosen one at a time: AWS accounts `russetleaf-<name>`, the workstation's profiles and secrets `rl-…`, the Organization policies in PascalCase, a budget named in the console (`RussetLeaf Monthly Cost Budget`), Bitwarden items in several patterns (`AWS Org - State Passphrase`, `AWS Root - russetleaf-management`, `Slack - bot token for russetleaf`), Git branches in others (`step-1.2-operator-tasks`, `envs-org-accounts`), and the names for steps 2.0b and 2.1 were first proposed with both prefixes at once. Many names are hard to change once used: in AWS, renaming a bucket or an IAM role means replacing it, and a Kubernetes namespace, a Grafana dashboard's UID or an alert's name is referenced from code, links and runbooks. The repos are public, so no name may carry an account ID or a personal detail.

## Decision

- **One standard,** the [naming standard](../../standards/naming.md), gives the rule for every kind of named thing in the project, with an example of each; [ADR 1041](1041-naming-convention.md) stays the decision for machines, nodes and clusters, which the standard summarizes. Anything the standard does not cover gets a rule there first, proposed to the operator and recorded in the decision log, and only then a name.
- **Two levels, one project code:** `russetleaf-` names the project's top-level containers and identities, the few names read outside any one system and written out in full (the GitHub organization and repos, the GitLab group, the AWS accounts, the Google groups that receive their root email, the GitHub Apps that act for the project); `rl-` names everything inside them, with [ADR 1041](1041-naming-convention.md)'s project code and for its reason: these names are typed, logged and shown in alerts many times a day.
- **Inside AWS,** `rl-<purpose>[-<qualifier>]`, with a qualifier (an account, site or environment code) only where the same purpose exists more than once; **bucket names end in 8 random characters** from OpenTofu, since bucket names are global across AWS and an account ID would put it in a public repo.
- **Exceptions where a system has its own convention:** Organization policies in PascalCase by their effect, like AWS's own; IAM Identity Center permission sets with plain names, from which AWS builds the role names the SCPs match; PascalCase alert names and tag keys; underscores on the router; upper-case GitHub Actions secrets.
- **Names that break the standard are changed** when the standard is adopted, while they are few: the consolidated budget becomes `rl-budget-org` and Cost Anomaly Detection's monitor and subscription `rl-anomaly-services` and `rl-anomaly-daily` (the AWS provider replaces a budget or a subscription whose name changes, and renames the monitor in place); the Bitwarden items are renamed to its pattern; `#rl-dev-alerts` becomes `#rl-onprem-alerts`. The Organization policies and permission sets already applied fit the exceptions and keep their names.

## Alternatives considered

- **A convention per area, written as each step needs one:** what happened so far; each step's names were consistent only with themselves, and the names were proposed by whoever wrote the step.
- **`russetleaf-` everywhere:** clearer to an outsider, but [ADR 1041](1041-naming-convention.md) already turned it down for names used many times a day, and it leaves less of a bucket's 63 characters for the purpose.
- **`rl-` everywhere, accounts and repos included:** shorter, but the accounts are named by their root email's group, an address read outside the project, and the repos are the project's public face.
- **The account ID in bucket names:** unique and readable, but it puts account IDs in public repos.
- **The account code in every AWS resource name:** every ARN, console page and profile already shows the account.

## Consequences

- One document answers "what is this called" for anyone following a procedure, and for any agent writing one; the documentation standard's rule that names are given, never left to the reader, points to it.
- Bucket names are not guessable, which also defeats bucket-name squatting; a bucket's name is read from OpenTofu's outputs, not remembered.
- Renaming the names that broke the standard costs one apply in `envs/org`, renaming a few Bitwarden items and a Slack channel, and updating the documents that mention them.

## When to revisit

- A second organization, or a resource shared with another project: names would need more than `rl` to say whose they are.
- AWS lets bucket names be scoped to an account: the random suffix may become unnecessary.
