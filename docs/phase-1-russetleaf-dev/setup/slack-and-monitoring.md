# Setup guide: Slack and the outside monitoring services

The step-by-step procedure for the Slack workspace, the bot that posts alerts, and the two outside services that watch the platform from beyond it (Phase 1 [step 0.1](../plan.md#step-01-accounts-tools-and-budget-alert)). What goes to which channel, and why, is in the Phase 1 design's [Alerting and notifications](../design.md#alerting-and-notifications-slack).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

- **Bitwarden** (the project's password manager) open, with entries ready for Slack, the bot token, the heartbeat service and the uptime checker.
- The **Slack app** on the operator's phone, for the `#rl-critical` notifications, signed in with password sign-in and the authenticator code, without adding the Workspace account to the phone ([account sign-in setup guide](account-sign-in.md#part-4-slack-and-the-outside-monitoring-services)). On the workstation, Slack is used in a browser, with no desktop app.
- The two **YubiKeys** and the operator's **Google Account** (in Advanced Protection), for each account's sign-in ([account sign-in setup guide](account-sign-in.md)).

## Part 1: The Slack workspace

1. **Create the workspace** on Slack's "create a new workspace" page, with the operator's Workspace address (`<name>@russetleaf.dev`): name it **RussetLeaf**, with a workspace URL such as `russetleaf.slack.com`. The **free plan** is enough (90 days of history, up to 10 apps; the project uses about five).
2. **Secure the owner account:** follow Part 4 of the [account sign-in setup guide](account-sign-in.md#part-4-slack-and-the-outside-monitoring-services): daily sign-in with **Continue with Google** (the Workspace account, in Advanced Protection), and the owner's password from Bitwarden protected by an authenticator code, with the **backup codes** in Bitwarden. Slack accepts no security keys.
3. **Keep the workspace closed,** so the only way in is an invitation the owner approves. Open the admin pages from **Admin** in the sidebar, or, if the sidebar has no **Admin**, from the workspace name at the top left, then select **Workspace settings**:
    1. Next to **Allow people with approved email domains to join this workspace**, select **Expand**, and check that **Let people with approved email addresses join this workspace** is **not** checked.
    2. On the **Permissions** tab, next to **Invitations**, select **Expand**, check **Require admin approval**, and select **Save**.
4. **Create the eight channels:** for each, select the **+** in the sidebar, then **Channel**, enter the name (without `#`), choose public or private, and select **Create**; skip adding people.

    | Channel | Used for |
    |---|---|
    | `#rl-aws-alerts` | aws.russetleaf.dev warning and critical alerts (Phase 3) |
    | `#rl-costs` | Budgets, cost anomalies and cost reports |
    | `#rl-critical` | Critical alerts from both sites; the only channel with phone notifications |
    | `#rl-deploys` | Syncs, rollouts, rollbacks and version bumps |
    | `#rl-mlops` | The AI components (Phase 2) |
    | `#rl-onprem-alerts` | russetleaf.dev warning and critical alerts |
    | `#rl-onprem-staging` | Staging runs and staging alerts |
    | `#rl-security` | Falco, Kyverno, audit alerts, GuardDuty and Security Hub findings |

    Create `#rl-critical` and `#rl-security` as **private** channels: their alerts and findings can include details worth keeping from anyone invited to the workspace later, and Amazon Q Developer in chat applications, which posts AWS findings to both, is limited to private channels by the Organization's chat applications policy (Phase 1 step 2.1b). The others can be public within the workspace. Changing a channel's type later moves it to the new one: a workspace owner can change it either way, but a file shared in a private channel made public stays public.

5. **Phone notifications,** only for `#rl-critical`. Slack has no setting for no mobile notifications at all; the lowest level, **Mentions and direct messages**, is enough, since the bot mentions no one. In the Slack app on the phone:
    1. Select the profile picture, then **Preferences**, then **Notifications**: leave **Mobile notifications** on, and under "What to notify you about", choose **Mentions and direct messages**.
    2. In `#rl-critical`, select the channel name at the top, then **Settings & Details**, then **Notifications**, and choose **All new posts**.
    3. Critical alerts notify at any hour, so Slack's notification schedule must allow the whole day: a schedule or a pause holds every notification, `#rl-critical` included. Select the profile picture, then **Notifications**; under **Notification schedule**, select **Allow notifications**, choose **Every day**, and set the start time to **12:00 AM** and the end time to **11:59 PM**, the latest the app accepts (an end time of 12:00 AM changes to 12:30 AM); the minute left out is accepted ([ADR 1066](../adr/1066-critical-alerts-on-slack-free.md)). If the profile picture shows **Pause notifications** as active, select it and then **Resume notifications**.
    4. In the phone's own settings, let Slack's notifications through the phone's do-not-disturb mode, which otherwise silences them at night; the path differs by phone maker and Android version.

    <!-- vale off -->
    <!-- The setting's labels on Slack's screen use "I". -->
    In the browser on the workstation, select the profile picture, then **Preferences**, then **Notifications**, and under **When I'm not active on desktop** choose **Immediately, even if I'm active**, so the phone notifies while Slack is open on the workstation. <!-- style: allow -->
    <!-- vale on -->

    Everything else is read when convenient.

## Part 2: The bot (`russetleaf-bot`)

The clusters and workflows post through one custom Slack app, with a single permission: posting messages to channels it has been invited to.

1. **Create the app** from a manifest: signed in to the workspace in the browser, open `https://api.slack.com/apps?new_app=1`, choose to create the app from a manifest, pick the RussetLeaf workspace, and on the **YAML** tab replace the sample with the manifest below; select **Next**, check that the summary lists the one scope, `chat:write`, and select **Create**:

    ```yaml
    display_information:
      name: russetleaf-bot
      description: Alerts and notifications from the RussetLeaf clusters and workflows
    features:
      bot_user:
        display_name: russetleaf-bot
        always_online: true
    oauth_config:
      scopes:
        bot:
          - chat:write
    settings:
      org_deploy_enabled: false
      socket_mode_enabled: false
      token_rotation_enabled: false
    ```

2. **Install it** to the workspace from the app's settings page, and copy the **Bot token** (it starts with `xoxb-`) into a new Bitwarden **Login** item named `Slack russetleaf - bot token`, in its **Password** field. It is never committed or put in a shell profile. Bitwarden stays its source: it is copied from the item into the Secrets Manager entries `rl/onprem/argocd/slack-bot-token` and, once [improvement I1-106](../improvements.md) is applied, `rl/onprem/monitoring/slack-bot-token` in russetleaf-onprem, as `russetleaf-infra`'s `envs/onprem/README.md` describes ("The values set by hand in Secrets Manager"), and External Secrets writes it from there into the cluster for Argo CD Notifications and Alertmanager. The [credential leak runbook](../../runbooks/credential-leak.md#slack-bot-token) lists it in its credential inventory.
3. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): in the Bitwarden app, with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for `Slack russetleaf - bot token`. Expected: exactly one item, whose **Password** field is filled; do not reveal or copy it. Then check that the token **works**, with Slack's `auth.test`, the token read from the item and sent in a header, never printed. First check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && printf 'Authorization: Bearer %s\n' "${token}" \
        | curl -s -X POST https://slack.com/api/auth.test --header @- | jq '{ok, team, user}'
    unset token
    ```

    Expected: `Syncing complete.`, then `"ok": true`, `"team": "RussetLeaf"` and the bot's user name; `"ok": false` with `"error": "invalid_auth"` means the item holds a wrong value. Unless Part 5 follows at once in this terminal (its step 5 locks the CLI at its end), lock the CLI now, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    Expected: `Your vault is locked.`
4. **Add the bot to every channel:** in each one, select the channel name in the header, open the **Agents & apps** tab, select **Add Agent or App** (or **Add more**, when the channel already has an app), then **Add** next to `russetleaf-bot`. Slack's guide documents only the **Agents & apps** tab; the three buttons **Add Agent or App**, **Add more** and **Add** are not documented, and are named here as the screen showed them. The bot can post only to channels it is a member of: Slack answers a post to any other channel with `not_in_channel`, and the token's one scope, `chat:write`, gives no way to post to a channel the bot was not added to (`chat:write.public`, which would allow it for public channels only, is not requested). The private channels `#rl-critical` and `#rl-security` matter most, since only a member of a private channel can add anyone to it and Alertmanager's critical and security alerts go there. Typing `/invite @russetleaf-bot` in the channel does the same.

    Expected: in each of the eight channels, the **Agents & apps** tab lists `russetleaf-bot`. The checks at the end of this guide post a test message from the bot to `#rl-onprem-alerts` and to `#rl-security`.
5. **Note each channel's ID** in the bot token's Bitwarden item: it is at the bottom of the first tab of the same channel details, and starts with `C`. The API addresses channels most reliably by ID, and private channels only by ID.

Incoming webhooks, which Falcosidekick and Policy Reporter use instead of the token, are added to this app when those tools are installed (Policy Reporter in step 6.1, Falcosidekick in step 7.1).

## Part 3: The GitHub app for Slack

`#rl-deploys` receives each repo's pull requests, releases and deployments from GitHub's app for Slack.

1. **Add the GitHub app** to the workspace: in the Slack sidebar, select **Agents & tools** (or, if it is not shown, **More** or **Tools**), then **Apps**; search for **GitHub**, select **Add**, then **Add to Slack** in the Slack Marketplace, and follow the prompts.
2. **Connect the operator's GitHub account** when Slack asks, or with `/github signin` in any channel; GitHub asks for a YubiKey.
3. **Subscribe `#rl-deploys` to `russetleaf-docs`.** `#rl-deploys` is public, so the app needs no invitation to it; a private channel would need `/invite @github` first.
    1. Open `#rl-deploys`. In the message box, type the command below and press Enter:

        ```text
        /github subscribe russetleaf/russetleaf-docs pulls releases deployments
        ```

    2. The first subscription to a repo of the `russetleaf` organization asks to install the app on the organization. Follow the link in Slack's reply; on the GitHub page that opens, install **Slack** on `russetleaf`, select **Only select repositories**, choose `russetleaf-docs` from the **Select repositories** list, and confirm the installation. Then send the command in step 1 again.
    3. Turn off issues and commits, which a subscription starts with by default (the app's README lists issues, pulls, commits, releases and deployments as defaults); every commit in a deploys channel is noise. Send:

        ```text
        /github unsubscribe russetleaf/russetleaf-docs issues commits
        ```

    4. Check the subscription. Send:

        ```text
        /github subscribe list features
        ```

        The GitHub app replies under the heading **Subscribed to the following repositories**, with each repository and its features below it; when more than two repositories are subscribed, select **Show more** to see the rest. GitHub's documentation describes this command as showing the channel's label filters, but the screen shows each repository's features (checked 2026-12-01); `/github subscribe list` lists only the repositories. The reply lists `russetleaf/russetleaf-docs` with exactly `pulls`, `releases` and `deployments`. If one is missing, send `/github subscribe russetleaf/russetleaf-docs <type>` with the missing type; if `issues` or `commits` is still listed, send the command in step 3 again.

4. **Approve only the permissions the project uses.** When the app asks for added GitHub permissions (GitHub emails the request to the organization's email address), approve it only if a feature the project uses needs it, and record the choice in the plan's [decision log](../plan.md#decision-log). The request for **Agent tasks** (read-only), used for the Copilot cloud agent, is declined: leave it unapproved, which keeps the app's current permissions.

### Add a repo created later

Each repo created later (Phase 1 step 1.1, Phase 2 step 1.1) is added to the app's installation first, then subscribed. For each repo, with its name in place of `<repo>`:

1. In GitHub, select the profile picture, then **Organizations**, then **Settings** next to `russetleaf`.
2. In the sidebar, under **Third-party Access**, select **Installed GitHub Apps**.
3. Select **Configure** next to **Slack**.
4. Under **Repository access**, leave **Only select repositories** selected, choose the new repo from the **Select repositories** list, and select **Save**.
5. In Slack, in `#rl-deploys`, send these two commands, one at a time:

    ```text
    /github subscribe russetleaf/<repo> pulls releases deployments
    /github unsubscribe russetleaf/<repo> issues commits
    ```

6. Send `/github subscribe list features`. The reply lists every repo in the installation, the new one included, each with exactly `pulls`, `releases` and `deployments`, as in step 3.4 above. Check every repo, not only the new one, after any change to the installation's repository access; a repo missing from the list is subscribed again with its two commands.

## Part 4: The outside monitoring services

Two free services watch the platform from outside, so a dead cluster or a broken internet connection still raises an alert ([Alerting and notifications](../design.md#alerting-and-notifications-slack)). Their checks are created in step 4.4; this part creates the accounts and their Slack connections.

1. **The heartbeat service, healthchecks.io** (open source, BSD-3-Clause; the free **Hobbyist** plan has 20 checks and includes Slack): sign up with the Workspace address (it emails a sign-in link), set an [account password](account-sign-in.md#generated-passwords-and-passphrases) (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), generated in Bitwarden, register **both YubiKeys** as its two-factor sign-in (it also offers authenticator codes, which are not used), and connect its Slack integration to `#rl-critical`: on the **Integrations** page, select **Add Integration** in the Slack row, then **Add to Slack** on the setup page that follows; Slack asks for the workspace (RussetLeaf) and the channel (`#rl-critical`). Back on the **Integrations** page, the integration's **Test** button sends a message to `#rl-critical`, which notifies the phone. Healthchecks.io's documentation does not describe the Slack setup: **Add Integration**, **Add to Slack** and **Test** are not documented, and are named here as the screen showed them. In step 4.4, Alertmanager's always-firing `Watchdog` alert pings a check here every minute (Part 6); if the pings stop, this service posts to `#rl-critical`.
2. **The uptime checker, Better Stack** (free plan, for personal projects; Slack included; a different provider from the heartbeat, so one outage cannot silence both): sign up with the Workspace address (it emails a sign-in link), choose **Uptime monitoring**, **Slack** among the integrations offered, and the free plan; turn on its two-factor authentication with an authenticator code and test it ([account sign-in setup guide](account-sign-in.md#part-4-slack-and-the-outside-monitoring-services)); and connect its Slack integration to `#rl-critical`, by Better Stack's documented path: open **Integrations**, find the **Slack** card and select **Add**; Slack opens, where the channel `#rl-critical` is selected, then **Allow**. `#rl-critical` is private, so invite the bot by typing `/invite @Better Stack` in the channel. Then, in Better Stack, select **Send test alert**, which posts a test incident to the channel. One integration posts to one channel, and a site that is down is critical, so `#rl-critical` alone receives the uptime alerts. Step 4.4 adds the monitor for `https://russetleaf.dev` (Part 7), and Phase 3 step 1.2 two for `aws.russetleaf.dev` (the [always-on edge setup guide](../../phase-3-aws-russetleaf-dev/setup/always-on-edge.md#part-5-the-external-uptime-check), Part 5).
3. **Bitwarden** ([disaster recovery plan](../disaster-recovery.md#break-glass-kit)): add the logins for both services, `Healthchecks.io russetleaf - operator login` and `Better Stack russetleaf - operator login` (with any recovery codes in their notes), and Slack's **backup codes** in the notes of `Slack russetleaf - operator login`, which open the password fallback if the Workspace account is unavailable.
4. **Check the items** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): in the Bitwarden app, with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for each of the three names. Expected: exactly one item for each; `Healthchecks.io russetleaf - operator login` with its **Username** (the Workspace address) and **Password** filled, `Better Stack russetleaf - operator login` with its **Username** filled and its recovery codes in **Notes**, and `Slack russetleaf - operator login` with the backup codes in **Notes**; do not reveal or copy a secret. They **work** when the sign-ins of the [account sign-in setup guide](account-sign-in.md#part-4-slack-and-the-outside-monitoring-services), Part 4, succeed with the passwords copied from them; the codes are counted, not used.

## Part 5: Security advisories in `#rl-security`

`#rl-security` receives the security advisories of the software the project runs ([security policy](../../security/policy.md#vulnerabilities-and-advisories); Phase 1 [step 1.2](../plan.md#step-12-security-and-risk-governance)). Kubernetes and WordPress publish theirs as RSS feeds, which Slack's RSS app posts. Talos, Cilium and Argo CD publish theirs only as GitHub security advisories, which have no feed, and CISA's Known Exploited Vulnerabilities catalog only as a JSON file: the `advisory-feed` workflow in `russetleaf-docs` reads both every day with `tools/advisory_feed.py` and posts the day's new entries through an incoming webhook that can post to `#rl-security` only.

1. **Install the RSS app:** open `https://slack.com/marketplace/A0F81R7U7-rss`, signing in to the workspace if asked, select **Add to Slack**, then **Add RSS integration**. RSS is one of Slack's older integrations, not an app with a bot user, so it does not appear in a channel's **Add agents and apps** list and is not added to the channel; its page shows "Added by" the operator, with an **Add a Feed** form (as the screen showed it on 2026-12-02).
2. **Subscribe `#rl-security` to the two feeds** in the **Add a Feed** form on the same page (later, from the Marketplace page's **Configure**): paste the feed's address in **Feed URL**, choose `rl-security` in **Post to Channel** (the private channel is listed for a member), and select **Subscribe to this feed**. Do it once for each feed:

    ```text
    https://kubernetes.io/docs/reference/issues-security/official-cve-feed/feed.xml
    https://wordpress.org/news/category/security/feed/
    ```

3. **Check the subscriptions:** in `#rl-security`, send `/feed list`. Slackbot answers, visible only to the sender, with both feeds, each with an ID number and its title ("Kubernetes Vulnerability Announcements - CVE Feed" and "Security | WordPress News"); `/feed remove <ID>` removes one.

4. **Create the incoming webhook** on `russetleaf-bot` (the operator must be a member of `#rl-security`, which is private): at `https://api.slack.com/apps`, select `russetleaf-bot`, then **Incoming Webhooks** in the sidebar, and turn **Activate Incoming Webhooks** on. Slack then shows "You've changed the permission scopes your app uses. Please reinstall your app for these changes to take effect" (as the screen showed it on 2026-12-02), since a webhook adds a permission. Select **Add New Webhook** (some of Slack's pages call it **Add New Webhook to Workspace**), pick `#rl-security`, and select **Allow** (some of Slack's pages call it **Authorize**). The new URL appears under **Webhook URLs for Your Workspace**, with `rl-security` in its **Channel** column, and the reinstall message is gone. The page's **Sample curl request to post to a channel** shows a webhook URL in full, so the page is never captured in a screenshot or shared. It is a secret (it posts to the channel without any other sign-in): copy it into a new Bitwarden item, **Note** type, named `Slack russetleaf #rl-security - incoming webhook`, with the URL as the note, and add it to the credential inventory when that is written (step 4.2). The second person in **Webhook URLs for Your Workspace** is the label Slack shows. <!-- style: allow -->
5. **Put it in the workflow's environment,** `slack-security` in `russetleaf-docs`, which only `main` can use, as for Renovate ([Renovate setup guide, Part 4](renovate.md#part-4-the-workflows-secrets-in-the-renovate-environment-once)). In a terminal, first check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Check the item from step 4 first ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Slack russetleaf #rl-security - incoming webhook'
    bw sync
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
    ```

    Expected: `Syncing complete.`, then `1 item(s) named Slack russetleaf #rl-security - incoming webhook`, then `notes: set`. Anything else: fix the item before going on. Then check that it **works**: one test message posted with the URL from the item, which is passed to `curl` on its standard input, so it is never on a command line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    url="$(bw get notes 'Slack russetleaf #rl-security - incoming webhook')" && [ -n "${url}" ] \
      && printf 'url = "%s"\n' "${url}" \
        | curl -s -K - -X POST -H 'Content-type: application/json' --data '{"text":"[test] Webhook check (Slack setup guide, Part 5)"}'
    echo
    unset url
    ```

    Expected: `ok`, and the test message in `#rl-security`. Then create the environment `slack-security`, limited to `main`, in the browser, signed in on `https://github.com` as the operator's personal GitHub account, which owns the organization: the operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D). If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). GitHub's page: [managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

    1. Open `https://github.com/russetleaf/russetleaf-docs`; under the repository name, click **Settings**; in the left sidebar, click **Environments**. **Expected:** the **Environments** page. If it already lists `slack-security`, click it and go on with sub-step 3.
    2. Click **New environment**, type the name `slack-security`, and click **Configure environment**. **Expected:** the environment's page, with its protection rules.
    3. In the **Deployment branches** dropdown (the screen may label it **Deployment branches and tags**: an on-screen check), select **Selected branches and tags**. Click **Add deployment branch or tag rule**; in the **Ref type** dropdown, click **Branch**; type the name pattern `main`; click **Add rule**. Add no reviewer. **Expected:** after a reload, the page lists one rule, the branch `main`, and no required reviewer.

    Then set the secret. **Pending merge-gate 2026-12-31 decision 1** ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132)): this block passes a secret value to `gh` and still runs it with the operator's own sign-in; it stays as it is until that decision settles how a by-hand `gh` job in `rl-operator` receives a value that must not be shown, and is not handed over before then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync      # the CLI's copy of the vault does not include items added since its last sync
    url="$(bw get notes "Slack russetleaf #rl-security - incoming webhook")" && [ -n "${url}" ] \
      && printf '%s' "${url}" | gh secret set SLACK_WEBHOOK_URL --env slack-security -R russetleaf/russetleaf-docs \
      && echo "SLACK_WEBHOOK_URL set" || echo "SLACK_WEBHOOK_URL not set"
    unset url
    ```

    Expected: `Syncing complete.`, then `SLACK_WEBHOOK_URL set`. Then check the secret in the browser: reload the environment's page of sub-step 3 (`https://github.com/russetleaf/russetleaf-docs` → **Settings** → **Environments** → `slack-security`). **Expected:** under **Environment secrets**, one secret, `SLACK_WEBHOOK_URL`, updated today ([using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) names the section but not how the list is shown: an on-screen check). Then lock the CLI, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    Expected: `Your vault is locked.`

6. **Run the workflow once by hand,** after the pull request that adds it is merged (it runs from `main`, the only branch the environment allows), which posts the last seven days' advisories, one message per day that has any. In the browser ([manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow), [viewing workflow run history](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history)):

    1. **Start it:** open `https://github.com/russetleaf/russetleaf-docs/actions/workflows/advisory-feed.yml`, the repository's **Actions** tab with the `advisory-feed` workflow selected in the left sidebar (or open `https://github.com/russetleaf/russetleaf-docs`, click **Actions** under the repository name, and click `advisory-feed` in the left sidebar). Above the list of workflow runs, click **Run workflow**; in the **Branch** dropdown, leave `main`; click **Run workflow**. **Expected:** within a few seconds, a new run at the top of the list, started by the operator's account (where the new run appears is an on-screen check: GitHub's page does not say).
    2. **Follow it:** click the new run's name. **Expected:** after about a minute, the run's summary, at `https://github.com/russetleaf/russetleaf-docs/actions/runs/<number>`, shows a green check and the status **Success** (the screen's wording is an on-screen check). A red cross instead: click the failed job, read the failed step's log, and bring it to the session.

    From then on it runs every hour at minute 23 (UTC) and posts each day since its last successful run, up to yesterday, at most seven: GitHub starts scheduled runs late or drops them under load, so a dropped run is made up by the next one, and the runs that find every day posted post nothing. A gap longer than seven days is covered by running it by hand again.

To stop a webhook that has leaked, create a new one, replace the Bitwarden item and the secret, then remove the old URL on the same **Incoming Webhooks** page with the trash icon at the end of its row under **Webhook URLs for Your Workspace** (as the screen showed it on 2026-12-02; [ADR 1061](../adr/1061-credential-rotation.md)). Revoking the bot token also removes its webhooks, but stops the bot too. <!-- style: allow -->

## Part 6: The heartbeat check (`rl-onprem alertmanager`)

Step 4.4. Alertmanager on `rl-onprem` sends its always-firing `Watchdog` alert to this check's ping URL every minute; if the pings stop for the period plus the grace time (6 minutes), healthchecks.io posts to `#rl-critical`. It catches what no alert inside the cluster can: the cluster, its network or Alertmanager itself down. The name follows the [naming standard](../../standards/naming.md#outside-monitoring-services).

1. **Sign in** at `https://healthchecks.io/accounts/login/` with the Workspace address and the account password from Bitwarden (`Healthchecks.io russetleaf - operator login`), then a YubiKey.
2. **Check that it does not exist yet:** the project's **Checks** page lists no check named `rl-onprem alertmanager`. If one exists, use it and go to step 4.
3. **Create it:** select **Add Check**. On the new check's page:
    1. Next to its name, select **(edit…)**; on the **Name and Tags** form, which opens as one page, set **Name** to `rl-onprem alertmanager`, leave **Slug**, **Tags** and **Description** empty, and select **Save** at the bottom of the page.
    2. Under **Schedule**, select **Change Schedule…**, keep the **Simple** schedule, set **Period** to `1` **minutes** and **Grace Time** to `5` **minutes**, and **Save**.
4. **Notifications:** a new check starts with every integration of the project **ON**. Under **Notification Methods** on the check's page, leave the Slack integration to `#rl-critical` (Part 4) **ON**, and select **ON** next to any other method to turn it **OFF**.
5. **Save its ping URL:** in the Bitwarden desktop app, with the project's account active (the account icon at the top right), under **How To Ping**, copy the URL (`https://hc-ping.com/<UUID>`) into a new Bitwarden login item, `Healthchecks.io russetleaf - rl-onprem alertmanager ping URL`, in its **Password** field (the URL is the secret), with the check's page as its website. Clear the clipboard afterwards.
6. **Check that the item is where the cluster's setup reads it:** in a terminal, first check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    bw list items --search 'rl-onprem alertmanager ping URL' | jq -r '.[].name'
    ```

    Expected: `Syncing complete.`, then exactly `Healthchecks.io russetleaf - rl-onprem alertmanager ping URL` (the item's name only); nothing means the item was saved in another account. Then check that the URL **works**, without pinging it, since a ping starts the check's clock and an alert follows if Alertmanager does not ping within 6 minutes: in the desktop app, open the item, show the **Password** with its eye icon, and compare it with the URL under **How To Ping** on the check's page; they are the same. Then lock the CLI, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    Expected: `Your vault is locked.`

The check stays **new** until Alertmanager's first ping. The URL reaches the cluster as the Secret `monitoring-heartbeat-url`: once [improvement I1-106](../improvements.md) is applied, it is copied from the item into the Secrets Manager entry `rl/onprem/monitoring/heartbeat-url` in russetleaf-onprem (`russetleaf-infra`'s `envs/onprem/README.md`, "The values set by hand in Secrets Manager"), and External Secrets writes the Secret from there; until then the Secret is made by hand (`russetleaf-gitops`' `bootstrap/onprem/README.md`). A changed URL is always put in the entry, never in the Secret, which External Secrets would overwrite within the hour. A leaked URL is replaced as the [credential leak runbook](../../runbooks/credential-leak.md#heartbeat-url) describes.

## Part 7: The uptime monitor (`https://russetleaf.dev`)

Step 4.4. Better Stack requests the site from outside every 3 minutes, through Cloudflare and the tunnel, the path visitors take, and posts to `#rl-critical` when it fails. The name is the address it checks ([naming standard](../../standards/naming.md#outside-monitoring-services)).

<!-- vale off -->
<!-- Better Stack's labels in this list use "me", "us" and "we". -->

1. **Sign in** at `https://betterstack.com/users/sign-in` with the Workspace address, selecting **Send me a magic link** (Better Stack emails a sign-in link), then the authenticator code. <!-- style: allow -->
2. **Check that it does not exist yet:** select **Incidents** (Better Stack's uptime product), then **Monitors** in its menu; it lists no monitor for `https://russetleaf.dev`. If one exists, open it, select **Configure**, check the settings in step 3, and select **Save changes** instead of **Create monitor**.
3. **Create it:** in **Incidents**, then **Monitors**, select **Create monitor**, then:

    - **Alert us when:** **URL becomes unavailable**. <!-- style: allow -->
    - **URL to monitor:** `https://russetleaf.dev`.
    - **How should we escalate incidents?:** keep **Notify the primary responder**, which also triggers every integration, so the Slack integration of Part 4 posts the incident to `#rl-critical`; under **How should we notify the primary responder?**, none of **Call**, **SMS**, **E-mail**, **Push notification** and **Critical alert**. <!-- style: allow -->
    - **Advanced settings:** **Check frequency** `3 minutes` (the shortest on the free plan); the other settings at their defaults.

    Select **Create monitor**.
4. **Check:** the monitor shows **Up** within a few minutes.

<!-- vale on -->

## Part 8: AWS security alerts in `#rl-security` and `#rl-critical`

Step 2.1b. GuardDuty and Security Hub CSPM findings, and break-glass and root sign-ins, reach Slack through two SNS topics in `russetleaf-security-tooling` and **Amazon Q Developer in chat applications** (formerly AWS Chatbot), which posts them ([step 2.1b spec](../../specs/phase-1/2.1b-organization-security-services.md), decision 5). The Slack workspace is authorized for it once, by hand, in that account; OpenTofu (`russetleaf-infra/envs/security`) then creates the two channel configurations, which "you must perform the initial authorization flow with Slack in the Amazon Q Developer in chat applications console" before. Do not create channel configurations in the console. The operator must be a Workspace Owner or admin, since "Workspace administrators must approve the use of the Amazon Q Developer in chat applications app in the workspace".

1. **Sign in to `russetleaf-security-tooling`:** open the AWS access portal, `https://russetleaf.awsapps.com/start`, sign in as the user in the Bitwarden item `AWS Identity Center russetleaf - operator login` with a security key, and on the **Accounts** tab choose `russetleaf-security-tooling`, then `admin`.
2. **Add the app to the workspace, then authorize it,** in the order of AWS's tutorial:
    1. In Slack, in the browser, choose **Automations** in the left navigation pane (if it is not shown, choose **More**, then **Automations**). If Amazon Q Developer in chat applications is not listed, choose **Browse Apps Directory**, find the Amazon Q Developer in chat applications app, and choose **Add**. If Slack asks for the app to be approved first, open `https://russetleaf.slack.com/apps` in the browser, search for **Amazon Q Developer**, and approve it there.
    2. Open the Amazon Q Developer in chat applications console, `https://console.aws.amazon.com/chatbot/`. Under **Configure a chat client** (or **Configure new client**, once a client exists), choose **Slack**, then **Configure**. On Slack's authorization page, choose the workspace `RussetLeaf` from the list at the top right, then **Allow**.

    The console calls the service's API in `us-east-2`, outside the two Regions the `RestrictRegions` SCP allows, so that SCP exempts `chatbot:*`, as AWS requires for a service that "requires access to all AWS Regions"; without the exemption the console reports an explicit deny for `chatbot:GetSlackOauthParameters`.
3. **Check the workspace:** the console shows it under **Workspace details**, with its **Workspace ID**, which starts with `T`. The workspace ID goes into `envs/security/security.tfvars` (`slack_team_id`) and `envs/org/org.tfvars` (`slack_team_id`, for the chat applications policy), neither in Git.
4. **Invite the app to both private channels:** in `#rl-security`, send `/invite @Amazon Q`, then choose **Invite Them**; then the same in `#rl-critical`. The bot's name in Slack may differ from `Amazon Q`: choose the Amazon Q Developer app from the suggestions.
5. **The channel IDs:** each private channel's ID, noted in Part 2 in the item `Slack russetleaf - bot token` (at the bottom of the channel details' first tab, starting with `C`), goes into `envs/security/security.tfvars` as `slack_channel_ids = { security = "C…", critical = "C…" }`.

Then `tofu apply` in `envs/security` creates the configurations `rl-security` (both topics) and `rl-critical` (the critical topic), each with the `AWSDenyAll` guardrail, so nothing in AWS can be run from Slack; and in `envs/org` the chat applications policy `AllowSlackPrivateChannelRoles`, which allows only this workspace, private channels and channel roles.

## Part 9: Cloudflare notifications in `#rl-onprem-alerts`

Cloudflare posts tunnel health, tunnel changes and HTTP DDoS attacks to `#rl-onprem-alerts` through an incoming webhook on `russetleaf-bot`, which OpenTofu gives Cloudflare as a webhook destination (Phase 1 [step 2.3 spec](../../specs/phase-1/2.3-aws-and-cloudflare-resources.md), decision 9).

1. **Create the incoming webhook:** at `https://api.slack.com/apps`, select `russetleaf-bot`, then **Incoming Webhooks** in the sidebar (already on since Part 5). Select **Add New Webhook**, pick `#rl-onprem-alerts`, and select **Allow**. The new URL appears under **Webhook URLs for Your Workspace**, with `rl-onprem-alerts` in its **Channel** column. The URL is a secret, and the page shows it in full, so the page is never captured in a screenshot: copy it into a new Bitwarden item, **Note** type, named `Slack russetleaf #rl-onprem-alerts - incoming webhook`, with the URL as the note. <!-- style: allow -->
2. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)). In a terminal, first check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Slack russetleaf #rl-onprem-alerts - incoming webhook'
    bw sync
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)")'
    url="$(bw get notes "${n}")" && [ -n "${url}" ] \
      && printf 'url = "%s"\n' "${url}" \
        | curl -s -K - -X POST -H 'Content-type: application/json' --data '{"text":"[test] Webhook check (Slack setup guide, Part 9)"}'
    echo
    unset n url
    ```

    Expected: `Syncing complete.`, `1 item(s) named Slack russetleaf #rl-onprem-alerts - incoming webhook`, `notes: set`, then `ok`, and the test message in `#rl-onprem-alerts`. Then lock the CLI, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    Expected: `Your vault is locked.`

3. **Creating the destination tests it:** when OpenTofu created `rl-onprem-alerts` on 2026-12-24, Cloudflare posted "Hello World! This is a test message sent from https://cloudflare.com. If you can see this, your webhook is configured correctly." to `#rl-onprem-alerts` within a minute (Cloudflare's pages do not document it). Expected: that message after the apply. The dashboard offers only **Edit** and **Delete** on the destination, and the API has no separate test call.

To stop a webhook that has leaked, create a new one, replace the Bitwarden item, apply `envs/onprem` with the new URL so Cloudflare's destination uses it, then remove the old URL on the **Incoming Webhooks** page with the trash icon at the end of its row ([ADR 1061](../adr/1061-credential-rotation.md)).

## Checks

The test for step 0.1:

- [ ] A test message from the bot appears in `#rl-onprem-alerts`. Run it without saving the token in the shell history or putting it on a command line. First read the token, in a block of its own, not logged, since `read` prompts `Bot token:` for the **Bot token** from the Bitwarden item `Slack russetleaf - bot token` (the input is hidden), and the next pasted line would become its answer:

    ```bash
    read -rsp 'Bot token: ' SLACK_BOT_TOKEN && echo
    ```

    Expected: the prompt `Bot token:` (followed by a space), nothing shown while the token is pasted (`-s` hides it), then a new line once **Enter** is pressed. Then send the message; the header reaches `curl` on standard input (`-H @-`), so the token never appears in the process list:

    ```bash
    printf 'Authorization: Bearer %s\n' "${SLACK_BOT_TOKEN}" |
      curl -sS -X POST https://slack.com/api/chat.postMessage \
        -H @- \
        -H 'Content-type: application/json; charset=utf-8' \
        --data '{"channel":"<the #rl-onprem-alerts channel ID>","text":"[dev] Test message from russetleaf-bot (Phase 1 step 0.1)"}'
    ```

    The response starts with `{"ok":true`; `not_in_channel` means the bot was not invited to that channel. Then the same for the private channel `#rl-security`, where Alertmanager posts every alert with `team = "security"` through the bot (the incoming webhook of Part 5 posts without the bot's membership, so its test does not show it):

    ```bash
    printf 'Authorization: Bearer %s\n' "${SLACK_BOT_TOKEN}" |
      curl -sS -X POST https://slack.com/api/chat.postMessage \
        -H @- \
        -H 'Content-type: application/json; charset=utf-8' \
        --data '{"channel":"<the #rl-security channel ID>","text":"[dev] Test message from russetleaf-bot (Phase 1 step 0.1)"}'
    ```

    The response starts with `{"ok":true`, and the message appears in `#rl-security`; `not_in_channel` means the bot is not a member of `#rl-security`: add it as step 4 of Part 2 says and send the message again. Last, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    unset SLACK_BOT_TOKEN
    ```

- [ ] A test message to `#rl-critical` raises a phone notification, also with the phone's do-not-disturb mode on and Slack open in the workstation's browser, and one to another channel does not.
- [ ] In a private window, Slack signs in with the Workspace account through "Continue with Google", asking for a YubiKey (and, if Slack asks for it, the authenticator code: not documented for Google sign-in, so the result is recorded in the account sign-in guide); the heartbeat service asks for a YubiKey, and logs in with each of the two on its own; the uptime checker asks for its second factor (with each YubiKey on its own, if it takes security keys).
- [ ] The heartbeat service and the uptime checker can each send a test notification to `#rl-critical`.
- [ ] The workspace has only invited members, `#rl-critical` and `#rl-security` are private, and under **Admin → Workspace settings → Security**, **Two-factor authentication for email sign-in** requires two-factor authentication with **Authenticator apps only**.
- [ ] Bitwarden has both services' logins, and Slack's password and backup codes.
- [ ] Step 2.1b: the Amazon Q Developer console in `russetleaf-security-tooling` lists the workspace, and the configurations `rl-security` and `rl-critical` with the `AWSDenyAll` guardrail; a GuardDuty sample finding of medium severity or above appears in `#rl-security`, and a break-glass sign-in in both channels.
- [ ] Step 1.2: `/feed list` in `#rl-security` lists the Kubernetes and WordPress feeds; the `advisory-feed` workflow's last run succeeded, and `#rl-security` shows its messages (or the run's log says `Nothing to report` for each of the seven days); the environment `slack-security` on `https://github.com/russetleaf/russetleaf-docs` → **Settings** → **Environments** lists only the branch `main` under its deployment branches, and `SLACK_WEBHOOK_URL` under **Environment secrets**.
- [ ] Step 4.4: the healthchecks.io check `rl-onprem alertmanager` shows **up**, with a ping in the last minute, and the Better Stack monitor for `https://russetleaf.dev` shows **Up**.
- [ ] `/github subscribe list features` in `#rl-deploys` lists each repo with exactly `pulls`, `releases` and `deployments`, and the organization's **Settings → GitHub Apps → Configure** next to **Slack** shows **Only select repositories**, with only the project's repos.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- AWS: ["Tutorial: Get started with Slack"](https://docs.aws.amazon.com/chatbot/latest/adminguide/slack-setup.html), checked 2026-12-22; the order of adding the app and authorizing the workspace checked 2026-12-29
- AWS: ["Amazon Q Developer in chat applications IAM policies"](https://docs.aws.amazon.com/chatbot/latest/adminguide/chatbot-iam-policies.html), checked 2026-12-22
- Slack: ["Manage app approval for your workspace"](https://slack.com/help/articles/222386767-Manage-app-approval-for-your-workspace), checked 2026-12-22
- Slack: ["Create a Slack workspace"](https://slack.com/help/articles/206845317-Create-a-Slack-workspace), checked 2026-11-12
- Slack: ["Require admin approval for invitations to Slack"](https://slack.com/help/articles/115004854783-Require-admin-approval-for-invitations-to-Slack), checked 2026-11-12
- Slack: ["Manage how people join your workspace"](https://slack.com/help/articles/115004856503-Manage-how-people-join-your-workspace), checked 2026-11-12
- Slack: ["Create a channel"](https://slack.com/help/articles/201402297-Create-a-channel), checked 2026-11-12
- Slack: ["Convert a channel to private"](https://slack.com/help/articles/213185467-Convert-a-channel-to-private), checked 2026-12-09
- Slack: ["Pause your Slack notifications"](https://slack.com/help/articles/214908388-Pause-notifications-with-Do-Not-Disturb) (the notification schedule and resuming a pause), checked 2026-12-09
- Slack: ["Configure your Slack notifications"](https://slack.com/help/articles/201355156-Configure-your-Slack-notifications), checked 2026-11-12
- Slack: ["Manage notifications for specific channels and direct messages"](https://slack.com/help/articles/360056534254-Manage-notifications-for-specific-channels-and-direct-messages), checked 2026-11-12
- Slack: ["chat.postMessage method"](https://docs.slack.dev/reference/methods/chat.postMessage) (`not_in_channel`, `chat:write.public`), checked 2026-12-28
- Slack: ["Guide to apps in Slack"](https://slack.com/help/articles/360001537467-Guide-to-apps-in-Slack) (adding an app to a channel), checked 2026-12-28
- Slack: ["Work with AI agents in Slack"](https://slack.com/help/articles/33076000248851-Work-with-AI-agents-in-Slack) (the **Agents & apps** tab), checked 2026-12-28
- Slack: ["Use built-in slash commands"](https://slack.com/help/articles/201259356-Use-built-in-slash-commands) (`/invite`), checked 2026-12-28
- Slack: ["Configuring apps with app manifests"](https://docs.slack.dev/app-manifests/configuring-apps-with-app-manifests), checked 2026-11-16
- Slack: ["App manifest reference"](https://docs.slack.dev/reference/app-manifest) (the manifest's keys are current), checked 2026-11-16
- Slack: ["Guide to apps in Slack"](https://slack.com/help/articles/360001537467-Guide-to-apps-in-Slack) (adding an app to a channel from the **Agents & apps** tab), checked 2026-11-16
- Slack: ["chat.postMessage API method"](https://docs.slack.dev/reference/methods/chat.postMessage), checked 2026-11-12
- GitHub: ["Reviewing and modifying installed GitHub Apps"](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps) (an app's repository access on the organization), checked 2026-11-30
- GitHub: ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), ["Using secrets in GitHub Actions"](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets), ["Manually running a workflow"](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) and ["Viewing workflow run history"](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history) (Part 5, steps 5 and 6, in the browser), checked 2026-12-31
- GitHub: ["GitHub integration for Slack (the integrations/slack repository: installing, signing in, subscribing and the default event types)"](https://github.com/integrations/slack), checked 2026-11-16
- Slack: ["Add apps to your Slack workspace"](https://slack.com/help/articles/202035138-Add-apps-to-your-Slack-workspace), checked 2026-11-16
- Healthchecks.io: ["Frequently Asked Questions (authentication mechanisms)"](https://healthchecks.io/faq/), checked 2026-11-16
- Healthchecks.io: ["Pricing"](https://healthchecks.io/pricing/) (the Hobbyist plan) and ["Configuring notifications"](https://healthchecks.io/docs/configuring_notifications/) (the Slack integration), checked 2026-11-16
- Better Stack: ["Pricing"](https://betterstack.com/pricing) (the free plan, with Slack alerts), ["Slack integration"](https://betterstack.com/docs/uptime/slack/), ["Integrations"](https://betterstack.com/docs/getting-started/integrations/) and ["Two-factor authentication"](https://betterstack.com/docs/uptime/two-factor-authentication/), checked 2026-12-09; the Slack integration's path checked 2026-12-29
- UptimeRobot: ["Pricing"](https://uptimerobot.com/pricing/) (Slack only on paid plans, so it is not used), checked 2026-11-16
- Slack: ["Add RSS feeds to Slack"](https://slack.com/help/articles/218688467-Add-RSS-feeds-to-Slack) (`/feed subscribe`, `/feed list`, `/feed remove`), checked 2026-12-01
- Slack Marketplace: ["RSS"](https://slack.com/marketplace/A0F81R7U7-rss) (made by Slack; the **Add a Feed** form after installing), checked 2026-12-02
- Slack: ["Sending messages using incoming webhooks"](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks), checked 2026-12-01
- Slack: ["Formatting message text"](https://docs.slack.dev/messaging/formatting-message-text) (escaping, links), checked 2026-12-01
- GitHub: ["REST API endpoints for repository security advisories"](https://docs.github.com/en/rest/security-advisories/repository-advisories), checked 2026-12-01
- Kubernetes: ["Official CVE Feed"](https://kubernetes.io/docs/reference/issues-security/official-cve-feed/), checked 2026-12-01
- CISA: ["Known Exploited Vulnerabilities Catalog"](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) (the JSON file), checked 2026-12-01
- WordPress: ["Security" news feed](https://wordpress.org/news/category/security/feed/), checked 2026-12-01
