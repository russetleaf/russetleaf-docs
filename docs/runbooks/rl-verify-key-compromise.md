# Runbook: rl-verify credential compromised

> [!NOTE]
> The click paths in this runbook come from each provider's documentation, checked on the dates in [References](#references). Providers change their consoles without notice, and their own documentation can lag behind the console. Where a provider's documentation does not name a button, the step says so: record the label the screen shows at the first rehearsal, and fix the step. During an incident, follow what the screen shows.

## Summary

`rl-verify`, the project's provider-neutral second verifier ([`rl-verify` spec](../specs/phase-1/rl-verify.md)), reaches OpenAI through the Codex CLI, signed in to a ChatGPT Plus account used by `rl-verify` only. The sign-in's tokens are held by Codex in the GNOME keyring, and "For sign in with ChatGPT sessions, Codex refreshes tokens automatically during use before they expire" ([Authentication](https://learn.chatgpt.com/docs/auth)), so a leaked sign-in can keep working while it is used. This runbook revokes a sign-in that may have leaked, checks what it was used for, and signs in again. It is the revocation procedure that NIST SP 800-53 Rev. 5, IA-5 d asks for ("for lost or compromised or damaged authenticators, and for revoking authenticators", as the spec quotes it), and the same steps, from [Part 1](#part-1-sign-out-on-the-workstation) to [Part 4](#part-4-sign-in-again), are the yearly rotation of the sign-in (IA-5 f).

What a leaked sign-in gives: use of the account's plan allowance, and whatever the account's history holds. It gives no money beyond the flat $20 a month while the account holds no credits and automatic reload is off, since "You only pay for new credits when you confirm a purchase or use automatic reload." ([ChatGPT rate card](https://help.openai.com/en/articles/12642688)). `rl-verify` sends only the diffs of the four public repositories, so the content a thief could read becomes public on merge anyway (the spec's decision 4).

The account is set up by the [`rl-verify` setup guide](../phase-1-russetleaf-dev/setup/rl-verify.md); its sign-in is the Bitwarden item `OpenAI rl-verify - login`, and its email is the internal group `<verify-account-group>@russetleaf.dev`, whose real address is the item's **Username**.

## Symptoms

- **Settings → Usage** in ChatGPT shows use of the allowance that `rl-verify`'s ledger (`~/.local/state/russetleaf/verify-usage.jsonl`) does not show, or the plan pauses for a usage limit far earlier in a window than the ledger's run count explains.
- **Settings → Usage** shows a credit balance above 0, or automatic reload on, or **Settings → Billing** lists an invoice other than the monthly Plus plan.
- `~/.codex/auth.json` exists, or a copy of `~/.codex` or of the keyring was made somewhere else (a backup, another machine, a file an agent wrote).
- A program other than the installed `rl-verify` ran `codex`, or read the keyring entry Codex created.
- The group `<verify-account-group>@russetleaf.dev` receives mail from OpenAI about a sign-in, a password change, a passkey or a purchase that the operator did not make.

## Impact

| What may have leaked | What it gives | Severity |
|---|---|---|
| The Codex sign-in's tokens (from the keyring, or an `auth.json`) | Codex runs on the account's allowance, so `rl-verify`'s reviews pause early; the account's Codex history | SEV3 |
| The web sign-in (the password and a security key, or a signed-in browser session) | The above, and the account's settings: the training setting, passkeys, the plan and purchases of credits on the saved card | SEV2 |

The severities are those of the planned incident response runbook (`docs/runbooks/incident-response.md` in `russetleaf-gitops`). `rl-verify` gates nothing, so no merge waits while this runbook is followed; changes are reviewed meanwhile by the Claude `verifier` and `reviewer` agents and the operator.

## Checks

1. **Record the start:** the date and time the leak was found, the last time the sign-in was known to be safe, and what was found (the symptom above). Keep the record on paper or in a file on the workstation. Every part below adds its time and outcome to it.
2. **Stop new `rl-verify` runs** until [Part 4](#part-4-sign-in-again): tell the agents in the session not to run it. Part 1 signs Codex out, after which every run fails.
3. **Have both YubiKeys at hand,** `yubikey-primary` and `yubikey-backup`, with their FIDO2 PINs in the Bitwarden item `YubiKeys - PINs`, and the Bitwarden desktop app signed in to the project's account.

## Likely causes

- A backup or copy of the home folder that included the files of the keyring or a `~/.codex` folder.
- A program running as the operator's user, such as a coding agent, that read the keyring entry, since agents run as the same Unix user and the wrapper is defense in depth, not a boundary (the spec's "The provider's key").
- A sign-in that fell back to a file because the keyring was not set as Codex's credential store.
- The account's password and a security key used together by someone else.

## Fixes

Work through the parts in order.

### Part 1: Sign out on the workstation

Source: [Authentication](https://learn.chatgpt.com/docs/auth): "For stored authentication, run `codex logout` to clear the current credentials."; the CLI's source ([`login.rs`](https://raw.githubusercontent.com/openai/codex/main/codex-rs/cli/src/login.rs)) for the messages `Successfully logged out` and `Not logged in`. The page does not say whether `codex logout` also revokes the tokens at OpenAI; Part 2 covers the account's other sessions.

1. **Sign Codex out and check where its credentials were.** In a terminal:

    ```bash
    codex logout
    codex login status
    ls -la "${HOME}/.codex"
    test -e "${HOME}/.codex/auth.json" && echo "auth.json PRESENT" || echo "no auth.json"
    ```

    Expected: `Successfully logged out`, then `Not logged in`, the folder's listing, and `no auth.json`. If it prints `auth.json PRESENT`, record it (the sign-in was kept in a file, which is the likely cause), then delete it:

    ```bash
    rm -f "${HOME}/.codex/auth.json"
    test -e "${HOME}/.codex/auth.json" && echo "auth.json PRESENT" || echo "no auth.json"
    ```

    Expected: `no auth.json`.

2. **Check Codex's configuration:**

    ```bash
    cat "${HOME}/.codex/config.toml"
    ```

    Expected: the two lines `cli_auth_credentials_store = "keyring"` and `forced_login_method = "chatgpt"`. If either is missing or different, record it, and write the file again before Part 4:

    ```bash
    printf 'cli_auth_credentials_store = "keyring"\nforced_login_method = "chatgpt"\n' > "${HOME}/.codex/config.toml"
    cat "${HOME}/.codex/config.toml"
    ```

    Expected: the two lines above.

### Part 2: Sign out every session and change the password

Sources: ["How do I log out of all of my devices?"](https://help.openai.com/en/articles/9243857): "Open your profile menu and select Settings.", "Select Security and login, then Active sessions.", "Select Log out all, then select Log out of all devices to confirm.", and "It can take up to 30 minutes to log out on your other devices."; ["Managing active sessions in ChatGPT"](https://help.openai.com/en/articles/20001257), which gives the same steps under **Log out of all sessions**, says logging out "may take up to 30 minutes", and says that **Active sessions** does not show or manage Codex CLI sessions; ["Resetting or changing your ChatGPT password"](https://help.openai.com/en/articles/4936828): "Go to Settings > Security and login." and "To update an existing password, select Change or the masked password. Follow the prompts." Neither page says whether logging out of all devices or changing the password ends a Codex CLI sign-in on another machine; Part 3 checks the account's use afterwards for that reason.

1. **Sign in on the web.** Open <https://chatgpt.com/> in Firefox, select **Log in**, and enter the **Username** from the Bitwarden item `OpenAI rl-verify - login`; the sign-in page asks for the password (from the same item), then the security key's PIN (from `YubiKeys - PINs`) and a touch of `yubikey-primary`.

    Expected: ChatGPT opens signed in, and it asked for the security key. If the password is refused or the key is not asked for, the web sign-in itself was changed: the severity is SEV2; go to [Escalation](#escalation).

2. **Log out of every session.** Open the profile menu, **Settings**, **Security and login** (**Security** on some screens), then **Active sessions**. Record each session listed (device, app, approximate location, sign-in time) in the incident record. Then, under **Log out of all sessions**, select **Log out all**, then confirm with **Log out of all devices**.

    Expected: every session, this browser's included, is signed out; it may take up to 30 minutes.

3. **Generate a new password in the Bitwarden item.** In the Bitwarden desktop app, search for `OpenAI rl-verify - login`, open the item whose name matches it exactly (one item only), select **Edit**, and in its **Password** field generate an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) with these settings: **Password**, **Length** 24; **A-Z**, **a-z**, **0-9** and **!@#$%^&\*** on; **Minimum numbers** 1, **Minimum special** 1 (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`). Keep the old password in the item's **Notes** until step 5 is done, and select **Save**. **Not documented:** Bitwarden's help pages do not name the edit button or the fields; use what the app shows.

    Expected: the item shows the new password, and the old one in **Notes**.

4. **Change the password.** Sign in again at <https://chatgpt.com/> with the item's **Username**, the **old** password from the item's **Notes**, the security key's PIN and a touch. Go to **Settings → Security and login**, find **Password**, and select **Change** or the masked password; enter the old password from **Notes** where the prompt asks for the current one, and the new password from the item's **Password** field where it asks for the new one (and again, if the prompt asks to confirm it). **Not documented:** OpenAI's page says only "Follow the prompts", so the prompt's fields and its final button are not named. The final button is expected at the bottom right of the dialog, with a label such as **Save** or **Change password**, and it is expected to become selectable only once the current password and the new password (and its confirmation, if asked) are filled in. Record the fields and the button's label in the incident record, so the step can be fixed, and select it.

    Expected: the dialog closes and the screen confirms the change.

5. **Check the new password, and that the old one is refused.** Sign out (profile menu, **Log out**). Select **Log in**, enter the **Username**, and enter the **old** password from **Notes**.

    Expected: the old password is refused. Then sign in with the new password from the item's **Password**, the security key's PIN and a touch: ChatGPT opens signed in. Remove the old password from the item's **Notes**, and select **Save**.

### Part 3: Check the account's settings and use

Sources: ["ChatGPT rate card for Plus, Pro, and Business"](https://help.openai.com/en/articles/12642688): "Open Settings > Usage to check your remaining allowance, reset times, and credit balance."; ["Data controls in ChatGPT"](https://help.openai.com/en/articles/7730893-data-controls-faq): **Settings → Data controls → Improve the model for everyone**; ["What is ChatGPT Plus?"](https://help.openai.com/en/articles/6950777): invoices under **Settings → Billing**.

1. **Passkeys and MFA:** at <https://chatgpt.com/#settings/Security>, under **Passkeys**, exactly two passkeys are listed (`yubikey-primary` and `yubikey-backup`, if the screen shows names), and under **Multi-factor authentication (MFA)** passkey MFA is on, with no other method added. Remove any passkey or method the operator did not add, and record it. **Not documented:** OpenAI's MFA page says only to "follow the setup or removal instructions" ([Managing multi-factor authentication (MFA)](https://help.openai.com/en/articles/7967234)), so the removal control is not named; use the one the screen shows beside the entry, and record its label.

    Expected: two passkeys, passkey MFA on, nothing else.

2. **Training:** **Settings → Data controls**.

    Expected: **Improve the model for everyone** is off. If it is on, turn it off, reload the page and check it again, and record it: the content sent while it was on may have been used for training.

3. **Credits and automatic reload:** **Settings → Usage**.

    Expected: the credit balance is 0 and automatic reload is off (or not offered). If credits were bought or automatic reload is on, turn automatic reload off on the same screen, record the amount, and go to [Escalation](#escalation).

4. **Invoices:** **Settings → Billing**.

    Expected: only the monthly Plus invoices are listed. Record any other.

5. **Use of the allowance:** compare the use shown on **Settings → Usage** in the current window with the runs `rl-verify` recorded in the same window:

    ```bash
    tail -n 20 "${HOME}/.local/state/russetleaf/verify-usage.jsonl" | jq -c '{started_at, outcome, repo}'
    ```

    Expected: the runs listed account for the use shown. Check again 30 minutes after Part 2's log-out: if the use shown keeps rising while no `rl-verify` run is made, another sign-in is still working; go to [Escalation](#escalation).

### Part 4: Sign in again

Sources: [Authentication](https://learn.chatgpt.com/docs/auth): "Run `codex login`, then complete the browser flow." and "Run `codex login status` to see the active authentication method."

1. **Sign Codex in, in the operator's own terminal,** never in a coding agent's session. First make sure Firefox is signed in to ChatGPT as the item's **Username** (profile menu, **Settings → Account**). Then, in a block of its own, since it waits for the browser:

    ```bash
    codex login
    ```

    It opens a browser window to OpenAI's sign-in: the page may ask for the password (from `OpenAI rl-verify - login`), the security key's PIN (from `YubiKeys - PINs`) and a touch, and a phone verification code by SMS or WhatsApp. Approve Codex's access when the page asks.

    Expected: the terminal prints `Successfully logged in`. If it reports that the keyring is unavailable, stop: `keyring` mode does not fall back to a file, by design.

2. **Check where the sign-in went:**

    ```bash
    test -e "${HOME}/.codex/auth.json" && echo "auth.json PRESENT" || echo "no auth.json"
    codex login status
    ```

    Expected: `no auth.json`, then `Logged in using ChatGPT`. The keyring entry's value is never printed: no `secret-tool lookup` or `secret-tool search`, since both print the secret.

3. **Check that the new sign-in works:** carry out the [setup guide's test run](../phase-1-russetleaf-dev/setup/rl-verify.md#part-10-one-test-run) (Steps 22 and 23), in the operator's own terminal.

    Expected: the test run's results as the guide gives them: `exit: 0`, one `turn.completed`, no `turn.failed` or `error`, and `input_tokens` and `output_tokens` above 0.

4. **Resume `rl-verify`,** and record the end time.

## Escalation

- **Use of the allowance continues after Part 2 and 30 minutes** (Part 3, step 5), **credits were bought, or the web sign-in was changed:** cancel the plan at once: **Settings → Billing**, then under **Invoices** select **View** next to an invoice, and select **Cancel** under **Cancel plan** ("Canceling stops future renewals. It doesn't automatically refund a charge.", [What is ChatGPT Plus?](https://help.openai.com/en/articles/6950777)). **Not documented:** OpenAI's page does not describe what follows **Cancel**. Expect a confirmation dialog that names the plan and the date it ends, with a button to confirm the cancellation; select that button, not one that keeps the plan, and record its label. The cancellation has worked when **Settings → Billing** shows the plan ending on that date with no next renewal. Then contact OpenAI Support from <https://help.openai.com/> with the incident record's times and sessions. If the web sign-in is lost, the one recovery path is OpenAI Support's one-time recovery by email to the group ([Managing multi-factor authentication (MFA)](https://help.openai.com/en/articles/7967234)).
- **The keyring or the workstation may be compromised beyond this one entry** (other keyring entries read, an unknown program running as the operator): this is no longer this runbook's incident; follow the [credential leak runbook](credential-leak.md) for every credential on the workstation.
- **A new account is needed** (the old one is lost or canceled): create it from the [`rl-verify` setup guide](../phase-1-russetleaf-dev/setup/rl-verify.md), with a new group.
- **The pilot uses an OpenAI API key instead of the sign-in** (the spec's decision 5, option A, after [improvement I1-253](../phase-1-russetleaf-dev/improvements.md)'s switch): this runbook's steps for a key (revoke it at OpenAI, remove its keyring item, create and store a new one, and compare the provider's usage with the ledger) are written with that switch and checked by the verifier before it is made.

## Related

- [`rl-verify` spec](../specs/phase-1/rl-verify.md): "The provider's key" (the controlled deviation and its controls) and the Risks and rollback section.
- [`rl-verify` setup guide](../phase-1-russetleaf-dev/setup/rl-verify.md): the account, the keyring and the test run.
- [Credential leak runbook](credential-leak.md): the project's general procedure for a leaked credential.
- [Risk register](../security/risk-register.md), risk R47; [threat model](../security/threat-model.md), boundary B7.

## References

- OpenAI: ["Authentication"](https://learn.chatgpt.com/docs/auth) (`codex logout`, `codex login status`, token refresh, credential storage), checked 2027-01-01
- OpenAI: ["Codex CLI login source"](https://raw.githubusercontent.com/openai/codex/main/codex-rs/cli/src/login.rs) (the messages of `codex login`, `codex logout` and `codex login status`), checked 2027-01-01
- OpenAI Help Center: ["ChatGPT rate card for Plus, Pro, and Business"](https://help.openai.com/en/articles/12642688) (usage, credits and automatic reload), checked 2027-01-01
- OpenAI Help Center: ["Data controls in ChatGPT"](https://help.openai.com/en/articles/7730893-data-controls-faq), checked 2027-01-01
- OpenAI Help Center: ["How do I log out of all of my devices?"](https://help.openai.com/en/articles/9243857), checked 2027-01-01
- OpenAI Help Center: ["Managing active sessions in ChatGPT"](https://help.openai.com/en/articles/20001257), checked 2027-01-01
- OpenAI Help Center: ["Managing multi-factor authentication (MFA)"](https://help.openai.com/en/articles/7967234), checked 2027-01-01
- OpenAI Help Center: ["Resetting or changing your ChatGPT password"](https://help.openai.com/en/articles/4936828), checked 2027-01-01
- OpenAI Help Center: ["What is ChatGPT Plus?"](https://help.openai.com/en/articles/6950777) (invoices, and how to cancel the plan), checked 2027-01-01
