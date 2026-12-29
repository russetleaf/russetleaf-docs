# Setup guide: the DMARC reports OAuth client

The step-by-step procedure for the Internal OAuth client `rl-onprem-dmarc-reports` and the refresh token that parsedmarc and the Google Workspace audit job run with (Phase 1 [step 7.16](../plan.md#step-716-mail-and-identity-monitoring)): the client in the Google Cloud project `russetleaf`, trusted under the Admin console's API controls, a one-time consent by the reports mailbox `russetleaf-dmarc-reports@russetleaf.dev` for exactly two scopes, `https://www.googleapis.com/auth/gmail.modify` and `https://www.googleapis.com/auth/admin.reports.audit.readonly`, the token in Bitwarden, a test call to each API, and the token in the two Secrets Manager entries that External Secrets syncs into the cluster. There is no service account, no domain-wide delegation and no key ([step 7.16 spec](../../specs/phase-1/7.16-mail-and-identity-monitoring.md), decision 3 D). Use it at step 7.16's build, and again whenever the token must be replaced (a password change on the reports mailbox, a revoked or leaked token).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

> [!IMPORTANT]
> Written on 2026-12-29 ahead of the build, from Google's pages listed under [References](#references); the verifier checks every click path, label and command against them before the guide is handed to the operator. Google does not document the consent screen's buttons, the console's confirmation after an API is enabled, or whether the Reports API counts as a restricted service under the API controls; those steps say so, and the screen is the final check. Part 4's tool, `google-oauthlib-tool`, waits on the operator's answer to the [step 7.16 spec](../../specs/phase-1/7.16-mail-and-identity-monitoring.md)'s decision 6.

## Before starting

Have these ready:

- **The reports mailbox** `russetleaf-dmarc-reports@russetleaf.dev`, created with its own [account password](account-sign-in.md#generated-passwords-and-passphrases) in the Bitwarden item `Google Workspace russetleaf - russetleaf-dmarc-reports login` (the item's name follows the naming standard's `<provider> <account> - <purpose>` rule for Bitwarden items, [naming standard](../../standards/naming.md#bitwarden)), both YubiKeys registered for its sign-in, the only member of the group `dmarc-reports`, and holding the custom admin role with only the **Reports** privilege (step 7.16 decision 2 C). Part 1 checks each of these and stops if one is missing.
- **The super administrator** `<name>-admin@russetleaf.dev`, with its Bitwarden item `Google Workspace russetleaf - super admin login`, for the Admin console and the Google Cloud console.
- **Both YubiKeys** (`yubikey-primary` and `yubikey-backup`), with their FIDO2 PINs in the Bitwarden item `YubiKeys - PINs`.
- **The Bitwarden desktop app,** unlocked on the project's account, and the CLI in the project's data folder ([workstation Bitwarden setup guide](workstation-bitwarden.md#part-2-the-cli)).
- **The two Secrets Manager entries** `rl/onprem/dmarc/reports-mailbox-token` and `rl/onprem/workspace-audit/reports-mailbox-token`, created by `envs/onprem` in `russetleaf-infra` (`secrets.tf`), with no value yet; Part 7 checks they exist.
- **Firefox,** for the private windows, and **uv**, both installed by the [workstation setup script](../plan.md#1-run-the-setup-script).

Every terminal block below sets the variables it needs itself. The blocks that only read are safe to repeat.

## Part 1: Check the reports mailbox (read-only)

1. **Open the Admin console as the super administrator:** open a new private window in Firefox (**☰ → New private window**), go to `https://admin.google.com` and sign in as `<name>-admin@russetleaf.dev`. Google asks, in order, for the address, the password (the **Password** of the Bitwarden item `Google Workspace russetleaf - super admin login`, copied from the desktop app), then a touch of `yubikey-primary` and, if Firefox asks for the security key's PIN, the primary YubiKey's FIDO2 PIN from the Bitwarden item `YubiKeys - PINs`. **Expected:** the Admin console's home page, with `<name>-admin@russetleaf.dev` behind the profile picture at the top right.
2. **The account and its role:** **Menu → Directory → Users**, then select `russetleaf-dmarc-reports@russetleaf.dev` in the list. On its account page, open **Admin roles and privileges**. **Expected:** exactly one role, a custom role, and, opened from **Menu → Account → Admin roles** → that role → **Privileges**, only **Reports** under **Admin settings privileges** and nothing else. If the account is missing, has no role or has more than **Reports**, stop: the reports mailbox is set up first (step 7.16's Workspace task).
3. **The group:** **Menu → Directory → Groups** → `dmarc-reports` → **Members**. **Expected:** `russetleaf-dmarc-reports@russetleaf.dev` listed. If not, stop as in step 2.
4. **Trusted internal apps** (the setting [Cloudflare Zero Trust setup guide](cloudflare-zero-trust.md), Part 5, step 9, turned on): **Menu → Security → Access and data control → API controls**, click **Settings** to expand the settings group. **Expected:** under **Internal apps**, the box **Trust internal apps** checked ("This allows internal apps built by your organization to access restricted Google Workspace APIs"). If it is not, check it and click **Save**; the box shows checked once saved, and Google says "Changes can take up to 24 hours but typically happen more quickly."

Keep this window open for Part 3.

## Part 2: Create the OAuth client

1. **Open the Google Cloud console in the same window:** go to `https://console.cloud.google.com`, still signed in as `<name>-admin@russetleaf.dev`. In the project picker at the top, select `russetleaf`. **Expected:** `russetleaf` shown in the picker. If the picker does not list it, stop: the project is created by the [Cloudflare Zero Trust setup guide](cloudflare-zero-trust.md), Part 5, step 5.
2. **Enable the two APIs:** **Menu → APIs & Services → Library**. Search for `Gmail API`, select it, and select **Enable**. Return to **Library**, search for `Admin SDK API`, select it, and select **Enable**. Google documents only the **Enable** button; once an API is enabled, its page shows that it is enabled and offers **Manage** in place of **Enable**. **Expected:** both APIs listed under **Menu → APIs & Services → Enabled APIs & services**. An API already enabled shows **Manage** at once; leave it.
3. **Check the consent screen's audience:** **Menu → Google Auth platform → Audience**. **Expected:** **User Type** **Internal**, set when the consent screen was branded (Cloudflare Zero Trust setup guide, Part 5, step 6). Internal limits the client to the organization's own accounts; if it shows **External**, stop and bring it to the operator.
4. **Create the client:** **Menu → Google Auth platform → Clients**, then **Create Client**. Set **Application type** to **Desktop app** and **Name** to `rl-onprem-dmarc-reports` ([naming standard](../../standards/naming.md#google-workspace): OAuth clients are `rl-<site>-<app>`). Leave **Use this client for an AI-powered agent** cleared. Select **Create**. **Expected:** a dialog showing the **Client ID** and the **Client secret**, each with a copy button. Google shows the full secret only "once, at the time of its creation", so do not close the dialog before the next step; do not download the JSON file, since Part 4 builds the file it needs from Bitwarden.
5. **Save the client in Bitwarden at once:** in the desktop app, **+ Add**, then **Login**:
    - **Name:** `Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client`
    - **Username:** the **Client ID**, with its copy button
    - **Password:** the **Client secret**, with its copy button
    - **Notes:** `Google Cloud project russetleaf; Desktop app client for parsedmarc and the Workspace audit job (step 7.16); refresh token in the field "refresh token"`

    Select **Save** in Bitwarden, then close Google's dialog. Google does not document this dialog or its buttons; its close button is the one at the bottom right of the dialog, below the secret, labeled **OK** or **Close** on the screen (not **Download JSON**). **Expected:** the client `rl-onprem-dmarc-reports` listed under **OAuth 2.0 Client IDs**, of type **Desktop**.
6. **Check the item is found** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)). In a terminal, check the CLI first, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:`: the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client'
    bw sync
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end)")'
    ```

    Expected: `Syncing complete.`, `1 item(s) named Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client`, then `username: set; password: set; notes: set`. `0 item(s)` means the name differs or the item was saved in another account; `2 item(s)` means a duplicate: fix it in the desktop app before going on. The item **works** when Part 4's consent, which reads the client ID and secret from it, succeeds; Part 5 then checks the whole item, refresh token included.

## Part 3: Trust the client under the API controls

Back in the Admin console tab of the same private window, still signed in as the super administrator. The path is Google's ([control which apps access Google Workspace data](https://knowledge.workspace.google.com/admin/apps/control-which-apps-access-google-workspace-data), "Configure a new app"):

1. **Menu → Security → Access and data control → API controls**, then **Manage App Access**.
2. For **Configured apps**, click **Configure new app**.
3. "Enter the app's name or client ID, then click **Search**": the client ID, copied from the **Username** of the Bitwarden item `Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client`.
4. "Click the app in the search results list": `russetleaf`.
5. For **Scope**, leave the top organizational unit selected ("Leave this selected to set access for all users in your organization"), and click **Continue**.
6. For **Access to Google data**, choose **Trusted** ("Can access all Google services (both restricted and unrestricted)"), leave the Context-Aware Access exemption cleared, and click **Continue**.
7. "Review settings for the new app, then click **Finish**." **Expected:** the app listed under **Configured apps** with its access **Trusted**, and its ID ending with `.apps.googleusercontent.com`. Google says changes "can take up to 24 hours but typically happen more quickly."
8. **Restricted services (read-only):** on the **API controls** page, select **Manage Google Services**. Note whether **Gmail** and any reporting or Admin SDK service show **Restricted** or **Unrestricted**; a trusted app reaches both, so nothing changes here. Google does not document whether the Reports API is one of these services; Part 5's test call to `activities.list` shows the client reaches it, and the result is recorded in the [step 7.16 spec](../../specs/phase-1/7.16-mail-and-identity-monitoring.md)'s Outcome.

Close the private window when done: the consent in Part 4 needs a window signed in as the reports mailbox only.

## Part 4: The reports mailbox's consent

The consent runs the OAuth 2.0 authorization code flow for an installed application with Google's own tool, `google-oauthlib-tool` from `google-auth-oauthlib` (Apache-2.0), which listens on `http://localhost:8080/` for Google's redirect and saves the refresh token to a file. The files go to `/dev/shm`, which is memory and never written to disk, readable by the operator only, and are deleted at the end of this part.

1. **Write the client file from Bitwarden** (the client ID and secret in Google's installed-application format), and check that port 8080 is free:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client'
    umask 077
    bw list items --search "${n}" | jq -e --arg n "${n}" '[.[] | select(.name == $n)] | if length == 1 then .[0] else error("expected one item") end | {installed: {client_id: .login.username, client_secret: .login.password, auth_uri: "https://accounts.google.com/o/oauth2/auth", token_uri: "https://oauth2.googleapis.com/token", redirect_uris: ["http://localhost"]}}' > /dev/shm/rl-dmarc-reports-client.json && echo "client file written"
    ss -ltn 'sport = :8080' | grep -c LISTEN
    ```

    Expected: `client file written`, then `0` (nothing listens on 8080). On `error: expected one item`, return to Part 2, step 6. A number above 0 means another program holds the port: stop it first.
2. **Open a private window signed in as the reports mailbox:** a new private window in Firefox (**☰ → New private window**), `https://accounts.google.com`, and sign in as `russetleaf-dmarc-reports@russetleaf.dev`: Google asks, in order, for the address, the password (the **Password** of the Bitwarden item `Google Workspace russetleaf - russetleaf-dmarc-reports login`, copied from the desktop app), then a touch of `yubikey-primary` and, if Firefox asks, the primary YubiKey's FIDO2 PIN from `YubiKeys - PINs`. **Expected:** the Google Account page, with `russetleaf-dmarc-reports@russetleaf.dev` behind the profile picture at the top right, and no other account signed in to this window.
3. **Start the flow** in the terminal. The command waits until the consent is given, so it has a block of its own. `BROWSER=true` stops the tool from opening the default browser, which may be signed in as another account; the tool prints the address to open instead:

    ```bash
    BROWSER=true uvx --from 'google-auth-oauthlib[tool]==1.5.0' google-oauthlib-tool \
      --client-secrets /dev/shm/rl-dmarc-reports-client.json \
      --scope https://www.googleapis.com/auth/gmail.modify \
      --scope https://www.googleapis.com/auth/admin.reports.audit.readonly \
      --save --credentials /dev/shm/rl-dmarc-reports-token.json
    ```

    Expected: a line `Please visit this URL to authorize this application:` followed by an address starting `https://accounts.google.com/o/oauth2/auth?`, and the command waiting.
4. **Consent:** select the whole address in the terminal, copy it, paste it into the private window's address bar from step 2, and press Enter. Google's consent screen names the app `russetleaf` and the account `russetleaf-dmarc-reports@russetleaf.dev`, and lists two permissions, one for Gmail and one for the audit reports; Google does not document their wording or the screen's buttons. If each permission has a checkbox, tick both (or **Select all**). Select the button that continues (labeled **Continue** or **Allow**, at the bottom right). **Expected:** the private window shows "The authentication flow has completed. You may close this window.", and the terminal prints `credentials saved: /dev/shm/rl-dmarc-reports-token.json` and returns to the prompt. If Google shows `Error 400: admin_policy_enforced`, Part 3's trust has not applied yet (Google: "Changes can take up to 24 hours but typically happen more quickly."): wait, then repeat steps 3 and 4. If it shows `org_internal`, the window is signed in as an account outside russetleaf.dev.
5. **Save the refresh token in the Bitwarden item** as a hidden field, `refresh token`, read from the file and never shown, then delete both files:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client'
    jq -r '"refresh token: \(if (.refresh_token // "") == "" then "MISSING" else "set" end); scopes: \(.scopes | sort | join(" "))"' /dev/shm/rl-dmarc-reports-token.json
    id="$(bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | if length == 1 then .[0].id else empty end')"
    [ -n "${id}" ] && jq -e '(.refresh_token // "") != ""' /dev/shm/rl-dmarc-reports-token.json >/dev/null \
      && bw get item "${id}" \
      | jq --slurpfile t /dev/shm/rl-dmarc-reports-token.json '.fields = ([.fields[]? | select(.name != "refresh token")] + [{name: "refresh token", value: $t[0].refresh_token, type: 1}])' \
      | bw encode | bw edit item "${id}" | jq -r '"saved: \(.name); fields: \([.fields[].name] | join(", "))"'
    shred -u /dev/shm/rl-dmarc-reports-client.json /dev/shm/rl-dmarc-reports-token.json && echo "files deleted"
    ```

    Expected: `refresh token: set; scopes: https://www.googleapis.com/auth/admin.reports.audit.readonly https://www.googleapis.com/auth/gmail.modify`, then `saved: Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client; fields: refresh token`, then `files deleted`. A missing refresh token means Google did not issue one: revoke the app's access as in [If something goes wrong](#if-something-goes-wrong) and repeat this part. Close the private window. Part 5 is the item's **works** check, with the refresh token read back from Bitwarden.

## Part 5: Check the item works

The item **works** when its refresh token, read from Bitwarden, gives an access token for each scope, and each reaches its API ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item), an API token's read-only call). This is also step 7.16's test call to `activities.list` with the reports mailbox's token, which shows that the custom role with only the **Reports** privilege can read the audit log, before the role is relied on. Each token is asked for one scope only, as the workloads ask, and the last two calls check that a token for one scope is refused by the other API. Tokens are sent in a header from standard input and never printed:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
n='Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client'
bw sync
item="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)]')"
jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "refresh token: \(if ([.fields[]? | select(.name == "refresh token") | .value] | first // "") == "" then "empty" else "set" end)")' <<<"${item}"
tok() {
  jq -r '.[0] | {client_id: .login.username, client_secret: .login.password, refresh_token: (.fields[] | select(.name == "refresh token") | .value)} | to_entries | map("\(.key)=\(.value | @uri)") | join("&")' <<<"${item}" \
    | curl -s -X POST https://oauth2.googleapis.com/token --data-binary @- -d grant_type=refresh_token --data-urlencode "scope=$1" \
    | jq -r '.access_token // empty'
}
call() { printf 'Authorization: Bearer %s\n' "$1" | curl -s -o /dev/null -w '%{http_code}' --header @- "$2"; }
g="$(tok https://www.googleapis.com/auth/gmail.modify)"
r="$(tok https://www.googleapis.com/auth/admin.reports.audit.readonly)"
echo "gmail token: $([ -n "${g}" ] && echo minted || echo NONE); reports token: $([ -n "${r}" ] && echo minted || echo NONE)"
echo "Gmail labels.list: HTTP $(call "${g}" https://gmail.googleapis.com/gmail/v1/users/me/labels)"
echo "Reports activities.list (login): HTTP $(call "${r}" 'https://admin.googleapis.com/admin/reports/v1/activity/users/all/applications/login?maxResults=1')"
echo "Reports activities.list with the Gmail token: HTTP $(call "${g}" 'https://admin.googleapis.com/admin/reports/v1/activity/users/all/applications/login?maxResults=1')"
echo "Directory users.list with the Reports token: HTTP $(call "${r}" 'https://admin.googleapis.com/admin/directory/v1/users?customer=my_customer&maxResults=1')"
unset -f tok call
unset n item g r
```

Expected: `Syncing complete.`, `1 item(s) named Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client`, `refresh token: set`, `gmail token: minted; reports token: minted`, then `HTTP 200`, `HTTP 200`, `HTTP 403` and `HTTP 403`.

- `NONE` for either token: the refresh token or the client is wrong; repeat Part 4.
- `activities.list` answering `403` with the Reports token: the custom role does not allow `activities.list`, the case step 7.16's spec left open. Stop and bring it to the operator; the role, or decision 2, needs to change before the audit job can run.
- `HTTP 200` for either of the last two lines: Google ignored the narrower scope asked for at refresh, so each workload's access token carries both scopes. Record it in the [step 7.16 spec](../../specs/phase-1/7.16-mail-and-identity-monitoring.md) and in the comments of `platform/dmarc` and `platform/workspace-audit` in `russetleaf-gitops`, which state otherwise.

## Part 6: Sign in to AWS

Skip this part if `aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text` already prints an `Arn` containing `AWSReservedSSO_admin_`. Otherwise sign in, in a block of its own, since it opens the browser and waits:

```bash
aws sso login --sso-session russetleaf
```

The command opens the AWS access portal (its address is in the Bitwarden item `AWS Identity Center russetleaf - operator login`), where the portal asks, in the order it shows them, for the IAM Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of `yubikey-primary` and, if Firefox asks for the security key's PIN, the primary YubiKey's FIDO2 PIN from the Bitwarden item `YubiKeys - PINs`, then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button). The profile `rl-onprem-admin` is the account russetleaf-onprem with the `admin` permission set. **Expected:** the terminal prints `Successfully logged into Start URL:` and the portal's address.

## Part 7: Put the token in Secrets Manager

Both entries get the same JSON, `client_id`, `client_secret` and `refresh_token`, read from the Bitwarden item and passed on standard input, never on a command line or the screen. Each is checked to exist first, and each stored value is compared with the item, printing only `match` or `differ`:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
n='Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client'
bw sync
val() {
  bw list items --search "${n}" | jq -S -c --arg n "${n}" '[.[] | select(.name == $n)] | if length == 1 then .[0] else error("expected one item") end | {client_id: .login.username, client_secret: .login.password, refresh_token: (.fields[] | select(.name == "refresh token") | .value)}'
}
for sid in rl/onprem/dmarc/reports-mailbox-token rl/onprem/workspace-audit/reports-mailbox-token; do
  aws secretsmanager describe-secret --profile rl-onprem-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
    && val | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
      --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text \
    && aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 --secret-id "${sid}" \
      --query SecretString --output text | jq -S -c . | cmp -s - <(val) && echo "${sid}: match" || echo "${sid}: differ"
done
unset -f val
unset n sid
```

Expected: `Syncing complete.`, then for each entry its name twice (from `describe-secret`, then `put-secret-value`) and `<name>: match`. `ResourceNotFoundException` means `envs/onprem` has not created the entry yet: apply it first. `differ` means the stored value is not the item's: run the block again.

Once the Applications `dmarc` and `workspace-audit` are synced, External Secrets reads the entries within an hour (their `refreshInterval`); `platform/dmarc/README.md` and `platform/workspace-audit/README.md` in `russetleaf-gitops` have the checks after the sync.

## Checks

- [ ] `russetleaf-dmarc-reports@russetleaf.dev` holds one custom role with only **Reports**, and is a member of `dmarc-reports` (Part 1).
- [ ] The Gmail API and the Admin SDK API are enabled in `russetleaf`, and `rl-onprem-dmarc-reports` is a **Desktop** client there (Part 2).
- [ ] `rl-onprem-dmarc-reports` is listed under **Configured apps** as **Trusted** (Part 3).
- [ ] The Bitwarden item `Google Workspace russetleaf - rl-onprem-dmarc-reports OAuth client` is found once, with its username, password, notes and the hidden field `refresh token` (Parts 2 and 4), and no file of the flow is left in `/dev/shm`.
- [ ] Part 5 printed `HTTP 200` for `labels.list` and `activities.list`, and `HTTP 403` for both cross-checks.
- [ ] Both Secrets Manager entries print `match` (Part 7).

## If something goes wrong

- **`invalid_grant` when refreshing:** the token was revoked, went unused for six months, or the reports mailbox's password changed (Google: a refresh token stops working when "The user changed passwords and the refresh token contains Gmail scopes"). Repeat Parts 4, 5 and 7; the new token replaces the field `refresh token`, and the old one is refused, which Part 5 shows if run with the old value.
- **Revoking the token** (a leak, or before a new consent when Google issues no refresh token): in a private window signed in as `russetleaf-dmarc-reports@russetleaf.dev` (as in Part 4, step 2), open the Google Account's linked apps page, `https://myaccount.google.com/linkedapps`, select **Access to your Google Account**, select `russetleaf`, then **See details**, **Remove access** and **Confirm** (Google Account Help's page on linked apps, under [References](#references)). **Expected:** `russetleaf` no longer listed. Changing the reports mailbox's password also ends tokens with Gmail scopes. Then repeat Parts 4, 5 and 7, and the credential leak runbook's steps for the cluster. The menu label **Access to your Google Account** is Google's own. <!-- style: allow -->
- **`Error 400: admin_policy_enforced` at the consent:** the client is not trusted yet, or the API controls block it: check Part 3 and the **Settings → Unconfigured third-party apps** setting under **API controls**. A change there is not immediate: "Changes can take up to 24 hours but typically happen more quickly."
- **`access_denied` or `org_internal`:** the window was signed in as another account; repeat Part 4 from step 2 in a new private window.
- **The port is in use:** stop the program listening on 8080 (`ss -ltnp 'sport = :8080'` names it) and repeat Part 4 from step 3.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- Google: ["Create access credentials"](https://developers.google.com/workspace/guides/create-credentials) (a Desktop app client), checked 2026-12-29
- Google: ["Enable Google Workspace APIs"](https://developers.google.com/workspace/guides/enable-apis), checked 2026-12-29
- Google: ["Control which apps access Google Workspace data"](https://knowledge.workspace.google.com/admin/apps/control-which-apps-access-google-workspace-data) (configuring a new app, the **Internal apps** setting), checked 2026-12-29
- Google: ["Using OAuth 2.0 to Access Google APIs" (refresh token expiration)](https://developers.google.com/identity/protocols/oauth2#expiration), checked 2026-12-29
- Google: ["Activities: list" (Reports API)](https://developers.google.com/workspace/admin/reports/reference/rest/v1/activities/list), checked 2026-12-27; its method and parameters checked against the Reports API's discovery document (`https://admin.googleapis.com/$discovery/rest?version=reports_v1`) on 2026-12-29
- Google: ["Method: users.labels.list" (Gmail API)](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.labels/list), checked 2026-12-29
- Google: ["Create, edit, and delete custom admin roles"](https://knowledge.workspace.google.com/admin/users/create-edit-and-delete-custom-admin-roles), checked 2026-12-27
- Google: ["Administrator privilege definitions"](https://knowledge.workspace.google.com/admin/users/administrator-privilege-definitions), checked 2026-12-27
- Google: ["Manage links between your Google Account & apps from other developers"](https://support.google.com/accounts/answer/13533235), checked 2026-12-29
- Google: [`google-auth-oauthlib`'s source, now in the `google-cloud-python` repository](https://github.com/googleapis/google-cloud-python/tree/main/packages/google-auth-oauthlib) (the `google-oauthlib-tool` command; version 1.5.0 on [PyPI](https://pypi.org/project/google-auth-oauthlib/1.5.0/) provides the `tool` extra), checked 2026-12-29
- parsedmarc: ["Using parsedmarc" (the `gmail_api` section)](https://domainaware.github.io/parsedmarc/usage.html), checked 2026-12-29
