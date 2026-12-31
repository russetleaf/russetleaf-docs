# Setup guide: the break-glass kit and the backup key

The step-by-step procedure for the **break-glass kit** (Phase 1 [step 0.1](../plan.md#step-01-accounts-tools-and-budget-alert)): the project's **backup key** (an `age` key pair), the **printed copy** in the safe, and the **encrypted copy** in Google Drive and OneDrive. What the kit holds, and why, is in the [disaster recovery plan](../disaster-recovery.md#break-glass-kit); the choices behind this procedure are in the decision log (2026-11-05, and 2026-12-07 and 2026-12-20 for the backup key).

The kit lives in three places, so that losing any two still leaves a way back in:

| Copy | Where | Opened with | Covers |
|---|---|---|---|
| Working copy | Bitwarden | The master password and Bitwarden's two-step login | Day-to-day use |
| Printed copy | The safe, with `yubikey-backup` and a USB stick holding the backup key | Physical access to the safe | Losing Bitwarden access |
| Encrypted copy | Google Drive and OneDrive | A **passphrase the operator memorizes**, kept out of Bitwarden and the cloud | Losing the safe and Bitwarden access together |

The printed and encrypted copies hold only the **root credentials**: those that recover everything else. They are seven items from Bitwarden (listed in [Before starting](#before-starting)), plus Bitwarden's account email, two-step login recovery code and personal API key, which are kept out of the vault (the API key since 2026-12-27, decision log). Bitwarden's **master password** is not in the kit: like the kit passphrase, it is only memorized, so a stolen safe does not open the vault. Every other credential is reached through Bitwarden once it is open again, and, if Bitwarden itself is lost, from the encrypted export of the whole vault, renewed after every change and quarterly ([Part 4](#part-4-the-encrypted-export-of-the-bitwarden-vault)). So the printed kit changes only when a root credential changes, and the rest of the vault is never printed. This is the usual practice for offline emergency credentials, such as AWS's for the root user's credentials.

## The backup key

The backup key decrypts the backup copies in Cloudflare R2 ([step 2.5](../plan.md#step-25-disaster-recovery-copies)). It is an **`age` key pair with a post-quantum hybrid key** (ML-KEM-768 with X25519), made with `age` 1.4.0 or later, which replaced the GPG key before that key encrypted anything ([decision log](../plan.md#decision-log), 2026-12-07 and 2026-12-20; [cryptography inventory](../../security/cryptography.md)). The R2 copies hold every Secret and are kept where they could be recorded, so they need a post-quantum algorithm; `age`'s manual: "The post-quantum hybrid keys are secure against future quantum computers and are the recommended recipient type for most applications." Its public half, the **recipient** (a line starting `age1pq1`, about 1,960 characters long), is all the cluster holds. Its private half, the **identity** (a line starting `AGE-SECRET-KEY-PQ-1`), decrypts the copies.

The key is **not used for the copies in AWS**: those are encrypted with KMS keys, re-encrypted in the Backup account with that account's own keys, and protected by Object Lock, which already covers a compromised workload account; encrypting them with `age` as well would put this key in every routine restore and staging refresh ([ADR 1043](../adr/1043-database-encryption.md)). The R2 copy is outside AWS, where KMS cannot protect it, so `age` is its only encryption. The identity is needed only for a restore or the quarterly drill, so it is **kept only in the kit**, never on the workstation's disk or in the cluster ([disaster recovery plan](../disaster-recovery.md#break-glass-kit)):

- **encrypted with its own passphrase** (`age --passphrase`) on the USB stick in the safe, and inside the encrypted kit in Google Drive and OneDrive;
- the same encrypted file **printed** in the kit, about eight lines of text, in case the USB stick fails;
- its **recipient and passphrase** in the Bitwarden item `age russetleaf - backups key`.

`age`'s manual says of passphrase-protected identity files: "Note that passphrase-protected identity files are not necessary for most use cases, where access to the encrypted identity file implies access to the whole system." Here, access to the file does not give access to anything else: the USB stick leaves the safe for every drill and kit refresh, and holds nothing that opens the identity, so its passphrase keeps a lost or copied stick from giving away the key.

The USB stick itself is **not encrypted**. It holds the identity and the recipient, the two encrypted vault exports ([Part 4](#part-4-the-encrypted-export-of-the-bitwarden-vault)) and the server network router's encrypted configuration backup ([server network setup guide](server-network.md#part-5-backups-and-bios-passwords)). The identity stays encrypted with its passphrase; the recipient needs no protection; and the vault exports are encrypted with the memorized kit passphrase, like the cloud copies. The identity's passphrase is in the printed kit (in its Bitwarden item), so the safe is what protects the identity on the stick, as it protects the printed passwords; the kit passphrase is never written down, so the vault exports stay protected even if the safe is stolen. Encrypting the whole stick would add a third secret to keep, and would stop it opening on any computer at hand, which is why it is exFAT.

For a restore or a drill, `age` reads the encrypted identity file as it is and decrypts it in memory after asking for its passphrase, so no plain copy of the identity is written ([Using the key](#using-the-key)).

No YubiKey holds the key: moving a key onto a YubiKey ([improvement I1-1](../improvements.md)) was dropped with the move to `age` (decision log, 2026-12-07). Commits are signed with SSH, not this key ([workstation configuration](../plan.md#4-configuration)). The kit's encrypted copy and the vault exports stay encrypted with `gpg --symmetric` and the kit passphrase, which the move to `age` does not affect (decision log, 2026-12-07).

## Pending decision: how often the backup key is replaced

> [!IMPORTANT]
> This decision is pending the operator. Until it is answered, the key is replaced only on the events in [Replacing the backup key](#replacing-the-backup-key), and [ADR 1061](../adr/1061-credential-rotation.md) shows its interval as pending.

**Decision 1 of 1: how often the backup key is replaced.**

**The problem:** the GPG key this guide used to describe expired after two years, and [ADR 1061](../adr/1061-credential-rotation.md) set its interval as "Its expiry is extended every 2 years (the key itself is kept, so existing backups still decrypt)". An `age` key has no expiry: `age-keygen`'s manual lists the options `-pq=false`, `-o`, `-y` and `--version`, none of them a lifetime. So that interval no longer applies, and the ADR's rule that "Machine credentials are rotated on a schedule" needs an interval for the new key, or a recorded departure. Replacing the key means a new recipient in the cluster's backup job, a reprinted kit, and the old identity kept until the last R2 copy encrypted to it has expired (35 days).

**The standard:**

- NIST SP 800-57 Part 1 Rev. 5, *Recommendation for Key Management* (<https://doi.org/10.6028/NIST.SP.800-57pt1r5>), section 5.3.6, on the private key-transport key: "The cryptoperiod of the private key is the length of time during which any keys encrypted by the corresponding public key-transport key need to be decrypted." and "a cryptoperiod of no more than two years is recommended for a private key-transport key." On the public key-transport key: "a recommendation for the cryptoperiod is no more than one or two years." Before Table 1 ("Suggested cryptoperiods for key types"): "Longer or shorter cryptoperiods may be warranted, depending on the application and environment in which the keys will be used. However, when assigning a longer cryptoperiod than suggested below, serious consideration should be given to the risks associated with doing so (see Section 5.3.1)." Table 1 gives "Private Key Transport Key ≤ 2 years", with footnote 61: "In certain email applications where received messages are stored and decrypted at a later time, the cryptoperiod of a private key-transport key may exceed the cryptoperiod of the public key-transport key"; "Public Key Transport Key 1 to 2 years"; and "1 to 2 years" for both the private and the public static key-agreement key, the private one with footnote 63, the same allowance for stored messages. `age` encrypts each file's key to the recipient with HPKE, whose KEM is "MLKEM768-X25519" ([age specification](https://github.com/C2SP/C2SP/blob/main/age.md), "mlkem768x25519 recipient stanza"), so the identity is a long-term private key of either kind, and both figures apply.
- The vendor: no vendor guidance found on how long an `age` key is used; the pages searched were the [age README](https://github.com/FiloSottile/age), the [`age(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age.1.ronn) and [`age-keygen(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age-keygen.1.ronn) manuals at v1.4.0, and the SOPS page on [age identities](https://getsops.io/docs/usage/identities/age/), a comparable tool that keeps its `age` keys in a file and gives no interval either.

**Options:**

- **A: replace the key every year.** What gets built: the procedure in [Replacing the backup key](#replacing-the-backup-key), run yearly; a desktop reminder pair `rl-reminder-rotate-backups-key` two weeks before it is due ([ADR 1061](../adr/1061-credential-rotation.md)'s update of 2026-12-25: "Each scheduled rotation that no provider warns of also has a desktop reminder two weeks before it is due"), built at step 2.5 with the key; the ADR's row set to yearly. Cost: about 1 hour at step 2.5, then about 2 hours a year (a new key, the recipient in the cluster, a reprinted kit, the retired key deleted 35 days later); no money. Risk: each replacement touches the restore path once a year, which Part 1's test and the quarterly drill check. Leaves for later: nothing. Departure: none; the recipient is used for at most a year and the identity for a year and 35 days, within every figure in Table 1.
- **B: replace the key every two years.** What gets built: as A, every two years. Cost: about 1 hour at step 2.5, then about 2 hours every two years; no money. Risk: as A, half as often. Leaves for later: nothing. Departure: none. The recipient is used for at most two years, within Table 1's figures for the public key. The identity is kept for two years and 35 days, 35 days longer than Table 1 suggests for the private key, which footnotes 61 and 63 allow where stored data are decrypted later, as the R2 copies are, and which the text before the table allows "depending on the application and environment", with "serious consideration" of the risks.
- **C: replace the key only on events** (a suspected exposure, by the [break-glass kit compromise runbook](../../runbooks/break-glass-kit-compromise.md)). What gets built: [ADR 1061](../adr/1061-credential-rotation.md)'s row set to "on events", recorded as a controlled departure. Cost: about 15 minutes; no money. Risk: the key has no cryptoperiod, so a copy of the identity taken unnoticed decrypts every R2 copy made afterwards for as long as the key is used. Leaves for later: nothing. Departure: SP 800-57's cryptoperiods, and the ADR's rule for machine credentials; the limits that remain are that the identity is kept offline in the kit, encrypted with its passphrase, and decrypted only in memory for a restore or a drill.

**Recommendation: A.** It is the only option within every cryptoperiod in SP 800-57's Table 1 for the key's two possible kinds without relying on the allowance for stored data, and it puts the key on the same yearly cycle as the project's other keys in [ADR 1061](../adr/1061-credential-rotation.md), so one reminder habit covers them. Its cost is small because the R2 copies expire after 35 days, so a retired identity is kept only that long. B is also within the standard, at half the work; the difference is a year of exposure if a copy of the identity is taken unnoticed.

**What changed (2026-12-30, the review by the verifier):** Table 1's figure for the private key-transport key is "≤ 2 years", not "< 2 years"; the brief now quotes footnotes 61 and 63 and the sentence before the table that allows longer cryptoperiods. With them, B is no longer a departure: its 35 days beyond two years for the identity are the case the footnotes describe. The recommendation stays A, as the only option within the table's figures without that allowance; the decision stays pending.

## Before starting

Have these ready:

- **The workstation**, set up with [`setup-ubuntu.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/workstation/setup-ubuntu.sh), which installs `gnupg` (the kit's and the vault exports' encryption) and mise, with this repo cloned at `~/GitHub/russetleaf-docs`. **`age` comes from mise:** this repo's `.mise.toml` pins `age` 1.4.0 (decision log, 2026-12-20), which mise installs in the clone and Renovate keeps current; Ubuntu 24.04's own `age` package is 1.1.1, which has no post-quantum keys ("Support for post-quantum keys is built into age v1.3.0 and later", [age README](https://github.com/FiloSottile/age)).
- **The project's Bitwarden account open,** with the kit's seven items, as text in each item's fields or notes (not as attachments, which the kit cannot read). The generator in Part 2 finds them by these names, so each item is named exactly so (capitals aside); what each is for is in the [disaster recovery plan](../disaster-recovery.md#break-glass-kit). Three of them are in the `Shared accounts` collection of the project's organization ([account sign-in setup guide](account-sign-in.md#part-1-the-personal-google-account-microsoft-and-bitwarden)):
    - `age russetleaf - backups key`
    - `AWS russetleaf-management - root login`
    - `Google personal - operator login`
    - `Google Workspace russetleaf - operator login`
    - `Google Workspace russetleaf - super admin login` (the Workspace super administrator; decision log, 2026-12-27)
    - `Microsoft personal - operator login`
    - `YubiKeys - PINs`

    Part 1 adds the **Note** item for the backup key, `age russetleaf - backups key`, with the identity's passphrase in a hidden field and the recipient in the notes.
- **The Bitwarden CLI (`bw`) signed in** with the account's personal API key, since the CLI cannot use a security key: in the Bitwarden web app, **Settings → Security → Keys → View API key** (it asks for the master password) shows the `client_id` and `client_secret`, which are never saved in the vault: the kit holds their only copy (Part 2, step 2; [account sign-in setup guide](account-sign-in.md#part-1-the-personal-google-account-microsoft-and-bitwarden), step 3); run `bw login --apikey` in the project's CLI data folder (set up below) and paste them from that page when asked ([workstation configuration](../plan.md#4-configuration)). `bw status` then shows `locked` and the Workspace address.
- **A USB stick** for the safe, used for nothing else, formatted as **exFAT** (which Linux, Windows and macOS all read and write, so any computer at hand can open it years later) and named **`RL-KIT`**. Formatting erases the stick. Disks offers exFAT once `exfatprogs` is installed, which the setup script does.
    1. Open **Disks**: press the Super key (the Windows-logo key), type `Disks`, and press **Enter**.
    2. In the list of devices on the left, select the USB stick. Check its size and model, so the right device is erased.
    3. In the **Volumes** map on the right, select the **partition**: the large block that fills almost the whole stick, showing its current name and file system. A small **Free Space** block of about 1 to 4 MB before it is the **partition alignment** gap: partitioning tools start the first partition on a 1 MiB or 4 MiB boundary so it lines up with the flash memory's erase blocks. Leave it unselected and unchanged; it costs no usable space.
    4. In the toolbar under the **Volumes** map, select the menu button, then **Format Partition…**.
    5. Enter the name `RL-KIT`, choose the type **Other**, then **exFAT**, and select **Next**.
    6. Check that the details name the USB stick, `RL-KIT` and exFAT, and select **Format**.
    7. **Mount it:** Disks leaves the new file system unmounted. With the partition still selected, select the mount button (the triangle) in the toolbar under the **Volumes** map, or select `RL-KIT` in the Files sidebar.
    8. Check the result: `lsblk -o NAME,SIZE,FSTYPE,LABEL,MOUNTPOINT` shows the partition with `exfat` and `RL-KIT`, mounted at `/media/<user>/RL-KIT`.
- **A printer** connected by USB or on the main network, not a cloud print service, so the printed pages are not stored by a third party. The setup script sets CUPS, the workstation's print service, to keep no copy of a document once it has printed (`PreserveJobFiles No`; by default CUPS keeps each one on disk for a day), so the kit file never stays on the disk.
    1. **Add the printer:** a USB printer, or a network printer on the main network that supports IPP Everywhere or AirPrint (printing without a driver), is usually added on its own once it is turned on (`lpstat -p` lists it; a printer that was asleep can take a minute to appear). Otherwise press the Super key (the Windows-logo key), type `Printers`, and select **Printers**; select **Unlock** in the top right corner if it is shown, then **Add Printer…**, select the printer and select **Add**. A network printer that is not listed can be added by entering its address in the text field at the bottom of the dialog, then **Add**.
    2. **Check the print service setting:** `grep -x 'PreserveJobFiles No' /etc/cups/cupsd.conf` prints the line. If it prints nothing, run the setup script again.
    3. **Print a test page from the terminal,** the way the kit is printed: `lpstat -p` lists the printer's name, then `printf 'RussetLeaf printer test\n' | lp -d <printer>` prints one page with that line on it (`lp` reports `0 file(s)` when it reads from a pipe, which is expected). Once the page is out, `sudo find /var/spool/cups -maxdepth 1 -name 'd*'` prints nothing: CUPS keeps a document's data in a `d` file there while it prints and, with this setting, deletes it afterwards (the `c` files that remain hold only the job's name and history).
- **Sign-ins to Google Drive and OneDrive:** the personal Google Account's Drive and the personal Microsoft account, in the Firefox profile `personal` ([workstation install guide, Part 7](workstation-install.md#part-7-two-firefox-profiles)), never in the project's profile. The Workspace account's Drive is not used: that account depends on russetleaf.dev and on credentials the kit itself holds, so it can be out of reach in exactly the cases the kit is for, and as the project's sign-in everywhere it is the account most exposed to attack; a third copy would also be one more to replace at every refresh.
- **The kit passphrase:** generate a [passphrase](account-sign-in.md#generated-passwords-and-passphrases) with Bitwarden's generator (six words, separated by `-`, capitalized, with a number) **without saving it**, and memorize it. It is written down nowhere except, optionally, a sealed copy with a trusted person. Everything in the encrypted copy depends on remembering it, so the 6-monthly check below tests it.

The first line points `bw` at the project's account rather than any personal one. All secret files, and the GnuPG folder that `gpg --symmetric` uses for the kit, are made in memory (`/dev/shm`), so they never reach the disk, and they are deleted at the end. The last line moves into the clone, where mise puts the pinned `age` on the `PATH`. The block is copied on its own and not logged, since its `cd` and `export`s must last in the terminal (a logged block runs in a child shell, whose variables and `cd` do not last); each later block sets again what it needs (`RL_KIT`, and `GNUPGHOME` or the `bw` data folder where it uses them):

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
RL_KIT=/dev/shm/rl-kit
mkdir -m 700 "${RL_KIT}"
export GNUPGHOME="${RL_KIT}/gnupg"
mkdir -m 700 "${GNUPGHOME}"
cd ~/GitHub/russetleaf-docs
```

Then check that the pinned `age` is installed and the one in use:

```bash
mise install age
mise which age --version
mise which age
```

**Expected:** `mise install age` installs the version the clone's `.mise.toml` pins, if the daily `rl-mise-install.timer` has not yet done so, and otherwise changes nothing; `mise which age --version` ("Show the version instead of the path", [`mise which`](https://mise.jdx.dev/cli/which.html)) prints `1.4.0`, or the later version Renovate has since pinned; and `mise which age` prints a path under `~/.local/share/mise/installs/age/` with that version in it. **If the clone's `.mise.toml` is not trusted,** `mise install age` stops there: mise "prompts, skips the file, or fails with an untrusted-config error when it cannot prompt" ([`mise trust`](https://mise.jdx.dev/cli/trust.html)). Then check the file's trust status with `mise trust --show`, trust it with `mise trust` in the clone, and run this block again.

## Part 1: Create the backup key

1. **Create the Bitwarden item:** in the Bitwarden desktop app, with the project's account open, select the **Add** button and choose the item type **Secure note** (Bitwarden: "Select the **Add** button and choose the item type to create", [managing items](https://bitwarden.com/help/managing-items/)), and name it `age russetleaf - backups key`. Leave its owner as the project's own account, not the `RussetLeaf` organization, so it is in no collection: Part 4's vault export, the first of its two files, holds the account's own items, and the `Shared accounts` collection holds only the items shared with the operator's personal account, which this key is not (the owner field's label is not in Bitwarden's documentation; it is the drop-down that names the account or the organization). Generate a [passphrase](account-sign-in.md#generated-passwords-and-passphrases) with the generator (six words, separated by `-`, capitalized, with a number). In the item's **Custom fields** section, choose the field type **Hidden** and select the **New custom field** button, then enter `Passphrase` in the **Name** field and the passphrase in the **Value** field (Bitwarden: "choose the appropriate field type and select the **New custom field** button", [custom fields](https://bitwarden.com/help/custom-fields/)). Select **Save** at the bottom of the item. Bitwarden's documentation names neither the button nor what follows; the app is expected to show the saved item, with the field's value hidden; record the labels the screen shows when the step is carried out. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for `age russetleaf - backups key`; exactly one item is found, with the custom field `Passphrase` filled. It **works** when step 4's test decryption succeeds with the passphrase copied from the item; step 6 checks the finished item with the CLI.

2. **Generate the key pair** in memory: `age-keygen` writes the identity to a file (the manual: "If <OUTPUT> already exists, it is not overwritten"), and `-y` writes its recipient to a second file:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    age-keygen -o "${RL_KIT}/age-identity.txt"
    age-keygen -y -o "${RL_KIT}/age-recipient.txt" "${RL_KIT}/age-identity.txt"
    grep -c '^AGE-SECRET-KEY-PQ-1' "${RL_KIT}/age-identity.txt"
    grep -c '^age1pq1' "${RL_KIT}/age-recipient.txt"
    ```

    **Expected:** `Public key: age1pq1` followed by a long line of letters and digits (the manual: "If the output is not going to a terminal, `age-keygen` prints the public key to standard error"), then `1` and `1`: one post-quantum identity and one post-quantum recipient. A line starting `AGE-SECRET-KEY-1` or a recipient starting `age1` without `pq1` would be a traditional key, which `age-keygen` makes only with `-pq=false`; if either count is `0`, check `mise which age --version` again (Before starting).

3. **Encrypt the identity with its passphrase,** in a block of its own, not logged, since `age` asks for the passphrase in the terminal. Only the identity line is encrypted, without the comments `age-keygen` adds (the recipient among them), so the encrypted file stays short enough to print and type back; `--armor` writes it as text:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    grep '^AGE-SECRET-KEY-PQ-1' "${RL_KIT}/age-identity.txt" | age --passphrase --armor --output "${RL_KIT}/age-identity.txt.age"
    ```

    `age` asks `Enter passphrase (leave empty to autogenerate a secure one):`, then `Confirm passphrase:` (the prompts in `age`'s source, [`cmd/age/age.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age/age.go)): paste, each time, the **Passphrase** field of `age russetleaf - backups key`, copied from the Bitwarden app. Never press **Enter** on an empty prompt: `age` would make up a passphrase of its own and print it. Then clear the clipboard:

    ```bash
    wl-copy --clear && echo "clipboard cleared"
    ```

    **Expected:** nothing after the two prompts, then `clipboard cleared`. `head -n 1 /dev/shm/rl-kit/age-identity.txt.age` prints `-----BEGIN AGE ENCRYPTED FILE-----` (the manual: "`age` armor is a strict version of PEM with type `AGE ENCRYPTED FILE`"). If `age` prints `passphrases didn't match`, run the block again.

4. **Test the encrypted identity,** so a bad copy is found now rather than in a disaster: encrypt a test line to the recipient, and decrypt it with the encrypted identity file, in a block of its own, not logged, since `age` asks for the identity's passphrase:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    printf 'backup test\n' | age --encrypt -R "${RL_KIT}/age-recipient.txt" | age --decrypt -i "${RL_KIT}/age-identity.txt.age"
    ```

    `age` asks `Enter passphrase for identity file "/dev/shm/rl-kit/age-identity.txt.age":` (its source, [`cmd/age/parse.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age/parse.go)): paste the **Passphrase** field of `age russetleaf - backups key` again, then clear the clipboard with `wl-copy --clear`. **Expected:** `backup test`. This shows the identity, its passphrase and the recipient belong together; the [age README](https://github.com/FiloSottile/age): "If an identity file passed to `-i` is a passphrase encrypted age file, it will be automatically decrypted."

5. **Save the recipient in Bitwarden:** put it on the clipboard (it is public, so the clipboard is safe for it):

    ```bash
    RL_KIT=/dev/shm/rl-kit
    wl-copy <"${RL_KIT}/age-recipient.txt" && echo "recipient on the clipboard"
    ```

    **Expected:** `recipient on the clipboard`. In the Bitwarden desktop app, open `age russetleaf - backups key`, select **Edit**, paste the recipient into **Notes**, with nothing before or after it, and select **Save** at the bottom of the item (the labels from the screen, as in step 1; Bitwarden's documentation does not name them); the app is expected to show the saved item with the recipient in its notes. Step 2.5 gives it to the cluster's backup job.

6. **Check the finished item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)). First check the CLI, read-only, in the project's data folder:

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
    RL_KIT=/dev/shm/rl-kit
    n='age russetleaf - backups key'
    bw sync
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "username: \(if (.login.username // "") == "" then "empty" else "set" end); password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", "))")'
    [ "$(bw list items --search "${n}" | jq -r --arg n "${n}" '.[] | select(.name == $n) | .notes')" = "$(cat "${RL_KIT}/age-recipient.txt")" ] \
      && echo "Recipient matches the key" || echo "Recipient differs from the key"
    ```

    Expected: a line from `bw sync` reporting that the sync finished, with no error (Bitwarden's help page does not give its text), then `1 item(s) named age russetleaf - backups key`, then `notes: set` and `fields: Passphrase`, then `Recipient matches the key`, which shows the saved recipient **works** as the key's own. On `Recipient differs from the key`, paste the recipient into the notes again (step 5), with nothing before or after it. The CLI stays unlocked for Part 2, in the same terminal; Part 4, step 6 locks it.

7. **Delete the plain identity,** so the key exists only encrypted with its passphrase:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    rm "${RL_KIT}/age-identity.txt"
    ls "${RL_KIT}"
    ```

    **Expected:** `age-identity.txt.age`, `age-recipient.txt` and `gnupg`, and no `age-identity.txt`.

## Part 2: The kit file and the printed copy

The kit file is generated from Bitwarden rather than typed, so every password and recovery code in it is an exact copy, and every refresh is the same command.

1. **Generate the kit file** from the whole vault, as text in memory. First check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since a prompt in the middle of a pasted block takes the lines pasted after it as its input and garbles them; `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then run the whole block:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    RL_KIT=/dev/shm/rl-kit
    bw sync
    kit_items='["age russetleaf - backups key", "AWS russetleaf-management - root login", "Google personal - operator login",
      "Google Workspace russetleaf - operator login", "Google Workspace russetleaf - super admin login", "Microsoft personal - operator login",
      "YubiKeys - PINs"]'
    bw list items \
      | jq --argjson names "${kit_items}" \
        '($names | map(ascii_downcase)) as $want | [.[] | select((.name | ascii_downcase) as $n | $want | index($n))]' \
        >"${RL_KIT}/items.json"
    {
      printf "RussetLeaf break-glass kit, generated %s from the project's Bitwarden vault\n\n" "$(date +%F)"
      jq -r 'sort_by(.name | ascii_downcase)[]
        | "==== \(.name) ====",
          (if .login then
             (if .login.username then "Username: \(.login.username)" else empty end),
             (if .login.password then "Password: \(.login.password)" else empty end),
             (if .login.totp then "Authenticator key (TOTP): \(.login.totp)" else empty end),
             ((.login.uris // [])[] | "URL: \(.uri)")
           else empty end),
          (((.sshKey // {}), (.card // {}), (.identity // {})) | to_entries[]
             | select(.value != null and .value != "") | "\(.key): \(.value)"),
          ((.fields // [])[] | "\(.name): \(.value // "")"),
          (if (.name | ascii_downcase) == "google workspace russetleaf - super admin login"
             then "Notes: backup codes kept in the vault only (1-day grace period)"
           elif .notes then "Notes:", .notes else empty end),
          (if (.attachments // []) | length > 0 then "WARNING: this item has attachments, which are not in the kit" else empty end),
          ""' "${RL_KIT}/items.json"
      printf -- '---- end of the Bitwarden items ----\n'
    } >"${RL_KIT}/kit.txt"
    jq -r --argjson names "${kit_items}" \
      '($names | map(ascii_downcase)) - map(.name | ascii_downcase)
       | if length == 0 then "All kit items found" else "Missing: \(join(", "))" end' "${RL_KIT}/items.json"
    jq length "${RL_KIT}/items.json"
    grep -c '^==== ' "${RL_KIT}/kit.txt"
    grep -c '^WARNING' "${RL_KIT}/kit.txt"
    rm "${RL_KIT}/items.json"
    ```

    Every field of a login, an SSH key, a card or an identity item is written out, with its custom fields and notes, except the notes of `Google Workspace russetleaf - super admin login`: its backup codes stay in the vault only, since administrator-generated codes work only within the one-day grace period (decision log, 2026-12-27), and the kit shows a line saying so instead. The block prints `All kit items found`, then `7` twice (seven items, each in the file once; an `8` means two items share a name, and only one should keep it) and `0` (no item has attachments). A **Missing** line names an item that was renamed or deleted: correct its name in Bitwarden, or this list if the kit's contents changed on purpose, and generate the file again. An item with attachments is reported by name in the file: move what the attachment holds into the item's notes, and generate the file again.

2. **Add Bitwarden's own recovery details,** which are kept out of the vault: with the recovery code, the account signs in without a YubiKey, and with the API key, the CLI does, so neither is left where anyone reading the unlocked vault would find it ([account sign-in setup guide](account-sign-in.md#part-1-the-personal-google-account-microsoft-and-bitwarden); the API key since 2026-12-27, decision log).

    > [!IMPORTANT]
    > The API key's two lines were added on 2026-12-27, and their check later that day, after a review by the verifier; they have not yet been carried out. This step goes through the verifier, as `AGENTS.md` requires, before it is handed to the operator or followed.

    Open the file in a block of its own, not logged, since `vim` needs the terminal:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    vim -n -i NONE -c 'setlocal noundofile nobackup nowritebackup' "${RL_KIT}/kit.txt"
    ```

    The options keep every copy of the text in memory: `-n` turns off the swap file and `-i NONE` the `viminfo` file, which would save yanked text in the home folder, and the settings turn off undo and backup files, which a `vimrc` may send to a folder on disk. Add these four lines **below the title line**, after a blank line (`gg`, then `o` opens a new line under the title; press **Enter** once for the blank line), so the title stays the first line of the printed kit:

    ```text
    Bitwarden account email: <name>@russetleaf.dev
    Bitwarden two-step login recovery code: <the recovery code>
    Bitwarden API key client_id: <the client_id>
    Bitwarden API key client_secret: <the client_secret>
    ```

    The **recovery code is pasted, not typed:** in the Bitwarden web app, **Settings → Security → Two-step login → View recovery code** (it asks for the master password) shows it; copy it and paste it into the file (**Ctrl+Shift+V** in the terminal, in vim's insert mode). The **API key is pasted the same way:** **Settings → Security → Keys → View API key** (it asks for the master password) shows the `client_id` and the `client_secret`; copy and paste each in turn. Then copy any harmless text, so no secret stays on the clipboard. Save the file with `:wq`.

    **Check the four lines, and that the kit's copy of the API key signs in:** the values are read from the kit file, not from the screen, and tried in a throwaway CLI data folder in memory, so the workstation's own sign-in is not touched and nothing secret is shown ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item), which this follows for a value kept outside the vault):

    ```bash
    RL_KIT=/dev/shm/rl-kit
    for p in 'Bitwarden account email: ' 'Bitwarden two-step login recovery code: ' 'Bitwarden API key client_id: user\.' 'Bitwarden API key client_secret: '; do
      printf '%s %s\n' "$(grep -c "^${p}" "${RL_KIT}/kit.txt")" "${p}"
    done
    (
      BW_CLIENTID="$(sed -n 's/^Bitwarden API key client_id: //p' "${RL_KIT}/kit.txt" | tr -d '[:space:]')"
      BW_CLIENTSECRET="$(sed -n 's/^Bitwarden API key client_secret: //p' "${RL_KIT}/kit.txt" | tr -d '[:space:]')"
      unset BW_SESSION
      export BW_CLIENTID BW_CLIENTSECRET
      export BITWARDENCLI_APPDATA_DIR="$(mktemp -d -p /dev/shm bw-key-check.XXXXXX)"
      out="$(bw login --apikey --nointeraction 2>&1)" && echo "Kit key: login accepted" || printf 'Kit key: login refused: %s\n' "${out}"
      bw status | jq -r '"Kit key: project vault \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end), \(.status)"'
      bw logout >/dev/null 2>&1
      rm -rf "${BITWARDENCLI_APPDATA_DIR}"
    )
    ```

    Expected: four lines beginning `1`, one per prefix; `Kit key: login accepted`; `Kit key: project vault yes, locked` (only yes or no is printed, never the address). A `0` or `2`, or `login refused: client_id or client_secret is incorrect. Try again.`, means a missing, doubled or wrongly pasted line: correct it in vim and run the check again. Bitwarden may email the account about a log-in from a new device: expected. `--nointeraction` makes `bw` read the key from `BW_CLIENTID` and `BW_CLIENTSECRET` instead of prompting.

    **The master password is not added.** The recovery code replaces only the second factor (the YubiKeys); the master password is needed with it, and Bitwarden cannot recover or reset it (its encryption is zero-knowledge). Keeping it only in memory, like the kit passphrase, means a stolen safe gives the thief the recovery code but not the vault. If it is forgotten, the vault is rebuilt in a new Bitwarden account from the latest encrypted vault export ([Part 4](#part-4-the-encrypted-export-of-the-bitwarden-vault)), opened with the kit passphrase, so the two memorized secrets are kept **different**, and only forgetting both loses the vault. The 6-monthly check below confirms both.

3. **Append the encrypted identity** to the kit file, so the printed kit is its paper copy and the encrypted kit holds it too. It is about eight lines, so it is printed whole; the recipient is already in the file, in the notes of `age russetleaf - backups key`:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    {
      printf '\nThe backup key: the age identity, encrypted with the Passphrase of "age russetleaf - backups key"\n'
      cat "${RL_KIT}/age-identity.txt.age"
    } >>"${RL_KIT}/kit.txt"
    grep -c -- '-----BEGIN AGE ENCRYPTED FILE-----' "${RL_KIT}/kit.txt"
    tail -n 1 "${RL_KIT}/kit.txt"
    ```

    **Expected:** `1`, then `-----END AGE ENCRYPTED FILE-----`.

4. **Print** the kit file on a printer connected by USB or on the main network, straight from memory: `lpstat -p` lists the printers, then

    ```bash
    RL_KIT=/dev/shm/rl-kit
    lp -d <printer> "${RL_KIT}/kit.txt"
    ```

    **Expected:** `request id is <printer>-<number> (1 file(s))`, and the pages printed. The kit file carries the date it was generated on its first page, and the encrypted identity on its last.

5. **Copy to the USB stick** `age-identity.txt.age` and `age-recipient.txt`, check the copies, and unmount the stick, which also finishes writing to it, before removing it:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    kit_usb="/media/${USER}/RL-KIT"
    cp "${RL_KIT}"/age-{identity.txt.age,recipient.txt} "${kit_usb}/"
    for f in age-identity.txt.age age-recipient.txt; do
      cmp "${RL_KIT}/${f}" "${kit_usb}/${f}" && echo "${f}: copied"
    done
    udisksctl unmount --block-device "$(findmnt -no SOURCE "${kit_usb}")"
    ```

    **Expected:** each file reported as copied, and `udisksctl` reporting the stick unmounted. If it reports `target is busy`, a program still has the stick open, most often **Files**, which keeps running in the background after its windows close: `fuser -vm "${kit_usb}"` names the program. For Files, select the eject button next to **RL-KIT** in the Files sidebar, which unmounts the stick, or quit Files with `nautilus -q` and run the `udisksctl` line again.
6. **Put in the safe:** the printed pages and `yubikey-backup`; the USB stick follows at the end of Part 4, which adds the vault exports to it. The safe then holds the AWS root password and an MFA device together, which is accepted for a safe (decision log, 2026-11-05).

## Part 3: The encrypted copy in Google Drive and OneDrive

1. **Encrypt the kit file with the memorized passphrase,** using AES-256 and a slow passphrase hash, which makes guessing the passphrase from a stolen copy expensive. `gpg` asks for the kit passphrase, and is likely to ask a second time to confirm it: type it from memory each time. GnuPG asks through its `pinentry` program, which on the desktop is likely to show a small window of its own rather than a prompt in the terminal.

    ```bash
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    gpg --symmetric --cipher-algo AES256 --s2k-digest-algo SHA512 --s2k-count 65011712 \
      --output "${RL_KIT}/russetleaf-break-glass-kit.txt.gpg" "${RL_KIT}/kit.txt"
    ```

    **Expected:** the file `russetleaf-break-glass-kit.txt.gpg` in `/dev/shm/rl-kit` (`ls -l /dev/shm/rl-kit` lists it). Since the GnuPG folder in memory is new, `gpg` is likely to print a line or two about creating its files there first; that is not an error.

2. **Prove the passphrase,** after clearing the passphrase that `gpg-agent` has just cached (otherwise the test proves nothing); `gpg` asks for the kit passphrase, through `pinentry` as in step 1, typed from memory:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    gpgconf --reload gpg-agent
    gpg --decrypt "${RL_KIT}/russetleaf-break-glass-kit.txt.gpg" | head -n 1
    ```

    It prints the kit's title line, and only that line, since the next lines hold Bitwarden's recovery code and API key.

3. **Upload** `russetleaf-break-glass-kit.txt.gpg` to a folder in **Google Drive** and a folder in **OneDrive**, through their web pages. Neither needs sharing with anyone.
4. **Check the uploaded copies:** download the file from Google Drive and from OneDrive (to `~/Downloads`, where the browser names the second one with a number), and compare each with the file decrypted in step 2. A copy with the same bytes decrypts the same way, so the kit's contents never need to be shown on screen:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    n=0
    for f in ~/Downloads/russetleaf-break-glass-kit*.gpg; do
      [ -e "${f}" ] && cmp "${RL_KIT}/russetleaf-break-glass-kit.txt.gpg" "${f}" && echo "${f}: identical" && n=$((n + 1))
    done
    echo "${n} identical"
    [ "${n}" -eq 2 ] && rm ~/Downloads/russetleaf-break-glass-kit*.gpg && echo "Downloads removed"
    ```

    It ends with `2 identical` and `Downloads removed`; with fewer, find where the browser saved the copies before going on (the copies are deleted only when both match).

## Part 4: The encrypted export of the Bitwarden vault

This part adds a copy of the **whole vault** that can be read and imported **without Bitwarden**: a plain JSON export, encrypted with GPG and the memorized kit passphrase. The kit file holds only the root credentials, as text for a person to sign in with; the export is the whole vault, with Bitwarden's complete record of each item (its type, password history, saved passkeys and URI settings, and the `Shared accounts` collection), so if Bitwarden's service, apps or account are unavailable for good, GnuPG and the passphrase alone rebuild the vault in one import, into a new Bitwarden account or another password manager, instead of it being typed in again from the printed kit. Bitwarden's own encrypted exports are not used, because both kinds need Bitwarden to read them: an "account restricted" export imports only into the same account, and a "password protected" one into a Bitwarden account. A vault export does not include organization items, so the `Shared accounts` collection is exported separately, as a second file.

1. **Unlock the CLI and sync,** so the export is current. First check the CLI, read-only, in the project's data folder:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes`, then `Bitwarden unlocked`. On `project vault: NO`, stop. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)), the project account's master password, typed from memory, and the next pasted line would become its answer:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then sync:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
    ```

    Expected: a line reporting that the sync finished, with no error (Bitwarden's help page does not give its text).

2. **Check for attachments:** a JSON export does not contain file attachments. The command prints how many items have them:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw list items | jq '[.[] | select((.attachments // []) | length > 0)] | length'
    ```

    If it is not `0`, keep each attachment's content as a note (an item of the **Note** type) instead (or export the vault in the `zip` format, which includes attachments, to `"${RL_KIT}"` and encrypt that file the same way). Items in the trash and Sends are never exported.

3. **Export and encrypt in one step,** so the plain export is never written to a file: with `--raw` and no output file, `bw` writes the export to standard output, which `gpg` encrypts with the same settings as the kit.

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    bw --raw export --format json \
      | gpg --symmetric --cipher-algo AES256 --s2k-digest-algo SHA512 --s2k-count 65011712 \
        --output "${RL_KIT}/russetleaf-vault-export.json.gpg"
    org_id="$(bw list organizations | jq -r '.[] | select(.name == "RussetLeaf") | .id')"
    bw --raw export --format json --organizationid "${org_id}" \
      | gpg --symmetric --cipher-algo AES256 --s2k-digest-algo SHA512 --s2k-count 65011712 \
        --output "${RL_KIT}/russetleaf-shared-export.json.gpg"
    ```

4. **Prove them,** after clearing the cached passphrase: each decrypted export is valid JSON, and the two item counts add up to the number `bw` lists.

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    gpgconf --reload gpg-agent
    gpg --decrypt "${RL_KIT}/russetleaf-vault-export.json.gpg" | jq '.items | length'
    gpg --decrypt "${RL_KIT}/russetleaf-shared-export.json.gpg" | jq '.items | length'
    bw list items | jq 'length'
    ```

5. **Store them** next to the kit: upload `russetleaf-vault-export.json.gpg` and `russetleaf-shared-export.json.gpg` to the same Google Drive and OneDrive folders, and check the uploaded copies as in Part 3, step 4 (with `russetleaf-vault-export*.gpg` and `russetleaf-shared-export*.gpg` in place of the kit's name). Then plug in the USB stick, copy both to it, check the copies and unmount it as in Part 2, step 5, and put it in the safe:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    kit_usb="/media/${USER}/RL-KIT"
    cp "${RL_KIT}"/russetleaf-{vault,shared}-export.json.gpg "${kit_usb}/"
    for f in russetleaf-vault-export.json.gpg russetleaf-shared-export.json.gpg; do
      cmp "${RL_KIT}/${f}" "${kit_usb}/${f}" && echo "${f}: copied"
    done
    udisksctl unmount --block-device "$(findmnt -no SOURCE "${kit_usb}")"
    ```

6. **Lock the CLI and clean up:** delete the folder in memory, in a block of its own, not logged, since `unset` must act on the terminal itself.

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    bw lock
    unset BW_SESSION
    gpgconf --kill gpg-agent
    rm -rf "${RL_KIT}"
    unset GNUPGHOME
    ```

    **Expected:** `Your vault is locked.`, and nothing else. `GNUPGHOME` names the GnuPG folder in memory that the setup lines in [Before starting](#before-starting) made, so `gpgconf --kill gpg-agent` stops that folder's agent, which clears the kit passphrase it cached during Parts 3 and 4; the `unset GNUPGHOME` after the folder is deleted keeps later `gpg` commands in this terminal off a folder that no longer exists.

**Reading the exports without Bitwarden:** on any computer with GnuPG, decrypt each into memory (`gpg --output /dev/shm/vault.json --decrypt russetleaf-vault-export.json.gpg`), read the entries with a text editor or `jq` (for example `jq '.items[] | {name, login}' /dev/shm/vault.json`), and delete the file when done. The same file imports into a new password manager that reads Bitwarden's JSON format, Bitwarden included.

## Checks

- [ ] The encrypted identity, opened with the passphrase from `age russetleaf - backups key`, decrypted a test line encrypted to the recipient (Part 1, step 4).
- [ ] No plain identity is left: `age-identity.txt` was deleted from memory (Part 1, step 7), and `/dev/shm/rl-kit` no longer exists (Part 4, step 6).
- [ ] The encrypted kit decrypts with the memorized passphrase after `gpgconf --reload gpg-agent` (Part 3, step 2), and the copies **downloaded from Google Drive** and **from OneDrive** are identical to it (Part 3, step 4).
- [ ] The kit file holds the seven items, Bitwarden's four lines (the account email, the recovery code and the API key's `client_id` and `client_secret`; no master password) and the encrypted identity, and nothing else from the vault (Part 2, steps 1 to 3); the kit's copy of the API key signs in (Part 2, step 2); the vault has no item holding the API key, and none in its trash: `bw list items --search Bitwarden | jq '[.[] | select(.name | test("api key"; "i"))] | length'`, and the same with `--trash` after `items`, both print `0`.
- [ ] The safe holds the printed pages, with the encrypted identity on the last one, the USB stick (with `age-identity.txt.age`, `age-recipient.txt` and the two vault exports) and `yubikey-backup`.
- [ ] Bitwarden holds the identity's passphrase and the recipient, in `age russetleaf - backups key`, and the recipient matches the key (Part 1, step 6).
- [ ] Both exports (the vault and the `Shared accounts` collection) decrypt with the memorized passphrase after `gpgconf --reload gpg-agent`, and their item counts add up to the number `bw` lists (Part 4, step 4); the copies downloaded from Google Drive and OneDrive are identical to them, and copies are on the USB stick.

## Using the key

For a restore from Cloudflare R2 or the quarterly drill, decrypt with the encrypted identity on the USB stick: `age` decrypts the identity in memory, so no plain copy is written. On the workstation, run it in the clone (`cd ~/GitHub/russetleaf-docs`), where mise provides the pinned `age`; on another computer, use `age` 1.3.0 or later, from its pre-built binaries ("On Windows, Linux, macOS, and FreeBSD you can use the pre-built binaries", [age README](https://github.com/FiloSottile/age)), since older versions have no post-quantum keys. With `<copy>` standing for the downloaded file's name without `.age`, and no file of that name yet in the folder, since `-o` replaces one (`age(1)`: "If <OUTPUT> already exists it will be overwritten."):

```bash
age --decrypt -i "/media/${USER}/RL-KIT/age-identity.txt.age" -o <copy> <copy>.age
```

`age` asks `Enter passphrase for identity file "/media/<user>/RL-KIT/age-identity.txt.age":`: paste the **Passphrase** field of `age russetleaf - backups key`, then clear the clipboard with `wl-copy --clear`. **Expected:** no output, and the decrypted `<copy>` next to the downloaded file; `age` "will exit 0 if and only if encryption or decryption are successful for the full length of the input" (its manual). If the USB stick is not at hand, take the encrypted identity from the encrypted kit (the block from `-----BEGIN AGE ENCRYPTED FILE-----` to `-----END AGE ENCRYPTED FILE-----` at its end), saved to a file in `/dev/shm`, and give that file to `-i`.

Put the USB stick back in the safe afterwards.

## Keeping the kit current

- **When a kit item changes** (one of the seven items, or Bitwarden's recovery code or API key: for example a replaced YubiKey's PIN, a used or regenerated backup code, a rotated API key; [ADR 1061](../adr/1061-credential-rotation.md)): update Bitwarden when the change is to one of the seven items, then refresh the whole kit in one sitting (a new recovery code or API key goes straight into the kit file at Part 2, step 2):
    1. Run the setup lines in [Before starting](#before-starting), plug in the USB stick, and copy the encrypted identity and the recipient from it into memory, since Part 2 appends the identity to the kit file: `cp "/media/${USER}/RL-KIT"/age-{identity.txt.age,recipient.txt} /dev/shm/rl-kit/`.
    2. Repeat Part 2, steps 1 to 4 (Part 2, step 5 is skipped, as the stick already holds the key), and Part 3, steps 1 and 2.
    3. Make a new vault export (Part 4, steps 1 to 4), so the kit and the exports are replaced together.
    4. Replace the three files (the kit and both exports) in both cloud folders in one pass (see **Replacing a cloud copy** below), and check the six downloaded copies as in Part 3, step 4.
    5. Copy the exports to the USB stick and clean up (Part 4, steps 5 and 6), then replace the printed pages in the safe and shred the old ones.

    A change to any other item needs no refresh: it is in Bitwarden at once, and in the next vault export (below).
- **The vault export** is renewed (Part 4, steps 1 to 6) **after each piece of work that adds or changes items** (a plan step, an improvement, a rotation, a new subsystem's credentials: one export at its end, however many items changed), and **quarterly** regardless. The export is what restores the vault if Bitwarden is lost or the memorized master password is forgotten, so a change not yet exported would have to be redone; the new exports replace the old ones in both cloud folders (see below) and on the USB stick.
- **Replacing a cloud copy** (a refreshed kit, new vault exports, a new router configuration backup): **delete the old file first**, then upload the new one, since uploading over a file can keep the old one as an earlier version; then delete the old file from the trash too, where both services otherwise keep it for 30 days, so a superseded copy does not linger:
    - **Google Drive** (`drive.google.com`): in the folder, select the file and delete it; then **Trash** in the left panel, select the file, and **Delete forever** (**Empty trash** deletes everything in the trash).
    - **OneDrive** (`onedrive.live.com`): in the folder, select the file and delete it; then **Recycle bin** in the left navigation, select the file, and **Delete** at the top (**Empty recycle bin** deletes everything in it).
- **Every 6 months** (in May and November, by the [exercise program](../../exercises.md#calendar)'s calendar): confirm both memorized secrets, signing in to the Bitwarden web app with the master password typed (not filled in) and decrypting the cloud copies with the kit passphrase; download both cloud copies and decrypt them after `gpgconf --reload gpg-agent`; check the backup key; and check the kit for **drift** from Bitwarden. First run the setup lines in [Before starting](#before-starting) and plug in the USB stick. **Check the backup key,** in a block of its own, not logged, since `age` asks for the identity's passphrase:

    ```bash
    age --decrypt "/media/${USER}/RL-KIT/age-identity.txt.age" | age-keygen -y | cmp -s - "/media/${USER}/RL-KIT/age-recipient.txt" && echo "The backup key matches its recipient" || echo "The backup key does NOT match its recipient"
    ```

    `age` asks `Enter passphrase:` (the file is decrypted with its passphrase alone): paste the **Passphrase** field of `age russetleaf - backups key`, then clear the clipboard with `wl-copy --clear`. **Expected:** `The backup key matches its recipient`. The identity is decrypted only into the pipe to `age-keygen -y`, which prints its recipient. Then generate a fresh kit file (Part 2, step 1), and compare its Bitwarden items with the cloud copy's, without printing either:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    items='/^==== /,/^---- end of the Bitwarden items ----$/p'
    gpg --decrypt russetleaf-break-glass-kit.txt.gpg | sed -n "${items}" >"${RL_KIT}/kit-cloud.txt"
    sed -n "${items}" "${RL_KIT}/kit.txt" >"${RL_KIT}/kit-now.txt"
    cmp -s "${RL_KIT}/kit-cloud.txt" "${RL_KIT}/kit-now.txt" && echo "The kit is current" || echo "The kit is stale: refresh it"
    ```

    A stale kit means a refresh was missed: refresh it as above.

## Replacing the backup key

The key is replaced when it may have been exposed (by the [break-glass kit compromise runbook](../../runbooks/break-glass-kit-compromise.md)), and on the interval in [Pending decision: how often the backup key is replaced](#pending-decision-how-often-the-backup-key-is-replaced) once the operator sets one. Copies already in R2 stay encrypted to the old key, so its identity is kept, as a retired key ([naming standard](../../standards/naming.md#bitwarden)), until the last of them has expired (35 days after the cluster stops using its recipient):

1. **Retire the current item:** in the Bitwarden desktop app, rename `age russetleaf - backups key` to `age russetleaf (retired v<n>) - backups key`, `<n>` being the generation it was (`v1` for the first key), and add to its notes the date it was retired and the date to delete it, 35 days after step 4. Then rename its files on the USB stick, with the stick plugged in:

    ```bash
    n=1      # the generation of the key being retired
    kit_usb="/media/${USER}/RL-KIT"
    mv "${kit_usb}/age-identity.txt.age" "${kit_usb}/age-identity-retired-v${n}.txt.age"
    mv "${kit_usb}/age-recipient.txt" "${kit_usb}/age-recipient-retired-v${n}.txt"
    ls "${kit_usb}"
    ```

    **Expected:** the listing shows `age-identity-retired-v1.txt.age` and `age-recipient-retired-v1.txt`, and no `age-identity.txt.age`.
2. **Create the new key:** run the setup lines in [Before starting](#before-starting), then [Part 1](#part-1-create-the-backup-key), which makes a new item `age russetleaf - backups key`.
3. **Refresh the whole kit with the new key, in the same sitting:** until the kit is refreshed, the new identity exists only in `/dev/shm`, and Part 4, step 6 deletes that folder. In this order:
    1. [Part 2](#part-2-the-kit-file-and-the-printed-copy), steps 1 to 5: the kit file generated again (it now holds the new item, and not the retired one), Bitwarden's four lines added, the new encrypted identity appended, the kit printed, and the new key copied to the stick (step 5; the retired files keep their new names).
    2. [Part 3](#part-3-the-encrypted-copy-in-google-drive-and-onedrive), steps 1 and 2: the kit encrypted with the kit passphrase, and the passphrase proved.
    3. [Part 4](#part-4-the-encrypted-export-of-the-bitwarden-vault), steps 1 to 4: a new vault export and `Shared accounts` export, encrypted and proved, so the exports hold the new item and the retired one.
    4. **Replace the three cloud files** (`russetleaf-break-glass-kit.txt.gpg`, `russetleaf-vault-export.json.gpg` and `russetleaf-shared-export.json.gpg`) in both cloud folders as **Replacing a cloud copy** in [Keeping the kit current](#keeping-the-kit-current) sets out: delete each old file first, upload the new one, then delete the old file from the trash (Google Drive's **Trash**, then **Delete forever**; OneDrive's **Recycle bin**, then **Delete**). Then download the three files from each service and check the six copies with the block in Part 3, step 4, once for each name (`russetleaf-break-glass-kit*.gpg`, `russetleaf-vault-export*.gpg`, `russetleaf-shared-export*.gpg`, each compared with its file in `/dev/shm/rl-kit`); each run ends with `2 identical`.
    5. Part 4, step 5's block only (the uploads are done in the step above): the two exports copied to the stick and checked, and the stick unmounted.
    6. Part 4, step 6: the CLI locked and the folder in memory deleted.
    7. Replace the printed pages in the safe with the new ones, shred the old ones, and put the stick back in the safe.
4. **Give the new recipient to the cluster's backup job** (from step 2.5, as its procedure sets out), and check that the next copy in R2 decrypts with the new key ([Using the key](#using-the-key)).
5. **Delete the retired key** once its delete date has passed and no R2 copy encrypted to it remains: in the Bitwarden desktop app, delete `age russetleaf (retired v<n>) - backups key`, and delete it again from the app's trash; then, with the stick plugged in, delete its two files and check:

    ```bash
    n=1      # the generation of the retired key
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    kit_usb="/media/${USER}/RL-KIT"
    rm "${kit_usb}/age-identity-retired-v${n}.txt.age" "${kit_usb}/age-recipient-retired-v${n}.txt"
    ls "${kit_usb}" | grep -c retired
    bw sync
    bw list items --search 'backups key' | jq -r '[.[] | select(.name | test("retired"))] | length'
    bw list items --trash --search 'backups key' | jq -r '[.[] | select(.name | test("retired"))] | length'
    ```

    **Expected:** `0` (no retired file on the stick), a line from `bw sync` reporting that the sync finished, then `0` and `0`: no retired item in the vault or its trash. The CLI must be unlocked, as in Part 1, step 6. Then make a new vault export (Part 4, steps 1 to 6), so the exports no longer hold the retired item.

## If something goes wrong

- **The USB stick fails or is lost:** the encrypted identity is also at the end of the printed kit and of the encrypted kit. From the printed kit, type its lines, from `-----BEGIN AGE ENCRYPTED FILE-----` to `-----END AGE ENCRYPTED FILE-----`, into `/dev/shm/rl-kit/age-identity.txt.age` with `vim -n -i NONE -c 'setlocal noundofile nobackup nowritebackup'`; the recipient is in the notes of `age russetleaf - backups key`. Check the typed file with the 6-monthly **Check the backup key** block, with the two paths pointed at the files in memory, then write a new stick ([Before starting](#before-starting), then Part 2, step 5, and Part 4, step 5). A stick that may have been taken, rather than broken, is an exposure: follow the [break-glass kit compromise runbook](../../runbooks/break-glass-kit-compromise.md).
- **The identity's passphrase is lost:** copies of it are in Bitwarden, the printed kit and the encrypted kit; if all are lost, the R2 copies cannot be decrypted. Create a new key ([Replacing the backup key](#replacing-the-backup-key)), give its recipient to the cluster, and rely on the copies in AWS until the R2 copies made with the old key have expired (35 days).
- **The kit passphrase is forgotten:** the cloud copies cannot be opened. While the printed copy and Bitwarden are still available, generate a new [passphrase](account-sign-in.md#generated-passwords-and-passphrases) (six words, separated by `-`, capitalized, with a number) and repeat Part 3, replacing both cloud copies.
- **The kit may be exposed, or the safe is stolen:** follow the [break-glass kit compromise runbook](../../runbooks/break-glass-kit-compromise.md).
- **The Google or Microsoft account is compromised:** the copy stays protected by the passphrase. Secure the account, then make a new copy with a new kit [passphrase](account-sign-in.md#generated-passwords-and-passphrases) (six words, separated by `-`, capitalized, with a number), and change the most important items in it (the AWS root password, the Bitwarden master password, the backup key) if the passphrase could have been weak or seen.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- age: ["age" README](https://github.com/FiloSottile/age) (post-quantum keys from v1.3.0, passphrase-protected key files, pre-built binaries), checked 2026-12-30
- age: [`age(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age.1.ronn) and [`age-keygen(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age-keygen.1.ronn) manuals, v1.4.0 (`--passphrase`, `--armor`, `-R`, `-i` with a passphrase-encrypted identity file, `-o`, `-y`, the exit status), checked 2026-12-30
- age: the prompts in its source, [`cmd/age/age.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age/age.go) and [`cmd/age/parse.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age/parse.go), v1.4.0, checked 2026-12-30
- C2SP: ["The age file encryption format"](https://github.com/C2SP/C2SP/blob/main/age.md) (the `mlkem768x25519` and `scrypt` stanzas), checked 2026-12-30
- NIST: ["Recommendation for Key Management: Part 1 – General (SP `800-57pt1r5`)"](https://doi.org/10.6028/NIST.SP.800-57pt1r5) (section 5.3.6 and Table 1, cryptoperiods), checked 2026-12-30
- GnuPG: ["Operational GPG Commands (export and symmetric encryption)"](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html), checked 2026-11-12
- GnuPG: ["OpenPGP Options (the s2k options)"](https://gnupg.org/documentation/manuals/gnupg/OpenPGP-Options.html), checked 2026-11-12
- GnuPG: ["Invoking GPG-AGENT"](https://gnupg.org/documentation/manuals/gnupg/Invoking-GPG_002dAGENT.html), checked 2026-11-12
- GnuPG: ["Invoking gpgconf"](https://gnupg.org/documentation/manuals/gnupg/Invoking-gpgconf.html), checked 2026-11-12
- Google: ["Delete files in Google Drive"](https://support.google.com/drive/answer/2375102?hl=en&co=GENIE.Platform%3DDesktop) (the trash, **Delete forever**), checked 2026-11-24
- Microsoft: ["Delete files or folders in OneDrive"](https://support.microsoft.com/en-us/onedrive/delete-files-or-folders-in-onedrive) (the recycle bin), checked 2026-11-24
- Bitwarden: ["Forgot My Master Password"](https://bitwarden.com/help/forgot-master-password/) (zero-knowledge: the master password cannot be reset) and ["Two-step Login Recovery Code"](https://bitwarden.com/help/two-step-recovery-code/), checked 2026-11-23
- Bitwarden: ["CLI Authentication via API Key"](https://bitwarden.com/help/personal-api-key/) (**Settings → Security → Keys**, **View API key**, which asks for the master password, and **Rotate API Key**), checked 2026-12-27
- Bitwarden: ["Managing Items"](https://bitwarden.com/help/managing-items/) and ["Custom Fields"](https://bitwarden.com/help/custom-fields/), checked 2026-11-18
- Bitwarden: ["Export Vault Data"](https://bitwarden.com/help/export-your-data/), checked 2026-11-13
- Bitwarden: ["Encrypted Exports"](https://bitwarden.com/help/encrypted-export/), checked 2026-11-13
- Bitwarden: ["Password Manager CLI"](https://bitwarden.com/help/cli/) (and `bw export --help`, version 2026.10.1: `--raw` with no output file writes to standard output), checked 2026-11-13
- CUPS: ["cupsd.conf"](https://www.cups.org/doc/man-cupsd.conf.html) (`PreserveJobFiles`: the default keeps job files for one day), and `man cupsd.conf` for CUPS 2.4.7 on Ubuntu 24.04, checked 2026-11-18
- udisks: ["udisksctl"](https://storaged.org/doc/udisks2-api/latest/udisksctl.1.html) (`unmount`), and `man udisksctl` for udisks 2.10.1 on Ubuntu 24.04, checked 2026-11-18
- GNOME Help: ["Set up a local printer"](https://help.gnome.org/users/gnome-help/stable/printing-setup.html) (GNOME Help 46, installed with Ubuntu 24.04), checked 2026-11-18
- Google: ["Upload files & folders to Google Drive"](https://support.google.com/drive/answer/2424368), checked 2026-11-12
- Microsoft: ["Upload and save files and folders to OneDrive"](https://support.microsoft.com/en-us/onedrive/upload-and-save-files-and-folders-to-onedrive), checked 2026-11-12
