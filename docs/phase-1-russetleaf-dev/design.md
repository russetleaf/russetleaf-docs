# Phase 1 design: russetleaf.dev on Talos

**Phase 1** builds **russetleaf.dev**: a production-grade WordPress site running 24/7 on a three-node, highly available Talos Kubernetes cluster on premises, published through Cloudflare, using real AWS services where they are cheap (S3, Secrets Manager, SES) inside an AWS Organization built on the Security Reference Architecture. It is a complete project on its own.

- **Build plan:** [`plan.md`](plan.md)
- **Decisions:** this phase's ADRs, in the `adr/` folder and listed in the [overview's index](../overview.md#architecture-decision-records)
- **Shared design** (the phases, defense in depth, threat model, compliance, repositories, effort): [`../overview.md`](../overview.md)
- **Later phases:** [Phase 2: AI summaries and MLOps](../phase-2-ai-mlops/design.md) and [Phase 3: aws.russetleaf.dev on EKS](../phase-3-aws-russetleaf-dev/design.md), both optional

Where a shared design choice gains AI components in Phase 2 or differs on aws.russetleaf.dev in Phase 3, this document says so in a short note; the details are in that phase's design.

## Architecture

Diagrams follow the [C4 model](https://c4model.com/): a **system context** view (who and what the system talks to), then a **container** view (the main running parts and how they connect).

### System context

```mermaid
flowchart LR
  visitor(["Visitor"])
  admin(["Admin or editor"])
  op(["Operator"])
  site["russetleaf.dev<br/>WordPress platform on Talos"]
  cf["Cloudflare<br/>DNS, CDN, WAF, Tunnel, Access"]
  aws["AWS<br/>Organization, S3, Secrets Manager,<br/>SES, security services"]
  gh["GitHub<br/>repos, Actions, GHCR"]
  google["Google<br/>sign-in (OIDC)"]
  slack["Slack<br/>alerts and notifications"]
  visitor -->|HTTPS| cf --> site
  admin -->|"Google sign-in"| cf
  op -->|"kubectl, talosctl via Dex"| site
  site -->|"media, secrets, email, backups"| aws
  gh -->|"signed images, Git (Argo CD pulls)"| site
  site --> google
  site -->|alerts| slack
```

### Containers

```mermaid
flowchart TB
  subgraph edge["Cloudflare"]
    dns["DNS, CDN, WAF, TLS"] --> access["Access (admin paths, tools)"]
    tunnel["Tunnel (outbound-only from the on-premises cluster)"]
  end
  subgraph servers["Server network 10.10.0.0/24 behind the ER605 router: Talos cluster, three control-plane nodes"]
    cfd["cloudflared"] --> ingress["Cilium Gateway<br/>(Gateway API)"]
    ingress --> wp["WordPress pods<br/>(rl-onprem-cp03 and rl-onprem-cp01, Argo Rollouts canaries)"]
    wp --> db[("MariaDB<br/>primary rl-onprem-cp03, replica rl-onprem-cp01")]
    wp --> cache[("Valkey")]
    argo["Argo CD"] -.->|syncs| wp
    plat["Platform: Cilium, Kyverno, cert-manager,<br/>External Secrets, Dex, Falco, Trivy Operator"]
    obs["Prometheus, Grafana, Alertmanager,<br/>Loki, Tempo, Hubble"]
    runners["CI runners (ARC) and staging runs<br/>on rl-onprem-cp02; rl-onprem-cp02 becomes the LLM node in Phase 2"]
  end
  subgraph aws["AWS (russetleaf-onprem and security accounts)"]
    s3[("S3: media, backups,<br/>logs, traces")]
    sm["Secrets Manager"]
    ses["SES"]
    backup[("Backup and Log Archive<br/>accounts: Object Lock copies")]
  end
  dns --> tunnel --> cfd
  wp -->|"uploads"| s3
  wp --> ses
  db -->|"backups every 6 hours"| s3
  plat -->|"External Secrets"| sm
  s3 -.->|replication| backup
  obs -->|alerts| slack["Slack"]
  github["GitHub: Git and GHCR"] -->|"manifests, signed images"| argo
```

## AWS account structure and best practices (Security Reference Architecture)

The AWS side follows the **AWS Security Reference Architecture (SRA)**: separate accounts for management, security tools, logs, backups, shared infrastructure and each workload, organization-wide guardrails, and centralized security services. The reasoning is recorded in [ADR 1019](adr/1019-aws-multi-account-sra.md).

### Accounts and organizational units (OUs)

| Account | OU | Purpose |
|---|---|---|
| **Management** (dedicated, new) | Root | Only AWS Organizations, IAM Identity Center, consolidated billing (budgets, cost allocation tags), SCPs and tag policies. **No workloads, no OpenTofu state.** |
| **Security Tooling** | Security | **Delegated administrator** for CloudTrail, GuardDuty, Security Hub, IAM Access Analyzer and AWS Config aggregation (and Inspector, if used); findings routed to Slack from here |
| **Log Archive** | Security | The **organization CloudTrail trail**, Config history and VPC flow logs, in S3 buckets with KMS encryption, **Object Lock** on the trail's (AWS Config cannot deliver to a bucket with Object Lock default retention) |
| **Backup** | Infrastructure | The cross-region, immutable data copies (database backups, media, OpenTofu state, repo mirrors) from [ADR 1018](adr/1018-disaster-recovery.md) |
| **russetleaf-shared-services** | Infrastructure | The **Shared Services account** of the SRA: **OpenTofu state** and its passphrase; nothing else runs here. Each account CI deploys to or audits has its own GitHub OIDC provider and roles, since a role can trust only a provider in its own account |
| **russetleaf-onprem** | Workloads | The AWS resources russetleaf.dev uses (S3, Secrets Manager, SES; SQS and Bedrock from Phase 2); a **new account** created by the Organization |
| **russetleaf-aws** | Workloads | aws.russetleaf.dev: the always-on edge (`envs/aws-edge`) and the demo stack (`envs/aws`). **Created in Phase 3.** |
| **Policy test** | Policy Staging | An empty account where new SCPs and RCPs are attached and tested before they reach the real OUs |
| *(none)* | Suspended | Normally empty; a **deny-all SCP**. Moving a compromised account here is the first containment step |

The OUs follow the Security Reference Architecture (SRA): its Security OU holds its two security accounts, Security Tooling and Log Archive, and its Infrastructure OU, which AWS's multi-account guide describes as holding "core infrastructure and networking services and resources that are shared across the organization" and where it places a Backup account, holds Backup and russetleaf-shared-services, the Shared Services account of the SRA ("hosting and managing centralized IT services and resources that are shared across multiple other AWS accounts"), which holds the OpenTofu state of the `russetleaf-infra` repo and its passphrase; Policy Staging and Suspended are the guide's procedural OUs ([ADR 1019](adr/1019-aws-multi-account-sra.md)). Separate workload accounts limit how far a compromise can spread, and give each site its own costs, quotas and limits. Accounts are free. All of it is managed by OpenTofu in `russetleaf-infra/envs/org/` (Organization, OUs, accounts, SCPs, RCPs, declarative policies, Identity Center, tag, AI services opt-out and chat applications policies) and `russetleaf-infra/envs/security/` (the security services), applied from the workstation with management-account and Security Tooling access.

**Cross-account access the design needs** (each a narrow, explicit grant): the aws.russetleaf.dev seed Job reads russetleaf.dev's backup and media buckets (bucket policies in `russetleaf-onprem`); every account's backup-bound buckets replicate into the Backup account; CI roles in each account read and write OpenTofu state in `russetleaf-shared-services`.

### Organization-wide guardrails

- **Service control policies (SCPs)** on the OUs:
    - deny leaving the Organization
    - deny disabling or modifying CloudTrail, GuardDuty, Config, Security Hub and Access Analyzer
    - allow only **`us-east-1`** and **`us-west-2`** (global services such as IAM, CloudFront, Route 53 excepted)
    - deny actions by member accounts' root users, except root sessions from the management account (centralized root access)
    - deny changing or deleting IAM Identity Center's SAML provider
    - deny creating IAM users and access keys, with a narrow, named exception in `russetleaf-onprem` for the on-premises cluster's scoped keys until keyless OIDC access (Phase 1 step 9.1, [ADR 1033](adr/1033-identity-and-access.md)) removes them
    - deny deleting or weakening the Log Archive and Backup buckets (and their Object Lock settings), written with the buckets (steps 2.1b and 2.5)
    - the security-services SCP excepts the operator's `admin` and `break-glass` sessions, which set the services up; the Region SCP excepts no role
- **Resource control policies (RCPs)** on the OUs, the other half of a **data perimeter**: SCPs limit what the Organization's identities can do; RCPs limit **who can reach its resources**, whatever a bucket, key or secret policy says:
    - S3, KMS, SQS, Secrets Manager, CloudWatch Logs, SNS and EventBridge resources, and STS role assumption, can be reached only by identities in the Organization (`aws:PrincipalOrgID`) or by AWS services; RCPs must name each service
    - AWS service principals (CloudFront serving media, S3 replication, CloudTrail and Config delivery) only when acting for the Organization (`aws:SourceOrgID`), preventing confused-deputy access
    - TLS required for every request to those services (`aws:SecureTransport`)
    - federation: OIDC sign-in only from the project's GitHub organization (the token's `sub` claim) and, from step 9.1, the on-premises cluster's OIDC issuer; Identity Center's SAML sign-in is protected by the SCP on its SAML provider
    - three RCPs (identity perimeter, confused-deputy protection, TLS only), as a target holds at most four besides `RCPFullAWSAccess`
- Every cross-account access the design needs stays inside the Organization, so the RCPs block nothing intended. SCPs and RCPs do not apply to the management account, which is why it runs nothing.
- **Declarative policies** for EC2: new public sharing of AMIs blocked (AWS cannot block an AMI already public), all public access to EBS snapshots blocked, IMDSv2 required and enforced, the serial console off, and VPC Block Public Access in both directions (`block_bidirectional`), which also cuts off the default VPC that AWS creates in every Region of every new account; an account may create exclusions only for the VPCs or subnets that need the internet (Phase 3's load balancer and NAT gateways), in its own code, and each exclusion is alerted on (step 7.15), across the Organization, even if an account's own settings are changed; they need trusted access for EC2. The default VPCs are also deleted in every enabled Region of every account, the management account included. Declarative, tag, AI services opt-out and chat applications policies apply to the management account too.
- **Policy rollout:** every new or changed SCP, RCP or management policy is attached to the **Policy Staging** OU first and tested there, then to one account in each real OU, as AWS's [Policy Staging OU](https://docs.aws.amazon.com/whitepapers/latest/organizing-your-aws-environment/policy-staging-ou.html) guidance recommends, then to the real OUs (the management policies to the root, since they apply to the management account too), and last removed from the single accounts.
- **Centralized root access management:** root credentials are **removed from member accounts**, so only the management account's root login needs to be in the break-glass kit.
- **IAM Identity Center** for all human access: permission sets for **admin**, **read-only** and **break-glass**, with MFA required; no IAM users for people.
- **Tag policies** enforcing the values of `Project`, `Site`, `Env` and `ManagedBy` (a tag policy does not report untagged resources; the Checkov custom policies require the tags in the code) (`Site`: `dev`, `aws` or `shared`; `Env`: `prod`, `staging` or `shared`).
- **AI services opt-out policy:** AWS AI services may not store or use the Organization's content to improve their models (relevant once Phase 2 uses Bedrock and other AI services).
- **Chat applications policy** (step 2.1b, once Slack is connected): Amazon Q Developer in chat applications may connect only to the project's **Slack workspace**, with other chat platforms blocked, so a compromised account cannot route alerts or commands elsewhere.
- **Alternate security contacts** set on every account (security, billing, operations).
- **Budgets** on each account plus a consolidated budget in the management account; **cost allocation tags** activated in the management account (they apply organization-wide).

### Centralized security services (delegated to Security Tooling)

- **Security Hub CSPM** with the **AWS Foundational Security Best Practices** and **CIS AWS Foundations Benchmark v5.0.0** standards enabled in every account through a declarative Organizations policy (v5.0.0, the newest it offers and the one AWS recommends, rather than the older versions, whose CloudWatch metric-filter alarm checks would need the trail sent to CloudWatch Logs; the sign-in alerts below cover the important cases), aggregating findings from GuardDuty, Access Analyzer, Config and Inspector. **Critical and high** findings go through EventBridge, SNS and Amazon Q Developer to `#rl-security` (critical also to `#rl-critical`). It is the **continuous** posture check; **Prowler** stays as a free monthly **second opinion** ([ADR 1007](adr/1007-prowler-not-threatmapper.md), updated).
- **AWS Config** recording every supported resource type, since Config.1, a critical control in Security Hub CSPM, fails unless every type its enabled controls check is recorded, and that list grows as AWS adds controls (step 2.1b spec, decision 7), **daily recording** (rather than every change) for the high-churn resource types in russetleaf-aws (EC2 instances, network interfaces, security groups, volumes), since each demo creates and deletes many of them, while every other type stays on continuous recording (one daily override is the most a recorder allows), and a **conformance pack** (for example, Operational Best Practices for CIS), aggregated in Security Tooling.
- **IAM Access Analyzer:** organization-wide **external-access** findings (free), plus **policy checks in the OpenTofu pipeline** (`validate-policy` and its custom checks that flag new public or cross-account access) before anything is applied.
- **GuardDuty** at organization level, with S3 Protection, every protection plan set by an organization policy; EKS Protection waits for an EKS cluster (Phase 3).
- **CloudTrail** as a single **organization trail** delivering to Log Archive, with log-file validation, management events, and **S3 data events** (object reads and writes) for the **OpenTofu state bucket** and the **backup buckets** (the database, etcd and Backup account buckets, and aws.russetleaf.dev's dump bucket in Phase 3) only, through advanced event selectors, since state can hold secrets and the dumps hold personal data; their traffic is low, so the cost is pennies.
- **Optional:** **Inspector** for the EKS nodes during demos (images are on GHCR, so its registry scanning matters less). **Macie** and **Detective** are not used (little sensitive data; extra cost).

### Account- and resource-level best practices

- **S3:** account-level Block Public Access; bucket policies **requiring TLS** (`aws:SecureTransport`); Object Ownership set to bucket-owner-enforced (no ACLs).
- **Encryption:** EBS encryption by default; **KMS customer-managed keys** for the Log Archive and Backup buckets (about $1/key/month); block public access for EBS snapshots and AMIs.
- **EKS API endpoint (Phase 3):** public but **restricted to the main network's address** from the start (private access also on, for the nodes); the AWS **demo workflows run on the on-premises ARC runners**, so they come from that address too ([ADR 1030](adr/1030-github-actions-ci.md)).
- **EKS nodes (Phase 3):** **IMDSv2 required** with a **hop limit of 1** in Karpenter's node class, so pods cannot reach the node's instance credentials (they use Pod Identity instead).
- **VPC (russetleaf-aws, Phase 3):** **VPC endpoints** for S3, STS, SQS (Karpenter's interruption queue) and Secrets Manager (private traffic, lower NAT costs); **VPC flow logs** to Log Archive during demos; **Route 53 Resolver DNS Firewall** with an allow-list of domains for the whole VPC (nodes included, which Cilium's pod policies do not cover), and **Resolver query logs** to Log Archive for forensics; default security groups with no rules; default VPCs removed.
- **AWS Well-Architected review:** a review of the design with the free **Well-Architected Tool** (Security pillar first), with the report kept in `docs/` and revisited yearly.

### Cost

Accounts, SCPs, RCPs, declarative policies, Identity Center, tag policies and Access Analyzer's external-access findings are free. **Security Hub, Config and KMS** add roughly **$5–15/month**, depending mostly on how many resources Config records (it records every supported type, and daily recording of the demo stack's high-churn types keeps their churn in check). With `rl-onprem-cp03`'s electricity ([ADR 1020](adr/1020-three-node-ha-onprem-cluster.md)), the GitHub Team plan, the three Google Workspace licenses and the domain's renewal, the whole always-on cost is about **$38–59/month** (the security services are included in it, not added on top; see [On-premises component mapping and costs](#on-premises-component-mapping-and-costs)). With Phase 3's always-on edge (~$3–5) and about 20 demo hours a month (~$18), the operating total is about **$59–82/month**, so the demo hours are what keep it under the **operating budget's $85 ceiling** during the build; the build's tools are in the separate development budget ([ADR 1072](adr/1072-project-budgets.md); [Budgets](#budgets)).

## Security foundations

How the controls fit together by trust boundary, matching the [threat model](../security/threat-model.md), is in the overview's [Defense in depth](../overview.md#defense-in-depth), alongside the threat model, platform security and compliance views. These are the Phase 1 foundations beyond the AWS accounts.

### SaaS account hardening

The project depends on more than AWS: **GitHub** (code, CI, packages, attestations), **Cloudflare** (DNS, tunnel, WAF, Access), **Google Cloud** (sign-in), **Slack** (alerts) and the **domain registrars**. Each gets:

- **Phishing-resistant sign-in:** passkeys or hardware security keys, with recovery codes in the break-glass kit.
- **Least privilege:** GitHub's default workflow token **read-only** (jobs request more only when needed, for example, `packages: write` in release jobs only), only verified or allow-listed Actions, required reviews and environment protections, managed with OpenTofu's **GitHub provider** where possible; Cloudflare **API tokens scoped** to the zones and permissions each job needs.
- **Registrar lock** and 2FA on the domain's registrar account (alongside DNSSEC).
- **Audit logs** reviewed (GitHub, Cloudflare), and a **quarterly access review** across all providers.

### Server network and boot

- **A separate server network** behind its own router (a TP-Link ER605) on `10.10.0.0/24`: the cluster can reach the internet (for Cloudflare, AWS, GitHub) but **cannot reach devices on the main network**, devices on the main network cannot reach the cluster, and nothing comes in from outside (the Cloudflare Tunnel is outbound-only). The workstation stays on the main network's Wi-Fi and reaches the cluster's APIs over a **WireGuard** tunnel to the router ([ADR 1040](adr/1040-server-network-and-wireguard.md)).
- **Secure Boot** with Talos's Secure Boot images, so only signed Talos boot components run; combined with the **TPM-sealed disk encryption** ([ADR 1031](adr/1031-kubernetes-component-hardening.md)), disks only unlock on the expected, untampered system.
- **BIOS passwords** on all three nodes.

### Artifact integrity

- **Helm charts are signed** with cosign like the images, verified in CI before the version-bump pull request, and **pinned by digest** in `russetleaf-gitops` (a tag can be overwritten in GHCR; a digest cannot).
- **Mirrored third-party images:** a scheduled workflow copies the critical upstream images (Cilium, Argo CD, Kyverno, MariaDB, cert-manager and others) **by digest** into GHCR after verifying the publishers' signatures where they exist, and re-signs them; the clusters pull from the mirror, protecting against upstream deletions and Docker Hub rate limits.
- **Pinned dependencies:** uv's lock file with hashes (Python), so a compromised package version cannot be swapped in, and `composer.lock` (PHP), which pins each package's exact version and source but, with empty checksums for these packages, is not a hash pin.

### Web application security

- **HTTP security headers** on both sites: **HSTS** (set at Cloudflare and with a CloudFront response-headers policy), **Content-Security-Policy** (report-only first, with reports collected, then enforced), `X-Content-Type-Options: nosniff`, `frame-ancestors` (or X-Frame-Options), Referrer-Policy and Permissions-Policy.
- **DAST:** an OWASP **ZAP** baseline scan of staging in the promotion gate (failing on high-risk findings), and once against aws.russetleaf.dev during a demo (Phase 3).
- **WordPress hardening:** anonymous **user enumeration blocked** (author archives and the REST `users` endpoint), **auth keys and salts** from Secrets Manager and rotated on a schedule, XML-RPC off, file modifications off.
- **OWASP ASVS:** the control matrix (Phase 1 step 8.5) maps the site's controls to ASVS requirements.

## What production-ready adds

### Performance

- **Object cache** (ElastiCache Redis or Valkey) with a Redis object-cache plugin. This cuts database load sharply.
- **PHP OPcache** (enabled in the custom WordPress image).

### Security

- **No human WordPress passwords:** admins sign in with Google (OIDC), and the admin area sits behind Cloudflare Access (on-premises) or the ALB's OIDC rule (AWS); see [Admin sign-in with Google](#admin-sign-in-with-google).
- Other secrets (API tokens, SMTP credentials, the Slack token) in **AWS Secrets Manager**, synced into the cluster by **External Secrets Operator** (not HashiCorp Vault; [ADR 1050](adr/1050-secrets-manager-and-external-secrets.md)).
- **Encryption in transit:** TLS on every sensitive connection, plus Cilium's **WireGuard** encryption for pod traffic between nodes. No service mesh, by a recorded decision; see [Service mesh (Istio): not used, by decision](#service-mesh-istio-not-used-by-decision).
- **CiliumNetworkPolicies** (Cilium on both clusters): default-deny in each application namespace, then only the connections each workload needs (for example, only WordPress may reach the database), with outbound traffic to AWS allowed **by DNS name**; see [Networking: Cilium and Hubble](#networking-cilium-and-hubble).
- `DISALLOW_FILE_MODS` set to `true` (no plugin or theme installs from the admin screen).

### Supply chain and policy

- CI builds each image, generates an **SBOM** (a list of every package in the image) with **Syft**, scans it with **Trivy**, **signs** it with **cosign** (keyless, using GitHub's OIDC identity), attaches the SBOM to the image as a **signed attestation** (`cosign attest`, for example, in SPDX JSON format), and adds a signed **SLSA build provenance** attestation (`actions/attest-build-provenance`). The full set of checks before and after the build is in [Image build pipeline](#image-build-pipeline-russetleaf-wordpress-russetleaf-llm-summarizer). The attestation is stored in GHCR next to the image and recorded in Sigstore's transparency log, so anyone can check which packages a given image contains, and that the list came from the project's own CI.
- **Kyverno** policies in the cluster (each named after its equivalent in the official Kyverno policy library):

| Policy | Kyverno equivalent | What it enforces here |
|---|---|---|
| Signed images | Image verification (`ImageValidatingPolicy`, cosign keyless) | Only images signed by the `russetleaf-wordpress` release workflow (and, from Phase 2, `russetleaf-llm-summarizer`'s) run as the project's own workloads; tags are replaced with **digests** at admission (`mutateDigest`), so a re-pushed tag cannot change what runs |
| SBOM attestations | Image verification with an `attestations` check | The project's own images must also carry a **signed SBOM attestation** from the same release workflow; an image without one is rejected |
| Build provenance | Image verification with an `attestations` check for **SLSA provenance** | The project's own images must also carry a **SLSA build provenance** attestation from GitHub's attestation action, issued to the project's **reusable build workflow** (check Kyverno's current support for GitHub attestation bundles) |
| Signed upstream images | Image verification (`ImageValidatingPolicy`) per upstream publisher | Third-party images from publishers that sign with cosign (for example, **Kyverno** and **Cilium**; check each upstream's current practice before relying on it) must carry a valid signature from **that publisher's** release identity, so a tampered or substituted upstream image is rejected, not just one from an unknown registry. Images from publishers that do not sign stay covered by the registry allow-list and digest pinning. The list of verified publishers and their identities is kept in the policy, and new entries start in audit mode. Kyverno's own namespace is excluded from these checks, so Kyverno can always start (otherwise it could block itself) |
| Allowed registries | **Restrict Image Registries** (`restrict-image-registries`) | Every container (including init and ephemeral containers) comes from `ghcr.io/<owner>/*` or an explicit list of upstream registries used by the platform charts (such as Cilium, Falco, Argo CD and MariaDB); on EKS, also AWS's own add-on registries |
| No `latest` tag | **Disallow Latest Tag** (`disallow-latest-tag`) | Every image has an explicit tag or digest |
| Required labels | **Require Labels** (`require-labels`), plus a **mutate** rule | Workloads carry `app.kubernetes.io/name`, `app.kubernetes.io/part-of` and `env`; the mutate rule fills in `env` from the namespace, so the validate rule is only a backstop. These labels drive alert routing, OpenCost and policy selectors |
| Requests and limits | **Require Requests and Limits** (object `require-requests-limits`, folder `require-pod-requests-limits`) | CPU and memory **requests** and a **memory limit** on every container. **CPU limits are deliberately not required by default** (they cause throttling even on idle nodes); they are used only where a neighbor needs protecting: llama.cpp and the CI runners on `rl-onprem-cp02` (to protect etcd) and k6 load generators. See [ADR 1026](adr/1026-cpu-limits.md) |
| No privileged containers | **Disallow Privileged Containers** (`disallow-privileged-containers`), one of the library's Pod Security `baseline` per-control policies (`pod-security-vpol/baseline`, 12 controls) | No privileged containers, host paths or host namespaces (network, PID, IPC). Talos already enforces Pod Security `baseline`; Kyverno adds reporting, CI tests and narrow exceptions |
| Pod Security `restricted` (app namespaces) | The library's Pod Security `restricted` per-control policies (`pod-security-vpol/restricted`, 7 controls), for application namespaces | Everything in the `restricted` profile (non-root, no privilege escalation, all capabilities dropped, seccomp), matching the namespaces' Pod Security Admission `restricted` labels |
| Secrets as files | **Disallow Secrets from Env Vars** (object `secrets-not-from-env-vars`, folder `disallow-secrets-from-env-vars`) | Secrets are mounted as files, not passed as environment variables (which leak into process listings, crash dumps and child processes) |
| User namespaces (app namespaces) | A validate rule on `hostUsers` | Application pods set `hostUsers: false`, so root in a container maps to an unprivileged user on the node (enabled once the Kubernetes and Talos versions support it) |
| No service-account token by default | A **mutate** rule | Sets `automountServiceAccountToken: false` unless the workload is on the list that needs the Kubernetes API |
| Run as non-root | **Require Run As Non-Root** (`require-run-as-nonroot`), from the Pod Security `restricted` set | Containers run as a non-root user. The WordPress image runs Apache as `www-data` on port 8080 (non-root processes cannot use port 80) |
| seccomp profile | **Restrict Seccomp (Strict)** (`restrict-seccomp-strict`), from the Pod Security `restricted` set | Every container runs with `seccompProfile: RuntimeDefault`, which blocks dozens of rarely needed, risky system calls at no cost; see [Sandboxed runtimes](#sandboxed-runtimes-gvisor) |
| Sandboxed CI runners (on-premises) | A validate rule on `runtimeClassName` | Pods in the ARC runners' namespace must use the `gvisor` RuntimeClass |
| Read-only root filesystem | **Require Read-Only Root Filesystem** (`require-ro-rootfs`) | Containers cannot write to their own filesystem. WordPress gets small writable `emptyDir` volumes for `/tmp`, Apache's run and lock directories, PHP sessions and, only if the chosen offload plugin writes uploads locally first, the uploads directory. Backs up the Falco rule on writes to `/usr/src/wordpress`, the code tree the image serves |
| Health probes | **Require Pod Probes** (`require-probes`, the project's adapted object; the library's object is `require-pod-probes`, in folder `require-probes`) | A readiness and a liveness probe on every container of every long-running workload: the pod templates of Deployments, StatefulSets and DaemonSets, on create and update, their regular containers and their sidecars (init containers with `restartPolicy: Always`), leaving out regular init containers and ephemeral containers, on which Kubernetes allows no probes; in Audit until the rollout to enforce. The library's `require-pod-probes` differs: it denies every Pod on create and update, checks init and ephemeral containers too, and passes a container with any one of a liveness, readiness or startup probe. Argo Rollouts, the HPA and Kubernetes' own restarts depend on the probes |
| No NodePorts | **Restrict NodePort Services** (object `restrict-nodeport`, folder `restrict-node-port`), plus a rule blocking `LoadBalancer` Services | Nothing needs them, with one named exception: traffic arrives through the Cloudflare Tunnel on premises, into the Gateway's `NodePort` Service in `ingress`, the only Service type Cilium offers besides `LoadBalancer` ([ADR 1044](adr/1044-cilium-gateway-api.md)), and through the ALB (created from an Ingress, target type `ip`) on AWS |
| Unique Ingress hosts | **Unique Ingress Host and Path** (`unique-ingress-paths`), which looks up existing Ingresses before admitting a new one | Two Ingresses (or, on premises, two HTTPRoutes, through a matching rule) cannot claim the same host and path (for example, a staging or admin hostname colliding with production) |
| Namespace quotas | A **generate** rule | Every application namespace (WordPress, staging, tenants; the summarizer, gateway and model server from Phase 2) gets a **LimitRange** (default requests and memory limits) and a **ResourceQuota** (total CPU requests, memory, **ephemeral storage** and pod count; the LimitRange also sets default ephemeral-storage requests and limits), so a runaway HPA, KEDA scaling or misconfigured Deployment cannot exhaust a node; HPAs and KEDA objects also set maximum replicas |
| No risky RBAC | A validate rule on Roles, ClusterRoles and bindings ([ADR 1034](adr/1034-kubernetes-threat-model-coverage.md)) | Rejects `escalate`, `bind` and `impersonate`, access to `nodes/proxy`, wildcard verbs or resources, and bindings to `cluster-admin`, except a named allow-list (Kubernetes' own roles, Argo CD, `platform-admin`, and third-party components that need them, each with a reason) |
| No long-lived token Secrets | A validate rule | Rejects Secrets of type `kubernetes.io/service-account-token`; pods get short-lived projected tokens only |
| Default-deny networking | A **generate** rule | Every new application namespace gets the Cilium baseline allowances (see [Networking](#networking-cilium-and-hubble)) |

**Where each policy applies strictly:** the project's own workloads (WordPress and the staging Jobs; the summarizer and gateway from Phase 2; the seed Job in Phase 3) must pass **all** of them. Third-party platform components get narrow **`PolicyException`** resources only where they genuinely need it, for example: Cilium, Falco, local-path-provisioner and (on EKS) the VPC CNI and EBS CSI node agents need privileged access; some upstream images cannot run with a read-only filesystem or as non-root. Each exception names the exact namespace and workload and is reviewed like any other change.

**Rollout:** every policy starts in **audit mode**; Policy Reporter's findings go to `#rl-security`; fix or add a justified exception for each; then switch to **enforce**.

- The **Kyverno CLI** (`kyverno test` and `kyverno apply`) runs the same policies in `russetleaf-gitops` CI against every manifest change, so violations fail the pull request before Argo CD ever deploys them. This covers the "policy checks before deploy" role often given to OPA, without a second policy engine.
- **Checkov** scans infrastructure and configuration code in **all four repos'** CI (see below), so insecure settings fail the pull request before anything is applied, built or deployed.

### Sandboxed runtimes (gVisor)

Normally every container shares the node's Linux kernel, so a kernel exploit from inside one container could compromise the whole node. Two layers reduce that risk:

1. **seccomp `RuntimeDefault` for every workload** (both sites): the container runtime's default seccomp profile blocks dozens of rarely needed, risky system calls. It costs nothing in performance or memory and is required by Kyverno (see the policy table above).
2. **gVisor for the highest-risk workloads** (on-premises only): gVisor runs a pod on a kernel written in user space (`runsc`), which intercepts the container's system calls, so the pod never talks to the host kernel directly. Pods opt in with a **RuntimeClass** (`runtimeClassName: gvisor`).

| Workload | gVisor? | Why |
|---|---|---|
| **ARC self-hosted CI runners** | **Yes (enforced)** | They run code from pull requests, the classic risk for self-hosted runners. The evaluation and staging jobs are plain Python and CLI tools, which gVisor handles well. A Kyverno rule requires `runtimeClassName: gvisor` in the runners' namespace |
| **WordPress** | **Trial**, kept only if performance is acceptable | Internet-facing PHP; plugin vulnerabilities are WordPress's most common attack route. gVisor slows workloads that make many system calls and do lots of file I/O, so a before-and-after load test decides |
| Platform components (and, from Phase 2, the summarizer and gateway) | No | Project code or trusted infrastructure (Cilium, Falco and other node agents need host access) |

**How it is installed (on-premises):** Talos's official **gVisor system extension**, added to the Talos image for each node (through Talos's Image Factory, managed in `russetleaf-infra/envs/onprem`), plus a `RuntimeClass` named `gvisor` in `russetleaf-gitops`.

**Effects on other tools:**

- **Falco** reads system calls from the host kernel, so it sees little inside gVisor pods; its gVisor engine was deprecated in v0.43.0 and removed in v0.44.0, and how the sandboxed pods are watched is settled in the [step 7.1 spec](../specs/phase-1/7.1-falco.md)'s decision 1.
- **Cilium** network policies and Hubble keep working: gVisor pods still use the normal pod network interface.

**Kata Containers** (a lightweight VM per pod) was considered and not used: each pod's VM needs its own memory, which 8 GB nodes cannot spare, and on AWS it needs hardware virtualization inside the instance (historically bare-metal instances only).

The reasoning is recorded in [ADR 1009](adr/1009-gvisor-sandboxing.md).

### Kubernetes component hardening

Each Kubernetes component has explicit controls and a repeatable check, recorded in [ADR 1031](adr/1031-kubernetes-component-hardening.md) (which has the full table). The additions beyond the sections above:

- **Pod Security Admission labels on every namespace, on both clusters** (EKS does not enforce Pod Security by default): `restricted` for application namespaces (WordPress, staging, tenants; the AI namespaces from Phase 2), `baseline` for most platform services, `privileged` only for node agents (Cilium, Falco, Alloy, the storage provisioner), with the **PSA version pinned** (`enforce-version`) so Kubernetes upgrades do not silently change enforcement. Kyverno's **`restricted`** policy set enforces the same for application namespaces, so two independent controls apply.
- **Service-account tokens off by default:** a Kyverno rule sets `automountServiceAccountToken: false` unless a workload needs the Kubernetes API (operators, Argo CD, KEDA, External Secrets).
- **Encryption at rest:** Secrets in etcd (Talos's built-in encryption on premises; **EKS envelope encryption with a customer-managed KMS key**); **Talos disk encryption** of the system-state and data partitions on every on-premises node, **sealed to the TPM**; etcd snapshots stored in the KMS-encrypted backup bucket, with an `age`-encrypted copy in Cloudflare R2 (Phase 1 step 2.5); under the backup key's policy as built (step 2.3), the backup user can write to the bucket but cannot read it, the restore and staging users can read and decrypt every object in it, and the account's administrators, the operator's `admin` and `break-glass` sessions among them, can manage the key but not decrypt with it, as the policy is written; since managing it includes changing its policy (`kms:PutKeyPolicy`), and the same administrators can create access keys for the restore and staging users, they can still reach the backups, which decision 6 in step 2.5's spec addresses ([project review](../reviews/project-review-2026-12-27.md), finding `7a`); who may read etcd snapshots is decided in step 2.5's spec.
- **kubelet:** `seccompDefault: true` (RuntimeDefault even for pods that do not ask), the read-only port off, certificate rotation, **serving certificates signed by the cluster CA** (so metrics-server and Prometheus verify TLS; [ADR 1035](adr/1035-platform-security.md)), a **per-pod PID limit** (`podPidsLimit`, so a fork bomb cannot exhaust a node) and **hard eviction thresholds** for memory, disk and inodes, alongside `systemReserved` and `kubeReserved` ([ADR 1034](adr/1034-kubernetes-threat-model-coverage.md)).
- **Control-plane settings verified on premises** (profiling off, local-only binding, NodeRestriction, per-controller service-account credentials) with `talosctl`, in `docs/talos-hardening.md`.
- **Talos host firewall:** the Kubernetes API (6443) and Talos API (50000) reachable only from the server subnet and WireGuard clients.

### Identity and access to the clusters

How **people** sign in and what they may do, recorded in [ADR 1033](adr/1033-identity-and-access.md):

- **OIDC sign-in on the on-premises cluster:** **Dex** (OIDC provider, with a Google connector) issues short-lived tokens; the API server trusts Dex through Kubernetes' structured authentication configuration; people use **kubelogin**. On EKS, people sign in through **IAM Identity Center**, mapped to **access entries** with the EKS view, edit and cluster-admin access policies.
- **Human roles:** `platform-admin`, `operator` (deploy, restart through Argo CD's restart action, view logs; no RBAC or Secret changes, no `patch` on workloads: [step 4.7 spec](../specs/phase-1/4.7-cluster-access.md#decisions), decision 16A) and `read-only` ClusterRoles bound to Dex groups or users. **No day-to-day cluster-admin**; Argo CD's service account is the identity that changes production.
- **Break-glass:** the Talos-generated admin kubeconfig (a cluster-admin client certificate that cannot be revoked) lives only in the break-glass kit; **`KubeBreakGlassAdminUsed`** alerts `#rl-security` and `#rl-critical` whenever it is used. Day-to-day Talos API access uses the read-only **`os:reader`** role.
- **SSO inside the admin tools:** Argo CD, Grafana and Backstage sign in through Dex with roles mapped from groups, behind Cloudflare Access as well.

### Intrusion detection and prevention

Falco is one layer among several. The design combines **prevention** (stopping attacks) and **detection** (noticing them) at every layer, so no single tool has to catch everything. The reasoning is recorded in [ADR 1017](adr/1017-intrusion-detection-and-prevention.md).

| Layer | Prevention | Detection |
|---|---|---|
| **Edge / HTTP** (traffic from the internet) | **Cloudflare WAF** with its free **managed rule set**, a **rate-limiting rule** on `/wp-login.php` and **`/xmlrpc.php` blocked** (on-premises); **AWS WAF** at the CloudFront edge (flat-rate Free plan, always on: core, known bad inputs, IP reputation, login rate limit, XML-RPC blocked) and on the ALB during demos (adding WordPress, PHP and SQL database rules; the anonymous IP list in count mode) ([ADR 3009](../phase-3-aws-russetleaf-dev/adr/3009-edge-waf-on-cloudfront-free-plan.md)); Cloudflare Access / ALB login in front of the admin area; Google sign-in, no passwords; XML-RPC also disabled inside WordPress | WAF logs; external uptime checks |
| **Inside the cluster** (traffic between pods) | **Default-deny CiliumNetworkPolicies**, DNS-name egress rules, WireGuard encryption | **Hubble** policy drops (`HubblePolicyDropsSpike`) |
| **Kubernetes API** | RBAC (Node and RBAC authorization only), Google/edge-protected admin tools, no anonymous access | **API audit logs** with alert rules (below) |
| **Admission** | **Kyverno**: signed images with SBOM and provenance, Pod Security, non-root, read-only filesystem, seccomp | Policy Reporter |
| **Runtime** | seccomp, **gVisor** (CI runners), read-only filesystems, lean images; **Tetragon** enforcement (optional) | **Falco**: shells, processes not on the allow-list, writes to code, unexpected egress |
| **AWS account** | IAM least privilege, no long-lived keys in the clusters (except on-premises's scoped keys), `prevent_destroy` | **CloudTrail** and **GuardDuty** (below) |
| **Posture** | — | Trivy Operator, Kubescape, kube-bench, Prowler |

**Kubernetes API audit monitoring:**

- **On-premises:** Talos's API server **audit logging** with a focused audit policy (metadata for most requests and for Secrets, whose request body would be their contents; request details for RBAC, `exec` and `attach`). Alloy collects the audit log from all three control-plane nodes into **Loki**, and **Loki alert rules** (to `#rl-security`, with runbooks) flag suspicious activity. Because **Argo CD makes all normal changes**, a change to production resources by anyone else stands out. Audit logs are also archived for **1 year** in the **Log Archive account's Object Lock bucket** (Alloy writes a copy), together with **Argo CD's audit events** (who synced or changed what); see [ADR 1033](adr/1033-identity-and-access.md).

| Alert | Fires when |
|---|---|
| `KubeExecIntoProdPod` | Someone runs `exec` or `attach` in a production pod (outside a recorded break-glass) |
| `KubeUnexpectedSecretRead` | A Secret is read by an identity other than the workloads and controllers expected to read it |
| `KubeRBACChangedOutsideArgoCD` | A Role, ClusterRole or binding is changed by anything other than Argo CD |
| `KubeAnonymousOrForbiddenSpike` | A burst of anonymous or forbidden requests |
| `KubeWorkloadCreatedOutsideArgoCD` | A Pod, Deployment, DaemonSet, StatefulSet, Job or CronJob is created in a production or platform namespace by anyone other than Argo CD and the expected controllers (persistence; [ADR 1034](adr/1034-kubernetes-threat-model-coverage.md)) |
| `KubeAdmissionWebhookChanged` | A validating or mutating webhook configuration is created, changed or deleted by anyone other than Argo CD and the components that manage their own webhooks (Kyverno, cert-manager's CA injector) |
| `KubeTokenSecretCreated` | A long-lived service-account token Secret is created (Kyverno should already block it) |
| `KubeAuditLogMissing` | No audit events have arrived for 15 minutes (the monitoring itself is broken) |

**AWS account threat detection (always on, shared by both sites):**

- **CloudTrail:** a single **organization trail** (management events, all accounts and regions, plus S3 data events for the state and backup buckets) managed from **Security Tooling** as delegated administrator and delivered to the **Log Archive** account's Object Lock bucket, with log-file validation (proves logs were not altered). The first trail's management events are free; storage costs pennies. See [AWS account structure](#aws-account-structure-and-best-practices-security-reference-architecture).
- **GuardDuty** (organization-wide, administered from the **Security Tooling** account): detects compromised credentials, unusual API calls, crypto-mining, and contact with known-malicious addresses, plus EKS Protection once the demo cluster exists (decided in Phase 3 step 1.4). About **$1–5/month** for an account this size after the 30-day free trial (check current pricing).
- **Findings to Slack:** GuardDuty findings (medium severity and above) and **Security Hub** critical and high findings go through **EventBridge → SNS → Amazon Q Developer** (in Security Tooling) to `#rl-security` (high or critical severity also to `#rl-critical`).
- **Sign-in alerts:** EventBridge rules on CloudTrail `ConsoleLogin` events alert `#rl-security` and `#rl-critical` whenever the **management account's root user** or the **break-glass permission set** signs in, or an Identity Center sign-in fails MFA: the AWS counterpart of `KubeBreakGlassAdminUsed` ([ADR 1033](adr/1033-identity-and-access.md)).

**Optional: CrowdSec.** CrowdSec analyses WordPress's and the gateway's access logs and **bans abusive IP addresses** through a Cloudflare "bouncer" (a modern, shared-intelligence fail2ban). With the three-node cluster's extra memory it is now realistic on premises (about 100–200 MB of memory).

**Security detections as code, instead of a SIEM product.** The Kubernetes audit alerts and the rules for WordPress sign-ins and AWS events are written as **Sigma rules** (the vendor-neutral format for detection rules), each tagged with MITRE ATT&CK techniques, tested in CI against sample log lines and converted to Loki ruler rules. CloudTrail management events and GuardDuty findings are forwarded into Loki's `security` tenant, kept 90 days with Falco and CrowdSec events, so one Grafana dashboard shows a timeline across all sources, and the ATT&CK detection map is generated from the rules' tags. Wazuh, Security Onion, OpenSearch Security Analytics and commercial SIEM products were not chosen: they need an indexer with several GB of memory, host agents Talos cannot run, or a monthly fee ([ADR 1058](adr/1058-security-detections-as-code.md)).

**Deliberately not used: a network IDS** (Suricata or Zeek) inside the cluster. It needs a lot of CPU and memory, and the traffic it would inspect is already covered: TLS ends at Cloudflare and the ALB, where the WAFs inspect it, and Cilium and Hubble cover traffic inside the cluster. A main-network IDS on the router (for example, OPNsense with Suricata) is worthwhile but outside this project.

### Process allow-listing

The goal of process allow-listing is "**only these programs may run in this container**". It is done with Falco (detection, both sites) rather than custom AppArmor or SELinux profiles; on premises, containerd's default AppArmor profile adds a mandatory access control layer under every container. The reasoning is recorded in [ADR 1015](adr/1015-process-allow-listing.md).

| Mechanism | Used? | Why |
|---|---|---|
| **seccomp `RuntimeDefault`** | **Yes** (both sites, required by Kyverno) | A kernel feature that works the same on Talos and EKS; blocks risky system calls at no cost |
| **Falco process allow-list rules** | **Yes** (both sites) | Per-workload lists of expected programs; anything else raises an alert. No extra memory: Falco already runs |
| **Fewer programs in the images** | **Yes** | The read-only root filesystem, non-root user, and images without download tools (`curl`, `wget`) or package managers leave little for an attacker to run; container-structure-test checks this |
| **Tetragon enforcement** | **Optional** (tried on EKS first, then on premises, where the three-node cluster now has the memory) | Cilium's eBPF runtime-security tool can **kill a process the moment it starts** if it is not on the allow-list, blocking rather than reporting; integrates with Cilium and Hubble; roughly 100–300 MB per node |
| **Custom per-workload seccomp profiles** | **Optional (Advanced tier)** | The Security Profiles Operator records the exact system calls each app uses and builds a tight profile; works on both clusters, but a missed call breaks the app after an update |
| **AppArmor (containerd's default profile)** | **Yes** (on premises, from step 6.1; not on EKS) | Talos applies containerd's default profile to every workload when the nodes boot with `security=apparmor` in the Image Factory schematic's kernel arguments; no runtime cost; Pod Security `baseline` refuses overrides. EKS's Amazon Linux 2023 nodes do not use AppArmor |
| **Custom AppArmor profiles** | **No** | Talos documents no way to load them, and the EKS nodes do not use AppArmor |
| **SELinux** | **Off on Talos; AL2023's default on EKS** | Talos turns SELinux off (`-selinux selinux=0`) when AppArmor is on, because the two cannot run together; on Talos it is experimental and permissive by default, so it enforced nothing. AL2023 runs SELinux in permissive mode by default; writing custom container policies is a large effort for little gain here |

**The allow-lists** (Falco rules in `platform/falco/`, alerting `#rl-security`):

| Workload | Expected processes | Anything else |
|---|---|---|
| WordPress | `apache2`, `php`, and **`bash` only as the container's first process, running the image's entrypoint scripts** (`docker-entrypoint.sh`, `apache2-foreground`), with the programs those scripts start, only as their children; any other shell alerts | Alert (for example, a shell, `curl`, `wget`, a crypto miner) |

The lists are kept in Git next to the rules, and **tested**: starting any unlisted process in each workload must raise an alert. When an image legitimately starts a new program (for example, after an update), the release pull request updates the list.

### Compromised containers

Detection (Falco, the audit alerts, GuardDuty, Hubble) says a container is compromised; the response then has to **preserve the evidence before the container is rebuilt**. Left alone, the platform destroys it: deleting the pod loses its memory and files, Argo CD's self-heal reverts a quarantine, and logs expire after 7 days. The reasoning is recorded in [ADR 1045](adr/1045-container-forensics.md).

**One runbook for both sites** (`docs/runbooks/compromised-container.md` in `russetleaf-gitops`), linked from every alert runbook that can mean a compromised container:

| Stage | What happens |
|---|---|
| **Freeze** | Argo CD auto-sync and self-heal off (the root app first, then the affected app) |
| **Contain** | Label the pod `rl/quarantine=true`, which a pre-staged Cilium **deny** policy cuts off; remove its ReplicaSet's selector label so it leaves the Service and a clean replacement starts; cordon the node. The pod is **not** deleted |
| **Capture** | Most volatile first, from a privileged toolkit pod on the same node: process memory (`gcore`), network state and a short packet capture, processes and open files, the writable layer and `emptyDir` volumes, the pod's YAML, events and image digest |
| **Export** | Falco alerts, Hubble flows and DNS records and the workload's logs from Loki for the incident window, before retention removes them; the audit-log time range noted (kept 1 year) |
| **Hand off** | Hash and upload everything to the evidence bucket with a notes file; then the personal-data breach runbook, secret rotation and a postmortem; only then delete the pod and turn automation back on |

**Prepared in advance**, since none of it can be fetched during an incident (Kyverno admits only signed images):

- **`rl-forensics`**, a small toolkit image (`gdb`, `procps`, `iproute2`, `lsof`, `tcpdump`, `tar`), signed and attested like the WordPress image.
- An empty **`forensics` namespace** with a Kyverno `PolicyException` for that image's digest only (`hostPID`, `privileged`, read-only `/var`); only `platform-admin` can create pods there, and each use raises `KubeWorkloadCreatedOutsideArgoCD`.
- The **quarantine policy**, a `CiliumClusterwideNetworkPolicy` with `ingressDeny` and `egressDeny` rules, matching no pods until one is labeled.
- An **evidence bucket** (`rl-org-forensic-evidence-<suffix>`) in the **Log Archive** account with Object Lock and 1-year retention, written from the workstation through a write-only permission set. Memory dumps can contain personal data, so it is in the record of processing.

**Talos limits what can be collected:** no shell or SSH (`talosctl` and the toolkit pod instead), signed kernel modules only (so no whole-node memory capture), and disks sealed to each node's TPM (so no disk images; files are copied from the running node). **gVisor** pods are captured with gVisor's own tools (`runsc debug`, `runsc checkpoint`). If a **node** is suspected, it is disconnected from the network after capture; etcd keeps quorum with the other two.

*On aws.russetleaf.dev (Phase 3):* whole-node memory with AVML, an EBS snapshot, an isolation security group, Karpenter's `do-not-disrupt` annotation, and a **forensic hold** that stops `demo-down` from destroying the evidence; see the [Phase 3 design](../phase-3-aws-russetleaf-dev/design.md#compromised-containers).

### Infrastructure and configuration scanning (Checkov)

**Checkov** (free, open source, no account needed) is the project's scanner for infrastructure-as-code and configuration. Snyk is not used: it is a commercial platform whose free tier limits monthly scans, and it would overlap with Checkov (configuration) and Trivy (images and dependencies) without adding coverage.

| Repo | What Checkov scans |
|---|---|
| `russetleaf-infra` | **OpenTofu** source, plus the **plan** (`tofu show -json` output), which catches problems that only appear once variables and modules are resolved |
| `russetleaf-gitops` | The **rendered Kubernetes manifests** for every overlay (Helm and Kustomize output, with the Helm values applied), scanned with the `kubernetes` framework. Checkov does not scan a Helm values file on its own: it finds charts "by the presence of a `Chart.yaml` file" ([Checkov: Helm](https://www.checkov.io/7.Scan%20Examples/Helm.html)), so the values are checked through the manifests they render |
| `russetleaf-wordpress` | The **Dockerfile** with the `dockerfile` framework, and the WordPress **Helm chart**; both arrive with the step 5 prep branches (on `main`, `.checkov.yaml` scans `github_actions` only). The chart is scanned with the `helm` framework, which needs Helm v3 or later on the `PATH`: without it "Checkov will automatically skip the helm framework, with a message informing the user" ([Checkov: Helm](https://www.checkov.io/7.Scan%20Examples/Helm.html)), so the job that scans the chart installs Helm beside Checkov from the repo's `.mise.toml` ([improvement I1-256](improvements.md)) |
| All five | **GitHub Actions workflows**, with Checkov's GitHub Actions checks (`CKV_GHA_1` to `CKV_GHA_7` and `CKV2_GHA_1`, [Checkov's GitHub Actions index](https://www.checkov.io/5.Policy%20Index/github_actions.html)): among them, untrusted input used in scripts (script injection, `CKV_GHA_2`) and top-level `permissions` set to `write-all` (`CKV2_GHA_1`). Checkov has no check for actions not pinned to a commit; **zizmor**'s `unpinned-uses` audit enforces that (below) |

How it is run:

- **Each repo pins its own version** in its `.mise.toml` (installed with `uv`), which Renovate updates, so local runs and CI in a repo match; the repos' versions can differ between Renovate's updates (on 2027-01-01, `russetleaf-infra` pinned 3.4.14 and the other four 3.4.17).
- **Fails the pull request** on any failed check that has not been explicitly skipped or accepted, **always with a reason**, and reviewed like any other change. Three mechanisms are used:
    - **Inline skips:** a comment `checkov:skip=<check ID>:<reason>` in the file; in a Kubernetes manifest, the annotation `checkov.io/skip#: <check ID>=<reason>` (the `#` a number, one annotation per skipped check).
    - **The repo's `.checkov.yaml`:** its `skip-check` list takes check IDs only, so each entry's reason is a YAML comment beside it.
    - **A baseline:** `russetleaf-gitops`' `manifests` job runs Checkov with `--baseline .checkov-manifests.baseline`, for which Checkov's CLI reference says the "Report will include only failed checks that are new with respect to the provided baseline". The file is JSON and holds no reasons, so each accepted finding's reason is recorded in the statement of applicability's [accepted configuration deviations for third-party charts](../security/controls-matrix.md#accepted-configuration-deviations-third-party-charts), since the baseline's findings come from the rendered charts, or, for `CKV_K8S_11` (no CPU limits), in [ADR 1026](adr/1026-cpu-limits.md), which that section cites instead of a row; the [step 4.7 spec](../specs/phase-1/4.7-cluster-access.md)'s own findings are in the section before it.
- **Actions pinned to a commit:** enforced in all five repos by **zizmor**'s `unpinned-uses` audit, which "Detects "unpinned" Git repository references", and whose default policy since zizmor v1.20.0 "is to require hash-pinning on *all* actions" ([zizmor audits](https://docs.zizmor.sh/audits/)). Each repo's `ci.yml` calls `russetleaf-docs`' reusable `security-checks.yml`, whose `zizmor` job runs `zizmor --min-severity medium .github/workflows` with the version in the calling repo's `.mise.toml`, and no repo has a zizmor configuration that changes the policy; zizmor 1.32.0 reports an action pinned by tag or branch as a high-severity `unpinned-uses` finding, so the job fails on it.
- **Results on GitHub:** findings are uploaded as **SARIF** to GitHub's **code scanning**, so they appear inline on pull requests and in each repo's Security tab. Code scanning is free for **public** repos, and the repos are public from the start ([ADR 1030](adr/1030-github-actions-ci.md)), so SARIF upload is on from the first pipeline.
- **Overlap with Kyverno is intended:** Checkov checks manifests *before* they are merged, using its own rule set; Kyverno enforces the project's policies *at admission* in the cluster (and its CLI tests the same policies in CI).

### OpenTofu pipeline (`russetleaf-infra`)

All OpenTofu runs through **GitHub Actions** (apart from the first local applies of `bootstrap/` and `envs/onprem`), with every check passing before anything reaches AWS, Cloudflare or Talos.

| Stage | Tool | What it does |
|---|---|---|
| Before each commit | **pre-commit**, with local hooks | Runs gitleaks, `tofu fmt`, `terraform-docs` and Checkov locally, with the tools pinned in the repo's `.mise.toml`, so most problems never reach CI |
| Formatting | `tofu fmt -check` | Fails on unformatted code |
| Validation | `tofu validate` | Syntax and internal consistency |
| Linting | Not yet: **tflint**'s release binaries are under BUSL 1.1 ([ADR 1053](adr/1053-open-source-tools-by-default.md)), and OpenTofu's own linting is experimental ([improvement I1-30](improvements.md)) | `validate` and Checkov cover the code meanwhile |
| Static security analysis | **Checkov**, including **custom policies** | Insecure settings in the source and the plan (SARIF to GitHub code scanning), plus project rules: every resource tagged `Project`/`Site`/`Env`, only `us-east-1` and `us-west-2`, the Regions the SCPs allow (`envs/security` uses both; the Backup account's `envs/dr` is in `us-west-2`), only approved instance families, Block Public Access on every S3 bucket. Custom policies keep one policy tool for OpenTofu, as Kyverno is for Kubernetes (no OPA/Conftest) |
| Module tests | **`tofu test`** | Tests the shared modules, with mocked providers where possible |
| Secret scanning | **gitleaks**, plus **GitHub secret scanning with push protection** (free on public repos) | Push protection blocks a commit containing a recognized secret before it is pushed |
| Plan | `tofu plan -out`, in the GitHub Environment `plan`, with the operator as required reviewer | The job waits for the operator's approval, given after reading the pull request's changes, since it runs the pull request's code with the *plan* role, which reads the state passphrase; the role trusts only this environment and the weekly drift check on `main` (decision log, 2026-12-27). The plan is **saved** as a short-lived workflow artifact, encrypted like the state (plan files contain secret values, and the repo is public, so the encryption is the artifact's only protection) and posted as a pull-request comment |
| State and plan encryption | OpenTofu's **`encryption`** block (`pbkdf2` passphrase, `aes_gcm`, enforced) | State and saved plans are encrypted before they are written; the passphrase comes from Secrets Manager through the job's OIDC role, and a copy is in the break-glass kit for recovery ([ADR 1054](adr/1054-opentofu-state-and-plan-encryption.md)) |
| Plan analysis | **Checkov on the plan** | Checks the resolved plan; its JSON holds secrets in clear, so it is never uploaded. Infracost is left out: its 2.0 CLI needs a hosted login and documents no OpenTofu support ([improvement I1-31](improvements.md)) |
| IAM policy checks | **IAM Access Analyzer** (`validate-policy` and its custom policy checks) | Flags invalid policies and **new public or cross-account access** in the plan before it is applied |
| Approval | **GitHub Environment** `apply`, with required reviewers, limited to `main` | The OIDC *apply* role trusts only this environment, so nothing else can apply |
| Apply | `tofu apply <saved plan>` | Applies **exactly the plan that was reviewed**, never a fresh one |
| Drift | Scheduled `tofu plan` (weekly) | Alerts if anything changed outside OpenTofu |
| Documentation | **`terraform-docs`** | Generates each module's inputs and outputs into its README |
| Provider integrity | `.terraform.lock.hcl` with hashes for **every platform** (`tofu providers lock -platform=linux_amd64 -platform=<workstation>`) | CI and local runs use the same verified providers |

**Pull request flow:** fmt → validate → Checkov (source + custom policies) → `tofu test` → plan (saved) → Checkov on the plan → plan comment → gitleaks. **After merge:** approval in the `apply` environment → apply the saved plan. For `envs/aws`, applies are done only by the demo workflows (never on merge), so merging never starts a paid stack.

**Deliberately not used:** tfsec or Trivy's OpenTofu scanning (they overlap heavily with Checkov); Atlantis, Terraform Cloud or Spacelift (GitHub Actions with OIDC, Environments and saved plans covers a single maintainer); OPA/Conftest (Checkov custom policies cover the project's rules).

### Image build pipeline (`russetleaf-wordpress`, `russetleaf-llm-summarizer`)

Both images are built in **GitHub Actions** and only reach GHCR after passing code, dependency, build and image checks; every release is signed, attested and recorded in the **Rekor** transparency log. The reasoning for the less obvious choices is in [ADR 1013](adr/1013-image-supply-chain.md).

| Stage | Tool | What it does |
|---|---|---|
| Secret scanning | **gitleaks** (pre-commit and CI); **GitHub secret scanning with push protection** (public repos) | Stops secrets entering the repo |
| Dockerfile linting | **hadolint** (includes ShellCheck for `RUN` lines) | Dockerfile correctness and best practices |
| Language linting | **ruff** and **mypy** (Python, summarizer); **PHP_CodeSniffer with the WordPress Coding Standards** and **PHPStan** (PHP, `russetleaf-wordpress`'s must-use plugins and `db.php`) | Style, types and bugs; the WordPress standards include security checks (output escaping, nonces, input sanitization) |
| SAST | **Opengrep**, the open-source fork of Semgrep (Python and PHP; the project's rules plus open rule sets; [ADR 1053](adr/1053-open-source-tools-by-default.md)) | Security bugs in the project's own code |
| Dependency checks | `composer audit`, **pip-audit**; GitHub's **dependency-review action** (public repos) | Known-vulnerable dependencies, before building; the dependency review blocks a pull request that adds one |
| WordPress plugin vulnerabilities | **WPScan** (`russetleaf-wordpress`) | Known plugin and theme vulnerabilities |
| Build configuration | **Checkov** (Dockerfile, workflows, and the Helm chart, with Helm installed beside Checkov, since Checkov skips the `helm` framework when Helm is not on the `PATH`); **zizmor** (GitHub Actions workflow security: actions not pinned to a commit, untrusted input in scripts, risky triggers, credential exposure) | Insecure build and CI configuration |
| Chart checks | `helm lint` against the chart's `values.schema.json`, `ct lint` (chart-testing), **`helm-unittest`**, and `ct install` in the kind cluster | Chart correctness: bad values rejected, templates render what each overlay expects, and the chart installs and becomes ready |
| Build | Docker Buildx | Builds the image (base images pinned by digest) |
| Image checks | **container-structure-test** | The built image runs as non-root, listens on port 8080, has the expected files and no leftover tools |
| Image scanning | **Trivy** with its **vulnerability**, **secret** and **misconfiguration** scanners | Fails on critical vulnerabilities and on any secret baked into a layer; accepted vulnerabilities go in signed **OpenVEX** statements (`.vex/`, each with a justification and review date, attached to the image as an attestation); `.trivyignore` only for secret and misconfiguration findings ([ADR 1035](adr/1035-platform-security.md)); Trivy's **CIS Docker Benchmark** compliance check on each image ([ADR 1036](adr/1036-compliance-frameworks-and-privacy.md)) |
| Tests | Unit tests, Compose smoke test, kind integration tests; the **evaluation gate** (summarizer) | Behavior |
| Publish | Push **by digest** to GHCR (image and chart) | Only after everything above passes |
| Sign | **cosign** keyless (GitHub OIDC → Fulcio certificate) | Signature recorded in **Rekor** |
| SBOM | **Syft** SBOM, attached with **cosign attest** | Attestation recorded in **Rekor** |
| Build provenance | GitHub's **`actions/attest-build-provenance`**, with the build run as a **reusable workflow** | A signed **SLSA provenance** record of how and where the image was built (repo, commit, workflow, runner), stored with the image and, on public repos, recorded in **Rekor**. On its own this is **SLSA Build Level 2**; running the build in a reusable workflow (a shared build workflow each repo's release calls) reaches **Build Level 3** as GitHub documents it |
| Verify | `cosign verify`, `cosign verify-attestation`, `gh attestation verify` on the pushed digest | A broken signature or attestation fails the release, not the deploy |
| Chart signing | **cosign** on the Helm chart (OCI) | Charts are signed like images, verified in CI before the version-bump pull request, and pinned **by digest** in `russetleaf-gitops` |
| Permissions | Workflow token **read-only by default** | `packages: write` and signing permissions granted only to the release jobs |
| Release notes | GitHub release | Image and chart **digests** plus **Rekor log entry** links, so anyone can audit the transparency log (for example, with `rekor-cli`) |
| Repo practices | **OpenSSF Scorecard** (weekly, all four repos) | Scores branch protection, pinned dependencies, token permissions, signed releases and more; badge on each README |

**Pull request flow:** gitleaks → hadolint → ruff/mypy or PHPCS/PHPStan → Opengrep → `composer audit` / pip-audit → dependency review → Checkov → zizmor → `helm lint` / `ct lint` / `helm-unittest` → unit tests → build → container-structure-test → Trivy → kind integration tests and `ct install` (+ evaluation gate). **Release:** the same checks → push by digest → cosign sign → SBOM attestation → SLSA provenance → verify → release notes → version-bump pull request on `russetleaf-gitops`. **Weekly:** scheduled rebuild, WPScan, Scorecard.

**Deliberately not used:** CodeQL (free on public repos but does not support PHP; Opengrep covers both languages), Docker Scout, Snyk Container and Grype (overlap with Trivy), Chainguard/Wolfi base images (free tier offers only `latest` tags, which conflicts with pinned versions; worth revisiting).

### Runtime security and compliance

- **Falco** watches running containers (using its modern eBPF driver) and alerts on suspicious behavior. Kyverno only checks resources when they are created; Falco covers what happens after. Custom rules for this design:
    - a **shell started** in a WordPress pod (and, from Phase 2, a summarizer or gateway pod), which normally never happens
    - **any process not on a workload's allow-list** (for example, anything other than `apache2` and `php` in WordPress); see [Process allow-listing](#process-allow-listing)
    - **files written under `/usr/src/wordpress`**, since WordPress code is built into the image and `DISALLOW_FILE_MODS` is set
- **Falcosidekick** sends Falco events at `warning` and above to Alertmanager, labeled `team=security`, which posts them to Slack (`#rl-security`), and every event to Loki's `security` tenant, which Grafana reads. (On AWS, GuardDuty EKS Runtime Monitoring is the managed alternative; Falco runs the same on both clusters.)
- **Falco runs continuously, not on a schedule:** it is a DaemonSet (one pod per node) watching system calls live, so alerts arrive within seconds. Because nothing re-runs it if it stops, **Falco's own health is monitored**: Falco's and Falcosidekick's metrics are scraped by Prometheus (ServiceMonitors), with these alerts (runbooks in `docs/runbooks/`):

| Alert | Fires when | Goes to |
|---|---|---|
| `FalcoNotRunning` | The Falco DaemonSet has fewer ready pods than nodes for 10 minutes (from kube-state-metrics), that is, a node is unprotected | `#rl-security` + `#rl-critical` |
| `FalcosidekickOutputErrors` | Falcosidekick fails to deliver events to Alertmanager or Loki | `#rl-security` |
| `FalcoEventsDropped` | Falco reports dropped system-call events (it cannot keep up, so detections may be missed) | `#rl-security` |

- **API server authorization: only Node and RBAC; ABAC and `AlwaysAllow` off** on both clusters.
    - **On-premises (Talos):** Talos configures the API server with Kubernetes' structured authorization config file (`--authorization-config`), enabling only the **Node** and **RBAC** authorizers. The Talos machine config in `russetleaf-infra` must **never override** it (no custom authorization config, no ABAC policy file). Talos's defaults also turn off anonymous access to the kubelet and use webhook authorization for it (verified on `rl-onprem-cp01`: `kubelet.yaml` has `authentication.anonymous.enabled: false` and `authorization.mode: Webhook`, and an anonymous request to the kubelet API on port 10250 returns **401 Unauthorized**). Checked with `talosctl -n <control-plane-ip> read /system/config/kubernetes/kube-apiserver/authorization-config.yaml`, which must list only `Node` and `RBAC`; documented in `docs/talos-hardening.md`.
    - **Both:** the Kubescape CLI scans flag risky RBAC, such as bindings that grant permissions to `system:anonymous` or `system:authenticated`.
- **Trivy Operator** runs continuously in the cluster, producing CIS compliance reports, vulnerability reports for running images, and configuration audits. Its **compliance results are published as Prometheus metrics** on both clusters, feeding a **Grafana "Compliance" dashboard** that shows both sites side by side, and a `ComplianceFailuresIncreased` alert to `#rl-security` when the number of failing CIS controls rises. This is the continuous compliance signal; kube-bench adds deeper node-level checks on both clusters: on premises a monthly CronJob per node and a run after every upgrade, by Sidero Labs' method with its skip list for Talos, results in Loki and counts in `#rl-security` (see [ADR 3001](../phase-3-aws-russetleaf-dev/adr/3001-kube-bench-eks-only.md)).
- **Kubescape CLI**, run on demand (monthly on premises, once per AWS demo on EKS) from the workstation or the in-cluster CI runners, with **nothing installed in the cluster**: scores each cluster against the **NSA-CISA** and **MITRE ATT&CK** frameworks and analyzes **RBAC** for risky permissions, the one area no other tool here covers. Reports are saved in `docs/` in `russetleaf-gitops`. It complements kube-bench rather than replacing it: kube-bench checks node and control-plane configuration directly on the nodes; Kubescape checks workloads and permissions through the Kubernetes API. The in-cluster Kubescape operator is deliberately not used (0.5–1 GB of memory, mostly duplicating Trivy Operator and Falco); see [ADR 1003](adr/1003-kubescape-cli-not-operator.md).
- **Security Hub** (with the AWS Foundational Security Best Practices and CIS standards) is the **continuous** check of every account's configuration; see [AWS account structure](#aws-account-structure-and-best-practices-security-reference-architecture).
- **Prowler**, as a free **second opinion** across **all the accounts**: a scheduled GitHub Actions workflow in `russetleaf-infra` runs it **monthly**, plus once per AWS demo with the stack up, using a **read-only audit role** in each account through GitHub OIDC. It checks the account's actual settings (IAM users and keys, root MFA, CloudTrail, S3 public access, security groups, encryption defaults) against **CIS AWS Foundations** and **AWS Foundational Security Best Practices**, catching anything configured outside OpenTofu. Reports are kept as workflow artifacts with a summary in `docs/security/` and a short message to `#rl-security`. Deepfence ThreatMapper was considered and not used (its console needs more memory than `rl-onprem-cp01` has, and it duplicates the tools above); see [ADR 1007](adr/1007-prowler-not-threatmapper.md).

### Stateless operation

- **Custom WordPress image** with plugins and themes built in, built by the `russetleaf-wordpress` repo's CI, pushed to the registry, and deployed by Argo CD.
- **Media uploads offloaded to S3** (S3-Uploads or WP Offload Media, chosen in Phase 1 step 5.1), so WordPress pods need no persistent volume (`persistence.enabled: false`). Not EFS, by decision; see [Media storage: S3, not EFS](#media-storage-s3-not-efs-by-decision).
- **WP-Cron turned off** in WordPress (`DISABLE_WP_CRON`) and run as a **Kubernetes CronJob** instead.
- **Outgoing email through Amazon SES** with an SMTP plugin; each site has its own SES domain identity with DKIM.

### Media storage: S3, not EFS (by decision)

Many WordPress-on-AWS guides, including AWS's own reference architecture, put `wp-content` on **EFS**, a shared network filesystem mounted by every server. This project deliberately does not. Media goes to **S3**, and WordPress's code (core, plugins, themes) is **built into the container image**. The reasoning is recorded as an ADR, [ADR 1002](adr/1002-s3-media-not-efs.md).

**Two production patterns, for two kinds of site:**

- **EFS (shared `wp-content`):** traditional or lift-and-shift WordPress on EC2 Auto Scaling groups. It needs no changes to WordPress, so admin-screen plugin installs, caching plugins and plugins that write files all just work. The right choice when site owners install plugins themselves.
- **S3 media + immutable images:** containerized, GitOps-managed WordPress, the approach taken by large platforms such as WordPress VIP and Human Made's Altis (which publishes the open-source S3-Uploads plugin for it). This project is this kind of site.

| | EFS (shared `wp-content`) | S3 media + code in the image (this design) |
|---|---|---|
| What is running | Can change at runtime (admin installs, plugin updates, edited files), so it drifts from Git | **Exactly what is in Git**: a signed, scanned image, pinned by digest |
| Rollback | Rolling back the image does not roll back files changed on EFS | Roll back the image version; done |
| Security | A writable code directory is where attackers hide web shells, and they persist across restarts | Read-only root filesystem (Kyverno), Falco alerts on writes to `/usr/src/wordpress`; a compromised pod is replaced clean |
| Performance | PHP reads many small files per request, each over the network (needs careful OPcache tuning) | Code is on local disk in the image; media is served by the CDN straight from S3 |
| Cost | ~$0.30/GB-month, plus throughput charges at scale | ~$0.023/GB-month; the CDN serves media without touching the pods |
| On-premises environment | No EFS on premises; would need an NFS server (more load on 8 GB) | The same S3 approach works identically on premises |
| Staging, ci, promotion | A shared filesystem per environment, kept in sync somehow | Each environment points at its own bucket |

**What it costs:** no plugin installs from the admin screen (every plugin change is a new image through CI and staging, which is the point here); plugins that write files (some caching, form and backup plugins) need checking or a writable scratch volume; the media offload plugin becomes a key dependency.

**When EFS would be the better choice** (also in the ADR): non-technical editors need to install plugins themselves, or the site relies on plugins that must write to `wp-content` and cannot be replaced.

**Offload plugin:** two candidates, compared in Phase 1 step 5.1:

- **S3-Uploads** (Human Made, open source): stores uploads **directly in S3** through a PHP stream wrapper, so nothing is written locally. The best fit for a read-only container.
- **WP Offload Media Lite** (Delicious Brains): writes each upload to the local uploads directory first, then copies it to S3 (and can delete the local copy). Needs a writable `emptyDir` for uploads.

Whichever is chosen must also work with a **custom S3 endpoint**, so the ci tests can use the Moto stand-in.

### Backup and recovery

- **Logical backups** of the russetleaf.dev database to S3 every 6 hours; see [russetleaf.dev database backups](#russetleafdev-database-backups).
- **S3 versioning**, plus cross-region replication for disaster recovery.
- A **restore that has actually been tested**.

### Delivery and operations

- **Infrastructure as code** (OpenTofu) for the AWS accounts and resources, Cloudflare and the Talos cluster.
- **GitOps** (Argo CD) for what runs in the cluster, with **self-heal on by default** (manual sync only for Cilium and the staging Applications), **`ignoreDifferences`** for fields that controllers legitimately change (replica counts set by HPAs and KEDA), and an **`ArgoCDAppOutOfSync`** alert (Prometheus, from Argo CD's `argocd_app_info` metric) when an app stays out of sync or degraded for 15 minutes, which catches drift that self-heal cannot fix. AppProjects **warn about orphaned resources** (objects in managed namespaces that Argo CD does not own), since self-heal only reverts what Argo CD manages ([ADR 1034](adr/1034-kubernetes-threat-model-coverage.md)).
- **Internal certificates** from **cert-manager** with an internal CA, and **trust-manager** distributing the CA bundle (MariaDB TLS and other internal endpoints); public certificates stay with Cloudflare and ACM. See [ADR 1028](adr/1028-internal-pki.md).
- **Cost visibility** with **OpenCost** (cost per namespace, workload and node; Phase 2 adds cost per summary and Bedrock spend), and **AWS billing** for actual costs, with cost alerts and reports in `#rl-costs`; see [Cost monitoring and alerts](#cost-monitoring-and-alerts).
- **Progressive delivery** with **Argo Rollouts**: new WordPress versions (and, from Phase 2, summarizer versions) go out as canaries (for example, 10% → 50% → 100%). An analysis step checks Prometheus metrics (error rate, latency) at each stage and **rolls back automatically** if they get worse. The metrics come from **CloudWatch** on AWS (ALB 5xx rate and response time, through Argo Rollouts' CloudWatch provider) and from the **Cilium Gateway's request metrics** in Prometheus on premises, with the Argo Rollouts Gateway API plugin shifting traffic between versions ([ADR 1044](adr/1044-cilium-gateway-api.md)).
- **Metrics, logs and alerts**: Prometheus, **Loki** (logs, collected by Grafana Alloy; see [Logging](#logging-loki--alloy)), Grafana and Alertmanager, with every alert routed to **Slack** by site and topic; see [Alerting and notifications](#alerting-and-notifications-slack).
- **Deployment notifications**: Argo CD and Argo Rollouts post syncs, failures, canary steps and rollbacks to `#rl-deploys`.
- **AWS Budgets alerts** (Phase 2 adds one on Bedrock spending, in case a bug calls the model in a loop).
- **Tagging**: every AWS resource gets `Project`, `Site`, `Env` and `ManagedBy` tags (plus `Stack=edge|demo` on aws.russetleaf.dev in Phase 3) through the AWS provider's `default_tags`, so leftovers can be found and costs split per site; organization-wide resources (the management, Log Archive, Security and Backup accounts, and the OpenTofu state) are tagged `Site=shared` and `Env=shared`.

### WordPress image and Helm chart

The site uses a **custom image built on the official `wordpress` image** and a **small Helm chart of its own** (Deployment/Rollout, Service, an HTTPRoute on premises or an Ingress on AWS, HPA, PDB, WP-Cron CronJob), both maintained in the `russetleaf-wordpress` repo and released together. The Bitnami WordPress chart is not used: it only works with Bitnami-format images, and Bitnami cut back its free images in 2025. Owning the chart removes that dependency and keeps every setting visible.

**Repos and packages are public early** ([ADR 1030](adr/1030-github-actions-ci.md)): the repos are made public in Phase 1 step 1.1, after a secret scan, which gives free GitHub-hosted CI minutes, and the GHCR packages are made public at first push.

**Where images and charts are hosted:** on **GitHub Container Registry (GHCR)** under the project's GitHub organization: `ghcr.io/russetleaf/russetleaf-wordpress` and `ghcr.io/russetleaf/russetleaf-llm-summarizer`, each holding its image and its Helm chart (as an OCI artifact). Each package is linked to the repo whose CI publishes it. **GHCR packages have their own visibility setting, separate from the repo's:** a package stays **private** even after its repo is made public, until its visibility is changed in the package's settings. While packages are private, both clusters need credentials to pull them: an image pull secret for the kubelet, and OCI repository credentials for Argo CD (both from a GitHub token with `read:packages` only, kept in Secrets Manager and synced by External Secrets). Once the packages are public, both can be removed. While packages are private, GitHub's free-plan limits for private packages apply (roughly 500 MB of storage and limited transfer), so either make the packages public early or delete old untagged versions automatically. Why GHCR rather than ECR is recorded in [ADR 1004](adr/1004-ghcr-not-ecr.md). **Access and cleanup ([ADR 1035](adr/1035-platform-security.md)):** each package accepts writes only from its own repo's Actions (no personal tokens with `write:packages`); a monthly cleanup workflow deletes untagged versions older than 90 days but never a digest referenced in `russetleaf-gitops` in the last 90 days or one of the last 10 releases, so rollbacks always find their image.

## Networking: Cilium and Hubble

Both clusters run **Cilium** (the choice and its alternatives are recorded in [ADR 1027](adr/1027-cilium-cni.md)), so they share one networking story: the same policy types, the same network-flow visibility (**Hubble**), and the same Grafana dashboards and alerts.

### How Cilium runs on each cluster

| | Talos (russetleaf.dev) | EKS (aws.russetleaf.dev, Phase 3) |
|---|---|---|
| Mode | **Full CNI**: replaces Talos's default Flannel **and kube-proxy** | **Chaining mode** with the Amazon VPC CNI: the VPC CNI still gives pods their VPC IP addresses; Cilium adds policy enforcement and Hubble on top |
| Key settings | Talos machine config: `KubeFlannelCNIConfig` deleted and `KubeProxyConfig` `enabled: false`; Cilium `kubeProxyReplacement: true`, `k8sServiceHost: localhost`, `k8sServicePort: 7445` (Talos's KubePrism API endpoint), plus Talos's documented cgroup and capability settings | `cni.chainingMode: aws-cni`, `cni.exclusive: false`, `enableIPv4Masquerade: false`, `routingMode: native`; the VPC CNI's own network policy enforcement stays **off**, so only one component enforces policies |
| Installed by | Talos, as an inline manifest in the machine config rendered by OpenTofu, so the cluster comes up with networking (nothing, including Argo CD, can run without a CNI); Argo CD then adopts it from `platform/cilium/` and the inline manifest is removed ([ADR 1039](adr/1039-bootstrap-through-talos-inline-manifests.md)) | OpenTofu (Helm provider) right after the cluster and its managed node group are created; Argo CD then manages it |
| New nodes | Fixed hardware | Karpenter NodePools add the startup taint `node.cilium.io/agent-not-ready=true:NoExecute`, so no pod lands on a new node before Cilium is ready on it |

Cilium is installed only once by the bootstrap mechanism (Talos's inline manifests on premises; OpenTofu's Helm provider on EKS, with `lifecycle { ignore_changes }`); from then on, the values in `russetleaf-gitops/platform/cilium/` (with `overlays/onprem` and `overlays/aws`) are the source of truth, and Cilium upgrades go through Git like everything else.

### Policies: CiliumNetworkPolicies, not plain NetworkPolicies

The project uses **`CiliumClusterwideNetworkPolicy`** and **`CiliumNetworkPolicy`** resources instead of standard Kubernetes `NetworkPolicy`, because they can do three things standard policies cannot:

- **Filter outbound traffic by DNS name** (`toFQDNs`). AWS service IP addresses change constantly, so IP-based rules cannot say "WordPress may reach S3". FQDN rules can.
- **Use cluster-wide baselines**: one `CiliumClusterwideNetworkPolicy` sets **default-deny** for every application namespace and allows DNS to CoreDNS (with Cilium's DNS proxy turned on, which FQDN rules need).
- **Filter at layer 7** (HTTP methods and paths) where it is worth it, for example, the summarizer may only call WordPress's REST API.

Each component's policies live in its `base/` (shared by both sites), with per-site differences in the overlays. A summary of the allowed traffic:

| Workload | Allowed inbound | Allowed outbound |
|---|---|---|
| WordPress | From the ingress (the Cilium Gateway on premises; the ALB on AWS), Prometheus | Database (MariaDB in-cluster / RDS Proxy endpoint), Valkey / ElastiCache, and by DNS name only: `*.s3.<region>.amazonaws.com`, `sqs.<region>.amazonaws.com`, `email-smtp.<region>.amazonaws.com`, `sts.<region>.amazonaws.com`, and Google's login endpoints (`accounts.google.com`, `oauth2.googleapis.com`, `openidconnect.googleapis.com`, `www.googleapis.com`) |
| MariaDB (on-premises) | WordPress, the backup Job, Prometheus | `*.s3.<region>.amazonaws.com` (backups) |
| Argo CD | Ingress (UI and API, behind Cloudflare Access), Prometheus | GitHub and GHCR (by DNS name), the API servers it manages, Dex |
| External Secrets | Prometheus | `secretsmanager.<region>.amazonaws.com`, `sts.<region>.amazonaws.com`, the API server |
| cert-manager, Kyverno, KEDA and other operators | The API server (webhooks), Prometheus | The API server (plus specific external endpoints where needed, for example, KEDA → SQS) |
| cloudflared (on-premises) | — | Cloudflare's tunnel endpoints (by DNS name), the Cilium Gateway |

Example (WordPress outbound, simplified):

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: wordpress-egress
spec:
  endpointSelector:
    matchLabels:
      app.kubernetes.io/name: wordpress
  egress:
    - toEndpoints:                       # database and cache (on-premises overlay; AWS uses toFQDNs for RDS Proxy/ElastiCache)
        - matchLabels: {app.kubernetes.io/name: mariadb}
        - matchLabels: {app.kubernetes.io/name: valkey}
    - toFQDNs:                           # AWS APIs by name, not IP
        - matchPattern: "*.s3.us-east-1.amazonaws.com"
        - matchName: "sqs.us-east-1.amazonaws.com"
        - matchName: "email-smtp.us-east-1.amazonaws.com"
        - matchName: "sts.us-east-1.amazonaws.com"
      toPorts:
        - ports: [{port: "443", protocol: TCP}, {port: "587", protocol: TCP}]
```

**Guardrails:**

- **Platform namespaces are default-deny too** (Argo CD, monitoring, logging, External Secrets, Kyverno, cert-manager, Dex, KEDA, Argo Rollouts and others), each with least-privilege egress: for example, Argo CD → GitHub, GHCR and the API server; External Secrets → Secrets Manager and the API server; cert-manager → the API server ([ADR 1033](adr/1033-identity-and-access.md)).
- A **Kyverno generate rule** adds the default-deny baseline's per-namespace allowances when a new application namespace is created, so no namespace is ever left open.
- Policies are tested in CI: rendered and schema-checked with the Cilium CRD schemas (kubeconform), and exercised in the ci kind cluster (which also runs Cilium).
- Falco's "unexpected outbound connection" rule **detects**; the FQDN egress policies **prevent**. Each covers the other's gaps.

### Encryption in transit: Cilium WireGuard

Sensitive connections already use TLS at the application level (WordPress → database, everything → AWS APIs, CloudFront → ALB). On top of that, Cilium's **transparent encryption** encrypts **all pod-to-pod traffic between nodes** with **WireGuard**, with no changes to the applications:

```yaml
encryption:
  enabled: true
  type: wireguard
  nodeEncryption: false        # pod traffic only; node-to-node host traffic is left as is
```

- **On-premises:** the Talos kernel includes WireGuard, so this is a Cilium setting only. WireGuard encrypts traffic **between** nodes; on the on-premises environment, that is traffic between all three nodes (for example, WordPress ↔ the MariaDB primary, MariaDB replication, ARC runners ↔ the gateway). Traffic between pods on the same node never leaves the machine.
- **Cost:** a small amount of CPU for encryption, almost no memory.
- **Check:** `cilium encrypt status` (or `cilium status`) shows WireGuard enabled with a peer for each other node.

### Service mesh (Istio): not used, by decision

The project deliberately has **no service mesh**. The reasoning is recorded as an **architecture decision record (ADR)**, [ADR 1001](adr/1001-no-service-mesh.md):

| What a mesh like Istio would add | How this design already covers it |
|---|---|
| mTLS between services | Cilium WireGuard encryption between nodes, plus TLS on every sensitive connection; per-connection service *identity* checks are the one thing not covered |
| Layer-7 authorization | CiliumNetworkPolicies with layer-7 rules |
| Traffic shifting for canaries | Argo Rollouts (through the Cilium Gateway and the ALB) for code; the LiteLLM gateway for models |
| Retries, timeouts, circuit breaking | The SQS queue with retries and a dead-letter queue; LiteLLM's retries and fallbacks |
| Per-service request metrics | Hubble HTTP metrics, ingress/ALB metrics, and the apps' own OpenTelemetry metrics |

**Why not:** about four services talk to each other (WordPress, summarizer, gateway, model server), so a mesh's benefits are small. Its costs are not: classic Istio adds a proxy to every pod (roughly 50–100 MB each) plus `istiod` (whose chart requests 2 GiB by default), which would take a large share of the on-premises cluster's memory. Istio's lighter **ambient mode** (no per-pod proxies) uses little memory, but on `rl-onprem` it would need three changes to Cilium, one of them turning off the eBPF masquerading chosen in step 2.2, and it brings a second policy system: Cilium cannot see inside the mesh's encrypted tunnels, so Istio, not Cilium, would enforce the rules between mesh workloads. It is also more to upgrade and debug. The vendors' requirements and figures are quoted in [ADR 1001](adr/1001-no-service-mesh.md), reviewed against the built cluster in step 6.4.

**When this would change** (also in the ADR): many more services calling each other, a requirement to verify service identity on every connection (for example, a compliance rule), traffic between several clusters, more memory on the on-premises nodes, or a change to Cilium's masquerading or kube-proxy replacement settings.

**Optional experiment:** try **Istio ambient mode** in a local kind cluster with Cilium (Phase 1 step 6.4), or on EKS during a demo where memory is not tight (Phase 3 step 4.3), and add the findings (memory used, setup issues with Cilium, what it added) to the ADR. Neither site depends on it.

### Hubble: network-flow visibility

- **Hubble** (built into the Cilium agent), **Hubble Relay** (cluster-wide view) and **Hubble UI** are enabled on both clusters. Hubble UI is behind **Cloudflare Access** on premises and reached by `kubectl port-forward` on EKS.
- The `hubble` CLI shows live flows, for example, `hubble observe --verdict DROPPED --namespace wordpress`, which is the first thing to run when a new policy blocks something it should not.

### Hubble and Cilium metrics in Prometheus

Cilium Helm values (both clusters; the label set is kept small to limit memory and storage use):

```yaml
prometheus:
  enabled: true                       # Cilium agent metrics
  serviceMonitor:
    enabled: true
operator:
  prometheus:
    enabled: true                     # Cilium operator metrics
    serviceMonitor:
      enabled: true
hubble:
  enabled: true
  relay:
    enabled: true
  ui:
    enabled: true
  metrics:
    enableOpenMetrics: true
    enabled:
      - dns
      - drop
      - tcp
      - flow
      - port-distribution
      - "httpV2:exemplars=true;labelsContext=source_namespace,source_workload,destination_namespace,destination_workload,traffic_direction"
    serviceMonitor:
      enabled: true
    dashboards:
      enabled: true                   # Grafana dashboards as ConfigMaps, picked up by Grafana's sidecar
      namespace: monitoring
dashboards:
  enabled: true                       # Cilium agent/operator dashboards
  namespace: monitoring
```

What else is needed for this to work:

- **Install order:** the ServiceMonitor resource type comes from the Prometheus Operator, which arrives after Cilium. Install the **`prometheus-operator-crds`** chart (from the **`prometheus-community`** Helm repository, `https://prometheus-community.github.io/helm-charts`) in the first Argo CD sync wave, and have OpenTofu's bootstrap install of Cilium keep its ServiceMonitors **off**; the Argo CD-managed Cilium values then turn them on.
- **Prometheus must look in Cilium's namespace:** in `kube-prometheus-stack`, set `serviceMonitorSelectorNilUsesHelmValues: false` (and the same for PodMonitors and rules) so Prometheus picks up ServiceMonitors from every namespace, including `kube-system` where Cilium runs.
- **Grafana must load the dashboards:** keep `kube-prometheus-stack`'s Grafana dashboard sidecar watching all namespaces (or the `monitoring` namespace the dashboards are written to), with its default `grafana_dashboard: "1"` label.
- **Layer-7 metrics** (`httpV2`) only appear for traffic that a layer-7 policy rule inspects (for example, summarizer → WordPress REST API). That is intended: full HTTP visibility everywhere would cost memory `rl-onprem-cp01` does not have.

**Alerts** (`PrometheusRule`s in `platform/cilium/`, with runbooks, routed by the usual `site` and `team` labels):

| Alert | Fires when | Goes to |
|---|---|---|
| `CiliumAgentNotReady` | A node's Cilium agent is down or not ready | `#rl-critical` + site channel |
| `HubblePolicyDropsSpike` | `hubble_drop_total{reason="POLICY_DENIED"}` rises sharply for a workload (a new policy blocking real traffic, or something probing) | `#rl-security` |
| `CiliumEndpointRegenerationFailing` | Policy updates fail to apply to pods | Site channel |
| `HubbleDNSErrors` | DNS errors (for example, `NXDOMAIN`, `SERVFAIL`) rise, which often breaks FQDN rules | Site channel |

**DNS records for forensics:** Hubble's **flow exporter** writes DNS events (which pod looked up which name, and the answer) to a log file on each node, which Alloy ships to Loki's **`security`** tenant (7 days, visible only to platform admins). Detection stays with Falco, the FQDN policies and `HubblePolicyDropsSpike`; these records reconstruct what happened afterwards. On AWS, Route 53 Resolver query logs in Log Archive do the same for the demo VPC.

**Memory:** the Cilium agent uses roughly 150–300 MB per node, the operator, Hubble Relay and Hubble UI about 200 MB together. On Talos this partly replaces Flannel and kube-proxy. Hubble UI can be scaled to zero when not in use.

## Database access and credentials

The goal is that **no application holds a long-lived database password** where it can be avoided, and that any password that cannot be avoided is **generated by a machine, never seen by a person, and rotated**. On premises that means operator-generated passwords; aws.russetleaf.dev (Phase 3) goes further, with IAM authentication through RDS Proxy (see the Phase 3 design).

### russetleaf.dev: passwords generated in the cluster

IAM authentication does not exist for a self-hosted MariaDB, so the on-premises environment removes the *human* from the password instead:

- **The passwords are generated in the cluster** into **Kubernetes Secrets**: root's by MariaDB Operator, the `wordpress` users' by External Secrets' **`Password` generator** (MariaDB Operator generates only root's; step 4.5, decision 4), each `ExternalSecret` with `refreshPolicy: OnChange`. The operator's `User` and `Grant` resources create the users from them. They are random, never typed, never in Git and never in Secrets Manager: a generator never touches Secrets Manager. There is no backup user: the operator's backup Job connects as root.
- **WordPress reads the generated Secret directly** (same namespace, `wordpress`).
- **Rotation without downtime: two alternating users.** MariaDB has no way to give one user two valid passwords during a change, so WordPress has **two database users**, `wordpress_a` and `wordpress_b`, with identical grants and their own generated Secrets. WordPress reads whichever is **active** from a `wordpress-db-active` Secret. Rotation gives the inactive user a new password, switches WordPress to it, and only then changes the old user's password, so a valid login exists at every moment. The **rotation job** (below) does this every quarter.
- **TLS on every connection:** TLS turned on in MariaDB Operator (certificates from cert-manager's internal CA) and **required by the server** (`require_secure_transport = ON`, TLS 1.3 only, which MariaDB Operator writes whenever TLS is on), so WordPress, replication, the backup Job (which connects as root) and the operator itself can only connect over TLS; `REQUIRE SSL` on the users as a second layer. Credentials and data never cross the network in clear text, even inside the cluster ([ADR 1043](adr/1043-database-encryption.md)).
- **Encrypted at rest:** the database volumes lie on Talos's TPM-sealed encrypted partition; backups use a customer-managed KMS key.
- **Staging** has its own MariaDB with its own generated passwords; nothing is shared with production.
- **Optional later:** fully passwordless on premises with **client certificates** (MariaDB's `REQUIRE X509`, certificates issued by cert-manager). Confirm MariaDB Operator supports certificate-based users before planning on it.

### russetleaf.dev: Valkey ACL users

The on-premises Valkey is reachable only from WordPress (CiliumNetworkPolicy), but a policy mistake, or anything that gets past it, would otherwise give full read and write access to the cache, including the ability to rewrite cached posts and options. Valkey therefore also requires a password, as a second layer. The reasoning, for Valkey and the rotation job below, is recorded in [ADR 1047](adr/1047-in-cluster-credentials-and-rotation.md):

- **ACL users, not one shared password:** the `default` user is **disabled**; **`wordpress`** may use the data commands the object-cache plugin needs, including `FLUSHDB` (for `wp cache flush`), but no administrative commands (`CONFIG`, `DEBUG`, `MODULE`, `ACL`, replication); **`exporter`** has only what `redis_exporter` reads (`INFO`, `PING`, `SLOWLOG`, `LATENCY`, `CLIENT LIST` and similar); **`admin`** has everything, and is used only for recovery and forensics (for example the `valkey-cli --rdb` cache dump in the compromised-container runbook).
- **Generated in the cluster, never in AWS:** an `ExternalSecret` uses **External Secrets' `Password` generator** to create the passwords, and the Valkey project's chart hashes them into Valkey's ACL file when the pod starts. Nothing outside the cluster needs these passwords, so they are not in Secrets Manager or Git, and nobody types them. After a rebuild they are simply generated again. The `ExternalSecret` has `refreshInterval: 0` and `refreshPolicy: OnChange`, so `force-sync` regenerates the passwords and nothing else does: passwords change only when the rotation job asks. With the default `Periodic` policy, External Secrets ignores `force-sync` once `refreshInterval` is `0` ([ADR 1047](adr/1047-in-cluster-credentials-and-rotation.md)).
- **Each client gets only its own key:** WordPress reads only the `wordpress` password, and the exporter sidecar only the `exporter` one.
- **If authentication fails,** the Redis Object Cache plugin's graceful mode (`WP_REDIS_GRACEFUL`, on by default) falls back to the database, so a password mismatch makes the site slower, not unavailable. The `wordpress_object_cache_hit_ratio` alert catches it.
- **aws.russetleaf.dev** uses ElastiCache's AUTH token instead, regenerated on every `demo-up` (see the Phase 3 design).

### russetleaf.dev: the rotation job

A **`secret-rotation` CronJob** (`platform/secret-rotation/`) rotates the passwords that the cluster generates for itself, **quarterly and automatically**, so the schedule does not depend on anyone remembering it:

1. **MariaDB `wordpress` user:** give the inactive user (say `wordpress_b`) a new password by writing a new value to its Secret, through its `ExternalSecret`'s `force-sync` annotation (External Secrets also replaces a Secret edited or deleted by hand, so the job never touches it), which MariaDB Operator applies with `ALTER USER`; then confirm a login with it works. Copy its credentials into `wordpress-db-active`, restart WordPress (its Rollout from step 6.2, a Deployment before that), and wait until it is healthy. Confirm no sessions remain for `wordpress_a`, then give `wordpress_a` a new password too, so the old one is useless wherever it may have been copied.
2. **MariaDB root,** which the backup Job connects as: a new value in its Secret, which MariaDB Operator applies with `ALTER USER` on `root@localhost` and `root@%`, reverting a failed change; the next scheduled backup uses it, and the backup-age alert catches a failure.
3. **Valkey:** trigger the `ExternalSecret` to regenerate (the `force-sync` annotation), restart Valkey (it starts empty, as after any restart), then restart WordPress so it picks up the new `wordpress` password. Between the two restarts, WordPress runs without the cache.
4. **Report:** the job posts nothing itself and holds no Slack token. From kube-state-metrics, Alertmanager posts a notice of each successful run, `SecretRotationSucceeded`, to `#rl-deploys`. A failed run, or no successful run for 100 days, fires **`SecretRotationFailed`** in `#rl-security` (decision log, 2026-12-26).

The job's ServiceAccount may only read and update the named Secrets, annotate the named `ExternalSecret`s and restart the named workloads; it is on the expected-readers list of the `KubeUnexpectedSecretRead` audit alert. Argo CD **ignores the restart annotations** (`ignoreDifferences` on `kubectl.kubernetes.io/restartedAt` and the Rollout's `restartAt`), so self-heal does not undo a rotation. Running the job by hand rotates everything at once, which is also the **first response to a leak** of any of these passwords (`credential-leak.md`). The operator applies changed passwords, re-applies them at every reconcile, and rotates root, as [ADR 1043](adr/1043-database-encryption.md) records.

## Admin sign-in with Google

Admins and editors sign in to WordPress with their **Google Accounts**, using **OpenID Connect (OIDC)**; there are no WordPress passwords for people. Site visitors do not log in. The admin area is also protected **at the edge**, so attackers cannot even reach the login page. The reasoning is recorded in [ADR 1008](adr/1008-google-sign-in-for-admins.md).

### How it works

| Piece | russetleaf.dev (on-premises) | aws.russetleaf.dev (AWS, Phase 3) |
|---|---|---|
| **Edge layer** (in front of `/wp-admin/*` and `/wp-login.php`) | **Cloudflare Access**, with **Google** as its login provider (already used for Grafana, Argo CD and Hubble UI) | The **ALB's built-in OIDC authentication** rule with Google, on those paths only (a separate Ingress in the same ALB group) |
| **WordPress login** | An **OIDC client plugin** built into the image, with Google as the provider | Same plugin and image |
| **Google OAuth client** | Its own client, redirect URLs for russetleaf.dev and staging.russetleaf.dev | Its own client, redirect URL for aws.russetleaf.dev |
| **Client secret** | Secrets Manager → External Secrets | Secrets Manager → External Secrets |

An admin signs in once with Google at the edge, then once more (one click, no password) in WordPress.

**Google Cloud setup (free):** one Google Cloud project with an OAuth consent screen using only the basic scopes (`openid`, `email`, `profile`), and an OAuth client per site (and one for local testing). With only basic scopes, Google's app review is not usually required; until the app is published, only listed test users can sign in (check Google's current rules). OAuth clients for web apps are created in the Google Cloud console and documented in `russetleaf-infra`'s README, since they cannot be fully managed with OpenTofu; their secrets are stored in Secrets Manager.

**The plugin:** a generic OIDC client plugin (for example, "OpenID Connect Generic Client"; check current maintenance before choosing), pinned in `composer.json` (through WPackagist) and configured entirely from **environment variables and constants** (client ID, client secret, endpoints, allowed emails), never from the admin screen.

### Rules

- **Allow-list:** only listed email addresses (or one Google Workspace domain) get a WordPress account; anyone else is refused, even with a valid Google login.
- **No password logins for people:** password login on `/wp-login.php` is turned off for all user accounts.
- **Application passwords stay enabled for the REST API**, because staging's smoke tests (and, from Phase 2, the post-summarizer) log in that way. Whatever turns off password logins must not block application passwords.
- **Break-glass access:** if Google sign-in is unavailable, an admin is recovered with `wp-cli` inside the cluster (for example, a one-off Job or `kubectl exec`), never by re-enabling password logins.

### Supporting changes

- **CiliumNetworkPolicy:** WordPress may reach Google's login endpoints by DNS name (`accounts.google.com`, `oauth2.googleapis.com`, `openidconnect.googleapis.com`, `www.googleapis.com`).
- **ci tests:** a **mock OIDC provider** (for example, Dex or a mock OAuth2 server) in the kind cluster, so sign-in is tested without real Google Accounts.

### Cost

**$0.** Google's OAuth for basic sign-in is free, the plugin is open source, Cloudflare Access is free for up to 50 users, and the ALB's OIDC rule adds no charge. **No AWS components are required**; Secrets Manager (already in use) holds the client secrets. Amazon Cognito is not needed.

## Site design and branding

russetleaf.dev is the project's public site, so it gets a **custom design and a logo**, built the same way as everything else: in Git, reviewed, and shipped in the image. The reasoning is recorded in [ADR 1025](adr/1025-site-design-in-git.md).

### A block theme kept in Git

Modern WordPress **block themes** are styled through `theme.json` (colors, typography, spacing), templates and patterns. The **Site Editor** can change them, but it saves those changes **in the database**, which would let the live site drift from Git. So:

1. **Design locally** in the Docker Compose WordPress, using the Site Editor and AI help.
2. **Export to files** with the **Create Block Theme** plugin (from the WordPress team) as the project's own theme, `russetleaf`.
3. **Commit** it to `russetleaf-wordpress/themes/russetleaf/` and build it into the image like any other theme; the same image serves both sites.
4. **Lock the Site Editor in production:** a small must-use plugin removes the ability to change the theme's templates and global styles, so the design only changes through a pull request (and the staging and promotion pipeline).

### Using AI to design it quickly

- **A short design brief** (audience, tone, colors, the russet-leaf idea, a few reference sites) given to Claude, which generates the block theme: `theme.json` (palette, typography, spacing, a dark-mode variant), templates (home, post, page, archive, 404) and patterns (a hero section, post cards, an "about this project" section linking the repos and ADRs).
- **Iterate with screenshots:** run it locally, take screenshots and show them to Claude, which can read images and suggest concrete changes.

### Logo and brand assets

- **Logo design:** a simple mark (for example, a stylized russet leaf) plus a "RussetLeaf" wordmark, produced as **SVG** (vector, crisp at any size, tiny, easy to edit). The quickest route is to have Claude write the SVG directly and iterate on it; an AI image generator (for example, Ideogram, ChatGPT's image generation, Adobe Firefly, Midjourney) can be used to explore concepts first, but its raster output then needs **vectorizing** (for example, Inkscape's trace) and cleaning up.
- **Derived assets:** favicon set, WordPress site icon, Apple touch icon, and an **Open Graph share image** for links on social media, all generated from the SVG; the theme's **palette is derived from the logo**.
- **Checks before public use:** the image generator's **commercial-use terms** (if one was used); that purely AI-generated images may not be protectable by copyright in some jurisdictions; and a quick **trademark search** for "RussetLeaf".
- Brand assets live in `russetleaf-wordpress/brand/` (source SVG, exported icons, the palette).
- **Not GPL:** the logo and everything derived from it are **reserved** (all rights reserved), unlike the rest of the repos, which are GPL v3.0; `brand/README.md` says so. The image build copies the icons from `brand/` into the theme, and the theme refers to the logo file rather than inlining its SVG. The palette and the theme stay GPL. The reasoning is recorded in [ADR 1049](adr/1049-licensing.md).

### Front-end quality gates

In `russetleaf-wordpress` CI and the staging gate:

- **Visual regression tests:** **Playwright** screenshots of key pages (the home page, a post, an archive, light and dark mode, mobile and desktop widths) compared with approved baselines; any unexpected change fails the check until a new baseline is approved in the pull request.
- **Accessibility checks:** **axe-core** (through Playwright) on the same pages, failing on serious issues (contrast, headings, alt text, keyboard navigation).
- **Lighthouse CI** performance budgets (page weight, Largest Contentful Paint, total blocking time), complementing the k6 load tests.

## WordPress monitoring

Prometheus **scrapes** (pulls) metrics from HTTP endpoints; nothing pushes to it. As in most production setups, WordPress is monitored mainly through **exporters around it** (ingress, web server, database, cache, synthetic probes), plus one small **custom metrics plugin** for the few things only WordPress knows. No third-party "WordPress Prometheus" plugin is used: the ones available tend to be small, sparsely maintained, and export generic counts that are not useful for alerting.

### What is monitored, and how

| Layer | What it shows | russetleaf.dev (on-premises) | aws.russetleaf.dev (AWS, Phase 3) |
|---|---|---|---|
| Requests (rate, errors, latency) | Is the site healthy for visitors? | Cilium Gateway (Envoy) metrics | ALB metrics from CloudWatch |
| Web server / PHP | Busy vs idle Apache workers, saturation | **`apache_exporter`** sidecar reading Apache's `mod_status` page (localhost only) | Same |
| Database | Connections, slow queries, errors | **MariaDB Operator's built-in metrics** (mysqld-exporter sidecar) | RDS and RDS Proxy metrics from CloudWatch |
| Object cache | Hit ratio, memory, evictions | **`redis_exporter`** (works with Valkey) | ElastiCache metrics from CloudWatch |
| Synthetic checks inside the cluster | Do key pages and the REST API respond correctly? | **`blackbox_exporter`** probing `/`, `/wp-login.php` and `/wp-json/` | Same |
| WordPress itself | Application health | **Custom metrics plugin** (below) | Same |
| Request traces | Which code or query is slow, and where a summary job spent its time | OpenTelemetry → Alloy → Tempo, **always on** (sampled) | Same, **on for every demo** |

(If the image is ever switched from Apache to PHP-FPM + nginx, use **php-fpm_exporter** instead of `apache_exporter`.)

### The custom metrics plugin

A must-use plugin in `russetleaf-wordpress` (`mu-plugins/metrics/`) exposes a handful of metrics specific to this project:

| Metric | Meaning | Used for |
|---|---|---|
| `wordpress_cron_overdue_events` | WP-Cron events past their due time | Shows whether the WP-Cron CronJob is running; alert if it keeps growing |
| `wordpress_object_cache_hit_ratio` | From the Redis Object Cache plugin's stats | Warns when caching stops working (database load rises) |
| `wordpress_info{version, php_version, image_version}` | What is actually running | Checking rollouts; spotting version drift between sites |
| `wordpress_posts_published`, `wordpress_comments_pending`, `wordpress_users` | Counts | Dashboards only |

How it is built safely:

- **Never on the public site.** Metrics are served on a **separate internal port** (a second Apache listener, for example, 9117), not under the public site's URLs. The ingress never routes to that port, and a **CiliumNetworkPolicy** allows only Prometheus to reach it.
- **Cheap to scrape.** Values are cached for about a minute (in Valkey or a WordPress transient), so a scrape does not run database queries each time.
- **Shipped with the chart:** the WordPress chart includes the `apache_exporter` sidecar, a `ServiceMonitor` for both the exporter and the metrics port, and `PrometheusRule` alerts with runbooks (`WordPressCronBacklog`, `WordPressObjectCacheHitRatioLow`, `WordPressApacheWorkersSaturated`, `WordPressSyntheticProbeFailing`).
- **Tested:** a unit test for the output format, and a ci test that scrapes the endpoint in the kind cluster.

### Request tracing

Traces of page requests are covered in [Tracing (Tempo + OpenTelemetry)](#tracing-tempo--opentelemetry): always on in the on-premises cluster (sampled). Phase 2 extends them through the AI summary pipeline.

### Cost and memory

$0. The exporters are small (roughly 20–50 MB each); the custom plugin adds nothing measurable. Only Tempo (see the tracing section) uses noticeable memory.

## Logging (Loki + Alloy)

Both sites send all logs to **Grafana Loki**, collected by **Grafana Alloy**, so logs survive pod restarts, evictions and deleted staging runs, and can be searched in Grafana next to the metrics. The reasoning is recorded in [ADR 1005](adr/1005-loki-alloy-for-logs.md).

### Components

| Piece | What it does | Configuration |
|---|---|---|
| **Loki** (single-binary mode) | Stores and indexes logs; queried from Grafana | Index and log data in an **S3 bucket** per site (lifecycle rules matching retention), a small local cache volume; **7-day retention** on premises, **14 days** for aws.russetleaf.dev (its bucket is in the always-on edge stack, so demo logs can be reviewed afterwards); two tenants, `apps` and `security`, with the `security` tenant kept **90 days** ([ADR 1058](adr/1058-security-detections-as-code.md)) |
| **Grafana Alloy** (DaemonSet, one per node) | Collects every container's logs and sends them to Loki | Adds a **small, fixed label set**: `site`, `env`, `cluster`, `namespace`, `app`, `container`. Everything else (pod name, request IDs) stays in the log line or as structured metadata, because Loki's cost grows with the number of label combinations. Drops noisy debug lines and health-check access logs before sending. Masks obvious secrets (tokens, passwords in query strings) |
| **Talos system logs** (on-premises) | Kubelet, etcd and Talos service logs from the nodes themselves | Talos's machine logging setting sends them as JSON to Alloy on each node (a host port), so node-level problems are searchable too |
| **Log-based alerts** | Alerts on log patterns that metrics cannot see | Loki's **ruler** evaluates log queries and sends alerts to the same **Alertmanager → Slack** routing (by `site`, `env` and `team`) |
| **Grafana correlation** | From a metric spike to that pod's logs for the same time window (and to its traces, if Tempo is on) | Loki added as a Grafana data source, with links between dashboards, logs and traces |

Alloy needs to read log files on each node and listen on a host port for Talos's logs, so it gets a narrow **Kyverno `PolicyException`** (host paths and the host port only), like the other node-level agents.

### Log-based alerts (examples)

| Alert | Fires when | Goes to |
|---|---|---|
| `WordPressPHPFatalErrors` | PHP fatal errors appear in WordPress logs more than a few times in 5 minutes | Site channel |
| `LokiIngestionErrors` | Alloy cannot deliver logs to Loki | Site channel |

Each has a runbook in `docs/runbooks/` and a test of its log query.

### Privacy

Logs can contain visitors' IP addresses and occasionally email addresses. Short retention (7 and 14 days; 90 days for the security tenant, which holds sign-in requests), masking in Alloy, and access to Grafana only through Cloudflare Access (on-premises) or port-forward (AWS) keep that in check. **Security logs are separate:** the API audit log, Argo CD audit events and runtime-security events go to a separate Loki tenant (`security`), visible only in a Grafana **Security** organization whose members are platform admins ([ADR 1035](adr/1035-platform-security.md)). Staging logs come from scrubbed data. The full record of personal data, its retention and how requests are handled is in [Compliance and privacy](../overview.md#compliance-and-privacy).

### Cost and memory

- **Money:** a few cents a month per site for the S3 buckets.
- **Memory:** Loki in single-binary mode is roughly 200–500 MB, Alloy about 100–200 MB per node. With three nodes there is room for it; still keep retention short, drop noise at the collector and keep labels few.

## Tracing (Tempo + OpenTelemetry)

Traces show how a single request or job moved through the system: which services it touched, what each one did, and how long each step took. Phase 1 traces **page requests** (WordPress, database and cache calls); Phase 2 extends traces through the **AI summary pipeline**. The reasoning is recorded in [ADR 1006](adr/1006-tempo-tracing.md).

### When tracing is on

| | aws.russetleaf.dev (AWS, Phase 3) | russetleaf.dev (on-premises) |
|---|---|---|
| Tempo running | **On for every demo**: EKS has memory to spare, and a live end-to-end trace is a strong demo | **Always on** (`rl-onprem-cp03` has the memory), with sampling to keep volume low |
| Sampling | 100% of traces (demo traffic is low) | Parent-based, ~10% of page requests; 100% of summary jobs (they are rare) |
| Retention | 7 days, in an S3 bucket in the always-on edge stack (so demo traces can be reviewed afterwards) | 3 days, in an S3 bucket |

The instrumentation is **always built into the images**; it only sends traces when an OpenTelemetry endpoint is configured. Turning tracing on or off is a values change in the overlay, not a new image.

### What is traced

| Component | How it is instrumented | Spans it produces |
|---|---|---|
| **WordPress** | OpenTelemetry's **PHP extension** plus **Composer packages** (the SDK, the OTLP exporter, and auto-instrumentation packages for WordPress, database access and HTTP calls from the OpenTelemetry PHP contrib project; check current package names), installed at image build. **No WordPress plugin** is involved: it is enabled by environment variables (`OTEL_PHP_AUTOLOAD_ENABLED`, `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_ENDPOINT`, sampler settings) | The page request, WordPress hooks, database queries, outgoing calls (S3, SQS) |

### Collection and storage

- **Grafana Alloy** (already running on every node for logs) also receives traces over **OTLP** and forwards them to Tempo. No separate collector is needed.
- **Grafana Tempo** in single-binary (monolithic) mode, storing traces in an **S3 bucket** per site, with a small local volume. On premises this is an accepted departure from Grafana's guidance, which does not recommend monolithic mode on Kubernetes for production: the traces are sampled diagnostic data, and a restart loses only those not yet flushed to S3 ([ADR 1006](adr/1006-tempo-tracing.md)). The way up, if trace volume outgrows one binary, is microservices mode with a Kafka-compatible broker, the only scalable mode since Tempo 3.0.
- **Grafana correlation:** trace IDs are included in the services' log lines, so Grafana links **traces ↔ logs** (Loki) and **metrics → traces** (exemplars on latency graphs).

### Privacy

Spans record **metadata only** (routes, durations, status, query timings), never post content or personal data. Phase 2 keeps the same rule for model calls.

### Cost and memory

- **Money:** a few cents a month per site for S3 storage.
- **Memory:** Tempo in single-binary mode is roughly 200–500 MB (only while it runs on premises); the instrumentation adds a little CPU per request when sending.

## Alerting and notifications (Slack)

Every alert and operational event from both sites goes to **Slack**, routed by **site** and **topic**, so problems reach a person instead of sitting in a dashboard.

### Slack workspace and channels

One Slack workspace for the project. The free plan is enough: it keeps 90 days of message history and allows up to 10 apps, and this design uses about five (the custom bot below, GitHub, Amazon Q Developer, the uptime checker and the heartbeat service).

| Channel | What goes there | Sources |
|---|---|---|
| `#rl-costs` | AWS Budgets, Cost Anomaly Detection, Bedrock budget, OpenCost-based alerts (`NamespaceDailyCostSpike`), the weekly OpenCost summary, the per-demo actual-cost report, the demo safety net | Amazon Q Developer in chat applications (formerly AWS Chatbot), Alertmanager, scheduled workflows |
| `#rl-critical` | Critical alerts from **both** sites: site down, database down, backups failing, monitoring dead. The only channel with phone notifications on. | Alertmanager (both clusters), dead man's switch, external uptime checks |
| `#rl-deploys` | Syncs, failed syncs, unhealthy apps, canary progress and automatic rollbacks, merged version-bump pull requests, the password rotation's successful runs | Argo CD Notifications, Argo Rollouts notifications, GitHub, Alertmanager (notices labeled `team=deploys`) |
| `#rl-onprem-alerts` | All russetleaf.dev warning and critical alerts | Alertmanager (on-premises), Cloudflare notifications |
| `#rl-onprem-staging` | Staging test runs: started, passed, failed (with results); staging alerts | `staging-test` workflow, Alertmanager (`env=staging`) |
| `#rl-security` | Falco alerts, Kyverno policy violations, critical vulnerabilities in running images, Kubernetes API audit alerts, GuardDuty and Security Hub findings, DMARC failures and Google Workspace sign-in and admin alerts (step 7.16) | Falcosidekick, Policy Reporter (Kyverno's reporting add-on), Trivy Operator metrics → Alertmanager, Loki ruler, EventBridge → SNS → Amazon Q Developer |

Every message carries a **`site=dev` or `site=aws` label** (or a `[dev]` / `[aws]` prefix), so the shared channels still show which site it came from.

### How alerts are routed

- **Site and environment labels:** each cluster's Prometheus adds `site` (`dev` or `aws`) and `cluster` (`rl-onprem` or `rl-use1`) to everything it sends, as external labels. Workloads carry an `env` label (`staging` or `prod`), which alerts inherit.
- **Alertmanager routing:**
    - `severity=critical` → `#rl-critical` **and** the site's channel
    - `severity=warning` → the site's channel
    - alerts labeled `team=security`, `team=mlops` or `team=cost` → `#rl-security`, `#rl-mlops` or `#rl-costs`; a `team=security` alert with `severity=critical` (such as `FalcoNotRunning`) also goes to `#rl-critical` and the site's channel, through two child routes of the security route (the first sends to `#rl-security` and continues, the second to the critical receiver), so security warnings still reach `#rl-security` only (step 7.1; the two child routes are pending the operator, [7.1 spec](../specs/phase-1/7.1-falco.md) decision 6)
    - `env=staging` alerts → `#rl-onprem-staging` only (never `#rl-critical`)
    - grouped by alert name and site, with repeat intervals (for example, 4 hours for warnings, 1 hour for critical alerts) so ongoing problems do not spam the channel
- **Inhibition rules:** when a site is down, its downstream alerts (WordPress errors, summarizer failures, etc.) are suppressed, so the one alert that matters stands out.
- **One Slack app for the clusters:** a custom Slack app (for example, "russetleaf-bot") with a bot token, used by Alertmanager, Argo CD Notifications and Argo Rollouts. The token lives in **Secrets Manager** and reaches each cluster through External Secrets; it is never in Git. Policy Reporter (step 6.1) and Falcosidekick (step 7.1) post through **incoming webhooks** added to the same app instead, stored the same way (the path of Policy Reporter's depends on where it runs, the [step 6.1 spec](../specs/phase-1/6.1-kyverno.md#decisions)'s decision 9, pending).

### Watching from outside the clusters

A cluster cannot report that it is completely down, so two outside checks back up Alertmanager:

- **Dead man's switch:** Alertmanager's always-firing `Watchdog` alert pings a free heartbeat service, **healthchecks.io**, every few minutes. If the pings stop (cluster down, Alertmanager broken, site internet connection out), the heartbeat service posts to `#rl-critical`.
- **External uptime checks** from **Better Stack**'s free plan, every few minutes, posting to `#rl-critical` only (a site that does not answer is critical, and one Better Stack integration posts to one channel). The heartbeat and the uptime checks use different providers, so one provider's outage cannot silence both outside checks; UptimeRobot's free plan has no Slack integration ([ADR 1053](adr/1053-open-source-tools-by-default.md) records Better Stack as an exception):
    - russetleaf.dev must return 200

### AWS and Cloudflare alerts

- **AWS:** CloudWatch alarms (ALB 5xx, RDS CPU/storage/connections, ElastiCache memory), AWS Budgets and Cost Anomaly Detection publish to **SNS** topics, which **Amazon Q Developer in chat applications** forwards to Slack. All of it is defined in `russetleaf-infra` OpenTofu (an `alerting` module).
- **Cloudflare:** notifications for tunnel health and security events go to a Slack webhook (`#rl-onprem-alerts`).

### Alerts as code

- Alert rules are `PrometheusRule` resources in Git (in each component's `base/`, plus the summarizer's chart), tested in CI with **`promtool test rules`**.
- Every alert has `severity`, `summary`, `description` and a **`runbook_url`** pointing to `docs/runbooks/<alert>.md` in `russetleaf-gitops`: what it means, how to check, how to fix.
- **Runbook structure:** every runbook follows `docs/runbooks/TEMPLATE.md` in `russetleaf-gitops`: a short header (alert name, severity, components, related ADRs), then **Summary**, **Symptoms**, **Impact**, **Checks** (the exact commands and queries), **Likely causes**, **Fixes** (each with its risk, whether it is reversible, and whether it is a Git change or a command), **Escalation** and **Related** (dashboards, postmortems). The consistent structure makes runbooks quick to follow under pressure, and lets Phase 2's AI assistant find and cite the right fix ([ADR 2007](../phase-2-ai-mlops/adr/2007-ai-diagnosis-and-remediation-proposals.md)).
- **Every alert must be actionable.** If nobody would act on it, it is a dashboard panel, not an alert. A monthly review removes or tunes noisy alerts.
- Alertmanager's routing config lives in `platform/monitoring/` (with `overlays/onprem` and `overlays/aws` setting the site-specific receivers).

### Incident response and runbooks

Alerts start the response; the incident process and runbooks carry it through. The reasoning is recorded in [ADR 1046](adr/1046-incident-response-and-runbook-index.md).

- **Severity levels:** **SEV1** (site down, data at risk, or a confirmed security incident; act now), **SEV2** (degraded, redundancy lost, or a security signal to investigate; act the same day), **SEV3** (no user impact). SEV1 and SEV2 get a postmortem.
- **The incident thread:** an incident is declared with a message in `#rl-critical`; its thread is the timeline (every command, finding and decision), and becomes the postmortem's timeline.
- **Order of work:** stabilize, preserve evidence (for security incidents, before anything is deleted), recover, then hand off to the breach runbook, credential rotation and the postmortem.
- **Emergency changes outside GitOps:** only in a SEV1 when GitHub or Argo CD is down, or too slow to contain an attack. Auto-sync is turned off for the affected apps, every command is posted in the thread, and a pull request records or reverts the change within 24 hours.
- **Runbooks for incidents, not only alerts:** credential leaks, lost access, etcd recovery, node replacement, a full power cut, WordPress compromise, an exploited vulnerability with no fix, a supply-chain compromise and a bot flood, alongside the alert and rollback runbooks.
- **One index:** every runbook, in every repo, is listed on the docs site's [Runbooks](../runbooks.md) page, with the step that writes it and how it is rehearsed.

### Cost

**$0.** Slack's free plan, the heartbeat service and the uptime checker's free plans, Amazon Q Developer in chat applications, and SNS at this volume are all free.

## Environments and promotion

Changes never go straight to a live site. Every change to the WordPress image or the shared manifests (and, from Phase 2, the summarizer) moves through **local → ci → staging → prod**. In Phase 3, versions reach aws.russetleaf.dev only after they have run on russetleaf.dev.

**Naming:** "dev" in russetleaf.dev is part of the domain name, not an environment. russetleaf.dev is the on-premises environment's **production** site. Environments are labeled explicitly everywhere (Kubernetes labels, Prometheus external labels, AWS tags) with `env=local|ci|staging|prod`, alongside `site=dev|aws`.

### The environments

| Environment | Where it runs | Purpose | When it runs | Cost |
|---|---|---|---|---|
| **local** | The operator's Ubuntu workstation: Docker Compose, plus a local Kubernetes cluster (kind, or Talos in Docker with `talosctl cluster create`) | Fast build-and-try loop for the image, charts and summarizer; rehearse Talos upgrades and manifest changes | On demand | $0 |
| **ci** | A temporary **kind** cluster inside GitHub Actions, created for each pull request | Install the changed charts and run integration tests against **Moto** in server mode (one open-source container standing in for S3, SQS and Secrets Manager) and a **mock LLM** (LiteLLM's mock responses), so no AWS account or model is needed | Minutes per pull request | $0 (GitHub-hosted runners are free for public repos) |
| **staging** | The on-premises cluster, in its own namespaces, at `staging.russetleaf.dev` behind Cloudflare Access | Run each new version against **real** AWS services and real models, with real (scrubbed) content, before production | **On demand only (scale-to-zero):** created for each promotion, deleted when tests finish | ~$0–1/month; ~0.7–1 GB of memory (on `rl-onprem-cp01`), only while running |
| **prod (on-premises)** | russetleaf.dev | The live site | 24/7 | see the on-premises environment costs |

### ci: test clusters in GitHub Actions

- **Charts and images** (`russetleaf-wordpress`, `russetleaf-llm-summarizer`): each pull request creates a kind cluster, installs the chart with the `ci` values (Moto endpoints, mock LLM, test credentials), and runs integration tests:
    - WordPress: the site installs and loads, an upload lands in Moto's S3 bucket, publishing a post sends a message to Moto's SQS queue
- **Manifests** (`russetleaf-gitops`): pull requests render and validate every overlay (as before), and changes to shared platform components are installed into a kind cluster to check they start.
- **Why Moto:** it is Apache-licensed and needs no account or token; LocalStack, planned first, kept changing its free-tier terms, and MinIO, its fallback, cut back its free edition ([ADR 1053](adr/1053-open-source-tools-by-default.md)).

### staging: on-demand, scale-to-zero

Staging exists **only while it is being tested** (scale-to-zero): it keeps the cluster lean and shows an on-demand environment pattern, even though the three-node cluster could now afford an always-on copy (see [ADR 1029](adr/1029-on-demand-staging.md)):

- **Staging Argo CD Applications** (WordPress and a small MariaDB; the summarizer from Phase 2) are in Git under `overlays/onprem-staging`, but with **auto-sync off**. When idle, nothing is deployed and staging uses no memory.
- **The `staging-test` workflow** (in `russetleaf-gitops`, on the in-cluster ARC runners, using an Argo CD account limited to the staging project) runs each time a staging version changes:
    1. Syncs the staging Applications and waits until they are healthy.
    2. Runs the **data Job**: copies the latest russetleaf.dev production backup from S3, imports it into the staging MariaDB, and **scrubs personal data** (user emails, commenter names and emails, application passwords) before anything else touches it.
    3. Runs the **smoke-test Job**: the home page and a few posts load, an upload goes to the staging S3 bucket (Phase 2 adds: publishing a post produces a summary through the real gateway and Bedrock). It also checks that the release left WordPress whole, since a page that loads can hide a broken plugin: core and plugin file checksums (`wp core verify-checksums`, `wp plugin verify-checksums --all`), the active plugins against the expected list (WordPress deactivates a plugin that fails with a fatal error), the database upgrade (`wp core update-db`) against the copy of production data, an authenticated REST API request, no PHP fatal errors or warnings in the logs, and a check for each plugin the site depends on.
    4. Load-tests the **current production version and the candidate back to back in staging** (three runs each, comparing medians): a release more than about 20% slower, or over the error threshold, **fails** (see [Performance and stress testing](#performance-and-stress-testing)).
    5. **Soaks** briefly (for example, 30 minutes), checking Prometheus for errors and crash loops.
    6. Records the results, then **deletes** the staging Applications and their volumes (with cascade), returning staging to zero.
- **Separate everything at runtime:** staging has its own namespaces, MariaDB instance (no Valkey, to save memory), media bucket and Secrets Manager entries (Phase 2 adds its own SQS queue and a **LiteLLM key with its own small Bedrock budget**, sharing the gateway and model with production). Its IAM key can **read** the production backup bucket but write only to staging resources.
- **Alerts:** `env=staging` alerts go only to `#rl-onprem-staging`, never to `#rl-critical`.

### How a change is promoted

1. **Pull request** in `russetleaf-wordpress` or `russetleaf-llm-summarizer`: unit tests, the **ci** kind-cluster tests, and (for the summarizer) the evaluation gate on the on-premises runners.
2. **Release:** CI builds, scans, signs and publishes the image and chart, then the bot opens a pull request bumping the version in **`overlays/onprem-staging`**. It **merges automatically** once `russetleaf-gitops` CI passes.
3. **Staging test:** the merge starts the `staging-test` workflow (above). Results are posted to `#rl-onprem-staging`.
4. **Promotion to prod:** if staging passed, the bot opens a pull request bumping the same version in **`overlays/onprem`** (russetleaf.dev; and `overlays/aws` for aws.russetleaf.dev in Phase 3), with the staging results and release notes attached. **The operator reviews and merges.** If staging failed, the bot posts the failure to `#rl-onprem-staging` and `#rl-deploys`, and nothing is promoted.
5. **Production rollout:** Argo CD syncs russetleaf.dev, and the Argo Rollouts canary is the last check. In Phase 3, the next aws.russetleaf.dev demo deploys the same version.

Infrastructure changes follow the same idea with different tools: OpenTofu modules are tested with **`tofu test`** in CI, Talos version upgrades are rehearsed on a **local Talos-in-Docker cluster** first, and `envs/onprem` changes are planned in CI before being applied.

**Kargo (optional, later):** Kargo, a GitOps promotion tool from the makers of Argo CD, can replace the promotion workflows with a visual pipeline (stages, verification, approvals). It gives a clearer view of each promotion, but its controllers are always on, so add it only if `rl-onprem-cp01` has memory to spare. The workflows above are the lightweight default.

## Performance and stress testing

Performance is tested on purpose, at several levels, not just checked for correctness. The reasoning is recorded in [ADR 1024](adr/1024-performance-and-stress-testing.md).

### Test types

| Test | Load profile | Where | What it shows |
|---|---|---|---|
| **Smoke** | 1–2 virtual users for about a minute | Every staging run | The scripts work; baseline numbers |
| **Load** | Expected traffic for about 15 minutes | Staging; on-premises and EKS production at quiet times | The latency and error SLOs are met at normal load |
| **Stress / breakpoint** | Ramp up until errors or latency pass their limits | On-premises staging; EKS during a demo | The **breaking point**, the **first bottleneck**, **how** it fails (errors or slowdown), and whether it **recovers on its own** once load drops |
| **Spike** | A sudden jump to about 10× normal traffic | EKS (HPA and Karpenter); on-premises | How fast it scales up; whether canary and SLO alerts trip correctly |
| **Soak** | Moderate load for 4–8 hours | On-premises staging, overnight | Memory leaks, connection-pool exhaustion, growing queues |

### How it is run

- **k6** scripts (home page, posts, search, the REST API, admin sign-in through a test identity provider in staging) live in `russetleaf-gitops/perf/`, with **thresholds in code** (for example, 95th-percentile latency under 1 second, errors under 1%) so each run passes or fails.
- **The k6 Operator** runs tests **inside the cluster**, distributed across pods and aimed at the ingress, so tests are not limited by the site's internet connection and do not go through Cloudflare. Its namespace gets a CiliumNetworkPolicy allowing only the ingress as a target, and its images go on the Kyverno registry allow-list.
- **Edge tests** (through Cloudflare or CloudFront, to test caching and the WAFs themselves) use a narrow, **temporary WAF allow rule** for the test source, applied through OpenTofu and removed afterwards, so the WAFs are tested deliberately rather than tripped by accident.
- **Results** go to **Prometheus** (k6's remote-write output), shown in Grafana beside the system metrics (CPU, memory, database, queue depth, Bedrock calls) for the same time window, and are summarized in `docs/performance/`.

### Performance regression gate

The `staging-test` workflow also load-tests the **current production version and the candidate back to back in staging**: same hardware and conditions, minutes apart, a few minutes at expected traffic, **three runs each**, comparing the **medians** of 95th-percentile latency and error rate. A candidate more than about **20% slower**, or above the error threshold, **fails promotion**, in the same way an exhausted error budget does. The gate **waits** while `rl-onprem-cp02` is busy with a summarization burst or a stress test is running, so shared-cluster load does not cause false failures. The comparison is attached to the promotion pull request; production baselines (measured after each promotion) are kept for trends and the capacity plan.

### How results are used

- **SLO targets** ([ADR 1021](adr/1021-slos-and-error-budgets.md)) are set from measured capacity, not guesses.
- The **capacity and cost plan** (strategy documents) uses the on-premises stress and spike results, with the AWS cost of the same capacity calculated on paper (**cost per 1,000 visitors**); Phase 3 replaces the estimate with EKS measurements.
- Each stress test's **first bottleneck** gets an action item (or an explanation of why it is acceptable); the **AI burst** test sets the KEDA limits and the Bedrock budget alert thresholds.

## Cost monitoring and alerts

Costs are tracked from two angles that complement each other. The reasoning is recorded in [ADR 1012](adr/1012-opencost-and-aws-billing.md).

| | **AWS billing** (the actual bill) | **OpenCost** (allocation inside the cluster) |
|---|---|---|
| What it measures | What AWS actually charges: EKS, EC2, RDS, NAT, S3, Bedrock, everything | How each cluster's cost splits across namespaces, workloads and nodes, estimated from **list prices** (AWS on-demand/spot prices on EKS; custom prices for the on-premises hardware, for example, electricity per node) |
| Where | AWS Budgets, Cost Anomaly Detection, Cost Explorer | Both clusters, using each cluster's Prometheus |
| Strength | Exact, and covers everything outside Kubernetes | Shows *which workload* costs what (for example, a namespace's share; with Phase 2, cost per summary) |
| Limitation | Does not see inside the cluster; Cost Explorer data lags about 24 hours | Estimates, not the bill; on EKS its data is **lost at every `demo-down`** (it lives in the demo cluster's Prometheus) |

**OpenCost on both sites, not Kubecost.** Kubecost (now owned by IBM) is built on OpenCost and adds billing reconciliation and its own alerts, but needs more components and memory, and would differ between sites. The per-demo Cost Explorer report below covers reconciliation more simply, and alerts come from Prometheus like everything else.

### Cost alerts (all to `#rl-costs`)

| Alert | Source | Fires when |
|---|---|---|
| Monthly budget thresholds | **AWS Budgets** → SNS → Amazon Q Developer | Spend passes set levels (for example, $50 for the Organization, from the management account; and, as earlier example amounts now pending the operator, $20 and $40 for the demo stack, [Phase 3 step 0.1 spec](../specs/phase-3/0.1-long-lead-items-and-guardrails.md#decisions), decision 3) |
| Unusual spend | **Cost Anomaly Detection** → SNS → Amazon Q Developer | AWS detects an unexpected cost pattern |
| `NamespaceDailyCostSpike` (both) | **OpenCost metrics** → Prometheus → Alertmanager | A namespace's estimated daily cost jumps well above its recent average (for example, a runaway summarizer scaling out) |

The OpenCost alerts are `PrometheusRule`s in `platform/opencost/`, labeled `team=cost` so Alertmanager routes them to `#rl-costs`, each with a runbook.

### Cost reports

| Report | How | Where |
|---|---|---|
| **Weekly allocation summary** (on-premises) | A scheduled GitHub Actions workflow on the in-cluster runners queries OpenCost's API (last 7 days, grouped by namespace) | Top namespaces and their costs posted to `#rl-costs` |
| **Monthly review** | AWS Budgets, Cost Explorer (by `Site`), OpenCost dashboards, Bedrock spend, and every other supplier's bill against the two budgets ([Budgets](#budgets)) | Phase 1's [recurring tasks during the build](plan.md#recurring-tasks-during-the-build), on the first working day of each month |

### Cost allocation tags must be activated

AWS only lets Budgets and Cost Explorer filter by custom tags (`Project`, `Site`, `Env`, `Stack`, `ManagedBy`) after they are **activated as cost allocation tags** in the Billing console, or with OpenTofu (`aws_ce_cost_allocation_tag`, in `russetleaf-infra/envs/org/`, applied in the management account in Phase 1 step 2.0). A tag can only be activated after it has appeared on at least one resource, activation can take up to a day to show, and costs are only tagged from activation onward, so activate them early.

## Change management

Every production change has one record, its **pull request**, which acts as the request for change: the reason, risk, tests, rollback plan, approval (the merge), implementation (Argo CD or OpenTofu applying the merged commit) and verification. Changes are **standard** (proven, pre-authorized procedures: Renovate patches of GitHub Actions and CLI tools, gated image promotions, scheduled machine-credential rotations), **normal** (risk-rated, with a rehearsal and a maintenance window for high-risk changes) or **emergency** (a shortened path during an incident). Changes by hand are recorded by the pull request that updates their setup guide, or by a `change` issue. Argo CD and the OpenTofu drift checks catch changes made outside the process, and failed, rolled-back and emergency changes are reviewed monthly. The process, and how it meets ISO/IEC 27001:2022 control 8.32, SOC 2 CC8.1 and NIST SP 800-53 CM-3, is in [ADR 1063](adr/1063-change-management.md).

## Update strategy

Every update, from a WordPress plugin to a Kubernetes version, arrives as a **pull request**, is **tested by CI**, and is **promoted with the same safety nets** as any other change. Nothing updates itself in place: WordPress's own auto-updates are off (`DISALLOW_FILE_MODS`, `AUTOMATIC_UPDATER_DISABLED`), images are pinned by digest, and charts and OpenTofu versions are pinned. The reasoning is recorded in [ADR 1011](adr/1011-update-strategy.md).

### By layer

| Layer | How updates arrive | How they are tested and rolled out | Cadence |
|---|---|---|---|
| **WordPress core, plugins, themes** (`russetleaf-wordpress`) | **Renovate** pull requests. Plugins and themes are managed with **Composer through WPackagist** (a Composer mirror of the WordPress.org plugin and theme directories), so Renovate can track them | Build → kind ci tests → **staging** → promotion PR to prod → Argo Rollouts canary | Weekly; **security releases within 48 hours** |
| **Base images** (official `wordpress`, Python) | Renovate updates the **pinned digests**; OS patches arrive when a digest pull request is merged, since a rebuild of a digest-pinned base reuses it (how digest updates are merged is pending: [project review](../reviews/project-review-2026-12-27.md) finding 6b, decision 12 in the [step 5.1 spec](../specs/phase-1/5.1-wordpress-image.md#decisions)) | Same pipeline as above | Weekly |
| **Platform components** (Cilium, Argo CD, Kyverno, Falco, Loki, Tempo, etc.) | Renovate in `russetleaf-gitops`, **grouped** into one pull request per component | **Patch versions:** normal changes, merged by hand once CI passes ([ADR 1063](adr/1063-change-management.md)). **Minor and major versions:** read the changelog, try on a **local Talos-in-Docker cluster** first, merge by hand. (Staging does not help here: platform components are shared by staging and prod.) | Weekly review; minors monthly |
| **Talos and Kubernetes** (on-premises) | Versions bumped in `russetleaf-infra/envs/onprem` (Renovate tracks them with a custom version rule) | Take an **etcd snapshot** and an on-demand MariaDB backup; rehearse on a local Talos cluster; check Cilium and other components support the new Kubernetes version; upgrade **Talos one node at a time** (`rl-onprem-cp02`, `rl-onprem-cp01`, then `rl-onprem-cp03`), checking etcd health between nodes, so the site stays up throughout, then Kubernetes (`talosctl upgrade-k8s`). Roll back with `talosctl rollback` | Talos patches monthly; Kubernetes minor versions within a few months of release, staying **within the supported window** |
| **OpenTofu providers and modules** | Renovate (with the lock file) | CI plan, Checkov, `tofu test` | Monthly |
| **CLI tools and GitHub Actions** | Renovate (`.mise.toml`; actions pinned to commit hashes) | CI | Monthly; patches auto-merge |
| **Workstation** (Ubuntu) | Unattended security upgrades | — | Automatic |

### Renovate settings (all four repos)

- **Schedule:** pull requests opened on a weekly window (for example, early Monday), except **security** updates, which open immediately.
- **Grouping:** one pull request per platform component or related set (for example, all Cilium charts and images together), to keep reviews small and rollbacks clean.
- **Auto-merge:** **patch** updates for CLI tools (`.mise.toml`) and GitHub Actions merge automatically once CI passes, three days after their release; everything else, platform chart patches included, waits for review.
- **Dependency Dashboard:** Renovate's dashboard issue in each repo lists every pending update, so nothing is silently ignored.
- **Custom version rules** for versions Renovate cannot find by itself (Talos and Kubernetes versions in OpenTofu, the EKS AMI version).

### Vulnerability-driven updates

- **WordPress plugin vulnerabilities:** Trivy scans operating-system and language packages but does not know about WordPress plugin vulnerabilities, which are WordPress's main risk. **WPScan** (free API token, limited daily requests) runs in `russetleaf-wordpress` CI and on a **weekly schedule** against the current plugin and theme list, failing the build or alerting `#rl-security` on a known vulnerability. That alert starts the 48-hour security release.
- **Running images:** Trivy Operator alerts on new critical vulnerabilities in what is already deployed.
- **AWS and cluster posture:** Prowler and Kubescape reports surface outdated or insecure settings.

### Version-age report

A **monthly scheduled workflow** in `russetleaf-gitops` checks running versions (Talos, Kubernetes, EKS, MariaDB, Valkey, and major platform charts) against their **end-of-life dates** (for example, from the endoflife.date API) and posts anything within 90 days of end of support to `#rl-deploys`. Renovate's Dependency Dashboard covers everything else.

### Safety nets for every update

- **Before:** backups (etcd snapshot, on-demand MariaDB backup) and changelogs read for anything minor or major.
- **During:** ci kind tests, staging (for applications), the Argo Rollouts canary with automatic rollback, Kyverno and Checkov checks.
- **After:** alerts, the `wordpress_info` version metric (which also catches version drift between the two sites), and a quick Grafana review.
- **Rollback:** a Git revert (applications and platform), `talosctl rollback` (Talos), or restoring from a snapshot or backup (data).

### Cadence

- **Weekly:** review and merge Renovate pull requests (patches mostly automatic); scheduled image rebuild; WPScan run.
- **Monthly:** Talos patches; platform minor versions; version-age report; a short maintenance note in the decision log.
- **Quarterly:** Kubernetes minor upgrade on premises, after rehearsing locally.
- **Out of band:** security releases by the deadline for their severity: known-exploited or critical within 7 days (WordPress within 48 hours), high 30 days, medium 90 days ([ADR 1011](adr/1011-update-strategy.md)).

## Disaster recovery

Recovering from losses bigger than a bad change (a destroyed on-premises environment, a compromised or lost AWS account, a regional outage, a lost GitHub or Cloudflare account) is covered by **the [disaster recovery plan](disaster-recovery.md)**: an inventory of every asset and where its copy is, scenarios with data-loss and recovery-time targets and procedures, the bootstrap order from zero, and drills. The decisions are recorded in [ADR 1018](adr/1018-disaster-recovery.md). In short:

- **Rebuild from code** wherever possible (OpenTofu, GitOps, image builds).
- **Copy what cannot be rebuilt outside the workload accounts and region:** the **Backup** account (Infrastructure OU) holds **S3 Object Lock** buckets in **`us-west-2`** (30-day retention) receiving **replicated** copies of the database backups, OpenTofu state and media (CloudTrail logs already live in the **Log Archive** account's locked buckets); aws.russetleaf.dev's database is dumped at every `demo-down` and replicated the same way; a **GPG-encrypted copy** of the russetleaf.dev database dumps and etcd snapshots also goes daily to **Cloudflare R2** with a bucket lock, outside AWS entirely; all five repos (including `russetleaf-docs`) are **mirrored daily** as `git bundle`s.
- **Regenerate secrets** rather than copy them, except account access and the Talos secrets bundle, which live in a **break-glass kit** (password manager, a printed copy of the essentials in a safe, and a GPG-encrypted copy in two cloud drives).
- **Drills:** monthly restores, quarterly restores from the backup account, and a **yearly full "on-premises environment destroyed" rebuild** using only the break-glass kit and the backups.
- **Cost:** a few cents a month.

## Rollback strategy

Every change can be undone, and the way to undo it is decided **before** it is needed. The reasoning is recorded in [ADR 1016](adr/1016-rollback-strategy.md), and each layer has a step-by-step runbook in `docs/runbooks/rollback-<layer>.md`.

### Decision rules

- **Roll back first, investigate after.** If a production change causes user-facing errors (for example, error rate or latency alerts, failed uptime checks) that do not clear within **5 minutes**, roll it back. Debug in staging, not production.
- **Fix forward only when** rolling back is riskier than the fix (for example, after a database schema change; see below), or the fix is trivial, already tested and can ship within **15 minutes**.
- **The default rollback is a Git revert.** Every deployed state lives in Git, so reverting the commit (through a pull request, or directly on `main` in an emergency) returns the cluster to the previous state through Argo CD.
- **Every rollback is recorded:** a note in the decision log (what, why, how long), and a follow-up issue for the root cause.

### By layer

| Layer | Trigger | Mechanism | Started by | Expected time |
|---|---|---|---|---|
| **Application release** (WordPress, summarizer) during the canary | Canary analysis fails (error rate, latency) | **Argo Rollouts aborts** and returns traffic to the previous version | Automatic | Seconds to a minute |
| **Application release** after promotion | Alerts or uptime check after the canary finished | **Git revert** of the version bump in `overlays/onprem` (and `overlays/aws`); Argo CD syncs | Operator | A few minutes |
| **Platform component** (such as Cilium, Kyverno, Argo CD and Loki) | Component unhealthy, or workloads failing after an upgrade | **Git revert** of the chart version or values; see the high-risk components below | Operator | Minutes |
| **Configuration** (overlays, policies, routing) | Anything broken after a merge | **Git revert** | Operator | Minutes |
| **Infrastructure** (OpenTofu) | Problems after an apply | **Git revert**, then review the **new saved plan**; **stop if it destroys stateful resources** (below) | Operator, through the `apply` environment | Minutes to an hour |
| **Talos** (on-premises) | Node unhealthy after a Talos upgrade | **`talosctl rollback`** on the affected node (Talos keeps the previous version) | Operator | Minutes per node |
| **Kubernetes version** (on-premises) | Cluster problems after `talosctl upgrade-k8s` | Minor-version **downgrades are not supported by Kubernetes**: restore from the **etcd snapshot** taken before the upgrade (which is why upgrades are rehearsed locally first) | Operator | An hour or more |
| **Secrets** | A rotation broke a service | Point External Secrets at the **previous version** in Secrets Manager (`AWSPREVIOUS`), then fix the rotation | Operator | Minutes |
| **Data** | Data loss or corruption | Restore MariaDB from S3 backups (≤ 6 hours old), RDS from snapshots or point-in-time restore, S3 objects from **previous versions** | Operator | 15 minutes to a few hours |

### Database schema changes: back up first, then decide

WordPress core upgrades (and some plugin updates) **change the database structure** the first time new code runs. Rolling the image back afterwards can leave old code running against a newer schema.

- **Detection:** CI compares WordPress's database version (`$wp_db_version`) between the old and new images, and plugins flag schema changes in their release notes; such releases are labeled **`schema-change`**.
- **Before promotion:** for a `schema-change` release, the promotion workflow runs an **on-demand MariaDB backup** (and, on AWS, takes a manual RDS snapshot before the demo uses the new version) and waits for it to succeed before the version bump can be merged.
- **If it goes wrong:** either **restore the pre-release backup and roll back the image** (losing any changes made since the release), or **fix forward**. Decide within the 15-minute window above; for a small site with few changes between releases, restoring is usually simpler.
- Staging runs every schema change on a copy of production data first, so most problems are caught there.

### High-risk platform components

Some components can make normal rollback impossible if they break, because rollback itself depends on them:

- **Cilium (networking):** if an upgrade breaks pod networking, Argo CD cannot sync a revert. The Cilium Application uses **manual sync** (not auto-sync), and the recovery path is from the workstation: a Git revert synced by hand, or, when Argo CD cannot sync, `kubectl rollout undo` of Cilium's DaemonSet against the API server (which runs on the host network, so it stays reachable), then the Git revert ([Cilium rollback runbook](../runbooks/rollback-cilium.md)). Argo CD renders charts with Helm but keeps no Helm release, so `helm rollback` does not apply. `talosctl` access is independent of Cilium.
- **Kyverno (admission):** a broken policy or a down Kyverno can block every deployment, including the fix. Kyverno's webhooks **exclude** `kube-system`, `kyverno` and `argocd`, so Argo CD and Kyverno itself can always be repaired; in an emergency, deleting Kyverno's webhook configurations lets deployments through until Kyverno is healthy again (Kyverno recreates them). New policies always start in audit mode. Kyverno's admission controller runs **three replicas** across the nodes and security policies **fail closed** with short timeouts; **ValidatingAdmissionPolicy** backstops (allowed registries, no `cluster-admin` bindings, no token Secrets) still apply while Kyverno's webhooks are removed ([ADR 1035](adr/1035-platform-security.md)).
- **Argo CD:** if Argo CD itself is broken, roll back its Deployments with `kubectl rollout undo` from the workstation, revert the change in Git, then re-sync.
- **External Secrets:** if it stops syncing, existing Kubernetes Secrets keep working; revert the chart, and use `AWSPREVIOUS` for bad secret values.

### OpenTofu: protect what cannot be recreated

Reverting OpenTofu code does not always undo infrastructure cleanly. Stateful resources carry **`lifecycle { prevent_destroy = true }`**, so no plan (including a revert's) can delete them without a deliberate code change: the OpenTofu state bucket, the media, backup, log, trace and model mirror buckets, the Route 53 hosted zone, the CloudFront distribution and the Secrets Manager entries. RDS final snapshots are not managed by OpenTofu, so they survive any plan.

### Rollback drills

- **Monthly, in staging:** roll back a release (Git revert), abort a canary, and restore a backup, timing each.
- **Once per quarter on premises:** rehearse a Talos rollback on a local Talos-in-Docker cluster, and the Cilium and Kyverno recovery paths in a kind cluster.
- Times are recorded in the decision log and compared with the expected times above.

## On-premises environment: hardware, backups and costs

The full AWS stack costs too much to run 24/7 for this site's traffic and budget. Instead:

- Keep the **complete AWS design in OpenTofu on GitHub**, with CI, so anyone can review it.
- Run **russetleaf.dev all the time on a three-node, highly available on-premises Talos cluster**, published through a Cloudflare Tunnel.
- Use **real AWS services where they are cheap** (S3, Secrets Manager, SES, IAM; SQS and Bedrock from Phase 2).
- In Phase 3 (optional), bring up **aws.russetleaf.dev's full AWS stack only for short demos**; see the Phase 3 design.

### On-premises hardware

The three nodes are small-form-factor business PCs with 35 W Intel "T" processors. Hostnames follow the project's [naming convention](adr/1041-naming-convention.md); addresses are on the server network ([ADR 1040](adr/1040-server-network-and-wireguard.md)).

| Hostname | Model | CPU | RAM (max) | Disk | Network | Address | Role |
|---|---|---|---|---|---|---|---|
| `rl-onprem-cp01` | Lenovo ThinkCentre M710q Tiny | Intel Core i5-6400T, 4 cores, 2.2 GHz | 8 GB DDR4 (32 GB) | 256 GB NVMe SSD | 1 GbE, Intel | `10.10.0.11` | Control plane + **secondary workloads**: a WordPress replica, the **MariaDB replica**, the second cloudflared replica |
| `rl-onprem-cp02` | Dell OptiPlex 3050 Micro | Intel Core i5-6500T, 4 cores, 2.5 GHz | 8 GB DDR4 (32 GB) | 256 GB SSD | 1 GbE, Intel | `10.10.0.12` | Control plane + general workloads: the CI runners and staging runs. In Phase 2 it becomes the **dedicated LLM node** (it has the faster of the two 4-core CPUs) |
| `rl-onprem-cp03` | Dell OptiPlex 5060 Micro | Intel Core i5-8500T, 6 cores, 2.1 GHz | 16 GB DDR4 (32 GB) | 256 GB NVMe SSD | 1 GbE, Intel | `10.10.0.13` | Control plane + **main workloads**: Argo CD, monitoring, Loki, Tempo, platform services, a WordPress replica, the **MariaDB primary** |
| (virtual IP) | — | — | — | — | — | `10.10.0.10` | The Kubernetes API, held by one healthy node at a time |
| `rl-onprem-rt01` | TP-Link ER605 (v2) | — | — | — | 1 GbE, 5 ports | `10.10.0.1` (LAN) | Server network router, firewall and WireGuard server |
| `rl-onprem-sw01` | TP-Link TL-SG105 (unmanaged) | — | — | — | 1 GbE, 5 ports | — | Connects the router and the three nodes (one port spare) |
| `rl-onprem-ws01` | Dell OptiPlex 9020 | — | — | — | — | Main network (DHCP) | The operator's Ubuntu workstation; reaches the server network over WireGuard ([ADR 1040](adr/1040-server-network-and-wireguard.md)) |
| (main network) | TP-Link TL-PA4010 KIT (two AV600 powerline adapters, paired) | — | — | — | Over the electrical wiring; 1 × 10/100 Mbps Ethernet each | — | Carries the server network's internet traffic from the ER605 to the ISP router (SAX1V1K), passing the ER605's own MAC address; limits it to 100 Mbps |

The numbers follow the order the machines joined the on-premises environment; `rl-onprem-cp03` was bought for the three-node cluster ([ADR 1020](adr/1020-three-node-ha-onprem-cluster.md)). The maximum memory figures are the manufacturers' published limits (`rl-onprem-cp02`'s from Dell's OptiPlex 3050 Micro manual, checked 2026-12-11; the others as recalled at the time of writing); check them before buying memory. The models are those each node's firmware setup shows, not its case label.

**Network cards:** all three are Intel (I219-series on these models), so the Talos image needs no extra network firmware.

**TPM:** all three have TPM 2.0 (confirmed), which Talos uses to seal the disk-encryption keys.

**Storage:** 256 GB per node is enough: Talos's system partitions, container images, and the small local volumes (MariaDB, Prometheus with 15-day retention, the Loki and Tempo caches) fit with room to spare, since logs, traces, backups and media are in S3.

All three nodes are **control-plane nodes** that also run workloads, so etcd keeps quorum and the Kubernetes API stays up when any one node fails; **Talos's shared virtual IP** gives the API a single address that moves to a healthy node. The layout is recorded in [ADR 1020](adr/1020-three-node-ha-onprem-cluster.md).

**Disk encryption:** Talos encrypts each node's system-state and data partitions, **sealed to the node's TPM 2.0** ([ADR 1031](adr/1031-kubernetes-component-hardening.md)).

**Disks:** all three nodes have **SSD or NVMe** storage, which etcd needs, because it runs on every node and is sensitive to disk latency.

**Memory budget** (Phase 1, estimates with every tier installed, including Advanced; Phase 2's additions are in its design doc):

| Node | Main memory users | Estimated use |
|---|---|---|
| `rl-onprem-cp03` (16 GB) | Talos control plane and etcd (~1.5 GB), Prometheus/Grafana/Alertmanager (~2 GB), Argo CD (~0.7 GB), Loki and Tempo (~0.8 GB), platform services (Kyverno, External Secrets, Trivy Operator, OpenCost, Argo Rollouts: ~2 GB), node agents (Cilium, Falco, Alloy: ~0.7 GB), MariaDB primary and a WordPress replica (~1.3 GB), Backstage with PostgreSQL (~1.2 GB), Chaos Mesh, CrowdSec and Tetragon (~0.6 GB) | **~11–14 GB** |
| `rl-onprem-cp01` (8 GB) | Talos control plane and etcd (~1.5 GB), node agents (~0.7 GB), a WordPress replica, the MariaDB replica, a cloudflared replica (~1.5 GB), staging runs while they exist (~1 GB) | **~4.5–5 GB** |
| `rl-onprem-cp02` (8 GB) | Talos control plane and etcd (~1.5 GB), node agents (~0.7 GB), CI runners while running (~0.5–1 GB), and overflow from `rl-onprem-cp03` (for example, Backstage) if needed | **~3–5 GB** (Phase 2 adds the model: ~6.5–7 GB) |

**Rule:** if `rl-onprem-cp03` passes about **85%** memory use, move Backstage (or, in Phase 2, MLflow) to `rl-onprem-cp01` or `rl-onprem-cp02` (which has the headroom), or upgrade `rl-onprem-cp03` to 32 GB (its maximum). The plan checks memory at the steps that add large components.

**Memory:** about **32 GB** in total, so the earlier squeeze on `rl-onprem-cp01` is gone. Requests and memory limits on everything (Kyverno requires them) still keep a busy pod from starving the others, and the extra room allows **Tempo always on**, **CrowdSec** and **Tetragon** on premises, and longer Prometheus retention (for example, 15 days).

**BIOS settings on every node:** power on after AC loss (so nodes restart by themselves after a power cut), virtualization enabled, current BIOS.

**Availability:** the cluster survives the loss of any one node: the database fails over to its replica, WordPress and cloudflared run on more than one node, Cilium's gateway runs on every node, and Talos and Kubernetes upgrades roll through the nodes without downtime. It is **not** protected against a site power or internet outage; a **UPS** is recommended. Recovery targets are in [ADR 1014](adr/1014-availability-levels.md).

One part of the AWS design deliberately does not run on premises: **Karpenter**, which needs a cloud provider to create nodes; the on-premises nodes are fixed hardware.

**kube-bench** runs on both sites, but differently on premises: it looks for config files and processes where most Linux distributions keep them, and Talos does not, so it runs with Sidero Labs' documented skip list for Talos, in a privileged namespace as a monthly CronJob per node and after every upgrade; the `talosctl` checks in `docs/talos-hardening.md` cover what the skip list removes, and Trivy Operator's compliance reports and metrics stay the continuous check (see [ADR 3001](../phase-3-aws-russetleaf-dev/adr/3001-kube-bench-eks-only.md)).

### russetleaf.dev database backups

The database is protected in two ways. Against a **node failure**, MariaDB Operator runs **primary–replica replication** (one member per node; the operator chooses which is primary, and the failover test measures where it runs) with **automatic failover** and lossless semi-synchronous acknowledgement, so no acknowledged change is lost. Against **disasters** (data deleted or corrupted, or the whole on-premises environment lost), these **backups** run **every 6 hours**, so at most 6 hours of posts and settings can be lost. Volumes are on local disks with no replicated storage (no Ceph or Longhorn; see [ADR 1010](adr/1010-local-storage-no-ceph.md)).

**MariaDB Operator** (not Talos) backs up the russetleaf.dev database. Talos has its own snapshot feature, but it only covers the cluster's internal state (etcd), not application data. The operator's `Backup` resource, deployed by Argo CD from `russetleaf-gitops/platform/mariadb/`, runs a scheduled dump and uploads it to S3.

| Setting | Value |
|---|---|
| Backup type | **Logical** (`mariadb-dump`, plain SQL, gzip-compressed). It can be restored into the on-premises MariaDB **and** into RDS for MariaDB. Physical backups (`mariadb-backup`) cannot be restored into RDS. |
| Schedule | **Every 6 hours**, giving a recovery point of at most 6 hours of lost changes (the on-premises cluster has no replicated storage; see [ADR 1010](adr/1010-local-storage-no-ceph.md)) |
| Retention | **About 60 days, by the bucket's lifecycle rule:** each dump is a current object for 30 days, then a noncurrent version for 30 more, since the bucket is versioned ([ADR 1042](adr/1042-s3-versioning-lifecycle-and-storage-classes.md)). The backup key may write but not delete, so a stolen key cannot erase the backups ([step 4.5 spec](../specs/phase-1/4.5-database-and-cache.md#decisions), decision 6A). The `Backup`'s `maxRetention` is 60 days, longer than any dump stays a current object, so the operator's own cleanup never tries a deletion the key would be refused (decision 6, amended 2026-12-26) |
| Bucket | `rl-onprem-db-backups-<suffix>` ([ADR 1065](adr/1065-naming-standard.md); the suffix comes from OpenTofu's outputs), created in `russetleaf-infra/envs/onprem` with the `s3-bucket` module: versioning on, **SSE-KMS with a customer-managed key** (only the backup, restore and staging-data roles and replication may use it; [ADR 1043](adr/1043-database-encryption.md)), public access blocked, objects and old versions expire after 30 days |
| Credentials | The IAM user `rl-onprem-db-backup`'s key, allowed only to list and write the bucket (no read, no delete), in Secrets Manager as `rl/onprem/wordpress/db-backup-access-key` and synced by External Secrets; restores use `rl-onprem-db-restore`'s key, which may list and read (a keyless IAM role once keyless OIDC access, Phase 1 step 9.1, is done). The Job signs in to the database as root, over TLS |
| Monitoring | The `Backup` runs as a Kubernetes CronJob, so kube-state-metrics reports its last success. Alertmanager alerts if the last successful backup is more than 7 hours old. |
| Restore test | Monthly: restore the latest backup into a scratch MariaDB instance in the cluster (the operator's `Restore` resource, or a new `MariaDB` that bootstraps from the backup), check the post count, then delete it |
| Cost | Under $1/month (dumps of a small site are a few MB each, four a day, kept about 60 days) |

The `Backup` resource, in outline (the full one, with its security contexts, is `platform/mariadb/base/backup.yaml` in `russetleaf-gitops`):

```yaml
apiVersion: k8s.mariadb.com/v1alpha1
kind: Backup
metadata:
  name: wordpress-6h
  namespace: wordpress
spec:
  mariaDbRef:
    name: mariadb
  schedule:
    cron: "0 */6 * * *"         # every 6 hours
  timeZone: Etc/UTC
  compression: gzip
  databases: [wordpress]        # the site's data only, which also imports into RDS
  maxRetention: 1440h           # longer than a dump stays current under the bucket's lifecycle rule, which deletes
  storage:
    s3:
      bucket: rl-onprem-db-backups-<suffix>   # the bucket envs/onprem created
      prefix: mariadb
      endpoint: s3.us-east-1.amazonaws.com
      region: us-east-1
      accessKeyIdSecretKeyRef:
        name: mariadb-backup-s3     # synced from Secrets Manager by External Secrets
        key: access-key-id
      secretAccessKeySecretKeyRef:
        name: mariadb-backup-s3
        key: secret-access-key
      tls:
        enabled: true
```

**Physical backups for the replica only** (once the replica-recovery change built on 2026-12-27 is applied; [ADR 1020](adr/1020-three-node-ha-onprem-cluster.md)): MariaDB Operator rebuilds a replica that reports error 1236 from a physical backup (`mariadb-backup`), through the suspended `PhysicalBackup` template `mariadb-replica-bootstrap`, which it runs only when a recovery needs it, on the node of the member it copies (`podAffinity`), from a ready replica or, with none, from the primary (`target: PreferReplica`). These backups are not part of disaster recovery: they cannot be restored into RDS, and the logical dumps above remain the restore path.

| Setting | Value |
|---|---|
| Location | The same bucket, under the sibling prefix `mariadb-physical/`, so the backup, restore and staging users (scoped to `mariadb/`) cannot read them; they hold every database user's password hash |
| Credentials | The IAM user `rl-onprem-db-physical-backup` (under `/rl-onprem-cluster/`): list, read and write `mariadb-physical/` only, no delete; its key in the Secrets Manager secret `rl/onprem/wordpress/db-physical-backup-access-key`, synced by External Secrets into `mariadb-physical-backup-s3` |
| Encryption | SSE-KMS with the backup key (`alias/rl-onprem-db-backups`), whose key policy names the user; TLS for the upload ([ADR 1043](adr/1043-database-encryption.md)) |
| Retention | The bucket's lifecycle rule; the template's `maxRetention` is `1440h` (60 days), longer than the rule's 30 days, so the operator's own clean-up never deletes, and the user needs no delete permission |
| Replication setting | `log_slave_updates=1`, so a promoted replica's binary log keeps the history a returning member asks for |
| Trigger | `spec.replication.replica.recovery.enabled: true`, with `errorDurationThreshold: 5m` for errors other than 1236 |

**Media is backed up separately:** uploads live in russetleaf.dev's S3 media bucket, which has versioning on, so deleted or overwritten files can be recovered from older versions for 90 days ([ADR 1042](adr/1042-s3-versioning-lifecycle-and-storage-classes.md)).

### On-premises component mapping and costs

The cost column is what russetleaf.dev costs to run 24/7 in Phase 1, all of it in the operating budget ([ADR 1072](adr/1072-project-budgets.md)). The aws.russetleaf.dev column shows the Phase 3 equivalent of each component for comparison. The build's tools are in the development budget, in the [Budgets](#budgets) table below.

| Component | russetleaf.dev (on-premises, 24/7) | aws.russetleaf.dev (AWS, Phase 3) | Est. monthly cost (USD) |
|---|---|---|---|
| Kubernetes | Talos: three control-plane nodes (`rl-onprem-cp03`: i5-8500T, 16 GB; `rl-onprem-cp01`: i5-6400T, 8 GB; `rl-onprem-cp02`: i5-6500T, 8 GB) with a virtual IP | EKS: a Karpenter general NodePool | ~$3–5 (electricity for `rl-onprem-cp03`) |
| Node autoscaling | None (fixed hardware) | Karpenter | $0 |
| Ingress / edge | Cloudflare Tunnel + Cloudflare WAF (free plan) → Cilium Gateway (Gateway API) | CloudFront (always on) → ALB + AWS WAF | $0 |
| DNS | Cloudflare (russetleaf.dev) | Route 53 (the `aws.russetleaf.dev` zone, delegated from Cloudflare) + ExternalDNS | $0 |
| Offline page | n/a | S3 + CloudFront error fallback, pointing to russetleaf.dev | (in the edge row below) |
| Database | MariaDB in-cluster (MariaDB Operator), primary–replica replication with automatic failover, operator-generated passwords, TLS | RDS for MariaDB Multi-AZ behind RDS Proxy (IAM auth), restored from snapshot | $0 |
| Object cache | Valkey in-cluster | ElastiCache Valkey | $0 |
| Volumes | local-path-provisioner (no Ceph or Longhorn; see [ADR 1010](adr/1010-local-storage-no-ceph.md)) | EBS | $0 |
| Media | **Real S3 bucket** (russetleaf.dev) + offload plugin, served through **CloudFront with Origin Access Control** on its free flat-rate plan ([step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md#decisions)) | Its own S3 bucket (always on) + CloudFront | ~$1 |
| Secrets | **Real AWS Secrets Manager** + External Secrets Operator | Same | ~$2 |
| Container images | GHCR (free) | GHCR (optional ECR pull-through cache) | $0 |
| Monitoring | `kube-prometheus-stack` (Prometheus, Grafana, Alertmanager) | Same, or Amazon Managed Prometheus | $0 |
| Database backups | MariaDB Operator logical backups to **S3** every 6 hours (kept about 60 days by the bucket's lifecycle rule) | RDS automated backups + final snapshot on destroy | <$1 |
| Progressive delivery | Argo Rollouts | Same | $0 |
| Supply chain and policy | cosign, Syft, Trivy, Kyverno CLI in CI; Kyverno in the cluster | Same | $0 |
| Networking and policies | Cilium (full CNI, no kube-proxy), CiliumNetworkPolicies, Hubble | Cilium (chaining with the VPC CNI), CiliumNetworkPolicies, Hubble | $0 |
| Email | Amazon SES (russetleaf.dev identity) | Amazon SES (aws.russetleaf.dev identity) | <$1 |
| Runtime security | Falco + Falcosidekick | Same (or GuardDuty EKS Runtime Monitoring) | $0 |
| Compliance | kube-bench (Sidero Labs' skip list for Talos) + Talos hardened defaults (documented) + Trivy Operator | kube-bench (EKS profile) + Trivy Operator | $0 |
| Cost visibility | OpenCost | OpenCost or Kubecost EKS bundle | $0 |
| Staging (on demand) | Created per promotion on the on-premises cluster, deleted after tests; own bucket and secrets (Phase 2 adds a queue and a small Bedrock budget) | None (AWS versions are tested on premises first) | ~$0–1 |
| ci test clusters | kind in GitHub Actions with Moto (Phase 2 adds a mock LLM) | Same | $0 |
| Source hosting and CI | GitHub **Team** plan, one user, bought 2026-12-28, for the private repositories `russetleaf-onprem-jobs`, which the self-hosted runners serve, and `russetleaf-agent-state` ([step 5.5 spec](../specs/phase-1/5.5-self-hosted-runners.md#decisions)); GitHub-hosted runners in the public repositories and the self-hosted runners stay free | Same | $4 |
| Identity and email | Google Workspace Business Starter, three users at $7.00 a user a month on the Annual plan: the daily account, the admin-only super administrator and the DMARC reports mailbox `russetleaf-dmarc-reports@russetleaf.dev` ([ADR 1059](adr/1059-google-workspace-identity.md); [step 7.16 spec](../specs/phase-1/7.16-mail-and-identity-monitoring.md#decisions)); Dex's group-lookup user `russetleaf-dex-groups@russetleaf.dev` on a Cloud Identity Free license, at no cost (step 7.16 decision 4; [step 4.7 spec](../specs/phase-1/4.7-cluster-access.md#decisions), decision 11) | Same | ~$21 |
| Domain | russetleaf.dev registered at Cloudflare Registrar, renewed yearly at about $12.20 (to be confirmed in Cloudflare's dashboard at the renewal) | Same (the `aws.russetleaf.dev` subdomain) | ~$1 |
| Logs | Loki (single binary, S3 storage) + Alloy, 7-day retention | Same, 14-day retention | <$1 |
| Alerting | Alertmanager → Slack, dead man's switch, uptime checks, Cloudflare notifications | Same, plus CloudWatch alarms via SNS and Amazon Q Developer | $0 |
| Account threat detection | Organization CloudTrail + GuardDuty (always on) | Same organization | ~$1–5 |
| AWS security services (SRA) | Security Hub, Config, KMS keys (organization-wide; GuardDuty and CloudTrail above) | Same organization | ~$5–15 |
| Disaster recovery copies | Backup account: Object Lock buckets in `us-west-2`, replication, daily repo mirrors | Same (shared) | <$1 |
| **Total (24/7)** | | | **~$38–$59 / month** |

### Budgets

The project has two budgets, each with its own ceiling ([ADR 1072](adr/1072-project-budgets.md)): the **operating budget**, for what keeps the delivered systems running, and the **development budget**, for what exists because the build steps are being done. A decision that adds a recurring cost names its budget. Monthly figures, before tax, with 20 demo hours:

| Line | Budget | During the build | After the build |
|---|---|---|---|
| Phase 1 always on (the table above) | Operating | ~$38–59 | ~$38–59 |
| Phase 3's always-on edge ([Phase 3 design](../phase-3-aws-russetleaf-dev/design.md#always-on-cost-for-awsrussetleafdev)) | Operating | ~$3–5 | ~$3–5 |
| Phase 3's demo hours (20 at ~$0.90) | Operating | ~$18 | ~$18 |
| Claude Pro, for maintenance and improvements | Operating | $0 | $20 |
| OpenAI API for `rl-cross-review`, usage-based under the project's hard limit ([`rl-cross-review` spec](../specs/phase-1/rl-cross-review.md#the-openai-terms-decision), the OpenAI terms decision; $20 by its decision 22, reviewed after the pilot's first week) | Operating after the build | $0 | up to $20 |
| **Operating total** (ceiling $85 during the build, $130 after it) | | **~$59–82** | **~$99–122** |
| Claude Ultra, the coding agents' plan while it is sized for the build | Development | $200 | $0 |
| OpenAI API for `rl-cross-review`, usage-based under the project's hard limit, within the $40 line for AI suppliers | Development during the build | up to $20 | $0 |
| **Development total** (ceiling $240) | | **$220** | **$0** |
| **Project total** | | **~$279–302** | **~$99–122** |

The development budget is reviewed at each phase's closing step and closes with the last planned phase, when Claude Ultra moves down to Claude Pro and `rl-cross-review`'s OpenAI API spend moves to the operating budget ([ADR 1072](adr/1072-project-budgets.md), decision 5). The OpenAI API line is counted at its hard limit, the most it can bill in a month; its actual spend is read from the project's usage page at each monthly review. One-time purchases are decided in their own money brief, outside both ceilings.

## Engineering practices

These practices go beyond building the system: running the platform as a product for other engineers, letting reliability targets drive decisions, measuring delivery, and setting technical direction in writing. They are Phase 1's Advanced tier.

### SLOs and error budgets that drive decisions

- **Service level objectives** (SLOs) with their indicators (SLIs):

| Service | SLI | SLO (28-day window) |
|---|---|---|
| russetleaf.dev site | Successful requests (non-5xx) at the Cilium Gateway | 99.5% |
| russetleaf.dev site | Page requests served under 1 second | 95% |
| Kubernetes API (on-premises) | Successful API requests | 99.9% |

- **Where the SLIs are measured:** availability and latency are measured at the **ingress inside the cluster**, so an outage of the site's internet connection (which the cluster cannot fix) does not burn the error budget; the external uptime check still alerts on such outages. **Documented external incidents** (for example, an ISP or Bedrock outage) can be excluded from the budget through the policy's exclusion process (an annotation with a link to the incident record).
- **Sloth** generates the Prometheus recording rules and **multi-window, multi-burn-rate alerts** from short SLO definitions in Git; these replace many of the earlier threshold alerts (page on fast burn to `#rl-critical`, ticket on slow burn to the site channel).
- **An error-budget policy, enforced in automation:** when an SLO's budget for the window is exhausted, the `promote-to-prod` workflow **blocks promotions** except changes labeled `fix` or `reliability`, until the budget recovers; the policy document explains the rule and its exceptions. See [ADR 1021](adr/1021-slos-and-error-budgets.md).
- **Grafana SLO dashboards** show each objective, the remaining budget and the burn rate.

### Delivery measurement (DORA metrics)

A scheduled workflow computes DORA's five **software delivery performance metrics** ([DORA's software delivery performance metrics](https://dora.dev/guides/dora-metrics/)): **change lead time**, **deployment frequency**, **change fail rate**, **failed deployment recovery time** (from the rollback records) and **deployment rework rate** (from the deployments whose pull request is an emergency change, marked by the `emergency` label, or links an incident thread). Deployments come from Git, the promotion commits on `russetleaf-gitops` `main` and the release tags, with the time each reached production from Argo CD's notifications, since Argo CD keeps only the last 10 syncs of each Application by default; the metrics can therefore be computed back to go-live. The time to restore any outage stays in the incident process ([ADR 1046](adr/1046-incident-response-and-runbook-index.md)). The workflow publishes the metrics to Prometheus for a Grafana dashboard with monthly trends, reviewed in the monthly operations review ([ADR 1021](adr/1021-slos-and-error-budgets.md)).

### Internal developer platform: golden paths and multi-tenancy

- **Backstage** (on `rl-onprem-cp03`, with a small PostgreSQL database run by the CloudNativePG operator) as the **developer portal**: a **service catalog** of every component and its owner, **TechDocs** built from the repos' documentation, and links to dashboards, runbooks and SLOs.
- **A software template (golden path)** that creates a **new service** with everything the platform expects: a repo with the CI pipeline (linting, SAST, tests, signed and attested images), a Helm chart that passes the Kyverno policies, CiliumNetworkPolicies, SLO definitions, a Grafana dashboard and alerts, a runbook stub, and registration with Argo CD through an **ApplicationSet**, all from one form.
- **Proof:** a **second, different service** is created from the template (for example, a small Go API serving post statistics or checking for broken links), and the **time from template to first production deploy** is measured and published.
- **Multi-tenancy:** each team (or service) gets a **namespace**, an **Argo CD project**, **resource quotas and limit ranges**, scoped **RBAC**, per-tenant Kyverno policies, and **cost showback** per tenant (OpenCost). See [ADR 1022](adr/1022-internal-developer-platform.md).

### Fleet management: one Argo CD for several clusters

The on-premises Argo CD becomes the **hub** for other clusters. In Phase 1 the spoke is a **local Talos-in-Docker cluster** on the workstation (`talosctl cluster create`), registered with the hub through an Argo CD cluster secret with a scoped service account; **ApplicationSets with cluster generators** deploy a small overlay to it automatically, and removing the registration cleans it up. In Phase 3, `demo-up` registers EKS the same way (IAM authentication) as a second spoke. Recorded in [ADR 1022](adr/1022-internal-developer-platform.md).

### Reliability practice: chaos experiments and postmortems

- **Chaos Mesh** runs **scheduled experiments**, each with a written hypothesis and expected outcome: kill the MariaDB primary, kill a WordPress pod mid-canary, fill a node's disk, partition `rl-onprem-cp02` from the others (Phase 2 adds latency injected into model calls). Results go into `docs/chaos/`.
- **Blameless postmortems** (`docs/postmortems/`, from a template: summary, impact, timeline, root causes, what went well, action items with owners) for every real incident and notable drill; at least two from the build itself.
- **SLO-based paging** (above) and runbook standards: every page links a runbook. See [ADR 1023](adr/1023-reliability-practice.md).

### Security architecture documents

- **Threat model** ([`docs/security/threat-model.md`](../security/threat-model.md), first version in step 1.2): a **STRIDE** analysis of the whole system (trust boundaries, data flows, threats, mitigations), linked to the ADRs and controls, building on [Kubernetes threat model coverage](../overview.md#kubernetes-threat-model-coverage) and cross-checked against its eight threat areas.
- **Control matrix** ([`docs/security/controls-matrix.md`](../security/controls-matrix.md), started in step 1.2 as the statement of applicability): the implemented controls organized by **NIST Cybersecurity Framework 2.0** functions and mapped to the **CIS Controls** (and SOC 2-style criteria), with **NIST SP 800-190** and **SSDF** checklists, the CIS benchmark results and the **MITRE ATT&CK** detection map as evidence (policy, configuration, report or test). See [Compliance and privacy](../overview.md#compliance-and-privacy).

### Strategy documents

ADRs record decisions; these set direction:

- **Technical roadmap** ([`docs/strategy/roadmap.md`](../strategy/roadmap.md)): what comes next, in what order, and why.
- **Capacity and cost plan** (`docs/strategy/capacity-plan.md`): **load tests on premises** (k6) showing how the HPA responds on fixed nodes, the limits found, and an estimated **cost per 1,000 visitors** on AWS at different traffic levels (replaced by EKS measurements in Phase 3).
- **Migration plan** (`docs/strategy/migration-plan.md`): for example, moving russetleaf.dev fully into AWS, or going multi-region: phases, risks, rollback points.
- **Build-vs-buy analysis** ([`docs/strategy/build-vs-buy.md`](../strategy/build-vs-buy.md)): the self-hosted stack compared with managed alternatives (for example, Grafana Cloud, managed Argo CD, Kubecost, Security Hub-only), with costs and trade-offs.

### Knowledge sharing

**Engineering write-ups on russetleaf.dev** explain the main design decisions to engineers facing the same choices: S3 rather than EFS, no service mesh, the SRA account structure, evaluation gates for LLMs, error-budget-gated promotion. The ADRs record each decision; the write-ups add the context, trade-offs and lessons from building and operating it, with links to the ADRs, code, postmortems and drill results.

### Cost and memory

Backstage (~1–1.5 GB with its database), Chaos Mesh and Sloth's rules fit on the three-node cluster (mostly `rl-onprem-cp03`). About **$0**.
