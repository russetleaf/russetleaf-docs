# ADR 1064: Server power: surge protection, without an uninterruptible power supply

- **Status:** Accepted
- **Date:** 2026-12-01
- **Applies to:** russetleaf.dev (the on-premises site)
- **Phase:** 1 (step 1.2). An uninterruptible power supply is [improvement I1-14](../improvements.md).

## Context

The three Talos nodes, the ER605 router, the switch and the internet provider's equipment run from the mains in one place ([ADR 1040](1040-server-network-and-wireguard.md)). ISO/IEC 27001:2022 Annex A controls 7.11 (supporting utilities) and 7.8 (equipment siting and protection), and NIST CSF 2.0's Technology Infrastructure Resilience category (PR.IR), expect the power supply and the risks to it to be considered, not left to chance.

Without battery backup, any interruption reaches every machine at once: a cut, and a flicker of less than a second, the most common power event, both restart the whole cluster and take the site down until it is back. Writes in flight are lost; etcd and MariaDB recover from an unclean stop, and the nodes boot by themselves when power returns. The [disaster recovery plan](../disaster-recovery.md) already treats "all three nodes lose power" as a scenario, and step 7.11 writes and rehearses the cold-start runbook. A surge can also damage the hardware itself. Every device is already plugged into a surge protector.

The options were priced on 2026-12-01 from a web search of retailer listings, which could not be opened to confirm: a 1500 VA line-interactive unit with a pure sine output, such as the CyberPower CP1500PFCLCD or the APC Back-UPS Pro BR1500MS2, appeared at about $220–340, plus a replacement battery every few years. The price is checked again when improvement I1-14 is taken up.

## Decision

- **No uninterruptible power supply for now.** The risk of power events is accepted, and recorded in the [risk register](../../security/risk-register.md) with this ADR as its treatment.
- **Surge protection stays:** every node, the router, the switch and the internet provider's equipment are plugged into a surge protector.
- **Recovery is covered by procedure:** the cold-start runbook (step 7.11) and the disaster recovery plan's power scenario, with the outside uptime check alerting when the site is down ([ADR 1046](1046-incident-response-and-runbook-index.md)).
- **The next option is recorded:** an uninterruptible power supply without automatic shutdown, for the nodes, the router, the switch and the internet provider's equipment, is [improvement I1-14](../improvements.md), with its trigger.

## Alternatives considered

- **An uninterruptible power supply without automatic shutdown** (about $220–340): rides through flickers and short cuts, which are most power events, and adds surge protection. Put off for cost while the site has no users who depend on it; it is the first improvement to take up.
- **An uninterruptible power supply with automatic shutdown:** the same unit, plus Network UPS Tools, through the `nut-client` system extension for Talos (a community-contributed extension providing "the network-ups-tools upsmon service") on the nodes and a NUT server on a machine connected to the unit, so the cluster shuts down cleanly before the battery runs out. More moving parts (an extension in each node's image, a server, the shutdown sequence to test), worth it only if long cuts turn out to be common.
- **A generator, or a second power feed:** far beyond the needs and budget of a single-site project.

## Consequences

- Every power event, however short, restarts the cluster and makes the site unavailable for the minutes the nodes take to boot and the platform to settle; the availability objective ([ADR 1014](1014-availability-levels.md)) absorbs a few such events a year.
- Unclean stops put more weight on etcd snapshots, MariaDB backups and the cold-start runbook being rehearsed.
- No spending now; the decision is cheap to reverse by buying a unit.

## When to revisit

- A power event restarts the cluster without warning, or two do in a quarter (improvement I1-14's trigger).
- An unclean stop loses or corrupts data, or the cluster does not come back by itself.
- The post go-live review of the improvements list (step 9.3), or the site gains users who depend on it.

## References

- Sidero Labs: ["siderolabs/extensions: Talos Linux System Extensions"](https://github.com/siderolabs/extensions) (`nut-client`: "This system extension provides the network-ups-tools upsmon service."), checked 2026-12-01
