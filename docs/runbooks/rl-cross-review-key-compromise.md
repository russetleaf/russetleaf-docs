# Runbook: rl-cross-review credential compromised

> [!NOTE]
> The click paths in this runbook come from each provider's documentation, checked on the dates in [References](#references). Providers change their consoles without notice, and their own documentation can lag behind the console. Where a provider's documentation does not name a button, the step says so: record the label the screen shows at the first rehearsal, and fix the step. During an incident, follow what the screen shows.

## Summary

`rl-cross-review`, the project's provider-neutral second verifier ([`rl-cross-review` spec](../specs/phase-1/rl-cross-review.md)), reaches OpenAI's API with the key of a project used by `rl-cross-review` only, `rl-cross-review` in the API organization `russetleaf-cross-review` ([the OpenAI terms decision](../specs/phase-1/rl-cross-review.md#the-openai-terms-decision), answered B on 2027-01-01). The key is held in the GNOME keyring as the item `OpenAI rl-cross-review - api key`, and a key works until it is deleted. This runbook deletes a key that may have leaked, checks what it and the account were used for, and stores a new key. It is the revocation procedure that NIST SP 800-53 Rev. 5, IA-5 d asks for ("for lost or compromised or damaged authenticators, and for revoking authenticators", as the spec quotes it), and [Part 1](#part-1-delete-the-key-at-openai), [Part 4](#part-4-create-and-store-a-new-key) and [Part 5](#part-5-check-the-new-key) are the yearly rotation of the key (IA-5 f).

What a leaked key gives: API calls billed to the project, up to the project's monthly hard limit ("Reaching a project hard limit returns a `429` error with the `project_spend_limit_exceeded` code.", and "Enforcement is not instantaneous, so recorded spend can slightly exceed the configured amount.", [Spend limits](https://developers.openai.com/api/docs/guides/spend-limits)), and no more than the prepaid credits, since automatic reload is off. `rl-cross-review` sends only the diffs of the four public repositories, so the content a thief could read becomes public on merge anyway (the spec's decision 4).

The account is set up by the [`rl-cross-review` setup guide](../phase-1-russetleaf-dev/setup/rl-cross-review.md); its sign-in is the Bitwarden item `OpenAI rl-cross-review - login`, and its email is the internal group `russetleaf-cross-review-openai@russetleaf.dev`, the item's **Username**. The Codex CLI is never signed in: `rl-cross-review` reads the key for each run and sets it as `CODEX_API_KEY` for that run only, and Codex's home folder of its own, `~/.local/share/rl-cross-review/codex`, holds only its configuration.

## Symptoms

- The project's usage page (<https://platform.openai.com/analytics/usage>, with the project `rl-cross-review` selected) shows spend or requests that `rl-cross-review`'s ledger (`~/.local/state/russetleaf/verify-usage.jsonl`) does not show, or runs fail with `project_spend_limit_exceeded` or `credit_balance_exhausted` far earlier in the month than the ledger's spend explains.
- The billing overview shows a purchase of credits the operator did not make, automatic reload on, or a changed spend limit.
- The key was seen outside the keyring: in a file, a shell history, a log, a session or a clipboard left uncleared.
- A program other than the installed `rl-cross-review` read the keyring item `OpenAI rl-cross-review - api key`, or `~/.local/share/rl-cross-review/codex/auth.json` exists.
- The group `russetleaf-cross-review-openai@russetleaf.dev` receives mail from OpenAI about a sign-in, a password change, a passkey, a new key or a purchase that the operator did not make.

## Impact

| What may have leaked | What it gives | Severity |
|---|---|---|
| The project key (from the keyring, a file or a session) | API calls billed to the project, up to the hard limit and the prepaid credits, so `rl-cross-review`'s reviews stop early | SEV3 |
| The web sign-in (the password and a security key, or a signed-in browser session) | The above, and the organization's settings: new keys, the spend limit, the data controls, and purchases of credits on the saved card | SEV2 |

The severities are those of the planned incident response runbook (`docs/runbooks/incident-response.md` in `russetleaf-gitops`). `rl-cross-review` gates nothing, so no merge waits while this runbook is followed; changes are reviewed meanwhile by the Claude `rl-agent-verifier` and `rl-agent-reviewer` agents and the operator.

## Checks

1. **Record the start:** the date and time the leak was found, the last time the key was known to be safe, and what was found (the symptom above). Keep the record on paper or in a file on the workstation. Every part below adds its time and outcome to it.
2. **Stop new `rl-cross-review` runs** until [Part 5](#part-5-check-the-new-key): tell the agents in the session not to run it. Part 1 deletes the key, after which every run fails.
3. **Have both YubiKeys at hand,** `yubikey-primary` and `yubikey-backup`, with their FIDO2 PINs in the Bitwarden item `YubiKeys - PINs`, and the Bitwarden desktop app signed in to the project's account.

## Likely causes

- A backup or copy of the home folder that included the files of the keyring.
- A program running as the operator's user, such as a coding agent, that read the keyring item, since agents run as the same Unix user and the wrapper is defense in depth, not a boundary (the spec's "The provider's key").
- The key pasted somewhere other than the keyring when it was created, or a clipboard not cleared.
- The account's password and a security key used together by someone else.

## Fixes

Work through the parts in order.

### Part 1: Delete the key at OpenAI

Sources: ["Managing projects in the API platform"](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform): project keys are listed under the project's **API Keys**; "Save the secret key securely. You can't view it again through your OpenAI account." **Not documented:** the page read does not name the control that deletes or revokes a key; use the one the screen shows beside the key, and record its label.

1. **Sign in on the web.** Open <https://platform.openai.com/> in Firefox, select **Log in**, and enter the **Username** from the Bitwarden item `OpenAI rl-cross-review - login`; the sign-in page asks for the password (from the same item), then the security key's PIN (from `YubiKeys - PINs`) and a touch of `yubikey-primary`.

    Expected: the API platform opens signed in, and it asked for the security key. If the password is refused or the key is not asked for, the web sign-in itself was changed: the severity is SEV2; go to [Escalation](#escalation).

2. **Delete every key of the project.** Select the project `rl-cross-review` in the organization settings, open **API Keys** (or <https://platform.openai.com/api-keys>, checking that it names `rl-cross-review`), record each key listed (its name, its creation date and its last use, if shown), and delete each one, confirming when asked. The project's key is named `rl-cross-review-<YYYY>`, the year it was created, with a letter after a second key in the same year (`rl-cross-review-2027`, `rl-cross-review-2027b`; [naming standard](../standards/naming.md#agents-and-their-tools)); a key under any other name is one the operator did not create, recorded as such. Then check the organization's other projects in the project selector: record any project or key the operator did not create, and delete its keys too.

    Expected: **API Keys** of `rl-cross-review` lists no key. A run of `rl-cross-review` now fails for authentication.

### Part 2: Sign out every session and change the password

Sources: ["How do I log out of all of my devices?"](https://help.openai.com/en/articles/9243857): "Open your profile menu and select Settings.", "Select Security and login, then Active sessions.", "Select Log out all, then select Log out of all devices to confirm.", and "It can take up to 30 minutes to log out on your other devices."; ["Resetting or changing your ChatGPT password"](https://help.openai.com/en/articles/4936828): "Go to Settings > Security and login." and "To update an existing password, select Change or the masked password. Follow the prompts." The pages give these paths in ChatGPT; one OpenAI account signs in to both ChatGPT and the API platform, and multi-factor authentication "applies across OpenAI services, including ChatGPT and the API Platform" ([Managing multi-factor authentication (MFA)](https://help.openai.com/en/articles/7967234)). Skip this part if only the key leaked (SEV3) and the web sign-in shows nothing changed in Part 3.

1. **Log out of every session.** At <https://chatgpt.com/>, select **Log in** and sign in with the same account, the password and the security key. Open the profile menu, **Settings**, **Security and login** (**Security** on some screens), then **Active sessions**. Record each session listed (device, app, approximate location, sign-in time) in the incident record. Then select **Log out all**, then confirm with **Log out of all devices**.

    Expected: every session, this browser's included, is signed out; it may take up to 30 minutes.

2. **Generate a new password in the Bitwarden item.** In the Bitwarden desktop app, search for `OpenAI rl-cross-review - login`, open the item whose name matches it exactly (one item only), select **Edit**, and in its **Password** field generate an [account password](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) with these settings: **Password**, **Length** 24; **A-Z**, **a-z**, **0-9** and **!@#$%^&\*** on; **Minimum numbers** 1, **Minimum special** 1 (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`). Keep the old password in the item's **Notes** until step 4 is done, and select **Save**. **Not documented:** Bitwarden's help pages do not name the edit button or the fields; use what the app shows.

    Expected: the item shows the new password, and the old one in **Notes**.

3. **Change the password.** Sign in again at <https://chatgpt.com/> with the item's **Username**, the **old** password from the item's **Notes**, the security key's PIN and a touch. Go to **Settings → Security and login**, find **Password**, and select **Change** or the masked password; enter the old password from **Notes** where the prompt asks for the current one, and the new password from the item's **Password** field where it asks for the new one (and again, if the prompt asks to confirm it). **Not documented:** OpenAI's page says only "Follow the prompts", so the prompt's fields and its final button are not named; record them in the incident record, so the step can be fixed, and select the button.

    Expected: the dialog closes and the screen confirms the change.

4. **Check the new password, and that the old one is refused.** Sign out (profile menu, **Log out**). Select **Log in**, enter the **Username**, and enter the **old** password from **Notes**.

    Expected: the old password is refused. Then sign in with the new password from the item's **Password**, the security key's PIN and a touch: the account opens signed in. Remove the old password from the item's **Notes**, and select **Save**.

### Part 3: Check the account's settings and use

Sources: [Spend limits](https://developers.openai.com/api/docs/guides/spend-limits) (the project's **Limits** tab); ["How can I set up prepaid billing?"](https://help.openai.com/en/articles/8264644-how-can-i-set-up-prepaid-billing) (the billing overview, automatic reload); ["Data controls in the OpenAI platform"](https://developers.openai.com/api/docs/guides/your-data) (**Settings → Organization → Data controls**).

1. **Passkeys and MFA:** at <https://chatgpt.com/#settings/Security>, under **Passkeys**, exactly two passkeys are listed (`yubikey-primary` and `yubikey-backup`, if the screen shows names), and under **Multi-factor authentication (MFA)** passkey MFA is on, with no other method added. Remove any passkey or method the operator did not add, and record it.

    Expected: two passkeys, passkey MFA on, nothing else.

2. **The spend limit:** at <https://platform.openai.com/settings/>, with `rl-cross-review` selected, the **Limits** tab.

    Expected: **Spend** shows the monthly limit the operator set, with the hard limit on. If it was changed, set it back, record it, and go to [Escalation](#escalation).

3. **Credits and automatic reload:** the billing overview, <https://platform.openai.com/account/billing>.

    Expected: no purchase the operator did not make, and no automatic reload. If either is found, record the amount, and go to [Escalation](#escalation).

4. **Data controls:** **Settings → Organization → Data controls**.

    Expected: no setting that shares data with OpenAI is on, as the setup guide's Step 15 recorded. If one is, turn it off and record it: the content sent while it was on may have been shared.

5. **Use against the ledger:** compare the project's spend and requests on <https://platform.openai.com/analytics/usage> (with `rl-cross-review` selected) with the runs `rl-cross-review` recorded:

    ```bash
    tail -n 20 "${HOME}/.local/state/russetleaf/verify-usage.jsonl" | jq -c '{started_at, outcome, repo, cost_usd}'
    ```

    Expected: the runs listed account for the use shown. Check again an hour after Part 1: if the use shown keeps rising while no key exists, another key or project is billing the organization; go to [Escalation](#escalation).

### Part 4: Create and store a new key

1. **Remove the old keyring item,** in the operator's own terminal. It prints no secret ("All unlocked items that match the attributes will be removed.", [`secret-tool` manual page](https://manpages.ubuntu.com/manpages/noble/man1/secret-tool.1.html)):

    ```bash
    secret-tool clear service rl-cross-review kind openai-api-key; echo "exit: $?"
    echo "rl-cross-review key items: $(secret-tool search --all service rl-cross-review kind openai-api-key 2>&1 >/dev/null | grep -c '^attribute\.kind = openai-api-key$')"
    ```

    Expected: `exit: 0`, then `rl-cross-review key items: 0`. `secret-tool search` prints an item's label and secret on standard output and its attributes on standard error (the tool's source, [`secret-tool.c`](https://raw.githubusercontent.com/GNOME/libsecret/0.21.4/tool/secret-tool.c)), so the count discards standard output and counts the `attribute.kind` lines: it prints a number, never the secret.

2. **Create and store a new key:** carry out the [setup guide's Steps 19 and 20](../phase-1-russetleaf-dev/setup/rl-cross-review.md#part-7-the-project-its-hard-spend-limit-and-its-key), in the operator's own terminal, naming the key with the current year and, if Part 1 deleted a key of the same year, the next letter (after `rl-cross-review-2027`, `rl-cross-review-2027b`).

    Expected: the results Step 20 gives: one item `OpenAI rl-cross-review - api key` with its two attributes, and an empty clipboard.

3. **Check that Codex stores nothing:** carry out the [setup guide's Step 23](../phase-1-russetleaf-dev/setup/rl-cross-review.md#part-9-check-that-nothing-is-stored).

    Expected: the results Step 23 gives: no `auth.json` and `Codex keyring entries: 0`.

### Part 5: Check the new key

1. **Run the test run:** carry out the [setup guide's test run](../phase-1-russetleaf-dev/setup/rl-cross-review.md#part-10-one-test-run) (Steps 24 and 25), in the operator's own terminal.

    Expected: the test run's results as the guide gives them: `exit: 0`, one `turn.completed`, no `turn.failed` or `error`, and `input_tokens` and `output_tokens` above 0.

2. **Resume `rl-cross-review`,** and record the end time. A rotation sets the yearly reminder's date a year from the new key.

## Escalation

- **Use continues after Part 1 and an hour** (Part 3, step 5), **credits were bought, the spend limit was changed, or the web sign-in was changed:** lower the project's spend limit to the smallest amount the page accepts, and contact OpenAI Support from <https://help.openai.com/> with the incident record's times, sessions and keys. If the web sign-in is lost, the one recovery path is OpenAI Support's one-time recovery by email to the group ([Managing multi-factor authentication (MFA)](https://help.openai.com/en/articles/7967234)).
- **The keyring or the workstation may be compromised beyond this one item** (other keyring items read, an unknown program running as the operator): this is no longer this runbook's incident; follow the [credential leak runbook](credential-leak.md) for every credential on the workstation.
- **A new account is needed** (the old one is lost): create it from the [`rl-cross-review` setup guide](../phase-1-russetleaf-dev/setup/rl-cross-review.md), with a new group.

## Related

- [`rl-cross-review` spec](../specs/phase-1/rl-cross-review.md): "The provider's key" (the controlled deviation and its controls) and the Risks and rollback section.
- [`rl-cross-review` setup guide](../phase-1-russetleaf-dev/setup/rl-cross-review.md): the account, the project, the key and the test run.
- [Credential leak runbook](credential-leak.md): the project's general procedure for a leaked credential.
- [Risk register](../security/risk-register.md), risk R47; [threat model](../security/threat-model.md), boundary B7.

## References

- OpenAI: ["Data controls in the OpenAI platform"](https://developers.openai.com/api/docs/guides/your-data), checked 2027-01-01
- OpenAI: ["Spend limits"](https://developers.openai.com/api/docs/guides/spend-limits) (the project's hard limit and its `429`), checked 2027-01-01
- GNOME: ["secret-tool source"](https://raw.githubusercontent.com/GNOME/libsecret/0.21.4/tool/secret-tool.c) (the secret on standard output, the attributes on standard error) and the [`secret-tool` manual page](https://manpages.ubuntu.com/manpages/noble/man1/secret-tool.1.html) (`search --all`, `clear`), checked 2027-01-01
- OpenAI Help Center: ["How can I set up prepaid billing?"](https://help.openai.com/en/articles/8264644-how-can-i-set-up-prepaid-billing), checked 2027-01-01
- OpenAI Help Center: ["How do I log out of all of my devices?"](https://help.openai.com/en/articles/9243857), checked 2027-01-01
- OpenAI Help Center: ["Managing multi-factor authentication (MFA)"](https://help.openai.com/en/articles/7967234), checked 2027-01-01
- OpenAI Help Center: ["Managing projects in the API platform"](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform) (project keys), checked 2027-01-01
- OpenAI Help Center: ["Resetting or changing your ChatGPT password"](https://help.openai.com/en/articles/4936828), checked 2027-01-01
