# Setup guide: the break-glass kit and the backup key

The step-by-step procedure for the **break-glass kit** (Phase 1 [step 0.1](../plan.md#step-01-accounts-tools-and-budget-alert)): the project's **backup key**, an `age` key pair, the **printed copy** in the safe, and the **encrypted copy** in Google Drive and OneDrive. What the kit holds, and why, is in the [disaster recovery plan](../disaster-recovery.md#break-glass-kit); the choices behind this procedure are in the decision log (2026-11-05, 2026-12-07 and 2026-12-20) and in [step 2.5's spec](../../specs/phase-1/2.5-disaster-recovery-copies.md#decisions).

> [!IMPORTANT]
> **PENDING THE OPERATOR:** two parts of this guide wait on decisions in [step 2.5's spec](../../specs/phase-1/2.5-disaster-recovery-copies.md#decisions). How the backup key's identity is kept (decision 9) is written here as its recommended option, A: the identity encrypted with a passphrase kept in Bitwarden. How often the key is replaced (decision 10) is left open in [Replacing the backup key](#replacing-the-backup-key). This guide is not followed, and not handed to the operator, until both are answered and the verifier has checked it, as `AGENTS.md` requires.

The kit lives in three places, so that losing any two still leaves a way back in:

| Copy | Where | Opened with | Covers |
|---|---|---|---|
| Working copy | Bitwarden | The master password and Bitwarden's two-step login | Day-to-day use |
| Printed copy | The safe, with `yubikey-backup` and a USB stick holding the backup key's identity file | Physical access to the safe | Losing Bitwarden access |
| Encrypted copy | Google Drive and OneDrive | A **passphrase the operator memorizes**, kept out of Bitwarden and the cloud | Losing the safe and Bitwarden access together |

The printed and encrypted copies hold only the **root credentials**: those that recover everything else. They are seven items from Bitwarden (listed in [Before starting](#before-starting)), plus Bitwarden's account email, two-step login recovery code and personal API key, which are kept out of the vault (the API key since 2026-12-27, decision log), and the backup key's identity file. Bitwarden's **master password** is not in the kit: like the kit passphrase, it is only memorized, so a stolen safe does not open the vault. Every other credential is reached through Bitwarden once it is open again, and, if Bitwarden itself is lost, from the encrypted export of the whole vault, renewed after every change and quarterly ([Part 4](#part-4-the-encrypted-export-of-the-bitwarden-vault)). So the printed kit changes only when a root credential changes, and the rest of the vault is never printed. This is the usual practice for offline emergency credentials, such as AWS's for the root user's credentials.

## The backup key

The backup key decrypts the backup copies in Cloudflare R2 ([step 2.5](../plan.md#step-25-disaster-recovery-copies)). It is an `age` key pair: its **recipient** (the public key, which begins with `age1pq1`) encrypts, and its **identity** (the private key, which begins with `AGE-SECRET-KEY-PQ-1`) decrypts. `age-keygen` "generates a new native age(1) post-quantum hybrid ML-KEM-768 + X25519 key pair" ([`age-keygen(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age-keygen.1.ronn)), which the project needs because the R2 copies hold every Secret and could be recorded now and decrypted later (decision log, 2026-12-07; [cryptography inventory](../../security/cryptography.md)). The cluster holds only the recipient.

The key is **not used for the copies in AWS**: those are encrypted with KMS keys, re-encrypted in the Backup account with that account's own keys, and protected by Object Lock, which already covers a compromised workload account; encrypting them with `age` as well would put this key in every routine restore and staging refresh ([ADR 1043](../adr/1043-database-encryption.md)). The R2 copy is outside AWS, where KMS cannot protect it, so `age` is its only encryption. The identity is needed only for a restore or the quarterly drill, so it is **kept only in the kit**, never on the workstation's disk or in the cluster, and always encrypted with its own passphrase ([step 2.5's spec](../../specs/phase-1/2.5-disaster-recovery-copies.md#decisions), decision 9, pending):

- the **identity file**, `age-identity.age`: the identity encrypted with `age --passphrase` in `age`'s ASCII armor, which `age` describes as "a strict version of PEM with type `AGE ENCRYPTED FILE`" ([`age(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age.1.ronn)). It is on the USB stick in the safe, appended to the kit file, and so printed in the safe and inside the encrypted kit in Google Drive and OneDrive;
- its **passphrase**, in the Bitwarden item `age russetleaf - backups key`, and so in the printed and encrypted kit; the recipient is in the same item.

`age` reads such a file directly: "If an identity file passed to `-i` is a passphrase encrypted age file, it will be automatically decrypted" ([age README](https://github.com/FiloSottile/age/blob/v1.4.0/README.md#passphrase-protected-key-files)). Only the identity line is encrypted, without the comments `age-keygen` writes above it (one of which is the 2,000-character recipient), so the printed file is a few lines long and can be typed in again if the stick and the cloud copies are lost.

The USB stick itself is **not encrypted**. It holds the identity file and the recipient, the two encrypted vault exports ([Part 4](#part-4-the-encrypted-export-of-the-bitwarden-vault)) and the server network router's encrypted configuration backup ([server network setup guide](server-network.md#part-5-backups-and-bios-passwords)). The identity file stays encrypted with its passphrase, the recipient needs no protection, and the vault exports are encrypted with the memorized kit passphrase, like the cloud copies. The identity's passphrase is in the printed kit (in its Bitwarden item), so the safe is what protects the identity on the stick, as it protects the printed passwords; the passphrase keeps the identity protected whenever the stick is out of the safe, for a drill or a refresh. The kit passphrase is never written down, so the vault exports stay protected even if the safe is stolen. Encrypting the whole stick would add a third secret to keep, and would stop it opening on any computer at hand, which is why it is exFAT.

For a restore or a drill, `age` reads the identity file from the stick and asks for its passphrase; the decrypted identity is held only in `age`'s memory ([Using the key](#using-the-key)).

The kit's own encryption, of the kit file and the vault exports, is a separate job: `gpg --symmetric` with the memorized kit passphrase ([Part 3](#part-3-the-encrypted-copy-in-google-drive-and-onedrive)), which the move to `age` does not change (decision log, 2026-12-07). Commits are signed with SSH, not with either tool ([workstation configuration](../plan.md#4-configuration)).

## Before starting

Have these ready:

- **The workstation**, set up with [`setup-ubuntu.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/workstation/setup-ubuntu.sh), which installs `gnupg` and, through mise, `age` 1.4.0. Check the version, since Ubuntu 24.04's own `age` package (1.1.1) has no post-quantum keys:

    ```bash
    age --version
    age-keygen --version
    ```

    **Expected:** `v1.4.0` twice. Any other version, or `command not found`, means the setup script has not run since `age` was added: run it again, then open a new terminal.
- **The project's Bitwarden account open,** with the kit's seven items, as text in each item's fields or notes (not as attachments, which the kit cannot read). The generator in Part 2 finds them by these names, so each item is named exactly so (capitals aside); what each is for is in the [disaster recovery plan](../disaster-recovery.md#break-glass-kit). Three of them are in the `Shared accounts` collection of the project's organization ([account sign-in setup guide](account-sign-in.md#part-1-the-personal-google-account-microsoft-and-bitwarden)):
    - `AWS russetleaf-management - root login`
    - `Google personal - operator login`
    - `Google Workspace russetleaf - operator login`
    - `Google Workspace russetleaf - super admin login` (the Workspace super administrator; decision log, 2026-12-27)
    - `Microsoft personal - operator login`
    - `YubiKeys - PINs`
    - `age russetleaf - backups key`

    Part 1 adds the **Note** item for the backup key, `age russetleaf - backups key`, with the identity file's passphrase in a hidden field and the recipient in the notes.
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

All secret files are made in a folder in memory (`/dev/shm/rl-kit`), so they never reach the disk, and they are deleted at the end; GnuPG's home folder for the kit's symmetric encryption is made there too, so the kit passphrase the agent caches is cleared with it. Create both in a block of its own, not logged:

```bash
RL_KIT=/dev/shm/rl-kit
mkdir -m 700 "${RL_KIT}" "${RL_KIT}/gnupg"
ls -ld "${RL_KIT}" "${RL_KIT}/gnupg" | awk '{print $1, $NF}'
```

**Expected:** `drwx------ /dev/shm/rl-kit` and `drwx------ /dev/shm/rl-kit/gnupg`. `mkdir: cannot create directory '/dev/shm/rl-kit': File exists` means an earlier sitting was not cleaned up: run [Part 4, step 6](#part-4-the-encrypted-export-of-the-bitwarden-vault) first, then this block again. Every later block sets the folder's path itself, and each block that runs `bw` or `gpg` also sets the Bitwarden data folder or GnuPG's home folder.

## Part 1: Create the backup key

1. **Create the Bitwarden item first,** so the passphrase exists before `age` asks for it: in the Bitwarden desktop app, with the project's account showing (the Workspace address, at the top right or bottom left, depending on the app's version), **New → Note**, named `age russetleaf - backups key`. In the item's **Custom fields** section, select **Add field**, choose the type **Hidden**, enter the **Name** `Passphrase`, and as its **Value** generate a [passphrase](account-sign-in.md#generated-passwords-and-passphrases) with the generator (six words, separated by `-`, capitalized, with a number). Leave the notes empty for now (step 5 adds the recipient), and select **Save**.

2. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): with the app still showing the project's account, search for `age russetleaf - backups key`. **Expected:** exactly one item is found, with the custom field `Passphrase` filled. It **works** when `age` accepts it, copied from the item, in step 3, and step 4's test decryption succeeds with it; step 5 checks the item again through the CLI.

3. **Generate the key pair** in memory. First check, read-only, that no identity file is there already, since `age-keygen -o` refuses to write over one:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    test -e "${RL_KIT}/age-identity.txt" && echo "age-identity.txt EXISTS" || echo "no age-identity.txt"
    ```

    **Expected:** `no age-identity.txt`. `age-identity.txt EXISTS` means a key pair was already generated, earlier in this sitting or in an interrupted one, and its recipient is in no Bitwarden item yet: do not reuse it, since what happened to it since is unknown, and do not delete only that file. Run [Part 4, step 6](#part-4-the-encrypted-export-of-the-bitwarden-vault), which deletes the whole folder in memory, then start again from "Before starting"; in step 1, keep the `age russetleaf - backups key` item already saved (step 2's search then still finds exactly one) rather than creating a second.

    Then the key, which `age-keygen` never writes over an existing file ("If <OUTPUT> already exists, it is not overwritten") and creates with mode 600 (`os.OpenFile(outFlag, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)` in [`cmd/age-keygen/keygen.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age-keygen/keygen.go)), and its recipient, which `-y` reads from the identity ("output the corresponding recipient(s), one per line, with no comments"; [`age-keygen(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age-keygen.1.ronn)):

    ```bash
    RL_KIT=/dev/shm/rl-kit
    age-keygen -o "${RL_KIT}/age-identity.txt" 2>&1 | grep -v '^Public key: '
    age-keygen -y "${RL_KIT}/age-identity.txt" >"${RL_KIT}/age-recipient.txt"
    grep -c '^AGE-SECRET-KEY-PQ-1' "${RL_KIT}/age-identity.txt"
    grep -c '^age1pq1' "${RL_KIT}/age-recipient.txt"
    stat -c '%a %n' "${RL_KIT}/age-identity.txt"
    ```

    **Expected:** `1`, `1`, then `600 /dev/shm/rl-kit/age-identity.txt`. `age-keygen` prints the recipient on standard error when its output is a file ("If the output is not going to a terminal, `age-keygen` prints the public key to standard error"); `grep -v` drops that line, keeping its 2,000 characters off the screen (`-y` writes the same value to `age-recipient.txt`), while any error still shows. `age-keygen: error: failed to open output file` means the file exists from an interrupted sitting: run [Part 4, step 6](#part-4-the-encrypted-export-of-the-bitwarden-vault), then start again from "Before starting".

    Then **encrypt the identity line with its passphrase,** in a block of its own, not logged, since `age` prompts for the passphrase on the terminal and the next pasted line would become its answer. `grep` passes on the identity line alone, without `age-keygen`'s comments:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    grep '^AGE-SECRET-KEY-PQ-1' "${RL_KIT}/age-identity.txt" | age --passphrase --armor --output "${RL_KIT}/age-identity.age"
    ```

    `age` asks twice, on the terminal ([`cmd/age/age.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age/age.go)):

    1. `Enter passphrase (leave empty to autogenerate a secure one):` paste the `Passphrase` field of `age russetleaf - backups key`, copied from the Bitwarden app (nothing is shown as it is pasted). Never leave it empty: `age` would then make up a passphrase of its own, which is not in Bitwarden.
    2. `Confirm passphrase:` paste the same field again.

    **Expected:** no output, and the prompt returns. `age: error: passphrases didn't match` means one paste differed: run the block again.

    Then **check the identity file and delete the plain identity:**

    ```bash
    RL_KIT=/dev/shm/rl-kit
    head -n 1 "${RL_KIT}/age-identity.age"
    tail -n 1 "${RL_KIT}/age-identity.age"
    grep -c 'AGE-SECRET-KEY' "${RL_KIT}/age-identity.age"
    rm "${RL_KIT}/age-identity.txt"
    ls "${RL_KIT}"
    ```

    **Expected:** `-----BEGIN AGE ENCRYPTED FILE-----`, then `-----END AGE ENCRYPTED FILE-----`, then `0` (the identity is not in the file in clear), then `age-identity.age`, `age-recipient.txt` and `gnupg`. If the first two lines differ, the encryption failed: do not delete anything, and run the previous block again.

4. **Test the identity file,** so a bad copy is found now rather than in a disaster. First a test file encrypted to the recipient, checked without decrypting it by reading its header: an `age` file's header starts with the version line `age-encryption.org/v1`, and each recipient stanza with `->` and its type ([age format specification](https://github.com/C2SP/C2SP/blob/main/age.md)); the hybrid post-quantum recipient's stanza type is `mlkem768x25519` (`Type: "mlkem768x25519"` in [`pq.go`](https://github.com/FiloSottile/age/blob/v1.4.0/pq.go)). (`age-inspect`, which is in the same release archive and which mise's registry lists among the tool's binaries ([`registry/age.toml`](https://github.com/jdx/mise/blob/main/registry/age.toml)), reports the same; the header check is used because it needs only `head` and `grep`, and so works wherever the file is, whatever `age` installation the computer has.)

    ```bash
    RL_KIT=/dev/shm/rl-kit
    printf 'backup test\n' | age --encrypt --recipients-file "${RL_KIT}/age-recipient.txt" --output "${RL_KIT}/age-test.age"
    head -n 1 "${RL_KIT}/age-test.age"
    head -c 4096 "${RL_KIT}/age-test.age" | grep -a -c -E '^-> mlkem768x25519( |$)'
    ```

    **Expected:** `age-encryption.org/v1`, then `1` (one post-quantum recipient stanza). A `0` means the recipient is not a post-quantum one: check that `age-recipient.txt` begins with `age1pq1`.

    Then decrypt it with the identity file, in a block of its own, not logged, since `age` prompts:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    age --decrypt --identity "${RL_KIT}/age-identity.age" "${RL_KIT}/age-test.age"
    ```

    `age` asks once, on the terminal: `Enter passphrase for identity file "/dev/shm/rl-kit/age-identity.age":` ([`cmd/age/parse.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age/parse.go)): paste the `Passphrase` field of `age russetleaf - backups key`, copied from the Bitwarden app. **Expected:** `backup test`, which shows the identity file, its passphrase in the item and the recipient belong together. `age` exits 0 "if and only if encryption or decryption are successful" ([`age(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age.1.ronn)); an error such as `incorrect passphrase` means the paste differed from the item: run the block again. Then delete the test file: `rm /dev/shm/rl-kit/age-test.age`.

5. **Save the recipient in Bitwarden:** put it on the clipboard (the command returns at once; `wl-copy` keeps serving the clipboard in the background):

    ```bash
    RL_KIT=/dev/shm/rl-kit
    wl-copy -n <"${RL_KIT}/age-recipient.txt" >/dev/null 2>&1
    wl-paste -n | cmp -s - "${RL_KIT}/age-recipient.txt" && echo "Recipient on the clipboard"
    ```

    **Expected:** `Recipient on the clipboard`. In the Bitwarden desktop app, open `age russetleaf - backups key`, select **Edit**, paste into **Notes** (**Ctrl+V**), and select **Save**. The cluster's R2 copy job (step 2.5) reads the recipient from there. **Check the finished item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)). First check the CLI, read-only, in the project's data folder:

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
    bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end); fields: \([.fields[]?.name] | join(", ")); Passphrase: \(if ([.fields[]? | select(.name == "Passphrase") | .value // ""] | first // "") == "" then "empty" else "set" end)")'
    [ "$(bw list items --search "${n}" | jq -r --arg n "${n}" '.[] | select(.name == $n) | .notes')" = "$(cat "${RL_KIT}/age-recipient.txt")" ] \
      && echo "Recipient matches the key" || echo "Recipient differs from the key"
    ```

    Expected: `Syncing complete.`, then `1 item(s) named age russetleaf - backups key`, then `notes: set; fields: Passphrase; Passphrase: set`, then `Recipient matches the key`, which shows the saved recipient **works** as the one the identity gives. The CLI stays unlocked for Part 2, in the same terminal; Part 4, step 6 locks it. Then copy any harmless text, so the recipient does not stay on the clipboard.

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
    kit_items='["AWS russetleaf-management - root login", "Google personal - operator login", "Google Workspace russetleaf - operator login",
      "Google Workspace russetleaf - super admin login", "Microsoft personal - operator login", "YubiKeys - PINs", "age russetleaf - backups key"]'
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

    Every field of a login, an SSH key, a card or an identity item is written out, with its custom fields and notes, except the notes of `Google Workspace russetleaf - super admin login`: its backup codes stay in the vault only, since administrator-generated codes work only within the one-day grace period (decision log, 2026-12-27), and the kit shows a line saying so instead. The block prints `All kit items found`, then `7` twice (seven items, each in the file once; an `8` means two items share a name, and only one should keep it) and `0` (no item has attachments). A **Missing** line names an item that was renamed or deleted: correct its name in Bitwarden, or this list if the kit's contents changed on purpose, and generate the file again. An item with attachments is reported by name in the file: move what the attachment holds into the item's notes, and generate the file again. The backup key's recipient is printed with its item: it is public, and a rebuilt cluster can be given it from the printed kit without decrypting the identity.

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

3. **Append the backup key's identity file** to the kit file, below the Bitwarden items, so the printed and encrypted copies both hold it:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    {
      printf '\n++++ age russetleaf - backups key: identity file (age-identity.age) ++++\n'
      cat "${RL_KIT}/age-identity.age"
    } >>"${RL_KIT}/kit.txt"
    grep -c -- '-----BEGIN AGE ENCRYPTED FILE-----' "${RL_KIT}/kit.txt"
    ```

    **Expected:** `1`. The identity file goes after the line `---- end of the Bitwarden items ----`, under a heading that starts with `++++`, not `====`: the 6-monthly drift check copies the lines from each `====` heading to that end line, so a `====` heading below it would start a second range running to the end of the file and pull the identity file into the comparison.

4. **Print** the kit file on a printer connected by USB or on the main network, straight from memory: `lpstat -p` lists the printers, then

    ```bash
    RL_KIT=/dev/shm/rl-kit
    lp -d <printer> "${RL_KIT}/kit.txt"
    ```

    The kit file carries the date it was generated on its first page, and the identity file on its last.

5. **Copy to the USB stick** `age-identity.age` and `age-recipient.txt`, check the copies, and unmount the stick, which also finishes writing to it, before removing it:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    kit_usb="/media/${USER}/RL-KIT"
    cp "${RL_KIT}"/age-{identity.age,recipient.txt} "${kit_usb}/"
    for f in age-identity.age age-recipient.txt; do
      cmp "${RL_KIT}/${f}" "${kit_usb}/${f}" && echo "${f}: copied"
    done
    udisksctl unmount --block-device "$(findmnt -no SOURCE "${kit_usb}")"
    ```

    Each file is reported as copied, and `udisksctl` reports the stick unmounted. If it reports `target is busy`, a program still has the stick open, most often **Files**, which keeps running in the background after its windows close: `fuser -vm "${kit_usb}"` names the program. For Files, select the eject button next to **RL-KIT** in the Files sidebar, which unmounts the stick, or quit Files with `nautilus -q` and run the `udisksctl` line again.

6. **Put in the safe:** the printed pages and `yubikey-backup`; the USB stick follows at the end of Part 4, which adds the vault exports to it. The safe then holds the AWS root password and an MFA device together, which is accepted for a safe (decision log, 2026-11-05).

## Part 3: The encrypted copy in Google Drive and OneDrive

1. **Encrypt the kit file with the memorized passphrase,** using AES-256 and a slow passphrase hash, which makes guessing the passphrase from a stolen copy expensive:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    gpg --symmetric --cipher-algo AES256 --s2k-digest-algo SHA512 --s2k-count 65011712 \
      --output "${RL_KIT}/russetleaf-break-glass-kit.txt.gpg" "${RL_KIT}/kit.txt"
    ```

    GnuPG's passphrase window has two fields, the passphrase and a second one to confirm it: the **kit passphrase**, typed from memory, in both, then **OK**. (Where the passphrase window has no confirmation field, a second window, **Please re-enter this passphrase**, asks again.)

2. **Prove the passphrase,** after clearing the passphrase that `gpg-agent` has just cached (otherwise the test proves nothing):

    ```bash
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    gpgconf --reload gpg-agent
    gpg --decrypt "${RL_KIT}/russetleaf-break-glass-kit.txt.gpg" | head -n 1
    ```

    The passphrase window asks once: the **kit passphrase**, typed from memory. It prints the kit's title line, and no other line of the kit, since the next lines hold Bitwarden's recovery code and API key; `gpg` also prints its own status lines about the encryption on standard error, which are expected.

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

    Expected: `Syncing complete.`

2. **Check for attachments:** a JSON export does not contain file attachments. The command prints how many items have them:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw list items | jq '[.[] | select((.attachments // []) | length > 0)] | length'
    ```

    If it is not `0`, keep each attachment's content as a note (an item of the **Note** type) instead (or export the vault in the `zip` format, which includes attachments, to `/dev/shm/rl-kit` and encrypt that file the same way). Items in the trash and Sends are never exported.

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

    The passphrase window opens once for each export, two in all, each with the passphrase and its confirmation: the **kit passphrase**, typed from memory, every time (each file gets a new random salt, so `gpg-agent`'s cache never answers for a new encryption).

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

    The passphrase window asks at each decryption, twice in all: the **kit passphrase**, typed from memory (each export has its own salt, so the cache entry of the first does not answer for the second).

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

6. **Lock the CLI and clean up:** stop the kit's `gpg-agent`, which clears the kit passphrase it cached during Parts 3 and 4, and delete the folder in memory, in a block of its own, not logged, since `unset` must act on the terminal itself.

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION
    GNUPGHOME=/dev/shm/rl-kit/gnupg gpgconf --kill gpg-agent
    rm -rf /dev/shm/rl-kit
    unset GNUPGHOME
    ls -d /dev/shm/rl-kit 2>/dev/null || echo "kit folder in memory deleted"
    ```

    **Expected:** `Your vault is locked.`, then `kit folder in memory deleted`, and nothing else. The `unset GNUPGHOME` keeps later `gpg` commands in this terminal off a folder that no longer exists; the next `gpg` command starts a new agent.

**Reading the exports without Bitwarden:** on any computer with GnuPG, decrypt each into a folder in memory with its own GnuPG home, so the kit passphrase is not cached by the computer's own agent and no `~/.gnupg` is created on disk (`RL_KIT=/dev/shm/rl-kit; mkdir -m 700 "${RL_KIT}" "${RL_KIT}/gnupg"; GNUPGHOME="${RL_KIT}/gnupg" gpg --output "${RL_KIT}/vault.json" --decrypt russetleaf-vault-export.json.gpg`), read the entries with a text editor or `jq` (for example `jq '.items[] | {name, login}' /dev/shm/rl-kit/vault.json`), then stop that agent and delete the folder when done (`GNUPGHOME=/dev/shm/rl-kit/gnupg gpgconf --kill gpg-agent; rm -rf /dev/shm/rl-kit`). The same file imports into a new password manager that reads Bitwarden's JSON format, Bitwarden included.

## Checks

- [ ] The identity file decrypted a test file encrypted to the recipient, with the passphrase from `age russetleaf - backups key`, and the test file's header showed the post-quantum stanza `mlkem768x25519` (Part 1, step 4).
- [ ] No plain identity is left on the workstation: `grep -rlsE 'AGE-SECRET-KEY-PQ-1[0-9A-Z]{50}' ~ /dev/shm` prints nothing (the pattern needs a whole identity, so this guide's mentions of the prefix in the repo clones do not match).
- [ ] The encrypted kit decrypts with the memorized passphrase after `gpgconf --reload gpg-agent` (Part 3, step 2), and the copies **downloaded from Google Drive** and **from OneDrive** are identical to it (Part 3, step 4).
- [ ] The kit file holds the seven items, Bitwarden's four lines (the account email, the recovery code and the API key's `client_id` and `client_secret`; no master password) and the backup key's identity file, and nothing else from the vault (Part 2, steps 1 to 3); the kit's copy of the API key signs in (Part 2, step 2); the vault has no item holding the API key, and none in its trash: `bw list items --search Bitwarden | jq '[.[] | select(.name | test("api key"; "i"))] | length'`, and the same with `--trash` after `items`, both print `0`.
- [ ] The safe holds the printed pages, with the identity file on the last, the USB stick and `yubikey-backup`.
- [ ] Bitwarden holds the backup key's passphrase and recipient, and the recipient matches the key (Part 1, step 5).
- [ ] Both exports (the vault and the `Shared accounts` collection) decrypt with the memorized passphrase after `gpgconf --reload gpg-agent`, and their item counts add up to the number `bw` lists (Part 4, step 4); the copies downloaded from Google Drive and OneDrive are identical to them, and copies are on the USB stick.
- [ ] `/dev/shm/rl-kit` no longer exists.

## Using the key

For a restore from Cloudflare R2 or the quarterly drill, `age` decrypts with the identity file on the USB stick, asking for its passphrase; the decrypted identity never reaches a file. Work in a folder in memory that only the operator can read, since `age` creates its output with the shell's default permissions. First create the folder:

```bash
mkdir -m 700 /dev/shm/rl-kit
ls -ld /dev/shm/rl-kit
```

**Expected:** a line beginning `drwx------`. Then download the encrypted copy into `/dev/shm/rl-kit` (step 2.5's copy job sets the object names), and decrypt it there, in a block of its own, not logged, since `age` prompts:

```bash
RL_KIT=/dev/shm/rl-kit
kit_usb="/media/${USER}/RL-KIT"
age --decrypt --identity "${kit_usb}/age-identity.age" --output "${RL_KIT}/<file>" "${RL_KIT}/<file>.age"
```

`age` asks once, on the terminal: `Enter passphrase for identity file "/media/<user>/RL-KIT/age-identity.age":`: the `Passphrase` field of `age russetleaf - backups key`, copied from the Bitwarden app, or typed from the printed kit when Bitwarden is out of reach. **Expected:** no output, and `/dev/shm/rl-kit/<file>` holds the decrypted copy; `age` exits 0 only when the whole file decrypted. Once the restore is done, delete the folder (`rm -rf /dev/shm/rl-kit`) and put the USB stick back in the safe.

**Without the USB stick,** write the identity file again from the printed kit or the encrypted cloud copy, in the same folder in memory:

- **From the encrypted cloud copy:** download `russetleaf-break-glass-kit.txt.gpg` from Google Drive or OneDrive to `~/Downloads`, and extract the identity file from it, with a GnuPG home in memory so the computer's own agent does not keep the kit passphrase cached and no `~/.gnupg` is created on disk. In a block of its own, since `gpg` prompts; the passphrase window asks for the **kit passphrase**, typed from memory:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    mkdir -p -m 700 "${RL_KIT}" "${RL_KIT}/gnupg"
    GNUPGHOME="${RL_KIT}/gnupg" gpg --decrypt ~/Downloads/russetleaf-break-glass-kit.txt.gpg \
      | sed -n '/^-----BEGIN AGE ENCRYPTED FILE-----$/,/^-----END AGE ENCRYPTED FILE-----$/p' >"${RL_KIT}/age-identity.age"
    GNUPGHOME="${RL_KIT}/gnupg" gpgconf --kill gpg-agent
    head -n 1 "${RL_KIT}/age-identity.age"
    ```

    **Expected:** `-----BEGIN AGE ENCRYPTED FILE-----`.
- **From the printed kit:** create the folder (`mkdir -p -m 700 /dev/shm/rl-kit`), then type the lines from `-----BEGIN AGE ENCRYPTED FILE-----` to `-----END AGE ENCRYPTED FILE-----` on its last page into a file in it, with `vim -n -i NONE /dev/shm/rl-kit/age-identity.age`. A mistyped character makes `age` refuse the file rather than decrypt wrongly, since `age` releases no "unauthenticated output" ([`age(1)`](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age.1.ronn)): compare the lines with the page again, and correct them.

Then decrypt as above with `--identity /dev/shm/rl-kit/age-identity.age` (the prompt names that path), and delete the folder afterwards (`rm -rf /dev/shm/rl-kit`).

## Keeping the kit current

- **When a kit item changes** (one of the seven items, or Bitwarden's recovery code or API key: for example a replaced YubiKey's PIN, a used or regenerated backup code, a rotated API key; [ADR 1061](../adr/1061-credential-rotation.md)): update Bitwarden when the change is to one of the seven items, then refresh the whole kit in one sitting (a new recovery code or API key goes straight into the kit file at Part 2, step 2):
    1. Run the setup block in [Before starting](#before-starting), plug in the USB stick, and copy the backup key's two files from it into memory, since Part 2 appends the identity file to the kit file and copies both back:

        ```bash
        RL_KIT=/dev/shm/rl-kit
        cp "/media/${USER}/RL-KIT"/age-{identity.age,recipient.txt} "${RL_KIT}/"
        ls "${RL_KIT}"
        ```

        **Expected:** `age-identity.age`, `age-recipient.txt` and `gnupg`.
    2. Repeat Part 2, steps 1 to 4 (Part 2, step 5 is skipped, as the stick already holds the key's files), and Part 3, steps 1 and 2.
    3. Make a new vault export (Part 4, steps 1 to 4), so the kit and the exports are replaced together.
    4. Replace the three files (the kit and both exports) in both cloud folders in one pass (see **Replacing a cloud copy** below), and check the six downloaded copies as in Part 3, step 4.
    5. Copy the exports to the USB stick and clean up (Part 4, steps 5 and 6), then replace the printed pages in the safe and shred the old ones.

    A change to any other item needs no refresh: it is in Bitwarden at once, and in the next vault export (below).
- **The vault export** is renewed (Part 4, steps 1 to 6) **after each piece of work that adds or changes items** (a plan step, an improvement, a rotation, a new subsystem's credentials: one export at its end, however many items changed), and **quarterly** regardless. The export is what restores the vault if Bitwarden is lost or the memorized master password is forgotten, so a change not yet exported would have to be redone; the new exports replace the old ones in both cloud folders (see below) and on the USB stick.
- **Replacing a cloud copy** (a refreshed kit, new vault exports, a new router configuration backup): **delete the old file first**, then upload the new one, since uploading over a file can keep the old one as an earlier version; then delete the old file from the trash too, where both services otherwise keep it for 30 days, so a superseded copy does not linger:
    - **Google Drive** (`drive.google.com`): in the folder, select the file and delete it; then **Trash** in the left panel, select the file, and **Delete forever** (**Empty trash** deletes everything in the trash).
    - **OneDrive** (`onedrive.live.com`): in the folder, select the file and delete it; then **Recycle bin** in the left navigation, select the file, and **Delete** at the top (**Empty recycle bin** deletes everything in it).
- **Every 6 months** (in May and November, by the [exercise program](../../exercises.md#calendar)'s calendar): confirm both memorized secrets, signing in to the Bitwarden web app with the master password typed (not filled in) and decrypting the cloud copies with the kit passphrase; download both cloud copies and decrypt them after `gpgconf --reload gpg-agent`, test the identity file on the USB stick (the two blocks below), and check the kit for **drift** from Bitwarden: generate a fresh kit file (Part 2, step 1, after the setup block in [Before starting](#before-starting)), and compare its Bitwarden items with the cloud copy's, without printing either; the passphrase window asks for the **kit passphrase**, typed from memory:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    export GNUPGHOME="${RL_KIT}/gnupg"
    items='/^==== /,/^---- end of the Bitwarden items ----$/p'
    gpg --decrypt ~/Downloads/russetleaf-break-glass-kit.txt.gpg | sed -n "${items}" >"${RL_KIT}/kit-cloud.txt"
    sed -n "${items}" "${RL_KIT}/kit.txt" >"${RL_KIT}/kit-now.txt"
    cmp -s "${RL_KIT}/kit-cloud.txt" "${RL_KIT}/kit-now.txt" && echo "The kit is current" || echo "The kit is stale: refresh it"
    ```

    A stale kit means a refresh was missed: refresh it as above.

    Then test the identity file on the USB stick: plug in the stick, and encrypt a test file to its recipient, checking the post-quantum stanza as in Part 1, step 4:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    kit_usb="/media/${USER}/RL-KIT"
    printf 'backup test\n' | age --encrypt --recipients-file "${kit_usb}/age-recipient.txt" --output "${RL_KIT}/age-test.age"
    head -c 4096 "${RL_KIT}/age-test.age" | grep -a -c -E '^-> mlkem768x25519( |$)'
    ```

    **Expected:** `1`. Then decrypt it with the stick's identity file, in a block of its own, not logged, since `age` prompts:

    ```bash
    RL_KIT=/dev/shm/rl-kit
    kit_usb="/media/${USER}/RL-KIT"
    age --decrypt --identity "${kit_usb}/age-identity.age" "${RL_KIT}/age-test.age"
    ```

    `age` asks `Enter passphrase for identity file "/media/<user>/RL-KIT/age-identity.age":`: the `Passphrase` field of `age russetleaf - backups key`, copied from the Bitwarden app. **Expected:** `backup test`. Then clean up with Part 4, step 6, and delete the downloaded copies from `~/Downloads`.

## Replacing the backup key

An `age` key has no expiry date, so the key stays in use until it is replaced. It is replaced when the identity or its passphrase may have been exposed (the [break-glass kit compromise runbook](../../runbooks/break-glass-kit-compromise.md#part-13-the-backup-key)), when the passphrase is lost, and on the schedule [step 2.5's spec](../../specs/phase-1/2.5-disaster-recovery-copies.md#decisions) sets.

> [!IMPORTANT]
> **PENDING THE OPERATOR:** whether the key is also replaced on a schedule, and how often, is decision 10 in [step 2.5's spec](../../specs/phase-1/2.5-disaster-recovery-copies.md#decisions) (recommended: every two years, NIST SP 800-57 Part 1's cryptoperiod for a private key-transport key). Once it is answered, this section gives the schedule and the reminder that keeps it.

1. **Rename the old item** in the Bitwarden desktop app, by the [naming standard](../../standards/naming.md)'s form for retired keys: open `age russetleaf - backups key`, select **Edit**, change its **Name** to `age russetleaf (retired v1) - backups key` (or the next free `v<n>`, if an earlier retired key's item still exists), add to its **Notes** the date it was retired (today) and the date to delete it (35 days after step 4 below), and select **Save**. The kit generator no longer finds it, so the new key's item can take the name.
2. **Keep the old identity file** on the USB stick until the last copy encrypted to the old key has expired from Cloudflare R2 (35 days after the cluster switches to the new recipient): plug in the stick and rename it. (The naming standard has no rule for files on the stick; the names below are pending the rule proposed as decision 11 in [step 2.5's spec](../../specs/phase-1/2.5-disaster-recovery-copies.md#decisions).)

    ```bash
    kit_usb="/media/${USER}/RL-KIT"
    mv "${kit_usb}/age-identity.age" "${kit_usb}/age-identity-retired-<YYYYMMDD>.age"
    mv "${kit_usb}/age-recipient.txt" "${kit_usb}/age-recipient-retired-<YYYYMMDD>.txt"
    ls "${kit_usb}"
    ```

    **Expected:** the two renamed files, with the vault exports and the router's configuration backup.
3. **Create the new key:** run the setup block in [Before starting](#before-starting), then [Part 1](#part-1-create-the-backup-key) in full, with a new item named `age russetleaf - backups key` and a new passphrase.
4. **Give the cluster the new recipient:** the recipient in the R2 copy job (step 2.5) is replaced with the new item's notes, and a manual run of the job encrypts a fresh copy to it, whose header holds the stanza `mlkem768x25519` (the header check in Part 1, step 4, run on a downloaded copy).
5. **Refresh the kit** with the new identity file: Part 2, steps 1 to 5, Part 3 and Part 4, so the printed and encrypted copies hold the new key, then replace the printed pages in the safe and shred the old ones.
6. **Retire the old key** once 35 days have passed since step 4: delete the `-retired-` files from the USB stick, and delete the old item from Bitwarden and then from its trash.

## If something goes wrong

- **The USB stick fails or is lost:** write the identity file again from the encrypted cloud copy or the printed kit ([Using the key](#using-the-key)), and the recipient from the notes of `age russetleaf - backups key`, and write a new stick (Part 2, step 5, and Part 4, step 5).
- **The identity file's passphrase is lost:** copies of it are in Bitwarden, the printed kit and the encrypted kit; if all are lost, the R2 copies cannot be decrypted. [Replace the key](#replacing-the-backup-key), and rely on the copies in AWS until the R2 copies made with the old key have expired (35 days).
- **The kit passphrase is forgotten:** the cloud copies cannot be opened. While the printed copy and Bitwarden are still available, generate a new [passphrase](account-sign-in.md#generated-passwords-and-passphrases) (six words, separated by `-`, capitalized, with a number) and repeat Part 3, replacing both cloud copies.
- **The kit may be exposed, or the safe is stolen:** follow the [break-glass kit compromise runbook](../../runbooks/break-glass-kit-compromise.md).
- **The Google or Microsoft account is compromised:** the copy stays protected by the passphrase. Secure the account, then make a new copy with a new kit [passphrase](account-sign-in.md#generated-passwords-and-passphrases) (six words, separated by `-`, capitalized, with a number), and change the most important items in it (the AWS root password, the Bitwarden master password, the backup key) if the passphrase could have been weak or seen.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- `age`: ["README"](https://github.com/FiloSottile/age/blob/v1.4.0/README.md) (usage, post-quantum keys, passphrase-protected key files), v1.4.0, checked 2026-12-28
- `age`: ["age(1)"](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age.1.ronn) (`--passphrase`, `--armor`, `--identity`, recipients and identities, exit status), v1.4.0, checked 2026-12-28
- `age`: ["age-keygen(1)"](https://github.com/FiloSottile/age/blob/v1.4.0/doc/age-keygen.1.ronn) (`-o`, `-y`, the post-quantum default), v1.4.0, checked 2026-12-28
- `age`: ["pq.go"](https://github.com/FiloSottile/age/blob/v1.4.0/pq.go) (the hybrid recipient's stanza type `mlkem768x25519`), v1.4.0, checked 2026-12-28
- C2SP: ["age"](https://github.com/C2SP/C2SP/blob/main/age.md) (the header's version line and recipient stanzas), checked 2026-12-28
- aqua: ["FiloSottile/age registry entry"](https://github.com/aquaproj/aqua-registry/blob/main/pkgs/FiloSottile/age/registry.yaml) (the release archive's `age/` folder, from the `files` entries `age` and `age-keygen`), checked 2026-12-28
- `age`: the prompts in its source code, [`cmd/age/age.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age/age.go) (`Enter passphrase (leave empty to autogenerate a secure one):`, `Confirm passphrase:`) and [`cmd/age/parse.go`](https://github.com/FiloSottile/age/blob/v1.4.0/cmd/age/parse.go) (`Enter passphrase for identity file`), v1.4.0, checked 2026-12-28
- mise: ["registry/age.toml"](https://github.com/jdx/mise/blob/main/registry/age.toml) (the `aqua:FiloSottile/age` backend; the `bins` line, `bins = ["age", "age-inspect", "age-keygen", "age-plugin-batchpass"]`; `age --version` prints `v<version>`), checked 2026-12-28
- GnuPG: ["Operational GPG Commands (symmetric encryption)"](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html), checked 2026-11-12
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
