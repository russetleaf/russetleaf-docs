# Runbook: a credential may have leaked

> [!NOTE]
> The click paths in this runbook come from each provider's documentation, checked on the dates in [References](#references). Providers change their consoles without notice, and their own documentation can lag behind the console. Where the screen differs, follow what the screen shows, and correct this runbook afterwards.

## Summary

A **credential** here is anything that grants access without a person signing in each time: a token, a key, a passphrase, a certificate or a kubeconfig. Short-lived sessions (AWS IAM Identity Center sessions, GitHub Actions' OIDC tokens) are left out, since they expire on their own. Passwords that a person types, with a security key as the second factor, are changed by the rule in [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md), and the root credentials in the break-glass kit by the [break-glass kit compromise runbook](break-glass-kit-compromise.md).

The rule for any leak is **revoke first, then investigate**: a leaked credential is revoked and replaced before the search for what was done with it, because the search takes longer than an attacker needs ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)). The [credential inventory](#credential-inventory) below lists every credential, where it lives, what it reaches, when it is rotated and what breaks while it is replaced; [Fixes](#fixes) has the steps for each.

## Symptoms

- GitHub's secret scanning or push protection reports a token in a commit, pull request, issue or log.
- A credential appears in a file, a shell history, a screenshot, a paste, a chat or a log where it should not be, or on a computer that is not the workstation.
- A provider reports a breach, or emails about an unexpected use of a token (GitHub's "A personal access token was used", GitLab's token notifications, Slack's app notifications).
- GuardDuty, CloudTrail or the cluster's audit logs show a credential used from an address or at a time that does not match the project's own use.
- The workstation is lost, stolen or may be compromised: then every credential stored on it is treated as leaked.

## Impact

| Exposed | Severity |
|---|---|
| A credential that reaches the cluster as an administrator (the Talos secrets bundle, the `os:admin` talosconfig, the break-glass kubeconfig), the OpenTofu state passphrase together with a copy of the state, or the internal CA root's key | SEV1 |
| A credential that can change code or configuration (the Renovate app's key, the GitHub CLI token, a GitLab token, the signing key), or that reads secrets (the External Secrets key, from step 4.2's AWS half), or that reads personal data (the database restore key of `rl-onprem-db-restore`, which reads the database dumps, with commenters' email addresses and password hashes) | SEV2 |
| A credential that can only post messages or report status (the Slack bot token, a webhook, the heartbeat URL), or read the monitoring data behind Cloudflare Access (Grafana's admin password) | SEV3 |

The severities are those of the planned incident response runbook (`docs/runbooks/incident-response.md` in `russetleaf-gitops`).

## Credential inventory

Every credential that is not a short-lived session, in alphabetical order. **Rotation** is the schedule from [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md), or "on events" for a credential replaced only when it may have leaked. A credential that a later step creates is listed with that step; the step fills in its row and its fix when it creates the credential.

| Credential | Where it lives | What it reaches | Rotation | What breaks while it is replaced |
|---|---|---|---|---|
| Bitwarden API key | The break-glass kit only (printed and encrypted copies), never the vault (decision log, 2026-12-27) | Signs the Bitwarden CLI in to the project's account without a YubiKey; the vault still needs the master password to unlock | On events | The CLI on the workstation, until it signs in with the new key |
| Git signing key | The workstation (`~/.ssh/`, its passphrase in `rl-onprem-ws01 - RussetLeaf Git signing key`); its public part on GitHub and GitLab | Commits that show as verified | On events | Signed commits, until the new key is added |
| GitHub CLI token | The workstation: the system keyring, or `~/.config/gh/hosts.yml` when there is none (`gh auth status` shows which) | The operator's GitHub account, with the scopes granted at `gh auth login` | On events | `gh` on the workstation, until it signs in again |
| GitLab personal access tokens, one per repo | Bitwarden items `GitLab russetleaf/<repo> - personal access token`; the `GITLAB_PAT` secret of each repo's `gitlab-sync` environment | Pushing code to that one mirror project | Yearly (they expire after 12 months) | That repo's mirror to GitLab; it catches up at the next push |
| GPG backup key | Bitwarden item `GnuPG russetleaf - backups key`; the break-glass kit | Decrypting the backup copies in Cloudflare R2 and the kit's cloud copies | Its expiry is extended every 2 years | Nothing, until the backups are encrypted to a new key |
| Internal CA root | The Secret `internal-ca-root` in `cert-manager` on `rl-onprem`; Bitwarden item `rl-onprem - internal root CA` | Issuing any certificate that the cluster's internal TLS clients trust | On events; replaced by the CA rotation runbook (step 7.2) | Internal TLS connections, until every certificate is reissued from the new root and every client has the new bundle |
| OpenTofu state passphrase | Bitwarden item `OpenTofu russetleaf - state passphrase`; the Secrets Manager secret `rl/org/opentofu/state-passphrase` in russetleaf-shared-services, read by CI and each folder's `.envrc`; the break-glass kit | Decrypting the OpenTofu state, which holds resource attributes and secrets ([ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md)) | Yearly, and at once after a suspected leak | OpenTofu plans and applies, during the rotation |
| Renovate app private key | Bitwarden item `GitHub russetleaf-renovate - app private key`; the `RENOVATE_APP_PRIVATE_KEY` secret of the `renovate` environment in `russetleaf-docs` | Acting as the `russetleaf-renovate` app on the four repos: contents, pull requests, issues and workflows | Yearly | Renovate's runs, until the new key is saved |
| Slack bot token | Bitwarden item `Slack russetleaf - bot token`; the Secrets `argocd-notifications-secret` (key `slack-token`) in `argocd` and `monitoring-slack-token` (key `token`) in `monitoring` on `rl-onprem` | Posting to the Slack channels the bot was invited to | On events | Argo CD's notifications to `#rl-deploys` and Alertmanager's alerts to Slack (the heartbeat and Better Stack still alert); revoking the token also removes the bot's webhooks |
| Slack incoming webhook for `#rl-security` | Bitwarden item `Slack russetleaf #rl-security - incoming webhook`; the `SLACK_WEBHOOK_URL` secret of the `slack-security` environment in `russetleaf-docs`; the Secrets Manager secret `rl/org/slack/security-webhook` in russetleaf-shared-services, read by the `opentofu-drift` workflow in `russetleaf-infra` with its plan role | Posting to `#rl-security` | On events | The security advisory feed's posts, and `opentofu-drift`'s drift and failure reports to `#rl-security` (GitHub still emails the operator about a failed run), until the new URL is saved in both places |
| SSH keys (`ed25519-sk`) | The key handles on the workstation (`~/.ssh/`); the keys themselves on `yubikey-primary` and `yubikey-backup` | Git over SSH to GitHub and GitLab, with a touch of the YubiKey | Yearly | Nothing, while the other YubiKey's key is still registered |
| Talos client credentials: the `os:admin` talosconfig and the break-glass kubeconfig | The workstation (`~/.talos/config`, `~/.kube/config`); Bitwarden items `rl-onprem - talosconfig` and `rl-onprem - break-glass kubeconfig` | The Talos API and the Kubernetes API of `rl-onprem` as administrator | **Cannot be revoked:** replaced only by rotating the cluster's CAs (step 7.2) | The cluster's API clients, during the CA rotation |
| Talos secrets bundle | Bitwarden items `rl-onprem - Talos secrets bundle, part <n> of <total>`; the OpenTofu state of `envs/onprem` | Every CA of `rl-onprem`: anyone holding it can create administrator credentials | **Cannot be revoked:** replaced only by rotating the cluster's CAs (step 7.2), or by rebuilding the cluster with new secrets | The cluster, during the rotation or the rebuild |
| WireGuard key of the workstation, and the tunnel's preshared key | The workstation (NetworkManager's keyfile for `rl-onprem-vpn`, readable only by root); the private key's public part, and the preshared key, on the router `rl-onprem-rt01` | The server network, through the router | On events | The tunnel, until both ends have the new keys |
| *From step 4.2's AWS half (with step 2.3):* External Secrets bootstrap key, of the IAM user `rl-onprem-external-secrets` | The Secret `external-secrets-aws-key` in `external-secrets` on `rl-onprem`; the Secrets Manager secret `rl/onprem/external-secrets/aws-access-key` in russetleaf-onprem; the OpenTofu state of `envs/onprem` | Reading every `rl/onprem/*` secret in Secrets Manager in russetleaf-onprem except its own, `rl/onprem/external-secrets/*`, which its policy denies | Every 90 days, until step 9.1 | `ExternalSecret` refreshes, from the old key's end until the new key is in the Secret and each `ExternalSecret` is synced again (minutes, within the fix); existing Kubernetes Secrets keep their values |
| *From step 2.3:* the other scoped IAM access keys, of the users `rl-onprem-db-backup`, `rl-onprem-db-restore`, `rl-onprem-k8s-audit-archive` and `rl-onprem-loki` (each with its own row and fix from step 4.5 or 4.6, the step that uses it) | The Secrets Manager secrets `rl/onprem/wordpress/db-backup-access-key`, `rl/onprem/wordpress/db-restore-access-key`, `rl/onprem/logging-host/k8s-audit-archive-access-key` and `rl/onprem/logging/loki-access-key` in russetleaf-onprem, which External Secrets syncs into the cluster; the OpenTofu state of `envs/onprem` | Each key's policy in `envs/onprem/iam.tf`: writing database backups; reading them; writing the API server's audit log to the Log Archive's archive bucket; Loki's log bucket | Every 90 days, until step 9.1 | Whatever uses the key, until External Secrets syncs the new one |
| *From step 4.5, once the replica-recovery change built on 2026-12-27 is applied:* the IAM access key of the user `rl-onprem-db-physical-backup` | The Secrets Manager secret `rl/onprem/wordpress/db-physical-backup-access-key` in russetleaf-onprem, which External Secrets syncs into the Secret `mariadb-physical-backup-s3` in `wordpress`; the OpenTofu state of `envs/onprem` | Writing and reading the physical backups under the backup bucket's `mariadb-physical/` prefix, which hold every database user's password hash; no delete | Every 90 days, until step 9.1 | MariaDB Operator's replica recovery, until External Secrets syncs the new key |
| *From step 2.3:* Google OAuth client secret for Cloudflare Access | Bitwarden item `Google Workspace russetleaf - rl-onprem-access OAuth client`; the OpenTofu state of `envs/onprem` (the login method's configuration) | Signing in to Cloudflare Access as a russetleaf.dev account, with the client's ID | Yearly | Sign-in with Google Workspace to the admin hostnames, until the new secret is applied |
| *From step 2.3:* Slack incoming webhook for `#rl-onprem-alerts` | Bitwarden item `Slack russetleaf #rl-onprem-alerts - incoming webhook`; the OpenTofu state of `envs/onprem` (Cloudflare's webhook destination `rl-onprem-alerts`) | Posting to `#rl-onprem-alerts` | On events | Cloudflare's notifications, until the new URL is applied |
| *From step 2.4:* the OpenTofu GitHub apps' private keys | Bitwarden items `GitHub russetleaf-opentofu - app private key` and `GitHub russetleaf-opentofu-read - app private key`; the Secrets Manager secrets `rl/org/github/opentofu-app` and `rl/org/github/opentofu-read-app` in russetleaf-shared-services | `russetleaf-opentofu`: changing the organization's Actions policy, rulesets and environments; `russetleaf-opentofu-read`: reading them | Yearly | `envs/github`'s plans (the read app) or applies (the write app), until the new key is in Secrets Manager |
| *From step 5.5:* the runner and dispatch GitHub apps' private keys | Bitwarden items `GitHub russetleaf-runners - app private key` and `GitHub russetleaf-dispatch - app private key`; the Secrets Manager secret `rl/onprem/actions-runner-controller-runners/github-app` in russetleaf-onprem and the Kubernetes Secret `actions-runner-controller-github-app` (the runners app); the `dispatch` environment's secret `DISPATCH_APP_PRIVATE_KEY` in `russetleaf-gitops` (the dispatch app) | `russetleaf-runners`: registering and removing self-hosted runners in the organization's runner groups, so a leaked key can also register a rogue runner that takes the private repository's jobs, and change a runner group's repository access or `allows_public_repositories`; `russetleaf-dispatch`: starting and reading workflow runs in `russetleaf-onprem-jobs` | Yearly | The self-hosted runners (the runners app) or the dispatch path (the dispatch app), until the new key is in place |
| Cloudflare API token `rl-onprem-opentofu` (from step 4.3) | Bitwarden item `Cloudflare russetleaf - rl-onprem-opentofu API token` (with the account ID); the operator's terminal while OpenTofu runs | In the account: its tunnels, Access applications and policies, Access organizations, identity providers and groups, and notification policies with their webhook destinations (each **Edit**), and account rulesets (**Read**); in russetleaf.dev: DNS with DNSSEC, zone settings, WAF rules and transform rules (each **Edit**) ([Cloudflare Zero Trust setup guide](../phase-1-russetleaf-dev/setup/cloudflare-zero-trust.md#part-3-create-the-api-token-once), Part 3) | Yearly (it expires after a year) | OpenTofu's plans and applies for `envs/onprem`, until the new token is saved |
| *From step 4.3:* the tunnel's token | The OpenTofu state of `envs/onprem`; the Secret `cloudflared-tunnel-token` in `cloudflared` | Running a connector for the tunnel `rl-onprem`, and so receiving russetleaf.dev's traffic | On events | The site, while cloudflared restarts with the new token |
| Grafana admin password (from step 4.4, until Dex in step 4.7) | Bitwarden item `rl-onprem - Grafana admin login`; the Secret `monitoring-grafana-admin` (keys `admin-user` and `admin-password`) in `monitoring` on `rl-onprem` | Grafana at `monitoring.russetleaf.dev` as its administrator, behind Cloudflare Access's one-time PIN: the dashboards, and queries to Prometheus and Alertmanager | On events | Nothing: Grafana keeps no volume, so it takes the new password when it restarts |
| Heartbeat URL (from step 4.4) | Bitwarden item `Healthchecks.io russetleaf - rl-onprem alertmanager ping URL`; the Secret `monitoring-heartbeat-url` (key `url`) in `monitoring` on `rl-onprem` | Reporting the cluster alive to the healthchecks.io check `rl-onprem alertmanager`, which hides an outage while someone else pings it | On events | The dead man's switch, which alerts until the new URL is in use |
| *From step 4.5:* MariaDB and Valkey passwords; WordPress keys and salts | The cluster | The databases; WordPress's sessions | Quarterly ([ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md)) | Revoked by running the rotation job by hand |
| *From steps 4.7 and 5.8:* Google OAuth client secrets | Secrets Manager | Google sign-in for Dex and WordPress | Yearly | Google sign-in, until the new secret is synced |
| *From step 5.5:* the self-hosted runners' GitHub App key | Secrets Manager and the cluster | Registering runners for the organization's repos | On events | CI jobs on the self-hosted runners |
| *From steps 6.1 and 7.1:* Policy Reporter's and Falcosidekick's webhooks | Secrets Manager | Posting to their Slack channels | On events | Their alerts |
| *From Phase 3:* the ElastiCache AUTH token | Secrets Manager | The demo's cache | Replaced by regenerating it, or by the next `demo-up` | The demo's cache |

## Checks

1. **Record the start:** the date and time the leak was found, which credential, where it was exposed and since when (the commit, the paste, the screenshot), and every action from now on with its time. Keep the record in a file on the workstation, not in the channels a leaked token can post to.
2. **Find the credential in the inventory,** and note its severity from [Impact](#impact). A credential that is not in the inventory is added to it after the incident.
3. **Revoke and replace it now,** with its steps under [Fixes](#fixes), before looking for what was done with it.
4. **Then look for use of it,** from the time it was exposed until it was revoked:
    - **GitHub:** the organization's audit log (the organization's **Settings → Archive → Logs → Audit log**), filtered by the actor or the app.
    - **GitLab:** a token's usage dates and its last five addresses under the avatar, then **Edit profile → Access → Personal access tokens**; browser sign-ins under **Edit profile → Access → Active sessions**; and the mirror project's **Manage → Activity**.
    - **AWS:** CloudTrail for the access key ID, from the account that owns the key, once for each Region the key could reach (`aws cloudtrail lookup-events --region <Region> --lookup-attributes AttributeKey=AccessKeyId,AttributeValue=<key ID>`; it covers management events of the last 90 days), and GuardDuty's findings in the Security Tooling account.
    - **The cluster:** the Kubernetes audit log for the user or service account, and Argo CD's history for unexpected syncs.
    - **Slack:** unexpected messages in the channels the bot can post to.
5. **Remove the exposure** where it can be removed (delete the paste, the message or the file), and for a credential in a commit, leave the history as it is: the credential is revoked, and rewriting a public repo's history does not remove copies already made.

## Likely causes

- A credential printed to a terminal, a log or a chat, or pasted into a coding agent's session, against the security rules in `AGENTS.md`.
- A credential written to a file in a repo and committed, which push protection did not catch.
- A workstation lost, stolen or running malware.
- A provider's own breach.

## Fixes

Each fix revokes the old credential first and then replaces it. A Secret in the cluster is replaced with `kubectl replace`, never with a client-side `kubectl apply`, which would also copy the value into the Secret's `kubectl.kubernetes.io/last-applied-configuration` annotation. After any fix that changes a Bitwarden item, refresh the break-glass kit ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md#keeping-the-kit-current)).

Commands that read from Bitwarden need the CLI unlocked in the project's data folder, once per terminal. First check whether it already is:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
```

Expected: `project vault: yes` (the CLI's data folder is signed in to the project's account, whose address is at `russetleaf.dev`; only yes or no is printed, never the address), then `Bitwarden unlocked`. A hand-off logs this block in a child shell, so its `export` does not last: each later block that reads Bitwarden sets the data folder itself. Unlock it only if it prints `Bitwarden LOCKED`, in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so the unlock is the project's vault and both variables last in the terminal:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
export BW_SESSION="$(bw unlock --raw)"
```

and once the fix is done, also in a block of its own, not logged, since `unset` must act on the terminal itself:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw lock
unset BW_SESSION
```

### Bitwarden API key

The key is kept only in the break-glass kit, never in the vault (decision log, 2026-12-27), so the fix ends with a refreshed kit and no Bitwarden item changes. The old key is checked to be refused **before** the old kit's copies are replaced, since they are then its only copy.

> [!IMPORTANT]
> This fix was rewritten on 2026-12-27 for the key's move out of the vault, and reordered after the verifier reviewed it the same day; it has not yet been carried out in this form. It goes through the verifier, as `AGENTS.md` requires, before it is followed.

1. **Keep a copy of the old kit:** in Firefox's `personal` profile, download the encrypted kit, `russetleaf-break-glass-kit.txt.gpg`, from the kit's Google Drive folder to `~/Downloads`, before anything is replaced; step 4 reads the old key from it. After a theft of the safe this cloud copy is the only one ([break-glass kit compromise runbook](break-glass-kit-compromise.md)).
2. **Revoke:** in the Bitwarden web app, signed in to the project's account, open **Settings → Security → Keys** and select **Rotate API Key**. Bitwarden: "Rotating your key will invalidate your previous key and all active sessions using that key"; only the `client_secret` changes, and the `client_id` "does not change". Bitwarden's documentation names no dialog after **Rotate API Key**: if one appears, follow it (a master password prompt takes the master password of the project's account, typed from memory), note its labels, and correct this step with them.
3. **Sign the CLI in with the new key:** select **View API key**, which asks for the master password of the project's account, typed from memory, and shows the `client_id` and the new `client_secret`. In the project's data folder, log the CLI out:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw logout
    unset BW_SESSION
    bw status | jq -r .status
    ```

    Expected: `You have logged out.`, then `unauthenticated`. Then, in a block of its own, since it prompts: `bw login --apikey` asks `? client_id:`, then `? client_secret:`; paste each from the **View API key** dialog:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw login --apikey
    ```

    Expected: `You are logged in!`. Copy any harmless text, so the secret does not stay on the clipboard. Then check it, and unlock with `bw unlock` as above when Bitwarden is next needed ([workstation Bitwarden setup guide](../phase-1-russetleaf-dev/setup/workstation-bitwarden.md#part-2-the-cli)):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", .status'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `locked`. The new key **works**, as pasted from the page; step 5 checks the kit's copy.
4. **Check that the old key is refused,** read from the old kit downloaded in step 1 and tried in a throwaway data folder in memory, so the project's own sign-in is not touched and the key is never typed or shown. `gpg` opens a passphrase window, **Enter passphrase**: the kit passphrase, from memory:

    ```bash
    (
      kit="$(gpg --decrypt ~/Downloads/russetleaf-break-glass-kit.txt.gpg)"
      BW_CLIENTID="$(sed -n 's/^Bitwarden API key client_id: //p' <<<"${kit}" | tr -d '[:space:]')"
      BW_CLIENTSECRET="$(sed -n 's/^Bitwarden API key client_secret: //p' <<<"${kit}" | tr -d '[:space:]')"
      unset kit BW_SESSION
      export BW_CLIENTID BW_CLIENTSECRET
      export BITWARDENCLI_APPDATA_DIR="$(mktemp -d -p /dev/shm bw-key-check.XXXXXX)"
      [ -n "${BW_CLIENTSECRET}" ] && echo "Old client_secret read" || echo "Old client_secret NOT read"
      out="$(bw login --apikey --nointeraction 2>&1)" && echo "Old key: login accepted" || printf 'Old key: login refused: %s\n' "${out}"
      bw status | jq -r '"Old key: \(.status)"'
      bw logout >/dev/null 2>&1
      rm -rf "${BITWARDENCLI_APPDATA_DIR}"
    )
    rm ~/Downloads/russetleaf-break-glass-kit*.gpg
    ls -d /dev/shm/bw-key-check.* 2>&1
    ```

    Expected: `Old client_secret read`; `Old key: login refused: client_id or client_secret is incorrect. Try again.`; `Old key: unauthenticated`; then `No such file or directory`. If it prints `login accepted`, the old key still signs in: rotate again (step 2). Bitwarden may email the account about a log-in from a new device: expected.
5. **Put the new key in the kit:** refresh the break-glass kit, pasting the new `client_id` and `client_secret` from the **View API key** dialog at Part 2, step 2, which also checks the kit's copy ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md#keeping-the-kit-current)); the refreshed kit replaces the old printed pages, which are shredded, and both cloud copies.

### Cloudflare API token `rl-onprem-opentofu`

1. **Revoke:** in the Cloudflare dashboard, **Manage account → Access management → Account API tokens**; in the token's **⋯** menu, select **Roll**, then **Confirm**, which invalidates the old value, or **Delete** to revoke it. Cloudflare documents these labels for user tokens; if the account token list differs, use the API's Roll Token or Delete Token for account tokens.
2. **Replace:** after a roll, save the new value in the item; after a delete, create a new token as in the [Cloudflare Zero Trust setup guide](../phase-1-russetleaf-dev/setup/cloudflare-zero-trust.md#part-3-create-the-api-token-once) (Parts 3 and 4).
3. **Check:** run Part 4 of that guide, which finds the item and shows the new token **works** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)); then check that the **old token is refused**, read from the item's password history and sent in a header, never printed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Cloudflare russetleaf - rl-onprem-opentofu API token'
    bw sync
    item="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)]')"
    old="$(jq -r '(.[0].passwordHistory // [])[0].password // ""' <<<"${item}")"
    account_id="$(jq -r '.[0].fields[]? | select(.name == "Account ID") | .value' <<<"${item}")"
    [ -n "${old}" ] && printf 'Authorization: Bearer %s\n' "${old}" \
      | curl -s "https://api.cloudflare.com/client/v4/accounts/${account_id}/tokens/verify" --header @- | jq '{success}' \
      || echo "Old token not in the item's password history"
    unset n item old account_id
    ```

    Expected: `"success": false`, or an error; never `"success": true`. After a delete and a new item, the old token is not in the new item's history: Cloudflare's token list no longer shows it. Then search the account's audit log (**Manage Account → Audit Logs**) for actions by the token since the leak: actor type `account`, with the token's ID.

### The tunnel's token

The token lets anyone run a connector for the tunnel `rl-onprem` and so receive russetleaf.dev's traffic. A new tunnel replaces it, which also changes the DNS records' target; the site is down for the few minutes between the apply and cloudflared's restart.

1. **Check first** (read-only), with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`) and the operator's kubeconfig:

    ```bash
    git -C ~/GitHub/russetleaf-infra branch --show-current
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem sh -c '[ -n "${TF_VAR_state_passphrase}" ]' && echo "Passphrase set" || echo "Passphrase NOT set"
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem tofu -chdir="${HOME}/GitHub/russetleaf-infra/envs/onprem" state list | grep -E 'cloudflare_zero_trust_tunnel_cloudflared|tunnel_token'
    kubectl -n cloudflared get deployment cloudflared
    ```

    Expected: `main` (if not, commit or set aside the work in that clone, run `git -C ~/GitHub/russetleaf-infra switch main` and `git -C ~/GitHub/russetleaf-infra pull`, then run this step again); `Passphrase set` (if not, `direnv` prints the `.envrc`'s own error, such as an expired AWS sign-in, signed in again as in step 3 below); the tunnel `cloudflare_zero_trust_tunnel_cloudflared.this`, its configuration, the token's data source and `aws_secretsmanager_secret_version.tunnel_token` in the state; and the Deployment `cloudflared` with `READY` `2/2`.
2. **Stop cloudflared,** so the old tunnel has no connections when it is deleted:

    ```bash
    kubectl -n cloudflared scale deployment/cloudflared --replicas=0
    kubectl -n cloudflared get deployment cloudflared
    ```

    Expected: `deployment.apps/cloudflared scaled`, then `READY` `0/0` once the pods have stopped. The site is down from here until step 4.
3. **Revoke and replace** the tunnel with OpenTofu, in `russetleaf-infra/envs/onprem`, with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`) and signed in to AWS: if `aws sts get-caller-identity --profile rl-onprem-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set, which the AWS provider uses.

    Change to the folder, on a line of its own, so that direnv loads its `.envrc` (the state passphrase) when the prompt returns:

    ```bash
    cd ~/GitHub/russetleaf-infra/envs/onprem
    ```

    Then check whether the Bitwarden CLI is already unlocked in this terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. Unlock it only if it prints `Bitwarden LOCKED`, in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then load the Cloudflare token, the Cloudflare account's and zone's IDs, the operator's address, the Google OAuth client and the Slack webhook, without showing them. The exports must last in the terminal for the plan and the apply, so this block is copied on its own and not logged (a logged block runs in a child shell); it prints only `Syncing complete.`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    cf_item='Cloudflare russetleaf - rl-onprem-opentofu API token'
    export CLOUDFLARE_API_TOKEN="$(bw get password "${cf_item}")"
    export TF_VAR_cloudflare_account_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
    export TF_VAR_cloudflare_zone_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Zone ID") | .value')"
    export TF_VAR_operator_email="$(bw get username 'Google Workspace russetleaf - operator login')"
    export TF_VAR_google_oauth_client_id="$(bw get username 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_google_oauth_client_secret="$(bw get password 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_slack_onprem_alerts_webhook_url="$(bw get notes 'Slack russetleaf #rl-onprem-alerts - incoming webhook')"
    unset cf_item
    ```

    Then check that each is set, and initialize:

    ```bash
    for v in TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url; do
      [ -n "${!v}" ] && echo "${v} set" || echo "${v} EMPTY"
    done
    ls onprem.auto.tfvars
    tofu init
    ```

    Expected: each of the eight names followed by `set`; `onprem.auto.tfvars`; and `OpenTofu has been successfully initialized!`. Then plan the tunnel's replacement, save the plan as text for review, and check it with `tools/check_plan.py`, whose JSON input holds sensitive values in clear, so it is written to memory, never shown, and deleted at once:

    ```bash
    tofu plan -replace=cloudflare_zero_trust_tunnel_cloudflared.this -out=onprem.tfplan
    tofu show -no-color onprem.tfplan > /dev/shm/onprem-plan.txt
    tofu show -json onprem.tfplan > /dev/shm/onprem-plan.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/onprem-plan.json; rm -f /dev/shm/onprem-plan.json
    ```

    Expected: in the saved plan, the tunnel `cloudflare_zero_trust_tunnel_cloudflared.this` and its configuration replaced, the four `CNAME` records replaced or updated in place, and `aws_secretsmanager_secret_version.tunnel_token` replaced, since its `secret_string`, the new tunnel's token, is unknown until the apply and the AWS provider replaces a version whose `secret_string` changes; nothing else; then `0 problem(s)`. Then apply it; deleting the old tunnel ends its token:

    ```bash
    tofu apply onprem.tfplan
    rm onprem.tfplan /dev/shm/onprem-plan.txt
    ```

    Expected: `Apply complete!`, with the changes the plan showed.
4. **Put the new token in the cluster,** from the state, in the same terminal, and start cloudflared again:

    ```bash
    tofu output -raw tunnel_token \
      | kubectl -n cloudflared create secret generic cloudflared-tunnel-token --from-file=token=/dev/stdin \
          --dry-run=client -o yaml | kubectl replace -f -
    kubectl -n cloudflared scale deployment/cloudflared --replicas=2
    kubectl -n cloudflared rollout status deployment/cloudflared --timeout=120s
    ```

    Expected: `secret/cloudflared-tunnel-token replaced`, `deployment.apps/cloudflared scaled`, then `deployment "cloudflared" successfully rolled out`. Then lock Bitwarden and clear the secrets from the shell, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    Expected: `Your vault is locked.`

5. **Check:** `https://russetleaf.dev` loads, and the Cloudflare dashboard shows the new tunnel healthy and no old one.

### External Secrets bootstrap key

The key of the IAM user `rl-onprem-external-secrets` in russetleaf-onprem reads every `rl/onprem/*` secret, the tunnel token and the Slack bot token among them, except its own entry under `rl/onprem/external-secrets/`, which its IAM policy denies. After a leak it is deactivated at once, before OpenTofu replaces it; on the 90-day schedule ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md)), step 2 is skipped. The key is created by OpenTofu (`aws_iam_access_key.cluster["external-secrets"]` in `russetleaf-infra/envs/onprem`), which writes it to the Secrets Manager secret `rl/onprem/external-secrets/aws-access-key`; the cluster's Secret `external-secrets-aws-key` is copied from there by hand (`platform/external-secrets/README.md` in `russetleaf-gitops`). The store's status does not show a revoked key: with a static key, External Secrets' check of the store only reads the Secret, so `kubectl get clustersecretstore external-secrets-aws` stays `Valid` while every `ExternalSecret` fails; the checks below use the key itself and the `ExternalSecret`s.

In the operator's own terminal, with the tunnel up (`nmcli connection up rl-onprem-vpn`), the operator's kubeconfig and an AWS sign-in: if `aws sts get-caller-identity --profile rl-onprem-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set.

1. **Check first** (read-only):

    ```bash
    aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    aws iam list-access-keys --profile rl-onprem-admin --user-name rl-onprem-external-secrets \
      --query 'AccessKeyMetadata[].[Status,CreateDate]' --output text
    kubectl get externalsecrets -A
    git -C ~/GitHub/russetleaf-infra branch --show-current
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem sh -c '[ -n "${TF_VAR_state_passphrase}" ]' && echo "Passphrase set" || echo "Passphrase NOT set"
    direnv exec ~/GitHub/russetleaf-infra/envs/onprem tofu -chdir="${HOME}/GitHub/russetleaf-infra/envs/onprem" state list | grep aws_iam_access_key
    ```

    Expected:

    - `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_admin_<suffix>/<session name>`;
    - one key, `Active`, with its creation date;
    - every `ExternalSecret` `SecretSynced` `True`;
    - `main`, the branch the key's replacement is applied from (if not, commit or set aside the work in that clone and run `git -C ~/GitHub/russetleaf-infra switch main` and `git -C ~/GitHub/russetleaf-infra pull`, then run this step again);
    - `Passphrase set` (if not, `direnv` prints the `.envrc`'s own error, such as an expired AWS sign-in, or `direnv allow` has not been given for the folder);
    - five access keys, the instances of `aws_iam_access_key.cluster` for `db-backup`, `db-restore`, `external-secrets`, `k8s-audit-archive` and `loki` (six, with `db-physical-backup`, once the replica-recovery change built on 2026-12-27 is applied), of which this fix replaces only `aws_iam_access_key.cluster["external-secrets"]`.

    With two keys in IAM, a replacement was left half done: stop, and decide in the session which key the Secret holds before going on.

2. **Revoke:** deactivate the key the cluster's Secret holds (its `access-key` is the key's ID), then check that AWS refuses it, with the key read from the Secret into a child shell's environment, never shown. IAM is eventually consistent: if the check still prints the user's ARN, run the lines in parentheses again after a minute.

    ```bash
    old_id="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.access-key}' | base64 -d)"
    [ -n "${old_id}" ] && aws iam update-access-key --profile rl-onprem-admin --user-name rl-onprem-external-secrets \
      --access-key-id "${old_id}" --status Inactive && echo "Key deactivated" || echo "Key NOT deactivated"
    unset old_id
    aws iam list-access-keys --profile rl-onprem-admin --user-name rl-onprem-external-secrets \
      --query 'AccessKeyMetadata[].Status' --output text
    (
      AWS_ACCESS_KEY_ID="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.access-key}' | base64 -d)"
      AWS_SECRET_ACCESS_KEY="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.secret-access-key}' | base64 -d)"
      export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
      unset AWS_PROFILE AWS_SESSION_TOKEN
      aws sts get-caller-identity --region us-east-1 --query Arn --output text 2>&1 | sed -E 's/::[0-9]{12}:/::<account>:/'
    )
    ```

    Expected: `Key deactivated`; `Inactive`; then an error (usually `InvalidClientTokenId`; AWS does not document which code an inactive key returns), never `arn:aws:iam::<account>:user/rl-onprem-cluster/rl-onprem-external-secrets`. From here `ExternalSecret` refreshes fail, and the Secrets they made keep their values.

3. **Replace** the key with OpenTofu, in `russetleaf-infra/envs/onprem`. Change to the folder, on a line of its own, so that direnv loads its `.envrc` (the state passphrase) when the prompt returns:

    ```bash
    cd ~/GitHub/russetleaf-infra/envs/onprem
    ```

    Then check whether the Bitwarden CLI is already unlocked in this terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. Unlock it only if it prints `Bitwarden LOCKED`, in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then load the Cloudflare token, the Cloudflare account's and zone's IDs, the operator's address, the Google OAuth client and the Slack webhook, without showing them. The exports must last in the terminal for the plan and the apply, so this block is copied on its own and not logged (a logged block runs in a child shell); it prints only `Syncing complete.`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    cf_item='Cloudflare russetleaf - rl-onprem-opentofu API token'
    export CLOUDFLARE_API_TOKEN="$(bw get password "${cf_item}")"
    export TF_VAR_cloudflare_account_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
    export TF_VAR_cloudflare_zone_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Zone ID") | .value')"
    export TF_VAR_operator_email="$(bw get username 'Google Workspace russetleaf - operator login')"
    export TF_VAR_google_oauth_client_id="$(bw get username 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_google_oauth_client_secret="$(bw get password 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_slack_onprem_alerts_webhook_url="$(bw get notes 'Slack russetleaf #rl-onprem-alerts - incoming webhook')"
    unset cf_item
    ```

    Then check that each is set, and initialize:

    ```bash
    for v in TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url; do
      [ -n "${!v}" ] && echo "${v} set" || echo "${v} EMPTY"
    done
    ls onprem.auto.tfvars
    tofu init
    ```

    Expected: each of the eight names followed by `set`; `onprem.auto.tfvars`; and `OpenTofu has been successfully initialized!`. Then plan the key's replacement, save the plan as text for review, and check it with `tools/check_plan.py`, whose JSON input holds sensitive values in clear, so it is written to memory, never shown, and deleted at once:

    ```bash
    tofu plan -replace='aws_iam_access_key.cluster["external-secrets"]' -out=onprem.tfplan
    tofu show -no-color onprem.tfplan > /dev/shm/onprem-plan.txt
    tofu show -json onprem.tfplan > /dev/shm/onprem-plan.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/onprem-plan.json; rm -f /dev/shm/onprem-plan.json
    ```

    Expected: in the saved plan, two resources replaced and nothing else: `aws_iam_access_key.cluster["external-secrets"]`, created before it is destroyed, and `aws_secretsmanager_secret_version.external_secrets_key`, which the AWS provider replaces when `secret_string` changes (the old version stays in Secrets Manager as `AWSPREVIOUS`); then `0 problem(s)`. Then apply it:

    ```bash
    tofu apply onprem.tfplan
    rm onprem.tfplan /dev/shm/onprem-plan.txt
    aws iam list-access-keys --profile rl-onprem-admin --user-name rl-onprem-external-secrets \
      --query 'AccessKeyMetadata[].[Status,CreateDate]' --output text
    ```

    Expected: `Apply complete! Resources: 2 added, 0 changed, 2 destroyed.`; then one key, `Active`, created today. The apply deletes the old key, inactive or not. Then check that the old key, still in the cluster's Secret, is refused; on the 90-day schedule this is the first check of it:

    ```bash
    (
      AWS_ACCESS_KEY_ID="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.access-key}' | base64 -d)"
      AWS_SECRET_ACCESS_KEY="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.secret-access-key}' | base64 -d)"
      export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
      unset AWS_PROFILE AWS_SESSION_TOKEN
      aws sts get-caller-identity --region us-east-1 --query Arn --output text 2>&1 | sed -E 's/::[0-9]{12}:/::<account>:/'
    )
    ```

    Expected: an error (usually `InvalidClientTokenId`), never the user's ARN; if the ARN appears, run it again after a minute. On the schedule, `ExternalSecret` refreshes fail from the apply until step 4. Then lock Bitwarden and clear the secrets from the shell, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    Expected: `Your vault is locked.`

4. **Put the new key in the cluster,** piped from Secrets Manager so it never reaches a file, the screen or a command line, then sync every `ExternalSecret` at once rather than at its next refresh. `kubectl replace` keeps the key out of the `last-applied-configuration` annotation that a client-side `kubectl apply` adds:

    ```bash
    key="$(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
      --secret-id rl/onprem/external-secrets/aws-access-key --query SecretString --output text)" \
      && [ -n "$(jq -r '.access_key_id // empty' <<<"${key}")" ] \
      && [ -n "$(jq -r '.secret_access_key // empty' <<<"${key}")" ] \
      && kubectl -n external-secrets create secret generic external-secrets-aws-key \
        --from-file=access-key=<(jq -j '.access_key_id' <<<"${key}") \
        --from-file=secret-access-key=<(jq -j '.secret_access_key' <<<"${key}") \
        --dry-run=client -o yaml | kubectl replace -f - \
      && echo "Key saved" || echo "Key not saved"
    unset key
    kubectl get externalsecrets -A -o json \
      | jq -r '.items[] | "\(.metadata.namespace) \(.metadata.name)"' \
      | while read -r ns name; do kubectl -n "${ns}" annotate externalsecret "${name}" force-sync="$(date +%s)" --overwrite; done
    ```

    Expected: `secret/external-secrets-aws-key replaced`, `Key saved`, and one `annotated` line for each `ExternalSecret`.

5. **Check that the new key works:** the check of step 2, now with the new key, and every `ExternalSecret` synced:

    ```bash
    (
      AWS_ACCESS_KEY_ID="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.access-key}' | base64 -d)"
      AWS_SECRET_ACCESS_KEY="$(kubectl -n external-secrets get secret external-secrets-aws-key -o jsonpath='{.data.secret-access-key}' | base64 -d)"
      export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
      unset AWS_PROFILE AWS_SESSION_TOKEN
      aws sts get-caller-identity --region us-east-1 --query Arn --output text 2>&1 | sed -E 's/::[0-9]{12}:/::<account>:/'
    )
    kubectl get clustersecretstore external-secrets-aws
    kubectl get externalsecrets -A
    ```

    Expected: `arn:aws:iam::<account>:user/rl-onprem-cluster/rl-onprem-external-secrets`; the store `Valid` `True`; and every `ExternalSecret` `SecretSynced` `True`, its `LAST SYNC` an age shorter than the time since step 4. An `ExternalSecret` still `SecretSyncedError` after a minute is examined with `kubectl -n <namespace> describe externalsecret <name>`. The time from step 2 (on the schedule, from the apply in step 3) to step 4 is how long refreshes failed, recorded with the fix.

6. **Then investigate,** as [Checks](#checks) step 4 says, searching CloudTrail's event history in russetleaf-onprem by the user rather than by one key's ID, so that the old key and the new one are both covered, from the time the key was exposed, and counting the calls by address, action and result. First enter that time, in UTC, such as `2026-12-20T00:00:00Z`, at the prompt `Start time (UTC):`, in a block of its own, not logged, since `read` waits for the answer and the next pasted line would become it:

    ```bash
    read -r -p 'Start time (UTC): ' start
    ```

    Then:

    ```bash
    for r in us-east-1 us-west-2; do
      echo "== ${r}"
      aws cloudtrail lookup-events --profile rl-onprem-admin --region "${r}" \
        --lookup-attributes AttributeKey=Username,AttributeValue=rl-onprem-external-secrets \
        --start-time "${start}" --query 'Events[].CloudTrailEvent' --output json \
        | jq -r '.[] | fromjson | "\(.sourceIPAddress) \(.eventName) \(.errorCode // "ok")"' | sort | uniq -c
    done
    ```

    (`start` is left set: an `unset` in this logged block would not reach the terminal, and the value is a time, not a secret.) Expected: under each Region's heading, lines of a count, an address, an action and a result. The cluster's calls (`GetSecretValue` and `DescribeSecret`, `ok`) come from the on-premises network's public address, and the checks of steps 2, 3 and 5 (`GetCallerIdentity`) may appear from the workstation's. Any other address, or reads of secrets that no `ExternalSecret` names, show use by someone else; every secret the key could read since the leak began is then treated as leaked too, and replaced by its own fix.

    The loop covers only `us-east-1` and `us-west-2`, because the `RestrictRegions` SCP denies `cloudtrail:LookupEvents`, like every action not on its list, in every other Region, the operator's roles included. A call the leaked key made in another Region was refused by the same SCP, and is recorded in that Region's event history and in the organization trail `rl-org-trail`, whose logs are in the bucket `rl-org-cloudtrail-<suffix>` in russetleaf-log-archive, under `AWSLogs/<organization ID>/<russetleaf-onprem account ID>/CloudTrail/<Region>/`. Searching those logs is not yet a written procedure ([improvement I1-34](../phase-1-russetleaf-dev/improvements.md)); after a confirmed leak, it is planned in the incident's session.

### Grafana admin password

The password is behind Cloudflare Access, so using it also needs a one-time PIN sent to the operator's address; replacing it is enough.

1. **Replace:** in Bitwarden, open the item `rl-onprem - Grafana admin login`, select **Edit**, generate a new password ([account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases): 24 characters, `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), and **Save**. **Check the item** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): searched by name, exactly one item is found, with **Username** `admin`, the new password, and the old one under **Password history**.
2. **Put it in the cluster** and restart Grafana, which reads it only when it starts, piped from Bitwarden so it is never on a command line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    pw="$(bw get password 'rl-onprem - Grafana admin login')" && [ -n "${pw}" ] \
      && printf '%s' "${pw}" | kubectl -n monitoring create secret generic monitoring-grafana-admin \
           --from-literal=admin-user=admin --from-file=admin-password=/dev/stdin \
           --dry-run=client -o yaml | kubectl replace -f - \
      && echo "Password saved" || echo "Password not saved"
    unset pw
    kubectl -n monitoring rollout restart deployment/monitoring-grafana
    kubectl -n monitoring rollout status deployment/monitoring-grafana --timeout=180s
    ```

    Expected: `secret/monitoring-grafana-admin replaced`, `Password saved`, `deployment.apps/monitoring-grafana restarted`, then `deployment "monitoring-grafana" successfully rolled out`.

3. **Check that the new password works and the old one is refused** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): sign in at `https://monitoring.russetleaf.dev`, which asks, in order, for Cloudflare Access's one-time PIN, sent to the operator's address and read from that mailbox, then Grafana's user name, `admin`, and its password, copied from the item `rl-onprem - Grafana admin login`; sign out, and sign in with the old one, copied from the item's **Password history**, which Grafana refuses.

### Heartbeat URL

Anyone with the URL can report the cluster alive, which would hide an outage. A check's URL cannot be changed, so a new check replaces it.

1. **Replace:** in healthchecks.io, create the check again as in the [Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-6-the-heartbeat-check-rl-onprem-alertmanager), and save its URL in the item `Healthchecks.io russetleaf - rl-onprem alertmanager ping URL`, checked as that guide's Part 6 checks it (found by name, and the same URL as the new check's **How To Ping**) ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)).
2. **Put it in the cluster,** piped from Bitwarden:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    url="$(bw get password 'Healthchecks.io russetleaf - rl-onprem alertmanager ping URL')" && [ -n "${url}" ] \
      && printf '%s' "${url}" | kubectl -n monitoring create secret generic monitoring-heartbeat-url \
           --from-file=url=/dev/stdin --dry-run=client -o yaml | kubectl replace -f - \
      && echo "URL saved" || echo "URL not saved"
    unset url
    ```

    Expected: `secret/monitoring-heartbeat-url replaced` and `URL saved`. Alertmanager reads the file on each notification, and the kubelet updates the mounted Secret within its sync period (one minute by default) plus a short delay.
3. **Revoke:** once the new check shows **up**, delete the old one (its page, **Danger Zone**, **Remove**, then **Remove** in the dialog); its URL then finds no check. **Check that the old URL is refused,** read from the item's password history, never printed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Healthchecks.io russetleaf - rl-onprem alertmanager ping URL'
    old="$(bw list items --search "${n}" | jq -r --arg n "${n}" '.[] | select(.name == $n) | (.passwordHistory // [])[0].password // ""')"
    [ -n "${old}" ] && printf 'url = "%s"\n' "${old}" | curl -s -o /dev/null -w 'Old URL: HTTP %{http_code}\n' -K - \
      || echo "Old URL not in the item's password history"
    unset n old
    ```

    Expected: `Old URL: HTTP 404`: no check answers to it.

### Git signing key

1. **Revoke:** on GitHub, the avatar, then **Settings → SSH and GPG keys**, and **Delete** the signing key in its list of keys. GitHub keeps the **Verified** mark on commits it verified before, including any signed with the leaked key before the deletion, so check the commits made since the leak. On GitLab, the avatar, then **Edit profile → Access → SSH keys**, select **Revoke** next to the key, then **Revoke** in the dialog: GitLab then marks every commit the key signed as **Unverified**, which is the point after a leak (**Remove** would leave them verified).
2. **Replace:** create a new key and register it ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md)), and delete the old key file from `~/.ssh/`.

### GitHub CLI token

1. **Revoke:** on GitHub, the avatar, then **Settings → Applications → Authorized OAuth Apps**; next to **GitHub CLI**, select the **…** menu, then **Revoke**.
2. **Replace:** on the workstation, `gh auth login`, and check with `gh auth status`.

### GitLab personal access tokens

1. **Revoke:** on GitLab, the avatar, then **Edit profile → Access → Personal access tokens**; next to the token named after the repo, select the vertical ellipsis (**⋮**), then **Revoke**, and **Revoke** again in the dialog.
2. **Replace:** create a new token and save it in the repo's environment, as in the [GitLab group setup guide](../phase-1-russetleaf-dev/setup/gitlab-group.md#part-4-create-the-token-for-each-repo) (Parts 4 and 5), and update the Bitwarden item with the token and its expiry date.
3. **Check:** run the mirror workflow with `gh workflow run gitlab-sync.yml -R russetleaf/<repo>`, and check that GitLab's copy of `main` matches GitHub's, which shows the new token **works**. Then **check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)) with the commands of the [break-glass kit compromise runbook](break-glass-kit-compromise.md#part-12-machine-credentials), Part 12, step 1, after its workflow run: the item found once, `new token: HTTP 403` (accepted, though not allowed to describe itself) and `old token: HTTP 401` (refused).

### Google OAuth client secret `rl-onprem-access`

The client `rl-onprem-access` in the Google Cloud project `russetleaf`; its secret is in the Bitwarden item `Google Workspace russetleaf - rl-onprem-access OAuth client` and reaches Cloudflare only through `envs/onprem` (`TF_VAR_google_oauth_client_secret`). A client holds at most two secrets, and both work until one is disabled, so the new secret goes in before the old one is turned off ([Google Cloud, "Manage OAuth Clients"](https://support.google.com/cloud/answer/15549257)). The steps need the project's Owner role, or OAuth Config Editor.

1. **Check first** (read-only): signed in to the Google Cloud console as the Workspace administrator, with the project `russetleaf` selected, open the Google Auth Platform's **Clients** page (`https://console.cloud.google.com/auth/clients`) and select `rl-onprem-access`. Expected: one client secret, enabled. If it already has two, stop: one must be disabled and deleted first, which is decided in the session.
2. **Add the new secret:** on the client details page, **Add Secret** on the right side. Google shows the full secret only "once, at the time of its creation"; copy it straight into the next step, and do not download it. Expected: two secrets, the new one **Enabled**.
3. **Replace it in the item:** in the Bitwarden desktop app, edit the item's **Password** to the new secret and **Save**; the old value stays in its password history. Check the item ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): found once by its exact name with the password `set` (`bw list items --search '<name>' | jq` for that one item, no value shown); step 4 shows it **works**.
4. **Apply it:** plan and apply `envs/onprem` with `TF_VAR_google_oauth_client_secret` read from the item (its README). Expected: the plan updates `cloudflare_zero_trust_access_identity_provider.google_workspace` in place and nothing else. Then, in a private window, the Google Workspace row's **Test** under **Zero Trust → Integrations → Identity providers** signs in with the Workspace account, which shows the new secret **works** (while [improvement I1-28](../phase-1-russetleaf-dev/improvements.md) is open, the Test signs in and then fails only at fetching groups, as before the rotation).
5. **Disable the old secret:** on the client details page, **Disable** on the right side of the old secret, recognized by its last four characters. Google says it "will be invalid shortly", with no time given, and that a disabled secret "will be rejected in OAuth flows"; wait an hour, then repeat step 4's Test, which still signs in with the new secret. The old one cannot be tried without configuring Cloudflare with it again, so its **Disabled** state is the check. **Enable** reinstates it if something still used it.
6. **Delete the old secret** with the delete button next to it, which "cannot be undone". Expected: one secret, whose last four characters match the new value's.

### GPG backup key

The key decrypts every backup copy, so its leak is handled as a break-glass kit compromise: follow the [break-glass kit compromise runbook](break-glass-kit-compromise.md), which replaces the key and re-encrypts the copies.

### Internal CA root

The root cannot be revoked: internal clients trust it until their bundle no longer holds it. Until the CA rotation runbook exists (step 7.2), issue a new root, intermediate and certificates, so the leaked key no longer signs anything trusted:

1. **Issue a new root, then a new intermediate from it:** with the tunnel up (`nmcli connection up rl-onprem-vpn`) and the operator's kubeconfig. Deleting the root's Secret is the only way to give it a new key, since its `rotationPolicy: Never` keeps the key on any other renewal; cert-manager generates a key only when none exists. The intermediate is deleted after the new root exists, so its request does not fail against a missing CA:

    ```bash
    kubectl -n cert-manager delete secret internal-ca-root
    kubectl -n cert-manager wait --for=create secret/internal-ca-root --timeout=120s
    kubectl -n cert-manager get secret internal-ca-root -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -fingerprint -sha256
    kubectl -n cert-manager delete secret internal-ca-intermediate
    kubectl -n cert-manager wait --for=create secret/internal-ca-intermediate --timeout=120s
    kubectl -n cert-manager get certificates
    ```

    Expected: the root's Secret deleted and created again, with a fingerprint different from the one in the Bitwarden item's `SHA-256 fingerprint` field; then the intermediate's Secret deleted and created again; then every certificate `READY` `True`. trust-manager sends the new root to every labeled namespace by itself.

2. **Reissue every certificate from `internal-ca`:** a new CA certificate does not reissue the certificates it signed. cert-manager recommends `cmctl renew` for this, which the workstation does not install; deleting each certificate's Secret makes cert-manager issue it again as well, from the new intermediate:

    ```bash
    kubectl get certificates -A -o json \
      | jq -r '.items[] | select(.spec.issuerRef.name == "internal-ca" and .spec.issuerRef.kind == "ClusterIssuer") | "\(.metadata.namespace) \(.spec.secretName)"' \
      | while read -r ns secret; do kubectl -n "${ns}" delete secret "${secret}"; done
    ```

    Then restart the workloads that read those Secrets only at start-up.

3. **Replace the Bitwarden item** with the new root, with the **A new root** commands in the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#bootstrap-order-from-zero).

### OpenTofu GitHub apps' private keys

For one app after a leak, or both on the yearly schedule. A hand-off logs each copied block in a child shell (`AGENTS.md`), so no variable or `export` set in one block reaches the next: each block that reads Bitwarden sets the CLI's data folder and checks that the project's vault is unlocked itself, and works out the IDs it needs again by name. A block that prints `Bitwarden <state>: unlock the project's vault …` has done nothing else. Run the blocks in the terminal where the project's vault was unlocked (`BW_SESSION` lasts there). First the prerequisites:

- **Bitwarden,** the project's vault unlocked in this terminal, as at the top of **Fixes**: the read-only check there prints `project vault: yes` and `Bitwarden unlocked`; otherwise its unlock block, on its own.
- **`gh`,** signed in as the operator with the `admin:org` scope, which step 3's list of the organization's app installations needs (Part 18, step 1, of the setup guide) (read-only):

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    ```

    Expected: `Logged in to github.com account …` and a `Token scopes:` line that lists `admin:org`. If `admin:org` is missing, add it with this command, on its own and not logged, since it prompts:

    ```bash
    gh auth refresh -h github.com -s admin:org
    ```

    It prints a one-time code and asks to press **Enter** to open `https://github.com/login/device` in the browser; press **Enter**, enter the code on that page, sign in to GitHub if the browser asks (the username and password from the Bitwarden item `GitHub personal - operator login`, then a YubiKey touch), authorize GitHub CLI, and touch a YubiKey if GitHub asks to confirm access with a security key (the device page's buttons are not documented; follow the screen). Expected: `✓ Authentication complete.`
- **AWS,** signed in with the profile `rl-shared-admin` (russetleaf-shared-services with the `admin` permission set; read-only):

    ```bash
    aws sts get-caller-identity --profile rl-shared-admin --query Arn --output text
    ```

    Expected: an ARN containing `AWSReservedSSO_admin_`. If it fails instead (an expired or missing session), sign in with this command, on its own and not logged, since it prompts in the browser:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch, then approval on the screen that shows a client whose name begins with `botocore-client-` (AWS's documentation does not name that screen's button: it is the one that allows the client). Expected: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

1. **Add a new key:** in the [GitHub organization setup guide](../phase-1-russetleaf-dev/setup/github-organization.md#part-13-the-opentofu-apps-step-24), Part 13, step 4 (**Credentials** → **Key pairs** → **New key**); the browser downloads it.
2. **After a leak, revoke the old key at once:** under **Key pairs**, select **Delete** to the right of the old key, recognized by its fingerprint, and when GitHub asks to confirm deleting the private key, select **Delete** again. `envs/github`'s plans or applies fail until step 4. On the yearly schedule, leave it until step 5.
3. **Replace the Bitwarden item:** in one block, for each app whose new key file is in `~/Downloads`, the block keeps the old item's ID in a variable, creates the new item (as the guide's Part 13, step 6), checks the new item by its own ID (found, each field filled, and a token minted with its key: the guide's step 7 check), and only then moves the old item to the trash and shreds the file. An app with no new file is skipped, so in a one-app rotation the other app's line is `<other app>: no new key file, skipped`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as at the top of Fixes, then run this block again"
    else
      b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
      bw sync
      for app in russetleaf-opentofu-read russetleaf-opentofu; do
        n="GitHub ${app} - app private key"
        pem="$(ls -t ~/Downloads/${app}.*.private-key.pem 2>/dev/null | head -n 1)"
        [ -n "${pem}" ] || { echo "${app}: no new key file, skipped"; continue; }
        old="$(bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n) | .id] | join(" ")')"
        ids="$(gh api "apps/${app}" --jq '[.id, .client_id] | @tsv' 2>/dev/null | grep -E '^[0-9]+[[:space:]][^[:space:]]+$')"
        inst="$(gh api orgs/russetleaf/installations --jq ".installations[] | select(.app_slug == \"${app}\") | .id")"
        new="$([ -n "${ids}" ] && [ -n "${inst}" ] && bw get template item \
          | jq --arg n "${n}" --rawfile notes "${pem}" \
               --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" \
            '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
             | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                          {name: "Installation ID", value: $iid, type: 0}]' \
          | bw encode | bw create item | jq -r '.id // empty')"
        [ -n "${new}" ] || { echo "${app}: new item NOT created, old item kept"; continue; }
        item="$(bw get item "${new}")"
        jq -r '"notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)")' <<<"${item}"
        cid="$(jq -r '.fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
        iid="$(jq -r '.fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
        now="$(date +%s)"
        hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
        sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.notes' <<<"${item}") | b64url)"
        resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
          | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
            "https://api.github.com/app/installations/${iid}/access_tokens")"
        jq -S -c --arg app "${app}" '{app: $app, token: (if (.token // "") == "" then "NONE" else "minted" end), permissions}' <<<"${resp}"
        tok="$(jq -r '.token // empty' <<<"${resp}")"
        if [ -n "${tok}" ]; then
          printf 'Authorization: Bearer %s\n' "${tok}" \
            | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
          for o in ${old}; do bw delete item "${o}" >/dev/null && echo "${app}: old item moved to the trash"; done
          shred -u "${pem}" && echo "${app}: key file shredded"
        else
          bw delete item "${new}" --permanent >/dev/null \
            && echo "${app}: new key does not work: new item deleted, old item and key file kept"
        fi
      done
      bw sync
      for app in russetleaf-opentofu-read russetleaf-opentofu; do
        n="GitHub ${app} - app private key"
        bw list items --search "${n}" | jq -r --arg n "${n}" '"\($n): \([.[] | select(.name == $n)] | length) item(s)"'
      done
      unset -f b64url; unset app n pem old ids inst new item cid iid now hp sig resp tok o
    fi
    unset st
    ```

    Expected: `Syncing complete.` first (the block syncs at its start and again at its end); then, for each app rotated: `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`; a line with `"token":"minted"` and the app's permissions (as the guide's Part 13, step 7 lists them); `revoked: 204`; `<app>: old item moved to the trash` (once per old item); `<app>: key file shredded`; then `Syncing complete.` and, for each app, `GitHub <app> - app private key: 1 item(s)`: the item **found** by its exact name (the count leaves out the item in the trash, since the CLI lists trashed items only with `--trash`: in its source, `options.trash = options.trash || false;` and `const passesTrashFilter = options.trash === c.isDeleted;`). If the new key does not work: `<app>: new key does not work: new item deleted, old item and key file kept` (the failed item is deleted permanently, with `--permanent`, so it never reaches the trash that step 5 reads); fix the cause and run the block again. Any other result leaves the old item in place.
4. **Replace the Secrets Manager secret,** with the block of the guide's Part 13, step 9, for each app rotated alone (the line `apps=` names the one app, so the other app's secret is not written). For `russetleaf-opentofu-read`:

    ```bash
    apps="russetleaf-opentofu-read"
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as at the top of Fixes, then run this block again"
    else
      for app in ${apps}; do
        sid="rl/org/github/${app#russetleaf-}-app"
        n="GitHub ${app} - app private key"
        aws secretsmanager describe-secret --profile rl-shared-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
          && bw list items --search "${n}" \
          | jq -c --arg n "${n}" '.[] | select(.name == $n)
              | {app_id: (.fields[] | select(.name == "App ID") | .value),
                 installation_id: (.fields[] | select(.name == "Installation ID") | .value),
                 private_key: .notes}' \
          | aws secretsmanager put-secret-value --profile rl-shared-admin --region us-east-1 \
              --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text
      done
    fi
    unset st apps app sid n
    ```

    For `russetleaf-opentofu`:

    ```bash
    apps="russetleaf-opentofu"
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as at the top of Fixes, then run this block again"
    else
      for app in ${apps}; do
        sid="rl/org/github/${app#russetleaf-}-app"
        n="GitHub ${app} - app private key"
        aws secretsmanager describe-secret --profile rl-shared-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
          && bw list items --search "${n}" \
          | jq -c --arg n "${n}" '.[] | select(.name == $n)
              | {app_id: (.fields[] | select(.name == "App ID") | .value),
                 installation_id: (.fields[] | select(.name == "Installation ID") | .value),
                 private_key: .notes}' \
          | aws secretsmanager put-secret-value --profile rl-shared-admin --region us-east-1 \
              --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text
      done
    fi
    unset st apps app sid n
    ```

    Expected: the secret's name twice (`rl/org/github/opentofu-read-app` or `rl/org/github/opentofu-app`, from `describe-secret`, then `put-secret-value`). The operator cannot read the value back (`bootstrap/ci-secrets.tf` lets only each secret's one reader read it), so step 5's CI runs are the check that the stored key works.
5. **Check the new keys work, then remove the old ones:** start `opentofu-drift` by hand (`gh workflow run opentofu-drift.yml -R russetleaf/russetleaf-infra`), which plans with the read app, and, for the write app, `opentofu-apply` by hand (`gh workflow run opentofu-apply.yml -R russetleaf/russetleaf-infra`), approved in `apply`, its refresh-only apply ending `Apply complete! Resources: 0 added, 0 changed, 0 destroyed.` Both succeed, which shows the new keys **work**; then delete the old key on GitHub (step 2), if not done already. Under **Key pairs**, each app then lists one key, the new fingerprint.

    Then try each old key, read from the old item in the Bitwarden trash (kept there for 30 days), so GitHub's refusal is seen rather than assumed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as at the top of Fixes, then run this block again"
    else
      b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
      bw sync
      for app in russetleaf-opentofu-read russetleaf-opentofu; do
        n="GitHub ${app} - app private key"
        cur="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)] | .[0] // empty')"
        cid="$(jq -r '.fields[]? | select(.name == "Client ID") | .value' <<<"${cur}" 2>/dev/null)"
        iid="$(jq -r '.fields[]? | select(.name == "Installation ID") | .value' <<<"${cur}" 2>/dev/null)"
        trash="$(bw list items --trash --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)]')"
        count="$(jq 'length' <<<"${trash}")"
        if [ -z "${cid}" ] || [ -z "${iid}" ] || [ "${count:-0}" -eq 0 ]; then echo "${app}: no old item in the trash or no current item, skipped"; continue; fi
        for i in $(seq 0 $((count - 1))); do
          now="$(date +%s)"
          hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
          sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r --argjson i "${i}" '.[$i].notes' <<<"${trash}") | b64url)"
          if [ -z "${sig}" ]; then echo "${app}: not checked: key unreadable"; continue; fi
          resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
            | curl -s -w '\n%{http_code}' -X POST -H 'Accept: application/vnd.github+json' --header @- \
              "https://api.github.com/app/installations/${iid}/access_tokens")"
          code="$(tail -n 1 <<<"${resp}")"
          if [ "${code}" = 201 ]; then
            tok="$(sed '$d' <<<"${resp}" | jq -r '.token // empty')"
            printf 'Authorization: Bearer %s\n' "${tok}" \
              | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
            echo "${app}: OLD KEY STILL WORKS (HTTP 201): delete it on GitHub (step 2), then run this block again"
          elif [ "${code}" = 401 ]; then
            echo "${app}: old key refused: HTTP 401"
          else
            echo "${app}: not checked: HTTP ${code}"
          fi
        done
      done
      unset -f b64url; unset app n cur cid iid trash count i now hp sig resp code tok
    fi
    unset st
    ```

    Expected: `Syncing complete.`, then `<app>: old key refused: HTTP 401` for each old item. GitHub's page for the request lists five responses in its table of status codes: 201 (Created), 401 (Requires authentication), 403 (Forbidden), 404 (Resource not found) and 422 (Validation failed, or the endpoint has been spammed); no page names the one for a JWT signed with a deleted key, and only `401` shows that GitHub rejected the signature, so only `401` counts as refused. `<app>: not checked: HTTP <code>` (any other code, `000` when no answer arrived) proves nothing: check the network and the item's **Client ID** and **Installation ID**, and run the block again. `<app>: not checked: key unreadable` means the trashed item's note is not a key `openssl` can sign with (its error is shown above the line), so the old key cannot be tried from it; record that in the incident, and rely on GitHub's **Key pairs** list, which shows only the new fingerprint. An app not rotated shows `<app>: no old item in the trash or no current item, skipped`. `OLD KEY STILL WORKS` means the old key is still listed on GitHub: the token it minted has just been revoked (`revoked: 204`); delete the key (step 2) and run the block again. The old item stays in the trash, where Bitwarden empties it after 30 days.

### Runner and dispatch GitHub apps' private keys

For one app after a leak, or both on the yearly schedule (step 5.5). A hand-off logs each copied block in a child shell (`AGENTS.md`), so no variable or `export` set in one block reaches the next: each block that reads Bitwarden sets the CLI's data folder and checks that the project's vault is unlocked itself, and works out the IDs it needs again by name. A block that prints `Bitwarden <state>: unlock the project's vault …` has done nothing else. Run the blocks in the terminal where the project's vault was unlocked (`BW_SESSION` lasts there). First the prerequisites:

- **Bitwarden,** the project's vault unlocked in this terminal, as at the top of **Fixes**: the read-only check there prints `project vault: yes` and `Bitwarden unlocked`; otherwise its unlock block, on its own.
- **`gh`,** signed in as the operator with the `admin:org` scope, which step 3's list of the organization's app installations and step 5's runner-group endpoints need (read-only):

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    ```

    Expected: `Logged in to github.com account …` and a `Token scopes:` line that lists `admin:org`. If `admin:org` is missing, add it with this command, on its own and not logged, since it prompts:

    ```bash
    gh auth refresh -h github.com -s admin:org
    ```

    It prints a one-time code and asks to press **Enter** to open `https://github.com/login/device` in the browser; press **Enter**, enter the code on that page, sign in to GitHub if the browser asks (the username and password from the Bitwarden item `GitHub personal - operator login`, then a YubiKey touch), authorize GitHub CLI, and touch a YubiKey if GitHub asks to confirm access with a security key (the device page's buttons are not documented; follow the screen). Expected: `✓ Authentication complete.`
- For the runners app only:

    - **AWS,** signed in with the profile `rl-onprem-admin` (russetleaf-onprem with the `admin` permission set; read-only):

        ```bash
        aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text
        ```

        Expected: an ARN containing `AWSReservedSSO_admin_`. If it fails instead (an expired or missing session), sign in with this command, on its own and not logged, since it prompts in the browser:

        ```bash
        aws sso login --sso-session russetleaf
        ```

        It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch, then approval on the screen that shows a client whose name begins with `botocore-client-` (AWS's documentation does not name that screen's button: it is the one that allows the client). Expected: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.
    - **The WireGuard tunnel** up, for `kubectl` in step 4:

        ```bash
        nmcli connection up rl-onprem-vpn
        kubectl config current-context
        ```

        Expected: `Connection successfully activated (D-Bus active path: …)`, as in the server network guide, then `admin@rl-onprem`. When the tunnel is already up, what `nmcli` prints is not documented: follow the screen, and go on if the context line follows. If the context differs, run `kubectl config use-context admin@rl-onprem` and check again.

1. **Add a new key:** in the [GitHub organization setup guide](../phase-1-russetleaf-dev/setup/github-organization.md#part-18-the-runner-and-dispatch-apps-step-55), Part 18, step 4 (**Credentials** → **Key pairs** → **New key**); the browser downloads it.
2. **After a leak, revoke the old key at once:** under **Key pairs**, select **Delete** to the right of the old key, recognized by its fingerprint, and when GitHub asks to confirm deleting the private key, select **Delete** again. The runners stop taking jobs (the runners app) or the dispatch fails (the dispatch app) until step 4. On the yearly schedule, leave it until step 6.
3. **Replace the Bitwarden item:** in one block, for each app whose new key file is in `~/Downloads`, the block keeps the old item's ID in a variable, creates the new item (as the guide's Part 18, step 6), checks the new item by its own ID (found, each field filled, and a token minted with its key: the guide's step 7 check), and only then moves the old item to the trash and shreds the file. An app with no new file is skipped, so in a one-app rotation the other app's line is `<other app>: no new key file, skipped`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as at the top of Fixes, then run this block again"
    else
      b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
      bw sync
      for app in russetleaf-runners russetleaf-dispatch; do
        n="GitHub ${app} - app private key"
        pem="$(ls -t ~/Downloads/${app}.*.private-key.pem 2>/dev/null | head -n 1)"
        [ -n "${pem}" ] || { echo "${app}: no new key file, skipped"; continue; }
        old="$(bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n) | .id] | join(" ")')"
        ids="$(gh api "apps/${app}" --jq '[.id, .client_id] | @tsv' 2>/dev/null | grep -E '^[0-9]+[[:space:]][^[:space:]]+$')"
        inst="$(gh api orgs/russetleaf/installations --jq ".installations[] | select(.app_slug == \"${app}\") | .id")"
        new="$([ -n "${ids}" ] && [ -n "${inst}" ] && bw get template item \
          | jq --arg n "${n}" --rawfile notes "${pem}" \
               --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" \
            '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
             | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                          {name: "Installation ID", value: $iid, type: 0}]' \
          | bw encode | bw create item | jq -r '.id // empty')"
        [ -n "${new}" ] || { echo "${app}: new item NOT created, old item kept"; continue; }
        item="$(bw get item "${new}")"
        jq -r '"notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)")' <<<"${item}"
        cid="$(jq -r '.fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
        iid="$(jq -r '.fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
        now="$(date +%s)"
        hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
        sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.notes' <<<"${item}") | b64url)"
        resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
          | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
            "https://api.github.com/app/installations/${iid}/access_tokens")"
        jq -S -c --arg app "${app}" '{app: $app, token: (if (.token // "") == "" then "NONE" else "minted" end), permissions}' <<<"${resp}"
        tok="$(jq -r '.token // empty' <<<"${resp}")"
        if [ -n "${tok}" ]; then
          printf 'Authorization: Bearer %s\n' "${tok}" \
            | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
          for o in ${old}; do bw delete item "${o}" >/dev/null && echo "${app}: old item moved to the trash"; done
          shred -u "${pem}" && echo "${app}: key file shredded"
        else
          bw delete item "${new}" --permanent >/dev/null \
            && echo "${app}: new key does not work: new item deleted, old item and key file kept"
        fi
      done
      bw sync
      for app in russetleaf-runners russetleaf-dispatch; do
        n="GitHub ${app} - app private key"
        bw list items --search "${n}" | jq -r --arg n "${n}" '"\($n): \([.[] | select(.name == $n)] | length) item(s)"'
      done
      unset -f b64url; unset app n pem old ids inst new item cid iid now hp sig resp tok o
    fi
    unset st
    ```

    Expected: `Syncing complete.` first (the block syncs at its start and again at its end); then, for each app rotated: `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`; a line with `"token":"minted"` and the app's permissions (for `russetleaf-runners`, `"metadata":"read"` and `"organization_self_hosted_runners":"write"`; for `russetleaf-dispatch`, `"actions":"write"` and `"metadata":"read"`); `revoked: 204`; `<app>: old item moved to the trash` (once per old item); `<app>: key file shredded`; then `Syncing complete.` and, for each app, `GitHub <app> - app private key: 1 item(s)`: the item **found** by its exact name (the count leaves out the item in the trash, since the CLI lists trashed items only with `--trash`: in its source, `options.trash = options.trash || false;` and `const passesTrashFilter = options.trash === c.isDeleted;`). If the new key does not work: `<app>: new key does not work: new item deleted, old item and key file kept` (the failed item is deleted permanently, with `--permanent`, so it never reaches the trash that step 6 reads); fix the cause and run the block again. Any other result leaves the old item in place.
4. **Replace the key where it is used:** for the runners app, the guide's Part 18, step 9 (Secrets Manager), then have External Secrets copy it into the cluster at once and check that it did (read-only apart from the annotation, with the tunnel and context of the prerequisites):

    ```bash
    es=actions-runner-controller-github-app
    ns=actions-runner-controller-runners
    before="$(kubectl -n "${ns}" get externalsecret "${es}" -o jsonpath='{.status.refreshTime}')"
    kubectl -n "${ns}" annotate externalsecret "${es}" force-sync="$(date +%s)" --overwrite
    after="${before}"
    for _ in $(seq 1 30); do
      after="$(kubectl -n "${ns}" get externalsecret "${es}" -o jsonpath='{.status.refreshTime}')"
      [ "${after}" != "${before}" ] && break
      sleep 2
    done
    [ "${after}" != "${before}" ] && echo "refreshed: yes" || echo "refreshed: NO"
    kubectl -n "${ns}" get externalsecret "${es}" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
    unset es ns before after
    ```

    Expected: `externalsecret.external-secrets.io/actions-runner-controller-github-app annotated`, then `refreshed: yes` (the ExternalSecret's `status.refreshTime`, the time External Secrets last fetched the value and updated the Secret, has changed), then `True`. `refreshed: NO` after the minute of waiting: look at the ExternalSecret's events with `kubectl -n actions-runner-controller-runners describe externalsecret actions-runner-controller-github-app`. For the dispatch app, the guide's Part 18, step 10 (the `dispatch` environment's secret), whose blocks set what they need themselves.
5. **After a leak of the runners app's key, check what it may have changed:** read the runner group back and list its runners (both read-only):

    ```bash
    gh api orgs/russetleaf/actions/runner-groups --jq '.runner_groups[] | select(.name == "rl-onprem") | [.visibility, .allows_public_repositories, .id] | @tsv'
    gh api "orgs/russetleaf/actions/runner-groups/$(gh api orgs/russetleaf/actions/runner-groups --jq '.runner_groups[] | select(.name == "rl-onprem") | .id')/runners" --jq '.runners[] | [.name, .status] | @tsv'
    ```

    Expected: `selected`, `false` and the group's ID; then only runners named after the scale sets `rl-onprem` or `rl-onprem-staging`, or none. Any other runner is removed at once: on `https://github.com`, open the organization's main page (profile picture → **Organizations** → **russetleaf**), then **Settings**; in the left sidebar, **Actions**, then **Runners**; click the runner's name, then **Remove**, and in the dialog, **Force remove this runner**. Expected: the runner is no longer listed. A changed setting is set back as the [GitHub organization setup guide](../phase-1-russetleaf-dev/setup/github-organization.md)'s Part 17 sets it.
6. **Check the new keys work, then remove the old ones:** start the runner test by hand (`gh workflow run runner-test.yml -R russetleaf/russetleaf-gitops --ref main`), which signs in with the dispatch app and runs a job on a runner registered with the runners app; it succeeds, which shows both new keys **work**. Then delete the old key on GitHub (step 2), if not done already. Under **Key pairs**, each app then lists one key, the new fingerprint.

    Then try each old key, read from the old item in the Bitwarden trash (kept there for 30 days), so GitHub's refusal is seen rather than assumed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as at the top of Fixes, then run this block again"
    else
      b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
      bw sync
      for app in russetleaf-runners russetleaf-dispatch; do
        n="GitHub ${app} - app private key"
        cur="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)] | .[0] // empty')"
        cid="$(jq -r '.fields[]? | select(.name == "Client ID") | .value' <<<"${cur}" 2>/dev/null)"
        iid="$(jq -r '.fields[]? | select(.name == "Installation ID") | .value' <<<"${cur}" 2>/dev/null)"
        trash="$(bw list items --trash --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)]')"
        count="$(jq 'length' <<<"${trash}")"
        if [ -z "${cid}" ] || [ -z "${iid}" ] || [ "${count:-0}" -eq 0 ]; then echo "${app}: no old item in the trash or no current item, skipped"; continue; fi
        for i in $(seq 0 $((count - 1))); do
          now="$(date +%s)"
          hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
          sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r --argjson i "${i}" '.[$i].notes' <<<"${trash}") | b64url)"
          if [ -z "${sig}" ]; then echo "${app}: not checked: key unreadable"; continue; fi
          resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
            | curl -s -w '\n%{http_code}' -X POST -H 'Accept: application/vnd.github+json' --header @- \
              "https://api.github.com/app/installations/${iid}/access_tokens")"
          code="$(tail -n 1 <<<"${resp}")"
          if [ "${code}" = 201 ]; then
            tok="$(sed '$d' <<<"${resp}" | jq -r '.token // empty')"
            printf 'Authorization: Bearer %s\n' "${tok}" \
              | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
            echo "${app}: OLD KEY STILL WORKS (HTTP 201): delete it on GitHub (step 2), then run this block again"
          elif [ "${code}" = 401 ]; then
            echo "${app}: old key refused: HTTP 401"
          else
            echo "${app}: not checked: HTTP ${code}"
          fi
        done
      done
      unset -f b64url; unset app n cur cid iid trash count i now hp sig resp code tok
    fi
    unset st
    ```

    Expected: `Syncing complete.`, then `<app>: old key refused: HTTP 401` for each old item. GitHub's page for the request lists five responses in its table of status codes: 201 (Created), 401 (Requires authentication), 403 (Forbidden), 404 (Resource not found) and 422 (Validation failed, or the endpoint has been spammed); no page names the one for a JWT signed with a deleted key, and only `401` shows that GitHub rejected the signature, so only `401` counts as refused. `<app>: not checked: HTTP <code>` (any other code, `000` when no answer arrived) proves nothing: check the network and the item's **Client ID** and **Installation ID**, and run the block again. `<app>: not checked: key unreadable` means the trashed item's note is not a key `openssl` can sign with (its error is shown above the line), so the old key cannot be tried from it; record that in the incident, and rely on GitHub's **Key pairs** list, which shows only the new fingerprint. An app not rotated shows `<app>: no old item in the trash or no current item, skipped`. `OLD KEY STILL WORKS` means the old key is still listed on GitHub: the token it minted has just been revoked (`revoked: 204`); delete the key (step 2) and run the block again. The old item stays in the trash, where Bitwarden empties it after 30 days.

### OpenTofu state passphrase

Rotate it at once as [ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md) sets out, following the [OpenTofu state runbook](https://github.com/russetleaf/russetleaf-infra/blob/main/docs/runbooks/opentofu-state.md) (in `russetleaf-infra`), Part 4, whose steps the hand-off writes out in full: the old passphrase kept in Bitwarden as `OpenTofu russetleaf (retired v<n>) - state passphrase`, a new [state passphrase](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) (64 characters: `A-Z`, `a-z` and `0-9`) generated in `OpenTofu russetleaf - state passphrase`, a vault export holding both, both put into Secrets Manager (`rl/org/opentofu/state-passphrase` and `rl/org/opentofu/state-passphrase-previous`), the new key added with the old one as its `fallback`, every state re-encrypted by a refresh-only apply, and the fallback removed. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): each item found once by its exact name, the two values different, every state's metadata naming only the new key, the new passphrase **working** alone (`tofu plan` shows `No changes.` in every root module), and the old one **refused** (`decryption failed`). The old passphrase still opens the state copies made before the rotation; it stays in the kit for 12 months, as the ADR requires, and the copies made with it are the part of the leak that cannot be undone.

### Renovate app private key

1. **Add a new key first** (GitHub refuses to delete an app's only key): in the organization's **Settings → Developer settings → GitHub Apps**, select **Edit** next to `russetleaf-renovate`, then **Credentials** in the left sidebar, then **Key pairs**, then **New key**; the browser downloads it.
2. **Revoke the old key:** under **Key pairs**, select **Delete** to the right of the old key, recognized by its fingerprint.
3. **Replace:** note the old Bitwarden item's ID:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw list items --search 'GitHub russetleaf-renovate - app private key' \
      | jq -r '.[] | select(.name == "GitHub russetleaf-renovate - app private key") | .id'
    ```

    Then save the new key as in Part 2 of the [Renovate setup guide](../phase-1-russetleaf-dev/setup/renovate.md#part-2-the-private-key-in-bitwarden-once), which creates a new item; move the old item to the trash with `bw delete item <old ID>`, so only one item has the name; then set the environment's secret as in Part 4, and `shred -u` the downloaded file.
4. **Check:** run the Renovate workflow by hand (`gh workflow run renovate.yml -R russetleaf/russetleaf-docs`), and check that it succeeds, which shows the new key **works**; the setup guide's Part 2 has already checked the item and that its note matches the key file ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)). The old key is not tried: GitHub deleted it in step 2, and its file was shredded.

### Slack bot token

1. **Revoke** with Slack's `auth.revoke` method, the token read from Bitwarden and sent in a header, never printed:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && printf 'Authorization: Bearer %s\n' "${token}" \
      | curl -s -X POST https://slack.com/api/auth.revoke --header @- | jq '{ok, revoked}'
    unset token
    ```

    Expected: `"ok": true` and `"revoked": true`. Revoking deactivates the bot user, removes it from every channel, and removes the app's incoming webhooks; the app itself stays installed.
2. **Replace:** at `https://api.slack.com/apps`, select `russetleaf-bot`, reinstall it to the workspace from **Install App**, copy the new bot token (it starts with `xoxb-`) into the item `Slack russetleaf - bot token`, and add the bot to every channel again ([Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-2-the-bot-russetleaf-bot), steps 2 and 3). Then put the token in the cluster, piped from Bitwarden so it is never on a command line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && printf '%s' "${token}" | kubectl -n argocd create secret generic argocd-notifications-secret \
           --from-file=slack-token=/dev/stdin --dry-run=client -o yaml | kubectl replace -f - \
      && echo "Token saved" || echo "Token not saved"
    token="$(bw get password 'Slack russetleaf - bot token')" && [ -n "${token}" ] \
      && printf '%s' "${token}" | kubectl -n monitoring create secret generic monitoring-slack-token \
           --from-file=token=/dev/stdin --dry-run=client -o yaml | kubectl replace -f - \
      && echo "Token saved" || echo "Token not saved"
    unset token
    ```

    Expected: `Token saved` twice. Alertmanager reads its copy on each notification, so it needs no restart. Then **check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item is found once, the new token **works** with Slack's `auth.test`, and the old one, from the item's password history, is **refused**:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    n='Slack russetleaf - bot token'
    item="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)]')"
    jq -r --arg n "${n}" 'length | "\(.) item(s) named \($n)"' <<<"${item}"
    for which in new old; do
      if [ "${which}" = new ]; then t="$(jq -r '.[0].login.password // ""' <<<"${item}")"; else t="$(jq -r '(.[0].passwordHistory // [])[0].password // ""' <<<"${item}")"; fi
      [ -n "${t}" ] && printf 'Authorization: Bearer %s\n' "${t}" \
        | curl -s -X POST https://slack.com/api/auth.test --header @- | jq -c --arg w "${which}" '{token: $w, ok, error}' \
        || echo "${which} token: not in the item"
    done
    unset n item which t
    ```

    Expected: `1 item(s) named Slack russetleaf - bot token`, then `{"token":"new","ok":true,"error":null}` and, for the old token, `"ok":false` with any error (Slack documents `account_inactive` and `invalid_auth` among them); `"ok":true` for the old token means it still works.

3. **Replace every webhook** on the app, since the revocation removed them all: today the `#rl-security` webhook below, and from steps 6.1 and 7.1 those of Policy Reporter and Falcosidekick.

### Slack incoming webhook for `#rl-onprem-alerts`

Create a new webhook and replace the Bitwarden item, as in the [Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-9-cloudflare-notifications-in-rl-onprem-alerts) (Part 9, steps 1 and 2); step 2 checks the item and that the new URL **works** with a test message ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)). Then apply `envs/onprem` with the new URL in `TF_VAR_slack_onprem_alerts_webhook_url` (its README's plan and apply). Expected: the plan updates `cloudflare_notification_policy_webhooks.onprem_alerts` in place and nothing else. Then remove the old URL on the **Incoming Webhooks** page with the trash icon at the end of its row; the page then lists one URL for `rl-onprem-alerts`, which shows the old one is refused.

### Slack incoming webhook for `#rl-security`

1. **Replace the webhook in Slack, Bitwarden and the workflow's environment:** create a new webhook and save it in the item and in the `slack-security` environment, as in the [Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-5-security-advisories-in-rl-security) (Part 5, steps 4 and 5); step 5 checks the item and that the new URL **works** with a test message ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)).
2. **Put the new URL in Secrets Manager** for `opentofu-drift`, piped from the item so it is never shown or on a command line. In the same terminal, with the Bitwarden CLI still unlocked, signed in to AWS: if `aws sts get-caller-identity --profile rl-shared-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-shared-admin` is russetleaf-shared-services with the `admin` permission set, the one session the secret's key lets put a value:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    aws secretsmanager describe-secret --profile rl-shared-admin --region us-east-1 \
      --secret-id rl/org/slack/security-webhook --query Name --output text \
      && url="$(bw get notes 'Slack russetleaf #rl-security - incoming webhook')" && [ -n "${url}" ] \
      && printf '%s' "${url}" | aws secretsmanager put-secret-value --profile rl-shared-admin --region us-east-1 \
        --secret-id rl/org/slack/security-webhook --secret-string file:///dev/stdin --query Name --output text
    unset url
    ```

    Expected: `rl/org/slack/security-webhook` twice (from `describe-secret`, then `put-secret-value`). Only the plan role can read the value back (`bootstrap/ci-secrets.tf`), so the next step checks it from CI.

3. **Check that `opentofu-drift` reads the new value:** start it by hand and wait for its result:

    ```bash
    gh workflow run opentofu-drift.yml -R russetleaf/russetleaf-infra
    sleep 10
    id="$(gh run list -R russetleaf/russetleaf-infra --workflow opentofu-drift.yml --limit 1 --json databaseId -q '.[0].databaseId')"
    gh run watch "${id}" -R russetleaf/russetleaf-infra --exit-status >/dev/null && echo "opentofu-drift passed" || echo "opentofu-drift FAILED"
    gh run view "${id}" -R russetleaf/russetleaf-infra --json jobs -q '.jobs[].steps[] | select(.name == "Read the passphrase, the read app'"'"'s key and the webhook") | .conclusion'
    ```

    Expected: `opentofu-drift passed`, then `success`: the plan role read the new value. The workflow posts to the webhook only when it finds drift or fails, so the URL itself was checked by the test message in step 1.
4. **Remove the old URL,** as in the guide's paragraph on a leaked webhook. A note keeps no history, so the old URL cannot be tried from the item; once it is removed, the **Incoming Webhooks** page lists only the new URL under **Webhook URLs for Your Workspace**, which shows the old one is refused. <!-- style: allow -->

### SSH keys

A key handle alone is useless without its YubiKey. A lost or stolen YubiKey is handled by the [break-glass kit compromise runbook](break-glass-kit-compromise.md) (its YubiKey steps), which removes the key from GitHub and GitLab.

### Talos client credentials and the secrets bundle

These cannot be revoked. Until the CA rotation runbook exists (step 7.2), a leak of the talosconfig or the break-glass kubeconfig is a SEV1: treat the cluster as possibly compromised, follow the **On-premises cluster compromised** row of the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#scenarios), and rebuild with new Talos secrets if there is any sign of use. A leak of the secrets bundle needs that rebuild in any case.

### WireGuard key of the workstation

1. **Revoke:** on the router `rl-onprem-rt01`, remove the workstation's peer, or replace its public key ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)).
2. **Replace:** on the workstation, generate a new key pair as in that guide, give the router the new public key, and check the tunnel with `nmcli connection up rl-onprem-vpn` and `ping -c 3 10.10.0.1`; then add a new preshared key (the guide's Part 4, step 8). A leaked preshared key alone is replaced the same way: the fallback of step 8 removes it from both ends, then step 8 adds a new one.

## Escalation

- A leak that reached the cluster's administrator credentials, the state passphrase with a copy of the state, or the internal CA root: SEV1, handled by the operator at once, with the incident thread in `#rl-critical`.
- A provider's own breach: follow the provider's notice, and rotate every credential with that provider.
- If a revocation fails or the provider's console is unreachable: the provider's support, with the account's recovery details from the break-glass kit.

## Related

- [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md): when credentials change.
- [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md): incident response and the runbook index.
- [Break-glass kit compromise](break-glass-kit-compromise.md).
- [Disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md).
- `docs/runbooks/rotate-cluster-ca.md` in `russetleaf-gitops` (step 7.2).

## References

- jq: ["jq manual"](https://jqlang.org/manual/) (`--rawfile`), checked 2026-12-28
- Bitwarden: ["Password Manager CLI"](https://bitwarden.com/help/cli/) (`bw delete` to the trash, `--permanent`) and the CLI's source, [`list.command.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/commands/list.command.ts) (trashed items listed only with `--trash`), checked 2026-12-28
- Bitwarden: ["CLI Authentication via API Key"](https://bitwarden.com/help/personal-api-key/), checked 2026-12-27
- GitHub: ["Reviewing your authorized OAuth apps"](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps), checked 2026-12-17
- GitHub: ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), checked 2026-12-17
- GitHub: ["Removing self-hosted runners"](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/remove-runners) (**Remove**, **Force remove this runner**) and ["REST API endpoints for self-hosted runner groups"](https://docs.github.com/en/rest/actions/self-hosted-runner-groups) (the `admin:org` scope, `runner_groups`, `runners`), checked 2026-12-28
- GitHub: ["Reviewing the audit log for your organization"](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/reviewing-the-audit-log-for-your-organization), checked 2026-12-17
- GitLab: ["Personal access tokens"](https://docs.gitlab.com/user/profile/personal_access_tokens/), ["Active sessions"](https://docs.gitlab.com/user/profile/active_sessions/), ["Use SSH keys to communicate with GitLab"](https://docs.gitlab.com/user/ssh/) and ["Sign commits with SSH keys"](https://docs.gitlab.com/user/project/repository/signed_commits/ssh/), checked 2026-12-17
- Slack: ["auth.revoke"](https://docs.slack.dev/reference/methods/auth.revoke), ["Installing with OAuth"](https://docs.slack.dev/authentication/installing-with-oauth) (revoking tokens removes their webhooks) and ["Token types"](https://docs.slack.dev/authentication/tokens/), checked 2026-12-17
- AWS: ["lookup-events"](https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/lookup-events.html) (AWS CLI), checked 2026-12-17
- AWS: ["Configuring IAM Identity Center authentication with the AWS CLI"](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html) ("The sign in process might prompt you to allow the AWS CLI access to your data"), checked 2026-12-26
- AWS: ["update-access-key"](https://docs.aws.amazon.com/cli/latest/reference/iam/update-access-key.html), ["list-access-keys"](https://docs.aws.amazon.com/cli/latest/reference/iam/list-access-keys.html), ["get-secret-value"](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/get-secret-value.html) and ["get-caller-identity"](https://docs.aws.amazon.com/cli/latest/reference/sts/get-caller-identity.html) ("No permissions are required to perform this operation") (AWS CLI), checked 2026-12-26
- External Secrets: ["AWS Secrets Manager"](https://external-secrets.io/latest/provider/aws-secrets-manager/), and its source at v2.15.0, `providers/v1/aws/secretsmanager/secretsmanager.go` (the store's `Validate` only retrieves the static credentials, so a revoked key leaves the store `Valid`), checked 2026-12-26
- GitHub: ["About commit signature verification"](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification) (persistent verification), checked 2026-12-17
- cert-manager: ["Certificate resource"](https://cert-manager.io/docs/usage/certificate/) and ["CA"](https://cert-manager.io/docs/configuration/ca/) (a new CA certificate does not reissue leaf certificates), checked 2026-12-17
