# Setup guide: installing the workstation with full-disk encryption

The step-by-step procedure for installing **Ubuntu 24.04 LTS** on the operator's workstation with **full-disk encryption** ([local workstation setup](../plan.md#local-workstation-setup-ubuntu-2404)): downloading and verifying the installation image, writing it to a USB stick, and the installer's encrypted disk setup. The workstation holds the project's signing key, the YubiKey SSH key handles, cached tokens and the keyring, so its disk is encrypted. Ubuntu cannot encrypt an existing installation in place, so a workstation installed without encryption is installed again. The same procedure replaces a lost workstation ([disaster recovery plan](../disaster-recovery.md)).

> [!NOTE]
> The steps and labels in this guide are those Ubuntu's documentation and installer showed when the procedure was last carried out. Ubuntu changes its installer and documentation between releases, and its current installation tutorial is written for a newer release (26.04), so a label can differ on 24.04 media. Where the screen differs, follow what it shows and fix this guide to match.

## Before starting

- **Ubuntu 24.04 LTS, not 26.04:** the setup script and its tests are built on 24.04, and 24.04 keeps an X11 desktop session, which 26.04 removed ([decision log](../plan.md#decision-log), 2026-11-24; [improvement I1-11](../improvements.md)).
- **Another device with the project's Bitwarden open** (a phone, or another computer's browser, with a YubiKey), for the passwords needed while the workstation is being installed.
- **Two new Bitwarden items, made before installing,** each named after the workstation's hostname ([naming convention](../adr/1041-naming-convention.md)), so a replacement workstation's items never mix with the old one's: `rl-onprem-ws01 - disk encryption`, holding a [passphrase](account-sign-in.md#generated-passwords-and-passphrases) from Bitwarden's generator (six words, separated by `-`, capitalized, with a number), typed at every startup, before Ubuntu (or its Bitwarden) runs, so it is usually memorized, or read from Bitwarden on another device; Bitwarden is its written copy; and `rl-onprem-ws01 - login`, holding the user account's password, a [login passphrase](account-sign-in.md#generated-passwords-and-passphrases) (five words, separated by `-`, capitalized, with a number), since it is typed at every login and screen unlock, where it cannot be pasted. Both stay in Bitwarden (and so in the vault exports), not in the break-glass kit. **Check the items** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)) on the other device: with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for each name; exactly one item is found for each, with its **Password** filled, without revealing or copying it. Each **works** when it is entered, read from the item, at its prompt: the disk passphrase in Part 4 and at the first startup, the login passphrase at the first login.
- **A USB stick of 8 GB or more** whose contents can be erased, written directly with the image (Part 2). It is not the break-glass kit's `RL-KIT` stick, and not a multi-image boot stick such as Ventoy: with Secure Boot on, Ventoy starts only after its own key is enrolled in the firmware (or Secure Boot is turned off), and an enrolled key stays trusted by the firmware after the install, while a stick written directly starts Ubuntu through its Canonical-signed boot loader with no change to the firmware. (Ubuntu's own guide also warns of a Ventoy release that breaks the installation.)
- **A computer running Ubuntu** to download, verify and write the image (the old workstation before it is wiped, or any other Ubuntu computer). On Windows, Ubuntu's documentation uses Rufus ([References](#references)).
- **Both YubiKeys,** for the steps after the install ([workstation YubiKey setup guide](workstation-yubikey.md)).
- **When replacing a workstation:** everything on the old one that exists nowhere else is copied off first, every repository is committed and pushed, and the old disk is wiped by this install.

## Part 1: Download and verify the image

1. **Download** the newest Ubuntu 24.04 desktop image and its checksum files from Ubuntu's releases page for 24.04 ([References](#references)): the `ubuntu-24.04.<n>-desktop-amd64.iso` with the highest number (`ubuntu-24.04.5.1-desktop-amd64.iso` in November 2026, 5.8 GB), `SHA256SUMS` and `SHA256SUMS.gpg`, into one folder.
2. **Verify the checksum file's signature** in a temporary keyring, so Ubuntu's key does not stay in the operator's own:

    ```bash
    export GNUPGHOME=/dev/shm/rl-ubuntu-verify
    mkdir -m 700 "${GNUPGHOME}"
    gpg --keyid-format long --keyserver hkps://keyserver.ubuntu.com \
      --recv-keys 843938DF228D22F7B3742BC0D94AA3F0EFE21092
    gpg --keyid-format long --verify SHA256SUMS.gpg SHA256SUMS
    ```

    It prints a good signature from `Ubuntu CD Image Automatic Signing Key (2012)` and the primary key fingerprint `8439 38DF 228D 22F7 B374  2BC0 D94A A3F0 EFE2 1092`. A warning that the key is not certified with a trusted signature is expected: the fingerprint is what is checked, against this guide and Ubuntu's verification tutorial.
3. **Verify the image** against the signed checksums, then delete the temporary keyring; the block names the folder of the keyring again itself, since a logged block's variables do not reach the next one:

    ```bash
    export GNUPGHOME=/dev/shm/rl-ubuntu-verify
    sha256sum --check --ignore-missing SHA256SUMS
    gpgconf --kill gpg-agent
    rm -rf "${GNUPGHOME}" && unset GNUPGHOME
    ```

    The image is reported `OK`. Any other result means the download is damaged or altered: download it again.

## Part 2: Write the image to the USB stick

On Ubuntu, with **Disks**:

1. Plug in the USB stick, then open **Disks**: press the Super key (the Windows-logo key), type `Disks`, and press **Enter**.
2. Select the **USB stick** in the list on the left. Check its size and model, so the right device is erased, not the disk the computer runs from.
3. Close any window that shows the stick's files.
4. In the window header, select **Drive Options** (⋮), then **Restore Disk Image…**.
5. Next to **Image to Restore**, select the verified image, then **Start Restoring…**, confirm, and enter the user's password.
6. When the progress bar finishes, select **Eject this disk** (⏏) and remove the stick.

## Part 3: Start the installer

1. **Back up:** everything on the workstation's disk is erased in Part 4.
2. **Intel RST:** Ubuntu's installer does not support disks in Intel RST (RAID) mode. Check before installing: `lspci | grep -i -E 'sata|raid'` shows `[RAID mode]` or `RAID bus controller` when it is on. If so, set the firmware's storage mode to **AHCI** (the disk is erased anyway). On a Dell OptiPlex, for example the 9020: press **F2** as the Dell logo appears, then **System Configuration → SATA Operation → AHCI**, apply, and exit ([References](#references)). Keep the firmware in UEFI mode with Secure Boot on.
3. **Start from the USB stick:** plug it in, turn the computer on, and press the boot-menu key while it starts (**F12** on most computers, Dell's included; `Esc`, **F2** or **F10** on some, shown briefly on the start screen), then choose the USB stick under the **UEFI** boot options.
4. Choose **Try or Install Ubuntu** in the boot menu if one appears.

## Part 4: Install with encryption

The installer's screens, in order:

1. **Language,** **accessibility,** **keyboard layout,** and an **internet connection** (wired, or Wi-Fi), so the installer can download updates.
2. **Install Ubuntu** (not **Try Ubuntu**), then the **interactive** installation.
3. **Applications:** the default selection.
4. **Third-party software:** both options, as Ubuntu recommends (graphics and Wi-Fi drivers, and extra media formats).
5. **Disk setup: Erase disk and install Ubuntu.** Before continuing, open the advanced options on this screen (**Advanced features…** on 24.04 media) and choose **Use LVM and encryption**. Do **not** choose hardware-backed (TPM) encryption, which Ubuntu describes as highly experimental on 24.04, or ZFS. Check that the disk shown is the workstation's own disk.
6. **The disk passphrase** (the "security key" on some 24.04 media): paste the passphrase from the `rl-onprem-ws01 - disk encryption` item. It is asked for at every startup, before the login screen. Ubuntu warns that the data cannot be recovered without it.
7. **Account:** the user's name, the computer's name **`rl-onprem-ws01`** (the project's [naming convention](../adr/1041-naming-convention.md): role `ws`, a workstation; a replacement workstation takes the next unused number, such as `rl-onprem-ws02`), a user name, and the password from the `rl-onprem-ws01 - login` item; keep the option that requires the password to log in selected ("Require my password to log in").
8. **Time zone:** **New York** (`America/New_York`, [ADR 1062](../adr/1062-time-zones.md)), then review the summary and select **Install**.
9. **Installation complete:** **Restart Now**, remove the USB stick when asked, and press **Enter**.

## Part 5: First start

1. **Unlock the disk** with the passphrase at the prompt, then sign in.
2. **Apply the updates** that **Software Updater** offers, and restart if it asks.
3. **Set the firmware password and check Secure Boot** ([Part 6](#part-6-firmware-password-and-secure-boot)), before anything else is set up.

## Part 6: Firmware password and Secure Boot

Without a firmware password, anyone at the keyboard can turn Secure Boot off or change the boot settings; with it, the firmware's settings can be viewed but not changed. Secure Boot means only signed boot loaders and kernels start; it does not verify the `initramfs` on the unencrypted `/boot` partition (Ubuntu: "Note that initrd images aren't validated"), so a changed `initramfs` could still capture the disk passphrase, a gap the [step 1.2 spec](../../specs/phase-1/1.2-security-governance.md#pending-decisions-2026-12-28-review-finding-11a-the-workstations-boot-chain) puts to the operator. Both are among the CIS Benchmarks' expectations for an administrator's workstation.

1. **Generate the password** in Bitwarden, on the other device, in a new item named `rl-onprem-ws01 - firmware administrator`: a [firmware password](account-sign-in.md#generated-passwords-and-passphrases), **20 characters, only `a-z` and `0-9`** (the generator's **Password** type, **Length** 20, with only **a-z** and **0-9** on), since firmware setup screens use a limited keyboard layout and reject or mistype some symbols and capitals. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)) on the other device: with the app showing the project's account (the Workspace address), search for `rl-onprem-ws01 - firmware administrator`; exactly one item is found, with its **Password** filled. It **works** when the firmware accepts it, read from the item, in step 2, and asks for it when the setup screens are opened again.
2. **Set it:** restart, press **F2** as the Dell logo appears, and in the menu on the left open **Security → Admin Password**. Leave **Enter the old password** empty, type the new password in **Enter the new password** and again in **Confirm new password**, then press **Enter** ([References](#references)). The firmware shows a password once it is set. On other computers, the setting is usually under **Security** or **Passwords**.
3. **Check Secure Boot** in the same setup screens: **Secure Boot → Secure Boot Enable** shows **Enabled** (it needs UEFI boot mode, which Part 3 kept). If it shows **Disabled**, select **Enabled**.
4. **Apply** and **Exit**; the computer restarts and asks for the disk passphrase as before.
5. **Confirm from Ubuntu:**

    ```bash
    mokutil --sb-state           # SecureBoot enabled
    ```

6. **Continue with the [local workstation setup](../plan.md#local-workstation-setup-ubuntu-2404):** the setup script, which also turns on the firewall and sets the screen lock for every user, locked against change (after 60 minutes without activity, with the operator locking it by hand (`Super`+`L`) whenever leaving it: a departure from the CIS Benchmarks' 15 minutes at most, recorded in the [decision log](../plan.md#decision-log) on 2026-12-22); then the [workstation Bitwarden setup guide](workstation-bitwarden.md) and the [workstation YubiKey setup guide](workstation-yubikey.md) (on a replacement workstation, its section on a new machine), and the rest.

No boot loader (GRUB) password is set, a deviation from the CIS Benchmarks' boot loader password recommendation recorded in the [decision log](../plan.md#decision-log) and now under review (see the warning below). The firmware password protects the firmware's boot settings, and Secure Boot verifies the boot loader and the kernel but not the `initramfs` on the unencrypted `/boot` partition. GRUB's recovery mode is also the way back in when both YubiKeys are lost ([workstation YubiKey setup guide](workstation-yubikey.md)), and a password there would add another credential to that path.

> [!WARNING]
> The [project review](../../reviews/project-review-2026-12-27.md) of 2026-12-27 (finding `11a`) found two of the reasons recorded for the deviation wrong (that Secure Boot protected the boot chain, and that editing a boot entry reached nothing without the disk passphrase): Secure Boot does not verify the `initramfs`, and anyone at the keyboard can edit a boot entry, for example adding `break` to the kernel command line, which "spawns a shell in the initramfs image" before the disk is unlocked, from which `/boot` can be changed. The deviation stands until the operator answers the brief in the [step 1.2 spec](../../specs/phase-1/1.2-security-governance.md#pending-decisions-2026-12-28-review-finding-11a-the-workstations-boot-chain).

## Part 7: Two Firefox profiles

Firefox keeps the project's sign-ins apart from the operator's personal ones in two profiles, each with its own cookies, sign-ins and history: **`russetleaf`**, the default, for all project work (the Workspace account, AWS, Cloudflare, GitHub, Slack), and **`personal`**, only for the personal Google Account and Microsoft account, opened for the [break-glass kit](break-glass-kit.md)'s cloud copies and closed after. A personal sign-in is never made in `russetleaf`.

1. **Create them once,** with Firefox closed completely (Ctrl+Q; its open tabs reopen afterwards). The first line checks that no Firefox is still running, since the Profile Manager opens only then:

    ```bash
    pgrep -x firefox >/dev/null && echo "Firefox is still running: quit it first" || firefox --ProfileManager
    ```

    In the Profile Manager, rename the existing profile (`default` on a new installation) to `russetleaf`, create a new profile named `personal` with the folder it suggests, and start Firefox with `russetleaf` selected, leaving it as the profile used without asking.
2. **Open `personal` when needed,** as a separate Firefox beside `russetleaf`, then quit it (Ctrl+Q in its window) when the work is done:

    ```bash
    firefox -P personal --no-remote >/dev/null 2>&1 &
    ```

    `-P` starts "with the named `<profile>`" and `--no-remote` keeps it a separate instance ([Firefox command-line parameters](https://github.com/mozilla-firefox/firefox/blob/main/browser/docs/CommandLineParameters.md)). `russetleaf` opens the same way with `-P russetleaf`.
3. **Check which profile is running:** Firefox shows no profile name on its windows, so check from a terminal: `pgrep -a firefox | grep -v contentproc` lists each instance, and a profile started with `-P personal` shows it; `cat ~/snap/firefox/common/.mozilla/firefox/profiles.ini` lists both profiles, with `Default=1` on `russetleaf`.

If a personal account was signed in to the project's profile before the split, sign it out there: Google's profile picture, then **Sign out of all accounts**, then sign back in with the Workspace account only, removing the personal account from Google's account list; and the personal Microsoft account from OneDrive's profile picture.

## Part 8: Check the operator console command

The setup script (Part 6, step 6) installs the operator console's short command, `rl-console`, as a copy of the clone's `scripts/workstation/rl-console.sh` at `~/.local/bin/rl-console` (mode 0555), with its library at `~/.local/lib/rl-console/common.sh` (mode 0444, in a folder left at mode 0555), the only library the installed command loads, outside every clone (the script counts as installed only when it is installed in `~/.local/bin`; any other copy is a clone's and loads `../lib/common.sh` beside its own folder; both rules pending the operator: quiet-interface decision 8, in `docs/specs/phase-1/quiet-interface.md`), as `rl-agent-push` and `rl-agent-gh` are installed (quiet-interface decision 7, answered D on January 1, 2027), and the packages the console uses: `tmux` for its panes, `libnotify-bin` for its desktop notifications (`notify-send`), `wl-clipboard` for copying (`wl-copy`) and `procps` (`pgrep`). Before it builds a console, `rl-console` checks that the clone is on `main`, with no staged, unstaged or untracked changes (`git status --porcelain`) and not behind its last-fetched `origin/main`, and names what it found and asks before opening on anything else ([operator console guide](operator-console.md#daily-use)).

1. **Check the command and its packages,** in a new terminal opened after the setup script has run:

    ```bash
    command -v rl-console
    stat -c '%a %F %n' ~/.local/bin/rl-console ~/.local/lib/rl-console ~/.local/lib/rl-console/common.sh
    tmux -V
    command -v notify-send wl-copy pgrep
    ```

    **Expected:** `command -v rl-console` prints `<home>/.local/bin/rl-console`; `stat` prints `555 regular file <home>/.local/bin/rl-console`, `555 directory <home>/.local/lib/rl-console` and `444 regular file <home>/.local/lib/rl-console/common.sh`; `tmux -V` prints `tmux 3.4` (the version Ubuntu 24.04 ships); and the last line prints three paths, `/usr/bin/notify-send`, `/usr/bin/wl-copy` and `/usr/bin/pgrep`.

    - **`command -v rl-console` prints nothing while `stat` prints all three lines:** `~/.local/bin` is not on the `PATH` of this shell. The setup script adds a line to `~/.bashrc` that puts `~/.local/bin` on the `PATH` of every new shell, so open a new terminal and repeat the check. If `rl-console` is still not found, check that the line is there:

        ```bash
        grep -cF '"${HOME}/.local/bin:${PATH}"' ~/.bashrc
        ```

        **Expected:** `1` or more (the count of lines in `~/.bashrc` holding the setup script's `export PATH="${HOME}/.local/bin:${PATH}"`, matched as fixed text). If it prints `0`, the setup script stopped before it set up the shell: run it again, as in the last bullet.
    - **`stat` prints a mode other than `555` for `rl-console`, or no line for the library folder or `common.sh`:** `~/.local/bin/rl-console` is a file of another origin, which the setup script leaves as it is, with the warning `exists and is neither a link nor an installed rl-console; left as it is` (a link left from an earlier install is replaced without a warning). Inspect it:

        ```bash
        ls -l ~/.local/bin/rl-console
        ```

        **Expected:** a line that starts with `-` (a plain file). Move it aside, so the setup script can put its copy in its place:

        ```bash
        mv ~/.local/bin/rl-console ~/.local/bin/rl-console.old
        ls -l ~/.local/bin/rl-console.old
        ```

        **Expected:** no output from `mv`, then a line for `rl-console.old` that starts with `-`. Then run the setup script again, as in the last bullet, and repeat this step's check.
    - **Both print nothing:** the setup script did not finish. Run it again, in a block of its own, since it prompts, unless `sudo`'s 15-minute timestamp is still valid: before step 4 of the [workstation YubiKey setup guide](workstation-yubikey.md#part-2-sudo-with-a-yubikey-and-the-password)'s Part 2, `sudo` in the script asks only `[sudo] password for <user>`; from that step on, it asks for a YubiKey touch first (the key blinks and the terminal shows "Please touch the device."; no PIN), then `[sudo] password for <user>`. The password is the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`:

        ```bash
        ~/GitHub/russetleaf-docs/scripts/workstation/setup-ubuntu.sh
        ```

        **Expected:** the script ends without an error, with a line `==> rl-console (<home>/.local/bin/rl-console, <home>/.local/lib/rl-console)` among its steps; if it stops with an error, read its last error and fix that first. Then open a new terminal and repeat this step's check.
2. **Check the tools the console runs and the sign-in to Claude Code,** once the [workstation YubiKey setup guide](workstation-yubikey.md) is done:

    ```bash
    command -v claude watch python3
    claude auth status --text
    ```

    **Expected:** three paths, one for each of `claude`, `watch` and `python3`; then the sign-in status naming the Claude Code account, with no error. `claude auth status` "Exits with code 0 if logged in, 1 if not" (Claude Code's CLI reference). Only when it reports that Claude Code is not signed in, sign in, in a block of its own, since it waits for a sign-in in the browser:

    ```bash
    claude auth login
    ```

    **Expected:** `claude auth login` signs in to the Anthropic account ("Sign in to your Anthropic account", the CLI reference): it opens Anthropic's sign-in page in the browser, in the `russetleaf` Firefox profile (Part 7), where the operator signs in with the Claude account that Claude Code uses; the CLI reference names neither the screens nor where that account's sign-in is kept, so check on the screen and confirm each screen with its main button. The terminal then reports the sign-in. Run this step's first block again; it shows the account.
3. **Fetch the clone,** in a block of its own, since the fetch uses the SSH remote and asks for a touch of the YubiKey plugged in (the SSH key, no PIN; the terminal shows `Confirm user presence` and the key blinks), unless a connection to GitHub opened in the last 10 minutes is reused:

    ```bash
    git -C ~/GitHub/russetleaf-docs fetch origin
    ```

    **Expected:** after the touch, no output, or lines that start `From github.com:russetleaf/russetleaf-docs` and name the branches that moved. If it fails because the key was not touched in time, run it again and touch the key when it blinks.
4. **Check the clone and the console's files:**

    ```bash
    git -C ~/GitHub/russetleaf-docs status --short --branch
    test -f ~/GitHub/russetleaf-docs/tools/claude_console.py && echo "console tool found"
    grep -q claude_tasks_hook.py ~/GitHub/russetleaf-docs/.claude/settings.json && echo "tasks hook installed"
    ```

    **Expected:** the status is one line, `## main...origin/main`, with no `[ahead <n>]` or `[behind <n>]` after it and no file listed below it, then `console tool found` and `tasks hook installed`. If `tasks hook installed` is missing, the clone does not have the quiet-interface hooks: the console still opens, but pane 4 shows `no data yet`. If the status names another branch, says `ahead` or lists files, the clone holds work that is not on `main`, possibly a coding agent's: do not open the console; find out whose work it is and have it committed to its own branch or removed, then repeat step 3 and this step. If it says `behind`, bring `main` up to date, in a block of its own, since the pull also asks for a touch of the YubiKey plugged in (the SSH key, no PIN; `Confirm user presence`), unless a connection to GitHub opened in the last 10 minutes is reused:

    ```bash
    git -C ~/GitHub/russetleaf-docs pull --ff-only
    ```

    **Expected:** after the touch, `Updating <commit>..<commit>` and `Fast-forward`, with the files changed. `Not possible to fast-forward, aborting.` means `main` has local commits: stop, as for `ahead`. Then repeat this step's check.
5. **Check the terminal's size and that the session does not exist yet,** in a maximized terminal window:

    ```bash
    stty size
    tmux -L rl-console has-session -t =rl-console 2>/dev/null && echo "rl-console exists" || echo "no rl-console session"
    ```

    **Expected:** two numbers, the terminal's rows then its columns: the console has no minimum size and builds its panes at whatever size the terminal has, and about `160` columns or more gives each pane the width the layout is planned for (at fewer, the panes are narrower and their lines wrap or are cut, and `Ctrl+b` then `z` fills the window with the active pane for reading at a large font, the same keys again putting it back); then `no rl-console session`. If it says `rl-console exists`, step 7 attaches to it instead of building it.
6. **Preview the `tmux` commands without running them:**

    ```bash
    rl-console --dry-run --no-attach
    ```

    **Expected:** a line `==> Building the tmux session rl-console`, then lines that each start with `tmux -L rl-console` (the console's own `tmux` server; the socket name is pending the operator; see the [naming standard](../../standards/naming.md#the-workstation)): one `new-session` whose command ends with `claude --session-id <id> --settings \{\"viewMode\":\"focus\"\}`, the `vi` key lines (`set-option -g mode-keys vi`, `set-option -g status-keys vi`, `set-option -s set-clipboard off`, `set-option -s copy-command wl-copy`, so `Enter` in copy mode also copies to the clipboard, and four `bind-key -T copy-mode-vi`), the `set-option` lines for the window and the session, four `split-window`, one `set-option -p -t %items remain-on-exit on`, the title lines (`select-pane -T` and `set-option -p ... @rl_title`), three `select-pane -d`, one `new-window` named `shell`, one `select-window -t =rl-console:work` and one `select-pane -t %claude`; then the line `Session rl-console built (Claude Code session <id>, new).` Nothing is created, and no session ID is saved; a dry run asks no question and does not check the clone. If it instead prints the one line `error: ~/.local/lib/rl-console/common.sh is missing; run scripts/workstation/setup-ubuntu.sh again from the russetleaf-docs clone to install it` and exits with code 78, the installed command has no library: run the setup script again, as in step 1's last bullet, then repeat step 1's check and this step. `rl-console --help` works without the library.
7. **Open the console** with a new Claude Code session (`--new` skips the question about resuming an earlier console's session):

    ```bash
    rl-console --new
    ```

    **Expected:** no question about the clone, since step 4 left it on `main`, clean and up to date (otherwise `rl-console` names what it found, with the changed and untracked files from `git status --porcelain`, and asks `Open the console on <branch> anyway? [y/N]`: press `Enter`, which stops it, and go back to step 4); the line `==> Building the tmux session rl-console`, then the `tmux` session, whose status line at the bottom names two windows, `work` (the current one) and `shell` (a spare shell), with the `work` window's five panes and their titles on the top borders: `1 claude` and `2 conversation` on top, `3 decisions, approvals and pace`, `4 agents` and `5 open items` on the bottom. Pane 1 is active and shows Claude Code's prompt at the bottom of the pane. Pane 2 shows `no data yet: waiting for` and the transcript's path until Claude Code writes the session's transcript, then `== session <id> ==`. Pane 3 shows a `Pace:` line and a `Waiting approvals:` line at its top, then a `Decisions:` line and the ranked items. Pane 4 shows `Background work: no data yet` until Claude Code's first reply. Pane 5 shows the top of `open-items.md` with a status line at its bottom that starts `q quits · prefix+z zooms`.
8. **Check the renderer:** in pane 1, type `/tui` and press `Enter`.

    **Expected:** Claude Code prints `Current renderer: fullscreen. Usage: /tui <classic|fullscreen>`. If it names the classic renderer, see the operator console guide's [If something goes wrong](operator-console.md#if-something-goes-wrong).
9. **Send a first message:** in pane 1, send a message that makes one tool call, such as *How many files does the tools folder hold?*

    **Expected:** pane 1 shows the prompt, one summary line for the tool call and the reply (focus view); pane 2 shows `== session <id> ==`, then the message under a heading `── <time> operator` and the reply under `── <time> reply`, without the tool call.
10. **Detach and attach again:** press `Ctrl+b`, then `d`.

    **Expected:** the shell the console was opened from comes back, with the line `Session rl-console built (Claude Code session <id>, new).` above the line `[detached (from session rl-console)]`. Attach again:

    ```bash
    rl-console
    ```

    **Expected:** the line `Session rl-console exists; attaching.`, then the five panes as they were, with Claude Code still running in pane 1.

These steps are the operator console guide's Parts 1 and 2, run with the short command. The [operator console guide](operator-console.md)'s Part 3 covers the rest of the first run, from zooming and scrolling the panes to ending the console and bringing it back, and its daily use.

## Checks

- [ ] `hostnamectl --static` shows the name from the naming convention (`rl-onprem-ws01` for the first workstation).
- [ ] The image's checksum was `OK`, from a checksum file with a good signature from Ubuntu's key, fingerprint `8439 38DF 228D 22F7 B374  2BC0 D94A A3F0 EFE2 1092` (Part 1).
- [ ] The computer asks for the disk passphrase at every start, before the login screen.
- [ ] `lsblk -o NAME,TYPE,FSTYPE,SIZE,MOUNTPOINTS` shows the main partition as `crypto_LUKS`, with an unlocked `crypt` device holding the system (`/`).
- [ ] Firmware setup (**F2**) asks for the administrator password before a setting can be changed, and the password is in Bitwarden.
- [ ] `mokutil --sb-state` prints `SecureBoot enabled`.
- [ ] After the setup script: `gsettings get org.gnome.desktop.session idle-delay` prints `uint32 3600`, `gsettings get org.gnome.desktop.screensaver lock-enabled` prints `true`, and `gsettings writable org.gnome.desktop.session idle-delay` prints `false` (the setting is locked).
- [ ] After the setup script: `sudo ufw status verbose` shows `Status: active` and `Default: deny (incoming), allow (outgoing)`.
- [ ] The new items are in Bitwarden, and the disk passphrase is memorized.
- [ ] `profiles.ini` lists the Firefox profiles `russetleaf` (with `Default=1`) and `personal`, and `russetleaf` has no personal Google or Microsoft sign-in (Part 7).
- [ ] After the setup script: `command -v rl-console` prints `<home>/.local/bin/rl-console`, an installed copy (mode 0555, not a link) with its library in `~/.local/lib/rl-console/`, and `tmux -V` prints `tmux 3.4` (Part 8).

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- Anthropic: ["CLI reference"](https://code.claude.com/docs/en/cli-reference) (`claude auth login` and `claude auth status`, Part 8), checked 2026-12-31
- Dell: ["OptiPlex 9020 Mini Tower Owner's Manual"](https://dl.dell.com/topicspdf/optiplex-9020-desktop_owners-manual2_en-us.pdf) (System Setup with F2, the one-time boot menu with F12, **SATA Operation**), checked 2026-11-27
- Dell: ["How to set an admin password in the BIOS"](https://www.dell.com/support/kbdoc/en-us/000219905/how-to-set-an-admin-password-in-the-bios) (what the administrator password protects; **Security** or **Passwords**, by model), checked 2026-11-27
- Center for Internet Security: ["CIS Ubuntu Linux 24.04 LTS Benchmark"](https://www.cisecurity.org/benchmark/ubuntu_linux) (the screen-lock, firewall and boot recommendations), checked 2026-11-27
- Ubuntu: ["Ubuntu 24.04 releases"](https://releases.ubuntu.com/24.04/) (the images, `SHA256SUMS` and `SHA256SUMS.gpg`), checked 2026-11-24
- Ubuntu: ["How to verify your Ubuntu download"](https://ubuntu.com/tutorials/how-to-verify-ubuntu) (the signature and checksum checks; its examples use an older release and key), checked 2026-11-24
- Ubuntu: ["Create a bootable USB stick"](https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/) (Disks, **Restore Disk Image…**; Rufus on Windows), checked 2026-11-24
- Ubuntu: ["Install Ubuntu Desktop"](https://ubuntu.com/desktop/docs/en/latest/tutorial/install-ubuntu-desktop/) (the installer's screens and disk encryption; written for 26.04) and the earlier 24.04 tutorial, ["Install Ubuntu desktop"](https://ubuntu.com/tutorials/install-ubuntu-desktop) (the encryption options on 24.04 media, TPM encryption as experimental, Intel RST, the boot-menu keys), checked 2026-11-24
