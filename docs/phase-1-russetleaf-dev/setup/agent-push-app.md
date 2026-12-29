# Setup guide: the agent push app

The step-by-step procedure for **`russetleaf-agent-push`**, the GitHub App whose installation tokens let background coding agents push `agent/` branches (and `main` in `russetleaf-agent-state`) while the operator is away, without the security keys that every other push needs ([agent push credential spec](../../specs/phase-1/agent-push-credential.md), option C). It covers creating the App in the `russetleaf` organization, generating its private key, installing it on five repositories, storing the key in the GNOME keyring and checking it, deleting the download, setting the App ID where the rulesets read it, and a test push. The design and its decisions are in the spec: decision 1 (a GitHub App), decision 2 (**Contents** and **Metadata** only, on five repositories), decision 3 (the `agent/` prefix and the rulesets that hold the App to it) and decision 4 (the key in the GNOME keyring, a token minted for each push).

The private key is the App's only credential: GitHub keeps only its public half, and "Private keys do not expire and instead need to be manually revoked" ([managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)). The key is renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)) and replaced at once if it may have leaked, by generating a new key and deleting the old one; it is never restored from a copy.

> [!IMPORTANT]
> This guide was written on 2026-12-29 from GitHub's documentation read that day, and checked by the verifier the same day. Labels that GitHub's pages do not document are marked as checks on the screen: confirm each one when following the guide, and fix the guide where the screen differs. Part 8 waits for the command `rl-agent-push` (the spec's decision 5, pending) and for the rulesets of [`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108) to be applied.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** which owns the `russetleaf` organization ([GitHub organization setup guide](github-organization.md)), signed in on `https://github.com` in the browser, with a YubiKey. GitHub may ask to confirm access (its **sudo mode**) before creating the App or a key; GitHub's App pages do not say whether it does, so this is checked on the screen: choose the security key, touch the YubiKey (no PIN); if GitHub asks for the account's password instead, it is in the Bitwarden item `GitHub personal - operator login`.
- **The GitHub CLI** signed in as the operator, with the `read:org` scope (or `admin:org`), to read the App's IDs and the organization's installations. Listing the installations needs an owner: "The authenticated user must be an organization owner to use this endpoint." GitHub's page also says that "OAuth app tokens and personal access tokens (classic) need the admin:read scope to use this endpoint" ([list app installations for an organization](https://docs.github.com/en/rest/orgs/orgs#list-app-installations-for-an-organization)); GitHub's list of scopes has no `admin:read`, and the `gh` token with `read:org` listed the installations on 2026-12-24 and 2026-12-29.
- **`secret-tool`** (Ubuntu's `libsecret-tools`) and **`python3-cryptography`**, both installed by `scripts/workstation/setup-ubuntu.sh`. Part 1 checks for them.
- **The shared clone of `russetleaf-docs`** at `~/GitHub/russetleaf-docs`, kept detached at an up-to-date `origin/main`, with `tools/agent_push_token.py`, which mints and revokes a token for the check in Part 5.
- **The workstation's desktop session unlocked,** so the GNOME login keyring is unlocked.

Names used in this guide, from the [naming standard](../../standards/naming.md):

| Thing | Name |
|---|---|
| The GitHub App | `russetleaf-agent-push` |
| The keyring item's label | `GitHub russetleaf-agent-push - app private key` |
| The keyring item's attributes | `service` `russetleaf-agent-push`, `kind` `private-key` (the attributes `tools/agent_push_token.py` looks the key up by), and `app-id` and `installation-id`, the two IDs, which are not secret |
| The temporary worktree for the test push | `${XDG_RUNTIME_DIR}/rl-agent-test-app` |
| The Actions variable in `russetleaf-infra` | `AGENT_PUSH_APP_ID` |
| The test branch | `agent/test-app` |

**No copy in Bitwarden.** The key is kept only in the keyring; no backup copy goes in Bitwarden ([spec](../../specs/phase-1/agent-push-credential.md), decision 8, answered A by the operator on 2026-12-29). A lost key, after a workstation rebuild for example, is replaced, never restored: generate a new key (Part 3), store and check it (Part 5), then delete the old key on GitHub ("If something goes wrong", below). A second copy would add a place the key can leak from without adding a way to recover.

## Part 1: Check first

Read-only: the signed-in account owns the organization, the App does not exist yet, and the tools are installed.

1. **Check the account, the App and the tools:**

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    me="$(gh api user --jq .login)"
    gh api "orgs/russetleaf/memberships/${me}" --jq '"russetleaf role: \(.role)"'
    slug="$(gh api apps/russetleaf-agent-push --jq .slug 2>/dev/null)"
    [ "${slug}" = russetleaf-agent-push ] && echo "russetleaf-agent-push: exists" || echo "russetleaf-agent-push: does not exist"
    gh api orgs/russetleaf/installations --jq '.installations[].app_slug'
    command -v secret-tool || echo "secret-tool: NOT installed"
    python3 -I -c 'import cryptography; print("cryptography", cryptography.__version__)'
    git -C ~/GitHub/russetleaf-docs ls-files --error-unmatch tools/agent_push_token.py
    ```

    **Expected:** signed in as the operator's account, with `read:org` or `admin:org` among the token's scopes (if neither, run `gh auth refresh -s read:org`, which opens the browser for GitHub's device sign-in); `russetleaf role: admin`, which is an organization owner; `russetleaf-agent-push: does not exist` (on a missing App, `gh api` writes GitHub's `{"message":"Not Found",…,"status":"404"}` body to standard output and `gh: Not Found (HTTP 404)` to standard error, tried on 2026-12-29, so the command compares the slug rather than trusting the exit status); the installed Apps, without `russetleaf-agent-push` (`gh: Not Found (HTTP 404)` or `HTTP 403` instead means the signed-in account is not an owner of `russetleaf` or the token lacks `read:org`: sign in as the owner, or run `gh auth refresh -s read:org`, then run the step again); a path ending in `secret-tool`; `cryptography` and a version; and `tools/agent_push_token.py`. If the App already exists, go on with the first part it still lacks instead of creating it again. A private App owned by another account is also not found, so GitHub may still refuse the name in Part 2; App names are unique across GitHub.

2. **Install the missing tools,** only if step 1 printed `secret-tool: NOT installed` or no `cryptography` version. `sudo` asks for a YubiKey touch (the key blinks; no PIN), then the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`:

    ```bash
    sudo apt-get install -y libsecret-tools python3-cryptography
    ```

    **Expected:** the packages install, or apt reports each as already the newest version; step 1's two tool checks then pass. `scripts/workstation/setup-ubuntu.sh` installs the same packages on a new workstation.

## Part 2: Create the app

GitHub's page: [registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app).

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations** (the screen showed **Organizations** on 2026-12-24), and click **Settings** to the right of `russetleaf`. <!-- style: allow -->
2. In the left sidebar, click **Developer settings**, then **GitHub Apps** (the screen showed **Registered GitHub Apps** on 2026-12-24), then **New GitHub App**. **Expected:** the **Register new GitHub App** form.
3. Fill in the form, from the top:
    - **GitHub App name:** `russetleaf-agent-push`
    - **Description** (on 2026-12-24 a box with **Write** and **Preview** tabs below the name, which GitHub's page does not describe; check on the screen): `Background coding agents' pushes to agent/ branches in the RussetLeaf repositories`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-docs`
    - **Callback URL** (the screen showed **Redirect URL** on 2026-12-24, a label GitHub's page does not use; check on the screen): empty. **Expire user authorization tokens:** leave selected, as GitHub "strongly recommends". **Request user authorization (OAuth) during installation** and **Enable Device Flow:** cleared. **Setup URL:** empty. **Redirect on update:** cleared. The App acts only as itself, never for a user.
    - **Webhook:** clear **Active**. The App receives no events, so the **Webhook URL**, **Webhook secret** and **SSL verification** fields do not apply.
    - **Permissions:** under **Repository permissions**, set **Contents** to **Read and write** (GitHub's page writes **Read & write**). **Metadata** turned to **Read-only** on its own for the OpenTofu Apps on 2026-12-24; GitHub's registration page does not say so, so check on the screen that it shows **Read-only**, and set it if not. Leave every other repository permission, and every **Organization permissions** and **Account permissions** entry, at **No access**.
    - **Where can this GitHub App be installed?:** **Only on this account**.
4. Click **Create GitHub App**. **Expected:** the App's settings page, showing **App ID** and **Client ID** (the section's name, **General** or **Basic information**, is not in GitHub's page; check on the screen); nothing needs copying, since Part 5 reads both from GitHub's API. If GitHub reports that the name is already in use, stop: the name is taken by another account, and a new name needs the naming standard and the spec changed first.
5. **Check the App exists** (read-only):

    ```bash
    gh api apps/russetleaf-agent-push --jq .slug
    ```

    **Expected:** `russetleaf-agent-push`. If it prints `{"message":"Not Found",…,"status":"404"}` and `gh: Not Found (HTTP 404)` (the output `gh api` gave for a missing App on 2026-12-29), the App was not created: repeat steps 1 to 4.

## Part 3: Generate the key

GitHub's page: [managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps).

1. On the App's settings (from `https://github.com`: profile picture → **Your organizations** → **Settings** to the right of `russetleaf` → **Developer settings** → **GitHub Apps** → **Edit** next to `russetleaf-agent-push`), in the left sidebar, click **Credentials**, then **Key pairs**. <!-- style: allow -->
2. Click **New key**. **Expected:** the browser downloads a private key in PEM format to `~/Downloads`, named `russetleaf-agent-push.<date>.private-key.pem`, as the OpenTofu Apps' keys were ([GitHub organization setup guide](github-organization.md#part-13-the-opentofu-apps-step-24)); GitHub's page names no file, so check the name on the screen (the browser's downloads list), since Part 5 finds the file by it. The page lists the new key with its SHA256 fingerprint, which Part 5 compares. The download is the only copy of the private key: "GitHub only stores the public portion of the key".

## Part 4: Install the app

GitHub's page: [installing your own GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app). <!-- style: allow -->

1. On the App's settings (as in Part 3, step 1), in the left sidebar, click **Install App**, then **Install** next to `russetleaf`.
2. Select **Only select repositories**, and under **Select repositories**, choose these five, in turn: `russetleaf-agent-state`, `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress`. These are the repositories of decision 2 and of the rulesets in [`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108); `russetleaf-onprem-jobs` is not one of them. The page lists the App's permissions: read and write access to code, and read access to metadata.
3. Click **Install**. **Expected:** the installation's settings page in the organization, listing the five repositories under **Only select repositories**.
4. **Check the installation:**

    ```bash
    gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-agent-push") | {repository_selection, permissions, events}'
    ```

    **Expected:** one line, `{"repository_selection":"selected","permissions":{"contents":"write","metadata":"read"},"events":[]}` (the keys may come in another order). Any other permission means Part 2's form was saved with it. Fix it before going on: on the App's settings (as in Part 3, step 1), in the left sidebar, click **Permissions & events**, set each extra permission back to **No access**, and click **Save changes** (GitHub's [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)). Where a change needs the installation's approval, the request comes by email: "GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions"; approve it from that email's link. Run this step's command again. **Expected:** the line above.

## Part 5: Store the key in the keyring, and check it

`secret-tool store` reads the secret from standard input when it is not a terminal: "The password will be the contents of stdin until EOF" ([secret-tool(1)](https://manpages.ubuntu.com/manpages/noble/man1/secret-tool.1.html)), so the key goes in from the file with its line breaks, never through the screen or the clipboard. The keyring is the desktop session's login keyring, encrypted on disk and unlocked at sign-in.

1. **Store the key,** with the App ID and the installation ID as two more attributes, `app-id` and `installation-id`, read from GitHub's API in the same block; `tools/agent_push_token.py` and `rl-agent-push` read the IDs from these attributes. If the login keyring is locked, GNOME asks for the password of the keyring, which is the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`; otherwise nothing prompts:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null | head -n 1)"
    aid="$(gh api apps/russetleaf-agent-push --jq .id 2>/dev/null)"
    iid="$(gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-agent-push") | .id' 2>/dev/null)"
    [ -n "${pem}" ] && [[ "${aid}" =~ ^[0-9]+$ ]] && [[ "${iid}" =~ ^[0-9]+$ ]] \
      && secret-tool store --label='GitHub russetleaf-agent-push - app private key' \
        service russetleaf-agent-push kind private-key app-id "${aid}" installation-id "${iid}" < "${pem}" \
      && echo "stored from ${pem##*/}, app-id ${aid}, installation-id ${iid}" \
      || echo "NOT stored: no key file in ~/Downloads, an ID not found, or secret-tool failed"
    ```

    **Expected:** `stored from russetleaf-agent-push.<date>.private-key.pem, app-id <number>, installation-id <number>`. If it prints `NOT stored`, check Part 3's download and Part 4's installation, then run the step again.

2. **Check the item: found.** One item has the label and the attributes, and it holds an RSA key; only the labels, the attributes and the size are shown, never the key:

    ```bash
    secret-tool search --all service russetleaf-agent-push kind private-key 2>&1 \
      | grep -E '^(label|attribute\.(service|kind|app-id|installation-id)) = '
    printf 'bytes: '; secret-tool lookup service russetleaf-agent-push kind private-key | wc -c
    secret-tool lookup service russetleaf-agent-push kind private-key | head -n 1
    ```

    **Expected:** exactly five lines from the search, `label = GitHub russetleaf-agent-push - app private key`, `attribute.service = russetleaf-agent-push`, `attribute.kind = private-key`, `attribute.app-id = <the App ID>` and `attribute.installation-id = <the installation ID>`, the two numbers that step 1 printed (in any order; the format of `secret-tool search`'s output is not on its manual page, so these lines are checked on the screen; two of each means a second item was stored, so remove both with `secret-tool clear service russetleaf-agent-push kind private-key` and run step 1 again); `bytes:` followed by a number between about 1600 and 1800 for GitHub's 2048-bit key; and `-----BEGIN RSA PRIVATE KEY-----`, the header of the `PKCS#1 RSAPrivateKey` format that GitHub's page names.

3. **Check the item: works.** The stored key is the downloaded file byte for byte, its fingerprint is the one GitHub lists, and it mints a read-only token (**Contents** and **Metadata** read) for each of the five repositories, which the check revokes at once; no key or token is shown:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null | head -n 1)"
    cmp -s <(secret-tool lookup service russetleaf-agent-push kind private-key) "${pem}" && echo "keyring item: match" || echo "keyring item: DIFFER"
    printf 'fingerprint: SHA256:'; secret-tool lookup service russetleaf-agent-push kind private-key \
      | openssl rsa -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      python3 -I ~/GitHub/russetleaf-docs/tools/agent_push_token.py check --repository "${repo}"
    done
    ```

    **Expected:** `keyring item: match`; a `fingerprint: SHA256:` line equal to the fingerprint the App's **Key pairs** page lists for the new key (GitHub's page gives this command for that comparison, there reading the `.pem` file); and, with the App ID and the installation ID read from the item's attributes as `rl-agent-push` reads them, for each of the five repositories, `Minted a token for <repository>, expiring <time>` followed by `Revoked it`. The check asks for **Contents** read and **Metadata** read only, since it needs no write access; the module refuses, and revokes, any token that grants more than that or another repository, and prints `agent_push_token:` with the reason; an error then means Part 2's permissions or Part 4's repositories differ from this guide. The **Contents** write that pushes need is checked in Part 8, step 2, by `rl-agent-push --check`, which mints the push's own token once the setup script has installed the command. Keep the download until every check in this step has passed, the token minted for all five repositories included: until then the download is the only proof of which key GitHub holds, and a failed mint may need the key stored again.

## Part 6: Delete the download

Only once every check in Part 5 has passed, including the five tokens minted and revoked in step 3, the keyring holds the only copy of the key:

```bash
shred -u ~/Downloads/russetleaf-agent-push.*.private-key.pem
ls ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null || echo "no key file left in ~/Downloads"
```

**Expected:** `no key file left in ~/Downloads`. `shred` overwrites the file before removing it; on a solid-state disk the overwrite is not guaranteed to reach the same blocks, so the full-disk encryption of the workstation ([workstation install setup guide](workstation-install.md)) is what protects any copy left on the disk.

## Part 7: Record the app's IDs

The App ID and the installation ID are not secret: GitHub shows the App ID on the App's settings page and returns both from its API. On the workstation they are kept as the keyring item's attributes `app-id` and `installation-id` (Part 5), where `rl-agent-push` reads them. The rulesets in `russetleaf-infra` name the App by its App ID as a bypass actor, which CI reads from the repository's Actions variable `AGENT_PUSH_APP_ID` ([`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108)).

1. **Check first** (read-only):

    ```bash
    gh variable get AGENT_PUSH_APP_ID -R russetleaf/russetleaf-infra 2>&1
    gh api apps/russetleaf-agent-push --jq '"App ID: \(.id)"'
    ```

    **Expected:** an error that the variable is not found (or, if it already exists, the App ID, in which case skip step 2), then `App ID:` and a number.

2. **Set the variable,** from GitHub's API so no number is typed by hand ([`gh variable set`](https://cli.github.com/manual/gh_variable_set): `--body`, "The value for the variable"):

    ```bash
    gh variable set AGENT_PUSH_APP_ID -R russetleaf/russetleaf-infra --body "$(gh api apps/russetleaf-agent-push --jq .id)"
    [ "$(gh variable get AGENT_PUSH_APP_ID -R russetleaf/russetleaf-infra)" = "$(gh api apps/russetleaf-agent-push --jq .id)" ] \
      && echo "AGENT_PUSH_APP_ID: matches the App ID" || echo "AGENT_PUSH_APP_ID: DIFFERS"
    ```

    **Expected:** `✓ Created variable AGENT_PUSH_APP_ID for russetleaf/russetleaf-infra` (only in a terminal: `gh` prints the confirmation only when its output is a terminal, so a logged or piped run shows none), then `AGENT_PUSH_APP_ID: matches the App ID`. CI's `plan-github` job on [`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108) can now plan; its review and apply follow that pull request's own change procedure.

## Part 8: Test push

After the rulesets of [`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108) are applied and `rl-agent-push` is installed by `scripts/workstation/setup-ubuntu.sh`. The test uses a signed empty commit on a throwaway branch in `russetleaf-docs`, made in a temporary worktree at `${XDG_RUNTIME_DIR}/rl-agent-test-app` (memory that is cleared at sign-out), so the shared clone `~/GitHub/russetleaf-docs`, which is kept detached at `origin/main` and may hold other work, is never switched.

1. **Check first** (read-only):

    ```bash
    command -v rl-agent-push || echo "rl-agent-push: NOT installed"
    gh api repos/russetleaf/russetleaf-docs/rulesets --jq '.[].name'
    [ -e "${XDG_RUNTIME_DIR}/rl-agent-test-app" ] && echo "worktree path: IN USE" || echo "worktree path: free"
    git -C ~/GitHub/russetleaf-docs rev-parse --verify --quiet refs/heads/agent/test-app || echo "local agent/test-app: does not exist"
    name="$(gh api repos/russetleaf/russetleaf-docs/branches/agent/test-app --jq .name 2>/dev/null)"
    [ "${name}" = agent/test-app ] && echo "GitHub agent/test-app: exists" || echo "GitHub agent/test-app: does not exist"
    ```

    **Expected:** `~/.local/bin/rl-agent-push`; the ruleset names, among them `agent-branches`, `agent-branch-rules`, `main`, `main-updates` and `tags`; `worktree path: free`; `local agent/test-app: does not exist`; and `GitHub agent/test-app: does not exist`. Anything else is left from an earlier test: remove it as in step 5 first.

2. **Check Contents write for each repository.** `rl-agent-push --check` mints a token with the push's own permission, **Contents** write, for the repository whose SSH address is the clone's `origin`, and revokes it at once, pushing nothing; it reads only `remote.origin.url`, so each repository is checked from an empty temporary repository in `${XDG_RUNTIME_DIR}` whose `origin` is that repository's address, removed after its check. Nothing prompts:

    ```bash
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      dir="$(mktemp -d "${XDG_RUNTIME_DIR}/rl-agent-check.XXXXXX")"
      git -C "${dir}" init -q && git -C "${dir}" remote add origin "git@github.com:russetleaf/${repo}.git" \
        && (cd "${dir}" && rl-agent-push --check)
      echo "${repo}: exit $?"
      rm -rf "${dir}"
    done
    ```

    **Expected:** for each of the five repositories, `rl-agent-push: minted a token for <repository>, expiring <time>`, `rl-agent-push: revoked it` and `<repository>: exit 0`. The module asks GitHub for **Contents** write on that one repository, and refuses, and revokes, a token whose permissions are not exactly **Contents** write and **Metadata** read or that names another repository, so a minted token proves the push's permission. A line starting `rl-agent-push:` with GitHub's refusal and `exit 1` means Part 2's permissions or Part 4's repositories differ from this guide: check them as in Part 4, step 4, and run this step again. `exit 3` means a token was minted but not revoked: it stays valid until it expires, at most an hour, unless the App is suspended as in the [agent push credential revocation runbook](../../runbooks/revoke-agent-push-credential.md).

3. **Make the test commit and push it with the App.** Git signs the commit with the Git signing key through the desktop session's SSH agent; if the agent does not hold the key, it asks for the key's passphrase, from the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    git -C ~/GitHub/russetleaf-docs fetch origin main
    git -C ~/GitHub/russetleaf-docs worktree add -b agent/test-app "${XDG_RUNTIME_DIR}/rl-agent-test-app" origin/main
    git -C "${XDG_RUNTIME_DIR}/rl-agent-test-app" commit --allow-empty -S -m "Test push by the GitHub App russetleaf-agent-push"
    (cd "${XDG_RUNTIME_DIR}/rl-agent-test-app" && rl-agent-push agent/test-app)
    ```

    **Expected:** the commit is made; `rl-agent-push` reports the push of `agent/test-app` without asking for a YubiKey touch. Then `gh api repos/russetleaf/russetleaf-docs/branches/agent/test-app --jq .commit.commit.verification.verified` prints `true`, and the repository's activity view (`https://github.com/russetleaf/russetleaf-docs/activity`) shows the push by `russetleaf-agent-push[bot]`.

4. **Try a push to `main`, which must be refused:**

    ```bash
    (cd "${XDG_RUNTIME_DIR}/rl-agent-test-app" && rl-agent-push main)
    ```

    **Expected:** refused, with nothing pushed: `rl-agent-push` refuses any branch but `agent/<name>` outside `russetleaf-agent-state`, and if a push of `main` ever reached GitHub with the App's token, the `main` and `main-updates` rulesets would refuse it. A refusal by the rulesets themselves, for a token used outside the command, is tested by the spec's acceptance criteria.

5. **Clean up:** remove the temporary worktree and delete the test branch, locally and on GitHub (as the operator, over SSH, since the App cannot delete it through the rulesets' bypass):

    ```bash
    git -C ~/GitHub/russetleaf-docs worktree remove --force "${XDG_RUNTIME_DIR}/rl-agent-test-app"
    git -C ~/GitHub/russetleaf-docs branch -D agent/test-app
    git -C ~/GitHub/russetleaf-docs push origin --delete agent/test-app
    ```

    **Expected:** the worktree is removed, `Deleted branch agent/test-app`, and, after a YubiKey touch (no PIN) for the push over SSH, `- [deleted] agent/test-app`. The shared clone stays detached at `origin/main`, untouched.

## Checks

- [ ] `gh api orgs/russetleaf/installations` lists `russetleaf-agent-push` with `repository_selection` `selected` and only `contents: write` and `metadata: read` (Part 4).
- [ ] One keyring item has the label `GitHub russetleaf-agent-push - app private key` and the attributes `service` `russetleaf-agent-push`, `kind` `private-key`, `app-id` and `installation-id`; its fingerprint matches the App's only key on GitHub; and `tools/agent_push_token.py check` mints and revokes a token for each of the five repositories (Part 5).
- [ ] No `russetleaf-agent-push.*.private-key.pem` is left in `~/Downloads` (Part 6).
- [ ] `gh variable get AGENT_PUSH_APP_ID -R russetleaf/russetleaf-infra` prints the App ID (Part 7).
- [ ] `rl-agent-push --check` mints and revokes a **Contents** write token for each of the five repositories (Part 8).
- [ ] `rl-agent-push agent/test-app` pushes a commit that shows **Verified**, and `rl-agent-push main` is refused (Part 8).

## If something goes wrong

- **The key is lost or may have leaked** (the workstation rebuilt or its keyring lost, the download copied elsewhere, the key shown on a screen or in a log): there is no copy to restore, so the key is replaced. On the App's **Credentials** → **Key pairs** page, click **New key**, store the new key as in Part 5 (remove the old item first with `secret-tool clear service russetleaf-agent-push kind private-key`), then, next to the old key, click **Delete** and confirm with **Delete**. GitHub requires a new key before the old one can be deleted: "If your GitHub App has only one key, you will need to generate a new key before deleting the old key."
- **`secret-tool` prints nothing, or Part 5 reports `no keyring item`:** the login keyring is locked or the item was stored under other attributes. Unlock the session, then run Part 5's step 2; `secret-tool search --all service russetleaf-agent-push` (filtered as in that step) lists what was stored.
- **A token check fails with `401`:** the `app-id` attribute or the key does not belong to this App, or the workstation's clock is wrong (the JSON Web Token is valid for minutes only); `timedatectl` shows whether the clock is synchronized.
- **A token check fails with `404` or `422`:** the `installation-id` attribute is wrong (store the item again as in Part 5, step 1, after `secret-tool clear service russetleaf-agent-push kind private-key`) or the repository is not in the installation; add it on the installation's settings page (Part 4).

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitHub: ["Registering a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) and ["Installing your own GitHub App"](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app), checked 2026-12-29
- GitHub: ["Modifying a GitHub App registration"](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration) (**Permissions & events**, **Save changes**, the approval email), checked 2026-12-29
- GitHub CLI: ["gh variable set"](https://cli.github.com/manual/gh_variable_set), checked 2026-12-29
- Ubuntu: [secret-tool(1)](https://manpages.ubuntu.com/manpages/noble/man1/secret-tool.1.html), `libsecret-tools` 0.21.4 on Ubuntu 24.04, checked 2026-12-29
- The JSON Web Token, the token's creation and its revocation follow the GitHub pages quoted in `tools/agent_push_token.py`'s header, checked 2026-12-29
