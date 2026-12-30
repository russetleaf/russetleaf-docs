# Setup guide: the agent merge gate

The step-by-step procedure for the merge gate of decision brief 259, option D (answered by the operator on 2026-12-30): background coding agents open, edit and merge pull requests as a GitHub App of their own, never through the operator's `gh` sign-in, and a required check, `merge-gate`, refuses the merge of a production change until the operator has approved the pull request's head commit. It covers giving the agents' App the **Pull requests** permission (or creating a second App), approving the changed permissions on the installation, finding the operator's numeric GitHub user ID and setting it as the Actions variable `MERGE_GATE_APPROVER`, applying the `merge-gate` rulesets, turning the agents' App on for pull requests, and moving the operator's own `gh` sign-in out of the agents' reach. The design is in the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md); the parts built so far are the check ([pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924)), the agents' `gh` wrapper `rl-agent-gh` and the guard hook's refusal ([pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926)), and the rulesets ([`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202)).

> [!IMPORTANT]
> This guide is a draft, written on 2026-12-30 from GitHub's documentation read that day, and not yet checked by the verifier; it is not handed to the operator until the verifier has checked every click path. Steps marked **PENDING decision N** depend on decision N of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#decisions) (decisions 2 to 9, pending the operator). Where the options of a decision lead to different steps, each variant is given and marked with its decision and option, such as **Decision 4, option B**. For decision 3, the agents' App identity, the guide calls the two variants **Variant A** (decision 3, option A: widen the existing App `russetleaf-agent-push`, [agent push App setup guide](agent-push-app.md)) and **Variant B** (decision 3, option B: create a second App). Only the variant the operator chooses is kept once each decision is answered.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** which owns the `russetleaf` organization ([GitHub organization setup guide](github-organization.md)), signed in on `https://github.com` in the browser, with a YubiKey. GitHub may ask to confirm access (its **sudo mode**) before an App's settings are saved; GitHub's pages do not say whether it does, so this is checked on the screen: choose the security key, touch the YubiKey (no PIN); if GitHub asks for the account's password instead, it is in the Bitwarden item `GitHub personal - operator login`.
- **The GitHub CLI** signed in as the operator, with the `read:org` scope (or `admin:org`), to read the installations, and the `repo` scope, to read repository variables; with decision 7, option A's organization variable, the `admin:org` scope, which GitHub's API needs to read an organization's Actions variables.
- **The App `russetleaf-agent-push`,** created, installed and checked by Parts 1 to 7 of the [agent push App setup guide](agent-push-app.md).
- **For Part 5:** the `merge-gate` workflow (`.github/workflows/merge-gate.yml`, pushed by the operator over SSH, since agent pushes refuse workflow files) merged to `main` in each of the four repositories the ruleset covers, and the check of [pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924) merged. A required check whose workflow is not on `main` never reports, so every merge would wait on it.
- **For Part 6:** [pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926) merged, and `rl-agent-gh` installed to `~/.local/bin` by `scripts/workstation/setup-ubuntu.sh`.
- **For Part 7:** decision 2 answered, and, with option A, the setup script's change for decision 2 (the account `rl-operator` and the root-owned `gh`) merged to `main` in `russetleaf-docs`.

Names used in this guide, from the [naming standard](../../standards/naming.md):

| Thing | Name |
|---|---|
| The agents' App for pull requests, Variant A | `russetleaf-agent-push` (the existing App) |
| The agents' App for pull requests, Variant B | `russetleaf-agent-pr` (proposed; **PENDING decision 3: the agents' App identity**) |
| Variant B's keyring item | label `GitHub russetleaf-agent-pr - app private key`, attributes `service` `russetleaf-agent-pr`, `kind` `private-key`, `app-id`, `installation-id` |
| The Actions variable that names the approver | `MERGE_GATE_APPROVER`: an organization variable of `russetleaf`, visible to `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress` (decision 7, option A) |
| The required check, and its ruleset | `merge-gate` |
| The marker that turns the agents' App on for pull requests | `~/.config/russetleaf/agent-app-in-force` |
| The workstation user account that holds the operator's `gh` sign-in, decision 2, option A | `rl-operator` (proposed in the spec, with a rule for the naming standard; **PENDING decision 2**) |
| The root-owned `gh`, decision 2, option A | `/usr/bin/gh` (proposed path; **PENDING decisions 2 and 4**) |
| The GitHub account used only for approvals, decision 2, option C | `russetleaf-approver` (proposed here, with no naming rule yet; **PENDING decision 2**), its email address `<name>+rl-github-approver@<domain>`, and its Bitwarden item `GitHub russetleaf-approver - login` |

**No Bitwarden item** is created by this guide except with decision 2, option C: the operator's user ID is not secret, and Variant B's private key is kept only in the GNOME keyring, as the agent push App's is (agent push credential spec, decision 8). The keyring item's check, found and works, is Part 2B's steps 6 and 7. With decision 2, option C, Part 7 creates the item `GitHub russetleaf-approver - login` and checks it in its steps 3 and 5.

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

    **Expected:** signed in as the operator's account, with `read:org` or `admin:org` and `repo` among the token's scopes (if not, run `gh auth refresh -s read:org,repo`, which opens the browser for GitHub's device sign-in); `russetleaf role: admin`; one line for `russetleaf-agent-push`, `{"app_slug":"russetleaf-agent-push","repository_selection":"selected","permissions":{"contents":"write","metadata":"read"}}` (the keys may come in another order), and, before Variant B is carried out, no line for `russetleaf-agent-pr`; and, for each of the four repositories, an error that the variable is not found. If the App already has `"pull_requests":"write"` (and, with decision 4, option B, `"checks":"read"`), Part 2A is done: go on with Part 3. If a repository already has the variable, it would override the organization variable of Part 4, whose step 5 has it deleted.

## Part 2A: Widen the existing app (variant A)

**PENDING decision 3: the agents' App identity, and decision 4: the App's permissions.** Carry out this part only if the operator chooses to widen the existing App (decision 3, option A); otherwise carry out Part 2B. With **decision 4, option A**, the App's permissions become **Contents: Read and write**, **Metadata: Read-only** and **Pull requests: Read and write**; with **decision 4, option B**, also **Checks: Read-only**, so that `rl-agent-gh` can read a commit's check runs before it merges (`GET /repos/{owner}/{repo}/commits/{ref}/check-runs`, listed under **Checks**, read). Neither option grants **Checks** or **Commit statuses** write. Merging needs Contents write as well: GitHub lists `PUT /repos/{owner}/{repo}/pulls/{pull_number}/merge` under the **Contents** repository permission ([permissions required for GitHub Apps](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)), which the App already holds. This widens decision 2 of the [agent push credential spec](../../specs/phase-1/agent-push-credential.md), so the spec, the statement of applicability (5.18) and the threat model change with the answer.

GitHub's page: [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration).

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** to the right of `russetleaf`. **Expected:** the organization's settings page, with **russetleaf** at the top of the left sidebar and **Developer settings** listed in it. <!-- style: allow -->
2. In the left sidebar, click **Developer settings**, then **GitHub Apps**, then **Edit** to the right of `russetleaf-agent-push`. **Expected:** the App's settings page.
3. In the GitHub Apps settings sidebar, click **Permissions & events**. **Expected:** the sections **Repository permissions**, **Organization permissions** and **Account permissions**. Read-only check, on this screen: under **Repository permissions**, **Contents** shows **Read and write** and **Metadata** shows **Read-only**, and every other entry shows **No access**; if not, stop, since the App differs from the agent push App guide.
4. Under **Repository permissions**, in the dropdown next to **Pull requests**, select **Read and write**. **Decision 4, option B only:** also, in the dropdown next to **Checks**, select **Read-only**. Leave every other permission as it is. **Expected:** the dropdown next to **Pull requests** shows **Read and write**, the one next to **Checks** shows **No access** (decision 4, option A) or **Read-only** (decision 4, option B), **Contents** still shows **Read and write**, **Metadata** **Read-only**, and every other entry **No access**; nothing is saved yet.
5. Under **Add a note to users** (GitHub calls it optional), enter: `Agents open, edit and merge pull requests as this App (decision brief 259, option D).` **Expected:** the box shows exactly that sentence, and the **Save changes** button is at the bottom of the page.
6. Click **Save changes**. **Expected:** the page saves (GitHub's page does not describe the message shown; check on the screen), **Pull requests** shows **Read and write**, and **Checks** shows **No access** (decision 4, option A) or **Read-only** (decision 4, option B). The installation keeps its old permissions until Part 3: "Updated permissions won't take effect on an installation or user authorization until the new permissions are approved."
7. **Check that the approval email reached the owner's address.** "GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions" ([modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)). Open the mailbox of the operator's personal GitHub account's primary email address (listed at `https://github.com/settings/emails`), and look in the inbox and the spam folder for GitHub's message about the permission request of `russetleaf-agent-push`. GitHub's page gives neither its sender nor its subject, so check on the screen. **Expected:** one message naming `russetleaf-agent-push` and the **Pull requests** permission (with decision 4, option B, also **Checks**), with a link to review the request. If none arrives within about 15 minutes, check the address at `https://github.com/settings/emails` and the email settings at `https://github.com/settings/notifications`, and approve from the installation's page (Part 3) meanwhile.

## Part 2B: Create a second app (variant B)

**PENDING decision 3: the agents' App identity, and decision 4: the App's permissions.** Carry out this part only if the operator chooses a second App (decision 3, option B), so that `russetleaf-agent-push` keeps Contents and Metadata only; otherwise carry out Part 2A. The new App gets **Contents: Read and write** (merging needs it, as Part 2A says), **Pull requests: Read and write** and **Metadata: Read-only**, with **decision 4, option B** also **Checks: Read-only**, and is installed on the four repositories the `merge-gate` ruleset covers.

GitHub's pages: [registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), [managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) and [installing your own GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app). <!-- style: allow -->

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** to the right of `russetleaf`. In the left sidebar, click **Developer settings**, then **GitHub Apps**, then **New GitHub App**. **Expected:** the **Register new GitHub App** form. <!-- style: allow -->
2. Fill in the form, from the top:
    - **GitHub App name:** `russetleaf-agent-pr`
    - **Description** (a box with **Write** and **Preview** tabs below the name on 2026-12-24, which GitHub's page does not describe; check on the screen): `Background coding agents' pull requests in the RussetLeaf repositories`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-docs`
    - **Callback URL:** empty. **Expire user authorization tokens:** leave selected. **Request user authorization (OAuth) during installation** and **Enable Device Flow:** cleared. **Setup URL:** empty. **Redirect on update:** cleared.
    - **Webhook:** clear **Active**.
    - **Permissions:** under **Repository permissions**, set **Contents** to **Read and write** and **Pull requests** to **Read and write**; check on the screen that **Metadata** shows **Read-only**, and set it if not. **Decision 4, option B only:** also set **Checks** to **Read-only**. Leave every other permission at **No access**.
    - **Where can this GitHub App be installed?:** **Only on this account**.

    **Expected:** before anything is submitted, the form shows the name `russetleaf-agent-pr`, the description and homepage URL above, **Active** under **Webhook** cleared, **Contents** and **Pull requests** at **Read and write**, **Metadata** at **Read-only**, **Checks** at **No access** (decision 4, option A) or **Read-only** (decision 4, option B), every other permission at **No access**, and **Only on this account** selected.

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

    **Expected:** `{"repository_selection":"selected","permissions":{"contents":"write","metadata":"read","pull_requests":"write"},"events":[]}` with decision 4, option A, or `{"repository_selection":"selected","permissions":{"checks":"read","contents":"write","metadata":"read","pull_requests":"write"},"events":[]}` with decision 4, option B (keys in any order); exactly five lines from the search, `label = GitHub russetleaf-agent-pr - app private key`, `attribute.service = russetleaf-agent-pr`, `attribute.kind = private-key`, and `attribute.app-id` and `attribute.installation-id` with the numbers step 5 printed; `bytes:` and a number between about 1600 and 1800; and `-----BEGIN RSA PRIVATE KEY-----`.

7. **Check the keyring item: works.** The stored key is the download byte for byte, and its fingerprint is the one GitHub lists:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-agent-pr.*.private-key.pem 2>/dev/null | head -n 1)"
    cmp -s <(secret-tool lookup service russetleaf-agent-pr kind private-key) "${pem}" && echo "keyring item: match" || echo "keyring item: DIFFER"
    printf 'fingerprint: SHA256:'; secret-tool lookup service russetleaf-agent-pr kind private-key \
      | openssl rsa -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64
    ```

    **Expected:** `keyring item: match`, and a fingerprint equal to the one the App's **Key pairs** page lists. A token minted with the item is the last part of the check: `tools/agent_push_token.py` reads only `russetleaf-agent-push`'s item today, so the mint-and-revoke check for `russetleaf-agent-pr` waits on the tool's support for a second App (**PENDING decision 3: the agents' App identity**), and is added here with it. Keep the download until that check has passed.

8. **Delete the download,** only once step 7's checks, the minted token included, have passed:

    ```bash
    shred -u ~/Downloads/russetleaf-agent-pr.*.private-key.pem
    ls ~/Downloads/russetleaf-agent-pr.*.private-key.pem 2>/dev/null || echo "no key file left in ~/Downloads"
    ```

    **Expected:** `no key file left in ~/Downloads`.

## Part 3: Approve the new permissions on the installation (variant A)

**PENDING decision 3: the agents' App identity, and decision 4: the App's permissions.** Only after Part 2A: a new repository permission takes effect on an installation only once the installation's account approves it. "When you add new repository or organization permissions for an app, each account where the app is installed will need to approve the new permissions", and "GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions" ([modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)). Variant B needs no approval: its installation was made with its permissions.

GitHub's pages: [approving updated permissions for a GitHub App](https://docs.github.com/en/apps/using-github-apps/approving-updated-permissions-for-a-github-app) and [reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps). Neither page gives the steps or the labels of the approval for an organization's installation, so the labels in step 2 are checks on the screen.

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** next to `russetleaf`. In the sidebar, under **Third-party Access**, click **GitHub Apps**, then **Configure** next to `russetleaf-agent-push`. **Expected:** the installation's page, with its **Permissions** listed. <!-- style: allow -->
2. On that page, find the request for the new permission (it may also be reached from the link in GitHub's email, sent to the organization owner's address); its labels are not documented, so check on the screen: it names **Pull requests: Read and write** (with decision 4, option B, also **Checks: Read-only**) and offers a button to accept the new permissions. Click it. **Expected:** the installation's **Permissions** list read and write access to pull requests (with decision 4, option B, also read access to checks). If the request names any other permission, stop and do not accept it: the App's registration differs from Part 2A.
3. **Check the email against the request:** open the link in the message found in Part 2A, step 7. **Expected:** it opens the same installation's request, now accepted or no longer pending (GitHub does not document that page; check on the screen), which shows that GitHub's requests for this App's permissions reach the owner's address. If Part 2A, step 7 found no message, fix the address or the email settings before going on, since later permission requests for the App would go unseen.
4. **Check the installation:**

    ```bash
    gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-agent-push") | {repository_selection, permissions, events}'
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      python3 -I ~/GitHub/russetleaf-docs/tools/agent_push_token.py check --repository "${repo}"
    done
    ```

    **Expected:** one line, `{"repository_selection":"selected","permissions":{"contents":"write","metadata":"read","pull_requests":"write"},"events":[]}` with decision 4, option A, or `{"repository_selection":"selected","permissions":{"checks":"read","contents":"write","metadata":"read","pull_requests":"write"},"events":[]}` with decision 4, option B (keys in any order); and, for each of the five repositories, `Minted a token for <repository>, expiring <time>` followed by `Revoked it`: the push token still asks for Contents write only, so `rl-agent-push` is unchanged.

## Part 4: Set `MERGE_GATE_APPROVER`

<!-- vale off -->
<!-- GitHub's naming rule, quoted word for word, names the reserved prefix in capitals. -->
The `merge-gate` check reads the approver as a numeric GitHub user ID only, from the Actions variable `MERGE_GATE_APPROVER` (the workflow reads `vars.MERGE_GATE_APPROVER`, which an organization variable or a repository variable of that name both supply), and refuses a login; a missing or non-numeric value makes every production merge fail closed ([pull request #924](https://github.com/russetleaf/russetleaf-docs/pull/924)). A login can be renamed and then taken by another account; the numeric ID cannot. The ID comes from GitHub's API for the signed-in account, `GET /user` ([get the authenticated user](https://docs.github.com/en/rest/users/users#get-the-authenticated-user)), whose `id` is an integer. The variable reaches each of the four repositories whose `merge-gate` workflow reads it. Its name follows GitHub's rules for configuration variables: "Can only contain alphanumeric characters (`[a-z]`, `[A-Z]`, `[0-9]`) or underscores (`_`)" and "Must not start with the `GITHUB_` prefix" ([variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)).
<!-- vale on -->

**PENDING decision 7: the approver.** The operator is the drafted approver, the user whose ID [`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202) reserves (with decision 2, option C, the approver is the account `russetleaf-approver` instead, and step 1 reads its ID); whether `russetleaf-llm-summarizer` also gets the variable is **PENDING decision 9**. This part is carried out only if decision 7 is A: an organization Actions variable. Decision 7's options B (`CODEOWNERS`) and C (any admin's approval) set no variable, so with either this part is skipped.

**Decision 7, option A.** Pull request #202 creates no variable: it only reserves the OpenTofu variable `merge_gate_approver_id`, used by no resource, and its comment says the resource "is added once the operator answers". So Part 5's apply does not set `MERGE_GATE_APPROVER`. It is set in one of two ways, chosen with decision 7's answer: by hand, with the GitHub CLI (step 3), or by a later `russetleaf-infra` change that adds it as a resource of `envs/github` (step 4). Only an organization owner can change an organization variable either way. GitHub's [variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables): "If a variable with the same name exists at multiple levels, the variable at the lowest level takes precedence." So a repository variable named `MERGE_GATE_APPROVER` would override the organization's; step 5 checks that none exists.

> [!NOTE]
> The OpenTofu resource in step 4 (`github_actions_organization_variable` and its arguments) is checked only against Pulumi's bridged documentation of the GitHub provider, pending a check against the provider's own documentation for version 6.13.0.

1. **Find the numeric user ID** (read-only):

    ```bash
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `login:` and the operator's own login (if another account is shown, stop and sign the GitHub CLI in as the operator with `gh auth login`), then `id:` and a number. With decision 2, option C, run `gh api users/russetleaf-approver --jq '"login: \(.login), id: \(.id)"'` instead, and in every later step of this part read `gh api users/russetleaf-approver --jq .id` where the commands read `gh api user --jq .id`. **Expected:** `login: russetleaf-approver, id:` and a number.

2. **Check the organization's plan** (read-only). The organization is on GitHub Team, bought on 2026-12-28 ([step 5.5 spec](../../specs/phase-1/5.5-self-hosted-runners.md)), and an organization variable needs it: "Organization-level secrets and variables are not accessible by private repositories for GitHub Free." ([use variables](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables)). Reading the organization's plan needs a token with the `admin:org` scope:

    ```bash
    gh api orgs/russetleaf --jq .plan.name
    ```

    **Expected:** `team`. If it prints `free`, stop: a private repository would not read the organization variable, and every production merge there would fail closed. If it prints nothing, run `gh auth refresh -s admin:org`, which opens the browser for GitHub's device sign-in, and run the command again.

3. **Set by hand** (**PENDING decision 7: carry out this step or step 4, as the answer sets**): set the organization variable to the numeric ID, visible to the four repositories only ([`gh variable set`](https://cli.github.com/manual/gh_variable_set)):

    ```bash
    uid="$(gh api user --jq .id)"
    [[ "${uid}" =~ ^[0-9]+$ ]] \
      && gh variable set MERGE_GATE_APPROVER --org russetleaf --visibility selected \
        --repos russetleaf-docs,russetleaf-gitops,russetleaf-infra,russetleaf-wordpress --body "${uid}" \
      || echo "NOT set: the user ID is not a number"
    ```

    **Expected:** a line saying the variable `MERGE_GATE_APPROVER` was created for `russetleaf` (the wording is on the screen, not in the manual), and no `NOT set` line. If GitHub refuses with `403`, run `gh auth refresh -s admin:org`, which opens the browser for GitHub's device sign-in, and run the block again. Then go on with step 5.

4. **Or set it with a later `russetleaf-infra` change** (**PENDING decision 7**), instead of step 3: open that pull request, click the **Checks** tab, click the `plan-github` job, and read its summary. Then read the four repositories' IDs:

    ```bash
    gh api user --jq '"user ID: \(.id)"'
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      printf '%s: ' "${repo}"; gh api "repos/russetleaf/${repo}" --jq .id
    done
    ```

    **Expected:** the plan adds one `github_actions_organization_variable` with `variable_name = "MERGE_GATE_APPROVER"`, `value` equal to the `user ID:` number, `visibility = "selected"`, and `selected_repository_ids` holding exactly the four numbers the loop prints, one per repository. If the plan has no such resource, or a different value or visibility, stop: the pull request differs from decision 7, option A. Then merge that pull request and approve its apply as Part 5's steps 2 and 3 do for pull request #202. **Expected:** the job `apply-github` finishes with a green check.
5. **Check the variable:**

    ```bash
    uid="$(gh api user --jq .id)"
    [[ "${uid}" =~ ^[0-9]+$ ]] && [ "$(gh variable get MERGE_GATE_APPROVER --org russetleaf)" = "${uid}" ] \
      && echo "organization: MERGE_GATE_APPROVER matches the user ID" || echo "organization: MERGE_GATE_APPROVER DIFFERS"
    gh api orgs/russetleaf/actions/variables/MERGE_GATE_APPROVER --jq '"visibility: \(.visibility)"'
    gh api orgs/russetleaf/actions/variables/MERGE_GATE_APPROVER/repositories --jq '"repositories: \([.repositories[].name] | sort | join(" "))"'
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      gh variable get MERGE_GATE_APPROVER -R "russetleaf/${repo}" >/dev/null 2>&1 \
        && echo "${repo}: repository variable SET, which overrides the organization's" || echo "${repo}: no repository variable"
    done
    ```

    **Expected:** `organization: MERGE_GATE_APPROVER matches the user ID`; `visibility: selected`; `repositories: russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress`; and, for each of the four repositories, `<repository>: no repository variable`. The `repositories` call answers `409` unless the variable's visibility is `selected`; a `409` there means the visibility differs from step 3 or step 4, so stop. If GitHub refuses the organization calls with `403`, run `gh auth refresh -s admin:org`, which opens the browser for GitHub's device sign-in, and run the block again. If a repository variable is set, delete it with `gh variable delete MERGE_GATE_APPROVER -R russetleaf/<repository>` and run the block again.

6. **Check it on the screen:** go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** to the right of `russetleaf`; in the sidebar's **Security and quality** section, select **Secrets and variables**, then click **Actions**; click the **Variables** tab. **Expected:** `MERGE_GATE_APPROVER` listed under the organization variables, with the number step 1 printed; and, as a check on the screen (GitHub's pages do not describe this label), that it shows as available to four repositories. Change nothing here: a value set by step 3 changes only with the same command, and a value set by step 4 is OpenTofu's, where a change on the screen is drift. <!-- style: allow -->

## Part 5: Apply the `merge-gate` rulesets

**PENDING decision 3: the agents' App identity, decision 5: the App on `main-updates`, decision 7: the approver, decision 8: the bypass design, and decision 9: `russetleaf-llm-summarizer`.** The rulesets are written in [`russetleaf-infra` pull request #202](https://github.com/russetleaf/russetleaf-infra/pull/202): a ruleset `merge-gate` on the default branch of `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress` that requires the check `merge-gate`, in a ruleset of its own in every case, never in the ruleset `main`. By default it has no bypass actor (decision 8, option A); only with the OpenTofu variable `merge_gate_operator_bypass` set to true (decision 8, option B) does it gain one, the operator as `OrganizationAdmin` in mode `pull_request`. No App is on its bypass list in either case. They are applied by `russetleaf-infra`'s pipeline: a merge to `main` runs `opentofu-apply`, which waits in the environment `apply` for the operator's approval and then applies the plan that `opentofu-pr` saved for the pull request. The merge is a production change, so it is the operator's.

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

    **Expected:** for each repository, `workflow merge-gate.yml` (never `MISSING`: a missing workflow means a required check that never reports, so stop until it is on `main`) and its rulesets, without `merge-gate`; the Actions variables of `russetleaf-infra`, among them `AGENT_PUSH_APP_ID` and the two that the `plan-github` job reads for the rulesets' variables `merge_gate_agent_app_id` and `merge_gate_approver_id` (their names, and the workflow change that reads them, are the operator's, **PENDING decisions 3 and 7**; with Variant A the App ID is the same number as `AGENT_PUSH_APP_ID`, with Variant B it is `gh api apps/russetleaf-agent-pr --jq .id`); and every check of pull request #202 passing, `plan-github` included. If `plan-github` fails, its log names the missing variable.

2. **Merge the pull request:** open `https://github.com/russetleaf/russetleaf-infra/pull/202`, read the plan in the `plan-github` job's summary, and, once it shows only the four `merge-gate` rulesets added, click the merge dropdown, select **Squash and merge**, click **Squash and merge**, type or accept the commit message if prompted; if the account has more than one email address, click the email address drop-down menu and select the address to use as the Git author email address; then click **Confirm squash and merge** ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)). **Expected:** the pull request shows **Merged**, and the Actions tab of `https://github.com/russetleaf/russetleaf-infra/actions` shows an `opentofu-apply` run waiting.
3. **Approve the apply** ([reviewing deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments)): open the waiting `opentofu-apply` run from `https://github.com/russetleaf/russetleaf-infra/actions/workflows/opentofu-apply.yml`; on the notification, click **Review deployments**; select the environment `apply`; click **Approve and deploy**. **Expected:** the job `apply-github` runs and finishes with a green check.
4. **Check the rulesets:**

    ```bash
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      id="$(gh api "repos/russetleaf/${repo}/rulesets" --jq '.[] | select(.name == "merge-gate") | .id')"
      printf '%s: ' "${repo}"
      gh api "repos/russetleaf/${repo}/rulesets/${id}" \
        --jq '{enforcement, bypass: [(.bypass_actors // [])[] | {actor_type, bypass_mode}], checks: [.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context]}'
    done
    ```

    GitHub's [rules API](https://docs.github.com/en/rest/repos/rules): "To prevent leaking sensitive information, the bypass_actors property is only returned if the user making the API request has write access to the ruleset." The filter reads a missing `bypass_actors` as an empty list, so that the command does not fail. The operator, as an organization owner, has that access, so the list shown is the ruleset's own.

    **Expected, decision 8, option A** (the default): for each repository, `{"enforcement":"active","bypass":[],"checks":["merge-gate"]}` (keys in any order): no bypass actor at all.

    **Expected, decision 8, option B** (`merge_gate_operator_bypass` set to true): for each repository, `{"enforcement":"active","bypass":[{"actor_type":"OrganizationAdmin","bypass_mode":"pull_request"}],"checks":["merge-gate"]}` (keys in any order): one bypass actor, the organization's owners, and no `Integration`.

    If a repository shows any other bypass list, stop: the ruleset differs from the answer to decision 8.

## Part 6: Turn on the agents' app for pull requests

**PENDING decision 2: the operator's sign-in, decision 3: the agents' App identity, and decision 4: the App's permissions.** After [pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926) is merged and `scripts/workstation/setup-ubuntu.sh` has installed `rl-agent-gh`. Once the marker exists, agents use `rl-agent-gh` instead, and the guard hook refuses these when an agent runs them through the operator's sign-in rather than through `rl-agent-gh` (the spec's Approach, part (e), and [pull request #926](https://github.com/russetleaf/russetleaf-docs/pull/926)):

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

**PENDING decision 2: the operator's sign-in.** While agents run `gh` with the operator's own sign-in, they can approve their own pull requests as the operator, which `merge-gate` would accept; the guard hook's refusals of Part 6 match command text, so they are defense in depth, not a boundary. Decision 2 sets how the sign-in leaves the agents' reach, and this part gives one variant per option. Carry out only the variant of the option the operator chooses, before the last line of the Checks (the test pull request), since until then an approval proves nothing. GitHub CLI's page: [`gh auth login`](https://cli.github.com/manual/gh_auth_login) ("After completion, an authentication token will be stored securely in the system credential store.", and "If a credential store is not found or there is an issue using it gh will fallback to writing the token to a plain text file.").

### If decision 2 is A: a second workstation user account

**PENDING decision 2, option A.** The operator's `gh` sign-in moves to the workstation user account `rl-operator`, `gh` is installed root-owned at `/usr/bin/gh`, and the operator's own account is signed out of `gh`. Agents, in the operator's session, keep only `rl-agent-gh` and the App's per-call tokens, for reads as well as writes. After this variant, every `gh` command in this guide and in other hand-offs runs in a terminal of `rl-operator` (step 4), not in the operator's own.

1. **Check first** (read-only), in the operator's own terminal:

    ```bash
    git -C ~/GitHub/russetleaf-docs branch --show-current
    id rl-operator 2>&1
    ls -l /usr/bin/gh 2>&1
    command -v gh
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    env | grep -cE '^(GH_TOKEN|GITHUB_TOKEN|GH_ENTERPRISE_TOKEN)='
    ```

    **Expected:** `main` (if not, commit or stash that clone's work and switch it to `main` with `git -C ~/GitHub/russetleaf-docs switch main` and `git -C ~/GitHub/russetleaf-docs pull --ff-only`); `id: 'rl-operator': no such user`; `ls: cannot access '/usr/bin/gh': No such file or directory`; a path under `~/.local/share/mise/` for `gh`; signed in as the operator's account; and `0`, no token in the environment. If `rl-operator` or `/usr/bin/gh` already exists, the setup script has already run: go on with step 3.

2. **Run the setup script,** which creates the account `rl-operator` and installs `gh` from GitHub's package repository. `sudo` asks for the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/setup-ubuntu.sh
    ```

    **Expected:** the script ends with no line starting `ERROR`, and the prompt returns.

3. **Check the account and the binary:**

    ```bash
    id rl-operator
    stat -c '%U:%G %a %n' /usr/bin/gh /home/rl-operator
    /usr/bin/gh --version | head -n 1
    command -v rl-agent-gh
    ```

    **Expected:** `uid=<number>(rl-operator) gid=<number>(rl-operator) groups=<number>(rl-operator)`, in no other group (no `sudo`); `root:root 755 /usr/bin/gh`; `rl-operator:rl-operator 750 /home/rl-operator`, so the operator's own account, and every agent in it, cannot enter that folder; `gh version` and a version number; and `~/.local/bin/rl-agent-gh`.

4. **Open a terminal as `rl-operator`.** `sudo` asks for the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`:

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** the prompt changes to `rl-operator@` and the workstation's host name.

5. **Check the terminal** (read-only), in that terminal:

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login`.

6. **Sign `gh` in as the operator,** in the same terminal:

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web --scopes admin:org,repo
    ```

    `gh` prints a one-time code and asks to press Enter to open `https://github.com/login/device` in the browser; press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, signed in on `https://github.com` as the operator's personal GitHub account, open `https://github.com/login/device`, enter the code, click **Continue**, and authorize **GitHub CLI** (the labels of the device page are not given on `gh`'s page; check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** the terminal prints `✓ Authentication complete.` and `✓ Logged in as` the operator's login (these lines are on screen; not in the manual).

7. **Check the sign-in,** in the same terminal; the file's contents are never shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    ls -l ~/.config/gh/
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `Logged in to github.com account` and the operator's login, followed by `(/home/rl-operator/.config/gh/hosts.yml)` or `(keyring)`, and the scopes `admin:org` and `repo`; `hosts.yml` listed with the mode `-rw-------` and the owner `rl-operator`; and the operator's login with the same `id` as Part 4, step 1. Then type `exit` to leave the terminal of `rl-operator`. **Expected:** the prompt returns to the operator's own account.

8. **Sign the operator's own account out of `gh`,** in the operator's own terminal. With no flags, `gh auth logout` prompts for a host and an account, so both are given; by default it also revokes the OAuth token on GitHub (`--no-revoke` would keep it, which is not wanted here) ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)):

    ```bash
    gh auth logout --hostname github.com --user "$(gh api user --jq .login)"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login (on screen; not in the manual).

9. **Check that the token is out of reach,** in the operator's own terminal, where the agents run; no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    test -r /home/rl-operator/.config/gh/hosts.yml && echo "rl-operator's gh file: READABLE" || echo "rl-operator's gh file: not readable"
    secret-tool lookup service gh:github.com >/dev/null 2>&1 && echo "login keyring: gh token FOUND" || echo "login keyring: no gh token"
    env | grep -cE '^(GH_TOKEN|GITHUB_TOKEN|GH_ENTERPRISE_TOKEN)='
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login`; `rl-operator's gh file: not readable`; `login keyring: no gh token`; and `0`. If the keyring still holds a token, run `gh auth logout --hostname github.com` again; if the file is readable, stop: the home folder's mode differs from step 3.

### If decision 2 is B: keep the shared sign-in, with the guard hook

**PENDING decision 2, option B.** Nothing on the workstation changes: the operator's `gh` sign-in stays in the session the agents share, and the guard hook's refusals of Part 6 are the only stop, recorded by the agents as a controlled deviation in the statement of applicability's row 8.32 and the risk register. The operator's part is one read-only check that the refusals are in force.

1. **Check the hook and the marker** (read-only):

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in'
    [ -e ~/.config/russetleaf/agent-app-in-force ] && echo "marker: exists" || echo "marker: does not exist"
    (cd ~/GitHub/russetleaf-docs && python3 -m unittest discover -s tools/tests -p 'test_claude_guard_hook.py' </dev/null 2>&1 | tail -n 1)
    ```

    **Expected:** signed in as the operator's account; `marker: exists` (if not, carry out Part 6 first); and `OK`, or `OK (skipped=` and a number: the hook's tests pass, the refusals of Part 6 among them.

### If decision 2 is C: a second GitHub account used only for approvals

**PENDING decision 2, option C.** A second GitHub account, `russetleaf-approver`, is the only approver named by decision 7, signed in only on GitHub's website with the YubiKeys, never with `gh` or a token on the workstation. It is one more paid seat on the GitHub Team plan, "$4USD" "per user / month" ([GitHub pricing](https://github.com/pricing)), recorded in the design's cost table and the [supplier register](../../security/suppliers.md) with the answer. The operator's own `gh` sign-in stays where it is.

1. **Check first** (read-only):

    ```bash
    gh api users/russetleaf-approver --jq .login 2>&1
    gh api orgs/russetleaf --jq '"plan: \(.plan.name), seats: \(.plan.seats), filled: \(.plan.filled_seats)"'
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    **Expected:** `gh: Not Found (HTTP 404)`, so the name is free (if a login is printed, stop: a new name needs the naming standard first); `plan: team`, with the seats and the seats filled; and `Bitwarden unlocked`. If it prints `Bitwarden LOCKED`, unlock it in a block of its own, `export BW_SESSION="$(bw unlock --raw)"`, which asks for the Bitwarden master password, from memory.

2. **Create the Bitwarden item,** in the Bitwarden desktop app: click **New**, then **Login** (the labels may differ by version; check on the screen). Fill in **Name** `GitHub russetleaf-approver - login`, **Username** `russetleaf-approver`, **Password** an account password (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`) from the password generator, **URI** `https://github.com/login`, and **Notes** `Email: <name>+rl-github-approver@<domain>`, with the real address the account signs up with in step 4; click **Save**. **Expected:** the item is listed under its name.
3. **Check the item: found:**

    ```bash
    bw sync >/dev/null && bw list items --search 'GitHub russetleaf-approver - login' | jq -r '.[] | "\(.name) | \(.login.username) | password length \(.login.password | length) | notes hold the address: \((.notes // "") | test("^Email: .+\\+rl-github-approver@"))"'
    ```

    **Expected:** exactly one line, `GitHub russetleaf-approver - login | russetleaf-approver | password length 24 | notes hold the address: true`. If it ends `false`, edit the item's **Notes** as step 2 sets out, then run this check again.

4. **Create the account:** in a private browser window, open `https://github.com/signup`; enter the email address `<name>+rl-github-approver@<domain>` (the real address is kept in the Bitwarden item's notes), the password from the item, and the username `russetleaf-approver`; complete GitHub's verification puzzle and enter the code GitHub emails to the address. **Expected:** the new account's dashboard, at `https://github.com/`, signed in as `russetleaf-approver`.
5. **Check the item: works:** in the same window, click the profile picture, then **Sign out**; open `https://github.com/login`, and sign in with the username and password from the item. **Expected:** the dashboard, signed in as `russetleaf-approver`.
6. **Turn on two-factor authentication with the YubiKeys:** open `https://github.com/settings/security`, the **Password and authentication** page, in the **Access** section of the sidebar; under **Two-factor authentication**, click **Enable two-factor authentication**. For the authenticator app, click **setup key** to show the key as text, paste it into the Bitwarden item's **Authenticator key (TOTP)** field and save the item, then enter the item's current code under **Verify the code from the app**. Under <!-- vale Google.FirstPerson = NO -->**Save your recovery codes**, click **Download**, attach the downloaded file to the Bitwarden item, then click **I have saved my recovery codes**<!-- vale Google.FirstPerson = YES -->, and delete the download with `shred -u` and its path. Then, next to **Security keys**, click **Add**, then **Register new security key**, enter a nickname (the YubiKey's label), click **Add**, and touch the key; repeat for the second YubiKey. **Expected:** **Two-factor authentication** shows enabled, and **Security keys** lists both YubiKeys. <!-- style: allow -->
7. **Test each second factor:** sign out; sign in at `https://github.com/login` with only the first YubiKey plugged in, and choose the security key when GitHub asks; sign out, and repeat with only the second YubiKey; sign out, and sign in once more with the authenticator code from the item. **Expected:** each of the three sign-ins reaches the dashboard as `russetleaf-approver`.
8. **Add the account to the organization,** in the operator's own browser window, signed in as the operator: open `https://github.com/orgs/russetleaf/people`, click **Invite member**, enter the username `russetleaf-approver`, click **Invite**, choose **Member** from the **Role in the organization** dropdown, then click **Send invitation**; in the private window, signed in as `russetleaf-approver`, open `https://github.com/orgs/russetleaf/invitation` and click **Join russetleaf**. Then, for each of `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`, open `https://github.com/russetleaf/<repository>/settings/access`, the **Collaborators & teams** page, click **Add people**, enter `russetleaf-approver`, under **Choose a role** select **Write**, then click **Add russetleaf-approver to <repository>**. **Expected:** the organization's **People** page lists `russetleaf-approver`.
9. **Check the access** (read-only), in the operator's own terminal:

    ```bash
    gh api orgs/russetleaf/members/russetleaf-approver -i 2>&1 | head -n 1
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      printf '%s: ' "${repo}"; gh api "repos/russetleaf/${repo}/collaborators/russetleaf-approver/permission" --jq .permission
    done
    gh api users/russetleaf-approver --jq '"approver id: \(.id)"'
    ```

    **Expected:** `HTTP/2.0 204 No Content`; `write` for each of the four repositories; and `approver id:` and a number, the ID Part 4 sets as `MERGE_GATE_APPROVER`. Sign the private window out. The account is never signed in with `gh` or given a token.

## Checks

- [ ] `gh api orgs/russetleaf/installations` lists the agents' App with `contents: write`, `metadata: read` and `pull_requests: write` only (decision 4, option A) or also `checks: read` (decision 4, option B), on its selected repositories (Part 3 for Variant A, Part 2B for Variant B).
- [ ] Variant B only: one keyring item `GitHub russetleaf-agent-pr - app private key`, whose fingerprint matches the App's only key, and no `russetleaf-agent-pr.*.private-key.pem` left in `~/Downloads` (Part 2B).
- [ ] `MERGE_GATE_APPROVER` holds the numeric user ID of the approver: as the organization variable, visible to the four repositories, with no repository variable of that name (decision 7, option A; Part 4).
- [ ] The operator's `gh` sign-in is out of the agents' reach as decision 2 sets: with option A, `gh auth status` in the operator's own account reports no sign-in and the sign-in lives in `rl-operator`; with option B, the guard hook's tests pass and the marker exists; with option C, `russetleaf-approver` has write access to the four repositories and is the approver (Part 7).
- [ ] Each of the four repositories has an active `merge-gate` ruleset that requires the check `merge-gate`, with no bypass actor (decision 8, option A) or one, `OrganizationAdmin` in the mode `pull_request` (decision 8, option B) (Part 5).
- [ ] A test pull request with its **Change** section filled, merged by the agents' App with `rl-agent-gh pr merge --squash`, is refused until the operator approves its head commit, and merges after it (the spec's acceptance criteria; Parts 6 and 7 done).

## If something goes wrong

- **Every merge waits on `merge-gate`:** the workflow is not on `main` in that repository, or it fails. Open the pull request's **Checks** tab; if no `merge-gate` run exists, push the workflow to `main` over SSH; in an emergency, the operator disables the ruleset ([managing rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository)): open the repository's home page (such as `https://github.com/russetleaf/russetleaf-docs`); under the repository name, click **Settings**; in the left sidebar, under **Code, planning, and automation**, click **Rules**, then **Rulesets** (GitHub's page reads "click **Rulesets**, then click **Rulesets**"; follow the screen); on the **Rulesets** page, click `merge-gate`; set the ruleset's status to **Disabled**; at the bottom of the page, click **Save changes**. **Expected:** the **Rulesets** page shows `merge-gate` as disabled, and the pull request no longer waits on `merge-gate`. The drift check reports the change until the code matches; set the status back to **Active** the same way once the workflow is fixed.
- **Every production merge fails with no approver:** the organization variable `MERGE_GATE_APPROVER` is missing, not a number or not visible to that repository, or a repository variable of that name overrides it; run Part 4's checks again.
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
- GitHub CLI: ["gh auth login"](https://cli.github.com/manual/gh_auth_login) (the credential store and the fallback file) and GitHub: ["Pricing"](https://github.com/pricing) (the Team plan's seat price), checked 2026-12-30 for the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md)
