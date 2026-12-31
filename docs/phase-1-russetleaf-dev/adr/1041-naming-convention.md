# ADR 1041: Naming convention for hosts, nodes and clusters

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** physical machines, network devices, Kubernetes nodes and clusters, on premises and in AWS
- **Phase:** 1 (the on-premises environment). Phase 3 applies it to the EKS cluster, its node groups and EC2 instances.

> **Update ([decision log](../plan.md#decision-log), 2026-11-19):** the self-hosted site's code is **`onprem`** (on-premises), replacing `home`, so names say nothing about where the hardware is housed: `rl-onprem-cp01` and the cluster `rl-onprem`. Local names use `.internal` instead of `home.arpa`. No name had yet been applied to a device or account.

> **Update ([decision log](../plan.md#decision-log), 2026-12-07):** **Google Workspace groups** are named by their address: a group's name is the part of its email before the `@`, in lower case with words joined by hyphens (`russetleaf-backup` for `russetleaf-backup@russetleaf.dev`), and its Gmail label is the same name, nested under `AWS` for an AWS account's group ([Google Workspace setup guide, Part 4](../setup/google-workspace.md#part-4-groups)).

> **Update ([decision log](../plan.md#decision-log), 2026-12-09):** everything else the project names follows the [naming standard](../../standards/naming.md) ([ADR 1065](1065-naming-standard.md)), which uses this ADR's project code and site codes: `russetleaf-` for the top-level containers and identities (accounts, repos, Google groups), `rl-` for everything inside them, as for the machines here. This ADR stays the decision for machines, nodes and clusters.

> **Update (2026-12-29):** Talos v1.15.0 was released on 2026-12-23 ([Talos: Release v1.15.0](https://github.com/siderolabs/talos/releases/tag/v1.15.0)); the references below cite the v1.12 documentation, where `HostnameConfig` was introduced. They are read again against the v1.15 documentation when the nodes move to 1.15; no section of the release notes is about `HostnameConfig`.

## Context

The design referred to the on-premises servers as "box 1", "box 2" and "box 3", which is not how they appear anywhere real: in Talos, Kubernetes, DHCP, monitoring labels or the physical machines. The on-premises environment is about to be built (Phase 1 step 2.2), and names become hard to change once they are in certificates, node objects, dashboards and runbooks. The convention also has to work for future machines and for cloud nodes, whose names AWS assigns.

## Decision

**Format:** `<project>-<site>-<role><nn>`, for example `rl-onprem-cp03`.

| Part | Meaning | Values |
|---|---|---|
| `project` | The project | `rl` (RussetLeaf) |
| `site` | Where the machine runs: a physical location, or a cloud region | `onprem` (the on-premises environment: hardware the project runs itself, wherever it is housed); `use1` (AWS `us-east-1`), `usw2` (`us-west-2`) |
| `role` | What kind of machine it is, not what it runs | `cp` (Kubernetes node running the control plane; on premises it also runs workloads), `wk` (worker-only node), `gpu` (GPU worker), `rt` (router or firewall), `sw` (switch), `nas` (storage), `ws` (workstation) |
| `nn` | Two-digit sequence per site and role | `01`, `02` and so on, in the order machines join; **never reused** |

**Rules:**

- Lowercase letters, digits and hyphens only; at most 63 characters (a valid DNS label). Names here are 14–17 characters.
- **No hardware, workload or person names.** The name says what kind of machine it is, not what runs on it: workload placement uses Kubernetes labels (for example, `role=main`, `workload=llm`), so a node keeps its name when its job changes (as `rl-onprem-cp02` does when it becomes the LLM node in Phase 2).
- **A replacement gets a new number.** If `rl-onprem-cp02` fails and is replaced, the new machine is `rl-onprem-cp04`; old names in logs, alerts and postmortems keep pointing at the old machine.
- **The inventory is the source of truth** for hardware, addresses and roles: the Phase 1 design's [On-premises hardware](../design.md#on-premises-hardware) table.
- **Physical labels:** each machine carries a printed label with its hostname.
- **Bitwarden items** for a machine are named `<hostname> - <purpose>`, for example `rl-onprem-cp01 - firmware administrator` or `rl-onprem-ws01 - login`, so a replacement machine's items never mix with the old one's.
- **Local name resolution (optional):** under `.internal`, the top-level domain ICANN reserved in 2024 for private networks, for example, `rl-onprem-cp01.internal` on the router's DNS. Internal names are never published in public DNS.

**Clusters** follow the same idea, without the role and number: **`rl-onprem`** (the Talos cluster) and **`rl-use1`** (the EKS cluster). The cluster name is also the kubeconfig context and the `cluster` label on metrics and logs. Local test clusters are `kind-ci` (kind adds the `kind-` prefix) and `rl-local` (Talos in Docker).

**The on-premises environment today:**

| Hostname | Machine | Address |
|---|---|---|
| `rl-onprem-cp01` | Lenovo ThinkCentre M710q Tiny (i5-6400T, 8 GB) | `10.10.0.11` |
| `rl-onprem-cp02` | Dell OptiPlex 3050 Micro (i5-6500T, 8 GB) | `10.10.0.12` |
| `rl-onprem-cp03` | Dell OptiPlex 5060 Micro (i5-8500T, 16 GB) | `10.10.0.13` |
| `rl-onprem-rt01` | TP-Link ER605 v2 | `10.10.0.1` |
| `rl-onprem-sw01` | TP-Link TL-SG105 (5-port gigabit, unmanaged) | — |
| `rl-onprem-ws01` | Dell OptiPlex 9020 (the operator's Ubuntu workstation) | Main network (DHCP); reaches the server network over WireGuard |

The numbers follow the order the machines joined. Of the two 8 GB machines, the faster CPU (the OptiPlex 3050's i5-6500T) is `rl-onprem-cp02`, the node that runs the model in Phase 2.

**Cloud nodes (Phase 3):** EKS sets each node's Kubernetes name from its EC2 instance, so node names do not follow this convention. Use **resource-based names** (the instance ID, for example, `i-0abc123def4567890.ec2.internal`) rather than IP-based ones, so a name never refers to a different node later. The convention applies where the project chooses the name: the EKS cluster (`rl-use1`), the managed node group (`rl-use1-sys`), the Karpenter NodePools (`general`, and `web` for WordPress since the Phase 3 step 1.4 spec's decision 2), and the EC2 **`Name` tag** set through each node class (`rl-use1-wk`, and `rl-use1-web` for the `web` pool), alongside the existing `Project`, `Site` and `Env` tags.

**When names are applied:**

- **Phase 1 step 0.3 (Nov 3–4):** the router is named `rl-onprem-rt01`; address reservations for the nodes are created under their hostnames; hostname labels go on the machines.
- **Workstation:** named when Ubuntu is installed, on the installer's **Account** screen ([workstation install setup guide](../setup/workstation-install.md)).
- **Phase 1 step 2.2 (Nov 5):** each node's hostname is set in its Talos machine config (a `HostnameConfig` document since Talos 1.12; `machine.network.hostname` before), which also becomes its Kubernetes node name; the cluster is named `rl-onprem`.
- **Phase 3 steps 1.4 and 2.3:** the EKS cluster, node group, NodePools and `Name` tags.

## Alternatives considered

- **Keep "box 1–3":** fine in planning, but it exists nowhere in the real system.
- **Themed names** (for example, trees or planets): memorable, but carry no information and do not scale to cloud resources.
- **Names describing hardware or workload** (for example, `rl-dell-16g`, `rl-llm-01`): stale as soon as hardware is replaced or the workload moves.
- **A longer project prefix** (`russetleaf-onprem-cp01`): clearer to outsiders, but longer in every command, dashboard and alert; the prefix is defined here once.
- **Forcing EKS node names to the convention:** possible only with custom bootstrapping that EKS and Karpenter do not support well; tags and node group names give the same traceability.

## Consequences

- One name for each machine everywhere: Talos, Kubernetes, the router, metrics and logs, runbooks and the label on the case.
- The documents use hostnames instead of "box 1–3".
- Cloud nodes stay traceable through tags and node group names, even though their Kubernetes names come from AWS.

## When to revisit

- A second on-premises site, or more clusters per site: add a cluster identifier to the format (for example, `rl-onprem-k2-cp01`).
- More device types join the on-premises environment: extend the role list here before naming them.

## Open items

- Phase 1 step 0.3: the router's name and the address reservations; step 2.2: the node hostnames and the cluster name.
- Phase 3 steps 1.4 and 2.3: the EKS cluster, node group, NodePools and `Name` tags.

## References

- AWS: ["Hostname types"](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/hostname-types.html) (the resource name, `i-0123456789abcdef.ec2.internal`, against the IP name), checked 2026-12-27
- ICANN: ["Approved Resolutions | Special Meeting of the ICANN Board | 29 July 2024"](https://www.icann.org/en/board-activities-and-meetings/materials/approved-resolutions-special-meeting-of-the-icann-board-29-07-2024-en) ("the Board reserves .INTERNAL from delegation in the DNS root zone permanently"), checked 2026-12-27
- Kubernetes: ["Object Names and IDs"](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/) (DNS label names "contain at most 63 characters"), checked 2026-12-27
- Sidero Labs: ["HostnameConfig"](https://docs.siderolabs.com/talos/v1.12/reference/configuration/network/hostnameconfig), checked 2026-12-27
- Sidero Labs: ["What's New in Talos 1.12.0"](https://docs.siderolabs.com/talos/v1.12/getting-started/what%27s-new-in-talos) (`hostname` in `.machine.network` "replaced by HostnameConfig"), checked 2026-12-27
