# Runbook: break-glass kit compromised

> [!NOTE]
> The click paths in this runbook come from each provider's documentation, checked on the dates in [References](#references). Providers change their consoles without notice, and their own documentation can lag behind the console. Where a provider's documentation does not name a button, the label comes from the screen (checked on 2026-11-19, and marked so in the step), or the step says it is not yet known: record the label the screen shows at the first drill, and fix the step. During an incident, follow what the screen shows.

## Summary

The **break-glass kit** holds the root credentials: Bitwarden's two-step login recovery code and API key, AWS root, the Google Accounts, Microsoft, the YubiKeys' PINs, and the GPG key that decrypts the backup copies in Cloudflare R2. Bitwarden's master password is not in it, so the kit alone does not open the vault; but the Google Accounts it exposes are the sign-in or email for other services (Cloudflare, Slack, the uptime checker), and the vault may have been opened if the master password was ever seen, so this runbook secures every account ([disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#break-glass-kit), [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md)). This runbook is for any exposure of the kit. Its worst case is the **theft of the safe**, which takes the printed kit, the USB stick with the GPG key, and `yubikey-backup` with its PIN (in the kit) together, so the thief holds a password and a second factor for almost every account.

The response follows the incident response life cycle of NIST SP 800-61 Rev. 3, which maps it onto the CSF 2.0 Functions: **Detect** (the exposure is found and its scope estimated), **Respond** (the incident is managed, analyzed, reported and mitigated: contained, then eradicated), **Recover** (restoration, verified, then the end of recovery declared), and **Improvement** (lessons learned). Containment comes first and in order of **blast radius**: the accounts that can reset others (Bitwarden, then the two Google Accounts, whose mailboxes receive every other account's resets) before the rest. NIST SP 800-63B-4, section 4.5, adds the rule for the stolen key: a compromised authenticator is invalidated promptly, since "the consequences of not invalidating a compromised authenticator are usually more significant than the denial-of-service potential of invalidating one in error."

The rule for when credentials change is [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md): an exposed kit changes every password in it, and the kit passphrase.

## Symptoms

- The safe is missing, opened or damaged, or the place it is kept was broken into.
- The printed kit, the USB stick or `yubikey-backup` is missing from the safe, or was seen, photographed or handled by someone else.
- A decrypted copy of the kit file, or of a vault export, may have been left on a disk, in a download folder or on another computer, or the kit passphrase may have been seen or typed on an untrusted computer.
- An account in the kit sends an unexpected alert: a new sign-in, a changed password, a removed or added security key, recovery codes viewed or regenerated, or Advanced Protection or two-step login changed.

## Impact

| Exposed | What it gives | Severity |
|---|---|---|
| The **safe** (printed kit, USB stick and `yubikey-backup`) | A password and a second factor (the key and its PIN) for every root account in the kit, and so the services that sign in through the Google Accounts or send links to them; Bitwarden's recovery code and API key (not its master password); the GPG key and its passphrase | SEV1 |
| The **printed kit** only, or a decrypted kit file | The same, except the second factor: accounts with security keys still need a YubiKey, but each one's recovery codes bypass it | SEV1 |
| The **kit passphrase** only, with the cloud copies intact | Nothing until a cloud copy is also obtained; then the same as the kit | SEV2 |
| The **USB stick** only | The GPG key's secret part, still encrypted with its passphrase (in the kit), and the vault exports, still encrypted with the kit passphrase | SEV2 |

The severities are those of the planned incident response runbook (`docs/runbooks/incident-response.md` in `russetleaf-gitops`). The steps below assume the worst case; for a lesser exposure, skip the steps for what was not exposed (for example, the YubiKey steps when only a decrypted file leaked).

## Checks

1. **Record the start:** the date and time the exposure was found, the last time the kit was known to be safe, and what is missing or exposed (NIST SP 800-61r3, RS.MA-02 and RS.AN-06: the facts and every action are recorded as they happen). Keep the record on paper or in a file on the workstation, not in a service that may be compromised. Every step below adds its time and outcome to it.
2. **Decide which computer is trusted:** the workstation, if it was not taken and shows no sign of tampering. If it was taken too, use another computer with a fresh browser profile, and treat the workstation as retired ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md#a-second-or-replacement-workstation), step 3). Part 12's `gh` steps run as the account `rl-operator` with the root-owned `/usr/bin/gh` ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator)); another computer has them only once the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md)'s Part 5 has installed them there.
3. **Have `yubikey-primary` at hand,** with its PIN. Every account is secured with it, and it becomes each account's only security key until a replacement arrives.
4. **Order a replacement YubiKey** (a Security Key NFC, or a YubiKey 5 series key, which can also hold the GPG key later: [improvement I1-1](../phase-1-russetleaf-dev/improvements.md)) at once, so the accounts have a second key again as soon as possible.
5. **Report a theft to the police,** for the insurance claim and the record (NIST SP 800-61r3, RS.CO-02, R5). Do not wait for the report before starting the fixes.

## Likely causes

- A burglary or a theft of the safe.
- The printed kit handled outside the safe (during a refresh) and left where others could see it.
- A decrypted kit file or vault export left behind after a drill, outside `/dev/shm`.
- The kit passphrase typed where it could be recorded.

## Fixes

Work through the parts in order: each secures the account that the later ones depend on. In each part, the **Bitwarden item** to update is named first; update it as each value changes, so the vault stays current. Bitwarden is the project's own account, opened on the trusted computer.

### Part 1: Bitwarden

Bitwarden holds the working copy of everything else. The thief holds its recovery code, its API key and a registered key, but not its master password, which is only memorized; changing the master password anyway rules out a password seen some other way, and locks out new sign-ins; the recovery code cannot be replaced directly, since Bitwarden generates a new one only when the old one is used, so it is used on purpose.

1. **Sign in** to the web app (`https://vault.bitwarden.com`) with the master password and `yubikey-primary`.
2. **Check the devices:** **Settings → Security → Devices** lists each device with **Recently active** and **First login**. Note any device that is not the operator's in the record: it means the vault was opened by someone else.
3. **Change the master password:** **Settings → Security → Master password**, then **Current master password**, a new [passphrase](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden's generator (six words, separated by `-`, capitalized, with a number; memorized, never saved in the vault) in **New master password** and its confirmation, and **Change master password**. Bitwarden signs the web app out at once; other signed-in apps may stay active for up to an hour. Leave the box that also rotates the account's encryption key cleared, unless step 2 found a device that is not the operator's, which means the vault's encryption key may have been obtained: then first log out of every other Bitwarden app (the desktop app and the phone app), since Bitwarden warns that changes made in a session with the old key corrupt the vault beyond recovery, and tick that box. The kit's vault exports are plain JSON encrypted with GPG, so a new key does not affect them ([References](#references)).
4. **Replace the recovery code by using it:** at `https://vault.bitwarden.com/#/recover-2fa/`, enter the account email, the **new** master password and the current recovery code (shown under **Settings → Security → Two-step login → View recovery code**), and select **Submit**. Bitwarden turns off every two-step login method, which removes both keys, signs in, and generates a new recovery code. The thief's copy of the old code is then useless, and so is `yubikey-backup`.
5. **Register `yubikey-primary` again at once:** **Settings → Security → Two-step login**, the **Passkey** option, **Manage** (it asks for the master password), the **Name** `yubikey-primary`, **Read Key** (touch the key, with its PIN), **Save** and **Close**. Then log out and log in once with it.
6. **Note the new recovery code** in the incident record's sealed part, or leave it in Bitwarden to copy into the new kit (Part 15); it is never saved in the vault.
7. **Rotate the Bitwarden API key:** **Settings → Security → Keys → Rotate API Key**. Bitwarden: "Rotating your key will invalidate your previous key and all active sessions using that key"; only the `client_secret` changes. Then **View API key** (it asks for the master password, typed from memory) shows the `client_id` and the new `client_secret`. Sign the CLI in again in the project's data folder, with the next block, on its own and not logged: it ends with `bw login --apikey`, which prompts, and its `export` and `unset` must last in the terminal (the stale session of the old key is dropped). The prompts are `client_id:`, then `client_secret:` (the CLI's own text, [`apps/cli/src/auth/commands/login.command.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/auth/commands/login.command.ts)); each answer is pasted from the **View API key** page:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    unset BW_SESSION
    bw logout
    bw login --apikey
    ```

    **Expected:** `You have logged out.`, the two prompts, then `You are logged in!` and the CLI's lines about unlocking (the vault stays locked until Part 12 unlocks it). Then, read-only, that the folder holds the project's account:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)"'
    ```

    It **works** when it prints `project vault: yes` (the folder is signed in to the project's account; the address itself is never printed). The key is never saved in the vault: copy it into the new kit (Part 15) from the same page (decision log, 2026-12-27). **Check that the old key is refused,** before the old kit's cloud copies are replaced in Part 15, with the old key read from the old kit's cloud copy, the only copy left after a theft of the safe: run the [credential leak runbook](credential-leak.md#bitwarden-api-key)'s fix, steps 1 and 4, which download it, decrypt it in memory and try its key in a throwaway data folder; `bw login --apikey` there is refused with `client_id or client_secret is incorrect. Try again.`, and `bw status` there prints `unauthenticated`. Part 15 checks the new kit's copy of the key (the break-glass kit setup guide's Part 2, step 2). Bitwarden's documentation names no dialog after **Rotate API Key**: if one appears, follow it and note its labels here.

    > [!IMPORTANT]
    > This step was rewritten on 2026-12-27 for the key's move out of the vault and has not yet been carried out in this form. It goes through the verifier, as `AGENTS.md` requires, before it is followed.
8. **Check the organization:** in the `RussetLeaf` organization, the members are still the project account (Owner) and the operator's personal account, and the `Shared accounts` collection holds its five items.

### Part 2: Google Workspace

The Workspace account receives every service's mail, AWS root's included, and is the project's Google sign-in. **Bitwarden item:** the Workspace account's item.

1. **Remove `yubikey-backup`:** in the Admin console, **Menu → Directory → Users**, select the operator's account, then **Security** at the top. Select the **Passkeys & security keys** section to show the table, scroll to the right, hover over the `yubikey-backup` row, select **Remove**, then **Remove** again, and **Done**.
2. **Change the password:** on the same page, **Password → Reset Password**, enter an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), and **Reset**, then **Done**. Update the item's password. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `Google Workspace russetleaf - operator login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
3. **Sign the account out everywhere:** on the same page, **Sign-in cookies → Reset**, then **Done**. The account is signed out of every device and browser; Gmail sessions can take up to an hour to end. Sign in again on the trusted computer with `yubikey-primary`.
4. **Replace the backup codes:** on the same page, **2-Step Verification → Get backup verification codes**, then **Generate new codes**; the old set stops working. Replace the codes in the item's notes. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item `Google Workspace russetleaf - operator login` now holds as many codes as the service showed, none of the old ones; the new codes are not used, since each works once.
5. **Review the sign-ins:** **Menu → Reporting → Audit and investigation → User log events**, with the time range set to begin at the last time the kit was known to be safe (the default is the last 7 days). Note every sign-in that is not the operator's, and any change to 2-step verification, recovery details or Advanced Protection. **Recovery information** on the account's **Security** page still shows the personal Google Account and the operator's phone.

### Part 3: The personal Google Account

It is the Workspace account's recovery email, the Cloudflare sign-in, and the Google Drive copy of the kit. **Bitwarden item:** the personal Google Account's item in `Shared accounts`.

1. **Remove `yubikey-backup`:** in the Google Account, **Security & sign-in**, then, in the "**How you sign in to Google**" panel, **Passkeys and security keys**; next to `yubikey-backup`, select **Edit**, then **Remove this key**. Advanced Protection keeps working with `yubikey-primary` alone; register the replacement as soon as it arrives (Part 14).
2. **Change the password:** **Security & sign-in**, then **Password** under "**How you sign in to Google**"; enter an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), and **Change Password**. Google signs the account out everywhere except the device used to confirm it. Update the item's password. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `Google personal - operator login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
3. **Review the devices:** **Security & sign-in**, then **Manage all devices** under "**Your devices**"; select any device that is not the operator's and **Sign out**. Note it in the record.
4. **Check the recovery details:** the recovery phone and recovery email on the **Security & sign-in** page are still the operator's.

### Part 4: AWS root

**Bitwarden item:** the AWS root item.

1. **Sign in as the root user** with the root email, the password and `yubikey-primary`.
2. **Remove `yubikey-backup`:** the account name at the top right, then **Security credentials** (and **Continue to Security credentials** if asked). In **Multi-factor authentication (MFA)**, select the `yubikey-backup` device, then **Remove**, and **Remove** again. AWS emails the root address to confirm.
3. **Change the password:** the account name, then **Security credentials**; on the **Account** page, next to **Account settings**, select **Edit** and sign in again; under **Password**, select **Edit**, fill in **Current password**, **New password** (an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`)) and **Confirm new password**, and select **Save changes**. Update the item's password. AWS's documentation does not say whether this ends other root sessions. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `AWS russetleaf-management - root login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
4. **Check the access keys:** the **Access keys** section of the same page is still empty.
5. **Review root activity:** in **CloudTrail → Event history**, remove the default **Read-only: false** filter, choose **Event name** under **Lookup attributes** with the value `ConsoleLogin`, and set the time range to begin at the last time the kit was known to be safe. Event history keeps 90 days. Note every root sign-in that is not the operator's; if there is one, follow the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#scenarios) ("Management account compromised or lost") as well.
6. **After step 2.0:** also remove `yubikey-backup` from the operator's IAM Identity Center user, and follow the [lost-access runbook](lost-access.md) for the Identity Center break-glass login.

### Part 5: Microsoft

It holds the OneDrive copy of the kit. **Bitwarden item:** the Microsoft item in `Shared accounts`.

1. **Remove `yubikey-backup`:** on the security settings page (`https://account.live.com/proofs/manage/additional`), under "**Ways to prove who you are**", find `yubikey-backup` and select **Remove**, then confirm. Microsoft's documentation shows **Remove** only for phone, authenticator app and email methods, and the label for a security key is not yet known; record it at the first drill.
2. **Change the password:** on the same page, select **Change password** (the label from the screen), and enter an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`). Update the item's password. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `Microsoft personal - operator login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
3. **Replace the recovery code:** on the same page, in the **Recovery code** section, select **Generate a new code**; the previous code stops working. Replace it in the item. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item `Microsoft personal - operator login` now holds as many codes as the service showed, none of the old ones; the new codes are not used, since each works once.
4. **Sign out everywhere and review the activity:** on the same page, select **Sign out everywhere**; then, on the account's **Security** page, select "**View my sign-in activity**", which opens **Recent activity** (the labels from the screen). Note any sign-in that is not the operator's.

### Part 6: GitHub

**Bitwarden item:** the GitHub item in `Shared accounts`.

1. **Remove `yubikey-backup`:** the profile picture, **Settings**, then **Password and authentication** under **Access**; in the **Two-factor methods** box, select **Edit** next to **Security keys**, then the trash can icon next to `yubikey-backup` (the labels from the screen; GitHub's documentation covers adding a key but not removing one).
2. **Delete its SSH key:** **Settings → SSH and GPG keys**; under **SSH keys**, select **Delete** next to each `<hostname> yubikey-backup <year>`.
3. **Change the password:** **Settings → Password and authentication**; under **Change password**, enter the old password and a new one, an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), twice, and select **Update password**. Update the item's password. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `GitHub personal - operator login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
4. **Replace the recovery codes:** on the same page, next to **Recovery codes**, select **View**, then **Generate new recovery codes**; the old codes stop working. Replace them in the item's notes. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item `GitHub personal - operator login` now holds as many codes as the service showed, none of the old ones; the new codes are not used, since each works once.
5. **Revoke other sessions:** **Settings → Sessions**; for each web session that is not the current one, select **See more**, then **Revoke session**.
6. **Review the security log:** **Settings → Security log** (under **Archives**), which covers the last 90 days; filter with `operation:authentication`. Note anything the operator did not do, such as a new SSH key, token, OAuth app or change to two-factor authentication, and undo it.
7. **The Renovate app's private key** (`RENOVATE_APP_PRIVATE_KEY`) is replaced in Part 12.

### Part 7: GitLab

**Bitwarden item:** the GitLab item in `Shared accounts`.

1. **Remove `yubikey-backup`:** the avatar, **Edit profile**, then **Access → Password and authentication**; in the **WebAuthn devices** section, select the trash can icon next to `yubikey-backup` (from the screen; GitLab's documentation does not name it). Do **not** select **Disable 2FA**, which removes every factor.
2. **Delete its SSH key:** **Edit profile → Access → SSH keys**; next to each `<hostname> yubikey-backup <year>`, select **Remove**, then **Delete**. (**Revoke** applies to signing keys and would mark commits as unverified.)
3. **Change the password:** **Edit profile → Access → Password and authentication → Change password**; fill in **Current password**, **New password** (an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`)) and **Password confirmation**, and select **Save password**. Update the item's password. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `GitLab personal - operator login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
4. **Replace the recovery codes:** on the same page, in **Recovery codes**, select **Regenerate recovery codes**, enter the password, and select **Regenerate recovery codes** again; the old codes stop working. Replace them in the item's notes. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item `GitLab personal - operator login` now holds as many codes as the service showed, none of the old ones; the new codes are not used, since each works once.
5. **Revoke other sessions:** **Edit profile → Access → Active sessions**; select **Revoke** next to every session except the current one.
6. **The GitLab personal access tokens** (`GITLAB_PAT`, one per repo) are replaced in Part 12.

### Part 8: Cloudflare

Cloudflare's Google sign-in is protected again by Part 3; this part covers its password sign-in and its own second factor. **Bitwarden item:** the Cloudflare item.

1. **Remove `yubikey-backup`:** **My Profile → Authentication**; in the **Security Key Authentication** card, select **Edit**, then **Delete** next to `yubikey-backup`, enter the password, and select **Remove**.
2. **Change the password:** **My Profile → Authentication**; on **Password**, select **Change Password**, enter an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), and **Save**. Update the item's password. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `Cloudflare russetleaf - operator login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
3. **Replace the backup codes:** **My Profile → Authentication**; for **Two-Factor Authentication**, select **Manage**, then, for **Backup codes**, **Regenerate**; the old codes stop working. Replace them in the item's notes. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item `Cloudflare russetleaf - operator login` now holds as many codes as the service showed, none of the old ones; the new codes are not used, since each works once.
4. **Revoke other sessions:** **My Profile → Sessions**; select **Revoke** on each session that is not the current one, entering the password when asked.
5. **Roll any API tokens:** **My Profile → API Tokens**; for each token, the three-dot menu, **Roll**, then **Confirm**, and update wherever it is stored.
6. **Review the audit log:** **Manage Account → Audit Logs** (`https://dash.cloudflare.com/?to=/:account/audit-log`), searching by the user email over the time since the kit was last known safe (the dashboard shows the last 90 days). Undo any change the operator did not make, checking in particular DNS records, Registrar settings for russetleaf.dev (transfer lock, DNSSEC) and members.

### Part 9: Slack

Slack's second factor is an authenticator code, whose backup codes are in the kit. **Bitwarden item:** the Slack item.

1. **Change the password:** at `https://my.slack.com/account`, next to **Password**, select **Expand**, then "**Reset your password by email**", and follow the link sent to the Workspace address (secured in Part 2), with an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`). Slack's documentation describes only this reset, not a change with the current password. Update the item's password. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `Slack russetleaf - operator login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
2. **Sign out other sessions:** on the same page, select **Sign out all other sessions**.
3. **Replace the authenticator key and check the backup codes:** at `https://my.slack.com/account/settings`, next to **Two-factor Authentication**, select **Expand**, then **Use a different authenticator app** (the label from the screen), and add the new key to Google Authenticator, deleting the old entry; the key in the kit then no longer works. Then open the backup codes from the link on the same section and compare them with those in the item's notes: if they are unchanged, the thief's copy still works, so ask Slack support to reset them (Slack's documentation does not describe replacing them). Update the item's notes. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item `Slack russetleaf - operator login` holds as many backup codes as Slack shows, matching the page; they are not used, since each works once.
4. **Review the access logs:** at `https://my.slack.com/account`, select **Access Logs** at the top right. Note any session that is not the operator's.
5. **The bot token** is replaced in Part 12.

### Part 10: Better Stack

Better Stack signs in with a link emailed to the Workspace address, secured in Part 2, so the kit's exposure affects only its authenticator key and recovery codes. **Bitwarden item:** the Better Stack item.

1. **Sign in** with a new sign-in link and the current authenticator code.
2. **Replace the authenticator key and recovery codes:** **Settings → Security** (`https://betterstack.com/settings/security`). Select **Disable two-factor authentication** (the label from the screen; Better Stack's documentation describes only enabling it), then **Enable two-factor authentication** again, which issues a new key and new recovery codes. Add the new key to Google Authenticator, deleting the old entry, and replace the recovery codes in the item's notes. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item `Better Stack russetleaf - operator login` now holds as many recovery codes as Better Stack showed, none of the old ones; they are not used, since each works once.
3. **Test:** log out, and log in with a new link and the new code.

### Part 11: healthchecks.io

**Bitwarden item:** the healthchecks.io item.

1. **Remove `yubikey-backup`:** **Settings**, the **Account** tab; in **Two-factor Authentication**, under **Security keys**, select **Remove** next to `yubikey-backup`, then **Remove Security Key**.
2. **Change the password:** in **Email and Password**, select **Change Password**, enter an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), and select **Set Password**. Update the item's password. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account, search for `Healthchecks.io russetleaf - operator login`; exactly one item is found, with the new password (its **Password history** lists the old one). The new password **works** when a sign-out and a sign-in with it, copied from the item, succeed; the old one, copied from **Password history**, is **refused** at a second sign-in.
3. healthchecks.io has no page to review or end other sessions. Check that the account's projects, and each project's checks and integrations are as expected.

### GitHub CLI jobs in `rl-operator`

> [!IMPORTANT]
> **Rewritten on 2026-12-31 and not yet run:** the operator's own account keeps no GitHub CLI sign-in ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11, answered D on 2026-12-30), so every `gh` command in Part 12 runs as the workstation account `rl-operator`, signed in for the job and signed out at its end. Before this runbook is used, the verifier checks `gh auth login --web` inside a `sudo -iu rl-operator` terminal (the one-time code, the browser that terminal cannot open, and where the token is kept), as [Part 7 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#a-rare-gh-job-in-rl-operator) sets it out. How a secret for `gh secret set` reaches `rl-operator` is agent merge gate decision 25, pending the operator ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), written there as "Decision 25 of 27: how a by-hand `gh` job in `rl-operator` receives a value that must not be shown"); Part 12 marks each such step **PENDING**.

`rl-operator` cannot read the operator's home folder, so `bw`, `curl` and `openssl` stay in the operator's own terminal, and no secret is typed or pasted into the second terminal. That terminal is opened, signed in and signed out with these steps; nothing is stored between jobs. No block in that terminal is logged: a log written there lands in `/home/rl-operator` (mode `0750`), which the agent's account cannot read, so each block there runs without the logging wrapper, and the operator reports its result, or the **Expected** line seen, in the reply. PENDING: whether and how these blocks are logged is agent merge gate decision 27, pending the operator ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), written there as "Decision 27 of 27: how blocks run in the `rl-operator` terminal are logged and checked"); until it is answered, this is the interim. Part 14, step 1 changes the workstation login password that `sudo` asks for here: after it, use the new one.

1. **Open a terminal as `rl-operator`,** in a new terminal window, in a block of its own and not logged, since `sudo` asks first for a touch of a YubiKey (`Please touch the device.`) and then for the workstation login password (`[sudo] password for <user>:`), from the Bitwarden item `rl-onprem-ws01 - login`, in that order as checked on the machine on 2026-12-31 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), agent merge gate spec, from `/etc/pam.d/sudo-i`):

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** `Please touch the device.` (touch the YubiKey), then `[sudo] password for <user>:`, then the prompt changes to `rl-operator@` and the workstation's host name.

2. **Check the terminal** (read-only; not logged):

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login`. If `gh` reports a sign-in, an earlier job was not signed out: carry out steps 5 and 6 first.

3. **Sign `gh` in as the operator.** `gh` always requests `repo`, `read:org` and `gist`, its fixed minimum; the job itself needs `repo`, which GitHub's REST pages for the endpoints Part 12 calls each require: [Create a workflow dispatch event](https://docs.github.com/en/rest/actions/workflows) (`gh workflow run`) and [secrets](https://docs.github.com/en/rest/actions/secrets) (`gh secret set`), each "...need the repo scope to use this endpoint.":

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
    ```

    The block is its own and not logged: `gh` waits for Enter, and under the logging wrapper's `tee` it does not wait. `gh` prints `! First copy your one-time code: XXXX-XXXX` (eight characters with a hyphen in the middle, which expire after 15 minutes: "The default is 900 seconds or 15 minutes", GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps)) and `Press Enter to open github.com/login/device in your browser...` (the address may show in full, as `https://github.com/login/device`); press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, signed in on `https://github.com` as the operator's personal GitHub account (secured in Part 6), open `https://github.com/login/device`, enter the code, and authorize **GitHub CLI**: GitHub's device flow names no buttons, so the button is **Not documented**; it is the one on the page that names **GitHub CLI** and grants it access, not the one that cancels (check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch `yubikey-primary` (no PIN). **Expected:** the terminal prints `✓ Authentication complete.`, `- gh config set -h github.com git_protocol ssh`, `✓ Configured git protocol`, `! Authentication credentials saved in plain text` (the sign that `gh` used its file store, `~/.config/gh/hosts.yml`, rather than a keyring) and `✓ Logged in as` the operator's login (Not verified: these lines come from `gh`'s source code, not its manual). If the code expires before it is entered, press Ctrl+C and run the block again. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

4. **Check the sign-in** (not logged); the file's contents are never shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    stat -c '%U %a %n' ~/.config/gh/hosts.yml
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)`, with the scopes asked for; `rl-operator 600 /home/rl-operator/.config/gh/hosts.yml`; then `login:` and the operator's own login, and `id:` and the operator's numeric account ID, the same as the `operator_github_id` of `envs/github/actions.tf` that [Part 4, **Apply the variable**, step 1 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#apply-the-variable) reads. If another login or ID is shown, `gh` is signed in as the wrong account: sign out (step 5) and stop. Not verified: the `Token scopes` line comes from `gh`'s source code, not its manual, and may differ for an expiring credential (see step 6). PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

5. **Sign out** once the job is done (not logged); this revokes the token on GitHub. The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` (each host's accounts, with their `login` and `active` fields), not from a call to the API:

    ```bash
    gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login, possibly after a line `✓ Revoked GitHub CLI OAuth token for <login> (github.com)`. `gh` revokes only a token that starts `gho_`: for any other token it removes the local copy, warns with one of the lines "GitHub App token was not revoked.", "Personal access token was not revoked." or "Authentication token was not revoked.", and still exits 0 ([`gh auth logout` source](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/auth/logout/logout.go)). Any line that ends "was not revoked." means the token is still live on GitHub: stop, and before going on, deal with it by the line shown, in the browser signed in on `https://github.com` as the operator's personal GitHub account:

    - **"Personal access token was not revoked."** (`gh` then prints `  Revoke it at https://github.com/settings/tokens`): delete the token, as GitHub's [page on managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) sets out ("click your profile picture, then click **Settings**", "In the left sidebar, click **Developer settings**", "under **Personal access tokens**, click either **Fine-grained tokens** or **Tokens (classic)**", "To the right of the personal access token you want to delete, click **Delete**."): click the profile picture, then **Settings**; in the left sidebar, **Developer settings**; under **Personal access tokens**, **Tokens (classic)** (`https://github.com/settings/tokens`) or **Fine-grained tokens** (`https://github.com/settings/personal-access-tokens`), looking in both when unsure which kind the token was; to the right of the token used for this job, click **Delete**. The confirmation dialog is **Not documented**: its final button is the one that names deleting the token, not the one that cancels (check on the screen). **Expected:** the token is listed on neither page.
    - **"GitHub App token was not revoked."** (`gh` then prints "Revoke it through the app that issued it."): a user token, which starts `ghu_`, ends when the app's authorization is revoked, as GitHub's [page on reviewing and revoking authorization of GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-revoking-authorization-of-github-apps) sets out ("click your profile picture, then click **Settings**", "In the "Integrations" section of the sidebar, click **Applications**", "Click the **Authorized GitHub Apps** tab", "click **Revoke**"): click the profile picture, then **Settings**; in the "Integrations" section of the sidebar, **Applications** (`https://github.com/settings/applications`); the **Authorized GitHub Apps** tab; next to the app the sign-in went through, click **Revoke**. A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking the app's access, not the one that cancels (check on the screen). **Expected:** the app is no longer listed on the tab. An installation token, which starts `ghs_`, is not revoked from that page: if no app the sign-in went through is listed there, change nothing, stop and reply `check` in the session.
    - **"Authentication token was not revoked."**: change nothing, stop and reply `check` in the session.

    If the command exits with an error instead, the token was not revoked and is still stored: check the network and run the block again. If it fails again, revoke the GitHub CLI's OAuth token in the browser: open `https://github.com/settings/applications` (**Settings → Applications → Authorized OAuth Apps**); if **GitHub CLI** is listed, select the horizontal kebab icon (the **…** menu) next to it, then **Revoke** (GitHub: "click [the horizontal kebab icon], then click **Revoke**", GitHub's [page on reviewing authorized OAuth apps](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps)). A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking access for **GitHub CLI**, not the one that cancels. **Expected:** **GitHub CLI** is not listed. The local copy is then still stored: stop and reply `check` in the session; never use `--no-revoke` (with it, `gh` warns "Authentication token was not revoked." and the token stays valid on GitHub), and do not type `exit` until this step succeeds. If the login comes back empty, `gh` runs as if no account were named (`--user ""`): with one account signed in, it logs that account out, with the output above; with no sign-in at all, it prints `not logged in to any hosts` (it prints `not logged in to github.com` only when other hosts are signed in), and there is nothing to revoke, so go on to step 6; with several accounts, it prompts for one: choose the operator's login with the arrow keys and Enter. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

6. **Check that nothing is stored** (not logged); no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` and `hosts.yml: no token`. If a token is left, run step 5 again. Not verified: `gh` now requests expiring credentials by default ("By default, `gh` requests expiring credentials and refreshes them automatically. Use `--no-expiring` to prefer a non-expiring token", [`gh auth login` manual](https://cli.github.com/manual/gh_auth_login)), so the credential stored may be an access token with a refresh token, which this check may not catch (the decision 23 brief reads in `gh`'s source that the file keeps the pair under `refreshable_oauth_token`, which the `oauth_token` match also finds, but that a keyring keeps it under `gh:_refreshable:github.com`, which no step here looks at), and the `Token scopes` line (step 4) and the sign-out output (step 5) may differ from those shown; whether to pass `--no-expiring` is left to agent merge gate decision 23 (token storage), pending the operator. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)). Then type `exit`. **Expected:** the prompt returns to the operator's own account.

### Part 12: Machine credentials

1. **The GitLab personal access tokens** (`GITLAB_PAT`, one per repo, each in the item `GitLab russetleaf/<repo> - personal access token`): for each repo, in GitLab, **Edit profile → Access → Personal access tokens**; next to the token, the vertical ellipsis, **Rotate**, then **Rotate** in the dialog. The old token stops working at once. (GitLab documents rotation for personal access tokens on its legacy token page; if a fine-grained token offers no **Rotate**, revoke it and create a new one as in the [GitLab group setup guide](../phase-1-russetleaf-dev/setup/gitlab-group.md#part-4-create-the-token-for-each-repo), Part 4.) Update the item, then the secret in the repo's `gitlab-sync` environment, without showing the token, setting `repo` to the repo's name. First check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then, for each repo, set the secret. **PENDING: how the value reaches `rl-operator` is agent merge gate decision 25 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), its "Decision 25 of 27"), pending the operator.** `gh secret set` runs signed in as `rl-operator` ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator)), which cannot reach the operator's Bitwarden, and the token is a secret, so it is never typed or pasted across. Until decision 25 is answered, this part of the step is not carried out; the command as written before decision 11 is kept below, commented out, as the placeholder, and is not run:

    ```text
    # PENDING: how the value reaches rl-operator is agent merge gate decision 25 (pull request #1132), pending the operator.
    # Placeholder, not run: the command as written before decision 11 D, in the operator's own account.
    # export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    # bw sync      # without it, the CLI returns the old token from its last sync
    # repo=russetleaf-docs     # then russetleaf-gitops, russetleaf-infra, russetleaf-wordpress
    # pat="$(bw get password "GitLab russetleaf/${repo} - personal access token")" && [ -n "${pat}" ] \
    #   && printf '%s' "${pat}" | gh secret set GITLAB_PAT --env gitlab-sync -R "russetleaf/${repo}" \
    #   && echo "GITLAB_PAT set" || echo "GITLAB_PAT not set: check the CLI's data folder and unlock"
    # unset pat
    ```

    Once the four secrets are set, run the workflow in each repo, in the `rl-operator` terminal, opened and signed in by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator) (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

    ```bash
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      gh workflow run gitlab-sync.yml --repo "russetleaf/${repo}" && echo "${repo}: gitlab-sync started"
    done
    ```

    **Expected:** for each of the four repos, `✓ Created workflow_dispatch event for gitlab-sync.yml at main`, the run's address and the hints `gh` prints on a terminal, then a `gitlab-sync started` line. On each repo's Actions page for the workflow, signed in on `https://github.com` as the operator's personal GitHub account, `https://github.com/russetleaf/russetleaf-docs/actions/workflows/gitlab-sync.yml`, `https://github.com/russetleaf/russetleaf-gitops/actions/workflows/gitlab-sync.yml`, `https://github.com/russetleaf/russetleaf-infra/actions/workflows/gitlab-sync.yml` and `https://github.com/russetleaf/russetleaf-wordpress/actions/workflows/gitlab-sync.yml`, the newest run succeeds, which shows the new token works. Then sign out, by steps 5 and 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator). Then **check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)), in the operator's own terminal, once for each repo: the item is found once, the new token works with GitLab's API, and the old one, from the item's password history, is refused:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync      # without it, the CLI returns the old token from its last sync
    repo=russetleaf-docs     # then russetleaf-gitops, russetleaf-infra, russetleaf-wordpress
    n="GitLab russetleaf/${repo} - personal access token"
    item="$(bw list items --search "${n}" | jq -c --arg n "${n}" '[.[] | select(.name == $n)]')"
    jq -r --arg n "${n}" 'length | "\(.) item(s) named \($n)"' <<<"${item}"
    for which in new old; do
      if [ "${which}" = new ]; then t="$(jq -r '.[0].login.password // ""' <<<"${item}")"; else t="$(jq -r '(.[0].passwordHistory // [])[0].password // ""' <<<"${item}")"; fi
      [ -n "${t}" ] && printf 'PRIVATE-TOKEN: %s\n' "${t}" \
        | curl -s -o /dev/null -w "${which} token: HTTP %{http_code}\n" https://gitlab.com/api/v4/personal_access_tokens/self --header @- \
        || echo "${which} token: not in the item"
    done
    unset n item which t
    ```

    Expected: `1 item(s) named GitLab russetleaf/<repo> - personal access token`, then `new token: HTTP 403` and `old token: HTTP 401`. The token's only permission is pushing code, so GitLab accepts it but refuses to describe it (`403`, `insufficient_granular_scope`), while a revoked token is not accepted at all (`401`); the workflow run above is what shows the new token pushes. `gh secret set` replaces a secret of the same name (GitHub's API creates or updates it); in the placeholder, the check before it keeps an empty token from being saved when `bw` prints nothing, which the step written for decision 25 keeps.
2. **The Renovate app's private key** (`RENOVATE_APP_PRIVATE_KEY`, in the item `GitHub russetleaf-renovate - app private key`), with the vault unlocked as in step 1. The item is kept and its note replaced in place, so its name and its `Client ID` field stay as they are (the [Renovate setup guide](../phase-1-russetleaf-dev/setup/renovate.md#part-2-the-private-key-in-bitwarden-once)'s Part 2 creates the item the first time).
    1. **Make a new key:** on GitHub, the profile picture, **Organizations**, **Settings** next to `russetleaf`, **Developer settings**, **Registered GitHub Apps**, **Edit** next to `russetleaf-renovate`, then **Credentials** in the left sidebar, **Key pairs**, **New key** (the screen's labels on 2026-12-24, in the [Renovate setup guide](../phase-1-russetleaf-dev/setup/renovate.md); GitHub's page, [managing private keys](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), calls the two **Your organizations** and **GitHub Apps**). The browser downloads a `.pem` file. Check it against the fingerprint GitHub shows next to the new key: <!-- style: allow -->

        ```bash
        pem="$(ls -t ~/Downloads/russetleaf-renovate.*.private-key.pem | head -n 1)"
        openssl rsa -in "${pem}" -pubout -outform DER | openssl sha256 -binary | openssl base64
        ```

        **Expected:** the same base64 text as the new key's fingerprint under **Key pairs** (GitHub shows it with a `SHA256:` in front).

    2. **Replace the item's note** with the new key. The block stops, changing nothing, when the vault is locked, the file is not a readable RSA private key, or the name does not find exactly one item; the key reaches `jq` from its file (`--rawfile`), never on a command line, and `bw edit` replaces the item as Bitwarden's own example does (`bw get item <id> | jq '…' | bw encode | bw edit item <id>`, [Bitwarden CLI](https://bitwarden.com/help/cli/)). Bitwarden keeps no history of a note, so before replacing it the block copies the old key to `/dev/shm/rl-renovate-old-key.pem` (in memory, readable only by the operator), which step 5 uses to show the old key is refused and then shreds; a run of the block again keeps the first copy:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        for _ in 1; do
          [ "$(bw status | jq -r .status)" = unlocked ] || { echo "Bitwarden LOCKED: unlock it as in step 1, then run this block again"; break; }
          pem="$(ls -t ~/Downloads/russetleaf-renovate.*.private-key.pem 2>/dev/null | head -n 1)"
          [ -n "${pem}" ] && openssl rsa -in "${pem}" -check -noout 2>/dev/null | grep -qx 'RSA key ok' \
            || { echo "key file missing or not a readable RSA private key: nothing changed"; break; }
          bw sync
          n='GitHub russetleaf-renovate - app private key'
          id="$(bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | if length == 1 then .[0].id else empty end')"
          [ -n "${id}" ] || { echo "not exactly one item named ${n}: nothing changed"; break; }
          if [ ! -s /dev/shm/rl-renovate-old-key.pem ]; then
            (umask 077 && bw get notes "${id}" >/dev/shm/rl-renovate-old-key.pem) && echo "Old key copied to /dev/shm"
          fi
          bw get item "${id}" | jq --rawfile notes "${pem}" '.notes = $notes' | bw encode | bw edit item "${id}" >/dev/null \
            && echo "Note replaced" || echo "Note NOT replaced"
          bw sync
          [ "$(bw get notes "${id}")" = "$(cat "${pem}")" ] && echo "Note matches the key file" || echo "Note differs from the key file"
        done
        unset pem n id
        ```

        **Expected:** `Syncing complete.`, `Old key copied to /dev/shm` (not on a run of the block again), `Note replaced`, `Syncing complete.`, then `Note matches the key file`. Any other line: keep the file, and fix the cause before the next step.

    3. **Set the secret again** from the item, and run the workflow. **PENDING: how the value reaches `rl-operator` is agent merge gate decision 25 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), its "Decision 25 of 27"), pending the operator.** `gh secret set` runs signed in as `rl-operator` ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator)), which cannot reach the operator's Bitwarden, and the key is a secret, so it is never typed or pasted across. Until decision 25 is answered, setting the secret is not carried out; the command as written before decision 11 is kept below, commented out, as the placeholder, and is not run:

        ```text
        # PENDING: how the value reaches rl-operator is agent merge gate decision 25 (pull request #1132), pending the operator.
        # Placeholder, not run: the command as written before decision 11 D, in the operator's own account.
        # export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        # key="$(bw get notes 'GitHub russetleaf-renovate - app private key')" && [ -n "${key}" ] \
        #   && printf '%s\n' "${key}" | gh secret set RENOVATE_APP_PRIVATE_KEY --env renovate -R russetleaf/russetleaf-docs \
        #   && echo "RENOVATE_APP_PRIVATE_KEY set" || echo "RENOVATE_APP_PRIVATE_KEY not set"
        # unset key
        ```

        Once the secret is set, run the workflow in the `rl-operator` terminal, opened and signed in by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator) (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

        ```bash
        gh workflow run renovate -R russetleaf/russetleaf-docs
        ```

        **Expected:** on the terminal, `✓ Created workflow_dispatch event for renovate.yml at main`, then the run's address (`https://github.com/russetleaf/russetleaf-docs/actions/runs/<id>`), then the hints `To see the created workflow run, try:` and `To see runs for this workflow, try:` (the format of [`pkg/cmd/workflow/run/run.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/workflow/run/run.go) when its output is a terminal). At that address, signed in on `https://github.com` as the operator's personal GitHub account, the run succeeds, which shows the new key **works**. Then sign out, by steps 5 and 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator).

    4. **Delete the old key and the file:** under **Key pairs**, to the right of the old key, select **Delete**, then confirm with **Delete** in the dialog (GitHub: "When prompted, confirm you want to delete the private key by clicking **Delete**", [managing private keys](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)). GitHub allows the deletion only once another key exists, and the old key works until it is deleted. Then delete the downloaded file:

        ```bash
        shred -u ~/Downloads/russetleaf-renovate.*.private-key.pem && echo "key file deleted"
        ```

        **Expected:** `key file deleted`; **Key pairs** lists one key, the new one.

    5. **Check that the old key is refused:** sign a token request with the copy from step 2 and send it to GitHub's [`GET /app`](https://docs.github.com/en/rest/apps/apps#get-the-authenticated-app), which takes the app's JSON Web Token (claims and `RS256` as in [generating a JSON Web Token](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app)). Only `HTTP 401` counts as refused; any other answer proves nothing. The token reaches `curl` on standard input, never on a command line, and the copy is shredded once the key is refused:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        for _ in 1; do
          old=/dev/shm/rl-renovate-old-key.pem
          [ -s "${old}" ] || { echo "old key: not checked: no copy in /dev/shm"; break; }
          [ "$(bw status | jq -r .status)" = unlocked ] || { echo "Bitwarden LOCKED: unlock it as in step 1, then run this block again"; break; }
          cid="$(bw get item 'GitHub russetleaf-renovate - app private key' | jq -r '.fields[]? | select(.name == "Client ID") | .value')"
          [ -n "${cid}" ] || { echo "old key: not checked: no Client ID in the item"; break; }
          b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
          now="$(date +%s)"
          hdr="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url)"
          pay="$(printf '{"iat":%s,"exp":%s,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
          sig="$(printf '%s.%s' "${hdr}" "${pay}" | openssl dgst -sha256 -sign "${old}" 2>/dev/null | b64url)"
          [ -n "${sig}" ] || { echo "old key: not checked: key unreadable"; break; }
          code="$(printf 'Authorization: Bearer %s.%s.%s\n' "${hdr}" "${pay}" "${sig}" \
            | curl -s -o /dev/null -w '%{http_code}' -H @- -H 'Accept: application/vnd.github+json' https://api.github.com/app)"
          if [ "${code}" = 401 ]; then
            echo "old key refused: HTTP 401"
            shred -u "${old}" && echo "old key copy deleted"
          elif [ "${code}" = 200 ]; then
            echo "OLD KEY STILL WORKS: delete it under Key pairs (step 4), then run this block again"
          else
            echo "old key: not checked: HTTP ${code}; run this block again"
          fi
        done
        unset old cid now hdr pay sig code
        unset -f b64url
        ```

        **Expected:** `old key refused: HTTP 401`, then `old key copy deleted`. GitHub's pages do not name the status for a token signed with a deleted key, so only `401` is taken as refused: `OLD KEY STILL WORKS` means the old key is still listed under **Key pairs**, and `not checked` (a network error prints `HTTP 000`) means nothing was shown, so the block is run again; in both cases the copy stays in `/dev/shm` until a `401`.
3. **The Slack bot token** (item `Slack russetleaf - bot token`): revoke it, which also deactivates the bot and removes it from its channels, then install the app again for a new one:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    t="$(bw get password 'Slack russetleaf - bot token')"
    [ -n "${t}" ] && printf 'Authorization: Bearer %s\n' "${t}" | curl -sS -H @- https://slack.com/api/auth.revoke || echo "token: NONE (unlock the project's vault, then run this block again)"
    unset t
    ```

    The response is `{"ok":true,"revoked":true}` (compact JSON, as Slack returns it). The header reaches `curl` on standard input (`-H @-`), so the token is never on a command line. In the app's settings (`https://api.slack.com/apps`, `russetleaf-bot`), open **Install App** and install it to the workspace again; the new **Bot token** is under **OAuth Tokens** on **OAuth & Permissions**. Update the item, add the bot to every channel again ([Slack setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-2-the-bot-russetleaf-bot), Part 2, step 3), and post a test message as in that guide's checks. Then **check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item is found once, the new token works with Slack's `auth.test`, and the old one, from the item's password history, is refused:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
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
4. **Credentials added in later steps** are replaced with the [credential leak runbook](credential-leak.md): its inventory lists every long-lived credential, and its fixes revoke and replace each one.
5. **Lock the Bitwarden CLI** once this part is done, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    **Expected:** `Your vault is locked.`

### Part 13: The GPG key

The thief holds the secret key (on the USB stick and the `paperkey` page) and its passphrase (in the kit), so the key is replaced. It was never published to a keyserver, so there is nothing to revoke publicly: what matters is that nothing new is encrypted to it.

1. **Create a new key** with the [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md#part-1-create-the-gpg-key), Part 1, in a new item; rename the old item by adding `(compromised <date>)` to its name.
2. **After step 2.5,** give the new public key to the cluster's backup job, and make a fresh copy to Cloudflare R2. The R2 copies encrypted to the old key can be read by anyone with both the old key and access to the bucket: replace the R2 credentials, and delete the old copies once fresh ones exist, rather than waiting for them to expire (35 days).
3. **Delete the old item** once no copy encrypted to the old key remains.

### Part 14: The workstation and the YubiKeys

1. **The login password** (item `rl-onprem-ws01 - login`): change it with `passwd`, to a [login passphrase](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (five words, separated by `-`, capitalized, with a number), and update the item. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item is found once, with the new passphrase; it **works** when the screen, locked with Super+L, unlocks with it, and the old one, from the item's **Password history**, is **refused** at the next lock.
2. **The disk encryption passphrase** (item `rl-onprem-ws01 - disk encryption`): find the encrypted partition with `lsblk -o NAME,TYPE,FSTYPE` (the one with `crypto_LUKS`), and change the passphrase with `sudo cryptsetup luksChangeKey /dev/<partition>`, entering the old one, then a new [passphrase](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) generated in Bitwarden (six words, separated by `-`, capitalized, with a number). Update the item. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item is found once, with the new passphrase; it **works** when `sudo cryptsetup open --test-passphrase <partition>` accepts it, copied from the item, and the old one, from the item's **Password history**, is **refused** by the same command (`No key available with this passphrase.`).
3. **`sudo` and the SSH keys:** remove `yubikey-backup` from the workstation as for a lost key, the other way round: delete `~/.ssh/id_ed25519_sk_backup_*` and its `IdentityFile` line in `~/.ssh/config`, and rebuild `/etc/u2f_mappings` with `yubikey-primary` only ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 2, step 3). Its SSH keys were deleted from GitHub and GitLab in Parts 6 and 7.
4. **The Git signing key's passphrase** (item `rl-onprem-ws01 - RussetLeaf Git signing key`): the key file never left the workstation, but its passphrase was in the kit. Change it with `ssh-keygen -p -f ~/.ssh/id_ed25519_russetleaf_git_signing`, and update the item. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item is found once, with the new passphrase; it **works** when `ssh-keygen -y -f ~/.ssh/id_ed25519_russetleaf_git_signing` accepts it, copied from the item, and prints the `ssh-ed25519` public key, and the old one, from the item's **Password history**, is **refused** by the same command.
5. **The PIN of `yubikey-primary`** (item `YubiKeys - PINs`): change it with `ykman fido access change-pin` to a new [PIN](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) (8 digits, `0-9` only), which asks for the current and the new PIN, so neither appears in the shell history. Update the item. **Check the change** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): the item is found once, with the new PIN; it **works** when `ykman fido access verify-pin`, with only `yubikey-primary` plugged in, accepts it, copied from the item, and prints `PIN verified.` The old PIN is not tried: each wrong try counts toward the key's lockout after eight.
6. **The replacement key,** when it arrives: set its [PIN](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) (8 digits, `0-9` only) with `ykman fido access change-pin`, add it to the `YubiKeys - PINs` item, and register it as `yubikey-backup` everywhere the old one was removed, following each account's setup guide: Bitwarden, the two Google Accounts, Microsoft, GitHub, GitLab, Cloudflare and healthchecks.io ([account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md), [Google Workspace setup guide](../phase-1-russetleaf-dev/setup/google-workspace.md#part-3-the-accounts-sign-in)), AWS root ([AWS management account setup guide](../phase-1-russetleaf-dev/setup/aws-management-account.md#part-1-create-the-account-step-01), Part 1, step 7), and the workstation's SSH keys and `sudo` ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md)). Test each sign-in with each key on its own.

### Part 15: A new kit

1. **Generate a new kit passphrase** (a [passphrase](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases): six words, separated by `-`, capitalized, with a number; [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md#before-starting)), since the old one may have been exposed with the kit, and memorize it.
2. **Make the kit again** with the setup guide, Parts 2 to 4, with Bitwarden's new recovery code and new API key (Part 1), a new USB stick, and the new GPG key. Delete the old cloud copies of the kit and the vault exports from Google Drive and OneDrive.
3. **Keep the safe somewhere new,** or change its combination, and put in it the new printed kit, the new USB stick and the replacement `yubikey-backup`.

### Part 16: Close the incident

1. **Check that recovery is complete** (NIST SP 800-61r3, RC.RP-05): every account in the kit signs in with each YubiKey on its own, the vault's items match the new values, the [break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md#checks) checks pass, and the reviews in Parts 1 to 11 found no change still in place that the operator did not make.
2. **Write the after-action report** (RC.RP-06): the timeline from the record, what was exposed, what was changed and when, anything found in the logs, and the lessons learned (the Improvement Category, ID.IM), with each fix to this runbook or another document made in the same change.
3. **Update the runbook index:** record the date under **Rehearsed** in the [runbook index](../runbooks.md), and fix every step whose labels were recorded during the response.

## Escalation

- **An account cannot be secured,** because the thief changed its password or second factor first: use the provider's account recovery, as described in each guide's "If something goes wrong" section ([account sign-in](../phase-1-russetleaf-dev/setup/account-sign-in.md#if-something-goes-wrong), [Google Workspace](../phase-1-russetleaf-dev/setup/google-workspace.md#if-something-goes-wrong), [AWS management account](../phase-1-russetleaf-dev/setup/aws-management-account.md#if-something-goes-wrong)), and contact the provider's support.
- **An account shows activity the operator did not perform:** the incident is an account takeover as well as an exposure; follow the [credential leak runbook](credential-leak.md) for what that account could reach, and the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#scenarios) for AWS.
- **Personal data may have been reached** (once the site holds any): the planned `docs/runbooks/personal-data-breach.md`, which has a 72-hour notification deadline.

## Related

- [Break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md) and the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#break-glass-kit)
- [ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md) (credential rotation on events) and [ADR 1056](../phase-1-russetleaf-dev/adr/1056-aws-root-mfa-two-security-keys.md) (the two security keys)
- [Account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md) and [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md)
- [Runbook index](../runbooks.md)

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- NIST: ["Incident Response Recommendations and Considerations for Cybersecurity Risk Management: A CSF 2.0 Community Profile (SP `800-61r3`)"](https://doi.org/10.6028/NIST.SP.800-61r3), April 2025 (section 2.1, the life cycle model; Table 3, the Respond and Recover categories), checked 2026-11-18
- NIST: ["Digital Identity Guidelines: Authentication and Authenticator Management (SP `800-63B-4`)"](https://pages.nist.gov/800-63-4/sp800-63b.html) (section 4.5, invalidation), checked 2026-11-18
- Bitwarden: ["Your Master Password"](https://bitwarden.com/help/master-password/), checked 2026-11-18
- Bitwarden: ["Account Encryption Key"](https://bitwarden.com/help/account-encryption-key/), checked 2026-11-18
- Bitwarden: ["Recovery Code for Two-Step Login"](https://bitwarden.com/help/two-step-recovery-code/), checked 2026-11-18
- Bitwarden: ["Passkey Two-Step Login"](https://bitwarden.com/help/setup-two-step-login-fido/), checked 2026-11-18
- Bitwarden: ["CLI Authentication via API Key"](https://bitwarden.com/help/personal-api-key/), checked 2026-12-27
- Bitwarden: ["Manage Devices"](https://bitwarden.com/help/manage-devices/), checked 2026-11-18
- Google: ["Manage a user's security settings"](https://knowledge.workspace.google.com/admin/security/manage-a-users-security-settings) (security keys, password, sign-in cookies, backup codes), checked 2026-11-18
- Google: ["User log events"](https://knowledge.workspace.google.com/admin/reports/user-log-events), checked 2026-11-18
- Google: ["Lost security key (Advanced Protection)"](https://support.google.com/accounts/answer/7539956), checked 2026-11-18
- Google: ["Change or reset your password"](https://support.google.com/accounts/answer/41078), checked 2026-11-18
- Google: ["Find, secure, or sign out of devices"](https://support.google.com/accounts/answer/3067630), checked 2026-11-18
- AWS: ["Deactivate an MFA device"](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_mfa_disable.html), checked 2026-11-18
- AWS: ["Change the password for the root user"](https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-password.html), checked 2026-11-18
- AWS: ["Working with CloudTrail event history"](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events-console.html), checked 2026-11-18
- Microsoft: ["How to help keep your Microsoft account secure"](https://support.microsoft.com/en-us/account-billing/how-to-help-keep-your-microsoft-account-secure-628538c2-7006-33bb-5ef4-c917657362b9), checked 2026-11-18
- Microsoft: ["How to get a Microsoft account recovery code"](https://support.microsoft.com/en-us/accounts-billing/manage/how-to-get-a-microsoft-account-recovery-code), checked 2026-11-18
- GitHub: ["Updating your GitHub access credentials"](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/updating-your-github-access-credentials), checked 2026-11-18
- GitHub: ["Configuring two-factor authentication recovery methods"](https://docs.github.com/en/authentication/securing-your-account-with-two-factor-authentication-2fa/configuring-two-factor-authentication-recovery-methods), checked 2026-11-18
- GitHub: ["Viewing and managing your sessions"](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/viewing-and-managing-your-sessions), checked 2026-11-18
- GitHub: ["Reviewing your security log"](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/reviewing-your-security-log), checked 2026-11-18
- GitHub: ["Reviewing your SSH keys"](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/reviewing-your-ssh-keys), checked 2026-11-18
- GitHub: ["`gh secret set`"](https://cli.github.com/manual/gh_secret_set), checked 2026-11-18
- GitHub: ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) (the device flow, `https://github.com/login/device`); GitHub CLI: ["gh auth login"](https://cli.github.com/manual/gh_auth_login) (`--web`, the minimum scopes) and ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) (revocation by default, `--no-revoke`), as the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#references) cites them, checked 2026-12-30; GitHub: the device flow's `expires_in` ("The default is 900 seconds or 15 minutes.") in ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps); GitHub CLI: ["gh auth status"](https://cli.github.com/manual/gh_auth_status) (`--json hosts`, `--active`, `--hostname`) and its source, [`pkg/cmd/auth/status/status.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/auth/status/status.go) (the `hosts` object, keyed by host, each account with `login` and `active`), and [`pkg/cmd/workflow/run/run.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/workflow/run/run.go) (what `gh workflow run` prints on a terminal), checked 2026-12-31
- GitLab: ["Two-factor authentication"](https://docs.gitlab.com/user/profile/account/two_factor_authentication/) and ["Troubleshooting two-factor authentication (recovery codes)"](https://docs.gitlab.com/user/profile/account/two_factor_authentication_troubleshooting/), checked 2026-11-18
- GitLab: ["Passwords"](https://docs.gitlab.com/user/profile/user_passwords/), checked 2026-11-18
- GitLab: ["Active sessions"](https://docs.gitlab.com/user/profile/active_sessions/), checked 2026-11-18
- GitLab: ["Personal access tokens"](https://docs.gitlab.com/user/profile/personal_access_tokens/) and ["Fine-grained personal access tokens"](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/), checked 2026-11-18
- GitLab: ["Use SSH keys to communicate with GitLab"](https://docs.gitlab.com/user/ssh/), checked 2026-11-18
- Cloudflare: ["Two-factor authentication"](https://developers.cloudflare.com/fundamentals/user-profiles/2fa/), checked 2026-11-18
- Cloudflare: ["Change password or email"](https://developers.cloudflare.com/fundamentals/user-profiles/change-password-or-email/), checked 2026-11-18
- Cloudflare: ["Manage active sessions"](https://developers.cloudflare.com/fundamentals/account/account-security/manage-active-sessions/), checked 2026-11-18
- Cloudflare: ["Audit logs"](https://developers.cloudflare.com/fundamentals/account/account-security/audit-logs/) and ["Secure a compromised account"](https://developers.cloudflare.com/fundamentals/account/account-security/secure-a-compromised-account/), checked 2026-11-18
- Cloudflare: ["Roll a token"](https://developers.cloudflare.com/fundamentals/api/how-to/roll-token/), checked 2026-11-18
- Slack: ["Reset your password"](https://slack.com/help/articles/201909068-Reset-your-password), checked 2026-11-18
- Slack: ["Sign out of Slack"](https://slack.com/help/articles/214613347), checked 2026-11-18
- Slack: ["Set up two-factor authentication"](https://slack.com/help/articles/204509068-Set-up-two-factor-authentication), checked 2026-11-18
- Slack: ["View access logs for your account"](https://slack.com/help/articles/360002084827-View-access-logs-for-your-account), checked 2026-11-18
- Slack: ["auth.revoke"](https://docs.slack.dev/reference/methods/auth.revoke) and ["Quickstart: app settings"](https://docs.slack.dev/app-management/quickstart-app-settings), checked 2026-11-18
- Better Stack: ["Two-factor authentication"](https://betterstack.com/docs/uptime/two-factor-authentication/), checked 2026-11-18
- healthchecks.io: the account settings templates in its source code ([`profile.html`](https://github.com/healthchecks/healthchecks/blob/master/templates/accounts/profile.html), [`remove_credential.html`](https://github.com/healthchecks/healthchecks/blob/master/templates/accounts/remove_credential.html), [`set_password.html`](https://github.com/healthchecks/healthchecks/blob/master/templates/accounts/set_password.html)), checked 2026-11-18
- GnuPG: ["OpenPGP Key Management"](https://gnupg.org/documentation/manuals/gnupg/OpenPGP-Key-Management.html), checked 2026-11-18
- Yubico: ["FIDO Commands (YubiKey Manager CLI)"](https://docs.yubico.com/software/yubikey/tools/ykman/FIDO_Commands.html), checked 2026-11-18
- Ubuntu: ["cryptsetup-luksChangeKey"](https://manpages.ubuntu.com/manpages/noble/en/man8/cryptsetup-luksChangeKey.8.html) (Ubuntu 24.04), checked 2026-11-18
- OpenSSH: `man ssh-keygen` (`-p`, changing a key's passphrase; OpenSSH 9.6 on Ubuntu 24.04), checked 2026-11-18
