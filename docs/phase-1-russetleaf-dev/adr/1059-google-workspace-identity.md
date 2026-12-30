# ADR 1059: Google Workspace on russetleaf.dev as the project's identity

- **Status:** Accepted
- **Date:** 2026-11-10
- **Applies to:** the project's accounts and sign-ins, both sites
- **Phase:** 1 (step 0.1). Later phases use the same identity.

> **Update (decision log, 2026-11-18):** the project's password manager is its own Bitwarden account, created with the Workspace address once the Workspace exists, separate from the operator's personal Bitwarden account. The Workspace account's first password is therefore temporary (on paper) and is replaced by one generated in the new vault.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** Dex reads the Workspace groups through a service account with domain-wide delegation for the read-only groups scope and a JSON key, which departs from Google's secure-by-default baseline that blocks service-account keys in organizations created after 2024-05-03; the operator accepted the departure, with the project `russetleaf` exempted by tag and the key rotated yearly ([step 4.7 spec](../../specs/phase-1/4.7-cluster-access.md#decisions), decision 2; [decision log](../plan.md#decision-log)).

> **Update ([decision log](../plan.md#decision-log), 2026-12-28):** the exemption is narrowed from the project `russetleaf` to the service account `rl-onprem-dex` alone, tagged `not_enforced` under an organization tagged `enforced`, with the condition on the managed constraint `iam.managed.disableServiceAccountKeyCreation`; the project tag is kept only as the fallback if Google refuses the key ([step 4.7 spec](../../specs/phase-1/4.7-cluster-access.md#decisions), decision 15).

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** the super administrator is a second account, `<name>-admin@russetleaf.dev`, used only for administration, and the daily account `<name>@russetleaf.dev` holds no administrator role, as Google recommends: "Give each super administrator 2 accounts: Their own super admin account and a separate account for daily activities" ([Security best practices for administrator accounts](https://knowledge.workspace.google.com/admin/users/security-best-practices-for-administrator-accounts)). This replaces "one user, also the super administrator" below and [improvement I1-6](../improvements.md); the organization has two Business Starter users, about $14 a month (project review finding 10a, the operator's decision). Google's further advice, more than one super administrator "each managed by a separate individual", is an accepted departure (the Update below).

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** the organization keeps **one super administrator**, an accepted departure from Google's advice: more than one super administrator account, "each managed by a separate individual", because "If one account is lost or compromised, another super admin can perform critical tasks while the other account is recovered." ([Security best practices for administrator accounts](https://knowledge.workspace.google.com/admin/users/security-best-practices-for-administrator-accounts)). With one operator, no option meets "each managed by a separate individual", and a second account held by the same person would add a license and another privileged account to protect without that separation. The compensating controls are the super administrator's administrator-generated backup codes in the break-glass kit, its two registered security keys, and Google's administrator recovery, which verifies ownership of the domain with "a CNAME record" in its DNS ([Google's administrator recovery page](https://knowledge.workspace.google.com/admin/users/recovering-administrator-access-to-your-account)), at Cloudflare, which does not sign in with the Workspace account. Revisit when a second operator joins (project review finding 10a, the operator's decision).

> **Update ([decision log](../plan.md#decision-log), 2026-12-27, re-check):** the kit's backup codes are no longer a compensating control for the super administrator: it is in Advanced Protection, and "You can't download backup codes if you're in the Advanced Protection Program." ([Google Account Help, backup codes](https://support.google.com/accounts/answer/1187538)). The controls are self-recovery kept on and checked each quarter, the recovery email and phone kept current, two registered security keys, and Google's support-assisted administrator recovery through a DNS record at Cloudflare. The residual is a recovery that can take days, "It takes a few days for Google to verify it's you." ([Advanced Protection FAQ](https://support.google.com/accounts/answer/7539956)), during which only administrative changes stop.

> **Update ([decision log](../plan.md#decision-log), 2026-12-29):** step 7.16 adds a third Business Starter user, `russetleaf-dmarc-reports@russetleaf.dev`, the DMARC reports mailbox that parsedmarc reads ([step 7.16 spec](../../specs/phase-1/7.16-mail-and-identity-monitoring.md#decisions), decision 1, the operator's answer A), so the organization has three licenses, about $21 a month on the Annual plan. The same account holds a custom admin role with only the Reports privilege (decision 2, the operator's answer C), a third account holding an administrator privilege, which the two-account design above did not foresee; the operator accepted it as a controlled deviation. The requirement: the audit job reads the Workspace audit log, which only an account holding the Reports privilege can. The use: that alone, with no interactive sign-in beyond the one-time OAuth consent to the Internal client `rl-onprem-dmarc-reports` (decision 3, the operator's answer D). The controls: security keys enforced on the account, the single Reports privilege, its OAuth token revocable from the Admin console, and the audit log of the account's own use, which the job reads into the `security` tenant. A review of lower-cost alternatives to paid licenses is [improvement I1-148](../improvements.md).

> **Update (2026-12-29, pending the operator):** with a third user, the **When to revisit** trigger "A second operator joins" may be read as met, depending on who the third user is. Whether it is met is a decision for the operator, in [Pending decisions](#pending-decisions-2026-12-29-the-third-user) below; until it is answered, this ADR's decision stands unchanged.

## Context

The project needs an identity for its accounts and sign-ins: the AWS root email addresses, Slack, the Google sign-in for the WordPress admins and Dex, and the Google Cloud project that issues the OAuth clients. Registering them to the operator's personal Google Account would tie the platform's identity to a personal mailbox, offer no groups for role-based access (Dex maps cluster roles from groups, [ADR 1033](1033-identity-and-access.md)), and give no administrator control over how the identity signs in.

## Decision

- **A Google Workspace organization on russetleaf.dev, Business Starter, one user:** the operator's account `<name>@russetleaf.dev`, also the super administrator. Business Starter's 30 GB, custom domain, groups, 2-Step Verification enforcement and Advanced Protection cover the project's needs; Business Standard's 2 TB and Business Plus's Vault and device management do not apply to one operator.
- **Security keys enforced** for the organization (**Only security key or passkey**, with security codes not allowed), the account in **Advanced Protection**, and administrator-generated backup codes in the break-glass kit ([Google Workspace setup guide](../setup/google-workspace.md)).
- **Groups as addresses:** each AWS account's root email, and the DMARC reports address, is a Google group with the operator as member, so the address does not depend on one mailbox.
- **The Workspace account is used for:** Slack's "Continue with Google", the Google sign-in of the WordPress admins and of Dex (restricted to the russetleaf.dev domain, with Dex reading the Workspace groups for roles), the Google Cloud project, the AWS accounts' and the IAM Identity Center user's email, the GitHub organization's and GitLab group's contact email, and the outside monitoring services.
- **The personal Google Account is kept for two jobs only:** the Workspace account's recovery email, and the **Cloudflare** sign-in. Cloudflare is russetleaf.dev's registrar and DNS host, and Google's administrator recovery proves domain ownership through DNS, so neither may depend on russetleaf.dev's own mail. Bitwarden and Microsoft (OneDrive, the second encrypted kit copy) stay personal; the Google Drive copy of the kit stays in the personal account, outside the Workspace organization.
- **Mail for russetleaf.dev** is Gmail (MX, SPF, DKIM, DMARC starting at `p=none`); WordPress's mail stays on SES.
- **IAM Identity Center keeps its own directory:** Workspace is not its identity provider, so a Workspace outage or billing problem cannot lock the operator out of AWS.

## Alternatives considered

- **Keep the personal Google Account:** no cost, but no groups for roles, no domain-restricted sign-in, no enforced security keys, and the platform's identity stays a personal mailbox.
- **Business Standard or Plus:** more storage, Meet recordings, Vault and device management, none of which one operator needs, at two to three times the price.
- **Microsoft 365 with Entra ID:** comparable, but the design's sign-ins (Dex, Cloudflare Access, WordPress) already use Google, and Slack's Google sign-in is available on the free plan.
- **Workspace as IAM Identity Center's identity provider (SAML and SCIM):** one sign-in for AWS too, but AWS access would then depend on Google; reconsidered if a second operator joins.
- **Moving Cloudflare to the Workspace account:** one identity everywhere, but a circular dependency between the domain, its DNS and the account that recovers them.

## Consequences

- One project identity on the project's domain, with roles from groups and sign-in restricted to the domain.
- Business Starter for three users (the daily account, the admin-only super administrator and, from step 7.16, the DMARC reports mailbox; the Update of 2026-12-29 above): $7.00 a user a month on the Annual plan, and $8.40 on the Flexible Plan, a figure not confirmed: Google's pricing page, read on 2026-12-29, shows $7.00 under both the annual and the monthly headings, so the operator checks the plan and price on the Admin console's billing screen. The same page shows an introductory $3.50 a user a month ("50% off for 3 months", 2027-01-12 to 2027-04-12), for "new Google Workspace customers only", which an existing subscription does not get (Google's pricing pages, 2026-12-27 and 2026-12-29; check the current price and billing period at sign-up).
- Mail to russetleaf.dev, including the AWS root email path, depends on the Workspace subscription and the domain's renewal; both stay on auto-renew, and the [disaster recovery plan](../disaster-recovery.md) covers their loss.
- One super administrator, an accepted departure from Google's advice of more than one, each managed by a separate individual (the Update of 2026-12-27 above): the backup codes in the break-glass kit, two security keys and Google's administrator recovery through a DNS record take the second administrator's place.
- Google Workspace is a proprietary hosted service, recorded as an exception in [ADR 1053](1053-open-source-tools-by-default.md).

## When to revisit

- A second operator joins: add a second super administrator, and reconsider Workspace as IAM Identity Center's identity provider.
- Storage passes about 20 GB, or the project needs Vault or device management: move up a tier.
- Google changes Advanced Protection or security-key enforcement for Workspace accounts.

## Open items

- Phase 1 step 0.1: the organization, the mail records and the groups; the project's accounts registered to the Workspace addresses.
- Phase 1 step 2.3: the domain's Google records imported into OpenTofu with the rest of russetleaf.dev's DNS.
- Phase 1 step 4.7: Dex's Google connector reading Workspace groups (a service account with read access to the Directory API).
- Phase 1 step 7.16: the DMARC reports and the account's sign-in and admin events in the `security` tenant, with detection rules.

## Pending decisions (2026-12-29): the third user

1. **Decision 1 of 1: whether the third Workspace user meets the trigger.**

    **The problem.** The organization now has three Business Starter users: the operator's daily account, the admin-only super administrator and, from step 7.16, `russetleaf-dmarc-reports@russetleaf.dev`, the mailbox parsedmarc reads, which also holds a custom admin role with only the Reports privilege (the Update of 2026-12-29 above). The trigger "A second operator joins: add a second super administrator, and reconsider Workspace as IAM Identity Center's identity provider" counts people, but the ADR does not say whether an account used only by a job counts. The third user is a service mailbox, not a person; if it were a person, the trigger would be met. Judging a trigger met or not is the operator's.

    **The standard.** NIST SP 800-53 Rev. 5 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf)), AC-2 (page 19): "a. Define and document the types of accounts allowed and specifically prohibited for use within the system;" and "d. Specify: 1. Authorized users of the system; 2. Group and role membership; and 3. Access authorizations (i.e., privileges) …". Google ([Security best practices for administrator accounts](https://knowledge.workspace.google.com/admin/users/security-best-practices-for-administrator-accounts)): "Your organization should have more than one super administrator account, each managed by a separate individual", and "Delegate administrator tasks to user accounts with limited admin roles."

    **Options:**

    - **A: not met; the decision and the trigger stay as written.** What gets built: a decision-log row and this ADR's Update closed. Cost: about 0.25 hours, $0. Risk: the next reader of the trigger faces the same question. Work later: none. Departure: none.
    - **B: not met, and the trigger is reworded to count people:** "A second person who operates or administers the project joins (accounts used only by a job, such as the DMARC reports mailbox, do not count)", with the account types (personal, administrator, service) listed under **Decision**, as AC-2 a. asks. What gets built: the Update and the reworded trigger. Cost: about 0.5 hours, $0. Risk: none. Work later: none. Departure: none.
    - **C: met; a second super administrator and Workspace as IAM Identity Center's identity provider are reconsidered now.** What gets built: two decision briefs. Cost: about 2–4 hours of research, $0 until a choice adds a license. Risk: no second person exists to hold a second super administrator account, so Google's "each managed by a separate individual" still cannot be met. Work later: as decided. Departure: none.

    **Recommendation: B.** AC-2 a. asks for the types of accounts to be defined and documented; naming the service account as a type, and counting only people in the trigger, keeps Google's advice on separate individuals as the reason the trigger exists, and removes the question for the next review.

## References

- Dex: ["Authentication Through Google"](https://dexidp.io/docs/connectors/google/), checked 2026-12-27
- Google: ["Compare Flexible Pricing Plan Options"](https://workspace.google.com/pricing) ($7.00 a user a month under both headings; the introductory $3.50 for new customers), checked 2026-12-29
- Google: ["Deploy 2-Step Verification"](https://knowledge.workspace.google.com/admin/security/deploy-2-step-verification), checked 2026-12-27
- Google: ["Enable user enrollment in the Advanced Protection Program"](https://knowledge.workspace.google.com/admin/security/enable-user-enrollment-in-the-advanced-protection-program), checked 2026-12-27
- Google: ["Manage Google Cloud security baseline constraints"](https://docs.cloud.google.com/resource-manager/docs/secure-by-default-organizations), checked 2026-12-27
- Google: ["Protect users with the Advanced Protection Program"](https://knowledge.workspace.google.com/admin/security/protect-users-with-the-advanced-protection-program), checked 2026-12-27
- Google: ["Recovering administrator access to your account"](https://knowledge.workspace.google.com/admin/users/recovering-administrator-access-to-your-account), checked 2026-12-27
- Google: ["Security best practices for administrator accounts"](https://knowledge.workspace.google.com/admin/users/security-best-practices-for-administrator-accounts), checked 2026-12-27
- Slack: ["Sign in to Slack"](https://slack.com/help/articles/212681477-Sign-in-to-Slack), checked 2026-12-27
