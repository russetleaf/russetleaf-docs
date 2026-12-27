# Runbook: dispose of or reuse equipment

> [!NOTE]
> The commands in this runbook come from each tool's documentation, checked on the dates in [References](#references). The nodes' firmware setup screens differ by manufacturer and are not documented by the manufacturers for these models in a form this runbook can quote, so the BIOS steps name the setting, not the menu path: record the labels the screen shows at the first use, and fix the step. When a screen differs from this runbook, follow what the screen shows.

## Summary

Use this runbook when a piece of RussetLeaf's equipment leaves the project's control (sold, given away, recycled, returned under warranty) or is reused for something outside the project: a node (`rl-onprem-cp01` to `rl-onprem-cp03`), the workstation `rl-onprem-ws01`, the router `rl-onprem-rt01`, a drive taken out of any of them, a USB stick, or a YubiKey. It removes the device from the project's systems, erases what it holds, and records how, as ISO/IEC 27001:2022 Annex A control 7.14 (secure disposal or re-use of equipment) expects.

The erasure follows NIST SP 800-88 Rev. 2, *Guidelines for Media Sanitization* (September 2025), which defines three levels:

- **Clear:** "applies logical techniques to sanitize data in all user-addressable storage locations for protection against simple, non-invasive data recovery techniques using the same interface that is available to the user".
- **Purge:** "applies physical or logical techniques to render target data recovery infeasible using state-of-the-art laboratory techniques".
- **Destroy:** "renders target data recovery infeasible using state-of-the-art laboratory techniques and results in the subsequent inability to use the media to store data".

Every drive in the project has held **internal** or **secret** information ([security policy](../security/policy.md#information-classification)): the nodes' disks hold the cluster's Secrets and the database, and the workstation's disk holds the operator's keys and sessions. So every drive that leaves the project is **purged** with the drive's own erase command, after the operating system's own wipe; a drive that cannot be purged, and any USB stick or memory card, is **destroyed**.

## Symptoms

- A node, the workstation or the router is being replaced, sold, given away, recycled or returned for repair.
- A drive is being removed from a device, for an upgrade or because it failed.
- A USB stick or a YubiKey is being retired.

## Impact

| Device | What it holds | If disposed of without this runbook |
|---|---|---|
| A node | Talos's machine configuration (with the cluster's certificates and keys), etcd (every Kubernetes Secret), the database and volumes | The cluster's secrets and the site's data, if the key of the disk encryption is also recovered |
| The workstation | The SSH and signing key handles, the Git and `gh` sessions, Bitwarden's local copy, downloads | Sessions and files usable to reach the project's accounts |
| The router | The admin login, the WireGuard private keys and the network's configuration | Remote access to the server network until the keys are replaced |
| A YubiKey | The FIDO2 credentials of every account it is registered with | A second factor for each account, if its PIN is known |
| A USB stick | Whatever was copied to it, such as the encrypted `RL-KIT` | The encrypted data, open to offline attack |

## Checks

1. **Identify the device:** its hostname or name, make, model and serial number (on its label), and the Bitwarden items named after it (`<hostname> - <purpose>`). Start a record with these and the date; every part below adds its outcome to it.
2. **Decide the outcome:** **reuse inside the project** (Part 2 only, or the [replace-node](#related) runbook for a node that rejoins the cluster), **leaves the project** (every part that applies to the device), or **destroy** (Part 7 after Parts 1 and 2).
3. **Check that nothing depends on the device alone:** for a node, the cluster is healthy and the other two nodes are up (`talosctl --nodes <other-node-ip> etcd members` lists three members, and `kubectl get nodes` shows all three `Ready`); for the workstation, a second computer can reach the accounts ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md#a-second-or-replacement-workstation)).
4. **Have a USB stick with Ubuntu Desktop** (the same release as the workstation) for Part 3, written as in the [workstation install guide](../phase-1-russetleaf-dev/setup/workstation-install.md).

## Likely causes

- A hardware failure, or an upgrade to larger or faster hardware.
- The end of the hardware's support (no more firmware updates).
- A YubiKey that is lost and later found, or replaced ([break-glass kit compromise runbook](break-glass-kit-compromise.md)).

## Fixes

### Part 1: Remove a node from the cluster

1. **Reset the node through Talos,** from the workstation, which cordons and drains it, takes it out of etcd and wipes its disks:

    ```bash
    talosctl --nodes <node-ip> reset --graceful --wipe-mode all
    ```

    `--graceful` (the default) is described as "attempt to cordon/drain node and leave etcd (if applicable)"; `--wipe-mode all` (the default, of the modes `all`, `system-disk` and `user-disks`) wipes every disk. The node shuts down when it is done.

2. **Delete its Kubernetes Node object,** which the reset leaves behind (Sidero Labs: "It is still necessary to remove the node from Kubernetes"):

    ```bash
    kubectl delete node <hostname>
    ```

3. **Check the cluster:** `talosctl --nodes <other-node-ip> etcd members` lists two members, neither of them the reset node, and `kubectl get nodes` lists the other two nodes `Ready`. Two control-plane nodes keep etcd's quorum but cannot lose another: replace the node soon ([ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md)).
4. **Remove its address reservation** on the router (`rl-onprem-rt01`), in the DHCP reservations of the server network ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)), and its entry from the endpoints in the talosconfig and the OpenTofu configuration in `russetleaf-infra`, through a pull request.

Talos's reset is the operating system's own wipe. The disk was encrypted and sealed to the node's TPM (step 2.2), so the data left on it cannot be read without that TPM; the drive's own purge (Part 3) still follows, because the drive may keep copies of old blocks that neither Talos nor the encryption ever overwrote.

### Part 2: Clear the firmware

In the BIOS setup of a node or the workstation (the key to open it is shown at power-on), with the device's BIOS administrator password (item `<hostname> - firmware administrator`):

1. **Clear the TPM,** which destroys the keys that sealed the disk encryption.
2. **Restore the Secure Boot keys to the factory defaults,** removing the Talos keys enrolled in step 2.2.
3. **Load the factory default settings,** then **remove the BIOS administrator password,** so the next owner can use the machine.

Record the labels the screen shows for each, and fix this part.

### Part 3: Purge the drives

Boot the device from the Ubuntu Desktop USB stick (**Try Ubuntu**), connect it to the internet, and open a terminal.

1. **Find the drives and their type:**

    ```bash
    lsblk -d -o NAME,TRAN,MODEL,SERIAL,SIZE
    ```

    `TRAN` shows `nvme` for an NVMe drive and `sata` for a SATA drive. Match the serial number to the record, so only the right drive is erased.

2. **An NVMe drive:** install `nvme-cli` and start a sanitize with a cryptographic erase (on the controller device, `/dev/nvme0`), then follow its progress until the log shows it complete:

    ```bash
    sudo apt-get install --yes nvme-cli
    sudo nvme sanitize /dev/nvme0 --sanact=start-crypto-erase
    sudo nvme sanitize-log /dev/nvme0
    ```

    Run `sudo nvme sanitize-log /dev/nvme0` again until **Sanitize Progress** reaches the end and the status shows the sanitize completed.

    If the drive refuses the crypto erase, run the same command with `--sanact=start-block-erase`. If it refuses both, use a format with secure erase: `sudo nvme format /dev/nvme0n1 --ses=1` ("User Data Erase: All user data shall be erased").

3. **A SATA drive:** check the drive's security state first:

    ```bash
    sudo hdparm -I /dev/sda
    ```

    In the **Security** section, the drive must show **supported** and **not frozen** (and **supported: enhanced erase** for the enhanced erase). If it shows **frozen**, the computer's firmware locked the security commands at power-on: try it on another computer, and if it stays frozen, **destroy** the drive (Part 7). Otherwise set a temporary drive password, then run the enhanced erase (or `--security-erase`, if **enhanced erase** is not supported), which removes the password again:

    ```bash
    sudo hdparm --user-master u --security-set-pass rl-erase /dev/sda
    sudo hdparm --user-master u --security-erase-enhanced rl-erase /dev/sda
    ```

    The password `rl-erase` is not a secret: it exists only for the erase, and a successful erase sets the drive's security back to disabled (run `sudo hdparm -I /dev/sda` again: **not enabled**). Do not power the drive off between the two commands, since a drive left with a password is locked.

4. **Verify:** `lsblk -o NAME,SIZE,FSTYPE,PARTLABEL` shows the drive with **no partitions** (Talos's `EFI`, `META`, `STATE` and `EPHEMERAL` are gone), and `sudo blkid /dev/<drive>; echo $?` prints only `2` (nothing identified). Record the drive's serial number, the command and tool version used (`nvme version` or `hdparm -V`) and the result.

The workstation's drive is purged the same way, after its accounts are cleaned up (Part 4).

### Part 4: Retire the workstation's access

Before purging its drive (Part 3), follow the workstation YubiKey setup guide's [retirement of the old machine](../phase-1-russetleaf-dev/setup/workstation-yubikey.md#a-second-or-replacement-workstation) (delete its authentication and signing keys on GitHub and GitLab, and check each account lists only the keys of machines in use), then:

1. **Remove its WireGuard peer** from the router (**VPN → Site-to-Site VPN**, [server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)).
2. **Sign out of its sessions** from each account's own device or session list: Bitwarden (**Settings → Security → Devices**), the Google Accounts, GitHub and Slack ([break-glass kit compromise runbook](break-glass-kit-compromise.md), which lists where each account shows its sessions).
3. **Delete or archive its Bitwarden items** (`rl-onprem-ws01 - login`, `rl-onprem-ws01 - disk encryption`, `rl-onprem-ws01 - RussetLeaf Git signing key`, and any other `rl-onprem-ws01 - ...` item).

### Part 5: Reset the router

1. **Export its configuration** first, if it is being replaced by a router that takes the same settings ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)).
2. **Restore the factory defaults** from its web interface, signed in as in the [server network setup guide, Part 4, step 7](../phase-1-russetleaf-dev/setup/server-network.md#part-4-wireguard-for-the-workstation): **System Tools → Management → Factory Default Restore**, then **Factory Restore**. This removes the admin login, the WireGuard keys and the network's configuration.
3. **Replace the WireGuard keys** on the new router and the workstation, rather than importing the old private keys, since the old router held them.
4. **Delete or archive its Bitwarden items** (`rl-onprem-rt01 - admin login` and any other `rl-onprem-rt01 - ...` item), and delete the old configuration backups from the kit folders on Google Drive and OneDrive once the new router's backup is made.

### Part 6: Reset a YubiKey

1. **Remove the key from every account first,** following the [break-glass kit compromise runbook](break-glass-kit-compromise.md) for each account it is registered with, and its line from `/etc/u2f_mappings` and its SSH key handles from `~/.ssh` on the workstation ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md)). Check that every account still has a second security key.
2. **Reset each application** on the key, with it the only key inserted:

    ```bash
    ykman fido reset
    ykman oath reset
    ykman openpgp reset
    ykman piv reset
    ```

    `ykman fido reset` "wipes all FIDO credentials on the YubiKey" and "removes the PIN code"; the reset "is triggered immediately after the YubiKey is inserted, and it requires that the YubiKey be touched", so follow what the screen asks, without delay, and touch the key. `ykman openpgp reset` sets the OpenPGP PINs back to their defaults (Yubico: "The attestation key and certificate are not reset"). Each command asks for confirmation (none is given `--force`). If `ykman piv reset` is not available in the installed `ykman` (Yubico notes it is not in version 5.4.0), record that and skip it: the project stores nothing in PIV.

3. **Remove the key's PIN** from the `YubiKeys - PINs` item in Bitwarden, and update [ADR 1056](../phase-1-russetleaf-dev/adr/1056-aws-root-mfa-two-security-keys.md)'s key names if a replacement takes a new name.

### Part 7: Destroy

For a drive that cannot be purged (Part 3), a failed drive that no longer accepts commands, and every USB stick and memory card (whose controllers give no erase command whose result can be checked): take it to an electronics recycler that **destroys** drives and issues a **certificate of destruction** with the serial number. Keep the certificate with the record.

### Part 8: Record the disposal

1. **Record it** in the plan's [decision log](../phase-1-russetleaf-dev/plan.md#decision-log): the date, the device and its serial number, the outcome (reused, left the project, destroyed), its make and model, the method for each drive (purge or destroy), the technique and the tool with its version (Part 3's command, or destruction, with the certificate from the recycler), the verification and who did it, as in the sample certificate of sanitization in NIST SP 800-88 Rev. 2, Appendix C.
2. **Update the inventories:** the hardware table in the [design](../phase-1-russetleaf-dev/design.md#on-premises-hardware), the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#what-exists-and-where-its-copies-are), and the [server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md), through a pull request.

## Escalation

- **The Talos reset fails, or the node no longer responds:** the node cannot leave etcd by itself. Find its member ID with `talosctl --nodes <other-node-ip> etcd members`, remove it with `talosctl --nodes <other-node-ip> etcd remove-member <member-id>`, delete its Node object, then purge its drive (Part 3) or destroy it (Part 7).
- **The device was lost or stolen instead:** this runbook does not apply; treat it as an incident, and replace every credential the device held ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md); the [break-glass kit compromise runbook](break-glass-kit-compromise.md) for a YubiKey).

## Related

- `docs/runbooks/replace-node.md` in `russetleaf-gitops` (planned, step 7.11): a node that is reset and rejoins the cluster
- [Risk register](../security/risk-register.md) (R12, the site's equipment stolen or damaged) and the [statement of applicability](../security/controls-matrix.md) (7.10, 7.14)
- [Runbook index](../runbooks.md)

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- NIST: ["Guidelines for Media Sanitization (SP 800-88 Rev. 2)"](https://csrc.nist.gov/pubs/sp/800/88/r2/final), September 2025 (the glossary's Clear, Purge and Destroy; Appendix C, the sample certificate of sanitization), checked 2026-12-01
- Sidero Labs: ["Resetting a machine"](https://docs.siderolabs.com/talos/v1.12/configure-your-talos-cluster/lifecycle-management/resetting-a-machine), ["Scaling down"](https://docs.siderolabs.com/talos/v1.12/deploy-and-manage-workloads/scaling-down) and the [CLI reference](https://docs.siderolabs.com/talos/v1.12/reference/cli) (`etcd members`, `etcd remove-member`), checked 2026-12-01; the flags from `talosctl reset --help` (`talosctl` v1.14.7), checked 2026-12-01
- nvme-cli: ["nvme-sanitize"](https://manpages.ubuntu.com/manpages/noble/man1/nvme-sanitize.1.html), ["nvme-sanitize-log"](https://manpages.ubuntu.com/manpages/noble/man1/nvme-sanitize-log.1.html) and ["nvme-format"](https://manpages.ubuntu.com/manpages/noble/man1/nvme-format.1.html) (Ubuntu 24.04), checked 2026-12-01
- `hdparm`: ["hdparm(8)"](https://man7.org/linux/man-pages/man8/hdparm.8.html) (`--security-set-pass`, `--security-erase`, `--security-erase-enhanced`, `--user-master`), checked 2026-12-01; the Linux kernel ATA wiki (archived): ["ATA Secure Erase"](https://archive.kernel.org/oldwiki/ata.wiki.kernel.org/index.php/ATA_Secure_Erase.html) (the `hdparm -I` security lines, and the password cleared after the erase), checked 2026-12-01
- Ubuntu: ["Try Ubuntu Desktop"](https://ubuntu.com/desktop/docs/en/24.04/tutorial/try-ubuntu-desktop/), checked 2026-12-01
- Yubico: ["FIDO commands"](https://docs.yubico.com/software/yubikey/tools/ykman/FIDO_Commands.html), ["OATH commands"](https://docs.yubico.com/software/yubikey/tools/ykman/OATH_Commands.html), ["OpenPGP commands"](https://docs.yubico.com/software/yubikey/tools/ykman/OpenPGP_Commands.html) and ["PIV commands"](https://docs.yubico.com/software/yubikey/tools/ykman/PIV_Commands.html), checked 2026-12-01
- TP-Link: ["ER605 User Guide"](https://static.tp-link.com/upload/manual/2024/202407/20240724/1910013755_ER605(UN)_UG.pdf) (revision 2.20.0, 2024: System Tools, Management and Time Settings), checked 2026-12-01
- NIST: ["800-53-Rev5-to-ISO 27001-2022 Informative Reference Details"](https://csrc.nist.gov/projects/olir/informative-reference-catalog/details?referenceId=155) and its [crosswalk spreadsheet](https://csrc.nist.gov/csrc/media/Projects/olir/documents/submissions/sp800-53r5-to-iso-27001-mapping-2022-OLIR-2023-10-12-UPDATED.xlsx) (the free NIST mapping of SP 800-53 Rev. 5 to ISO/IEC 27001:2022, version 1.0.0; Annex A control 7.14 by number; ISO/IEC 27001 itself is sold and was not read), checked 2026-12-27
