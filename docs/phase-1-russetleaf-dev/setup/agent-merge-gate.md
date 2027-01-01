# Setup guide: the agent merge gate

The step-by-step procedure for the merge gate of decision brief 259, option D (answered by the operator on 2026-12-30): background coding agents open, edit and merge pull requests as the GitHub App `russetleaf-agent-push`, never through the operator's `gh` sign-in, and a required check, `merge-gate`, refuses the merge of a production change until the operator has approved the pull request's head commit. It covers adding the App's new permissions and approving them on the installation, giving the OpenTofu Apps the organization permission **Variables** and setting the operator's numeric GitHub user ID as the organization Actions variable `MERGE_GATE_APPROVER`, installing the workstation account `rl-operator` and the root-owned `/usr/bin/gh`, turning the agents' App on for pull requests, signing the operator's own account out of `gh`, and, last, applying the `merge-gate` rulesets. The design, with the operator's answers of 2026-12-30 to its decisions 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 and 13, is in the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md); the parts built so far are the check ([pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924)), the agents' `gh` wrapper `rl-agent-gh` and the guard hook's refusal ([pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926)), the account `rl-operator` and the root-owned `gh` ([pull request #995](https://github.com/russetleaf/russetleaf-docs/pull/995)), and the rulesets and the approver variable ([`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202)).

Once this guide is done, the operator keeps no `gh` sign-in for routine work (decision 11, answered D): approvals and production merges are made on `https://github.com` in the browser, behind the operator's security-key sign-in, and the account `rl-operator` is used only for rare by-hand `gh` jobs, signed in with `gh auth login --web` at the start and out with `gh auth logout` at the end, nothing stored (Part 7).

> [!IMPORTANT]
> This guide was written on 2026-12-30 from GitHub's documentation read that day with WebFetch, and the verifier checked its click paths and commands the same day ([pull request #1012](https://github.com/russetleaf/russetleaf-docs/pull/1012) holds the fixes). The account name `rl-operator` follows the [naming standard](../../standards/naming.md#the-workstation)'s rule, approved in decision 17, answered A on 2026-12-30 ([pull request #1029](https://github.com/russetleaf/russetleaf-docs/pull/1029)).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** which owns the `russetleaf` organization ([GitHub organization setup guide](github-organization.md)), signed in on `https://github.com` in the browser, with a YubiKey. GitHub may ask to confirm access (its **sudo mode**) before an App's settings are saved; GitHub's pages do not say whether it does, so this is checked on the screen: choose the security key, touch the YubiKey (no PIN); if GitHub asks for the account's password instead, it is in the Bitwarden item `GitHub personal - operator login`.
- **The GitHub CLI** signed in as the operator in the operator's own account, for Parts 1 to 6 only (Part 7 signs it out), with the `repo` scope, to read repository variables, and the `admin:org` scope, which Part 1, step 2 and steps 2 and 6 of Part 4's **Apply the variable** need to read the organization's plan and its Actions variable: "OAuth tokens and personal access tokens (classic) need the admin:org scope to use this endpoint." ([get an organization variable](https://docs.github.com/en/rest/actions/variables#get-an-organization-variable)). No step after Part 4 needs `admin:org`.
- **The App `russetleaf-agent-push`,** created, installed and checked by Parts 1 to 7 of the [agent push App setup guide](agent-push-app.md).
- **For Part 4:** the OpenTofu Apps `russetleaf-opentofu-read` and `russetleaf-opentofu`, created and installed by [Part 13 of the GitHub organization setup guide](github-organization.md#part-13-the-opentofu-apps-step-24); Part 4 gives them the organization permission **Variables** that the resource setting `MERGE_GATE_APPROVER` needs (decision 13, answered A).
- **For Part 5:** [pull request #995](https://github.com/russetleaf/russetleaf-docs/pull/995) (the account `rl-operator` and the root-owned `gh`) and [pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926) (`rl-agent-gh` and its installer) merged to `main` in `russetleaf-docs`.
- **For Part 8:** the `merge-gate` workflow (`.github/workflows/merge-gate.yml`, pushed by the operator over SSH, since agent pushes refuse workflow files) on `main` in each of the five repositories the ruleset covers (`russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-llm-summarizer`, `russetleaf-wordpress`; decision 9, answered A), running the check with `--operator-prs pass`; the check of [pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924) merged; and each repository's list of production paths, `.github/merge-gate-paths.txt` (decision 6, answered A), on `main`, the list in `russetleaf-docs` with the agents' configuration paths `/.claude/settings.json` and `/.claude/agents/` (decision 12, answered A). A required check whose workflow is not on `main` never reports, so every merge would wait on it. The review workflow `.github/workflows/merge-gate-rerun.yml` ([I1-230](../improvements.md#the-list), answered B), which re-runs the check after an approval, is not a required check, so Part 8 does not wait for it; without it, the by-hand re-run in **Checks** applies.

Names used in this guide, from the [naming standard](../../standards/naming.md):

| Thing | Name |
|---|---|
| The agents' App for pull requests | `russetleaf-agent-push` (the existing App; decision 3, answered A) |
| The Actions variable that names the approver | `MERGE_GATE_APPROVER`: an organization variable of `russetleaf`, visible to all its repositories, set by OpenTofu in `russetleaf-infra/envs/github` (decision 7, answered A) |
| The required check, and its ruleset | `merge-gate` (the ruleset, and the check's context in `russetleaf-docs`, where the workflow runs directly); `merge-gate / merge-gate` (the check's context in the other four repositories, which call the workflow from a job `merge-gate`, a called workflow's check run being reported under the caller's job name and the called job's name, joined by a slash; GitHub does not document this name) |
| The OpenTofu variable that creates the `merge-gate` rulesets | `merge_gate_operator_path_ready` (in `russetleaf-infra/envs/github`, false by default) |
| The marker that turns the agents' App on for pull requests | `~/.config/russetleaf/agent-app-in-force` |
| The workstation user account for rare by-hand `gh` jobs | `rl-operator` (decision 2, answered A; named by the [naming standard](../../standards/naming.md#the-workstation)'s rule `rl-<role>`, decision 17, answered A) |
| The root-owned `gh` | `/usr/bin/gh` (decision 2, answered A) |

**No Bitwarden item** is created by this guide: the operator's user ID is not secret, the App's private key stays in the GNOME keyring item the agent push App guide created, and `rl-operator` has no password and stores no token (decision 11, answered D).

## Part 1: Check first

Read-only: the signed-in account owns the organization, the agents' App and its installation are as the agent push App guide left them, and no variable is set yet.

1. **Check the installation in the browser** ([reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)): go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**; next to `russetleaf`, click **Settings**; in the sidebar, under **Third-party Access**, click **Installed GitHub Apps** (GitHub's docs call it GitHub Apps); next to `russetleaf-agent-push`, click **Configure**. **Expected:** the installation's page, with its **Permissions** listing read and write access to code (**Contents**) and read access to metadata, and nothing else (GitHub's page says only "Under "Permissions," review the permissions"; the wording of each line is an on-screen check), and, under its repository access, **Only select repositories** selected (the label [installing your own GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app) gives), with the five repositories the agent push App guide selected (`russetleaf-agent-state`, `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress`), and `russetleaf-llm-summarizer` once Part 4, step 7 of **Apply the variable** has added it. If the page lists every permission Part 2 adds, Parts 2 and 3, step 2 are done: go on with Part 4, which adds the summarizer after the apply that creates its rulesets. If the page lists any other permission, or any other repository, stop: the App differs from the agent push App guide. <!-- style: allow -->
2. **Check the account and the variables:**

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    me="$(gh api user --jq .login)"
    gh api "orgs/russetleaf/memberships/${me}" --jq '"russetleaf role: \(.role)"'
    printf 'organization: '; gh variable get MERGE_GATE_APPROVER --org russetleaf 2>&1
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-llm-summarizer russetleaf-wordpress; do
      printf '%s: ' "${repo}"; gh variable get MERGE_GATE_APPROVER -R "russetleaf/${repo}" 2>&1
    done
    ```

    **Expected:** signed in as the operator's account, with `admin:org` and `repo` among the token's scopes (if not, run `gh auth refresh -s admin:org,repo`, which opens the browser for GitHub's device sign-in); `russetleaf role: admin`; and, for the organization and each of the five repositories, an error that the variable is not found. If the organization already has the variable, OpenTofu's create in Part 4 fails, so stop and bring it to the agent; if a repository has it, it would override the organization variable, and step 6 of Part 4's **Apply the variable** has it deleted.

## Part 2: Add the app's permissions

The App `russetleaf-agent-push` keeps **Contents: Read and write** and **Metadata: Read-only**, and gains exactly these, nothing else:

| Section | Permission | Access | Decision | What uses it ([permissions required for GitHub Apps](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)) |
|---|---|---|---|---|
| **Repository permissions** | **Actions** | **Read-only** | 10 (A) | `gh run list`, `gh run view --log-failed` (`GET /repos/{owner}/{repo}/actions/runs`) |
| **Repository permissions** | **Checks** | **Read-only** | 4 (B) | `gh pr checks`, and `rl-agent-gh`'s wait for checks before a merge (`GET /repos/{owner}/{repo}/commits/{ref}/check-runs`) |
| **Repository permissions** | **Commit statuses** | **Read-only** | 10 (A) | `gh pr checks` and the `statusCheckRollup` field (`GET /repos/{owner}/{repo}/commits/{ref}/status`) |
| **Repository permissions** | **Issues** | **Read-only** | 10 (A) | `gh issue list`, `tools/progress_report.py`, the `tools/plan_to_issues.py` dry run (`GET /repos/{owner}/{repo}/issues`) |
| **Repository permissions** | **Pull requests** | **Read and write** | 4 (B) | `gh pr create`, `gh pr edit`, `gh pr comment`, `gh pr list`, `gh pr view` (`POST /repos/{owner}/{repo}/pulls`, `PATCH /repos/{owner}/{repo}/pulls/{pull_number}`) |
| **Organization permissions** | **Projects** | **Read-only** | 10 (A) | the `tools/plan_to_issues.py --project` dry run (`GET /orgs/{org}/projectsV2`) |

The App never holds **Checks** or **Commit statuses** write, so it cannot set the required check that judges its own pull requests. Merging needs no new permission: GitHub lists `PUT /repos/{owner}/{repo}/pulls/{pull_number}/merge` under **Contents**, write, which the App holds. Opening a pull request also reads the base repository's default branch, which a private repository files under **Contents** read, also held, so the `pr create` token asks for it too (the spec's decision 4, Update of 2026-12-30). Each token `rl-agent-gh` mints is limited to one repository and to the permissions that one call needs, and `rl-agent-push`'s push token keeps **Contents** alone. This widens decision 2 of the [agent push credential spec](../../specs/phase-1/agent-push-credential.md), which carries an Update for decisions 4 and 10.

GitHub's page: [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration) ("select either "Read-only," "Read and write," or "No access" from the dropdown").

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** to the right of `russetleaf`. **Expected:** the organization's settings page, with **russetleaf** at the top of the left sidebar and **Developer settings** listed in it. <!-- style: allow -->
2. In the left sidebar, click **Developer settings**, then **Registered GitHub Apps**, then **Edit** to the right of `russetleaf-agent-push`. **Expected:** the App's settings page.
3. In the GitHub Apps settings sidebar, click **Permissions & events**. **Expected:** the sections **Repository permissions**, **Organization permissions** and **Account permissions**. Read-only check, on this screen: under **Repository permissions**, **Contents** shows **Read and write** and **Metadata** shows **Read-only**, and every other entry, in every section, shows **No access**; if not, stop, since the App differs from the agent push App guide.
4. Under **Repository permissions**, select, in the dropdown next to each:
    - **Actions:** **Read-only**
    - **Checks:** **Read-only**
    - **Commit statuses:** **Read-only**
    - **Issues:** **Read-only**
    - **Pull requests:** **Read and write**

    Leave every other repository permission as it is. **Expected:** those five dropdowns show the values above, **Contents** still shows **Read and write**, **Metadata** **Read-only**, and every other repository permission **No access**; nothing is saved yet.

5. Under **Organization permissions**, in the dropdown next to **Projects**, select **Read-only** (GitHub's API page names it "Organization permissions for "Projects""; the label on the screen is checked here). Leave every other organization permission and every account permission at **No access**. **Expected:** **Projects** shows **Read-only**, and every other entry under **Organization permissions** and **Account permissions** shows **No access**; nothing is saved yet.
6. Under **Add a note to users** (GitHub calls it optional), enter: `Agents open, edit and merge pull requests, and read checks, runs, issues and the project board, as this App (decision brief 259, option D).` **Expected:** the box shows exactly that sentence, and the **Save changes** button is at the bottom of the page.
7. Click **Save changes**. **Expected:** the page saves (GitHub's page does not describe the message shown; check on the screen), and the six permissions show the values of steps 4 and 5. The installation keeps its old permissions until Part 3: "Updated permissions won't take effect on an installation or user authorization until the new permissions are approved."
8. **Check that the approval email reached the owner's address.** "GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions" ([modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)). Open the mailbox of the operator's personal GitHub account's primary email address (listed at `https://github.com/settings/emails`), and look in the inbox and the spam folder for GitHub's message about the permission request of `russetleaf-agent-push`. GitHub's page gives neither its sender nor its subject, so check on the screen. **Expected:** one message naming `russetleaf-agent-push` and the new permissions, with a link to review the request. If none arrives within about 15 minutes, check the address at `https://github.com/settings/emails` and the email settings at `https://github.com/settings/notifications`, and approve from the installation's page (Part 3) meanwhile.

## Part 3: Approve the new permissions on the installation

A new permission takes effect on an installation only once the installation's account approves it: "each account where the app is installed will need to approve the new permissions", and "GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions" ([modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)).

GitHub's pages: [approving updated permissions for a GitHub App](https://docs.github.com/en/apps/using-github-apps/approving-updated-permissions-for-a-github-app) and [reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps). Neither page gives the steps or the labels of the approval for an organization's installation, so the labels in step 2 are checks on the screen.

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** next to `russetleaf`. In the sidebar, under **Third-party Access**, click **Installed GitHub Apps**, then **Configure** next to `russetleaf-agent-push`. **Expected:** the installation's page, with its **Permissions** listed. <!-- style: allow -->
2. On that **Configure** page, under **Permissions**, find the request for the new permissions (it may also be reached from the link in GitHub's email, sent to the organization owner's address). GitHub does not document the request; the operator confirmed this flow on 2026-12-30, so check its labels on the screen: the request lists exactly the six permissions of Part 2 (**Actions**, **Checks**, **Commit statuses** and **Issues** read-only, **Pull requests** read and write, and the organization's **Projects** read-only) and has a button to accept them. Click that button. **Expected:** the installation's **Permissions** list read and write access to pull requests and read access to actions, checks, commit statuses, issues and the organization's projects, besides the contents and metadata it held. If the request names any other permission, or any write access other than pull requests, stop and do not accept it: the App's registration differs from Part 2.
3. **Check the email against the request:** open the link in the message found in Part 2, step 8. **Expected:** it opens the same installation's request, now accepted or no longer pending (GitHub does not document that page; check on the screen), which shows that GitHub's requests for this App's permissions reach the owner's address. If Part 2, step 8 found no message, fix the address or the email settings before going on, since later permission requests for the App would go unseen.
4. **Check the push token is unchanged,** in the operator's own terminal (the installation's permissions were checked on its page in step 2):

    ```bash
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      python3 -I ~/GitHub/russetleaf-docs/tools/agent_push_token.py check --repository "${repo}"
    done
    ```

    **Expected:** for each of the five repositories, `Minted a token for <repository>, expiring <time>` followed by `Revoked it`: the push token still asks for Contents write only, so `rl-agent-push` is unchanged. `russetleaf-llm-summarizer` is added to the installation only in Part 4, step 7 of **Apply the variable**, once the apply has created its rulesets, so the App never reaches a repository without them.

## Part 4: Set `MERGE_GATE_APPROVER`

<!-- vale off -->
<!-- GitHub's naming rule, quoted word for word, names the reserved prefix in capitals. -->
The `merge-gate` check reads the approver as a numeric GitHub user ID only, from the Actions variable `MERGE_GATE_APPROVER` (the workflow reads `vars.MERGE_GATE_APPROVER`, which an organization variable or a repository variable of that name both supply), and refuses a login; a missing or non-numeric value makes every production merge fail closed ([pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924)). A login can be renamed and then taken by another account; the numeric ID cannot. The ID comes from GitHub's API for the signed-in account, `GET /user` ([get the authenticated user](https://docs.github.com/en/rest/users/users#get-the-authenticated-user)), whose `id` is an integer. The variable reaches every repository of the organization, the five whose `merge-gate` workflow reads it among them. Its name follows GitHub's rules for configuration variables: "Can only contain alphanumeric characters (`[a-z]`, `[A-Z]`, `[0-9]`) or underscores (`_`)" and "Must not start with the `GITHUB_` prefix" ([variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)).
<!-- vale on -->

The variable is set by OpenTofu (decision 7, answered A): [`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202) adds, in `envs/github/actions.tf`, the resource `github_actions_organization_variable.merge_gate_approver`, with `variable_name = "MERGE_GATE_APPROVER"`, `visibility = "all"` and the value `local.operator_github_id`, the same ID as the environments' required reviewer. Only an organization owner can change an organization variable, and a change made on the screen is drift. The same apply creates no `merge-gate` ruleset, since `merge_gate_operator_path_ready` stays false until Part 8, and gives the agents' App no entry on `main-updates` outside `russetleaf-agent-state`: under decision 5, answered A on 2026-12-30, the App is `exempt` on `main-updates` in the four public repositories only, never in `russetleaf-llm-summarizer`, which gets the rulesets `main` and `merge-gate` without the exemption, and that entry is created only after the `merge-gate` ruleset, by the same variable (Part 8; `russetleaf-infra` pull request #202 at commit `9d54548c`). GitHub's [variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables): "If a variable with the same name exists at multiple levels, the variable at the lowest level takes precedence." So a repository variable named `MERGE_GATE_APPROVER` would override the organization's; step 6 of **Apply the variable** checks that none exists.

> [!NOTE]
> The OpenTofu resource (`github_actions_organization_variable` and its arguments) is checked only against Pulumi's bridged documentation of the GitHub provider, pending a check against the provider's own documentation for version 6.13.0.

### Give the OpenTofu apps the variables permission

The resource needs the organization permission **Variables** on the OpenTofu Apps of the [GitHub organization setup guide](github-organization.md#part-13-the-opentofu-apps-step-24), which they did not hold (decision 13, answered A on 2026-12-30): **Read-only** on `russetleaf-opentofu-read`, whose token the plans and the weekly drift check use, and **Read and write** on `russetleaf-opentofu`, whose token only the apply uses. GitHub lists `GET /orgs/{org}/actions/variables/{name}` under "Organization permissions for "Variables"" as read, and `POST /orgs/{org}/actions/variables` and `PATCH` and `DELETE` on `/orgs/{org}/actions/variables/{name}` as write ([permissions required for GitHub Apps](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)). Until both installations hold it, the apply cannot create the variable. These steps use the click paths of Parts 2 and 3; GitHub's pages: [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration) and [approving updated permissions for a GitHub App](https://docs.github.com/en/apps/using-github-apps/approving-updated-permissions-for-a-github-app).

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** to the right of `russetleaf`; in the left sidebar, click **Developer settings**, then **Registered GitHub Apps**, then **Edit** to the right of `russetleaf-opentofu-read`; in the GitHub Apps settings sidebar, click **Permissions & events**. **Expected:** the sections **Repository permissions**, **Organization permissions** and **Account permissions**. Read-only check, on this screen: under **Repository permissions**, **Actions**, **Administration** and **Metadata** show **Read-only**; under **Organization permissions**, **Administration** shows **Read-only**; every other entry shows **No access**. If not, stop: the App differs from the GitHub organization setup guide. <!-- style: allow -->
2. Under **Organization permissions**, in the dropdown next to **Variables**, select **Read-only** (GitHub's API page names it "Organization permissions for "Variables""; the label on the screen is checked here). Leave every other permission as it is. Under **Add a note to users**, enter: `OpenTofu reads the organization's Actions variables in plans (agent merge gate, decision 13).` Click **Save changes**. **Expected:** the page saves, and **Variables** shows **Read-only** under **Organization permissions**, with every other entry as step 1 found it.
3. Repeat steps 1 and 2 for `russetleaf-opentofu`, with **Read and write** in place of **Read-only** for **Variables**, and the note `OpenTofu sets the organization's Actions variables in applies (agent merge gate, decision 13).` **Expected:** in step 1's check, **Administration** shows **Read and write** in both sections, and the other entries as for `russetleaf-opentofu-read`; after saving, **Variables** shows **Read and write**.
4. **Approve the new permission on each installation:** go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** next to `russetleaf`; in the sidebar, under **Third-party Access**, click **Installed GitHub Apps**, then **Configure** next to `russetleaf-opentofu-read`. On that **Configure** page, under **Permissions**, find the request for the new permission. GitHub does not document the request; the operator confirmed this flow on 2026-12-30, so check its labels on the screen: the request lists only the organization's **Variables**, read-only, and has a button to accept it. Click that button. Then do the same for `russetleaf-opentofu`, whose request names only **Variables**, read and write. **Expected:** each installation's **Permissions** list access to the organization's variables (read for `russetleaf-opentofu-read`, read and write for `russetleaf-opentofu`) besides what it held. If a request names any other permission, stop and do not accept it. GitHub also emails each request to the address checked in Part 2, step 8. <!-- style: allow -->

### Apply the variable

1. **Find the numeric user ID** (read-only):

    ```bash
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `login:` and the operator's own login (if another account is shown, stop and sign the GitHub CLI in as the operator with `gh auth login`), then `id:` and a number, the `operator_github_id` of `envs/github/actions.tf`.

2. **Check the organization's plan** (read-only). The organization is on GitHub Team, bought on 2026-12-28 ([step 5.5 spec](../../specs/phase-1/5.5-self-hosted-runners.md)), and an organization variable needs it: "Organization-level secrets and variables are not accessible by private repositories for GitHub Free." ([use variables](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables)). Reading the organization's plan needs a token with the `admin:org` scope:

    ```bash
    gh api orgs/russetleaf --jq .plan.name
    ```

    **Expected:** `team`. If it prints `free`, stop: a private repository would not read the organization variable, and every production merge there would fail closed. If it prints nothing, run `gh auth refresh -s admin:org`, which opens the browser for GitHub's device sign-in, and run the command again.

3. **Read the plan** (read-only): open `https://github.com/russetleaf/russetleaf-infra/pull/202`, click the **Checks** tab, click the `plan-github` job, and read its summary. **Expected:** the plan adds one `github_actions_organization_variable.merge_gate_approver` with `variable_name = "MERGE_GATE_APPROVER"`, `value` equal to the `id:` number of step 1, and `visibility = "all"`; for `russetleaf-llm-summarizer` (decision 9, answered A), it adds `github_repository_ruleset.main`, with the required checks `bash / bash`, `docs / docs`, `python-audit`, `python-lint`, `python-test`, `security / checkov`, `security / gitleaks` and `security / zizmor` and no bypass actor, and the agent push rulesets `github_repository_ruleset.agent_branches`, `agent_branch_rules`, `main_updates` and `tags`, none naming Renovate; it creates no `github_repository_ruleset.merge_gate` and changes no other repository's `main-updates` ruleset. If the plan has anything else, or a different value or visibility, stop: the pull request differs from decision 7's answer. If `plan-github` fails, its log names the missing variable or permission.
4. **Merge the pull request,** once both installations hold **Variables** (above), on the same page: scroll down to the bottom of the pull request; click the merge dropdown, select **Squash and merge**, click **Squash and merge**, type a commit message or accept the default message if prompted; if the operator is the pull request's author and the account has more than one verified email address, click the email address drop-down menu (for a squash merge GitHub shows it only to the pull request's author, so for an agent's pull request it does not appear) and select the address to use as the Git author email address; then click **Confirm squash and merge** ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)). **Expected:** the pull request shows **Merged**, and `https://github.com/russetleaf/russetleaf-infra/actions/workflows/opentofu-apply.yml` lists an `opentofu-apply` run waiting.
5. **Approve the apply** ([reviewing deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments)): open the waiting `opentofu-apply` run from `https://github.com/russetleaf/russetleaf-infra/actions/workflows/opentofu-apply.yml`; on the review notification, click **Review deployments**; select the environment `apply`; click **Approve and deploy**. **Expected:** the job `apply-github` runs and finishes with a green check. An `opentofu-apply` run left waiting for approval holds the apply lock (the workflow's `concurrency` group, with `cancel-in-progress: false`), so a run for this merge queues behind any older run still waiting; if the list shows an older waiting run, bring it to the agent before approving anything, since approving it makes the next saved plan stale ([I1-228](../improvements.md)).
6. **Check the variable:**

    ```bash
    uid="$(gh api user --jq .id)"
    [[ "${uid}" =~ ^[0-9]+$ ]] && [ "$(gh variable get MERGE_GATE_APPROVER --org russetleaf)" = "${uid}" ] \
      && echo "organization: MERGE_GATE_APPROVER matches the user ID" || echo "organization: MERGE_GATE_APPROVER DIFFERS"
    gh api orgs/russetleaf/actions/variables/MERGE_GATE_APPROVER --jq '"visibility: \(.visibility)"'
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-llm-summarizer russetleaf-wordpress; do
      gh variable get MERGE_GATE_APPROVER -R "russetleaf/${repo}" >/dev/null 2>&1 \
        && echo "${repo}: repository variable SET, which overrides the organization's" || echo "${repo}: no repository variable"
    done
    ```

    **Expected:** `organization: MERGE_GATE_APPROVER matches the user ID`; `visibility: all`; and, for each of the five repositories, `<repository>: no repository variable`. If GitHub refuses the organization calls with `403`, run `gh auth refresh -s admin:org`, which opens the browser for GitHub's device sign-in, and run the block again. If a repository variable is set, delete it with `gh variable delete MERGE_GATE_APPROVER -R russetleaf/<repository>` and run the block again.

7. **Add `russetleaf-llm-summarizer` to the App's installation** (decision 9, answered A on 2026-12-30, which widens decision 2 of the [agent push credential spec](../../specs/phase-1/agent-push-credential.md)), only now that the apply of step 5 has created the App's rulesets in the summarizer (`agent-branches`, `agent-branch-rules`, `main-updates`, `tags`) and its ruleset `main` ([`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202)), so the App never reaches a repository without its rulesets. GitHub's page, [reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps): "Organization owners can change the repository access for an app installed on their organization." Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** next to `russetleaf`; in the sidebar, under **Third-party Access**, click **Installed GitHub Apps** (GitHub's docs call it GitHub Apps), then **Configure** next to `russetleaf-agent-push`. Read-only check first, on that page: under **Repository access**, **Only select repositories** is selected, with the five repositories of Part 1, step 1. Then, under the **Select repositories** dropdown, select `russetleaf-llm-summarizer`, leaving the five repositories already selected as they are; click **Save**. **Expected:** under **Repository access**, **Only select repositories** is still selected, and exactly six repositories are listed: `russetleaf-agent-state`, `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-llm-summarizer` and `russetleaf-wordpress`. If **All repositories** is selected, or any other repository is listed, select **Only select repositories** again, remove the extra repository, and click **Save**. `rl-agent-push` pushes to the summarizer only once its repository list (`tools/agent_push_token.py`) names it, a separate change ([pull request #997](https://github.com/russetleaf/russetleaf-docs/pull/997)). <!-- style: allow -->
8. **Check the variable on the screen** ([store information in variables](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables)): open `https://github.com/organizations/russetleaf/settings/variables/actions`, the organization's Actions variables page (in the sidebar, **Secrets and variables** → **Actions**); click the **Variables** tab if it is not already selected. **Expected:** `MERGE_GATE_APPROVER` listed under the organization variables, with the number step 1 printed. Change nothing here: the value is OpenTofu's, and a change on the screen is drift.

## Part 5: Install `rl-operator`, `/usr/bin/gh` and `rl-agent-gh`

The setup script creates the workstation account `rl-operator` (decision 2, answered A; the name by decision 17, answered A), with a group of its own, no password and a home folder of mode `0750`, which the operator's own account, where agents run, cannot enter; installs `gh` root-owned at `/usr/bin/gh` from GitHub's package repository, the only `gh` that `rl-agent-gh` runs, so no agent can replace the binary that sees the App's tokens; and installs `rl-agent-gh` to `~/.local/bin`.

1. **Check first** (read-only), in the operator's own terminal:

    ```bash
    git -C ~/GitHub/russetleaf-docs branch --show-current
    id rl-operator 2>&1
    ls -l /usr/bin/gh 2>&1
    command -v rl-agent-gh || echo "rl-agent-gh: NOT installed"
    ```

    **Expected:** `main` (if not, commit or stash that clone's work and switch it to `main` with `git -C ~/GitHub/russetleaf-docs switch main` and `git -C ~/GitHub/russetleaf-docs pull --ff-only`); `id: 'rl-operator': no such user`; `ls: cannot access '/usr/bin/gh': No such file or directory`; and `rl-agent-gh: NOT installed`. If `rl-operator`, `/usr/bin/gh` and `rl-agent-gh` all exist, the setup script has already run: go on with step 3.

2. **Run the setup script.** `sudo` asks for a touch of a YubiKey (`Please touch the device.`), then for the workstation login password (`[sudo] password for <user>:`), from the Bitwarden item `rl-onprem-ws01 - login` ([workstation YubiKey setup guide](workstation-yubikey.md), Part 2):

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/setup-ubuntu.sh
    ```

    **Expected:** the script ends with no line starting `ERROR`, and the prompt returns.

3. **Check the account and the binaries:**

    ```bash
    id rl-operator
    stat -c '%U:%G %a %n' /usr/bin/gh /home/rl-operator
    /usr/bin/gh --version | head -n 1
    command -v rl-agent-gh
    ```

    **Expected:** `uid=<number>(rl-operator) gid=<number>(rl-operator) groups=<number>(rl-operator)`, in no other group (no `sudo`); `root:root 755 /usr/bin/gh`; `rl-operator:rl-operator 750 /home/rl-operator`; `gh version` and a version number; and `~/.local/bin/rl-agent-gh`.

## Part 6: Turn on the agents' app for pull requests

After Parts 2, 3 and 5: the App holds its new permissions, and `rl-agent-gh` and `/usr/bin/gh` are installed. Once the marker exists, agents use `rl-agent-gh` instead, and the guard hook refuses these when an agent runs them through the operator's sign-in rather than through `rl-agent-gh` (the spec's Approach, part (e), and [pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926)):

- `gh pr create`, `gh pr edit`, `gh pr merge`, `gh pr review` (in any form, `--approve` included), `gh pr comment`, `gh pr close` and `gh pr ready`;
- `gh api` calls that write (the methods `POST`, `PUT`, `PATCH` and `DELETE` given with `-X` or `--method`, or parameters added with a field, which make `gh` send `POST`) to a pull request, its reviews or its merge, or to anything under an issue, and every `gh api graphql` call that holds a mutation;
- the issue writes that act on a pull request too, since GitHub treats a pull request as an issue: `gh issue close`, `gh issue comment` and `gh issue edit`.

Deleting the marker turns the refusals off again. The marker is created by the operator, never by an agent: the hook refuses any agent command or file tool that names it.

1. **Check first** (read-only):

    ```bash
    command -v rl-agent-gh || echo "rl-agent-gh: NOT installed"
    [ -e ~/.config/russetleaf/agent-app-in-force ] && echo "marker: exists" || echo "marker: does not exist"
    ```

    **Expected:** `~/.local/bin/rl-agent-gh`, and `marker: does not exist`. If `rl-agent-gh` is not installed, stop until the setup script has been run again.

2. **Create the marker:**

    ```bash
    mkdir -p ~/.config/russetleaf
    touch ~/.config/russetleaf/agent-app-in-force
    ls -l ~/.config/russetleaf/agent-app-in-force
    ```

    **Expected:** one line listing `agent-app-in-force`, an empty file owned by the operator.

## Part 7: Move the operator's `gh` sign-in out of agents' reach

While agents can run `gh` with the operator's own sign-in, they can approve their own pull requests as the operator, which `merge-gate` would accept; the guard hook's refusals of Part 6 match command text, so they are defense in depth, not a boundary. So the operator's own account is signed out of `gh` (decision 2, answered A), and keeps no `gh` sign-in for routine work (decision 11, answered D): approvals and production merges are made on `https://github.com` in the browser, behind the operator's security-key sign-in, and `rl-operator` is used only for rare by-hand `gh` jobs (such as `tools/plan_to_issues.py --apply`, or the checks of Part 8). After this part, agents in the operator's session have only `rl-agent-gh` and the App's per-call tokens, for reads as well as writes.

GitHub CLI's pages: [`gh auth logout`](https://cli.github.com/manual/gh_auth_logout) (by default it "revokes the selected account's GitHub CLI OAuth token"; `--no-revoke` would keep it, which is not wanted here) and [`gh auth login`](https://cli.github.com/manual/gh_auth_login) (`--web`: "Open a browser to authenticate"; "If a credential store is not found or there is an issue using it gh will fallback to writing the token to a plain text file.").

### Sign the operator's own account out of `gh`

1. **Check first** (read-only), in the operator's own terminal:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in'
    env | grep -cE '^(GH_TOKEN|GITHUB_TOKEN|GH_ENTERPRISE_TOKEN)='
    id -un rl-operator
    [ -e ~/.config/russetleaf/agent-app-in-force ] && echo "marker: exists" || echo "marker: does not exist"
    ```

    **Expected:** signed in as the operator's account; `0`, no token in the environment; `rl-operator` (if not, carry out Part 5 first); and `marker: exists` (if not, carry out Part 6 first).

2. **Sign out,** in the operator's own terminal. With no flags, `gh auth logout` prompts for a host and an account, so both are given:

    ```bash
    gh auth logout --hostname github.com --user "$(gh api user --jq .login)"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login (on screen; not in the manual). If the command exits with an error instead, the token was not revoked and is still stored: if revocation fails, `gh` keeps the local credentials so the logout can be retried ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)). Check the network and run the block again; do not use `--no-revoke`.

3. **Check that no token is left in the agents' reach,** in the operator's own terminal; no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    secret-tool lookup service gh:github.com >/dev/null 2>&1 && echo "login keyring: gh token FOUND" || echo "login keyring: no gh token"
    [ -d /home/rl-operator ] && ! ls /home/rl-operator >/dev/null 2>&1 && echo "rl-operator's home: exists, closed to this account" || echo "rl-operator's home: MISSING or OPEN to this account"
    id -nG | tr ' ' '\n' | grep -cx rl-operator
    env | grep -cE '^(GH_TOKEN|GITHUB_TOKEN|GH_ENTERPRISE_TOKEN)='
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check: the manual does not give this text), so the operator's own account, where agents run, holds no `gh` sign-in; `login keyring: no gh token`; `rl-operator's home: exists, closed to this account`, so this account cannot list `rl-operator`'s home folder and so cannot reach the `gh` file a job writes there, whether or not one exists now; `0`, this account is not in the group `rl-operator`, which the home folder's mode `0750` lets in; and `0`, no token in the environment. If the keyring still holds a token, run `gh auth logout --hostname github.com` again; if the home folder is missing or open, or the group count is not `0`, stop: the account differs from Part 5, step 3.

### A rare `gh` job in `rl-operator`

Carry out steps 1 to 7 each time a by-hand `gh` job is needed; nothing is stored between jobs. While the job runs, a terminal opened with `sudo -iu` has no unlocked login keyring, so `gh` keeps the token in `~rl-operator/.config/gh/hosts.yml` (mode `0600`, in the `0750` home folder) until step 6 signs out and revokes it.

> [!IMPORTANT]
> **Pending the operator:** how the blocks run in the `rl-operator` terminal are logged and checked is decision 27 of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#pending-decisions-2026-12-31-the-by-hand-gh-jobs)'s pending decisions of 2026-12-31. Its recommended option is the way these steps are written: the blocks are not logged, since the agent cannot read `rl-operator`'s home, and the operator checks each block's output against its **Expected** on the screen and replies `next`, or writes out the line that differs. Until it is answered, these steps are not handed over.

1. **Open a terminal as `rl-operator`.** `sudo` asks for a touch of a YubiKey (`Please touch the device.`), then for the workstation login password (`[sudo] password for <user>:`), from the Bitwarden item `rl-onprem-ws01 - login` ([workstation YubiKey setup guide](workstation-yubikey.md), Part 2):

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** the prompt changes to `rl-operator@` and the workstation's host name.

2. **Check the terminal** (read-only), in that terminal:

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check: the manual does not give this text). If `gh` reports a sign-in, a previous job was not signed out: carry out steps 6 and 7 first.

3. **Sign `gh` in as the operator,** in the same terminal. The web flow asks for `repo`, `read:org` and `gist`, which Part 8's checks need and no more. The manual does not document the web flow's scopes (its line "The minimum required scopes for the token are: `repo`, `read:org`, and `gist`." is about a token passed with `--with-token`, [`gh auth login`](https://cli.github.com/manual/gh_auth_login)); `gh`'s source sets them: `minimumScopes := []string{"repo", "read:org", "gist"}` and `scopes := append(minimumScopes, additionalScopes...)` ([`internal/authflow/flow.go`](https://raw.githubusercontent.com/cli/cli/trunk/internal/authflow/flow.go)); add `--scopes admin:org` only for a job whose own steps say it reads or changes organization settings:

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
    ```

    `gh` prints a one-time code (eight characters with a hyphen in the middle) and asks to press Enter to open the browser; press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, signed in on `https://github.com` as the operator's personal GitHub account, open `https://github.com/login/device`, enter the code, and authorize **GitHub CLI** (GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) names no buttons; check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** the terminal prints `✓ Authentication complete.` and `✓ Logged in as` the operator's login (these lines are on screen; not in the manual).

4. **Check the sign-in,** in the same terminal; the file's contents are never shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    stat -c '%U %a %n' ~/.config/gh/hosts.yml
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)`, with the scopes asked for; `rl-operator 600 /home/rl-operator/.config/gh/hosts.yml`; and the operator's login with the same `id` as Part 4, step 1.

5. **Run the job,** in the same terminal. **Expected:** the result the job's own steps give.

6. **Sign out,** in the same terminal; this revokes the token on GitHub:

    ```bash
    gh auth logout --hostname github.com --user "$(gh api user --jq .login)"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login (on screen; not in the manual). If the command exits with an error instead, the token was not revoked and is still stored: if revocation fails, `gh` keeps the local credentials so the logout can be retried ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)). Check the network and run the block again; do not use `--no-revoke`, and do not type `exit` until this step succeeds.

7. **Check that nothing is stored,** in the same terminal; no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check: the manual does not give this text), and `hosts.yml: no token`. If a token is left, run step 6 again. Then type `exit`. **Expected:** the prompt returns to the operator's own account.

## Part 8: Apply the `merge-gate` rulesets

**Apply order:** the `merge-gate` rulesets are applied last, only once the account `rl-operator` is in force (Parts 5 and 7) and the ruleset `agent-branches` (agent push credential spec, decision 3) is active in every repository, and once the check runs with `--operator-prs pass`. Under decision 8, answered A, the rulesets keep no bypass actor and the check itself passes the operator's own pull requests (authored by the operator's ID, from a branch outside `agent/`); GitHub does not let an author approve their own pull request, so applied earlier, they would block every production pull request the operator opens. [`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202) enforces the order: while the OpenTofu variable `merge_gate_operator_path_ready` is false, no `merge-gate` ruleset is created. A later `russetleaf-infra` pull request, opened by an agent once step 1's checks pass, sets it to true; its number is given in the hand-off. The rulesets go on the default branch of `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-llm-summarizer` (decision 9, answered A on 2026-12-30) and `russetleaf-wordpress`, each requiring the check `merge-gate` (the context `merge-gate` in `russetleaf-docs` and `merge-gate / merge-gate` in the other four), in a ruleset of its own, never in the ruleset `main`. Under decision 5, answered A on 2026-12-30, the same pull request makes the agents' App `exempt` on `main-updates` in the four public repositories only (`russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`), never in `russetleaf-llm-summarizer`, whose pull requests the operator merges, so it can merge non-production pull requests while the rulesets `main` and `merge-gate`, which hold no bypass for it, still refuse its merge of a production change without the operator's approval; #202 (at commit `9d54548c`) creates that entry only while `merge_gate_operator_path_ready` is true, and its `depends_on` applies the `merge-gate` ruleset first. The merge is a production change, so it is the operator's, in the browser.

1. **Check first** (read-only). Carry out Part 7, steps 1 to 4 (a terminal of `rl-operator`, signed in with `gh`'s minimum scopes; the [rules API](https://docs.github.com/en/rest/repos/rules) names no further scope for reading rulesets), then, in that terminal:

    ```bash
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-llm-summarizer russetleaf-wordpress; do
      printf '%s: workflow ' "${repo}"
      gh api "repos/russetleaf/${repo}/contents/.github/workflows/merge-gate.yml" --jq .name 2>/dev/null || printf 'MISSING'
      printf ', paths list '
      gh api "repos/russetleaf/${repo}/contents/.github/merge-gate-paths.txt" --jq .name 2>/dev/null || printf 'MISSING'
      printf ', rulesets: '; gh api "repos/russetleaf/${repo}/rulesets" --jq '[.[] | "\(.name)=\(.enforcement)"] | join(" ")'
    done
    printf 'operator-prs pass: '
    gh api repos/russetleaf/russetleaf-docs/contents/.github/workflows/merge-gate.yml --jq .content | base64 -d | grep -c -- '--operator-prs pass'
    ```

    **Expected:** for each repository, `workflow merge-gate.yml` and `paths list merge-gate-paths.txt` (never `MISSING`: a missing workflow means a required check that never reports, so stop until it is on `main`), and rulesets that include `agent-branches=active` and no `merge-gate`; and `operator-prs pass:` with `1` or more. If `agent-branches` is missing or not `active`, or the count is `0`, stop: the order above is not met. Keep the terminal open for step 5.

2. **Read the plan:** open `https://github.com/russetleaf/russetleaf-infra/pull/<n>`, the pull request that sets `merge_gate_operator_path_ready` to true, click the **Checks** tab, click the `plan-github` job, and read its summary. **Expected:** the plan adds five `github_repository_ruleset.merge_gate`, for `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-llm-summarizer` and `russetleaf-wordpress`, and updates in place four `github_repository_ruleset.main_updates`, for the four public repositories `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`, each adding one `bypass_actors` entry with `actor_type = "Integration"`, `bypass_mode = "exempt"` and `actor_id` the ID of the App `russetleaf-agent-push` (decision 5, answered A), and changes nothing else (no change to `main-updates` in `russetleaf-llm-summarizer` or `russetleaf-agent-state`). If it has anything else, an `exempt` entry for the App in `russetleaf-llm-summarizer`, or a `bypass_mode` other than `exempt` for the App, stop.
3. **Merge the pull request,** on the same page: scroll down to the bottom of the pull request; click the merge dropdown, select **Squash and merge**, click **Squash and merge**, type a commit message or accept the default message if prompted; if the operator is the pull request's author and the account has more than one verified email address, click the email address drop-down menu (for a squash merge GitHub shows it only to the pull request's author, so for an agent's pull request it does not appear) and select the address to use as the Git author email address; then click **Confirm squash and merge** ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)). **Expected:** the pull request shows **Merged**, and `https://github.com/russetleaf/russetleaf-infra/actions/workflows/opentofu-apply.yml` lists an `opentofu-apply` run waiting.
4. **Approve the apply** ([reviewing deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments)): open the waiting `opentofu-apply` run from `https://github.com/russetleaf/russetleaf-infra/actions/workflows/opentofu-apply.yml`; on the review notification, click **Review deployments**; select the environment `apply`; click **Approve and deploy**. **Expected:** the job `apply-github` runs and finishes with a green check. As in Part 4, step 5, an `opentofu-apply` run left waiting for approval holds the apply lock, so if an older run is still waiting, bring it to the agent before approving anything ([I1-228](../improvements.md)).
5. **Check the rulesets,** in the terminal of `rl-operator` from step 1:

    ```bash
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-llm-summarizer russetleaf-wordpress; do
      id="$(gh api "repos/russetleaf/${repo}/rulesets" --jq '.[] | select(.name == "merge-gate") | .id')"
      printf '%s: ' "${repo}"
      gh api "repos/russetleaf/${repo}/rulesets/${id}" \
        --jq '{enforcement, bypass: [(.bypass_actors // [])[] | {actor_type, bypass_mode}], checks: [.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context]}'
    done
    ```

    GitHub's [rules API](https://docs.github.com/en/rest/repos/rules): "To prevent leaking sensitive information, the bypass_actors property is only returned if the user making the API request has write access to the ruleset." The filter reads a missing `bypass_actors` as an empty list, so that the command does not fail. The operator, as an organization owner, has that access, so the list shown is the ruleset's own.

    **Expected:** for `russetleaf-docs`, `{"enforcement":"active","bypass":[],"checks":["merge-gate"]}`, and for each of the other four, `{"enforcement":"active","bypass":[],"checks":["merge-gate / merge-gate"]}` (keys in any order): no bypass actor at all (decision 8, answered A). If a repository shows any bypass actor, or a different check, stop.

6. **Sign out:** carry out Part 7, steps 6 and 7. **Expected:** as those steps give, and the prompt back in the operator's own account.

## Checks

- [ ] The installation page of `russetleaf-agent-push` (organization **Settings** → **Third-party Access** → **Installed GitHub Apps** → **Configure**) lists write access to contents and pull requests, read access to actions, checks, commit statuses, issues, metadata and the organization's projects, and nothing else, on its six selected repositories, `russetleaf-llm-summarizer` among them (Parts 1 to 4). <!-- style: allow -->
- [ ] `MERGE_GATE_APPROVER` holds the operator's numeric user ID, as the organization variable set by OpenTofu with the visibility `all`, with no repository variable of that name (decision 7, answered A; Part 4).
- [ ] `rl-operator` exists with a home folder of mode `750`, `/usr/bin/gh` is owned by `root`, and `rl-agent-gh` is installed (Part 5); the marker exists (Part 6).
- [ ] `gh auth status` in the operator's own account reports no sign-in, the login keyring holds no `gh` token, and `rl-operator` holds no token between jobs (decisions 2 and 11; Part 7).
- [ ] Each of the five repositories has an active `merge-gate` ruleset that requires the check `merge-gate` (the context `merge-gate / merge-gate` outside `russetleaf-docs`), with no bypass actor (decision 8, answered A), applied only after `rl-operator` and `agent-branches` were in force (Part 8).
- [ ] A test pull request with a change in a listed path, merged by the agents' App with `rl-agent-gh pr merge --squash`, is refused until the operator approves its head commit in the browser, and merges after it (the spec's acceptance criteria). GitHub does not let the operator approve a pull request the operator opened, so the test pull request is one an agent opened. A pull request from an `agent/` branch is treated as an agent's change even when the operator opens it, and the check then waits for an approval the operator cannot give, so agents open the pull requests for `agent/` branches. To approve the test pull request and check the result:

    1. **Open the pull request** ([reviewing proposed changes in a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests/reviewing-proposed-changes-in-a-pull-request)): open the repository's home page (`https://github.com/russetleaf/<repository>`); under the repository name, click **Pull requests**; in the list of pull requests, click the test pull request. Opening `https://github.com/russetleaf/<repository>/pull/<n>` directly replaces these clicks. **Expected:** the test pull request's page opens.
    2. **Approve it:** click the **Files changed** tab (the screen may label it **Files**: GitHub's ["About status checks"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/about-status-checks) names "the Files tab of the pull request"); click the green **Submit review** button; in the box that opens, leave the comment empty or type one (GitHub's step reads "Type a comment summarizing your feedback on the proposed changes."; that the comment is optional for an approval is an on-screen check, since GitHub's page does not say so); select **Approve**; click **Submit review** in that box. The pull request page has no **Review changes** menu, which GitHub's page still names; the operator confirmed the labels in this step on the screen on 2026-12-30. **Expected:** within a few minutes, a `merge-gate-rerun` row (`merge-gate-rerun / merge-gate-rerun` outside `russetleaf-docs`) passes, the `merge-gate` row from before the approval passes on its re-run, and the pull request no longer shows as blocked ([I1-230](../improvements.md#the-list), answered B: a review re-runs the gate's own runs through the workflow `merge-gate-rerun.yml`, and starts no `merge-gate` run of its own). If the pull request still shows as blocked, with a failed `merge-gate` row (the fallback, kept for a `merge-gate-rerun` run that fails or times out, and for a repository without the workflow, where the page lists a second `merge-gate` row from the review), carry out step 3; otherwise go on to step 4.
    3. **Re-run the failed run** ([re-running workflows and jobs](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/re-running-workflows-and-jobs)): open the repository's home page (`https://github.com/russetleaf/<repository>`); under the repository name, click **Actions**; in the left sidebar, click the workflow `merge-gate`; from the list of workflow runs, click the name of the failed run for the test pull request; in the upper-right corner of the workflow, select the **Re-run jobs** dropdown menu and click **Re-run failed jobs**; in the dialog that opens, leave **Enable debug logging** unselected (GitHub's page makes it optional, and this re-run does not need the extra logs); click **Re-run jobs**; wait for the run to finish. A shortcut that GitHub's page does not document: on the pull request's page, the failed `merge-gate` row in the list of checks has a **Details** link that opens the same run. [I1-230](../improvements.md#the-list) records why this re-run is needed. Two limits from GitHub's page: a run can be re-run only "up to 30 days after its initial run", and a re-run uses "the same `GITHUB_SHA` (commit SHA)" as the first run, so it checks the head commit the operator approved; after a new push to the pull request, re-running an old run does not help, and the operator approves the new head commit again (step 2). **Expected:** the re-run passes.
    4. **Check the result:** on the pull request's page, read the list of checks. **Expected:** the pull request no longer shows as blocked, and every `merge-gate` row has a green check. The agents' App then merges the pull request with `rl-agent-gh pr merge --squash`.
    5. **If GitHub refuses the re-run of step 3** because the run has been re-run 50 times ([re-running workflows and jobs](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/re-running-workflows-and-jobs): "A workflow run can be re-run a maximum of 50 times."), the failed row stays on that commit, and the pull request needs a new head commit:

        1. **Ask for a new commit:** tell the agent that opened the pull request, giving the pull request's number and the refused re-run, to push a new, empty, signed commit to the pull request's branch, made on that branch with `git commit --allow-empty -S -m "Merge gate: new head commit, the old one past its 50 re-runs"`, so the change under review stays the same (the agent pushes it, or hands the push to the operator when the branch changes a file under `.github/workflows/`, which the agents' App cannot push). **Expected:** the agent reports the new commit, and on the pull request's **Checks** tab a new `merge-gate` run (`merge-gate / merge-gate` outside `russetleaf-docs`) is listed for it, failing, since the new commit has no approval yet.
        2. **Approve the new head commit** as in step 2. **Expected:** within a few minutes, the `merge-gate-rerun` row passes, the new commit's `merge-gate` row passes on its re-run, and the pull request no longer shows as blocked.

        Closing and reopening the pull request is not used for this. GitHub's [closing a pull request](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/closing-a-pull-request) gives the steps to close ("At the bottom of the pull request, below the comment box, click **Close pull request**."), and no GitHub page found gives steps to reopen; a reopened pull request starts a new `merge-gate` run on the same head commit, but the run that can no longer be re-run keeps its failed row on that commit, and on [pull request #1102](https://github.com/russetleaf/russetleaf-docs/pull/1102) GitHub kept the pull request blocked on a failed `merge-gate` row beside a passing one (the project's inference from #1102, not a GitHub statement).

## If something goes wrong

- **Every production pull request the operator opens waits on `merge-gate`:** the check does not run with `--operator-prs pass`, or the pull request's branch starts with `agent/`. Check the workflow as Part 8, step 1 does; until it is fixed, disable the ruleset as the next item sets out.
- **Every merge waits on `merge-gate`:** the workflow is not on `main` in that repository, or it fails. Open the pull request's **Checks** tab; if no `merge-gate` run exists, push the workflow to `main` over SSH; in an emergency, the operator disables the ruleset ([managing rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository)): open the repository's home page (such as `https://github.com/russetleaf/russetleaf-docs`); under the repository name, click **Settings**; in the left sidebar, under **Code, planning, and automation**, click **Rules**, then **Rulesets** (GitHub's page reads "click **Rulesets**, then click **Rulesets**"; follow the screen); on the **Rulesets** page, click `merge-gate`; set the ruleset's status to **Disabled**; at the bottom of the page, click **Save changes**. **Expected:** the **Rulesets** page lists `merge-gate` with its status shown as an icon, no longer the green icon of an active ruleset, whose hover text gives the status as disabled, and the pull request no longer waits on `merge-gate`. The drift check reports the change until the code matches; once the workflow is fixed, set the status back to **Active** the same way (GitHub's page names only **Disabled**, so the **Active** label is an on-screen check). **Expected:** the **Rulesets** list shows the status of `merge-gate` as a green icon, whose hover text gives the status as active.
- **Every production merge fails with no approver:** the organization variable `MERGE_GATE_APPROVER` is missing, not a number or not visible to that repository, or a repository variable of that name overrides it; run Part 4, step 6 again, in a terminal of `rl-operator` signed in with `--scopes admin:org` added (Part 7, steps 1 to 7), since reading the organization variable needs it.
- **The agents' token is refused with `403`:** the installation has not approved the permission that call needs (Part 3), or the repository is not in the installation.
- **A by-hand `gh` job is needed and the operator's own terminal reports no sign-in:** that is intended; run the job in `rl-operator` (Part 7, steps 1 to 7), never by signing the operator's own account in again.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitHub: ["Modifying a GitHub App registration"](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration) (**Your organizations** → **Settings** → **Developer settings** → **GitHub Apps** → **Edit**, the sidebar entry the screen labels **Registered GitHub Apps**; **Permissions & events**, the dropdown values, **Add a note to users**, **Save changes**, the approval email), ["Approving updated permissions for a GitHub App"](https://docs.github.com/en/apps/using-github-apps/approving-updated-permissions-for-a-github-app) (no steps for an organization's installation) and ["Reviewing and modifying installed GitHub Apps"](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps) (**Third-party Access** → **Installed GitHub Apps** → **Configure**; GitHub's docs call it GitHub Apps), checked 2026-12-30 <!-- style: allow -->
- GitHub: ["Permissions required for GitHub Apps"](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps) (the headings "Repository permissions for "Actions"", "Checks", "Commit statuses", "Issues", "Pull requests" and "Organization permissions for "Projects"", and their read endpoints), checked 2026-12-30
- GitHub: ["Store information in variables"](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables) (**Settings** → "Security and quality" → **Secrets and variables** → **Actions** → **Variables**; organization variables and GitHub Free) and the ["Variables reference"](https://docs.github.com/en/actions/reference/workflows-and-actions/variables) (naming rules, precedence), checked 2026-12-30
- GitHub: ["Get the authenticated user"](https://docs.github.com/en/rest/users/users#get-the-authenticated-user) (`id`, an integer), checked 2026-12-30
- GitHub: ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) (**Squash and merge**, **Confirm squash and merge**), ["Reviewing proposed changes in a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests/reviewing-proposed-changes-in-a-pull-request) (**Files changed**, **Approve**, **Submit review**; the page names a **Review changes** menu that the screen no longer shows, the operator confirmed on 2026-12-30; **Pull requests**, the comment step), ["About status checks"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/about-status-checks) (the **Files** tab), ["Re-running workflows and jobs"](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/re-running-workflows-and-jobs) (**Actions**, **Re-run jobs**, **Re-run failed jobs**, **Enable debug logging**, the 30-day limit, the same commit, the 50 re-runs) and ["Managing rulesets for a repository"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository) (**Rulesets**, **Save changes**), checked 2026-12-30
- GitHub: ["Closing a pull request"](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/closing-a-pull-request) (**Close pull request**; no steps to reopen), checked 2026-12-30
- GitHub: ["Reviewing deployments"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments) (**Review deployments**, **Approve and deploy**) and the ["rules API"](https://docs.github.com/en/rest/repos/rules) (`bypass_actors`), checked 2026-12-30
- GitHub: ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) (the device flow, `https://github.com/login/device`), checked 2026-12-30
- GitHub CLI: ["gh auth login"](https://cli.github.com/manual/gh_auth_login) (`--web`, `--scopes`, the minimum scopes, the credential store and the fallback file) and ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) (`--hostname`, `--user`, revocation by default, `--no-revoke`), checked 2026-12-30
