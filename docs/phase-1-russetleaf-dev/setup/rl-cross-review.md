# Setup guide: the ChatGPT account for rl-cross-review

The step-by-step procedure for the ChatGPT account that `rl-cross-review`, the project's provider-neutral second verifier, uses through its `codex` adapter, as the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md)'s decision 5 sets out (a ChatGPT Plus sign-in on an account of its own): a new account used by `rl-cross-review` only, with its own email group, signed in with both YubiKeys, on the Plus plan ($20 a month), with model training turned off, no credits bought and automatic reload off, and the Codex CLI on the workstation keeping its sign-in in the GNOME keyring rather than in a file. It ends with one test run that shows whether a run under the sign-in reports its token counts, which the spec's budget meter needs. Use it to set up the account before `rl-cross-review`'s pilot, and again for a new sign-in after a suspected leak ([`rl-cross-review` credential compromise runbook](../../runbooks/rl-cross-review-key-compromise.md)).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

The names come from the [naming standard](../../standards/naming.md#google-workspace): the account's email is the internal Google group `russetleaf-cross-review-openai@russetleaf.dev`, an internal group name like `russetleaf-platform-admin@russetleaf.dev`, and its sign-in is the Bitwarden item `OpenAI rl-cross-review - login`. The Codex CLI keeps this account's files in a Codex home folder of its own, `~/.local/share/rl-cross-review/codex`, never the default `~/.codex`, so this sign-in is kept apart from any other Codex sign-in on the workstation; every `codex` command after Step 18's `codex --version` sets `CODEX_HOME` to that folder on its own line, so no block depends on another.

## Before starting

Have these ready:

- **Both YubiKeys**, `yubikey-primary` and `yubikey-backup`, with their FIDO2 PINs in the Bitwarden item `YubiKeys - PINs`.
- **The operator's phone,** a mobile number: OpenAI may ask for phone verification when the Codex CLI signs in with a ChatGPT account, by SMS or WhatsApp only. OpenAI's page says "Landlines, VoIP numbers, Google Voice numbers, and premium numbers aren't supported" and "Email or an authenticator app does not replace this required phone-verification step." ([What does phone verification look like?](https://help.openai.com/en/articles/8983040)).
- **A payment card** for the Plus plan, entered only on OpenAI's checkout page.
- **The Google Workspace super administrator account**, `<name>-admin@russetleaf.dev`, with its Bitwarden item `Google Workspace russetleaf - super admin login`, to create the group.
- **The Bitwarden desktop app**, signed in to the project's account, and the Bitwarden CLI with its data folder `~/.config/Bitwarden CLI RussetLeaf` ([Bitwarden on the workstation setup guide](workstation-bitwarden.md)).
- **The workstation's Firefox**, with no ChatGPT session signed in (Step 2 checks it).

About 45 minutes of the operator's time.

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
command -v xdg-dbus-proxy || echo "xdg-dbus-proxy: not installed"
env | grep -E '^(CODEX_API_KEY|OPENAI_API_KEY|CODEX_HOME)=' | cut -d= -f1 | grep . || echo "no Codex variables set"
```

Expected: `codex: not installed`, `ls: cannot access '/home/<user>/.codex': No such file or directory`, `ls: cannot access '/home/<user>/.local/share/rl-cross-review/codex': No such file or directory`, `no ~/.local/bin/codex`, `ls: cannot access '/usr/local/bin/codex': No such file or directory`, the line `/home/<user>/.local/bin`, `Secret Service: running`, `/usr/bin/bwrap`, `cosign: installed`, `/usr/bin/xdg-dbus-proxy`, and `no Codex variables set`.

- **If `~/.codex` or `~/.local/share/rl-cross-review/codex` exists, or `codex` is installed (at `/usr/local/bin/codex`, in `~/.local/bin` or anywhere on the `PATH`),** stop: an earlier sign-in may have left an `auth.json` ("If you use file-based storage, treat `~/.codex/auth.json` like a password: it contains access tokens.", [Authentication](https://learn.chatgpt.com/docs/auth)), and this sign-in must be kept apart from any other. Report it before going on.
- **If the Secret Service is not running,** stop: the `keyring` store of Step 19 "fails if it is unavailable".
- **If a variable name is printed,** stop: a `CODEX_HOME` or `CODEX_API_KEY` already set in the operator's shell would change which folder or credentials Codex uses (`CODEX_HOME` "Sets the root for Codex state, including config, auth, logs, sessions, skills, and standalone package metadata.", and `CODEX_API_KEY` "Provides an API key to a non-interactive Codex process.", [Environment variables](https://learn.chatgpt.com/docs/config-file/environment-variables)). `OPENAI_API_KEY` is checked because the project's other tools may set it, not because that page lists it for Codex: an OpenAI key in the operator's shell is found and reported either way. This guide sets `CODEX_HOME` only as a prefix of each `codex` command, never in the shell.
- **If it prints `cosign: not installed` or `xdg-dbus-proxy: not installed`,** run the setup script again, which installs `cosign` for Step 18's signature check, `xdg-dbus-proxy`, which `rl-cross-review` uses to filter the session bus it passes to Codex to the Secret Service (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-19-and-20), decision 19), and `bubblewrap` with its AppArmor profile, for Step 22. First check that the `russetleaf-docs` clone is on `main` and current:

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

    Expected: the script ends with no line starting `ERROR`, its last section is `Done` with `The workstation is set up.`, and the prompt returns. Then open a new terminal, so the shell finds `cosign`, and repeat this step: it prints `cosign: installed` and `/usr/bin/xdg-dbus-proxy`.
- **If it prints `bwrap: not installed`,** install `bubblewrap`, which OpenAI's page recommends for Codex's sandbox on Linux ("On **Linux and WSL2**, install `bubblewrap` with your package manager first:"; without it, "Codex falls back to a bundled helper", which "requires support for unprivileged user namespace creation", [Sandboxing](https://learn.chatgpt.com/codex/sandboxing)), in a block of its own; `sudo` asks for a YubiKey touch, then `[sudo] password for <user>`, the workstation login password from the Bitwarden item `rl-onprem-ws01 - login`, and `apt` may then ask `Do you want to continue? [Y/n]`, answered `Y`:

    ```bash
    sudo apt install bubblewrap
    ```

**Step 2. Check that no ChatGPT account is signed in, and that the account does not exist yet.** Open <https://chatgpt.com/> in Firefox.

Expected: the page offers **Log in** and **Sign up**. If it shows a signed-in account, sign out (profile menu, **Log out**). In the Bitwarden desktop app, with the project's account shown (the Workspace address, at the top right or bottom left, depending on the app's version), search for `OpenAI rl-cross-review - login`: no item is found. If one is, stop: the account may already exist.

## Part 2: The account's email group

Sources: the [Google Workspace setup guide, Part 4](google-workspace.md#part-4-groups), whose steps for a group are copied here, and Google's [group settings reference](https://support.google.com/a/users/answer/9303222). The group keeps the account's mail, its verification codes and its recovery mail out of any one person's mailbox, as every address a service sends important mail to is a group ([naming standard](../../standards/naming.md#google-workspace)).

**Step 3. Check that groups may receive outside mail (read-only).** Sign in to the Admin console at <https://admin.google.com/> as `<name>-admin@russetleaf.dev` (the sign-in page asks for the password, from the Bitwarden item `Google Workspace russetleaf - super admin login`, then a YubiKey touch). Go to **Menu → Apps → Google Workspace → Groups for Business → Sharing settings**.

Expected: "Group owners can allow incoming email from outside the organization" is selected. If it is not, stop: OpenAI's mail could not reach the group. Change nothing on this page.

**Step 4. Create the group.** In the same Admin console session, go to **Menu → Directory → Groups → Create group**. Enter:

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

Sources: ["Passkeys to secure your OpenAI account"](https://help.openai.com/en/articles/20001039-passkeys-to-secure-your-openai-account) ("If your account does not have an email address, Security keys & passkeys will not appear in Security settings"); [phone-only signups](https://help.openai.com/en/articles/10388702). **Not documented:** no OpenAI help page gives a step-by-step sign-up with an email address; the labels below are the ones the screen is expected to show, and the ones it does show are recorded here.

**Step 8. Generate the password in a new Bitwarden item.** In the Bitwarden desktop app, with the project's account shown, create a **Login** item. **Not documented:** Bitwarden's help pages do not name the item's fields; recent versions show **Item name** and **Website (URI)**, and the password generator is opened from the new item's **Password** field.

- **Item name:** `OpenAI rl-cross-review - login`
- **Username:** `russetleaf-cross-review-openai@russetleaf.dev`
- **Password:** from the generator in this field, an [account password](account-sign-in.md#generated-passwords-and-passphrases) with these settings: **Password**, **Length** 24; **A-Z**, **a-z**, **0-9** and **!@#$%^&\*** on; **Minimum numbers** 1, **Minimum special** 1 (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`)
- **Website (URI):** `https://chatgpt.com/`
- **Collection:** none (the project's own vault)

Select **Save**.

Expected: the item is listed under its name, with **Username**, **Password** and **Website (URI)** filled.

**Step 9. Sign up with the email address and password.** At <https://chatgpt.com/>, select **Sign up**. Sign up with the email address, not with **Continue with Google** or a phone number: enter `russetleaf-cross-review-openai@russetleaf.dev`, copied from the item's **Username**, and select **Continue**; when the page asks for a password, paste it, copied from the item's **Password** (check first that the address bar shows `auth.openai.com` or `chatgpt.com`). OpenAI emails a verification code or link to the address, from `noreply@openai.com`: open it from the Workspace mailbox, under the label `russetleaf-cross-review-openai`, and enter the code, or follow the link. Enter the name `rl-cross-review` when asked and, when the form asks for a birth date, the operator's own, as the account holder. If the page offers a phone number in place of the email, do not use it: an account with no email address cannot add security keys.

Expected: ChatGPT opens signed in, on the Free plan. **Screen may differ:** the order of the email, password and verification screens, and whether a password is asked at all (OpenAI may offer a code-only sign-in), are not documented. If no password is asked, record that in the item's **Notes** and in this guide.

**Step 10. Check the Bitwarden item.** In a terminal, first check the CLI:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
```

Expected: `project vault: yes`, then `Bitwarden unlocked`. On `project vault: NO`, stop. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, copied on its own and not logged, since it sets a variable the next block uses; `bw unlock` asks `Master password:`, the Bitwarden master password of the project's account, typed from memory:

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

Then check that the item works, with a password sign-in: at <https://chatgpt.com/>, sign out (profile menu, **Log out**), then select **Log in** and sign in with the item's **Username** and **Password**, each copied from the item.

Expected: ChatGPT opens signed in. If no password was set in Step 9, this is recorded in the item's **Notes**; skip this sign-in.

## Part 4: Two-step verification with both YubiKeys

Sources: ["Passkeys to secure your OpenAI account"](https://help.openai.com/en/articles/20001039-passkeys-to-secure-your-openai-account): "Sign in to ChatGPT, then go to **Settings > Security**. Under **Passkeys**, select **Add passkey** and follow the on-screen instructions", and a passkey can be used to "Verify your identity as a multi-factor authentication (MFA) method"; [Managing multi-factor authentication (MFA)](https://help.openai.com/en/articles/7967234): the methods are an authenticator app, push notifications, a text message, and a passkey, reached from <https://chatgpt.com/#settings/Security>, **Security and login**, then **Multi-factor authentication (MFA)**.

**Screen may differ:** the two pages name the section differently (**Security** on one, **Security and login** on the other); follow what the screen shows. Neither page says whether an authenticator app must be set up before a passkey counts as the second factor, whether a passkey can be named, or whether a YubiKey is accepted as a passkey under that button (the passkey page mentions a "hardware key touch" and YubiKeys, with no separate flow). No recovery codes are documented for an account without Advanced Account Security; if both keys are lost, the one recovery path is a one-time recovery by email to the account's address (the group), available only once, after OpenAI Support approves it ([MFA page](https://help.openai.com/en/articles/7967234)).

**Step 11. Register `yubikey-primary`.** Plug in only `yubikey-primary`. In ChatGPT, open the profile menu, **Settings**, then **Security** (directly: <https://chatgpt.com/#settings/Security>). Under **Passkeys**, select **Add passkey**. When Firefox asks where to save the passkey, choose the security key (**Not documented:** Firefox's label, typically "Use a security key" or "USB security key"), enter the key's FIDO2 PIN from the Bitwarden item `YubiKeys - PINs` when asked, and touch the key. If the screen asks for a name, enter `yubikey-primary`.

Expected: **Passkeys** lists one passkey. If OpenAI does not take the security key (the screen requires an authenticator app, a text message or push notifications first, or refuses the YubiKey), stop, change nothing more, and tell the agent: an account without a security key as its second factor is a departure from the project's rule of a security key on every account, and the operator decides it.

**Step 12. Register `yubikey-backup`.** Unplug `yubikey-primary` and plug in `yubikey-backup`. At <https://chatgpt.com/#settings/Security>, under **Passkeys**, select **Add passkey** again, with the same prompts (the PIN for `yubikey-backup` from `YubiKeys - PINs`, then a touch), named `yubikey-backup` if the screen asks.

Expected: **Passkeys** lists two passkeys.

**Step 13. Turn on the security key as the second factor.** At <https://chatgpt.com/#settings/Security>, under **Multi-factor authentication (MFA)**, select **Passkey** and follow the screen. If the MFA flow asks for a key, register each key again as in Steps 11 and 12 (one at a time, `yubikey-primary` first).

Expected: the MFA section shows passkey MFA as on. **Not documented:** whether registering a passkey already turns it on as MFA, and the control's label; the MFA page says only "MFA will be active the next time you sign in". Record what the screen shows.

**Step 14. Sign in with each key.** Sign out (profile menu, **Log out**). With only `yubikey-primary` plugged in, at <https://chatgpt.com/> select **Log in**, enter `russetleaf-cross-review-openai@russetleaf.dev` from the item, then (if asked) the password from the item, then the key's PIN from `YubiKeys - PINs` and a touch. Sign out again (profile menu, **Log out**), unplug it, plug in only `yubikey-backup`, and repeat.

Expected: both sign-ins reach ChatGPT, each asking for the security key. If a sign-in succeeds without asking for a key, or offers an emailed code in its place, stop and report it: the key is then not the required factor.

Then check the password sign-in. Sign out again (profile menu, **Log out**), and with only `yubikey-primary` plugged in, select **Log in**, enter the address, choose **Try another method** and then the password, and enter the password from the item.

Expected: the page then asks for the security key (the PIN from `YubiKeys - PINs`, then a touch). If the password alone signs in, stop: MFA is not on.

Add to the item's **Notes** the line `Passkeys: yubikey-primary, yubikey-backup (<date>)`, with the date in ISO format, and select **Save**.

## Part 5: Model training off

Source: ["Data controls in ChatGPT"](https://help.openai.com/en/articles/7730893-data-controls-faq): "Open your profile menu." "Select **Settings**." "Select **Data controls**." "Turn off **Improve the model for everyone**."; the operator "can review or change your model-training preference in ChatGPT on the web", and the setting "applies to your account across web and mobile devices." The setting also governs Codex: "When you use Codex with a personal ChatGPT account, your ChatGPT model-training preference applies to your Codex conversations." (["How your data is used to improve model performance"](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance)).

**Step 15. Turn off "Improve the model for everyone".** Open the profile menu, **Settings**, **Data controls**. Turn off **Improve the model for everyone**.

Expected: the switch shows off (the page's screenshot: "The "Improve the model for everyone" switch is off in "Data controls"."). Close **Settings**, reload <https://chatgpt.com/>, and open **Settings → Data controls** again: the switch is still off. **Screen may differ:** the help page names no save button; the switch saves when changed. If the screen shows a separate Codex setting, turn it off too and record its label here. This setting is checked again every quarter, as the AI provider evaluation's rule on training requires.

## Part 6: The paid plan

Source: [What is ChatGPT Plus?](https://help.openai.com/en/articles/6950777): "Select your profile icon, then "Upgrade Plan."" "Select "Get Plus."", $20 a month, billed monthly; [ChatGPT pricing](https://chatgpt.com/pricing): "$20" "/ month", button **Get Plus**.

**Step 16. Buy Plus.** Open the profile menu and select **Upgrade Plan**, then **Get Plus**. On the checkout page, check that the address bar shows `chatgpt.com` or OpenAI's payment page, that the plan is **Plus**, and that the price is $20 a month plus any tax, then fill in the card number, expiry, security code and billing address, and select the button at the bottom of the payment form, which is enabled only once those fields are filled; it is expected to read **Subscribe** (**Not documented:** OpenAI's help pages name neither the fields nor the button; record the label the screen shows).

Expected: ChatGPT shows the Plus plan. Open the profile menu, **Settings → Billing** (the help page's path for invoices and for **Cancel plan**): the plan is Plus, renewing monthly, and the first invoice is listed. **Screen may differ:** the help page gives no direct status check; if the screen still shows Free, check under **Settings → Account** that the signed-in address is `russetleaf-cross-review-openai@russetleaf.dev`.

## Part 7: No credits, and automatic reload off

Source: [ChatGPT rate card for Plus, Pro, and Business](https://help.openai.com/en/articles/12642688): "Open Settings > Usage to check your remaining allowance, reset times, and credit balance."; "If automatic reload is available, go to Settings > Usage in ChatGPT or Usage & Billing in the Codex app to turn it on."; "Turning off automatic reload stops automatic purchases, but Codex can still use credits you already have."; "You only pay for new credits when you confirm a purchase or use automatic reload."; "If you reach a limit, you can wait for it to reset or use credits to keep working on eligible tasks." With no credits and automatic reload off, the plan pauses at its limit, which is `rl-cross-review`'s hard stop on spend (the spec's decision 8).

**Step 17. Check the credit balance and automatic reload.** Open the profile menu, **Settings**, **Usage**. Do not buy credits.

Expected: the credit balance is 0, and automatic reload is off (no minimum balance, target balance or monthly spending limit set). If automatic reload shows on, turn it off on the same screen. **Not documented:** the page gives no path to turn automatic reload off and does not say whether it is on or off by default; the label of its control is whatever the screen shows, and it is recorded here. If **Usage** offers no automatic reload at all, record "not offered" (the page's "If automatic reload is available").

## Part 8: OpenAI's command-line client on the workstation

Sources: [Codex CLI](https://learn.chatgpt.com/docs/cli); the [openai/codex repository](https://github.com/openai/codex) (Apache-2.0): "Each GitHub Release contains many executables"; for Linux x86_64, `codex-x86_64-unknown-linux-musl.tar.gz`, "so you likely want to rename it to `codex` after extracting it"; the [release `rust-v0.180.0`](https://github.com/openai/codex/releases/tag/rust-v0.180.0), published on 2026-12-23, whose assets include `codex-x86_64-unknown-linux-musl.tar.gz`; [Authentication, Credential storage](https://learn.chatgpt.com/docs/auth): `cli_auth_credentials_store`, one of `file | keyring | auto | ephemeral`; `keyring` "stores credentials in your operating system credential store and fails if it is unavailable"; `auto` "uses the OS credential store when available, otherwise falls back to `auth.json`"; [Configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference): Codex reads its settings "from the execution host's `$CODEX_HOME/config.toml` at startup"; [Environment variables](https://learn.chatgpt.com/docs/config-file/environment-variables), the `CODEX_HOME` row: "Sets the root for Codex state, including config, auth, logs, sessions, skills, and standalone package metadata." and "If you set it, the directory must already exist.", which is why Step 19 creates the folder before any command sets it.

The workstation has no Node.js, so the npm package is not used; the release binary is installed root-owned at `/usr/local/bin/codex`, the only path `rl-cross-review`'s `codex` adapter runs, so that nothing running as the operator, a coding agent included, can replace it after its signature check (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-19-and-20), decision 20, answered A on 2027-01-01; the adapter refuses a binary at any other path, not owned by root, or writable by its group or others). OpenAI's install script (`curl -fsSL https://chatgpt.com/codex/install.sh | sh`) is not used, since it runs unreviewed code as the operator. The download uses `curl`, not the GitHub CLI, since the operator's own account holds no GitHub CLI sign-in ([agent merge gate setup guide](agent-merge-gate.md)).

**The version is pinned** to `rust-v0.180.0`, the release whose source `rl-cross-review`'s `codex` adapter and this guide were read against (the JSON events and their `usage` counts, the loading of project instructions, and the keyring entry's names). Changing the version is a production change: the new release's sources are read again for those points, and the adapter, its tests and this guide are updated in the same pull request.

**The binary's Sigstore signature is checked before it is installed** (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-13-to-18), decision 17, answered C on 2027-01-01), with `cosign`, which `scripts/workstation/setup-ubuntu.sh` installs at a pinned version. OpenAI's release workflow signs the binary in GitHub Actions with `cosign sign-blob` and writes its bundle beside it as `codex-x86_64-unknown-linux-musl.sigstore` ([`rust-release.yml`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/workflows/rust-release.yml) and its action [`linux-code-sign`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/actions/linux-code-sign/action.yml) at the tag). OpenAI documents no identity to check the signature against, so the guide pins the one read from that workflow and confirmed against the real bundle's certificate on 2027-01-01: the identity `https://github.com/openai/codex/.github/workflows/rust-release.yml@refs/tags/rust-v0.180.0` (the certificate's Subject Alternative Name) and the issuer `https://token.actions.githubusercontent.com` (GitHub Actions' token issuer, in the certificate's issuer extension; the action's `COSIGN_OIDC_ISSUER` setting, `https://oauth2.sigstore.dev/auth`, is not the issuer the certificate holds). Sigstore's page gives the command: `cosign verify-blob <file> --bundle artifact.sigstore.json --certificate-identity=name@example.com --certificate-oidc-issuer=https://accounts.example.com` ([Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/)). The action signs with `--new-bundle-format=false`, Sigstore's older bundle format; `cosign` 3.1.7 reads it with no flag (checked on 2027-01-01, where it also reports that flag as deprecated, so the step does not pass it). The install runs only if the check passes, so a changed asset, a changed workflow or a new version fails closed; at a version change the identity is read again from the workflow and a bundle, as part of the production change.

**Step 18. Check the release binary's signature, then install it.**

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

Expected: `root:root 755 /usr/local/bin/codex`, then `/usr/local/bin/codex`, then `codex-cli 0.180.0`, then `no ~/.codex` or `~/.codex PRESENT`. If `command -v codex` prints another path, another `codex` earlier on the `PATH` would run in the steps below in place of the verified one: stop and report it. `codex --version` runs without `CODEX_HOME` set, so it may create the default `~/.codex`; the line records which, for Step 21's check. It holds no sign-in, since no sign-in has happened yet.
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

**Step 19. Create the Codex home and keep the sign-in in the keyring.**

```bash
h="${HOME}/.local/share/rl-cross-review/codex"
install -d -m 0700 "${HOME}/.local/share/rl-cross-review" "${h}"
printf 'cli_auth_credentials_store = "keyring"\nforced_login_method = "chatgpt"\n' > "${h}/config.toml"
cat "${h}/config.toml"
ls -la "${h}"
```

Expected: the file shows the two lines `cli_auth_credentials_store = "keyring"` and `forced_login_method = "chatgpt"` (the second, "Restrict Codex to a specific authentication method." in the configuration reference, keeps this install on the plan's sign-in), and `~/.local/share/rl-cross-review/codex` holds only `config.toml`. `rl-cross-review`'s policy names the same folder as its `codex_home`, and its `codex` adapter also passes the keyring setting on the command line, so a changed file cannot move the sign-in to a plaintext file.

## Part 9: Sign in

Sources: [Authentication](https://learn.chatgpt.com/docs/auth): "Run `codex login`, then complete the browser flow."; "Run `codex login status` to see the active authentication method."; the CLI's source at `rust-v0.180.0`, [`login.rs`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/cli/src/login.rs), for the messages `Successfully logged in` and `Logged in using ChatGPT`.

**Step 20. Sign in with the new account, in the operator's own terminal,** never in a coding agent's session. First make sure Firefox is signed in to ChatGPT as `russetleaf-cross-review-openai@russetleaf.dev` (profile menu, **Settings → Account**), not another account. Then, in a block of its own, since it waits for the browser:

```bash
CODEX_HOME="${HOME}/.local/share/rl-cross-review/codex" codex login
```

It opens a browser window to OpenAI's sign-in. Sign in as `russetleaf-cross-review-openai@russetleaf.dev`: the sign-in page may ask for the password (from the item `OpenAI rl-cross-review - login`), then the security key's PIN (from `YubiKeys - PINs`) and a touch, then OpenAI may ask to verify a phone number by SMS or WhatsApp code. Approve Codex's access when the page asks.

Expected: the browser shows that the sign-in succeeded, and the terminal prints `Successfully logged in` and returns to the prompt; on anything else, stop and record it. If the terminal reports that the keyring is unavailable, stop: `keyring` mode does not fall back to a file, by design.

**Step 21. Check where the sign-in went.**

```bash
h="${HOME}/.local/share/rl-cross-review/codex"
stat -c '%U:%G %a %n' /usr/local/bin/codex
ls -la "${h}"
test -e "${h}/auth.json" && echo "auth.json PRESENT" || echo "no auth.json"
test -e "${HOME}/.codex" && echo "~/.codex PRESENT" || echo "no ~/.codex"
test -e "${HOME}/.codex/auth.json" && echo "~/.codex/auth.json PRESENT" || echo "no ~/.codex/auth.json"
CODEX_HOME="${h}" codex login status
k="cli|$(printf '%s' "$(realpath -e "${h}")" | sha256sum | cut -c1-16)"
n="$(secret-tool search --all service 'Codex Auth' username "${k}" 2>&1 >/dev/null | grep -c '^attribute\.username = ')"
echo "Codex keyring entries for this Codex home: ${n}"
```

Expected: `root:root 755 /usr/local/bin/codex` (anything else, stop: the binary the adapter runs has changed since Step 18); then `~/.local/share/rl-cross-review/codex` holds `config.toml` and may hold other files Codex creates (such as a log or `version.json`), but `no auth.json`; then the same `~/.codex` line Step 18 printed (`no ~/.codex`, or `~/.codex PRESENT` if Step 18 printed it, which `codex --version` leaves and which holds no sign-in), then `no ~/.codex/auth.json`; `codex login status` prints `Logged in using ChatGPT`; and `Codex keyring entries for this Codex home: 1`. The count names the keyring entry by the names Codex's source at `rust-v0.180.0` gives it, the service `Codex Auth` and the account `cli|` with the first 16 hexadecimal characters of the SHA-256 of the Codex home's full path ([`storage.rs`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/login/src/auth/storage.rs)); it discards `secret-tool`'s standard output, where the secret is printed, and counts only the attribute lines on standard error. **Not documented:** the names come from the source, not the documentation; a count of 0 with `Logged in using ChatGPT` means they have changed: stop and report it. If it prints `auth.json PRESENT`, stop and report it: sign out with `CODEX_HOME="${HOME}/.local/share/rl-cross-review/codex" codex logout` ("For stored authentication, run `codex logout` to clear the current credentials.", [Authentication](https://learn.chatgpt.com/docs/auth)), and check Step 19's file. If it prints `~/.codex PRESENT` where Step 18 printed `no ~/.codex`, or `~/.codex/auth.json PRESENT`, a `codex` command ran without the prefix: stop and report it. The keyring entry's value is never printed: no `secret-tool lookup` here, and no `secret-tool search` with its standard output shown, since both print the secret.

## Part 10: One test run

Source: [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode): with `--json`, "`stdout` becomes a JSON Lines (JSONL) stream"; "Event types include `thread.started`, `turn.started`, `turn.completed`, `turn.failed`, `item.*`, and `error`."; the page's example `turn.completed` event has a `usage` object with four counts, `input_tokens`, `cached_input_tokens`, `output_tokens` and `reasoning_output_tokens`, while the current release's source has a fifth, `cache_write_input_tokens`, so the documentation and the source differ ([`exec_events.rs` at `rust-v0.180.0`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/exec_events.rs)); "By default, `codex exec` runs in a read-only sandbox."; the same page documents the flag that lets `codex exec` run outside a Git repository, which Step 22 uses in an empty scratch folder; "Use `--ephemeral` when you don't want to persist session rollout files to disk."

OpenAI does not document whether a run under a ChatGPT sign-in reports its token counts, and `rl-cross-review`'s ledger reads them from the `turn.completed` event (the spec's decision 5). The `usage` object is always present: the client starts it at zeros and adds only the counts the service reports, so a run whose counts are not reported shows all zeros, not a missing `usage` ([`event_processor_with_jsonl_output.rs` at `rust-v0.180.0`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs)). This one run shows the counts, before the pilot.

**Step 22. Run one harmless prompt in an empty scratch folder.** It shows only the event types and the token counts, never the answer's content:

```bash
h="${HOME}/.local/share/rl-cross-review/codex"
d="$(mktemp -d)"
cd "${d}" && CODEX_HOME="${h}" codex exec --json --ephemeral --skip-git-repo-check 'Reply with the single word ok.' > "${d}/events.jsonl"; echo "exit: $?"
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

    Expected: no output; "`apparmor_parser -r` loads the profile into the kernel without a reboot." ([Sandboxing](https://learn.chatgpt.com/codex/sandboxing)). Then run Step 22 again. If the warning is still shown, stop and report it: OpenAI's next step on that page, turning `kernel.apparmor_restrict_unprivileged_userns` off, turns the restriction off for every program and is not part of decision 18's answer.

- `exit: 0`.
- A count of event types that includes `thread.started`, `turn.started`, one or more `item.completed` (or other `item.*`) and `1 turn.completed`, with no `turn.failed` and no `error`.
- Then one line of token counts with five keys, `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens`, `output_tokens` and `reasoning_output_tokens`, in which `input_tokens` and `output_tokens` are above 0; `input_tokens` is in the thousands, since it includes Codex's own system prompt. All zeros means the counts are not reported under the ChatGPT sign-in: see "If something goes wrong".

**Step 23. Read the model the run asks for.** No JSON event names the model, so run the same prompt once without `--json` and keep only the `model:` line of the header that Codex prints on standard error:

```bash
h="${HOME}/.local/share/rl-cross-review/codex"
d="$(mktemp -d)"
cd "${d}" && CODEX_HOME="${h}" codex exec --ephemeral --skip-git-repo-check 'Reply with the single word ok.' 2>&1 >/dev/null | grep -m1 '^model:'
cd && rm -rf "${d}"
```

Expected: one line such as `model: <model-name>`. It names the model Codex requested, not proof of which model answered; record it with the result. Record too whether anything in the two runs' output names the model that answered: an event field, a line on standard error, or the session's record.

- **If nothing names the model that answered,** record that result as it is: under the spec's rule every Codex run is then `unconfirmed-model` and none counts in the pilot's tally (the [`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions-13-to-18), decision 15, answered A on 2027-01-01: the rule stays until this test run). The operator's condition on that answer applies: the follow-up decision brief proposes how Codex runs are brought into conformance with NIST SP 800-53 Rev. 5 AU-3's "Source of the event", with options such as Codex's session record, the API path (decision 5's option A), or a record that states "requested: gpt-6.2-sol; answered: not reported by the provider" as a controlled deviation.

The two runs draw on the plan's allowance, not on credits (Step 17's balance is 0). Back in **Settings → Usage** in ChatGPT, the allowance shows some use, and the credit balance is still 0. The result (the event counts, the token counts, the requested model, and whether anything names the model that answered) is recorded in the `rl-cross-review` spec's test-run task, through a pull request.

## Checks

- [ ] The group `russetleaf-cross-review-openai@russetleaf.dev` receives outside mail under its label, not in **Spam**.
- [ ] `OpenAI rl-cross-review - login` is found once, with **Username**, **Password**, **Website (URI)** and **Notes** filled.
- [ ] Sign-ins with `yubikey-primary` alone and `yubikey-backup` alone each ask for the key and succeed.
- [ ] A password sign-in (**Try another method**) asks for the security key.
- [ ] **Improve the model for everyone** is off after a reload.
- [ ] **Settings → Billing** shows Plus at $20 a month.
- [ ] **Settings → Usage** shows a credit balance of 0 and automatic reload off (or not offered).
- [ ] Step 18's `cosign verify-blob` printed `Verified OK` before the binary was installed, and `codex --version` prints `codex-cli 0.180.0`.
- [ ] `codex login status`, with `CODEX_HOME` set to `~/.local/share/rl-cross-review/codex`, prints `Logged in using ChatGPT`, the keyring holds one Codex entry for that home, and neither `~/.local/share/rl-cross-review/codex/auth.json` nor `~/.codex/auth.json` exists.
- [ ] The test run ends with one `turn.completed` event whose `usage` has `input_tokens` and `output_tokens` above 0, with no warning about user namespaces, and the requested model, and whether anything names the model that answered, are recorded.

## If something goes wrong

- **The test run's `usage` is all zeros, or the run fails with a usage limit on its first try:** stop; `usage` is always present, so zeros mean the ChatGPT sign-in does not report the counts. The pilot then moves to the OpenAI API with a key and a $20 hard limit (the spec's decision 5, option A; [improvement I1-253](../improvements.md)), and that path's steps are added to this guide, checked against OpenAI's pages by the verifier, before they are carried out. Leave the Plus plan in place until that switch is decided.
- **A sign-in succeeds without a security key (Step 14):** remove the passkeys and MFA methods, register them again from Step 11, and repeat Step 14. If it still succeeds without a key, stop: the account does not meet the project's rule of a security key on every account, which is a departure for the operator.
- **`auth.json` is present after the sign-in (Step 21):** sign out with `CODEX_HOME="${HOME}/.local/share/rl-cross-review/codex" codex logout`, check `~/.local/share/rl-cross-review/codex/config.toml` against Step 19, and sign in again from Step 20.
- **The sign-in may have leaked** (a copy of `~/.local/share/rl-cross-review/codex` elsewhere, the keyring read by something other than `rl-cross-review`, or use on **Settings → Usage** that `rl-cross-review`'s ledger does not show): follow the [`rl-cross-review` credential compromise runbook](../../runbooks/rl-cross-review-key-compromise.md).
- **Both YubiKeys are lost:** the one recovery is OpenAI Support's one-time recovery by email to the group (Part 4); if it is refused or already used, cancel the plan and create a new account from Part 2 with a new group.

## Where the screen may differ from the documentation

1. **Sign-up (Step 9):** no OpenAI page documents the email sign-up screens; whether a password is asked, and their order, is unknown.
2. **Security section name (Steps 11 to 13):** **Security** on the passkeys page, **Security and login** on the MFA page.
3. **YubiKey as a passkey (Steps 11 and 12):** no separate hardware-key flow is documented; Firefox's prompt labels are not documented by OpenAI.
4. **Authenticator first (Step 11):** whether one is required before a passkey works as MFA is not documented; if it is, the guide stops there for the operator's decision.
5. **Passkey names (Steps 11 and 12):** not documented whether a passkey can be named.
6. **MFA on (Step 13):** whether registering a passkey turns MFA on, and the control's label, are not documented.
7. **Recovery (Part 4):** no recovery codes are documented outside Advanced Account Security, whose own steps and recovery key are not documented on the page read; the one-time email recovery is available only once, after OpenAI Support approves it.
8. **Codex training switch (Step 15):** if the screen shows a separate Codex setting, turn it off too.
9. **Checkout (Step 16):** fields and final button not documented (the button is expected to read **Subscribe**); plan status shown under **Settings → Billing**, the help page's invoice path.
10. **Automatic reload off (Step 17):** no documented path or default; only the path to turn it on.
11. **Release asset names and the signing identity (Step 18):** the archive's name is from the repository's README and the assets of `rust-v0.180.0`, the bundle's from the release workflow; the certificate identity and issuer are read from the workflow and the bundle's certificate, not from OpenAI's documentation; a later release may change any of them.
12. **`codex login` output (Step 20) and the files in `~/.local/share/rl-cross-review/codex` (Step 21):** the messages are taken from the CLI's source, not its documentation; the other files are not documented.
13. **Phone verification (Step 20):** may or may not be asked; a number already used for other OpenAI accounts may be refused.

## References

- Google: ["Group settings reference"](https://support.google.com/a/users/answer/9303222) (**Posting policies**), checked 2027-01-01
- Google: ["Create rules to filter your emails"](https://support.google.com/mail/answer/6579), checked 2027-01-01
- OpenAI: ["Authentication"](https://learn.chatgpt.com/docs/auth) (credential storage, `codex login`, `codex logout`, `codex login status`), checked 2027-01-01
- OpenAI: ["Codex CLI"](https://learn.chatgpt.com/docs/cli), checked 2027-01-01
- OpenAI: ["Configuration reference"](https://learn.chatgpt.com/docs/config-file/config-reference) (`cli_auth_credentials_store`, `forced_login_method`, `$CODEX_HOME/config.toml`), checked 2027-01-01
- OpenAI: ["Environment variables"](https://learn.chatgpt.com/docs/config-file/environment-variables) (`CODEX_HOME`, `CODEX_API_KEY`), checked 2027-01-01
- OpenAI: ["Codex auth storage source"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/login/src/auth/storage.rs) (the file `codex-rs/login/src/auth/storage.rs` at `rust-v0.180.0`; the keyring entry's service and account names), checked 2027-01-01
- OpenAI: ["Non-interactive mode"](https://learn.chatgpt.com/docs/non-interactive-mode) (`codex exec --json`, the `turn.completed` event), checked 2027-01-01
- OpenAI: ["Sandboxing"](https://learn.chatgpt.com/codex/sandboxing) (`bubblewrap` on Linux, the bundled helper, the Ubuntu 24.04 AppArmor profile), checked 2027-01-01
- OpenAI: ["Codex release workflow"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/workflows/rust-release.yml) and ["Linux code signing action"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/actions/linux-code-sign/action.yml) (the files at `rust-v0.180.0`; `cosign sign-blob` in GitHub Actions, the bundle's name, `--new-bundle-format=false`), checked 2027-01-01
- Sigstore: ["Verifying signatures"](https://docs.sigstore.dev/cosign/verifying/verify/) (`cosign verify-blob` with `--bundle`, `--certificate-identity` and `--certificate-oidc-issuer`), checked 2027-01-01
- OpenAI: ["Codex exec events source"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/exec_events.rs) (the file `codex-rs/exec/src/exec_events.rs` at `rust-v0.180.0`; the five `usage` keys, no event naming the model), checked 2027-01-01
- OpenAI: ["Codex exec JSON output source"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs) (the file `codex-rs/exec/src/event_processor_with_jsonl_output.rs` at `rust-v0.180.0`; `usage` starts at zeros), checked 2027-01-01
- OpenAI: ["Codex"](https://github.com/openai/codex), the repository's README (installation, license), checked 2027-01-01
- OpenAI: ["Codex CLI login source"](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/cli/src/login.rs) (the file `codex-rs/cli/src/login.rs` at `rust-v0.180.0`; the messages of `codex login` and `codex login status`), checked 2027-01-01
- OpenAI: ["Codex release rust-v0.180.0"](https://github.com/openai/codex/releases/tag/rust-v0.180.0) (the pinned release and its assets), checked 2027-01-01
- OpenAI: ["ChatGPT pricing"](https://chatgpt.com/pricing), checked 2027-01-01
- OpenAI Help Center: ["ChatGPT rate card for Plus, Pro, and Business"](https://help.openai.com/en/articles/12642688) (usage, credits and automatic reload), checked 2027-01-01
- OpenAI Help Center: ["Data controls in ChatGPT"](https://help.openai.com/en/articles/7730893-data-controls-faq), checked 2027-01-01
- OpenAI Help Center: ["How your data is used to improve model performance"](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance), checked 2027-01-01
- OpenAI Help Center: ["Managing multi-factor authentication (MFA)"](https://help.openai.com/en/articles/7967234), checked 2027-01-01
- OpenAI Help Center: ["Passkeys to secure your OpenAI account"](https://help.openai.com/en/articles/20001039-passkeys-to-secure-your-openai-account), checked 2027-01-01
- OpenAI Help Center: ["Phone-only signups"](https://help.openai.com/en/articles/10388702) (seen only in search results), checked 2027-01-01
- OpenAI Help Center: ["What does phone verification look like?"](https://help.openai.com/en/articles/8983040), checked 2027-01-01
- OpenAI Help Center: ["What is ChatGPT Plus?"](https://help.openai.com/en/articles/6950777), checked 2027-01-01
