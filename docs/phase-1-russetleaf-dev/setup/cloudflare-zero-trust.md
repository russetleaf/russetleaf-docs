# Setup guide: Cloudflare Zero Trust and the OpenTofu API token

The step-by-step procedure for the two Cloudflare pieces that are created by hand before OpenTofu can build the tunnel and Cloudflare Access (Phase 1 [step 4.3](../plan.md#step-43-gateway-and-the-cloudflare-tunnel), [step 4.3 spec](../../specs/phase-1/4.3-gateway-and-tunnel.md)): the **Zero Trust organization**, which Cloudflare creates only through its dashboard's onboarding, and the **account API token** `rl-onprem-opentofu`, which `russetleaf-infra/envs/onprem` uses to manage the tunnel, Access and russetleaf.dev's DNS. Everything after these two is OpenTofu's.

> [!NOTE]
> The click paths in this guide are those Cloudflare's documentation gave when the guide was written, and those the screens showed when the procedure was last carried out. Cloudflare changes its dashboard without notice, and its own documentation can lag behind the dashboard. Before following a path, check the pages in [References](#references); where the screen still differs, follow what it shows and fix this guide to match. Parts 2, 3 and 5 were checked against those pages on 2027-01-02, except Part 5, steps 1 and 10. Labels marked "not documented" are not named in the provider's documentation and come from the screen, with a description to recognize them by.

## Before starting

Have these ready:

- **The Cloudflare account** that holds russetleaf.dev, signed in with Google sign-in (OIDC) or the password, and a YubiKey for Cloudflare's own second factor ([account sign-in setup guide](account-sign-in.md)).
- **Bitwarden:** the desktop app unlocked, and the `bw` CLI signed in to the project's data folder ([workstation Bitwarden setup guide](workstation-bitwarden.md)).
- **A payment card:** Cloudflare asks for payment details even for the Zero Trust Free plan, which it does not charge.

## Part 1: Check the account

1. Open `https://dash.cloudflare.com` and sign in. The account switcher at the top left shows the account's name; on 2026-12-17 it showed `Default account` there, and the account's own name was its owner's email address followed by `Account`, Cloudflare's default.
2. **Check the name:** **Manage account → Settings → Account settings → General** shows **Account name**. It must be `russetleaf`, the name the [naming standard](../../standards/naming.md#cloudflare) uses for the Zero Trust team and the Bitwarden item; Cloudflare's default name also shows a personal email address on every page. If it is another name, replace it with `russetleaf` there and save. Renaming changes nothing else: the account ID, the domain and everything in the account stay the same.
3. **Check that no Zero Trust organization exists yet:** in the sidebar, open **Zero Trust**, which expands into a list of sections, and select **Overview**. If it shows **Welcome to Cloudflare Zero Trust** with a **Get started** button, there is none: go on to Part 2. If the Zero Trust dashboard opens instead, an organization exists: open **Zero Trust → Settings**, note its **Team domain**, and skip to Part 2, step 4.

## Part 2: Create the Zero Trust organization (once)

1. On **Zero Trust → Overview**, select **Get started**. Cloudflare documents only "In the Cloudflare dashboard, select Zero Trust." ([Get started](https://developers.cloudflare.com/cloudflare-one/setup/)); **Overview** is not documented. It is the first entry under **Zero Trust** in the sidebar, and the page it opens shows **Welcome to Cloudflare Zero Trust** with the **Get started** button. Expected: the onboarding opens with a choice of plans.
2. **Choose a plan:** under **Zero Trust Free** ($0 a seat, a 50-seat limit), choose **Select plan**. **Select plan** is not documented: it is the button on the **Zero Trust Free** card, the card that shows $0; a paid plan's card shows a price per seat. Expected: the onboarding goes on to its next screen. The paid plans add more seats, 30 days of logs instead of 24 hours, and Zero Trust's own alerts, none of which this project needs yet ([improvement I1-24](../improvements.md)).
3. Finish the onboarding. Cloudflare's documentation says it asks for payment details even on the Free plan, which it does not charge; enter them if asked. Cloudflare's onboarding text says "On the onboarding screen, choose a team name."; if the screen asks for one, enter `russetleaf` and skip step 4's change. The screen and the documentation conflict here: on 2026-12-17 the onboarding did not ask for a team name, and gave the organization a random one (`tiny-disk-4df5`) instead. Expected: the onboarding ends on the Zero Trust dashboard, and **Zero Trust → Settings** opens (what the dashboard shows at the end of the onboarding is not documented).
4. **Set the team name:** open **Zero Trust → Settings → Team name and domain** (Cloudflare's path: "Zero Trust > Settings > Team name and domain > Team name"); select **Edit** next to the team name, enter `russetleaf`, and select **Save**. Cloudflare documents **Save**: "change the value to your desired team name and select Save" ([Getting started FAQ](https://developers.cloudflare.com/cloudflare-one/faq/getting-started-faq/)). **Edit** is not documented: on 2026-12-17 it was the button next to the current team name, which makes the name's field editable. Expected: the page shows `russetleaf` as the team name. The page warns that a new name must also be changed in the identity providers and on enrolled devices; a new organization has neither yet, and OpenTofu creates the identity provider afterwards.
5. **Check:** **Team domain** shows `russetleaf`, and **Full domain** shows `russetleaf.cloudflareaccess.com`, where Access's sign-in pages are. The label **Full domain** is not documented: it is the field on the same page whose value ends in `.cloudflareaccess.com`. Expected: both values as given; if the full domain shows another name, go back to step 4.

Leave everything else at its defaults. New organizations use the Cloudflare identity provider as their default login method, and OpenTofu adds the one-time PIN login, the Access applications and their policy in step 4.3, so nothing more is set by hand.

## Part 3: Create the API token (once)

The token belongs to the account, not to the operator's user, so it keeps working if the user changes, and its permissions are limited to what `envs/onprem` manages: the tunnel, Access and the account's notifications, and russetleaf.dev's DNS, settings, WAF rules and response-header rules (steps 4.3 and 2.3, [step 2.3 spec](../../specs/phase-1/2.3-aws-and-cloudflare-resources.md)). Cloudflare shows the token only once, so have the Bitwarden desktop app open and unlocked first.

1. Go to **Manage account → Settings → Access management → Account API tokens**. Expected: the page lists the account's tokens, with a **Create token** button; if the page is missing, see [If something goes wrong](#if-something-goes-wrong).
2. Select **Create token**. Expected: a form opens with the token's name, **Permission policies**, the expiration and the IP filter (the form's layout is not documented).
3. **Token name:** the field holds a generated name; replace it with `rl-onprem-opentofu`. Expected: the field shows `rl-onprem-opentofu` (the generated name is not documented).
4. Under **Permission policies**, select **Start from scratch**, and set the first policy's scope to **Entire Account**. With the policy's search box, select exactly these six account permissions (the count the **Cloudflare One / Zero Trust** group shows depends on which group Cloudflare files **Access: Service Tokens** under, which its documentation does not say; the screen decides, and the review page below is the check):
    - `cloudflared`: **Edit** on **Cloudflare One Connector: cloudflared**, the tunnel's permission, which Cloudflare's endpoint that creates a tunnel accepts as "Cloudflare One Connector: cloudflared Write" ([Create a Cloudflare Tunnel](https://developers.cloudflare.com/api/resources/zero_trust/subresources/tunnels/subresources/cloudflared/methods/create/)). The old **Argo Tunnel (Legacy)** permission no longer appears in the [permissions reference](https://developers.cloudflare.com/fundamentals/api/reference/permissions/) (checked 2027-01-02); if the list still shows it, leave it unselected.
    - `access`: **Edit** on **Access: Apps and Policies**
    - `access`: **Edit** on **Access: Organizations, Identity Providers, and Groups**, which also covers Access's login methods
    - `access`: **Edit** on **Access: Service Tokens**, for the staging test's service token `rl-onprem-staging-test` and its yearly refresh ([step 5.6 spec](../../specs/phase-1/5.6-on-demand-staging.md); Cloudflare: "Access: Service Tokens Edit", "Grants write access to Cloudflare Access service tokens", [API token permissions](https://developers.cloudflare.com/fundamentals/api/reference/permissions/))
    - `notifications`: **Edit** on **Notifications**, for the notification policies and their Slack webhook (step 2.3)
    - `rulesets`: **Read** on **Account Rulesets**, which Cloudflare requires with response-header transform rules ("Transform Rules > Edit" and "Account Rulesets > Read"; step 2.3)

    Expected: the first policy shows **Entire Account** and these six permissions (what the policy shows on the screen is not documented; step 8's summary is the documented check).
5. Select **Add policy** once, and fill in the second policy: the scope **Specified Domains**, the domain `russetleaf.dev`, and **Edit** on exactly these four zone permissions:
    - `dns`: the plain **DNS** permission (not **DNS Settings** or another DNS entry), which also covers DNSSEC (steps 4.3 and 2.3)
    - `settings`: **Zone Settings**, for HTTPS, TLS, HSTS and the security level (step 2.3)
    - `waf`: **Zone WAF**, for the custom, managed and rate-limiting rules (step 2.3; the permissions reference's "Zone WAF Edit", which the summary in step 8 shows as **Zone WAF Write**)
    - `transform`: **Zone Transform Rules**, for the response headers (step 2.3; the account policy's list has an account-level **Transform Rules**, which is left unselected). The [permissions reference](https://developers.cloudflare.com/fundamentals/api/reference/permissions/) lists this zone permission both as "Transform Rules Edit" and as "Zone Transform Rules Write", so the zone policy's list may show it as plain **Transform Rules**. Select it in this second policy, the one scoped to `russetleaf.dev`, never in the first policy scoped to **Entire Account**; the summary in step 8 then shows **Zone Transform Rules Write** under the `russetleaf.dev` policy, and no **Transform Rules** under the account policy.

    Expected: the second policy shows **Specified Domains**, `russetleaf.dev` and these four permissions, each set to **Edit**.
6. **Token expiration:** select **Custom** and enter the date one year from today. The list of options is not the same in every Cloudflare source: the Account API tokens page, read 2026-12-29, lists "No expiration, 7 days, 30 days, 90 days, 1 year, or Custom", while the list found by the guide's review of 2026-12-29 had only **No expiration**, **7 days** and **Custom**. **Custom** with a date is in both and gives the one-year expiry either way (the default is **No expiration**). The token is renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)), and the [credential leak runbook](../../runbooks/credential-leak.md) lists it. Expected: the expiration shows **Custom** and the date one year from today.
7. **Client IP address filtering:** leave it empty. The home connection's address is not fixed, so a filter would lock OpenTofu out at the next address change. Expected: no address is listed; step 8's summary shows **All IP addresses allowed**.
8. Select **Review token**. The review page has three tabs, **Summary**, **JSON Payload** and **Terraform**; check the **Summary** tab ([Account API tokens](https://developers.cloudflare.com/fundamentals/api/get-started/account-owned-tokens/) documents **Review token**, **Summary** and **Back**). The text of the summary below is not documented; its permission names are the API names in the [permissions reference](https://developers.cloudflare.com/fundamentals/api/reference/permissions/). The summary shows Cloudflare's API names, **Write** for the dashboard's **Edit**. Expected, on the summary:
    - **Name** `rl-onprem-opentofu`, and an **Expiration** one year from today;
    - exactly two policies: the **Entire russetleaf account** with **Cloudflare One Connector: cloudflared Write**, **Access: Apps and Policies Write**, **Access: Organizations, Identity Providers, and Groups Write**, **Access: Service Tokens Write**, **Notifications Write** and **Account Rulesets Read**; and **russetleaf.dev in russetleaf** with **DNS Write**, **Zone Settings Write**, **Zone WAF Write** and **Zone Transform Rules Write**;
    - **All IP addresses allowed**.

    If it differs, select **Back** ("To make changes, select Back."). Otherwise select **Create token**. Cloudflare shows the token once; it starts with `cfat_`. Take no screenshot of that page.
9. **Save it in Bitwarden at once,** in the desktop app: **+ Add** (as the screen showed it on 2026-12-23), then **Login** (Bitwarden: "Select the **Add** button and choose the item type to create.", [Manage vault items](https://bitwarden.com/help/managing-items/)), with:
    - **Name:** `Cloudflare russetleaf - rl-onprem-opentofu API token`
    - **Password:** the token, with the **Copy** button on Cloudflare's page, then pasted
    - **Notes:** `Expires <date>`, the expiry date from the summary

    Expected: the new item's form shows the name, the token in **Password** (hidden) and the note, not yet saved (the desktop app's form is not documented).
10. **Add the account ID:** in Cloudflare, press `Ctrl+K`, enter `Copy account ID`, and select the result. In the Bitwarden item, under **Custom fields**, choose the type **Text** and select **New custom field**; name it `Account ID` and paste the ID as its value. The account ID is not secret, but it stays out of the repos, like every account ID. Expected: the item's form shows the text field `Account ID` with the pasted ID as its value (the desktop app's form is not documented).
11. **Add the zone ID:** in Cloudflare, go to **Domains**, select `russetleaf.dev`, and on its **Overview** page, in the **API** section near the bottom, select the copy button next to **Zone ID**. In the Bitwarden item, add a second **Text** custom field named `Zone ID` with it. OpenTofu reads the zone by this ID, since the token's DNS permission can read a zone by its ID but not list zones by name (that needs **Zone Read**). Expected: the item's form shows a second text field, `Zone ID`, with a value different from the account ID.
12. Select **Save**, the button at the bottom of the item's form; the desktop app's save button is not documented on [Manage vault items](https://bitwarden.com/help/managing-items/). Expected: the form closes and the item shows in the vault's list under its name; Part 4 checks it.

## Part 4: Check the token (changes nothing)

In a terminal, first check the CLI, read-only, in the project's data folder:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
```

Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
export BW_SESSION="$(bw unlock --raw)"
```

First check the item Part 3 saved ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)):

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
n='Cloudflare russetleaf - rl-onprem-opentofu API token'
bw sync
bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
```

Expected: `Syncing complete.`, `1 item(s) named Cloudflare russetleaf - rl-onprem-opentofu API token`, then `username: empty` (the item has none), `password: set`, `notes: set` and `fields: Account ID, Zone ID`. Anything else: fix the item in the desktop app before going on.

Then check that it **works**: ask Cloudflare whether the token is valid; the token goes only into the request's header, read from standard input so it is not on a command line, and is never printed:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
item="Cloudflare russetleaf - rl-onprem-opentofu API token"
token="$(bw get password "${item}")"
account_id="$(bw get item "${item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
if [ -n "${token}" ] && [ -n "${account_id}" ]; then
  printf 'Authorization: Bearer %s\n' "${token}" \
    | curl -s "https://api.cloudflare.com/client/v4/accounts/${account_id}/tokens/verify" --header @- \
    | jq '{success, status: .result.status}'
else
  echo "Token or account ID missing in Bitwarden"
fi
unset item token account_id
```

Expected: `"success": true` and `"status": "active"`. Then lock the CLI, in a block of its own, not logged, since `unset` must act on the terminal itself:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw lock
unset BW_SESSION
```

Expected: `Your vault is locked.`

## Part 5: Sign-in with Google (once)

Cloudflare Access signs the operator in with the Workspace account, through an OAuth client in the project's Google Cloud project; only russetleaf.dev's accounts can use it ([step 2.3 spec](../../specs/phase-1/2.3-aws-and-cloudflare-resources.md), decision 10). OpenTofu then adds Cloudflare's generic Google login method to Access with the client's ID and secret (`envs/onprem` README, "The Google login method and the notifications"). The client's consent screen is **Internal**, so Google itself refuses any account outside russetleaf.dev ("An `org_internal` authorization error is displayed when authorization is requested from users outside the Google Cloud project's parent"), and the Access policies admit only the operator's address. The generic method reads no groups, which no policy uses; Cloudflare's Google Workspace method, which does, was tried first and could not fetch group information (decision log, 2026-12-26; [improvement I1-28](../improvements.md)). The client secret is saved from Google's dialog as soon as the client is created, so have the Bitwarden desktop app open and unlocked first. Sign in to Google with the Workspace administrator, `<name>@russetleaf.dev`.

1. **Use the Workspace account only:** open a private browser window, so no other Google Account is signed in, and sign in there as `<name>@russetleaf.dev`. Each Google page used below shows the signed-in account behind the profile picture at the top right ("select your profile image or initial"); it must show the russetleaf.dev address, never a personal account. Expected: the profile menu shows `<name>@russetleaf.dev` and no other account.
2. **Check that Google Cloud is on for the Workspace:** at `https://admin.google.com`, **Menu → Apps → Additional Google services**; the row **Google Cloud Platform** shows **On for everyone**. If it is off, select it, **Service status**, **On for everyone** (Google: "click On for everyone", [Turn on or off additional Google services](https://knowledge.workspace.google.com/admin/users/advanced/turn-on-or-off-additional-google-services)), **Save**. The status text in the row is not documented; the screen may show it in capitals. Expected: the row shows the service on for everyone.
3. **Create the organization** by signing in to Google Cloud once: open `https://console.cloud.google.com` and accept the terms. Google: "the organization resource will be created for you when you log in to the Google Cloud console", and "the super administrator account that creates the organization resource is automatically assigned the" Organization Administrator role. Google gives no time for it to appear ("The resource will be provisioned at different times depending on your account status"). If the console offers Google Cloud Setup ("Proof of concept", "Production", "Advanced production"), close it: Google recommends it, but nothing here needs it. Expected: the Google Cloud console opens, signed in as the Workspace account (what it shows at the first sign-in is not documented); step 4 checks the organization.
4. **Check the organization:** open `https://console.cloud.google.com/cloud-resource-manager` (**IAM & Admin → Manage resources**). Expected: it lists the organization `russetleaf.dev` and no project named `russetleaf`. If the organization is not listed yet, wait and reload; if it still is not there after an hour, stop and check step 2. Every user of the domain also gets Project Creator and Billing Account Creator on the organization; with one user, they stay.
5. **Create the project:** on **Manage resources**, select **Create project**. **Project name:** `russetleaf`; leave the project ID Google generates ([naming standard](../../standards/naming.md#google-workspace)); as the parent (**Parent resource**, or **Organization** and **Location** as the screen may show it), `russetleaf.dev`. If a billing account is asked for, leave it empty: nothing in the project is billed. Select **Create**, and once it exists, select it in the project picker at the top. Expected: **Manage resources** lists the project `russetleaf` under the organization `russetleaf.dev`, and the project picker shows `russetleaf`.
6. **Brand the consent screen:** open `https://console.developers.google.com/auth/branding` (**Menu → Google Auth platform → Branding**), check that the project shown is `russetleaf`, and select **Get Started** (Google's label, [Configure the OAuth consent screen](https://developers.google.com/workspace/guides/configure-oauth-consent)). Under **App Information**, **App name:** `russetleaf` and **User support email:** the operator's address; select **Next**. Under **Audience**, select **Internal**, which limits "authorization requests to members of the organization"; select **Next**. Under **Contact Information**, **Email address:** the operator's address; select **Next**. Under **Finish**, check <!-- vale Google.FirstPerson = NO -->**I agree to the Google API Services: User Data Policy.**<!-- vale Google.FirstPerson = YES --> (Google's label), select **Continue**, then **Create**. Expected: **Branding** shows the app name `russetleaf`, and **Audience** shows **Internal** (the pages' layout after creation is not documented).
7. **Create the client:** open `https://console.developers.google.com/auth/clients` (**Menu → Google Auth platform → Clients**) and select **Create Client** (Google's label, [Create access credentials](https://developers.google.com/workspace/guides/create-credentials)). **Application type:** **Web application**; **Name:** `rl-onprem-access`; under **Authorized JavaScript origins**, select **Add URI** and enter `https://russetleaf.cloudflareaccess.com`; under **Authorized redirect URIs**, select **Add URI** and enter `https://russetleaf.cloudflareaccess.com/cdn-cgi/access/callback`. Select **Create**. Expected: a dialog shows the new client's **Client ID** and **Client secret**. The two providers' pages conflict on the secret: Google's [Create access credentials](https://developers.google.com/workspace/guides/create-credentials) says "client secrets aren't used for Web applications.", while Cloudflare's [Google](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/google/) login method asks for the Client Secret, so the secret is saved in step 8 all the same.
8. **Save it in Bitwarden at once,** before closing Google's dialog: Google says "you will only be able to view and download the full client secret once, at the time of its creation" ([Manage OAuth Clients](https://support.google.com/cloud/answer/15549257)). In the desktop app, **+ Add**, then **Login**:
    - **Name:** `Google Workspace russetleaf - rl-onprem-access OAuth client`
    - **Username:** the **Client ID**, with its copy button
    - **Password:** the **Client secret**, with its copy button
    - **Notes:** `Google Cloud project russetleaf; Cloudflare Access login method`

    Select **Save**, then close Google's dialog. Expected: the item shows in the vault's list under its name (the desktop app's save button and list are not documented), and **Clients** lists `rl-onprem-access`; step 10 checks the item.
9. **Trust internal apps in Workspace:** open `https://admin.google.com`, **Menu → Security → Access and data control → API controls**, select **Settings**, open **Internal apps**, check that **Trust internal apps** is checked (it was already on 2026-12-23), and if not, check it and **Save**. Cloudflare requires it for its Google Workspace method; its generic Google page does not mention it, and leaving it on does no harm. Expected: **Trust internal apps** is checked.

10. **Check the item is found** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)). In a terminal, first check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Google Workspace russetleaf - rl-onprem-access OAuth client'
    bw sync
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end)")'
    unset n
    ```

    Expected: `Syncing complete.`, `1 item(s) named Google Workspace russetleaf - rl-onprem-access OAuth client`, then `username: set; password: set; notes: set`. Then lock the CLI, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    Expected: `Your vault is locked.`

11. **After OpenTofu adds the login method,** check that the item **works**, in a private window where only the Workspace account signs in to Google, and Cloudflare is signed in with its email, password and security key (not Google sign-in, which would bring the personal account in): **Zero Trust → Integrations → Identity providers**, **Test** next to **Google**, signing in to Google as the Workspace account when its window asks. Expected: a window saying the connection works, with the russetleaf.dev identity. Then `tofu plan` in `envs/onprem` shows no changes.

## Checks

- [ ] **Zero Trust → Settings** shows the team name `russetleaf`, and the plan is the Free plan.
- [ ] **Manage account → Settings → Access management → Account API tokens** lists `rl-onprem-opentofu`, with its two policies (six account permissions and four zone permissions) and an expiry one year away.
- [ ] Bitwarden has the item `Cloudflare russetleaf - rl-onprem-opentofu API token`, with the `Account ID` and `Zone ID` fields and the expiry date.
- [ ] Part 4 printed `"success": true` and `"status": "active"`.
- [ ] **Zero Trust → Integrations → Identity providers** lists Google, and its **Test** succeeds (Part 5).

## If something goes wrong

- **Account API tokens is missing from Manage account → Settings → Access management:** creating account tokens needs the account's Super Administrator role or the API Token Provisioning capability; the account's owner has the Super Administrator role. Check **Manage account → Settings → Access management → Account members**.
- **A permission named in Part 3 is not in the list:** Cloudflare renames permission groups, but choosing a credential's permissions is the operator's decision, so do not pick another one. Stop before **Create token**, note the missing permission's name and the nearest entries the list shows, and report it; the guide is fixed, against the [permissions reference](https://developers.cloudflare.com/fundamentals/api/reference/permissions/), once the operator has decided.
- **Part 4 prints `"success": false`:** the token was copied wrong or the account ID is another account's. Roll the token: on **Account API tokens**, the token's **⋯** menu, then **Roll**, then **Confirm** (Cloudflare documents these labels for user tokens; the account token list may differ). Save the new value in the item, and run Part 4 again.
- **The token may have leaked:** follow the [credential leak runbook](../../runbooks/credential-leak.md).

## References

- Cloudflare: ["Get started"](https://developers.cloudflare.com/cloudflare-one/setup/) (the Zero Trust organization, the team name, the plan and payment step) and ["Getting started FAQ"](https://developers.cloudflare.com/cloudflare-one/faq/getting-started-faq/) (the team domain; the team name can be changed), checked 2026-12-17; the dashboard entry, the plan step and **Save** checked 2027-01-02
- Cloudflare: ["Roll API tokens"](https://developers.cloudflare.com/fundamentals/api/how-to/roll-token/), checked 2026-12-17
- Bitwarden: ["Manage vault items"](https://bitwarden.com/help/managing-items/) and ["Custom fields"](https://bitwarden.com/help/custom-fields/), checked 2026-12-17; **Add** and the item type checked 2027-01-02
- Cloudflare: ["Account API tokens"](https://developers.cloudflare.com/fundamentals/api/get-started/account-owned-tokens/) (the click path, the permission policies, the expiration, the IP filter, the services that accept account tokens, the verify endpoint), checked 2026-12-17; the expiration options, the review tabs and **Back** checked 2026-12-29; **Review token**, **Summary** and **Back** checked again 2027-01-02
- Cloudflare: ["Microsoft Entra ID"](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/entra-id/) (the path Zero Trust > Settings > Team name and domain > Team name), checked 2026-12-29
- Google: ["Creating and managing organization resources"](https://docs.cloud.google.com/resource-manager/docs/creating-managing-organization) (the organization created at the first sign-in, the Organization Administrator role), ["Turn on or off additional Google services"](https://knowledge.workspace.google.com/admin/users/advanced/turn-on-or-off-additional-google-services) and ["Switch between accounts"](https://support.google.com/accounts/answer/1721977), checked 2026-12-23; **On for everyone** checked 2027-01-02
- Google: ["Configure the OAuth consent screen"](https://developers.google.com/workspace/guides/configure-oauth-consent) (Branding, Audience) and ["Create access credentials"](https://developers.google.com/workspace/guides/create-credentials) (Clients), checked 2026-12-23; the **Next** buttons, the **Email address** field, the user data policy checkbox and **Add URI** checked 2026-12-29; **Get Started**, **Create Client** and the note that Web applications use no client secret checked 2027-01-02
- Google: ["Manage OAuth Clients"](https://support.google.com/cloud/answer/15549257) (the client secret shown only once, when it is created), checked 2027-01-02
- Cloudflare: ["API token permissions"](https://developers.cloudflare.com/fundamentals/api/reference/permissions/), checked 2026-12-23; the tunnel permissions, the absence of Argo Tunnel, Zone WAF and the two names of the zone Transform Rules permission checked 2027-01-02
- Cloudflare: ["Create a Cloudflare Tunnel"](https://developers.cloudflare.com/api/resources/zero_trust/subresources/tunnels/subresources/cloudflared/methods/create/) (the three token permissions the endpoint accepts), checked 2027-01-02
- Cloudflare: ["Create a response header transform rule via API"](https://developers.cloudflare.com/rules/transform/response-header-modification/create-api/) (Transform Rules and Account Rulesets), ["WAF custom rules"](https://developers.cloudflare.com/terraform/additional-configurations/waf-custom-rules/) (Zone WAF), ["Edit zone setting"](https://developers.cloudflare.com/api/resources/zones/subresources/settings/methods/edit/) (Zone Settings), ["Edit DNSSEC status"](https://developers.cloudflare.com/api/resources/dns/subresources/dnssec/methods/edit/) (DNS) and ["Create a webhook destination"](https://developers.cloudflare.com/api/resources/alerting/subresources/destinations/subresources/webhooks/methods/create/) (Notifications), checked 2026-12-23
- Cloudflare: ["Find account and zone IDs"](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/) (the account ID through search; the zone ID in the domain's **Overview**, **API** section), checked 2026-12-17
- Cloudflare: ["Zero Trust plans"](https://www.cloudflare.com/plans/zero-trust-services/) (the Free plan's 50 users), checked 2026-12-17
- Cloudflare: ["Google"](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/google/) (the generic Google login method: the Web application client, the origin and redirect URI, `type` `google`, no groups) and ["Google Workspace"](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/google-workspace/) (the method tried first, with its group lookup), checked 2026-12-26; the Client Secret checked 2027-01-02
- Google: ["Manage App Audience"](https://support.google.com/cloud/answer/15549945) (an Internal audience refuses accounts outside the project's organization with `org_internal`), checked 2026-12-26
