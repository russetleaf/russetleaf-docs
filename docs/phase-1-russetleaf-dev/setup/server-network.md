# Setup guide: the server network and WireGuard

The step-by-step procedure for the server network: the **TP-Link ER605 (v2)** router (`rl-onprem-rt01`) that separates the cluster from the main network, and the **WireGuard** tunnel the workstation uses to reach it (Phase 1 [step 0.3](../plan.md#step-03-network-segmentation)). The reasoning is in [ADR 1040](../adr/1040-server-network-and-wireguard.md), and the addresses and hardware in the Phase 1 design's [On-premises hardware](../design.md#on-premises-hardware).

```text
Workstation (Wi-Fi, 192.168.1.x) ──WireGuard──┐
                                              ▼
ISP router ── powerline ── ER605 WAN (192.168.1.y) │ ER605 LAN (10.10.0.1) ── switch ── the three nodes
```

> [!NOTE]
> The click paths in this guide are those the router's web interface showed when the procedure was last carried out. Firmware updates change the interface without notice, and TP-Link's documentation can lag behind the interface. Before following a path, check TP-Link's current documentation for the ER605 (v2); where the screen still differs, follow what it shows and fix this guide to match. TP-Link's ER605 V2 user guide dates from 2022 and does not match firmware 2.4.x: where TP-Link's newer articles cover a page, the steps follow them, and the rest are confirmed against the screen when first carried out.

## Before starting

- A **wired link to the ISP router** that carries the ER605's own MAC address (Part 2, step 2): here **two TP-Link TL-PA4010 powerline adapters** (AV600), or an Ethernet cable.
- The **ER605 (v2)**, the **TL-SG105** switch (`rl-onprem-sw01`), and network cables. WireGuard needs hardware version **V2**: the label underneath gives the region code and hardware version together (for example `UN/2.36`, which is ER605(UN) v2.36), where **2.x** means V2, and Part 1 confirms it on the router's **System Status** page.
- The **latest V2 firmware** from the ER605's download page ([References](#references)), with its release note, downloaded **on the second computer** (below): the firmware is uploaded from that computer's browser, because the workstation reaches the router only over WireGuard, which Part 4 sets up. One V2 firmware serves every 2.x hardware version: check that the release note's **Applied Model** list includes the one on the label. The release note also gives a **minimum version for the update** (**Minimum FW Version for Update**): a router on an older version installs that version first. For 2.4.10 Build 20260916 the minimum is 2.3.2 Build 20251029. The download is a `.zip` archive; Part 1 extracts the firmware file from it.
- The **workstation**, with `wireguard-tools` installed (the [workstation setup script](../plan.md#1-run-the-setup-script) installs it), and **Bitwarden** (the project's password manager) open.
- A **second computer with an Ethernet port** and a web browser, on any operating system (Linux, macOS or Windows), for the first login and firmware update (Part 1), the test of the firewall rule (Part 3, step 3) and the checks at the end. The firewall test captures packets with `tcpdump`, so for that step the computer runs Linux or macOS. It needs none of the project's credentials or keys. The workstation stays on the main network's Wi-Fi throughout.
- The **MAC addresses** of the three nodes' network ports, for the address reservations. They need not be known in advance: once the nodes are on the switch, the ER605 lists each one that asks it for an address (Part 2, step 4). A node with no operating system asks only while it tries to start from the network; otherwise its BIOS setup shows the MAC address.
- Access to the **ISP router's** settings, to reserve the ER605's WAN address: its web page or its provider's app (for the Spectrum SAX1V1K used here, the **My Spectrum** app).

## Part 1: Wiring, first login and firmware

The ER605's web interface is used in **standalone mode** throughout: no Omada controller.

1. **The powerline link** (from TP-Link's user guide for the TL-PA4010; skip with a cable):
    1. **Pair the adapters** in one room, each plugged directly into a wall outlet (not a power strip, extension cord or surge protector): press **Pair** on one for 1 second (its **Power** LED, the power symbol, blinks), and within two minutes on the other. Pairing is complete when the **Powerline** LED (the house icon) is on. Pairing encrypts the link, so other powerline adapters on the wiring cannot join it. Holding **Pair** for more than 6 seconds resets an adapter.
    2. **Place them:** one in a wall outlet near the ISP router, cabled to a **LAN** port on it; the other in a wall outlet in the server room. The **Powerline** LED on: a good signal; blinking: a weak signal, so try another outlet; off: no link.
2. **Wire it:** the ER605's **WAN** port to the server-room powerline adapter, one of its **LAN** ports to the switch, and the three nodes to the switch. The port labels show which ports are WAN and which are LAN.
3. **First login:** connect the second computer by cable to a spare LAN port of the ER605, with its wired connection set to get an address automatically, and open `http://192.168.0.1`. The page, "For device security, please set an administrator account.", asks for **Username**, **Password** and **Confirm the Password** (TP-Link's user guide, Figure 2-2). Create them: the username from Bitwarden's generator (**Username** type, **Random word**, **Include number** on), and an [account password](account-sign-in.md#generated-passwords-and-passphrases) (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`), both generated in Bitwarden and saved in a new item named `rl-onprem-rt01 - admin login` (each item is named after the device's hostname, [ADR 1041](../adr/1041-naming-convention.md)). **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)) on the second computer: with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for `rl-onprem-rt01 - admin login`; exactly one item is found, with its **Username** and **Password** filled, without revealing or copying the password. Paste the username into **Username** and the password into both **Password** and **Confirm the Password**, copied from the item, and select **Confirm**. The login page follows, with **Username** and **Password**: paste them again from the item and select **Log In**. Expected: the main page opens on **Status → System Status**, with the menu on the left; the login **works**.
4. **Check the firmware:** **Status → System Status → System Status** shows the hardware and firmware versions. If the firmware is older than the release note's minimum, install that version first, as in steps 5 and 6.
5. **Extract the firmware file:** the router accepts only the firmware file itself, not the `.zip` archive it was downloaded in. Extract the archive with the operating system's archive tool, and use the firmware file from the extracted folder.
6. **Update the firmware:** **System Tools → Management → Firmware Upgrade**. Check **Firmware Version** and **Hardware Version** on the page; then, beside **New Firmware File**, select **Browse**, choose the extracted firmware file, and select **Upgrade** (TP-Link's user guide, Figure 4-4). A confirmation dialog after **Upgrade** is Not documented: if one appears, it asks whether to go on with the upgrade; select its button that continues (such as **OK** or **Yes**), never one that cancels, and note its labels to correct this step. Do not power off the router while it upgrades. The router restarts; log in again (**Log In**) and check the new version on the **System Status** page. Expected: **Firmware Version** shows the release note's version.

## Part 2: WAN, LAN and addresses

1. **WAN:** **Network → WAN → WAN**. In the **Connection Configuration** section, the **Connection Type** stays **Dynamic IP** (from the ISP router); enter the **Host Name** `rl-onprem-rt01` ([ADR 1041](../adr/1041-naming-convention.md)), which the ISP router then shows for this device, and **Save**. The WAN address the router gets is shown on **Status → System Status → System Status**: it is the WireGuard endpoint. Leave **Network → WAN → WAN Mode** as it is: changing the number of WAN ports can lose the configuration.
2. **Keep that address fixed:** in the ISP router's settings, reserve the address the ISP router gave the ER605 (it appears under its host name, `rl-onprem-rt01`). For the Spectrum SAX1V1K, which is managed only through the **My Spectrum** app (its own web page shows only a link to the app): the **Services** tab, **Network Equipment**, the router, **Advanced Settings**, **Port Forwarding & IP Reservations**; under **Create IP Reservation**, the ER605's entry, with **Reserve IP Address** on. Add no port forward, and check that **UPnP** in the same **Advanced Settings** is off and no DMZ is set (checked 2026-12-17: UPnP off, no forwards, no DMZ). Restart the ER605 afterwards (unplug it for ten seconds) and check on the **System Status** page that its WAN address has not changed. If the ISP router cannot reserve addresses, give the ER605 a **static WAN address** instead (**Connection Type** **Static IP**), outside the ISP router's DHCP range, with the ISP router, `192.168.1.1`, as gateway.

    **The link to the ISP router must carry the ER605's own MAC address:** an Ethernet cable, or a bridge that acts like one (a pair of powerline or MoCA adapters). A **Wi-Fi range extender** between them does not: TP-Link's range extenders, for example, replace the MAC address of each wired device behind them with a virtual one, or with the extender's own ([References](#references)), so the ISP router cannot tell the ER605 apart and neither a reservation nor a safely chosen static address is possible. With an ISP router managed only through an app, whose DHCP range is not shown, a reservation is the only safe choice.
3. **The LAN and its DHCP server:** **Network → LAN → LAN** lists the LAN networks; the router starts with one, at `192.168.0.1`. Edit that entry with the pencil icon in its **Operation** column (do not **Add** a second network), set the fields below, and **Save**:

    | Field | Value |
    |---|---|
    | **IP Address** | **`10.10.0.1`**, subnet mask `255.255.255.0` |
    | **"Vlan"** (as the page spells it) | Unchanged |
    | DHCP | **DHCP** (selected by default: the router is the network's DHCP server) |
    | **IP Address Range** | **`10.10.0.100`** to **`10.10.0.199`** |
    | **Lease Time** | Unchanged |
    | **Default Gateway** | `10.10.0.1` |
    | **Primary DNS** / **Secondary DNS** | **`1.1.1.1`** / **`9.9.9.9`** |
    | **Advanced Settings** | Unchanged |

    The router moves to the new address, so the browser loses the page: unplug the second computer's cable from the ER605 and plug it back in, so it gets an address in the new range, then log in at `http://10.10.0.1`. The DNS servers are public ones, not the ISP router: the firewall rule in Part 3 blocks the main network, which would break DNS for anything using `192.168.1.1`.
4. **Address reservations:** once the nodes are on the switch and have asked for an address (a node with no operating system asks only when it starts something from the network or from a USB stick; at the latest, when it first starts the Talos installer in step 2.2), the router's **DHCP Client List** shows each one with its MAC address; select **Reserve** on a node's entry to reserve the address it has, or go to **Network → LAN → Address Reservation**, select **Add**, and enter the node's MAC address, the IP address below and the hostname as its description ([ADR 1041](../adr/1041-naming-convention.md)), then **OK**. Edit an entry reserved from the client list to give it the address below.

    | Description | IP Address |
    |---|---|
    | `rl-onprem-cp01` | `10.10.0.11` |
    | `rl-onprem-cp02` | `10.10.0.12` |
    | `rl-onprem-cp03` | `10.10.0.13` |

    **Or import them all at once,** before the nodes start, with the MAC addresses from the [Talos nodes setup guide](talos-nodes.md)'s survey: on **Network → LAN → Address Reservation**, **Export** downloads an empty template (its header row only, not the current list), and **Import** reads a file in that template's format. Write the file on the workstation:

    ```bash
    printf '%s\n' \
      'Network Name,MAC,IP,Option60,Option66,Option138,Option150,Option159,Option160,Option176,Option242,Status,Export to IP-MAC Binding,Description' \
      'LAN,6C-4B-90-4B-FD-48,10.10.0.11,,,,,,,,,Enable,Disable,rl-onprem-cp01' \
      'LAN,B8-85-84-9A-67-79,10.10.0.12,,,,,,,,,Enable,Disable,rl-onprem-cp02' \
      'LAN,00-4E-01-9E-49-12,10.10.0.13,,,,,,,,,Enable,Disable,rl-onprem-cp03' \
      > ~/Downloads/rl-onprem-address-reservations.csv
    ```

    `LAN` is the name **Network → LAN → LAN** shows for the network; the empty columns are DHCP options, not used. Then **Import** on the same page and select the file. Expected: the three entries, each **Enabled**; the red **X** in each row's **Status** column is the button that disables the entry, not an error. With firmware 2.4.10, the import was accepted with exactly these values.

    Leave **`10.10.0.10` unused**: it is the cluster's virtual IP. The reserved addresses are outside the DHCP range, which TP-Link allows as long as they are in the network's subnet. A node picks up its reserved address when it next renews its lease: unplug and reconnect its cable. Talos also sets these addresses statically in step 2.2.

5. **Label the case** with the router's name, `rl-onprem-rt01`.
6. **Set the time source** to Cloudflare's time servers, the same source the nodes use ([security policy](../../security/policy.md#time)), so the router's logs carry the same time as the cluster's: **System Tools → Time Settings → Time Settings**. In the **Time Settings** section, set **Time Config** to **Get automatically from the Internet**, **Time Zone** to **(UTC) Dublin, London** (the entry with no offset, as firmware 2.4.10 shows it), since machine time is UTC ([ADR 1062](../adr/1062-time-zones.md)), **Primary NTP Server** to `162.159.200.1` and **Secondary NTP Server** to `162.159.200.123` (the router takes addresses, not names; both are Cloudflare's, as `time.cloudflare.com` is), and select **Save**. In the **Daylight Saving Time** section, leave **DST Status** unchecked, since UTC has none. With **DST Status** unchecked, the router does not move to British Summer Time, so the time stays UTC all year. **Current Time** then shows UTC, within a few seconds of `date -u` on the workstation.

## Part 3: The firewall and remote access

1. **The two networks as IP groups:** a rule in the **LAN->WAN** direction names its source and destination by IP groups, not by LAN networks (the **Network** type is offered only for **LAN->LAN** rules). **Preferences → IP Group → IP Address**, then **Add** (TP-Link's example: "navigate to Preferences > IP Group > IP Address and click Add"), twice, each with **OK**: `rl_onprem_main_net` (underscores, because the ER605 refuses hyphens; [naming standard](../../standards/naming.md#systems-that-refuse-hyphens)), the network `192.168.1.0` with mask `24` (the form takes the prefix length); and `rl_onprem_server_net`, `10.10.0.0` with mask `24`. Then, on the **IP Group** tab of the same page, **Add**, twice, each with **OK**: `rl_onprem_main`, with the address `rl_onprem_main_net`; and `rl_onprem_servers`, with `rl_onprem_server_net`.

    **Not documented:** TP-Link's example shows these two dialogs only as screenshots, so their field labels and final button are not in its text; the labels above are as firmware 2.4.10 shows them. Recognize them on the screen: on the **IP Address** tab, a text field for the entry's name, then the address and its mask (prefix length); on the **IP Group** tab, a text field for the group's name and a list of the saved IP address entries to tick; in both, the button that saves the dialog is at its bottom (**OK** on firmware 2.4.10). Where the screen differs, follow it and fix this step.

    **Names on the router** take only letters, digits and underscores, for IP groups, access-control rules and the WireGuard interface alike: the router refuses hyphens. They follow the [naming standard](../../standards/naming.md#the-router), the rule for [systems that refuse hyphens](../../standards/naming.md#systems-that-refuse-hyphens). With firmware 2.4.10, the **Name** of an IP address entry, an IP group or an access-control rule cannot be changed once saved (the field is greyed out under **Edit**), so a name is checked before **OK**; changing one later means adding the new object, moving whatever uses the old one to it, and then deleting the old one. The names of a WireGuard tunnel and of its peers can be edited.
2. **Block the server network from the main network:** **Firewall → Access Control**, then **Add** (TP-Link's example: "navigate to Firewall > Access Control, and click Add"). **Screen check:** firmware 2.4.10 opens the page on a second tab also named **Access Control**, which the example does not name; if the screen shows tabs, select the **Access Control** tab before **Add**.

    | Field | Value | In TP-Link's example |
    |---|---|---|
    | Name | `rl_onprem_servers_to_main_deny` | **Not documented:** the text field at the top of the form, as firmware 2.4.10 shows it |
    | **Policy** | **BLOCK** | Documented as "block or allow"; the label **BLOCK** is **not documented**: of the two choices, select the one that blocks (**BLOCK** on firmware 2.4.10) |
    | **IP Type** | IPv4 | Documented ("IPv4 or IPv6") |
    | **Protocols** | **ALL** (the default) | **Not documented** in standalone mode: the drop-down list of protocols, whose default covers every protocol (**ALL** on firmware 2.4.10) |
    | **Direction** | **LAN->WAN** (the main network is on the ER605's WAN side) | Documented (**LAN->WAN**) |
    | Source **Type** | **IP/IPv6 Group** | Documented ("IP/IPv6 Group" or "Network") |
    | Source (**Select IP/IPv6 Group**) | `rl_onprem_servers` | Documented ("Select IP/IPv6 Group") |
    | Destination **Type** | **IP/IPv6 Group** | Documented |
    | Destination (**Select IP/IPv6 Group**) | `rl_onprem_main` | Documented |
    | **Effective Time** | Any | Documented as a field ("Select the effective time for the rule"); the value **Any** is **not documented**: the drop-down list of time ranges from **Preferences → Time Range**, where the entry that applies at all times is **Any** on firmware 2.4.10 |
    | **States** | **New**, **Established**, **Related** and **Invalid**, all selected (the default) | Documented |

    Where the screen differs from this table, follow the screen and fix the table. Then **OK** (the form's saving button, **not documented**: at the bottom of the form on firmware 2.4.10). The router allows whatever no rule blocks ("Since Omada Gateway ACLs include an implicit permit rule, only traffic matching the configured deny rules will be blocked", TP-Link's access control examples, [References](#references)), so the server network can still reach the internet. The other direction needs a rule of its own (step 3).
3. **Block the main network from the server network, and test it:** (pending the operator: the rule is decision 1 of the [step 0.3 spec](../../specs/phase-1/0.3-network-segmentation.md#decisions), and this step is carried out once that decision is answered) the ER605's NAT is not a firewall. NIST SP 800-41 says so plainly: "network address translation (NAT) is sometimes thought of as a firewall technology, but it is actually a routing technology", and "Traffic with a private destination address for incoming traffic or source address for outgoing traffic (an “internal” address) should be blocked at the network perimeter" ([References](#references)). A device on the main network with a route to `10.10.0.0/24` through the ER605's WAN address sends its packets to the servers' own addresses, and nothing in the NAT is certain to drop them. So an explicit rule blocks them, and a test sends such packets before and after the rule, watching for them on the server network. The test cannot rely on a reply: step 2's rule already blocks every reply from the server network to the main network, so a ping fails with or without the new rule. It watches for the pings arriving instead, with `tcpdump` on the second computer, which therefore runs **Linux or macOS** for this step (both include `tcpdump`; on Ubuntu, `sudo apt install tcpdump` adds it if it is missing, and its `sudo` asks for the password of the second computer's own user account, from memory).
    1. **Read the two addresses the test uses (read-only):** on the router, **Status → System Status → System Status** shows the **WAN** address (`192.168.1.y`, the one Part 2, step 2 reserved). On the second computer, still plugged into the ER605's LAN, find its own address and the name of its Ethernet interface: on Linux, `ip -4 address show` (the interface with `inet 10.10.0.1xx/24`, such as `enp3s0`); on macOS, `ifconfig` (the interface with `inet 10.10.0.1xx`, such as `en5`). Expected: a WAN address in `192.168.1.0/24`, and a second-computer address in `10.10.0.100`–`10.10.0.199`. If the router's **Firewall → Access Control** list (the **Access Control** tab, as in step 2) already has `rl_onprem_main_to_servers_deny` (a router being checked rather than built), skip sub-steps 2 to 5 and go to sub-step 6.
    2. **Start the capture on the second computer,** in a terminal of its own, left running, with the interface name from sub-step 1 in place of `<interface>`:

        ```bash
        sudo tcpdump -n -i <interface> 'icmp and src net 192.168.1.0/24'
        ```

        `sudo` asks for the password of the second computer's own user account (the second computer holds none of the project's credentials, so this password is its owner's, from memory; on macOS, the account must be an administrator). Expected: `listening on <interface>`, and nothing more yet: the filter shows only ICMP packets whose source is on the main network.
    3. **Send pings from the workstation** (on the main network's Wi-Fi), routed through the ER605's WAN address. If Part 4 has been done, take the WireGuard tunnel down first, since its route to `10.10.0.0/24` would carry the pings instead: `nmcli connection down rl-onprem-vpn` (Expected: `Connection 'rl-onprem-vpn' successfully deactivated`, or `Error: 'rl-onprem-vpn' is not an active connection.` when it was already down). Refresh `sudo` first, on its own, since it prompts:

        ```bash
        sudo -v
        ```

        It asks for a YubiKey touch (the key blinks; no PIN: the `sudo` registration does not ask for one), then the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`. Expected: the prompt returns with no message. Then, with the WAN address and the second computer's address from sub-step 1 in place of the placeholders:

        ```bash
        wan_address='<the ER605 WAN address>'
        target='<the second computer address>'
        sudo ip route add 10.10.0.0/24 via "${wan_address}"
        ip route get "${target}"
        ping -c 3 "${target}"
        sudo ip route del 10.10.0.0/24 via "${wan_address}"
        ip route get "${target}"
        ```

        Expected: the first `ip route get` prints `<target> via <wan_address> dev <the Wi-Fi interface>`, which shows the pings go to the ER605; `ping` ends with `3 packets transmitted, 0 received, 100% packet loss`, or with `+3 errors` before the loss, which is also a pass (the replies are blocked by step 2's rule, whatever happens to the requests); the second `ip route get` prints `via 192.168.1.1`, the ISP router, which shows the temporary route is gone. If the second `ip route get` still shows `via <wan_address>`, run `sudo ip route del 10.10.0.0/24` and check again with `ip route get "${target}"`; the route is not persistent, so a reboot also clears it.
    4. **Stop the capture** with **Ctrl+C** in the second computer's terminal, and note the count. Expected: `<n> packets captured`. Three `ICMP echo request` lines (`n` is 3) show that the ER605 forwarded the main network's packets into the server network, which is what the rule in sub-step 5 stops; none (`n` is 0) shows that this firmware drops them already, and the rule is added all the same, so that the block is a rule that can be read and backed up rather than a behavior of the NAT.
    5. **Add the rule:** **Firewall → Access Control**, then **Add**, on the **Access Control** tab if the screen shows tabs (the screen check in step 2):

        | Field | Value | In TP-Link's example |
        |---|---|---|
        | Name | `rl_onprem_main_to_servers_deny` | **Not documented**, as in step 2 |
        | **Policy** | **BLOCK** | The label is **not documented**, as in step 2 |
        | **IP Type** | IPv4 | Documented |
        | **Protocols** | **ALL** (the default) | **Not documented**, as in step 2 |
        | **Direction** | **[WAN1] IN** (traffic that comes in through the WAN port, where the main network is) | Documented as "[WAN] IN: Match the traffic coming in via [WAN]", with "[WAN1] IN is selected" in Scenario III. **Screen check:** the port's name inside the brackets is the router's own; select the **IN** entry for the WAN port the ISP router's cable is in (**[WAN1] IN** on firmware 2.4.10 with the cable in the WAN port) |
        | Source **Type** | **IP/IPv6 Group** | Documented |
        | Source (**Select IP/IPv6 Group**) | `rl_onprem_main` | Documented |
        | Destination **Type** | **IP/IPv6 Group** | Documented |
        | Destination (**Select IP/IPv6 Group**) | `rl_onprem_servers` | Documented |
        | **Effective Time** | Any | The value is **not documented**, as in step 2 |
        | **States** | **New**, **Established**, **Related** and **Invalid**, all selected (the default) | Documented |

        Where the screen differs from this table, follow the screen and fix the table.

        Then **OK**. Expected: **Firewall → Access Control** lists both rules, `rl_onprem_servers_to_main_deny` and `rl_onprem_main_to_servers_deny`, each **BLOCK** and enabled. The order of the two BLOCK rules between themselves does not matter, but an ALLOW rule placed before them would let its traffic through: "ACL rules are processed sequentially, from the lowest ID number to the highest ID number" (TP-Link's article on allowing public addresses to an internal server, [References](#references)), so a rule with a smaller **ID** takes priority.

        **Check the rule order (read-only):** in the same list, read the **ID** column. Expected: no **ALLOW** rule has a smaller **ID** than either `rl_onprem_servers_to_main_deny` or `rl_onprem_main_to_servers_deny` (a router built by this guide has no ALLOW rule at all). If one does, do not go on: an ALLOW rule is not part of this design, so find out who added it and why before changing anything; once that is known, delete it, or, if a document records that it is needed, edit it so that its **ID** is larger than both BLOCK rules', then read the list again. The rule does not touch the WireGuard tunnel (Part 4): the tunnel's packets go to the router's own WAN address, which is not in `rl_onprem_servers`, and the traffic inside it comes from `10.10.99.0/24`, which is not in `rl_onprem_main`. Nor does it stop the router's own address, `10.10.0.1`, from answering a ping routed this way: TP-Link's access control "only inspect[s] traffic that traverses the gateway", and the router's web interface is kept from the WAN side by step 4's **Remote Management** check instead.
    6. **Test the rule:** repeat sub-steps 2 to 4. Expected: the same results, except that the capture ends with `0 packets captured` and shows no `ICMP echo request` line. A count above 0 means the rule does not match: check its **Direction** and its two IP groups, and do not go on to step 4 until the count is 0. If Part 4 has been done, bring the tunnel back up (`nmcli connection up rl-onprem-vpn`, Expected: a line starting `Connection successfully activated`) and check that `ping -c 3 10.10.0.1` still gets three replies.
4. **Nothing comes in:** check each of these; on firmware 2.4.10 all were already in this state, so nothing needed changing. Change only a setting that differs, and save each change with the button named beside it.
    - **Transmission → NAT → Virtual Servers** lists **no** entries (no port forwards); check **Port Triggering**, **One-to-One NAT** and **NAT-DMZ** under **Transmission → NAT** too, each an empty list (NAT-DMZ is a list of rules, not a switch). Port Triggering matters too: once triggered, a rule opens its external ports for later connections. An entry is removed with the delete (trash) icon in its row's **Operation** column; the confirmation that follows is Not documented in TP-Link's user guide: select its button that confirms the deletion (such as **Yes** or **OK**). Expected: the list shows no entries.
    - **Service → UPnP**: in the **General** section, **Enable UPnP** cleared, and **Save** ("enable the UPnP function and select the interface. Then click Save", in TP-Link's user guide, for the opposite change), so no device on the server network can open its own port forward. Expected: after **Save**, the box stays cleared when the page is opened again.
    - **System Tools → Admin Setup → Remote Management** lists **no** entries, so the web interface cannot be reached from the WAN side; an entry is removed as on the NAT pages. Expected: the list shows no entries.
    - **System Tools → Controller Settings**: in the **Cloud-Based Controller Management** section, **Cloud-Based Controller Management** off, then **Save** (the button TP-Link's user guide names for this section). Expected: it stays off when the page is opened again.
    - **System Tools → Diagnostics → Remote Assistance**: in the **Remote Assistance** section, the box cleared, then **Save** (TP-Link's user guide: "check the box and click Save" to turn it on), so TP-Link's technicians cannot reach the router by SSH. Expected: the box stays cleared when the page is opened again.

    The Cloudflare Tunnel is outbound-only, so nothing needs to come in. These paths, from the 2022 user guide, match firmware 2.4.10.
5. **HTTPS for the web interface:** **System Tools → Admin Setup → System Settings**: **HTTPS Server Status** and **Redirect HTTP to HTTPS** checked (both already on with firmware 2.4.10; otherwise check them and **Save**). The router's certificate is self-signed, so the browser warns on the first visit; from then on, the admin password is not sent in the clear.

## Part 4: WireGuard for the workstation

The workstation's private key is generated on the workstation and never leaves it; the router only learns its public key. TP-Link's WireGuard articles ([References](#references)) describe the older **VPN → WireGuard** menu and the newer **VPN → VPN Server**; the steps below use **VPN → Site-to-Site VPN**, as confirmed on firmware 2.4.10, because it is the form that takes the workstation's public key.

1. **The workstation's keys:**

    ```bash
    mkdir -p ~/.config/wireguard && chmod 700 ~/.config/wireguard
    wg genkey | tee ~/.config/wireguard/rl-onprem-vpn.key | wg pubkey > ~/.config/wireguard/rl-onprem-vpn.pub
    chmod 600 ~/.config/wireguard/rl-onprem-vpn.key
    cat ~/.config/wireguard/rl-onprem-vpn.pub      # the public key, for the router
    ```

2. **The tunnel on the ER605:** **VPN → Site-to-Site VPN**, then **Add**, with **WireGuard** as the type. Firmware 2.4.x has no separate WireGuard menu: its **VPN → VPN Server** also offers WireGuard, but generates each client's key pair on the router (the client's **Public Key** cannot be entered, in either **Authorization** mode), so the client's private key would be stored on the router and exported in a file. A site-to-site tunnel takes the other side's public key instead, and the workstation is that other side.

    **Labels:** TP-Link's article for standalone mode ([How to Configure WireGuard VPN on Omada Gateway](https://support.omadanetworks.com/us/document/13314/)) names two of the fields below differently from this guide: the port is **Listen on Port**, and the peer's key **Pre-Shared Key**; the article also lists no **Interface** field for a site-to-site tunnel. Follow the labels the screen shows: the tables below give both names where they differ, and a field the screen does not show is skipped. The tunnel:

    | Field | Value |
    |---|---|
    | **Name** | `rl_onprem_vpn` (the router's name; the workstation's side is `rl-onprem-vpn`) |
    | **Status** | Enabled |
    | **Interface** | **WAN1** (if the screen shows the field) |
    | **Listen on Port** (or **Port**) | `51820` (the default) |
    | **Local IP Address** | `10.10.99.1` (the router's address in the tunnel) |
    | **Private Key** / **Public Key** | Unchanged: the router generates its own pair; the **Public Key** goes into the workstation's profile (step 4) |

3. **The workstation as the peer,** in the same form's peer section:

    | Field | Value |
    |---|---|
    | **Name** | `rl_onprem_ws01` (the workstation's hostname from the [naming convention](../adr/1041-naming-convention.md), with underscores like the tunnel's name) |
    | **Public Key** | The workstation's public key from step 1. It is not secret, so copy it to the second computer by any convenient means and paste it: typing 44 characters can outlast the router's **Web Idle Timeout** (on **System Tools → Admin Setup → System Settings**) |
    | **Endpoint** / **Endpoint Port** | Empty: the workstation connects to the router, not the other way round |
    | **Allowed Address** | `10.10.99.2/32` (the workstation's address in the tunnel, and nothing else) |
    | **Pre-Shared Key** (or **Preshared Key**) | Empty for now: step 8 adds it through the tunnel, once the tunnel works |
    | **Persistent Keepalive** | Empty: the workstation's profile keeps the tunnel alive |
    | **Status** | Enabled |

    **Save** the peer (TP-Link: "Save" adds the peer), then **OK** on the tunnel's form (which saves the VPN settings). Expected: **VPN → Site-to-Site VPN** lists the tunnel `rl_onprem_vpn`, **Enabled**, and its **Edit** shows the peer `rl_onprem_ws01`.
4. **The client profile:** on the workstation, write `~/.config/wireguard/rl-onprem-vpn.conf` (mode `600`). It is a **split tunnel**: only the server network's traffic goes through it, so there is no `DNS` line and `AllowedIPs` lists only the server subnet.

    Write it with the private key read from its file, so the key is never shown or typed; the router's public key is copied from the tunnel's **Public Key** field on the ER605 (it is not secret):

    ```bash
    router_public_key='<the ER605 tunnel public key>'
    wan_address='<the ER605 WAN address>'
    (
      umask 077
      cat > ~/.config/wireguard/rl-onprem-vpn.conf <<EOF
    [Interface]
    PrivateKey = $(cat ~/.config/wireguard/rl-onprem-vpn.key)
    Address = 10.10.99.2/24

    [Peer]
    PublicKey = ${router_public_key}
    Endpoint = ${wan_address}:51820
    AllowedIPs = 10.10.0.0/24
    PersistentKeepalive = 25
    EOF
    )
    grep -v PrivateKey ~/.config/wireguard/rl-onprem-vpn.conf   # check everything but the key
    ```

5. **Import it into NetworkManager,** and keep it off until needed:

    ```bash
    nmcli connection import type wireguard file ~/.config/wireguard/rl-onprem-vpn.conf
    nmcli connection modify rl-onprem-vpn connection.autoconnect no
    nmcli connection up rl-onprem-vpn        # when working on the cluster
    nmcli connection down rl-onprem-vpn
    ```

    Then test it: with the tunnel up, `ping -c 3 10.10.0.1` answers and `ip route get 1.1.1.1` shows the Wi-Fi interface, not `rl-onprem-vpn` (a split tunnel); with it down, `ping -c 3 10.10.0.1` gets no reply. The import works on Ubuntu 24.04 (NetworkManager 1.46; confirmed 2026-11-22), although the `nmcli` manual describes `connection import` only for VPN plugins.

6. **Delete the key files; keep no copy of the private key:** NetworkManager keeps its own copy of the profile, readable only by root, so delete the files in `~/.config/wireguard/` (`rm ~/.config/wireguard/rl-onprem-vpn.*`); on Ubuntu 24.04 that copy is netplan YAML in `/etc/netplan/` (step 8). The private key and the preshared key (step 8) are not stored in Bitwarden or the break-glass kit: after a lost or rebuilt workstation, a new key pair is generated (step 1), the peer's **Public Key** on the ER605 is replaced (step 3), and a new preshared key is added (step 8), signing in to the ER605 at `https://10.10.0.1` from a computer plugged into the server network's switch, with the admin login from the kit. Secrets that can be regenerated are regenerated rather than copied ([ADR 1018](../adr/1018-disaster-recovery.md)).

7. **Sign in to the router from the workstation** this way every time, for every later step that opens `https://10.10.0.1` (backups, time settings, firmware, the runbooks). The tunnel does not connect on its own (step 5), so without step 7.1 the page does not open:
    1. Bring the tunnel up and check that the router answers:

        ```bash
        nmcli connection up rl-onprem-vpn
        ping -c 3 10.10.0.1
        ```

        Expected: a line starting `Connection successfully activated (D-Bus active path:`, then three replies from `10.10.0.1`. If the ping gets no reply, run `sudo wg show`: no `latest handshake` line under the peer means the tunnel is not reaching the router's WAN address.
    2. Open `https://10.10.0.1` in the browser. The router uses a self-signed certificate, so the browser warns once; accept the warning for this address only. Log in with the Bitwarden item `rl-onprem-rt01 - admin login`.
    3. When finished, close the router's browser tab (the router also ends an idle session itself, after its **Web Idle Timeout** in **System Tools → Admin Setup → System Settings**), then take the tunnel down:

        ```bash
        nmcli connection down rl-onprem-vpn
        ```

        Expected: a line starting `Connection 'rl-onprem-vpn' successfully deactivated (D-Bus active path:`.

8. **Add the preshared key,** once the tunnel works: WireGuard's optional preshared key adds a symmetric layer to the key exchange, so traffic recorded on the home network stays protected if Curve25519 is broken ("for post-quantum resistance", [wg(8)](https://git.zx2c4.com/wireguard-tools/plain/src/man/wg.8)). It is generated on the workstation and pasted into the router through the tunnel, so it is never typed or copied to another computer. On Ubuntu 24.04, NetworkManager keeps the imported profile as netplan YAML, `/etc/netplan/90-NM-<uuid>.yaml` (its tunnel has the netplan ID it was first saved with, here `rl-mgmt`, and the NetworkManager name `rl-onprem-vpn`), and netplan generates the profile NetworkManager reads, `/run/NetworkManager/system-connections/netplan-<ID>.nmconnection`, from it at every boot; `nmcli connection show rl-onprem-vpn` names that file under `FILENAME`. So the key goes into the netplan file, as `shared` beside the peer's `public` key, since NetworkManager 1.46's `nmcli` cannot edit a WireGuard peer (peer editing came in NetworkManager 1.56). `tools/wireguard_psk.py` makes the change, never displaying the file, and keeps it owned by root with mode `600`, as netplan recommends (it warns otherwise). If NetworkManager ever rewrites the file (a later `nmcli connection modify rl-onprem-vpn`, for example), the key still works but moves into the file's `networkmanager.passthrough` as `wireguard-peer.<public key>.preshared-key`, since netplan 1.1.2 keeps peer settings it does not parse there; the checks below count both places, and the tool's `remove` removes it from either.
    1. Refresh `sudo`, on its own, since it prompts: `sudo -v`. It asks for a YubiKey touch (the key blinks; no PIN: the `sudo` registration does not ask for one), then the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`. Expected: the prompt returns with no message.
    2. **Check first,** read-only apart from bringing the tunnel up:

        ```bash
        r=~/GitHub/russetleaf-docs
        echo "clone: $(git -C "${r}" branch --show-current), tool: $([ -f "${r}/tools/wireguard_psk.py" ] && echo present || echo MISSING), local changes: $(git -C "${r}" status --porcelain tools/wireguard_psk.py | wc -l)"
        nmcli connection up rl-onprem-vpn >/dev/null && echo "tunnel: up"
        echo "interface: $(nmcli -g connection.interface-name connection show rl-onprem-vpn)"
        ping -c 3 10.10.0.1 | tail -2
        sudo wg show rl-onprem-vpn | grep -E '^peer|latest handshake|preshared key' | sed -E 's/^peer: .*/peer: (the router)/'
        f="$(sudo grep -l '^ *name: "rl-onprem-vpn"$' /etc/netplan/*.yaml)"
        sudo stat -c '%U %a %n' ${f}
        echo "public keys: $(sudo grep -c '^ *public: ' ${f}), shared keys: $(sudo grep -c '^ *shared: ' ${f}), passthrough keys: $(sudo grep -c 'preshared-key' ${f})"
        p="$(nmcli -f NAME,FILENAME connection show | awk '$1 == "rl-onprem-vpn" {print $2}')"
        echo "profile: ${p}, preshared-key lines: $(sudo grep -c '^preshared-key=' "${p}")"
        sudo netplan get >/dev/null && echo "netplan reads the files"
        ```

        Expected: `clone: main, tool: present, local changes: 0` (the tool runs as root, so it must be the reviewed file from `main`), `tunnel: up`, `interface: rl-onprem-vpn`, three packets received, `peer: (the router)` with a `latest handshake` line and no `preshared key` line, one netplan file `root 600 /etc/netplan/90-NM-<uuid>.yaml`, `public keys: 1, shared keys: 0, passthrough keys: 0`, `profile: /run/NetworkManager/system-connections/netplan-<ID>.nmconnection, preshared-key lines: 0`, and `netplan reads the files`. If any differs, stop.
    3. **Generate the key, add it to the netplan file, and regenerate the profile:**

        ```bash
        (umask 077; wg genpsk > /dev/shm/rl-onprem-vpn.psk)
        if sudo python3 -I ~/GitHub/russetleaf-docs/tools/wireguard_psk.py add; then
          f="$(sudo grep -l '^ *name: "rl-onprem-vpn"$' /etc/netplan/*.yaml)"
          sudo stat -c '%U %a' ${f}
          echo "shared keys: $(sudo grep -c '^ *shared: ' ${f})"
          sudo ls -A /etc/netplan/
          p="$(nmcli -f NAME,FILENAME connection show | awk '$1 == "rl-onprem-vpn" {print $2}')"
          if sudo netplan generate && sudo nmcli connection reload && [ "$(sudo grep -c '^preshared-key=' "${p}")" = 1 ]; then
            echo "profile regenerated, preshared-key lines in the profile: 1"
            wl-copy -n < /dev/shm/rl-onprem-vpn.psk >/dev/null 2>&1 && echo "key on the clipboard"
          else
            echo "PROFILE NOT REGENERATED WITH THE KEY: run the fallback's workstation block"
          fi
        else
          shred -u /dev/shm/rl-onprem-vpn.psk && echo "REFUSED: key file shredded, nothing changed"
        fi
        ```

        Expected: `/etc/netplan/90-NM-<uuid>.yaml updated: the peer's shared key added`, `root 600`, `shared keys: 1`, the folder listing with no `.tmp` file, `profile regenerated, preshared-key lines in the profile: 1`, and `key on the clipboard`. Nothing else is copied until the key is pasted in step 8.4, since a copy would replace it on the clipboard. `wl-copy` stays running in the background to serve the clipboard, so its output goes to `/dev/null`: otherwise, when the block's output is piped (to a log, for example), the open pipe keeps the block from finishing. If the block prints `PROFILE NOT REGENERATED WITH THE KEY`, the router is still unchanged: run only the workstation block of the fallback below. A refusal prints the tool's reason, `stopped, nothing changed`, then `REFUSED: key file shredded, nothing changed`: stop there. `netplan generate` only writes the generated profiles; it changes no running interface, and the running tunnel is expected to keep its old settings until step 8.5 reconnects it. `wg genpsk` makes a 32-byte random key in base64 (44 characters).
    4. **Put the same key on the router,** with the tunnel still up: sign in at `https://10.10.0.1` (step 7.2), then **VPN → Site-to-Site VPN**, **Edit** next to the tunnel `rl_onprem_vpn`, and **Edit** next to the peer `rl_onprem_ws01`; paste the key into **Pre-Shared Key** (or **Preshared Key**, as the screen shows it), check that **Status** is **Enabled**, then **Save** on the peer and **OK** on the tunnel's form. Expected: the peer saved with its key field filled, masked or not; the page may then stop answering as the tunnel loses its session. If the form has no such field, or the router refuses the value, change nothing and use the fallback below.
    5. **Reconnect and check,** after `sudo -v` on its own if more than 15 minutes have passed (a YubiKey touch, then the workstation login password from `rl-onprem-ws01 - login`):

        ```bash
        wl-copy --clear && echo "clipboard cleared"
        nmcli connection down rl-onprem-vpn >/dev/null; nmcli connection up rl-onprem-vpn >/dev/null && echo "tunnel: up"
        ping -c 3 10.10.0.1 | tail -2
        sudo wg show rl-onprem-vpn | grep -E 'latest handshake|preshared key'
        f="$(sudo grep -l '^ *name: "rl-onprem-vpn"$' /etc/netplan/*.yaml)"
        echo "shared keys: $(sudo grep -c '^ *shared: ' ${f}), passthrough keys: $(sudo grep -c 'preshared-key' ${f})"
        shred -u /dev/shm/rl-onprem-vpn.psk && echo "key file shredded"
        ```

        Expected: `clipboard cleared`, `tunnel: up`, three packets received, `preshared key: (hidden)` and a `latest handshake` a few seconds ago, `shared keys: 1, passthrough keys: 0` (the reconnection did not make NetworkManager rewrite the file), and `key file shredded`. `wg show` prints the key only as `(hidden)` unless `WG_HIDE_KEYS=never` is set.

    **Fallback,** if step 8.5 shows no handshake: both ends must match, so remove the key from both. From a computer plugged into the server network's switch, sign in at `https://10.10.0.1` and clear the peer's **Pre-Shared Key** (or **Preshared Key**) (**Save**, then **OK**); then, on the workstation, after `sudo -v`:

    ```bash
    wl-copy --clear && echo "clipboard cleared"
    sudo python3 -I ~/GitHub/russetleaf-docs/tools/wireguard_psk.py remove
    sudo netplan generate && sudo nmcli connection reload && echo "profile regenerated"
    p="$(nmcli -f NAME,FILENAME connection show | awk '$1 == "rl-onprem-vpn" {print $2}')"
    echo "preshared-key lines in the profile: $(sudo grep -c '^preshared-key=' "${p}")"
    nmcli connection down rl-onprem-vpn >/dev/null; nmcli connection up rl-onprem-vpn >/dev/null && echo "tunnel: up"
    ping -c 3 10.10.0.1 | tail -2
    sudo wg show rl-onprem-vpn | grep -E 'latest handshake|preshared key'
    rm -f /dev/shm/rl-onprem-vpn.psk; [ -e /dev/shm/rl-onprem-vpn.psk ] && echo "KEY FILE LEFT" || echo "no key file left"
    ```

    Expected: `clipboard cleared`, `… updated: the peer's preshared key removed` (or, if step 8.3 never added it, `0 shared and 0 passthrough preshared-key line(s), expected 1 or 2: stopped, nothing changed`), `profile regenerated`, `preshared-key lines in the profile: 0` (whichever line the tool printed, this count is what shows the key is gone), `tunnel: up`, three packets received, a recent `latest handshake` with no `preshared key` line, and `no key file left` (step 8.5 shreds it; `rm -f` covers a stop before then).

## Part 5: Backups and BIOS passwords

1. **Back up the ER605's configuration:** sign in to the router as in [Part 4, step 7](#part-4-wireguard-for-the-workstation), go to **System Tools → Management → Backup & Restore**, choose **Export unencrypted configuration file** in the **Backup** section, and download it. The router's own encryption is not used: it adds a password that would be stored beside the file anyway, and a backup that cannot be decrypted at restore time is worthless; the file is encrypted with the kit passphrase instead. The kit passphrase is kept only in the operator's memory: it is not in Bitwarden or the printed kit, and "is written down nowhere except, optionally, a sealed copy with a trusted person" ([break-glass kit setup guide](break-glass-kit.md#before-starting), "The kit passphrase"); every `gpg` prompt below asks for it, typed from memory. The file (about 250 KB with firmware 2.4.10) is too large for a Bitwarden note, so it is kept **next to the vault exports**, in the same places and with the same encryption ([break-glass kit setup guide](break-glass-kit.md#part-4-the-encrypted-export-of-the-bitwarden-vault)):
    1. **Encrypt it in memory** and prove the encrypted copy, removing the download from the disk. The encrypted file is kept in the memory folder `/dev/shm/rl-router` until sub-step 3 deletes it, and each block finds it there itself, since a logged block's variables do not reach the next one. First find the download, the newest file in `~/Downloads`:

        ```bash
        dl="$(ls -1t ~/Downloads/* | head -n 1)" && ls -l "${dl}"
        ```

        It shows the router's file, about 250 KB, with the time it was downloaded; if it shows another file, stop and move the router's file to be the newest. Then encrypt it; `gpg` asks for the kit passphrase twice, and once more for the check:

        ```bash
        dl="$(ls -1t ~/Downloads/* | head -n 1)"
        rl_tmp=/dev/shm/rl-router
        mkdir -p -m 700 "${rl_tmp}"
        cfg="${rl_tmp}/rl-onprem-rt01-config-$(date +%F).bin"
        cp "${dl}" "${cfg}"
        shred -u "${dl}"
        gpg --yes --symmetric --cipher-algo AES256 --s2k-digest-algo SHA512 --s2k-count 65011712 \
          --output "${cfg}.gpg" "${cfg}"
        gpgconf --reload gpg-agent
        gpg --decrypt "${cfg}.gpg" | cmp - "${cfg}" && echo "Encrypted copy verified"
        rm "${cfg}"
        ```

        A second run on the same day finds the folder already there (`mkdir -p`) and replaces that day's encrypted file (`gpg --yes`, "Assume 'yes' on most questions", from GnuPG's manual), so no question appears inside a logged block. On an SSD, `shred` cannot guarantee that the old blocks are overwritten; full-disk encryption on the workstation covers what remains.
    2. **Store it** like the exports, in the folder on **Google Drive** and the folder on **OneDrive** that hold `russetleaf-break-glass-kit.txt.gpg`. When an older `rl-onprem-rt01-config-<date>.bin.gpg` is there, delete it first, and then from the trash ([break-glass kit setup guide](break-glass-kit.md#keeping-the-kit-current), **Replacing a cloud copy**). Upload the encrypted file from memory through each service's web page (in the browser's file dialog, Ctrl+L takes a typed path; `ls /dev/shm/rl-router` names the file), then download both copies to `~/Downloads` (the browser names the second one with a number) and compare them with the original; they are deleted only if both match:

        ```bash
        cfg="$(ls -1t /dev/shm/rl-router/rl-onprem-rt01-config-*.bin.gpg | head -n 1)"; cfg="${cfg%.gpg}"
        n=0
        for f in ~/Downloads/rl-onprem-rt01-config-*.gpg; do
          [ -e "${f}" ] && cmp "${cfg}.gpg" "${f}" && echo "${f}: identical" && n=$((n + 1))
        done
        echo "${n} identical"
        [ "${n}" -eq 2 ] && rm ~/Downloads/rl-onprem-rt01-config-*.gpg && echo "Downloads removed"
        ```

        It ends with `2 identical` and `Downloads removed`; with fewer, find where the browser saved the copies before going on. Then plug in the USB stick (`RL-KIT`), replace the older backup on it with the new one, check the copy and unmount the stick, and return it to the safe:

        ```bash
        cfg="$(ls -1t /dev/shm/rl-router/rl-onprem-rt01-config-*.bin.gpg | head -n 1)"; cfg="${cfg%.gpg}"
        kit_usb="/media/${USER}/RL-KIT"
        rm -f "${kit_usb}"/rl-onprem-rt01-config-*.bin.gpg
        cp "${cfg}.gpg" "${kit_usb}/"
        cmp "${cfg}.gpg" "${kit_usb}/$(basename "${cfg}").gpg" && echo "Copied to the USB stick"
        udisksctl unmount --block-device "$(findmnt -no SOURCE "${kit_usb}")"
        ```

    3. **Point to it from the router's Bitwarden item** (`rl-onprem-rt01 - admin login`), so the vault says where the backup is. First check the CLI, read-only, in the project's data folder (logged in once already, in the [workstation Bitwarden setup guide](workstation-bitwarden.md)):

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
        ```

        Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked`. On `project vault: NO`, stop: the data folder is not signed in to the project's account. Only if it prints `Bitwarden LOCKED`, unlock it in a block of its own, not logged, since `bw unlock` asks `Master password:` ([the CLI's prompt](https://raw.githubusercontent.com/bitwarden/clients/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        export BW_SESSION="$(bw unlock --raw)"
        ```

        Then replace the note's backup line, check it ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)) and delete the folder in memory:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        cfg="$(ls -1t /dev/shm/rl-router/rl-onprem-rt01-config-*.bin.gpg | head -n 1)"; cfg="${cfg%.gpg}"
        bw sync      # the CLI's copy of the vault does not include items added since its last sync
        item_id="$(bw get item 'rl-onprem-rt01 - admin login' | jq -r .id)"
        bw get item "${item_id}" \
          | jq --arg f "$(basename "${cfg}").gpg" \
            '.notes = (((.notes // "") | gsub("\n*Configuration backup: [^\n]*"; "")) + "\n\nConfiguration backup: " + $f + " (encrypted with the kit passphrase), in the kit folders on Google Drive and OneDrive and on the RL-KIT USB stick.")' \
          | bw encode | bw edit item "${item_id}" >/dev/null && echo "Note updated"
        bw sync
        bw get item "${item_id}" | jq -r '[.notes | split("\n")[] | select(startswith("Configuration backup: "))] | "\(length) backup line(s)"'
        rm -rf /dev/shm/rl-router
        ```

        Expected: `Note updated`, then `1 backup line(s)`. Then lock the CLI, in a block of its own, not logged, since `unset` must act on the terminal itself:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        bw lock
        unset BW_SESSION
        ```

        Expected: `Your vault is locked.`

    Repeat all of step 1 (the export, then sub-steps 1 to 3) after every configuration change: sub-steps 2 and 3 replace the older backup in all three places and its line in the note. To restore: decrypt the file with the kit passphrase (`gpg --output /dev/shm/rl-onprem-rt01.bin --decrypt <file>`), and import it on the same page of the ER605.
2. **BIOS administrator passwords** on all three nodes, so the firmware settings cannot be changed without one. Generate each in Bitwarden as a [firmware password](account-sign-in.md#generated-passwords-and-passphrases), **20 characters, only `a-z` and `0-9`** (the generator's **Password** type, **Length** 20, with only **a-z** and **0-9** on), the one format all three accept (the OptiPlex 3050's and 5060's take 4 to 32 characters; the ThinkCentre's is not case sensitive), and save it in an item per node, named after its hostname (`rl-onprem-cp01 - firmware administrator`, `rl-onprem-cp02 - firmware administrator` and `rl-onprem-cp03 - firmware administrator`), before entering it. **Check each item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)) before entering its password: with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for its name; exactly one item is found, with its **Password** filled. It **works** when the firmware asks for it, copied from the item, on opening the setup screens again after **Save and exit**. The other BIOS settings (Secure Boot, the TPM, power-on after a power cut) are part of step 2.2.

    | Node | Open setup | Set the password | Save and exit |
    |---|---|---|---|
    | `rl-onprem-cp01` (ThinkCentre M710q) | Repeatedly press **F1** while it starts | **Security** → **Set Administrator Password**, then follow the instructions on the right of the screen; then **Security** → **Require Admin. Pass. for F12 Boot**: **Yes** | **F10**, then **Yes** |
    | `rl-onprem-cp02` (OptiPlex 3050 Micro) | Press **F2** as soon as the Dell logo appears | **Security** → **Admin Password**: **Enter the new password**, then **Confirm new password** | **Exit** |
    | `rl-onprem-cp03` (OptiPlex 5060 Micro) | Press **F2** as soon as the Dell logo appears | **Security** → **Admin Password**: **Enter the new password**, then **Confirm new password** | **Exit** |

    Open setup again on each node afterwards: it now asks for the password, and so does each node's one-time boot menu (**F12**) before it starts anything. The Dells ask there by default once the password is set; the ThinkCentre only with **Require Admin. Pass. for F12 Boot** on, so that without the password nobody at the machine can start it from a USB stick. Lenovo's procedure comes from the guide for the same generation of Tiny models (the M700 and M900), since the M710q's own guides have no setup chapter; Dell's from each model's manual. Leave **Admin Setup Lockout** (Dell) off: with it on, setup cannot be opened at all while the password is set.

## Checks

The test for step 0.3:

- [ ] From the **second computer plugged into the switch**: it gets a `10.10.0.1xx` address with DNS servers `1.1.1.1` and `9.9.9.9`, the internet works, and the ISP router at `192.168.1.1` (or any device on the main network) is **unreachable**. The commands for each operating system:
    - **Linux** (systemd-resolved, as on Ubuntu), in a terminal:

        ```bash
        ip -4 address show            # the Ethernet interface: inet 10.10.0.1xx/24
        resolvectl dns                # the Ethernet interface: 1.1.1.1 9.9.9.9
        ping -c 3 1.1.1.1             # replies
        resolvectl query docs.russetleaf.dev
        ping -c 3 192.168.1.1         # 100% packet loss
        ```

    - **macOS:** **Apple menu → System Settings → Network**, the Ethernet connection, then **Details**: **TCP/IP** shows the IP address and **DNS** the DNS servers. Then, in Terminal, `ping -c 3 1.1.1.1` replies, `ping -c 3 192.168.1.1` gets no reply, and `docs.russetleaf.dev` opens in the browser.
    - **Windows,** in PowerShell:

        ```powershell
        ipconfig /all                 # the Ethernet adapter: IPv4 Address 10.10.0.1xx, DNS Servers 1.1.1.1 and 9.9.9.9
        ping 1.1.1.1                  # replies
        Resolve-DnsName docs.russetleaf.dev
        ping 192.168.1.1              # Request timed out
        ```

- [ ] From the **workstation with WireGuard up**: `ping 10.10.0.1` answers, and ordinary internet traffic does not go through the tunnel (`ip route get 1.1.1.1` shows the Wi-Fi interface, not `rl-onprem-vpn`).
- [ ] `sudo wg show rl-onprem-vpn` shows `preshared key: (hidden)` under the router's peer, with a recent `latest handshake` (Part 4, step 8).
- [ ] With **WireGuard down**: `10.10.0.1` is **not** reachable.
- [ ] From the **workstation on the main network**, with WireGuard down and a temporary route to `10.10.0.0/24` through the ER605's WAN address, pings to the second computer never reach it: its capture ends with `0 packets captured` ([Part 3, step 3](#part-3-the-firewall-and-remote-access), sub-step 6). **Firewall → Access Control** lists `rl_onprem_servers_to_main_deny` and `rl_onprem_main_to_servers_deny`, each **BLOCK**, with no **ALLOW** rule at a smaller **ID**.
- [ ] The router has **no port forwards**, **UPnP is off** and **remote management is off**.
- [ ] **System Tools → Time Settings → Time Settings** shows **Get automatically from the Internet**, the NTP servers `162.159.200.1` and `162.159.200.123`, and a **Current Time** in UTC that matches `date -u` within a few seconds.
- [ ] Bitwarden has `rl-onprem-rt01 - admin login` (with a note pointing to the configuration backup) and the three `rl-onprem-cp0<n> - firmware administrator` items, and the encrypted configuration backup is in the kit folders on Google Drive and OneDrive and on the USB stick; no copy of the workstation's WireGuard private key exists outside NetworkManager.

Step 2.2 repeats the isolation checks from a pod inside the cluster.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- TP-Link (Omada): ["ER605 support page (firmware, release notes, datasheet)"](https://support.omadanetworks.com/us/product/er605/), checked 2026-11-19
- TP-Link: ["ER605 V2 User Guide (REV1.1.0)"](https://static.tp-link.com/upload/manual/2022/202208/20220830/1910013241_ER605(UN)2.0_UG.pdf) (standalone mode: login, status, WAN, LAN, DHCP, address reservation, IP groups, access control, NAT, UPnP, admin setup, controller settings, management, remote assistance), checked 2026-11-19
- TP-Link: ["ER605(UN) V2 2.4.10 release note"](https://support.omadanetworks.com/us/document/136658/) (the release note's PDF: the applied hardware versions and the minimum version for the update), checked 2026-11-19
- TP-Link: ["AV600 Powerline Starter Kit TL-PA4010 KIT"](https://www.tp-link.com/us/home-networking/powerline/tl-pa4010-kit/) (one 10/100 Mbps Ethernet port per adapter) and ["AV600 Powerline Adapter TL-PA4010 / TL-PA411 User Guide (REV3.0.0)"](https://www.tp-link.com/us/document/68994/) (the LEDs, pairing, placement), checked 2026-11-21
- TP-Link: ["RE315 AC1200 Mesh Wi-Fi Range Extender"](https://www.tp-link.com/us/home-networking/range-extender/re315/) (an example of a range extender) and ["RE315/RE215 User Guide (REV1.1.0)"](https://static.tp-link.com/upload/manual/2024/202408/20240820/1910013762_RE315_UG_REV1.1.0.pdf) (the Ethernet port in Range Extender mode), checked 2026-11-19
- TP-Link: ["Proxy Mode - Retrieve Virtual MAC Address from the Wi-Fi Range Extender"](https://community.tp-link.com/en/home/kb/detail/412804) (how range extenders rewrite the MAC addresses of the devices behind them), checked 2026-11-20
- Microsoft: ["ipconfig"](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/ipconfig), ["ping"](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/ping) and ["Resolve-DnsName"](https://learn.microsoft.com/en-us/powershell/module/dnsclient/resolve-dnsname) (the checks from Windows), checked 2026-11-19
- Apple: ["Use DHCP or a manual IP address on Mac"](https://support.apple.com/guide/mac-help/use-dhcp-or-a-manual-ip-address-on-mac-mchlp2718/mac) and ["Change DNS settings on Mac"](https://support.apple.com/guide/mac-help/change-dns-settings-on-mac-mh14127/mac) (the checks from macOS), checked 2026-11-19
- Ubuntu: ["ip-address"](https://manpages.ubuntu.com/manpages/noble/man8/ip-address.8.html), ["resolvectl"](https://manpages.ubuntu.com/manpages/noble/man1/resolvectl.1.html) and ["ping"](https://manpages.ubuntu.com/manpages/noble/man8/ping.8.html) (the checks from Linux), checked 2026-11-19
- TP-Link (Omada): ["How to Find the Hardware Version on Your TP-Link Device"](https://support.omadanetworks.com/us/document/14139/), checked 2026-11-19
- TP-Link Community: ["ER605/How to block a device from internet access?"](https://community.tp-link.com/en/business/forum/topic/586812) (a **LAN->WAN** rule with IP groups as source and destination; TP-Link's article does not say which source types each direction offers, and the router offers **Network** only for **LAN->LAN**), checked 2026-11-20
- Dell: ["OptiPlex 3050 Micro Owner's Manual"](https://www.dell.com/support/manuals/en-us/optiplex-3050-micro/optiplex_3050-mff_om/assigning-a-system-setup-password?guid=guid-84d45a70-0c01-4677-b066-55414b65f122&lang=en-us) (Assigning a system setup password; System Setup options: Password Configuration), checked 2026-12-11, and ["OptiPlex 5060 Micro Setup and specifications guide"](https://downloads.dell.com/topicspdf/optiplex-5060-desktop_Specifications3_en-us.pdf) (System setup: Security, **Admin Password**, password length), checked 2026-11-20
- Lenovo: ["ThinkCentre M700 and M900 User Guide"](https://download.lenovo.com/pccbbs/thinkcentre_pdf/m700_m900_tiny_ug_en.pdf) (the Setup Utility: starting it, BIOS passwords, exiting), checked 2026-11-20
- TP-Link (Omada): ["Omada Gateway Access Control Configuration Examples"](https://support.omadanetworks.com/us/document/13189/) (standalone mode: "navigate to Firewall > Access Control, and click Add"; "navigate to Preferences > IP Group > IP Address and click Add"; the source and destination types "IP/IPv6 Group" and "Network", with "Select IP/IPv6 Group"; **Policy**, "block or allow"; **Effective Time**, "Select the effective time for the rule"; the IP group dialogs shown only as screenshots, and **Name** and **Protocols** not listed; the directions **ALL**, **LAN->WAN**, **LAN->LAN** and **[WAN] IN**, "Match the traffic coming in via [WAN]", with "[WAN1] IN is selected" in Scenario III; "Since Omada Gateway ACLs include an implicit permit rule, only traffic matching the configured deny rules will be blocked"; "Gateway ACLs only inspect traffic that traverses the gateway"), checked 2026-12-29
- TP-Link (Omada): ["How to Allow Specific Public IPs to Access an Internal Server on Omada Gateways"](https://support.omadanetworks.com/us/document/126427/) (standalone mode: "ACL rules are processed sequentially, from the lowest ID number to the highest ID number", so an allow rule must come before a block rule to take effect), checked 2026-12-29
- TP-Link: ["ER605 User Guide"](https://static.tp-link.com/upload/manual/2024/202407/20240724/1910013755_ER605(UN)_UG.pdf) (revision 2.20.0, 2024: "Configuring Access Control", **Firewall > Access Control > Access Control**, "Access Control can filter the packets passing through the gateway based on the Access Control rules"), checked 2026-12-28
- NIST: ["SP 800-41 Rev. 1, Guidelines on Firewalls and Firewall Policy"](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-41r1.pdf) (section 2: "network address translation (NAT) is sometimes thought of as a firewall technology, but it is actually a routing technology"; section 3.2: "Despite the popular misconception, NAT is not part of the security functionality of a firewall"; section 4.1: "Traffic with a private destination address for incoming traffic or source address for outgoing traffic (an “internal” address) should be blocked at the network perimeter"), checked 2026-12-28
- tcpdump: ["tcpdump(1)"](https://www.tcpdump.org/manpages/tcpdump.1.html) (`-n`, `-i`) and ["pcap-filter(7)"](https://www.tcpdump.org/manpages/pcap-filter.7.html) (`src net`, `icmp`, `and`), and Ubuntu: ["ip-route"](https://manpages.ubuntu.com/manpages/noble/man8/ip-route.8.html) (`ip route add` and `del` with `via`, `ip route get`) (the test of the firewall rule), checked 2026-12-28
- TP-Link (Omada): ["How to Configure DHCP Server on Omada Gateway"](https://support.omadanetworks.com/us/document/13196/) (standalone mode: the LAN network's fields) and ["How to Configure DHCP Address Reservation on Omada Gateway in Standalone Mode"](https://support.omadanetworks.com/us/document/13294/) (address reservations, the DHCP client list), checked 2026-11-20
- TP-Link (Omada): ["How to Configure WireGuard VPN on Omada Gateway"](https://support.omadanetworks.com/us/document/13314/) (standalone mode: **VPN → VPN Server** for clients, with **Authorization** **Auto** or **Manual**, and **VPN → Site-to-Site VPN**, whose peer takes the other side's public key; the labels **Listen on Port** and **Pre-Shared Key**, and **Save** for the peer, then **OK** for the VPN settings), checked 2026-12-29
- TP-Link (Omada): ["How to Configure WireGuard VPN on Omada Router in Standalone Mode"](https://support.omadanetworks.com/us/document/13120/) (the ER605 v2), checked 2026-11-19
- WireGuard: ["Quick Start"](https://www.wireguard.com/quickstart/), checked 2026-11-12
- WireGuard: ["wg(8)"](https://git.zx2c4.com/wireguard-tools/plain/src/man/wg.8) (`genpsk`, `PresharedKey` "for post-quantum resistance", `WG_HIDE_KEYS`), the [whitepaper](https://www.wireguard.com/papers/wireguard.pdf) (section 5.2, the preshared key's purpose), checked 2026-12-25
- NetworkManager: ["NEWS"](https://raw.githubusercontent.com/NetworkManager/NetworkManager/main/NEWS) (`nmcli` manages WireGuard peers from 1.56), ["nm-settings-keyfile"](https://networkmanager.dev/docs/api/1.46.0/nm-settings-keyfile.html) (files readable by anyone but root are ignored; secret flag 0), and the 1.46 source (`wireguard-peer.` sections, `preshared-key`, `preshared-key-flags`; hidden files ignored), checked 2026-12-25
- netplan: ["YAML configuration"](https://netplan.readthedocs.io/en/stable/netplan-yaml/) (WireGuard tunnels: `keys` `private`, and each peer's `keys` `public` and `shared`) and ["netplan generate"](https://netplan.readthedocs.io/en/stable/netplan-generate/), checked 2026-12-26
- NetworkManager: ["nmcli reference manual"](https://networkmanager.dev/docs/api/latest/nmcli.html), checked 2026-11-12
- Ubuntu: ["nmcli - command-line tool for controlling NetworkManager"](https://manpages.ubuntu.com/manpages/noble/man1/nmcli.1.html) (Ubuntu 24.04, NetworkManager 1.46: `connection import`), checked 2026-11-22
- TP-Link: ["ER605 User Guide"](https://static.tp-link.com/upload/manual/2024/202407/20240724/1910013755_ER605(UN)_UG.pdf) (revision 2.20.0, 2024: System Tools, Time Settings; Figure 2-2, the first login's **Confirm**, and Figure 2-3, **Log In**; Figure 4-4, **Browse** and **Upgrade**; **Save** for UPnP, Cloud-Based Controller Management and Remote Assistance), checked 2026-12-29
- Cloudflare: ["Use Cloudflare's NTP service"](https://developers.cloudflare.com/time-services/ntp/usage/) (`time.cloudflare.com`, and the addresses `162.159.200.1` and `162.159.200.123`), checked 2026-12-01
