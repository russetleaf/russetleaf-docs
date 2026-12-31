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
- **No GitHub CLI sign-in:** the operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D), so this guide's GitHub checks are made in the browser, and the App's IDs are read from GitHub's API as the App itself, with a JSON Web Token signed by the downloaded key (Part 5).
- **`secret-tool`** (Ubuntu's `libsecret-tools`) and **`python3-cryptography`**, both installed by `scripts/workstation/setup-ubuntu.sh`. Part 1 checks for them.
- **`openssl`, `curl` and `jq`,** which Part 5 uses to sign the JSON Web Token and read the App's IDs from GitHub's API; `curl` and `jq` are installed by `scripts/workstation/setup-ubuntu.sh`, and `openssl` comes with Ubuntu. Part 1 checks for them.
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

1. **Check the account and the App,** in the browser, signed in on `https://github.com` as the operator's personal GitHub account. If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). GitHub's pages give the click paths, not the addresses; if an address below does not open the page, follow the click path:

    1. **The account owns the organization:** open `https://github.com/orgs/russetleaf/people`, the organization's **People** page (from `https://github.com`: profile picture → **Organizations** (GitHub's ownership page; its App pages say **Your organizations**: an on-screen check) → `russetleaf` → **People** under the organization name, as [maintaining ownership continuity for your organization](https://docs.github.com/en/organizations/managing-peoples-access-to-your-organization-with-roles/maintaining-ownership-continuity-for-your-organization) gives it). **Expected:** the operator's account listed with the role **Owner** (how the page shows the role is an on-screen check: GitHub's page does not describe it). Any other role: the account is not an owner of `russetleaf`; stop. <!-- style: allow -->
    2. **The App does not exist yet:** open `https://github.com/organizations/russetleaf/settings/apps`, the organization's **Settings** → **Developer settings** → **Registered GitHub Apps** (GitHub's page, [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration), calls the item **GitHub Apps**). **Expected:** the organization's own Apps, without `russetleaf-agent-push`.
    3. **The App is not installed:** open `https://github.com/organizations/russetleaf/settings/installations`, the organization's **Settings** → **GitHub Apps** under "Third-party Access" in the sidebar (the screen showed **Installed GitHub Apps** on 2026-12-30; [reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)). **Expected:** the installed Apps, without `russetleaf-agent-push`.

    If the App already exists, go on with the first part it still lacks instead of creating it again. A private App owned by another account is not listed, so GitHub may still refuse the name in Part 2; App names are unique across GitHub.

    Then **check the tools**, in a terminal (read-only):

    ```bash
    command -v secret-tool || echo "secret-tool: NOT installed"
    python3 -I -c 'import cryptography; print("cryptography", cryptography.__version__)'
    git -C ~/GitHub/russetleaf-docs ls-files --error-unmatch tools/agent_push_token.py
    for t in openssl curl jq; do command -v "$t" >/dev/null || echo "$t: NOT installed"; done
    ```

    **Expected:** a path ending in `secret-tool`; `cryptography` and a version; and `tools/agent_push_token.py`; and nothing from the last line (a line such as `jq: NOT installed` names a missing tool).

2. **Install the missing tools,** only if step 1 printed `secret-tool: NOT installed`, no `cryptography` version, or a `NOT installed` line for `openssl`, `curl` or `jq`. `sudo` asks for a YubiKey touch (the key blinks; no PIN), then the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`:

    ```bash
    sudo apt-get install -y libsecret-tools python3-cryptography openssl curl jq
    ```

    **Expected:** the packages install, or apt reports each as already the newest version; step 1's tool checks then pass. `scripts/workstation/setup-ubuntu.sh` installs the same packages on a new workstation, apart from `openssl`, which Ubuntu installs itself.

## Part 2: Create the app

GitHub's page: [registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app).

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations** (the screen showed **Organizations** on 2026-12-24), and click **Settings** to the right of `russetleaf`. <!-- style: allow -->
2. In the left sidebar, click **Developer settings**, then **Registered GitHub Apps** (the screen's label; GitHub's page calls it **GitHub Apps**), then **New GitHub App**. **Expected:** the **Register new GitHub App** form.
3. Fill in the form, from the top:
    - **GitHub App name:** `russetleaf-agent-push`
    - **Description** (on 2026-12-24 a box with **Write** and **Preview** tabs below the name, which GitHub's page does not describe; check on the screen): `Background coding agents' pushes to agent/ branches in the RussetLeaf repositories`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-docs`
    - **Callback URL** (the screen showed **Redirect URL** on 2026-12-24, a label GitHub's page does not use; check on the screen): empty. **Expire user authorization tokens:** leave selected, as GitHub "strongly recommends". **Request user authorization (OAuth) during installation** and **Enable Device Flow:** cleared. **Setup URL:** empty. **Redirect on update:** cleared. The App acts only as itself, never for a user.
    - **Webhook:** clear **Active**. The App receives no events, so the **Webhook URL**, **Webhook secret** and **SSL verification** fields do not apply.
    - **Permissions:** under **Repository permissions**, set **Contents** to **Read and write** (GitHub's page writes **Read & write**). **Metadata** turned to **Read-only** on its own for the OpenTofu Apps on 2026-12-24; GitHub's registration page does not say so, so check on the screen that it shows **Read-only**, and set it if not. Leave every other repository permission, and every **Organization permissions** and **Account permissions** entry, at **No access**.

        **The merge gate's permissions** (the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#decisions)'s decisions 3, 4 and 10, answered A, B and A by the operator on 2026-12-30; granted with the merge gate's build, not before): this App also serves agents' pull requests, with no second App. Under **Repository permissions**, also set **Pull requests** to **Read and write**, and **Actions**, **Checks**, **Commit statuses** and **Issues** to **Read-only**; under **Organization permissions**, set **Projects** to **Read-only**. Never set **Checks** or **Commit statuses** to **Read and write**, so the App cannot set the required check `merge-gate` itself. Part 4's **Expected** then reads `"permissions":{"actions":"read","checks":"read","contents":"write","issues":"read","metadata":"read","organization_projects":"read","pull_requests":"write","statuses":"read"}` (the keys may come in another order). The steps that add these permissions to an App already created are in the agent merge gate setup guide, drafted in [pull request #928](https://github.com/russetleaf/russetleaf-docs/pull/928). Push tokens keep **Contents** write alone, as Part 5's check expects; only the tokens of `rl-agent-gh` carry the other permissions, each limited to what its one call needs.
    - **Where can this GitHub App be installed?:** **Only on this account**.
4. Click **Create GitHub App**. **Expected:** the App's settings page, showing **App ID** and **Client ID** (the section's name, **General** or **Basic information**, is not in GitHub's page; check on the screen); nothing needs copying now: Part 5, step 1 copies the **Client ID** from this page, and reads the App ID from GitHub's API. If GitHub reports that the name is already in use, stop: the name is taken by another account, and a new name needs the naming standard and the spec changed first.
5. **Check the App exists** (read-only): open `https://github.com/organizations/russetleaf/settings/apps`, the organization's **Settings** → **Developer settings** → **Registered GitHub Apps**. **Expected:** `russetleaf-agent-push` listed, with **Edit** next to it. If it is not listed, the App was not created: repeat steps 1 to 4.

## Part 3: Generate the key

GitHub's page: [managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps).

1. On the App's settings (from `https://github.com`: profile picture → **Your organizations** → **Settings** to the right of `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to `russetleaf-agent-push`), in the left sidebar, click **Credentials**, then **Key pairs**. <!-- style: allow -->
2. Click **New key**. **Expected:** the browser downloads a private key in PEM format to `~/Downloads`, named `russetleaf-agent-push.<date>.private-key.pem`, as the OpenTofu Apps' keys were ([GitHub organization setup guide](github-organization.md#part-13-the-opentofu-apps-step-24)); GitHub's page names no file, so check the name on the screen (the browser's downloads list), since Part 5 finds the file by it. The page lists the new key with its SHA256 fingerprint, which Part 5 compares. The download is the only copy of the private key: "GitHub only stores the public portion of the key".

## Part 4: Install the app

GitHub's page: [installing your own GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app). <!-- style: allow -->

1. On the App's settings (as in Part 3, step 1), in the left sidebar, click **Install App**, then **Install** next to `russetleaf`.
2. Select **Only select repositories**, and under **Select repositories**, choose these five, in turn: `russetleaf-agent-state`, `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress`. These are the repositories of decision 2 and of the rulesets in [`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108); `russetleaf-onprem-jobs` is not one of them. The page lists the App's permissions: read and write access to code, and read access to metadata.
3. Click **Install**. **Expected:** the installation's settings page in the organization, listing the five repositories under **Only select repositories**.
4. **Check the installation,** in the browser ([reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)): open `https://github.com/organizations/russetleaf/settings/installations` (from `https://github.com`: profile picture → **Your organizations** → **Settings** next to `russetleaf` → **GitHub Apps** under "Third-party Access"), and click **Configure** next to `russetleaf-agent-push`. **Expected:** under **Permissions**, read and write access to code and read access to metadata, and nothing else (the wording of each line is an on-screen check: GitHub's page says only to review the permissions there); under **Repository access**, **Only select repositories**, with exactly the five repositories of step 2. Any other permission means Part 2's form was saved with it. Fix it before going on: on the App's settings (as in Part 3, step 1), in the left sidebar, click **Permissions & events**, set each extra permission back to **No access**, and click **Save changes** (GitHub's [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)). Where a change needs the installation's approval, the request comes by email: "GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions"; approve it from that email's link. GitHub's pages do not give that request's labels, so check them on the screen: the request lists the new permission and no other change; click the button that accepts it, accepting nothing else. Another list of repositories: on the **Configure** page, under **Repository access**, in the **Select repositories** dropdown, correct the list, and click **Save**. Then reload the **Configure** page. **Expected:** as above. Part 5, step 3 checks the same from GitHub's API: `tools/agent_push_token.py` refuses a token that grants more than **Contents** write and **Metadata** read. <!-- style: allow -->

## Part 5: Store the key in the keyring, and check it

`secret-tool store` reads the secret from standard input when it is not a terminal: "The password will be the contents of stdin until EOF" ([secret-tool(1)](https://manpages.ubuntu.com/manpages/noble/man1/secret-tool.1.html)), so the key goes in from the file with its line breaks, never through the screen or the clipboard. The keyring is the desktop session's login keyring, encrypted on disk and unlocked at sign-in.

1. **Store the key,** with the App ID and the installation ID as two more attributes, `app-id` and `installation-id`; `tools/agent_push_token.py` and `rl-agent-push` read the IDs from these attributes. The IDs are read from GitHub's API as the App itself, with a JSON Web Token signed in memory by the downloaded key: "You must use a JWT to access this endpoint." ([REST API endpoints for GitHub Apps](https://docs.github.com/en/rest/apps/apps), for `GET /app` and `GET /app/installations`), so no `gh` sign-in is needed. The token's issuer is the App's Client ID: `iss` is "The client ID or application ID of your GitHub App.", and "Use of the client ID is recommended." ([generating a JSON Web Token (JWT) for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app)). <!-- style: allow -->

    First note the Client ID, which identifies the App and is not a secret. GitHub: "You can find your app's IDs on the settings page for your GitHub App." (the same page); that it is on the **General** page, labeled **Client ID**, is an on-screen check. It is kept in memory in `/dev/shm` for the next block, since a logged block's variables do not reach the next one. Run this block alone, not logged, since it waits at a prompt: <!-- style: allow -->

    ```bash
    read -r -p "russetleaf-agent-push Client ID: " cid
    ```

    **Expected:** the prompt `russetleaf-agent-push Client ID:`, waiting. In the browser, open the App's settings (as in Part 3, step 1, which ends at **Edit** next to `russetleaf-agent-push`), copy the value shown under **Client ID** on the **General** page, paste it at the prompt and press Enter. **Expected:** the prompt returns, with no output. Then run this block, also not logged, since its `unset` is for the terminal:

    ```bash
    printf '%s\n' "${cid}" >/dev/shm/rl-russetleaf-agent-push-client-id
    unset cid
    ```

    **Expected:** no output. Then store the key. Reading the App's own record with its key also shows that the Client ID and the file belong together; the block stops if the file, the App or its installation is not found. If the login keyring is locked, GNOME asks for the password of the keyring, which is the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`; otherwise nothing prompts:

    ```bash
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    pem="$(ls -t ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null | head -n 1)"
    cid="$(cat /dev/shm/rl-russetleaf-agent-push-client-id 2>/dev/null)"
    aid="" iid=""
    if [ -n "${pem}" ] && [ -n "${cid}" ]; then
      now="$(date +%s)"
      hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
      sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign "${pem}" | b64url)"
      aid="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
        | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/app \
        | jq -r 'select(.slug == "russetleaf-agent-push") | .id')"
      iid="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
        | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/app/installations \
        | jq -r '.[]? | select(.account.login == "russetleaf") | .id')"
    fi
    [ -n "${pem}" ] && [[ "${aid}" =~ ^[0-9]+$ ]] && [[ "${iid}" =~ ^[0-9]+$ ]] \
      && secret-tool store --label='GitHub russetleaf-agent-push - app private key' \
        service russetleaf-agent-push kind private-key app-id "${aid}" installation-id "${iid}" < "${pem}" \
      && echo "stored from ${pem##*/}, app-id ${aid}, installation-id ${iid}" \
      || echo "NOT stored: key file $([ -n "${pem}" ] && echo found || echo MISSING), app $([ -n "${aid}" ] && echo read || echo NOT READ), installation $([ -n "${iid}" ] && echo found || echo NOT FOUND)"
    rm -f /dev/shm/rl-russetleaf-agent-push-client-id
    ```

    **Expected:** `stored from russetleaf-agent-push.<date>.private-key.pem, app-id <number>, installation-id <number>`; the App ID is the number the App's **General** page shows under **App ID** (an on-screen check). If it prints `NOT stored`: `key file MISSING` means Part 3's download is not in `~/Downloads`; `app NOT READ` means the Client ID is not this App's, or the file is not its newest key; `installation NOT FOUND` means Part 4 is not done; all three found means `secret-tool` failed (the keyring locked). Fix the cause, then run this step again from the `read` block.

2. **Check the item: found.** One item has the label and the attributes, and it holds an RSA key; only the labels, the attributes and the size are shown, never the key:

    ```bash
    secret-tool search --all service russetleaf-agent-push kind private-key 2>&1 \
      | grep -E '^(label|attribute\.(service|kind|app-id|installation-id)) = '
    printf 'bytes: '; secret-tool lookup service russetleaf-agent-push kind private-key | wc -c
    secret-tool lookup service russetleaf-agent-push kind private-key | head -n 1
    ```

    **Expected:** exactly five lines from the search, `label = GitHub russetleaf-agent-push - app private key`, `attribute.service = russetleaf-agent-push`, `attribute.kind = private-key`, `attribute.app-id = <the App ID>` and `attribute.installation-id = <the installation ID>`, the two numbers that step 1 printed (in any order; the format of `secret-tool search`'s output is not on its manual page, so these lines are checked on the screen; two of each means a second item was stored, so remove both with `secret-tool clear service russetleaf-agent-push kind private-key` and run step 1 again); `bytes:` followed by a number between about 1600 and 1800 for GitHub's 2048-bit key; and `-----BEGIN RSA PRIVATE KEY-----`, the header of the `PKCS#1 RSAPrivateKey` format that GitHub's page names.

3. **Check the item: works.** The stored key is the downloaded file byte for byte, its fingerprint is the one GitHub lists, and it mints a token for each of the five repositories, which the check revokes at once; no key or token is shown:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null | head -n 1)"
    cmp -s <(secret-tool lookup service russetleaf-agent-push kind private-key) "${pem}" && echo "keyring item: match" || echo "keyring item: DIFFER"
    printf 'fingerprint: SHA256:'; secret-tool lookup service russetleaf-agent-push kind private-key \
      | openssl rsa -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64
    for repo in russetleaf-agent-state russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      python3 -I ~/GitHub/russetleaf-docs/tools/agent_push_token.py check --repository "${repo}"
    done
    ```

    **Expected:** `keyring item: match`; a `fingerprint: SHA256:` line equal to the fingerprint the App's **Key pairs** page lists for the new key (GitHub's page gives this command for that comparison, there reading the `.pem` file); and, with the App ID and the installation ID read from the item's attributes as `rl-agent-push` reads them, for each of the five repositories, `Minted a token for <repository>, expiring <time>` followed by `Revoked it`. The module refuses, and revokes, any token that grants more than **Contents** write and **Metadata** read or another repository, and prints `agent_push_token:` with the reason; an error then means Part 2's permissions or Part 4's repositories differ from this guide. Keep the download until every check in this step has passed, the token minted for all five repositories included: until then the download is the only proof of which key GitHub holds, and a failed mint may need the key stored again.

## Part 6: Delete the download

Only once every check in Part 5 has passed, including the five tokens minted and revoked in step 3, the keyring holds the only copy of the key:

```bash
shred -u ~/Downloads/russetleaf-agent-push.*.private-key.pem
ls ~/Downloads/russetleaf-agent-push.*.private-key.pem 2>/dev/null || echo "no key file left in ~/Downloads"
```

**Expected:** `no key file left in ~/Downloads`. `shred` overwrites the file before removing it; on a solid-state disk the overwrite is not guaranteed to reach the same blocks, so the full-disk encryption of the workstation ([workstation install setup guide](workstation-install.md)) is what protects any copy left on the disk.

## Part 7: Record the app's IDs

The App ID and the installation ID are not secret: GitHub shows the App ID on the App's settings page and returns both from its API. On the workstation they are kept as the keyring item's attributes `app-id` and `installation-id` (Part 5), where `rl-agent-push` reads them. The rulesets in `russetleaf-infra` name the App by its App ID as a bypass actor, which CI reads from the repository's Actions variable `AGENT_PUSH_APP_ID` ([`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108)).

The variable is set in the browser, signed in as the operator's personal GitHub account, since the operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D). GitHub's page: [store information in variables](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables).

1. **Check first** (read-only). In a terminal, print the App ID that Part 5 stored, which GitHub's API returned to the App itself:

    ```bash
    secret-tool search --all service russetleaf-agent-push kind private-key 2>&1 | grep -E '^attribute\.app-id = '
    ```

    **Expected:** one line, `attribute.app-id = <number>`, the same number the App's **General** page shows under **App ID** (on the App's settings, as in Part 3, step 1; an on-screen check). Then, in the browser, open `https://github.com/russetleaf/russetleaf-infra`; under the repository name, click **Settings**; in the sidebar's "Security and quality" section (an on-screen check: other GitHub pages name the section differently), select **Secrets and variables**, then click **Actions**; click the **Variables** tab. **Expected:** the repository's variables, without `AGENT_PUSH_APP_ID` (if it is listed with the App ID, skip step 2). If it is listed with another value, click the edit (pencil) button at the end of its row (not documented by GitHub: an on-screen check); in the **Value** field, replace the number with the one step 1 printed; click the button under the form that saves it (its text is likely **Update variable**; not documented), and record the labels here. **Expected:** `AGENT_PUSH_APP_ID` listed with the number step 1 printed; then skip step 2.

2. **Set the variable,** on the same **Variables** tab: click **New repository variable**; in the **Name** field, type `AGENT_PUSH_APP_ID`; in the **Value** field, type the number step 1 printed after `attribute.app-id = `; click **Add variable**. **Expected:** `AGENT_PUSH_APP_ID` listed under the repository variables, with the same number step 1 printed (that the list shows the value is an on-screen check). CI's `plan-github` job on [`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108) can now plan; its review and apply follow that pull request's own change procedure.

## Part 8: Test push

After the rulesets of [`russetleaf-infra` pull request #108](https://github.com/russetleaf/russetleaf-infra/pull/108) are applied and `rl-agent-push` is installed by `scripts/workstation/setup-ubuntu.sh`. The test uses a signed empty commit on a throwaway branch in `russetleaf-docs`, made in a temporary worktree at `${XDG_RUNTIME_DIR}/rl-agent-test-app` (memory that is cleared at sign-out), so the shared clone `~/GitHub/russetleaf-docs`, which is kept detached at `origin/main` and may hold other work, is never switched.

1. **Check first** (read-only):

    ```bash
    command -v rl-agent-push || echo "rl-agent-push: NOT installed"
    [ -e "${XDG_RUNTIME_DIR}/rl-agent-test-app" ] && echo "worktree path: IN USE" || echo "worktree path: free"
    git -C ~/GitHub/russetleaf-docs rev-parse --verify --quiet refs/heads/agent/test-app || echo "local agent/test-app: does not exist"
    ```

    **Expected:** `~/.local/bin/rl-agent-push`; `worktree path: free`; and `local agent/test-app: does not exist`. Then, in the browser, signed in as the operator's personal GitHub account (the operator keeps no `gh` sign-in for routine work):

    1. **The rulesets:** open `https://github.com/russetleaf/russetleaf-docs/rules`, the repository's active rulesets (GitHub's [managing rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository) says the active rulesets are shown by adding `/rules` to the repository's address). **Expected:** among the rulesets listed, `agent-branches`, `agent-branch-rules`, `main`, `main-updates` and `tags` (how the page lists them is an on-screen check).
    2. **No test branch on GitHub:** open `https://github.com/russetleaf/russetleaf-docs`; from the file tree view on the left, select the branch dropdown menu, then click **View all branches**; click **All**, and type `agent/test-app` in the search field on the top right ([viewing branches in your repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-branches-in-your-repository/viewing-branches-in-your-repository); its search is "a simple, case-insensitive, sub-string search on the branch name"). **Expected:** no branch named `agent/test-app` (the screen's wording for an empty result is an on-screen check). <!-- style: allow -->

    Anything else is left from an earlier test: remove it as in step 4 first.

2. **Make the test commit and push it with the App.** Git signs the commit with the Git signing key through the desktop session's SSH agent; if the agent does not hold the key, it asks for the key's passphrase, from the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    git -C ~/GitHub/russetleaf-docs fetch origin main
    git -C ~/GitHub/russetleaf-docs worktree add -b agent/test-app "${XDG_RUNTIME_DIR}/rl-agent-test-app" origin/main
    git -C "${XDG_RUNTIME_DIR}/rl-agent-test-app" commit --allow-empty -S -m "Test push by the GitHub App russetleaf-agent-push"
    (cd "${XDG_RUNTIME_DIR}/rl-agent-test-app" && rl-agent-push agent/test-app)
    ```

    **Expected:** the commit is made; `rl-agent-push` reports the push of `agent/test-app` without asking for a YubiKey touch. Then, in the browser, open `https://github.com/russetleaf/russetleaf-docs/commits/agent/test-app`, the branch's commit history (from `https://github.com/russetleaf/russetleaf-docs`, choose `agent/test-app` in the branch dropdown, then click the commit count above the file list; the address and the click path are on-screen checks, not given by GitHub's pages). **Expected:** the top commit, "Test push by the GitHub App russetleaf-agent-push", marked **Verified** (GitHub "marks the commit or tag "Verified" or "Partially verified."", [about commit signature verification](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification); **Partially verified** or no mark is a failure). Then open the repository's activity view: open `https://github.com/russetleaf/russetleaf-docs` and, to the right of the list of files, click **Activity** ([using the activity view to see changes to a repository](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/using-the-activity-view-to-see-changes-to-a-repository)). **Expected:** the push to `agent/test-app` listed by `russetleaf-agent-push[bot]` (how the view names the bot is an on-screen check: GitHub's page does not say).

3. **Try a push to `main`, which must be refused:**

    ```bash
    (cd "${XDG_RUNTIME_DIR}/rl-agent-test-app" && rl-agent-push main)
    ```

    **Expected:** refused, with nothing pushed: `rl-agent-push` refuses any branch but `agent/<name>` outside `russetleaf-agent-state`, and if a push of `main` ever reached GitHub with the App's token, the `main` and `main-updates` rulesets would refuse it. A refusal by the rulesets themselves, for a token used outside the command, is tested by the spec's acceptance criteria.

4. **Clean up:** remove the temporary worktree and delete the test branch, locally and on GitHub (as the operator, over SSH, since the App cannot delete it through the rulesets' bypass):

    ```bash
    git -C ~/GitHub/russetleaf-docs worktree remove --force "${XDG_RUNTIME_DIR}/rl-agent-test-app"
    git -C ~/GitHub/russetleaf-docs branch -D agent/test-app
    git -C ~/GitHub/russetleaf-docs push origin --delete agent/test-app
    ```

    **Expected:** the worktree is removed, `Deleted branch agent/test-app`, and, after a YubiKey touch (no PIN) for the push over SSH, `- [deleted] agent/test-app`. The shared clone stays detached at `origin/main`, untouched.

## Checks

- [ ] The organization's installed GitHub Apps (`https://github.com/organizations/russetleaf/settings/installations` → **Configure** next to `russetleaf-agent-push`) show **Only select repositories**, the five repositories, and only read and write access to code and read access to metadata (Part 4).
- [ ] One keyring item has the label `GitHub russetleaf-agent-push - app private key` and the attributes `service` `russetleaf-agent-push`, `kind` `private-key`, `app-id` and `installation-id`; its fingerprint matches the App's only key on GitHub; and `tools/agent_push_token.py check` mints and revokes a token for each of the five repositories (Part 5).
- [ ] No `russetleaf-agent-push.*.private-key.pem` is left in `~/Downloads` (Part 6).
- [ ] `russetleaf-infra`'s **Settings** → **Secrets and variables** → **Actions** → **Variables** tab lists `AGENT_PUSH_APP_ID` with the App ID (Part 7).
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
- GitHub: ["Store information in variables"](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables) (Part 7: **New repository variable**, **Name**, **Value**, **Add variable**), checked 2026-12-31
- GitHub: ["Reviewing and modifying installed GitHub Apps"](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps) (Parts 1 and 4: **GitHub Apps** under "Third-party Access", **Configure**, **Permissions**, **Repository access**), ["Maintaining ownership continuity for your organization"](https://docs.github.com/en/organizations/managing-peoples-access-to-your-organization-with-roles/maintaining-ownership-continuity-for-your-organization) (Part 1: the **People** page), checked 2026-12-31 <!-- style: allow -->
- GitHub: ["Generating a JSON Web Token (JWT) for a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app) and ["REST API endpoints for GitHub Apps"](https://docs.github.com/en/rest/apps/apps) (Part 5, step 1: `GET /app` and `GET /app/installations`), checked 2026-12-31
- GitHub: ["Managing rulesets for a repository"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository), ["Viewing branches in your repository"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-branches-in-your-repository/viewing-branches-in-your-repository), ["About commit signature verification"](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification) and ["Using the activity view to see changes to a repository"](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/using-the-activity-view-to-see-changes-to-a-repository) (Part 8), checked 2026-12-31
- Ubuntu: [secret-tool(1)](https://manpages.ubuntu.com/manpages/noble/man1/secret-tool.1.html), `libsecret-tools` 0.21.4 on Ubuntu 24.04, checked 2026-12-29
- The JSON Web Token, the token's creation and its revocation follow the GitHub pages quoted in `tools/agent_push_token.py`'s header, checked 2026-12-29
