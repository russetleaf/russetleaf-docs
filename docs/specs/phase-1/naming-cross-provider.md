# Spec: Naming rules across providers

> [!IMPORTANT]
> Drafted on 2026-12-29 without the operator, from the scan of the [naming standard](../../standards/naming.md) made with step 4.7 decision 20 (improvements I1-134 to I1-141). Every decision below is pending. The vendor passages were read on 2026-12-29, and the verifier checked the quoted passages the same day.

- **Issue:** none (work outside a plan step, recorded as improvements I1-134 to I1-141 in the [Phase 1 improvements list](../../phase-1-russetleaf-dev/improvements.md))
- **Plan:** the naming standard's rule that "a rule for a kind of thing names every provider it applies to"
- **Tier / estimate:** not a plan step / 2.5 hours for the eight rows together, plus the renames each decision names
- **Status:** Draft
- **Dates:** started 2026-12-29; finished YYYY-MM-DD

## Goal

Every kind of thing that more than one provider has (service identities, groups, roles for people, policies, tokens, tags and labels, accounts and projects, secrets) has one rule in the naming standard's **Across providers** section, or a provider rule with its reason written down, before the next plan step that names one.

## Context

Quotes verified 2026-12-30.

- **Decisions:** [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md) (the naming standard) and [ADR 1041](../../phase-1-russetleaf-dev/adr/1041-naming-convention.md) (the project code and site codes); step 4.7 decision 20 (decision log, 2026-12-28), which wrote the first cross-provider rule, for organizational units.
- **The project's standard** ([naming standard](../../standards/naming.md)), read on 2026-12-29:
    - "A rule for a kind of thing names every provider it applies to; a new provider's thing of the same kind follows the existing rule, or a new rule is proposed to the operator before it is named."
    - "**Scope comes first:** a name's scope follows the project code, `rl-<scope>-<purpose>[-<detail>]`".
    - "**The project code:** `russetleaf` names the project's top-level containers and identities, the few names read outside any one system [...]; `rl` names everything inside them."
- **The industry standard for identifiers,** NIST SP 800-53 Rev. 5, IA-4 Identifier Management ([OSCAL catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json), read 2026-12-29): "Manage system identifiers by: [...] Selecting an identifier that identifies an individual, group, role, service, or device; [...] Preventing reuse of identifiers [...]". It asks that a name identify what it names; it sets no format. No industry standard found for the format of names: searched NIST SP 800-53 Rev. 5 (IA-4, AC-2), the CIS Controls account management page (<https://www.cisecurity.org/controls/account-management>, which gives no safeguard text) and the AWS Security Reference Architecture's Org Management account page (<https://docs.aws.amazon.com/prescriptive-guidance/latest/security-reference-architecture/org-management.html>, no naming passage). The vendors' own conventions are quoted in each brief.
- **Depends on:** nothing. The decisions are ordered by the work they unblock: step 4.7 (the next step that creates Google Cloud identities) first, then step 5.5, then step 7.16, then kinds no planned step creates.

## Scope

- **In:** the eight rules, each written into the naming standard's **Across providers** section once answered, with a decision-log row; the renames each answer names in specs and prep branches not yet built.
- **Out:** renaming anything that already exists, except where a decision says so (at a rotation already planned).

## Approach

Each answer becomes a bullet in the naming standard's **Across providers** section, the provider sections pointing to it, as decision 20 did for organizational units; the improvement row closes in the same change. Names already created keep their names unless the answer says otherwise.

## Decisions

All eight are pending.

### Decision 1 of 8: service identities

Quotes verified 2026-12-30.

**The problem.** Step 4.7 creates the first Google Cloud service account (for Dex to read groups), and step 7.16 a second. AWS IAM roles are `rl-<scope>-<who uses it>-<purpose>` (`rl-shared-github-plan`), with a site, account or `org` scope; Google Cloud service accounts are `rl-<site>-<app>` (`rl-onprem-dex`), a site scope only and no purpose. An access review reads the two clouds' machine identities in different forms, and the Google form cannot name two accounts for one application. GitHub Apps (`russetleaf-<purpose>`) act for the project as a whole and Kubernetes ServiceAccounts follow the cluster exception; neither changes here.

**The standard:**

- NIST SP 800-53 Rev. 5, IA-4 (quoted under Context): "Selecting an identifier that identifies an individual, group, role, service, or device".
- Google Cloud, [best practices for using service accounts](https://docs.cloud.google.com/iam/docs/best-practices-service-accounts) ("Follow a naming and documentation convention"): "follow a naming convention when creating new service accounts"; "Add a prefix to the service account email address that identifies how the account is used"; "Embed the name of the application in the service account email address"; its examples are prefixes such as `vm-` and `onprem-` with the application's name (`vm-travelexpenses@`).
- Google Cloud, [create service accounts](https://docs.cloud.google.com/iam/docs/service-accounts-create): "The ID must be between 6 and 30 characters, and can contain lowercase alphanumeric characters and dashes."
- Google Cloud, [enterprise foundations blueprint](https://docs.cloud.google.com/architecture/security-foundations/summary), naming conventions: "We recommend that you have a standardized naming convention for your Google Cloud resources"; service account `sa-description@projectid.iam.gserviceaccount.com`, example `sa-terraform-net@prj-b-seed-a1b2.iam.gserviceaccount.com`.
- AWS, [IAM and AWS STS quotas](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_iam-quotas.html): role name "64 characters"; names "must be unique within the account. They aren’t distinguished by case".

**Options:**

- **A: Google Cloud service accounts take AWS's form, `rl-<scope>-<who uses it>-<purpose>`, within Google's 30 characters.** What gets built: the rule in **Across providers**; step 4.7's Dex account becomes `rl-onprem-dex-groups` (20 characters) in its spec and in the `prep-4.7-cluster-access` branch's Dex guide and Bitwarden item names (the OAuth client keeps `rl-onprem-dex`); step 7.16's account is renamed in its spec, for example `rl-onprem-detections-workspace` (30, Google's maximum). Cost: about 1 hour, $0. Risk: the 30-character limit leaves little room for long purposes, so some names need a shorter word. Work later: none; nothing is created yet. Departure: none (Google's guidance asks for a convention that shows the use and the application, which the form does; the `sa-` prefix of the blueprint is an example, not a requirement).
- **B: keep `rl-<site>-<app>` for Google Cloud, and write in the standard why it differs from AWS.** What gets built: one sentence in the standard. Cost: 0.25 hours, $0. Risk: a second service account for the same application has no name in the rule, and the two clouds' identities read differently in an access review. Work later: a rule when the first second account is needed. Departure: none.

**Recommendation: A.** IA-4 asks that an identifier identify the service, and Google asks that the name show how the account is used and for which application; `rl-<scope>-<who uses it>-<purpose>` carries both, as AWS's roles already do, and no account exists yet, so nothing is renamed in a cloud.

### Decision 2 of 8: tags and labels

Quotes verified 2026-12-30.

**The problem.** Step 4.7 exempts the project `russetleaf` from Google's key constraint with a Google Cloud tag (decision 2A of that step), the first tag or label in Google Cloud. AWS tag keys are PascalCase (`Project`, `Site`, `Env`, `ManagedBy`, `Stack`), as the tag policy enforces; Kubernetes label keys are `app.kubernetes.io/…` and `russetleaf.dev/<purpose>`; Google Cloud has two kinds, labels (annotations) and tags (which policies can match), and the standard has a rule for neither.

**The standard:**

- No industry standard found for the form of tag and label keys: searched NIST SP 800-53 Rev. 5 (IA-4, AC-2), the CIS Controls and the AWS Security Reference Architecture (sources under Context).
- Google Cloud, [labels overview](https://docs.cloud.google.com/resource-manager/docs/labels-overview): "Keys and values can contain only lowercase letters, numeric characters, underscores, and dashes"; "Keys must start with a lowercase letter or international character"; "Keys have a minimum length of 1 character and a maximum length of 63 characters, and cannot be empty"; "Values can be empty, and have a maximum length of 63 characters"; "Labels can be used as queryable annotations for resources, but can't be used to set conditions on policies"; "Tags provide a way to conditionally allow or deny policies based on whether a resource has a specific tag".
- Google Cloud, [troubleshoot organization policy errors for service accounts](https://docs.cloud.google.com/iam/docs/troubleshoot-org-policies): "We recommend creating a tag with the key `disableServiceAccountKeyCreation` and the values `enforced` and `not_enforced`."
- Google Cloud, [creating and managing tags](https://docs.cloud.google.com/resource-manager/docs/tags/tags-creating-and-managing): "The tag key's `shortName` can have a maximum length of 256 characters. The permitted character set for the `shortName` includes UTF-8 encoded Unicode characters except single quotes (`'`), double quotes (`"`), backslashes (`\`), and forward slashes (`/`)."; "After the `shortName` has been created, it cannot be changed, and it must be unique within the same namespace."
- AWS, [defining and publishing a tagging schema](https://docs.aws.amazon.com/whitepapers/latest/tagging-best-practices/defining-and-publishing-a-tagging-schema.html): "Employ a consistent approach in tagging your AWS resources"; "Define acceptable values and tag naming conventions (upper or lower case, dashes or underscores, hierarchy, and so on)"; "manage the schema in a version-controlled repository".

**Options:**

- **A: Google Cloud labels carry AWS's tag keys in lower case with hyphens (`project`, `site`, `env`, `managed-by`, `stack`), with the same values, which are already lower case (`russetleaf`, `onprem`, `prod`, `opentofu`) and so fit Google's rule; a Google Cloud tag that Google documents for a policy keeps Google's key and values (`disableServiceAccountKeyCreation`, `not_enforced`), and any other tag key takes the label form.** What gets built: the rule in **Across providers**; step 4.7's tag as its spec already writes it; labels on the project `russetleaf` when it is next changed. Cost: 0.5 hours, $0. Risk: the policy tag's camel case breaks the general lower-case rule, stated as an exception. Work later: none. Departure: none from Google's guidance; an exception to the project's general rule, written down.
- **B: no labels on Google Cloud resources until a report needs them; tags as in A.** What gets built: the tag rule only. Cost: 0.25 hours, $0. Risk: labels added later are added resource by resource. Work later: a label rule when a cost or inventory report covers Google Cloud. Departure: none.
- **C: every Google Cloud key in the project's form, the tag key renamed `disable-service-account-key-creation`.** What gets built: the rule and a change to step 4.7's spec and guide. Cost: 0.5 hours, $0. Risk: the tag no longer matches Google's troubleshooting page, so its policy condition differs from Google's example, and a tag key cannot be renamed once made. Work later: none. Departure: from Google's recommended tag name.

**Recommendation: A.** Google recommends the tag's exact key and values, and a tag key cannot be changed once made, so it keeps Google's name; AWS's schema guidance asks for one consistent convention, which lower-case copies of the existing tag keys give, within Google's lower-case-only label rule.

### Decision 3 of 8: groups

Quotes verified 2026-12-30.

**The problem.** Step 5.5's decision on the private repository's bypass actor offers, as option B, a GitHub team (proposed as `russetleaf-onprem-jobs-admins`, "a name to confirm against the naming standard"). Google Workspace has a group rule (an internal group is `russetleaf-<purpose>@`, a public contact address a role name); GitHub teams, IAM Identity Center groups, GitLab groups and Bitwarden groups have none.

**The standard:**

- NIST SP 800-53 Rev. 5, IA-4: "Selecting an identifier that identifies an individual, group, role, service, or device".
- Google Cloud, [enterprise foundations blueprint](https://docs.cloud.google.com/architecture/security-foundations/summary), naming conventions: group `grp-gcp-description@example.com`, example `grp-gcp-billingadmin@example.com`.
- GitHub, [creating a team](https://docs.github.com/en/organizations/organizing-members-into-teams/creating-a-team): the page has the team's name typed under the heading **Create new team**, and gives no constraint or advice on it. No vendor guidance found on team names on that page.
- AWS, [IAM and AWS STS quotas](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_iam-quotas.html): group name "128 characters", unique and not "distinguished by case".

**Options:**

- **A: a group in any provider for the same set of people takes the Workspace group's name, the part before the `@` (`russetleaf-platform-admin`); a group with no Workspace counterpart takes the name its Workspace group would have.** What gets built: the rule in **Across providers**; step 5.5's team, if chosen, becomes `russetleaf-onprem-jobs-admin` (singular, like `russetleaf-platform-admin`). Cost: 0.25 hours, $0. Risk: inside the GitHub organization `russetleaf` the name repeats the organization (`@russetleaf/russetleaf-onprem-jobs-admin`). Work later: none. Departure: none.
- **B: each provider's group is named in plain words by its role, without the project code (`platform-admin`), like the Kubernetes ClusterRoles.** What gets built: the rule; step 5.5's team `onprem-jobs-admin`. Cost: 0.25 hours, $0. Risk: the same set of people has two names (`russetleaf-platform-admin@` in Workspace, `platform-admin` elsewhere), so the access review maps them by hand. Work later: none. Departure: none.

**Recommendation: A.** IA-4 asks for an identifier that identifies the group; one name for one set of people in every provider lets the access review compare memberships by name, which is worth the repeated organization name in GitHub's mention.

### Decision 4 of 8: API and access tokens

Quotes verified 2026-12-30.

**The problem.** Step 5.5 creates a GitLab mirror for `russetleaf-onprem-jobs`, and with it a new GitLab token. Cloudflare API tokens are `rl-<scope>-<who uses it>` (`rl-onprem-opentofu`); the GitLab mirror tokens are named after the repo ([GitLab group setup guide](../../phase-1-russetleaf-dev/setup/gitlab-group.md), Part 4), a practice the standard does not record; GitHub personal access tokens have no rule.

**The standard:**

- No industry standard found for the form of a token's name: searched NIST SP 800-53 Rev. 5 (IA-4, AC-2), the CIS Controls and the AWS Security Reference Architecture (sources under Context).
- Cloudflare, [create an API token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/): "Add a token name to describe why or how the token is used."
- GitHub, [managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens): for a fine-grained token, "Under Token name, enter a name for the token."; for a classic token, the name goes in the **Note** field, as "a descriptive name".
- GitLab, [Fine-grained personal access tokens](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/), the kind the mirrors use: "Complete the **Name** and **Description** fields." No vendor guidance found on the name's form on that page.
- Length: no vendor documents a limit on a token's name (GitHub limits only the `name` parameter of a pre-filled creation link to 40 characters).

**Options:**

- **A: every provider's token takes Cloudflare's form, `rl-<scope>-<who uses it>[-<detail>]`; a GitLab mirror token is `rl-org-gitlab-sync-<repo>` (`rl-org-gitlab-sync-russetleaf-onprem-jobs`).** What gets built: the rule in **Across providers**, the GitLab guide's Part 4, and step 5.5's token named; the Bitwarden item keeps its name, `GitLab russetleaf/<repo> - personal access token`, since the Bitwarden rule names it so; the existing mirror tokens renamed at their yearly rotation (a new token is made then anyway). Cost: 0.5 hours, $0. Risk: long names for long repo names. Work later: none beyond the planned rotations. Departure: none.
- **B: record the GitLab practice (the repo's name) as GitLab's rule, and give GitHub tokens Cloudflare's form.** What gets built: two provider rules. Cost: 0.25 hours, $0. Risk: a GitLab token's name says what it reaches but not who uses it. Work later: none. Departure: none.

**Recommendation: A.** Cloudflare's guidance is that a token's name says "why or how the token is used", which the `<who uses it>` part gives in every provider; the rename costs nothing beyond the rotation already planned.

### Decision 5 of 8: administrative roles for people

Quotes verified 2026-12-30.

**The problem.** Step 7.16's decision 2, options B and C, create a Google Workspace custom admin role (proposed as `rl-reports-reader`, "naming rule proposed in this step"). AWS IAM Identity Center permission sets (`admin`, `break-glass`, `read-only`) and Kubernetes ClusterRoles (`platform-admin`, `operator`, `read-only`) are plain lower-case names; Google Workspace custom roles have no rule.

**The standard:**

- NIST SP 800-53 Rev. 5, IA-4 (quoted under Context): "Selecting an identifier that identifies an individual, group, role, service, or device". It sets no format; no industry standard found for the form of a role's name (sources searched under Context).
- Google Workspace, [create, edit, and delete custom administrator roles](https://knowledge.workspace.google.com/admin/users/create-edit-and-delete-custom-admin-roles): "Enter a name and, optionally, a description for the role and click **Continue**." No vendor guidance found on the name's form on that page.
- Google Cloud, [enterprise foundations blueprint](https://docs.cloud.google.com/architecture/security-foundations/summary), naming conventions, for Google Cloud IAM custom roles: `rl-description`, example `rl-customcomputeadmin` (Google's `rl` means "role", not the project code).
- Kubernetes, [using RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): "The name of a Role or a ClusterRole object must be a valid path segment name"; its examples are `pod-reader` and `secret-reader`.
- AWS, [CreatePermissionSet](https://docs.aws.amazon.com/singlesignon/latest/APIReference/API_CreatePermissionSet.html): name "Minimum length of 1. Maximum length of 32", pattern `[\w+=,.@-]+`.

**Options:**

- **A: a role for people, in any provider, is named in plain lower-case words by what it allows (`reports-reader`), as permission sets and ClusterRoles are.** What gets built: the rule in **Across providers**; step 7.16's role, if chosen, `reports-reader`. Cost: 0.25 hours, $0. Risk: in the Admin console's list of roles the project's role is told from Google's prebuilt ones by its name alone. Work later: none. Departure: none.
- **B: `rl-<purpose>` (`rl-reports-reader`), to set the project's roles apart from the provider's prebuilt ones.** What gets built: the rule; the permission sets and ClusterRoles either keep their names as exceptions or are renamed. Cost: 0.25 hours, or about 2 hours with the renames, $0. Risk: `rl-` reads as Google's own "role" prefix from the blueprint. Work later: the renames, if chosen. Departure: none.

**Recommendation: A.** It matches Kubernetes' own `<resource>-reader` examples and the project's permission sets, so a person's role reads the same in every provider, and it avoids the clash with Google's `rl-` for "role".

### Decision 6 of 8: policies

Quotes verified 2026-12-30.

**The problem.** Policies have five forms: AWS Organization policies are PascalCase by effect (`DenyIAMUsers`), IAM customer-managed policies `rl-<scope>-<who uses it>-<purpose>`, Cloudflare Access policies whom they allow (`operator`), Cloudflare notification policies `rl-<site>-<what they watch>`, Kyverno policies `<subject>-<rule>`. Google Workspace and Google Cloud policies have none. No planned step names a Google policy: step 4.7's exemption is a condition on Google's own constraint, whose policy is named by the constraint.

**The standard:**

- No industry standard found for the form of a policy's name: searched NIST SP 800-53 Rev. 5 (IA-4, AC-2), the CIS Controls and the AWS Security Reference Architecture (sources under Context).
- AWS, [CreatePolicy](https://docs.aws.amazon.com/organizations/latest/APIReference/API_CreatePolicy.html): "The friendly name to assign to the policy", "Maximum length of 128"; its examples are named `AllowAllS3Actions` and `EnforceSSL`.
- Google Cloud, [organization policy overview](https://docs.cloud.google.com/organization-policy/overview): a policy "enforces exactly one constraint", its name the resource followed by `/policies/` and the constraint (`organizations/1234567890123/policies/iam.managed.disableServiceAccountCreation`).
- Cloudflare, [Access policies](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/): no vendor guidance found on policy names on that page.

**Options:**

- **A: write the principle the rules share: a policy takes the form of its vendor's own built-in or example policies where the vendor has them, otherwise `rl-<scope>-<purpose>`; a Google Cloud organization policy has the name its constraint gives it; the IAM customer-managed policies (`rl-<scope>-<who uses it>-<purpose>`) and the Cloudflare Access policies (whom they allow, `operator`) keep their forms as named exceptions, since neither vendor gives a form.** What gets built: one bullet in **Across providers**. Cost: 0.25 hours, $0. Risk: five forms remain, each tied to its vendor. Work later: none. Departure: none.
- **B: one form for every policy, `rl-<scope>-<purpose>`.** What gets built: the rule and the renames of the Organization policies (in `envs/org`, each a replacement attached again to its targets) and the Access policies. Cost: about 4 hours, $0, with plans and applies in production. Risk: a replaced SCP or RCP is briefly detached during the apply unless created before the old one is removed. Work later: none. Departure: from AWS's own naming of its policies, which the standard follows today.

**Recommendation: A.** It renames nothing, keeps each name matching its vendor's examples (`EnforceSSL` beside `DenyIAMUsers`), and gives a new provider's policy a rule.

### Decision 7 of 8: secrets

Quotes verified 2026-12-30.

**The problem.** AWS Secrets Manager secrets are `rl/<scope>/<area>/<name>`, GitHub Actions secrets and variables upper case with underscores, the service first (`CLOUDFLARE_API_TOKEN`), Bitwarden items `<subject> - <purpose>`; GitLab CI/CD variables have no rule. No planned step creates a GitLab CI/CD variable (the mirrors push from GitHub).

**The standard:**

- No industry standard found for the form of a secret's name: searched NIST SP 800-53 Rev. 5 (IA-4, AC-2), the CIS Controls and the AWS Security Reference Architecture (sources under Context).
- GitLab, [CI/CD variables](https://docs.gitlab.com/ci/variables/): a key "Must be one line, with no spaces, using only letters, numbers, or `_`"; "You should avoid overriding predefined variables in most cases".
- GitHub, [secrets](https://docs.github.com/en/actions/reference/security/secrets): names "Can only contain alphanumeric characters [...] or underscores", "Must not start with the `GITHUB_` prefix", "Must not start with a number".
- AWS, [CreateSecret](https://docs.aws.amazon.com/secretsmanager/latest/apireference/API_CreateSecret.html): "The secret name can contain ASCII letters, numbers, and the following characters: /_+=.@-"; "Do not end your secret name with a hyphen followed by six characters."

**Options:**

- **A: keep each rule, and add that a GitLab CI/CD variable follows the GitHub Actions rule.** What gets built: one sentence in **Across providers**. Cost: 0.25 hours, $0. Risk: none found. Work later: none. Departure: none.
- **B: a common scope in every secret's name (`RL_ORG_CLOUDFLARE_API_TOKEN` in Actions).** What gets built: the rule and the renames of every Actions secret and variable and the workflows that read them. Cost: about 3 hours, $0. Risk: a missed reference breaks a workflow. Work later: none. Departure: none.

**Recommendation: A.** The forms differ only where the systems' syntax differs (paths in Secrets Manager, environment-variable names in Actions and GitLab, both limited to letters, digits and underscores), and GitLab's key syntax accepts every GitHub name.

### Decision 8 of 8: accounts and projects

Quotes verified 2026-12-30.

**The problem.** AWS accounts are `russetleaf-<name>`; the one Google Cloud project is `russetleaf`, and a second has no rule; GitLab projects keep their repo's name. No planned step creates a second Google Cloud project.

**The standard:**

- No industry standard found for the form of an account's or project's name: searched NIST SP 800-53 Rev. 5 (IA-4, AC-2), the CIS Controls and the AWS Security Reference Architecture (sources under Context).
- Google Cloud, [creating and managing projects](https://docs.cloud.google.com/resource-manager/docs/creating-managing-projects): a project ID "must be 6 to 30 characters in length", "can only contain lowercase letters, numbers, and hyphens"; "It must start with a letter."; "It cannot end with a hyphen."; and "After project creation, the project ID is permanent"; "It cannot be in use or previously used; this includes deleted projects."; "The project ID appears in the name of many other Google Cloud resources."
- Google Cloud, [enterprise foundations blueprint](https://docs.cloud.google.com/architecture/security-foundations/summary), naming conventions: project ID `prj-environmentcode-description-randomid`, example `prj-c-logging-a1b2`.

**Options:**

- **A: a second Google Cloud project is `russetleaf-<name>`, like an AWS account, the first keeping `russetleaf`.** What gets built: one sentence in **Across providers**. Cost: 0.25 hours, $0. Risk: a long `<name>` may need Google's suggested ID to be shortened within 30 characters, and the ID `russetleaf-<name>` may already be taken by another organization, since project IDs are global and never reused, in which case Google suggests an ID with a suffix. Work later: none. Departure: none.
- **B: a second project is `rl-<scope>-<purpose>`, like a resource.** What gets built: the rule. Cost: 0.25 hours, $0. Risk: a top-level container takes the inside-a-container form, against the project code rule's split. Work later: none. Departure: from the naming standard's project code rule, which names top-level containers `russetleaf`.

**Recommendation: A.** A Google Cloud project, like an AWS account, is a top-level container read outside any one system, which the project code rule names `russetleaf`; the blueprint's `prj-` prefix is an example, and its random part is not needed while project IDs are chosen from the name.

## Tasks

- [ ] The decisions answered and recorded in the decision log
- [ ] Each answer written into the naming standard's **Across providers** section, the provider sections pointing to it
- [ ] The renames each answer names, in the specs and prep branches not yet built (steps 4.7, 5.5 and 7.16, the GitLab group guide)
- [ ] Improvements I1-134 to I1-141 closed

## Test

- `tools/check_doc_links.py` and `zensical build --strict` pass, and every name in the specs of steps 4.7, 5.5 and 7.16 follows the answered rules.
