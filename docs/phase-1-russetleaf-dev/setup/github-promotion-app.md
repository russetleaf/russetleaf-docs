# Setup guide: the promotion GitHub app

The step-by-step procedure for **`russetleaf-promotion`**, the GitHub App with which the `russetleaf-wordpress` release workflow opens a pull request on `russetleaf-gitops` for each release, moving russetleaf.dev to the new image and chart (Phase 1 [step 5.3](../plan.md#step-53-image-promotion), [spec](../../specs/phase-1/5.3-image-promotion.md)). The App is installed on `russetleaf-gitops` only, with **Contents** and **Pull requests** write; its private key is the secret `PROMOTION_APP_PRIVATE_KEY` of the environment `release` in `russetleaf-wordpress`, which only `main` can use (spec decision 2A), and a required check in `russetleaf-gitops`, `promotion-paths`, fails any pull request of the App that changes more than the WordPress image's and chart's digests (decision 1A). Step 5.7 adds a second key of the same App, for its `promote-to-prod` job.

> [!WARNING]
> Pending the operator: the spec's decisions 5 to 12 ([step 5.3 spec](../../specs/phase-1/5.3-image-promotion.md#pending-the-operator)) may change this guide before it is followed: where `promotion-paths` takes its code from (5, Part 7 and Before starting), the two-line rule (6, Part 7 and Part 8), the rules on every pull request (7), administrators' bypass on `release` (8, Part 5), whether the weekly rebuild promotes (9, Part 8), the `read:packages` scope (10, Before starting, Part 1 and Part 8, step 1) and how the App may write its `promote/` branches, which the `agent-branches` ruleset refuses today (11, Before starting and Part 8). Each place is marked; follow the guide only once all eight are answered and the guide matches them. Decision 12: Before starting, Part 1 and [Last: sign `gh` out](#last-sign-gh-out) follow the agent merge gate spec's decision 11 (answered D: `gh` only in a terminal of `rl-operator`, signed in per sitting), but several blocks of Parts 4, 5, 7 and 8 still run `gh` together with the operator's own Bitwarden session or the key file in the operator's `~/Downloads`, which `rl-operator` cannot reach; how the App's private key and the Bitwarden values reach the `rl-operator` terminal is spec decision 12 (the step 5.3 case of the agent merge gate spec's decision 25), and those blocks are split once it is answered.

> [!IMPORTANT]
> This guide was written on 2026-12-28 by the prep agent. The findings of five checks by the verifier and of the second review by the reviewer (all 2026-12-28) are applied; the fifth check passed the changed blocks once its two small findings (an empty pull-request number, and testing `openssl rsa -check` by its output) were fixed. Several labels and dialogs are not in GitHub's documentation, and each such place says so.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in [References](#references); where the screen still differs, follow what it shows and fix this guide to match.

> [!NOTE]
> Each code block stands alone: it sets every value it needs (the Bitwarden data folder, the App's IDs, the pull request's number, the merge commit, the release) and revokes any token it mints before it ends, since a hand-off runs each block that does not prompt in its own logged shell, where nothing an earlier block set survives ([`handoff` skill](https://github.com/russetleaf/russetleaf-docs/blob/main/.agents/skills/handoff/SKILL.md), "Copy and check", item 6; decision log, 2026-12-28). Only the unlock block, which prompts and so runs on its own in the operator's terminal, sets values that last there: `BITWARDENCLI_APPDATA_DIR` and `BW_SESSION`.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** which owns the `russetleaf` organization ([GitHub organization setup guide](github-organization.md)), with a YubiKey, signed in on `https://github.com` in the browser of the workstation.
- **The workstation account `rl-operator` and the root-owned `/usr/bin/gh`,** installed by the setup script ([agent merge gate setup guide, Part 5](agent-merge-gate.md#part-5-install-rl-operator-usrbingh-and-rl-agent-gh)), with the operator's own account signed out of `gh` ([agent merge gate setup guide, Part 7](agent-merge-gate.md#part-7-move-the-operators-gh-sign-in-out-of-agents-reach)). The operator keeps no stored `gh` sign-in ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 11, answered D on 2026-12-30): every `gh` command in this guide runs in a terminal of `rl-operator`, opened with `sudo -iu rl-operator` and signed in with `gh auth login --web` in Part 1, and that terminal is signed out with `gh auth logout` in [Last: sign `gh` out](#last-sign-gh-out) when the guide's sitting ends, or before it is left for a break. The sign-in asks for `gh`'s minimum scopes and `read:packages` (for the package check in Part 8, step 1: "OAuth app tokens and personal access tokens (classic) need the read:packages scope to use this endpoint", GitHub's page for getting an organization's package). Pending the operator: the scope is spec decision 10, which recommends an anonymous check in its place.
- **Bitwarden,** with the `bw` CLI signed in to the project's data folder ([workstation Bitwarden setup guide](workstation-bitwarden.md)).
- **Auto-merge allowed in `russetleaf-gitops`** ([Renovate setup guide, Part 6](renovate.md#part-6-allow-auto-merge-for-each-repo)), for the test in Part 7.
- **The three pull requests of step 5.3, merged in this order,** since each needs the one before:
    1. `russetleaf-gitops`: the check `promotion-paths` (`.github/workflows/promotion-paths.yml` and `tools/promotion_paths.py`) and the Renovate rule that leaves the WordPress image and chart to the promotion. The check runs the tool from the pull request's base (pending the operator: spec decision 5 recommends running it from `main` always), so on this first pull request it fails, the tool not yet being on `main`; it is not yet required, so the pull request still merges.
    2. `russetleaf-infra`: `envs/github` with the environment `release` in `russetleaf-wordpress` (limited to `main`) and `promotion-paths` among `russetleaf-gitops`' required checks, applied by `opentofu-apply`. Pending the operator: spec decision 11 sets how this pull request lets the App write `promote/` branches, which the `agent-branches` ruleset refuses today; with its recommended A, the pull request also adds the rulesets `promotion-branches` and `promotion-branch-rules`, and needs the App ID from Part 2.
    3. `russetleaf-wordpress`: the `promote` job in `.github/workflows/release.yml`. It is merged in Part 8, step 1, after Part 7: every merge to `main` publishes a release and runs the job, so its merge opens the first promotion pull request, and the environment's branch rule must have been tested (Part 7, step 2) before any release can use the key.
- **For Part 8, access to `rl-onprem`** from the workstation: the WireGuard tunnel `rl-onprem-vpn` ([server network setup guide](server-network.md)) and `kubectl` with the context `admin@rl-onprem`.
- **For Part 8, the package `ghcr.io/russetleaf/russetleaf-wordpress` public** (step 5.1's guide), so `cosign verify` reads its signature without signing in to GHCR.

## Part 1: Check first

The operator keeps no stored `gh` sign-in ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 11, answered D on 2026-12-30), so this part opens a terminal of `rl-operator`, signs `gh` in there for this sitting, and runs the read-only checks in it. Every later `gh` command in this guide runs in that terminal; [Last: sign `gh` out](#last-sign-gh-out) signs it out and revokes the token. GitHub CLI's pages: [`gh auth login`](https://cli.github.com/manual/gh_auth_login) ("The minimum required scopes for the token are: `repo`, `read:org`, and `gist`."; `--scopes`: "Additional authentication scopes to request"; `--web`: "Open a browser to authenticate") and [`gh auth logout`](https://cli.github.com/manual/gh_auth_logout).

1. **Check the operator's own terminal** (read-only), in a terminal of the operator's own account:

    ```bash
    command -v gh
    gh auth status 2>&1 | head -n 1
    id -un rl-operator
    ```

    **Expected:** `/usr/bin/gh`; `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check: the manual does not give this text); and `rl-operator`. If the operator's own account is still signed in to `gh`, or `rl-operator` does not exist, stop: carry out [Part 5](agent-merge-gate.md#part-5-install-rl-operator-usrbingh-and-rl-agent-gh) and [Part 7](agent-merge-gate.md#part-7-move-the-operators-gh-sign-in-out-of-agents-reach) of the agent merge gate setup guide first.

2. **Open a terminal as `rl-operator`,** in a block of its own, since it prompts. `sudo -iu rl-operator` asks twice ([workstation YubiKey setup guide, Part 2](workstation-yubikey.md#part-2-sudo-with-a-yubikey-and-the-password)): first for a touch of a YubiKey ("Please touch the device."), then `[sudo] password for <user>`, where `<user>` is the operator's own user name: the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`. If `sudo` was used in this terminal in the last 15 minutes, it asks for neither:

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** the prompt changes to `rl-operator@` and the workstation's host name. Keep this terminal open for the rest of the guide.

3. **Check the terminal** (read-only), in the `rl-operator` terminal:

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login`. If `gh` reports a sign-in, an earlier sitting was not signed out: carry out [Last: sign `gh` out](#last-sign-gh-out), then open the terminal again with step 2.

4. **Sign `gh` in as the operator,** in the `rl-operator` terminal, in a block of its own, since it prompts. It asks for `gh`'s minimum scopes and `read:packages` (pending the operator: `read:packages` is spec decision 10):

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web --scopes read:packages
    ```

    `gh` prints a one-time code (eight characters with a hyphen in the middle) and asks to press **Enter** to open the browser; press **Enter** (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, signed in on `https://github.com` as the operator's personal GitHub account, open `https://github.com/login/device`, enter the code, and authorize **GitHub CLI** (GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) names no buttons; follow the screen). If the browser is not signed in, GitHub's sign-in page asks for the operator's GitHub password, from the Bitwarden item `GitHub personal - operator login`, then a YubiKey touch; if GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** the terminal prints `✓ Authentication complete.` and `✓ Logged in as` the operator's login (these lines are on screen; not in the manual).

5. **Check the sign-in and the state this guide assumes** (read-only), in the `rl-operator` terminal; no token is shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    gh api apps/russetleaf-promotion --jq .slug 2>/dev/null | grep -x russetleaf-promotion || echo "russetleaf-promotion: does not exist"
    gh api orgs/russetleaf/installations --jq '.installations[].app_slug' 2>/dev/null | grep -v '^{' || echo "installations: not readable"
    gh api repos/russetleaf/russetleaf-wordpress/environments/release --jq '.name' 2>/dev/null | grep -x release || echo "release: no environment"
    gh api repos/russetleaf/russetleaf-wordpress/environments/release/deployment-branch-policies --jq '.branch_policies[].name' 2>/dev/null | grep -v '^{'
    gh api repos/russetleaf/russetleaf-gitops/rules/branches/main \
      --jq '[.[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context] | index("promotion-paths") != null'
    ```

    **Expected:** `Logged in to github.com account`, the operator's login and the path of `rl-operator`'s `gh` file under `/home/rl-operator`, with `read:org` and `read:packages` among the token's scopes; `russetleaf-promotion: does not exist`; the installed apps, without `russetleaf-promotion`; `release`, then `main` alone; then `true`. The `grep` filters are there because, when GitHub answers with an error (a `404` for an App or environment that does not exist yet, which is normal on the first run), `gh api` writes GitHub's error body, a line starting `{"message":`, to standard output instead of applying `--jq` (in `gh`'s source, the filter runs only `if opts.FilterOutput != "" && serverError == ""`); the filters keep only the expected names, so the screen shows the `echo` lines instead of the error body. `installations: not readable` is the case below.

    Two of these calls rest on behavior GitHub's pages leave open:

    - **The installations list** ("List app installations for an organization") is for an organization owner, which the operator is; its page names an `admin:read` scope, which is not in GitHub's list of OAuth scopes. If it prints `installations: not readable` (a `403` or `404` with `read:org`), carry out step 6, then run this step again.
    - **`gh api apps/russetleaf-promotion`:** GitHub does not document whether a user's token can read a private App (one installable **Only on this account**). The call fails safe: when it cannot read the App it prints `does not exist`, so the installations list, which shows the App once it is installed, is the check that counts here, and Part 4, step 3 takes the IDs from the installation when this call returns nothing.

    If the state differs:

    - If the App already exists, go on with the first part not yet done instead of creating it again.
    - If `release: no environment` or `false` is printed, the `russetleaf-infra` pull request has not been applied: carry out [Last: sign `gh` out](#last-sign-gh-out), and stop until its `opentofu-apply` run has finished.

6. **Only if step 5 printed `installations: not readable`, add `admin:org`** for this sitting, in the `rl-operator` terminal, in a block of its own, since it prompts. The token is still revoked by [Last: sign `gh` out](#last-sign-gh-out):

    ```bash
    gh auth refresh --hostname github.com --scopes admin:org
    ```

    It prints a one-time code and asks to press **Enter** to open `https://github.com/login/device`; press **Enter** (the browser may not open from this terminal: open the page by hand), enter the code on that page, authorize **GitHub CLI**, and touch a YubiKey if GitHub asks to confirm access with a security key. The device page's buttons are not checked by the verifier: follow the screen. **Expected:** `✓ Authentication complete.` ([`gh auth refresh`](https://cli.github.com/manual/gh_auth_refresh): `--scopes`, "Additional authentication scopes for gh to have"). Then run step 5 again; **Expected:** `admin:org` among the token's scopes, and the installed apps instead of `installations: not readable`.

## Part 2: Create the app

1. In the upper-right corner of any page on GitHub, select the profile picture, then **Your organizations** (GitHub's label; the menu may show **Organizations**: follow the screen), then **Settings** next to `russetleaf`. <!-- style: allow -->
2. In the left sidebar, select **Developer settings**, then **GitHub Apps**, then **New GitHub App**. The screen may show a different label for **GitHub Apps** (such as **Registered GitHub Apps**): follow the screen.
3. Fill in the form:
    - **GitHub App name:** `russetleaf-promotion`
    - **Description** (below the name; the screen showed it as a box with **Write** and **Preview** tabs, which GitHub's page does not mention: type on the **Write** tab): `Opens the pull requests that promote russetleaf-wordpress releases on russetleaf-gitops`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-wordpress`
    - **Callback URL** (GitHub's name for it; use **Redirect URL** only if the screen shows that label instead) and **Setup URL:** empty. **Expire user authorization tokens:** left selected. **Request user authorization (OAuth) during installation**, **Enable Device Flow** and **Redirect on update:** cleared. The App acts only as itself, never for a user.
    - **Webhook:** clear **Active**. The App receives no events.
    - **Permissions,** under **Repository permissions**; leave every other permission, and all organization and account permissions, at **No access**:

        | Permission | Access | Used by |
        |---|---|---|
        | Contents | Read & write | Step 5.3: the promotion branch and its commit; step 5.7: the bump of `overlays/onprem-staging` |
        | Metadata | Read-only (set by GitHub) | Every API call on the repository |
        | Pull requests | Read & write | Step 5.3: opening the promotion pull request; step 5.7: its labels (`schema-change`), the `promote-to-prod` pull request and auto-merge to staging |

        GitHub's page names the access levels "**Read-only**, **Read & write**, or **No access**"; if the menu shows another wording, such as **Read and write**, it is the same level: follow the screen. No **Workflows** permission: the App can never change `.github/workflows/`, and so never the `promotion-paths` check.
    - **Where can this GitHub App be installed?:** **Only on this account**.
4. Select **Create GitHub App**. Expected: the App's settings page, titled `russetleaf-promotion`. GitHub's pages do not say where on it the **App ID** and **Client ID** appear; nothing needs copying, since Part 4 reads both from GitHub's API.

## Part 3: Install the app on `russetleaf-gitops` only

1. Open the App's settings: profile picture → **Your organizations** → **Settings** next to `russetleaf` → **Developer settings** → **GitHub Apps** → **Edit** next to `russetleaf-promotion`. Select **Install App** (in the left sidebar, as the screen showed it; GitHub's page says only "Click **Install App**"), then **Install** next to `russetleaf`. <!-- style: allow -->
2. Select **Only select repositories**, and under **Select repositories** choose `russetleaf-gitops` alone.
3. Select **Install**. Expected: the installation's page, listing `russetleaf-gitops` under **Repository access**.

## Part 4: The private key, in Bitwarden

The private key is the App's only credential: whoever holds it can act as the App. GitHub keeps only its public half, and the key does not expire, so it is renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)) and replaced at once if it may have leaked ([credential leak runbook](../../runbooks/credential-leak.md#promotion-app-private-keys)). Run this part and Part 5 in one terminal, so the unlock of step 2 carries over; each block sets the data folder and its other values itself.

1. **Make the key:** on the App's settings (profile picture → **Your organizations** → **Settings** next to `russetleaf` → **Developer settings** → **GitHub Apps** → **Edit** next to `russetleaf-promotion`), select **Credentials** in the left sidebar, then **Key pairs**, then **New key**. The browser downloads a `.pem` file, named `russetleaf-promotion.<date>.private-key.pem`, and the page lists the new key with its fingerprint (`SHA256:…`). <!-- style: allow -->
2. **Check whether the Bitwarden CLI is unlocked:**

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    Only if it prints `Bitwarden LOCKED`, unlock it, in a block of its own, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

3. **Read the key's fingerprint and the App's IDs,** and compare the fingerprint with the one GitHub lists under **Key pairs**; the two must match:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-promotion.*.private-key.pem 2>/dev/null | head -n 1)"
    fpr="SHA256:$(openssl rsa -in "${pem}" -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64)"
    ids="$(gh api apps/russetleaf-promotion --jq '[.id, .client_id] | @tsv' 2>/dev/null | grep -E '^[0-9]+[[:space:]][^[:space:]]+$')"
    [ -n "${ids}" ] || ids="$(gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-promotion") | select(.app_id and .client_id) | [.app_id, .client_id] | @tsv')"
    inst="$(gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-promotion") | .id')"
    echo "file: ${pem:-MISSING}"; echo "fingerprint: ${fpr}"
    echo "App ID: $(cut -f1 <<<"${ids}"), Client ID: $(cut -f2 <<<"${ids}"), Installation ID: ${inst:-MISSING}"
    ```

    (On a missing or unreadable App, `gh api` prints GitHub's error body instead of applying `--jq`; the `grep` keeps only an ID pair.) Expected: the file's path; a fingerprint equal to GitHub's; and the three IDs, none `MISSING` or empty. The IDs are public and not secret; the key is. Empty App and Client IDs (`App ID: , Client ID:`) mean neither the App's page nor the installation gave them to the operator's token (GitHub does not document either for a private App): stop and report it, since step 4 refuses to save an item without them.
4. **Save the key in Bitwarden,** as a **Note** item named `GitHub russetleaf-promotion - release environment private key` (named by the environment that holds it; decision log, 2026-12-27), the key in the note and custom text fields `App ID`, `Client ID`, `Installation ID` and `Key fingerprint`. The command stops if any value is missing:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    pem="$(ls -t ~/Downloads/russetleaf-promotion.*.private-key.pem 2>/dev/null | head -n 1)"
    fpr="SHA256:$(openssl rsa -in "${pem}" -pubout -outform DER 2>/dev/null | openssl sha256 -binary | openssl base64)"
    ids="$(gh api apps/russetleaf-promotion --jq '[.id, .client_id] | @tsv' 2>/dev/null | grep -E '^[0-9]+[[:space:]][^[:space:]]+$')"
    [ -n "${ids}" ] || ids="$(gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-promotion") | select(.app_id and .client_id) | [.app_id, .client_id] | @tsv')"
    inst="$(gh api orgs/russetleaf/installations --jq '.installations[] | select(.app_slug == "russetleaf-promotion") | .id')"
    [ "$(bw status | jq -r .status)" = unlocked ] && [ -n "${pem}" ] && [ -n "${ids}" ] && [ -n "${inst}" ] && openssl rsa -in "${pem}" -check -noout 2>/dev/null | grep -qx 'RSA key ok' && bw get template item \
      | jq --arg n "GitHub russetleaf-promotion - release environment private key" --rawfile notes "${pem}" \
           --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" --arg fpr "${fpr}" \
        '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
         | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                      {name: "Installation ID", value: $iid, type: 0}, {name: "Key fingerprint", value: $fpr, type: 0}]' \
      | bw encode | bw create item >/dev/null && echo "item created" || echo "item NOT created"
    bw sync
    unset pem fpr ids inst
    ```

    Expected: `item created`, then `Syncing complete.` `item NOT created` means the vault is locked (step 2), the key file is missing or is not a readable RSA private key (tested with `openssl rsa -check`, "This option checks the consistency of an RSA private key", [openssl-rsa](https://docs.openssl.org/3.0/man1/openssl-rsa/), and the test reads its output line `RSA key ok`, since the command exits 0 on a failed check when `-noout` is given ([apps/rsa.c](https://raw.githubusercontent.com/openssl/openssl/openssl-3.0/apps/rsa.c)); a fingerprint alone proves nothing, since `openssl sha256` of an empty input still prints a hash), or an ID is empty (step 3). The key reaches `jq` from its file (`--rawfile`: "This option reads in the named file and binds its content to the given global variable", the manual of `jq`), never on a command line.
5. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): it is **found** by its exact name, with its note and each field filled, its note is the key file, and it **works**: a short-lived installation token minted with the key from the item (signed in memory, never written to disk) has exactly the App's permissions on `russetleaf-gitops` alone. Only the permissions and the repositories are printed, never the token, which is revoked at once:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    for _ in 1; do
      [ "$(bw status | jq -r .status)" = unlocked ] || { echo "Bitwarden LOCKED: unlock it (step 2), then run this block again"; break; }
      pem="$(ls -t ~/Downloads/russetleaf-promotion.*.private-key.pem 2>/dev/null | head -n 1)"
      n="GitHub russetleaf-promotion - release environment private key"
      item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
      jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)"))' <<<"${item}"
      [ "$(jq -r '.[0].notes' <<<"${item}")" = "$(cat "${pem}")" ] && echo "note matches the key file" || echo "note DIFFERS from the key file"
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
        | curl -s -H 'Accept: application/vnd.github+json' --header @- https://api.github.com/installation/repositories \
        | jq -c '[.repositories[].full_name]'
      jq -r '.token // empty' <<<"${resp}" | sed 's/^/Authorization: Bearer /' \
        | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
    done
    unset -f b64url; unset pem n item cid iid now hp sig resp
    ```

    Expected: on a locked vault, only `Bitwarden LOCKED: unlock it (step 2), then run this block again`, and nothing else runs. Otherwise `1 item(s) named GitHub russetleaf-promotion - release environment private key`, `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`, `Key fingerprint: set`; `note matches the key file`; `{"permissions":{"contents":"write","metadata":"read","pull_requests":"write"},"repository_selection":"selected","token":"minted"}`; `["russetleaf/russetleaf-gitops"]`; then `revoked: 204`. Anything else: keep the `.pem` file, and fix the item, the App's permissions (Part 2) or its installation (Part 3) before going on.
6. **Delete the downloaded file** once the item checks out. The vault, and the environment's secret in Part 5, are its only copies:

    ```bash
    pem="$(ls -t ~/Downloads/russetleaf-promotion.*.private-key.pem 2>/dev/null | head -n 1)"
    [ -n "${pem}" ] && shred -u "${pem}" && echo "key file shredded"
    ls ~/Downloads/russetleaf-promotion.*.private-key.pem 2>/dev/null | wc -l
    ```

    Expected: `key file shredded`, then `0`.

## Part 5: The key and the client ID, in the `release` environment

The environment `release` of `russetleaf-wordpress` is created by `russetleaf-infra/envs/github` and limited to `main` (whether administrators may bypass that rule is pending the operator: spec decision 8); its secret and variable are set here, by hand. In the terminal of Part 4, where the unlock carried over; the block sets the data folder itself, and each value is checked before it is sent, since `bw` prints nothing when it is locked or in the wrong data folder:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
for _ in 1; do
  [ "$(bw status | jq -r .status)" = unlocked ] || { echo "Bitwarden LOCKED: unlock it (Part 4, step 2), then run this block again"; break; }
  item="GitHub russetleaf-promotion - release environment private key"
  cid="$(bw get item "${item}" | jq -r '.fields[] | select(.name == "Client ID") | .value')" && [ -n "${cid}" ] \
    && gh variable set PROMOTION_APP_CLIENT_ID --env release -R russetleaf/russetleaf-wordpress --body "${cid}" \
    && echo "PROMOTION_APP_CLIENT_ID set" || echo "PROMOTION_APP_CLIENT_ID NOT set"
  key="$(bw get notes "${item}")" && [ -n "${key}" ] \
    && printf '%s\n' "${key}" | gh secret set PROMOTION_APP_PRIVATE_KEY --env release -R russetleaf/russetleaf-wordpress \
    && echo "PROMOTION_APP_PRIVATE_KEY set" || echo "PROMOTION_APP_PRIVATE_KEY NOT set"
  bw lock
  gh variable list --env release -R russetleaf/russetleaf-wordpress
  gh secret list --env release -R russetleaf/russetleaf-wordpress
done
unset item cid key
```

Expected: on a locked vault, only `Bitwarden LOCKED: unlock it (Part 4, step 2), then run this block again`, and nothing else runs. Otherwise `PROMOTION_APP_CLIENT_ID set`, `PROMOTION_APP_PRIVATE_KEY set`, `Your vault is locked.`; then the variable `PROMOTION_APP_CLIENT_ID` with the Client ID, and the secret `PROMOTION_APP_PRIVATE_KEY` with today's date (GitHub never shows a secret's value). The secret is checked in use by Part 7, step 1, and by the first release in Part 8.

The `russetleaf-wordpress` pull request with the `promote` job stays open until Part 8, step 1: the branch rule is tested first (Part 7, step 2), and its merge is the release that opens the first promotion pull request.

## Part 6: Check the Slack subscriptions

The GitHub app for Slack already subscribes `#rl-deploys` to each repo's `pulls`, `releases` and `deployments` ([Slack and monitoring setup guide](slack-and-monitoring.md)). The command below is from the app's own documentation, the `integrations/slack` README: "To see the currently active filters use", followed by `/github subscribe list features`; the form of its reply is not documented and is described from the screen. The release and the merged promotion pull request reach the channel without a change; Argo CD's `on-sync-succeeded` notification reports the sync there too. In Slack, in `#rl-deploys`, send:

```text
/github subscribe list features
```

Expected: the GitHub app replies under **Subscribed to the following repositories**, listing `russetleaf/russetleaf-docs`, `russetleaf/russetleaf-gitops`, `russetleaf/russetleaf-infra` and `russetleaf/russetleaf-wordpress` (select **Show more** to see all four), each with exactly `pulls`, `releases` and `deployments`. A repo missing, or with a feature missing, is subscribed again with the two commands of that guide's Part 3, sent one at a time in `#rl-deploys`; for `russetleaf-gitops`, for example (the other repos' commands differ only in the name):

```text
/github subscribe russetleaf/russetleaf-gitops pulls releases deployments
/github unsubscribe russetleaf/russetleaf-gitops issues commits
```

Then send `/github subscribe list features` again. Expected: the repo listed with exactly `pulls`, `releases` and `deployments`.

## Part 7: Test the limits

### Step 1: The app's pull request outside the WordPress digests fails, and auto-merge works

Pending the operator: the two-line rule and the rules on every pull request are spec decisions 6 and 7, and the check's trigger is decision 5. A throwaway pull request, opened with an App token minted from the Bitwarden item, changes a file outside the two digests: `promotion-paths` must fail it, so it cannot merge. The same token enables auto-merge on it while its checks run, which shows the App's permissions cover step 5.7's auto-merge; with the check failed, auto-merge never merges it. The token is revoked at the end of the block that mints it; auto-merge, once enabled, stays on. The branch follows the naming standard's branch rule, `5.3-promotion-paths-test`.

1. **Check whether the Bitwarden CLI is unlocked:**

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    Only if it prints `Bitwarden LOCKED`, unlock it, in a block of its own, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

2. **Mint a token, open the pull request, enable auto-merge, and revoke the token.** The block stops before any `gh` call that changes `russetleaf-gitops` when the vault is locked, when the test branch is left over from an earlier run, or when no token is minted. An empty token must never reach those calls: `gh` treats an empty `GH_TOKEN` as unset and falls back to the operator's own sign-in (go-gh's `pkg/auth/auth.go` reads the variable only `if token := os.Getenv(ghToken); token != ""`), so the branch, commit and pull request would be the operator's, which `promotion-paths` passes, and auto-merge would then merge the throwaway file into `main`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    r=repos/russetleaf/russetleaf-gitops
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    for _ in 1; do
      [ "$(bw status | jq -r .status)" = unlocked ] || { echo "Bitwarden LOCKED: unlock it (step 1), then run this block again"; break; }
      echo "Bitwarden unlocked"
      if gh api "${r}/git/ref/heads/5.3-promotion-paths-test" >/dev/null 2>&1; then
        echo "branch 5.3-promotion-paths-test exists from an earlier run: clean up (step 4), then run this block again"
        break
      fi
      item="$(bw get item 'GitHub russetleaf-promotion - release environment private key')"
      cid="$(jq -r '.fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
      iid="$(jq -r '.fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
      now="$(date +%s)"
      hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
      sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.notes' <<<"${item}") | b64url)"
      tok="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
        | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
          "https://api.github.com/app/installations/${iid}/access_tokens" | jq -r '.token // empty')"
      unset item cid iid now hp sig
      [ -n "${tok}" ] || { echo "token: NONE: nothing was created; check the item (Part 4, step 5), then run this block again"; break; }
      echo "token: minted"
      base="$(GH_TOKEN="${tok}" gh api "${r}/git/ref/heads/main" --jq .object.sha)"
      GH_TOKEN="${tok}" gh api "${r}/git/refs" -f ref=refs/heads/5.3-promotion-paths-test -f sha="${base}" --jq .ref
      GH_TOKEN="${tok}" gh api -X PUT "${r}/contents/docs/promotion-paths-test.md" -f branch=5.3-promotion-paths-test \
        -f message='promotion-paths test: a file outside the WordPress digests' \
        -f content="$(printf '# Test\n\nA throwaway file for the promotion-paths test.\n' | base64 -w0)" --jq .commit.verification.verified
      pr="$(GH_TOKEN="${tok}" gh api "${r}/pulls" -f title='promotion-paths test (close without merging)' \
        -f head=5.3-promotion-paths-test -f base=main -f body='Step 5.3 test: promotion-paths must fail this pull request.' --jq .number 2>/dev/null | grep -xE '[0-9]+')"
      echo "pull request: ${pr:-NONE}"
      [ -n "${pr}" ] && GH_TOKEN="${tok}" gh api graphql -f id="$(gh api "${r}/pulls/${pr}" --jq .node_id)" \
        -f query='mutation($id: ID!) { enablePullRequestAutoMerge(input: {pullRequestId: $id, mergeMethod: SQUASH}) { pullRequest { autoMergeRequest { enabledAt } } } }' \
        --jq '.data.enablePullRequestAutoMerge.pullRequest.autoMergeRequest.enabledAt // "auto-merge NOT enabled"'
      printf 'Authorization: Bearer %s\n' "${tok}" \
        | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
    done
    unset -f b64url; unset tok r base pr item cid iid now hp sig
    ```

    Expected: `Bitwarden unlocked`; `token: minted`; `refs/heads/5.3-promotion-paths-test`; `true` (GitHub signed the App's commit); `pull request: <number>`; a timestamp, the time auto-merge was enabled, which shows the App can enable auto-merge; then `revoked: 204`. Each stop changes nothing on GitHub: `Bitwarden LOCKED: …` alone (unlock, step 1), `Bitwarden unlocked` then `branch 5.3-promotion-paths-test exists from an earlier run: …` (run step 4, which removes the branch with or without its pull request, then this block again), or `Bitwarden unlocked` then `token: NONE: …` (the item or the App's installation is wrong: Part 4, step 5 shows which). `pull request: NONE` after a minted token means the branch was made but no pull request opened: run step 4, then this block again.

    Only if the auto-merge line is an error or `auto-merge NOT enabled`: record GitHub's message, since step 5.7's auto-merge then needs a permission the App lacks, added before step 5.7. GitHub's auto-merge page names no App permission ("People with write permissions to a repository can enable auto-merge for a pull request"), so the permission to add is the one GitHub's message names. Profile picture → **Your organizations** → **Settings** next to `russetleaf` → **Developer settings** → **GitHub Apps** → **Edit** next to `russetleaf-promotion` → **Permissions & events** in the left sidebar → the menu of the permission GitHub's message names → **Save changes**. GitHub then emails each organization owner, the operator included, that the App asks for new permissions ("GitHub will send an email to each organization owner or user, notifying them of the request to update the app's permissions"); the installation keeps its old permissions until the owner approves. To approve: the organization's **Settings** → **Third-party Access** → **GitHub Apps** → **Configure** next to `russetleaf-promotion`. GitHub does not document the approval page for an organization's installation, or its button: the page is recognized by listing `russetleaf-promotion`'s requested permissions, the new one among them, above the installation's settings, and its button is the one that accepts the requested permissions; record its exact label in this guide. Then run this block again, after closing the pull request (step 4). <!-- style: allow -->
3. **Wait for the checks:**

    ```bash
    for _ in 1; do
      pr="$(gh pr list -R russetleaf/russetleaf-gitops --head 5.3-promotion-paths-test --json number --jq '.[0].number // empty')"
      echo "pull request: ${pr:-NONE}"
      [ -n "${pr}" ] || break
      for i in $(seq 1 30); do
        n="$(gh pr checks "${pr}" -R russetleaf/russetleaf-gitops --json name --jq '[.[] | select(.name == "promotion-paths")] | length' 2>/dev/null)"
        [ "${n:-0}" -gt 0 ] && break
        sleep 10
      done
      echo "promotion-paths registered: ${n:-0}"
      gh pr checks "${pr}" -R russetleaf/russetleaf-gitops --watch --required 2>&1 | grep -E 'promotion-paths'
      gh pr view "${pr}" -R russetleaf/russetleaf-gitops --json state,autoMergeRequest --jq '"\(.state), auto-merge: \(if .autoMergeRequest then "on" else "off" end)"'
      gh run view -R russetleaf/russetleaf-gitops --log-failed \
        "$(gh run list -R russetleaf/russetleaf-gitops --workflow promotion-paths.yml --branch 5.3-promotion-paths-test --limit 1 --json databaseId --jq '.[0].databaseId')" \
        2>&1 | grep -E 'promotion-paths:|may change only'
    done
    ```

    Expected: `pull request: <number>`, the one step 2 opened (`pull request: NONE` ends the block: step 2 opened none); `promotion-paths registered: 1` (right after a pull request opens, `gh pr checks` can report no checks yet, hence the wait); several `promotion-paths` lines, since `gh pr checks --watch` writing to a pipe prints its table again at each refresh, the last with `fail`: while the check runs, lines with `pending` come first; when it has already finished at the first poll, the output is two `fail` lines and no `pending` (in `gh`'s source, the refresh prints only while a check is pending, and the table is printed once more after the loop); `OPEN, auto-merge: on`; and the check's log naming `docs/promotion-paths-test.md`, which the App may not change, and `1 problem(s)`. If the pull request is `MERGED`, the check failed open: revert the merge through a pull request, and stop until `promotion-paths` is fixed.
4. **Clean up,** with the operator's own `gh`, then lock the vault (the token was revoked in step 2):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    pr="$(gh pr list -R russetleaf/russetleaf-gitops --head 5.3-promotion-paths-test --json number --jq '.[0].number // empty')"
    echo "pull request: ${pr:-NONE}"
    [ -n "${pr}" ] && gh pr merge "${pr}" -R russetleaf/russetleaf-gitops --disable-auto
    [ -n "${pr}" ] && gh pr close "${pr}" -R russetleaf/russetleaf-gitops --delete-branch
    gh api repos/russetleaf/russetleaf-gitops/git/ref/heads/5.3-promotion-paths-test >/dev/null 2>&1 \
      && gh api -X DELETE repos/russetleaf/russetleaf-gitops/git/refs/heads/5.3-promotion-paths-test && echo "leftover branch deleted"
    gh api repos/russetleaf/russetleaf-gitops/git/ref/heads/5.3-promotion-paths-test >/dev/null 2>&1 && echo "branch: still there" || echo "branch: gone"
    bw lock
    ```

    Expected: `pull request: <number>`; GitHub reports auto-merge disabled, then the pull request closed and the branch deleted; `branch: gone`; `Your vault is locked.` After a run of step 2 that stopped with `pull request: NONE`, the output is `pull request: NONE`, `leftover branch deleted`, `branch: gone` and `Your vault is locked.`

### Step 2: A run from another branch cannot read the environment's secret

The environment allows only `main`. A job on any other branch that names it must be stopped before it starts, also with `deployment: false`. GitHub's ["Control deployments"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/control-deployments) page covers this only implicitly: of `deployment: false` it says "The job has full access to environment secrets and variables", and lists among its uses "**Access control**—restrict which branches can use certain secrets via environment branch policies, without deployment tracking"; its table of protection rules does not list branch policies. This step tests it before any release can use the key. The test pushes a branch with a throwaway workflow that names the environment, and deletes it afterwards; the workflow is never merged.

1. **Check the clone** (each block of this step enters the clone itself, since a `cd` does not outlast its block in a hand-off):

    ```bash
    cd ~/GitHub/russetleaf-wordpress
    git status --short | wc -l
    git branch --show-current
    ```

    Expected: `0` and `main`. With local changes or another branch, stop and commit or switch first.
2. **Make the test branch,** in the clone; the pull goes over SSH and asks for a YubiKey touch (no PIN):

    ```bash
    cd ~/GitHub/russetleaf-wordpress
    git pull --ff-only
    git switch -c 5.3-release-environment-test
    cat > .github/workflows/release-environment-test.yml <<'EOF'
    # Step 5.3's throwaway test: a job on a branch other than main must not start in the
    # release environment. Never merged; the branch is deleted after the test.
    name: release-environment-test
    on:
      push:
        branches: [5.3-release-environment-test]
    permissions:
      contents: read
    jobs:
      read-secret:
        runs-on: ubuntu-24.04
        timeout-minutes: 5
        environment:
          name: release
          deployment: false
        steps:
          - name: Is the key readable?
            env:
              KEY: ${{ secrets.PROMOTION_APP_PRIVATE_KEY }}
            run: if [ -n "${KEY}" ]; then echo "secret READABLE"; else echo "secret empty"; fi
    EOF
    git add .github/workflows/release-environment-test.yml
    git diff --cached --name-only
    ```

    Expected: `Switched to a new branch '5.3-release-environment-test'`, then `.github/workflows/release-environment-test.yml` alone.

    Then commit, in a block of its own, since the commit is signed and asks for the signing key's passphrase, from the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key` (the pre-commit hooks run first):

    ```bash
    cd ~/GitHub/russetleaf-wordpress
    git commit -m "Step 5.3 test: the release environment refuses other branches (never merged)"
    ```

    Then push, which asks for a YubiKey touch (no PIN):

    ```bash
    cd ~/GitHub/russetleaf-wordpress
    git push -u origin 5.3-release-environment-test
    ```

    Expected: the commit's summary line, then the push's `* [new branch]      5.3-release-environment-test -> 5.3-release-environment-test`.

3. **Read the run's result:**

    ```bash
    id=""
    for i in $(seq 1 30); do
      id="$(gh run list -R russetleaf/russetleaf-wordpress --workflow release-environment-test.yml --branch 5.3-release-environment-test --limit 1 --json databaseId --jq '.[0].databaseId // empty')"
      [ -n "${id}" ] && break
      sleep 10
    done
    echo "run: ${id:-NONE}"
    gh run watch "${id}" -R russetleaf/russetleaf-wordpress --exit-status >/dev/null 2>&1; echo "run exit: $?"
    gh run view "${id}" -R russetleaf/russetleaf-wordpress 2>&1 | grep -iE 'not allowed to deploy|protection rules|secret'
    gh run view "${id}" -R russetleaf/russetleaf-wordpress --log 2>/dev/null | grep -E 'secret (READABLE|empty)' || echo "no step ran"
    ```

    Expected: `run: <number>`; a non-zero `run exit`; an annotation saying the branch is not allowed to deploy to `release` because of the environment's protection rules (the wording is not in GitHub's documentation, only in a GitHub Community forum post, so any annotation that refuses the branch counts); then `no step ran`. `run: NONE` after five minutes means the workflow did not start: check the branch on GitHub before deleting it. If `secret READABLE` or `secret empty` is printed, the job started on another branch: the branch rule does not hold with `deployment: false`, which is a finding for the operator before any release runs.
4. **Delete the test branch;** the push asks for a YubiKey touch (no PIN):

    ```bash
    cd ~/GitHub/russetleaf-wordpress
    git switch main
    git push origin --delete 5.3-release-environment-test
    git branch -D 5.3-release-environment-test
    git status --short | wc -l
    ```

    Expected: the remote branch deleted, `Deleted branch 5.3-release-environment-test`, and `0`.

## Part 8: The first promotion

The step's test ([step 5.3](../plan.md#step-53-image-promotion)). The trivial change is the merge of step 5.3's `russetleaf-wordpress` pull request: it changes only the release workflow, so the release it publishes differs from the running site only in its build. One promotion pull request is open at a time: the check below stops if another is open. Pending the operator: the `promote/wordpress-` branch names below assume spec decision 11's A or C; with B they become `agent/promote/wordpress-`.

1. **Check the state, then merge the `russetleaf-wordpress` pull request** with the `promote` job (from the branch `prep-5.3-image-promotion`). Read-only first:

    ```bash
    gh pr list -R russetleaf/russetleaf-gitops --state open --limit 100 --json number,headRefName \
      --jq '[.[] | select(.headRefName | startswith("promote/wordpress-"))] | length'
    kubectl config current-context
    gh api /orgs/russetleaf/packages/container/russetleaf-wordpress --jq .visibility 2>/dev/null | grep -xE 'public|private|internal' || echo "visibility: not readable"
    (cd ~/GitHub/russetleaf-wordpress && mise trust --show)
    wpr="$(gh pr list -R russetleaf/russetleaf-wordpress --head prep-5.3-image-promotion --json number --jq '.[0].number // empty')"
    echo "pull request: ${wpr:-NONE}"
    gh pr checks "${wpr}" -R russetleaf/russetleaf-wordpress --required >/dev/null 2>&1; echo "required checks exit: $?"
    ```

    Expected: `0` (no promotion pull request open; otherwise merge or close it first); `admin@rl-onprem` (otherwise `kubectl config use-context admin@rl-onprem`); `public` (otherwise stop: the package's visibility is step 5.1's, and `cosign verify` below would need a GHCR sign-in; `visibility: not readable` means the `read:packages` scope is missing: Part 1; pending the operator: spec decision 10); `~/GitHub/russetleaf-wordpress: trusted` or `~/GitHub/russetleaf-wordpress: untrusted (trust not needed)` (step 2 runs `cosign` through `mise exec` in that clone; mise's page says "Commands that run project code (`mise run`, the `mise <task>` shorthand, `mise install`, `mise exec`, `mise watch`, and `mise daemons start|restart|register`) trust their active config automatically", and that a file holding only plain `[tools]` versions "does not need trust unless paranoid mode is on", [mise trust](https://mise.jdx.dev/cli/trust.html); either answer is fine. The path may be the folder or the `.mise.toml` file, and parent folders may add lines, depending on mise's version: the screen decides. Only `untrusted` with no note is a problem: run `(cd ~/GitHub/russetleaf-wordpress && mise trust)` and this check again); `pull request: <number>`; `required checks exit: 0`. Then merge it and note its merge commit:

    ```bash
    msha=""
    for _ in 1; do
      wpr="$(gh pr list -R russetleaf/russetleaf-wordpress --head prep-5.3-image-promotion --json number --jq '.[0].number // empty')"
      [ -n "${wpr}" ] || { echo "pull request: NONE"; break; }
      gh pr merge "${wpr}" -R russetleaf/russetleaf-wordpress --squash
      for i in $(seq 1 30); do
        msha="$(gh pr view "${wpr}" -R russetleaf/russetleaf-wordpress --json mergeCommit --jq '.mergeCommit.oid // empty' 2>/dev/null)"
        [[ "${msha}" =~ ^[0-9a-f]{40}$ ]] && break
        msha=""
        sleep 10
      done
    done
    echo "merge commit: ${msha:-NONE}"
    ```

    Expected: GitHub reports the pull request merged; `merge commit: <40 hexadecimal characters>`. `pull request: NONE` means no open pull request from `prep-5.3-image-promotion`: nothing is merged; look at the pull requests on GitHub. `merge commit: NONE` after five minutes: stop, and do not go on to step 2, which would have no commit to match the release run against; look at the pull request on GitHub.
2. **Follow the release:** the release is found by its run, whose address the release notes give under **Build**, never as the latest release, since the weekly rebuild shares the release workflow's queue and can publish a later one:

    ```bash
    wpr="$(gh pr list -R russetleaf/russetleaf-wordpress --head prep-5.3-image-promotion --state merged --json number --jq '.[0].number // empty')"
    msha="$(gh pr view "${wpr}" -R russetleaf/russetleaf-wordpress --json mergeCommit --jq '.mergeCommit.oid // empty' 2>/dev/null)"
    [[ "${msha}" =~ ^[0-9a-f]{40}$ ]] || msha=""
    echo "merge commit: ${msha:-NONE}"
    id=""
    for i in $(seq 1 30); do
      [ -n "${msha}" ] || break
      id="$(gh run list -R russetleaf/russetleaf-wordpress --workflow release.yml --commit "${msha}" --limit 1 --json databaseId --jq '.[0].databaseId // empty')"
      [ -n "${id}" ] && break
      sleep 10
    done
    echo "release run: ${id:-NONE}"
    [ -n "${id}" ] && { gh run watch "${id}" -R russetleaf/russetleaf-wordpress --exit-status >/dev/null 2>&1; echo "release run exit: $?"; }
    tag="$([ -n "${id}" ] && gh api repos/russetleaf/russetleaf-wordpress/releases \
      --jq ".[] | select(.body | split(\"\n\") | any(. == \"- **Build:** https://github.com/russetleaf/russetleaf-wordpress/actions/runs/${id}\")) | .tag_name" | head -n 1)"
    digest="$([ -n "${tag}" ] && gh release view "${tag}" -R russetleaf/russetleaf-wordpress --json body --jq .body | grep -oE 'russetleaf-wordpress@sha256:[0-9a-f]{64}' | head -n 1 | cut -d@ -f2)"
    echo "release ${tag:-NONE}, image ${digest:-NONE}"
    # cosign at the version russetleaf-wordpress pins, through mise in that clone. The
    # repository flag matches Fulcio's extension `1.3.6.1.4.1.57264.1.5`, which Fulcio marks
    # deprecated; if a later Fulcio stops issuing it, this check fails closed.
    [ -n "${digest}" ] && (cd ~/GitHub/russetleaf-wordpress && mise exec -- cosign verify \
      --certificate-identity https://github.com/russetleaf/russetleaf-wordpress/.github/workflows/build.yml@refs/heads/main \
      --certificate-oidc-issuer https://token.actions.githubusercontent.com \
      --certificate-github-workflow-repository russetleaf/russetleaf-wordpress \
      "ghcr.io/russetleaf/russetleaf-wordpress@${digest}") >/dev/null && echo "image signature: verified"
    ```

    Expected: `merge commit: <40 hexadecimal characters>`; `release run: <number>` (the run of the merge commit, never an earlier one); `release run exit: 0`; the release's tag (the release whose notes name that run under **Build**) and its image digest; `image signature: verified`. A `NONE` anywhere: stop and look at the run on GitHub.
3. **Check the promotion pull request:**

    ```bash
    for _ in 1; do
      wpr="$(gh pr list -R russetleaf/russetleaf-wordpress --head prep-5.3-image-promotion --state merged --json number --jq '.[0].number // empty')"
      msha="$(gh pr view "${wpr}" -R russetleaf/russetleaf-wordpress --json mergeCommit --jq '.mergeCommit.oid // empty' 2>/dev/null)"
      [[ "${msha}" =~ ^[0-9a-f]{40}$ ]] || { echo "merge commit: NONE"; break; }
      pr="" head=""
      for i in $(seq 1 30); do
        read -r pr head < <(gh pr list -R russetleaf/russetleaf-gitops --state open --limit 100 --json number,headRefName \
          --jq '[.[] | select(.headRefName | startswith("promote/wordpress-"))] | .[0] // empty | "\(.number) \(.headRefName)"')
        [[ "${head}" == promote/wordpress-?* ]] && break
        pr="" head=""
        sleep 10
      done
      [ -n "${head}" ] || { echo "promotion PR: NONE"; break; }
      tag="${head#promote/wordpress-}"
      gh release view "${tag}" -R russetleaf/russetleaf-wordpress --json body --jq .body | grep -qxF -- "- **Commit:** ${msha}" \
        && echo "release ${tag}: built from the merge commit" || echo "release ${tag}: NOT built from the merge commit"
      gh pr view "${pr}" -R russetleaf/russetleaf-gitops --json title,author,files --jq '.title, .author.login, (.files[].path)'
      sha="$(gh pr view "${pr}" -R russetleaf/russetleaf-gitops --json commits --jq '.commits[-1].oid')"
      gh api "repos/russetleaf/russetleaf-gitops/commits/${sha}" --jq '"verified: \(.commit.verification.verified)"'
      gh pr diff "${pr}" -R russetleaf/russetleaf-gitops | grep -E '^[-+] ' | grep -c sha256
      for i in $(seq 1 30); do
        n="$(gh pr checks "${pr}" -R russetleaf/russetleaf-gitops --json name --jq '[.[] | select(.name == "promotion-paths")] | length' 2>/dev/null)"
        [ "${n:-0}" -gt 0 ] && break
        sleep 10
      done
      gh pr checks "${pr}" -R russetleaf/russetleaf-gitops --watch --required >/dev/null 2>&1; echo "required checks exit: $?"
    done
    ```

    Expected: `merge commit: NONE` or `promotion PR: NONE` stops the block with nothing else checked: look at the merged pull request, or wait and run the block again (it waits up to five minutes for the release run's promote job to open the pull request; the pull requests are listed and filtered by branch name rather than searched, since GitHub's search documents `head:` only as matching "branch names beginning with the word", and an empty result is never read as the latest release). Otherwise `release <tag>: built from the merge commit`, with step 2's tag (the release notes' **Commit** line is the merge commit; only one promotion pull request is open, as step 1 checked, and the weekly rebuild never promotes, pending the operator: spec decision 9); `Promote russetleaf-wordpress <tag>`; the author `app/russetleaf-promotion` (the form `gh` gives an App; not in GitHub's documentation); the files `apps/wordpress/overlays/onprem/values.yaml` and `bootstrap/onprem/wordpress.yaml`; `verified: true`; `4` (each digest's old and new line); `required checks exit: 0`. On GitHub, the pull request's body has the **Change** section filled in, with links to the release notes and the transparency-log entries.
4. **Merge it** after reading its body on GitHub:

    ```bash
    pr="$(gh pr list -R russetleaf/russetleaf-gitops --state open --limit 100 --json number,headRefName \
      --jq '[.[] | select(.headRefName | startswith("promote/wordpress-"))] | .[0].number // empty')"
    echo "pull request: ${pr:-NONE}"
    [ -n "${pr}" ] && gh pr merge "${pr}" -R russetleaf/russetleaf-gitops --squash
    ```

    Expected: `pull request: <number>`, the one step 3 checked; GitHub reports it merged.
5. **Check the rollout,** with the tunnel up:

    ```bash
    for _ in 1; do
      pr="" head=""
      read -r pr head < <(gh pr list -R russetleaf/russetleaf-gitops --state merged --limit 100 --json number,headRefName,mergedAt \
        --jq '[.[] | select(.headRefName | startswith("promote/wordpress-"))] | sort_by(.mergedAt) | last // empty | "\(.number) \(.headRefName)"')
      [[ "${head}" == promote/wordpress-?* ]] || { echo "promotion PR: NONE"; break; }
      digest="$(gh release view "${head#promote/wordpress-}" -R russetleaf/russetleaf-wordpress --json body --jq .body | grep -oE 'russetleaf-wordpress@sha256:[0-9a-f]{64}' | head -n 1 | cut -d@ -f2)"
      echo "promotion: ${pr}, image ${digest:-NONE}"
      [ -n "${digest}" ] || break
      nmcli connection up rl-onprem-vpn >/dev/null && echo "tunnel: up"
      kubectl -n wordpress rollout status deploy/wordpress --timeout=15m
      kubectl -n wordpress get deploy wordpress -o jsonpath='{.spec.template.spec.containers[?(@.name=="wordpress")].image}{"\n"}' \
        | grep -q "${digest}" && echo "deployment runs ${digest}" || echo "deployment does NOT run ${digest}"
    done
    ```

    Expected: `promotion PR: NONE` or `image NONE` stops the block before the cluster is read: look at the merged pull request on GitHub, and run the block again. Otherwise `promotion: <number>, image sha256:…` (the newest merged promotion, step 4's); `tunnel: up`; the rollout status ending `successfully rolled out` (Argo CD syncs within about three minutes of the merge); `deployment runs sha256:…`.
6. **Check `#rl-deploys`** in Slack. Expected: the GitHub app's posts for the release `<tag>` of `russetleaf/russetleaf-wordpress` and for the merged pull request `Promote russetleaf-wordpress <tag>`, and Argo CD's notification that the Application `wordpress` synced.
7. **Record the verification** on the merged pull request, as its **Verified** line asks:

    ```bash
    for _ in 1; do
      pr="" head=""
      read -r pr head < <(gh pr list -R russetleaf/russetleaf-gitops --state merged --limit 100 --json number,headRefName,mergedAt \
        --jq '[.[] | select(.headRefName | startswith("promote/wordpress-"))] | sort_by(.mergedAt) | last // empty | "\(.number) \(.headRefName)"')
      [[ "${head}" == promote/wordpress-?* ]] || { echo "promotion PR: NONE"; break; }
      digest="$(gh release view "${head#promote/wordpress-}" -R russetleaf/russetleaf-wordpress --json body --jq .body | grep -oE 'russetleaf-wordpress@sha256:[0-9a-f]{64}' | head -n 1 | cut -d@ -f2)"
      echo "promotion: ${pr}, image ${digest:-NONE}"
      [ -n "${digest}" ] && gh pr comment "${pr}" -R russetleaf/russetleaf-gitops \
        --body "Verified: the Deployment wordpress runs ${digest}, and #rl-deploys shows the sync."
    done
    ```

    Expected: `promotion: <number>, image sha256:…`, then the comment's address on GitHub. `promotion PR: NONE` or `image NONE` posts nothing: look at the merged pull request on GitHub, and run the block again.

## Last: sign `gh` out

At the end of the sitting, and before leaving the `rl-operator` terminal for a break, sign `gh` out, so nothing is stored ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 11, answered D). The next sitting starts again at Part 1, step 2.

1. **Sign out,** in the `rl-operator` terminal; this revokes the token on GitHub:

    ```bash
    gh auth logout --hostname github.com --user "$(gh api user --jq .login)"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login (on screen; not in the manual). If the command exits with an error instead, the token was not revoked and is still stored: if revocation fails, `gh` keeps the local credentials so the logout can be retried ([`gh auth logout`](https://cli.github.com/manual/gh_auth_logout)). Check the network and run the block again; do not use `--no-revoke`, and do not type `exit` until this step succeeds.

2. **Check that nothing is stored,** in the `rl-operator` terminal; no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "gh file: token LEFT"; else echo "gh file: no token"; fi
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` (an on-screen check: the manual does not give this text), and `gh file: no token`. If a token is left, run step 1 again. Then type `exit`. **Expected:** the prompt returns to the operator's own account.

## Checks

- [ ] The organization's **Settings** → **Third-party Access** → **GitHub Apps** lists `russetleaf-promotion`, and **Configure** next to it shows it installed on `russetleaf-gitops` only, with only the permissions in Part 2 (Part 4's token check printed them).
- [ ] The Bitwarden item `GitHub russetleaf-promotion - release environment private key` is found and works (Part 4), and no `.pem` file for the App is left in `~/Downloads`.
- [ ] `gh secret list --env release -R russetleaf/russetleaf-wordpress` lists `PROMOTION_APP_PRIVATE_KEY`, `gh variable list --env release -R russetleaf/russetleaf-wordpress` lists `PROMOTION_APP_CLIENT_ID`, and the environment's deployment branch policies are `main` alone (Part 1).
- [ ] A pull request of the App that changes a file outside the WordPress digests fails `promotion-paths` and does not merge, and auto-merge enabled with an App token succeeded (Part 7, step 1).
- [ ] A run from another branch cannot read the environment's secret (Part 7, step 2).
- [ ] The merge of step 5.3's `russetleaf-wordpress` pull request produced a release whose image `cosign verify` accepts, and a promotion pull request that changes only the two digests, with a commit GitHub shows as **Verified**; merging it rolled out the new image, and `#rl-deploys` shows the release, the merged pull request and the sync (Part 8).

## If something goes wrong

- **The `promote` job's token step fails** ("A JSON web token could not be decoded" or "Not Found"): the key or the Client ID in the environment is wrong, or the App is not installed on `russetleaf-gitops`. Check the key's fingerprint against GitHub's list (Part 4, step 3), set the secret and the variable again (Part 5), and check the installation (Part 3).
- **The `promote` job stops at `Check the App's key and Client ID are set`** (`PROMOTION_APP_PRIVATE_KEY or PROMOTION_APP_CLIENT_ID is not set in the release environment`): the secret or the variable is missing from the environment. Set both again (Part 5) and run the failed job again. The step exists because `create-github-app-token` v3.5.0 does not stop on an empty key.
- **`cosign verify` fails with an error about the certificate's GitHub workflow repository** while the identity is right: Fulcio may have stopped issuing its deprecated extension `1.3.6.1.4.1.57264.1.5` ("GitHub Workflow specific OID extensions have been deprecated in favor of provider generic extensions", [Fulcio's OID list](https://github.com/sigstore/fulcio/blob/main/docs/oid-info.md)). The check then fails closed; stop and bring it to the operator, since replacing the flag changes the promote job and step 6.1's admission policy together.
- **The `promote` job says the branch already exists:** a promotion of the same version was opened before (a run started again). Close the old pull request with `--delete-branch` if it is not wanted, then run the failed job again.
- **The promotion pull request waits for `promotion-paths`, which never runs:** the workflow is not on `russetleaf-gitops`' `main`, or was renamed. Check `.github/workflows/promotion-paths.yml` on `main`, and the check's name in `russetleaf-infra/envs/github/rulesets.tf`.
- **`promotion-paths` fails a promotion pull request:** read the check's log. A change to `apps/wordpress/overlays/onprem/values.yaml` or `bootstrap/onprem/wordpress.yaml` that moved the digest's line (a new key before it, another `digest` in the `image` block) means the `promote` job and the check must be updated together; never merge such a pull request by hand.
- **The key may have leaked:** replace it at once, as in the [credential leak runbook](../../runbooks/credential-leak.md#promotion-app-private-keys).

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitHub: ["Registering a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), checked 2026-12-27 (by the verifier, for the spec)
- GitHub: ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) (the PEM file, the fingerprint, up to 25 keys), checked 2026-12-27 (by the verifier, for the spec)
- GitHub: ["Installing your own GitHub App"](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app), checked 2026-12-27 (by the verifier, for the spec)
- GitHub: ["actions/create-github-app-token"](https://github.com/actions/create-github-app-token) v3.5.0 (`client-id`, `owner`, `repositories`, `permission-*`), checked 2026-12-27 (by the verifier, for the spec)
- GitHub: ["Control deployments"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/control-deployments) (`deployment: false`: "The job has full access to environment secrets and variables"; "**Access control**—restrict which branches can use certain secrets via environment branch policies, without deployment tracking"; required reviewers and wait timers still apply), checked 2026-12-28
- GitHub: ["integrations/slack" README](https://github.com/integrations/slack) ("To see the currently active filters use", followed by `/github subscribe list features`), checked 2026-12-28
- Sigstore: ["Fulcio OID information"](https://github.com/sigstore/fulcio/blob/main/docs/oid-info.md) (the GitHub workflow extensions, `1.3.6.1.4.1.57264.1.5` among them, deprecated), checked 2026-12-28
- GitHub: ["Permissions required for GitHub Apps"](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps) (the **Environments** permission for environment variables, which the OpenTofu Apps do not hold, so the variable is set by hand), checked 2026-12-28
- GitHub: ["Automatically merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/automatically-merging-a-pull-request) ("People with write permissions to a repository can enable auto-merge"; the page names no GitHub App permission, hence the test in Part 7), checked 2026-12-28
- GitHub: ["Using GitHub in Slack"](https://docs.github.com/en/integrations/how-tos/slack/use-github-in-slack) (`/github subscribe list`, "Lists all repositories the channel is subscribed to"), checked 2026-12-28
