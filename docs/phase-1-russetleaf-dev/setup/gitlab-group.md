# Setup guide: the GitLab group and the repo mirrors

The step-by-step procedure for the project's **GitLab group**, `russetleaf`, and the private GitLab project that mirrors each GitHub repo (Phase 1 [step 1.1](../plan.md#step-11-create-the-repos)). Each repo's `gitlab-sync` workflow pushes to its mirror on every push to `main`, so a copy of every repo exists outside both GitHub and AWS ([disaster recovery plan](../disaster-recovery.md)). The reasoning is in [ADR 1060](../adr/1060-github-organization-and-gitlab-group.md).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitLab account,** with both YubiKeys registered ([account sign-in setup guide](account-sign-in.md#part-2-github-and-gitlab)). The group belongs to it, and it issues each mirror's token.
- **The GitHub repo** in the `russetleaf` organization, with the `gitlab-sync` workflow (`.github/workflows/gitlab-sync.yml`, as in `russetleaf-docs`) ([GitHub organization setup guide](github-organization.md)).
- **Bitwarden,** for the token, with the `bw` CLI signed in to the project's data folder ([workstation Bitwarden setup guide](workstation-bitwarden.md)), so the token goes from the vault to GitHub without being shown or pasted.

## Part 1: Create the group (once)

1. **Check first** (read-only), signed in to GitLab as the operator: open `https://gitlab.com/russetleaf`. Expected: GitLab's **Page not found** page, since the group does not exist yet (or exists and belongs to another account, which GitLab does not reveal; then choose a free group URL with the operator, which this guide does not cover). If the page shows the `russetleaf` group with the operator as its owner, the group exists: skip to Part 2, after checking that its overview shows it as **Private** (step 4).
2. In GitLab's upper-right corner, select **Create new** (**+**), then **New group**, then **Create group**.
3. Fill in:
    - **Group name:** `russetleaf`
    - **Group URL:** `russetleaf`
    - **Visibility level:** **Private**, so only the group's members can see or clone the mirrors. A private group can hold only private projects.
4. Skip the optional questions and invitations, and select **Create group**. Expected (a check on the screen; GitLab's page does not describe what opens): the new group's page at `https://gitlab.com/russetleaf`, named `russetleaf`; in the group's left sidebar, **Settings → General**, expand **Naming, description, visibility**: **Visibility level** shows **Private** (GitLab's [project and group visibility](https://docs.gitlab.com/user/public_access/) page names the section and the field).

## Part 2: Notifications to the Workspace address (once)

Notifications about the group's projects (failed pushes, security notices) go to the personal account's email unless the group has its own notification address. The intent is to send them to the Workspace address, but GitLab.com does not currently keep that setting (see step 2), so for now they go to the account's **Global notification email**, an exception recorded as [improvement I1-8](../improvements.md).

1. **Add the Workspace address to the personal account:** avatar → **Edit profile** → in the left sidebar, **Emails** → **Add new email**, enter `<name>@russetleaf.dev`, select **Add email address**, and confirm it from the verification email. It becomes a secondary address; GitLab deletes a secondary address that is not verified within three days.
2. **Use it for the group:** avatar → **Preferences** → in the left sidebar, **Notifications** → in the **Groups** section, find `russetleaf` and choose `<name>@russetleaf.dev` in its email list. Leave **Global notification email** on the personal address, so notifications about the account's other projects stay there.

    > [!NOTE]
    > On 2026-11-13 this setting did not take effect. The page reported the change as saved, but after a reload the group's email list showed **Global notification email** again, in two browsers and with the group's level set to **Participate**, and a test notification (a new issue, with "Receive notifications about your own activity" on) still went to the global address. GitLab's API has no per-group email setting, so it cannot be set another way. Until GitLab fixes it, the group's notifications go to the Global notification email; to test whether a fix has arrived, set the group's email again, reload, and check that the row keeps it.

## Part 3: Create the mirror project (for each repo)

1. **Check first** (read-only): open `https://gitlab.com/russetleaf/<repo>`, with the repo's name in place of `<repo>` (for example `https://gitlab.com/russetleaf/russetleaf-docs`). Expected: GitLab's **Page not found** page, so the project does not exist yet. If the project opens, it exists: skip to Part 4, after checking that it is **Private** and empty or holding only commits from GitHub (a README, or a commit adding `.gitlab-ci.yml`, makes the first sync fail; see "If something goes wrong").
2. Select **Create new** (**+**), then **New project/repository**, then **Create blank project**.
3. Fill in:
    - **Project name:** the GitHub repo's name, for example `russetleaf-docs`
    - **Project URL:** choose the `russetleaf` group from the namespace list; the **Project slug** next to it stays the same as the name (a check on the screen: GitLab's page names the field, not how its namespace list looks)
    - **Project deployment target (optional):** **No deployment planned**, or left empty; the mirror is a backup and nothing deploys from it
    - **Visibility Level:** **Private**
    - **Initialize repository with a README:** cleared, so the project starts empty and the first sync pushes the full history
    - **Enable Static Application Security Testing (SAST)** and **Enable Secret Detection:** both cleared. Either adds a commit with a `.gitlab-ci.yml` file to the project, so the mirror would hold a commit GitHub does not have, and every sync would then be refused as not a fast-forward (the workflow never force-pushes). The repos' scans run on GitHub
4. Select **Create project**. Expected (a check on the screen): the new project's page at `https://gitlab.com/russetleaf/<repo>`, showing an empty repository with instructions for pushing to it, and no files.

## Part 4: Create the token (for each repo)

The workflow pushes with a **fine-grained personal access token** of the operator's account, one per repo, limited to that one project and to pushing code. GitLab.com offers project access tokens only on its paid tiers, and a legacy personal access token with `write_repository` could push to every project the account can reach.

1. Select the avatar in the upper-right corner, then **Edit profile**.
2. In the left sidebar, select **Access → Personal access tokens**.
3. From the **Generate token** list, select **Fine-grained token**, and fill in:
    - **Name:** the repo's name
    - **Description:** `PAT for GitHub backups`
    - **Expiration date:** one year from today (GitLab's maximum, and its default when the field is left empty); the token expires at midnight UTC on that date
    <!-- vale off -->
    <!-- The option's label on GitLab's screen uses "I". -->
4. Under **Group and project access**, select **Only specific groups or projects I have access to**, and add the mirror project only, for example `russetleaf/russetleaf-docs` (a check on the screen: the labels are those the screen showed on 2026-11-29, which GitLab's [fine-grained personal access tokens](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/) page may word differently; where they differ, follow the screen and fix this step).
    <!-- vale on -->
5. Under **Add resource permissions**, on the **Group and project** tab, select the **Repository** checkbox; the **Code** permission then appears under it: choose **Push** for it. Select nothing else: pushing over HTTPS needs only this permission. (A check on the screen, as in step 4.)
6. Select **Generate token**, and copy the token at once into a new Bitwarden **Login** item named `GitLab russetleaf/<repo> - personal access token` (for example `GitLab russetleaf/russetleaf-gitops - personal access token`): GitLab does not show it again. Paste the token in the item's **Password** field, leave **Username** empty, and write the token's expiry date (step 3's **Expiration date**, as `YYYY-MM-DD`) in its **Notes**; the credential inventory (step 4.2) lists it for renewal. Select **Save**.
7. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)) in a terminal. First check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then, with the repo's name in place of `<repo>` in the first line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='GitLab russetleaf/<repo> - personal access token'
    bw sync
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
    pat="$(bw get password "${n}")" && [ -n "${pat}" ] \
      && printf 'PRIVATE-TOKEN: %s\n' "${pat}" \
        | curl -s -o /dev/null -w 'Token: HTTP %{http_code}\n' https://gitlab.com/api/v4/personal_access_tokens/self --header @-
    unset pat n
    ```

    Expected: `Syncing complete.`, then `1 item(s) named GitLab russetleaf/<repo> - personal access token`, then `password: set` and `notes: set`; then `Token: HTTP 403`: GitLab accepts the token but, since its only permission is pushing code, refuses to describe it (`insufficient_granular_scope`); `HTTP 401` means the item holds a wrong value. The first mirror run, in Part 6, step 1, shows that it **works** for pushing. The CLI stays unlocked for Part 5, in the same terminal; Part 5, step 3 locks it.

## Part 5: Give the workflow its secrets (for each repo)

The secrets are kept in a GitHub **environment** named `gitlab-sync`, which only `main` can use, not in the repo's own secrets: a workflow run from any other branch, including one a pull request changes, cannot read the GitLab token. The workflow's job names the environment with `deployment: false`, so its runs record no deployment, and post nothing to `#rl-deploys`.

| Secret | Value |
|---|---|
| `GITLAB_URL` | The mirror's HTTPS URL, `https://gitlab.com/russetleaf/<repo>.git` |
| `GITLAB_USERNAME` | The operator's GitLab username |
| `GITLAB_PAT` | The token from Part 4 |

The GitHub steps of this part are made in the browser, signed in on `https://github.com` as the operator's personal GitHub account, which owns the organization: the operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D). If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN).

1. **Check the Bitwarden CLI** in the project's data folder (read-only):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

2. **For each repository, create the environment and add its three secrets,** in one pass, for `russetleaf-docs`, then `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`, finishing one repository before starting the next. First the environment, limited to `main`, in the browser ([managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)):

    1. Open the repository's main page, `https://github.com/russetleaf/<repo>` (for example `https://github.com/russetleaf/russetleaf-docs`); under the repository name, click **Settings**; in the left sidebar, click **Environments**. **Expected:** the **Environments** page. If it already lists `gitlab-sync`, click it and go on with sub-step 3.
    2. Click **New environment**, type the name `gitlab-sync`, and click **Configure environment**. **Expected:** the environment's page, with its protection rules.
    3. In the **Deployment branches** dropdown (the screen may label it **Deployment branches and tags**: an on-screen check), select **Selected branches and tags**. Click **Add deployment branch or tag rule**; in the **Ref type** dropdown, click **Branch**; type the name pattern `main`; click **Add rule**. Add no reviewer. **Expected:** after a reload, the page lists one rule, the branch `main`, and no required reviewer.
    4. Then the three secrets ([using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)). The URL and the username are not credentials, so they are typed in the browser; the token is not. First the URL, on the same environment's page (`https://github.com/russetleaf/<repo>` → **Settings** → **Environments** → `gitlab-sync`): under **Environment secrets**, click **Add environment secret** (GitHub's environments page names this button **Add environment secret** and its secrets page **Add secret**: an on-screen check). In the **Name** box, type `GITLAB_URL`; in the value box, type `https://gitlab.com/russetleaf/<repo>.git`, with the repository's own name (for example `https://gitlab.com/russetleaf/russetleaf-docs.git`); click **Add secret**. **Expected:** `GITLAB_URL` listed under **Environment secrets**.
    5. Then the username: click **Add environment secret** again. In the **Name** box, type `GITLAB_USERNAME`; in the value box, type the GitLab username, the **Username** of the Bitwarden item `GitLab personal - operator login`; click **Add secret**. **Expected:** `GITLAB_USERNAME` listed under **Environment secrets**, beside `GITLAB_URL`.

    Then the token, read from its Bitwarden item and checked before it is sent: without the data folder or an unlocked vault, `bw` prints nothing, and `gh` would save an empty token. **Pending merge-gate 2026-12-31 decision 1** ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132)): this block passes a secret value to `gh` and still runs it with the operator's own sign-in; it stays as it is until that decision settles how a by-hand `gh` job in `rl-operator` receives a value that must not be shown, and is not handed over before then. The block sets `repo` and the data folder itself, since a logged block's variables do not reach the next one:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    repo=russetleaf-docs     # then russetleaf-gitops, russetleaf-infra, russetleaf-wordpress
    bw sync      # the CLI's copy of the vault does not include items added since its last sync
    pat="$(bw get password "GitLab russetleaf/${repo} - personal access token")" && [ -n "${pat}" ] \
      && printf '%s' "${pat}" | gh secret set GITLAB_PAT --env gitlab-sync -R "russetleaf/${repo}" \
      && echo "GITLAB_PAT set" || echo "GITLAB_PAT not set: check the CLI's data folder and unlock"
    unset pat
    ```

    Expected: `Syncing complete.`, then `GITLAB_PAT set`. `GITLAB_PAT not set` means the vault is locked or the item is missing: nothing was saved. Then reload the environment's page in the browser. **Expected:** under **Environment secrets**, three secrets, `GITLAB_PAT`, `GITLAB_URL` and `GITLAB_USERNAME`, each updated today (how the list shows them is an on-screen check: GitHub's page names the section only). Then go back to sub-step 1 for the next repository, with its name in place of `<repo>` and in the block's `repo=` line.

3. **Lock the CLI** once every repo is done, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    Expected: `Your vault is locked.`

## Part 6: Test the mirror

1. On the GitHub repo's main page (for example `https://github.com/russetleaf/russetleaf-docs`), select **Actions** under the repository's name; in the left sidebar, select the `gitlab-sync` workflow; above the list of runs, select **Run workflow**; in the **Branch** dropdown, choose `main`; then select the **Run workflow** button below it (steps from GitHub's [manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)). Expected: a new run of `gitlab-sync` appears at the top of the list, and ends with a green check.
2. When the run succeeds, open the GitLab project: its `main` branch shows the same latest commit as GitHub.
3. **Check that `main` refuses force-pushes.** GitLab protects a project's default branch when it is created, with no force-pushes allowed. In the GitLab project, select **Settings → Repository**, expand **Branch rules**, and select **View details** next to `main`. Under **Protect branch**, **Allowed to merge** and **Allowed to push and merge** both show **Maintainers**, and **Allowed to force push** is off. Leave it off. Together with the workflow, which never force-pushes (the `gitlab-sync` action's `force_push` input stays at its default, `false`), this keeps a rewrite of `main` on GitHub, by mistake or by an attacker, from overwriting the mirror's history: the sync fails instead, and the failed run is the alert.

## Checks

The mirror part of the step 1.1 test:

- [ ] The `russetleaf` group and each mirror project are **Private**.
- [ ] **Emails** lists `<name>@russetleaf.dev` as verified. Once GitLab keeps the per-group setting ([improvement I1-8](../improvements.md)), **Preferences → Notifications** shows it for the `russetleaf` group.
- [ ] A push to `main` on GitHub appears in the GitLab mirror within minutes, and the `gitlab-sync` run succeeds.
- [ ] In each mirror, the **Branch rules** for `main` show **Maintainers** for **Allowed to merge** and **Allowed to push and merge**, with **Allowed to force push** off, and the workflow sets no `force_push` input.
- [ ] In each repo, the environment `gitlab-sync` (`https://github.com/russetleaf/<repo>` → **Settings** → **Environments** → `gitlab-sync`) lists `GITLAB_PAT`, `GITLAB_URL` and `GITLAB_USERNAME` under **Environment secrets**, and only the branch `main` under its deployment branches; and the repository's **Settings** → in the sidebar's "Security and quality" section, **Secrets and variables** → **Actions** → the **Secrets** tab lists none of the three under its repository secrets (the page also lists environment secrets, as [using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) says, so each must show under `gitlab-sync` only: an on-screen check).
- [ ] Each token is a fine-grained token limited to its one mirror project, with only **Repository → Code: Push**; it is in its Bitwarden item, `GitLab russetleaf/<repo> - personal access token`, with its expiry recorded.

## If something goes wrong

- **The workflow fails to authenticate:** the token has expired or been revoked. Create a new one (Part 4), replace `GITLAB_PAT` (Part 5), and run the workflow again.
- **The run fails with "gitlab_url is not set" or fails to authenticate right after a secret was set:** a secret is missing from the `gitlab-sync` environment, or was saved empty (`bw` printed nothing). Set it again as in Part 5, step 2, whose block for the token checks it first.
- **The job fails with a message that the branch is not allowed to deploy to `gitlab-sync`:** the workflow ran from a branch other than `main`. Run it from `main`; the environment allows nothing else, by design.
- **The push is refused with HTTP 403:** the token lacks **Repository → Code: Push** on that project, or the operator's account has lost its role in the project. Check both, then run the workflow again.
- **The push is rejected on the first sync:** the GitLab project is not empty. Check that it was created without a README, SAST or Secret Detection; if it was not, delete the project and create it again empty (Part 3).
- **The push is rejected later, as not a fast-forward:** `main` on GitHub no longer contains the commit at the top of the mirror, so its history has been rewritten. Treat it as a possible incident: find out who rewrote it and why before anything else. Only if the rewrite was deliberate, turn on **Allowed to force push** for `main` in the mirror, run the workflow once with `force_push` set, and turn the toggle off again; otherwise restore `main` on GitHub from the mirror.
- **GitHub is lost:** restore the repos from their mirrors, as in the [disaster recovery plan](../disaster-recovery.md).

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitLab: ["Groups"](https://docs.gitlab.com/user/group/), checked 2026-11-13
- GitLab: ["Project and group visibility"](https://docs.gitlab.com/user/public_access/) (**Naming, description, visibility**, **Visibility level**), checked 2026-12-29
- GitHub: ["Manually running a workflow"](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) (**Actions**, **Run workflow**, the **Branch** dropdown), checked 2026-12-29
- GitLab: ["User account"](https://docs.gitlab.com/user/profile/) (adding a secondary email), checked 2026-11-13
- GitLab: ["Notification emails"](https://docs.gitlab.com/user/profile/notifications/) (an email address per group), checked 2026-11-13
- GitLab: ["Notification settings API"](https://docs.gitlab.com/api/notification_settings/) (`notification_email` is global only; the group endpoints take a level), checked 2026-11-13
- GitLab: ["Create a project"](https://docs.gitlab.com/user/project/) (the SAST and Secret Detection options), checked 2026-11-29
- GitLab: ["Fine-grained personal access tokens"](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/), checked 2026-11-29
- GitLab: ["Fine-grained permissions for Git and other operations"](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens_other/) (Git over HTTPS: Code, Push), checked 2026-11-29
- GitLab: ["Project access tokens"](https://docs.gitlab.com/user/project/settings/project_access_tokens/), checked 2026-11-13
- GitLab: ["Protected branches"](https://docs.gitlab.com/user/project/repository/branches/protected/) (**Branch rules**, **Allowed to force push**), checked 2026-11-16
- GitLab: ["Default branch"](https://docs.gitlab.com/user/project/repository/branches/default/) (the default branch is protected against force-pushes, "Fully protected" by default), checked 2026-11-16
- GitLab: ["Manage projects"](https://docs.gitlab.com/user/project/working_with_projects/), checked 2026-11-13
- GitHub: ["kujov/gitlab-sync"](https://github.com/kujov/gitlab-sync) (the sync action's README: the secrets and their format; its `action.yml` at the pinned commit runs `git push` with `--force` only when `force_push` is `true`), checked 2026-11-16
- GitHub: ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), ["Using environments without deployments"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/control-deployments#using-environments-without-deployments) and the REST API for [environments](https://docs.github.com/en/rest/deployments/environments) and [deployment branch policies](https://docs.github.com/en/rest/deployments/branch-policies), checked 2026-11-30; "Managing environments for deployment" (**New environment**, **Configure environment**, **Selected branches and tags**, **Add deployment branch or tag rule**, **Add environment secret**) checked again 2026-12-31
- GitHub: ["Using secrets in GitHub Actions"](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) (environment secrets in the browser), checked 2026-12-31
