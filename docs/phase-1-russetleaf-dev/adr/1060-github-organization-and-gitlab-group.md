# ADR 1060: The repos in a GitHub organization and a GitLab group

- **Status:** Accepted
- **Date:** 2026-11-10
- **Applies to:** every RussetLeaf repo and its GitLab mirror
- **Phase:** 1 (step 1.1)

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** the base permissions are not managed in `envs/github`, whose README leaves the organization's own settings out; they are set by hand in the [GitHub organization setup guide](../setup/github-organization.md#part-14-base-permissions) until improvement I1-32. The Decision below is corrected to match.

## Context

The project's repos need an owner on GitHub, with their mirrors on GitLab; the operator's personal accounts are one option. Several parts of the design already assume an organization: the GitHub provider's organization settings in `russetleaf-infra/envs/github` ([ADR 1032](1032-defense-in-depth.md)), the GitHub App installed only on `russetleaf-gitops` for version-bump pull requests (decision log, 2026-11-07), and coding agents limited to the project's repos ([ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)). GitHub's terms allow one free personal account per person, so a second personal account for the project is not an option.

## Decision

- **A free GitHub organization, `russetleaf`,** owned by the operator's personal account, holds every repo, `russetleaf-docs` and the code repos created in step 1.1.
- **Organization settings:** two-factor authentication **required**, with **only secure methods** allowed; russetleaf.dev as a **verified domain**; the organization's contact email on the project domain ([ADR 1059](1059-google-workspace-identity.md)); base permissions read-only, set by hand until improvement I1-32 brings the organization's own settings into OpenTofu ([GitHub organization setup guide](../setup/github-organization.md#part-14-base-permissions)); the default workflow token read-only and Actions limited to pinned actions, managed in `envs/github`.
- **The docs site** is served from the organization: Pages for `russetleaf-docs` keeps the custom domain `docs.russetleaf.dev`, with its CNAME pointing at `russetleaf.github.io` and the domain verified for the organization.
- **A GitLab group, `russetleaf`,** holds the mirrors, and the sync workflow's secrets point at the group's path.
- **The operator's personal accounts** are the owners and sign in with their own two-factor methods ([account sign-in setup guide](../setup/account-sign-in.md)); commits keep the operator's identity and signature.

## Alternatives considered

- **Repos under the personal accounts:** simplest, but organization-wide rules (required two-factor authentication, rulesets, base permissions, an audit log) and a verified domain are not available, and the project's repos are mixed with personal ones.
- **A second personal account for the project:** against GitHub's terms (one free personal account per person) and a second set of credentials to secure.
- **GitHub Enterprise Cloud** (SAML single sign-on through Google Workspace): about $21 per user per month, for features one operator does not need.

## Consequences

- One place for the project's repos, with rules applied to all of them and an audit log of changes.
- The docs site is published from the organization's GitHub Pages, with its custom domain verified for the organization, and the documents link to the organization's URLs.
- The organization's settings are code from step 2.4 (`envs/github`), so a manual change shows as drift.
- As the organization's only owner, the operator cannot turn off two-factor authentication on the personal account while the organization requires it.

## When to revisit

- A second person joins: teams, and per-repo roles.
- The project needs single sign-on for GitHub: GitHub Enterprise Cloud.

## Open items

- Phase 1 step 1.1: create the organization and group, the repos and their mirrors, and the docs site's domain.

## References

- GitHub: ["Disabling or limiting GitHub Actions for your organization"](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization) (actions pinned to a full-length commit SHA; the default workflow token), checked 2026-12-27
- GitHub: ["GitHub plans and pricing"](https://github.com/pricing) (Enterprise at $21 per user a month, with SAML single sign-on), checked 2026-12-27
- GitHub: ["GitHub Terms of Service"](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service) ("One person or legal entity may maintain no more than one free Account"), checked 2026-12-27
- GitHub: ["Requiring two-factor authentication in your organization"](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-two-factor-authentication-for-your-organization/requiring-two-factor-authentication-in-your-organization) (only secure methods; a sole owner cannot turn off two-factor authentication), checked 2026-12-27
- GitHub: ["Verifying or approving a domain for your organization"](https://docs.github.com/en/organizations/managing-organization-settings/verifying-or-approving-a-domain-for-your-organization), checked 2026-12-27
- GitHub: ["Verifying your custom domain for GitHub Pages"](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages), checked 2026-12-27
- GitLab: ["Groups"](https://docs.gitlab.com/user/group/), checked 2026-12-27
