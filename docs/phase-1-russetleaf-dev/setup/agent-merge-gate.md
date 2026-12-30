# Setup guide: the agent merge gate

The step-by-step procedure for the merge gate of decision brief 259, option D (answered by the operator on 2026-12-30): background coding agents open, edit and merge pull requests as a GitHub App of their own, never through the operator's `gh` sign-in, and a required check, `merge-gate`, refuses the merge of a production change until the operator has approved the pull request's head commit. It covers giving the agents' App the **Pull requests** permission (or creating a second App), approving the changed permissions on the installation, finding the operator's numeric GitHub user ID and setting it as the repository variable `MERGE_GATE_APPROVER`, applying the `merge-gate` rulesets, and turning the agents' App on for pull requests. The design is in the agent merge gate spec, `docs/specs/phase-1/agent-merge-gate.md` (not written yet); the parts built so far are the check ([pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924)), the agents' `gh` wrapper `rl-agent-gh` and the guard hook's refusal ([pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926)), and the rulesets ([`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202)).

> [!IMPORTANT]
> This guide is a draft, written on 2026-12-30 from GitHub's documentation read that day, and not yet checked by the verifier; it is not handed to the operator until the verifier has checked every click path. Steps marked **PENDING agent-merge-gate brief N** depend on a sub-decision of brief 259 that the operator has not answered; the briefs take their numbers when the spec is written. Where the two answers lead to different steps, both variants are given: **Variant A** widens the existing App `russetleaf-agent-push` ([agent push App setup guide](agent-push-app.md)); **Variant B** creates a second App. Only the variant the operator chooses is kept once the brief is answered.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** which owns the `russetleaf` organization ([GitHub organization setup guide](github-organization.md)), signed in on `https://github.com` in the browser, with a YubiKey. GitHub may ask to confirm access (its **sudo mode**) before an App's settings are saved; GitHub's pages do not say whether it does, so this is checked on the screen: choose the security key, touch the YubiKey (no PIN); if GitHub asks for the account's password instead, it is in the Bitwarden item `GitHub personal - operator login`.
- **The GitHub CLI** signed in as the operator, with the `read:org` scope (or `admin:org`), to read the installations, and the `repo` scope, to set repository variables.
- **The App `russetleaf-agent-push`,** created, installed and checked by Parts 1 to 7 of the [agent push App setup guide](agent-push-app.md).
- **For Part 5:** the `merge-gate` workflow (`.github/workflows/merge-gate.yml`, pushed by the operator over SSH, since agent pushes refuse workflow files) merged to `main` in each of the four repositories the ruleset covers, and the check of [pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924) merged. A required check whose workflow is not on `main` never reports, so every merge would wait on it.
- **For Part 6:** [pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926) merged, and `rl-agent-gh` installed to `~/.local/bin` by `scripts/workstation/setup-ubuntu.sh`.

Names used in this guide, from the [naming standard](../../standards/naming.md):

| Thing | Name |
|---|---|
| The agents' App for pull requests, Variant A | `russetleaf-agent-push` (the existing App) |
| The agents' App for pull requests, Variant B | `russetleaf-agent-pr` (proposed; **PENDING agent-merge-gate brief N: the agents' App identity**) |
| Variant B's keyring item | label `GitHub russetleaf-agent-pr - app private key`, attributes `service` `russetleaf-agent-pr`, `kind` `private-key`, `app-id`, `installation-id` |
| The repository variable that names the approver | `MERGE_GATE_APPROVER`, in `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress` |
| The required check, and its ruleset | `merge-gate` |
| The marker that turns the agents' App on for pull requests | `~/.config/russetleaf/agent-app-in-force` |

**No Bitwarden item** is created by this guide: the operator's user ID is not secret, and Variant B's private key is kept only in the GNOME keyring, as the agent push App's is (agent push credential spec, decision 8). The keyring item's check, found and works, is Part 2B's steps 6 and 7.

## Part 1: Check first

Read-only: the signed-in account owns the organization, the agents' App and its installation are as the agent push App guide left them, and no variable is set yet.

1. **Check the account, the installation and the variables:**

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    me="$(gh api user --jq .login)"
    gh api "orgs/russetleaf/memberships/${me}" --jq '"russetleaf role: \(.role)"'
    gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug | startswith("russetleaf-agent-")) | {app_slug, repository_selection, permissions}'
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      printf '%s: ' "${repo}"; gh variable get MERGE_GATE_APPROVER -R "russetleaf/${repo}" 2>&1
    done
    ```

    **Expected:** signed in as the operator's account, with `read:org` or `admin:org` and `repo` among the token's scopes (if not, run `gh auth refresh -s read:org,repo`, which opens the browser for GitHub's device sign-in); `russetleaf role: admin`; one line for `russetleaf-agent-push`, `{"app_slug":"russetleaf-agent-push","repository_selection":"selected","permissions":{"contents":"write","metadata":"read"}}` (the keys may come in another order), and, before Variant B is carried out, no line for `russetleaf-agent-pr`; and, for each of the four repositories, an error that the variable is not found. If the App already has `"pull_requests":"write"`, Part 2A is done: go on with Part 3. If a repository already has the variable, Part 4 checks its value.

## Part 2A: Widen the existing app (variant A)

**PENDING agent-merge-gate brief N: the agents' App identity.** Carry out this part only if the operator chooses to widen the existing App; otherwise carry out Part 2B. The App's permissions become **Contents: Read and write**, **Metadata: Read-only** and **Pull requests: Read and write**. Merging needs Contents write as well: GitHub lists `PUT /repos/{owner}/{repo}/pulls/{pull_number}/merge` under the **Contents** repository permission ([permissions required for GitHub Apps](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)), which the App already holds. This widens decision 2 of the [agent push credential spec](../../specs/phase-1/agent-push-credential.md), so the spec, the statement of applicability (5.18) and the threat model change with the answer.

GitHub's page: [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration).

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** to the right of `russetleaf`. <!-- style: allow -->
2. In the left sidebar, click **Developer settings**, then **GitHub Apps**, then **Edit** to the right of `russetleaf-agent-push`. **Expected:** the App's settings page.
3. In the GitHub Apps settings sidebar, click **Permissions & events**. **Expected:** the sections **Repository permissions**, **Organization permissions** and **Account permissions**. Read-only check, on this screen: under **Repository permissions**, **Contents** shows **Read and write** and **Metadata** shows **Read-only**, and every other entry shows **No access**; if not, stop, since the App differs from the agent push App guide.
4. Under **Repository permissions**, in the dropdown next to **Pull requests**, select **Read and write**. Leave every other permission as it is.
5. Under **Add a note to users** (GitHub calls it optional), enter: `Agents open, edit and merge pull requests as this App (decision brief 259, option D).`
6. Click **Save changes**. **Expected:** the page saves (GitHub's page does not describe the message shown; check on the screen), and **Pull requests** shows **Read and write**. The installation keeps its old permissions until Part 3: "Updated permissions won't take effect on an installation or user authorization until the new permissions are approved."
7. **Check that the approval email reached the owner's address.** "GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions" ([modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)). Open the mailbox of the operator's personal GitHub account's primary email address (listed at `https://github.com/settings/emails`), and look in the inbox and the spam folder for GitHub's message about the permission request of `russetleaf-agent-push`. GitHub's page gives neither its sender nor its subject, so check on the screen. **Expected:** one message naming `russetleaf-agent-push` and the **Pull requests** permission, with a link to review the request. If none arrives within about 15 minutes, check the address at `https://github.com/settings/emails` and the email settings at `https://github.com/settings/notifications`, and approve from the installation's page (Part 3) meanwhile.

## Part 2B: Create a second app (variant B)

**PENDING agent-merge-gate brief N: the agents' App identity.** Carry out this part only if the operator chooses a second App, so that `russetleaf-agent-push` keeps Contents and Metadata only; otherwise carry out Part 2A. The new App gets **Contents: Read and write** (merging needs it, as Part 2A says), **Pull requests: Read and write** and **Metadata: Read-only**, and is installed on the four repositories the `merge-gate` ruleset covers.

GitHub's pages: [registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), [managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) and [installing your own GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app). <!-- style: allow -->

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** to the right of `russetleaf`. In the left sidebar, click **Developer settings**, then **GitHub Apps**, then **New GitHub App**. **Expected:** the **Register new GitHub App** form. <!-- style: allow -->
2. Fill in the form, from the top:
    - **GitHub App name:** `russetleaf-agent-pr`
    - **Description** (a box with **Write** and **Preview** tabs below the name on 2026-12-24, which GitHub's page does not describe; check on the screen): `Background coding agents' pull requests in the RussetLeaf repositories`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-docs`
    - **Callback URL:** empty. **Expire user authorization tokens:** leave selected. **Request user authorization (OAuth) during installation** and **Enable Device Flow:** cleared. **Setup URL:** empty. **Redirect on update:** cleared.
    - **Webhook:** clear **Active**.
    - **Permissions:** under **Repository permissions**, set **Contents** to **Read and write** and **Pull requests** to **Read and write**; check on the screen that **Metadata** shows **Read-only**, and set it if not. Leave every other permission at **No access**.
    - **Where can this GitHub App be installed?:** **Only on this account**.
3. Click **Create GitHub App**. **Expected:** the App's settings page, showing **App ID**. If GitHub reports that the name is in use, stop: a new name needs the naming standard and the spec changed first.
4. In the left sidebar, click **Credentials**, then **Key pairs**, then **New key**. **Expected:** the browser downloads `russetleaf-agent-pr.<date>.private-key.pem` to `~/Downloads` (GitHub's page names no file; check the name in the browser's downloads list), and the page lists the key with its SHA256 fingerprint.
5. In the left sidebar, click **Install App**, then **Install** next to `russetleaf`. Select **Only select repositories**, choose `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`, and click **Install**. **Expected:** the installation's settings page, listing the four repositories. Then store the key in the keyring, with the two IDs read from GitHub's API. If the login keyring is locked, GNOME asks for the password of the keyring, which is the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`; otherwise nothing prompts:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-agent-pr.*.private-key.pem 2>/dev/null | head -n 1)"
    aid="$(gh api apps/russetleaf-agent-pr --jq .id 2>/dev/null)"
    iid="$(gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-agent-pr") | .id' 2>/dev/null)"
    [ -n "${pem}" ] && [[ "${aid}" =~ ^[0-9]+$ ]] && [[ "${iid}" =~ ^[0-9]+$ ]] \
      && secret-tool store --label='GitHub russetleaf-agent-pr - app private key' \
        service russetleaf-agent-pr kind private-key app-id "${aid}" installation-id "${iid}" < "${pem}" \
      && echo "stored from ${pem##*/}, app-id ${aid}, installation-id ${iid}" \
      || echo "NOT stored: no key file in ~/Downloads, an ID not found, or secret-tool failed"
    ```

    **Expected:** `stored from russetleaf-agent-pr.<date>.private-key.pem, app-id <number>, installation-id <number>`.

6. **Check the keyring item: found.** One item has the label and the attributes, and holds an RSA key; the key is never shown:

    ```bash
    gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-agent-pr") | {repository_selection, permissions, events}'
    secret-tool search --all service russetleaf-agent-pr kind private-key 2>&1 \
      | grep -E '^(label|attribute\.(service|kind|app-id|installation-id)) = '
    printf 'bytes: '; secret-tool lookup service russetleaf-agent-pr kind private-key | wc -c
    secret-tool lookup service russetleaf-agent-pr kind private-key | head -n 1
    ```

    **Expected:** `{"repository_selection":"selected","permissions":{"contents":"write","metadata":"read","pull_requests":"write"},"events":[]}` (keys in any order); exactly five lines from the search, `label = GitHub russetleaf-agent-pr - app private key`, `attribute.service = russetleaf-agent-pr`, `attribute.kind = private-key`, and `attribute.app-id` and `attribute.installation-id` with the numbers step 5 printed; `bytes:` and a number between about 1600 and 1800; and `-----BEGIN RSA PRIVATE KEY-----`.

7. **Check the keyring item: works.** The stored key is the download byte for byte, and its fingerprint is the one GitHub lists:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-agent-pr.*.private-key.pem 2>/dev/null | head -n 1)"
    cmp -s <(secret-tool lookup service russetleaf-agent-pr kind private-key) "${pem}" && echo "keyring item: match" || echo "keyring item: DIFFER"
    printf 'fingerprint: SHA256:'; secret-tool lookup service russetleaf-agent-pr kind private-key \
      | openssl rsa -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64
    ```

    **Expected:** `keyring item: match`, and a fingerprint equal to the one the App's **Key pairs** page lists. A token minted with the item is the last part of the check: `tools/agent_push_token.py` reads only `russetleaf-agent-push`'s item today, so the mint-and-revoke check for `russetleaf-agent-pr` waits on the tool's support for a second App (**PENDING agent-merge-gate brief N: the agents' App identity**), and is added here with it. Keep the download until that check has passed.

8. **Delete the download,** only once step 7's checks, the minted token included, have passed:

    ```bash
    shred -u ~/Downloads/russetleaf-agent-pr.*.private-key.pem
    ls ~/Downloads/russetleaf-agent-pr.*.private-key.pem 2>/dev/null || echo "no key file left in ~/Downloads"
    ```

    **Expected:** `no key file left in ~/Downloads`.

## Part 3: Approve the new permissions on the installation (variant A)

**PENDING agent-merge-gate brief N: the agents' App identity.** Only after Part 2A: a new repository permission takes effect on an installation only once the installation's account approves it. "When you add new repository or organization permissions for an app, each account where the app is installed will need to approve the new permissions", and "GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions" ([modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)). Variant B needs no approval: its installation was made with its permissions.

GitHub's pages: [approving updated permissions for a GitHub App](https://docs.github.com/en/apps/using-github-apps/approving-updated-permissions-for-a-github-app) and [reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps). Neither page gives the steps or the labels of the approval for an organization's installation, so the labels in step 2 are checks on the screen.

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** next to `russetleaf`. In the sidebar, under **Third-party Access**, click **GitHub Apps**, then **Configure** next to `russetleaf-agent-push`. **Expected:** the installation's page, with its **Permissions** listed. <!-- style: allow -->
2. On that page, find the request for the new permission (it may also be reached from the link in GitHub's email, sent to the organization owner's address); its labels are not documented, so check on the screen: it names **Pull requests: Read and write** and offers a button to accept the new permissions. Click it. **Expected:** the installation's **Permissions** list read and write access to pull requests. If the request names any other permission, stop and do not accept it: the App's registration differs from Part 2A.
3. **Check the email against the request:** open the link in the message found in Part 2A, step 7. **Expected:** it opens the same installation's request, now accepted or no longer pending (GitHub does not document that page; check on the screen), which shows that GitHub's requests for this App's permissions reach the owner's address. If Part 2A, step 7 found no message, fix the address or the email settings before going on, since later permission requests for the App would go unseen.
4. **Check the installation:**

    ```bash
    gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-agent-push") | {repository_selection, permissions, events}'
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      python3 -I ~/GitHub/russetleaf-docs/tools/agent_push_token.py check --repository "${repo}"
    done
    ```

    **Expected:** one line, `{"repository_selection":"selected","permissions":{"contents":"write","metadata":"read","pull_requests":"write"},"events":[]}` (keys in any order); and, for each of the five repositories, `Minted a token for <repository>, expiring <time>` followed by `Revoked it`: the push token still asks for Contents write only, so `rl-agent-push` is unchanged.

## Part 4: Set `MERGE_GATE_APPROVER`

<!-- vale off -->
<!-- GitHub's naming rule, quoted word for word, names the reserved prefix in capitals. -->
The `merge-gate` check reads the approver as a numeric GitHub user ID only, from the repository variable `MERGE_GATE_APPROVER`, and refuses a login; a missing or non-numeric value makes every production merge fail closed ([pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924)). A login can be renamed and then taken by another account; the numeric ID cannot. The ID comes from GitHub's API for the signed-in account, `GET /user` ([get the authenticated user](https://docs.github.com/en/rest/users/users#get-the-authenticated-user)), whose `id` is an integer. The variable is set in each of the four repositories whose `merge-gate` workflow reads it. Its name follows GitHub's rules for configuration variables: "Can only contain alphanumeric characters (`[a-z]`, `[A-Z]`, `[0-9]`) or underscores (`_`)" and "Must not start with the `GITHUB_` prefix" ([variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)).
<!-- vale on -->

**PENDING agent-merge-gate brief N: the approver.** The operator is the drafted approver, as [`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202) assumes; whether `russetleaf-llm-summarizer` also gets the variable waits on the summarizer brief.

1. **Find the numeric user ID** (read-only):

    ```bash
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `login:` and the operator's own login (if another account is shown, stop and sign the GitHub CLI in as the operator with `gh auth login`), then `id:` and a number.

2. **Set the variable in the four repositories,** from GitHub's API, so no number is typed by hand ([`gh variable set`](https://cli.github.com/manual/gh_variable_set)), and check each value:

    ```bash
    uid="$(gh api user --jq .id)"
    if [[ "${uid}" =~ ^[0-9]+$ ]]; then
      for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
        gh variable set MERGE_GATE_APPROVER -R "russetleaf/${repo}" --body "${uid}"
        [ "$(gh variable get MERGE_GATE_APPROVER -R "russetleaf/${repo}")" = "${uid}" ] \
          && echo "${repo}: MERGE_GATE_APPROVER matches the user ID" || echo "${repo}: MERGE_GATE_APPROVER DIFFERS"
      done
    else
      echo "user ID not read"
    fi
    ```

    **Expected:** for each of the four repositories, `<repository>: MERGE_GATE_APPROVER matches the user ID` (`gh` prints its own `✓ Created variable` line only when its output is a terminal). If `user ID not read` is printed, nothing was set: run step 1 again.

3. **Check one repository on the screen,** where the variable is created by hand ([store information in variables](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables)): open `https://github.com/russetleaf/russetleaf-docs`; under the repository name, click **Settings**; in the **Security and quality** section of the sidebar, select **Secrets and variables**, then click **Actions**; click the **Variables** tab. **Expected:** `MERGE_GATE_APPROVER` listed under the repository variables, with the number step 1 printed. Where step 2 cannot be run, the same page creates the variable: click **New repository variable**, enter `MERGE_GATE_APPROVER` in the **Name** field and the number from step 1 in the **Value** field, and click **Add variable**; then run step 2's check again.

## Part 5: Apply the `merge-gate` rulesets

**PENDING agent-merge-gate brief N: the agents' App identity, and the bypass design.** The rulesets are written in [`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202): a ruleset `merge-gate` on the default branch of `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress` that requires the check `merge-gate`, with the approver alone as its bypass actor (mode `pull_request`) and no App on its bypass list. They are applied by `russetleaf-infra`'s pipeline: a merge to `main` runs `opentofu-apply`, which waits in the environment `apply` for the operator's approval and then applies the plan that `opentofu-pr` saved for the pull request. The merge is a production change, so it is the operator's.

1. **Check first** (read-only):

    ```bash
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      printf '%s: workflow ' "${repo}"
      gh api "repos/russetleaf/${repo}/contents/.github/workflows/merge-gate.yml" --jq .name 2>/dev/null || printf 'MISSING'
      printf ', rulesets: '; gh api "repos/russetleaf/${repo}/rulesets" --jq '[.[].name] | join(" ")'
    done
    gh variable list -R russetleaf/russetleaf-infra
    gh pr checks 202 -R russetleaf/russetleaf-infra
    ```

    **Expected:** for each repository, `workflow merge-gate.yml` (never `MISSING`: a missing workflow means a required check that never reports, so stop until it is on `main`) and its rulesets, without `merge-gate`; the Actions variables of `russetleaf-infra`, among them `AGENT_PUSH_APP_ID` and the two that the `plan-github` job reads for the rulesets' variables `merge_gate_agent_app_id` and `merge_gate_approver_id` (their names, and the workflow change that reads them, are the operator's, **PENDING agent-merge-gate brief N: the agents' App identity**; with Variant A the App ID is the same number as `AGENT_PUSH_APP_ID`, with Variant B it is `gh api apps/russetleaf-agent-pr --jq .id`); and every check of pull request #202 passing, `plan-github` included. If `plan-github` fails, its log names the missing variable.

2. **Merge the pull request:** open `https://github.com/russetleaf/russetleaf-infra/pull/202`, read the plan in the `plan-github` job's summary, and, once it shows only the four `merge-gate` rulesets added, click the merge dropdown, select **Squash and merge**, click **Squash and merge**, type or accept the commit message if prompted; if the account has more than one email address, click the email address drop-down menu and select the address to use as the Git author email address; then click **Confirm squash and merge** ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)). **Expected:** the pull request shows **Merged**, and the Actions tab of `https://github.com/russetleaf/russetleaf-infra/actions` shows an `opentofu-apply` run waiting.
3. **Approve the apply** ([reviewing deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments)): open the waiting `opentofu-apply` run from `https://github.com/russetleaf/russetleaf-infra/actions/workflows/opentofu-apply.yml`; on the notification, click **Review deployments**; select the environment `apply`; click **Approve and deploy**. **Expected:** the job `apply-github` runs and finishes with a green check.
4. **Check the rulesets:**

    ```bash
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      id="$(gh api "repos/russetleaf/${repo}/rulesets" --jq '.[] | select(.name == "merge-gate") | .id')"
      printf '%s: ' "${repo}"
      gh api "repos/russetleaf/${repo}/rulesets/${id}" \
        --jq '{enforcement, bypass: [.bypass_actors[] | {actor_type, bypass_mode}], checks: [.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context]}'
    done
    ```

    **Expected:** for each repository, `{"enforcement":"active","bypass":[{"actor_type":"User","bypass_mode":"pull_request"}],"checks":["merge-gate"]}` (keys in any order): one bypass actor, a user, and no `Integration`.

## Part 6: Turn on the agents' app for pull requests

**PENDING agent-merge-gate brief N: the agents' App identity.** After [pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926) is merged and `scripts/workstation/setup-ubuntu.sh` has installed `rl-agent-gh`. Once the marker exists, the guard hook refuses `gh pr create`, `gh pr edit` and `gh pr merge` through the operator's sign-in, and agents use `rl-agent-gh` instead; deleting the marker turns it off again. The marker is created by the operator, never by an agent: the hook refuses any agent command or file tool that names it.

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

## Checks

- [ ] `gh api orgs/russetleaf/installations` lists the agents' App with `contents: write`, `metadata: read` and `pull_requests: write` only, on its selected repositories (Part 3 for Variant A, Part 2B for Variant B).
- [ ] Variant B only: one keyring item `GitHub russetleaf-agent-pr - app private key`, whose fingerprint matches the App's only key, and no `russetleaf-agent-pr.*.private-key.pem` left in `~/Downloads` (Part 2B).
- [ ] `gh variable get MERGE_GATE_APPROVER` prints the operator's numeric user ID in each of the four repositories (Part 4).
- [ ] Each of the four repositories has an active `merge-gate` ruleset that requires the check `merge-gate`, with one bypass actor, a user in the mode `pull_request` (Part 5).
- [ ] A test pull request with its **Change** section filled, merged by the agents' App with `rl-agent-gh pr merge --squash`, is refused until the operator approves its head commit, and merges after it (the spec's acceptance criteria; Part 6 turned on).

## If something goes wrong

- **Every merge waits on `merge-gate`:** the workflow is not on `main` in that repository, or it fails. Open the pull request's **Checks** tab; if no `merge-gate` run exists, push the workflow to `main` over SSH; in an emergency, the operator disables the ruleset ([managing rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository)): open the repository's home page (such as `https://github.com/russetleaf/russetleaf-docs`); under the repository name, click **Settings**; in the left sidebar, under **Code, planning, and automation**, click **Rules**, then **Rulesets** (GitHub's page reads "click **Rulesets**, then click **Rulesets**"; follow the screen); on the **Rulesets** page, click `merge-gate`; set the ruleset's status to **Disabled**; at the bottom of the page, click **Save changes**. **Expected:** the **Rulesets** page shows `merge-gate` as disabled, and the pull request no longer waits on `merge-gate`. The drift check reports the change until the code matches; set the status back to **Active** the same way once the workflow is fixed.
- **Every production merge fails with no approver:** `MERGE_GATE_APPROVER` is missing or not a number in that repository; run Part 4 again.
- **The agents' token is refused with `403` on a pull request:** the installation has not approved **Pull requests** (Variant A: Part 3), or the repository is not in the installation.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitHub: ["Modifying a GitHub App registration"](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration) (**Permissions & events**, the dropdown values, **Add a note to users**, **Save changes**, the approval email), ["Approving updated permissions for a GitHub App"](https://docs.github.com/en/apps/using-github-apps/approving-updated-permissions-for-a-github-app) and ["Reviewing and modifying installed GitHub Apps"](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps) (**Third-party Access** → **GitHub Apps** → **Configure**), checked 2026-12-30
- GitHub: ["Registering a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) and ["Installing your own GitHub App"](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app), checked 2026-12-29 for the [agent push App setup guide](agent-push-app.md)
- GitHub: ["Permissions required for GitHub Apps"](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps), checked 2026-12-30 for [pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926)
- GitHub: ["Store information in variables"](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables) (**Secrets and variables** → **Actions** → **Variables** → **New repository variable** → **Add variable**) and the ["Variables reference"](https://docs.github.com/en/actions/reference/workflows-and-actions/variables) (naming rules), checked 2026-12-30
- GitHub: ["Get the authenticated user"](https://docs.github.com/en/rest/users/users#get-the-authenticated-user) (`id`, an integer), checked 2026-12-30
- GitHub: ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) (**Squash and merge**, **Confirm squash and merge**) and ["Managing rulesets for a repository"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository) (**Rulesets**, **Disabled**, **Save changes**), checked 2026-12-30
- GitHub: ["Reviewing deployments"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments) (**Review deployments**, **Approve and deploy**), checked 2026-12-30
- GitHub CLI: ["gh variable set"](https://cli.github.com/manual/gh_variable_set), checked 2026-12-29
