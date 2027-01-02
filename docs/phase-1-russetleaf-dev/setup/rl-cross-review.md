# Setup guide: the OpenAI API project and key for rl-cross-review

The step-by-step procedure for the OpenAI API account that `rl-cross-review`, the project's provider-neutral second verifier, uses through its `codex` adapter and its HTTP adapter's `direct` engine, as the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#the-openai-terms-decision)'s OpenAI terms decision sets out (answered B on 2027-01-01: the OpenAI API with the key of a project of its own and a hard spend limit, in place of decision 5's ChatGPT Plus sign-in): a new OpenAI account used by `rl-cross-review` only, with its own email group, signed in with both YubiKeys; its API organization, prepaid credits with automatic reload off, and a project `rl-cross-review` with a monthly hard spend limit; one project key, stored by the operator in the GNOME keyring and read only by `rl-cross-review`; and the Codex CLI on the workstation, which is never signed in and takes the key for each run only. No ChatGPT plan is bought. It ends with one test run that shows the run's token counts, which the spec's budget meter prices. Use it to set up the account before `rl-cross-review`'s pilot, and again for a new key after a suspected leak ([`rl-cross-review` credential compromise runbook](../../runbooks/rl-cross-review-key-compromise.md)).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

> [!IMPORTANT]
> This guide was checked on 2027-01-02 against the current pages of OpenAI, Google, Sigstore and GNOME, except three points that wait on the operator: Step 15's required **API call logging** value, Step 17's per-request data residency and its pricing notice, and Step 19's key owner. The names follow decision 21 (answered B, 2027-01-02) and the $20 hard limit decision 22 (answered A, 2027-01-02) in the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-21-to-23). Steps 15, 17 and 19 must not be carried out until the operator has answered their pending points, and Steps 18 and 20 to 25, which need the project of Step 17 and the key of Step 19, wait with them.

The names come from the [naming standard](../../standards/naming.md#google-workspace): the account's email is the internal Google group `russetleaf-cross-review-openai@russetleaf.dev`, an internal group name like `russetleaf-platform-admin@russetleaf.dev`, and its sign-in is the Bitwarden item `OpenAI rl-cross-review - login`. The project key is the keyring item `OpenAI rl-cross-review - api key`, with the attributes `service rl-cross-review` and `kind openai-api-key`, which `rl-cross-review`'s policy names ([naming standard](../../standards/naming.md#the-workstation): `<service> <name> - <what it holds>`). At OpenAI, by the [naming standard](../../standards/naming.md#agents-and-their-tools)'s rows for a supplier's organization, project and key (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-21-to-23)'s decision 21, answered B on 2027-01-02): the API organization is `russetleaf-cross-review`, the project `rl-cross-review`, and the project key `rl-cross-review-<YYYY>`, the year it is created (`rl-cross-review-2027` for a key created in 2027; a second key created in the same year takes a letter, `rl-cross-review-2027b`). The Codex CLI keeps its files in a Codex home folder of its own, `~/.local/share/rl-cross-review/codex`, never the default `~/.codex`, so no other Codex configuration or sign-in on the workstation is read; every `codex` command after Step 21's `codex --version` sets `CODEX_HOME` to that folder on its own line, so no block depends on another.

## Before starting

Have these ready:

- **Both YubiKeys**, `yubikey-primary` and `yubikey-backup`, with their FIDO2 PINs in the Bitwarden item `YubiKeys - PINs`.
- **The operator's phone,** a mobile number: "To create your first API key, you need a supported mobile number for phone verification." ([Developer quickstart](https://developers.openai.com/api/docs/quickstart)), by SMS or WhatsApp only; OpenAI's page says "Landlines, VoIP numbers, Google Voice numbers, and premium numbers aren't supported" ([What does phone verification look like?](https://help.openai.com/en/articles/8983040)).
- **A payment card** for the API's prepaid credits, entered only on OpenAI's billing page.
- **The Google Workspace super administrator account**, `<name>-admin@russetleaf.dev`, with its Bitwarden item `Google Workspace russetleaf - super admin login`, to create the group.
- **The Bitwarden desktop app**, signed in to the project's account, and the Bitwarden CLI with its data folder `~/.config/Bitwarden CLI RussetLeaf` ([Bitwarden on the workstation setup guide](workstation-bitwarden.md)).
- **The workstation's Firefox**, with no OpenAI session signed in (Step 2 checks it).

About 50 minutes of the operator's time.

## Part 1: Read-only checks

**Step 1. Check the workstation's state.** In a terminal:

```bash
command -v codex || echo "codex: not installed"
ls -la ~/.codex 2>&1
ls -la ~/.local/share/rl-cross-review/codex 2>&1
ls -la ~/.local/bin | grep -E ' codex$' || echo "no ~/.local/bin/codex"
ls -la /usr/local/bin/codex 2>&1
echo "${PATH}" | tr ':' '\n' | grep -x "${HOME}/.local/bin" || echo "~/.local/bin NOT on PATH"
busctl --user status org.freedesktop.secrets >/dev/null 2>&1 && echo "Secret Service: running" || echo "Secret Service: NOT running"
command -v bwrap || echo "bwrap: not installed"
command -v cosign >/dev/null && echo "cosign: installed" || echo "cosign: not installed"
env | grep -E '^(CODEX_API_KEY|OPENAI_API_KEY|CODEX_HOME)=' | cut -d= -f1 | grep . || echo "no Codex variables set"
echo "rl-cross-review key items: $(secret-tool search --all service rl-cross-review kind openai-api-key 2>&1 >/dev/null | grep -c '^attribute\.kind = openai-api-key$')"
```

Expected: `codex: not installed`, `ls: cannot access '/home/<user>/.codex': No such file or directory`, `ls: cannot access '/home/<user>/.local/share/rl-cross-review/codex': No such file or directory`, `no ~/.local/bin/codex`, `ls: cannot access '/usr/local/bin/codex': No such file or directory`, the line `/home/<user>/.local/bin`, `Secret Service: running`, `/usr/bin/bwrap`, `cosign: installed`, `no Codex variables set`, and `rl-cross-review key items: 0`. The last line discards `secret-tool`'s standard output, where an item's label and its `secret =` line are printed, and counts only the `attribute.kind` lines, which `secret-tool` prints on standard error (its source, [`secret-tool.c` at 0.21.4](https://raw.githubusercontent.com/GNOME/libsecret/0.21.4/tool/secret-tool.c)).

- **If `rl-cross-review key items:` is above 0,** stop: a key is already stored, and Step 20 would replace it without notice ("If the attributes match an already existing item, it will be updated instead of creating a new item.", [`secret-tool` manual page](https://manpages.ubuntu.com/manpages/noble/man1/secret-tool.1.html)). Report it before going on.

- **If `~/.codex` or `~/.local/share/rl-cross-review/codex` exists, or `codex` is installed (at `/usr/local/bin/codex`, in `~/.local/bin` or anywhere on the `PATH`),** stop: an earlier sign-in may have left an `auth.json` ("Codex caches login details locally in a plaintext file at `~/.codex/auth.json`", [Authentication](https://learn.chatgpt.com/docs/auth)), and `rl-cross-review`'s Codex must read no other configuration or sign-in. Report it before going on.
- **If the Secret Service is not running,** stop: Part 7 stores the key in the keyring, and `rl-cross-review` reads it from there for each run.
- **If a variable name is printed,** stop: a `CODEX_HOME` or `CODEX_API_KEY` already set in the operator's shell would change which folder or credentials Codex uses (`CODEX_HOME` "Sets the root for Codex state, including config, auth, logs, sessions, skills, and standalone package metadata.", and `CODEX_API_KEY` "Provides an API key to a non-interactive Codex process.", [Environment variables](https://learn.chatgpt.com/docs/config-file/environment-variables)). `OPENAI_API_KEY` is checked because the project's other tools may set it, not because that page lists it for Codex: an OpenAI key in the operator's shell is found and reported either way. This guide sets `CODEX_HOME` only as a prefix of each `codex` command, never in the shell.
- **If it prints `cosign: not installed`,** run the setup script again, which installs `cosign` for Step 21's signature check, and `bubblewrap` with its AppArmor profile, for Step 24. First check that the `russetleaf-docs` clone is on `main` and current:

    ```bash
    cd ~/GitHub/russetleaf-docs
    git branch --show-current
    git pull --ff-only
    ```

    Expected: `main`, then `Already up to date.` or a list of updated files. If the branch is not `main`, stop and report it: another session may have work in progress in the clone.

    Then run the script, in a block of its own; `sudo` asks for a YubiKey touch, then `[sudo] password for <user>`, the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/setup-ubuntu.sh
    ```

    Expected: the script ends with no line starting `ERROR`, its last section is `Done` with `The workstation is set up.`, and the prompt returns. Then open a new terminal, so the shell finds `cosign`, and repeat this step: it prints `cosign: installed`.
- **If it prints `bwrap: not installed`,** install `bubblewrap`, which OpenAI's page recommends for Codex's sandbox on Linux ("On **Linux and WSL2**, install `bubblewrap` with your package manager first:"; without it, "Codex falls back to a bundled helper", which "requires support for unprivileged user namespace creation", [Sandboxing](https://learn.chatgpt.com/codex/sandboxing)), in a block of its own; `sudo` asks for a YubiKey touch, then `[sudo] password for <user>`, the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`, and `apt` may then ask `Do you want to continue? [Y/n]`, answered `Y`:

    ```bash
    sudo apt install bubblewrap
    ```

**Step 2. Check that no OpenAI account is signed in, and that the account does not exist yet.** Open <https://platform.openai.com/> in Firefox.

Expected: the page offers **Log in** and **Sign up**. If it shows a signed-in account, sign out (profile menu, **Log out**), and do the same at <https://chatgpt.com/>, since the two share one OpenAI sign-in. In the Bitwarden desktop app, with the project's account shown (the Workspace address, at the top right or bottom left, depending on the app's version), search for `OpenAI rl-cross-review - login`: no item is found. If one is, stop: the account may already exist. **Not documented:** OpenAI's pages do not name the **Log in**, **Sign up** and **Log out** labels; these are the ones the screen is expected to show, and the ones it does show are recorded here.

## Part 2: The account's email group

Sources: the [Google Workspace setup guide, Part 4](google-workspace.md#part-4-groups), whose steps for a group are copied here, and Google's [group settings reference](https://support.google.com/a/users/answer/9303222). The group keeps the account's mail, its verification codes and its recovery mail out of any one person's mailbox, as every address a service sends important mail to is a group ([naming standard](../../standards/naming.md#google-workspace)).

**Step 3. Check that groups may receive outside mail (read-only).** Sign in to the Admin console at <https://admin.google.com/> as `<name>-admin@russetleaf.dev` (the sign-in page asks for the password, from the Bitwarden item `Google Workspace russetleaf - super admin login`, then a YubiKey touch). Go to **Menu → Apps → Google Workspace → Groups for Business → Sharing settings** (["Set organization-wide policies for using groups"](https://knowledge.workspace.google.com/admin/groups/set-organization-wide-policies-for-using-groups)).

Expected: "Group owners can allow incoming email from outside the organization" is checked. If it is not, stop: OpenAI's mail could not reach the group. Change nothing on this page.

**Step 4. Create the group.** In the same Admin console session, go to **Menu → Directory → Groups → Create group** (["Create a group in your organization"](https://knowledge.workspace.google.com/admin/groups/create-a-group-in-your-organization)). Enter:

- **Group name:** `russetleaf-cross-review-openai` (exactly the part of the address before the `@`)
- **Group email:** `russetleaf-cross-review-openai@russetleaf.dev`
- **The owners field** (`Group owner(s)` on the screen): the operator's account, `<name>@russetleaf.dev`

Select **Next**. Leave **Security** cleared and select **Next**. For the access type, start from **Restricted** and change only **Who can post**, selecting every option: **Group owners**, **Group managers**, **Group members**, **Entire organization** and **Anyone on the web** (**Not documented:** Google's pages list **Who can post** but not its options; these are the labels the screen showed for the AWS root groups). Keep the Restricted defaults for the rest. Select **Next**, skip **Restrict membership**, and select **Create Group**.

Expected: the access type shows **Custom** (expected, once **Who can post** is changed), and the group is listed under **Directory → Groups**; open the group, then **Members**: the operator is listed as **Owner**. A new group takes a few minutes to become active; mail sent to it before then can bounce.

**Step 5. Spam handling and moderation.** At <https://groups.google.com>, signed in as `<name>@russetleaf.dev`, the group's owner, in the list of groups, select the settings (gear) icon in the row of `russetleaf-cross-review-openai`, then **Posting policies**. Set **Spam message handling** to "Post suspicious messages to the group" and **Message moderation** to "No moderation", and select **Save changes** (some of Google's pages call it **Save**).

Expected: after reloading the page, both settings keep their new values. **Posting policies** is documented ([group settings reference](https://support.google.com/a/users/answer/9303222)); **Not documented:** the gear icon and **Save changes** are labels the screen showed, not Google's documentation. A message held for moderation would block Part 3's verification email.

**Step 6. Gmail filter.** At <https://mail.google.com/>, signed in as `<name>@russetleaf.dev`, select **Show search options** at the right of the search box, enter `russetleaf-cross-review-openai@russetleaf.dev` in **To**, and then "At the bottom of the search window, click Create filter." (["Create rules to filter your emails"](https://support.google.com/mail/answer/6579)). Then select **Never send it to Spam** and **Apply the label**, choosing **New label…** with the name `russetleaf-cross-review-openai`, and select **Create filter**.

Expected: Gmail confirms the filter, and the label appears in the left-hand list.

**Step 7. Test the group.** From the operator's personal Google Account, send a message with the subject `test` to `russetleaf-cross-review-openai@russetleaf.dev`.

Expected: it arrives in the Workspace mailbox under the label `russetleaf-cross-review-openai`, not in **Spam**. If it is in **Spam**, select **Report not spam** and check Step 6's filter.

## Part 3: The account and its Bitwarden item

Sources: ["Passkeys to secure your OpenAI account"](https://help.openai.com/en/articles/20001039-passkeys-to-secure-your-openai-account) ("If your account does not have an email address, Security keys & passkeys will not appear in Security settings"); ["Phone-only signups"](https://help.openai.com/en/articles/10388702) (to the question "Can a phone-based signup enable MFA?", the page answers "However, after linking their email, users can enable MFA."). One OpenAI account signs in to both the API platform and ChatGPT: multi-factor authentication "applies across OpenAI services, including ChatGPT and the API Platform" ([Managing multi-factor authentication (MFA)](https://help.openai.com/en/articles/7967234)). **Not documented:** no OpenAI page gives a step-by-step sign-up with an email address, at the API platform or at ChatGPT; the labels below are the ones the screen is expected to show, and the ones it does show are recorded here.

**Step 8. Generate the password in a new Bitwarden item.** In the Bitwarden desktop app, with the project's account shown, create a **Login** item. **Not documented:** Bitwarden's help pages do not name the item's fields; recent versions show **Item name** and **Website (URI)**, and the password generator is opened from the new item's **Password** field.

- **Item name:** `OpenAI rl-cross-review - login`
- **Username:** `russetleaf-cross-review-openai@russetleaf.dev`
- **Password:** from the generator in this field, an [account password](account-sign-in.md#generated-passwords-and-passphrases) with these settings: **Password**, **Length** 24; **A-Z**, **a-z**, **0-9** and **!@#$%^&\*** on; **Minimum numbers** 1, **Minimum special** 1 (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`)
- **Website (URI):** `https://platform.openai.com/`
- **Collection:** none (the project's own vault)

Select **Save**.

Expected: the item is listed under its name, with **Username**, **Password** and **Website (URI)** filled.

**Step 9. Sign up with the email address and password.** At <https://platform.openai.com/>, select **Sign up**. Sign up with the email address, not with **Continue with Google** or a phone number: enter `russetleaf-cross-review-openai@russetleaf.dev`, copied from the item's **Username**, and select **Continue**; when the page asks for a password, paste it, copied from the item's **Password** (check first that the address bar shows `auth.openai.com` or `platform.openai.com`). OpenAI emails a verification code or link to the address, from `noreply@openai.com`: open it from the Workspace mailbox, under the label `russetleaf-cross-review-openai`, and enter the code, or follow the link. Enter the name `rl-cross-review` when asked and, when the form asks for a birth date, the operator's own, as the account holder. If the page asks for an organization name, enter `russetleaf-cross-review` (the naming standard's organization at a supplier, `russetleaf-<tool>`). If the page offers a phone number in place of the email, do not use it: an account with no email address cannot add security keys.

Expected: the API platform opens signed in. **Screen may differ:** the order of the email, password, verification and organization screens, and whether a password is asked at all (OpenAI may offer a code-only sign-in), are not documented. If no password is asked, record that in the item's **Notes** and in this guide. If no organization name is asked, Step 15, in Part 5, names the organization.

**Step 10. Check the Bitwarden item.** In a terminal, first check the CLI:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
```

Expected: `project vault: yes`, then `Bitwarden unlocked` or `Bitwarden LOCKED`. On `project vault: NO`, stop. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, copied on its own and not logged, since it sets a variable the next block uses; `bw unlock` asks `Master password:`, the Bitwarden master password of the project's account, typed from memory:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
export BW_SESSION="$(bw unlock --raw)"
```

Then, in the same terminal:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
n='OpenAI rl-cross-review - login'
bw sync
bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
bw lock
```

Expected: `Syncing complete.`, `1 item(s) named OpenAI rl-cross-review - login`, then `username: set; password: set; notes: empty; fields:` with nothing after it (or `notes: set` if Step 9 recorded a note), then `Your vault is locked.`. `0 item(s)` means the name differs or the item was saved in another account; `2 item(s)` means a duplicate. Then clear the session variable the unlock set, in a block of its own, copied on its own and not logged, since it only changes the shell:

```bash
unset BW_SESSION
```

Then check that the item works, with a password sign-in: at <https://platform.openai.com/>, sign out (profile menu, **Log out**), then select **Log in** and sign in with the item's **Username** and **Password**, each copied from the item.

Expected: the API platform opens signed in. If no password was set in Step 9, this is recorded in the item's **Notes**; skip this sign-in.

## Part 4: Two-step verification with both YubiKeys

Sources: ["Passkeys to secure your OpenAI account"](https://help.openai.com/en/articles/20001039-passkeys-to-secure-your-openai-account): "Sign in to ChatGPT, then go to **Settings > Security**. Under **Passkeys**, select **Add passkey** and follow the on-screen instructions", and a passkey can be used to "Verify your identity as a multi-factor authentication (MFA) method"; [Managing multi-factor authentication (MFA)](https://help.openai.com/en/articles/7967234): the methods are an authenticator app, push notifications, a text message, and a passkey, reached from <https://chatgpt.com/#settings/Security>, **Security and login**, then **Multi-factor authentication (MFA)**.

The MFA page says MFA "applies across OpenAI services, including ChatGPT and the API Platform" and can be managed from either, but gives the path in ChatGPT only, so these steps use ChatGPT: at <https://chatgpt.com/>, select **Log in** and sign in with the same account, from the item. It opens on ChatGPT's Free plan; buy nothing there.

A YubiKey is accepted as a passkey: passkeys "use cryptographic credentials stored on your device or a security key, such as a YubiKey" (["Passkeys to secure your OpenAI account"](https://help.openai.com/en/articles/20001039-passkeys-to-secure-your-openai-account)), added under the same **Add passkey** button, with no separate flow for a security key.

**Screen may differ:** the pages name the section differently (**Security** on one, **Security and login** on the other, and the passkeys page also names it **Security keys & passkeys**); follow what the screen shows. Neither page says whether an authenticator app must be set up before a passkey counts as the second factor, or whether a passkey can be named; Firefox's prompt is not documented by OpenAI. No recovery codes are documented for an account without Advanced Account Security; if both keys are lost, the one recovery path is a one-time recovery by email to the account's address (the group), available only once, after OpenAI Support approves it ([MFA page](https://help.openai.com/en/articles/7967234)).

**Step 11. Register `yubikey-primary`.** Plug in only `yubikey-primary`. In ChatGPT, open the profile menu, **Settings**, then **Security** (directly: <https://chatgpt.com/#settings/Security>). Under **Passkeys**, select **Add passkey**. When Firefox asks where to save the passkey, choose the security key (**Not documented:** Firefox's label, typically "Use a security key" or "USB security key"), enter the key's FIDO2 PIN from the Bitwarden item `YubiKeys - PINs` when asked, and touch the key. If the screen asks for a name, enter `yubikey-primary`.

Expected: **Passkeys** lists one passkey. If OpenAI does not take the security key (the screen requires an authenticator app, a text message or push notifications first, or refuses the YubiKey), stop, change nothing more, and tell the agent: an account without a security key as its second factor is a departure from the project's rule of a security key on every account, and the operator decides it.

**Step 12. Register `yubikey-backup`.** Unplug `yubikey-primary` and plug in `yubikey-backup`. At <https://chatgpt.com/#settings/Security>, under **Passkeys**, select **Add passkey** again, with the same prompts (the PIN for `yubikey-backup` from `YubiKeys - PINs`, then a touch), named `yubikey-backup` if the screen asks.

Expected: **Passkeys** lists two passkeys.

**Step 13. Turn on the security key as the second factor.** At <https://chatgpt.com/#settings/Security>, under **Multi-factor authentication (MFA)**, select **Passkey** and follow the screen. If the MFA flow asks for a key, register each key again as in Steps 11 and 12 (one at a time, `yubikey-primary` first).

Expected: the MFA section shows passkey MFA as on. **Not documented:** whether registering a passkey already turns it on as MFA, and the control's label; the MFA page says only "MFA will be active the next time you sign in". Record what the screen shows.

**Step 14. Sign in with each key.** Sign out (profile menu, **Log out**). With only `yubikey-primary` plugged in, at <https://chatgpt.com/> select **Log in**, enter `russetleaf-cross-review-openai@russetleaf.dev` from the item, then (if asked) the password from the item, then the key's PIN from `YubiKeys - PINs` and a touch. Sign out again (profile menu, **Log out**), unplug it, plug in only `yubikey-backup`, and repeat.

Expected: both sign-ins reach ChatGPT, each asking for the security key. If a sign-in succeeds without asking for a key, or offers an emailed code in its place, stop and report it: the key is then not the required factor.

Then check the password sign-in. Sign out again (profile menu, **Log out**), and with only `yubikey-primary` plugged in, select **Log in**, enter the address, choose **Try another method** and then the password, and enter the password from the item.

Expected: the page then asks for the security key (the PIN from `YubiKeys - PINs`, then a touch). If the password alone signs in, stop: MFA is not on. **Not documented:** the MFA page names **Try another method** only as the way into the one-time email recovery ("At sign-in, select 'Try another method.'", [Managing multi-factor authentication (MFA)](https://help.openai.com/en/articles/7967234)), not as the way to choose the password; if the screen offers the password another way, use it and record the label here.

Then check the API platform: at <https://platform.openai.com/>, sign out (profile menu, **Log out**), and with only `yubikey-primary` plugged in, select **Log in** and sign in with the address and, if asked, the password from the item.

Expected: the page asks for the security key (the PIN from `YubiKeys - PINs`, then a touch) before the platform opens. If it opens without asking, stop and report it: MFA does not cover the API platform, against the page's "applies across OpenAI services".

Add to the item's **Notes** the line `Passkeys: yubikey-primary, yubikey-backup (<date>)`, with the date in ISO format, and select **Save**.

Then check the item in a terminal. First check the CLI:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
```

Expected: `project vault: yes`, then `Bitwarden unlocked` or `Bitwarden LOCKED`. On `project vault: NO`, stop. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, copied on its own and not logged, since it sets a variable the next block uses; `bw unlock` asks `Master password:`, the Bitwarden master password of the project's account, typed from memory:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
export BW_SESSION="$(bw unlock --raw)"
```

Then, in the same terminal:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
n='OpenAI rl-cross-review - login'
bw sync
bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))", "passkeys line: \(if ((.notes // "") | split("\n") | any(test("^Passkeys: yubikey-primary, yubikey-backup \\([0-9]{4}-[0-9]{2}-[0-9]{2}\\)$"))) then "yes" else "NO" end)")'
bw lock
```

Expected: `Syncing complete.`, `1 item(s) named OpenAI rl-cross-review - login`, then `username: set; password: set; notes: set; fields:` with nothing after it, then `passkeys line: yes`, then `Your vault is locked.`. `0 item(s)` means the name differs or the item was saved in another account; `2 item(s)` means a duplicate. `passkeys line: NO` means the **Notes** line was not saved, or differs from `Passkeys: yubikey-primary, yubikey-backup (<date>)` with the date as `YYYY-MM-DD`: correct it, select **Save**, and repeat this check. Then clear the session variable the unlock set, in a block of its own, copied on its own and not logged, since it only changes the shell:

```bash
unset BW_SESSION
```

## Part 5: The API organization's data controls

Source: ["Data controls in the OpenAI platform"](https://developers.openai.com/api/docs/guides/your-data): "data sent to the OpenAI API is not used to train or improve OpenAI models (unless you explicitly opt in to share data with us)"; "By default, abuse monitoring logs are generated for all API feature usage and retained for up to 30 days" (the sentence goes on to longer retention where the law requires it or to protect the services or others from harm); "the Responses API has a 30 day Application State retention period by default"; the settings are under **Settings → Organization → Data controls**. The API's "up to 30 days" meets criterion C6 of the AI provider evaluation (its decision 3, answered A: 30 days at most). "With an API key, usage follows your API organization's retention and data-sharing settings instead." ([Authentication](https://learn.chatgpt.com/docs/auth)), so these settings govern the Codex runs too.

> [!WARNING]
> The value **API call logging** must be set to is pending the operator's decision. Do not carry out this step until the operator has answered it and this guide names the value.

**Step 15. Name the organization, and check that no data is shared with OpenAI.** First the name: open **Organization settings** at <https://platform.openai.com/settings/organization/general>; under **Details**, if **Organization name** is not `russetleaf-cross-review` (the naming standard's `russetleaf-<tool>`), enter it and select **Save** (["How can I change my API platform's organization name?"](https://help.openai.com/en/articles/9106908-how-can-i-change-my-api-platforms-org-name)). Then open **Organization → Data controls** in the same settings (directly: <https://platform.openai.com/settings/organization/data-controls/data-retention>).

On the same page, the setting **API call logging** decides whether the API stores each request's completion: "If you omit `store`, the API uses the **API call logging** setting for your project in Data controls" ([Data controls in the OpenAI platform](https://developers.openai.com/api/docs/guides/your-data)). Its options, with what the API does when a request does not set `store`, are:

- **Enabled per call** ("default for new organizations"): not stored (`false`).
- **Enabled for all projects:** stored (`true`).
- **Enabled for selected projects:** stored for the selected projects, not for the others.
- **Disabled:** not stored (`false`), "even if you send `store: true`".

The page states no retention period for stored completions, against the AI provider evaluation's criterion C6 (30 days at most). A **Data Retention** tab appears only "Once your organization has been approved for data retention controls" (the same page); a new organization is not expected to see it.

Expected: **Organization name** shows `russetleaf-cross-review` after a reload. On **Data controls**, no setting that shares data with OpenAI, or opts in to training, is turned on; if one is, turn it off, and record its label here. **API call logging** shows the value the operator's answer sets. Record the page's settings as shown (the labels and their values), for the AI provider evaluation. **Not documented:** the page names the opt-in but not its control or label. This page is checked again every quarter, as the AI provider evaluation's rule on training requires.

## Part 6: Prepaid credits, with automatic reload off

Source: ["How can I set up prepaid billing?"](https://help.openai.com/en/articles/8264644-how-can-i-set-up-prepaid-billing): open the organization's billing overview (<https://platform.openai.com/account/billing>), "Select **Add payment details** and complete the payment-information step.", choose the first credit amount (a minimum of $5, $10 by default), and "Review **Use auto-reload** before confirming your purchase.": it is on by default during setup, and "Turn it off if you do not want automatic credit purchases." With it on, the page asks for a balance threshold, a restore-to balance and an optional monthly reload limit, so their absence shows it is off. The [Spend limits](https://developers.openai.com/api/docs/guides/spend-limits) page links the billing settings at <https://platform.openai.com/settings/organization/billing> instead; either may be the current page. With automatic reload off, the credits are a second stop behind the project's hard limit: requests fail with `credit_balance_exhausted` once they are spent ([Spend limits](https://developers.openai.com/api/docs/guides/spend-limits)).

**Step 16. Add the first credits, with automatic reload off.** At <https://platform.openai.com/account/billing> (or, if it does not open the billing page, <https://platform.openai.com/settings/organization/billing>), with the organization `russetleaf-cross-review` selected, select **Add payment details**, check that the address bar shows `platform.openai.com` or OpenAI's payment page, and fill in the card number, expiry, security code and billing address. For the credit amount, enter `20` ($20, the monthly limit the operator set as the spec's decision 22, answered A on 2027-01-02, reviewed after the pilot's first week). Turn off **Use auto-reload**, and check that no balance threshold or restore-to balance is asked for. Then confirm the purchase with the button at the bottom of the form, which becomes selectable once the card fields are filled and is expected to name the purchase or its amount.

Expected: the billing overview shows a credit balance of $20 (less any tax shown apart), and no automatic reload: no balance threshold or restore-to balance is set. **Not documented:** the article does not say how to turn automatic reload off after setup, nor how to check that it is off; if the overview shows it on, stop and report it. The labels of the payment fields and the confirm button are not documented; record the ones the screen shows.

## Part 7: The project, its hard spend limit and its key

Sources: ["Managing projects in the API platform"](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform): "Open the project selector and select **Create project**." "Enter a project name and complete any other fields shown." "Under **Data and Inference Residency**, select an available region."; then **Create**; for a key, the project's **API Keys**, **+ Create new secret key**, with the permissions **All**, **Restricted** ("Choose scopes for specific resources or endpoints, such as None, Read, or Write") or **Read only**; "Save the secret key securely. You can't view it again through your OpenAI account." [Spend limits](https://developers.openai.com/api/docs/guides/spend-limits): in **Project settings**, the **Limits** tab, in **Spend**, edit the spend limit, enter the monthly amount, turn on the hard limit, and save; "A project hard limit applies only to API traffic billed to that project."; "Reaching a project hard limit returns a `429` error with the `project_spend_limit_exceeded` code."; "Enforcement is not instantaneous, so recorded spend can slightly exceed the configured amount."

> [!WARNING]
> Whether to select **Enable per-request data residency**, and whether its pricing is accepted, are pending the operator's decision. Do not carry out this step until the operator has answered it and this guide says which to choose.

A **Global** project can also take a processing region per request: "To choose a processing region per request, leave the setting on **Global** and select **Enable per-request data residency**" "if available" ([Managing projects in the API platform](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)); each such request then goes to a regional hostname: "Use a key from that project with a supported regional API hostname for each request that needs regional processing." The article also says: "Review the pricing notice and the region before creating the project."

**Step 17. Create the project.** At <https://platform.openai.com/>, signed in as the organization's owner (the account that signed up), open the project selector at the top of the page and select **Create project**. Enter the name `rl-cross-review` (the naming standard's project at a supplier, the tool's name). Under **Data and Inference Residency**, the page may offer a **Global** project or a fixed region; choose **Global** where offered, otherwise the United States, and record the choice: a fixed regional project cannot be moved to another region later (the same article). Set **Enable per-request data residency** as the operator's answer says. Record the pricing notice as the form shows it, word for word, here. Then select **Create**.

Expected: the project selector shows `rl-cross-review`, selected. **Not documented:** the other fields the form may show, and the words of the pricing notice; leave the fields at their defaults and record them and the notice here.

**Step 18. Set the project's monthly hard spend limit.** With `rl-cross-review` selected, open **Project settings** (<https://platform.openai.com/settings/>), then the **Limits** tab (the help article's path is the organization settings, the project `rl-cross-review` selected there, then **Limits**; either leads to the same tab). In **Spend**, select **Edit spend limit**, enter `20` as the **Monthly spend limit** ($20, the spec's decision 22, the same amount as Step 16), turn on **Enforce a hard limit**, and select **Save**. In **Alert when spend reaches**, enter `15`, so the group gets mail before the limit stops the runs ("Set the Monthly spend limit and Alert when spend reaches values.", [Managing projects in the API platform](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform); of spend alerts, "They remain active when you add a hard spend limit", [Spend limits](https://developers.openai.com/api/docs/guides/spend-limits)).

Expected: **Spend** shows a monthly limit of $20 with the hard limit on. Reload the page: both are still set. Check that the page names `rl-cross-review`, not the organization's default project, before saving.

> [!WARNING]
> The key's owner, the tool's own user account or a service account of the project, is pending the operator's decision. Do not carry out this step until the operator has answered it and this guide names the owner to choose.

Sources for Step 19: ["Assign API key permissions"](https://help.openai.com/en/articles/8867743-assign-api-key-permissions): "To create a key, select + Create new secret key."; **All**, "Full permissions. This is the default."; **Restricted**, "Choose scopes for specific resources or endpoints."; "The available options depend on the resource and can include None, Read, Write, or request-specific permissions."; for a service account's key, "The key-creation dialog doesn’t show these permission controls for service account keys;" and "change their permissions afterward in the project’s API Keys settings."; and "To change an existing key’s permissions, select the edit icon next to it." The scope names come from the [permissions reference](https://developers.openai.com/api/docs/guides/rbac): "Responses API | Create responses | `Read`, `Write`" and "Model capabilities | Make requests to chat completions, audio, embeddings, and images | `Request`"; "If requesting with an API key within a project, we take the permissions assigned to the API key". The per-key spend limit is set in the same dialog: "Under **Monthly spend limit**, select **Set hard limit**." ([Spend limits](https://developers.openai.com/api/docs/guides/spend-limits)). The [Developer quickstart](https://developers.openai.com/api/docs/quickstart) calls the button "Create an API Key". None of these pages says who owns a key created in the dialog (the signed-in user or a service account), nor whether the dialog has a project selector.

**Step 19. Create the project key.** Open the organization settings with the project `rl-cross-review` selected, then **API Keys** (or go straight to <https://platform.openai.com/api-keys> and check that it names `rl-cross-review`), and select **+ Create new secret key** (on a narrow window, the **•••** menu beside **API keys**, then **Create new secret key**). OpenAI asks first for phone verification if no key was created before ("To create your first API key, you need a supported mobile number for phone verification.", [Developer quickstart](https://developers.openai.com/api/docs/quickstart)). If the dialog has an owner choice, choose the owner the operator's answer names. If it has a project selector, check that it shows `rl-cross-review`; if it shows another project, select `rl-cross-review` before going on. Enter the name `rl-cross-review-<YYYY>`, with the current year (`rl-cross-review-2027` in 2027), by the naming standard's rule for an API key; if a key of that name already exists, as after a compromise in the same year, add the next letter (`rl-cross-review-2027b`). The key's scopes are **Responses API** set to **Write** (`codex exec`), **Model capabilities** (which covers Chat Completions, the `direct` engine) set to **Request**, and every other scope set to **None**; where they are set depends on the owner:

- **If the owner is the tool's user account,** the dialog shows the permission controls: choose **Restricted** and set the scopes above. Under **Monthly spend limit**, select **Set hard limit** and enter `20`. Then select the button at the bottom right of the form that creates the key.
- **If the owner is a service account,** the dialog does not show the permission controls, and a key's default is **All**; the scopes are set at the end of Step 20, right after the key is stored. If the dialog shows **Monthly spend limit**, select **Set hard limit** and enter `20`. Then select the button at the bottom right of the form that creates the key.

When the key is shown, select its copy button. Keep the key's window open until Step 20 has stored the key: "You can't view it again through your OpenAI account."

Expected, for either owner: a dialog shows the new key once, with a copy button; for a user account's key, the dialog showed **Restricted** with the scopes above before the key was created, and for a service account's key, the end of Step 20 checks its scopes. **Not documented:** the key's name field, the label of the button that creates the key (record it here as the screen shows it), the owner choice and the project selector, whether the dialog shows the per-key spend limit for a service account's key, and whether Codex also lists models (the **List models** scope, **Read**); if the test run in Step 24 fails for a missing permission, edit the key's permissions to add the one the error names, record it here, and run it again.
**Step 20. Store the key in the GNOME keyring, in the operator's own terminal,** never in a coding agent's session. In a block of its own, so the key passes from the clipboard straight to the keyring and the clipboard is cleared:

```bash
wl-paste -n | secret-tool store --label='OpenAI rl-cross-review - api key' service rl-cross-review kind openai-api-key && echo "stored" || echo "NOT stored"
wl-copy --clear
```

Expected: `stored`. Then close the key's dialog at OpenAI. If it prints `NOT stored`, select the copy button beside the key again and repeat this step; if the key's window is already closed, delete the key under **API Keys** and create a new one from Step 19.

Then check the item, without printing the key:

```bash
secret-tool search --all service rl-cross-review kind openai-api-key 2>&1 | grep -E '^(label|attribute\.(service|kind)) = '
printf 'bytes: '; secret-tool lookup service rl-cross-review kind openai-api-key | wc -c
wl-paste -n 2>/dev/null | wc -c
```

Expected: `label = OpenAI rl-cross-review - api key`, `attribute.service = rl-cross-review` and `attribute.kind = openai-api-key`, each once; then `bytes:` with a number above 40; then `0`, the clipboard empty. The `search` shows only those lines, since the secret is printed on the line `secret = …`, which the filter drops, and the `lookup` is counted, never shown. The key is kept nowhere else: not in Bitwarden, a file or the shell's history; if it is lost, a new key is created from Step 19 and the old one deleted.

**Only if the key's owner is a service account** (Step 19), set the key's scopes now, before Step 21: open the organization settings with the project `rl-cross-review` selected, then **API Keys**, and select the edit icon next to `rl-cross-review-<YYYY>`. Under **Permissions**, choose **Restricted**, set **Responses API** to **Write**, **Model capabilities** to **Request** and every other scope to **None**, and save. Then reload **API Keys** and open the key's permissions again.

Expected: the key `rl-cross-review-<YYYY>` shows **Restricted**, with **Responses API** at **Write**, **Model capabilities** at **Request** and every other scope at **None**. **Not documented:** the label of the button that saves the permissions; record it here. If the key still shows **All**, do not go on to Step 21: stop and report it, since the key has full permissions until its scopes are set.

## Part 8: OpenAI's command-line client on the workstation

Sources: [Codex CLI](https://learn.chatgpt.com/docs/cli); the [openai/codex repository](https://github.com/openai/codex) (Apache-2.0): "Each GitHub Release contains many executables"; for Linux x86_64, `codex-x86_64-unknown-linux-musl.tar.gz`, "so you likely want to rename it to `codex` after extracting it"; the [release `rust-v0.180.0`](https://github.com/openai/codex/releases/tag/rust-v0.180.0), published on 2026-12-23, whose assets include `codex-x86_64-unknown-linux-musl.tar.gz`; [Authentication, Credential storage](https://learn.chatgpt.com/docs/auth): `cli_auth_credentials_store`, one of `file | keyring | auto | ephemeral`; `keyring` "stores credentials in your operating system credential store and fails if it is unavailable"; `auto` "uses the OS credential store when available, otherwise falls back to `auth.json`"; [Configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference): the rows `cli_auth_credentials_store` (`file | keyring | auto | ephemeral`) and `forced_login_method` (`chatgpt | api`), and "User-level configuration lives in `~/.codex/config.toml`."; [Environment variables](https://learn.chatgpt.com/docs/config-file/environment-variables), the `CODEX_HOME` row, the only page that puts the configuration under `CODEX_HOME`, so that the settings are read from `$CODEX_HOME/config.toml`: "Sets the root for Codex state, including config, auth, logs, sessions, skills, and standalone package metadata." and "If you set it, the directory must already exist.", which is why Step 22 creates the folder before any command sets it.

The workstation has no Node.js, so the npm package is not used; the release binary is installed root-owned at `/usr/local/bin/codex`, the only path `rl-cross-review`'s `codex` adapter runs, so that nothing running as the operator, a coding agent included, can replace it after its signature check (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-19-and-20), decision 20, answered A on 2027-01-01; the adapter refuses a binary at any other path, not owned by root, or writable by its group or others). OpenAI's install script (`curl -fsSL https://chatgpt.com/codex/install.sh | sh`) is not used, since it runs unreviewed code as the operator. The download uses `curl`, not the GitHub CLI, since the operator's own account holds no GitHub CLI sign-in ([agent merge gate setup guide](agent-merge-gate.md)).

**The version is pinned** to `rust-v0.180.0`, the release whose source `rl-cross-review`'s `codex` adapter and this guide were read against (the JSON events and their `usage` counts, the loading of project instructions, and the keyring entry's names). Changing the version is a production change: the new release's sources are read again for those points, and the adapter, its tests and this guide are updated in the same pull request.

**The binary's Sigstore signature is checked before it is installed** (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-13-to-18), decision 17, answered C on 2027-01-01), with `cosign`, which `scripts/workstation/setup-ubuntu.sh` installs at a pinned version. OpenAI's release workflow signs the binary in GitHub Actions with `cosign sign-blob` and writes its bundle beside it as `codex-x86_64-unknown-linux-musl.sigstore` ([`rust-release.yml`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/workflows/rust-release.yml) and its action [`linux-code-sign`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/actions/linux-code-sign/action.yml) at the tag). OpenAI documents no identity to check the signature against, so the guide pins the one read from that workflow and confirmed against the real bundle's certificate on 2027-01-01: the identity `https://github.com/openai/codex/.github/workflows/rust-release.yml@refs/tags/rust-v0.180.0` (the certificate's Subject Alternative Name) and the issuer `https://token.actions.githubusercontent.com` (GitHub Actions' token issuer, in the certificate's issuer extension; the action's `COSIGN_OIDC_ISSUER` setting, `https://oauth2.sigstore.dev/auth`, is not the issuer the certificate holds). Sigstore's page gives the command: `cosign verify-blob <file> --bundle artifact.sigstore.json --certificate-identity=name@example.com --certificate-oidc-issuer=https://accounts.example.com` ([Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/)). The action signs with `--new-bundle-format=false`, with the comment "Existing release consumers verify the v2 bundle format."; `cosign` 3.1.7 reads it with no flag (checked on 2027-01-01, where it also reports that flag as deprecated, so the step does not pass it). **Not documented:** neither Sigstore's [Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/) nor its `verify-blob` documentation mentions the output `Verified OK` or the flag `--new-bundle-format`; Step 21's expected output is what `cosign` 3.1.7 printed in the operator's run on 2027-01-01, and the step is run again at the hand-off. The install runs only if the check passes, so a changed asset, a changed workflow or a new version fails closed; at a version change the identity is read again from the workflow and a bundle, as part of the production change.

**Step 21. Check the release binary's signature, then install it.**

```bash
v='rust-v0.180.0'
a='codex-x86_64-unknown-linux-musl'
d="$(mktemp -d)"
curl -fsSL -o "${d}/${a}.tar.gz" "https://github.com/openai/codex/releases/download/${v}/${a}.tar.gz"
curl -fsSL -o "${d}/${a}.sigstore" "https://github.com/openai/codex/releases/download/${v}/${a}.sigstore"
tar -xzf "${d}/${a}.tar.gz" -C "${d}" "${a}"
cosign verify-blob --bundle "${d}/${a}.sigstore" --certificate-identity 'https://github.com/openai/codex/.github/workflows/rust-release.yml@refs/tags/rust-v0.180.0' --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' "${d}/${a}" && touch "${d}/verified"
ls "${d}"
```

Expected: `Verified OK`, then a list that includes `verified` beside `codex-x86_64-unknown-linux-musl`. Keep the terminal open: the next block uses its `d` and `a`.

- **If `cosign` prints an error instead of `Verified OK`** (such as `none of the expected identities matched what was in the certificate`, or `error verifying bundle`), the list has no `verified`. Stop and report the error, and do not run the next block: the download, the bundle or OpenAI's signing workflow differs from what this guide pins. Remove the download with `rm -rf "${d}"`.
- **If it reports `cosign: command not found`,** nothing is installed. Run the setup script again, which installs `cosign`. First check that the `russetleaf-docs` clone is on `main` and current:

    ```bash
    cd ~/GitHub/russetleaf-docs
    git branch --show-current
    git pull --ff-only
    ```

    Expected: `main`, then `Already up to date.` or a list of updated files. If the branch is not `main`, stop and report it: another session may have work in progress in the clone.

    Then run the script, in a block of its own; `sudo` asks for a YubiKey touch, then `[sudo] password for <user>`, the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/setup-ubuntu.sh
    ```

    Expected: the script ends with no line starting `ERROR`, its last section is `Done` with `The workstation is set up.`, and the prompt returns. Then open a new terminal, check with `command -v cosign` that it prints a path, and repeat this step from the start.
- **Screen may differ:** if `curl` reports `404`, the asset name has changed; check the [release page](https://github.com/openai/codex/releases/tag/rust-v0.180.0)'s **Assets** and stop.

Then install the verified binary root-owned, in a block of its own, in the same terminal; `sudo` asks for a YubiKey touch, then `[sudo] password for <user>`, the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`. The `test` installs nothing unless the check above passed:

```bash
test -e "${d}/verified" && sudo install -o root -g root -m 0755 "${d}/${a}" /usr/local/bin/codex
rm -rf "${d}"
```

Expected: the prompt returns with no output after the password. If it returns at once with no `sudo` prompt, the check did not pass and nothing was installed: stop and report it.

Then check the install, in the same terminal:

```bash
stat -c '%U:%G %a %n' /usr/local/bin/codex
command -v codex
codex --version
test -e ~/.codex && echo "~/.codex PRESENT" || echo "no ~/.codex"
```

Expected: `root:root 755 /usr/local/bin/codex`, then `/usr/local/bin/codex`, then `codex-cli 0.180.0`, then `no ~/.codex` or `~/.codex PRESENT`. If `command -v codex` prints another path, another `codex` earlier on the `PATH` would run in the steps below in place of the verified one: stop and report it. `codex --version` runs without `CODEX_HOME` set, so it may create the default `~/.codex`; the line records which, for Step 23's check. It holds no sign-in, since Codex is never signed in.

**Step 22. Create the Codex home, with no stored sign-in.**

```bash
h="${HOME}/.local/share/rl-cross-review/codex"
install -d -m 0700 "${HOME}/.local/share/rl-cross-review" "${h}"
printf 'cli_auth_credentials_store = "ephemeral"\nforced_login_method = "api"\n' > "${h}/config.toml"
cat "${h}/config.toml"
ls -la "${h}"
```

Expected: the file shows the two lines `cli_auth_credentials_store = "ephemeral"` ("`ephemeral` keeps credentials in memory only for the current process", [Authentication](https://learn.chatgpt.com/docs/auth)) and `forced_login_method = "api"` ("Only allow ChatGPT login or only allow API key login."; "If the active credentials don't match the configured restrictions, Codex logs the user out and exits.", the same page), and `~/.local/share/rl-cross-review/codex` holds only `config.toml`. `rl-cross-review`'s policy names the same folder as its `codex_home`, and its `codex` adapter also passes both settings on the command line, so a changed file cannot make Codex store the key or use a ChatGPT sign-in. Codex is never signed in with `codex login`: `rl-cross-review` reads the key from the keyring for each run and gives it to that run alone as `CODEX_API_KEY` ("set `CODEX_API_KEY` only for the Codex invocation that needs it", [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)).

## Part 9: Check that nothing is stored

**Step 23. Check the Codex home and the default folder.**

```bash
h="${HOME}/.local/share/rl-cross-review/codex"
stat -c '%U:%G %a %n' /usr/local/bin/codex
ls -la "${h}"
test -e "${h}/auth.json" && echo "auth.json PRESENT" || echo "no auth.json"
test -e "${HOME}/.codex" && echo "~/.codex PRESENT" || echo "no ~/.codex"
test -e "${HOME}/.codex/auth.json" && echo "~/.codex/auth.json PRESENT" || echo "no ~/.codex/auth.json"
echo "Codex keyring entries: $(secret-tool search --all service 'Codex Auth' 2>&1 >/dev/null | grep -c '^attribute\.service = Codex Auth$')"
```

Expected: `root:root 755 /usr/local/bin/codex` (anything else, stop: the binary the adapter runs has changed since Step 21); then `~/.local/share/rl-cross-review/codex` holds only `config.toml`, and `no auth.json`; then the same `~/.codex` line Step 21 printed (`no ~/.codex`, or `~/.codex PRESENT` if Step 21 printed it, which `codex --version` leaves and which holds no sign-in), then `no ~/.codex/auth.json`; then `Codex keyring entries: 0`. The count names the service Codex's source at `rust-v0.180.0` gives a stored sign-in, `Codex Auth` ([`storage.rs`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/login/src/auth/storage.rs)); it discards `secret-tool`'s standard output, where a label and a secret are printed, and counts only the `attribute.service` lines on standard error. If it prints `auth.json PRESENT` or a count above 0, a sign-in is stored: stop and report it. If it prints `~/.codex PRESENT` where Step 21 printed `no ~/.codex`, or `~/.codex/auth.json PRESENT`, a `codex` command ran without the prefix: stop and report it.

## Part 10: One test run

Source: [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode): with `--json`, "`stdout` becomes a JSON Lines (JSONL) stream"; "Event types include `thread.started`, `turn.started`, `turn.completed`, `turn.failed`, `item.*`, and `error`."; the page's example `turn.completed` event has a `usage` object with four counts, `input_tokens`, `cached_input_tokens`, `output_tokens` and `reasoning_output_tokens`, while the current release's source has a fifth, `cache_write_input_tokens`, so the documentation and the source differ ([`exec_events.rs` at `rust-v0.180.0`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/exec_events.rs)); "By default, `codex exec` runs in a read-only sandbox."; the same page documents the flag that lets `codex exec` run outside a Git repository, which Step 24 uses in an empty scratch folder; "Use `--ephemeral` when you don’t want to persist session rollout files to disk"; "To use a different API key for a single run, set `CODEX_API_KEY` inline". [Codex command-line reference](https://learn.chatgpt.com/codex/developer-commands?surface=cli), the `codex exec` row for `-m`, which Steps 24 and 25 use: "`--model, -m` | `string` | Override the configured model for this run."

`rl-cross-review`'s ledger reads the token counts from the `turn.completed` event and prices them at the API's rates (the spec's "The budget meter"). The `usage` object is always present: the client starts it at zeros and adds only the counts the service reports, so a run whose counts are not reported shows all zeros, not a missing `usage` ([`event_processor_with_jsonl_output.rs` at `rust-v0.180.0`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs)). This one run shows the counts, before the pilot. The key is read from the keyring into the one `codex` command's environment only, as `rl-cross-review` does, never exported to the shell.

**Step 24. Run one harmless prompt in an empty scratch folder.** It shows only the event types and the token counts, never the answer's content or the key:

```bash
h="${HOME}/.local/share/rl-cross-review/codex"
d="$(mktemp -d)"
cd "${d}" && CODEX_API_KEY="$(secret-tool lookup service rl-cross-review kind openai-api-key)" CODEX_HOME="${h}" codex exec --json --ephemeral --skip-git-repo-check -m gpt-6.2-sol 'Reply with the single word ok.' > "${d}/events.jsonl"; echo "exit: $?"
jq -r '.type' "${d}/events.jsonl" | sort | uniq -c
jq -c 'select(.type=="turn.completed") | .usage' "${d}/events.jsonl"
cd && rm -rf "${d}"
```

Expected:

- No warning that `bwrap` is missing or that a user namespace cannot be created. If Ubuntu 24.04 warns that the user namespace cannot be created ("On Ubuntu 24.04, Codex may still warn that it can’t create the needed user namespace after `bubblewrap` is installed.", [Sandboxing](https://learn.chatgpt.com/codex/sandboxing)), the AppArmor profile `bwrap-userns-restrict` that OpenAI's page gives is not loaded (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-13-to-18), decision 18, answered A on 2027-01-01: Ubuntu's profile, never turning the restriction off). `scripts/workstation/setup-ubuntu.sh` installs and loads it; if the warning shows, load it with the four commands below, each in a block of its own, in this order. The first `sudo` asks for a touch of the YubiKey, then `[sudo] password for <user>`, the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`; a later `sudo` in the same terminal may ask for both again once its cached sign-in has expired, with the same touch and the same password. First, refresh the package lists:

    ```bash
    sudo apt update
    ```

    Expected: `Reading package lists... Done` and no error.

    Then install the profiles; `sudo` may ask for the touch and the password as above, and `apt` may ask `Do you want to continue? [Y/n]`, answered `Y`:

    ```bash
    sudo apt install apparmor-profiles apparmor-utils
    ```

    Expected: `apt` ends without an error, and the two packages are installed or already the newest version.

    Then copy the profile; `sudo` may ask for the touch and the password as above:

    ```bash
    sudo install -m 0644 /usr/share/apparmor/extra-profiles/bwrap-userns-restrict /etc/apparmor.d/bwrap-userns-restrict
    ```

    Expected: no output, and the command returns to the prompt.

    Then load it; `sudo` may ask for the touch and the password as above:

    ```bash
    sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict
    ```

    Expected: no output; "`apparmor_parser -r` loads the profile into the kernel without a reboot." ([Sandboxing](https://learn.chatgpt.com/codex/sandboxing)). Then run Step 24 again. If the warning is still shown, stop and report it: OpenAI's next step on that page, turning `kernel.apparmor_restrict_unprivileged_userns` off, turns the restriction off for every program and is not part of decision 18's answer.

- `exit: 0`.
- A count of event types that includes `thread.started`, `turn.started`, one or more `item.completed` (or other `item.*`) and `1 turn.completed`, with no `turn.failed` and no `error`.
- Then one line of token counts with five keys, `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens`, `output_tokens` and `reasoning_output_tokens`, in which `input_tokens` and `output_tokens` are above 0; `input_tokens` is in the thousands, since it includes Codex's own system prompt. All zeros means the counts are not reported: see "If something goes wrong". An `error` or `turn.failed` that speaks of authentication means the key was not found or not accepted: check Step 20's item, and stop and report it. One that speaks of a missing permission or scope: see Step 19. One that says the model needs a verified organization: stop and report it, since OpenAI's organization verification asks for a government ID, and "individuals can verify only one account or organization" ([API Organization Verification](https://help.openai.com/articles/10910291-api-organization-verification)), which is the operator's decision.

**Step 25. Read the model the run asks for.** No JSON event names the model, so run the same prompt once without `--json` and keep only the `model:` line of the header that Codex prints on standard error:

```bash
h="${HOME}/.local/share/rl-cross-review/codex"
d="$(mktemp -d)"
cd "${d}" && CODEX_API_KEY="$(secret-tool lookup service rl-cross-review kind openai-api-key)" CODEX_HOME="${h}" codex exec --ephemeral --skip-git-repo-check -m gpt-6.2-sol 'Reply with the single word ok.' 2>&1 >/dev/null | grep -m1 '^model:'
cd && rm -rf "${d}"
```

Expected: one line such as `model: gpt-6.2-sol`. It names the model Codex requested, not proof of which model answered; record it with the result. **Not documented:** OpenAI's pages do not describe the header's `model:` line; if the header has no such line, record the header's lines (never the answer's content) here. Record too whether anything in the two runs' output names the model that answered: an event field, a line on standard error, or the session's record. Then, at <https://platform.openai.com/analytics/usage> (the API platform's **Analytics**, then **Usage**, for the current project), with the project `rl-cross-review` selected, use **Group by** and choose **Model**, and record which model the two runs' use is shown under (["Usage dashboard"](https://help.openai.com/en/articles/10478918): "Use Group by to organize usage by categories such as Project, User, or Model, where available."; the organization's owner may open it).

- **If nothing names the model that answered,** record that result as it is: under the spec's rule every Codex run is then `unconfirmed-model` and none counts in the pilot's tally (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-13-to-18), decision 15, answered A on 2027-01-01: the rule stays until this test run). The operator's condition on that answer applies: the follow-up decision brief proposes how Codex runs are brought into conformance with NIST SP 800-53 Rev. 5 AU-3's "Source of the event", with options such as Codex's session record, the project's use by model on the API platform, the HTTP adapter's `direct` engine (whose response names its `model`), or a record that states "requested: gpt-6.2-sol; answered: not reported by the provider" as a controlled deviation.

The two runs are billed to the project: at <https://platform.openai.com/analytics/usage>, with `rl-cross-review` selected, the month's spend shows a few cents, well under the $20 limit, and the billing overview's credit balance is a few cents below Step 16's. The result (the event counts, the token counts, the requested model, whether anything names the model that answered, and the spend shown) is recorded in the `rl-cross-review` spec's test-run task, through a pull request.

## Checks

- [ ] The group `russetleaf-cross-review-openai@russetleaf.dev` receives outside mail under its label, not in **Spam**.
- [ ] `OpenAI rl-cross-review - login` is found once, with **Username**, **Password**, **Website (URI)** and **Notes** filled.
- [ ] Sign-ins with `yubikey-primary` alone and `yubikey-backup` alone each ask for the key and succeed.
- [ ] A password sign-in (**Try another method**) asks for the security key.
- [ ] The API platform asks for the security key at sign-in.
- [ ] **Organization → Data controls** shares no data with OpenAI, **API call logging** shows the value the operator's answer sets, and the settings are recorded.
- [ ] The billing overview shows the first credits and automatic reload off.
- [ ] The project `rl-cross-review` exists, and its **Limits** show a $20 monthly spend limit with **Enforce a hard limit** on.
- [ ] The keyring holds one item `OpenAI rl-cross-review - api key` with the attributes `service rl-cross-review` and `kind openai-api-key`, the key is in no other place, and the clipboard is empty.
- [ ] The key `rl-cross-review-<YYYY>` shows **Restricted**, with **Responses API** at **Write**, **Model capabilities** at **Request** and every other scope at **None**.
- [ ] Step 21's `cosign verify-blob` printed `Verified OK` before the binary was installed, and `codex --version` prints `codex-cli 0.180.0`.
- [ ] `~/.local/share/rl-cross-review/codex` holds only `config.toml`, with `cli_auth_credentials_store = "ephemeral"` and `forced_login_method = "api"`, neither it nor `~/.codex` holds an `auth.json`, and the keyring holds no `Codex Auth` entry.
- [ ] The test run ends with one `turn.completed` event whose `usage` has `input_tokens` and `output_tokens` above 0, with no warning about user namespaces, and the requested model, whether anything names the model that answered, and the spend shown are recorded.

## If something goes wrong

- **The test run's `usage` is all zeros:** stop; `usage` is always present, so zeros mean the API run does not report the counts through Codex, and the budget meter cannot price it. Record it in the spec's test-run task; the HTTP adapter's `direct` engine reads the API's own `usage` and stays available.
- **A run fails with `project_spend_limit_exceeded`, `api_key_spend_limit_exceeded` or `credit_balance_exhausted`:** the hard limit or the credits are spent. `rl-cross-review` records the run as skipped by the budget (the spec's decision 8); the limit resets with the next monthly cycle, and a higher limit or more credits is the operator's decision.
- **A sign-in succeeds without a security key (Step 14):** remove the passkeys and MFA methods, register them again from Step 11, and repeat Step 14. If it still succeeds without a key, stop: the account does not meet the project's rule of a security key on every account, which is a departure for the operator.
- **`auth.json` or a `Codex Auth` keyring entry is present (Step 23):** a `codex login` ran or the configuration changed: remove it with `CODEX_HOME="${HOME}/.local/share/rl-cross-review/codex" codex logout` ("For stored authentication, run `codex logout` to clear the current credentials.", [Authentication](https://learn.chatgpt.com/docs/auth)), check `~/.local/share/rl-cross-review/codex/config.toml` against Step 22, and run Step 23 again.
- **The key may have leaked** (the keyring read by something other than `rl-cross-review`, the key seen in a file, a history or a session, or spend on the project's usage page that `rl-cross-review`'s ledger does not show): follow the [`rl-cross-review` credential compromise runbook](../../runbooks/rl-cross-review-key-compromise.md).
- **Both YubiKeys are lost:** the one recovery is OpenAI Support's one-time recovery by email to the group (Part 4); if it is refused or already used, delete the project's key, and create a new account from Part 2 with a new group.

## Where the screen may differ from the documentation

1. **Sign-up (Step 9):** no OpenAI page documents the email sign-up screens; whether a password is asked, and their order, is unknown.
2. **Security section name (Steps 11 to 13):** **Security** on the passkeys page, **Security and login** on the MFA page, and **Security keys & passkeys** in one sentence of the passkeys page.
3. **YubiKey as a passkey (Steps 11 and 12):** the passkeys page says a passkey can be stored on "a security key, such as a YubiKey", with no separate hardware-key flow; Firefox's prompt labels are not documented by OpenAI.
4. **Authenticator first (Step 11):** whether one is required before a passkey works as MFA is not documented; if it is, the guide stops there for the operator's decision.
5. **Passkey names (Steps 11 and 12):** not documented whether a passkey can be named.
6. **MFA on (Step 13):** whether registering a passkey turns MFA on, and the control's label, are not documented.
7. **Password sign-in (Step 14):** **Try another method** is documented only as the way into the one-time email recovery, not as the way to choose the password.
8. **Recovery (Part 4):** no recovery codes are documented outside Advanced Account Security, whose own steps and recovery key are not documented on the page read; the one-time email recovery is available only once, after OpenAI Support approves it.
9. **Data controls (Step 15):** the page names the opt-in to share data but not its control, and states no retention period for completions stored under **API call logging**.
10. **Billing (Step 16):** the payment fields and the confirm button are not documented, nor how to check automatic reload after setup; two pages give different billing URLs.
11. **Project form (Step 17):** fields other than the name and **Data and Inference Residency** are not documented, whether **Global** and **Enable per-request data residency** are offered depends on the organization, and the words of the pricing notice are not documented.
12. **Spend limit (Step 18):** the spend-limits page reaches **Limits** from **Project settings**, the help article from the organization settings with the project selected.
13. **Key dialog (Step 19):** the scope tree under **Restricted**, the name field, the owner choice, the project selector and the create button's label are not documented; the quickstart calls the button "Create an API Key".
14. **Release asset names and the signing identity (Step 21):** the archive's name is from the repository's README and the assets of `rust-v0.180.0`, the bundle's from the release workflow; the certificate identity and issuer are read from the workflow and the bundle's certificate, not from OpenAI's documentation; a later release may change any of them. `Verified OK` is not documented by Sigstore; it is what `cosign` 3.1.7 printed on 2027-01-01.
15. **The files in `~/.local/share/rl-cross-review/codex` (Step 23) and the keyring service `Codex Auth`:** taken from the CLI's source, not its documentation.
16. **Phone verification (Step 19):** OpenAI asks for a mobile number before the first API key; a number already used for other OpenAI accounts may be refused.
17. **The requested model (Step 25):** the `model:` line of the header `codex exec` prints on standard error is not documented.

## References

- GNOME: ["`secret-tool` manual page"](https://manpages.ubuntu.com/manpages/noble/man1/secret-tool.1.html) and ["`secret-tool.c` at 0.21.4"](https://raw.githubusercontent.com/GNOME/libsecret/0.21.4/tool/secret-tool.c) (the store form, standard input, attributes on standard error), checked 2027-01-02
- Google: ["Create a group in your organization"](https://knowledge.workspace.google.com/admin/groups/create-a-group-in-your-organization), checked 2027-01-02
- Google: ["Create rules to filter your emails"](https://support.google.com/mail/answer/6579), checked 2027-01-02
- Google: ["Group settings reference"](https://support.google.com/a/users/answer/9303222) (**Posting policies**), checked 2027-01-02
- Google: ["Set organization-wide policies for using groups"](https://knowledge.workspace.google.com/admin/groups/set-organization-wide-policies-for-using-groups) (**Sharing settings**, incoming email from outside the organization), checked 2027-01-02
- OpenAI: ["Authentication"](https://learn.chatgpt.com/docs/auth) (credential storage, `codex login`, `codex logout`, `codex login status`), checked 2027-01-02
- OpenAI: ["Codex CLI"](https://learn.chatgpt.com/docs/cli), checked 2027-01-02
- OpenAI: ["Codex command-line reference"](https://learn.chatgpt.com/codex/developer-commands?surface=cli) (`codex exec`'s `--model, -m`), checked 2027-01-02
- OpenAI: ["Configuration reference"](https://learn.chatgpt.com/docs/config-file/config-reference) (`cli_auth_credentials_store`, `forced_login_method`, user-level configuration in `~/.codex/config.toml`), checked 2027-01-02
- OpenAI: ["Environment variables"](https://learn.chatgpt.com/docs/config-file/environment-variables) (`CODEX_HOME`, `CODEX_API_KEY`), checked 2027-01-02
- OpenAI: ["Codex auth storage source"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/login/src/auth/storage.rs) (the file `codex-rs/login/src/auth/storage.rs` at `rust-v0.180.0`; the keyring entry's service and account names), checked 2027-01-02
- OpenAI: ["Non-interactive mode"](https://learn.chatgpt.com/docs/non-interactive-mode) (`codex exec --json`, the `turn.completed` event), checked 2027-01-02
- OpenAI: ["Sandboxing"](https://learn.chatgpt.com/codex/sandboxing) (`bubblewrap` on Linux, the bundled helper, the Ubuntu 24.04 AppArmor profile), checked 2027-01-02
- OpenAI: ["Codex release workflow"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/workflows/rust-release.yml) and ["Linux code signing action"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/actions/linux-code-sign/action.yml) (the files at `rust-v0.180.0`; `cosign sign-blob` in GitHub Actions, the bundle's name, `--new-bundle-format=false`), checked 2027-01-02
- Sigstore: ["Verifying signatures"](https://docs.sigstore.dev/cosign/verifying/verify/) (`cosign verify-blob` with `--bundle`, `--certificate-identity` and `--certificate-oidc-issuer`), checked 2027-01-02
- OpenAI: ["Codex exec events source"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/exec_events.rs) (the file `codex-rs/exec/src/exec_events.rs` at `rust-v0.180.0`; the five `usage` keys, no event naming the model), checked 2027-01-02
- OpenAI: ["Codex exec JSON output source"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs) (the file `codex-rs/exec/src/event_processor_with_jsonl_output.rs` at `rust-v0.180.0`; `usage` starts at zeros), checked 2027-01-02
- OpenAI: ["Codex"](https://github.com/openai/codex), the repository's README (installation, license), checked 2027-01-02
- OpenAI: ["Codex release rust-v0.180.0"](https://github.com/openai/codex/releases/tag/rust-v0.180.0) (the pinned release and its assets), checked 2027-01-02
- OpenAI: ["Data controls in the OpenAI platform"](https://developers.openai.com/api/docs/guides/your-data) (no training by default, retention up to 30 days, **Settings → Organization → Data controls**, **API call logging**), checked 2027-01-02
- OpenAI: ["Developer quickstart"](https://developers.openai.com/api/docs/quickstart) (phone verification before the first key), checked 2027-01-02
- OpenAI: ["Permissions"](https://developers.openai.com/api/docs/guides/rbac) (the key scopes **Responses API** and **Model capabilities**), checked 2027-01-02
- OpenAI: ["Spend limits"](https://developers.openai.com/api/docs/guides/spend-limits) (the project's monthly hard limit), checked 2027-01-02
- OpenAI Help Center: ["Assign API key permissions"](https://help.openai.com/en/articles/8867743-assign-api-key-permissions) (the key dialog, **All** and **Restricted**, service account keys), checked 2027-01-02
- OpenAI Help Center: ["API Organization Verification"](https://help.openai.com/articles/10910291-api-organization-verification), checked 2027-01-02
- OpenAI Help Center: ["How can I change my API platform's organization name?"](https://help.openai.com/en/articles/9106908-how-can-i-change-my-api-platforms-org-name), checked 2027-01-02
- OpenAI Help Center: ["How can I set up prepaid billing?"](https://help.openai.com/en/articles/8264644-how-can-i-set-up-prepaid-billing) (credits and automatic reload), checked 2027-01-02
- OpenAI Help Center: ["Managing multi-factor authentication (MFA)"](https://help.openai.com/en/articles/7967234), checked 2027-01-02
- OpenAI Help Center: ["Managing projects in the API platform"](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform) (projects and project keys, per-request data residency, **Alert when spend reaches**), checked 2027-01-02
- OpenAI Help Center: ["Passkeys to secure your OpenAI account"](https://help.openai.com/en/articles/20001039-passkeys-to-secure-your-openai-account), checked 2027-01-02
- OpenAI Help Center: ["Usage dashboard"](https://help.openai.com/en/articles/10478918) (**Analytics → Usage**, **Group by**), checked 2027-01-02
- OpenAI Help Center: ["Phone-only signups"](https://help.openai.com/en/articles/10388702) (MFA after an email address is linked), checked 2027-01-02
- OpenAI Help Center: ["What does phone verification look like?"](https://help.openai.com/en/articles/8983040), checked 2027-01-02
