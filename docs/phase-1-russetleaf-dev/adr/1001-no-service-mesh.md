# ADR 1001: No service mesh (Istio not used)

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** both sites
- **Phase:** 1. Later: Phase 3 tries Istio ambient mode on EKS during a demo.

> **Update (2026-12-29, ADR review):** the **When to revisit** trigger "More memory on the on-premises nodes (for example, 16 GB), making Istio ambient mode affordable" is met: `rl-onprem-cp03` has 16 GB ([ADR 1020](1020-three-node-ha-onprem-cluster.md)). Whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out; until it is answered, the decision below stands. The Istio figures under References come from Istio 1.24's test, on a page now at 1.32.2.

## Context

Service meshes such as Istio are common in larger production Kubernetes environments. They add mutual TLS (mTLS) between services, layer-7 authorization, traffic shifting, retries and timeouts, and per-service request metrics.

This project has about four services that talk to each other: WordPress, the post-summarizer, the LiteLLM gateway and the llama.cpp model server. *[Original two-node state; see [ADR 1020](1020-three-node-ha-onprem-cluster.md).]* The on-premises environment runs on two nodes with 8 GB of RAM each, and `rl-onprem-cp01` already uses about 6–7 GB. (With [ADR 1020](1020-three-node-ha-onprem-cluster.md)'s third node, memory is less tight, but a mesh's benefits are still small for about four services, so the decision stands.) Both clusters run Cilium, which provides network policies, Hubble flow visibility and optional transparent encryption.

## Decision

Do not run a service mesh. Cover a mesh's benefits with tools already in the design:

| What a mesh would add | How this design covers it |
|---|---|
| mTLS between services | Cilium **WireGuard** transparent encryption for pod traffic between nodes, plus TLS on every sensitive connection (WordPress → database, everything → AWS APIs, CloudFront → ALB) |
| Layer-7 authorization | **CiliumNetworkPolicies** with layer-7 rules (for example, the summarizer may only call WordPress's REST API) |
| Traffic shifting for canaries | **Argo Rollouts** through the Cilium Gateway ([ADR 1044](1044-cilium-gateway-api.md)) and the ALB for code; the **LiteLLM gateway's** canary split for models |
| Retries, timeouts, circuit breaking | The **SQS** queue with retries and a dead-letter queue; LiteLLM's retries and fallbacks |
| Per-service request metrics | **Hubble** HTTP metrics, ingress and ALB metrics, and the apps' own **OpenTelemetry** metrics |

## Alternatives considered

- **Istio, sidecar mode:** a proxy in every pod (roughly 50–100 MB each) plus `istiod` (~300–500 MB). Did not fit `rl-onprem-cp01`'s memory on the original two-node cluster; still a large share of the three-node cluster's memory ([ADR 1020](1020-three-node-ha-onprem-cluster.md)).
- **Istio, ambient mode:** no per-pod proxies; a small proxy per node plus optional layer-7 "waypoint" proxies. Much lighter, but still a few hundred MB, a second policy system overlapping Cilium's, specific settings to run alongside Cilium, and more to upgrade and debug.
- **Amazon VPC Lattice:** service-to-service networking across VPCs and accounts, with discovery, authentication policies and routing, without sidecars; suited to many teams' services spread over accounts, while aws.russetleaf.dev is one cluster in one VPC, where Cilium already handles service traffic, policies and visibility, and it does not cover the on-premises cluster.
- **Linkerd:** lighter than Istio, but the same overlap with Cilium and the same small benefit at this scale.
- **Cilium's own mutual authentication:** not used, as it adds little over WireGuard plus layer-7 policies for four services.

## Consequences

- Simpler operations: one networking and policy system (Cilium) on both clusters.
- Memory stays available for the actual workloads on `rl-onprem-cp01`.
- Not covered: **per-connection service identity checks** (every call proving which service it comes from). Network policies restrict *who can connect* by labels, and encryption protects traffic in transit, but neither proves service identity cryptographically on each request.

## When to revisit

- Many more services calling each other (roughly ten or more), where per-service retries, timeouts and metrics become hard to manage without a mesh.
- A requirement (for example, compliance) to verify service identity on every connection.
- Traffic between several clusters that needs consistent identity and encryption.
- More memory on the on-premises nodes (for example, 16 GB), making Istio ambient mode affordable.

## Pending revisit (2026-12-29)

**Decision 1 of 1: does "no service mesh" stand now that a node has 16 GB?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** The trigger "More memory on the on-premises nodes (for example, 16 GB)" is met by `rl-onprem-cp03`; the other two nodes keep 8 GB, and the design budgets about 11–14 GB of `rl-onprem-cp03`'s 16 GB before any mesh. Istio's ambient mode needs a per-node proxy on every node, so it also runs on the 8 GB nodes. The other triggers (ten or more services, a service-identity requirement, traffic between clusters) are not met: the project still has about four services that call each other. Judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:**

- NIST SP 800-53 Rev. 5, SC-8 and SC-8(1) ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-8/), read 2026-12-29): "Protect the [Assignment (one or more): confidentiality, integrity] of transmitted information." and "Implement cryptographic mechanisms to [Assignment (one or more): prevent unauthorized disclosure of information, detect changes to information] during transmission." Cilium's WireGuard encryption meets both without a mesh; neither asks for per-request service identity.
- Istio, [Performance and Scalability](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/), read 2026-12-29, "Performance summary for Istio 1.24" (the page's footer reads "Version Istio 1.32.2"): a sidecar "consumes about 0.20 vCPU and 60 MB of memory", the per-node proxy "consumes about 0.06 vCPU and 12 MB of memory", and a waypoint "consumes about 0.25 vCPU and 60 MB of memory"; no fixed figure is given for `istiod`.

**Options:**

- **A: the decision stands;** memory is no longer the main obstacle, and the reason that remains is the small benefit for about four services and the overlap with Cilium. Step 6.4's optional local experiment stays the place to measure ambient mode. What gets built: this ADR's Context reworded so the decision rests on benefit, not memory. Cost: about 0.25 hours, $0. Risk: per-request service identity stays uncovered (Consequences). Work later: none. Departure: none.
- **B: Istio ambient mode on the on-premises cluster.** What gets built: a new plan step (about 16–24 hours) for `istiod`, the per-node proxies and waypoints alongside Cilium, the policies moved or duplicated, and the threat model and statement of applicability updated. Cost: the hours, $0, and a few hundred MB across the nodes. Risk: two policy systems that can disagree, and a component on the data path of every service to upgrade and debug. Work later: Istio upgrades. Departure: from the plan (new scope).

**Recommendation: A.** SC-8 and SC-8(1) are met by Cilium's WireGuard encryption, the triggers that measure benefit (service count, identity requirements, several clusters) are not met, and Istio's own figures are from an older release than the one that would be installed, so step 6.4's measurement is the better ground for any later change.

## Open items

- **EKS WireGuard support:** confirm whether Cilium's WireGuard encryption is supported in chaining mode with the VPC CNI for the Cilium version installed (Phase 3 step 1.4). If not, record it here; application-level TLS then covers encryption in transit on EKS.
- **Optional Istio ambient experiments:** if run, add the findings (memory used, latency added, setup issues with Cilium, what it added) from the local kind experiment (Phase 1 step 6.4) and the EKS experiment (Phase 3 step 4.3).

## References

- AWS: ["What is Amazon VPC Lattice?"](https://docs.aws.amazon.com/vpc-lattice/latest/ug/what-is-vpc-lattice.html) ("You can use VPC Lattice with a single virtual private cloud (VPC) or across multiple VPCs from one or more accounts."), checked 2026-12-27
- Cilium: ["AWS VPC CNI plugin"](https://docs.cilium.io/en/stable/installation/cni-chaining-aws-cni/) ("Some advanced Cilium features may be limited when chaining with other CNI plugins", with its other transparent encryption mode as the example; WireGuard is not named, which is the open item above), checked 2026-12-27
- Cilium: ["Network Observability with Hubble"](https://docs.cilium.io/en/stable/observability/hubble/), checked 2026-12-27
- Cilium: ["Overview of Network Policy"](https://docs.cilium.io/en/stable/security/policy/index.html) (layer 7 and DNS-based policies), checked 2026-12-27
- Cilium: ["WireGuard Transparent Encryption"](https://docs.cilium.io/en/stable/security/network/encryption-wireguard/), checked 2026-12-27
- NIST: ["SC-8: Transmission Confidentiality and Integrity"](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-8/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
- Istio: ["Overview"](https://istio.io/latest/docs/ambient/overview/) (ambient mode: "a per-node Layer 4 (L4) proxy" and "optionally a per-namespace Layer 7 (L7) proxy"), checked 2026-12-27
- Istio: ["Performance and Scalability"](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/) (a sidecar "consumes about 0.20 vCPU and 60 MB of memory", the per-node proxy about 12 MB and a waypoint about 60 MB; no fixed figure for `istiod`, whose needs grow with the configuration; the figures come from the page's "Performance summary for Istio 1.24", on a page whose footer reads "Version Istio 1.32.2", so they are not measurements of the current release), checked 2026-12-29
