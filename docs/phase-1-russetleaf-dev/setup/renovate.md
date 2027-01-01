# Setup guide: Renovate in every repo

The step-by-step procedure for **Renovate**, which opens a pull request for each dependency update in every repo (Phase 1 [step 1.1](../plan.md#step-11-create-the-repos)), following the Phase 1 design's [update strategy](../design.md#update-strategy) and [ADR 1011](../adr/1011-update-strategy.md). Renovate is **self-hosted**: a scheduled workflow in `russetleaf-docs` (`.github/workflows/renovate.yml`) runs it for all four repos as the project's own GitHub App, `russetleaf-renovate`, so no outside service has access to the repos and no outside account is needed. The reasons, and the alternatives (Mend's hosted Renovate app, Dependabot, Snyk), are in the plan's [decision log](../plan.md#decision-log).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** which owns the `russetleaf` organization ([GitHub organization setup guide](github-organization.md)), with a YubiKey.
- **Each repo's ruleset on `main`** ([GitHub organization setup guide, Part 8](github-organization.md#part-8-protect-main-in-each-repo)), so Renovate's pull requests must pass the repo's checks like any other change, and the app cannot push to `main`.
- **The workstation account `rl-operator` and the root-owned `/usr/bin/gh`** ([agent merge gate setup guide](agent-merge-gate.md), Part 5), for Part 4's secrets: the operator keeps no `gh` sign-in for routine work.
- **Bitwarden,** with the `bw` CLI signed in to the project's data folder ([workstation Bitwarden setup guide](workstation-bitwarden.md)), for the app's private key.
- **In `russetleaf-docs` on `main`:** the workflow, its global settings (`renovate/self-hosted.json`: the four repos, signed commits, and the onboarding configuration) and the shared preset (`renovate/default.json`), which every repo's `renovate.json` extends, so a setting changes in one place.

## What the preset sets

| Setting | Value | Why |
|---|---|---|
| Base | `config:recommended` | Renovate's recommended defaults, including the Dependency Dashboard and updates of actions pinned by commit hash along with their version comments |
| Schedule | Mondays, 00:00 to 06:00 New York time (`America/New_York`, [ADR 1062](../adr/1062-time-zones.md)) | One weekly batch to review ([update strategy](../design.md#renovate-settings-all-four-repos)) |
| Security updates | At any time, from the OSV vulnerability database, so on the workflow's next run (every four hours) | They skip the weekly schedule; OSV needs no dependency graph, which is off in most repos. OSV covers only direct dependencies, and of the project's only Composer and PyPI ones, not Docker images, Helm charts, GitHub Actions or OpenTofu providers; what covers the rest is pending, decision 13 in the [step 5.1 spec](../../specs/phase-1/5.1-wordpress-image.md#decisions) (project review finding `6c`) |
| Auto-merge | Patch updates of GitHub Actions and the `.mise.toml` tools, three days after their release, once the required checks pass. In `russetleaf-infra`, what stops a Renovate pull request from merging without the operator today is the [agent merge gate](agent-merge-gate.md): every path there except `docs/` and Markdown is a production change, whose required check `merge-gate` passes only once the operator approves the pull request's head commit (decision log, 2026-12-30). The required check `plan-github` does not yet wait for the operator's approval in the `plan` environment on pull requests; that wait comes with the fix of project review finding `2a`, which is pending (decision log, 2026-12-27) | The design's low-risk tier; the three days let a bad release be pulled before it lands |
| Renovate's own version | The `renovate-version` in the workflow is tracked by a custom rule; the workflow's actions are tracked like any other | Renovate updates itself through reviewed pull requests |
| Not updated | The shared workflows from `russetleaf-docs` (`russetleaf/russetleaf-docs/.github/workflows/<name>.yml@<commit>` in the code repos) | Moving that pin also needs the copied tool files updated, or the drift check fails, so it is done by hand |

Later steps add the rules for what does not exist yet: Helm charts, images, OpenTofu providers, Composer and Python lock files, and the custom version rules for Talos, Kubernetes and the EKS AMI.

## Part 1: Create the app (once)

1. **Check first** (read-only) whether the app already exists, in the browser, signed in on `https://github.com` as the operator's personal GitHub account, which owns the organization (the operator keeps no `gh` sign-in for routine work: [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D). If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). Follow steps 2 and 3's path as far as **Registered GitHub Apps**, without selecting **New GitHub App**. **Expected:** the list of the organization's own apps, without `russetleaf-renovate`: the app does not exist yet, so go on with step 2. If the list shows `russetleaf-renovate`, the app exists: skip this part, and check its permissions against step 4's table on its settings (**Edit** next to `russetleaf-renovate`, then **Permissions & events**).
2. On the GitHub home page, `https://github.com`, select the profile picture in the upper-right corner, then **Organizations**, then **Settings** next to `russetleaf` (the screen's labels on 2026-12-24; GitHub's page, [registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), calls the item **Your organizations**). <!-- style: allow -->
3. In the left sidebar, select **Developer settings**, then **Registered GitHub Apps** (the screen's label on 2026-12-24; GitHub's page calls it **GitHub Apps**), then **New GitHub App**.
4. Fill in the form:
    - **GitHub App name:** `russetleaf-renovate`
    - The box with the **Write** and **Preview** tabs below the name (the screen on 2026-12-24; GitHub's page calls the field **Description**): `Self-hosted Renovate for the RussetLeaf repos`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-docs`
    - **Redirect URL** (the screen's label on 2026-12-24; GitHub's page calls it **Callback URL**: "Optionally, under "Callback URL", enter the full URL to redirect to after a user authorizes the installation", [registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app)): empty. **Expire user authorization tokens:** leave selected. **Request user authorization (OAuth) during installation** and **Enable Device Flow:** cleared. **Setup URL:** empty. The app acts only as itself, never for a user.
    - **Webhook:** clear **Active**. The workflow runs on a schedule, so the app receives no events.
    - **Permissions,** under **Repository permissions** (Renovate's [security and permissions](https://docs.renovatebot.com/security-and-permissions/) page lists why each is needed); leave every other permission, and all organization and account permissions, at **No access**. **Merge queues** ("Read and write" on Renovate's [GitHub platform page](https://docs.renovatebot.com/modules/platform/github/), which says it "is needed to enqueue pull requests when the repository uses a merge queue") stays at **No access**, since no repo uses a merge queue; it is added if one ever does.

        > [!IMPORTANT]
        > **Pending the operator:** Renovate's GitHub platform page lists two permissions wider than this table: **Checks** at **Read and write** (here **Read-only**) and the organization permission **Members** at **Read-only** (here **No access**). A credential's permissions are the operator's decision, so the table keeps the app's current permissions until the operator approves the widening ([improvement I1-180](../improvements.md)). Once approved, set the two here, and add `permission-checks: write` and `permission-members: read` to the workflow's `permission-*` inputs in `.github/workflows/renovate.yml`, which narrow each token to what they name, in the same pull request.

        | Permission | Access |
        |---|---|
        | Administration | Read-only (to read the branch rules) |
        | Checks | Read-only (to see whether a pull request's checks passed) |
        | Commit statuses | Read and write |
        | Contents | Read and write (branches and commits) |
        | Dependabot alerts | Read-only (GitHub's security alerts, for fix pull requests) |
        | Issues | Read and write (the Dependency Dashboard) |
        | Metadata | Read-only (set by GitHub) |
        | Pull requests | Read and write |
        | Workflows | Read and write (to update the actions pinned in `.github/workflows/`) |

    - **Where can this GitHub App be installed?:** **Only on this account**.
5. Select **Create GitHub App**. Nothing needs copying from the page that opens: Part 2 copies the app's Client ID from its settings page, where it is shown.

    Expected: the new app's settings page opens (GitHub's page does not describe it; check on the screen), and the list of step 1, opened again, shows `russetleaf-renovate`.

## Part 2: The private key, in Bitwarden (once)

The private key is the app's only credential: whoever holds it can act as the app. GitHub keeps only its public half, and the key does not expire, so it is renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)) and replaced at once if it may have leaked.

Run this part, and Part 4, in the terminal where the Bitwarden CLI was unlocked, since `BW_SESSION` lasts only in that terminal. A hand-off logs each block in a child shell of its own, so every other value (the key file, the Client ID) is found again inside each block that needs it.

1. On the app's settings (from the GitHub home page, `https://github.com`: profile picture in the upper-right corner → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to `russetleaf-renovate`; the screen's labels on 2026-12-24, which GitHub's page, [managing private keys](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), calls **Your organizations** and **GitHub Apps**), select **Credentials** in the left sidebar, then **Key pairs**, then **New key**. The browser downloads a `.pem` file, an RSA key generated by GitHub. <!-- style: allow -->
2. **Check the Bitwarden CLI** in the project's data folder (read-only):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account ([Bitwarden CLI sign-in](account-sign-in.md)). Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Expected: the prompt, then nothing; running the check block again prints `Bitwarden unlocked`.

3. **Check the file** against the fingerprint GitHub shows next to the new key under **Credentials → Key pairs**; the two must match:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-renovate.*.private-key.pem | head -n 1)"
    openssl rsa -in "${pem}" -pubout -outform DER | openssl sha256 -binary | openssl base64
    ```

    Expected: one line of base64 text, 44 characters ending in `=` (the SHA-256 hash, as GitHub's page, [managing private keys](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), gives the command for), identical to the fingerprint the page shows next to the new key; where the page puts a prefix such as `SHA256:` before it, compare the text after the prefix. A different value, or an error that no file matches: stop, since the file is not the key just generated; delete it with `shred -u` and generate a new key (step 1).

4. **Note the Client ID,** which identifies the app and is not a secret (the private key is). GitHub: "You can find your app's IDs on the settings page for your GitHub App." ([generating a JSON Web Token (JWT) for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app)); that it is on the **General** page, labeled **Client ID**, is an on-screen check. It is kept in memory in `/dev/shm` for step 5, since a logged block's variables do not reach the next one. First run this block, in a block of its own, not logged, since `read` waits at a prompt and the next pasted line would become its answer:

    ```bash
    read -r -p "russetleaf-renovate Client ID: " client_id
    ```

    **Expected:** the prompt `russetleaf-renovate Client ID:`, waiting. In the browser, on the app's settings page (step 1's path, then **Edit** next to `russetleaf-renovate`), copy the value shown under **Client ID** on the **General** page, paste it at the prompt and press Enter. **Expected:** the prompt returns, with no output. Then write the value to its file and show the saved value:

    ```bash
    printf '%s\n' "${client_id}" >/dev/shm/rl-renovate-client-id
    cat /dev/shm/rl-renovate-client-id
    ```

    **Expected:** one line, the Client ID, the same value the settings page shows under **Client ID**. A different or empty value: run both blocks again. Then clear the variable, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    unset client_id
    ```

    **Expected:** no output.

5. **Store the key in Bitwarden,** in a new **Note** item named `GitHub russetleaf-renovate - app private key`: the whole contents of the file in the note, and a custom text field named `Client ID` holding the Client ID. The block finds the file and reads the Client ID from step 4's file itself, and stops if either is empty:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    pem="$(ls -t ~/Downloads/russetleaf-renovate.*.private-key.pem | head -n 1)"
    client_id="$(cat /dev/shm/rl-renovate-client-id 2>/dev/null)"
    [ -n "${pem}" ] && [ -n "${client_id}" ] && bw get template item \
      | jq --rawfile notes "${pem}" --arg cid "${client_id}" \
        '.type = 2 | .secureNote = {type: 0} | .name = "GitHub russetleaf-renovate - app private key"
         | .notes = $notes | .fields = [{name: "Client ID", value: $cid, type: 0}] | .login = null' \
      | bw encode | bw create item >/dev/null && echo "Item created" || echo "Item not created"
    bw sync
    ```

    The key reaches `jq` from its file (`--rawfile`, which "reads in the named file and binds its content to the given global variable", [jq manual](https://jqlang.org/manual/)), never on a command line. Then **check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)), and that its note matches the file, before the file is deleted:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    pem="$(ls -t ~/Downloads/russetleaf-renovate.*.private-key.pem | head -n 1)"
    n='GitHub russetleaf-renovate - app private key'
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
    [ "$(bw list items --search "${n}" | jq -r --arg n "${n}" '.[] | select(.name == $n) | .notes')" = "$(cat "${pem}")" ] \
      && echo "Note matches the key file" || echo "Note differs from the key file"
    ```

    Expected: `Item created`, then `Syncing complete.`, then `1 item(s) named GitHub russetleaf-renovate - app private key`, `notes: set` and `fields: Client ID`, then `Note matches the key file`, which shows the saved key **works** as the file does (the first workflow run, in Part 5, step 1, uses it). Anything else: keep the file, and fix the item before step 6.

6. **Delete the downloaded file** once the item is saved, and step 4's note of the Client ID: `shred -u ~/Downloads/russetleaf-renovate.*.private-key.pem && rm -f /dev/shm/rl-renovate-client-id`. The vault, and the environment secret in Part 4, are the key's only copies.

## Part 3: Install the app on the four repos (once)

GitHub's page: [installing your own GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app). <!-- style: allow -->

1. **Check first** (read-only) whether the app is already installed, in the browser: from the GitHub home page, `https://github.com`, select the profile picture → **Organizations** → **Settings** next to `russetleaf`, and in the sidebar, under "Third-party Access", **GitHub Apps** ([reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)). **Expected:** the installed apps, without `russetleaf-renovate`, so go on with step 2. If `russetleaf-renovate` is listed, the app is installed; skip to step 5 to check its repositories.
2. From the GitHub home page, `https://github.com`, select the profile picture in the upper-right corner → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to `russetleaf-renovate` (the screen's labels, as in Part 1; GitHub's page calls them **Your organizations** and **GitHub Apps**). In the left sidebar, select **Install App**, then **Install** next to `russetleaf`. <!-- style: allow -->
3. Select **Only select repositories**, and under **Select repositories** choose `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`. A repo created later is added here (**Configure** next to the app in the organization's **Settings → GitHub Apps**), and to `renovate/self-hosted.json` and the workflow's `repositories` list.
4. Select **Install**. Expected: the installation's settings page in the organization (GitHub's page says only that the app can then access the selected repositories; check on the screen), listing the four repositories under **Only select repositories**.
5. **Check the installation,** in the browser: on step 1's page, click **Configure** next to `russetleaf-renovate`. **Expected:** under **Repository access**, **Only select repositories** selected, with exactly the four repositories of step 3. **All repositories**, or any other list: correct it on that page, click **Save**, and check again.

## Part 4: The workflow's secrets, in the `renovate` environment (once)

The secrets live in an environment named `renovate` in `russetleaf-docs`, which only `main` can use, as with the GitLab sync ([GitLab group setup guide, Part 5](gitlab-group.md#part-5-give-the-workflow-its-secrets-for-each-repo)): a workflow on any other branch, Renovate's own included, cannot read the key.

1. **Create the environment,** limited to `main`, in the browser ([managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)):

    1. Open `https://github.com/russetleaf/russetleaf-docs/settings/environments`, the repo's **Settings**, then **Environments** in the left sidebar. **Expected:** the **Environments** page. If it already lists `renovate`, click it and go on with sub-step 3.
    2. Click **New environment**, type the name `renovate`, and click **Configure environment**. **Expected:** the environment's page, with its protection rules.
    3. In the **Deployment branches** dropdown (the screen may label it **Deployment branches and tags**), select **Selected branches and tags**. Click **Add deployment branch or tag rule**; in the **Ref type** dropdown select **Branch**, type the name pattern `main`, and click **Add rule**. Add no reviewer. **Expected:** after a reload, the page lists one rule, the branch `main`, and no required reviewer.

2. **Add the two secrets** from the Bitwarden item, as a by-hand `gh` job in the workstation account `rl-operator` ([agent merge gate setup guide](agent-merge-gate.md), Part 5), out of agents' reach and signed in only for the job, since the operator keeps no `gh` sign-in for routine work. The values are piped from Bitwarden in the operator's own terminal into `gh` run as `rl-operator` with `sudo -iu rl-operator` ("If a command is specified, it is passed to the shell as a simple command using the -c option", [sudo(8)](https://www.sudo.ws/docs/man/sudo.man/)), so the key is never shown, copied or put on a command line. sudo(8) does not say in so many words that the command receives `sudo`'s standard input; the closest support is its description of `-C`: "By default, sudo will close all open file descriptors other than standard input, standard output, and standard error when executing a command." ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/)), so standard input is kept open for the command. [sudoers(5)](https://www.sudo.ws/docs/man/sudoers.man/) supports it too, under `log_input`: "If the standard input is not connected to the user's terminal, due to I/O redirection or because the command is part of a pipeline, that input is also logged." `sudo` passes it to the command in practice, and sub-steps 4 and 5 show that each value arrived:

    > [!IMPORTANT]
    > **Pending the operator:** piping the values through `sudo -iu rl-operator` is decision 25, and how the blocks run in the `rl-operator` terminal (sub-steps 1, 2 and 7) are logged and checked is decision 27, of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#pending-decisions-2026-12-31-the-by-hand-gh-jobs)'s pending decisions of 2026-12-31. This step is written with decision 25's recommended option, with `sudo -k` at the end, and with decision 27's, under which those blocks are not logged and the operator checks their output against each **Expected** on the screen and replies `next`, or writes out the line that differs. Until both are answered, this step is not handed over.

    1. **Open the `rl-operator` terminal:** open a new terminal window, and run this; `sudo` asks for a touch of a YubiKey, with the line `Please touch the device.`, then for the workstation login password, with the prompt `[sudo] password for <user>:` (the operator's own user name), the password from the Bitwarden item `rl-onprem-ws01 - login` ([workstation YubiKey setup guide](workstation-yubikey.md), Part 2):

        ```bash
        sudo -iu rl-operator
        ```

        **Expected:** the prompt changes to `rl-operator@` and the workstation's host name.

    2. **Check it, then sign `gh` in as the operator,** in the `rl-operator` terminal. First the check (read-only):

        ```bash
        whoami
        gh auth status 2>&1 | head -n 1
        ```

        **Expected:** `rl-operator`, and `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check: the manual does not give this text). If `gh` reports a sign-in instead, an earlier job was not signed out: carry out sub-step 7 first. Then the sign-in, in a block of its own, since it waits for Enter:

        ```bash
        gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
        ```

        `gh` prints a one-time code (eight characters with a hyphen in the middle) and asks to press Enter to open the browser. Press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, open `https://github.com/login/device`. If GitHub asks to sign in first, sign in as the operator's personal GitHub account: the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). Type the code from the terminal (type it rather than copy it, so the clipboard is not used), and authorize **GitHub CLI** (GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) names no buttons; check on the screen); if GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** `✓ Authentication complete.` and `✓ Logged in as` the operator's login (on screen; not in the manual). A terminal opened with `sudo -iu` has no unlocked login keyring, so `gh` may also print a warning that it stored the token in plain text ("If a credential store is not found or there is an issue using it gh will fallback to writing the token to a plain text file.", [`gh auth login`](https://cli.github.com/manual/gh_auth_login)): expected here, since the file is in `rl-operator`'s home folder, out of agents' reach, and sub-step 7 revokes the token. The scopes the web flow asks for by itself include `repo`, which setting a repository's environment secret needs. The manual does not document them (its line "The minimum required scopes for the token are: `repo`, `read:org`, and `gist`." is about a token passed with `--with-token`); `gh`'s source sets them: `minimumScopes := []string{"repo", "read:org", "gist"}` and `scopes := append(minimumScopes, additionalScopes...)` ([`internal/authflow/flow.go`](https://raw.githubusercontent.com/cli/cli/trunk/internal/authflow/flow.go)). Then check the sign-in, in the `rl-operator` terminal; the token is never shown:

        ```bash
        gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
        gh api user --jq '"login: \(.login), id: \(.id)"'
        ```

        **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)` (or `(keyring)`), with `repo` among the scopes (`gh auth status` prints the `Token scopes` line only for a token that starts `ghp_` or `gho_`; if it is absent, sub-step 4's list is the check that `repo` was granted); then `login:` and the operator's own login, and `id:` and the operator's numeric account ID, the same as the `operator_github_id` of `envs/github/actions.tf` that [Part 4, **Apply the variable**, step 1 of the agent merge gate setup guide](agent-merge-gate.md#apply-the-variable) reads. If another login or ID is shown, `gh` is signed in as the wrong account: sign out (sub-step 7) and stop.

    3. **Let the operator's own terminal run `sudo`:** in the terminal from Part 2 (not the `rl-operator` terminal), in a block of its own, not logged, since `sudo` asks for a touch of a YubiKey (`Please touch the device.`), then for the workstation login password (`[sudo] password for <user>:`, from the Bitwarden item `rl-onprem-ws01 - login`): "Update the user's cached credentials, authenticating the user if necessary." ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/), `-v`). The record is kept for this terminal only ("One time stamp record is used for each terminal", [sudoers(5)](https://www.sudo.ws/docs/man/sudoers.man/), `timestamp_type`), for up to 15 minutes on this workstation (the build's default, unless `/etc/sudoers` sets another). Until sub-step 6 ends it, anything run in this terminal can use `sudo` without a touch: run only this step's blocks in it:

        ```bash
        sudo -v
        ```

        **Expected:** `Please touch the device.`, then the prompt `[sudo] password for <user>:`, then nothing.

    4. **Set the secrets,** in the same terminal. First check that the Bitwarden CLI is still unlocked (read-only):

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
        ```

        **Expected:** `Bitwarden unlocked`. On `Bitwarden LOCKED`, unlock it as in Part 2, step 2, then run this check again. Then set the secrets; each value is checked before it is sent, since `bw` prints nothing when it is locked or in the wrong data folder, and `gh secret set` reads the value from standard input: "The value for the secret (reads from standard input if not specified)" ([`gh secret set`](https://cli.github.com/manual/gh_secret_set)):

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        item="GitHub russetleaf-renovate - app private key"
        cid="$(bw get item "${item}" | jq -r '.fields[] | select(.name == "Client ID") | .value')" && [ -n "${cid}" ] \
          && printf '%s' "${cid}" | sudo -n -iu rl-operator gh secret set RENOVATE_APP_CLIENT_ID --env renovate -R russetleaf/russetleaf-docs \
          && echo "RENOVATE_APP_CLIENT_ID set" || echo "RENOVATE_APP_CLIENT_ID not set"
        key="$(bw get notes "${item}")" && [ -n "${key}" ] \
          && printf '%s\n' "${key}" | sudo -n -iu rl-operator gh secret set RENOVATE_APP_PRIVATE_KEY --env renovate -R russetleaf/russetleaf-docs \
          && echo "RENOVATE_APP_PRIVATE_KEY set" || echo "RENOVATE_APP_PRIVATE_KEY not set"
        unset cid key
        sudo -n -iu rl-operator gh secret list --env renovate -R russetleaf/russetleaf-docs
        ```

        **Expected:** `RENOVATE_APP_CLIENT_ID set`, `RENOVATE_APP_PRIVATE_KEY set`, then the list with both names, `RENOVATE_APP_CLIENT_ID` and `RENOVATE_APP_PRIVATE_KEY`, each with the date it was updated. A `not set` line means the vault is locked or in the wrong data folder (Part 2, step 2's check), the item lacks that field, or `gh` in `rl-operator` is not signed in (sub-step 2). `sudo -n` never prompts, so no later line of the block is taken as an answer: "Avoid prompting the user for input of any kind." "If a password is required for the command to run, sudo will display an error message and exit." ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/), `-n`). An error from `sudo` that a password is required, beside `not set` lines, means the cached credentials of sub-step 3 have expired: carry out sub-step 3 again, then this block.

    5. **Check the environment's secrets in the browser:** reload the `renovate` environment's page of step 1. **Expected:** under **Environment secrets**, the two names (that the page lists names and never values is an on-screen check).

    6. **End the operator's terminal's `sudo` record,** in the terminal from Part 2: "When used without a command, invalidates the user's cached credentials for the current session." ([sudo(8)](https://www.sudo.ws/docs/man/sudo.man/), `-k`):

        ```bash
        sudo -k
        ```

        **Expected:** no output. A later `sudo` in this terminal asks for the touch and the password again.

    7. **Sign `gh` out and check that nothing is stored,** in the `rl-operator` terminal; this revokes the token on GitHub, and no token is shown. The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` ([`gh auth status`](https://cli.github.com/manual/gh_auth_status)), not from a call to the API. First the sign-out:

        ```bash
        gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
        ```

        **Expected:** `✓ Logged out of github.com account` and the operator's login (on screen; not in the manual), possibly after a line `✓ Revoked GitHub CLI OAuth token for <login> (github.com)`. `gh` revokes only a token that starts `gho_`: for any other token it removes the local copy, warns with one of the lines "GitHub App token was not revoked.", "Personal access token was not revoked." or "Authentication token was not revoked.", and still exits 0 ([`gh auth logout` source](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/auth/logout/logout.go)). Any line that ends "was not revoked." means the token is still live on GitHub: stop, and before going on, deal with it by the line shown, in the browser signed in on `https://github.com` as the operator's personal GitHub account:

        - **"Personal access token was not revoked."** (`gh` then prints `  Revoke it at https://github.com/settings/tokens`): delete the token, as GitHub's [page on managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) sets out: click the profile picture, then **Settings**; in the left sidebar, **Developer settings**; under **Personal access tokens**, **Tokens (classic)** (`https://github.com/settings/tokens`) or **Fine-grained tokens** (`https://github.com/settings/personal-access-tokens`), looking in both when unsure which kind the token was; to the right of the token used for this job, click **Delete**. The confirmation dialog is **Not documented**: its final button is the one that names deleting the token, not the one that cancels (check on the screen). **Expected:** the token is listed on neither page.
        - **"GitHub App token was not revoked."** (`gh` then prints "Revoke it through the app that issued it."): a user token, which starts `ghu_`, ends when the app's authorization is revoked, as GitHub's [page on reviewing and revoking authorization of GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-revoking-authorization-of-github-apps) sets out: click the profile picture, then **Settings**; in the "Integrations" section of the sidebar, **Applications** (`https://github.com/settings/applications`); the **Authorized GitHub Apps** tab; next to the app the sign-in went through, click **Revoke**. A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking the app's access, not the one that cancels (check on the screen). **Expected:** the app is no longer listed on the tab. An installation token, which starts `ghs_`, is not revoked from that page: if no app the sign-in went through is listed there, change nothing, stop and reply `check` in the session.
        - **"Authentication token was not revoked."**: change nothing, stop and reply `check` in the session.

        If the logout exits with an error, the token was not revoked ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)): check the network and run the block again, without `--no-revoke`. Then check that nothing is stored:

        ```bash
        gh auth status 2>&1 | head -n 1
        if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
        ```

        **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login`, and `hosts.yml: no token`. If a token is left, run the sign-out block again. Then type `exit`. **Expected:** the prompt returns to the operator's own account; close the window.

3. **Lock the Bitwarden CLI.** First lock it, in a logged block that sets the data folder itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    ```

    **Expected:** `Your vault is locked.` Then clear the session from the terminal itself, in a block of its own, not logged, since `unset` must act on the terminal:

    ```bash
    unset BW_SESSION
    ```

    **Expected:** no output.

## Part 5: The first run and the onboarding pull requests

1. **Run the workflow** instead of waiting for the schedule, then follow the run until it ends, in the browser ([manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow), [viewing workflow run history](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history)):

    1. **Start it:** open `https://github.com/russetleaf/russetleaf-docs/actions/workflows/renovate.yml`, the repo's **Actions** tab with the `renovate` workflow selected in the left sidebar. Above the list of runs, click **Run workflow**; in the **Branch** dropdown leave `main`; click **Run workflow**. **Expected:** within a few seconds, a new run at the top of the list, started by the operator's account with the event `workflow_dispatch` (where the new run appears is an on-screen check: GitHub's page does not say). Note the time it started, so it is not mistaken for an earlier run.
    2. **Follow it:** click the new run's name. **Expected:** the run's summary, at `https://github.com/russetleaf/russetleaf-docs/actions/runs/<number>`, ending with a green check and the status **Success** (the screen's wording is an on-screen check). A red cross instead: click the failed job, read the failed step's log, and bring it to the session.
2. Renovate opens a **Configure Renovate** pull request in each repo, from the branch `renovate/configure`, adding a `renovate.json` that already extends the shared preset (the onboarding configuration in `renovate/self-hosted.json`). Its description lists the updates Renovate would make. It changes nothing else until the pull request is merged.
3. **Merge each onboarding pull request in the browser.** The operator keeps no `gh` sign-in for routine work, and merges on `https://github.com` in the browser, behind the operator's security-key sign-in ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D). For each repo, in this order: `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress` ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)):

    1. **Open the pull request:** open the repo's list of open pull requests from Renovate, signed in on `https://github.com` as the operator's personal GitHub account: [`https://github.com/russetleaf/russetleaf-docs/pulls?q=is%3Apr+is%3Aopen+author%3Aapp%2Frussetleaf-renovate`](https://github.com/russetleaf/russetleaf-docs/pulls?q=is%3Apr+is%3Aopen+author%3Aapp%2Frussetleaf-renovate), with the repo's name in place of `russetleaf-docs` for the other repos (`author:app/<name>` finds pull requests opened by a GitHub App, [searching issues and pull requests](https://docs.github.com/en/search-github/searching-on-github/searching-issues-and-pull-requests)). If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). Click the pull request **Configure Renovate**. **Expected:** its page opens, at `https://github.com/russetleaf/<repo>/pull/<n>`, from the branch `renovate/configure`, opened by Renovate's App (the author may show as `russetleaf-renovate` with a **bot** label: an on-screen check).
    2. **Check the list:** read the description's list of the updates Renovate would make, and click the **Files changed** tab (the screen may label it **Files**). **Expected:** one file changed, `renovate.json`, which extends the shared preset; anything else: stop, and leave the pull request open.
    3. **Wait for the checks:** click the **Conversation** tab, scroll down to the bottom of the pull request and watch the list of checks. **Expected:** within about five minutes every check is listed, then each shows a green check. Once the [agent merge gate](agent-merge-gate.md) is set up, a `merge-gate` row (`merge-gate / merge-gate` outside `russetleaf-docs`) passes by itself unless the repo's `.github/merge-gate-paths.txt` lists `renovate.json`; if that row fails, carry out step 4, otherwise go on to step 5. If another check fails, nothing is merged: leave the pull request open and bring the failure to the session.
    4. **Approve it, only if `merge-gate` failed:** click the **Files changed** tab (the screen may label it **Files**: GitHub's ["About status checks"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/about-status-checks) names "the Files tab of the pull request"); click the green **Submit review** button; in the box that opens, leave the comment empty or type one (that the comment is optional for an approval is an on-screen check, since GitHub's page does not say so); select **Approve**; click **Submit review** in that box ([reviewing proposed changes in a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests/reviewing-proposed-changes-in-a-pull-request); the pull request page has no **Review changes** menu, which GitHub's page still names). **Expected:** within a few minutes, the failed `merge-gate` row turns green on its re-run and the pull request no longer shows as blocked; these two decide. A `merge-gate-rerun` row (`merge-gate-rerun / merge-gate-rerun` outside `russetleaf-docs`) also passes, which shows only that the re-run happened; the review workflow that adds it is on `main` in all five repos. If the pull request still shows as blocked, with a failed `merge-gate` row, nothing is merged: leave the pull request open and bring it to the session; the by-hand re-run in the [agent merge gate setup guide](agent-merge-gate.md#checks) is a last resort, used only when the session asks for it.
    5. **Merge it,** once every check is green: click the **Conversation** tab, scroll down to the bottom of the pull request; click the merge dropdown, select **Squash and merge**, click **Squash and merge**; type a commit message or accept the default message if prompted; then click **Confirm squash and merge**. No email address is chosen: GitHub's page says "For squash merges, the email selector is only shown if you are the pull request author", and Renovate's App authors this pull request. **Expected:** the pull request shows **Merged** (an on-screen check: GitHub's page does not describe the screen after the merge).

    The next run opens the update pull requests and the **Dependency Dashboard** issue.

## Part 6: Allow auto-merge (for each repo)

Renovate's auto-merge uses GitHub's own auto-merge, which merges a pull request as soon as its required checks pass. Turn it on in each repo, in the browser, for `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress` in turn ([managing auto-merge for pull requests in a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-auto-merge-for-pull-requests-in-your-repository)):

1. Open `https://github.com/russetleaf/<repo>/settings`, the repo's **Settings**, which opens on the **General** page. **Expected:** the **General** settings page.
2. Scroll down to the **Pull Requests** section and select **Allow auto-merge**. GitHub's page names no **Save** button for it; that the box is saved when it changes is an on-screen check, which the reload shows (if the page shows a **Save** button under the section, click it). **Expected:** after a reload of the page, **Allow auto-merge** is still selected.

## Checks

- [ ] The organization's **Settings → GitHub Apps** lists `russetleaf-renovate`, installed on exactly the four repos, with only the permissions in Part 1.
- [ ] `russetleaf-docs`'s **Settings → Environments** page, for the environment `renovate`, lists the two secrets under **Environment secrets**, and only the branch `main` under its deployment branches.
- [ ] No `.pem` file for the app is left in `~/Downloads`.
- [ ] The latest run of the `renovate` workflow succeeded, and each repo's `renovate.json` on `main` extends `github>russetleaf/russetleaf-docs//renovate/default`.
- [ ] Each repo has an open issue titled **Dependency Dashboard**, listing its pending updates.
- [ ] Renovate's pull requests show their commits as **Verified**, and their required checks run.
- [ ] Each repo's **Settings → General → Pull Requests** shows **Allow auto-merge** selected.

## If something goes wrong

- **The token step fails** ("A JSON web token could not be decoded" or "Not Found"): the private key or Client ID in the environment is wrong, or the app is not installed on the four repos. Check the key's fingerprint against the one GitHub shows (Part 2, step 3), set the secrets again (Part 4), and check the installation (Part 3).
- **The token step fails asking for a permission:** the workflow requests a permission the installation does not have. Give the app the permission in Part 1 (**Permissions & events**, then **Save changes**). An added permission takes effect only once it is approved: GitHub emails the request to the organization's email address, and the owner approves it from the link in that email. Then add the permission to the workflow's `permission-*` inputs.
- **Renovate's pull request cannot be merged, because its commits are not signed:** `platformCommit` must stay `enabled` in `renovate/self-hosted.json`, so Renovate commits through GitHub's API as the app, which GitHub signs.
- **No onboarding pull request appears:** check the run's log for the repo, that the repo is in both the installation and `renovate/self-hosted.json`, and that it has no Renovate configuration file already (`renovate.json`, `.github/renovate.json` or `.renovaterc`); with one, Renovate starts without onboarding.
- **The preset cannot be found:** the `extends` line must match the path in `russetleaf-docs` exactly (`renovate/default`, without `.json`), and the file must be on that repo's `main`.
- **An auto-merged update breaks something:** revert its merge commit through a pull request, and add a `packageRules` entry to the preset that stops auto-merge for that dependency, with the reason in its `description`.
- **The key may have leaked:** replace it at once, as in the [break-glass kit compromise runbook](../../runbooks/break-glass-kit-compromise.md#part-12-machine-credentials), Part 12.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitHub: ["Registering a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), checked 2026-12-29
- GitHub: ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) (the PEM file, the fingerprint check, no expiry, up to 25 keys), checked 2026-12-29
- GitHub: ["Installing your own GitHub App"](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app), checked 2026-12-29
- GitHub: ["Modifying a GitHub App registration"](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration) (**Permissions & events**, **Save changes**, the owners' approval by email), checked 2026-12-29
- Renovate: ["GitHub"](https://docs.renovatebot.com/modules/platform/github/) (the GitHub App's permissions, Checks and Members among them, and Merge queues only with a merge queue), checked 2026-12-29
- GitHub: ["actions/create-github-app-token"](https://github.com/actions/create-github-app-token) (`client-id`, `repositories`, `permission-*`; the token expires after an hour), checked 2026-11-30
- GitHub: ["renovatebot/github-action"](https://github.com/renovatebot/github-action) (a GitHub App token, `renovate-version`, `configurationFile`, `platformCommit` for signed commits), checked 2026-11-30
- Renovate: ["Security and permissions"](https://docs.renovatebot.com/security-and-permissions/) (the app's permissions), checked 2026-11-30
- Renovate: ["Self-hosted configuration"](https://docs.renovatebot.com/self-hosted-configuration/) (`repositories`, `onboardingConfig`, `allowedCommands`), checked 2026-11-30
- Renovate: ["Shareable config presets"](https://docs.renovatebot.com/config-presets/) (`github>owner/repo//path`), checked 2026-11-30
- Renovate: ["Configuration options"](https://docs.renovatebot.com/configuration-options/) (`schedule`, `osvVulnerabilityAlerts`, `minimumReleaseAge`, `automerge`, `platformCommit`, `customManagers`), checked 2026-11-30
- GitHub: ["Automatically merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/automatically-merging-a-pull-request), checked 2026-11-30
- GitHub: ["Searching issues and pull requests"](https://docs.github.com/en/search-github/searching-on-github/searching-issues-and-pull-requests) (`author:app/<name>`, `is:pr`, `is:open`), ["Reviewing proposed changes in a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests/reviewing-proposed-changes-in-a-pull-request) (**Submit review**, **Approve**) and ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) (**Squash and merge**, **Confirm squash and merge**), for Part 5, step 3, checked 2026-12-31
- The browser steps and the by-hand `gh` job in `rl-operator` (decision 11 of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), answered D), checked 2026-12-31: GitHub's ["Modifying a GitHub App registration"](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration) (Part 1, step 1), ["Generating a JSON Web Token (JWT) for a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app) (the app's IDs on its settings page; Part 2, step 4), ["Reviewing and modifying installed GitHub Apps"](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps) (**Third-party Access**, **GitHub Apps**, **Configure**, **Repository access**; Part 3), ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) and ["Using secrets in GitHub Actions"](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) (Part 4), ["Manually running a workflow"](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) and ["Viewing workflow run history"](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history) (Part 5, step 1), ["Managing auto-merge for pull requests in your repository"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-auto-merge-for-pull-requests-in-your-repository) (Part 6); the GitHub CLI's ["gh auth login"](https://cli.github.com/manual/gh_auth_login), ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) and ["gh secret set"](https://cli.github.com/manual/gh_secret_set); and the manual pages [sudo(8)](https://www.sudo.ws/docs/man/sudo.man/) (`-i` with a command, `-v`, `-k`) and [sudoers(5)](https://www.sudo.ws/docs/man/sudoers.man/) (`timestamp_type` `tty`) <!-- style: allow -->
