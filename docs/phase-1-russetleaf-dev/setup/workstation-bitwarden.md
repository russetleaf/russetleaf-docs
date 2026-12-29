# Setup guide: Bitwarden on the workstation (desktop app and CLI)

The step-by-step procedure for setting up **Bitwarden**, the project's password manager, on the Ubuntu workstation ([local workstation setup](../plan.md#4-configuration)): the **desktop app**, signed in to the project's own account, and the **`bw` CLI**, signed in with the account's API key in its own data folder. The account itself, its two-step login with both YubiKeys and its API key are created by the [account sign-in setup guide](account-sign-in.md#part-1-the-personal-google-account-microsoft-and-bitwarden). The same procedure sets up a new or replacement workstation.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The setup script run** ([`setup-ubuntu.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/workstation/setup-ubuntu.sh)), which installs the desktop app (the official snap, connected to the desktop's secret service) and the CLI, `bw`, with mise.
- **The project's Bitwarden account** (`<name>@russetleaf.dev`, on Bitwarden's cloud in the United States, `bitwarden.com`) and its **memorized master password**.
- **Both YubiKeys**, for the account's two-step login.
- The account's **API key** (`client_id` and `client_secret`), which is kept only in the break-glass kit, never in the vault ([account sign-in setup guide](account-sign-in.md#part-1-the-personal-google-account-microsoft-and-bitwarden), step 3): on the account's first setup, from the Bitwarden web app, **Settings → Security → Keys → View API key** (it asks for the master password); later, from the printed kit, or from the encrypted kit decrypted into memory ([break-glass kit setup guide](break-glass-kit.md#part-3-the-encrypted-copy-in-google-drive-and-onedrive)).

## Part 1: The desktop app

1. **Check the install:** the setup script installs the official snap, published by Bitwarden, and connects it to the desktop's secret service, as Bitwarden's documentation asks for every Linux distribution. Where its output said `snapd is not running: skipped`, run the two `sudo snap` lines by hand once `snapd` runs:

    ```bash
    snap list bitwarden          # the publisher shows as bitwarden✓ (bitwarden** when not printed to a terminal)
    snap connections bitwarden | grep password-manager-service   # connected: a slot is shown
    # Only if the setup script skipped the snap:
    sudo snap install bitwarden
    sudo snap connect bitwarden:password-manager-service
    ```

    Expected: `snap list bitwarden` prints a header line and one row, `bitwarden`, its version and revision, the channel `latest/stable` and the publisher `bitwarden✓`; `snap connections bitwarden | grep password-manager-service` prints one line whose slot column shows `:password-manager-service` (a `-` there means it is not connected: run the `sudo snap connect` line). Each `sudo` line, when needed, asks for a touch of a YubiKey (once the [workstation YubiKey setup guide](workstation-yubikey.md#part-2-sudo-with-a-yubikey-and-the-password), Part 2, is done), then `[sudo] password for <user>`: the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`.

2. **Log in:** open **Bitwarden** with the Super key. On the login screen, check that the server shown is `bitwarden.com`, enter the Workspace address, select **Continue**, and enter the master password, typed from memory. For the two-step login, select the security key method if another is offered, then plug in `yubikey-primary`, enter its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, and touch it. Expected: the app opens the vault, listing the project's items, with the Workspace address in the account menu at the top right.
3. **Settings:** in the menu bar, select **File → Settings**:
    - Under **Preferences**, set **Clear clipboard** to **2 minutes**, so a copied password does not stay on the clipboard ([account sign-in setup guide](account-sign-in.md#the-rule)). Bitwarden's documentation names the setting but not its values (Not documented); if **2 minutes** is not offered, choose the nearest shorter value the list shows, and correct this step.
    - Under **Security**, set the **Session timeout** (Bitwarden's page also calls it the vault timeout) to **Custom**, with **Hours** `0` and **Minutes** `15`, so the vault locks after 15 minutes without use in the app; Bitwarden documents **Custom** as "After the amount of time entered in **Hours** and **Minutes**", and gives **Time passed** only for preset intervals "like **5 minutes** or **1 hour**". Set the **Session timeout action** (the screen may show it as **Timeout action**) to **Lock**, so a timed-out vault stays signed in but needs the master password again, rather than logging out.
    - Whether these settings save on their own or need a save button is Not documented: if a **Save** button is shown, select it. Expected: after closing **Settings** and opening **File → Settings** again, **Clear clipboard** shows **2 minutes**, the timeout **Custom** with `0` hours and `15` minutes, and the action **Lock**; a setting that reverted needs its save button.
4. **A personal Bitwarden account, if the operator has one** (optional): select the account in the top-right of the app, then **Add account**, and log in to it, with that account's own master password and two-step login. The app keeps both signed in and switches between them; the `Shared accounts` items appear in both. Expected: the account menu at the top right lists both addresses.
5. **Test the second key:** select the account in the top-right, then **Log out**; log in again with only `yubikey-backup` plugged in, with the master password typed from memory, then the backup key's FIDO2 PIN and a touch. Expected: the logout returns the app to the login screen, and the second login opens the vault as in step 2. Put `yubikey-backup` back in the safe.

## Part 2: The CLI

> [!IMPORTANT]
> Step 2 changed on 2026-12-27, when the API key moved out of the vault into the break-glass kit, and has not yet been carried out in this form. It goes through the verifier, as `AGENTS.md` requires, before it is handed to the operator or followed.

The CLI keeps the project's sign-in in its **own data folder**, so it never mixes with a personal one ([workstation configuration](../plan.md#4-configuration)). Each project repo's `.envrc` sets the folder; until those exist, export it in the terminal first.

1. **Point the CLI at its data folder** and confirm the server:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw config server
    ```

    Expected: `https://bitwarden.com`, Bitwarden's default cloud server (the folder is new, so nothing has changed it). Another address: run `bw config server https://bitwarden.com` before going on.

2. **Log in with the API key,** with the `client_id` and `client_secret` from the web app's **View API key** page or the break-glass kit, in a block of its own, not logged, since `bw login --apikey` prompts `client_id:`, then `client_secret:` (the CLI's own text, [`apps/cli/src/auth/commands/login.command.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/auth/commands/login.command.ts)), and a logged block cannot show the prompts:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw login --apikey            # asks for client_id, then client_secret
    ```

    Expected: `You are logged in!`, then the CLI's lines on how to unlock. If it prints `You are already logged in as <email>.` instead (Not documented in Bitwarden's help pages; the text is the CLI's own, in [`apps/cli/src/base-program.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/base-program.ts)), the folder is already signed in: sign it out, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw logout
    unset BW_SESSION
    ```

    Expected: `You have logged out.`. Then log in again, in another block of its own, not logged, since it prompts `client_id:`, then `client_secret:`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw login --apikey
    ```

    Expected: `You are logged in!`.

3. **Unlock and sync:** the API key only signs in; reading items still needs the master password. Unlock in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)), the project account's master password, typed from memory, and the next pasted line would become its answer:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then sync, since the CLI works from its own copy of the vault, and check:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", .status'
    ```

    Expected: `Syncing complete.`, `project vault: yes` (the folder is signed in to the project's account at `russetleaf.dev`; only yes or no is printed, never the address), then `unlocked`. Then lock it again, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    ```

    Expected: `Your vault is locked.`

## Checks

- [ ] `snap list bitwarden` shows the snap, published by `bitwarden✓` (`bitwarden**` when not printed to a terminal), and `snap connections bitwarden` shows `password-manager-service` connected.
- [ ] The desktop app is signed in to the project's account, and a log-in with each YubiKey on its own succeeded.
- [ ] **File → Settings → Preferences** shows **Clear clipboard** at **2 minutes**; a copied password is gone from the clipboard after 2 minutes.
- [ ] **File → Settings → Security** shows the session timeout at **Custom**, `0` hours and `15` minutes, and the timeout action at **Lock**.
- [ ] With `BITWARDENCLI_APPDATA_DIR` set, `bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)"'` prints `project vault: yes` (the address itself is never printed); after `bw unlock` and `bw sync`, `bw get item 'YubiKeys - PINs' >/dev/null && echo found` prints `found` (without the redirection, the command would print both PINs).
- [ ] Without `BITWARDENCLI_APPDATA_DIR` set, `bw status` shows `unauthenticated` (or the personal account, if one is signed in there), so the project's sign-in stays in its own folder.

## If something goes wrong

- **The desktop app does not offer the security key:** select **Use another two-step login method** and choose the security key; if the key is still not offered, log in through the web app (`https://vault.bitwarden.com`) to confirm the key works there, and check the snap's version against Bitwarden's release notes.
- **`bw` reports an item as `Not found`, or shows an old password:** run `bw sync`.
- **The API key is not at hand:** the web app shows it under **Settings → Security → Keys → View API key** (it asks for the master password); paste it into `bw login --apikey`, and never save it in the vault. If the kit's copy no longer works (after a rotation that missed the kit), refresh the kit ([break-glass kit setup guide](break-glass-kit.md#keeping-the-kit-current)).

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- Bitwarden: ["Password Manager desktop apps"](https://bitwarden.com/help/getting-started-desktop/) (Snap's `password-manager-service` connection, **File → Settings**, adding an account), checked 2026-11-27
- Bitwarden: ["Client app settings"](https://bitwarden.com/help/app-settings/) (**Clear clipboard**, with no values listed), checked 2026-12-29
- Bitwarden: ["Session timeout"](https://bitwarden.com/help/vault-timeout/) (the timeout, **Custom** in **Hours** and **Minutes**, and its action on the desktop app), checked 2026-12-29
- Bitwarden CLI source: [`apps/cli/src/auth/commands/login.command.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/auth/commands/login.command.ts) (the `client_id:` and `client_secret:` prompts) and [`apps/cli/src/base-program.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/base-program.ts) (`You are already logged in as`), checked 2026-12-29
- Bitwarden: ["CLI Authentication via API Key"](https://bitwarden.com/help/personal-api-key/) (**Settings → Security → Keys → View API key**, and `bw login --apikey`, which prompts for the `client_id` and `client_secret`), checked 2026-12-27
- Bitwarden: ["Password Manager CLI"](https://bitwarden.com/help/cli/) (`login --apikey`, `BITWARDENCLI_APPDATA_DIR`, `config server`, `unlock`, `sync`, `status`, `lock`), checked 2026-11-27
- Bitwarden: ["Two-step login via FIDO2 WebAuthn"](https://bitwarden.com/help/setup-two-step-login-fido/) (supported on the Linux desktop app), checked 2026-11-27
