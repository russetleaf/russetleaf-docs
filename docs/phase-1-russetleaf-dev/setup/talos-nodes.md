# Setup guide: preparing the Talos nodes

The step-by-step procedure for preparing the three nodes of the on-premises cluster `rl-onprem` before Talos is installed (Phase 1 [step 2.2](../plan.md#step-22-talos-cluster-three-control-plane-nodes)): reading each node's firmware, updating it, setting the firmware options Talos needs, erasing any old system, putting Secure Boot into setup mode, labeling the machines, and starting each node from the Talos Secure Boot ISO so that it enrolls the keys and waits for its configuration. The reasoning is in the [step 2.2 spec](../../specs/phase-1/2.2-talos-cluster.md) and [ADR 1067](../adr/1067-talos-secure-boot-keys.md); the hardware is listed in the design's [on-premises hardware](../design.md#on-premises-hardware).

> [!NOTE]
> The firmware labels in this guide are those Dell's and Lenovo's manuals give, and those the screens showed when the procedure was last carried out. Dell labels are from the screens at BIOS 1.32.0 and Dell's "OptiPlex 3050 Micro Owner's Manual", Rev. A00 (2017-02); Dell's online manuals could not be fetched on 2027-01-02. Where a Dell label is only on the screen, the guide says so. Firmware updates change the menus without notice, and the manuals can lag behind them. Lenovo publishes no setup menu reference for the ThinkCentre M710q, so its labels are those its screens showed during the survey in Part 1, with firmware M1AKT59A. Where a screen differs, follow what it shows and fix this guide to match.

| Node | Model | Setup key | One-time boot menu | Disk |
|---|---|---|---|---|
| `rl-onprem-cp01` | Lenovo ThinkCentre M710q Tiny | **F1**, pressed repeatedly while it starts | **F12**, pressed repeatedly: **Startup Device Menu** | 256 GB NVMe SSD |
| `rl-onprem-cp02` | Dell OptiPlex 3050 Micro | **F2**, as soon as the Dell logo appears | **F12**, as soon as the Dell logo appears | 256 GB SSD |
| `rl-onprem-cp03` | Dell OptiPlex 5060 Micro | **F2**, as soon as the Dell logo appears | **F12**, as soon as the Dell logo appears | 256 GB NVMe SSD |

## Before starting

- The three nodes on the server network's switch, with a monitor and a USB keyboard that can be moved between them ([server network setup guide](server-network.md)).
- Their **firmware administrator passwords**, set in the server network guide's [Part 5](server-network.md#part-5-backups-and-bios-passwords) and kept in Bitwarden as `rl-onprem-cp01 - firmware administrator`, `rl-onprem-cp02 - firmware administrator` and `rl-onprem-cp03 - firmware administrator`. Setup asks for the password every time it opens.
- **Two USB sticks of 8 GB or more** whose contents can be erased: one for the firmware updates (Part 2) and one for the Ubuntu and Talos images (Parts 4 and 6), written directly, not as a multi-image boot stick.
- The **workstation**, connected over WireGuard, with `talosctl` installed (the [workstation setup script](../plan.md#1-run-the-setup-script) installs it), and the **Ubuntu 24.04 image** verified as in the [workstation install guide](workstation-install.md#part-1-download-and-verify-the-image).
- About a day: the firmware updates and the survey take longest.

## Part 1: Survey each node

Read-only: nothing is changed. Open each node's setup and record what it shows in the table at the end of this part; Parts 2 to 6 depend on it. The model shown in setup is the one that counts: a used computer's case label can name a different model than the board inside it.

1. Start the node, press its **setup key**, and enter its firmware administrator password from Bitwarden.
2. **Firmware version:**
    - Dell: **General → System Information** shows **BIOS Version**, with the model name in the title at the top of the setup screen.
    - Lenovo: **Main** (the first page) shows **BIOS Revision Level** (for example `M1AKT59A`, the form Lenovo's README uses), with **BIOS Date** and **Boot Block Revision Level**.
3. **TPM:** Talos's disk encryption needs **TPM 2.0**, and Dell shipped some computers built between 2015 and 2018 with TPM firmware 1.2.
    - Dell: **Security → TPM 2.0 Security** is the label the 1.32.0 screens showed for TPM 2.0 firmware; it is not in Dell's "OptiPlex 3050 Micro Owner's Manual", Rev. A00, which gives only **TPM 1.2 Security** (with options such as **TPM On**, **Clear** and the **PPI Bypass** settings). If the screen shows **TPM 1.2 Security** or another TPM label, record it, and check whether Dell's **TPM 2.0 firmware update utility** is offered on the model's support page ([Dell KB 000132583](https://www.dell.com/support/kbdoc/en-us/000132583)).
    - Lenovo: **Security → TCG Feature Setup → Discrete TPM FW Switch** shows **Discrete TPM 2.0**.
4. **The network card's MAC address:** Dell: **General → System Information → Device Information → LOM MAC Address**. Lenovo: **Main → Ethernet MAC address**. It identifies the node in the router's address reservations.
5. **Lenovo only, the settings Parts 3 and 5 change:** record the current value of each; their paths are in Part 3's table and Part 5.
6. **Whether the disk holds a system:** leave setup without saving (Dell: `Esc`, and do not save; Lenovo: **Exit → Discard Changes and Exit**), and let the node start with no USB stick. A node that starts an operating system (an old Talos install shows its dashboard) needs Part 4.
7. **The latest firmware version for the model,** looked up away from the node. A coding agent working with the operator does this lookup itself rather than handing it over ([`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md)):
    - Dell: Dell's public driver catalog, [`CatalogPC.cab`](https://downloads.dell.com/catalog/CatalogPC.cab), lists every model's newest **System BIOS** with its release date, and needs no service tag; in a browser, [Dell support](https://www.dell.com/support) → the model's page → **Drivers & Downloads**, with **BIOS** as the category, shows the same;
    - Lenovo: the **Flash BIOS update - CD-ROM ISO image version** package for the M710q on [Lenovo support](https://support.lenovo.com), which covers the ThinkCentre M910t, M910s, M910q, M910x and M710q and the ThinkStation P320 Tiny; its [README](https://download.lenovo.com/pccbbs/thinkcentre_bios/m1aj95ausa.txt) lists the versions and what each changes.

| Node | Model in setup | Firmware version (latest) | TPM | MAC address | Starts a system |
|---|---|---|---|---|---|
| `rl-onprem-cp01` | ThinkCentre M710q | M1AKT59A (M1AKT5AA, which only fixes the P320 Tiny) | 2.0 | `6c:4b:90:4b:fd:48` | Yes, Talos |
| `rl-onprem-cp02` | OptiPlex 3050 | 1.32.0 (1.32.0) | 2.0 | `b8:85:84:9a:67:79` | Yes, Talos |
| `rl-onprem-cp03` | OptiPlex 5060 | 1.32.0 (1.32.0) | 2.0 | `00:4e:01:9e:49:12` | Yes, Windows |

**Stop here** if a node shows TPM 1.2: Talos's disk encryption "requires TPM 2.0", and Dell's tool that moves the firmware to 2.0 needs "a bootable DOS USB drive" ([Dell KB 000126503](https://www.dell.com/support/kbdoc/en-us/000126503)), so it needs its own procedure before the node can encrypt its disk.

## Part 2: Update the firmware

Only for a node whose version is older than the latest. A firmware update can reset the setup options, so it comes before Part 3.

**Dell (`rl-onprem-cp02`, `rl-onprem-cp03`):**

1. Download the model's latest BIOS file (an `.exe`) from Dell support as in Part 1, step 7.
2. Format the first USB stick as FAT32: in **Disks** on the workstation (as in the [workstation install guide](workstation-install.md#part-2-write-the-image-to-the-usb-stick), steps 1 to 3), select the stick, then **Drive Options** (⋮) → **Format Disk…**, with **Partitioning** set to **Compatible with all systems and devices (MBR / DOS)** and **Erase** left at its default, the quick option that does not overwrite the data, then **Format…**; a confirmation window follows, warning that the data on the stick is lost, and its **Format** button confirms (the GNOME help page says only "continue to the confirmation window, check the details, and confirm the format"). Then choose **+** (**Create partition in unallocated space**), keep the full size and select **Next**, then give it the **Volume Name** `RLBIOS` and the type **For use with all systems and devices (FAT)**, and select **Create** (the last button of the dialog: Not documented in the GNOME help, which covers only formatting; it is the button at the top right of the dialog, where **Next** was). Expected: under **Volumes**, one partition, `RLBIOS`, filling the stick. Dell's update needs FAT32, which Disks does not show as a choice, so check it in a terminal:

    ```bash
    lsblk -o NAME,FSTYPE,FSVER,LABEL | grep RLBIOS
    ```

    Expected: `vfat FAT32 RLBIOS`. If it shows `FAT16`, make it FAT32 with the partition's name from that line (here `sdb1`): `sudo umount /dev/sdb1 && sudo mkfs.fat -F 32 -n RLBIOS /dev/sdb1`. Copy the `.exe` onto the stick and eject it.
3. Plug the stick into the node, start it, press **F12** at the Dell logo, and choose **BIOS Flash Update** under **Other Options**. Select the `.exe` listed on the stick and press `Enter` to start the update. Do not turn the node off or unplug the stick until it restarts by itself.
4. Open setup again and check **BIOS Version**.

**Lenovo (`rl-onprem-cp01`):** Lenovo documents the update from a DOS boot stick, a CD made from the package's ISO image, or a Windows utility (a separate package), and none from Linux. If the survey shows an older version, the method is chosen from the package's README before this step is carried out, and recorded here.

## Part 3: Firmware settings

Open setup on each node and set the options below, then save and exit. Lenovo: **F10**, then **Yes**. Dell: press `Esc`, and when the message prompts to save the changes, press `Y` (Dell's "OptiPlex 3050 Micro Owner's Manual", Rev. A00: "Press Esc and a message prompts you to save the changes. Press Y to save the changes."). The screen also offers an **Exit** button, at the bottom right of the setup screen, as in the server network guide's [Part 5](server-network.md#part-5-backups-and-bios-passwords) table; if it is used instead and the screen asks whether to save, choose to save. Expected, for both: the node restarts, and setup opened again (with the administrator password) shows each option as set; an option that reverted was not saved, so set it again and save.

| Setting | Dell OptiPlex 3050 and 5060 | Lenovo ThinkCentre M710q |
|---|---|---|
| Start again after a power cut | **Power Management → AC Recovery: Power On** | **Power → After Power Loss: Power On** |
| Virtualization | **Virtualization Support → Virtualization**: **Enable Intel Virtualization Technology** on, and **VT for Direct I/O** on (a label seen on the BIOS 1.32.0 screen; the Rev. A00 manual gives only **Enable Intel Virtualization Technology**) | **Advanced → CPU Setup**: **Intel (R) Virtualization Technology: Enabled**, and **VT-d: Enabled** |
| TPM 2.0 | **Security → TPM 2.0 Security**: **TPM On**, **Attestation Enable** and **Key Storage Enable** on (labels from the BIOS 1.32.0 screens; the Rev. A00 manual gives only **TPM 1.2 Security**, and a node that shows it stops at Part 1's TPM 1.2 warning) | **Security → TCG Feature Setup → Discrete TPM FW Switch: Discrete TPM 2.0** |
| UEFI only | **UEFI** selected as the boot list option: the Rev. A00 manual lists **Legacy** and **UEFI (selected by default)** under **General → Advanced Boot Options**, so check where **UEFI** appears on the screen and select it there; **General → Advanced Boot Options**: **Enable Legacy Option ROMs** off, and on the 5060 **Enable Attempt Legacy Boot** off (a label from the 5060's screen: Not documented in a readable Dell source) | **Startup → Boot Mode: UEFI Only**, and **Startup → CSM: Disabled** |
| Password for the one-time boot menu | Asked for by default once the **Admin Password** is set (seen on the screen only: Not documented in the Rev. A00 manual) | **Security → Require Admin. Pass. for F12 Boot: Yes** (set with the password in step 0.3) |
| Start from USB | **System Configuration → USB Configuration**: **Enable Boot Support**, **Enable Front USB Ports** and **Enable Rear USB Ports** on (the default) | **Startup → Primary Boot Sequence** lists **USB KEY**, **USB HDD**, **USB FDD** and **USB CDROM**; the one-time boot menu chooses the stick |

## Part 4: Erase an old system

Only for a node that started an operating system in Part 1, step 6: a Talos ISO started on a computer with Talos already on its disk starts the installed system instead of waiting for a new configuration, and an old system's partitions would otherwise remain. The disk is erased from Ubuntu's live system, which needs no credentials for the old system.

1. Write the Ubuntu 24.04 image to the second USB stick, as in the [workstation install guide](workstation-install.md#part-2-write-the-image-to-the-usb-stick).
2. Plug it into the node, press the **one-time boot menu** key while it starts, and choose the USB stick under the **UEFI** options. The stick's entry carries the stick's own name (on all three it showed as **UEFI: 0000…**); an entry with a disk model in it (such as Micron's **MTF…**) is the internal disk, and **Windows Boot Manager** is an old Windows entry kept in the firmware. If it is unclear, leave the menu, turn the node off, unplug the stick and open the menu again: the entry that is gone is the stick.
3. The firmware asks for the administrator password before starting the stick (the Dells' prompt reads **Admin Password**): enter the node's `firmware administrator` password from Bitwarden. The Dells ask because an administrator password is set; the ThinkCentre asks because of **Require Admin. Pass. for F12 Boot**, set with its password ([server network setup guide](server-network.md#part-5-backups-and-bios-passwords)).
4. At Ubuntu's boot menu, choose **Try or Install Ubuntu**, then **Try Ubuntu** in the installer window, and close the installer.
5. Open a terminal (**Ctrl+Alt+T**) and list the disks:

    ```bash
    lsblk -d -o NAME,SIZE,MODEL,TRAN
    ```

    Expected: the node's internal disk, about 256 GB, and the USB stick, whose `TRAN` is `usb`. The internal disk is the one that is not `usb`: `nvme0n1` on `rl-onprem-cp01` and `rl-onprem-cp03`, and `sda` on `rl-onprem-cp02`, where the stick is then `sdb`. On `rl-onprem-cp01` the stick is `sda`, so the name alone does not tell them apart. The `loop` devices are the live system's own images; leave them alone.
6. Erase the signatures in every partition, then the partition table, on the internal disk, with its name from step 5 (here `nvme0n1`; on `rl-onprem-cp02`, `sda`). `lsblk` lists the disk first and its partitions after it, and `tac` reverses the list, so the partitions are erased before the table that describes them, as in the man page's example `wipefs -a /dev/sdc1 /dev/sdc2 /dev/sdc`. `wipefs` with no options then lists any signature left, and `blockdev --rereadpt` makes the kernel read the empty table, since it otherwise goes on listing the old partitions:

    ```bash
    sudo wipefs --all --force $(lsblk -nrpo NAME /dev/nvme0n1 | tac)
    sudo wipefs /dev/nvme0n1
    sudo blockdev --rereadpt /dev/nvme0n1
    lsblk /dev/nvme0n1
    ```

    Expected: the first `wipefs` reports the bytes it erased, the second prints nothing, and `lsblk` shows the disk with no partitions. If a command reports a busy device, unmount the partition it names (`sudo umount <partition>`) and run the block again.
7. Turn the node off from Ubuntu's menu and remove the stick.

## Part 5: Secure Boot in setup mode

Talos enrolls its keys only while the firmware is in **setup mode**, with all Secure Boot keys deleted; once they are enrolled, the firmware starts only images signed by Sidero Labs ([ADR 1067](../adr/1067-talos-secure-boot-keys.md)).

**Dell:** in setup, under **Secure Boot**:

1. **Secure Boot Enable:** on. On the 5060, **Secure Boot Mode: Deployed Mode** (a label from the 5060's screen: Not documented in a readable Dell source).
2. **Expert Key Management** (as both Dells' screens show it; the 3050's manual writes **Expert key Management**): turn on **Enable Custom Mode**, then choose **Delete All Keys**. The confirmation that follows is Not documented in Dell's manuals: it is a dialog asking whether to delete all the keys, and its button that agrees (such as **Yes** or **OK**) confirms; the other (**No** or **Cancel**) leaves the keys. Expected: the key lists (**PK**, **KEK**, **db** and `dbx`) show no keys.
3. Leave **Enable Custom Mode** on: Dell warns that turning it off erases the changes and restores the default keys.
4. Save and exit, as in Part 3: press `Esc`, then `Y` when the message prompts to save the changes (the manual's path), or the screen's **Exit** button, at the bottom right, choosing to save if the screen asks. Expected: the node restarts; setup opened again shows **Secure Boot Enable** on, **Enable Custom Mode** on, and the key lists still empty.

Dell's manuals do not use the words "setup mode": that deleting all keys leaves the firmware in it is checked in Part 6, when Talos offers to enroll its keys.

**Lenovo:** in setup, open **Security → Secure Boot**:

1. **Secure Boot:** **Enabled**.
2. **Secure Boot Status** (shown, not set) must read **Setup Mode**: the firmware holds no keys, so Talos can enroll its own.
3. If it reads **User Mode** instead, keys are already enrolled. The page offers no option to delete them, only **Restore Factory Keys**, which installs the factory keys and does not give setup mode: do not choose it. Look for an option on the screen that deletes the keys or resets to setup mode; if there is none, stop, since Lenovo documents no other way.
4. Save and exit: **F10**, then **Yes**.

## Part 6: Start Talos and enroll its keys

1. **The network:** the router (`rl-onprem-rt01`) and the switch (`rl-onprem-sw01`) powered on and linked, each node cabled from its network port to the switch, and the WireGuard tunnel up on the workstation:

    ```bash
    nmcli connection up rl-onprem-vpn
    ping -c 3 10.10.0.1
    ```

    Expected: `Connection successfully activated` and three replies.
2. **Reserve the nodes' addresses before they start,** with the MAC addresses from Part 1's table, so that each node gets its address the first time: import them into the router as in the server network guide's [Part 2, step 4](server-network.md#part-2-wan-lan-and-addresses), then check **Network → LAN → Address Reservation** lists `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03` at `10.10.0.11`, `10.10.0.12` and `10.10.0.13`, each **Enabled**.
3. **Get the Secure Boot ISO** for the project's schematic, with the extensions `siderolabs/gvisor` and `siderolabs/intel-ucode` (the [step 2.2 spec](../../specs/phase-1/2.2-talos-cluster.md#approach)). On the workstation, ask Image Factory for the schematic's ID, then download the ISO for Talos 1.14.9:

    ```bash
    mkdir -p ~/Downloads/talos-1.14.9 && cd ~/Downloads/talos-1.14.9
    printf 'customization:\n  extraKernelArgs:\n    - security=apparmor\n    - -selinux\n    - selinux=0\n  systemExtensions:\n    officialExtensions:\n      - siderolabs/gvisor\n      - siderolabs/intel-ucode\n' > schematic.yaml
    SCHEMATIC_ID="$(curl --fail --silent --show-error -X POST --data-binary @schematic.yaml https://factory.talos.dev/schematics | jq -r .id)"
    echo "${SCHEMATIC_ID}"
    curl --fail --location --output metal-amd64-secureboot.iso "https://factory.talos.dev/image/${SCHEMATIC_ID}/v1.14.9/metal-amd64-secureboot.iso"
    ```

    Expected: a 64-character hexadecimal ID (the form of every ID in Image Factory's documentation), and an ISO of a few hundred MB. OpenTofu's `talos_image_factory_schematic` in `envs/onprem` creates the same schematic and gets the same ID.
4. Write the ISO to the second USB stick with **Disks**, as in the [workstation install guide](workstation-install.md#part-2-write-the-image-to-the-usb-stick), selecting `~/Downloads/talos-1.14.9/metal-amd64-secureboot.iso` as the image (step 3 downloads it to that fixed folder, since a hand-off logs step 3's block in a child shell and its `cd` does not last).
5. Plug it into the node, start it with the **one-time boot menu**, choose **UEFI: 0000…**, and enter the administrator password, as in Part 4. Press `Esc` to bring up the boot loader's menu (Sidero Labs: "On bare-metal, hit Esc to bring up the boot menu and select the `Enroll Secure Boot keys: auto` option to enroll the keys"); if the menu has already opened by itself, go on. While the firmware is in setup mode, **Enroll Secure Boot keys: auto** is among its entries. Choose it, press `Enter` once, and then **press nothing**: the boot loader shows a warning that counts down, and any key pressed before it ends aborts the enrollment and returns to the menu, which leaves the firmware in setup mode. When the countdown ends, it confirms the enrollment and the node restarts.
6. Start it from the USB stick again, with the password, and choose the normal Talos entry; **Enroll Secure Boot keys** is no longer offered once the keys are in. Talos starts in **maintenance mode**, waiting for its configuration, and its console shows a dashboard with its address: the reserved one (`10.10.0.11`, `10.10.0.12` or `10.10.0.13`). If it shows another address, check the reservation's MAC address against the node's, then restart the node from the stick.
7. **Record the node's network interface and disk** from the workstation, over WireGuard, with the node's address:

    ```bash
    talosctl get securitystate --insecure --nodes 10.10.0.11
    talosctl get links --insecure --nodes 10.10.0.11
    talosctl get disks --insecure --nodes 10.10.0.11
    ```

    Expected: `SECUREBOOT` `true` (`false` means the keys did not enroll, and the menu still offers **Enroll Secure Boot keys**: repeat steps 5 and 6, pressing nothing during the countdown); among the links, one with `TYPE` `ether`, an empty `KIND` and `OPER STATE` `up`, the physical Ethernet interface (its name, for example `enp1s0`, goes in `LinkConfig` and `Layer2VIPConfig`); if `get links` is refused in maintenance mode, list the resources that are available with Sidero Labs' form from ["The insecure flag"](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/system-configuration/insecure), `talosctl get rd --insecure --nodes 10.10.0.11 -o json | jq -r 'select(.spec.sensitivity == null) | .spec.aliases[0]'`; and one disk of about 256 GB. Record both in the table below.
8. Leave the node running in maintenance mode, move the stick to the next node, and repeat steps 5 to 7. A running node does not need the stick; one that restarts before OpenTofu has installed Talos on its disk is started from the stick again.

| Node | Address | Network interface | Disk |
|---|---|---|---|
| `rl-onprem-cp01` | `10.10.0.11` | `enp0s31f6` | `nvme0n1`, Toshiba KXG50ZNV256G, 256 GB |
| `rl-onprem-cp02` | `10.10.0.12` | `enp1s0` | `sda`, Micron MTFDDAK256TDL, 256 GB |
| `rl-onprem-cp03` | `10.10.0.13` | `eno1` | `nvme0n1`, KIOXIA KBG40ZNS256G, 256 GB |

## Part 7: Labels

Put a printed label with the node's hostname (`rl-onprem-cp01`, `rl-onprem-cp02` or `rl-onprem-cp03`) on the front of each case, so the right machine is turned off or replaced during repairs and drills ([ADR 1041](../adr/1041-naming-convention.md)).

## Seeing a running node's console

A node shows Talos's console only on a monitor that was connected when it started: the firmware turns on a display output only for a monitor it finds at power-on, and Talos has no driver to turn one on later (its image has no Intel graphics extension), so a monitor plugged into a running node stays at "no signal". To see the console of a running node:

1. Plug the monitor and the USB keyboard into the node, then press `Alt+F1`, wait a few seconds, and press `Alt+F2`. If the screen shows the kernel log, then Talos's dashboard, stop here.
2. If the monitor still shows no signal, check from the workstation that the cluster can lose the node for a few minutes; this changes nothing:

    ```bash
    nmcli -t -f NAME connection show --active | grep -x rl-onprem-vpn || nmcli connection up rl-onprem-vpn
    talosctl config contexts
    kubectl get nodes
    talosctl -n 10.10.0.11,10.10.0.12,10.10.0.13 -e 10.10.0.12 etcd status
    ```

    Expected: `rl-onprem-vpn`; the `*` on the `rl-onprem` context; all three nodes `Ready`; three etcd rows with the same `LEADER` and an empty `ERRORS` column (a node that cannot be reached has no row, and the command ends with `error from node <address>`). If a node is not `Ready` or a row shows an error, do not restart the node.

3. Restart the node with the monitor connected (here `rl-onprem-cp01`; `10.10.0.12` for `rl-onprem-cp02`, `10.10.0.13` for `rl-onprem-cp03`):

    ```bash
    talosctl -n 10.10.0.11 -e 10.10.0.11 reboot
    kubectl get node rl-onprem-cp01
    ```

    Expected: the firmware's logo, then Talos's dashboard on the monitor; the node `Ready` again (if it shows `NotReady`, run the last line again after a minute).

On the console, `Alt+F1` shows the kernel log and `Alt+F2` the dashboard, whose screens are on `F1` (Summary) and `F2` (Monitor). Leave the later screens alone: **Network Config** has a **Save** button that changes the node (a **Config URL** screen, with **Save** and **Delete**, appears only when a node starts with a `talos.config=` address that asks for a code, which these nodes do not). Restarting `rl-onprem-cp01` this way on 2026-12-17 showed the cause in its kernel log: with no monitor at power-on the console stays a "dummy device", and with one it switches to the firmware's frame buffer (`simpledrm`).

## Checks

- [ ] Every node's firmware is at the latest version recorded in Part 1, and setup asks for the administrator password.
- [ ] Every node shows TPM 2.0, virtualization on, UEFI-only boot and **Power On** after a power cut: unplug one node's power, plug it back in, and it starts by itself.
- [ ] `talosctl get securitystate --insecure` shows `SECUREBOOT` `true` on all three nodes.
- [ ] The router's address reservations give `10.10.0.11`, `10.10.0.12` and `10.10.0.13` to the right nodes, and the tables in Parts 1 and 6 are filled in.
- [ ] Each case carries its hostname label.

## References

- Dell: ["OptiPlex 3050 Micro Owner's Manual"](https://www.dell.com/support/manuals/en-us/optiplex-3050-micro/optiplex_3050-mff_om/system-setup-options?guid=guid-f361d412-af33-44be-a275-37e871f705fc&lang=en-us) , Rev. A00 (2017-02) (System Setup options; Updating the BIOS from the F12 One-Time boot menu; "Press Esc and a message prompts you to save the changes"), checked 2026-12-11; the online copy could not be fetched on 2027-01-02, when the labels were checked against Rev. A00
- Dell: ["OptiPlex 5060 Setup and Specifications"](https://www.dell.com/support/manuals/en-us/optiplex-5060-desktop/optiplex_5060_mt_setup_and_specs/) (System Setup options; the Tower model's guide, as the Micro's could not be read), checked 2026-12-10
- Dell: ["How to Update the Dell BIOS in a UEFI Environment Using the F12 One-Time Boot Menu"](https://www.dell.com/support/kbdoc/en-us/000123870), checked 2026-12-10
- Dell: ["Dell Systems That Can Be Upgraded from TPM Version 1.2 to 2.0"](https://www.dell.com/support/kbdoc/en-us/000132583), checked 2026-12-10
- Lenovo: ["ThinkCentre Important Product Information Guide"](https://download.lenovo.com/pccbbs/thinkcentre_pdf/ipig_thinkcentre_201702_en.pdf) (the Setup Utility program), checked 2026-12-10
- Lenovo: ["M710q User Guide and Hardware Maintenance Manual"](https://download.lenovo.com/pccbbs/thinkcentre_pdf/m710q_ug_hmm_en.pdf), checked 2026-12-10
- Sidero Labs: ["Secure Boot"](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/bare-metal-platforms/secureboot) ("hit Esc to bring up the boot menu"), checked 2026-12-29
- Sidero Labs: ["ISO"](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/bare-metal-platforms/iso), checked 2026-12-10
- Sidero Labs: ["Interactive Dashboard"](https://docs.siderolabs.com/talos/v1.14/deploy-and-manage-workloads/interactive-dashboard) and ["Kernel"](https://docs.siderolabs.com/talos/v1.14/reference/kernel) (the kernel log on `/dev/tty1`, the dashboard on `/dev/tty2`, switched with `Alt+F1` and `Alt+F2`; the dashboard's screens on `F1` to `Fn`), checked 2026-12-17
- Sidero Labs: ["Resetting a machine"](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/lifecycle-management/resetting-a-machine), checked 2026-12-10
- Sidero Labs: ["Image Factory"](https://docs.siderolabs.com/talos/v1.14/learn-more/image-factory) and the [Image Factory API](https://github.com/siderolabs/image-factory/blob/main/docs/api.md), checked 2026-12-10
- Sidero Labs: ["The insecure flag"](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/system-configuration/insecure) and ["Physical interfaces"](https://docs.siderolabs.com/talos/v1.14/networking/configuration/physical), checked 2026-12-10
- Dell: ["TPM Firmware Update Utility"](https://www.dell.com/support/kbdoc/en-us/000126503), checked 2026-12-10
- Lenovo: ["Flash BIOS update - CD-ROM ISO image version" README](https://download.lenovo.com/pccbbs/thinkcentre_bios/m1aj95ausa.txt), checked 2026-12-11
- Dell: [driver catalog `CatalogPC.cab`](https://downloads.dell.com/catalog/CatalogPC.cab) (catalog version 26.06.12: OptiPlex 3050 System BIOS 1.32.0, October 8, 2024; OptiPlex 5060 System BIOS 1.32.0, November 11, 2024), checked 2026-12-11
- Canonical: ["Install Ubuntu Desktop"](https://ubuntu.com/tutorials/install-ubuntu-desktop), checked 2026-12-10
- GNOME: ["Wipe everything off a removable disk"](https://help.gnome.org/users/gnome-help/stable/disk-format.html.en) (the confirmation window; creating a partition is not covered), checked 2026-12-29
- util-linux: [`wipefs`](https://manpages.ubuntu.com/manpages/noble/en/man8/wipefs.8.html) and [`lsblk`](https://manpages.ubuntu.com/manpages/noble/en/man8/lsblk.8.html) manual pages, checked 2026-12-10
- systemd: [`loader.conf`](https://www.freedesktop.org/software/systemd/man/latest/loader.conf.html) (`secure-boot-enroll-action`), checked 2026-12-10
