# Setup guide: Cloudflare Zero Trust and the OpenTofu API token

The step-by-step procedure for the two Cloudflare pieces that are created by hand before OpenTofu can build the tunnel and Cloudflare Access (Phase 1 [step 4.3](../plan.md#step-43-gateway-and-the-cloudflare-tunnel), [step 4.3 spec](../../specs/phase-1/4.3-gateway-and-tunnel.md)): the **Zero Trust organization**, which Cloudflare creates only through its dashboard's onboarding, and the **account API token** `rl-onprem-opentofu`, which `russetleaf-infra/envs/onprem` uses to manage the tunnel, Access and russetleaf.dev's DNS. Everything after these two is OpenTofu's.

**Note:** the click paths in this guide are those Cloudflare's documentation gave when the guide was written, and those the screens showed when the procedure was last carried out. Cloudflare changes its dashboard without notice, and its own documentation can lag behind the dashboard. Before following a path, check the pages in [References](#references); where the screen still differs, follow what it shows and fix this guide to match.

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

1. On **Zero Trust → Overview**, select **Get started**.
2. **Choose a plan:** under **Zero Trust Free** ($0 a seat, a 50-seat limit), choose **Select plan**. The paid plans add more seats, 30 days of logs instead of 24 hours, and Zero Trust's own alerts, none of which this project needs yet ([improvement I1-24](../improvements.md)).
3. Finish the onboarding. Cloudflare's documentation says it asks for payment details even on the Free plan, which it does not charge; enter them if asked. On 2026-12-17 the onboarding did not ask for a team name: it gave the organization a random one (`tiny-disk-4df5`).
4. **Set the team name:** open **Zero Trust → Settings**; under **Team domain**, select **Edit** next to the name, enter `russetleaf`, and save. The page warns that a new name must also be changed in the identity providers and on enrolled devices; a new organization has neither yet, and OpenTofu creates the identity provider afterwards.
5. **Check:** **Team domain** shows `russetleaf`, and **Full domain** shows `russetleaf.cloudflareaccess.com`, where Access's sign-in pages are.

Leave everything else at its defaults. New organizations use the Cloudflare identity provider as their default login method, and OpenTofu adds the one-time PIN login, the Access applications and their policy in step 4.3, so nothing more is set by hand.

## Part 3: Create the API token (once)

The token belongs to the account, not to the operator's user, so it keeps working if the user changes, and its permissions are limited to what `envs/onprem` manages: the tunnel, Access and the account's notifications, and russetleaf.dev's DNS, settings, WAF rules and response-header rules (steps 4.3 and 2.3, [step 2.3 spec](../../specs/phase-1/2.3-aws-and-cloudflare-resources.md)). Cloudflare shows the token only once, so have the Bitwarden desktop app open and unlocked first.

1. Go to **Manage account → Settings → Access management → Account API tokens**.
2. Select **Create token**.
3. **Token name:** the field holds a generated name; replace it with `rl-onprem-opentofu`.
4. Under **Permission policies**, select **Start from scratch**, and set the first policy's scope to **Entire Account**. With the policy's search box, select exactly these five account permissions (the **Cloudflare One / Zero Trust** group then shows **3/72**):
    - `cloudflared`: **Edit** on **Cloudflare One Connector: cloudflared**, the tunnel's permission (the list also has **Argo Tunnel (Legacy)**, the old one, which is left unselected)
    - `access`: **Edit** on **Access: Apps and Policies**
    - `access`: **Edit** on **Access: Organizations, Identity Providers, and Groups**, which also covers Access's login methods
    - `notifications`: **Edit** on **Notifications**, for the notification policies and their Slack webhook (step 2.3)
    - `rulesets`: **Read** on **Account Rulesets**, which Cloudflare requires with response-header transform rules ("Transform Rules > Edit" and "Account Rulesets > Read"; step 2.3)
5. Select **Add policy** once, and fill in the second policy: the scope **Specified Domains**, the domain `russetleaf.dev`, and **Edit** on exactly these four zone permissions:
    - `dns`: the plain **DNS** permission (not **DNS Settings** or another DNS entry), which also covers DNSSEC (steps 4.3 and 2.3)
    - `settings`: **Zone Settings**, for HTTPS, TLS, HSTS and the security level (step 2.3)
    - `waf`: **Zone WAF Rules**, for the custom, managed and rate-limiting rules (step 2.3)
    - `transform`: **Zone Transform Rules**, for the response headers (step 2.3; the account policy's list has an account-level **Transform Rules**, which is left unselected)
6. **Token expiration:** **1 year** (the default is **No expiration**). The token is renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)), and the [credential leak runbook](../../runbooks/credential-leak.md) lists it.
7. **Client IP address filtering:** leave it empty. The home connection's address is not fixed, so a filter would lock OpenTofu out at the next address change.
8. Select **Review token**. The summary shows Cloudflare's API names, **Write** for the dashboard's **Edit**; check it shows:
    - **Name** `rl-onprem-opentofu`, and an **Expiration** one year from today;
    - exactly two policies: the **Entire russetleaf account** with **Cloudflare One Connector: cloudflared Write**, **Access: Apps and Policies Write**, **Access: Organizations, Identity Providers, and Groups Write**, **Notifications Write** and **Account Rulesets Read**; and **russetleaf.dev in russetleaf** with **DNS Write**, **Zone Settings Write**, **Zone WAF Write** and **Zone Transform Rules Write**;
    - **All IP addresses allowed**.

    If it differs, select **Back to edit**. Otherwise select **Create token**. Cloudflare shows the token once; it starts with `cfat_`. Take no screenshot of that page.
9. **Save it in Bitwarden at once,** in the desktop app: **+ Add** (as the screen showed it on 2026-12-23), then **Login**, with:
    - **Name:** `Cloudflare russetleaf - rl-onprem-opentofu API token`
    - **Password:** the token, with the **Copy** button on Cloudflare's page, then pasted
    - **Notes:** `Expires <date>`, the expiry date from the summary
10. **Add the account ID:** in Cloudflare, press `Ctrl+K`, enter `Copy account ID`, and select the result. In the Bitwarden item, under **Custom fields**, choose the type **Text** and select **New custom field**; name it `Account ID` and paste the ID as its value. The account ID is not secret, but it stays out of the repos, like every account ID.
11. **Add the zone ID:** in Cloudflare, go to **Domains**, select `russetleaf.dev`, and on its **Overview** page, in the **API** section near the bottom, select the copy button next to **Zone ID**. In the Bitwarden item, add a second **Text** custom field named `Zone ID` with it. OpenTofu reads the zone by this ID, since the token's DNS permission can read a zone by its ID but not list zones by name (that needs **Zone Read**).
12. Select **Save**.

## Part 4: Check the token (changes nothing)

In a terminal, unlock the CLI in the project's data folder, on its own (it prompts):

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
export BW_SESSION="$(bw unlock --raw)"
```

First check the item Part 3 saved ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)):

```bash
n='Cloudflare russetleaf - rl-onprem-opentofu API token'
bw sync
bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
```

Expected: `Syncing complete.`, `1 item(s) named Cloudflare russetleaf - rl-onprem-opentofu API token`, then `username: empty` (the item has none), `password: set`, `notes: set` and `fields: Account ID, Zone ID`. Anything else: fix the item in the desktop app before going on.

Then check that it **works**: ask Cloudflare whether the token is valid; the token goes only into the request's header, read from standard input so it is not on a command line, and is never printed:

```bash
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
bw lock
unset BW_SESSION
```

Expected: `"success": true` and `"status": "active"`, then `Your vault is locked.`

## Part 5: Sign-in with Google Workspace (once)

Cloudflare Access signs the operator in with the Workspace account, through an OAuth client in the project's Google Cloud project; only russetleaf.dev's accounts can use it ([step 2.3 spec](../../specs/phase-1/2.3-aws-and-cloudflare-resources.md), decision 10). OpenTofu then adds the login method to Access with the client's ID and secret (`envs/onprem` README, "Google Workspace"), and the Workspace administrator authorizes it once. Google shows the secret in full only once, so have the Bitwarden desktop app open and unlocked first. Sign in to Google with the Workspace administrator, `<name>@russetleaf.dev`.

1. **Use the Workspace account only:** open a private browser window, so no other Google Account is signed in, and sign in there as `<name>@russetleaf.dev`. Each Google page used below shows the signed-in account behind the profile picture at the top right ("select your profile image or initial"); it must show the russetleaf.dev address, never a personal account.
2. **Check that Google Cloud is on for the Workspace:** at `https://admin.google.com`, **Menu → Apps → Additional Google services**; the row **Google Cloud Platform** shows **ON for everyone**. If it is off, select it, **Service status**, **On for everyone**, **Save**.
3. **Create the organization** by signing in to Google Cloud once: open `https://console.cloud.google.com` and accept the terms. Google: "the organization resource will be created for you when you log in to the Google Cloud console", and "the super administrator account that creates the organization resource is automatically assigned the" Organization Administrator role. Google gives no time for it to appear ("The resource will be provisioned at different times depending on your account status"). If the console offers Google Cloud Setup ("Proof of concept", "Production", "Advanced production"), close it: Google recommends it, but nothing here needs it.
4. **Check the organization:** open `https://console.cloud.google.com/cloud-resource-manager` (**IAM & Admin → Manage resources**). It lists the organization `russetleaf.dev` and no project named `russetleaf`. If the organization is not listed yet, wait and reload; if it still is not there after an hour, stop and check step 2. Every user of the domain also gets Project Creator and Billing Account Creator on the organization; with one user, they stay.
5. **Create the project:** on **Manage resources**, select **Create project**. **Project name:** `russetleaf`; leave the project ID Google generates ([naming standard](../../standards/naming.md#google-workspace)); as the parent (**Parent resource**, or **Organization** and **Location** as the screen may show it), `russetleaf.dev`. If a billing account is asked for, leave it empty: nothing in the project is billed. Select **Create**, and once it exists, select it in the project picker at the top.
6. **Enable the Admin SDK API,** which Access uses to read the account's groups, with the link Google's "Enable Workspace APIs" page gives (the console's menu may not show **APIs & Services** at the top level; on 2026-12-23 it did not): open `https://console.cloud.google.com/apis/enableflow;apiid=admin.googleapis.com`, check that the project shown is `russetleaf`, and select **Enable**.
7. **Brand the consent screen:** open `https://console.developers.google.com/auth/branding` (**Menu → Google Auth platform → Branding**), check that the project shown is `russetleaf`, and select **Get started**. **App name:** `russetleaf`; **User support email:** the operator's address; **Audience:** **Internal**, which limits "authorization requests to members of the organization"; **Contact information:** the operator's address. Agree to Google's user data policy, select **Continue**, then **Create**.
8. **Create the client:** open `https://console.developers.google.com/auth/clients` (**Menu → Google Auth platform → Clients**) and select **Create client**. **Application type:** **Web application**; **Name:** `rl-onprem-access`; under **Authorized JavaScript origins**, the URI `https://russetleaf.cloudflareaccess.com`; under **Authorized redirect URIs**, the URI `https://russetleaf.cloudflareaccess.com/cdn-cgi/access/callback`. Select **Create**.
9. **Save it in Bitwarden at once:** "you will only be able to view and download the full client secret once, at the time of its creation". In the desktop app, **+ Add**, then **Login**:
    - **Name:** `Google Workspace russetleaf - rl-onprem-access OAuth client`
    - **Username:** the **Client ID**, with its copy button
    - **Password:** the **Client secret**, with its copy button
    - **Notes:** `Google Cloud project russetleaf; Cloudflare Access login method`

    Select **Save**, then close Google's dialog.
10. **Trust internal apps in Workspace:** open `https://admin.google.com`, **Menu → Security → Access and data control → API controls**, select **Settings**, open **Internal apps**, check that **Trust internal apps** is checked (it was already on 2026-12-23), and if not, check it and **Save**. Cloudflare: "The Trust internal apps setting is disabled by default and must be enabled for Cloudflare Access to work correctly"; Google: "Changes can take up to 24 hours but typically happen more quickly."
11. **Check the item is found** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)). In a terminal, unlock the CLI on its own if `bw status` does not show `unlocked` (it prompts):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    n='Google Workspace russetleaf - rl-onprem-access OAuth client'
    bw sync
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end)")'
    unset n
    ```

    Expected: `1 item(s) named Google Workspace russetleaf - rl-onprem-access OAuth client`, then `username: set; password: set; notes: set`.

12. **After OpenTofu adds the login method,** authorize it and check that the item **works**, in a private window where only the Workspace account signs in to Google, and Cloudflare is signed in with its email, password and security key (not Google sign-in, which would bring the personal account in). In **Zero Trust → Integrations → Identity providers**, the Google Workspace row's **⋯ → Edit** (the page shows its **Callback URL**, and a yellow note that this integration does not support SCIM, which the project does not use); paste the **Client secret** from the Bitwarden item, since **Save** stays unavailable until a field changes; **Save**; follow the finish link that then appears, sign in as the Workspace administrator and authorize Cloudflare Access. Then **Test**, beside **Save** in the form or next to the row. Expected: "Your user identity and group membership should return." On 2026-12-24 it failed with "Failed to fetch group information from the identity provider" after all of this ([improvement I1-28](../improvements.md)); then `tofu plan` showed no changes, so the dashboard's save matches the code.

## Checks

- [ ] **Zero Trust → Settings** shows the team name `russetleaf`, and the plan is the Free plan.
- [ ] **Manage account → Settings → Access management → Account API tokens** lists `rl-onprem-opentofu`, with its two policies (five account permissions and four zone permissions) and an expiry one year away.
- [ ] Bitwarden has the item `Cloudflare russetleaf - rl-onprem-opentofu API token`, with the `Account ID` and `Zone ID` fields and the expiry date.
- [ ] Part 4 printed `"success": true` and `"status": "active"`.
- [ ] **Zero Trust → Integrations → Identity providers** lists Google Workspace, and its **Test** succeeds (Part 5).

## If something goes wrong

- **Account API tokens is missing from Manage account → Settings → Access management:** creating account tokens needs the account's Super Administrator role or the API Token Provisioning capability; the account's owner has the Super Administrator role. Check **Manage account → Settings → Access management → Account members**.
- **A permission is not in the list:** Cloudflare renames permission groups; pick the one its [permissions reference](https://developers.cloudflare.com/fundamentals/api/reference/permissions/) maps to the tunnel, Access applications and policies, Access identity providers, notifications, account rulesets, DNS, zone settings, the WAF and transform rules, and fix this guide.
- **Part 4 prints `"success": false`:** the token was copied wrong or the account ID is another account's. Roll the token: on **Account API tokens**, the token's **⋯** menu, then **Roll**, then **Confirm** (Cloudflare documents these labels for user tokens; the account token list may differ). Save the new value in the item, and run Part 4 again.
- **The token may have leaked:** follow the [credential leak runbook](../../runbooks/credential-leak.md).

## References

- Cloudflare: ["Get started"](https://developers.cloudflare.com/cloudflare-one/setup/) (the Zero Trust organization, the team name, the plan and payment step) and ["Getting started FAQ"](https://developers.cloudflare.com/cloudflare-one/faq/getting-started-faq/) (the team domain; the team name can be changed), checked 2026-12-17
- Cloudflare: ["Roll API tokens"](https://developers.cloudflare.com/fundamentals/api/how-to/roll-token/), checked 2026-12-17
- Bitwarden: ["Manage vault items"](https://bitwarden.com/help/managing-items/) and ["Custom fields"](https://bitwarden.com/help/custom-fields/), checked 2026-12-17
- Cloudflare: ["Account API tokens"](https://developers.cloudflare.com/fundamentals/api/get-started/account-owned-tokens/) (the click path, the permission policies, the expiration, the IP filter, the services that accept account tokens, the verify endpoint), checked 2026-12-17
- Google: ["Creating and managing organization resources"](https://docs.cloud.google.com/resource-manager/docs/creating-managing-organization) (the organization created at the first sign-in, the Organization Administrator role), ["Turn on or off additional Google services"](https://knowledge.workspace.google.com/admin/users/advanced/turn-on-or-off-additional-google-services) and ["Switch between accounts"](https://support.google.com/accounts/answer/1721977), checked 2026-12-23
- Google: ["Enable Google Workspace APIs"](https://developers.google.com/workspace/guides/enable-apis) (the Admin SDK API's enable link), ["Configure the OAuth consent screen"](https://developers.google.com/workspace/guides/configure-oauth-consent) (Branding, Audience) and ["Create access credentials"](https://developers.google.com/workspace/guides/create-credentials) (Clients), checked 2026-12-23
- Cloudflare: ["API token permissions"](https://developers.cloudflare.com/fundamentals/api/reference/permissions/), checked 2026-12-23
- Cloudflare: ["Create a response header transform rule via API"](https://developers.cloudflare.com/rules/transform/response-header-modification/create-api/) (Transform Rules and Account Rulesets), ["WAF custom rules"](https://developers.cloudflare.com/terraform/additional-configurations/waf-custom-rules/) (Zone WAF), ["Edit zone setting"](https://developers.cloudflare.com/api/resources/zones/subresources/settings/methods/edit/) (Zone Settings), ["Edit DNSSEC status"](https://developers.cloudflare.com/api/resources/dns/subresources/dnssec/methods/edit/) (DNS) and ["Create a webhook destination"](https://developers.cloudflare.com/api/resources/alerting/subresources/destinations/subresources/webhooks/methods/create/) (Notifications), checked 2026-12-23
- Cloudflare: ["Find account and zone IDs"](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/) (the account ID through search; the zone ID in the domain's **Overview**, **API** section), checked 2026-12-17
- Cloudflare: ["Zero Trust plans"](https://www.cloudflare.com/plans/zero-trust-services/) (the Free plan's 50 users), checked 2026-12-17
