# Setup guide: Google for Dex (OAuth client, service account and Workspace groups)

The step-by-step procedure for the Google pieces that Dex, the cluster's OIDC provider, needs before OpenTofu and Argo CD can build it (Phase 1 [step 4.7](../plan.md#step-47-cluster-access-oidc-sign-in-roles-and-sso), [step 4.7 spec](../../specs/phase-1/4.7-cluster-access.md)): the service account's **exemption from the service account key constraint** (decision 15A), the **service account** `rl-onprem-dex` with its JSON key and **domain-wide delegation** for reading groups (decision 2A), the **OAuth client** `rl-onprem-dex`, the three **Workspace groups** the cluster's roles bind to (decision 4A), and the **dedicated Workspace user** the service account impersonates, holding only **Groups Reader**, on a free Cloud Identity licence if the impersonation test allows it (decision 11C). OpenTofu then writes the client and the key to Secrets Manager (`russetleaf-infra/envs/onprem`, `secrets.tf`), where External Secrets reads them for Dex.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

> [!IMPORTANT]
> This guide was written on 2026-12-28 from Google's documentation, as a preparation of step 4.7, and has not yet been carried out; the verifier checked it on 2026-12-28 and its findings are applied. It goes through the verifier again, as `AGENTS.md` requires, before it is handed to the operator or followed. Decision 11 of the step 4.7 spec was answered C on 2026-12-28 (a dedicated user, Part 7); the names Part 7 needs were answered A on 2026-12-28: the user `russetleaf-dex-groups@russetleaf.dev` (decision 19) and its organizational unit `Service Users` (decision 20); and decision 21 was answered B the same day, so Part 7, step 2, leaves automatic Business Starter licensing on at the top level. These three answers were written into Part 7 on 2026-12-28 and have not yet been checked by the verifier. Decision 23 was answered B on 2026-12-29: Part 2, step 1, and Part 3, steps 3.1 and 7, were rewritten that day for roles that expire after four hours, with the condition panel's labels from Google's temporary access page, and have not yet been checked by the verifier. Decision 15 was answered A on 2026-12-28: Part 2 and Part 3, steps 3 to 7, were rewritten that day for the tag on the service account, from Google's pages read the same day, and have not yet been checked by the verifier.

Part 2, Part 3 up to the service account's client ID (step 4), and Part 4 come first, in that order, since Part 4 needs the client ID: Google says domain-wide delegation "can take up to 24 hours but typically happen more quickly", so it is started at the step's first hand-off ([roadmap, lead times](../roadmap.md#lead-times)). Part 7, steps 1 to 10, can follow in the same sitting; its impersonation test (step 11) waits until the delegation has taken effect, and comes before Dex depends on it (Part 8).

## Before starting

Have these ready:

- **The admin-only Workspace account** `<name>-admin@russetleaf.dev`, the super administrator, with a YubiKey for its sign-in; its password is in the Bitwarden item `Google Workspace russetleaf - super admin login`. The daily account, `<name>@russetleaf.dev`, holds no admin role and is used only where a step says so. Parts 1 to 7 cannot start until this account exists, with its own Business Starter licence (step 10a of the project review; [improvements list](../improvements.md), I1-127).
- **The Google Cloud project `russetleaf`,** created in the [Cloudflare Zero Trust setup guide](cloudflare-zero-trust.md#part-5-sign-in-with-google-once), Part 5, with its consent screen **Internal**.
- **Bitwarden:** the desktop app unlocked, and the `bw` CLI signed in to the project's data folder ([workstation Bitwarden setup guide](workstation-bitwarden.md)).
- **A private browser window** for every Google step, so no other Google Account is signed in.
- **Both YubiKeys,** `yubikey-primary` and `yubikey-backup`, and their FIDO2 PINs in `YubiKeys - PINs`, for Part 7's user.

## Part 1: Check the accounts and the project (changes nothing)

1. **Sign in as the admin-only account:** in a private window, open `https://admin.google.com` and sign in as `<name>-admin@russetleaf.dev`. Google asks, in order, for the account's password (from the Bitwarden item `Google Workspace russetleaf - super admin login`) and a touch of the YubiKey. **Expected:** the Admin console's home page, and the profile picture at the top right shows `<name>-admin@russetleaf.dev`.
2. **Check that the groups do not exist yet:** **Menu → Directory → Groups**. **Expected:** no group named `russetleaf-platform-admin`, `russetleaf-operator` or `russetleaf-read-only`. If one exists, check its members and settings against Part 6 instead of creating it again.
3. **Check the project:** in the same window, open `https://console.cloud.google.com/cloud-resource-manager` (**IAM & Admin → Manage resources**). **Expected:** the organization `russetleaf.dev` with the project `russetleaf` under it. Select the project in the project picker at the top.
4. **Check that the service account does not exist yet:** **Menu → IAM & Admin → Service accounts**, with the project `russetleaf` selected. **Expected:** no service account named `rl-onprem-dex`. If it exists, do not create a second one: go on from Part 3's step that is not done yet.
5. **Check whether key creation is blocked:** with the organization `russetleaf.dev` selected in the project picker, **Menu → IAM & Admin → Organization policies**, and in **Filter**, type `disableServiceAccountKeyCreation`. **Expected:** **Disable service account key creation** in its managed form (`iam.managed.disableServiceAccountKeyCreation`) shown as enforced, and the legacy form (`iam.disableServiceAccountKeyCreation`) not enforced. Google's page on secure-by-default organizations lists `constraints/iam.managed.disableServiceAccountKeyCreation` among the constraints enforced on new organizations ("Google Cloud security baseline constraints are enforced for all organizations created on or after May 3, 2024."), while its page on restricting service accounts still says of the legacy form: "If your organization was created on or after May 3, 2024, this constraint is enforced by default." Note which of the two is enforced: if the legacy form is enforced as well, Part 2's step 4 says what to do.

## Part 2: Prepare the key exemption for the service account (once)

Dex documents no keyless way to read Workspace groups from outside Google Cloud, so the service account needs a JSON key, which the constraint refuses (spec 4.7, decision 2A, an accepted departure from Google's secure-by-default baseline). Spec 4.7's decision 15, answered **A** on 2026-12-28, limits the exemption to the one service account `rl-onprem-dex`, after the procedure on Google's [troubleshooting page](https://docs.cloud.google.com/iam/docs/troubleshoot-org-policies): the organization is tagged `enforced`, the policy of the managed constraint is not enforced where a resource carries `not_enforced`, and only the service account is tagged `not_enforced` (Part 3, step 3, once it exists): "For each service account that you want to exempt from the organization policy, attach the `disableServiceAccountKeyCreation` tag and set its value to `not_enforced`." and "Setting a tag value for a service account in this way overrides the tag value inherited from the organization." That procedure names the legacy constraint ("disable the `iam.disableServiceAccountKeyCreation` constraint for your project"), while Google's [tag-policy page](https://docs.cloud.google.com/resource-manager/docs/organization-policy/tags-organization-policy) says: "Tags that are attached directly to supported service resources, such as Compute Engine instances, can be used in conditions for managed or custom constraints.", and its list of [services that support tags](https://docs.cloud.google.com/resource-manager/docs/tags/tags-supported-services) names Identity and Access Management's "Service accounts"; the legacy `iam.disableServiceAccountKeyCreation` is not on its list of legacy managed constraints that do ("Legacy managed constraints not on this list don't support conditions involving tags attached to service resources."). The two pages disagree, and neither names the managed constraint for this exemption: putting the condition on `iam.managed.disableServiceAccountKeyCreation` is the project's inference from the tag-policy page, not a procedure Google documents, and Part 3's key creation (step 5) settles it as the test; if Google refuses the key, the fallback of decision 15 (B, the project tag) follows in Part 3, step 6.

Google's pages list the roles: Organization Policy Administrator and Tag Administrator at the organization, with Organization Viewer "on the organization" and Tag Viewer "on the resources the tags are attached to" to see the tags ([creating and managing tags](https://docs.cloud.google.com/resource-manager/docs/tags/tags-creating-and-managing)); attaching a tag needs Tag User "on the tag value and the resources", and attaching one to a service account also needs the Service Account Admin role "on the service account" (Google's page on [tags for service accounts](https://docs.cloud.google.com/iam/docs/service-accounts-tags)). The super administrator holds Organization Administrator; whether that role lacks these permissions is unconfirmed, since Google's page on the Resource Manager roles has been read only in part, so the roles are granted for this part (decision 23). Spec 4.7's decision 23, answered **B** on 2026-12-29, has every role granted for the exemption, in step 1 and in Part 3, step 3.1, expire by itself four hours after step 1, through an IAM condition titled `Expires after Part 2`, as Google's [temporary access](https://docs.cloud.google.com/iam/docs/configuring-temporary-access) page describes ("This topic describes how to set temporary (expiring) access to Google Cloud resources"; its example condition is `request.time < timestamp("2020-07-01T00:00:00.000Z")`); the roles are still removed by hand in Part 3, step 7, once the key exists, so no expired binding is left in the policy. If Parts 2 and 3 run past the four hours, the grants lapse: repeat step 1 with a new expiry.

1. **Grant the roles for this part, each expiring four hours from now** (decision 23B):
    1. **Work out the expiry,** in a terminal on the workstation:

        ```bash
        date -u -d '+4 hours' +%Y-%m-%dT%H:%M:%SZ
        ```

        **Expected:** one line such as `2026-12-29T18:30:00Z`, the time four hours from now in UTC (the `Z`). Keep the terminal open: this value is `<expiry>` in every condition of this part and of Part 3, step 3.1, written in place of `<expiry>` when each expression is typed.
    2. **Grant the five roles with the condition:** with the organization `russetleaf.dev` selected, **Menu → IAM & Admin → IAM**; on the row of `<name>-admin@russetleaf.dev`, which already holds roles, select **Edit principal**. The **Edit permissions** panel opens. For each of **Organization Policy Administrator**, **Tag Administrator**, **Tag User**, **Tag Viewer** and **Organization Viewer**, in turn: select **Add another role**, then **Select a role** and the role; under **IAM condition (optional)** beside it, select **Add IAM condition**. In the **Edit condition** panel, enter the title `Expires after Part 2` (Google's page gives no label for the title field), select the **Condition editor** tab, and enter:

        ```text
        request.time < timestamp("<expiry>")
        ```

        with the value of sub-step 1 in place of `<expiry>`; select **Run Linter** if it is shown, then **Save**. Google's page also offers the **Condition builder** tab, with **Condition type** **Expiring Access**, but its steps do not say which time zone its date picker uses, so the editor and a UTC value are used here. When the five roles each show the condition, select **Save** in the **Edit permissions** panel. **Expected:** the account's row on **IAM** lists the five roles beside **Organization Administrator**, each marked with the condition `Expires after Part 2`. Changes can take a few minutes to apply. If the panel refuses a condition on a role, stop: the grant without a condition is option A of decision 23, not the answer.
2. **Create the tag key:** **Menu → IAM & Admin → Tags**, with the organization selected in the **Scope picker** at the top, then **Create**. **Tag key:** `disableServiceAccountKeyCreation`; **Tag key description:** `Exempts a resource from the service account key constraint (step 4.7)`; under **Tag values**, select **Predefined values**, then **Add value** twice: **Tag value** `enforced` (**Tag value description** `The constraint applies`) and **Tag value** `not_enforced` (**Tag value description** `The constraint does not apply`). Select **Create tag key**. **Expected:** the tag key listed with its two values. The names are Google's own, from its page on the constraint, not the project's naming standard, since the policy's condition names them.
3. **Tag the organization `enforced`:** **Menu → IAM & Admin → Manage resources**, select the organization `russetleaf.dev`, then **Tags**. In the **Tags** panel, **Select scope**, choose the organization `russetleaf.dev` and select **Open**; then **Add tag**, **Key** `disableServiceAccountKeyCreation`, **Value** `enforced`. Select **Save**, then **Confirm** in the **Confirm** dialog. **Expected:** the **Tags** panel of `russetleaf.dev` lists `disableServiceAccountKeyCreation: enforced` (Google documents no **Tags** column on **Manage resources**, so the panel is where it is checked); every project and service account under it inherits `enforced`.
4. **Add the exemption to the managed constraint's policy:** with the organization selected, **Menu → IAM & Admin → Organization policies**, filter for `iam.managed.disableServiceAccountKeyCreation`, and select it. On **Policy details**, select **Manage policy**; on **Edit policy**, select **Override parent's policy**. Select **Add rule**: **Enforcement** **Off**; **Add condition**, **Title** `Exempt not_enforced`, **Description** `Service accounts tagged not_enforced (step 4.7, decision 15A)`, **Condition type** **Tag**, **Operator** **has value**, and the namespaced name `<organization ID>/disableServiceAccountKeyCreation/not_enforced`, where `<organization ID>` is the number shown beside `russetleaf.dev` on **Manage resources** (in the **Condition editor**, the same condition reads `resource.matchTag('<organization ID>/disableServiceAccountKeyCreation', 'not_enforced')`); select **Save** on the condition. Select **Add rule** again, with no condition: **Enforcement** **On** (Google: "An organization policy with a condition enforced must have only one unconditional rule."). Select **Save**. **Expected:** **Policy details** shows two rules, the conditional one not enforced and the unconditional one enforced. If Part 1 found the legacy `iam.disableServiceAccountKeyCreation` enforced as well, which does not honour a tag on a service account, leave it as it is: Part 3's key creation is then refused, and Part 3, step 6 (the fallback) exempts the project from both. If the **Edit policy** page differs, follow the screen and record it here.

## Part 3: The service account and its key (once; the key yearly)

1. **Enable the Admin SDK API:** with the project `russetleaf` selected, **Menu → APIs & Services → Library**, search for `Admin SDK API`, select it, then **Enable**. **Expected:** the API's page shows **API enabled** (or **Manage**); Google does not document this text, so the screen decides.
2. **Create the service account:** **Menu → IAM & Admin → Service accounts**, then **Create service account**. **Service account name:** `rl-onprem-dex`; **Service account ID:** `rl-onprem-dex` (filled in from the name); **Service account description:** `Dex on rl-onprem: reads the Workspace groups through domain-wide delegation (step 4.7)`. Select **Create and continue**; grant it no role (the groups are read through delegation, not IAM), select **Continue**, then **Done**. **Expected:** `rl-onprem-dex@<project ID>.iam.gserviceaccount.com` in the list.
3. **Tag the service account `not_enforced`** (decision 15A). Google documents tagging a service account only with the gcloud CLI ("gcloud resource-manager tags bindings create"), not in the console, so this step runs in Cloud Shell, the console's own terminal, which comes "with the gcloud CLI" and signs in as the console's user; nothing is installed on the workstation.
    1. **Grant Service Account Admin on the service account, expiring with Part 2's roles** (decision 23B), the narrow grant first: on **Service accounts**, select the email address of `rl-onprem-dex`, then the **Permissions** tab; under **Principals with access to this service account**, select **Grant access**, enter `<name>-admin@russetleaf.dev`, **Select a role** **Service Account Admin**, then, under **IAM condition (optional)**, **Add IAM condition**, with the title `Expires after Part 2` and, on the **Condition editor** tab, `request.time < timestamp("<expiry>")`, with Part 2, step 1.1's value in place of `<expiry>`; **Save** in the **Edit condition** panel, then **Save**. Google's temporary access page documents the condition on the **IAM** page, not on a service account's **Permissions** tab, so the labels on this tab are to be checked by the verifier. **Expected:** the account's row lists **Service Account Admin** with the condition `Expires after Part 2`.

        **Only if the console refuses that grant** (the **Permissions** tab offers no condition, or **Save** fails because the account may not change the service account's policy): grant it on the project instead, with the same condition, a wider grant that covers every service account in `russetleaf` for the same four hours: with the project `russetleaf` selected, **Menu → IAM & Admin → IAM**, **Edit principal** on the row of `<name>-admin@russetleaf.dev` (or **Grant access** if the account has no row there), **Add another role**, **Service Account Admin**, **Add IAM condition** as above, **Save**, then **Save**. **Expected:** on the project's **IAM** page, the account's row lists **Service Account Admin** with the condition `Expires after Part 2`. Record in the step 4.7 spec's decision 23 that the project grant was needed.
    2. **Open Cloud Shell:** select **Activate Cloud Shell** in the console's toolbar at the top. **Expected:** a terminal in the bottom pane. If a dialog asks to authorize Cloud Shell to use the account's credentials (Google does not document it), accept it with its **Authorize** button.
    3. **Attach the tag and list it:** paste into Cloud Shell:

        ```bash
        org="$(gcloud organizations list --filter='displayName=russetleaf.dev' --format='value(name)')"
        org="${org#organizations/}"
        proj="$(gcloud projects list --filter='name=russetleaf' --format='value(projectId)')"
        sa="//iam.googleapis.com/projects/${proj}/serviceAccounts/rl-onprem-dex@${proj}.iam.gserviceaccount.com"
        echo "Organization ${org}, project ${proj}"
        gcloud resource-manager tags bindings create --tag-value="${org}/disableServiceAccountKeyCreation/not_enforced" --parent="${sa}"
        gcloud resource-manager tags bindings list --parent="${sa}" --effective
        ```

        **Expected:** `Organization <organization ID>, project <project ID>`, with the organization's number and the project's ID (a name, such as `russetleaf` or `russetleaf-<digits>`) both filled in (an empty one means the filter matched nothing: stop and check the names on **Manage resources**); the create command finishes without an error; the list shows the tag value of `not_enforced` (`tagValues/<number>`) for `disableServiceAccountKeyCreation`, attached directly to the service account, in place of the organization's `enforced` (the flag `--effective` shows "all effective TagBindings on the resource"; Google does not document the layout of its output, so the first run records it here). If the create command fails with an error about the resource's location, run it again with `--location=global` added (the flag is "not required if the resource is a global resource like projects, folders and organizations", and Google does not say how it treats a service account). Close Cloud Shell.
4. **Note its client ID for Part 4:** select the service account; on its **Details** tab, select **Show advanced settings**; under **Domain-wide delegation**, the **Client ID** (a number of about 21 digits; copy it with **Copy**) is the number Part 4 asks for. Leave the tab open.
5. **Create the key (the exemption's test),** after waiting about 7 minutes from step 3.3 and Part 2's step 4, since Google says "In general, tag changes take effect within 2 minutes. However, changes can potentially take up to 7 minutes to fully propagate across the system." ([tags overview](https://docs.cloud.google.com/resource-manager/docs/tags/tags-overview)): on the same service account, the **Keys** tab, **Add key → Create new key**, **Key type** **JSON**, then **Create**. **Expected:** the browser downloads `<project ID>-<12 characters>.json` to `~/Downloads`, and the **Keys** tab lists one key, user-managed: the tag on the service account exempts it, and no other service account in `russetleaf`. A refusal (Google's troubleshooting page shows the message of the gcloud CLI as "FAILED_PRECONDITION: Key creation is not allowed on this service account."; the console's text is not documented) may mean the tag and policy have not taken effect yet: wait 10 minutes and try once more; if it is still refused, go to step 6, otherwise skip step 6.
6. **Only if step 5 was refused: the fallback, the project tag** (decision 15's fallback, B, accepted in the answer of 2026-12-28): **Menu → IAM & Admin → Manage resources**, select the project `russetleaf`, then **Tags**. In the **Tags** panel, **Select scope**, choose the organization `russetleaf.dev` and select **Open**; then **Add tag**, **Key** `disableServiceAccountKeyCreation`, **Value** `not_enforced`. Select **Save**, then **Confirm** in the **Confirm** dialog. If Part 1 found the legacy `iam.disableServiceAccountKeyCreation` enforced, add the same two rules to its policy as Part 2's step 4 does for the managed one. Then repeat step 5. **Expected:** the **Tags** panel of `russetleaf` lists `disableServiceAccountKeyCreation: not_enforced` (no **Tags** column is documented), and the key is created. Record in the step 4.7 spec's decision 15 that the fallback was needed, and why (which constraint the message named), since every service account in `russetleaf` can then be given a key.
7. **Remove the roles granted for the exemption,** which no later step needs (a key rotation uses the tag, which stays): on the service account's **Permissions** tab, **Edit principal** on the row of `<name>-admin@russetleaf.dev`, **Delete** beside **Service Account Admin**, then **Save** (or, if step 3.1 used the fallback, the same on the project `russetleaf`'s **IAM** page); then, with the organization selected, **Menu → IAM & Admin → IAM**, **Edit principal** on the row of `<name>-admin@russetleaf.dev`, **Delete** beside each of **Organization Policy Administrator**, **Tag Administrator**, **Tag User**, **Tag Viewer** and **Organization Viewer**, then **Save**. **Expected:** the service account's **Permissions** tab (and, after the fallback, the project's **IAM** page) no longer lists **Service Account Admin** for the account, and its row on the organization's **IAM** lists **Organization Administrator** and the roles it had before Part 2, with no binding titled `Expires after Part 2` left.
8. **Save the key in Bitwarden and delete the file,** in a terminal. Check first whether the CLI is unlocked in this terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    Only if it prints `Bitwarden LOCKED`, unlock it, in a block of its own, since `bw unlock` asks for `Master password`: the Bitwarden master password of the project's account, typed from memory:

    ```bash
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then store the file as a **Note** item named `Google Workspace russetleaf - rl-onprem-dex service account key`, compare the stored note with the file byte for byte, and only then shred the file. The key is never shown:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Google Workspace russetleaf - rl-onprem-dex service account key'
    f="$(ls -t "${HOME}"/Downloads/*.json | head -1)"
    jq -e '.type == "service_account" and (.client_email | startswith("rl-onprem-dex@"))' "${f}" >/dev/null \
      && echo "Key file found: ${f##*/}" || { echo "No rl-onprem-dex key file in ~/Downloads"; f=''; }
    [ -n "${f}" ] && bw sync >/dev/null && bw get template item \
      | jq --rawfile notes "${f}" --arg name "${n}" \
        '.type = 2 | .secureNote = {type: 0} | .login = null | .name = $name | .notes = $notes' \
      | bw encode | bw create item >/dev/null && echo "Stored" || echo "Not stored"
    bw sync >/dev/null
    [ -n "${f}" ] && bw list items --search "${n}" | jq -j --arg n "${n}" \
      '[.[] | select(.name == $n)] | if length == 1 then .[0].notes else error("expected exactly one item named " + $n) end' \
      | cmp -s - "${f}" && echo "Bitwarden copy matches" && shred -u "${f}" && echo "Key file deleted"
    unset n f
    ```

    **Expected:** `Key file found: <project ID>-<12 characters>.json`, `Stored`, `Bitwarden copy matches` and `Key file deleted`. If `Bitwarden copy matches` is missing, the file stays: delete the item (`bw delete item <id> --permanent`, so the key does not sit in the Trash for 30 days, its ID from `bw list items --search 'rl-onprem-dex service account key' | jq -r '.[].id'`) and run the block again.
9. **Check the item is found** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Google Workspace russetleaf - rl-onprem-dex service account key'
    bw sync >/dev/null
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end); type service_account: \((.notes | fromjson | .type) == "service_account")")'
    unset n
    ```

    **Expected:** `1 item(s) named Google Workspace russetleaf - rl-onprem-dex service account key`, then `notes: set; type service_account: true`. That it **works** is checked by Part 7's impersonation test (step 11), once the delegation has taken effect.

## Part 4: Domain-wide delegation (once; started first)

1. **Authorize the service account for the groups scope only:** in the Admin console, signed in as `<name>-admin@russetleaf.dev`, **Menu → Security → Access and data control → API controls**, then **Manage Domain Wide Delegation**, then **Add new**. **Client ID:** the service account's **Client ID** from Part 3; **OAuth Scopes:** `https://www.googleapis.com/auth/admin.directory.group.readonly`, and no other (Dex: "delegate the `https://www.googleapis.com/auth/admin.directory.group.readonly` scope and only this scope"). Select **Authorize**. **Expected:** the client listed with that one scope. "If you get an error, the client ID might not be registered with Google or there might be duplicate or unsupported scopes": check the number against Part 3 and that only the one scope is entered. Google: "Changes can take up to 24 hours but typically happen more quickly."
2. **The impersonated user** is the dedicated user of Part 7, which holds only **Groups Reader** (decision 11C); Dex's `domainToAdminEmail` in `platform/dex/overlays/onprem/values.yaml` in `russetleaf-gitops` names it. Decision 19, answered A on 2026-12-28, names it `russetleaf-dex-groups@russetleaf.dev`.

## Part 5: The OAuth client (once; the secret yearly)

Google shows the secret in full only once, so have the Bitwarden desktop app open and unlocked first.

1. **Create the client:** in Google Cloud, with the project `russetleaf` selected, **Menu → Google Auth platform → Clients**, and select **Create Client**. Leave the AI agent checkbox unchecked (Google: "You can't change this setting after you create the client"). **Application type:** **Web application**; **Name:** `rl-onprem-dex`; no **Authorized JavaScript origins**; under **Authorized redirect URIs**, **Add URI**, `https://login.russetleaf.dev/callback`. Select **Create**. The consent screen is **Internal**, so Google itself refuses any account outside russetleaf.dev.
2. **Save it in Bitwarden at once:** in the desktop app, **+ Add**, then **Login**:
    - **Name:** `Google Workspace russetleaf - rl-onprem-dex OAuth client`
    - **Username:** the **Client ID**, with its copy button
    - **Password:** the **Client secret**, with its copy button
    - **Notes:** `Google Cloud project russetleaf; Dex's Google connector on rl-onprem`

    Select **Save**. Then close the dialog Google shows after **Create**, which lists **Client ID** and **Client secret** with copy buttons; Google does not document this dialog, so close it with the button at its lower right, only after the Bitwarden item is saved, since the secret is shown only once.
3. **Check the item is found:**

    In a new terminal, check Bitwarden first; hand over the unlock only if it prints `LOCKED`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    If it prints `Bitwarden LOCKED`, unlock it in a block of its own; `bw unlock` asks for the Bitwarden master password, from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Google Workspace russetleaf - rl-onprem-dex OAuth client'
    bw sync >/dev/null
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); username ends in .apps.googleusercontent.com: \((.login.username // "") | endswith(".apps.googleusercontent.com"))")'
    unset n
    ```

    **Expected:** `1 item(s) named Google Workspace russetleaf - rl-onprem-dex OAuth client`, then `username: set; password: set; username ends in .apps.googleusercontent.com: true`. That it **works** is checked in Part 8, by the first sign-in through Dex (a delay recorded as improvement I1-125).

## Part 6: The Workspace groups (once)

The groups the cluster's roles bind to ([naming standard](../../standards/naming.md), "ClusterRoles for people"), named with the project code as the standard names Google groups. They hold only Workspace users, and only an administrator changes their membership, so a change of role always passes the Admin console's sign-in with a security key (decision 3B).

1. **Create each group:** in the Admin console, signed in as `<name>-admin@russetleaf.dev`, **Menu → Directory → Groups**, then **Create group**, once for each row:

    | Group name | Group email | Description |
    |---|---|---|
    | `russetleaf-platform-admin` | `russetleaf-platform-admin@russetleaf.dev` | `Cluster role platform-admin (step 4.7): joined when needed, left after` |
    | `russetleaf-operator` | `russetleaf-operator@russetleaf.dev` | `Cluster role operator (step 4.7): the daily role` |
    | `russetleaf-read-only` | `russetleaf-read-only@russetleaf.dev` | `Cluster role read-only (step 4.7)` |

    Leave the field for group owners empty, select **Next**, leave **Security** unchecked, select **Next**; as the access type, **Restricted**, then set **Who can join the group** to **Only invited users** and **Allow external members in the group** off. Select **Next**, leave **Restrict membership** off, and select **Create Group**. **Expected:** the three groups in **Directory → Groups**, each with 0 members.
2. **Make the daily account an operator:** select `russetleaf-operator`, then **Add members** (the add members icon). Type the first characters of `<name>@russetleaf.dev`, select it, and select **Add To Group** (new members get the Member role; the dialog offers no role choice). **Expected:** the group shows 1 member, `<name>@russetleaf.dev`. `russetleaf-platform-admin` and `russetleaf-read-only` stay empty; the daily account joins `russetleaf-platform-admin` the same way when the role is needed, and leaves it after (**Members**, the member's checkbox, **Remove member**; Google's page does not document removing a member, so follow the screen).
3. **Sign out** of the Admin console.

## Part 7: Dex's Workspace user and the impersonation test (once)

Dex's service account reads groups as the Workspace user named in Dex's `domainToAdminEmail`, which Dex says must hold "a minimum of the `Groups Reader (BETA)` Role". That user is a dedicated one that holds only **Groups Reader** and that no person uses for work (spec 4.7, decision 11, answered C on 2026-12-28). Its name is `russetleaf-dex-groups@russetleaf.dev` (decision 19, answered A on 2026-12-28), and its organizational unit is `Service Users` (decision 20, answered A on 2026-12-28). It is given a free Cloud Identity licence first; a Business Starter licence is assigned only if the impersonation test in step 11 fails because the user has no Google Workspace licence (step 12).

Google, on Cloud Identity Free in a Workspace organization: "The free edition of Cloud Identity uses site-based licensing, which means you don't need to assign licenses. When you add a new user, they automatically get a free Cloud Identity license. They also get any licenses you assign for a different service, such as Google Workspace or Cloud Identity Premium." ([How licensing works for Cloud Identity](https://docs.cloud.google.com/identity/docs/how-to/how-licensing-works-for-cloud-identity)); and "If you have automatic licensing turned on for Google Workspace, the users also automatically get a paid Google Workspace license." ([Turn off automatic Google Workspace licensing during setup](https://docs.cloud.google.com/identity/docs/how-to/turn-off-automatic-google-workspace-licensing-during-setup)). So Business Starter's automatic licensing is turned off for the user's organizational unit before the user is created. No Google page read says whether a user without a Google Workspace licence can be impersonated for the Directory API, which is why step 11 tests it before Dex depends on it.

Every step is done in the Admin console, `https://admin.google.com`, signed in as `<name>-admin@russetleaf.dev` in a private window, unless the step says otherwise. Have both YubiKeys at hand for step 9.

**Step 0. Sign in as the admin-only account:** in a new private window, open `https://admin.google.com` and sign in as `<name>-admin@russetleaf.dev`. Google asks, in order, for the account's password (from the Bitwarden item `Google Workspace russetleaf - super admin login`) and a touch of the YubiKey (`yubikey-primary` or `yubikey-backup`). **Expected:** the Admin console's home page, and the profile picture at the top right shows `<name>-admin@russetleaf.dev`. If another account shows, sign out and start again in a new private window.

1. **Check that the user does not exist yet (changes nothing):** **Menu → Directory → Users**, and in the search box at the top, type the first characters of `russetleaf-dex-groups`. **Expected:** no user with that address. If it exists, check its organizational unit, licences and roles against steps 2 to 7 instead of creating it again.
2. **Add Cloud Identity Free, with automatic Business Starter licensing left on at the top level** (spec 4.7, decision 21, answered B on 2026-12-28). First, read-only: **Menu → Billing → Subscriptions**. **Expected:** **Google Workspace Business Starter** listed, and **Cloud Identity Free** not listed; if **Cloud Identity Free** is already listed, go on to step 3. Then **Menu → Billing → Buy or upgrade**. On the left, select **Cloud Identity**; next to **Cloud Identity Free**, select **Get Started**, and follow the screens. Where the setup offers the **Switch off Auto-Assign** box, which is checked by default, **uncheck** it, so that Business Starter's automatic licensing stays on for the organization and each person's account made later still gets its licence; step 4 turns it off for `Service Users` alone. This is the route Google's [page](https://docs.cloud.google.com/identity/docs/how-to/turn-off-automatic-google-workspace-licensing-during-setup) gives for this case: "If you decide to leave automatic licensing on for Google Workspace, you can still add free Cloud Identity-only users. Just select or create an organization for your Cloud Identity users and turn off Google Workspace automatic licensing for that organization. Then add the users to the organization." The same page recommends keeping the box checked for one subscription; decision 21 records the departure. Google says "If you aren't using a super administrator account, you can't complete these steps." The final button of the setup screens is not documented by Google: it is the one that confirms the free subscription. **Expected:** **Menu → Billing → Subscriptions** lists **Cloud Identity Free** beside **Google Workspace Business Starter** (this page is not documented in the pages read; follow the screen). If **Buy or upgrade** shows **Cloud Identity Free** as already active, go on to step 3.
3. **Create the organizational unit:** **Menu → Directory → Organizational units**. First, read-only: **Expected:** no unit named `Service Users` under `russetleaf.dev`; if it exists, check its description and parent against this step and go on to step 4. Point to the top-level organization, `russetleaf.dev`, and select **Create new organizational unit**. **Name of organizational unit:** `Service Users`; **Description:** `Workspace users that only a service uses; no automatic Google Workspace licence (step 4.7)`; leave **Parent organizational unit** as `russetleaf.dev`. Select **Create**. **Expected:** `Service Users` listed under `russetleaf.dev`.
4. **Turn off Business Starter's automatic licensing for the unit:** **Menu → Billing → License settings**. First, read-only: with `russetleaf.dev` selected at the left, note the **Automatic licensing** field of **Google Workspace Business Starter**. **Expected:** **On**, since step 2 left the box unchecked (decision 21B). If it shows **Off**, the box was left checked: turn it on again for the top level before going on (point to **Google Workspace Business Starter**, select **Edit**, select **On**, then **Save**; these labels are to be checked by the verifier), and check that the field shows **On**. Then select `Service Users` at the left. **Expected:** the field shows **On**, inherited; if it already shows **Off** with an override, go on to step 5. Point to **Google Workspace Business Starter** and select **Edit**; select the down arrow, select **Off**, then select **Override**. **Expected:** on **License settings**, with `Service Users` selected, the **Automatic licensing** field of **Google Workspace Business Starter** shows **Off**. Google allows this per unit once there is "At least one organizational unit under your top-level organizational unit" and "A subscription to more than one Google service", which steps 2 and 3 give; with "A subscription to a paid service and a free one ... You can only set automatic licensing at the organization level for the paid service", so Cloud Identity Free shows no such setting. The override keeps the unit unlicensed even if the top level's setting is turned on again later.
5. **Create the user's Bitwarden item first,** in the desktop app: **+ Add**, then **Login**:
    - **Name:** `Google Workspace russetleaf - Dex service user login`
    - **Username:** `russetleaf-dex-groups@russetleaf.dev`
    - **Password:** generated as an **account password** ([generated passwords and passphrases](account-sign-in.md#generated-passwords-and-passphrases)): **Password**, **Length** 24, **A-Z**, **a-z**, **0-9** and **!@#$%^&\*** on, **Minimum numbers** 1, **Minimum special** 1
    - **Notes:** `Dex's Workspace user on rl-onprem: holds only Groups Reader; impersonated by the service account rl-onprem-dex; never used for work (step 4.7, decision 11)`

    Select **Save**. **Expected:** the item `Google Workspace russetleaf - Dex service user login` appears in the vault's list.
6. **Check the item is found:** in a terminal, check Bitwarden first; hand over the unlock only if it prints `LOCKED`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    If it prints `Bitwarden LOCKED`, unlock it in a block of its own; `bw unlock` asks for `Master password`, the Bitwarden master password of the project's account, from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Google Workspace russetleaf - Dex service user login'
    bw sync >/dev/null
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(.login.username // "empty"); password: \(if (.login.password // "") == "" then "empty" else "set" end)")'
    unset n
    ```

    **Expected:** `1 item(s) named Google Workspace russetleaf - Dex service user login`, then `username: russetleaf-dex-groups@russetleaf.dev; password: set`. That the password **works** is checked by the sign-ins of step 9, not here: the password can be used only once step 7 has created the user and step 9 has registered its keys, since the organization enforces security keys.
7. **Create the user in the unit:** **Menu → Directory → Users**, then **Add new user** at the top of the list. **First name** `Dex`, **Last name** `Service user` (Google's page names these together as "First and last name" and does not give the field labels; follow the screen); **Primary email** `russetleaf-dex-groups`, with `russetleaf.dev` after the `@`; no **Secondary email** and no **Phone number**. Select **Manage user's password, organizational unit, and profile photo**: beside **Organizational unit**, select **Edit**, choose `Service Users`; for **Password**, select the option to create the password and paste it from the Bitwarden item (copy button of its **Password** field), and clear any option that asks for a password change at the next sign-in, since the password is already a generated one kept in Bitwarden (Google's page says only "Password —Select an available option.", and does not name the options). Select **Add New User**, then **Done**, without selecting **Preview And Send** ("to email complete account details") or **Copy Password**. **Expected:** `russetleaf-dex-groups@russetleaf.dev` in **Directory → Users**, in `Service Users`. Open its account page, scroll down and select **Licenses**. **Expected:** **Cloud Identity Free** assigned and **Google Workspace Business Starter** not assigned. If Business Starter is assigned, step 4 did not take effect: switch its **Status** off, select **Save**, and check step 4.
8. **Assign Groups Reader:** on the user's account page, scroll down and select **Admin roles and privileges**. Next to **Groups Reader**, select **Assigned** (if **Assigned** is not shown, select anywhere under **Roles** to show the switches). Check the role's group scope, whose default Google does not document ("(Optional) For Groups Reader or Groups Editor roles, you can limit which groups can be viewed or edited with this role. For example, you can limit access to security groups, extend access to all groups, or exclude access to security or locked groups."): it must include non-security groups, since the role groups are not security groups (Part 6, **Security** unchecked), so if it is limited to security groups, extend it to all groups. Leave **All organizational units** as it is. Select **Save**. **Expected:** **Admin roles and privileges** lists **Groups Reader**, with a group scope that includes non-security groups, and no other role. Google: Groups Reader "Can read Groups information, but can't change or update it." ([prebuilt administrator roles](https://knowledge.workspace.google.com/admin/users/prebuilt-administrator-roles)).
9. **Register the user's security keys, then sign in with each:** the organization enforces **Only security key** with no new-user enrollment period ([Google Workspace setup guide](google-workspace.md#part-3-the-accounts-sign-in), Part 3, step 3), so the first sign-in uses a backup code that the administrator generates, valid during the one-day grace period ("If you select Only security key, set the 2-Step Verification policy suspension grace period. This period lets users sign in with a backup verification code that you generate for the user").
    1. Right before sub-step 2, since the grace period "starts when you generate the verification code": on the user's account page, select **Security**, then **2-step verification**, then **Get Backup Verification Codes**. Copy one code into the Bitwarden item's **Notes**, on a new line after the text already there, as `First sign-in backup code: <code>`, and select **Save**; close the codes without saving the others, since the user registers keys at once. Google documents the code for a user who has lost a key ("The user can sign in to their account using a password and the backup code."), not for a first sign-in; if it is refused, use the enrollment period below. **Expected:** the item's **Notes** end with the line `First sign-in backup code: <code>`.
    2. In a new private window, open `https://accounts.google.com` and sign in as `russetleaf-dex-groups@russetleaf.dev`. Google asks, in order, for the password (from the item `Google Workspace russetleaf - Dex service user login`) and for a second step: choose the backup code and enter the code from the item's **Notes**. Accept Google's terms when they are shown. **Expected:** the Google Account's home page for `russetleaf-dex-groups@russetleaf.dev`.
    3. Register `yubikey-primary`, then `yubikey-backup`, as in the [Google Workspace setup guide](google-workspace.md#part-3-the-accounts-sign-in), Part 3, step 2: open `https://myaccount.google.com/signinoptions/passkeys` (or **Security & sign-in**, then **Passkeys and security keys**), **Create a passkey**, **Use another device**, then the browser's prompts: insert the key, enter its FIDO2 PIN from `YubiKeys - PINs` when Firefox asks, and touch it. **Expected:** both keys listed.
    4. Remove the code's line from the item's **Notes** and select **Save** (the code is spent). **Expected:** the item's **Notes** hold only the text of step 5.
    5. Close the window. Sign in again in a new private window with the password from the item and `yubikey-primary` (its touch), then in another new private window with `yubikey-backup`. **Expected:** each sign-in reaches the account's home page. These two sign-ins are the item's **works** check. Close both windows.

    The user is not enrolled in Advanced Protection: decision 11 asks for its own security keys only, and no Google page read says how Advanced Protection affects a user that a service account impersonates.

    If Google refuses the backup code at the first sign-in, give the unit (Google's page confirms the period) a one-day enrollment period instead: **Menu → Security → Authentication → 2-step verification**, select `Service Users` at the left, set **New user enrollment period** to 1 day ("During this period, users can sign in with just their passwords."), select **Override**, sign in with the password and register the keys as in sub-step 3, then set the unit back to **Inherit** and check that the main page shows no enrollment period for it.
10. **Check the user's licences again, then sign out:** **Menu → Directory → Users**, open the account page of `russetleaf-dex-groups@russetleaf.dev`, scroll down and select **Licenses**, since "It can take up to 24 hours for an automatically assigned license to take effect" ([Assign, remove, and reassign licenses](https://knowledge.workspace.google.com/admin/billing/assign-remove-and-reassign-licenses)). **Expected:** **Cloud Identity Free** assigned and **Google Workspace Business Starter** not assigned. If Business Starter is assigned, step 4 did not take effect: switch its **Status** off, select **Save**, and check step 4. Then sign out of the Admin console (the profile picture at the top right, then **Sign out**). **Expected:** Google's sign-in page.
11. **The impersonation test** (read-only; once Part 4's delegation has had time to take effect: "Changes can take up to 24 hours but typically happen more quickly."): with the service account key from Bitwarden, request a token for the groups scope as `russetleaf-dex-groups@russetleaf.dev`, then list the domain's groups, as Dex's connector does. The JWT follows Google's [OAuth 2.0 for server to server applications](https://developers.google.com/identity/protocols/oauth2/service-account) page, HTTP/REST: the header `{"alg":"RS256","typ":"JWT","kid":...}`, the claims `iss` (the service account's email), `sub` ("The email address of the user for which the application is requesting delegated access"), `scope`, `aud` ("When making an access token request this value is always `https://oauth2.googleapis.com/token`"), `iat` and `exp` ("a maximum of 1 hour after the issued time"), signed with "SHA256withRSA", and exchanged with `grant_type` `urn:ietf:params:oauth:grant-type:jwt-bearer`; the call is the Directory API's [`groups.list`](https://developers.google.com/workspace/admin/directory/reference/rest/v1/groups/list), `GET https://admin.googleapis.com/admin/directory/v1/groups` with `domain`, which accepts the scope `https://www.googleapis.com/auth/admin.directory.group.readonly`. The key and the token are never shown or written to a file. In a terminal, check Bitwarden first; hand over the unlock only if it prints `LOCKED`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    If it prints `Bitwarden LOCKED`, unlock it in a block of its own; `bw unlock` asks for `Master password`, the Bitwarden master password of the project's account, from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    sub='russetleaf-dex-groups@russetleaf.dev'
    n='Google Workspace russetleaf - rl-onprem-dex service account key'
    b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
    bw sync >/dev/null
    key="$(bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | if length == 1 then .[0].notes else error("expected exactly one item named " + $n) end')"
    now="$(date +%s)"
    header="$(jq -cn --arg kid "$(jq -r .private_key_id <<<"${key}")" '{alg: "RS256", typ: "JWT", kid: $kid}' | b64url)"
    claims="$(jq -cn --arg iss "$(jq -r .client_email <<<"${key}")" --arg sub "${sub}" --argjson iat "${now}" \
      '{iss: $iss, sub: $sub, scope: "https://www.googleapis.com/auth/admin.directory.group.readonly", aud: "https://oauth2.googleapis.com/token", iat: $iat, exp: ($iat + 300)}' | b64url)"
    sig="$(printf '%s.%s' "${header}" "${claims}" | openssl dgst -sha256 -sign <(jq -r .private_key <<<"${key}") | b64url)"
    resp="$(curl -s https://oauth2.googleapis.com/token --data-urlencode 'grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer' --data-urlencode "assertion=${header}.${claims}.${sig}")"
    token="$(jq -r '.access_token // empty' <<<"${resp}")"
    if [ -n "${token}" ]; then echo "Token issued for ${sub}"; else echo "Token refused for ${sub}: $(jq -r '"\(.error): \(.error_description)"' <<<"${resp}")"; fi
    [ -n "${token}" ] && curl -s -H @<(printf 'Authorization: Bearer %s\n' "${token}") 'https://admin.googleapis.com/admin/directory/v1/groups?domain=russetleaf.dev&maxResults=200' \
      | jq -r 'if .error then "Groups refused: \(.error.code) \(.error.message)" else "Groups listed: \(.groups // [] | length)" end'
    unset sub n key now header claims sig resp token
    ```

    **Expected:** `Token issued for russetleaf-dex-groups@russetleaf.dev`, then `Groups listed: <n>`, where `<n>` is the number of groups in **Directory → Groups** (the three role groups of Part 6 and the groups made in step 0.1). This is also the **works** check of the item `Google Workspace russetleaf - rl-onprem-dex service account key` (Part 3, step 6). The free route has passed: record the result in the step 4.7 spec, and leave the user on Cloud Identity Free.

    If the output differs:
    - `Token refused ... unauthorized_client`: the delegation (Part 4) has not taken effect yet, or its client ID or scope differs; check Part 4 and run the block again after some hours, within the 24 hours Google gives.
    - `Token refused` with another error, or `Groups refused: 403`: run the same block once with `sub='<name>-admin@russetleaf.dev'` (the super administrator, licensed; a read-only call through the same single scope) as a control. If the control lists the groups while `russetleaf-dex-groups` is refused, the cause is the user, not the key or the delegation: check step 8's role, then go to step 12. If the control is refused too, read its error first: the super administrator is enrolled in Advanced Protection, which can refuse access that Google's other controls allow, so a refused control may come from Advanced Protection rather than from the key or the delegation; when the error does not point to Advanced Protection, the cause is the key or the delegation: check Parts 3 and 4.
12. **Only if step 11 shows the user cannot be impersonated without a Workspace licence: assign Business Starter.** This needs a free Business Starter licence on the subscription; if none is free, buy one first (**Menu → Billing → Subscriptions**, the Business Starter subscription, then the option to add licences; at $7.00 a user a month on the Annual/Fixed-Term Plan, as decision 11 records (check the price the **Subscriptions** page shows before buying); the pages read do not give this click path, so follow the screen). Signed in as `<name>-admin@russetleaf.dev`: **Menu → Directory → Users**, open the account page of `russetleaf-dex-groups@russetleaf.dev`, scroll down and select **Licenses**, select any service to show the switches, and switch **Google Workspace Business Starter** on in the **Status** column; select **Save**. **Expected:** the user's **Licenses** shows **Google Workspace Business Starter** assigned. Google says "It can take up to 24 hours for Google services to be available to the new user"; run step 11's block again. **Expected:** as step 11. Record in the step 4.7 spec and the decision log that the free route failed, with the error step 11 showed, and add the licence to the [supplier register](../../security/suppliers.md)'s Google Workspace row.

## Part 8: After Dex runs (the works checks)

Once OpenTofu has written the Secrets Manager entries (`envs/onprem` README, Part 1, with the three `TF_VAR_dex_*` variables) and Argo CD has synced the `dex` Application, with Part 7's impersonation test passed and decision 19's name in `domainToAdminEmail`:

1. **On a fresh bootstrap only, restart Grafana once,** so it reads its client secret from the Secret the `dex` Application creates (`bootstrap/onprem/README.md` in `russetleaf-gitops`), with the WireGuard tunnel up and the admin kubeconfig:

    ```bash
    kubectl -n monitoring get secret monitoring-grafana-dex-client -o jsonpath='{.data.client-secret}' | wc -c
    kubectl -n monitoring rollout restart deployment/monitoring-grafana
    kubectl -n monitoring rollout status deployment/monitoring-grafana --timeout=5m
    ```

    **Expected:** a number above 40 (the encoded secret's length), `deployment.apps/monitoring-grafana restarted`, then `successfully rolled out`.
2. **The OAuth client and the service account key work,** with kubelogin (`kubectl oidc-login`, from the docs repo's `.mise.toml`): in a terminal, run

    ```bash
    kubectl oidc-login setup --oidc-issuer-url=https://login.russetleaf.dev --oidc-client-id=kubernetes --oidc-extra-scope=email,groups,offline_access
    ```

    A browser opens on `login.russetleaf.dev`: Cloudflare Access asks for its one-time PIN (sent to the operator's address), then Google asks to sign in; sign in as the daily account `<name>@russetleaf.dev`, with its password from `Google Workspace russetleaf - operator login` and a YubiKey touch. **Expected:** the terminal prints `You got the token with the following claims:`, then the ID token's claims, with `"email": "<name>@russetleaf.dev"`, `"email_verified": true` and `"groups": ["russetleaf-operator@russetleaf.dev"]`. The Google sign-in shows the OAuth client works; the groups show the service account key and the delegation work. A Dex page saying the user is not in any of the required groups, while the daily account is in `russetleaf-operator`, means the delegation has not taken effect yet, or Part 7's user cannot read groups: run Part 7's step 11 again.
3. **The organization Security is organization 2:** join `russetleaf-platform-admin` as in Part 6, sign in to `https://monitoring.russetleaf.dev` (Google sign-in through Dex), and open `https://monitoring.russetleaf.dev/api/orgs/2`. **Expected:** JSON with `"id":2` and `"name":"Security"`. Then leave the group again.
4. **Whether Access logs the public paths:** run `curl -s -o /dev/null -w '%{http_code}\n' https://login.russetleaf.dev/.well-known/openid-configuration`, which prints `200`, then in the Cloudflare dashboard, **Zero Trust → Insights → Logs**, then **Access authentication logs**, filtered by the application `login.russetleaf.dev`. Record in the step 4.7 spec whether the request appears.

## Checks

- [ ] **Organization policies** shows `iam.managed.disableServiceAccountKeyCreation` with two rules; the organization `russetleaf.dev` carries the tag `disableServiceAccountKeyCreation: enforced` and the service account `rl-onprem-dex` the value `not_enforced` (Part 2; Part 3, step 3), and the project `russetleaf` carries no such tag unless the fallback (Part 3, step 6) was needed and recorded in the spec; the admin-only account no longer holds the five roles of Part 2, step 1, nor Service Account Admin on the service account.
- [ ] The service account `rl-onprem-dex` exists with one user-managed key, and no role (Part 3); the key file is gone from `~/Downloads`.
- [ ] **Manage Domain Wide Delegation** lists the service account's client ID with the one scope `https://www.googleapis.com/auth/admin.directory.group.readonly` (Part 4).
- [ ] **Google Auth platform → Clients** lists `rl-onprem-dex`, a web application with the one redirect URI `https://login.russetleaf.dev/callback` (Part 5).
- [ ] The three groups exist, restricted, with the daily account the only member of `russetleaf-operator` (Part 6).
- [ ] Cloud Identity Free is subscribed; `Service Users` has Business Starter's automatic licensing **Off**; `russetleaf-dex-groups@russetleaf.dev` is in it, with **Groups Reader** as its only admin role, two security keys, and Cloud Identity Free as its only licence (or Business Starter, if step 12 was needed) (Part 7).
- [ ] The impersonation test lists the groups as `russetleaf-dex-groups@russetleaf.dev` (Part 7, step 11).
- [ ] Bitwarden has `Google Workspace russetleaf - rl-onprem-dex service account key`, `Google Workspace russetleaf - rl-onprem-dex OAuth client` and `Google Workspace russetleaf - Dex service user login`, each found once; the key works (Part 7, step 11), the user's password works (Part 7, step 9), and the client works (Part 8, step 2).

## If something goes wrong

- **Add another role does not offer a role:** Google renames roles; pick the one whose ID is `roles/orgpolicy.policyAdmin`, `roles/resourcemanager.tagAdmin`, `roles/resourcemanager.tagUser`, `roles/resourcemanager.tagViewer` or `roles/resourcemanager.organizationViewer`, and fix this guide.
- **Create new key still says key creation is disabled after Part 3, step 3:** check which constraint the message names, that its policy has the conditional rule with the organization's ID in the tag's name, and that `gcloud resource-manager tags bindings list --parent=<the service account's full name> --effective` shows `not_enforced`; a refusal that names either constraint, `iam.disableServiceAccountKeyCreation` or `iam.managed.disableServiceAccountKeyCreation`, after the wait and the retry of step 5, leads to the fallback (Part 3, step 6).
- **The key or the client secret may have leaked:** follow the [credential leak runbook](../../runbooks/credential-leak.md); a service account key is deleted on its **Keys** tab and a new one created as in Part 3, and a client secret is replaced on the client's page.

## References

- Google Cloud: ["Troubleshoot organization policy errors for service accounts"](https://docs.cloud.google.com/iam/docs/troubleshoot-org-policies) (the constraint, the roles, the exemption by the tag `disableServiceAccountKeyCreation` and its condition), checked 2026-12-28
- Google Cloud: ["Creating and managing tags"](https://docs.cloud.google.com/resource-manager/docs/tags/tags-creating-and-managing) (creating a tag key with predefined values, attaching a tag to an organization or a project, the roles), checked 2026-12-28
- Google Cloud: ["Setting an organization policy with tags"](https://docs.cloud.google.com/resource-manager/docs/organization-policy/tags-organization-policy) (**Manage policy**, **Override parent's policy**, **Add rule**, **Add condition**, **Condition type** **Tag**, **has value**, `resource.matchTag`), checked 2026-12-28
- Google Cloud: ["Creating and managing tags for service accounts"](https://docs.cloud.google.com/iam/docs/service-accounts-tags) (gcloud only, `gcloud resource-manager tags bindings create`, the `//iam.googleapis.com/` name, Service Account Admin and Tag User), checked 2026-12-28
- Google Cloud: ["gcloud resource-manager tags bindings create"](https://docs.cloud.google.com/sdk/gcloud/reference/resource-manager/tags/bindings/create) and ["gcloud resource-manager tags bindings list"](https://docs.cloud.google.com/sdk/gcloud/reference/resource-manager/tags/bindings/list) (the namespaced value `{org_id}/{tag_key_short_name}/{short_name}`, `--effective`), checked 2026-12-28
- Google Cloud: ["Manage access to service accounts"](https://docs.cloud.google.com/iam/docs/manage-access-service-accounts) (**Permissions**, **Grant access**, **Select a role**, **Edit principal**, **Delete**, **Save**), checked 2026-12-28
- Google Cloud: ["Launch Cloud Shell"](https://docs.cloud.google.com/shell/docs/launching-cloud-shell) (**Activate Cloud Shell**, the gcloud CLI), checked 2026-12-28
- Google Cloud: ["Secure-by-default organizations"](https://docs.cloud.google.com/resource-manager/docs/secure-by-default-organizations) (`iam.managed.disableServiceAccountKeyCreation` enforced on organizations created on or after May 3, 2024) and ["Restrict service account usage"](https://docs.cloud.google.com/organization-policy/restrict-service-accounts) (the managed and legacy constraints), checked 2026-12-28
- Google Cloud: ["Services that support tags"](https://docs.cloud.google.com/resource-manager/docs/tags/tags-supported-services) (Identity and Access Management's service accounts among the supported service resources), checked 2026-12-28
- Google Workspace Admin Help: ["Control API access with domain-wide delegation"](https://knowledge.workspace.google.com/admin/apps/control-api-access-with-domain-wide-delegation) (the click path, **Add new**, **Client ID**, **OAuth Scopes**, **Authorize**, up to 24 hours), checked 2026-12-28
- Google Workspace Admin Help: ["Create a group in your organization"](https://knowledge.workspace.google.com/admin/groups/create-a-group-in-your-organization) (the group's fields, the access types and settings, **Create Group**, **Add members**), checked 2026-12-28
- Google Cloud: ["Add Cloud Identity licenses to your organization's Google Workspace account"](https://docs.cloud.google.com/identity/docs/how-to/add-cloud-identity-licenses) (**Billing > Buy or upgrade**, **Cloud Identity**, **Get Started**, the super administrator), checked 2026-12-28
- Google Cloud: ["How licensing works for Cloud Identity"](https://docs.cloud.google.com/identity/docs/how-to/how-licensing-works-for-cloud-identity) (site-based licensing of the free edition), checked 2026-12-28
- Google Cloud: ["Turn off automatic Google Workspace licensing during setup"](https://docs.cloud.google.com/identity/docs/how-to/turn-off-automatic-google-workspace-licensing-during-setup) (**Switch off Auto-Assign**, units with automatic licensing off get only Cloud Identity), checked 2026-12-28
- Google Workspace Admin Help: ["About automatic licensing for organizational units"](https://knowledge.workspace.google.com/admin/billing/about-automatic-licensing-for-organizational-units) and ["Set automatic licensing for organizational units"](https://knowledge.workspace.google.com/admin/billing/set-automatic-licensing-for-organizational-units) (the conditions, **License settings**, **Edit**, **Off**, **Override**), checked 2026-12-28
- Google Workspace Admin Help: ["Add an organizational unit"](https://knowledge.workspace.google.com/admin/users/advanced/add-an-organizational-unit) (**Create new organizational unit**, **Name of organizational unit**, **Create**), checked 2026-12-28
- Google Workspace Admin Help: ["Add an account for a new user"](https://knowledge.workspace.google.com/admin/users/add-an-account-for-a-new-user) (**Add new user**, **Manage user's password, organizational unit, and profile photo**, **Add New User**, **Preview And Send**, **Done**), checked 2026-12-28
- Google Workspace Admin Help: ["Assign specific admin roles"](https://knowledge.workspace.google.com/admin/users/assign-specific-admin-roles) (**Admin roles and privileges**, **Assigned**, the Groups Reader group scope, **Save**) and ["Assign, remove, and reassign licenses"](https://knowledge.workspace.google.com/admin/billing/assign-remove-and-reassign-licenses) (**Licenses**, the **Status** switch, **Save**, up to 24 hours for an automatically assigned licence), checked 2026-12-28
- Google Workspace Admin Help: ["Deploy 2-Step Verification"](https://knowledge.workspace.google.com/admin/security/deploy-2-step-verification) (the grace period, **New user enrollment period**) and ["Recover an account protected by 2-Step Verification"](https://knowledge.workspace.google.com/admin/security/recover-an-account-protected-by-2-step-verification) (**Security**, **2-step verification**, **Get Backup Verification Codes**), checked 2026-12-28
- Google Identity: ["Using OAuth 2.0 for server to server applications"](https://developers.google.com/identity/protocols/oauth2/service-account) (the JWT's header and claims, `sub` for domain-wide delegation, the token request) and Admin SDK: ["Method: groups.list"](https://developers.google.com/workspace/admin/directory/reference/rest/v1/groups/list) (the request, `domain`, the read-only groups scope), checked 2026-12-28
- Dex: ["Authentication through Google"](https://dexidp.io/docs/connectors/google/) (the groups scope only, `domainToAdminEmail` and the Groups Reader role, the service account file), checked 2026-12-27 by the verifier
