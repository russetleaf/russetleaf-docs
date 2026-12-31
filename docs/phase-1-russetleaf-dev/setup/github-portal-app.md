# Setup guide: the portal app

The step-by-step procedure for **`russetleaf-portal`**, the GitHub App that Backstage, the developer portal at `portal.russetleaf.dev`, uses to read the catalog and TechDocs sources from the RussetLeaf repositories and to publish what its software template creates (Phase 1 [step 8.3](../plan.md#step-83-developer-portal-and-golden-path-backstage)). It covers creating the App in the `russetleaf` organization, generating its private key and client secret, installing it on the organization, saving both in Bitwarden and checking them, deleting the download, and putting the credentials in Secrets Manager, where the cluster reads them. The design and its decisions are in the [step 8.3 spec](../../specs/phase-1/8.3-developer-portal.md): decision 5 sets the App's credentials and permissions (agreeing with decision 2, which sets where repositories are created), and the spec's approach the rest.

The private key is the App's main credential: GitHub keeps only its public half, and "Private keys do not expire and instead need to be manually revoked" ([managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)). The key is renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)) and replaced at once if it may have leaked, by generating a new key and deleting the old one.

> [!IMPORTANT]
> This guide was written on 2026-12-29 from GitHub's and Backstage's documentation read that day, and has not yet been checked by the verifier, which checks it before it is handed over. Everything that the step 8.3 spec's **decision 5** (the App's credentials and permissions) governs is marked **PENDING decision 5**: every permission (Part 2), the client secret (Part 3, step 3; Part 5, steps 5 to 7; Part 7), and the matching lines of the installation and token checks (Parts 4 and 5) and of the checks at the end. The guide is not handed over until the operator answers decision 5 and the marks are replaced by the answer. Labels that GitHub's pages do not document are marked as checks on the screen: confirm each one when following the guide, and fix the guide where the screen differs.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The step 8.3 spec's decisions 2 and 5 answered,** since decision 5 sets the App's permissions (Part 2) and whether it has a client secret (Parts 3, 5 and 7), and decision 2 must agree with it.
- **The operator's personal GitHub account,** which owns the `russetleaf` organization ([GitHub organization setup guide](github-organization.md)), signed in on `https://github.com` in the browser, with a YubiKey. GitHub may ask to confirm access (its **sudo mode**) before creating the App, a key or a client secret; GitHub's App pages do not say whether it does, so this is checked on the screen: choose the security key and touch the YubiKey (no PIN); if GitHub asks for the account's password instead, it is in the Bitwarden item `GitHub personal - operator login`.
- **No GitHub CLI sign-in:** the operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D), so this guide's GitHub checks are made in the browser, and the App's IDs are read from GitHub's API as the App itself, with a JSON Web Token signed by the downloaded key (Part 5).
- **The Bitwarden CLI** in the project's data folder ([workstation Bitwarden setup guide](workstation-bitwarden.md#part-2-the-cli)).
- **`openssl`, `curl` and `jq`,** which Part 5 uses to sign the JSON Web Token, call GitHub's API and build the Bitwarden items; `curl` and `jq` are installed by `scripts/workstation/setup-ubuntu.sh`, and `openssl` comes with Ubuntu. Part 1 checks for them.
- **The secret `rl/onprem/backstage/github-app`** in the russetleaf-onprem account, created empty by `russetleaf-infra` in step 8.3's build (the spec's task for the Secrets Manager entries), for Part 7 only; Parts 1 to 6 do not need it.

Names used in this guide, from the [naming standard](../../standards/naming.md) ("GitHub Apps: `russetleaf-<purpose>`", and the Bitwarden rule `<subject> - <purpose>` with the GitHub App's name as the account):

| Thing | Name |
|---|---|
| The Bitwarden item for the client secret | `GitHub russetleaf-portal - client secret` |
| The Bitwarden item for the private key | `GitHub russetleaf-portal - app private key` |
| The GitHub App | `russetleaf-portal` |
| The Secrets Manager secret | `rl/onprem/backstage/github-app` (the rule `rl/<site>/<namespace>/<name>`) |

**Why a client secret too (PENDING decision 5).** Backstage's configuration for a GitHub App marks the client secret as required beside the key: `clientId` "The client ID to use" and `clientSecret` "The client secret to use" are both without the optional mark, as `appId` and `privateKey` are, while `webhookSecret` is optional ([Backstage's integration configuration, `config.d.ts`](https://github.com/backstage/backstage/blob/master/packages/integration/config.d.ts)). A client secret is a new credential, so whether it is created is the operator's choice, in the step 8.3 spec's decision 5; every option there keeps it, since the schema requires it, and the spec's **For the build** section lists it for the verifier to confirm. No webhook secret is made: the App receives no events, and Backstage's page says: "There's also currently no part of Backstage that makes use of the webhook" ([GitHub Apps, Backstage](https://backstage.io/docs/integrations/github/github-apps)).

## Part 1: Check first

Read-only: the signed-in account owns the organization, the App does not exist yet, and the tools are installed.

1. **Check the account and the App,** in the browser, signed in on `https://github.com` as the operator's personal GitHub account. If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). GitHub's pages give the click paths, not the addresses; if an address below does not open the page, follow the click path:

    1. **The account owns the organization:** open `https://github.com/orgs/russetleaf/people`, the organization's **People** page (from `https://github.com`: profile picture → **Organizations** (GitHub's ownership page; its App pages say **Your organizations**: an on-screen check) → `russetleaf` → **People** under the organization name, as [maintaining ownership continuity for your organization](https://docs.github.com/en/organizations/managing-peoples-access-to-your-organization-with-roles/maintaining-ownership-continuity-for-your-organization) gives it). **Expected:** the operator's account listed with the role **Owner** (how the page shows the role is an on-screen check: GitHub's page does not describe it). Any other role: the account is not an owner of `russetleaf`; stop. <!-- style: allow -->
    2. **The App does not exist yet:** open `https://github.com/organizations/russetleaf/settings/apps`, the organization's **Settings** → **Developer settings** → **Registered GitHub Apps** (GitHub's page, [modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration), calls the item **GitHub Apps**). **Expected:** the organization's own Apps, without `russetleaf-portal`.
    3. **The App is not installed:** open `https://github.com/organizations/russetleaf/settings/installations`, the organization's **Settings** → **GitHub Apps** under "Third-party Access" in the sidebar (the screen showed **Installed GitHub Apps** on 2026-12-30; [reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)). **Expected:** the installed Apps, without `russetleaf-portal`.

    If the App already exists, go on with the first part it still lacks instead of creating it again. App names are unique across GitHub, so GitHub may still refuse the name in Part 2 if another account holds it.

    Then **check the tools**, in a terminal (read-only):

    ```bash
    for t in openssl curl jq; do command -v "$t" >/dev/null || echo "$t: NOT installed"; done
    ```

    **Expected:** no output. A line such as `jq: NOT installed` names a missing tool; install it with `sudo apt-get install -y <tool>` (`sudo` asks for a YubiKey touch, no PIN, then the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`), then run this check again.

## Part 2: Create the app

GitHub's page: [registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app).

1. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Your organizations**, and click **Settings** to the right of `russetleaf`. <!-- style: allow -->
2. In the left sidebar, click **Developer settings**, then **Registered GitHub Apps** (the screen's label; GitHub's page calls it **GitHub Apps**), then **New GitHub App**. **Expected:** the **Register new GitHub App** form (the form's title is not in GitHub's page; check on the screen).
3. Fill in the form, from the top:
    - **GitHub App name:** `russetleaf-portal`
    - **Description:** `Backstage's access to the RussetLeaf repositories (catalog, TechDocs and software templates)`
    - **Homepage URL:** `https://portal.russetleaf.dev`
    - **Callback URL** (the screen showed **Redirect URL** on 2026-12-24; check on the screen): empty. People do not sign in to Backstage through GitHub (the spec's decision 1 signs them in through Dex or Cloudflare Access), so the App needs no callback. **Expire user authorization tokens:** leave selected: "GitHub strongly recommends that you leave this option selected" ([registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app)). **Request user authorization (OAuth) during installation** and **Enable Device Flow:** cleared. **Setup URL:** empty. **Redirect on update:** cleared.
    - **Webhook** (**PENDING decision 5**, the App's scope; every option of the spec's decision 5 builds it this way): clear **Active**, and make no webhook secret. Backstage: "There's also currently no part of Backstage that makes use of the webhook" ([GitHub Apps, Backstage](https://backstage.io/docs/integrations/github/github-apps)). The App receives no events, so the **Webhook URL**, **Webhook secret** and **SSL verification** fields do not apply.
    - **Permissions:** set each permission in the table below, and leave every other repository, organization and account permission at **No access**. GitHub's page writes the write level as **Read & write**; the screen showed **Read and write** on 2026-12-24. Each permission is from Backstage's list ([GitHub Apps, Backstage](https://backstage.io/docs/integrations/github/github-apps)), with its access under each option of the spec's decision 5 and the part of step 8.3 that uses it. **Every row is PENDING decision 5:** set the access of the option the operator chose, and replace this table with that option's column once it is answered:

        | Permission | Access (**PENDING decision 5**) | Used by (step 8.3) |
        |---|---|---|
        | Repository permissions → **Administration** | **PENDING decision 5:** **Read and write** under A; **No access** under B, C and D | Option A only: the template's `publish:github` creates the new repository |
        | Repository permissions → **Commit statuses** | **PENDING decision 5:** Read-only under every option | The catalog: Backstage's list for reading software components |
        | Repository permissions → **Contents** | **PENDING decision 5:** **Read and write** under A, B and D; Read-only under C | The catalog and TechDocs read `catalog-info.yaml` and `docs/` from the repositories; the template pushes the skeleton and the branches of its pull requests |
        | Repository permissions → **Issues** | **PENDING decision 5:** **Read and write** under A, B and D; **No access** under C | The template: Backstage's list for publishing software templates |
        | Repository permissions → **Metadata** | **PENDING decision 5:** Read-only under every option (GitHub sets it on its own when another repository permission is chosen; check that it shows **Read-only**) | Every call: GitHub requires it |
        | Repository permissions → **Pull requests** | **PENDING decision 5:** **Read and write** under A, B and D; **No access** under C | The template opens its pull requests to `russetleaf-infra` and `russetleaf-gitops` (and, under B and D, into the new repository) |
        | Repository permissions → **Workflows** | **PENDING decision 5:** **Read and write** under A and D; **No access** under B and C | The template's skeleton holds the CI and supply-chain workflows in `.github/workflows/` (under B, OpenTofu writes them instead) |
        | Organization permissions → **Members** | **PENDING decision 5:** Read-only under every option | The catalog: Backstage's list for reading organization data |

        **Variables**, **Secrets** and **Environments** stay at **No access** under every option: Backstage needs them only "if templates include" them, and the spec's template includes none.

    - **Where can this GitHub App be installed?** (**PENDING decision 5**, the App's scope; every option of the spec's decision 5 builds it this way): **Only on this account**. Backstage: "The created GitHub App is private by default, this is most likely what you want for github.com" ([GitHub Apps, Backstage](https://backstage.io/docs/integrations/github/github-apps)).

4. Click **Create GitHub App**. **Expected:** the App's settings page, showing **App ID** and **Client ID** (the section's name is not in GitHub's page; check on the screen). Nothing needs copying now: Part 5, step 3 copies the **Client ID** from this page, and reads the App ID from GitHub's API. If GitHub reports that the name is already in use, stop: a new name needs the naming standard and the spec changed first.
5. **Check the App exists** (read-only): open `https://github.com/organizations/russetleaf/settings/apps`, the organization's **Settings** → **Developer settings** → **Registered GitHub Apps**. **Expected:** `russetleaf-portal` listed, with **Edit** next to it. If it is not listed, the App was not created: repeat steps 1 to 4.

## Part 3: Generate the key and the client secret

GitHub's pages: [managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) and [generating a user access token for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app) ("You can generate a client secret on the settings page for your app").

1. On the App's settings (from `https://github.com`: profile picture → **Your organizations** → **Settings** to the right of `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to `russetleaf-portal`), in the left sidebar, click **Credentials**, then **Key pairs**. <!-- style: allow -->
2. Click **New key**. **Expected:** the browser downloads a private key in PEM format to `~/Downloads`, named `russetleaf-portal.<date>.private-key.pem`, as the other Apps' keys were ([GitHub organization setup guide](github-organization.md#part-13-the-opentofu-apps-step-24)); GitHub's page names no file, so check the name in the browser's downloads list, since Part 5 finds the file by it. The page lists the new key with its SHA256 fingerprint, which Part 5 compares. The download is the only copy of the key: "GitHub only stores the public portion of the key".
3. **PENDING decision 5** (the client secret). The client secret is likely under the same **Credentials** entry in the left sidebar: GitHub's private keys page puts **Key pairs** under **Credentials** ([managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)), but GitHub's pages say only "You can generate a client secret on the settings page for your app", and name neither the page nor the button. In the left sidebar, click **Credentials**, and look for the **Client ID**; the button that generates a client secret is near it, and its text speaks of generating a new client secret (such as **Generate a new client secret**; the button is not documented). If the screen shows the **Client ID** and the client secrets elsewhere (such as the **General** page), follow the screen: the screen decides. Click that button, and record here the sidebar entry and the button's text as the screen shows them. **Expected:** GitHub shows the new secret once, on the page. GitHub generates it; its length and characters are not documented. Leave the page open: step 5 of Part 5 reads it from the clipboard into a hidden prompt.

## Part 4: Install the app

GitHub's page: [installing your own GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app). <!-- style: allow -->

1. On the App's settings (as in Part 3, step 1), in the left sidebar, click **Install App**, then **Install** next to `russetleaf`.
2. **PENDING decision 5** (the App's scope; every option of the spec's decision 5 builds it this way): select **All repositories**. Backstage reads every repository's `catalog-info.yaml` and docs, and the template works in repositories created after the installation (the new service's repository, under either option of decision 2); and Backstage states "We only respect global Organization installs right now" ([GitHub Apps, Backstage](https://backstage.io/docs/integrations/github/github-apps)).
3. Click **Install**. **Expected:** the installation's settings page in the organization, showing **All repositories**.
4. **Check the installation,** in the browser ([reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)): open `https://github.com/organizations/russetleaf/settings/installations` (from `https://github.com`: profile picture → **Your organizations** → **Settings** next to `russetleaf` → **GitHub Apps** under "Third-party Access"), and click **Configure** next to `russetleaf-portal`. **Expected:** under **Repository access**, **All repositories**; under **Permissions**, the permissions of Part 2's table for the option chosen and no others (the wording of each line is an on-screen check: GitHub's page says only to review the permissions there), **PENDING decision 5**: under A, read and write access to administration, code, issues, pull requests and workflows, and read access to commit statuses, members and metadata; under B, the same without administration and workflows; under C, read access to code, commit statuses, members and metadata; under D, the same as A without administration. Part 5, step 4 checks the same from GitHub's API, with the permissions a token minted with the key carries. Any other permission means Part 2's form was saved with it. <!-- style: allow --> Fix it before going on: on the App's settings (as in Part 3, step 1), in the left sidebar, click **Permissions & events**, set each permission as Part 2's table gives it, and click **Save changes** ([modifying a GitHub App registration](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)). Where a change needs the installation's approval, GitHub sends each organization owner an email requesting it; approve it from that email's link, or on the screen: click the profile picture, then **Your organizations**, then **Settings** next to `russetleaf`; in the left sidebar, under **Third-party Access**, click **Installed GitHub Apps** (GitHub's pages call it **GitHub Apps**), then **Configure** next to `russetleaf-portal`; under **Permissions**, find the request that lists the new permission and click the button that accepts it, accepting nothing else ([reviewing and modifying installed GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps)). GitHub's pages do not give that request's labels, so check them on the screen: the request lists the new permission and no other change. Then reload the installation's **Configure** page. **Expected:** the permissions above. <!-- style: allow -->

## Part 5: Save the credentials in Bitwarden, and check them

Run these steps in one terminal.

1. **Check the Bitwarden CLI** (read-only):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    **Expected:** `project vault: yes`, then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account ([workstation Bitwarden setup guide](workstation-bitwarden.md#part-2-the-cli)).

2. **Unlock the Bitwarden CLI,** only if step 1 printed `Bitwarden LOCKED`, in a block of its own, not logged, since `bw unlock` asks `Master password:`: the Bitwarden master password of the project's account, typed from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    **Expected:** the prompt `Master password:`, then the shell's prompt again with no error; step 1, run again, prints `Bitwarden unlocked`.

3. **Save the key in Bitwarden,** as a **Note** item named `GitHub russetleaf-portal - app private key`, the key in the note and the custom fields `App ID`, `Client ID` and `Installation ID` read from GitHub's API as the App itself, as the OpenTofu Apps' items are, with a JSON Web Token signed in memory by the downloaded key: "You must use a JWT to access this endpoint." ([REST API endpoints for GitHub Apps](https://docs.github.com/en/rest/apps/apps), for `GET /app` and `GET /app/installations`), so no `gh` sign-in is needed. The token's issuer is the App's Client ID: `iss` is "The client ID or application ID of your GitHub App.", and "Use of the client ID is recommended." ([generating a JSON Web Token (JWT) for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app)). <!-- style: allow -->

    First note the Client ID, which identifies the App and is not a secret. GitHub: "You can find your app's IDs on the settings page for your GitHub App." (the same page); that it is on the **General** page, labeled **Client ID**, is an on-screen check. It is kept in memory in `/dev/shm` for the next block, since a logged block's variables do not reach the next one. Run this block alone, not logged, since it waits at a prompt: <!-- style: allow -->

    ```bash
    read -r -p "russetleaf-portal Client ID: " cid
    ```

    **Expected:** the prompt `russetleaf-portal Client ID:`, waiting. In the browser, open the App's settings (as in Part 3, step 1, which ends at **Edit** next to `russetleaf-portal`), copy the value shown under **Client ID** on the **General** page, paste it at the prompt and press Enter. **Expected:** the prompt returns, with no output. Then run this block, also not logged, since its `unset` is for the terminal:

    ```bash
    printf '%s\n' "${cid}" >/dev/shm/rl-russetleaf-portal-client-id
    unset cid
    ```

    **Expected:** no output. Then save the item. Reading the App's own record with its key also shows that the Client ID and the file belong together; the command stops if the file, the App or its installation is not found. `jq` reads the key from the file itself (`--rawfile`), so the key never appears as a process argument, which other processes on the workstation can read:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    pem="$(ls -t ~/Downloads/russetleaf-portal.*.private-key.pem 2>/dev/null | head -n 1)"
    cid="$(cat /dev/shm/rl-russetleaf-portal-client-id 2>/dev/null)"
    ids="" inst=""
    if [ -n "${pem}" ] && [ -n "${cid}" ]; then
      now="$(date +%s)"
      hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
      sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign "${pem}" | b64url)"
      ids="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
        | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/app \
        | jq -r 'select(.slug == "russetleaf-portal") | [.id, .client_id] | @tsv')"
      inst="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
        | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/app/installations \
        | jq -r '.[]? | select(.account.login == "russetleaf") | .id')"
    fi
    echo "key file $([ -n "${pem}" ] && echo found || echo MISSING), app $([ -n "${ids}" ] && echo read || echo NOT READ), installation $([ -n "${inst}" ] && echo found || echo NOT FOUND)"
    [ -n "${pem}" ] && [ -n "${ids}" ] && [[ "${inst}" =~ ^[0-9]+$ ]] && bw get template item \
      | jq --arg n "GitHub russetleaf-portal - app private key" --rawfile notes "${pem}" \
           --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" \
        '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
         | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                      {name: "Installation ID", value: $iid, type: 0}]' \
      | bw encode | bw create item >/dev/null && echo "key item created" || echo "key item NOT created"
    rm -f /dev/shm/rl-russetleaf-portal-client-id
    bw sync
    ```

    **Expected:** `key file found, app read, installation found`, `key item created`, then `Syncing complete.` `key file MISSING` means Part 3's download is not in `~/Downloads`; `app NOT READ` means the Client ID is not this App's, or the file is not its newest key; `installation NOT FOUND` means Part 4 is not done. Fix the cause, then run this step again from the `read` block.

4. **Check the key's item:** it is **found** by its exact name, with its note and each field filled, and it **works**: its note matches the downloaded file byte for byte, its fingerprint is the one GitHub lists, and a short-lived installation token minted with the key from the item (signed in memory, never written to disk) has the App's permissions. Only the permissions are printed, never the key or the token, which is revoked at once ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    n='GitHub russetleaf-portal - app private key'
    pem="$(ls -t ~/Downloads/russetleaf-portal.*.private-key.pem 2>/dev/null | head -n 1)"
    item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
    jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)"))' <<<"${item}"
    cmp -s <(jq -j '.[0].notes' <<<"${item}") "${pem}" && echo "note: matches the key file" || echo "note: DIFFERS from the key file"
    printf 'fingerprint: SHA256:'; jq -r '.[0].notes' <<<"${item}" | openssl rsa -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64
    cid="$(jq -r '.[0].fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
    iid="$(jq -r '.[0].fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
    now="$(date +%s)"
    hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
    sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.[0].notes' <<<"${item}") | b64url)"
    resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
      | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
        "https://api.github.com/app/installations/${iid}/access_tokens")"
    jq -S -c '{token: (if (.token // "") == "" then "NONE" else "minted" end), permissions, repository_selection}' <<<"${resp}"
    jq -r '.token // empty' <<<"${resp}" | sed 's/^/Authorization: Bearer /' \
      | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
    ```

    **Expected:** `1 item(s) named GitHub russetleaf-portal - app private key`, `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`; `note: matches the key file`; a `fingerprint: SHA256:` line equal to the fingerprint the App's **Key pairs** page lists for the key (GitHub's page gives this command for that comparison, there reading the `.pem` file); a line with `"token":"minted"`, `"repository_selection":"all"` and the permissions that Part 4's check lists for the option chosen (**PENDING decision 5**); then `revoked: 204`. Anything else: keep the `.pem` file and fix the item or the App's permissions.

    The note comparison prints the note with `jq -j`, which adds no line break, since `--rawfile` stored the file whole, its final line break included. Whether GitHub's download ends with a line break, and whether Bitwarden keeps it, is not documented, so the operator checks it on the screen once, the first time this step runs: `note: DIFFERS from the key file` together with a matching `fingerprint:` line means only a final line break differs; record that here, and fix the comparison to match.

5. **PENDING decision 5. Read the client secret into the terminal,** in a block of its own, not logged, since `read` prompts and the variable must reach the next step. On the App's settings page left open in Part 3, step 3, copy the client secret (whether the page offers a copy button is not documented; otherwise select the secret and copy it), then paste it at the prompt `Client secret:` and press Enter; nothing is shown as it is pasted:

    ```bash
    read -rs -p 'Client secret: ' rl_portal_client_secret; echo
    ```

    **Expected:** the prompt `Client secret:`; after the paste and Enter, an empty line and the shell's prompt again, with nothing of the secret shown and no error. Nothing here shows whether the value was read; step 6 does, since it prints `client secret item NOT created` when the variable is empty.

6. **PENDING decision 5. Save the client secret in Bitwarden,** as a **Login** item named `GitHub russetleaf-portal - client secret`, with the Client ID as its **Username** and the client secret as its **Password**; the Client ID is read from the key item's `Client ID` field, which GitHub's API returned to the App itself in step 3 and step 4's token confirmed, so no `gh` sign-in is needed; the value goes from the variable to the item on standard input, never on a command line. This block is logged; a logged block runs in a child shell, which reads the variable that step 5 set but cannot clear it:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    cid="$(bw list items --search 'GitHub russetleaf-portal - app private key' | jq -r '[.[] | select(.name == "GitHub russetleaf-portal - app private key")] | if length == 1 then (.[0].fields[] | select(.name == "Client ID") | .value) else empty end')"
    [ -n "${cid}" ] && [ -n "${rl_portal_client_secret}" ] && bw get template item \
      | jq --arg n "GitHub russetleaf-portal - client secret" --arg cid "${cid}" --rawfile pw /dev/fd/3 \
        '.type = 1 | .name = $n | .notes = null | .secureNote = null | .fields = []
         | .login = {username: $cid, password: ($pw | rtrimstr("\n")), uris: []}' 3<<<"${rl_portal_client_secret}" \
      | bw encode | bw create item >/dev/null && echo "client secret item created" || echo "client secret item NOT created"
    bw sync
    ```

    **Expected:** `client secret item created`, then `Syncing complete.` If it prints `client secret item NOT created`, run step 5 again, then this step.

    Then clear the variable, in a block of its own, not logged, since `unset` must act on the terminal itself; run it whether or not the item was created:

    ```bash
    unset rl_portal_client_secret
    ```

    **Expected:** the shell's prompt again, with no output.

7. **PENDING decision 5. Check the client secret's item:** it is **found** by its exact name, with its username and password filled, and it **works**: GitHub's **Check a token** endpoint, for which GitHub's page says "Use the application's `client_id` as the username and the `client_secret` as the password.", is called once with the secret from the item and once with a wrong secret, each with a token that does not exist ([OAuth authorizations, Check a token](https://docs.github.com/en/rest/apps/oauth-applications#check-a-token)). Only the status codes are printed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='GitHub russetleaf-portal - client secret'
    item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
    jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end)")' <<<"${item}"
    cid="$(jq -r '.[0].login.username' <<<"${item}")"
    [ -n "${cid}" ] && [ "${cid}" = "$(bw list items --search 'GitHub russetleaf-portal - app private key' | jq -r '[.[] | select(.name == "GitHub russetleaf-portal - app private key")] | if length == 1 then (.[0].fields[] | select(.name == "Client ID") | .value) else empty end')" ] && echo "username: the App's Client ID" || echo "username: NOT the App's Client ID"
    jq -r '.[0].login | "user = \"\(.username):\(.password)\""' <<<"${item}" \
      | curl -s -o /dev/null -w 'item secret: %{http_code}\n' -K - -X POST -H 'Accept: application/vnd.github+json' \
        -d '{"access_token":"rl-portal-check-not-a-token"}' "https://api.github.com/applications/${cid}/token"
    printf 'user = "%s:rl-portal-wrong-secret"\n' "${cid}" \
      | curl -s -o /dev/null -w 'wrong secret: %{http_code}\n' -K - -X POST -H 'Accept: application/vnd.github+json' \
        -d '{"access_token":"rl-portal-check-not-a-token"}' "https://api.github.com/applications/${cid}/token"
    ```

    **Expected:** `1 item(s) named GitHub russetleaf-portal - client secret`, `username: set; password: set`, `username: the App's Client ID`; `item secret: 404`, which GitHub's page gives for a token that does not exist once the client credentials are accepted ("Invalid tokens will return 404 NOT FOUND"); and a `wrong secret:` code other than `404`. GitHub's page documents no code for wrong client credentials, so record here the `wrong secret:` code the screen shows.

    **If the check is inconclusive,** that is, both lines print the same code (both `404`, or both another code), the endpoint does not tell the right secret from a wrong one, and the item is neither confirmed nor shown wrong. Then keep the item and the secret, generate nothing new and delete nothing, leave the client secret's line under **Checks** open, not ticked, with the codes seen written beside it, and go on: the **works** check moves to Backstage's first start in step 8.3, where Backstage's log shows no GitHub authentication error (the last two **Checks**); only if Backstage then reports one is the secret replaced, as **If something goes wrong** sets out. If the two codes differ but `item secret:` is not `404`, the item's secret is refused: replace it as **The client secret may have leaked** under **If something goes wrong** sets out, then run this step again.

## Part 6: Delete the download

Only once every check in Part 5 has passed, Bitwarden holds the key, and the download is removed:

```bash
shred -u ~/Downloads/russetleaf-portal.*.private-key.pem
ls ~/Downloads/russetleaf-portal.*.private-key.pem 2>/dev/null || echo "no key file left in ~/Downloads"
```

**Expected:** `no key file left in ~/Downloads`. `shred` overwrites the file before removing it; on a solid-state disk the overwrite is not guaranteed to reach the same blocks, so the full-disk encryption of the workstation ([workstation install setup guide](workstation-install.md)) protects any copy left on the disk. Close the App's settings page that showed the client secret.

## Part 7: Put the credentials in Secrets Manager

Once `russetleaf-infra` has created the secret `rl/onprem/backstage/github-app` in the russetleaf-onprem account (step 8.3's build), the credentials go into it as JSON with the keys Backstage's configuration reads (`appId`, `clientId`, `clientSecret` and `privateKey`; no `webhookSecret`; `clientSecret` **PENDING decision 5**), from which the `ExternalSecret` in `platform/backstage/` builds the Secret Backstage mounts. Run it in the terminal of Part 5, with the Bitwarden CLI still unlocked.

1. **Sign in to AWS,** only if `aws sts get-caller-identity --profile rl-onprem-admin` fails, in a block of its own, since it opens the browser:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    The AWS access portal opens (its address is in the Bitwarden item `AWS Identity Center russetleaf - operator login`). It asks, in the order it shows them, for the Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (no PIN), then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button). The profile `rl-onprem-admin` is the account russetleaf-onprem with the permission set `admin`. **Expected:** `Successfully logged into Start URL:` and the portal's address.

2. **Check the secret exists, then put the value,** read from the two Bitwarden items and passed on standard input, never shown or on a command line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    sid='rl/onprem/backstage/github-app'
    key="$(bw list items --search 'GitHub russetleaf-portal - app private key' | jq -c '[.[] | select(.name == "GitHub russetleaf-portal - app private key")]')"
    sec="$(bw list items --search 'GitHub russetleaf-portal - client secret' | jq -c '[.[] | select(.name == "GitHub russetleaf-portal - client secret")]')"
    aws secretsmanager describe-secret --profile rl-onprem-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
      && [ "$(jq length <<<"${key}")" = 1 ] && [ "$(jq length <<<"${sec}")" = 1 ] \
      && jq -n -c --slurpfile k <(printf '%s' "${key}") --slurpfile s <(printf '%s' "${sec}") \
        '{appId: ($k[0][0].fields[] | select(.name == "App ID") | .value),
          clientId: ($k[0][0].fields[] | select(.name == "Client ID") | .value),
          clientSecret: $s[0][0].login.password,
          privateKey: $k[0][0].notes}' \
      | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text
    unset key sec
    ```

    **Expected:** `rl/onprem/backstage/github-app` twice (from `describe-secret`, then `put-secret-value`). `ResourceNotFoundException` means the secret has not been created yet: wait for step 8.3's apply of `envs/onprem`. Nothing else is printed.

3. **Check the stored value** against the items, printing only `match` or `differ`; the second comparison, of `clientSecret`, is **PENDING decision 5**:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    cmp -s \
      <(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -r .privateKey) \
      <(bw list items --search 'GitHub russetleaf-portal - app private key' \
          | jq -r '.[] | select(.name == "GitHub russetleaf-portal - app private key") | .notes') \
      && echo "privateKey: match" || echo "privateKey: differ"
    cmp -s \
      <(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -r .clientSecret) \
      <(bw list items --search 'GitHub russetleaf-portal - client secret' \
          | jq -r '.[] | select(.name == "GitHub russetleaf-portal - client secret") | .login.password') \
      && echo "clientSecret: match" || echo "clientSecret: differ"
    aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
      --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -c 'keys'
    ```

    **Expected:** `privateKey: match`, `clientSecret: match` (**PENDING decision 5**), and `["appId","clientId","clientSecret","privateKey"]` (its `clientSecret` **PENDING decision 5**). An `AccessDeniedException` means the `admin` permission set may not read the secret's value under its key policy; the value is then checked by the `ExternalSecret`'s sync in step 8.3 (its status `SecretSynced`) and by Backstage's first catalog read.

4. **Lock the Bitwarden CLI** (logged):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    ```

    **Expected:** `Your vault is locked.`

    Then clear the session variable, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    unset BW_SESSION
    ```

    **Expected:** the shell's prompt again, with no output.

## Checks

These match the parts of step 8.3's test that depend on the App: the catalog lists every component with its owner and links, and the template produces a repository whose CI passes on its first run. The last two are run in step 8.3's build, once Backstage is deployed with the credentials of Part 7.

- [ ] The organization's installed GitHub Apps (`https://github.com/organizations/russetleaf/settings/installations` → **Configure** next to `russetleaf-portal`) show **All repositories** and only the permissions of Part 2's table for the option chosen (Part 4; **PENDING decision 5**).
- [ ] One Bitwarden item `GitHub russetleaf-portal - app private key` with its note and the fields `App ID`, `Client ID` and `Installation ID`; its fingerprint matches the App's only key on GitHub; and a token minted with it carries the App's permissions and is revoked (Part 5).
- [ ] **PENDING decision 5:** one Bitwarden item `GitHub russetleaf-portal - client secret`, its username the App's Client ID, its password accepted by GitHub's **Check a token** endpoint (Part 5).
- [ ] No `russetleaf-portal.*.private-key.pem` is left in `~/Downloads` (Part 6).
- [ ] `rl/onprem/backstage/github-app` holds `appId`, `clientId`, `clientSecret` (**PENDING decision 5**) and `privateKey`, matching the items (Part 7).
- [ ] The catalog reads the four repositories' `catalog-info.yaml` through the App: the step 8.3 spec's acceptance script prints `0 missing`, and Backstage's log shows no GitHub authentication error.
- [ ] The template's test service is published through the App: its repository holds the skeleton, its pull requests to `russetleaf-gitops` (and, under the spec's decision 2's option B, `russetleaf-infra`) are opened by `russetleaf-portal[bot]`, and its first CI run passes, as the spec's acceptance criteria set.

## If something goes wrong

- **The key is lost or may have leaked** (the item deleted, the download copied elsewhere, the key shown on a screen or in a log), in this order, keeping the old key on GitHub until the new one is checked and in Secrets Manager. The old item is first renamed to `GitHub russetleaf-portal (retired v1) - app private key`, by the [naming standard](../../standards/naming.md)'s rule for retired keys, so that exactly one item has each name at every step. Run every block in one terminal:
    1. **Check the Bitwarden CLI** (read-only):

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
        ```

        **Expected:** `project vault: yes`, then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account ([workstation Bitwarden setup guide](workstation-bitwarden.md#part-2-the-cli)).

        Only if it printed `Bitwarden LOCKED`, **unlock the Bitwarden CLI,** in a block of its own, not logged, since `bw unlock` asks `Master password:`: the Bitwarden master password of the project's account, typed from memory:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        export BW_SESSION="$(bw unlock --raw)"
        ```

        **Expected:** the prompt `Master password:`, then the shell's prompt again with no error; the check above, run again, prints `Bitwarden unlocked`.
    2. **Rename the old item** to its retired name, its ID found by its exact current name in the same block, with the date it was retired and the date to delete it added after the key in its note; the block then prints how many items have each name, and the retired key's fingerprint, or `no retired item` when there is no retired key to read:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        n='GitHub russetleaf-portal - app private key'
        r='GitHub russetleaf-portal (retired v1) - app private key'
        ids="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n) | .id]')"
        [ "$(jq length <<<"${ids}")" = 1 ] && id="$(jq -r '.[0]' <<<"${ids}")" && bw get item "${id}" \
          | jq --arg r "${r}" --arg d "$(date +%F)" '.name = $r | .notes = (.notes + "\n\nRetired \($d); delete on \($d), once the new key is checked.")' \
          | bw encode | bw edit item "${id}" >/dev/null && echo "item renamed" || echo "item NOT renamed"
        bw sync
        for x in "${n}" "${r}"; do bw list items --search "${x}" | jq -r --arg x "${x}" '"\([.[] | select(.name == $x)] | length) item(s) named \($x)"'; done
        rk="$(bw list items --search "${r}" | jq -r --arg r "${r}" '[.[] | select(.name == $r)][0].notes // empty' | sed -n '/^-----BEGIN/,/^-----END/p')"
        if [ -n "${rk}" ]; then
          printf 'retired fingerprint: SHA256:'; openssl rsa -pubout -outform DER 2>/dev/null <<<"${rk}" | openssl sha256 -binary | openssl base64
        else
          echo "retired fingerprint: no retired item"
        fi
        ```

        **Expected:** `item renamed`, `Syncing complete.`, `0 item(s) named GitHub russetleaf-portal - app private key`, `1 item(s) named GitHub russetleaf-portal (retired v1) - app private key`, and a `retired fingerprint: SHA256:` line equal to the fingerprint the App's **Key pairs** page lists for the old key; note which key on that page it matches, since step 6 deletes that one. If the item was lost, the block prints `item NOT renamed`, `0 item(s)` for both names and `retired fingerprint: no retired item`, with no fingerprint: go on, skip steps 7 and 8, and finish with step 9. If it prints `item NOT renamed` with `2 item(s)` or more for the current name, stop: the vault holds more than one item by that name, and the operator decides which one is the key in use before going on.
    3. **Generate the new key,** leaving the old key in place. GitHub requires this before the old key can be deleted: "If your GitHub App has only one key, you will need to generate a new key before deleting the old key." Go to `https://github.com`, click the profile picture → **Your organizations** → **Settings** to the right of `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to `russetleaf-portal`; in the left sidebar, click **Credentials**, then **Key pairs**, then **New key**. **Expected:** the browser downloads a private key in PEM format to `~/Downloads`, named `russetleaf-portal.<date>.private-key.pem`; GitHub's page names no file, so check the name in the browser's downloads list, since step 4 finds the file by it. The page lists the new key with its SHA256 fingerprint beside the old one, which step 4 compares. The download is the only copy of the key: "GitHub only stores the public portion of the key". <!-- style: allow -->
    4. **Save and check the new key, then delete the download.** First note the App's Client ID, as in Part 5, step 3, so that the App's IDs can be read from GitHub's API as the App itself, with a JSON Web Token signed by the new key (no `gh` sign-in is needed). Run this block alone, not logged, since it waits at a prompt:

        ```bash
        read -r -p "russetleaf-portal Client ID: " cid
        ```

        **Expected:** the prompt `russetleaf-portal Client ID:`, waiting. In the browser, on the App's settings (as in step 3, which ends at **Edit** next to `russetleaf-portal`), copy the value shown under **Client ID** on the **General** page (an on-screen check), paste it at the prompt and press Enter. **Expected:** the prompt returns, with no output. Then run this block, also not logged, since its `unset` is for the terminal:

        ```bash
        printf '%s\n' "${cid}" >/dev/shm/rl-russetleaf-portal-client-id
        unset cid
        ```

        **Expected:** no output. Then save the key in Bitwarden, as a **Note** item named `GitHub russetleaf-portal - app private key`, the key in the note and the custom fields `App ID`, `Client ID` and `Installation ID` read from GitHub's API with the new key (`GET /app` and `GET /app/installations`, [REST API endpoints for GitHub Apps](https://docs.github.com/en/rest/apps/apps)); the command stops if the file, the App or its installation is not found. As in Part 5, step 3, `jq` reads the key from the file itself (`--rawfile`), never as a process argument:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
        pem="$(ls -t ~/Downloads/russetleaf-portal.*.private-key.pem 2>/dev/null | head -n 1)"
        cid="$(cat /dev/shm/rl-russetleaf-portal-client-id 2>/dev/null)"
        ids="" inst=""
        if [ -n "${pem}" ] && [ -n "${cid}" ]; then
          now="$(date +%s)"
          hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
          sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign "${pem}" | b64url)"
          ids="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
            | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/app \
            | jq -r 'select(.slug == "russetleaf-portal") | [.id, .client_id] | @tsv')"
          inst="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
            | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/app/installations \
            | jq -r '.[]? | select(.account.login == "russetleaf") | .id')"
        fi
        echo "key file $([ -n "${pem}" ] && echo found || echo MISSING), app $([ -n "${ids}" ] && echo read || echo NOT READ), installation $([ -n "${inst}" ] && echo found || echo NOT FOUND)"
        rm -f /dev/shm/rl-russetleaf-portal-client-id
        [ -n "${pem}" ] && [ -n "${ids}" ] && [[ "${inst}" =~ ^[0-9]+$ ]] && bw get template item \
          | jq --arg n "GitHub russetleaf-portal - app private key" --rawfile notes "${pem}" \
               --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" \
            '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
             | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                          {name: "Installation ID", value: $iid, type: 0}]' \
          | bw encode | bw create item >/dev/null && echo "key item created" || echo "key item NOT created"
        bw sync
        ```

        **Expected:** `key file found, app read, installation found`, `key item created`, then `Syncing complete.` If it prints `key item NOT created`: `key file MISSING` means step 3's download is not in `~/Downloads`; `app NOT READ` means the Client ID is not this App's, or the file is not its newest key; `installation NOT FOUND` means the App is not installed (Part 4). Fix the cause, then run this step again from the `read` block.

        Then check the new item: it is **found** by its exact name, with its note and each field filled, and it **works**: its note matches the downloaded file byte for byte, its fingerprint is the one GitHub lists for the new key, and a short-lived installation token minted with the key from the item (signed in memory, never written to disk) has the App's permissions. Only the permissions are printed, never the key or the token, which is revoked at once ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)):

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
        n='GitHub russetleaf-portal - app private key'
        pem="$(ls -t ~/Downloads/russetleaf-portal.*.private-key.pem 2>/dev/null | head -n 1)"
        item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
        jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)"))' <<<"${item}"
        cmp -s <(jq -j '.[0].notes' <<<"${item}") "${pem}" && echo "note: matches the key file" || echo "note: DIFFERS from the key file"
        printf 'fingerprint: SHA256:'; jq -r '.[0].notes' <<<"${item}" | openssl rsa -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64
        cid="$(jq -r '.[0].fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
        iid="$(jq -r '.[0].fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
        now="$(date +%s)"
        hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
        sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.[0].notes' <<<"${item}") | b64url)"
        resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
          | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
            "https://api.github.com/app/installations/${iid}/access_tokens")"
        jq -S -c '{token: (if (.token // "") == "" then "NONE" else "minted" end), permissions, repository_selection}' <<<"${resp}"
        jq -r '.token // empty' <<<"${resp}" | sed 's/^/Authorization: Bearer /' \
          | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
        ```

        **Expected:** `1 item(s) named GitHub russetleaf-portal - app private key`, `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`; `note: matches the key file`; a `fingerprint: SHA256:` line equal to the fingerprint the App's **Key pairs** page lists for the new key; a line with `"token":"minted"`, `"repository_selection":"all"` and the permissions that Part 4's check lists for the option chosen (**PENDING decision 5**); then `revoked: 204`. Anything else: keep the `.pem` file and fix the item or the App's permissions before going on. The note comparison uses `jq -j`, as in Part 5, step 4, whose on-screen check of the final line break applies here too.

        Only once every check above has passed, delete the download:

        ```bash
        shred -u ~/Downloads/russetleaf-portal.*.private-key.pem
        ls ~/Downloads/russetleaf-portal.*.private-key.pem 2>/dev/null || echo "no key file left in ~/Downloads"
        ```

        **Expected:** `no key file left in ~/Downloads`. On a solid-state disk the overwrite is not guaranteed to reach the same blocks, so the workstation's full-disk encryption protects any copy left on the disk.
    5. **Put the new key in Secrets Manager,** so that Backstage has the new key before the old one is deleted, in the same terminal, with the Bitwarden CLI still unlocked. Sign in to AWS only if `aws sts get-caller-identity --profile rl-onprem-admin` fails, in a block of its own, since it opens the browser:

        ```bash
        aws sso login --sso-session russetleaf
        ```

        The AWS access portal opens (its address is in the Bitwarden item `AWS Identity Center russetleaf - operator login`). It asks, in the order it shows them, for the Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (no PIN), then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button). The profile `rl-onprem-admin` is the account russetleaf-onprem with the permission set `admin`. **Expected:** `Successfully logged into Start URL:` and the portal's address.

        Then check the secret exists and put the value, read from the two Bitwarden items and passed on standard input, never shown or on a command line:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        sid='rl/onprem/backstage/github-app'
        key="$(bw list items --search 'GitHub russetleaf-portal - app private key' | jq -c '[.[] | select(.name == "GitHub russetleaf-portal - app private key")]')"
        sec="$(bw list items --search 'GitHub russetleaf-portal - client secret' | jq -c '[.[] | select(.name == "GitHub russetleaf-portal - client secret")]')"
        aws secretsmanager describe-secret --profile rl-onprem-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
          && [ "$(jq length <<<"${key}")" = 1 ] && [ "$(jq length <<<"${sec}")" = 1 ] \
          && jq -n -c --slurpfile k <(printf '%s' "${key}") --slurpfile s <(printf '%s' "${sec}") \
            '{appId: ($k[0][0].fields[] | select(.name == "App ID") | .value),
              clientId: ($k[0][0].fields[] | select(.name == "Client ID") | .value),
              clientSecret: $s[0][0].login.password,
              privateKey: $k[0][0].notes}' \
          | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
              --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text
        unset key sec
        ```

        **Expected:** `rl/onprem/backstage/github-app` twice (from `describe-secret`, then `put-secret-value`). Nothing else is printed.

        Then check the stored value against the items, printing only `match` or `differ`; the second comparison, of `clientSecret`, is **PENDING decision 5**:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        cmp -s \
          <(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
              --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -r .privateKey) \
          <(bw list items --search 'GitHub russetleaf-portal - app private key' \
              | jq -r '.[] | select(.name == "GitHub russetleaf-portal - app private key") | .notes') \
          && echo "privateKey: match" || echo "privateKey: differ"
        cmp -s \
          <(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
              --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -r .clientSecret) \
          <(bw list items --search 'GitHub russetleaf-portal - client secret' \
              | jq -r '.[] | select(.name == "GitHub russetleaf-portal - client secret") | .login.password') \
          && echo "clientSecret: match" || echo "clientSecret: differ"
        aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -c 'keys'
        ```

        **Expected:** `privateKey: match`, `clientSecret: match` (**PENDING decision 5**), and `["appId","clientId","clientSecret","privateKey"]` (its `clientSecret` **PENDING decision 5**). An `AccessDeniedException` means the `admin` permission set may not read the secret's value under its key policy; the value is then checked by the `ExternalSecret`'s sync (its status `SecretSynced`) and by Backstage's next catalog read. The Bitwarden CLI stays unlocked: steps 7 and 8 read the vault, and step 9 locks it.
    6. **Delete the old key on GitHub:** on the App's **Credentials** → **Key pairs** page (opened in step 3; reload it), next to the old key, the one whose fingerprint step 2 printed (or, when the item was lost, the one whose fingerprint differs from the one step 4 printed), click **Delete** to the right of it, then confirm the deletion by clicking **Delete** ([managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)). **Expected:** the page lists one key, the new one.
    7. **Check that GitHub refuses the retired key:** a token is requested with the key from the retired item, as Part 5, step 4 does; only the status code is printed, and a token, if one is minted, is revoked at once:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
        r='GitHub russetleaf-portal (retired v1) - app private key'
        item="$(bw list items --search "${r}" | jq --arg r "${r}" '[.[] | select(.name == $r)]')"
        jq -r --arg r "${r}" '"\(length) item(s) named \($r)"' <<<"${item}"
        cid="$(jq -r '.[0].fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
        iid="$(jq -r '.[0].fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
        now="$(date +%s)"
        hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
        sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.[0].notes' <<<"${item}" | sed -n '/^-----BEGIN/,/^-----END/p') | b64url)"
        resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
          | curl -s -w '\n%{http_code}' -X POST -H 'Accept: application/vnd.github+json' --header @- \
            "https://api.github.com/app/installations/${iid}/access_tokens")"
        code="$(tail -n 1 <<<"${resp}")"
        echo "retired key: ${code}"
        if [ "${code}" = 201 ]; then
          sed '$d' <<<"${resp}" | jq -r '.token' | sed 's/^/Authorization: Bearer /' \
            | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
        fi
        ```

        **Expected:** `1 item(s) named GitHub russetleaf-portal (retired v1) - app private key`, then a `retired key:` code other than `201`: `401`, which GitHub returns for a JSON Web Token it cannot verify (as **A token check fails with `401`** below says), though GitHub's page documents no code for a deleted key, so record here the code the screen shows. On `retired key: 201`, followed by `revoked: 204`, GitHub still accepts the old key: it was not deleted, so repeat step 6, then this step.
    8. **Delete the retired item,** found by its exact retired name in the same block; the block then prints how many items have each name:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        n='GitHub russetleaf-portal - app private key'
        r='GitHub russetleaf-portal (retired v1) - app private key'
        ids="$(bw list items --search "${r}" | jq -c --arg r "${r}" '[.[] | select(.name == $r) | .id]')"
        [ "$(jq length <<<"${ids}")" = 1 ] && bw delete item "$(jq -r '.[0]' <<<"${ids}")" && echo "retired item deleted" || echo "retired item NOT deleted"
        bw sync
        for x in "${r}" "${n}"; do bw list items --search "${x}" | jq -r --arg x "${x}" '"\([.[] | select(.name == $x)] | length) item(s) named \($x)"'; done
        ```

        **Expected:** `retired item deleted`, `Syncing complete.`, `0 item(s) named GitHub russetleaf-portal (retired v1) - app private key` and `1 item(s) named GitHub russetleaf-portal - app private key`. `bw delete item` moves the item to Bitwarden's trash, which keeps it for 30 days.
    9. **Lock the Bitwarden CLI,** last, once every step above that reads the vault has run (logged):

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        bw lock
        ```

        **Expected:** `Your vault is locked.` Then clear the session variable, in a block of its own, not logged, since `unset` must act on the terminal itself:

        ```bash
        unset BW_SESSION
        ```

        **Expected:** the shell's prompt again, with no output.
- **The client secret may have leaked** (**PENDING decision 5**), in this order, keeping the old secret on GitHub until the new one is checked and in Secrets Manager. The old item is first renamed to `GitHub russetleaf-portal (retired v1) - client secret`, by the [naming standard](../../standards/naming.md)'s rule for retired keys, so that exactly one item has each name at every step. Run every block in one terminal:
    1. **Check the Bitwarden CLI** (read-only):

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
        ```

        **Expected:** `project vault: yes`, then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account ([workstation Bitwarden setup guide](workstation-bitwarden.md#part-2-the-cli)).

        Only if it printed `Bitwarden LOCKED`, **unlock the Bitwarden CLI,** in a block of its own, not logged, since `bw unlock` asks `Master password:`: the Bitwarden master password of the project's account, typed from memory:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        export BW_SESSION="$(bw unlock --raw)"
        ```

        **Expected:** the prompt `Master password:`, then the shell's prompt again with no error; the check above, run again, prints `Bitwarden unlocked`.
    2. **Rename the old item** to its retired name, its ID found by its exact current name in the same block, with the date it was retired and the date to delete it in its notes; the block then prints how many items have each name:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        n='GitHub russetleaf-portal - client secret'
        r='GitHub russetleaf-portal (retired v1) - client secret'
        ids="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n) | .id]')"
        [ "$(jq length <<<"${ids}")" = 1 ] && id="$(jq -r '.[0]' <<<"${ids}")" && bw get item "${id}" \
          | jq --arg r "${r}" --arg d "$(date +%F)" '.name = $r | .notes = "Retired \($d); delete on \($d), once the new client secret is checked."' \
          | bw encode | bw edit item "${id}" >/dev/null && echo "item renamed" || echo "item NOT renamed"
        bw sync
        for x in "${n}" "${r}"; do bw list items --search "${x}" | jq -r --arg x "${x}" '"\([.[] | select(.name == $x)] | length) item(s) named \($x)"'; done
        ```

        **Expected:** `item renamed`, `Syncing complete.`, `0 item(s) named GitHub russetleaf-portal - client secret` and `1 item(s) named GitHub russetleaf-portal (retired v1) - client secret`. If it prints `item NOT renamed` and `0 item(s)` for both names, the item was lost: go on, skip steps 7 and 8, and finish with step 9. If it prints `item NOT renamed` with `2 item(s)` or more for the current name, stop: the vault holds more than one item by that name, and the operator decides which one is the secret in use before going on.
    3. **Generate a new client secret,** leaving the old one in place. Go to `https://github.com`, click the profile picture → **Your organizations** → **Settings** to the right of `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to `russetleaf-portal`. GitHub's pages say only "You can generate a client secret on the settings page for your app", and name neither the page nor the button: in the left sidebar, click **Credentials**, and look for the **Client ID**; the button that generates a client secret is near it, and its text speaks of generating a new client secret (such as **Generate a new client secret**; the button is not documented). If the screen shows the **Client ID** and the client secrets elsewhere (such as the **General** page), follow the screen: the screen decides. Click that button. **Expected:** GitHub shows the new secret once, on the page, beside the old one. Leave the page open: step 4 reads it from the clipboard into a hidden prompt. <!-- style: allow -->
    4. **Save and check the new secret.** First read the client secret into the terminal, in a block of its own, not logged, since `read` prompts and the variable must reach the next block. On the page left open in step 3, copy the new client secret (whether the page offers a copy button is not documented; otherwise select the secret and copy it), then paste it at the prompt `Client secret:` and press Enter; nothing is shown as it is pasted:

        ```bash
        read -rs -p 'Client secret: ' rl_portal_client_secret; echo
        ```

        **Expected:** the prompt `Client secret:`; after the paste and Enter, an empty line and the shell's prompt again, with nothing of the secret shown and no error. The next block shows whether the value was read, since it prints `client secret item NOT created` when the variable is empty.

        Then save the client secret in Bitwarden, as a **Login** item named `GitHub russetleaf-portal - client secret`, with the Client ID as its **Username** and the client secret as its **Password**; the value goes from the variable to the item on standard input, never on a command line. This block is logged; a logged block runs in a child shell, which reads the variable but cannot clear it:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        cid="$(bw list items --search 'GitHub russetleaf-portal - app private key' | jq -r '[.[] | select(.name == "GitHub russetleaf-portal - app private key")] | if length == 1 then (.[0].fields[] | select(.name == "Client ID") | .value) else empty end')"
        [ -n "${cid}" ] && [ -n "${rl_portal_client_secret}" ] && bw get template item \
          | jq --arg n "GitHub russetleaf-portal - client secret" --arg cid "${cid}" --rawfile pw /dev/fd/3 \
            '.type = 1 | .name = $n | .notes = null | .secureNote = null | .fields = []
             | .login = {username: $cid, password: ($pw | rtrimstr("\n")), uris: []}' 3<<<"${rl_portal_client_secret}" \
          | bw encode | bw create item >/dev/null && echo "client secret item created" || echo "client secret item NOT created"
        bw sync
        ```

        **Expected:** `client secret item created`, then `Syncing complete.` If it prints `client secret item NOT created`, run the `read` block again, then this block.

        Then clear the variable, in a block of its own, not logged, since `unset` must act on the terminal itself; run it whether or not the item was created:

        ```bash
        unset rl_portal_client_secret
        ```

        **Expected:** the shell's prompt again, with no output.

        Then check the new item: it is **found** by its exact name, with its username and password filled, and it **works**: GitHub's **Check a token** endpoint, for which GitHub's page says "Use the application's `client_id` as the username and the `client_secret` as the password.", is called once with the secret from the item and once with a wrong secret, each with a token that does not exist ([OAuth authorizations, Check a token](https://docs.github.com/en/rest/apps/oauth-applications#check-a-token)). Only the status codes are printed:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        n='GitHub russetleaf-portal - client secret'
        item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
        jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end)")' <<<"${item}"
        cid="$(jq -r '.[0].login.username' <<<"${item}")"
        [ -n "${cid}" ] && [ "${cid}" = "$(bw list items --search 'GitHub russetleaf-portal - app private key' | jq -r '[.[] | select(.name == "GitHub russetleaf-portal - app private key")] | if length == 1 then (.[0].fields[] | select(.name == "Client ID") | .value) else empty end')" ] && echo "username: the App's Client ID" || echo "username: NOT the App's Client ID"
        jq -r '.[0].login | "user = \"\(.username):\(.password)\""' <<<"${item}" \
          | curl -s -o /dev/null -w 'item secret: %{http_code}\n' -K - -X POST -H 'Accept: application/vnd.github+json' \
            -d '{"access_token":"rl-portal-check-not-a-token"}' "https://api.github.com/applications/${cid}/token"
        printf 'user = "%s:rl-portal-wrong-secret"\n' "${cid}" \
          | curl -s -o /dev/null -w 'wrong secret: %{http_code}\n' -K - -X POST -H 'Accept: application/vnd.github+json' \
            -d '{"access_token":"rl-portal-check-not-a-token"}' "https://api.github.com/applications/${cid}/token"
        ```

        **Expected:** `1 item(s) named GitHub russetleaf-portal - client secret`, `username: set; password: set`, `username: the App's Client ID`; `item secret: 404`, which GitHub's page gives for a token that does not exist once the client credentials are accepted ("Invalid tokens will return 404 NOT FOUND"); and a `wrong secret:` code other than `404`, the same code Part 5, step 7 recorded. If the two codes differ but `item secret:` is not `404`, the new item's secret is refused: delete the new item, generate the secret again (step 3) and repeat this step. **If the check is inconclusive** (both lines print the same code), the new item is neither confirmed nor shown wrong: keep both items, go on with steps 5 and 6, and stop before step 8, as step 7 says.
    5. **Put the new secret in Secrets Manager,** so that Backstage has the new secret before the old one is deleted, in the same terminal, with the Bitwarden CLI still unlocked. Sign in to AWS only if `aws sts get-caller-identity --profile rl-onprem-admin` fails, in a block of its own, since it opens the browser:

        ```bash
        aws sso login --sso-session russetleaf
        ```

        The AWS access portal opens (its address is in the Bitwarden item `AWS Identity Center russetleaf - operator login`). It asks, in the order it shows them, for the Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (no PIN), then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button). The profile `rl-onprem-admin` is the account russetleaf-onprem with the permission set `admin`. **Expected:** `Successfully logged into Start URL:` and the portal's address.

        Then check the secret exists and put the value, read from the two Bitwarden items and passed on standard input, never shown or on a command line:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        sid='rl/onprem/backstage/github-app'
        key="$(bw list items --search 'GitHub russetleaf-portal - app private key' | jq -c '[.[] | select(.name == "GitHub russetleaf-portal - app private key")]')"
        sec="$(bw list items --search 'GitHub russetleaf-portal - client secret' | jq -c '[.[] | select(.name == "GitHub russetleaf-portal - client secret")]')"
        aws secretsmanager describe-secret --profile rl-onprem-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
          && [ "$(jq length <<<"${key}")" = 1 ] && [ "$(jq length <<<"${sec}")" = 1 ] \
          && jq -n -c --slurpfile k <(printf '%s' "${key}") --slurpfile s <(printf '%s' "${sec}") \
            '{appId: ($k[0][0].fields[] | select(.name == "App ID") | .value),
              clientId: ($k[0][0].fields[] | select(.name == "Client ID") | .value),
              clientSecret: $s[0][0].login.password,
              privateKey: $k[0][0].notes}' \
          | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
              --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text
        unset key sec
        ```

        **Expected:** `rl/onprem/backstage/github-app` twice (from `describe-secret`, then `put-secret-value`). Nothing else is printed.

        Then check the stored value against the items, printing only `match` or `differ`:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        cmp -s \
          <(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
              --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -r .privateKey) \
          <(bw list items --search 'GitHub russetleaf-portal - app private key' \
              | jq -r '.[] | select(.name == "GitHub russetleaf-portal - app private key") | .notes') \
          && echo "privateKey: match" || echo "privateKey: differ"
        cmp -s \
          <(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
              --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -r .clientSecret) \
          <(bw list items --search 'GitHub russetleaf-portal - client secret' \
              | jq -r '.[] | select(.name == "GitHub russetleaf-portal - client secret") | .login.password') \
          && echo "clientSecret: match" || echo "clientSecret: differ"
        aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id rl/onprem/backstage/github-app --query SecretString --output text | jq -c 'keys'
        ```

        **Expected:** `privateKey: match`, `clientSecret: match`, and `["appId","clientId","clientSecret","privateKey"]`. An `AccessDeniedException` means the `admin` permission set may not read the secret's value under its key policy; the value is then checked by the `ExternalSecret`'s sync (its status `SecretSynced`) and by Backstage's next catalog read. The Bitwarden CLI stays unlocked: steps 7 and 8 read the vault, and step 9 locks it.
    6. **Delete the old secret on GitHub,** on the App's page where step 3 generated the new one. The button is not documented, so recognize it on the screen: it is beside the old secret, which GitHub lists with the new one; the old one is the one with the earlier creation date, or whose characters GitHub shows differ from the new one's (also undocumented), and the button's text is likely **Delete**. If a dialog asks to confirm, follow its labels; the screen decides, and record the labels here. **Expected:** the page lists one client secret, the new one.
    7. **Check that GitHub refuses the retired secret:** Part 5, step 7's check, run against the retired item:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        n='GitHub russetleaf-portal (retired v1) - client secret'
        item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
        jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end)")' <<<"${item}"
        cid="$(jq -r '.[0].login.username' <<<"${item}")"
        [ -n "${cid}" ] && [ "${cid}" = "$(bw list items --search 'GitHub russetleaf-portal - app private key' | jq -r '[.[] | select(.name == "GitHub russetleaf-portal - app private key")] | if length == 1 then (.[0].fields[] | select(.name == "Client ID") | .value) else empty end')" ] && echo "username: the App's Client ID" || echo "username: NOT the App's Client ID"
        jq -r '.[0].login | "user = \"\(.username):\(.password)\""' <<<"${item}" \
          | curl -s -o /dev/null -w 'item secret: %{http_code}\n' -K - -X POST -H 'Accept: application/vnd.github+json' \
            -d '{"access_token":"rl-portal-check-not-a-token"}' "https://api.github.com/applications/${cid}/token"
        printf 'user = "%s:rl-portal-wrong-secret"\n' "${cid}" \
          | curl -s -o /dev/null -w 'wrong secret: %{http_code}\n' -K - -X POST -H 'Accept: application/vnd.github+json' \
            -d '{"access_token":"rl-portal-check-not-a-token"}' "https://api.github.com/applications/${cid}/token"
        ```

        **Expected:** `1 item(s) named GitHub russetleaf-portal (retired v1) - client secret`, `username: set; password: set`, `username: the App's Client ID`, and an `item secret:` code equal to the `wrong secret:` code on the next line, the one Part 5, step 7 recorded: GitHub now refuses the old value. On `item secret: 404` with a different `wrong secret:` code, GitHub still accepts the old secret: it was not deleted, so repeat step 6, then this step. **If the check is inconclusive** (both lines print the same code, as when Part 5, step 7 or step 4 was inconclusive), GitHub's refusal of the old secret is not confirmed: stop before step 8, keep the retired item, and leave the client secret's line under **Checks** open, with the codes seen written beside it; delete the retired item by step 8 only once GitHub's refusal of the retired secret is confirmed, by this check printing different codes. Then go on with step 9.
    8. **Delete the retired item,** found by its exact retired name in the same block; the block then prints how many items have each name:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        n='GitHub russetleaf-portal - client secret'
        r='GitHub russetleaf-portal (retired v1) - client secret'
        ids="$(bw list items --search "${r}" | jq -c --arg r "${r}" '[.[] | select(.name == $r) | .id]')"
        [ "$(jq length <<<"${ids}")" = 1 ] && bw delete item "$(jq -r '.[0]' <<<"${ids}")" && echo "retired item deleted" || echo "retired item NOT deleted"
        bw sync
        for x in "${r}" "${n}"; do bw list items --search "${x}" | jq -r --arg x "${x}" '"\([.[] | select(.name == $x)] | length) item(s) named \($x)"'; done
        ```

        **Expected:** `retired item deleted`, `Syncing complete.`, `0 item(s) named GitHub russetleaf-portal (retired v1) - client secret` and `1 item(s) named GitHub russetleaf-portal - client secret`. `bw delete item` moves the item to Bitwarden's trash, which keeps it for 30 days.
    9. **Lock the Bitwarden CLI,** last, once every step above that reads the vault has run (logged):

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        bw lock
        ```

        **Expected:** `Your vault is locked.` Then clear the session variable, in a block of its own, not logged, since `unset` must act on the terminal itself:

        ```bash
        unset BW_SESSION
        ```

        **Expected:** the shell's prompt again, with no output.
- **A token check fails with `401`:** the Client ID or the key does not belong to this App, or the workstation's clock is wrong (the JSON Web Token is valid for minutes only); `timedatectl` shows whether the clock is synchronized.
- **A token check fails with `404`:** the `Installation ID` field is wrong; delete the item and save it again as in Part 5, step 3. Then check the new item: it is **found** by its exact name, with its note and each field filled, and it **works**: its note matches the downloaded file byte for byte, its fingerprint is the one GitHub lists, and a short-lived installation token minted with the key from the item (signed in memory, never written to disk) has the App's permissions. Only the permissions are printed, never the key or the token, which is revoked at once ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    n='GitHub russetleaf-portal - app private key'
    pem="$(ls -t ~/Downloads/russetleaf-portal.*.private-key.pem 2>/dev/null | head -n 1)"
    item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
    jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)"))' <<<"${item}"
    cmp -s <(jq -j '.[0].notes' <<<"${item}") "${pem}" && echo "note: matches the key file" || echo "note: DIFFERS from the key file"
    printf 'fingerprint: SHA256:'; jq -r '.[0].notes' <<<"${item}" | openssl rsa -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64
    cid="$(jq -r '.[0].fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
    iid="$(jq -r '.[0].fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
    now="$(date +%s)"
    hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
    sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.[0].notes' <<<"${item}") | b64url)"
    resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
      | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
        "https://api.github.com/app/installations/${iid}/access_tokens")"
    jq -S -c '{token: (if (.token // "") == "" then "NONE" else "minted" end), permissions, repository_selection}' <<<"${resp}"
    jq -r '.token // empty' <<<"${resp}" | sed 's/^/Authorization: Bearer /' \
      | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
    ```

    **Expected:** `1 item(s) named GitHub russetleaf-portal - app private key`, `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`; `note: matches the key file`; a `fingerprint: SHA256:` line equal to the fingerprint the App's **Key pairs** page lists for the key (GitHub's page gives this command for that comparison, there reading the `.pem` file); a line with `"token":"minted"`, `"repository_selection":"all"` and the permissions that Part 4's check lists for the option chosen (**PENDING decision 5**); then `revoked: 204`. Anything else: keep the `.pem` file and fix the item or the App's permissions.
- **Backstage reports that no installation was found:** the App is not installed on `russetleaf` (Part 4), or Backstage's `allowedInstallationOwners`, if set, does not list `russetleaf`.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- Backstage: ["GitHub Apps"](https://backstage.io/docs/integrations/github/github-apps) (the permissions, the credentials, "We only respect global Organization installs right now"), checked 2026-12-29
- Backstage: [`packages/integration/config.d.ts`](https://github.com/backstage/backstage/blob/master/packages/integration/config.d.ts) (the GitHub App's required configuration fields), checked 2026-12-29
- GitHub: ["Registering a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) and ["Installing your own GitHub App"](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app), checked 2026-12-29
- GitHub: ["Generating a user access token for a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app) (where the client ID and client secret are), checked 2026-12-29
- GitHub: ["Modifying a GitHub App registration"](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration) (**Permissions & events**, **Save changes**), checked 2026-12-29
- GitHub: ["REST API endpoints for OAuth authorizations"](https://docs.github.com/en/rest/apps/oauth-applications) (**Check a token**), and ["REST API endpoints for GitHub App installations"](https://docs.github.com/en/rest/apps/installations) (revoking an installation access token), checked 2026-12-29
- GitHub: ["Generating a JSON Web Token (JWT) for a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app) (`iss`, where the App's IDs are) and ["REST API endpoints for GitHub Apps"](https://docs.github.com/en/rest/apps/apps) (`GET /app` and `GET /app/installations`, which replace the organization's installations endpoint and the `gh` sign-in it needed), checked 2026-12-31
- GitHub: ["Reviewing and modifying installed GitHub Apps"](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps) (Parts 1 and 4: **GitHub Apps** under "Third-party Access", **Configure**, **Permissions**, **Repository access**) and ["Maintaining ownership continuity for your organization"](https://docs.github.com/en/organizations/managing-peoples-access-to-your-organization-with-roles/maintaining-ownership-continuity-for-your-organization) (Part 1: the **People** page), checked 2026-12-31 <!-- style: allow -->
