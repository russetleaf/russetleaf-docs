# Threat model

The threats to russetleaf.dev at each of its trust boundaries, sorted by the STRIDE categories (spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege), with the mitigation that answers each and the step or ADR that builds it. This first version, written in [Phase 1 step 1.2](../phase-1-russetleaf-dev/plan.md#step-12-security-and-risk-governance), covers the system as designed; each step that adds or changes a trust boundary updates it, and step 8.5 completes it with the evidence of the built system, cross-checked against the eight areas of the Kubernetes threat model ([ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md)). The risks behind these threats, with their scores, are in the [risk register](risk-register.md).

**Status** is **planned** until the step that builds the mitigation is done, then **built**, and **evidenced** once step 8.5 links its evidence.

## Trust boundaries

| ID | Boundary | Who or what crosses it |
|---|---|---|
| B1 | The internet to Cloudflare's edge | Visitors, bots and attackers |
| B2 | Cloudflare to the cluster | Requests through the Cloudflare Tunnel, which the cluster opens outward ([ADR 1044](../phase-1-russetleaf-dev/adr/1044-cilium-gateway-api.md)) |
| B3 | Administrators to the applications and the cluster | The operator signing in to WordPress, Grafana, Argo CD and the Kubernetes API |
| B4 | Workloads inside the cluster | Pods talking to each other and to their node |
| B5 | The cluster to AWS | Workloads reaching S3, Secrets Manager and SES |
| B6 | Code to production | Commits, CI, the container registry and Argo CD |
| B7 | The workstation to everything | The operator's tools, keys and sessions |
| B8 | The server network | The router, the nodes' network and WireGuard ([ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md)) |
| B9 | The backups | Copies leaving the cluster for the backup account and Cloudflare R2 |

## Threats and mitigations

| Boundary | STRIDE | Threat | Mitigation | Built by | Status |
|---|---|---|---|---|---|
| B1 | Spoofing | A look-alike or hijacked domain serves visitors | DNSSEC on russetleaf.dev, security keys on the Cloudflare account | Step 0.1 | Built |
| B1 | Tampering | Traffic altered in transit | TLS everywhere, HSTS | Steps 4.3, 5.2 | Planned |
| B1 | Denial of service | A flood or bot attack takes the site down | Cloudflare's protection and rate limits, the under-attack runbook, CrowdSec ([ADR 1017](../phase-1-russetleaf-dev/adr/1017-intrusion-detection-and-prevention.md)) | Steps 4.3, 7.9, 7.14 | Planned |
| B1 | Elevation of privilege | A web attack on WordPress (a plugin flaw, brute force on the login) | WAF rules for the login and XML-RPC, WPScan, fixes within the deadlines ([ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md)) | Steps 5.1, 5.2, 7.14 | Planned |
| B2 | Spoofing | Traffic reaches the cluster without passing Cloudflare | No inbound ports: the tunnel is opened from inside; its token is a secret, kept in the OpenTofu state and one Kubernetes Secret ([credential leak runbook](../runbooks/credential-leak.md)); the gateway's NodePort answers only on the server network | Step 4.3 | Built |
| B2 | Information disclosure | Internal services exposed through the tunnel | The tunnel publishes only named hostnames and refuses the rest (404); the admin services (`deploy`, `network`) sit behind Cloudflare Access, allowing one address with a one-time PIN, and Argo CD keeps its own sign-in | Steps 4.3, 5.8 | Partly built |
| B3 | Spoofing | An attacker signs in as the operator | Google sign-in (OIDC) with security keys, Cloudflare Access for admin pages ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md), [ADR 1008](../phase-1-russetleaf-dev/adr/1008-google-sign-in-for-admins.md)) | Steps 4.7, 5.8 | Planned |
| B3 | Repudiation | Admin actions cannot be traced | Kubernetes audit logs and application logs in Loki, Argo CD's history, the incident thread ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) | Steps 4.6, 7.15 | Planned |
| B3 | Elevation of privilege | A session gains more than it needs | Least-privilege cluster roles, no standing cluster-admin ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md)) | Step 4.7 | Planned |
| B4 | Tampering | A compromised container changes its image or the node | Read-only root filesystems, non-root users, Pod Security, Kyverno policies ([ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md)) | Steps 5.1, 6.1 | Planned |
| B4 | Information disclosure | A pod reads another's traffic or data | Default-deny network policies, pod-to-pod encryption between nodes with Cilium's WireGuard ([ADR 1027](../phase-1-russetleaf-dev/adr/1027-cilium-cni.md)) | Steps 2.2, 6.3 | Partly built (step 2.2: WireGuard) |
| B4 | Elevation of privilege | A pod reaches a node's Talos API, `trustd` or etcd | The Talos host firewall, default `block`, admitting the pod subnet only on 6443 and 10250; a Cilium cluster-wide policy denying every pod's egress to the nodes on 50000, 50001 and 2379–2380, since a pod reaches another node with that node's address; the services' own mutual TLS ([step 2.2 spec](../specs/phase-1/2.2-talos-cluster.md), decision 5) | Step 2.2 | Built |
| B4 | Elevation of privilege | A container escapes to the node | Talos's minimal, read-only system, gVisor for untrusted workloads, seccomp, Falco detection ([ADR 1009](../phase-1-russetleaf-dev/adr/1009-gvisor-sandboxing.md), [ADR 1015](../phase-1-russetleaf-dev/adr/1015-process-allow-listing.md)) | Steps 2.2, 6.5, 7.1, 7.7 | Partly built (step 2.2: Talos, the runtime's default seccomp profile, the PID limit, and the gVisor extension on every node) |
| B5 | Spoofing | Stolen AWS credentials used from outside | Scoped credentials from Secrets Manager, then keyless access ([ADR 1050](../phase-1-russetleaf-dev/adr/1050-secrets-manager-and-external-secrets.md)); GuardDuty findings | Steps 2.0b, 4.2, 9.1 | Planned |
| B5 | Information disclosure | Media or secrets read from AWS | Private buckets with encryption, least-privilege IAM policies ([ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md)) | Steps 2.3, 4.2 | Planned |
| B6 | Tampering | A malicious change, dependency or image reaches production | Protected `main` with required checks, signed commits, signed images verified at admission, pinned actions and dependencies ([ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)) | Steps 1.1, 5.1, 6.1 | Partly built (step 1.1) |
| B6 | Elevation of privilege | A workflow gains write access or deploy rights it should not have | Read-only workflow token by default, the Actions allow-list, short-lived OIDC credentials for AWS ([ADR 1030](../phase-1-russetleaf-dev/adr/1030-github-actions-ci.md)), trust bound to the organization's and repository's IDs, the apply role only through the protected `apply` environment, and the plan and audit roles on `main` only for their named workflows ([step 2.1 spec](../specs/phase-1/2.1-opentofu-bootstrap.md)). Accepted: any branch pushed to `russetleaf-infra` runs its own workflow code with the plan role, which reads the state passphrase; acceptable while the operator alone can push, revisited when anyone else gets push access | Steps 1.1, 2.1, 2.4 | Partly built (step 1.1) |
| B7 | Spoofing | The operator's keys are used by someone else | Security keys for SSH and `sudo`, a passphrase on the signing key, full-disk encryption ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md)) | Step 0.1 | Built |
| B7 | Elevation of privilege | Malware on the workstation reaches the accounts | Signed software sources, automatic updates, ClamAV, no secrets in files ([security policy](policy.md)) | Steps 0.1, 1.2 | Partly built |
| B8 | Spoofing | A device on the home network reaches the nodes | A separate server network with firewall rules; remote access only over WireGuard ([ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md)); each node's host firewall admits the Kubernetes API and the Talos API only from the server network and WireGuard ([step 2.2 spec](../specs/phase-1/2.2-talos-cluster.md)) | Steps 0.3, 2.2 | Built |
| B8 | Tampering | A node boots a modified system, or its disk is read after theft | UEFI Secure Boot trusting only the images signed by Sidero Labs, and system and data partitions encrypted with keys sealed to the TPM and enrolled only with Secure Boot on ([ADR 1067](../phase-1-russetleaf-dev/adr/1067-talos-secure-boot-keys.md), [ADR 1032](../phase-1-russetleaf-dev/adr/1032-defense-in-depth.md)) | Step 2.2 | Built |
| B8 | Tampering | The router or a node's management is changed | Security keys on accounts, Talos managed only through its authenticated API, reachable only from the server network and WireGuard, and each node's firmware setup and one-time boot menu behind its administrator password | Steps 0.3, 2.2 | Built |
| B9 | Tampering | Backups deleted or encrypted by an attacker | Object lock, copies in a separate account and at another provider ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)) | Steps 2.0, 2.5, 4.5 | Planned |
| B9 | Information disclosure | A backup copy is read | Encryption with KMS, and GPG for the copies outside AWS | Steps 2.5, 4.5 | Planned |
