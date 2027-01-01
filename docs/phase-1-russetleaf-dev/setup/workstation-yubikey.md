# Setup guide: the YubiKeys on the workstation (SSH and sudo)

The step-by-step procedure for using the two YubiKeys on the Ubuntu workstation ([local workstation setup](../plan.md#local-workstation-setup-ubuntu-2404)): **SSH keys held on the YubiKeys** for GitHub and GitLab, and **`sudo` that needs a YubiKey touch as well as the password**. The keys themselves, and the accounts they protect, are covered by the [account sign-in setup guide](account-sign-in.md) and [ADR 1056](../adr/1056-aws-root-mfa-two-security-keys.md).

Both keys are **YubiKey Security Key NFC** (FIDO2 and U2F): **`yubikey-primary`**, carried on the keychain for daily use, and **`yubikey-backup`**, kept in the safe as the backup. Each is registered everywhere below, so losing one never locks the operator out.

## What each key protects

| Use | How it is protected |
|---|---|
| SSH to GitHub and GitLab (push, pull, `gh`) | A **security-key SSH key** per YubiKey (`ed25519-sk`): a new connection needs the key plugged in and a touch, and is reused for 10 minutes of activity, so a copied `~/.ssh` folder is useless without the YubiKey. Day-to-day work uses only GitHub; the keys are registered on GitLab too so that, if GitHub is lost, the repos can be restored from their GitLab mirrors, or work can continue there, at once ([disaster recovery plan](../disaster-recovery.md)), and the yearly renewal proves it |
| Commit signing | A separate key file, `~/.ssh/id_ed25519_russetleaf_git_signing`, used with the project's Git identity (the Workspace address) in RussetLeaf repos only, with a **passphrase** (kept in Bitwarden) and unlocked once per session through `ssh-agent`, registered only as a **signing** key, on GitHub and on GitLab, with no expiry date. A YubiKey could hold it, but this model (FIDO2 only, with no cached-touch setting) would ask for a touch on every commit, and again for every commit a rebase rewrites; the passphrase protects the file instead (Part 1, step 5) |
| `sudo` and `sudo -i` | **A YubiKey touch, then the password** (`pam_u2f`); the touch is needed again only when `sudo`'s 15-minute timestamp expires |
| Graphical admin prompts (polkit), the login screen, and the disk encryption passphrase at boot | The password or passphrase only |

## Before starting

Have these ready:

- **Both YubiKeys**, each with a FIDO2 [PIN](account-sign-in.md#generated-passwords-and-passphrases) (8 digits, `0-9` only; set with `ykman fido access change-pin`).
- **The setup script run** ([`setup-ubuntu.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/workstation/setup-ubuntu.sh)), which installs `libpam-u2f` and `pamu2fcfg`; OpenSSH and `libfido2`, which security-key SSH keys need, come with Ubuntu.
- **Bitwarden open**, for the signing key's passphrase ([workstation Bitwarden setup guide](workstation-bitwarden.md)).
- For Part 2, **a second terminal with a root shell** (`sudo -i`, which asks `[sudo] password for <user>`: the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`), kept open until the checks pass, so a mistake in the PAM files can be undone.

## Part 1: SSH keys on the YubiKeys

1. **Create one SSH key per YubiKey,** with the current year in the file name and the comment, so each yearly generation ([Renewing the keys every year](#renewing-the-keys-every-year)) has its own names, and the workstation's hostname at the start of the comment ([naming convention](../adr/1041-naming-convention.md)), so the key lists on GitHub and GitLab show which machine each key belongs to. Each command is complete on one line (`$(hostname)` fills in the hostname and `$(date +%Y)` the year), so it can be copied on its own. Plug in `yubikey-primary` only, and touch it when it blinks:

    ```bash
    ssh-keygen -t ed25519-sk -O application=ssh:russetleaf -C "$(hostname) yubikey-primary $(date +%Y)" -f ~/.ssh/id_ed25519_sk_primary_"$(date +%Y)"
    ```

    Then swap to `yubikey-backup`:

    ```bash
    ssh-keygen -t ed25519-sk -O application=ssh:russetleaf -C "$(hostname) yubikey-backup $(date +%Y)" -f ~/.ssh/id_ed25519_sk_backup_"$(date +%Y)"
    ```

    `ssh-keygen` asks for a touch but not for the FIDO2 PIN: a key that is not resident (no `-O resident`) and not created with `-O verify-required` needs only proof that someone is present at the YubiKey, both to create it and to use it. Press Enter at the passphrase prompts: the files hold only a handle that is useless without its YubiKey. (A key that does not support Ed25519 fails with `invalid format` or `feature not supported`; the Security Key NFC supports it.)

    Expected, for each command: `Generating public/private ed25519-sk key pair.`, then `You may need to touch your authenticator to authorize key generation.`, the two passphrase prompts, then `Your identification has been saved in /home/<user>/.ssh/id_ed25519_sk_<primary or backup>_<year>` and `Your public key has been saved in` the same path with `.pub`, followed by the key's fingerprint and its comment. Then `ls ~/.ssh/id_ed25519_sk_*_"$(date +%Y)"*` lists four files: the primary and the backup key, each with its `.pub`.
2. **Register both public keys** on GitHub and on GitLab, each with its comment as the title (for example `rl-onprem-ws01 yubikey-primary 2026` and `rl-onprem-ws01 yubikey-backup 2026`). Print a key with `cat ~/.ssh/id_ed25519_sk_primary_<year>.pub`, triple-click the line to select all of it, and copy the whole line: the key type `sk-ssh-ed25519@openssh.com` (an OpenSSH type name, not an email address), the key itself, and the comment, separated by spaces.
    - **GitHub:** profile picture → **Settings** → in the **Access** section of the sidebar, **SSH and GPG keys** → **New SSH key**. Fill in the **Title**, choose the key type for **authentication** (GitHub offers authentication or signing), paste the line into **Key**, select **Add SSH key**. GitHub asks for a YubiKey before the first key is added (its **sudo mode**) and not again for the second while the session stays in sudo mode.
    - **GitLab:** avatar → **Edit profile** → in the left sidebar, **Access → SSH keys** → **Add new key**. Paste the line into **Key**, fill in the **Title**, set **Usage type** to **Authentication** (the default is **Authentication & Signing**), keep the default **Expiration date** (one year from the day the key is added), and select **Add key**. The date is optional on GitLab.com; it is kept so that the [yearly renewal](#renewing-the-keys-every-year) happens, which also proves that the YubiKeys and a restore from GitLab still work. Record the date in Bitwarden: open the GitLab login item, select **Edit**, and under **Custom fields** select **New custom field**, with the type **Text**, the **Name** `SSH keys expire (workstation)` and the date as the **Value**; then **Save**. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for `GitLab personal - operator login`; exactly one item is found, and it shows the custom field `SSH keys expire (workstation)` with the same date as GitLab's **SSH keys** page. GitLab emails a warning seven days before the date; renew the keys before it ([Renewing the keys every year](#renewing-the-keys-every-year)).

    Expected: on GitHub's **SSH and GPG keys** page, both titles under **Authentication keys**, each with its `SHA256:` fingerprint; on GitLab's **SSH keys** page, both titles, each with the usage type **Authentication** and the expiry date a year from today. `ssh-keygen -lf ~/.ssh/id_ed25519_sk_primary_"$(date +%Y)".pub` (and the same for `backup`) prints the same `SHA256:` fingerprint that GitHub shows for that title.
3. **Point SSH at them** in `~/.ssh/config`, readable only by the operator, and let one touch serve a burst of pushes. A new Ubuntu install has no `~/.ssh/config`; the block below creates it, with the year filled in, and replaces any file already there, so first check, read-only, that there is none:

    ```bash
    ls -l ~/.ssh/config 2>&1
    ```

    Expected: `ls: cannot access '/home/<user>/.ssh/config': No such file or directory`. If the file exists, do not run the block below: show it with `cat ~/.ssh/config` (it holds settings, not keys), and add the `Host github.com gitlab.com` section below to it with `vim ~/.ssh/config` instead, keeping the lines already there. Otherwise create it:

    ```bash
    cat >~/.ssh/config <<EOF
    Host github.com gitlab.com
        IdentityFile ~/.ssh/id_ed25519_sk_primary_$(date +%Y)
        IdentityFile ~/.ssh/id_ed25519_sk_backup_$(date +%Y)
        IdentitiesOnly yes
        IdentityAgent none
        ControlMaster auto
        ControlPath ~/.ssh/cm-%C
        ControlPersist 10m
    EOF
    chmod 600 ~/.ssh/config
    ```

    `IdentitiesOnly yes` makes SSH offer only these two keys, never the signing key. `IdentityAgent none` makes it use the key files directly, in the order listed, rather than through the desktop session's SSH agent: that agent loads every key in `~/.ssh` at login and offers them in its own order, so with `yubikey-backup` in the safe a connection would first fail with `signing failed for ED25519-SK ... agent refused operation` before trying `yubikey-primary`, and the touch prompt would come from the agent instead of the terminal. The YubiKey keys have no passphrase, so the agent adds nothing for them. Commit signing (step 5) still uses the agent, which Git reaches on its own.

    **Connection reuse:** the first push or pull opens an authenticated connection (one touch) and keeps it open; later pushes and pulls to the same host reuse it without a touch, until it has been idle for 10 minutes. The socket lives in `~/.ssh`, which only the operator can write to, as the `ssh_config` manual recommends. `ssh -O exit git@github.com` (or `git@gitlab.com`) closes it at once, for example before leaving the workstation unlocked. Anyone using the operator's logged-in session during that window can push without a touch, so the window stays short. A program that runs Git without a terminal, such as a coding agent, cannot show the touch prompt (`Confirm user presence`), so the YubiKey only blinks, and a request that is not touched in time fails with a misleading `incorrect passphrase` error. Before such a program pushes or pulls, the operator opens the connection from a terminal, with `ssh -T git@github.com` (or `git@gitlab.com`) and a touch; the program's Git commands then reuse it for the next 10 minutes.

    **Keep Git on SSH:** rewrite every HTTPS address for GitHub and GitLab to SSH, so no Git command can reach them with a stored token instead of a security key, whatever address it is given (decision log, 2026-12-07):

    ```bash
    git config --global url."git@github.com:".insteadOf https://github.com/
    git config --global url."git@gitlab.com:".insteadOf https://gitlab.com/
    ```

    Installing or updating pre-commit's hooks clones them from GitHub, so it also goes over SSH and needs a touch. In this repo, Claude Code's `tools/claude_guard_hook.py` also refuses any command that routes Git around SSH or reads a credential cache ([risk register](../../security/risk-register.md), R18).

4. **Test:** `ssh -T git@github.com` and `ssh -T git@gitlab.com` each ask for a touch and greet the user (GitHub: `Hi <user>! You've successfully authenticated, but GitHub does not provide shell access.`; GitLab: `Welcome to GitLab, @<user>!`). The first connection to each asks to confirm the host's fingerprint; compare it with [GitHub's SSH key fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) and [GitLab.com's SSH host key fingerprints](https://docs.gitlab.com/user/gitlab_com/) (section "SSH host keys fingerprints") before answering `yes`. Then `git config --global --get-regexp '^url\.'` lists the two rewrites, and `git ls-remote https://github.com/russetleaf/russetleaf-docs.git HEAD` prints a commit ID after a touch (or at once, reusing an open connection): the HTTPS address went over SSH.
5. **Set up commit signing and the project's Git identity.** Commits are signed with an Ed25519 key file that has a passphrase, not with the YubiKeys (see the table above), and is never used to sign in. RussetLeaf repos use the project's identity, the operator's Workspace address, so no personal address reaches the public history; other repos on the machine keep their own settings.
    1. **Create the signing key.** Generate a [passphrase](account-sign-in.md#generated-passwords-and-passphrases) in Bitwarden first (six words, separated by `-`, capitalized, with a number) and save it in a new item named **rl-onprem-ws01 - RussetLeaf Git signing key**. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for `rl-onprem-ws01 - RussetLeaf Git signing key`; exactly one item is found, with its **Password** filled, without revealing or copying it. Enter the passphrase when `ssh-keygen` asks:

        ```bash
        ssh-keygen -t ed25519 -C "$(hostname) russetleaf git signing" -f ~/.ssh/id_ed25519_russetleaf_git_signing
        ```

        The passphrase **works** when the key unlocks with it, copied from the item:

        ```bash
        ssh-keygen -y -f ~/.ssh/id_ed25519_russetleaf_git_signing
        ```

        Expected: it asks for the passphrase, then prints a line starting `ssh-ed25519`.

    2. **Write the project's Git settings** to their own file. The block replaces `~/.config/git/russetleaf.gitconfig` and appends a line to `~/.config/git/allowed_signers`, so first check, read-only, what is there:

        ```bash
        ls -l ~/.config/git/russetleaf.gitconfig ~/.config/git/allowed_signers 2>&1
        [ -f ~/.config/git/allowed_signers ] && cat ~/.config/git/allowed_signers
        ```

        Expected on a new workstation: `No such file or directory` for both files, and nothing more. If `allowed_signers` exists, it lists public keys only: when it already has a line for the Workspace address with the key of `~/.ssh/id_ed25519_russetleaf_git_signing.pub` (`cut -d' ' -f2 ~/.ssh/id_ed25519_russetleaf_git_signing.pub` prints the key to compare), leave out the block's last line (`printf ... >>`), so the line is not added twice; a line for the address with another key, an old signing key, is removed with `vim ~/.config/git/allowed_signers`, so the old key no longer verifies as the project's. If `russetleaf.gitconfig` exists, the block replaces it, which is intended.

        Then, replacing `<name>@russetleaf.dev` with the operator's Workspace address, run the whole block:

        ```bash
        email="<name>@russetleaf.dev"
        mkdir -p ~/.config/git
        cat >~/.config/git/russetleaf.gitconfig <<EOF
        [user]
            email = ${email}
            signingkey = ${HOME}/.ssh/id_ed25519_russetleaf_git_signing.pub
        [gpg]
            format = ssh
        [gpg "ssh"]
            allowedSignersFile = ${HOME}/.config/git/allowed_signers
        [commit]
            gpgsign = true
        [tag]
            gpgsign = true
        EOF
        printf '%s namespaces="git" %s\n' "${email}" "$(cut -d' ' -f1,2 ~/.ssh/id_ed25519_russetleaf_git_signing.pub)" >>~/.config/git/allowed_signers
        ```

        The `allowed_signers` line lets `git log --show-signature` check the project's signatures on the workstation.
    3. **Set the Git user name** globally, so every repo on the machine, RussetLeaf's and others, has one (Git refuses to commit without it, and a new Ubuntu install has no `~/.gitconfig`). The name appears in every commit, including in the public repos:

        ```bash
        git config --global user.name "<First name> <Last name>"
        ```

    4. **Apply them only to RussetLeaf repos:** an `includeIf` in the global Git configuration loads the file in any repo with a remote in the `russetleaf` organization or group, over SSH or HTTPS ([`git-config` conditional includes](https://git-scm.com/docs/git-config#_conditional_includes), Git 2.36 or later). Run the whole block:

        ```bash
        for url in git@github.com:russetleaf/** https://github.com/russetleaf/** git@gitlab.com:russetleaf/** https://gitlab.com/russetleaf/**; do
          git config --global "includeIf.hasconfig:remote.*.url:${url}.path" ~/.config/git/russetleaf.gitconfig
        done
        ```

        `git config --global` adds these lines at the end of the global file, so they override an earlier `user.email` or `user.signingkey`.

        The condition is the remote, so a new repo uses the project's settings only once its remote is added: add the remote (`git remote add origin git@github.com:russetleaf/<repo>.git`) **before the first commit**, and check with `git config user.email`, which shows the project address. A commit made before then carries the personal identity.
    5. **Register the public key** (`cat ~/.ssh/id_ed25519_russetleaf_git_signing.pub`, the whole line) with its comment as the title (for example `rl-onprem-ws01 russetleaf git signing`):
        - **GitHub:** as in step 2, with the key type for **signing**, so it appears under **Signing keys** only. GitHub shows a commit as **Verified** when its email is a verified address of the account, so the Workspace address must be one ([GitHub organization setup guide](github-organization.md)).
        - **GitLab:** as in step 2, with the **Usage type** **Signing** and the **Expiration date** cleared, so the key does not expire. GitLab shows commits signed with it as **Verified** when the Workspace address is a verified email of the account ([GitLab group setup guide](gitlab-group.md#part-2-notifications-to-the-workspace-address-once)), which matters if work moves to GitLab ([disaster recovery plan](../disaster-recovery.md)).

        The key is replaced only with the workstation, or at once if it may be compromised.
    6. **Unlock it once per session** with `ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing`, which asks `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`: the passphrase, copied from the **Password** of the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`. Expected: `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`. Git signs through the SSH agent, so commits made without a terminal, such as a coding agent's, also work while the key is unlocked; `ssh-add -D` clears it, for example before leaving the workstation unlocked. This relies on **one agent for the whole desktop session**: Ubuntu's session starts one and points every terminal at it (`SSH_AUTH_SOCK`, shown by `systemctl --user show-environment`). A shell startup file such as `~/.bashrc` must not start its own (`eval "$(ssh-agent -s)"`): each terminal would then get a separate agent, a key unlocked in one would be missing in the others and for programs started from them, and the extra agents keep running after their terminals close.
    7. **Test,** inside a RussetLeaf repo: `git config user.email` shows the Workspace address and `git config user.signingkey` the new key; after the next commit, `git log --show-signature -1` reports a good signature for the Workspace address, and the commit shows **Verified** on GitHub once pushed. Outside a RussetLeaf repo, `git config user.email` shows the global value.
6. **Put `yubikey-backup` back in the safe.**

## Part 2: `sudo` with a YubiKey and the password

The registered keys go in a **root-owned file** (`/etc/u2f_mappings`), not in the home folder, so a program running as the operator cannot add a key of its own. A fixed **origin** (`pam://russetleaf-workstation`) keeps the registration valid if the hostname changes.

Until step 4 adds the YubiKey, `sudo` asks only `[sudo] password for <user>`: the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`. From step 4 on, it asks for a touch of a YubiKey first ("Please touch the device."), then that same password.

1. **Open a root shell in a second terminal** (`sudo -i`, which asks `[sudo] password for <user>`: the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`) and leave it open until the checks below pass.
2. **Check for a `NOPASSWD` rule, and remove it if there is one.** A sudoers rule with `NOPASSWD` makes `sudo` skip authentication entirely, so neither the password nor the `pam_u2f` line added in step 4 is ever checked, and any program running as the operator becomes root without a prompt. In the root shell:

    ```bash
    grep -rn NOPASSWD /etc/sudoers /etc/sudoers.d/
    ```

    No output means there is none; go on to step 3. Otherwise each line of output is `<file>:<line>:<rule>`. Delete each rule that applies to the operator with `visudo`, which checks the syntax before it saves:
    1. Open the file: `EDITOR=vim visudo` for `/etc/sudoers`, or `EDITOR=vim visudo -f /etc/sudoers.d/<file>` for a drop-in file.
    2. In vim, type `:<line>` and Enter to go to the rule's line, check that it is the `NOPASSWD` rule, type `dd` to delete it, then `:wq` and Enter to save.
    3. Run `visudo -c`: every file reports `parsed OK`. Run the `grep` again: it prints nothing for the operator.
    4. In the other terminal, `sudo -k; sudo true` asks `[sudo] password for <user>`: the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`.

3. **Register both keys,** one command per key, each complete on its own line so that the YubiKey can be swapped between them. Run them in the **operator's own terminal, not the root shell**: there `${USER}` is `root`, so the keys would be registered for root, and once step 4 makes the key `required`, every `sudo` by the operator would be refused. With only `yubikey-primary` plugged in, start the file with its registration (touch it when it blinks; `sudo` asks `[sudo] password for <user>`: the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`, unless its 15-minute timestamp is still valid):

    ```bash
    pamu2fcfg -u "${USER}" -o pam://russetleaf-workstation -i pam://russetleaf-workstation | sudo tee /etc/u2f_mappings >/dev/null
    ```

    `sudo tee` writes the registration to the root-owned file and also prints it, so `>/dev/null` hides the copy on screen. Then swap to `yubikey-backup` and append its registration to the end of the same line (`-n` leaves out the user name); `sed -i` edits the file in place and prints nothing, so it needs no redirect (touch the YubiKey when it blinks; if more than 15 minutes have passed, `sudo` asks again for the workstation login password, from `rl-onprem-ws01 - login`):

    ```bash
    sudo sed -i "1s|\$|$(pamu2fcfg -n -o pam://russetleaf-workstation -i pam://russetleaf-workstation)|" /etc/u2f_mappings
    ```

    Check the result (any `sudo` prompt here is the same workstation login password, from `rl-onprem-ws01 - login`):

    ```bash
    sudo chown root:root /etc/u2f_mappings && sudo chmod 644 /etc/u2f_mappings && ls -l /etc/u2f_mappings && sudo awk -F: '{print NR": user "$1", "NF-1" keys"}' /etc/u2f_mappings
    ```

    It shows `-rw-r--r-- 1 root root` and a single line, `1: user <user>, 2 keys`, where `<user>` is the operator's own user name (`echo "${USER}"` in the operator's terminal), never `root`. If it shows `root`, correct the name before step 4: `sudo sed -i '1s/^root:/<user>:/' /etc/u2f_mappings`. The file holds `<user>:<primary-key>:<backup-key>`, public data only.
4. **Require the key for `sudo` and `sudo -i`:** add the `pam_u2f` line directly **above** `@include common-auth` in **both** `/etc/pam.d/sudo` and `/etc/pam.d/sudo-i`, then show the result (any `sudo` prompt here is still the password alone, from `rl-onprem-ws01 - login`, since the line takes effect only once written):

    ```bash
    sudo sed -i '/^@include common-auth$/i auth       required   pam_u2f.so authfile=/etc/u2f_mappings origin=pam://russetleaf-workstation appid=pam://russetleaf-workstation cue' /etc/pam.d/sudo /etc/pam.d/sudo-i && grep -n -B1 '^@include common-auth$' /etc/pam.d/sudo /etc/pam.d/sudo-i
    ```

    Each file shows the `pam_u2f.so` line once, directly above `@include common-auth`; run the command only once. `required` means the touch must succeed and the password (from `common-auth`) is still asked for; `cue` prints "Please touch the device.".
5. **Test in a new terminal** (not the root shell), each command for `sudo` (`/etc/pam.d/sudo`) and `sudo -i` (`/etc/pam.d/sudo-i`). `sudo -k` clears `sudo`'s timestamp, so each test asks again:
    1. With only `yubikey-primary` plugged in, `sudo -k; sudo true && echo PASS` and `sudo -k; sudo -i true && echo PASS` each show "Please touch the device.", then ask `[sudo] password for <user>` (the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`), and print `PASS`.
    2. The same two commands with only `yubikey-backup` plugged in.
    3. With no YubiKey plugged in, `sudo -k; sudo true || echo REFUSED` and `sudo -k; sudo -i true || echo REFUSED` each fail, even with the right password (from `rl-onprem-ws01 - login`, if asked), and print `REFUSED`.

    Only then close the root shell.
6. **Put `yubikey-backup` back in the safe.**

## Renewing the keys every year

The authentication keys are given GitLab's default one-year expiry on purpose (the date is optional on GitLab.com): the renewal it forces is a yearly check that both YubiKeys work, that the procedure is current, and that the repos can be cloned from GitLab, as a restore would need. A GitLab SSH key stops working for Git on its expiry date and cannot be extended: GitLab requires a new key. GitHub keys do not expire, but they are renewed at the same time, so each YubiKey has one current key for both services and the year in its names shows which generation it is. The new keys are created, registered and tested **before** the old ones are removed, so a working key is registered at every point. Start before the date in Bitwarden (GitLab's email arrives seven days before), with `yubikey-backup` taken out of the safe:

1. **Create the new keys:** Part 1, step 1. The new year goes into the names; the old files stay in place.
2. **Register them on GitHub and GitLab:** Part 1, step 2, with the new year in the titles. Replace the date in the Bitwarden custom field with the new expiry date.
3. **Test the new keys on their own,** without `~/.ssh/config`, so SSH cannot fall back to an old key. For each YubiKey, plugged in alone, and with its own file:

    ```bash
    ssh -F /dev/null -o IdentitiesOnly=yes -i ~/.ssh/id_ed25519_sk_primary_"$(date +%Y)" -T git@github.com
    ssh -F /dev/null -o IdentitiesOnly=yes -i ~/.ssh/id_ed25519_sk_primary_"$(date +%Y)" -T git@gitlab.com
    ```

    and the same with `id_ed25519_sk_backup_"$(date +%Y)"` and `yubikey-backup`. Each asks for a touch and greets the user, as in Part 1, step 4.
4. **Switch `~/.ssh/config` to the new keys:** close any open connections (`ssh -O exit git@github.com` and `ssh -O exit git@gitlab.com`), replace the old year in the two `IdentityFile` lines with the new one (with `vim ~/.ssh/config`), and repeat the test in Part 1, step 4.
5. **Clone a mirror from GitLab,** as a restore would, into a temporary folder that is deleted afterwards:

    ```bash
    tmp="$(mktemp -d)" && git clone git@gitlab.com:russetleaf/russetleaf-docs.git "${tmp}/russetleaf-docs" && git -C "${tmp}/russetleaf-docs" log -1 --oneline && rm -rf "${tmp}"
    ```

    The commit it prints is the latest one on `main` on GitHub. Record the result in an after-action report, as for the other exercises ([exercise program](../../exercises.md)).
6. **Remove the old keys,** only after steps 4 and 5 pass:
    - **GitHub:** profile picture → **Settings** → in the **Access** section of the sidebar, **SSH and GPG keys** → next to each old key, **Delete**.
    - **GitLab:** avatar → **Edit profile** → in the left sidebar, **Access → SSH keys** → next to each old key, **Remove** (the remove icon), then **Delete**. **Revoke** is only for a compromised key: on GitLab it also marks the commits a signing key has signed as **Unverified**, while **Delete** leaves them verified.
    - **The workstation:** `rm ~/.ssh/id_ed25519_sk_primary_<old-year> ~/.ssh/id_ed25519_sk_primary_<old-year>.pub ~/.ssh/id_ed25519_sk_backup_<old-year> ~/.ssh/id_ed25519_sk_backup_<old-year>.pub`.
7. **Put `yubikey-backup` back in the safe.**

The `pam_u2f` registration for `sudo` (Part 2) does not expire and is not renewed.

## A second or replacement workstation

Nothing in this guide is stored on the YubiKeys themselves: the SSH keys are not resident (the YubiKey holds the secret, and a handle file in `~/.ssh` on each machine points to it), and the `pam_u2f` registration lives in each machine's `/etc/u2f_mappings`. Each workstation therefore gets its own registrations, and adding or retiring one changes nothing on the others:

1. **Set up the new machine** with the setup script ([workstation configuration](../plan.md#4-configuration)), then follow Parts 1 and 2 on it, with its own hostname ([naming convention](../adr/1041-naming-convention.md)): the commands put it at the start of each key's comment, and the titles on GitHub and GitLab are the comments. The file names stay the same, since each machine has its own `~/.ssh`. Its keys are renewed every year in the same way.
2. **Commit signing:** follow Part 1, step 5 on the new machine, whose command puts the machine's hostname in the key's comment and title (for example `rl-onprem-ws02 russetleaf git signing`). A signing key is replaced, never copied, and commits signed by the old one stay verified after it is removed: GitHub stores a verification record with each commit when it is pushed and does not re-check it when a key is rotated, revoked or deleted, and GitLab keeps them verified when a key is deleted rather than revoked.
3. **Retire the old machine:** on GitHub and GitLab, delete every key the old machine used, authentication and signing, whatever its title (on GitLab with **Remove** and **Delete**, not **Revoke**); on the machine itself, delete `~/.ssh` and `/etc/u2f_mappings` before it is wiped or given away. When the new workstation replaces one on the same hardware, delete the old keys before adding the new ones. Then check that each account lists only the keys of the machines in use: `gh ssh-key list` (the `read:public_key` and `read:ssh_signing_key` scopes, [workstation configuration](../plan.md#4-configuration)), and GitLab's **SSH keys** page. Any other key, for example a key file from another computer, can push to the project's repos without a YubiKey: delete it, or replace it with a YubiKey key made on that computer as in Part 1.

## Checks

- [ ] `ssh -T git@github.com` and `ssh -T git@gitlab.com` work with each YubiKey and fail with none plugged in.
- [ ] `gh ssh-key list` shows only the current year's two `ed25519-sk` authentication keys and `<hostname> russetleaf git signing` (one set per workstation in use); GitHub lists the current year's two `ed25519-sk` keys, and no older ones, under **Authentication keys** (a subheading of **SSH keys** on the **SSH and GPG keys** page) and `<hostname> russetleaf git signing` (for example `rl-onprem-ws01 russetleaf git signing`) only under **Signing keys**; GitLab lists the two as **Authentication** and `<hostname> russetleaf git signing` as **Signing**, with no expiry date; a new commit shows **Verified** on GitHub.
- [ ] `ssh-keygen -y -P "" -f ~/.ssh/id_ed25519_russetleaf_git_signing` fails (the signing key has a passphrase), and the passphrase is in Bitwarden.
- [ ] Inside a RussetLeaf repo, `git config user.email` shows the Workspace address, and `git log --show-signature -1` reports a good signature for it.
- [ ] `sudo -l` lists no `NOPASSWD` entry for the operator.
- [ ] `sudo -k; sudo true` and `sudo -k; sudo -i true` each need a touch of either key and the workstation login password (from `rl-onprem-ws01 - login`), and fail without a key.
- [ ] `/etc/u2f_mappings` is owned by root and holds both keys.

## If something goes wrong

- **Lost `yubikey-primary`:** on GitHub and GitLab, delete its SSH key (`<hostname> yubikey-primary <year>`, one per workstation), delete `~/.ssh/id_ed25519_sk_primary_*`, and create and register a key on the replacement (Part 1, steps 1 and 2, the `yubikey-primary` command only), with its file in the first `IdentityFile` line of `~/.ssh/config`; rebuild `/etc/u2f_mappings` with `yubikey-backup` and the replacement (Part 2, step 3); then do the rest of the replacement in the [account sign-in setup guide](account-sign-in.md#if-something-goes-wrong).
- **`sudo` stops working after the PAM change:** in the root shell kept open in Part 2, remove the `pam_u2f.so` line from both files.
- **Both keys lost, or no root shell open:** boot into **recovery mode** (GRUB's **Advanced options**, then the **root** shell; on a default Ubuntu install it needs no root password; the disk encryption passphrase is asked for first), run `mount -o remount,rw /`, and remove the `pam_u2f.so` line from both files.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- OpenBSD: ["ssh-keygen(1) manual page (ed25519-sk keys and the FIDO authenticator options)"](https://man.openbsd.org/ssh-keygen), checked 2026-11-14 (and the installed `man ssh-keygen`, OpenSSH 9.6p1)
- OpenBSD: ["ssh_config(5) manual page (ControlMaster, ControlPath, ControlPersist)"](https://man.openbsd.org/ssh_config), checked 2026-11-14 (and the installed `man ssh_config`)
- OpenSSH: ["OpenSSH 8.2 release notes (FIDO/U2F support)"](https://www.openssh.org/txt/release-8.2), checked 2026-11-12
- Yubico: ["Securing SSH with FIDO2"](https://developers.yubico.com/SSH/Securing_SSH_with_FIDO2.html), checked 2026-11-12
- Yubico: ["pam-u2f"](https://developers.yubico.com/pam-u2f/), checked 2026-11-12 (and the installed `man pamu2fcfg` and `man pam_u2f`, version 1.1.0)
- Yubico: ["FIDO Commands (YubiKey Manager CLI)"](https://docs.yubico.com/software/yubikey/tools/ykman/FIDO_Commands.html), checked 2026-11-12
- GitHub: ["Adding a new SSH key to your GitHub account"](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/adding-a-new-ssh-key-to-your-github-account), checked 2026-11-14
- GitHub: ["Generating a new SSH key and adding it to the ssh-agent"](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/generating-a-new-ssh-key-and-adding-it-to-the-ssh-agent) (a key for a hardware security key), checked 2026-11-14
- GitHub: ["Telling Git about your signing key"](https://docs.github.com/en/authentication/managing-commit-signature-verification/telling-git-about-your-signing-key), checked 2026-11-14
- GitHub: ["Testing your SSH connection"](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/testing-your-ssh-connection), checked 2026-11-14
- GitHub: ["GitHub's SSH key fingerprints"](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints), checked 2026-11-14
- GitLab: ["GitLab.com settings"](https://docs.gitlab.com/user/gitlab_com/) (SSH host key fingerprints), checked 2026-11-14
- GitLab: ["Use SSH keys with GitLab"](https://docs.gitlab.com/user/ssh/) (adding a key, the `ED25519_SK` type, the optional expiry date and its notifications, removing a key, verifying the connection), checked 2026-11-14
- GitLab: ["Sign commits with SSH keys"](https://docs.gitlab.com/user/project/repository/signed_commits/ssh/) (section "Signed commits with removed SSH keys": Delete compared with Revoke), checked 2026-11-14
- Git: ["git-config"](https://git-scm.com/docs/git-config) (section "Conditional includes", `hasconfig:remote.*.url`), checked 2026-11-14 (and the installed `man git-config`, Git 2.43.0)
- GitHub: ["About commit signature verification"](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification) (section "Persistent commit signature verification"), checked 2026-11-14
- GitHub: ["Reviewing your SSH keys"](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/reviewing-your-ssh-keys) (deleting a key), checked 2026-11-14
