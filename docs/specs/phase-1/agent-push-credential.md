# Spec: Agent push credential (overnight pushes, option C)

- **Issue:** none yet; opened when the operator answers the decisions below
- **Plan:** outside the plan steps; the operator's answer C on overnight pushes ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-28, "Agents push overnight with a push credential of their own, pending its design")
- **Tier / estimate:** project work (`pm`) / 14–22 hours, pending the answers below
- **Status:** Decisions 1 to 9 answered by the operator on 2026-12-29, each A, recorded in [pull request #487](https://github.com/russetleaf/russetleaf-docs/pull/487) (decision 8 in [pull request #488](https://github.com/russetleaf/russetleaf-docs/pull/488)); this copy records decision 9 and the Approach's item 4.3 as answered. The quoted passages were read on 2026-12-29 by the agent that wrote this spec, checked by the verifier the same night, and corrected from its findings
- **Dates:** started 2026-12-29

## Goal

Background coding agents on the workstation push their branches to the RussetLeaf repositories on GitHub while the operator's SSH connection is closed, with a credential made for the agents alone that can create and update only the agents' own branches, while `main` stays reachable only through a pull request and the operator's security keys stay the only way to make every other change.

## Context

- **Decisions:** the operator's answer C (decision log, 2026-12-28): agents push overnight with a credential of their own; its kind, permissions, storage and admission by the guard hook are left to this spec, which also weighs [risk R18](../../security/risk-register.md) and the workstation's rewrite of HTTPS addresses to SSH. Until it is applied, the rule in `AGENTS.md` is unchanged: pushes go over SSH with the security keys. The organization has been on the GitHub Team plan since 2026-12-28 (decision log), bought partly for this design, since rulesets on the private repository `russetleaf-agent-state` need it.
- **Related:** [ADR 1060](../../phase-1-russetleaf-dev/adr/1060-github-organization-and-gitlab-group.md) (the organization and the mirrors); [ADR 1061](../../phase-1-russetleaf-dev/adr/1061-credential-rotation.md) (credential rotation); [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md) (names); [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) (the rules for coding agents, and its 2026-12-27 note that GitHub's merge endpoint needs only Contents write access); the [GitHub organization setup guide](../../phase-1-russetleaf-dev/setup/github-organization.md) (Part 8, the `main` rulesets; Part 13, the OpenTofu Apps, whose pattern this design follows); the [step 1.2 spec](1.2-security-governance.md#pending-decisions-2026-12-28-the-agent-state-repository) (how `main` in `russetleaf-agent-state` is protected, decision 1 pending).
- **What exists now:**
    - Git to GitHub and GitLab goes over SSH with the security keys; the workstation's global Git configuration rewrites every address that starts with `https://github.com/` or `https://gitlab.com/` to SSH ([workstation YubiKey setup guide](../../phase-1-russetleaf-dev/setup/workstation-yubikey.md)).
    - `tools/claude_guard_hook.py` refuses, by matching the command's text, any Bash command that changes Git's credential helper, overrides the address rewriting, gives Git an HTTPS address for GitHub or GitLab, or uses the GitHub CLI's token. The file tools' content is not checked, so this spec could be written with the Write tool. An earlier attempt at this spec stopped on 2026-12-28 because a read-only `grep` whose pattern named the credential-helper setting was refused.
    - Each repository's `main` ruleset (pull requests only, required checks, signed commits, no force pushes or deletions) is managed by OpenTofu in `russetleaf-infra/envs/github/rulesets.tf`. Rulesets apply per repository: organization rulesets need GitHub Enterprise ("For organizations on the GitHub Enterprise plan, you can set up rulesets at the organization level to target multiple repositories in your organization", [About rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)).
    - On the workstation, `secret-tool` (package `libsecret-tools`) and `git-credential-libsecret` are not installed; Python's `jwt` module is (checked 2026-12-29).
- **Depends on:** the GitHub Team plan (done 2026-12-28); the step 1.2 spec's decision 1 for `russetleaf-agent-state` (decision 3 below builds on its option A, a direct push to `main`); the guard hook's next version, if the operator applies it first (the `pm-guard-hook-v3` proposal), since decision 5 changes the same file.
- **Lead times:** none. A GitHub App is created and installed at once, with no review by GitHub.

## Scope

- **In:** the credential and its permissions; the GitHub App's registration and installation; the agents' branch names and the rulesets that hold the credential to them, in `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress` and `russetleaf-agent-state`; where the credential is kept on the workstation and how a token reaches Git; the guard hook's change; the daily check of the App's pushes; the revocation runbook; the setup guide; the governance updates listed below.
- **Out:** pull requests and merges by agents (they stay as they are, with the GitHub CLI, under R18; an App permission for pull requests is an improvement, below); GitLab (the mirrors copy `main` only, so agent branches never reach GitLab); `russetleaf-onprem-jobs` (decision 2 leaves it out of the installation); pushes from anywhere but the workstation.

## Approach

The design as recommended below; each choice marked with a decision number is pending the operator.

1. **A GitHub App, `russetleaf-agent-push`** (decision 1), owned by the organization, with **Contents: Read and write** and **Metadata: Read-only** only, no webhook, installed on the five repositories in scope only (decision 2). Its private key is its only credential.
2. **Agent branches are `agent/<name>`** (decision 3), where `<name>` follows the naming standard's branch rule (`agent/prep-6.1-kyverno-policies`, `agent/pm-guard-hook-v3`; a branch that cannot take a fast-forward goes to `agent/wip/<name>`, the `wip/` branch of `AGENTS.md`'s usage-limit rule). In each repository, rulesets in `rulesets.tf`:
    - `agent-branches`: on every branch except `agent/**/*`, **Restrict creations**, **Restrict updates** and **Restrict deletions**, with the repository administrator role, `russetleaf-renovate` and `russetleaf-bot` as bypass actors, so the App can create and push only `agent/**/*`;
    - `agent-branch-rules`: on `agent/**/*`, **Require signed commits**, **Block force pushes** and **Restrict deletions** (bypass: the administrator role, so the operator still deletes merged branches);
    - `main-updates`: on the default branch, **Restrict updates**, with the administrator role, `russetleaf-renovate` and `russetleaf-bot` as bypass actors **For pull requests only**, so the App cannot merge a pull request with its Contents permission;
    - `tags`: on every tag, **Restrict creations**, **Restrict updates** and **Restrict deletions**, with the administrator role and the actor that makes each repository's release tags as bypass actors, so the App cannot create a tag, or a release with a new tag.

    In `russetleaf-agent-state`, the App also pushes `main` directly, which the step 1.2 spec's option A allows (signed commits, no force pushes, no deletion), so `agent-branches` there excludes `main` as well.
3. **The key is kept in the GNOME keyring** (decision 4), stored with `secret-tool` under the label `GitHub russetleaf-agent-push - app private key` and the attributes `service` `russetleaf-agent-push` and `kind` `private-key` (a naming rule proposed below), with the App ID and the installation ID as two more attributes, which are not secret. It is not kept in Bitwarden: a lost key is replaced by generating a new one in the App's settings, so a second copy would add exposure without adding recovery.
4. **One command is the agents' only route** (decision 5): `rl-agent-push <branch>`, a Python program kept in `tools/agent_push.py` and installed by `scripts/workstation/setup-ubuntu.sh` to `~/.local/bin/rl-agent-push`, outside every worktree, so an agent cannot run a changed copy through the allowed path. Run inside a clone, it:
    1. refuses unless the branch is `agent/<name>` (or `main` in `russetleaf-agent-state`), the checked-out commit is the branch's, and the clone's `origin` is an SSH address of a repository in the installation;
    2. reads the key from the keyring, signs a JSON Web Token (JWT), and asks GitHub for an installation token limited to that one repository and to `contents: write`, with the `repositories` and `permissions` body parameters;
    3. runs `git push` to the repository's HTTPS address with the user name `x-access-token`, an address the global rewrite does not match, since it starts with `https://x-access-token@github.com/` rather than `https://github.com/`; the token reaches Git through `GIT_ASKPASS` (decision 9, answered A): Git asks the installed command itself, run as its `GIT_ASKPASS` program, for the password, and it prints the token from a variable in Git's environment and nothing else, with `GIT_TERMINAL_PROMPT=0`. Git uses `GIT_ASKPASS` only when no credential helper is defined, and three measures keep any helper away, so none can be asked for, or told, the token:

        - an empty temporary `HOME`, so no global configuration is read;
        - `GIT_CONFIG_NOSYSTEM=1`, so no system configuration is read;
        - an allowlist of the settings the clone's own configuration may hold, which refuses any credential setting and any other key not on it.

        Nothing is written to any Git configuration file;
    4. revokes the token at once (`DELETE /installation/token`), whatever the push's result, and appends a line (time, repository, branch, commit, result) to `~/.local/state/russetleaf/agent-push.log`.

    The token never appears in a command line, the agent's context or a file. The guard hook keeps every rule it has, and adds refusals for: `secret-tool` naming `russetleaf-agent-push`; running `tools/agent_push.py` or a copy of it rather than the installed command; and the file tools on `~/.local/bin/rl-agent-push`. `rl-agent-push agent/<name>` names no refused text, so it needs no exception.
5. **A daily check of the App's pushes** (decision 6): `rl-agent-push-audit.timer`, a systemd user timer, runs `tools/agent_push_audit.py` each morning at 06:00 New York time; it lists the last day's activity of each repository by the actor `russetleaf-agent-push[bot]` (`GET /repos/{owner}/{repo}/activity`), with a token from the same App limited to `metadata: read` and `contents: read`, compares it with the local log, and posts to `#rl-security` any push outside `agent/**/*` (outside `main` in `russetleaf-agent-state`), any deletion or force push, and any push missing from the log; it pings a healthchecks.io check, so a check that stops running raises an alert. The revocation runbook is `docs/runbooks/revoke-agent-push-credential.md`.
6. **Signed commits overnight (a prerequisite):** the `agent-branch-rules` ruleset requires signed commits, so the agents' commits must be signed without the operator. Agents sign with the operator's SSH signing key, `~/.ssh/id_ed25519_russetleaf_git_signing`, a file key with a passphrase, loaded in `ssh-agent`, so signing needs no touch. Two checks come before the first overnight push:
    1. **The key stays loaded all night:** an agent runs `ssh-add -l` at 03:00 New York time and records whether the signing key's fingerprint is listed; if `ssh-agent` drops it after a lifetime, commits fail to sign and stay local, and the operator decides whether to load it without a lifetime.
    2. **GitHub shows the App's pushes as Verified:** GitHub checks the signature, not the pusher: it uses `ssh_data` "to confirm that your locally signed commits and tags are cryptographically verifiable against a public key you have added to your account on GitHub.com" ([About commit signature verification](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification)), and "When a commit signature is verified upon being pushed to GitHub, a verification record is stored alongside the commit." Whether the committer email must be a verified email of the operator's account for an SSH signature is not documented on that page (it says so only for vigilant mode: "use an email address that is verified for your GitHub account as your committer email address"); the acceptance test checks that a commit pushed by the App shows **Verified**.
7. **`AGENTS.md`** gains the exception, in the same pull request as the build: "Background agents push `agent/` branches (and `main` in `russetleaf-agent-state`) with `rl-agent-push` only, which uses the App `russetleaf-agent-push`; every other push, and every pull, uses SSH with the security keys."

## Decisions

Six decisions, in the order the build needs them. Each is put to the operator on its own. Decision 3 also needs the step 1.2 spec's decision 1, which is answered before it.

1. **Decision 1 of 6: a GitHub App or a fine-grained personal access token.**

    **The problem:** the agents need a credential that can push to GitHub without a security-key touch. It can belong to the operator's own user (a personal access token), to a second user (a machine account), to a repository (a deploy key) or to an App the organization owns. The choice decides whether GitHub can tell the agents' pushes from the operator's, and whether the rulesets of decision 3 can hold the credential to the agents' branches: a ruleset's bypass list names roles, teams and Apps, and the operator, as administrator, is on it.

    **The standard:**

    - NIST SP 800-53 Rev. 5, AC-6 ([NIST's OSCAL catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)): "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks."
    - OWASP Top 10 CI/CD Security Risks, CICD-SEC-6 ([source](https://raw.githubusercontent.com/OWASP/www-project-top-10-ci-cd-security-risks/main/CICD-SEC-06-Insufficient-Credential-Hygiene.md)): "Avoid sharing the same set of credentials across multiple contexts." and "Prefer using temporary credentials over static credentials."
    - GitHub, [Deciding when to build a GitHub App](https://docs.github.com/en/apps/creating-github-apps/about-creating-github-apps/deciding-when-to-build-a-github-app): "GitHub Apps are not tied to a user account and do not consume a seat." and "GitHub Apps use short-lived installation access tokens and, by default, expiring user access tokens." and "If you want to access GitHub resources on behalf of a user or in an organization, or you anticipate a long-lived integration, we recommend building a GitHub App."
    - GitHub, [Managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens): "To access resources on behalf of an organization, or for long-lived integrations, you should use a GitHub App." and "Both fine-grained personal access tokens and personal access tokens (classic) are tied to the user who generated them and will become inactive if the user loses access to the resource."
    - GitHub, [Generating an installation access token](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app): "The installation access token will expire after 1 hour."
    - Comparable systems: GitHub's Copilot cloud agent "only has the ability to push to a single branch": when it is triggered on an existing pull request, "Copilot has write access to the pull request's branch"; "In other cases, a new `copilot/` branch is created for Copilot, and the agent can only push to that branch." ([Risks and mitigations for GitHub Copilot cloud agent](https://docs.github.com/en/copilot/concepts/agents/coding-agent/risks-and-mitigations)); in Claude Code's cloud sessions, "the git client inside the VM uses a scoped credential, which the proxy verifies and swaps" for the user's own GitHub token ([Configure cloud environments](https://code.claude.com/docs/en/cloud-environments.md)).

    **Options:**

    - **A: a GitHub App, `russetleaf-agent-push`.** What gets built: the App, its installation, its key (decision 4) and a program that mints a token per push. Cost: about 1 hour for the App and 4–6 hours for the program and its tests, within the estimate above; $0. Risk: the key does not expire, so a stolen key works until it is deleted; each token it mints lasts at most 1 hour and is limited to the App's permissions. Work later: the key's yearly renewal ([ADR 1061](../../phase-1-russetleaf-dev/adr/1061-credential-rotation.md)). Departure: none.
    - **B: a fine-grained personal access token on the operator's account,** limited to the five repositories and Contents write, kept in the keyring. What gets built: the token, made on the operator's account with an expiry, stored in the keyring, and a helper that hands it to Git. Cost: about 0.5 hours, plus 1–2 hours for the helper; $0. Risk: GitHub sees the token as the operator, so every bypass the operator has applies to it, and decision 3's rulesets cannot hold it to the agents' branches; its pushes are not told apart from the operator's in the activity view; a static secret (CICD-SEC-6). Work later: renewal at each expiry. Departure: from GitHub's recommendation of an App for long-lived organization integrations.
    - **C: a deploy key with write access in each repository,** an SSH key without a touch, in the agent's own `ssh-agent`. What gets built: five key pairs, each added to its repository as a deploy key with write access, a second `ssh-agent` for the agents, and an SSH host alias per repository so Git picks the right key. Cost: about 1–2 hours; $0. Risk: five static keys, each able to push any branch of its repository that the rulesets leave open; a key per repository, so five to renew and revoke. Work later: five yearly renewals. Departure: from CICD-SEC-6's preference for temporary credentials.

    **Recommendation: A.** Only an App gives the agents an identity of their own, which is what lets the rulesets of decision 3 apply to the agents and not to the operator (AC-6), and only an App issues temporary credentials, as CICD-SEC-6 prefers and GitHub recommends for an organization's long-lived integration; like Copilot's cloud agent, the agents are then held to one branch prefix.

2. **Decision 2 of 6: the App's permissions and repositories.**

    **The problem:** a push needs **Contents: Read and write**. A push that changes a file under `.github/workflows/` also needs **Workflows**, and agents do change workflows in prep work. Every permission and every repository the App holds is reach for a stolen key. `russetleaf-onprem-jobs` holds the jobs that run on the self-hosted runners on the on-premises network.

    **The standard:**

    - NIST SP 800-53 Rev. 5, AC-6, as quoted in decision 1.
    <!-- vale off -->
    <!-- GitHub's sentence, quoted word for word, has nested quotation marks and a folder name in lower case. -->
    - GitHub, [Choosing permissions for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app): "You should select the minimum permissions required for the app." and "If your app specifically needs to access or edit Actions files in the `.github/workflows` directory, request the "Workflows" repository permission."
    <!-- vale on -->
    - GitHub, [Deciding when to build a GitHub App](https://docs.github.com/en/apps/creating-github-apps/about-creating-github-apps/deciding-when-to-build-a-github-app): "With a GitHub App, the user or organization owner who installed the app can decide what repositories the app can access."
    - Comparable systems: GitHub's Copilot cloud agent does not run workflows on its own changes until a person allows it: "By default, workflows are not triggered until Copilot cloud agent's code is reviewed and a user with write access to the repository clicks the **Approve and run workflows** button." ([Risks and mitigations for GitHub Copilot cloud agent](https://docs.github.com/en/copilot/concepts/agents/coding-agent/risks-and-mitigations)).

    **Options:**

    - **A: Contents and Metadata only, on the five repositories in scope.** What gets built: the App with those two permissions, installed on **Only select repositories**. A branch that changes a workflow file is refused by GitHub when the App pushes it; the agent keeps it local and the operator pushes it over SSH, as now. Cost: no more than the App; $0. Risk: the least reach of the options. Work later: none. Departure: none.
    - **B: Contents, Metadata and Workflows, on the same five repositories.** What gets built: the App with those three permissions, installed on **Only select repositories**. Cost: the same; $0. Risk: a stolen key can push a branch with a new or changed workflow, which runs on its `push` and `pull_request` triggers with that workflow's permissions. Work later: none. Departure: from GitHub's "minimum permissions" and AC-6, since most agent pushes do not need Workflows.
    - **C: Contents and Metadata, on all repositories,** including `russetleaf-onprem-jobs` and repositories created later. What gets built: the App with those two permissions, installed on **All repositories**. Cost: the same; $0. Risk: the key reaches the repository whose jobs run on the on-premises network. Work later: none. Departure: from AC-6, since the agents need no access to `russetleaf-onprem-jobs` or to repositories not yet created.

    **Recommendation: A.** It is the minimum GitHub asks for and AC-6 requires; workflow changes are a small share of agent work, and they stay with the operator's key, which matches GitHub's own choice not to run an agent's workflows unreviewed.

3. **Decision 3 of 6: which branches the App may push, and the rulesets that hold it there.**

    **The problem:** with Contents write, the App can create, update and delete any branch and tag the rulesets leave open, and, because GitHub's merge endpoint needs only Contents write ([ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s 2026-12-27 note) and the `main` rulesets require no approval, merge a pull request whose checks pass. Today's rulesets protect `main` only. The agents' branches have no common prefix (`prep-…`, `spec-…`, step names), so no rule can tell them apart from the operator's.

    **Depends on the step 1.2 spec's decision 1** ([how `main` is protected in `russetleaf-agent-state`](1.2-security-governance.md#pending-decisions-2026-12-28-the-agent-state-repository), pending): under its option A (a direct push to `main`, protected by a ruleset), the App also pushes `main` there, and `agent-branches` in that repository excludes `main`; under its option B (pull requests), the agents push `agent/` branches there too and a pull request carries each update, which defeats the copy's purpose overnight; under its option C (no ruleset), the App could also rewrite or delete `main`'s history there. That decision is answered first.

    **The standard:**

    - NIST SP 800-53 Rev. 5, AC-6, as quoted in decision 1.
    - GitHub, [Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets): **Restrict creations**: "If selected, only users with bypass permissions can create branches or tags whose name matches the pattern you specify."; **Restrict updates**: "If selected, only users with bypass permissions can push to branches or tags whose name matches the pattern you specify."; **Restrict deletions**, likewise for deletion; "When you enable required commit signing on a branch, contributors and bots can only push commits that have been signed and verified to the branch."
    - GitHub, [Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository): "You can use `fnmatch` syntax to include or exclude branches or tags based on a pattern."; "`qa/*` will match all branches beginning with `qa/` and containing a single slash" and "You can include any number of slashes after `qa` with `qa/**/*`", so the rulesets use `agent/**/*`, which also matches `agent/wip/<name>`; a bypass actor set to **For pull requests only** is "now required to open a pull request to make changes to a repository".
    - GitHub, [About rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets): "If the same rule is defined in different ways across the aggregated rulesets," "the most restrictive version of the rule applies."
    - Comparable systems: Copilot's cloud agent pushes only `copilot/` branches (decision 1); Claude Code's cloud proxy "rejects branch deletions and pushes of anything other than a branch, such as a tag. It doesn't limit which branches a push can update. To do that, use branch protection rules or rulesets on GitHub." ([Configure cloud environments](https://code.claude.com/docs/en/cloud-environments.md)).
    - Merges through the endpoint: whether **Restrict updates** with a **For pull requests only** bypass refuses a merge by the App through `PUT /repos/{owner}/{repo}/pulls/{number}/merge`, while letting the bypass actors' merges and auto-merges through, is not documented; checked by the acceptance test. Releases: GitHub creates a release's tag when the tag does not exist, so `tags` stops the App from making a release with a new tag; whether Contents write lets the App edit an existing release is not covered here, and the acceptance test tries it.

    **Options:**

    - **A: an `agent/` prefix, held by four rulesets per repository** (`agent-branches`, `agent-branch-rules`, `main-updates`, `tags`, as in the Approach), and in `russetleaf-agent-state` also `main`. What gets built: the four rulesets in `rulesets.tf` for four repositories and the matching ones for `russetleaf-agent-state` (with the step 1.2 spec's rulesets); the naming standard's branch rule gains the prefix; `AGENTS.md` names it. Cost: about 3–4 hours, plus a test of each rule with a throwaway branch; $0. Risk: a bypass actor missed (an App that creates branches or tags, or a release workflow) is blocked until it is added; the build lists each repository's branch- and tag-making actors first. Work later: a new App that creates branches is added to the bypass lists. Departure: none.
    - **B: no prefix; protect only `main` and the tags** (`main-updates` and `tags`), and let the App push any other branch. What gets built: the two rulesets in `rulesets.tf` for each repository; no naming change. Cost: about 1.5–2 hours; $0. Risk: a stolen key or a mistaken agent can overwrite or delete the operator's own branches and other agents' branches. Work later: none. Departure: from AC-6, since the App can change branches it has no task on.
    - **C: the prefix by convention only,** written in `AGENTS.md`, with no ruleset beyond today's. What gets built: the `AGENTS.md` and naming-standard text only. Cost: about 0.5 hours; $0. Risk: as B, and the App can also merge pull requests and create tags. Work later: none. Departure: from AC-6, as B, and nothing holds the App to the convention.

    **Recommendation: A.** GitHub's own agent is held to one prefix, and Anthropic's documentation says rulesets are the way to limit an agent's branches; A gives the App exactly the branches it needs (AC-6) and closes the merge and tag paths that Contents write opens, at about 2 hours more than B.

4. **Decision 4 of 6: where the key is kept, and how a token reaches Git.**

    **The problem:** the App's private key must be readable, without the operator, by the program that mints tokens overnight. Whatever can read it can mint tokens until the key is deleted. Git's own helpers keep a password, not a key that signs, so a program has to mint a token and hand it to Git.

    **The standard:**

    - NIST SP 800-53 Rev. 5 ([NIST's OSCAL catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)), IA-5 g.: "Protecting authenticator content from unauthorized disclosure and modification;" and IA-5(7): "Ensure that unencrypted static authenticators are not embedded in applications or other forms of static storage."
    - GitHub, [Managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps): "The private key is the single most valuable secret for a GitHub App."; "Consider storing the key in a key vault, such as Azure Key Vault, and making it sign-only."; "Once the private key is uploaded to the key vault, it can never be read from there."; "Alternatively, you can store the key as an environment variable." "This is not as strong as storing the key in a key vault."; "Private keys do not expire and instead need to be manually revoked."; "You can remove a lost or compromised private key by deleting it, but you must regenerate a new key before you can delete the existing key."
    - Git, [`git-credential-store`](https://git-scm.com/docs/git-credential-store): the store helper keeps passwords "unencrypted on disk, protected only by filesystem permissions."; [`gitcredentials`](https://git-scm.com/docs/gitcredentials) lists `git-credential-libsecret` for Linux among "Popular helpers with secure persistent storage", and describes the cache helper as "Cache credentials in memory for a short period of time."
    - OWASP CICD-SEC-6, as quoted in decision 1 ("Prefer using temporary credentials over static credentials.").

    **Options:**

    - **A: the key in the GNOME keyring through `libsecret`, a token minted per push.** What gets built: `libsecret-tools` added to `setup-ubuntu.sh`; the key stored with `secret-tool store`; `rl-agent-push` reads it, mints a token limited to one repository and `contents: write`, hands it to the one `git push`, and revokes it. Cost: within decision 1's 4–6 hours; $0. Risk: the login keyring is encrypted on disk and unlocked for the session, so any process of the operator's user can read the key while the operator is signed in, as it can read the GitHub CLI's token today (R18); a stolen key reaches only what decisions 2 and 3 leave open. Work later: the key's yearly renewal. Departure: none; GitHub's key vault is a "consider", met more closely by C.
    - **B: the key in a file readable only by the operator's user** (`~/.config/russetleaf/agent-push/private-key.pem`, mode 0600), a token minted per push. What gets built: the key file and its folder, and `rl-agent-push` reading the file instead of the keyring; the rest as A. Cost: about 0.5 hours less than A; $0. Risk: the key sits unencrypted on disk, protected only by file permissions and full-disk encryption, which IA-5(7) and Git's own warning about the store helper count against. Work later: as A. Departure: from IA-5(7).
    - **C: the key imported into the workstation's TPM 2.0 as a key that cannot be exported,** used for signing through the `tpm2-pkcs11` module. What gets built: the TPM tools and a PKCS#11 signing path in the program. Cost: about 6–10 hours more than A, and new packages; $0. Risk: the key cannot be read from the workstation, only used while it runs, which is GitHub's key-vault model; more parts to fail overnight. Work later: the same renewal, by importing a new key. Departure: none.

    **Recommendation: A.** It meets IA-5 g. and IA-5(7) (encrypted at rest, never in a file or a command line) and CICD-SEC-6 (a 1-hour token per push, revoked at once), at no extra cost; C meets GitHub's key-vault advice more closely, and is recorded as an improvement to weigh once the design has run for a month, since the key's reach is already held to the agents' branches by decisions 2 and 3.

5. **Decision 5 of 6: how the agents' route sits beside the SSH-only rule, and what the guard hook allows.**

    **The problem:** the workstation rewrites every address starting with `https://github.com/` to SSH, and the guard hook refuses any command that names Git's credential helper, overrides the rewriting or gives Git an HTTPS address for GitHub. The agents' push must get past both without weakening either for anything else. The hook matches command text, so whatever the agent types is what the hook can allow or refuse.

    **The standard:**

    - Git, [`git-config`](https://git-scm.com/docs/git-config), `url.<base>.insteadOf`: "Any URL that starts with this value will be rewritten to start, instead, with <base>." and "When more than one insteadOf strings match a given URL, the longest match is used."; `url.<base>.pushInsteadOf`: "If a remote has an explicit pushurl, Git will ignore this setting for that remote." (read from the installed manual, Git 2.43.0). The workstation's rewrite matches addresses that start with `https://github.com/`; `https://x-access-token@github.com/` does not start with that text, so the rewrite does not touch it, and no other rewrite is needed or added.
    - Git, [`gitcredentials`](https://git-scm.com/docs/gitcredentials): if `credential.helper` "is configured to the empty string, this resets the helper list to empty", so a helper set in a lower-priority file is overridden by the empty helper followed by the ones wanted.
    - GitHub, [Authenticating as a GitHub App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation): "You can also use an installation access token to authenticate for HTTP-based Git access." and "You can then use the installation access token as the HTTP password."
    - NIST SP 800-53 Rev. 5, AC-6, as quoted in decision 1. No industry standard found on admitting one command through a text-matching hook; searched: NIST SP 800-53 (AC-3, AC-6, CM-7), the OWASP Top 10 CI/CD Security Risks and Claude Code's hooks documentation.

    **Options:**

    - **A: one installed command, `rl-agent-push <branch>`,** that builds the push itself (the Approach, item 4). Nothing is added to any Git configuration; the global rewrite does not match the address it uses. The hook needs no exception, since the command names no refused text, and gains three refusals (the keyring item, running the source copy, the file tools on the installed copy). Cost: within decision 1's estimate, plus about 1–2 hours for the hook's rules and tests; $0. Risk: a text-matching hook can be got around by a script that reads the keyring itself, as R18 already records for credential files; the GitHub-side limits of decisions 2 and 3 are the control, the hook a second layer. Work later: none. Departure: from `AGENTS.md`'s SSH-only rule, for this one command, which `AGENTS.md` then names.
    - **B: a second remote, `agent`, in each clone,** with an HTTPS address and a helper set for that address in the clone's own configuration. What gets built: the remote and the helper's configuration in every clone and worktree, a helper program, and a hook rule allowing `git push agent`. Cost: about 1–2 hours, plus a step in each clone; $0. Risk: a persistent helper that any `git push agent` uses, from any process; the hook must allow `git push agent`, and each clone's configuration becomes part of the control. Work later: every new clone or worktree set up again. Departure: as A.
    - **C: the agent types the full command each time,** with `-c` options for the helper and an HTTPS address. What gets built: a helper program that mints the token, and a hook rule that allows that one command form. Cost: about 1 hour; $0. Risk: the hook must allow commands that name the credential helper and an HTTPS GitHub address, the very text it refuses today, and telling the allowed form from a crafted one by text is fragile. Work later: none. Departure: as A, and a weaker hook.

    **Recommendation: A.** It leaves the rewrite and every existing hook rule as they are, puts the credential behind one command the agent cannot change, and keeps the agent from ever handling the token (AC-6); B and C each widen what the hook or the clones' configuration must allow.

6. **Decision 6 of 6: monitoring the App's pushes, and revoking it.**

    **The problem:** a stolen key, or an agent that misuses the command, is seen only if someone looks. On the Team plan, the organization's audit log has no API, so it cannot be checked by a program, and GitHub sends no alert on a push.

    **The standard:**

    - NIST SP 800-53 Rev. 5 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf), page 70), AU-6 a.: "Review and analyze system audit records [Assignment: organization-defined frequency] for indications of [Assignment: organization-defined inappropriate or unusual activity] and the potential impact of the inappropriate or unusual activity;" and IA-5 d.: "Establishing and implementing administrative procedures for initial authenticator distribution, for lost or compromised or damaged authenticators, and for revoking authenticators;"
    - GitHub, [Reviewing the audit log for an organization](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/reviewing-the-audit-log-for-your-organization): "The audit log contains data for the last 180 days." and "Organizations that use GitHub Enterprise Cloud can interact with the audit log using the GraphQL API and REST API."
    - GitHub, [List repository activities](https://docs.github.com/en/rest/repos/repos#list-repository-activities): "Lists a detailed history of changes to a repository, such as pushes, merges, force pushes, and branch changes," "and associates these changes with commits and users."; its `actor` parameter is "The GitHub username to use to filter by the actor who performed the activity." Not documented: the permission the endpoint needs from an App's token (the page names none), and whether `actor` takes an App's bot name (`russetleaf-agent-push[bot]`); both are checked in the build, and if `actor` does not, the check filters the full list itself.
    - GitHub, revocation: [Reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps): "In the top right corner of GitHub, click your profile picture, then click **Your organizations**."; "Next to your organization name, click **Settings**."; "In the side bar, under "Third-party Access," click **GitHub Apps**."; "Next to the GitHub App you want to review or modify, click **Configure**.", then **Suspend**. The confirmation dialog that follows **Suspend** is not documented; the runbook says to read the dialog, which names the App and the organization, and select its button that suspends, and records its label at the first rehearsal; [Suspending a GitHub App installation](https://docs.github.com/en/apps/maintaining-github-apps/suspending-a-github-app-installation): once suspended, "the GitHub App cannot access resources owned by that installation account"; [Revoke an installation access token](https://docs.github.com/en/rest/apps/installations#revoke-an-installation-access-token): "Revokes the installation token you're using to authenticate as an installation and access this endpoint." and "Once an installation token is revoked, the token is invalidated and cannot be used."; [Managing private keys](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps): "You can remove a lost or compromised private key by deleting it, but you must regenerate a new key before you can delete the existing key."

    **Options:**

    - **A: a daily check on the workstation, with a dead man's switch,** plus the runbook. What gets built: `tools/agent_push_audit.py` and `rl-agent-push-audit.timer` (the Approach, item 5): the last day's activity by `russetleaf-agent-push[bot]` in each repository, compared with the local log; anything outside the allowed branches, any deletion or force push, and any push not in the log posted to `#rl-security`; a healthchecks.io ping each run. The runbook `docs/runbooks/revoke-agent-push-credential.md`: suspend the installation, generate a new key and delete the old ones, delete the keyring item, list the App's pushes from the activity view, delete unexpected `agent/` branches, then reinstate. Cost: about 3–4 hours for the check, 1–2 hours for the runbook and its rehearsal; $0 (the Slack app and healthchecks.io are already used). Risk: up to a day between a misuse and its alert; the check runs on the same workstation, so a compromised workstation could stop it, which the missed ping reports. Work later: a rehearsal at each yearly key renewal. Departure: none.
    - **B: an alert on every push,** from a workflow on `push` to `agent/**/*` in each repository that posts to Slack. What gets built: a workflow file in each of the five repositories and a Slack webhook secret in each. Cost: about 2–3 hours, and a Slack secret in each of five repositories; $0. Risk: an alert for every agent push, dozens a night, which hides the unusual one; the alert lives in the repositories the App writes to. Work later: five more secrets to rotate. Departure: none.
    - **C: a weekly look at each repository's activity view by the operator,** plus the runbook. What gets built: the runbook, and an item in the weekly review. Cost: about 1–2 hours for the runbook, then about 10 minutes a week; $0. Risk: up to a week between a misuse and its discovery, and it depends on the review being done. Work later: the weekly review's item. Departure: none.

    **Recommendation: A.** AU-6 a. asks for review at a set frequency for defined unusual activity, which a daily, automatic comparison gives without the noise of B, and IA-5 d. asks for a written revocation procedure, which the runbook is; the dead man's switch covers the check's own failure.

## Decisions raised by the build (2026-12-29)

The build ([pull request #486](https://github.com/russetleaf/russetleaf-docs/pull/486)) raised this decision. The operator answered it on 2026-12-29 (A).

**Decision 9: how the token reaches Git (C D9).**

**The problem:** `rl-agent-push` hands the installation token to one `git push`. The Approach, item 4.3, has the token reach Git through a credential helper given only on the one push command: an empty helper first, which resets the list, then a helper that prints the token from the program's own environment. The build in #486 uses `GIT_ASKPASS` instead: the same installed file answers Git's password prompt with the token from an inherited environment variable.

The reason is the guard hook. Its Write and Edit content check refuses any file that is not Markdown and names Git's credential-helper setting (`credential.helper`), so an agent cannot write the spec's form into `tools/agent_push.py` or its tests. The difference is a departure from the approved spec, and changing the hook is a change to a security control, so the choice is the operator's.

**The standard:**

- Git, [`gitcredentials`](https://git-scm.com/docs/gitcredentials), "Requesting credentials":
    - "Without any credential helpers defined, Git will try the following strategies to ask the user for usernames and passwords:" and "If the `GIT_ASKPASS` environment variable is set, the program specified by the variable is invoked. A suitable prompt is provided to the program on the command line, and the user's input is read from its standard output."
    - On helpers: "If `credential.helper` is configured to the empty string, this resets the helper list to empty (so you may override a helper set by a lower-priority config file by configuring the empty-string helper, followed by whatever set of helpers you would like)." and "If there are multiple instances of the `credential.helper` configuration variable, each helper will be tried in turn, and may provide a username, password, or nothing."
- GitHub, [Authenticating as a GitHub App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation): "You can then use the installation access token as the HTTP password."
- OWASP, [CICD-SEC-6: Insufficient Credential Hygiene](https://owasp.github.io/www-project-top-10-ci-cd-security-risks/CICD-SEC-06-Insufficient-Credential-Hygiene): "Prefer using temporary credentials over static credentials."; "Use built-in vendor options or 3rd party tools to prevent secrets from being printed to console outputs of future builds."; and "Ensure each set of credentials follows the principle of least privilege".
- No industry standard was found on choosing between Git's `GIT_ASKPASS` program and a credential helper for handing over a short-lived token. Sources searched: NIST SP 800-53 Rev. 5 (IA-5), the OWASP Top 10 CI/CD Security Risks (CICD-SEC-6) and Git's `gitcredentials` page.

**Security comparison:**

- **The same in both options.** The token is never on a command line, in a file or in any output. It lives only in the environment of `git` and the programs Git starts. It is limited to one repository and Contents write, and it is revoked after the push.
- **A (`GIT_ASKPASS`).** Git uses `GIT_ASKPASS` only "without any credential helpers defined". If a helper were defined, Git would give the token to that helper to store once the push succeeded. A relies on there being none, which three things ensure:
    - an empty temporary `HOME`, so no global configuration is read;
    - `GIT_CONFIG_NOSYSTEM=1`;
    - the allowlist, which refuses any `credential` setting in the clone's own configuration.

    Nothing names a helper, so the hook needs no change.
- **B (the spec's helper).** The empty helper resets the list whatever any configuration says, so Git asks and tells only the command's own helper. This holds even if a helper were configured, which makes B independent of the allowlist for this one risk. The helper setting and its path are on Git's command line (`-c`), which shows in the process list but holds no secret.

**Options:**

- **A: keep `GIT_ASKPASS` as built.**
    - What gets built: nothing more. The Approach, item 4.3, is changed to describe `GIT_ASKPASS` and the three things that keep any helper away.
    - Cost: about 0.5 hours; $0.
    - Risk: a helper reaching the push depends on the allowlist and the empty `HOME` both failing. Each is tested.
    - Work later: none.
    - Departure: from the spec's text as approved, which this decision changes.
- **B: the spec's credential helper.** The operator writes the helper code in `tools/agent_push.py` and its tests (about 20 lines), or grants a content-check exception that lets those two files name the helper setting.
    - What gets built: the helper mode in the command, its tests, and either the operator's commit or the hook exception.
    - Cost: 1 to 2 hours of the operator's time, or about 1 hour for the exception and its tests; $0.
    - Risk: with the exception, two files may name text that the hook otherwise refuses everywhere outside documents, which weakens a control.
    - Work later: an exception is kept in step with any move of those files.
    - Departure: none from the spec. With the exception, the hook's design changes.

**Recommendation: A.** Both options keep the token temporary, out of any output and limited in scope, as CICD-SEC-6 asks, and both keep it off the command line and out of files. B's one added protection, independence from the allowlist, covers a case that the empty `HOME`, `GIT_CONFIG_NOSYSTEM=1` and the allowlist already close, and each of those is tested. B would cost either a hook exception or the operator's own code. A keeps the hook as it is and changes only the spec's wording.

**Answer (the operator, 2026-12-29): A,** keep `GIT_ASKPASS` as built. The Approach, item 4.3, is changed to describe it and the three measures that keep any credential helper away.

## Governance updates, in the build's pull request

As `AGENTS.md` asks for a change that adds a control, a trust boundary, a use of cryptography and a supplier's App:

- **Threat model** ([threat model](../../security/threat-model.md)): B7 ("The workstation to everything") gains the agents' push credential among what crosses it; new threat rows: the App's key read from the keyring by malware or an agent (mitigation: decisions 2 and 3, the 1-hour token, the daily check; residual: pushes to `agent/` branches until the key is deleted); the App merging a pull request, or making a tag or a release with a new tag, with Contents write (mitigation: `main-updates` and `tags`; editing an existing release is recorded from the acceptance test); a workflow run from a pushed agent branch (mitigation: no Workflows permission; a build check that no workflow run on `push` to `agent/**/*` reads a secret or an AWS role).
- **Statement of applicability** ([controls matrix](../../security/controls-matrix.md)): 5.17 Authentication information (the App's key in the keyring, its yearly renewal); 5.18 Access rights (the App's permissions and repositories); 8.4 Access to source code (the four rulesets); 8.5 Secure authentication (the one exception to SSH with the security keys, `rl-agent-push`); 8.16 Monitoring activities (the daily check and its dead man's switch).
- **Cryptography inventory** ([cryptography inventory](../../security/cryptography.md)): a row for the App's private key and the JWT it signs (RSA, the key size and the JWT's algorithm recorded from GitHub's documentation at the build; kind: signature), and the installation token sent over TLS to GitHub.
- **Supplier register** ([supplier register](../../security/suppliers.md)): the GitHub row names the App `russetleaf-agent-push` and what it can push; no new supplier.
- **Risk register** ([risk register](../../security/risk-register.md)): a new risk, at the next free ID when the pull request merges: "The agents' push key is stolen or misused" (likelihood 2, impact 2, Reduce); R18's treatment names the App as the agents' route and the rewrite and hook as unchanged.
- **Improvements list** ([Phase 1 improvements](../../phase-1-russetleaf-dev/improvements.md)), at the next free IDs: **Improvement** "The App's key in the TPM" (decision 4 C; trigger: a month of use, or a finding of the daily check); **Improvement** "Pull requests by the App instead of the GitHub CLI's token" (a **Pull requests** permission and `rl-agent-pr`, which would let R18's token lose the `repo` scope; trigger: R18's monthly review).
- **Runbook index** ([runbook index](../../runbooks.md)): under **Security incidents**, `docs/runbooks/revoke-agent-push-credential.md`, "The agents' push key may be stolen or an agent pushed where it should not: suspend the App, replace its key, check its pushes", status **Planned**, then **Written** with its first rehearsal's date.
- **Naming standard** ([naming standard](../../standards/naming.md)), rules proposed for the operator's approval with the decisions:
    - **Branches,** added to the branch rule: the branches of background agents add `agent/` in front of the name the rule gives (`agent/prep-6.1-kyverno-policies`), and `agent/wip/<name>` for work that cannot take a fast-forward; the prefix is not counted in the 50 characters.
    - **The workstation,** two new rules: commands installed for the project are `rl-<purpose>` in `~/.local/bin`, installed by `setup-ubuntu.sh` from the repository (`rl-agent-push`); keyring items (the GNOME keyring, through `secret-tool`) are labelled as the Bitwarden item would be named (`GitHub russetleaf-agent-push - app private key`), with the attributes `service` (the App or tool) and `kind` (what the item holds).
- **`AGENTS.md`:** the SSH rule's exception (the Approach, item 6), and the `wip/` branch named `agent/wip/<name>`.
- **Decision log:** a row for each answer; an ADR (`1068-agent-push-credential.md`, the next free number at the time) if the operator considers the design significant enough, as the documentation standard suggests for a hard-to-reverse choice.
- **Setup guide:** `docs/phase-1-russetleaf-dev/setup/agent-push-credential.md`: creating and installing the App, making its key and storing it in the keyring (with the check of the item: found by its attributes, and working, by one `rl-agent-push --check` that mints and revokes a token), and the checks below; linked from the `nav` in `mkdocs.yml`.

## Tasks

Once the decisions are answered:

- [ ] List each repository's actors that create branches or tags or merge (Renovate, `russetleaf-bot`, release workflows, auto-merge) and the workflows that run on `push` to any branch, from the repositories; record them in this spec.
- [ ] The verifier checks every quote above and the App's creation and installation click paths, `secret-tool`'s commands and the rulesets' fields in the `github` provider.
- [ ] `tools/agent_push.py` and `tools/agent_push_audit.py`, with tests (no network: GitHub's API stubbed); `setup-ubuntu.sh` installs `libsecret-tools`, the two commands and the timer, with its bats test updated.
- [ ] The guard hook's three new refusals, with tests.
- [ ] `rulesets.tf` in `russetleaf-infra`: the four rulesets per repository and those of `russetleaf-agent-state`; plan reviewed through CI's `plan-github`.
- [ ] The setup guide, the runbook, the governance updates and `AGENTS.md`, in one pull request in this repository.
- [ ] Hand-off: the operator creates the App, stores the key, and applies `envs/github`.

## Acceptance criteria

- [ ] `rl-agent-push agent/pm-push-test` from a clone of each repository in scope, with the SSH connection closed, pushes the branch; the branch shows the App as its pusher in the repository's activity view, and its commit shows **Verified** on GitHub.
- [ ] `rl-agent-push agent/wip/pm-push-test` (a branch with two slashes) pushes too, which shows that `agent/**/*` matches it.
- [ ] At 03:00 New York time, `ssh-add -l` run by an agent lists the signing key's fingerprint.
- [ ] With a token minted by the App, a push to `main`, to a branch without the prefix and of a tag are each refused by a ruleset, and merging a pull request whose checks pass through `PUT /repos/{owner}/{repo}/pulls/{number}/merge` is refused, while the operator's merge and an auto-merge by Renovate still work; creating a release with a new tag is refused, and an attempt to edit an existing release's notes in a test repository's release is recorded (allowed or refused) in this spec, with a threat-model row if allowed.
- [ ] A push from the App of a commit that changes `.github/workflows/` is refused.
- [ ] The guard hook refuses `secret-tool` naming the item, running `tools/agent_push.py`, and the file tools on `~/.local/bin/rl-agent-push`; every refusal it made before still holds (the hook's tests).
- [ ] After a test push, the next run of the daily check posts nothing; after a push from a branch made outside the log, it posts to `#rl-security`; with the timer stopped for a day, healthchecks.io alerts.
- [ ] The revocation runbook, rehearsed once: after **Suspend**, `rl-agent-push --check` fails; after reinstatement, it succeeds.

## Risks and rollback

- **The key is read by something else on the workstation:** the daily check or the runbook's activity listing shows pushes not in the local log; revoke with the runbook.
- **A bypass actor is missed:** an App or workflow that makes branches or tags is refused after the rulesets apply; add it to the bypass list in `rulesets.tf`, or revert the ruleset's commit.
- **The keyring is locked overnight:** pushes fail and stay local, as today; the agent records the failure in the resume file. Whether the login keyring stays unlocked while the screen is locked is checked on the workstation during the build, before it is written in the setup guide.
- **Rollback:** suspend or uninstall the App and remove the agent rulesets' commit in `rulesets.tf`; agents push over SSH again, as before this design. The `main-updates` and `tags` rulesets may stay, since they only narrow who can update `main` and the tags.
- **Scripts:** the installer's changes follow the [bash script standard](../../standards/bash.md); the two programs are Python, under `tools/`, with tests.

## Outcome

Filled in when the work is done.
