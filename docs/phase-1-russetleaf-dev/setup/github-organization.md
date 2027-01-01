# Setup guide: the GitHub organization

The step-by-step procedure for the project's **GitHub organization**, `russetleaf`, which holds every RussetLeaf repo (Phase 1 [step 1.1](../plan.md#step-11-create-the-repos)): creating it, requiring security-key-grade two-factor authentication, verifying russetleaf.dev for the organization and for GitHub Pages, and publishing the docs site from `russetleaf-docs` at `docs.russetleaf.dev`, turning on GitHub's secret scanning for each public repo, protecting `main` in each repo with a ruleset, limiting the actions workflows can use, the public Projects board that tracks the plan, and the visibility and repository link of the mirrored images' packages (Part 17, step 6.1). The reasoning is in [ADR 1060](../adr/1060-github-organization-and-gitlab-group.md). The workflow token, allowed Actions and rulesets are code in `russetleaf-infra/envs/github/` from step 2.4; the organization's own settings, base permissions among them, are set by hand (Part 14), and the organization's plan is GitHub Team (Part 15) until improvement I1-32 puts them in OpenTofu.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** with both YubiKeys registered and the preferred two-factor method set to security keys ([account sign-in setup guide](account-sign-in.md#part-2-github-and-gitlab)). An organization that requires two-factor authentication can only be created and owned by an account that already uses it.
- **The Workspace address** `<name>@russetleaf.dev` ([Google Workspace setup guide](google-workspace.md)), for the organization's contact email.
- **The Cloudflare dashboard,** signed in, for the TXT and CNAME records of russetleaf.dev ([account sign-in setup guide](account-sign-in.md#part-3-cloudflare-and-the-domain-registration)).

To add a record in Cloudflare: **Account home → russetleaf.dev → DNS → Records → Add record**, choose the **Type**, enter the **Name** without the trailing `.russetleaf.dev` (Cloudflare appends the domain), keep **TTL** on Auto, and **Save**.

## A by-hand `gh` job in `rl-operator`

The operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 11, answered D): the steps GitHub offers a page for are made in the browser, and the few that need the GitHub CLI (Part 10, step 3, and Part 16, step 4) run as a by-hand job in the workstation account `rl-operator` ([agent merge gate setup guide](agent-merge-gate.md), Part 5), out of agents' reach, signed in at the start of the job and signed out at the end, nothing stored. A value that must not be shown, such as an ARN read from OpenTofu, is piped from the operator's own terminal into `gh` run as `rl-operator` with `sudo -iu rl-operator`: "If a command is specified, it is passed to the shell as a simple command using the -c option" ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/)). sudo(8) does not say in so many words that the command receives `sudo`'s standard input; the closest support is its description of `-C`: "By default, sudo will close all open file descriptors other than standard input, standard output, and standard error when executing a command." ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/)), so standard input is kept open for the command. [sudoers(5)](https://www.sudo.ws/docs/man/sudoers.man/) supports it too, under `log_input`: "If the standard input is not connected to the user's terminal, due to I/O redirection or because the command is part of a pipeline, that input is also logged." `sudo` passes it to the command in practice, and the part's own checks show that each value arrived. The job uses two terminals: the **`rl-operator` terminal**, opened in step 1, and the operator's own terminal, where the part's other blocks run.

> [!IMPORTANT]
> **Pending the operator:** piping a value that must not be shown through `sudo -iu rl-operator` (Part 16, step 4) is decision 25, how a clone of `russetleaf-docs` reaches `rl-operator` (Part 10, step 3) is decision 26, and how the blocks run in the `rl-operator` terminal (steps 1 to 7 here, and the same blocks in each job) are logged and checked is decision 27, of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#pending-decisions-2026-12-31-the-by-hand-gh-jobs)'s pending decisions of 2026-12-31. The steps are written with each decision's recommended option; under decision 27's, the blocks in the `rl-operator` terminal are not logged, since the agent cannot read `rl-operator`'s home, and the operator checks each block's output against its **Expected** on the screen and replies `next`, or writes out the line that differs. Until each is answered, the steps it covers are not handed over.

1. **Open the `rl-operator` terminal:** open a new terminal window. `sudo` asks for a touch of a YubiKey, with the line `Please touch the device.`, then for the workstation login password, with the prompt `[sudo] password for <user>:` (the operator's own user name), the password from the Bitwarden item `rl-onprem-ws01 - login` ([workstation YubiKey setup guide](workstation-yubikey.md), Part 2):

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** the prompt changes to `rl-operator@` and the workstation's host name.

2. **Check the terminal** (read-only), in the `rl-operator` terminal:

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check: the manual does not give this text). If `gh` reports a sign-in, an earlier job was not signed out: carry out steps 6 and 7 first.

3. **Sign `gh` in as the operator,** in the `rl-operator` terminal, with the scopes the part's own step names. The manual does not document the scopes the web flow asks for: its line "The minimum required scopes for the token are: `repo`, `read:org`, and `gist`." is about a token passed with `--with-token` ([`gh auth login`](https://cli.github.com/manual/gh_auth_login)). `gh`'s source asks the web flow for the same three, plus any given with `--scopes` ("Additional authentication scopes to request"): `minimumScopes := []string{"repo", "read:org", "gist"}` and `scopes := append(minimumScopes, additionalScopes...)` ([`internal/authflow/flow.go`](https://raw.githubusercontent.com/cli/cli/trunk/internal/authflow/flow.go)). For Part 16, run this block, with no `--scopes`:

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
    ```

    For Part 10, step 3, run this block instead, which adds the `project` scope:

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web --scopes project
    ```

    `gh` prints a one-time code (eight characters with a hyphen in the middle) and asks to press Enter to open the browser; press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, open `https://github.com/login/device`. If GitHub asks to sign in first, sign in as the operator's personal GitHub account: the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). Type the code from the terminal (type it rather than copy it, so the clipboard is not used), and authorize **GitHub CLI** (GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) names no buttons; check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** the terminal prints `✓ Authentication complete.` and `✓ Logged in as` the operator's login (on screen; not in the manual). A terminal opened with `sudo -iu` has no unlocked login keyring, so `gh` may also print a warning that it stored the token in plain text: "If a credential store is not found or there is an issue using it gh will fallback to writing the token to a plain text file." ([`gh auth login`](https://cli.github.com/manual/gh_auth_login)). That is expected here: the file is in `rl-operator`'s home folder, out of agents' reach, and step 6 revokes the token.

4. **Check the sign-in,** in the `rl-operator` terminal; the token is never shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `Logged in to github.com account`, the operator's login and where the token is kept, with the scopes asked for (`project` among them for Part 10, step 3). The place is normally `(/home/rl-operator/.config/gh/hosts.yml)`; if it shows `(keyring)` instead, `gh` found a credential store, and step 7's check of `hosts.yml` then shows `no token` whether or not the sign-out worked, so step 7's first line, `You are not logged into any GitHub hosts`, is the check that decides. `gh auth status` prints the `Token scopes` line only for a token that starts `ghp_` or `gho_`; if it is absent, the job's own first `gh` call is the check that the scopes were granted. Then `login:` and the operator's own login, and `id:` and the operator's numeric account ID, the same as the `operator_github_id` of `envs/github/actions.tf` that [Part 4, **Apply the variable**, step 1 of the agent merge gate setup guide](agent-merge-gate.md#apply-the-variable) reads. If another login or ID is shown, `gh` is signed in as the wrong account: sign out (step 6) and stop.

5. **Run the job:** the part's own steps, written out there. **Expected:** for Part 16, step 4, its sub-step 7 lists the six `AWS_ROLE_AUDIT_` secrets, each updated within the last few minutes; for Part 10, step 3, its sub-step 8 ends without an error, and `https://github.com/orgs/russetleaf/projects/<number>` lists one issue per plan step, with the fields **Estimate**, **Actual hours**, **Start date** and **Target date**. Anything else: do not go on to the next part, but still carry out steps 6 and 7, so the token does not outlast the job.

6. **Sign out,** in the `rl-operator` terminal; this revokes the token on GitHub. The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` (each host's accounts, with their `login` and `active` fields, [`gh auth status`](https://cli.github.com/manual/gh_auth_status)), not from a call to the API:

    ```bash
    gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login (on screen; not in the manual), possibly after a line `✓ Revoked GitHub CLI OAuth token for <login> (github.com)`. `gh` revokes only a token that starts `gho_`: for any other token it removes the local copy, warns with one of the lines "GitHub App token was not revoked.", "Personal access token was not revoked." or "Authentication token was not revoked.", and still exits 0 ([`gh auth logout` source](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/auth/logout/logout.go)). Any line that ends "was not revoked." means the token is still live on GitHub: stop, and before going on, deal with it by the line shown, in the browser signed in on `https://github.com` as the operator's personal GitHub account:

    - **"Personal access token was not revoked."** (`gh` then prints `  Revoke it at https://github.com/settings/tokens`): delete the token, as GitHub's [page on managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) sets out ("click your profile picture, then click **Settings**", "In the left sidebar, click **Developer settings**", "under **Personal access tokens**, click either **Fine-grained tokens** or **Tokens (classic)**", "To the right of the personal access token you want to delete, click **Delete**."): click the profile picture, then **Settings**; in the left sidebar, **Developer settings**; under **Personal access tokens**, **Tokens (classic)** (`https://github.com/settings/tokens`) or **Fine-grained tokens** (`https://github.com/settings/personal-access-tokens`), looking in both when unsure which kind the token was; to the right of the token used for this job, click **Delete**. The confirmation dialog is **Not documented**: its final button is the one that names deleting the token, not the one that cancels (check on the screen). **Expected:** the token is listed on neither page.
    - **"GitHub App token was not revoked."** (`gh` then prints "Revoke it through the app that issued it."): a user token, which starts `ghu_`, ends when the app's authorization is revoked, as GitHub's [page on reviewing and revoking authorization of GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-revoking-authorization-of-github-apps) sets out ("click your profile picture, then click **Settings**", "In the "Integrations" section of the sidebar, click **Applications**", "Click the **Authorized GitHub Apps** tab", "click **Revoke**"): click the profile picture, then **Settings**; in the "Integrations" section of the sidebar, **Applications** (`https://github.com/settings/applications`); the **Authorized GitHub Apps** tab; next to the app the sign-in went through, click **Revoke**. A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking the app's access, not the one that cancels (check on the screen). **Expected:** the app is no longer listed on the tab. An installation token, which starts `ghs_`, is not revoked from that page: if no app the sign-in went through is listed there, change nothing, stop and reply `check` in the session.
    - **"Authentication token was not revoked."**: change nothing, stop and reply `check` in the session.

    If the command exits with an error instead, the token was not revoked and is still stored ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)): check the network and run the block again; do not use `--no-revoke`, and do not type `exit` until this step succeeds.

7. **Check that nothing is stored,** in the `rl-operator` terminal; no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check), and `hosts.yml: no token`. If a token is left, run step 6 again. Then type `exit`. **Expected:** the prompt returns to the operator's own account; close the window.

## Part 1: Create the organization

1. In the upper-right corner of any GitHub page, select the profile picture, then **Settings**.
2. In the **Access** section of the sidebar, select **Organizations**, then **New organization** next to the "Organizations" header.
3. Choose the **Free** plan, and fill in the form:
    - **Organization name:** `russetleaf`
    - **Contact email:** `<name>@russetleaf.dev`
    - **This organization belongs to:** the operator's personal account
4. Skip inviting members.
5. Leave the organization profile's **website** empty until russetleaf.dev is live: the "Verified" badge (Part 3) appears only when the profile's website and email are on verified domains, and `docs.russetleaf.dev` would be a second domain to verify. Set it to `https://russetleaf.dev` once the site is published (step 9.2).

## Part 2: Require two-factor authentication

1. Open `https://github.com/organizations/russetleaf/settings/profile`, the organization's settings (Profile picture → **Organizations** → **russetleaf** → **Settings**, under the organization name; on a narrow window, the **Settings** tab is under the **⋯** menu).
2. In the **Security** section of the sidebar, select **Authentication security**.
3. Under **Two-factor authentication**, select "Require two-factor authentication for everyone in your organization" and "Only allow secure two-factor methods", then **Save**. GitHub's next two steps, word for word: "If prompted, read the information about members and outside collaborators who will be removed from the organization." "To confirm the change, click **Confirm**."

    GitHub's documentation names no password, passkey or security-key prompt for this step. Any such prompt is an on-screen check, not a documented step: the order seen when the step is carried out is recorded here, and if the browser asks for a security key after **Confirm**, a touch of either YubiKey answers it, with no password or PIN.

    **Expected:** the **Authentication security** page shows "Require two-factor authentication for everyone in your organization" selected after the reload, and no member or outside collaborator is removed, since the operator, the only member, already uses two-factor authentication.

Secure methods are passkeys, security keys, authenticator apps and the GitHub mobile app; SMS is not. As the only owner, the operator cannot turn off two-factor authentication on the personal account while the organization requires it.

## Part 3: Verify russetleaf.dev for the organization

This gives the organization's profile its **Verified** badge.

1. In the organization's **Settings**, **Security** section of the sidebar, select **Verified and approved domains**.
2. Select **Add a domain**, enter `russetleaf.dev`, and select **Add domain**.
3. Under **Add a DNS TXT record**, GitHub shows the record: the name is `_gh-russetleaf-o` (on russetleaf.dev) and the value is a one-time code. Add it in Cloudflare as type **TXT**, name `_gh-russetleaf-o`, with the value as the content.
4. Back on GitHub, select **Verify**. If it fails, wait a few minutes (GitHub allows up to 72 hours); to return later, select **⋯** next to the domain, then **Continue verifying**, then **Verify**.
5. Keep the TXT record: step 2.3 imports it into OpenTofu with the rest of russetleaf.dev's DNS.

## Part 4: Verify russetleaf.dev for the published sites

A separate verification, in the organization's Pages settings, so that only the organization's repos can publish a Pages site on russetleaf.dev and its immediate subdomains, including `docs.russetleaf.dev`. Without it, a Pages site that is disabled while its DNS record still points at GitHub can be taken over by another GitHub account.

1. In the organization's **Settings**, **Code, planning, and automation** section of the sidebar, select **Pages**.
2. Select **Add a domain**, enter `russetleaf.dev`, and select **Add domain**.
3. Add the TXT record GitHub shows in Cloudflare: type **TXT**, name `_github-pages-challenge-russetleaf`, with the value as the content.
4. Back on GitHub, select **Verify** (or **⋯ → Continue verifying → Verify** later; GitHub allows up to 24 hours).
5. Keep the TXT record for as long as the domain is used: GitHub rechecks it, and removing it removes the protection.

A domain already verified for Pages by another account cannot be verified here until that account deletes its verification (its profile **Settings → Pages**, **⋯** next to the domain, **Delete**).

## Part 5: The docs site

1. **The repo:** create `russetleaf-docs` in the organization (profile picture → **Organizations** → **russetleaf** → **Repositories** → **New repository**), public, as [ADR 1038](../adr/1038-documentation-repo-and-site.md) describes. Its `docs` workflow builds the site with Zensical and deploys it to GitHub Pages.
2. **Pages source:** in the repo's **Settings**, **Code, planning, and automation** section, **Pages**: under **Build and deployment**, set **Source** to **GitHub Actions**.
3. **Custom domain,** before the DNS record, so that no one else can claim the name in between: on the same page, under **Custom domain**, enter `docs.russetleaf.dev` and **Save**. With the GitHub Actions source, no `CNAME` file is needed in the repo.
4. **The DNS record** in Cloudflare: type **CNAME**, name `docs`, target `russetleaf.github.io` (the organization's Pages host, without the repo name), and **Proxy status** set to **DNS only**, so GitHub can issue the site's certificate.
5. **HTTPS:** once the DNS check on the Pages settings page passes, select **Enforce HTTPS**. GitHub can take up to 24 hours to issue the certificate before the option is available.

## Part 6: Notifications to the Workspace address

The organization's **contact email** (Part 1) is where GitHub writes to the organization's owners about billing and the account. Notifications about the organization's repos (pull requests, failed workflows, security alerts) are sent by the personal account's own settings, so they are routed to the Workspace address here, while notifications about any personal repos stay with the personal email.

1. **Add the Workspace address to the personal account:** profile picture → **Settings** → in the **Access** section of the sidebar, **Emails**. Under **Add email address**, enter `<name>@russetleaf.dev` and select **Add**, then open the verification email in the Workspace mailbox and confirm. Keep the personal address as the **Primary email address**.
2. **Route the organization's notifications to it:** profile picture → **Settings** → in the left sidebar, **Notifications**.
    1. **Default notifications email** has a list of the account's verified addresses: leave it on the personal address. It applies to every notification the account receives, including those about personal repos.
    2. Next to it, select **Custom routing**, then **Add new route**: **Pick organization** `russetleaf`, choose `<name>@russetleaf.dev`, and **Save**. Only the organization's notifications then go to the Workspace address.

GitHub's setting that restricts an organization's notifications to its verified domains needs GitHub Enterprise Cloud, so it is not used.

## Part 7: Secret scanning on each public repo

GitHub's **Secret Protection** scans a repo's history for credentials it recognizes and raises an alert; **push protection** rejects a push that contains one. Both are turned on for `russetleaf-docs`, and for each code repo once it is public, after its clean `gitleaks` scan of the full history ([step 1.1](../plan.md#step-11-create-the-repos)). Neither was charged for on the organization's free plan for a public repo, as of 2026-11-29. From step 2.4 the setting is code in `russetleaf-infra/envs/github/`.

1. Open the repo on GitHub and select **Settings**.
2. In the **Security and quality** section of the sidebar, select **Advanced Security**.
3. To the right of **Secret Protection**, select **Enable**, then **Enable Secret Protection**.
4. In the **Secret Protection** section, to the right of **Push protection**, select **Enable**.
5. In a repo that runs GitHub's dependency review action (`russetleaf-wordpress`), next to **Dependency Graph**, select **Enable**. The action reads the repo's dependency graph and fails without it ("Dependency review is not supported on this repository"); making the repo public does not turn the graph on. The other repos do not use the graph, so it stays off there.

## Part 8: Protect `main` in each repo

Every change reaches `main` through a pull request whose checks pass; nobody, the organization's owner included, can push to `main` directly, force-push to it or delete it. A pull request needs no approval, since the project has one operator, and is squash-merged on GitHub, which signs the merge commit, so every commit on `main` shows **Verified**. Each push to `main` is a merge, so the `gitlab-sync` workflow copies only checked commits to GitLab ([GitLab group setup guide](gitlab-group.md)). Rulesets were free for public repos on the organization's free plan, as of 2026-11-29. From step 2.4 the rulesets are code in `russetleaf-infra/envs/github/`; the merge settings (step 1 below) are not, since `envs/github` has no `github_repository` resource, and stay set by hand on the repo's settings page.

Each repo gets one ruleset, named `main`, written as a JSON file on the workstation and imported on the repo's settings page in the browser; GitHub shows it under the repo's **Settings → Rulesets → Rulesets** (under "Code, planning, and automation" in the sidebar). The operator keeps no `gh` sign-in for routine work, so every step of this guide that GitHub offers a page for is made in the browser, signed in on `https://github.com` as the operator's personal GitHub account, and the few jobs that need the GitHub CLI run in the workstation account `rl-operator`, signed in only for the job ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D; [A by-hand `gh` job in `rl-operator`](#a-by-hand-gh-job-in-rl-operator)). If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN).

**The merge gate (not yet applied).** Under the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#decisions) (decision brief 259, answered D on 2026-12-30, and its decisions 2 to 13, all answered the same day), coding agents merge as a GitHub App, and a production change needs the operator's approving review of its head commit. This part changes in `rulesets.tf`, never in the settings page, drafted in [`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202) and applied in a maintenance window as a high-risk change ([ADR 1063](../adr/1063-change-management.md), whose Updates of 2026-12-30 record it). The gate's boundary is on GitHub's side: the `agent-branches` ruleset, which holds the App to `agent/` branches, and the required check `merge-gate`, whose source the App cannot write. The local wrapper `rl-agent-gh`, the guard hook and the wrapper's module checks run in the operator's own account, as the agents do, so they are defense in depth, not a boundary.

- **The required check `merge-gate`,** from a workflow of that name in each repo, is required by a ruleset of its own, also named `merge-gate`, never by the `main` ruleset, with `integration_id` `15368` (GitHub Actions), so no other App or token can satisfy it; GitHub applies the most restrictive version of a rule across rulesets, so it adds to the `main` ruleset's required checks, and the `main` ruleset keeps no bypass actors.
- **The operator's own production pull requests** pass `merge-gate` through the check itself, as pull requests the operator opened from a branch outside `agent/`, and the `merge-gate` ruleset has no bypass actor (decision 8, answered A).
- **The approver:** the operator's numeric user ID in the organization Actions variable `MERGE_GATE_APPROVER` (decision 7, answered A). #202 creates it as an organization variable, which needs the organization permission **Variables** on the OpenTofu Apps of [Part 13](#part-13-the-opentofu-apps-step-24): read-only on `russetleaf-opentofu-read` and read and write on `russetleaf-opentofu` (decision 13, answered A on 2026-12-30), added to the existing Apps by the agent merge gate setup guide ([pull request #928](https://github.com/russetleaf/russetleaf-docs/pull/928)) before #202 is applied.
- **Apply order:** the `merge-gate` ruleset is applied only after the operator's own account is signed out of `gh` (decision 2, answered A, and decision 11, answered D: approvals and merges in the browser, and the rare by-hand `gh` jobs in a second workstation account, `rl-operator`, named by decision 17, answered A) and the `agent-branches` ruleset is in force, and the check runs with `--operator-prs pass`; with no bypass, applying it first would block every production pull request the operator opens.
- **The agents' App on `main-updates` (decision 5, answered A on 2026-12-30):** `exempt`, beside the operator and `russetleaf-renovate`, in the four public repositories only, so it merges a pull request there once every required check passes, `merge-gate` included.
- **`russetleaf-llm-summarizer` (decision 9, answered A on 2026-12-30):** the rulesets `main` and `merge-gate` both, without the App's exemption on `main-updates`, and the App installed on it with the agent push credential's four rulesets.

A pull request still needs no approval in the `main` ruleset itself (`required_approving_review_count: 0`), since GitHub does not let an author approve their own pull request; the approval the gate needs is read by `merge-gate`.

1. **Allow squash merges only, and delete a pull request's branch once it is merged,** in the browser, for each repo in turn: `russetleaf-docs`, then `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress` ([configuring commit squashing](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-squashing-for-pull-requests), [configuring commit merging](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-merging-for-pull-requests), [configuring commit rebasing](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-rebasing-for-pull-requests), [managing the automatic deletion of branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-the-automatic-deletion-of-branches)):

    1. Open `https://github.com/russetleaf/<repo>/settings`, the repo's **Settings**, which opens on the **General** page. **Expected:** the **General** settings page.
    2. Scroll down to the **Pull Requests** section. First select **Allow squash merging**, so a merge method stays allowed while the others are cleared, then clear **Allow merge commits** and **Allow rebase merging**, and select **Automatically delete head branches**. GitHub's pages name no **Save** button for these boxes; that each box is saved when it changes is an on-screen check, which the reload shows (if the page shows a **Save** button under the section, click it). **Expected:** after a reload of the page, **Allow squash merging** and **Automatically delete head branches** are selected, and **Allow merge commits** and **Allow rebase merging** are cleared.

2. List the repo's required checks, the jobs of its `ci` workflow (and, in `russetleaf-docs`, its `bash` and `docs` workflows) as GitHub names them. Every required check must run on every pull request, so none of these workflows has a `paths` filter:

    | Repo | Required checks |
    |---|---|
    | `russetleaf-docs` | `build`, `checks / bash`, `checks / docs`, `python-tools`, `security / checkov`, `security / gitleaks`, `security / zizmor` |
    | `russetleaf-gitops` | `bash / bash`, `docs / docs`, `security / checkov`, `security / gitleaks`, `security / zizmor`; from step 3.1, also `manifests` |
    | `russetleaf-infra` | `bash / bash`, `docs / docs`, `security / checkov`, `security / gitleaks`, `security / zizmor`; from step 2.4, also `plan-github` and `static` |
    | `russetleaf-wordpress` | `bash / bash`, `dependency-review`, `docs / docs`, `security / checkov`, `security / gitleaks`, `security / zizmor` |

    From step 2.4 the rulesets are managed by OpenTofu in `russetleaf-infra/envs/github` (`rulesets.tf`), which imports the ones created here; a later change is made there, never in the settings page. Step 2.4 adds `plan-github` and `static` to `russetleaf-infra`'s required checks, from its OpenTofu workflows, and turns on **Require branches to be up to date before merging** (`strict_required_status_checks_policy: true`) for that repo only, so the saved plan its apply uses was made from the code that merged ([step 2.4 spec](../../specs/phase-1/2.4-russetleaf-infra-ci.md), decision 7). Step 3.1's `manifests` job in `russetleaf-gitops` (every Application rendered, schema-checked and scanned) is among that repo's required checks in `rulesets.tf`, added once the job existed (decision log, 2026-12-27); a build from scratch creates the ruleset here without it, and step 3.1's apply adds it.

3. **Write the ruleset to a file,** with the repo's checks in `checks` (`15368` is the GitHub Actions app, so only a check from the repo's own workflows counts). The file goes to `~/Downloads`, where the browser's file picker can open it; it holds no secret:

    ```bash
    repo=russetleaf-docs     # the same repo as step 1
    f="${HOME}/Downloads/rl-ruleset-main-${repo}.json"
    case "${repo}" in
      russetleaf-docs) checks='"build","checks / bash","checks / docs","python-tools","security / checkov","security / gitleaks","security / zizmor"' ;;
      russetleaf-wordpress) checks='"bash / bash","dependency-review","docs / docs","security / checkov","security / gitleaks","security / zizmor"' ;;
      *) checks='"bash / bash","docs / docs","security / checkov","security / gitleaks","security / zizmor"' ;;
    esac
    jq -n --argjson c "[${checks}]" '{
      name: "main", target: "branch", enforcement: "active", bypass_actors: [],
      conditions: {ref_name: {include: ["~DEFAULT_BRANCH"], exclude: []}},
      rules: [
        {type: "deletion"}, {type: "non_fast_forward"}, {type: "required_signatures"},
        {type: "pull_request", parameters: {required_approving_review_count: 0,
          dismiss_stale_reviews_on_push: false, require_code_owner_review: false,
          require_last_push_approval: false, required_review_thread_resolution: false,
          allowed_merge_methods: ["squash"]}},
        {type: "required_status_checks", parameters: {strict_required_status_checks_policy: false,
          do_not_enforce_on_create: false,
          required_status_checks: [$c[] | {context: ., integration_id: 15368}]}}
      ]}' >"${f}" && jq -c '{name, enforcement, checks: [.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context]}' "${f}"
    ```

    **Expected:** one line, `{"name":"main","enforcement":"active","checks":[…]}`, with the repo's required checks from step 2's table.

4. **Import the ruleset,** in the browser ([managing rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository), "Importing a ruleset"):

    1. Open `https://github.com/russetleaf/<repo>/settings/rules`, the repo's **Settings**; GitHub's page gives the path: "In the left sidebar, under "Code, planning, and automation", click Rulesets, then click Rulesets." **Expected:** the **Rulesets** page. If it already lists a ruleset named `main`, the repo has it (step 2.4 manages it from then on): skip to sub-step 4.
    2. Select the **New ruleset** dropdown, then click **Import a ruleset**, and open the file `~/Downloads/rl-ruleset-main-<repo>.json` from step 3. **Expected:** the new ruleset's form, filled in from the file.
    3. **Review it, then create it:** the form shows the **Ruleset name** `main`, the enforcement status **Active**, an empty **Bypass list**, the default branch under **Target branches**, and, under **Branch protections**, **Restrict deletions**, **Require signed commits**, **Require a pull request before merging** (no required approvals, squash the only allowed merge method), **Require status checks to pass before merging** (the repo's checks, each with GitHub Actions as its source, and **Require branches to be up to date before merging** cleared) and **Block force pushes** (the labels of the sub-options and how the form shows them are on-screen checks: GitHub's pages do not describe them all). Click **Create**. **Expected:** the **Rulesets** page lists `main` as active. If the form refuses the file, or differs from this list, click nothing, and bring it to the session.
    4. **Delete the file:** `rm -f ~/Downloads/rl-ruleset-main-<repo>.json`, with the repo's name. **Expected:** no output.

From then on, a change goes to a branch, is pushed, and is merged once its checks pass. The pull request's body starts from the repo's template, `.github/pull_request_template.md`: a summary, links to the issue and the spec, the **Change** section for production changes ([ADR 1063](../adr/1063-change-management.md)), and the checklist (documents updated, decisions recorded, deferred work recorded, checks passing). GitHub puts the template in the description box of the pull request form, so the body is filled in there. The operator keeps no `gh` sign-in for routine work, and opens and merges pull requests on `https://github.com` in the browser, behind the operator's security-key sign-in ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D). The pattern, run in the repo's clone with the repo, branch name, paths and message filled in:

1. **Check the clone first** (read-only): the branch, uncommitted files, and whether the commit-signing key is loaded:

    ```bash
    git branch --show-current
    git status --short --untracked-files=no
    ssh-add -l 2>/dev/null | grep -c 'russetleaf git signing'
    ```

    **Expected:** `main`, then the changed files the repo already tracks, each a path of the change (anything else belongs to other work: leave it out of the commit), then `1`. `--untracked-files=no` lists tracked files only, so it shows nothing for files the change adds and nothing for the agents' worktrees under `.claude/worktrees/`; a change made only of new files prints no lines here, and its paths are seen with `git status --short -- <path>` for each new path. If the last line prints `0`, load the key in a block of its own, not logged, since `ssh-add` asks `Enter passphrase for <file>:`, the passphrase from the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: <file> (<host> russetleaf git signing)`.

2. **Commit and push.** The commit is signed with the commit-signing key through the SSH agent, with no prompt once the key is loaded ([workstation YubiKey setup guide](workstation-yubikey.md), Part 1, step 5); the push asks for a touch of the YubiKey plugged in (the SSH key, no PIN). Use a branch name that does not start with `agent/`: that prefix is kept for the coding agents' branches ([naming standard](../../standards/naming.md)):

    ```bash
    git switch -c <branch>
    git add <paths> && git commit -S -m "<message>"
    git push -u origin <branch>
    ```

    **Expected:** `Switched to a new branch '<branch>'`, the commit's summary line, and the push ending `set up to track 'origin/<branch>'`.

3. **Print the address of the pull request form** (read-only), built from the repo's folder and the branch's name:

    ```bash
    repo="$(basename "$(git rev-parse --show-toplevel)")"
    br="$(git branch --show-current)"
    [ "${br}" != main ] && echo "https://github.com/russetleaf/${repo}/compare/main...${br}?quick_pull=1" || echo "on main: stop"
    ```

    **Expected:** one address, `https://github.com/russetleaf/<repo>/compare/main...<branch>?quick_pull=1` (`quick_pull=1` opens the form directly, as GitHub's [using query parameters to create a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/using-query-parameters-to-create-a-pull-request) shows). If it prints `on main: stop`, the branch of step 2 was not created: go back to step 2.

4. **Open the pull request, wait for its checks and merge it,** in the browser ([creating a pull request](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request), [merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)):

    1. **Open the form:** open the address step 3 printed, signed in on `https://github.com` as the operator's personal GitHub account. If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). **Expected:** the form to open a pull request, with the **base** branch `main` and the **compare** branch `<branch>` (the two branch menus GitHub's page names), a title field, and the description box holding the repo's template (GitHub: "project contributors will automatically see the template's contents in the pull request body").
    2. **Type the title and fill in the body:** in the title field, type the commit's summary line from step 2. In the description box, fill in the template's sections in place: **Summary**; **Links** (the issue and the spec, or `none`); **Change**, filled in for a production change, or, for any other change, replaced by only the line `Not a production change`, with the reasons in **Summary**; and the **Checklist**, each item ticked (`[x]`) or left empty with the reason under it. Replace every `<!-- ... -->` comment of the template with the text, and add no secret. **Expected:** the title field holds the title, and the description box holds the filled sections, with no `<!--` left in it.
    3. **Create it:** click **Create pull request** (GitHub's documentation writes it Create Pull Request), not **Create draft pull request** in the button's drop-down (written Create Draft Pull Request there). **Expected:** the pull request's page opens, at `https://github.com/russetleaf/<repo>/pull/<n>`, with the pull request open and its checks starting at the bottom of the page.
    4. **Wait for the checks:** on that page, scroll down to the bottom of the pull request and watch the list of checks. **Expected:** within about five minutes every check is listed, then each shows a green check. Once the [agent merge gate](agent-merge-gate.md) is set up, its `merge-gate` row (`merge-gate / merge-gate` outside `russetleaf-docs`) passes by itself, as the operator's own change from a branch that does not start with `agent/` ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 8, answered A); no approval is needed, and GitHub does not let an author approve their own pull request. If a check fails, nothing is merged: fix the cause on the same branch, push it, and wait for the checks again.
    5. **Merge it,** once every check is green, on the same page: scroll down to the bottom of the pull request; click the merge dropdown, select **Squash and merge**, click **Squash and merge**; type a commit message or accept the default message if prompted; if the account has more than one email address associated with it, click the email address drop-down menu and select the address to use as the Git author email address; then click **Confirm squash and merge**. **Expected:** the pull request shows **Merged** (an on-screen check: GitHub's page does not describe the screen after the merge). If the page then offers **Delete branch**, click it; **Expected:** the branch shown as deleted.

5. **Bring the clone's `main` up to date;** `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    git switch main && git pull --ff-only
    git log -1 --format='%h %s'
    ```

    **Expected:** `Switched to branch 'main'`; `main` fast-forwarded; the newest commit is the squashed change, whose subject is the pull request's title (GitHub usually adds `(#<n>)` after a space).

## Part 9: Limit the actions workflows can use

Workflows in the organization's repos may use only the organization's own actions and reusable workflows, GitHub's own actions, and an allow-list of other actions, so a workflow cannot start using a new outside action without a deliberate change here; the default `GITHUB_TOKEN` is read-only and cannot create or approve pull requests. From step 2.4 these settings are code in `russetleaf-infra/envs/github/`.

1. Select the profile picture, then **Organizations**, then **Settings** next to `russetleaf`.
2. In the left sidebar, select **Actions**, then **General**.
3. Under **Policies**, select **Allow russetleaf, and select non-russetleaf, actions and reusable workflows** (GitHub's documentation writes it as "Allow OWNER, and select non-OWNER, actions and reusable workflows"). The organization's own actions and reusable workflows, including those in `russetleaf-docs` that the code repos call, are allowed by this option.
4. Under it:
    - Select **Allow actions created by GitHub** (the `actions` and `github` organizations: `actions/checkout`, `github/codeql-action` and others).
    - Leave **Allow actions by Marketplace verified creators** cleared: a verified creator is not a reviewed action, so each outside action is listed by name instead.
    - In **Allow or block specified actions and reusable workflows**, enter the outside actions the repos use, each for all its versions (`@*`), so Renovate's updates to newer pinned commits still match:

        ```text
        DavidAnson/markdownlint-cli2-action@*, jdx/mise-action@*, kujov/gitlab-sync@*, ossf/scorecard-action@*, renovatebot/github-action@*
        ```

    - Leave **Require actions to be pinned to a full-length commit SHA** cleared. The repos' own workflows already pin every action by commit (zizmor and Checkov check it), but two of the actions they use call others by tag (`actions/upload-pages-artifact` calls `actions/upload-artifact@v4`, and `kujov/gitlab-sync` calls `actions/checkout@v5`), which the setting could refuse ([improvements list](../improvements.md)).
5. Select **Save** under **Policies**.
6. Under **Workflow permissions**, select **Read repository contents and packages permissions**, which gives the `GITHUB_TOKEN` only read access to the `contents` and `packages` permissions, and clear **Allow GitHub Actions to create and approve pull requests**. Select **Save** under **Workflow permissions**. Each workflow asks for any further permission it needs in its own `permissions:` block.

A new outside action is added to the list in step 4 in the same change that first uses it; until then, its workflow fails with a message that the action is not allowed.

## Part 10: The project board

The public board **`RussetLeaf Phase 1 roadmap`** shows one issue per plan step, with each step's estimate, its actual hours once it is done, and its milestone's start and latest dates from the [roadmap](../roadmap.md), and a **Roadmap** view grouped by milestone. The issues and milestones come first, from `tools/plan_to_issues.py` ([plan step 1.1](../plan.md#step-11-create-the-repos), "Track the plan on GitHub"). Steps 1 and 2 are made in the browser; step 3 is a by-hand `gh` job in `rl-operator`.

1. **Create the board,** in the browser ([creating a project](https://docs.github.com/en/issues/planning-and-tracking-with-projects/creating-projects/creating-a-project)):

    1. Open `https://github.com/orgs/russetleaf/projects`, the organization's **Projects** tab (profile picture → **Organizations** → **russetleaf** → **Projects**, under the organization name). **Expected:** the organization's projects; if one is already named `RussetLeaf Phase 1 roadmap`, open it and skip to sub-step 4.
    2. Click **New project**. Under "Start from scratch", click **Table**. **Expected:** a form with a text box under "Project name".
    3. In the text box under "Project name", type `RussetLeaf Phase 1 roadmap`; leave **Import items from repository** cleared, since step 3 adds the issues. Click **Create project**. **Expected:** the new board opens, at `https://github.com/orgs/russetleaf/projects/<number>` (`1` for the first board in the organization). Note the number for step 3.
    4. **Describe it and make it public** ([quickstart for projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects/learning-about-projects/quickstart-for-projects), [managing the visibility of projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects/managing-your-project/managing-visibility-of-your-projects)): in the top-right corner of the board, click the **⋯** menu (**More options**), then **Settings**. Under "Add a description", type `Phase 1 (russetleaf.dev): one issue per plan step, in the roadmap's milestones` and click **Save**. In the "Danger zone" section, next to **Visibility**, select **Public**. GitHub's page documents no confirmation dialog for this change; if one opens, it is undocumented: read it, and click its one button that makes the board public (not the one that cancels), and note the button's label here when this guide is next corrected. **Expected:** after a reload, the settings show the description and **Public**.

2. **Link the board to `russetleaf-docs`,** in the browser ([adding a project to a repository](https://docs.github.com/en/issues/planning-and-tracking-with-projects/managing-your-project/adding-your-project-to-a-repository)): open `https://github.com/russetleaf/russetleaf-docs`, click the **Projects** tab, then **Link a project**; in the search bar, type `RussetLeaf Phase 1 roadmap`, and click the board. **Expected:** the repo's **Projects** tab lists `RussetLeaf Phase 1 roadmap`. <!-- style: allow -->

3. **Fill the board,** as a by-hand `gh` job in `rl-operator` ([A by-hand `gh` job in `rl-operator`](#a-by-hand-gh-job-in-rl-operator), written out here). The script, `tools/plan_to_issues.py`, creates the fields **Estimate** (text), **Actual hours** (number), **Start date** and **Target date** (dates), adds every step's issue, and sets its estimate and its milestone's start and latest dates; run again, it changes only values that differ. It runs with the operator's `project` token, so it runs from a copy of `russetleaf-docs` that agents in the operator's own account cannot change: the files of one commit of `main`, downloaded in `rl-operator` from GitHub at the commit's full ID, read from GitHub's own page. Every block of this step runs in the `rl-operator` terminal, and is not logged (see the note below), so the commit ID read in sub-step 5 lasts into sub-step 7; each block that sets or moves to something for later blocks holds only `cd` or `unset` lines.

    > [!IMPORTANT]
    > **Pending the operator:** how a copy of `russetleaf-docs` reaches the account `rl-operator` is decision 26, and how the blocks run in the `rl-operator` terminal are logged and checked is decision 27, of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#pending-decisions-2026-12-31-the-by-hand-gh-jobs)'s pending decisions of 2026-12-31; this step is written with decision 26's recommended option, and with decision 27's recommended option, under which the operator checks each block's output against its **Expected** on the screen and replies `next`, or writes out the line that differs. Until both are answered, this step is not handed over.

    1. **Open the `rl-operator` terminal:** open a new terminal window. `sudo` asks for a touch of a YubiKey, with the line `Please touch the device.`, then for the workstation login password, with the prompt `[sudo] password for <user>:` (the operator's own user name), the password from the Bitwarden item `rl-onprem-ws01 - login`:

        ```bash
        sudo -iu rl-operator
        ```

        **Expected:** the prompt changes to `rl-operator@` and the workstation's host name.

    2. **Check the terminal** (read-only):

        ```bash
        whoami
        command -v gh curl python3
        gh auth status 2>&1 | head -n 1
        ```

        **Expected:** `rl-operator`; `/usr/bin/gh`, `/usr/bin/curl` and `/usr/bin/python3`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check). If `gh` reports a sign-in, an earlier job was not signed out: carry out sub-steps 9 and 10 first.

    3. **Sign `gh` in as the operator, with the `project` scope** ("Additional authentication scopes to request", [`gh auth login`](https://cli.github.com/manual/gh_auth_login)):

        ```bash
        gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web --scopes project
        ```

        `gh` prints a one-time code (eight characters with a hyphen in the middle) and asks to press Enter to open the browser; press Enter (`gh` may report that it cannot open the browser, and keeps waiting). In the browser, open `https://github.com/login/device`. If GitHub asks to sign in first, sign in as the operator's personal GitHub account: the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). Type the code from the terminal (type it rather than copy it), and authorize **GitHub CLI** (the device flow's pages name no buttons; check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** `✓ Authentication complete.` and `✓ Logged in as` the operator's login (on screen; not in the manual), perhaps with a warning that the token is stored in plain text, which is expected here (see [A by-hand `gh` job in `rl-operator`](#a-by-hand-gh-job-in-rl-operator), step 3).

    4. **Check the sign-in;** the token is never shown:

        ```bash
        gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
        gh api user --jq '"login: \(.login), id: \(.id)"'
        ```

        **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)` (or `(keyring)`), with `project` among the scopes (`gh auth status` prints the `Token scopes` line only for a token that starts `ghp_` or `gho_`; if it is absent, the script's run in sub-step 8 is the check that `project` was granted); then `login:` and the operator's own login, and `id:` and the operator's numeric account ID, the same as the `operator_github_id` of `envs/github/actions.tf` that [Part 4, **Apply the variable**, step 1 of the agent merge gate setup guide](agent-merge-gate.md#apply-the-variable) reads. If another login or ID is shown, `gh` is signed in as the wrong account: sign out (sub-step 9) and stop.

    5. **Get ready to enter the commit's ID,** in a block of its own, since it waits at a prompt:

        ```bash
        read -r -p "russetleaf-docs commit ID: " sha
        ```

        **Expected:** the prompt `russetleaf-docs commit ID:`, waiting. Leave it waiting, and go on to sub-step 6.

    6. **Copy the commit's ID from GitHub, and paste it at the prompt:** in the browser, open `https://github.com/russetleaf/russetleaf-docs/commits/main`, the list of `main`'s commits. Beside the newest commit, at the top of the list, click the button that copies its full ID (the list's order and the button are an on-screen check: GitHub's pages, ["About commits"](https://docs.github.com/en/pull-requests/committing-changes-to-your-project/creating-and-editing-commits/about-commits) among them, do not describe them; "Git assigns each commit a unique ID, called a SHA or hash"). The ID is not a secret. Back in the `rl-operator` terminal, paste it at the prompt and press Enter. **Expected:** the prompt returns.

    7. **Download the commit's files** into a new folder in `rl-operator`'s home, from GitHub, with no token, since the repository is public ([download a repository archive (tar)](https://docs.github.com/en/rest/repos/contents#download-a-repository-archive-tar): "Gets a redirect URL to download a tar archive for a repository.", which `curl -L` follows):

        ```bash
        if printf '%s' "${sha}" | grep -Eqx '[0-9a-f]{40}'; then
          rm -rf ~/rl-docs-job && mkdir -m 0700 ~/rl-docs-job \
            && curl -fsSL "https://api.github.com/repos/russetleaf/russetleaf-docs/tarball/${sha}" | tar -xz -C ~/rl-docs-job \
            && ls -d ~/rl-docs-job/russetleaf-russetleaf-docs-"${sha:0:7}" \
            && mv ~/rl-docs-job/russetleaf-russetleaf-docs-"${sha:0:7}" ~/rl-docs-job/src \
            && ls ~/rl-docs-job/src/tools/plan_to_issues.py
        else
          echo "not a full commit ID: run sub-step 5 again"
        fi
        ```

        Then move into the files, in a block of its own, so the terminal stays there for sub-step 8:

        ```bash
        cd ~/rl-docs-job/src
        ```

        **Expected:** from the first block, a folder path ending `russetleaf-russetleaf-docs-` and the ID's first seven characters (GitHub: "The name of the repository is part of the directory structure inside the archive.", and "An archive of a commit ID will always have the same file contents whenever it's requested", [downloading source code archives](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives); that the top folder is the owner, the repository and the short ID joined by hyphens is an on-screen check, since the page does not give the full name), then `/home/rl-operator/rl-docs-job/src/tools/plan_to_issues.py`; from the second, no output. Anything else: nothing is run; go on to sub-step 9.

    8. **Run the script,** from that folder. The agent writes the board's number from step 1 in place of `<number>` before handing the block over:

        ```bash
        python3 tools/plan_to_issues.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs --project <number> --apply
        ```

        **Expected:** the script's lines for each field, issue and value it creates or changes, ending without an error. The board's default workflows set the **Status** of closed issues to **Done**; set the step in progress to **In Progress** on the board.

    9. **Delete the folder and sign `gh` out;** the logout revokes the token on GitHub. First leave the folder and clear the commit ID, in a block of its own:

        ```bash
        cd ~
        unset sha
        ```

        **Expected:** no output. Then delete the folder and sign out:

        ```bash
        rm -rf ~/rl-docs-job
        gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
        ```

        The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` ([`gh auth status`](https://cli.github.com/manual/gh_auth_status)), not from a call to the API. **Expected:** `✓ Logged out of github.com account` and the operator's login (on screen; not in the manual), possibly after a line `✓ Revoked GitHub CLI OAuth token for <login> (github.com)`. `gh` revokes only a token that starts `gho_`: for any other token it removes the local copy, warns with one of the lines "GitHub App token was not revoked.", "Personal access token was not revoked." or "Authentication token was not revoked.", and still exits 0 ([`gh auth logout` source](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/auth/logout/logout.go)). Any line that ends "was not revoked." means the token is still live on GitHub: stop, and before going on, deal with it by the line shown, in the browser signed in on `https://github.com` as the operator's personal GitHub account:

        - **"Personal access token was not revoked."** (`gh` then prints `  Revoke it at https://github.com/settings/tokens`): delete the token, as GitHub's [page on managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) sets out: click the profile picture, then **Settings**; in the left sidebar, **Developer settings**; under **Personal access tokens**, **Tokens (classic)** (`https://github.com/settings/tokens`) or **Fine-grained tokens** (`https://github.com/settings/personal-access-tokens`), looking in both when unsure which kind the token was; to the right of the token used for this job, click **Delete**. The confirmation dialog is **Not documented**: its final button is the one that names deleting the token, not the one that cancels (check on the screen). **Expected:** the token is listed on neither page.
        - **"GitHub App token was not revoked."** (`gh` then prints "Revoke it through the app that issued it."): a user token, which starts `ghu_`, ends when the app's authorization is revoked, as GitHub's [page on reviewing and revoking authorization of GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-revoking-authorization-of-github-apps) sets out: click the profile picture, then **Settings**; in the "Integrations" section of the sidebar, **Applications** (`https://github.com/settings/applications`); the **Authorized GitHub Apps** tab; next to the app the sign-in went through, click **Revoke**. A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking the app's access, not the one that cancels (check on the screen). **Expected:** the app is no longer listed on the tab. An installation token, which starts `ghs_`, is not revoked from that page: if no app the sign-in went through is listed there, change nothing, stop and reply `check` in the session.
        - **"Authentication token was not revoked."**: change nothing, stop and reply `check` in the session.

        If the logout exits with an error, the token was not revoked and is still stored ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)): check the network and run the block again; do not use `--no-revoke`, and do not type `exit` until it succeeds.

    10. **Check that nothing is stored;** no token is shown:

        ```bash
        gh auth status 2>&1 | head -n 1
        if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
        [ -e ~/rl-docs-job ] && echo "rl-docs-job: LEFT" || echo "rl-docs-job: deleted"
        ```

        **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check), `hosts.yml: no token` and `rl-docs-job: deleted`. If a token or the folder is left, run sub-step 9's second block again. Then type `exit`. **Expected:** the prompt returns to the operator's own account; close the window.

4. Add the **Roadmap** view by hand, since GitHub's API cannot create views. Open `https://github.com/orgs/russetleaf/projects/<number>`. GitHub's documentation puts **Rename view** in the **View** menu; on screen it is in the view tab's arrow menu.
    1. To the right of the **View 1** tab, select **New view**. The new view, **View 2**, is saved by itself.
    2. On the **View 2** tab, select the arrow next to its name, then **Rename view**. Enter `Roadmap` and press **Return**.
    3. Select **View** (the gear icon, at the right of the filter bar). At the top of the menu, select **Roadmap**.
    4. In the same menu, select **Dates**, and set the start to `Start date` and the target to `Target date`.
    5. Select **View**, then **Group by**, then **Milestone**.
    6. Select **View**, then **Markers**, then **Milestones**, which draws each milestone's due date as a vertical line.
    7. Select **View**, then **Zoom level**, then **Quarter**.
    8. Select **View**, then **Save changes**, which clears the dot on the tab.
    9. Rename **View 1** to `Table` the same way as in step 2.

## Part 11: The change and problem labels

Two labels record work that has no pull request of its own ([ADR 1063](../adr/1063-change-management.md)): `change`, on an issue in `russetleaf-docs` for a change made by hand that changes no document, and `problem`, on an issue in any repo for a recurring cause behind incidents or failed changes, reviewed monthly. Create them in the browser ([managing labels](https://docs.github.com/en/issues/using-labels-and-milestones-to-track-work/managing-labels)), five in all:

| Repo | Label name | Color |
|---|---|---|
| `russetleaf-docs` | `change` | `d93f0b` |
| `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress` | `problem` | `5319e7` |

The description of `change`:

```text
A production change made by hand that changes no document (ADR 1063)
```

The description of `problem`:

```text
A recurring cause behind incidents or failed changes, reviewed monthly (ADR 1063)
```

1. **Open the repo's labels:** open `https://github.com/russetleaf/<repo>/issues`, the repo's **Issues** tab, and above the list click **Labels**. **Expected:** the repo's list of labels.
2. **Create the label,** for each label of the table in that repo: to the right of the search field, click **New label**. Under "Label name", type the name; under "Description", type the description; replace the color's hexadecimal value with the table's (whether the field shows a leading `#` is an on-screen check: keep it if it does). Click **Create label**. **Expected:** the list shows the label with its description and color. If the list already has the label, click **Edit** to the right of it instead, set the same description and color, and click **Save changes**.
3. **Repeat** steps 1 and 2 for each repo of the table. **Expected:** `change` in `russetleaf-docs`, and `problem` in each of the four repos.

## Part 12: The `apply` and `plan` environments in `russetleaf-infra` (step 2.1)

OpenTofu's apply jobs run in a GitHub environment named `apply`, which each account's `rl-<account code>-github-apply` role trusts through its OIDC subject `environment:apply` ([step 2.1 spec](../../specs/phase-1/2.1-opentofu-bootstrap.md)). It is created, with its protection, before any role trusts it, because "Running a workflow that references an environment that does not exist will create an environment with the referenced name", and, unless it comes from a Pages build, "the newly created environment will not have any protection rules or secrets configured." ([managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)). Its protection is a required reviewer, the operator, and deployment limited to `main`; **Prevent self-review** stays off, since the operator is the only reviewer and also starts the runs. Required reviewers and deployment branch rules are available because the repo is public: "If you are on a GitHub Free, GitHub Pro, or GitHub Team plan, required reviewers are only available for public repositories." ([deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)). From step 2.4 the environment is code in `russetleaf-infra/envs/github/`.

The environment is made in the browser, on the repo's **Settings → Environments** page ([managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)); creating one needs admin access to the repo, which the organization's owner has.

1. **Check the starting state** (read-only): open `https://github.com/russetleaf/russetleaf-infra/settings/environments`, the repo's **Settings**, then **Environments** in the left sidebar. **Expected:** the **Environments** page, with the existing environments, without `apply`. If `apply` is listed, a workflow has already made it: click it and go on with step 2's sub-step 3, which sets its protection either way.

2. **Create the environment with its protection:**

    1. Click **New environment**. **Expected:** a form with the environment's name.
    2. Type the name `apply` and click **Configure environment**. **Expected:** the environment's page, **Environments / Configure apply** (the heading is an on-screen check), with its protection rules.
    3. Select **Required reviewers**, and in the search box add the operator's own GitHub account (by its user name), the only reviewer. Leave **Prevent self-review** cleared, and leave **Allow administrators to bypass configured protection rules** selected. Click **Save protection rules**. **Expected:** the page shows the operator as the one required reviewer, with **Prevent self-review** cleared.
    4. In the **Deployment branches** dropdown (GitHub's page names it so; the screen may label it **Deployment branches and tags**), select **Selected branches and tags**. Click **Add deployment branch or tag rule**; in the **Ref type** dropdown select **Branch**, type the name pattern `main`, and click **Add rule**. **Expected:** the page lists one rule, the branch `main`. If the rule is already listed, add nothing.

3. **Check it:** reload the page. **Expected:** **Required reviewers** selected, with the operator as the only reviewer; **Prevent self-review** cleared; no **Wait timer** (one, if shown, does not matter); and **Selected branches and tags**, with the one branch rule `main`.

### The `plan` environment

> [!IMPORTANT]
> This procedure was added on 2026-12-27 from GitHub's documentation and has not yet been carried out. It goes through the verifier, as `AGENTS.md` requires, before it is handed to the operator or followed.

OpenTofu's plan jobs on pull requests run in a second environment, `plan`: `rl-shared-github-plan` trusts its OIDC subject `environment:plan`, and no other pull-request job, since a plan runs the pull request's code with a role that reads the state passphrase, and any party able to open a pull request in the repository, the Renovate app included, could otherwise run code with it (decision log, 2026-12-27; [step 2.1 spec](../../specs/phase-1/2.1-opentofu-bootstrap.md#decisions), decision 4). Its protection is a required reviewer, the operator, with **Prevent self-review** off, since the operator approves the plans of their own pull requests; it has **no deployment branch rule**, since a pull request's branch must deploy to it, a departure from AWS's advice to "Use deployment branches and tags to restrict which branches and tags can deploy to the environment", accepted by the operator because the reviewer's approval of each run is the protection. **Allow administrators to bypass configured protection rules** stays selected, as in `apply`. It is created, like `apply`, before the role trusts it, and is code in `russetleaf-infra/envs/github/` (`environments.tf`) from step 2.4.

1. **Create the environment with its protection,** in the browser, as for `apply`: open `https://github.com/russetleaf/russetleaf-infra/settings/environments`; if `plan` is already listed, click it and go on with sub-step 3.

    1. Click **New environment**, type the name `plan`, and click **Configure environment**. **Expected:** the environment's page, with its protection rules.
    2. Select **Required reviewers**, add the operator's own GitHub account as the only reviewer, leave **Prevent self-review** cleared and **Allow administrators to bypass configured protection rules** selected, and click **Save protection rules**. **Expected:** the operator shown as the one required reviewer.
    3. In the **Deployment branches** dropdown, leave or select **No restriction**: "No restriction on which branch or tag can deploy to the environment." ([deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), "Deployment branches and tags"; the REST API's equivalent is `deployment_branch_policy` `null`, "To allow all branches to deploy, set to `null`"). **Expected:** no branch or tag rule listed.

2. **Check it:** reload the page. **Expected:** **Required reviewers** selected, with the operator as the only reviewer; **Prevent self-review** cleared; no **Wait timer** (one, if shown, does not matter); and the **Deployment branches** dropdown on **No restriction**, with no rule listed.

**Approving a plan:** each pull request's plan job waits in `plan` until the operator approves it. First read the pull request's changes (**Files changed**), since the job runs that code with the plan role; then, in the workflow run, select **Review deployments**, select the `plan` environment, and select **Approve and deploy**, or **Reject**, which fails the workflow. GitHub: "Once a job is approved (and any other deployment protection rules have passed), the job will proceed."

## Part 13: The OpenTofu apps (step 2.4)

`envs/github` manages the organization's settings through two GitHub Apps ([step 2.4 spec](../../specs/phase-1/2.4-russetleaf-infra-ci.md), decision 3): **`russetleaf-opentofu-read`**, read-only, whose key the plan role reads on pull requests and in the weekly drift check, and **`russetleaf-opentofu`**, which can change the settings and whose key only the apply role reads, in the `apply` environment, so no pull request can obtain a token that writes. Settings the provider manages only through `github_repository`, which with an app needs **Contents: Read and write** (push access to every repo), stay as set by hand: each repo's merge settings (Part 8) and its secret scanning and push protection (Part 7). No later plan step uses these apps for anything else; a step that does adds its permissions here first (`AGENTS.md`).

Each app's private key is its only credential, so it is kept in Bitwarden and in Secrets Manager in Shared Services (the secrets `bootstrap/` creates), renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)), and replaced at once if it may have leaked. Run the terminal steps in one terminal.

1. **Check first** (read-only), in the browser. GitHub's pages give the click paths, not the addresses; if an address below does not open the page, follow the click path:

    1. Open `https://github.com/organizations/russetleaf/settings/apps`, the organization's **Settings** → **Developer settings** → **Registered GitHub Apps** (GitHub's page, [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration), calls the item **GitHub Apps**). **Expected:** the organization's own apps, without `russetleaf-opentofu-read` or `russetleaf-opentofu`.
    2. Open `https://github.com/organizations/russetleaf/settings/installations`, the organization's **Settings** → **GitHub Apps** under "Third-party Access" in the sidebar ([reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)). **Expected:** the installed apps, without either name.

    If an app already exists, go on with its remaining steps instead of creating it again.
2. **Create each app,** first `russetleaf-opentofu-read`, then `russetleaf-opentofu`: profile picture → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** (as the screen showed it on 2026-12-24) → **New GitHub App**, with:
    - **GitHub App name:** the app's name; in the description box, on the **Write** tab: `OpenTofu's read access to the RussetLeaf organization's settings (plans)` or `OpenTofu's write access to the RussetLeaf organization's settings (applies)`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-infra`
    - **Redirect URL** (GitHub's pages call it **Callback URL**) and **Setup URL:** empty; **Expire user authorization tokens:** left selected; **Request user authorization (OAuth) during installation**, **Enable Device Flow** and **Redirect on update:** cleared; **Webhook:** **Active** cleared
    - **Permissions,** every other one left at **No access** (GitHub lists reading environments under **Actions**, and changing them and the rulesets under **Administration**; its permissions page also lists a **Rulesets** permission for reading rulesets, which the form did not offer on 2026-12-24):

        | Permission | `russetleaf-opentofu-read` | `russetleaf-opentofu` | The step that uses it |
        |---|---|---|---|
        | Repository permissions → **Actions** | Read-only | Read-only | Step 2.4: the environments |
        | Repository permissions → **Administration** | Read-only | Read and write | Step 2.4: the rulesets and the environments |
        | Repository permissions → **Metadata** | Read-only (set by GitHub) | Read-only (set by GitHub) | Step 2.4 (set by GitHub for every App) |
        | Organization permissions → **Administration** | Read-only | Read and write | Step 2.4: the Actions policy, the allow-list and the default workflow token |
        | Organization permissions → **Variables** | Read-only | Read and write | The agent merge gate: the organization Actions variable `MERGE_GATE_APPROVER` ([agent merge gate setup guide](agent-merge-gate.md), Part 4; its spec's decision 13, answered A on 2026-12-30) |

        An App created before the merge gate lacks **Variables**; Part 4 of the [agent merge gate setup guide](agent-merge-gate.md) adds it to an existing App and approves it on the installation.

    - **Where can this GitHub App be installed?:** **Only on this account**

    Select **Create GitHub App**.
3. **Install each app** on the organization: on its settings, **Install App** → **Install** next to `russetleaf` → **All repositories** (every repo's rulesets and environments are managed, including repos created later) → **Install**.
4. **Make each app's key:** on its settings (profile picture → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to the app), select **Credentials** in the left sidebar, then **Key pairs**, then **New key**. The browser downloads a `.pem` file, named `<app>.<date>.private-key.pem`.
5. **Check the Bitwarden CLI** in the project's data folder (read-only); the block sets the data folder itself, since a logged block's variables do not reach the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    **Expected:** `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account ([Bitwarden CLI sign-in](account-sign-in.md)). Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. First set the data folder in the terminal, in a block of its own, not logged, so that it lasts for the unlock:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    ```

    **Expected:** no output. Then unlock, in a block of its own:

    ```bash
    export BW_SESSION="$(bw unlock --raw)"
    ```

    **Expected:** the prompt `Master password:`, then nothing; running the check block again prints `project vault: yes` and `Bitwarden unlocked`.

6. **Note each app's Client ID,** which identifies the app and is not a secret. GitHub: "You can find your app's IDs on the settings page for your GitHub App." ([generating a JSON Web Token (JWT) for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app)); that it is on the **General** page, labeled **Client ID**, is an on-screen check. Each value is kept in memory in `/dev/shm` for step 7, since a logged block's variables do not reach the next one. For each app, first run its `read` block, alone and not logged, since it waits at a prompt; copy the Client ID from the app's settings page and paste it at the prompt; then run the block that writes the value to `/dev/shm` and clears the variable, also not logged, since its `unset` is for the terminal:

    1. For `russetleaf-opentofu-read`, run this block:

        ```bash
        read -r -p "russetleaf-opentofu-read Client ID: " cid
        ```

        **Expected:** the prompt `russetleaf-opentofu-read Client ID:`, waiting. In the browser, open the app's settings (**Edit** next to `russetleaf-opentofu-read`, as in step 4), copy the value shown under **Client ID** on the **General** page, paste it at the prompt and press Enter. **Expected:** the prompt returns, with no output. Then run:

        ```bash
        printf '%s\n' "${cid}" >/dev/shm/rl-russetleaf-opentofu-read-client-id
        unset cid
        ```

        **Expected:** no output.

    2. For `russetleaf-opentofu`, run this block:

        ```bash
        read -r -p "russetleaf-opentofu Client ID: " cid
        ```

        **Expected:** the prompt `russetleaf-opentofu Client ID:`, waiting. Copy the value under **Client ID** on the **General** page of `russetleaf-opentofu`'s settings the same way, paste it at the prompt and press Enter. **Expected:** the prompt returns, with no output. Then run:

        ```bash
        printf '%s\n' "${cid}" >/dev/shm/rl-russetleaf-opentofu-client-id
        unset cid
        ```

        **Expected:** no output.

    Step 7 checks each value against the app's own record, so a wrong one is caught there.

7. **Save each key in Bitwarden,** as a **Note** item named `GitHub <app> - app private key`, the key in the note and custom fields `App ID`, `Client ID` and `Installation ID` read from GitHub's API as the app itself, with a JSON Web Token signed by the downloaded key in memory: "You must use a JWT to access this endpoint." ([REST API endpoints for GitHub Apps](https://docs.github.com/en/rest/apps/apps), for `GET /app` and `GET /app/installations`). Reading the app's own record with its key also shows that the Client ID of step 6 and the file belong together; the command stops for an app whose file, Client ID or IDs are missing. The key reaches `jq` from its file (`--rawfile`, which "reads in the named file and binds its content to the given global variable", [jq manual](https://jqlang.org/manual/)), never on a command line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    for app in russetleaf-opentofu-read russetleaf-opentofu; do
      pem="$(ls -t ~/Downloads/${app}.*.private-key.pem 2>/dev/null | head -n 1)"
      cid="$(cat "/dev/shm/rl-${app}-client-id" 2>/dev/null)"
      ids="" inst=""
      if [ -n "${pem}" ] && [ -n "${cid}" ]; then
        now="$(date +%s)"
        hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
        sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign "${pem}" | b64url)"
        ids="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
          | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/app \
          | jq -r --arg app "${app}" 'select(.slug == $app) | [.id, .client_id] | @tsv')"
        inst="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
          | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/app/installations \
          | jq -r '.[]? | select(.account.login == "russetleaf") | .id')"
      fi
      echo "${app}: key file $([ -n "${pem}" ] && echo found || echo MISSING), app $([ -n "${ids}" ] && echo read || echo NOT READ), installation $([ -n "${inst}" ] && echo found || echo NOT FOUND)"
      [ -n "${pem}" ] && [ -n "${ids}" ] && [ -n "${inst}" ] && bw get template item \
        | jq --arg n "GitHub ${app} - app private key" --rawfile notes "${pem}" \
             --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" \
          '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
           | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                        {name: "Installation ID", value: $iid, type: 0}]' \
        | bw encode | bw create item >/dev/null && echo "${app}: item created" || echo "${app}: item NOT created"
      rm -f "/dev/shm/rl-${app}-client-id"
    done
    bw sync
    unset -f b64url; unset app pem cid ids inst now hp sig
    ```

    **Expected:** `russetleaf-opentofu-read: key file found, app read, installation found` and `russetleaf-opentofu-read: item created`, the same two lines for `russetleaf-opentofu`, then `Syncing complete.` `app NOT READ` means the Client ID of step 6 is not that app's, or the key file is not its newest key: carry out step 6 again with the Client ID copied from that app's own page; `installation NOT FOUND` means step 3 is not done for that app.
8. **Check each item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): it is **found** by its exact name, with its note and each field filled, and it **works**: a short-lived installation token minted with the key from the item (signed in memory, never written to disk) has the app's permissions. Only the permissions are printed, never the token, which is revoked at once:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    for app in russetleaf-opentofu-read russetleaf-opentofu; do
      n="GitHub ${app} - app private key"
      item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
      jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)"))' <<<"${item}"
      cid="$(jq -r '.[0].fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
      iid="$(jq -r '.[0].fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
      now="$(date +%s)"
      hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
      sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.[0].notes' <<<"${item}") | b64url)"
      resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
        | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
          "https://api.github.com/app/installations/${iid}/access_tokens")"
      jq -S -c --arg app "${app}" '{app: $app, token: (if (.token // "") == "" then "NONE" else "minted" end), permissions}' <<<"${resp}"
      jq -r '.token // empty' <<<"${resp}" | sed 's/^/Authorization: Bearer /' \
        | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
    done
    unset -f b64url; unset app n item cid iid now hp sig resp
    ```

    **Expected,** for each app: `1 item(s) named …`, `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`; a line with `"token":"minted"` and the app's permissions, sorted by name: `"actions":"read"`, `"administration":"read"` (`"write"` for `russetleaf-opentofu`), `"metadata":"read"`, `"organization_administration":"read"` (`"write"` for `russetleaf-opentofu`), and one entry for the organization's **Variables**, `"read"` (`"write"` for `russetleaf-opentofu`), whose key GitHub's reference for the token's `permissions` does not list (checked 2026-12-30), so it is read from the output; then `revoked: 204`. Anything else: keep the `.pem` files and fix the item or the app's permissions.
9. **Delete the downloaded files** once both items check out, then check none is left:

    ```bash
    shred -u ~/Downloads/russetleaf-opentofu*.private-key.pem
    ls ~/Downloads/russetleaf-opentofu*.private-key.pem 2>/dev/null | wc -l
    ```

    **Expected:** `0`.
10. **Put each key in Secrets Manager,** once `bootstrap/` has created the secrets `rl/org/github/opentofu-read-app` and `rl/org/github/opentofu-app` in Shared Services (step 2.4). The profile `rl-shared-admin` is russetleaf-shared-services with the `admin` permission set. First check whether an AWS session is already open (read-only):

    ```bash
    aws sts get-caller-identity --profile rl-shared-admin --query Arn --output text | cut -d/ -f2
    ```

    **Expected:** a role name beginning with `AWSReservedSSO_admin_`; if so, go on to the block that puts the keys. If the command prints an error instead (no session, or an expired one), sign in, in a block of its own, since it waits on the browser:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    `aws sso login` opens the AWS access portal in the browser (its address is in the Bitwarden item `AWS Identity Center russetleaf - operator login`). The portal asks, in the order it shows them, for the IAM Identity Center user's name and then its password, both read in the Bitwarden app from the item `AWS Identity Center russetleaf - operator login`, then for a YubiKey touch (no PIN), then for approval on a screen for the client whose name begins with `botocore-client-`. The approval button's label is not documented: select the one button on that screen that allows the access. **Expected:** the browser says the request was approved, and the command prints that it signed in successfully. Then run the check again:

    ```bash
    aws sts get-caller-identity --profile rl-shared-admin --query Arn --output text | cut -d/ -f2
    ```

    **Expected:** a role name beginning with `AWSReservedSSO_admin_`. Then, in one block, check that each secret exists and put each value (the two IDs and the key, as JSON read from the item and passed on standard input); only the secrets' names are printed, never a value:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    for app in russetleaf-opentofu-read russetleaf-opentofu; do
      sid="rl/org/github/${app#russetleaf-}-app"
      n="GitHub ${app} - app private key"
      aws secretsmanager describe-secret --profile rl-shared-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
        && bw list items --search "${n}" \
        | jq -c --arg n "${n}" '.[] | select(.name == $n)
            | {app_id: (.fields[] | select(.name == "App ID") | .value),
               installation_id: (.fields[] | select(.name == "Installation ID") | .value),
               private_key: .notes}' \
        | aws secretsmanager put-secret-value --profile rl-shared-admin --region us-east-1 \
            --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text
    done
    ```

    **Expected:** each secret's name twice (from `describe-secret`, then `put-secret-value`). An empty value is refused by Secrets Manager (its minimum length is 1). The stored values are readable only by the CI roles (`bootstrap/ci-secrets.tf`), so they are checked from CI in step 2.4's tests, when the first plan signs in with `russetleaf-opentofu-read`.
11. **Put the `#rl-security` webhook in Secrets Manager,** in the secret `rl/org/slack/security-webhook` that `bootstrap/` also creates, for the weekly drift check (`opentofu-drift` posts to `#rl-security` when it finds drift or fails; [step 2.4 spec](../../specs/phase-1/2.4-russetleaf-infra-ci.md), decision 6). The URL comes from the Bitwarden item `Slack russetleaf #rl-security - incoming webhook` ([Slack and monitoring setup guide](slack-and-monitoring.md#part-5-security-advisories-in-rl-security), Part 5), piped so it is never shown or on a command line; in the same terminal, signed in and unlocked as in step 10:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    aws secretsmanager describe-secret --profile rl-shared-admin --region us-east-1 \
      --secret-id rl/org/slack/security-webhook --query Name --output text \
      && url="$(bw get notes 'Slack russetleaf #rl-security - incoming webhook')" && [ -n "${url}" ] \
      && printf '%s' "${url}" | aws secretsmanager put-secret-value --profile rl-shared-admin --region us-east-1 \
        --secret-id rl/org/slack/security-webhook --secret-string file:///dev/stdin --query Name --output text
    unset url
    ```

    **Expected:** `Syncing complete.`, then `rl/org/slack/security-webhook` twice. Only the plan role can read it back (`bootstrap/ci-secrets.tf`); the first `opentofu-drift` run in step 2.4's tests shows it read the value, and the URL itself was checked with a test message in that guide's Part 5.

## Part 14: Base permissions

> [!IMPORTANT]
> This part was added on 2026-12-27 and its steps compared with GitHub's ["Setting base permissions for an organization"](https://docs.github.com/en/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/setting-base-permissions-for-an-organization) and ["Get an organization"](https://docs.github.com/en/rest/orgs/orgs#get-an-organization) the same day, but it has not yet been through the verifier. It goes through the verifier, as `AGENTS.md` requires, before it is handed to the operator or followed.

The organization's members get **Read** on every repo by default ([ADR 1060](../adr/1060-github-organization-and-gitlab-group.md)), so a member added later gains no write access unless a repo grants it. The setting is made by hand until the organization's own settings are in OpenTofu (improvement I1-32 in the [improvements list](../improvements.md)).

1. **Check first** (read-only), on the page itself, since the operator keeps no `gh` sign-in for routine work: carry out steps 2 and 3, which change nothing. If the **Base permissions** menu already shows **Read**, the part is done: skip steps 4 and 5.

2. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Organizations**, and click **russetleaf**.
3. Under the organization name, click **Settings** (on a narrow window, the **Settings** tab is under the **⋯** menu). In the **Access** section of the sidebar, click **Member privileges**. Expected: the **Member privileges** page, with **Base permissions** near the top and its menu showing the current level.
4. Under **Base permissions**, open the menu and click **Read**. GitHub asks to review the change: click **Change default permission to Read** (the button names the level chosen, as in "Change default permission to PERMISSION"). Expected: the **Base permissions** menu shows **Read**.
5. **Check the change:** reload the page. Expected: **Base permissions** still shows **Read** after the reload.

## Part 15: The paid plan (step 5.5)

The organization is on the **GitHub Team** plan, one seat at $4 a month, because rulesets and environments on a private repository need it: `russetleaf-onprem-jobs`, which the self-hosted runners serve ([step 5.5 spec](../../specs/phase-1/5.5-self-hosted-runners.md#decisions)), and `russetleaf-agent-state` ([step 1.2 spec](../../specs/phase-1/1.2-security-governance.md#pending-decisions-2026-12-28-the-agent-state-repository)). The upgrade was carried out on 2026-12-28 by this path, which differed from GitHub's documentation of the same date. A payment method on the organization is needed; GitHub asks for one during the upgrade when none is on file.

1. **Check first** (read-only), on the page itself, since the operator keeps no `gh` sign-in for routine work: carry out steps 2 and 3, which change nothing. If the **Licensing** page already names the Team plan as the current plan, the part is done: skip steps 4 and 5.

2. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Organizations**, and click **russetleaf**.
3. Under the organization name, click **Settings** (on a narrow window, the **Settings** tab is under the **⋯** menu). In the sidebar, click **Billing and licensing**, then **Licensing**. Expected: the **Licensing** page, with "Current GitHub Base plan" and an **Upgrade to Team** button next to it.
4. Click **Upgrade to Team**, enter the payment details if asked, keep one seat, and confirm the purchase with the final button on the page that follows (its label was not recorded on 2026-12-28; it is the one button that completes the purchase, beside the order's total of $4 a month). Expected: the **Licensing** page names the Team plan as the current plan.
5. **Check the change:** reload the **Licensing** page. Expected: it still names the Team plan as the current plan.

## Part 16: The audit roles' ARNs as repository secrets (step 7.5)

> [!IMPORTANT]
> This part was added on 2026-12-29 for the `prowler` workflow ([step 7.5 spec](../../specs/phase-1/7.5-aws-account-posture.md)). The verifier checked it the same day, and its corrections are applied: the empty-value guard, the silent `gh secret set` in a logged block, the sign-in check before and after `aws sso login`, the undocumented approval button, and bash for step 3.

The `prowler` workflow in `russetleaf-infra` signs in to each member account with that account's audit role, `rl-<code>-github-audit` (step 2.1), and reads the role's ARN from the repository's Actions secret `AWS_ROLE_AUDIT_<CODE>`, so the public workflow holds no account ID. The six secrets are `AWS_ROLE_AUDIT_BACKUP`, `AWS_ROLE_AUDIT_LOGS`, `AWS_ROLE_AUDIT_ONPREM`, `AWS_ROLE_AUDIT_POLICYTEST`, `AWS_ROLE_AUDIT_SECURITY` and `AWS_ROLE_AUDIT_SHARED`. Each value comes from the `bootstrap/` root module's output `audit_roles` and is piped from OpenTofu to `gh secret set`, so no ARN, and so no account ID, is shown, copied or put on a command line. Since the operator keeps no `gh` sign-in for routine work, `gh secret set` runs as a by-hand job in the account `rl-operator` ([A by-hand `gh` job in `rl-operator`](#a-by-hand-gh-job-in-rl-operator)), started from the operator's own terminal with `sudo -iu rl-operator`, so the value goes from OpenTofu to `gh` on standard input. Run every step except the job's own in one terminal, the operator's, from the clone `~/GitHub/russetleaf-infra`, where `direnv allow` has been given for `bootstrap/` ([step 2.1](../plan.md#step-21-bootstrap-state-bucket-and-ci-roles)).

1. **Sign in to AWS.** The profile `rl-shared-admin` is russetleaf-shared-services with the `admin` permission set; the `bootstrap/` folder's `.envrc` reads the OpenTofu state passphrase with it. First check whether a session is already open (read-only):

    ```bash
    aws sts get-caller-identity --profile rl-shared-admin --query Arn --output text | cut -d/ -f2
    ```

    Expected: a role name beginning with `AWSReservedSSO_admin_`; if so, go on to step 2. If the command prints an error instead (no session, or an expired one), sign in, then run the same check:

    ```bash
    aws sso login --sso-session russetleaf
    aws sts get-caller-identity --profile rl-shared-admin --query Arn --output text | cut -d/ -f2
    ```

    `aws sso login` opens the AWS access portal in the browser. The portal asks, in the order it shows them, for the IAM Identity Center user's name and then its password, both read in the Bitwarden app from the item `AWS Identity Center russetleaf - operator login` (which also holds the portal's address), then for a YubiKey touch (no PIN), then for approval on a screen for the client whose name begins with `botocore-client-`. The approval button's label is not documented: select the one button on that screen that allows the access, and note its text here when this guide is next corrected. Expected: the browser says the request was approved, the command prints that it signed in successfully, and the check prints a role name beginning with `AWSReservedSSO_admin_`.

2. **Check first** (read-only): the state passphrase loaded for `bootstrap/`, the six audit roles in the output, and each value of the expected form (only `ok` or `UNEXPECTED` is printed, never the ARN):

    ```bash
    cd ~/GitHub/russetleaf-infra
    direnv exec bootstrap sh -c '[ -n "${TF_VAR_state_passphrase}" ]' && echo "passphrase set" || echo "passphrase NOT set"
    direnv exec bootstrap tofu -chdir=bootstrap init -input=false -no-color >/dev/null && echo "init done"
    direnv exec bootstrap tofu -chdir=bootstrap output -no-color -json audit_roles \
      | jq -r 'to_entries[] | .key as $k
          | "\($k): \(if (.value | test("^arn:aws:iam::[0-9]{12}:role/rl-\($k)-github-audit$")) then "ok" else "UNEXPECTED" end)"'
    ```

    Expected: `passphrase set`; `init done`; six lines, `backup: ok`, `logs: ok`, `onprem: ok`, `policytest: ok`, `security: ok` and `shared: ok`. If the passphrase is not set, `direnv` prints the `.envrc`'s own error: sign in again (step 1). If a line says `UNEXPECTED`, or a code is missing, stop: the output does not hold the six audit roles, and `bootstrap/` needs its apply first (step 2.1).

3. **Check the secrets the repository already has** (read-only), in the browser ([using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)): open `https://github.com/russetleaf/russetleaf-infra/settings/secrets/actions`, the repo's **Settings** → **Secrets and variables** (in the sidebar's "Security and quality" section) → **Actions**, on the **Secrets** tab. **Expected:** the repository's secrets, by name only (that the page lists names and never values is an on-screen check), among them none or some of the six `AWS_ROLE_AUDIT_` names. A secret that already exists is replaced by step 4 with the value from the output.

4. **Set the six secrets, as a by-hand `gh` job in `rl-operator`** ([A by-hand `gh` job in `rl-operator`](#a-by-hand-gh-job-in-rl-operator), written out here). Sub-steps 1 to 4 and 9 to 10 run in the **`rl-operator` terminal**, a new window; sub-steps 5 to 8 run in the operator's own terminal, the one of steps 1 to 3.

    > [!IMPORTANT]
    > **Pending the operator:** piping the values through `sudo -iu rl-operator` is decision 25, and how the blocks run in the `rl-operator` terminal (sub-steps 1 to 4, 9 and 10) are logged and checked is decision 27, of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#pending-decisions-2026-12-31-the-by-hand-gh-jobs)'s pending decisions of 2026-12-31. This step is written with decision 25's recommended option, with `sudo -k` at the end, and with decision 27's, under which those blocks are not logged and the operator checks their output against each **Expected** on the screen and replies `next`, or writes out the line that differs. Until both are answered, this step is not handed over.

    1. **Open the `rl-operator` terminal:** open a new terminal window. `sudo` asks for a touch of a YubiKey, with the line `Please touch the device.`, then for the workstation login password, with the prompt `[sudo] password for <user>:` (the operator's own user name), the password from the Bitwarden item `rl-onprem-ws01 - login`:

        ```bash
        sudo -iu rl-operator
        ```

        **Expected:** the prompt changes to `rl-operator@` and the workstation's host name.

    2. **Check the terminal** (read-only), in the `rl-operator` terminal:

        ```bash
        whoami
        command -v gh
        gh auth status 2>&1 | head -n 1
        ```

        **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check). If `gh` reports a sign-in, an earlier job was not signed out: carry out sub-steps 9 and 10 first.

    3. **Sign `gh` in as the operator,** in the `rl-operator` terminal, with no `--scopes`: the job needs `repo`, which the web flow asks for by itself. The manual does not document the web flow's scopes (its "minimum required scopes" line is about a token passed with `--with-token`, [`gh auth login`](https://cli.github.com/manual/gh_auth_login)); `gh`'s source sets them: `minimumScopes := []string{"repo", "read:org", "gist"}` and `scopes := append(minimumScopes, additionalScopes...)` ([`internal/authflow/flow.go`](https://raw.githubusercontent.com/cli/cli/trunk/internal/authflow/flow.go)):

        ```bash
        gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
        ```

        `gh` prints a one-time code (eight characters with a hyphen in the middle) and asks to press Enter to open the browser; press Enter (`gh` may report that it cannot open the browser, and keeps waiting). In the browser, open `https://github.com/login/device`. If GitHub asks to sign in first, sign in as the operator's personal GitHub account: the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). Type the code from the terminal (type it rather than copy it), and authorize **GitHub CLI** (the device flow's pages name no buttons; check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** `✓ Authentication complete.` and `✓ Logged in as` the operator's login (on screen; not in the manual), perhaps with a warning that the token is stored in plain text, which is expected here (see [A by-hand `gh` job in `rl-operator`](#a-by-hand-gh-job-in-rl-operator), step 3).

    4. **Check the sign-in,** in the `rl-operator` terminal; the token is never shown:

        ```bash
        gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
        gh api user --jq '"login: \(.login), id: \(.id)"'
        ```

        **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)` (or `(keyring)`), with `repo` among the scopes (`gh auth status` prints the `Token scopes` line only for a token that starts `ghp_` or `gho_`; if it is absent, sub-step 7's list is the check that `repo` was granted); then `login:` and the operator's own login, and `id:` and the operator's numeric account ID, the same as the `operator_github_id` of `envs/github/actions.tf` that [Part 4, **Apply the variable**, step 1 of the agent merge gate setup guide](agent-merge-gate.md#apply-the-variable) reads. If another login or ID is shown, `gh` is signed in as the wrong account: sign out (sub-step 9) and stop.

    5. **Let the operator's own terminal run `sudo`,** in that terminal, in a block of its own, not logged, since `sudo` asks for a touch of a YubiKey (`Please touch the device.`), then for the workstation login password (`[sudo] password for <user>:`, from the Bitwarden item `rl-onprem-ws01 - login`): "Update the user's cached credentials, authenticating the user if necessary." ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/), `-v`). The record is kept for this terminal only ("One time stamp record is used for each terminal", [sudoers(5)](https://www.sudo.ws/docs/man/sudoers.man/), `timestamp_type`), for up to 15 minutes on this workstation (the build's default, unless `/etc/sudoers` sets another), so the next blocks in this terminal do not ask again. Until sub-step 8, anything run in this terminal can use `sudo` without a touch: run only this step's blocks in it:

        ```bash
        sudo -v
        ```

        **Expected:** `Please touch the device.`, then the prompt `[sudo] password for <user>:`, then nothing.

    6. **Set the secrets,** in bash (the block uses bash's `${c^^}` for the upper-case name). Each value is read from the output and piped into `gh secret set`, run as `rl-operator`, which reads the value from standard input when no `--body` is given: "The value for the secret (reads from standard input if not specified)" ([`gh secret set`](https://cli.github.com/manual/gh_secret_set)). A missing or empty value is never set: `jq -e` fails on a missing code, and the value is checked as not empty before it is piped:

        ```bash
        cd ~/GitHub/russetleaf-infra
        for c in backup logs onprem policytest security shared; do
          v="$(direnv exec bootstrap tofu -chdir=bootstrap output -no-color -json audit_roles | jq -er --arg c "${c}" '.[$c]')" \
            && [ -n "${v}" ] \
            && printf '%s' "${v}" | sudo -n -iu rl-operator gh secret set "AWS_ROLE_AUDIT_${c^^}" --repo russetleaf/russetleaf-infra \
            || echo "FAILED ${c}"
        done
        unset v
        ```

        **Expected:** no output and no error. `gh secret set` prints its confirmation only when its output is a terminal, so in a logged block it prints nothing. A line `FAILED <code>` means that secret was not set: run step 2 again to find why, then this block; if `gh` reports that it is not signed in, the `rl-operator` terminal's sign-in (sub-step 3) is missing. `sudo -n` never prompts, so no later line of the block is taken as an answer: "Avoid prompting the user for input of any kind." "If a password is required for the command to run, sudo will display an error message and exit." ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/), `-n`). An error from `sudo` that a password is required, beside `FAILED <code>` lines, means the cached credentials of sub-step 5 have expired: carry out sub-step 5 again, then this block.

    7. **Check the secrets** (names and dates only; GitHub never returns a secret's value):

        ```bash
        sudo -n -iu rl-operator gh secret list --repo russetleaf/russetleaf-infra --json name,updatedAt \
          --jq '.[] | select(.name | startswith("AWS_ROLE_AUDIT_")) | "\(.name) \(.updatedAt)"'
        ```

        **Expected:** six lines, `AWS_ROLE_AUDIT_BACKUP`, `AWS_ROLE_AUDIT_LOGS`, `AWS_ROLE_AUDIT_ONPREM`, `AWS_ROLE_AUDIT_POLICYTEST`, `AWS_ROLE_AUDIT_SECURITY` and `AWS_ROLE_AUDIT_SHARED`, each updated within the last few minutes.

    8. **End this terminal's `sudo` record,** in the operator's own terminal: "When used without a command, invalidates the user's cached credentials for the current session." ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/), `-k`):

        ```bash
        sudo -k
        ```

        **Expected:** no output. A later `sudo` in this terminal asks for the touch and the password again.

    9. **Sign `gh` out,** in the `rl-operator` terminal; this revokes the token on GitHub. The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` ([`gh auth status`](https://cli.github.com/manual/gh_auth_status)), not from a call to the API:

        ```bash
        gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
        ```

        **Expected:** `✓ Logged out of github.com account` and the operator's login (on screen; not in the manual), possibly after a line `✓ Revoked GitHub CLI OAuth token for <login> (github.com)`. `gh` revokes only a token that starts `gho_`: for any other token it removes the local copy, warns with one of the lines "GitHub App token was not revoked.", "Personal access token was not revoked." or "Authentication token was not revoked.", and still exits 0 ([`gh auth logout` source](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/auth/logout/logout.go)). Any line that ends "was not revoked." means the token is still live on GitHub: stop, and before going on, deal with it by the line shown, in the browser signed in on `https://github.com` as the operator's personal GitHub account:

        - **"Personal access token was not revoked."** (`gh` then prints `  Revoke it at https://github.com/settings/tokens`): delete the token, as GitHub's [page on managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) sets out: click the profile picture, then **Settings**; in the left sidebar, **Developer settings**; under **Personal access tokens**, **Tokens (classic)** (`https://github.com/settings/tokens`) or **Fine-grained tokens** (`https://github.com/settings/personal-access-tokens`), looking in both when unsure which kind the token was; to the right of the token used for this job, click **Delete**. The confirmation dialog is **Not documented**: its final button is the one that names deleting the token, not the one that cancels (check on the screen). **Expected:** the token is listed on neither page.
        - **"GitHub App token was not revoked."** (`gh` then prints "Revoke it through the app that issued it."): a user token, which starts `ghu_`, ends when the app's authorization is revoked, as GitHub's [page on reviewing and revoking authorization of GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-revoking-authorization-of-github-apps) sets out: click the profile picture, then **Settings**; in the "Integrations" section of the sidebar, **Applications** (`https://github.com/settings/applications`); the **Authorized GitHub Apps** tab; next to the app the sign-in went through, click **Revoke**. A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking the app's access, not the one that cancels (check on the screen). **Expected:** the app is no longer listed on the tab. An installation token, which starts `ghs_`, is not revoked from that page: if no app the sign-in went through is listed there, change nothing, stop and reply `check` in the session.
        - **"Authentication token was not revoked."**: change nothing, stop and reply `check` in the session.

        If the command exits with an error, the token was not revoked and is still stored ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)): check the network and run the block again; do not use `--no-revoke`, and do not type `exit` until it succeeds.

    10. **Check that nothing is stored,** in the `rl-operator` terminal; no token is shown:

        ```bash
        gh auth status 2>&1 | head -n 1
        if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
        ```

        **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check), and `hosts.yml: no token`. If a token is left, run sub-step 9 again. Then type `exit`. **Expected:** the prompt returns to the operator's own account; close the window.

    That each value works is shown by the first manual run of `prowler` on `main` in step 7.5's tests: each of its six jobs prints only its session's role name, `rl-<code>-github-audit`.

## Part 17: The mirrored images' packages (step 6.1)

> [!IMPORTANT]
> This part was added on 2026-12-28 from GitHub's ["Configuring a package's access control and visibility"](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility) and ["Connecting a repository to a package"](https://docs.github.com/en/packages/learn-github-packages/connecting-a-repository-to-a-package), read the same day, but it has not yet been through the verifier. It goes through the verifier, as `AGENTS.md` requires, before it is handed to the operator or followed. It applies only once [step 6.1](../../specs/phase-1/6.1-kyverno.md#decisions)'s decision 23 has made the copies public, and its names follow decision 24: if that decision renames the copies, the names below change with it.

The `mirror-images` workflow in `russetleaf-gitops` copies the upstream images whose publishers do not sign them into `ghcr.io/russetleaf` ([step 6.1 spec](../../specs/phase-1/6.1-kyverno.md#approach)). Each copy is a new package, and GitHub makes it private: "When you first publish a package, the default visibility is private and only you can see the package". The copy keeps its upstream image's labels, including any `org.opencontainers.image.source` label pointing to the upstream repository, so GitHub does not link the package to `russetleaf-gitops` by itself: "When you publish a package that is scoped to a personal account or an organization, the package is not linked to a repository by default". This part links each package to `russetleaf-gitops`, so its page shows where the copy comes from, checks that the workflow can still write to it, and makes it public, so the nodes and `russetleaf-wordpress`'s CI pull it without credentials. It is done once for each package, after the workflow's first run that publishes it: `certgen`, `hubble-ui`, `hubble-ui-backend`, `playwright` and `redis`.

1. **Check first** (read-only), on the workstation:

    ```bash
    for name in certgen hubble-ui hubble-ui-backend playwright redis; do
      token="$(curl -s "https://ghcr.io/token?scope=repository:russetleaf/${name}:pull" | jq -r .token)"
      code="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer ${token}" "https://ghcr.io/v2/russetleaf/${name}/tags/list")"
      echo "${name} ${code}"
    done
    ```

    Expected: one line per package. `200` means anyone can already read the package, so only step 5 (making it public) is done for it; steps 2 to 4, the repository link and the workflow's **Write** access, are still done for every package, public or not. Any other code means it is private or not yet published. GitHub's documentation says only that, in the Container registry, "public packages allow anonymous access and can be pulled without authentication" (["About permissions for GitHub Packages"](https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages)); it does not document the anonymous token endpoint `ghcr.io/token`. Tried on 2026-12-28, a public package gets a token and answers `200`, and a package that does not exist gets no token (`{"errors":[{"code":"DENIED","message":"requested access to the resource is denied"}]}`, HTTP `403`) and then answers `404`; what a private package answers was not tried, so this follows the screen: any code other than `200` is treated as not public. The check asks GHCR anonymously, as a node does; `gh api` cannot be used instead, since the operator keeps no `gh` sign-in for routine work, and GitHub's packages API needs a token with the `read:packages` scope. A package not yet published (the workflow's run has not finished) is left until it has.

2. Go to `https://github.com/russetleaf` (the organization's main page; GitHub asks to sign in first: the personal account's password from the Bitwarden item `GitHub personal - operator login`, then a touch of either YubiKey). Under the organization name, click the **Packages** tab, search for the package's name (`redis`, for example), and click it. Expected: the package's landing page, with the version the list names (`8.6.4-alpine` for `redis`) under its versions.
3. **Link the repository:** under the package's versions, click **Connect repository**, select `russetleaf-gitops`, then click **Connect repository**. Expected: the landing page shows `russetleaf-gitops` as its repository. If no **Connect repository** button is shown, the package is already linked: check that the repository named is `russetleaf-gitops`. The copy keeps its upstream image's `org.opencontainers.image.source` label, which can name a repository outside the organization (Cilium's, for `hubble-ui`); GitHub's pages do not say whether such a label links the package to that repository or hides **Connect repository**, so this follows the screen: if the button is missing and the landing page names a repository other than `russetleaf-gitops`, or none, leave the link as it is, note the package's name and what the page shows for the step's spec, and go on to step 4, whose access setting does not depend on the link.
4. **Check the workflow's access:** on the landing page, on the right-hand side, click **Package settings**. Under "Manage Actions access", `russetleaf-gitops` is listed with the role **Write**, which the workflow's later runs need to push signatures, attestations and repaired copies. If it is not listed, click **Add repository**, search for `russetleaf-gitops`, select it, and use the **Role** drop-down menu to select **Write**. Expected: `russetleaf-gitops` listed with **Write**.
5. **Make it public** (only for a package that step 1 did not show as `200`): on the same settings page, at the bottom, under "Danger Zone", click **Change visibility** and click **Public**. GitHub warns: "Once you make a package public, you cannot make it private again". GitHub documents the confirmation dialog only for a personal account's packages ("type the name of the package, then click **I understand the consequences, change package visibility**"); for an organization's package the dialog is not documented. If it asks for the package's name, type it (`redis`, for example), then click the confirming button, likely labeled as on a personal account's package ("**I understand the consequences, change package visibility**"). GitHub may ask to confirm access with a touch of either YubiKey. Expected: back on the settings page, the visibility shown is public.
6. Repeat steps 2 to 4 for every package, and step 5 for each package that step 1 did not show as `200`. Expected: each of `certgen`, `hubble-ui`, `hubble-ui-backend`, `playwright` and `redis` has its landing page naming `russetleaf-gitops` (or its note from step 3), lists `russetleaf-gitops` with **Write** under "Manage Actions access", and shows public as its visibility on its settings page.
7. **Check the change:** run the command of step 1 again. Expected: `200` on every line.

## Checks

The organization's part of the step 1.1 test:

- [ ] The organization's **Authentication security** shows two-factor authentication required, with only secure methods.
- [ ] **Verified and approved domains** shows russetleaf.dev as **Verified**.
- [ ] The organization's **Pages** settings show russetleaf.dev as verified.
- [ ] `dig +short docs.russetleaf.dev CNAME` returns `russetleaf.github.io.`.
- [ ] `https://docs.russetleaf.dev` loads the site with a valid certificate, and `http://` redirects to it.
- [ ] The repo's **Pages** settings show the custom domain `docs.russetleaf.dev`, the DNS check passed and **Enforce HTTPS** on.
- [ ] For each public repo, **Settings → Advanced Security** shows **Secret Protection** and **Push protection** enabled (Part 7), and in `russetleaf-wordpress` the same page shows **Dependency Graph** enabled.
- [ ] For each repo, **Settings → Rulesets → Rulesets** lists one active ruleset named `main`, and `git push origin main` from a clone is refused; a pull request whose checks pass can be squash-merged, and its merge commit shows **Verified**.
- [ ] The organization's **Settings → Actions → General** shows the policy and allow-list of Part 9 and **Read repository contents and packages permissions**, with **Allow GitHub Actions to create and approve pull requests** cleared; every workflow in the repos still runs.
- [ ] `https://github.com/orgs/russetleaf/projects/<number>` opens the board, shown as public in its **Settings**, with every step's issue; the **Roadmap** tab shows seven groups, M1 to M7, with each issue drawn from its milestone's start date to its latest date; and running the step 3 job again prints no `retrying` line and changes nothing.
- [ ] Each repo's **Issues → Labels** lists `problem`, and `russetleaf-docs`'s also lists `change` (Part 11).
- [ ] `russetleaf-infra`'s **Settings → Environments → apply** shows the operator as the only required reviewer, **Prevent self-review** cleared, and deployment limited to the branch `main`; **plan** shows the operator as the only required reviewer, **Prevent self-review** cleared, and no deployment branch rule (Part 12).
- [ ] **Custom routing** sends the `russetleaf` organization's notifications to `<name>@russetleaf.dev`, which the personal account lists as verified.
- [ ] **Member privileges** shows **Base permissions** set to **Read** (Part 14).
- [ ] The organization's **Settings → Billing and licensing → Licensing** names the Team plan as the current plan (Part 15, from step 5.5).
- [ ] Both OpenTofu apps are installed on the organization with exactly their permissions, their keys are in Bitwarden (each item found, and a token minted with it) and in Secrets Manager, and no `.pem` file is left in `~/Downloads` (Part 13).
- [ ] `russetleaf-infra`'s **Settings → Secrets and variables → Actions** lists the six `AWS_ROLE_AUDIT_<CODE>` secrets, and a manual run of `prowler` on `main` signs in to each member account with its audit role (Part 16, from step 7.5).
- [ ] Once step 6.1's mirror has published its copies and its decision 23 has made them public, each mirrored package answers an anonymous read with `200`, is linked to `russetleaf-gitops`, and lists `russetleaf-gitops` with **Write** under "Manage Actions access" (Part 17).

## If something goes wrong

- **"Domain is already taken" or the Pages verification fails:** another account has verified the domain for Pages or uses it as a custom domain. Delete that verification or custom domain in the other account (see Part 4), then verify again.
- **The site shows a 404 from GitHub, or a certificate error:** check that the CNAME points to `russetleaf.github.io` and is **DNS only**, and that the custom domain is set in the repo's Pages settings. If HTTPS stays unavailable after 24 hours, remove the custom domain, save, add it again and save, which restarts certificate issuance.
- **A pull request cannot be merged, waiting for a check that never runs:** the ruleset requires a check whose workflow did not run on the pull request, because of a `paths` filter or a renamed job. Run the workflow on every pull request, or correct the check's name in the ruleset, in `rulesets.tf` in `russetleaf-infra/envs/github` from step 2.4, or before then under **Settings → Rulesets → Rulesets → main**.
- **A workflow fails because an action is not allowed:** the action is not in the allow-list of Part 9, or is called by another action. Add it to the list (by name, with `@*`) if it is wanted, or replace it.
- **`gh` reports that the token lacks the `project` scope:** in the `rl-operator` terminal, sign out and in again with `--scopes project` ([A by-hand `gh` job in `rl-operator`](#a-by-hand-gh-job-in-rl-operator), steps 6, 3 and 4); `gh auth status` must list `project`.
- **A ruleset's import is refused, or its form differs from Part 8, step 4:** create nothing; check the file of step 3 with `jq . ~/Downloads/rl-ruleset-main-<repo>.json`, and bring the difference to the session.
- **The script prints `retrying` lines:** GitHub limits how fast a board can be changed; the script pauses after every change and retries a failed one. If it stops with `gh failed`, run the same command again: it continues where it stopped.
- **Locked out of the personal account:** the organization is owned by that account alone, so use its recovery codes or a YubiKey ([account sign-in setup guide](account-sign-in.md#if-something-goes-wrong)).

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitHub: ["Using query parameters to create a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/using-query-parameters-to-create-a-pull-request) (`quick_pull=1`), ["Creating a pull request"](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request) (the base and compare menus, **Create Pull Request**), ["Creating a pull request template for your repository"](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository) and ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) (**Squash and merge**, **Confirm squash and merge**), for Part 8's pattern, checked 2026-12-31
- The browser steps, and the by-hand `gh` jobs in `rl-operator` (decision 11 of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), answered D), checked 2026-12-31: GitHub's ["Deployments and environments"](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) (required reviewers on the Free, Pro and Team plans, **No restriction**; Part 12), ["Generating a JSON Web Token (JWT) for a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app) (the app's IDs on its settings page; Part 13, step 6), ["Download a repository archive (tar)"](https://docs.github.com/en/rest/repos/contents#download-a-repository-archive-tar) (Part 10, step 3), and ["Configuring commit squashing for pull requests"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-squashing-for-pull-requests), ["Configuring commit merging for pull requests"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-merging-for-pull-requests), ["Configuring commit rebasing for pull requests"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-rebasing-for-pull-requests) and ["Managing the automatic deletion of branches"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-the-automatic-deletion-of-branches) (Part 8, step 1); ["Managing rulesets for a repository"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository) (**New ruleset**, **Import a ruleset**, **Create**), ["Creating rulesets for a repository"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository) and ["Available rules for rulesets"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) (Part 8, step 4); ["Creating a project"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/creating-projects/creating-a-project), ["Quickstart for Projects"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/learning-about-projects/quickstart-for-projects) (the description), ["Managing visibility of your projects"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/managing-your-project/managing-visibility-of-your-projects) and ["Adding your project to a repository"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/managing-your-project/adding-your-project-to-a-repository) (Part 10); ["Managing labels"](https://docs.github.com/en/issues/using-labels-and-milestones-to-track-work/managing-labels) (Part 11); ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) (**New environment**, **Configure environment**, **Required reviewers**, **Save protection rules**, **Add deployment branch or tag rule**, **Add rule**; Part 12); ["Modifying a GitHub App registration"](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration), ["Reviewing and modifying installed GitHub Apps"](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps), ["Authenticating as a GitHub App installation"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation) (the app ID on the app's settings page) and ["REST API endpoints for GitHub Apps"](https://docs.github.com/en/rest/apps/apps) (`GET /app` and `GET /app/installations` with a JWT; Part 13); ["Using secrets in GitHub Actions"](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) (Part 16, step 3); the GitHub CLI's ["gh auth login"](https://cli.github.com/manual/gh_auth_login) (`--scopes`, `--web`, the minimum scopes), ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) and ["gh secret set"](https://cli.github.com/manual/gh_secret_set); and the manual pages [sudo(8)](https://www.sudo.ws/docs/man/sudo.man/) (`-i` with a command, `-u`, `-v`, `-k`) and [sudoers(5)](https://www.sudo.ws/docs/man/sudoers.man/) (`timestamp_type` `tty`, `timestamp_timeout`), for [A by-hand `gh` job in `rl-operator`](#a-by-hand-gh-job-in-rl-operator), Part 10, step 3, and Part 16, step 4 <!-- style: allow -->
- GitHub CLI: ["gh secret set"](https://cli.github.com/manual/gh_secret_set) (the value read from standard input) and ["gh secret list"](https://cli.github.com/manual/gh_secret_list); GitHub: ["Using secrets in GitHub Actions"](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets); OpenTofu: ["Command: output"](https://opentofu.org/docs/cli/commands/output/) ("If `NAME` is specified, only the output specified will be returned"); and the GitHub CLI's source, [`pkg/cmd/secret/set/set.go`](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/secret/set/set.go) (the confirmation printed only when the output is a terminal), for Part 16, checked 2026-12-29 by the verifier

- GitHub: ["Upgrading your account's plan"](https://docs.github.com/en/billing/how-tos/manage-plan-and-licenses/upgrade-plan) and ["GitHub's plans"](https://docs.github.com/en/get-started/learning-about-github/githubs-plans), checked 2026-12-28; the real path went through **Licensing**, which the documentation did not name
- GitHub: ["Configuring a package's access control and visibility"](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility) and ["Connecting a repository to a package"](https://docs.github.com/en/packages/learn-github-packages/connecting-a-repository-to-a-package) (**Connect repository**, "Manage Actions access", **Change visibility**), and ["About permissions for GitHub Packages"](https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages) (anonymous access to public packages), for Part 17, checked 2026-12-28
- GitHub: ["Setting base permissions for an organization"](https://docs.github.com/en/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/setting-base-permissions-for-an-organization), checked 2026-12-27
- GitHub: ["Get an organization"](https://docs.github.com/en/rest/orgs/orgs#get-an-organization) ("To see the full details about an organization, the authenticated user must be an organization owner"), checked 2026-12-27
- GitHub: ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), ["Deployments and environments"](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), ["REST API endpoints for deployment environments"](https://docs.github.com/en/rest/deployments/environments) and ["REST API endpoints for deployment branch policies"](https://docs.github.com/en/rest/deployments/branch-policies), checked 2026-12-20
- GitHub: ["Reviewing deployments"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments) (**Review deployments**, **Approve and deploy**, **Reject**), ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) and ["REST API endpoints for deployment environments"](https://docs.github.com/en/rest/deployments/environments) (`deployment_branch_policy` set to `null` for every branch), for the `plan` environment, checked 2026-12-27
- AWS: ["Create a role for OpenID Connect federation (console)"](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html#idp_oidc_Create_GitHub) (protection rules and deployment branches on an environment that OIDC policies use), checked 2026-12-27
- GitHub CLI: ["gh api"](https://cli.github.com/manual/gh_api), checked 2026-12-20
- GitHub: ["Registering a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), ["Installing your own GitHub App"](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app), ["Generating a JSON Web Token (JWT) for a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app), ["Permissions required for GitHub Apps"](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps), the REST pages for [apps](https://docs.github.com/en/rest/apps/apps), [installations](https://docs.github.com/en/rest/apps/installations) and [organizations](https://docs.github.com/en/rest/orgs/orgs), checked 2026-12-24
- AWS CLI: ["Loading parameters from a file"](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-parameters-file.html) and ["put-secret-value"](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/put-secret-value.html), checked 2026-12-24
- OpenTofu's GitHub provider v6.13.0: [`github_repository`](https://github.com/integrations/terraform-provider-github/blob/v6.13.0/docs/resources/repository.md) (with an app, "even GET requests must have the `contents:write` permission"), checked 2026-12-24
- GitHub: ["Managing your views"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/customizing-views-in-your-project/managing-your-views), ["Changing the layout of a view"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/customizing-views-in-your-project/changing-the-layout-of-a-view) and ["Customizing the roadmap layout"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/customizing-views-in-your-project/customizing-the-roadmap-layout), checked 2026-12-01
- GitHub: ["Managing visibility of your projects"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/managing-your-project/managing-visibility-of-your-projects) and ["Using the API to manage Projects"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects) (the `project` scope), checked 2026-12-01
- GitHub: ["Disabling or limiting GitHub Actions for your organization"](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization) (the policies, the allow-list format, workflow permissions), checked 2026-11-30
- GitHub: ["Creating a new organization from scratch"](https://docs.github.com/en/organizations/collaborating-with-groups-in-organizations/creating-a-new-organization-from-scratch), checked 2026-11-12
- GitHub: ["Requiring two-factor authentication in your organization"](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-two-factor-authentication-for-your-organization/requiring-two-factor-authentication-in-your-organization), checked 2026-11-12
- GitHub: ["Verifying or approving a domain for your organization"](https://docs.github.com/en/organizations/managing-organization-settings/verifying-or-approving-a-domain-for-your-organization), checked 2026-11-12
- GitHub: ["Verifying your custom domain for GitHub Pages"](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages), checked 2026-11-12
- GitHub: ["Managing a custom domain for your GitHub Pages site"](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site), checked 2026-11-12
- GitHub: ["About GitHub Pages"](https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages), checked 2026-11-12
- GitHub: ["Troubleshooting custom domains and GitHub Pages"](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/troubleshooting-custom-domains-and-github-pages), checked 2026-11-12
- GitHub: ["Adding an email address to your GitHub account"](https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-personal-account-on-github/managing-email-preferences/adding-an-email-address-to-your-github-account), checked 2026-11-13
- GitHub: ["Managing organization notifications"](https://docs.github.com/en/subscriptions-and-notifications/how-tos/managing-organization-notifications) (custom routing per organization), checked 2026-11-13
- GitHub: ["Restricting email notifications for your organization"](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/restricting-email-notifications-for-your-organization) (GitHub Enterprise Cloud only), checked 2026-11-13
- Cloudflare: ["Manage DNS records"](https://developers.cloudflare.com/dns/manage-dns-records/how-to/create-dns-records/), checked 2026-11-12
- GitHub: ["Enabling secret scanning for your repository"](https://docs.github.com/en/code-security/secret-scanning/enabling-secret-scanning-features/enabling-secret-scanning-for-your-repository) and ["Enabling push protection for your repository"](https://docs.github.com/en/code-security/secret-scanning/enabling-secret-scanning-features/enabling-push-protection-for-your-repository), checked 2026-11-29
- GitHub: ["About rulesets"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets), ["Available rules for rulesets"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) and ["REST API endpoints for rules"](https://docs.github.com/en/rest/repos/rules), checked 2026-11-29
- GitHub: ["Enabling the dependency graph"](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/configuring-the-dependency-graph), checked 2026-11-30
