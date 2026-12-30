# ADR 1040: Server network behind its own router, reached over WireGuard

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** the main network, the three Talos nodes and the workstation
- **Phase:** 1

> **Update ([decision log](../plan.md#decision-log), 2026-11-20):** the network behind the ER605 is called **the server network** (it was "the lab network"), and the workstation's WireGuard tunnel is **`rl-mgmt`**; the decision is unchanged.

> **Update ([decision log](../plan.md#decision-log), 2026-11-22):** the ER605 reaches the ISP router through powerline adapters, not a Wi-Fi range extender: the extender replaced the ER605's MAC address with its own, so the ISP router could not reserve the ER605's WAN address.

> **Update ([project review](../../reviews/project-review-2026-12-27.md), 2026-12-27, finding `3d`):** "Grafana, Argo CD and Hubble UI stay behind Cloudflare Access", under the Decision, holds for requests from the internet only. A device on the server network or a WireGuard client can send a request with an admin hostname straight to the gateway's NodePort, which Cloudflare Access never sees; the review reached Hubble UI this way from a pod. Grafana and Argo CD keep their own sign-in; Hubble UI has none. Step 6.3's policy admitting ingress to the gateway from cloudflared only closes the path ([step 6.3 spec](../../specs/phase-1/6.3-network-policies.md); [ADR 1035](1035-platform-security.md)'s Update of 2026-12-27; [risk register](../../security/risk-register.md), R26).

> **Update ([project review](../../reviews/project-review-2026-12-27.md), 2026-12-28, finding `3b`):** "the ER605's NAT keeps devices on the main network out", under the Decision, rested the separation in that direction on NAT, which NIST SP 800-41 calls "a routing technology" rather than a firewall technology, and the old test, from a device with no route to the server network, could not fail. The [server network setup guide](../setup/server-network.md#part-3-the-firewall-and-remote-access) now adds a second access-control rule, `rl_onprem_main_to_servers_deny`, in the **[WAN1] IN** direction, from the main network to the server network, with a test that sends pings over a temporary static route and watches for them on the server network. The rule is pending the operator ([step 0.3 spec](../../specs/phase-1/0.3-network-segmentation.md#decisions), decision 1). The decision is otherwise unchanged; until the operator applies the rule to the router, the separation in that direction is as before.

## Context

[ADR 1032](1032-defense-in-depth.md) requires the cluster to be separated from devices on the main network. The main network is the internet service provider's router (the **ISP router**; here a Spectrum SAX1V1K), a pair of powerline adapters (TP-Link TL-PA4010, AV600) carrying a wired link from the ISP router to the server room over the electrical wiring, and an unmanaged switch (a TP-Link TL-SG105) connecting the servers. None of these can create VLANs or isolate wired devices, and the ISP router does not allow custom routes. The workstation is on the main network's Wi-Fi and must stay there.

The decision is needed before Talos is installed: the nodes' addresses and the cluster's virtual IP are written into the Talos configuration and certificates, so moving the cluster to another subnet later means re-addressing or rebuilding it.

## Decision

- **A TP-Link ER605 (v2) router in front of the servers:** WAN port to the server-room powerline adapter (so the ISP router sees the ER605's own MAC address), LAN port to the switch. The server network is its own subnet, **`10.10.0.0/24`**: gateway `10.10.0.1`, cluster virtual IP `10.10.0.10`, the three nodes at `10.10.0.11`–`.13`.
- **Isolation:** an access-control rule on the ER605 lets the server network reach the internet but **not `192.168.1.0/24`**; the ER605's NAT keeps devices on the main network out; no port forwards anywhere (the Cloudflare Tunnel is outbound-only).
- **Workstation access over WireGuard:** the ER605's WireGuard server (clients `10.10.99.0/24`) listens on its WAN address on the main network, so the workstation connects from the main network's Wi-Fi with **no port forwarding on the ISP router**. The client profile is a **split tunnel** (only `10.10.0.0/24`). The Talos host firewall allows the Kubernetes and Talos APIs only from the server subnet and the WireGuard clients.
- **The admin tools do not need the VPN:** Grafana, Argo CD and Hubble UI stay behind Cloudflare Access.
- The ER605 runs in standalone mode, with a DHCP reservation for its WAN address on the ISP router; its admin login and configuration backup go in the break-glass kit ([ADR 1018](1018-disaster-recovery.md)).

## Alternatives considered

- **VLANs** (a VLAN-capable router and a managed switch, for example, UniFi or an OPNsense mini PC): the textbook approach, but more equipment and configuration than one isolated segment needs.
- **No separation (deferred):** relies on the Talos firewall and Cilium's default-deny egress policies, which already stop pods reaching devices on the main network, but leaves a compromised node or broadly permitted platform component able to reach them; and re-addressing later is costly.
- **Routing the server subnet without NAT:** would let devices on the main network reach the servers directly, but needs a static route on the ISP router, which it does not support.
- **Other routers with WireGuard** (for example, GL.iNet, MikroTik): equally suitable; the ER605 v2 supports WireGuard, firewall rules and multiple subnets at low cost.

## Consequences

- Devices on the main network and the cluster cannot reach each other; `kubectl` and `talosctl` work only over the tunnel.
- The tunnel works only on site (it is not exposed to the internet), which is enough for this project.
- One more device to keep updated and backed up; double NAT for the cluster's outbound traffic (no effect on the Cloudflare Tunnel).
- The powerline adapters' Ethernet ports are **10/100 Mbps**, so the cluster's internet connection is limited to 100 Mbps, less in practice, depending on the electrical wiring; traffic between the nodes stays on the switch at 1 Gbps. A faster uplink is in the [improvements list](../improvements.md) (I1-10).

## When to revisit

- Remote access from off site is needed: consider Cloudflare Access for the APIs, or a port forward for WireGuard.
- More segments are needed (for example, separating staging, or IoT devices): move to VLANs with a managed switch.

## Open items

- Phase 1 step 0.3: set up the ER605, the firewall rule and WireGuard; step 2.2: the addresses, the virtual IP and the Talos firewall.

## References

- Omada by TP-Link: ["ER605 | Omada Gigabit VPN Gateway"](https://www.omadanetworks.com/us/business-networking/omada-router-wired-router/er605/) (WireGuard VPN, access control lists and multiple subnets on the V2 hardware), checked 2026-12-27
- Omada by TP-Link: ["How to Configure WireGuard VPN on Omada Router in Standalone Mode"](https://support.omadanetworks.com/us/document/13120/) (the ER605 v2's WireGuard server), checked 2026-12-27
- TP-Link: ["TL-PA4010 KIT | AV600 Powerline Starter Kit"](https://www.tp-link.com/us/home-networking/powerline/tl-pa4010-kit/) (one 10/100 Mbps Ethernet port), checked 2026-12-27
- TP-Link: ["TL-SG105 | 5-Port 10/100/1000Mbps Desktop Switch"](https://www.tp-link.com/uk/business-networking/unmanaged-switch/tl-sg105/) (an unmanaged switch: "Plug and play, no configuration needed"), checked 2026-12-27
