# Phase 3 build plan: aws.russetleaf.dev on EKS

This is the step-by-step plan for **Phase 3**, described in the [Phase 3 design](design.md): aws.russetleaf.dev on the full AWS design, brought up only for demos. It **starts after the whole of Phase 1 and after Phase 2** (the operator's decision, [decision log](#decision-log), 2026-12-29): it reuses Phase 1's repos, OpenTofu modules, base manifests, images, charts and CI, and adds only what is specific to AWS, and its agents' workspace (step 0.3) builds on Phase 2 step 1.1b's agent identity. It does not run Phase 2's pipeline: aws.russetleaf.dev runs WordPress only. Posts seeded from russetleaf.dev keep the AI summaries Phase 2 generated there, but aws.russetleaf.dev generates none of its own; the WordPress image's summary-queue plugin does nothing when no queue is configured.

Each step ends with a **test** that must pass before moving on. Unlike the on-premises environment, most of this stack costs money while it runs (about **$0.70 an hour**), so the plan builds it in layers and tears each layer down between sessions until the demo workflows (Stage 5) automate it.

## How to use this plan with Claude

- **Start each session** with something like: *"Read the overview, the Phase 3 design and plan, and the Phase 1 design. We are working on Phase 3 step 2.3. Here is where I left off: ..."* (the [overview](../overview.md), [Phase 3 design](design.md) and [Phase 1 design](../phase-1-russetleaf-dev/design.md)).
- **Same workflow as Phase 1:** a [roadmap](roadmap.md) with milestones (in the format of Phase 1's [roadmap](../phase-1-russetleaf-dev/roadmap.md); its dates are provisional until the operator decides the performance factor, step 0.1 spec decision 5), GitHub issues created with `tools/plan_to_issues.py`, and a spec per step from [`docs/specs/TEMPLATE.md`](../specs/TEMPLATE.md).
- **One step at a time.** Build it, run the step's test, fix, commit, and **tear down** anything expensive before ending the session.
- **Check for leftovers after every session.** Every resource is tagged (see step 0.2); search by tag (AWS Resource Explorer or the Tag Editor) to confirm nothing from `envs/aws` is still running. Check the AWS Budget the next day.
- **Change the AWS overlay only.** Put AWS-specific settings in `overlays/aws`. If the base needs changing, send the change through Phase 1's environments first (local → ci → staging → russetleaf.dev), so russetleaf.dev never breaks. Application versions reach `overlays/aws` through the same `promote-to-prod` pull requests as russetleaf.dev.
- **Keep the plan current.** Check off steps in the [progress checklist](#progress-checklist), record actual costs, and add to the [decision log](#decision-log).

## Working with AI agents

This phase is built with **AI coding agents** under [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md); Phase 1 was built without them, so its actual hours are the baseline.

- **One step per agent session.** Write or approve the step's spec first; its acceptance criteria are the agent's definition of done. The agent works on a branch and opens a pull request.
- **Sandbox first:** agents iterate on `tofu validate`, tflint, Checkov, `tofu plan`, Infracost and local clusters; they never apply, and repeated applies against the demo stack (about $0.70 an hour) are avoided.
- **Least privilege:** agents use the plan-only AWS role from step 0.3 and the other agent identities and settings from that step; applies go through the human-approved `apply` environment.
- **Review:** every agent pull request runs the same checks as any other; review IAM, policies, network rules and anything touching secrets line by line.
- **Record the results** in the progress checklist: **Done by** (agent, operator or both) and **Review findings** (problems caught in review or CI that the agent missed), alongside actual hours. Each milestone retro includes a short section on the agents.

## Workstation

Use the same Ubuntu 24.04 setup as the on-premises environment ([Local workstation setup](../phase-1-russetleaf-dev/plan.md#local-workstation-setup-ubuntu-2404)). Additions for AWS:

- An AWS SSO profile for the russetleaf-aws account, and `aws eks update-kubeconfig --name <cluster> --alias rl-use1 --profile <profile>` after each `demo-up`, so the kubeconfig context is clearly named.
- Nothing else to install: `tofu`, `kubectl`, `helm`, `argocd` and the AWS CLI from the on-premises environment setup cover EKS. Pin the `kubectl` version in `russetleaf-infra`'s `.mise.toml` within one minor version of the EKS version.

## Priorities and time estimates

Every step in the [progress checklist](#progress-checklist) has a **tier** and an **estimate** in focused hours (with Claude's help); expect ±50%, and record **actual hours** (and the stack cost) per session.

| Tier | What it means | Steps | Est. hours |
|---|---|---|---|
| **Core** | aws.russetleaf.dev working end to end in its own account: the always-on edge with the offline page, network, EKS with Karpenter, RDS for MariaDB with RDS Proxy, Valkey, the platform on EKS, WordPress, the demo workflows, one rehearsed **end-to-end verification** of the whole stack, and the docs. | 0.1–2.4, 3.1, 3.2, 5.1, 5.2, 5.3 | **~76–126** |
| **Extended** | kube-bench and Kubescape on EKS, the security and cost reviews, and the EKS rollback and forensics drills. | 2.5, 4.1, 4.2, 5.1b, 5.1c | **~14–22** |
| **Advanced** | Load, stress and spike tests for the capacity plan, EKS as a second spoke of the Argo CD hub, and the Istio ambient and Tetragon experiments. | 4.3, 4.4, 5.4, 5.5 | **~16–25** |
| **Total** | | | **~106–173** |

**Calendar time:** about **5–9 weeks at ~20 hours a week**, or about **2–3 weeks at ~58 hours a week**, the operator's pace since 2026-12-28 (raw estimates, as in the [overview](../overview.md)), for the whole plan, after the whole of Phase 1 and after Phase 2 ([roadmap](roadmap.md): from Tue, Mar 30, 2027).

**Lead times:** started by the earliest step that allows them, and listed in the [roadmap's lead times](roadmap.md#lead-times) (moved there from this plan on 2026-12-29), so each weekly review recalculates their dates from the forecast. At the operator's pace, the On-Demand vCPU quota and Cost Anomaly Detection's ten days of history do not fit inside the phase; starting step 0.1 before the phase is pending the operator ([step 0.1 spec](../specs/phase-3/0.1-long-lead-items-and-guardrails.md#decisions), decision 2).

**Money:** the stack costs about **$0.70 an hour** while running, so batch work into focused sessions and run `demo-down` at the end of each; record each session's cost in the checklist.

**Recommended order:** do the Core tier in plan order, with **3.1 → 5.1 → 5.2** (WordPress, demo workflows, end-to-end verification) as the first milestone; add the reviews next; the experiments last.

## Prerequisites from Phase 1

These steps must be done first, because this plan builds on them:

| Earlier step | What this plan reuses |
|---|---|
| Phase 1 step 1.1 Repos | The repos, branch protection, Renovate, secret scanning |
| Phase 1 step 2.1 OpenTofu bootstrap | State bucket, GitHub OIDC provider, CI role pattern |
| Phase 1 step 2.3 AWS + Cloudflare resources | The shared bucket module (`s3-bucket`) |
| Phase 1 step 2.4 `russetleaf-infra` CI | OpenTofu checks and plan comments |
| Phase 1 step 3.1 GitOps structure | The `base/` + `overlays/` layout, app of apps, sync waves, manifest CI |
| Phase 1 stage 4 Platform services | Base manifests for External Secrets, monitoring, Kyverno, Argo Rollouts, Falco, Trivy Operator, OpenCost |
| Phase 1 step 4.5 MariaDB backups | The russetleaf.dev backups used to seed aws.russetleaf.dev |
| Phase 1 steps 5.1–5.3 WordPress | The image, the chart and image promotion |
| Phase 1 steps 5.4–5.7 Environments | ci test clusters, ARC runners, on-demand staging and the promotion pipeline (which also bumps `overlays/aws`) |
| Phase 1 steps 6.1–6.2 Policy and rollouts | Kyverno policies, the Rollout definition |

## Phase 1 steps this plan uses

These Phase 1 steps are outside Phase 1's Core tier, which ends at Phase 1 milestone M5: the Phase 1 [roadmap](../phase-1-russetleaf-dev/roadmap.md#milestones) puts them in milestones M6 and M7. They are listed from the steps of this plan that name them (2026-12-29). All of them are done before the phase starts, since it starts after the whole of Phase 1, and after Phase 2 (the operator's answers to the [step 0.1 spec](../specs/phase-3/0.1-long-lead-items-and-guardrails.md#decisions)'s decisions 1 and 6, 2026-12-29).

| Phase 1 step (milestone) | Used by this plan's step |
|---|---|
| 6.2 Argo Rollouts (M6) | 2.4 (the CloudWatch `AnalysisTemplate`), 3.1 (the Rollout), 5.1b |
| 7.1 Falco (M6) | 2.4 (the same rules and health alerts) |
| 7.2 Trivy Operator, Kubescape and hardening (M6) | 2.4 (Trivy Operator), 2.5 (`docs/security/kube-bench-accepted.yaml`, created there) |
| 7.3 OpenCost (M6) | 2.4, 4.2, 5.2 (check 7) |
| 7.4 Tempo (M6) | 2.4 (tracing), 5.2 (check 3) |
| 7.5 Prowler (M6) | 4.1 (the `russetleaf-infra` Prowler workflow) |
| 7.6 Version-age report (M6) | 1.4 (the add-on version check) |
| 7.8 Rollback runbooks (M6) | 5.1b |
| 7.13 Compromised-container runbook (M6) | 5.1c |
| 7.14 Incident runbooks (M6) | 4.1 (`under-attack.md`, `emergency-vulnerability.md`) |
| 8.7 Strategy documents (M7) | 5.4 (feeds the capacity and cost plan) |
| 8.8 Fleet management (M7) | 5.5 (the Argo CD hub) |

## Stage 0: Preparation

### Step 0.1: Long-lead items and guardrails

**Do:**

- **All of aws.russetleaf.dev lives in its own account, `russetleaf-aws`** (Workloads OU), created in this step by adding it to `russetleaf-infra/envs/org` (the Organization itself is from Phase 1 step 2.0; see the Phase 1 design's [AWS account structure](../phase-1-russetleaf-dev/design.md#aws-account-structure-and-best-practices-security-reference-architecture) and [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md)). Quotas and SES sandbox status are **per account**, so the items below apply to `russetleaf-aws`.
- **Quotas** (the lead times above): check the Organization's account quota before adding the account, then request the On-Demand and Spot Standard vCPU quotas of 16 in `russetleaf-aws` (`aws service-quotas request-service-quota-increase --service-code ec2 --quota-code L-1216C47A --desired-value 16`, and `L-34B43A08` for Spot), checking the codes with `aws service-quotas list-service-quotas --service-code ec2` first.
- **Backup account:** the disaster-recovery backup account and replication (Phase 1 step 2.5) must exist first; add the aws.russetleaf.dev media and backup buckets to its replication in step 1.2.
- **AWS Config for the new account** (`envs/security`): the organization's recording of every supported resource type (Phase 1 step 2.1b), with **daily recording** for the high-churn demo resource types (EC2 instances, network interfaces, security groups, volumes) and continuous recording for IAM, S3 and KMS ([ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md)).
- **Budget guardrails:** the **russetleaf-aws** account's budget, `rl-aws-budget` (from `envs/org`; its amount is pending the operator, [step 0.1 spec](../specs/phase-3/0.1-long-lead-items-and-guardrails.md#decisions), decision 3), and a **Cost Anomaly Detection** monitor for the account. Send both to an **SNS topic** connected to Slack `#rl-costs` through **Amazon Q Developer in chat applications** (formerly AWS Chatbot), as well as by email. (Created by hand here; OpenTofu's `alerting` module takes over in step 1.7. Whether the budget and monitor are instead created in OpenTofu in `envs/org` from the start, as Phase 1 step 2.0 did for the other per-account budgets, is pending the operator: [step 0.1 spec](../specs/phase-3/0.1-long-lead-items-and-guardrails.md#decisions), decision 4.)

**Test:** the russetleaf-aws account exists in the Workloads OU; a test budget notification arrives by email and in `#rl-costs`.

### Step 0.2: Decisions to make before writing code

Record each answer in the [decision log](#decision-log). Seven of its eight rows (Networking is decided) are written as full briefs, pending the operator, in the [step 0.2 spec](../specs/phase-3/0.2-decisions.md#decisions).

| Decision | Recommendation | Why it matters |
|---|---|---|
| **Region** | **`us-east-1`** for everything. | CloudFront certificates must be in `us-east-1` anyway; one region keeps OpenTofu simple. |
| **Pod AWS access** | **Decided 2026-12-29: EKS Pod Identity** for every component, the VPC CNI's `aws-node` included; IRSA only for a component whose AWS SDK does not support Pod Identity, recorded as an exception ([decision log](#decision-log); [step 0.2 spec](../specs/phase-3/0.2-decisions.md#decisions), decision 2: **A**). | Decides how every service account gets AWS permissions. Both avoid stored keys. |
| **Image registry** | Keep **GHCR** for both sites (one registry, one Kyverno policy). Optional: an ECR pull-through cache for GHCR, so EKS pulls stay inside AWS. If the GHCR packages are still **private** (their visibility is separate from the repos'), EKS also needs the image pull secret and Argo CD GHCR credentials described in Phase 1 step 5.1. | One registry for both sites; see [ADR 1004](../phase-1-russetleaf-dev/adr/1004-ghcr-not-ecr.md) (record the pull-through cache decision there). |
| **NAT Gateways** | **One** NAT Gateway for demos (saves about $65/month-equivalent while running), documented as "three in production". | Cost while the demo runs vs showing full AZ redundancy. The one deliberate demo cut to high availability recorded in [ADR 1014](../phase-1-russetleaf-dev/adr/1014-availability-levels.md). |
| **Networking** | **Decided: Cilium in chaining mode** with the Amazon VPC CNI (the VPC CNI assigns pod IPs; Cilium enforces **CiliumNetworkPolicies** and provides Hubble), matching the on-premises environment's Cilium. | Same policies, dashboards and alerts on both clusters; staying on the VPC CNI for IP addressing keeps EKS close to its defaults. |
| **Node OS** | **Decided 2026-12-29: Bottlerocket** EKS AMIs for both node pools, confirmed by a 2–3 hour spike at the start of step 1.4 (a Bottlerocket node, Falco's modern eBPF driver, kube-bench's EKS profile, Cilium in chaining mode); if the spike fails, **Amazon Linux 2023** ([decision log](#decision-log); [step 0.2 spec](../specs/phase-3/0.2-decisions.md#decisions), decision 5: **B**). | NIST SP 800-190 asks for a container-specific OS "whenever possible"; Bottlerocket is AWS's, supported by Karpenter, and matches the on-premises choice of Talos. Falco's support for it is not documented, so the spike tests it before the node pools are written. |
| **Monitoring on AWS** | The same **`kube-prometheus-stack`** as the on-premises environment, plus **CloudWatch** for things Prometheus cannot see (ALB, RDS, ElastiCache metrics, via the CloudWatch exporter or Grafana's CloudWatch data source). Skip **Container Insights**: Prometheus, kube-state-metrics and the Grafana dashboards already cover node, pod and container metrics, the same as on premises, and Container Insights would add per-metric and log costs for a duplicate view. Turn on **Database Insights (Standard)** for RDS. | The Argo Rollouts analysis needs request metrics, which come from the ALB (CloudWatch) on AWS, not from the on-premises Cilium Gateway. |
| **Tagging** | Every resource gets `Project=russetleaf`, `Site=aws`, `Stack=edge` or `Stack=demo`, `ManagedBy=opentofu`. Set as provider `default_tags`. | Makes leftover checks and cost reports possible. |

### Step 0.3: Agent workspace and AWS access

**Do** ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)):

- **Before starting: decide how agents see an OpenTofu plan without holding a secret** (project review finding `14e`, decision pending; the permission set described next waits on it; the full brief, with a fourth option, is decision 1 of the [step 0.3 spec](../specs/phase-3/0.3-agent-workspace-and-aws-access.md#decisions)). The problem: [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) and `AGENTS.md` keep secrets out of agent sessions, but `tofu plan` against `envs/aws` must decrypt the state, whose passphrase is the project's most sensitive OpenTofu secret ([ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md)), and must take the state lock, which is a write. The standards: OpenTofu says "Once you enable encryption, OpenTofu cannot read your state file without the correct key" ([State and plan encryption](https://opentofu.org/docs/language/state/encryption/), read 2026-12-27), and that with S3 locking "OpenTofu will create an object on the same bucket that is used to store the state" ([Backend type: s3](https://opentofu.org/docs/language/settings/backends/s3/), read 2026-12-27), so read access alone cannot plan. The options: **A,** agents never plan against real state: they run `tofu validate`, tflint, Checkov, `tofu test` with mocked providers and Infracost locally, and see the real plan in the pull request's plan comment from the CI plan role (step 1.1), which already holds the passphrase under the repository's rules; no agent permission set is created, and the **Test** below becomes "an agent session has no AWS credentials, and its pull request receives a plan comment from CI"; **B,** a permission set (named `agent-plan`, since the [naming standard](../standards/naming.md) keeps permission sets' plain names) with read access, write access to the lock object only, and the passphrase given to agent sessions, a departure from [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) that exposes the key to every state in the bucket; **C,** option B with a separate passphrase for `envs/aws` only, which narrows what leaks but still puts a secret in agent sessions and adds a second passphrase to keep and rotate. Recommendation: **A,** which keeps the rule that agents hold no secrets and costs only the wait for CI; update [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s AWS bullet and this phase's **Working with AI agents** section to match, and record the decision in the decision log.
- An IAM Identity Center permission set **`rl-aws-agent-plan`** (options B and C above only; its name follows the decision) for agent sessions: read-only access to russetleaf-aws, read access to the OpenTofu state and its lock in russetleaf-infra, and **no** permission to change resources.
- Set up the agent workspace for this phase's repos as [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) describes: an `AGENTS.md` (with the cost rules) and a `CLAUDE.md` that imports it in `russetleaf-infra` and `russetleaf-gitops`; permission settings that allow `tofu plan` and local tools, and deny reading credential files, `tofu apply`, `tofu state` changes, `kubectl apply` and merging; a read-only kubeconfig for the EKS cluster; and the pull-request template with **Done by** and a reviewer checklist.

**Test:** with the agent's role, `tofu plan` in `envs/aws` works and `tofu apply` fails with an access error; IAM Access Analyzer's policy check shows no write actions in the permission set.

## Stage 1: Infrastructure (`russetleaf-infra`)

### Step 1.1: CI roles for the AWS environments

**Do:** extend `russetleaf-infra/bootstrap/` to the **russetleaf-aws** account (GitHub OIDC provider, audit role) with plan and apply roles for `envs/aws-edge` and `envs/aws`, with access to their own keys in the russetleaf-infra state bucket, limited to what each environment manages (the demo-stack apply role cannot touch the edge stack's resources, and vice versa, where IAM conditions allow).

**Test:** a pull request touching `envs/aws-edge` gets a plan comment using the plan role; the apply role can be assumed only from `main`.

### Step 1.2: Always-on edge (`envs/aws-edge`)

**Do:**

- **The `aws.russetleaf.dev` hosted zone** in Route 53 (`prevent_destroy`), **delegated from Cloudflare:** the zone's four name servers become NS records for `aws` in the russetleaf.dev zone, managed with the Cloudflare provider from this root module ([ADR 3010](adr/3010-aws-site-on-a-subdomain.md)).
- **DNSSEC signing** on the `aws.russetleaf.dev` zone (an asymmetric KMS key in `us-east-1`, about $1/month), with its **DS record** added in the russetleaf.dev zone at Cloudflare (Cloudflare provider), so the chain of trust runs from `.dev` through russetleaf.dev to the subdomain.
- ACM certificates: `aws.russetleaf.dev` in `us-east-1` (CloudFront), and `origin.aws.russetleaf.dev` in the ALB's region (the same region if `us-east-1` is the chosen region).
- S3 offline-page bucket with the offline page ("The AWS demo is offline. Visit russetleaf.dev."), the aws.russetleaf.dev **media bucket** (versioned; old versions deleted after 90 days), a **Loki log bucket** (14-day lifecycle) and a **Tempo trace bucket** (7-day lifecycle), both kept in the always-on stack so demo logs and traces can be reviewed after teardown. Every bucket aborts incomplete multipart uploads after 7 days ([ADR 1042](../phase-1-russetleaf-dev/adr/1042-s3-versioning-lifecycle-and-storage-classes.md)). **Origin Access Control** on the two buckets CloudFront serves (the offline page and media); Loki and Tempo are reached through scoped IAM roles, never through CloudFront.
- CloudFront's managed **`SecurityHeadersPolicy`** response-headers policy adding HSTS and the other security headers (custom policies are not part of the Free plan; the WordPress `security-headers` plugin supplies Content-Security-Policy and Permissions-Policy) ([ADR 1032](../phase-1-russetleaf-dev/adr/1032-defense-in-depth.md)).
- CloudFront distribution on the **flat-rate Free plan** ([ADR 3009](adr/3009-edge-waf-on-cloudfront-free-plan.md); subscribe with OpenTofu if the AWS provider supports it, otherwise once with the CLI, recorded in the decision log), with the Route 53 hosted zone attached to the plan and an **edge web ACL** of five rules: the AWS managed core rule set, known bad inputs and Amazon IP reputation list, a rate-based rule on `/wp-login.php`, and a rule blocking `/xmlrpc.php`. Behaviors: default → `origin.aws.russetleaf.dev` (all methods, HTTPS only, the `X-Origin-Verify` secret header, **uncached** with the managed `CachingDisabled` cache policy and the managed `AllViewerExceptHostHeader` origin-request policy, so Host is not forwarded but cookies and query strings are); `/wp-content/uploads/*` → media bucket; `/offline/*` → offline bucket; custom error responses 502/503/504 → `/offline/index.html` with status 503; 10-second error caching; origin timeout 2 s, 1 attempt.
- The secret header value in Secrets Manager.
- SES domain identity for aws.russetleaf.dev, with DKIM records in Route 53; once it shows **Verified**, request **SES production access** for `russetleaf-aws` (`aws sesv2 put-account-details --production-access-enabled --mail-type TRANSACTIONAL --website-url https://aws.russetleaf.dev --contact-language EN`), which step 3.1's test needs (the lead times above).
- **`prevent_destroy`** on the hosted zone, CloudFront distribution, the media, log and trace buckets, the RDS key, and Secrets Manager entries, so no plan (including a revert's) can delete them without a deliberate change (see the Phase 1 design's [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy)).
- A **aws.russetleaf.dev backup bucket** for the logical dumps taken at `demo-down`, and **replication** of it and the media bucket to the backup account (`envs/dr`).
- **The RDS customer-managed KMS key** (`alias/rl-aws-rds`), with `prevent_destroy` and a key policy granting use to RDS in russetleaf-aws (`kms:ViaService` `rds.us-east-1.amazonaws.com`) and administration only to the key custodians ([ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md)). It lives here, not in `envs/aws`, because the final snapshots outlive each demo and can be restored only with the same key: AWS says "A snapshot of an encrypted DB instance must be encrypted using the same KMS key as the DB instance" and "To restore from the final snapshot, first re-enable the KMS key, because the snapshot is encrypted with the same key as the source DB instance" ([Encrypting Amazon RDS resources](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.Encryption.html), read 2026-12-27), and "After a KMS key is deleted, you can no longer decrypt the data that was encrypted under that KMS key, which means that data becomes unrecoverable" ([Delete an AWS KMS key](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html), read 2026-12-27). Unlike the EKS Secrets key (step 1.4), which protects nothing that survives the stack, this key is never scheduled for deletion by `demo-down`.
- Outputs for `envs/aws` (zone ID, certificate ARNs, secret ARN, bucket names, the RDS key's ARN).
- **The `Stack` tag activated as a cost allocation tag:** add `Stack` to `aws_ce_cost_allocation_tag.this` in `envs/org/budgets.tf` (Phase 1 step 2.0 activated only `Env`, `ManagedBy`, `Project` and `Site`), applied once a resource carries the tag, since a tag key can be activated only then; costs are tagged only from activation onward, so step 4.2's report needs it before the first demo.

**Test:** the distribution shows the Free plan with the edge web ACL attached; a request to `/xmlrpc.php` is blocked at CloudFront even with the demo stack down; `curl -I https://aws.russetleaf.dev` returns **503** with the offline page; the page links to russetleaf.dev; the SES identity shows "verified". Add the aws.russetleaf.dev **external uptime check** (expects 200 or the 503 offline page) and confirm it is green and posts to `#rl-aws-alerts` and `#rl-critical` when it fails (test by pointing it at a wrong URL). Leave this stack running from now on (about $1/month).

### Step 1.3: Network (`envs/aws`)

**Do:** VPC across three AZs (in russetleaf-aws): public and private subnets, Internet Gateway, the NAT Gateways decided in step 0.2, an S3 gateway endpoint (free), **interface VPC endpoints** for STS, SQS (Karpenter's interruption queue) and Secrets Manager (private traffic, lower NAT costs; check their hourly cost against demo hours), **VPC flow logs** delivered to the **Log Archive** account, the **default security group with no rules**, the **default VPCs removed** in the allowed regions, and **Route 53 Resolver DNS Firewall** on the VPC with an **allow-list** of the domains the stack needs (AWS service endpoints, GitHub and GHCR, Google sign-in, Slack and the heartbeat service) and everything else blocked, so even a compromised node cannot look up a command-and-control or data-exfiltration domain (first one demo in alert mode to complete the list, then block; [ADR 1017](../phase-1-russetleaf-dev/adr/1017-intrusion-detection-and-prevention.md)); **Route 53 Resolver query logging** for the VPC, delivered to the **Log Archive** account's bucket (1-year retention, Object Lock), for forensics and for reviewing DNS Firewall's blocked lookups (GuardDuty already analyzes the VPC's DNS queries for command-and-control, generated domains and DNS tunneling through its own feed); subnet tags for the Load Balancer Controller and Karpenter discovery.

**Test:** `tofu apply` then `destroy` cleanly; subnets carry the right tags; flow logs arrive in Log Archive; from the test instance, `dig example.com` is blocked by DNS Firewall while AWS endpoints resolve, and both lookups (with the firewall's action) appear in the Resolver query logs in Log Archive; traffic to SQS and STS from a test instance goes through the endpoints (no NAT bytes); (Cost while up: mainly the NAT Gateway.)

### Step 1.4: EKS cluster

**Do:**

- **First: the Bottlerocket spike** (about 2–3 hours; step 0.2's node OS decision): a throwaway cluster with one Bottlerocket node runs Falco's modern eBPF driver, kube-bench's EKS profile and Cilium in chaining mode, against the pass criteria in the [step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#tasks), before the node pools are written. If any criterion fails, both node pools use Amazon Linux 2023 instead, and the result is recorded in the decision log.
- **Before starting: review [ADR 3003](adr/3003-cilium-chaining-on-eks.md)** (its 2026-12-27 Update note): from VPC CNI 1.21.0 the VPC CNI also enforces `ClusterNetworkPolicy` at layers 3 and 4, and DNS-based egress rules (`ApplicationNetworkPolicy` with `domainNames`) exist, but only on nodes launched by **EKS Auto Mode**, which does not support alternate CNI plugins such as Cilium. Decide whether **EKS Auto Mode with the VPC CNI's network policies** replaces Cilium in chaining mode (and, with it, the managed node group and Karpenter of step 1.5), weighing the loss of HTTP rules and Hubble, and record the decision in the decision log. If Cilium chaining stays, Cilium's WireGuard page requires `cni.enableRouteMTUForCNIChaining: true` with CNI chaining.
- **Before starting: review [ADR 1009](../phase-1-russetleaf-dev/adr/1009-gvisor-sandboxing.md)** (its 2026-12-27 Update note): EKS now offers **isolated pods**, each in its own Nitro Sandbox (a Firecracker microVM), chosen with `runtimeClassName: isolated-sandbox` on Kubernetes 1.36 or later and supported instance types, with no GPU passthrough or `hostNetwork`, and with Cilium "not validated" for them at launch. Weigh also the limits AWS lists for pods in a Nitro Sandbox ([Considerations](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-limitations.html), read 2026-12-27): user namespaces are "Not supported on `isolated-sandbox` nodes. kubelet does not start these pods because the `isolated-sandbox` runtime does not advertise user namespace support", so the `hostUsers: false` setting shared with the on-premises pods (step 2.4) is dropped for them; "`kubectl port-forward` can't reach a server that listens only on `127.0.0.1` or `::1` inside the pod", which matters for the UIs this phase reaches by port-forward (Argo CD, Grafana, Hubble UI) if any of them runs isolated; and for the instance metadata service "Only `placement/region`, `placement/availability-zone`, `placement/availability-zone-id`, `services/domain`, and `services/partition` are available. All other IMDS paths return 404", with "IAM credentials are not available through IMDS", so every isolated pod needs EKS Pod Identity for AWS access. This meets the ADR's revisit trigger: decide whether WordPress on EKS (step 3.1) and later workloads run as isolated pods, which sets the Kubernetes version, the instance types and the CNI choice above, and record the decision in the decision log.
- EKS cluster with a small **managed node group** (2 nodes, for example, t3.medium) for Karpenter, CoreDNS and other system pods.
- **Names** ([ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md)): the cluster **`rl-use1`** (also the kubeconfig context and the `cluster` label), the managed node group **`rl-use1-sys`**, and **resource-based node names** (the instance ID rather than the IP address) for every node.
- **Secrets envelope encryption** with a **customer-managed KMS key** ([ADR 3004](adr/3004-eks-component-hardening.md)), created with the cluster in `envs/aws` and scheduled for deletion when the demo stack is destroyed, its key policy granting use only to the cluster's role and administration only to the key custodians. **Check the CIS Amazon EKS Benchmark's current recommendation on Secrets encryption** and cite it in [ADR 3004](adr/3004-eks-component-hardening.md); if it departs from the ADR, bring it to the operator as a decision.
- Kubelet `seccompDefault` on the nodes, plus a **per-pod PID limit** and **hard eviction thresholds** ([ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md)), through the managed node group's launch template (Bottlerocket's TOML settings in its user data, `settings.kubernetes.seccomp-default`, `settings.kubernetes.pod-pids-limit` and `settings.kubernetes.eviction-hard`; the AL2023 node configuration if the spike fails) and Karpenter's node configuration (step 2.3).
- Add-ons: VPC CNI (with its own network policy enforcement **off**, since Cilium enforces policies, and its `aws-node` service account given its own **Pod Identity** role, so the node role does not carry the CNI's permissions; step 0.2), CoreDNS, kube-proxy, **EBS CSI driver** (its controller also through Pod Identity), **Pod Identity agent**.
- **Cilium in chaining mode**, installed by OpenTofu's Helm provider right after the cluster and managed node group exist: `cni.chainingMode: aws-cni`, `cni.exclusive: false`, `enableIPv4Masquerade: false`, `routingMode: native`; Hubble and Hubble Relay on; **WireGuard transparent encryption** on, with `cni.enableRouteMTUForCNIChaining: true` (required with CNI chaining), **if** the installed Cilium version supports it in chaining mode with the VPC CNI (check Cilium's documentation; if it does not, leave it off and record that in the open items of [ADR 1001](../phase-1-russetleaf-dev/adr/1001-no-service-mesh.md), relying on the TLS already on every sensitive connection); ServiceMonitors **off** until monitoring exists (step 2.4); `lifecycle { ignore_changes }` so Argo CD manages it afterwards from `platform/cilium/overlays/aws`. Restart any pods that started before Cilium (for example, CoreDNS) so Cilium manages them.
- A Kubernetes version within **standard support**. EKS charges about six times more per hour for clusters on versions in extended support.
- **API endpoint:** public but **restricted to the main network's address** (private access also on, for the nodes). The demo workflows run on the **on-premises ARC runners** (step 5.1), so they reach it from that address; the workstation does too ([ADR 1030](../phase-1-russetleaf-dev/adr/1030-github-actions-ci.md)).
- **Add-on versions pinned** in OpenTofu; the monthly version-age workflow (Phase 1 step 7.6) checks `aws eks describe-addon-versions` and opens a pull request when newer compatible versions exist.
- **Access entries ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md)):** IAM Identity Center permission-set roles mapped with EKS access policies: **view** (`AmazonEKSViewPolicy`) for day-to-day, **edit** (`AmazonEKSEditPolicy`) for operating, **cluster-admin** (`AmazonEKSClusterAdminPolicy`) only through a separate permission set; plus the CI apply role. Authentication mode **API only** (no `aws-auth` ConfigMap), and the cluster creator's automatic admin access turned off.
- Control plane logging: audit logs only, short CloudWatch retention (they are the useful ones and cost little), with a **subscription filter → Firehose → the Log Archive account's Object Lock bucket**, kept **1 year** ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md)). **CloudWatch Logs metric filters** on the audit log for the persistence alerts (`KubeWorkloadCreatedOutsideArgoCD`, `KubeAdmissionWebhookChanged`, `KubeTokenSecretCreated`; [ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md)) feed CloudWatch alarms to `#rl-security` through the `alerting` module's SNS topic, created and destroyed with the demo stack. **GuardDuty's EKS audit-log monitoring** is off organization-wide (Phase 1 step 2.1b left it for this step); if the decision below turns it on, it starts watching the cluster automatically.
- **GuardDuty for the cluster** (decided in Phase 1 step 2.1b, which left it for here): decide **EKS Protection** (GuardDuty's EKS audit-log monitoring, left off while the Organization had no EKS cluster; the [Phase 3 design](design.md) counts on it) and **Runtime Monitoring** for the EKS nodes against Falco, which already covers runtime (the [Phase 3 design](design.md) estimates its cost), and record the decision and its reason in the decision log. If EKS Protection is decided, turn it on in `envs/security/policies/guardduty-protection-plans.json` in `russetleaf-infra` (`eks_audit_logs` set to `enabled` in both Regions), the GuardDuty policy every account inherits.

**Test:** `kubectl get nodes` shows the managed nodes; `cilium status` is green and `cilium connectivity test` passes; if WireGuard is on, `cilium encrypt status` lists the other nodes as peers; a gp3 PersistentVolumeClaim binds; signing in with the view permission set can list pods but not read Secrets or delete anything; audit-log objects appear in the Log Archive bucket; tear down.

### Step 1.5: Karpenter infrastructure

**Do:** Karpenter's IAM (controller role via Pod Identity, node role and instance profile), the **interruption SQS queue** with EventBridge rules (spot interruption, rebalance, instance state change), and the Karpenter Helm release installed by OpenTofu (NodePools come from GitOps in step 2.3). **GuardDuty Malware Protection for EC2** (left off in Phase 1 step 2.1b, when the Organization ran no EC2): decide whether it scans the nodes' EBS volumes when GuardDuty flags them, and record the decision in the decision log.

**Test:** the Karpenter controller is running and reports no errors.

### Step 1.6: Database and cache

**Do:**

- **Before starting: review [ADR 3007](adr/3007-rds-mariadb-with-rds-proxy.md)** (its 2026-12-27 Update note): since June 30, 2026 IAM database authentication scales with the instance's resources, and since September 12, 2025 RDS Proxy can connect to the database with **end-to-end IAM authentication** instead of a Secrets Manager secret, announced for MySQL and PostgreSQL only. Add to the spike below a test of end-to-end IAM authentication with MariaDB; if it works, decide whether the proxy's `wordpress` password, its secret and its rotation are dropped, and record the result in the decision log. The minimum OpenTofu version for the ephemeral values and write-only arguments in this step is **1.11**.
- **RDS for MariaDB**, the same major version as the on-premises environment (for example, 11.4), Multi-AZ, private subnets, **`manage_master_user_password = true`** (RDS generates, stores and rotates the master password in Secrets Manager), security group allowing only the EKS nodes/pods, parameter group with `require_secure_transport = ON` and TLS 1.2 or later, automated backups (7 days), **CloudWatch Database Insights in Standard mode** (free, 7 days of history: database load and the top SQL statements; the successor to Performance Insights, confirm the current offering when building), **`storage_encrypted = true` with the customer-managed KMS key from `envs/aws-edge`** (step 1.2; snapshots and restored instances use it too, so it must outlive the stack; [ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md)), `deletion_protection = false` (demo), `skip_final_snapshot = false` with a timestamped final snapshot name.
- **RDS Proxy** in front of it (engine family `MYSQL`, which covers MariaDB): `require_tls = true`; an auth entry for the `wordpress` user with **`iam_auth = REQUIRED`**, backed by a Secrets Manager secret whose password OpenTofu sets with an ephemeral value through a write-only argument (never in state); a proxy IAM role that can read only that secret; security groups allowing EKS pods → proxy → RDS only; **Secrets Manager rotation** on the `wordpress` secret ([ADR 3007](adr/3007-rds-mariadb-with-rds-proxy.md)).
- **Spike early (do this first in this step, and record the result in the decision log):** bring up a minimal RDS for MariaDB (single-AZ, smallest instance) with an RDS Proxy (`iam_auth = REQUIRED`), then from a test pod running the WordPress image, use a short PHP script to log in to the proxy with an IAM token over TLS. Costs a few cents for an hour. This decides between:
    - **Pass →** finish the `iam` mode of the `db.php` drop-in in `russetleaf-wordpress` (released through ci → staging → prod like any change), and continue with IAM auth as designed.
    - **Fail →** use the **fallback** from the Phase 3 design ([Risk: confirm IAM tokens work from PHP first](design.md#risk-confirm-iam-tokens-work-from-php-first-with-a-fallback)): set the proxy's auth to `iam_auth = DISABLED`; create the `wordpress` secret with **Secrets Manager automatic rotation** using the **alternating-users** strategy (`wordpress_a` / `wordpress_b`, for example, every 30 days); sync it into the cluster with External Secrets; install **Reloader** (or use Rollouts restarts) so WordPress restarts on a new password; set `database.auth: password` in `overlays/aws`; drop `rds-db:connect` from the WordPress and seed-Job roles and grant them read access to the secret through External Secrets instead. Update steps 1.7, 3.1 and 3.2 accordingly.
- **Before starting: decide the names of the RDS resources and their snapshots** (project review finding `14l`, decision pending). The problem: this step names the final snapshots `russetleaf-aws-final-*`, which follows no rule, and the [naming standard](../standards/naming.md)'s AWS table covers neither DB instances nor snapshots, while the restore logic and the housekeeping below find snapshots by name. The standard: RDS requires that a snapshot identifier "Must contain from 1 to 255 letters, numbers, or hyphens", "First character must be a letter" and "Can't end with a hyphen or contain two consecutive hyphens" ([CreateDBSnapshot](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_CreateDBSnapshot.html), read 2026-12-27), and the project's general rule is `rl-<scope>-<purpose>[-<detail>]`. The options: **A,** add a row to the standard: DB instances, proxies, subnet and parameter groups and ElastiCache replication groups `rl-<scope>-<purpose>` (`rl-aws-wordpress`), and snapshots `<instance>-<kind>-<YYYYMMDDTHHMMSSZ>` in lower case, since RDS stores identifiers in lower case (`rl-aws-wordpress-final-20261227t150000z`), so the restore logic matches `rl-aws-wordpress-final-*` and sorts by time; **B,** keep `russetleaf-aws-final-*` as an exception written into the standard. Recommendation: **A,** consistent with every other AWS name and with the etcd snapshot files' time format; the rule goes into the standard once approved, and the decision is recorded in the decision log.
- **Restore logic:** look up the most recent final snapshot (by the name decided above); if one exists, restore from it, otherwise create an empty database.
- **ElastiCache Valkey** replication group (primary + replica, Multi-AZ), TLS in transit, and an **AUTH token generated fresh on every `demo-up`** (a OpenTofu ephemeral random value written through a write-only argument to Secrets Manager and the replication group, never in state), so the token changes every demo without a rotation job ([ADR 3007](adr/3007-rds-mariadb-with-rds-proxy.md)).
- Snapshot housekeeping: keep the last 3 final snapshots (a small Lambda or a scheduled GitHub Action deletes older ones).
- **GuardDuty RDS Protection** (left off in Phase 1 step 2.1b, when the Organization had no database): decide it for the RDS instance, and **Lambda Protection** if the snapshot housekeeping is a Lambda function; record both decisions in the decision log.

**Test:** the spike's result is recorded in the decision log. **IAM path:** from a test pod, generate a token (`aws rds generate-db-auth-token --hostname <proxy-endpoint> --port 3306 --username wordpress`) and log in to the **proxy** over TLS with it (the MariaDB client needs its cleartext plugin enabled to send the token); confirm a plain password and a non-TLS connection are refused, and that a non-TLS connection straight to the RDS instance is refused too; `SHOW STATUS LIKE 'Ssl_cipher'` is non-empty for the proxy's sessions; the `db-setup` Job connects with TLS, verifying the RDS CA bundle; Security Hub's RDS encryption check passes. **Fallback path:** log in to the proxy with the synced password, trigger a rotation by hand (`aws secretsmanager rotate-secret`), and confirm the old password keeps working until the next rotation and WordPress picks up the new one after its restart. Either way: confirm the master password exists only in Secrets Manager; connect to Valkey with TLS and the token, and confirm the token differs from the previous demo's; destroy creates a final snapshot; the next apply restores from it (create a test table to prove it).

### Step 1.7: aws.russetleaf.dev app resources and permissions

**Do:**

- Using the shared modules: Secrets Manager entries for aws.russetleaf.dev.
- **WAF web ACL** for the ALB: AWS managed rule groups **core rule set**, **known bad inputs**, **WordPress application**, **PHP application**, **SQL database** and **Amazon IP reputation list** (blocking), plus the **anonymous IP list** in **count mode** only (it would also block real visitors on VPNs and hosting providers; its counts are reviewed after a few demos); a rate-based rule on `/wp-login.php` and a rule blocking `/xmlrpc.php`. Check that the rule groups' capacity (WCUs) stays within the web ACL's included 1,500.
- **Pod Identity associations** (one IAM role per service account, least privilege): WordPress (media bucket, SES send, **`rds-db:connect` on the proxy's `wordpress` user**), External Secrets (aws.russetleaf.dev secrets), ExternalDNS (the aws.russetleaf.dev zone), Load Balancer Controller, seed Job (read russetleaf.dev's backup and media buckets **in the russetleaf-onprem account**, granted by bucket policies there (and KMS key policies if those buckets use customer-managed keys), write aws.russetleaf.dev media bucket, `rds-db:connect` through the proxy), `db-setup` Job (read the RDS-managed master secret and the `wordpress` secret), Falcosidekick/OpenCost if they need AWS APIs.
- **Before starting: decide how far the ExternalDNS role's write access reaches** (pending the operator): whether `route53:ChangeResourceRecordSets` is limited to `origin.aws.russetleaf.dev` and its TXT ownership record `a-origin.aws.russetleaf.dev` with `route53:ChangeResourceRecordSetsNormalizedRecordNames`, or left on the whole zone; the full brief is decision 3 of the [step 1.7 spec](../specs/phase-3/1.7-app-resources-and-permissions.md#decisions).
- **Before starting: decide how WordPress on EKS sends mail through SES** (project review finding `14i`, decision pending). The problem: this step offered SES SMTP credentials, which are a long-term IAM user key, while step 4.1 checks that "no pod has an AWS key (Pod Identity everywhere)", and the Organization's `DenyIAMUsers` SCP allows IAM users and access keys only under `/rl-onprem-cluster/` in russetleaf-onprem, so an SMTP user in russetleaf-aws is refused as built. The standard: AWS says "Don't use temporary AWS credentials to derive SMTP credentials. The SES SMTP interface doesn't support SMTP credentials that have been generated from temporary security credentials", and "Mail Manager SMTP is the recommended option for sending email over SMTP" ([Obtaining Amazon SES SMTP credentials using IAM](https://docs.aws.amazon.com/ses/latest/dg/smtp-credentials.html), read 2026-12-27). The options: **A,** the SES API (`SendEmail` through the AWS SDK for PHP, already in the image for the summary-queue plugin) with `ses:SendEmail` on the aws.russetleaf.dev identity in the WordPress Pod Identity role, through a second mode of the project's `smtp-ses` must-use plugin chosen by an environment variable, so the same image still uses SMTP on russetleaf.dev; no static key, and step 4.1's check holds; **B,** SES SMTP credentials as offered, which needs an SCP change for russetleaf-aws and an exception to step 4.1's check, recorded with its reason; **C,** Mail Manager's SMTP credentials, a password in Secrets Manager rather than an AWS key, which AWS recommends for SMTP but adds an ingress endpoint, a traffic policy and a rule set to the demo stack. Recommendation: **A,** the only option with no long-term credential, matching the design's "AWS access (S3, SES) via EKS Pod Identity"; record the decision in the decision log and update the [Phase 3 design](design.md)'s values example.
- The SES credential decided above (none for option A), the **Google OAuth client** secret for aws.russetleaf.dev (a separate client from russetleaf.dev's, redirect URL `https://aws.russetleaf.dev/...`, created in the Google Cloud console), and the **Slack bot token** entry for aws.russetleaf.dev (same bot, separate entry so the sites stay independent).
- **`alerting` module:** SNS topics; CloudWatch alarms for the ALB (5xx rate, target response time), RDS (CPU, free storage, connections, replica lag) and ElastiCache (memory, evictions), created and destroyed with the demo stack; Amazon Q Developer channel configurations for `#rl-aws-alerts`, `#rl-critical` and `#rl-costs` (the Slack workspace is authorized once in the AWS console, then managed in OpenTofu).

**Test:** with `aws iam simulate-principal-policy`, each role allows exactly what it should and nothing else; forcing a CloudWatch alarm into ALARM state (`aws cloudwatch set-alarm-state`) posts to `#rl-aws-alerts`.

### Step 1.8: Argo CD on EKS

**Do:** OpenTofu installs Argo CD with Helm and applies the root Application pointing at `russetleaf-gitops/bootstrap/aws`. (In the Advanced tier, step 5.5 replaces this with management from the on-premises Argo CD hub; this per-cluster setup stays as the fallback.) Argo CD's UI is reached by `kubectl port-forward` only (no public endpoint for demos). **Argo CD Notifications** post to `#rl-deploys`, prefixed `[aws]`.

**Test:** Argo CD lists the AWS root app (it shows missing components until Stage 2), and its first sync appears in `#rl-deploys`.

### Step 1.9: `russetleaf-infra` CI for AWS

**Do:** extend the on-premises environment's OpenTofu pipeline (Phase 1 step 2.4) to `envs/aws-edge` and `envs/aws`: tflint with the AWS ruleset, **Checkov** with the custom policies on the source and saved plans (results in GitHub code scanning), **Infracost** comments (especially useful here: they show the monthly cost of the always-on edge and of the demo stack if left running), and **`tofu test`** (with mocked providers where possible) for the AWS-specific modules (`alerting`, the CloudFront edge, RDS restore logic). `envs/aws-edge` applies go through the `apply` GitHub Environment after merge, like `envs/onprem`. `envs/aws` applies are done only by the demo workflows (Stage 5), which also require approval in the `apply` environment, never automatically on merge, so merging never starts a paid stack.

**Test:** a pull request shows plans and Infracost comments for all three environments; `tofu test` passes (and fails on a deliberately broken module input); a resource outside `us-east-1` (`us-west-2` is allowed only in `envs/dr`) or using an unapproved instance family fails the custom Checkov policies.

## Stage 2: AWS platform (`russetleaf-gitops`)

### Step 2.1: AWS root app and sync waves

**Do:** `bootstrap/aws/` root app with sync waves: Karpenter NodePools and storage first; then External Secrets, Load Balancer Controller, ExternalDNS, Kyverno; then monitoring and Argo Rollouts; then WordPress. Exclude on-premises only components (cloudflared, the Cilium Gateway and its routes, local-path, MariaDB, Valkey, ARC).

**Test:** Argo CD syncs the root app; the order of creation matches the waves.

### Step 2.2: AWS-only platform components

**Do:**

- `platform/ingress/overlays/aws`: AWS Load Balancer Controller (Pod Identity).
- `platform/external-dns/`: ExternalDNS for the aws.russetleaf.dev zone, `--policy=sync`, a domain filter limited to `origin.aws.russetleaf.dev`, TXT ownership records.
- `platform/storage/overlays/aws`: gp3 StorageClass as default.

**Test:** a test Ingress creates an ALB and an `origin` DNS record; deleting it removes both.

### Step 2.3: Karpenter NodePool

**Do:** `platform/karpenter/`: `EC2NodeClass` (a **`Name` tag** of `rl-use1-wk`, per [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md); Bottlerocket (AL2023 if step 1.4's spike failed; step 0.2) with a **pinned AMI version**, tracked by Renovate rather than "latest", so node images only change through a reviewed pull request; subnets and security groups by tag, encrypted gp3 root volume, **IMDSv2 required with a hop limit of 1** so pods cannot reach the node's instance credentials; kubelet settings for `systemReserved`, `kubeReserved`, hard eviction thresholds and the **per-pod PID limit** from [ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md), set through the EC2NodeClass's kubelet settings or Bottlerocket's TOML user data, whichever the installed Karpenter version supports, with `seccomp-default` in the user data); **general NodePool** (spot + on-demand, several instance families, consolidation on, disruption budget). The NodePool adds the **startup taint** `node.cilium.io/agent-not-ready=true:NoExecute`, so no pod is scheduled on a new node until Cilium is running there.

**Test:** scaling a test Deployment up adds nodes, scaling down removes them; new nodes only accept pods once Cilium is ready (the startup taint is removed); simulate a spot interruption (for example, AWS FIS or by hand) and watch Karpenter replace the node.

### Step 2.4: Shared platform services on AWS

**Do:** add `overlays/aws` for each shared component, changing only what AWS needs:

- **Before starting: review [ADR 1006](../phase-1-russetleaf-dev/adr/1006-tempo-tracing.md)** (its 2026-12-27 Update note): the operator accepted single-binary (monolithic) Tempo **on premises only**, as a departure from Grafana's guidance ("While it's possible to deploy monolithic mode in a Kubernetes cluster, it is not recommended for production use", Grafana, "Deploy Tempo"). The **Tracing** item below runs the same single binary on EKS, with 100% sampling and 7-day retention in the trace bucket that outlives each demo. Decide whether the same departure applies to clusters that live a few hours, or whether the demos run another mode, and record the decision in the decision log.
- External Secrets: Pod Identity instead of the bootstrap key.
- Monitoring: same stack; add CloudWatch metrics (ALB, RDS, RDS Proxy, ElastiCache) per the step 0.2 decision, in place of the on-premises environment's MariaDB and Valkey exporters. The WordPress chart's `apache_exporter`, custom metrics and alerts work unchanged; point the `blackbox_exporter` probes at WordPress's in-cluster Service. Grafana is reached by `kubectl port-forward` only (there is no Cloudflare Access on this site). Alertmanager overlay: external labels `site=aws`, `cluster=rl-use1`; receivers for `#rl-aws-alerts` and `#rl-critical`, plus the shared `#rl-security`, `#rl-mlops` and `#rl-costs` routes; the `Watchdog` heartbeat goes to its **own** heartbeat check, which is paused when the demo stack is down.
- **CiliumNetworkPolicies:** the same cluster-wide baseline and per-component policies from each component's `base/` (Phase 1 step 6.3), with AWS-specific destinations in `overlays/aws`: WordPress → the **RDS Proxy** and **ElastiCache** endpoints **by DNS name** instead of in-cluster MariaDB and Valkey; inbound to WordPress from the ALB (target-type `ip`, so traffic arrives from the VPC; allow the VPC's CIDR or the ALB's subnets); no cloudflared policy.
- **Cilium and Hubble metrics:** the same `platform/cilium/` monitoring values as on premises (ServiceMonitors, Hubble metric set, dashboards, alert rules), now that the Prometheus Operator exists; Hubble UI by `kubectl port-forward`.
- The same **Secrets Not From Env Vars**, user-namespace (if supported) and **mirrored-image** settings as on premises: EKS pulls the critical third-party images from the GHCR mirror.
- **Pod Security Admission labels** on every namespace, as on premises (EKS does not enforce Pod Security by default), plus Kyverno's `restricted` set for application namespaces and the service-account token default.
- Kyverno: the same policy set as on premises, including SBOM and **SLSA provenance** attestations, upstream signature checks and **seccomp `RuntimeDefault`** (but not the gVisor rule: gVisor is on-premises only, so the WordPress AWS overlay leaves `runtimeClassName` unset; see [ADR 1009](../phase-1-russetleaf-dev/adr/1009-gvisor-sandboxing.md)) (AWS's own add-on images are not signed with cosign, so they stay covered by the registry allow-list and digest pinning); add AWS's add-on registries (the EKS add-on ECR registries and `public.ecr.aws`) to the **Restrict Image Registries** allow-list, and narrow **`PolicyException`s** for AWS-managed `kube-system` components that need privileged or host access or do not meet the label, probe, non-root or read-only rules (the VPC CNI's `aws-node`, `kube-proxy`, the EBS CSI node agent, the Pod Identity agent), plus Cilium and Falco. The project's own workloads get no exceptions.
- Argo Rollouts: an `AnalysisTemplate` variant using **CloudWatch** (ALB 5xx rate and target response time) instead of the on-premises Cilium Gateway's metrics.
- **Logging:** `platform/logging/overlays/aws`: Loki (S3 via a Pod Identity role on the aws.russetleaf.dev log bucket, 14-day retention) and Alloy with `site=aws`; no Talos log receiver; the EKS control-plane audit logs stay in CloudWatch. Alloy gets the same narrow Kyverno exception as on premises.
- **Tracing:** `platform/tracing/overlays/aws`: Tempo (S3 via a Pod Identity role on the trace bucket, 7-day retention), **always on**; Alloy's OTLP receiver forwards to it; tracing turned on in the WordPress values with **100% sampling**.
- Falco: modern eBPF on Bottlerocket (as step 1.4's spike confirmed; AL2023 if it failed), same custom rules (including the **process allow-lists**); Falcosidekick to `#rl-security`; the same health alerts as on premises (`FalcoNotRunning`, `FalcosidekickOutputErrors`, `FalcoEventsDropped`). On EKS, `FalcoNotRunning` also catches a new Karpenter node where Falco has not started.
- Kyverno's Policy Reporter and Argo Rollouts notifications: same Slack setup as on premises, prefixed `[aws]`.
- cert-manager and trust-manager with the internal CA (as on premises, [ADR 1028](../phase-1-russetleaf-dev/adr/1028-internal-pki.md)); namespace LimitRanges and ResourceQuotas from the Kyverno generate rule; the `ArgoCDAppOutOfSync` alert.
- Trivy Operator and OpenCost (with AWS on-demand/spot pricing).

**Test:** each component is healthy; aws.russetleaf.dev's logs are searchable in Grafana and remain in the log bucket after `demo-down`; the on-premises environment's Kyverno rejection tests (unsigned image, unlisted registry, `:latest`, missing labels or memory limit, privileged, root, writable root filesystem, no probes, NodePort/LoadBalancer Service, duplicate Ingress host) all still fail on EKS; OpenCost shows EC2 costs for the nodes.

### Step 2.5: kube-bench and Kubescape scan

**Do:**

- **kube-bench** (see [ADR 3001](adr/3001-kube-bench-eks-only.md)): `platform/kube-bench/` holds **Job templates, one per node pool** (the managed node group and the Karpenter general pool), using the **EKS CIS benchmark** profile, writing **JSON and text** output, with `ttlSecondsAfterFinished` so they clean up. They are applied by the `demo-up` workflow (step 5.1), not synced by Argo CD. For now, run them by hand:
    - the JSON output reaches **Loki** through Alloy; add a Grafana panel (pass/fail/warn counts per node pool, per run) using Loki's JSON parsing
    - commit a summary to `docs/security/kube-bench-eks-<date>.md`, and add an `eks` section to `docs/security/kube-bench-accepted.yaml` (created in Phase 1 step 7.2 with its `onprem` section) listing accepted findings with reasons
    - the summary covers each node pool, with any failures and why they are accepted or fixed. The summary states that the **control plane is AWS-managed** (shared-responsibility model): EKS enables only Node and RBAC authorization plus AWS's access-entry webhook, and ABAC cannot be enabled; kube-bench's node-side checks (kubelet anonymous access off, webhook authorization) must pass. As a direct check, from a test pod an anonymous request to a node's kubelet API (`curl -sk -o /dev/null -w '%{http_code}' https://<node-ip>:10250/pods`) must return `401`, for a managed node-group node and a Karpenter-created node alike.
- A **Kubescape CLI** scan of the EKS cluster from the workstation (NSA-CISA and MITRE ATT&CK frameworks, plus RBAC analysis; nothing installed in the cluster), saved in `docs/security/` with a summary, and compared with the on-premises cluster's scores. Fill in the EKS open item in [ADR 1003](../phase-1-russetleaf-dev/adr/1003-kubescape-cli-not-operator.md).

**Test:** a kube-bench Job runs on each node pool and completes; its results appear in the Grafana panel (from Loki); the summary and accepted-findings file are committed; the Kubescape report is committed; the Compliance dashboard shows EKS next to the on-premises cluster (Trivy Operator metrics); any differences between the on-premises and EKS Kubescape scores are explained (for example, AWS-managed components).

## Stage 3: WordPress on aws.russetleaf.dev

### Step 3.1: WordPress AWS overlay

**Do:** `apps/wordpress/overlays/aws`:

- `WP_HOME`/`WP_SITEURL` = `https://aws.russetleaf.dev`; the HTTPS-behind-proxy setting.
- 3 replicas, HPA (3–10), PDB, **topology spread** across AZs.
- **`database.auth: iam`** with the **RDS Proxy endpoint**, region and the RDS CA bundle (no database password Secret at all); Valkey endpoint (TLS);
- `apps/db-setup/`: an idempotent **PreSync Job** that reads the master and `wordpress` secrets and runs `CREATE USER IF NOT EXISTS` / `GRANT` for the `wordpress` user (real work only on the first demo; the user survives in the final snapshot); aws.russetleaf.dev media bucket with the **CloudFront domain** as the media URL in the offload plugin, SES for email.
- Ingress for the ALB: `origin.aws.russetleaf.dev`, the ACM certificate, the WAF ACL, a listener rule requiring the `X-Origin-Verify` header (requests without it get 403), and a security group allowing only the CloudFront origin-facing prefix list.
- **Admin sign-in:** the same Google OIDC plugin configuration as on premises, with aws.russetleaf.dev's client; a **second Ingress in the same ALB group** for `/wp-admin/*` and `/wp-login.php` with the ALB's **OIDC authentication** (Google) in front; no extra CloudFront behaviors are needed, since the default behavior is already uncached and forwards cookies and query strings ([ADR 3009](adr/3009-edge-waf-on-cloudfront-free-plan.md)).
- The Rollout using the CloudWatch analysis template.

**Test:** after sync, aws.russetleaf.dev switches from the offline page to the live site on its own; WordPress's custom metrics and `apache_exporter` are scraped, and the metrics port is **not** reachable through CloudFront or the ALB; the WordPress pods have **no database password** in their environment or Secrets; a forced Multi-AZ failover (`aws rds reboot-db-instance --force-failover`) causes only a few seconds of errors, and terminating a WordPress node lets Karpenter replace it with the site staying up (record both recovery times in [ADR 1014](../phase-1-russetleaf-dev/adr/1014-availability-levels.md)); requesting the ALB directly (without CloudFront) returns 403; media loads from CloudFront; a test SQL-injection request and a PHP injection probe are blocked by WAF, and a request from an anonymizing proxy is counted but not blocked; the password-reset email arrives (SES sandbox: send to a verified address, or request production access). `/wp-admin` requires a Google login at the ALB, then signs in to WordPress with Google and no password; a password login attempt is rejected; a REST API request with an application password still works.

### Step 3.2: Content

**Do:**

- `apps/seed-from-dev/`: the one-off seed Job (manual sync): download the latest russetleaf.dev backup, import into RDS **through RDS Proxy with an IAM token**, `wp search-replace 'russetleaf.dev' 'aws.russetleaf.dev' --all-tables`, `aws s3 sync` the media.
- Run it once for the first demo.

**Test:** aws.russetleaf.dev shows the same posts and images as russetleaf.dev; destroy and re-create the demo stack, and the content is still there (restored from the final snapshot).

## Stage 4: Security and cost review

### Step 4.1: Security review

**Do:** run an OWASP **ZAP baseline scan** against aws.russetleaf.dev (through CloudFront) and check the **security headers** (for example, with `curl -I` and a header-checking tool); confirm and document the **component hardening checks** for EKS ([ADR 3004](adr/3004-eks-component-hardening.md) and [ADR 1031](../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md): envelope encryption with the customer-managed key and endpoint access in `aws eks describe-cluster`, PSA labels with pinned versions on every namespace, no service-account token on WordPress pods, kubelet read-only port refused); **Security Hub** shows russetleaf-aws with no unexplained critical or high findings (record the score; optionally turn on **Inspector** for the EKS nodes during this demo); no instance allows IMDSv1; the ALB rejects non-CloudFront traffic; RDS, RDS Proxy and Valkey are not reachable from outside the VPC; DNS Firewall's blocked lookups are reviewed in the Resolver query logs (only expected blocks); no application holds a database password (IAM tokens through the proxy), and the master password is RDS-managed and rotating; no pod has an AWS key (Pod Identity everywhere); the [ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md) checks pass on EKS (a fork bomb stops at the PID limit, a CronJob created by hand raises the persistence alarm, Kyverno rejects a Role with `impersonate`, the exfiltration test is blocked); the [ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md) checks pass on aws.russetleaf.dev (the privacy notice is linked, the no-cookies check passes, and, if EKS Protection is on, GuardDuty's EKS finding types are in the ATT&CK map); the [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md) checks pass on EKS (Kyverno's three admission replicas spread across zones, the ValidatingAdmissionPolicy backstops present, metrics-server and Prometheus verifying the kubelets' certificates, the enabled admission plugins recorded from AWS's documentation for the version, and the cluster PKI noted as AWS's responsibility); access entries match [ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md) (no unexpected cluster-admin, authentication mode API only) and the demo's audit logs reached the Log Archive bucket; platform namespaces are default-deny; if step 1.4 turned on EKS Protection, GuardDuty shows the EKS cluster under audit-log monitoring, with any findings explained (and `aws guardduty create-sample-findings` for EKS reaching `#rl-security`), and otherwise the decision log's reason is cited; AWS WAF blocks requests to `/xmlrpc.php` and rate-limits `/wp-login.php`, at both the edge (Free plan web ACL) and the ALB; the edge ACL is attached and the Route 53 zone shows under the plan ([ADR 3009](adr/3009-edge-waf-on-cloudfront-free-plan.md)); pod traffic between nodes is encrypted (WireGuard), or the ADR explains why not; CiliumNetworkPolicies enforce (from a WordPress pod, `curl https://example.com` is blocked; `hubble observe --verdict DROPPED` shows only expected drops); Kyverno enforces; Falco alerts fire on EKS (repeat the on-premises environment's `kubectl exec` test); Trivy Operator reports; kube-bench and Kubescape reports committed for this demo; a **Prowler** run (the `russetleaf-infra` workflow from Phase 1 step 7.5, triggered by hand) with the demo stack up, covering EKS, RDS, ElastiCache, the ALB and the rest of `envs/aws`, with findings fixed in OpenTofu or explained (fill in the AWS open item in [ADR 1007](../phase-1-russetleaf-dev/adr/1007-prowler-not-threatmapper.md)).

Also add the **AWS WAF steps** to the `under-attack.md` and `emergency-vulnerability.md` runbooks from Phase 1 step 7.14 ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)): a tighter rate-based rule and a custom block rule on the edge and ALB web ACLs, made through a OpenTofu change, or in an emergency through the console, recorded in the incident thread and brought back into OpenTofu the same day.

**Test:** a written checklist in `docs/` with each item checked; during this demo, a custom block rule added by following the emergency-vulnerability runbook blocks a test request at the edge, and is then removed through OpenTofu.

### Step 4.2: Cost review

**Do:** the per-demo cost report:

- **Before starting: review [I1-55](../phase-1-russetleaf-dev/improvements.md#the-list) (OpenCost Cloud Costs)** ([ADR 1012](../phase-1-russetleaf-dev/adr/1012-opencost-and-aws-billing.md), its 2026-12-27 Update note): OpenCost's Cloud Costs "reads your AWS Cost and Usage Report (CUR) through Amazon Athena" (OpenCost, "Installing on Amazon Web Services (AWS)"), so the demos' actual AWS charges could appear in OpenCost beside their in-cluster allocation, at the price of a Cost and Usage Report export, an S3 bucket for it and one for Athena's query results, an Athena table, and an identity with OpenCost's Cloud Costs IAM policy. Decide whether the demos add it alongside the Cost Explorer report below, record the decision in the decision log, and set I1-55's status.
- A **daily scheduled workflow** in `russetleaf-infra` (Cost Explorer data lags about 24 hours) that checks for recent demo usage, queries **Cost Explorer** grouped by the `Site` and `Stack` tags (`Site` activated as a cost allocation tag in Phase 1 step 2.0, `Stack` in step 1.2), and posts "Last demo: $X for Y hours ($Z/hour)" to `#rl-costs`, compared with the ~$0.70/hour estimate. After the first full demo, also compare it with OpenCost's estimate for the same demo (captured before `demo-down`), and record both in [ADR 1012](../phase-1-russetleaf-dev/adr/1012-opencost-and-aws-billing.md).

**Test:** the day after a demo, the cost report appears in `#rl-costs` with the right hours; actual cost per demo hour is recorded in the decision log, and the Phase 3 design is updated if the estimates were off.

### Step 4.3 (optional): Istio ambient experiment on EKS

**Do:** during a demo session, install **Istio ambient mode** alongside Cilium on the EKS cluster (Istio's instructions for running with Cilium), add the WordPress namespace to the mesh, and try mTLS plus one layer-7 authorization policy. Measure the extra memory and latency, note any conflicts with Cilium's policies, then remove it before `demo-down`. Add the findings to [ADR 1001](../phase-1-russetleaf-dev/adr/1001-no-service-mesh.md). Nothing in the site depends on it.

**Test:** the ADR includes the EKS findings (resource use, latency, setup issues, what it added), and Istio is fully removed afterwards.

### Step 4.4 (optional): Tetragon process enforcement on EKS

**Do:** during a demo session, install **Tetragon** (Cilium's runtime-security tool) and add a tracing policy that **kills any process** in the WordPress pods that is not on its allow-list (`apache2`, `php`). Check that normal traffic and uploads still work, then try running an unlisted program. Measure Tetragon's memory use per node, remove it before `demo-down`, and record the findings in [ADR 1015](../phase-1-russetleaf-dev/adr/1015-process-allow-listing.md) (including whether it is worth trying on premises).

**Test:** an unlisted process in a WordPress pod is killed immediately (and reported); the site keeps working; Tetragon is fully removed afterwards.

## Stage 5: Demo operations

### Step 5.1: Demo workflows

**Do:** GitHub Actions in `russetleaf-infra`, started by hand (`workflow_dispatch`), running on the **on-premises ARC runners** (Phase 1 step 5.5), so the restricted EKS API endpoint accepts them:

- **`demo-up`:** `tofu apply` in `envs/aws`; wait for Argo CD to sync; wait until aws.russetleaf.dev returns 200; resume the aws.russetleaf.dev heartbeat check; **run the kube-bench Jobs** (one per node pool), wait for them to finish, collect their JSON and text output as workflow artifacts, compare with `docs/security/kube-bench-accepted.yaml`, commit the summary to `docs/security/` (through a pull request on `russetleaf-gitops`), and post pass/fail/warn counts to `#rl-security`, flagging new failures; post the start time (for example, as a tag on the VPC) and "aws.russetleaf.dev demo started" to `#rl-aws-alerts`.
- **`demo-down`:** take a **logical dump** of the RDS database (a one-off Job through RDS Proxy) into the aws.russetleaf.dev backup bucket, which replicates to the backup account (see the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)); create an Alertmanager **silence** for `site=aws` and pause the aws.russetleaf.dev heartbeat check; suspend Argo CD auto-sync; delete the Applications in reverse order; wait until the ALB, the `origin` record and the Karpenter nodes are gone (with timeouts); `tofu destroy` in `envs/aws`; confirm aws.russetleaf.dev returns the 503 offline page and no tagged demo resources remain; post "aws.russetleaf.dev demo stopped" (with the run time) to `#rl-aws-alerts`.
- **Safety net:** a scheduled workflow (hourly) that alerts `#rl-costs` and `#rl-critical` (and optionally runs `demo-down`) if the demo stack has been up longer than a set limit (for example, 6 hours).
- **Runbook** `docs/runbooks/demo-teardown-stuck.md` in `russetleaf-infra` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)): what `demo-down` waits for and why it hangs (an ALB or target groups left by the Load Balancer Controller, network interfaces left by the VPC CNI, Karpenter nodes not terminating, finalizers on Ingresses or NodeClaims, security groups still referenced); finding leftovers by the `Stack` tag (the Resource Groups Tagging API) and deleting them in dependency order; when to re-run `tofu destroy`; and confirming the cost has stopped. Add it to the [runbook index](../runbooks.md).

**Test:** run `demo-up` and `demo-down` end to end twice without manual steps (each `demo-up` producing a kube-bench summary pull request and a `#rl-security` message), and confirm the teardown produces **no** alert noise in Slack (only the "stopped" message); force the safety net by lowering the limit; a tagged test resource left outside OpenTofu before `demo-down` is reported by the workflow's final check, then found and removed by following the stuck-teardown runbook.

### Step 5.1b: Rollback drill on EKS

**Do:** during one demo, run the AWS rollback paths from the rollback runbooks: deploy a deliberately broken WordPress version and let the **Argo Rollouts canary (CloudWatch analysis) roll it back**; take a manual RDS snapshot, then do a **point-in-time restore** of RDS to a moment before a test change, and flush the ElastiCache object cache as `rollback-data.md` requires; and for a `schema-change` release, confirm the manual RDS snapshot is taken before the demo uses it. Record the times in the decision log.

Also restore aws.russetleaf.dev's database **from the latest logical dump in the backup account** into the fresh RDS instance (the disaster-recovery path when snapshots are unavailable).

**Test:** the broken version is rolled back automatically; the point-in-time restore recovers the earlier data; the restore from the backup account's dump works; the timings are recorded.

### Step 5.1c: Forensic hold and forensics drill on EKS

**Do:** add the EKS steps to the compromised-container runbook from Phase 1 step 7.13 ([ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md)), and the infrastructure they need:

- **Forensic hold** in the demo workflows (step 5.1): `demo-down` stops with a clear message, and the safety net alerts but does not run `demo-down`, while any resource in the demo stack is tagged `ForensicHold=true`. A `forensic-hold` workflow (`workflow_dispatch`, with `set` and `release` inputs) adds or removes the tag on the VPC and posts to `#rl-security`.
- **In `envs/aws`:** an **isolation security group** with no rules; a policy granting **SSM Session Manager** access, kept detached from the node roles and attached only during an incident (by the runbook, through the break-glass permission set); session logging to the Log Archive account.
- **Runbook, EKS section:** annotate the node `karpenter.sh/do-not-disrupt: "true"` and set the forensic hold; run the shared freeze, contain and capture steps with the toolkit pod; capture whole-node memory with **AVML** through SSM (on Bottlerocket, a Session Manager session to the control container, then the admin container, enabled for the incident, for a root shell on the host; whether Bottlerocket's kernel lockdown lets AVML read memory is checked in step 1.4's spike), uploaded to the evidence bucket with a presigned URL; take an **EBS snapshot** of the node's volume tagged `ForensicHold=true`; swap the instance's security groups for the isolation group and turn on termination protection; record the VPC flow log and Resolver query log time ranges. Note that a **spot** node can be reclaimed with two minutes' warning, so memory comes first.
- Check whether the kubelet's **checkpoint API** works on the EKS nodes, and record the result in [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md).

**Test:** during one demo, repeat the Phase 1 drill on a aws.russetleaf.dev WordPress pod (the marker string found in the captured memory, the quarantined pod cut off while a replacement serves the site); the AVML image and EBS snapshot exist, and the hashes in the evidence bucket match; Karpenter does not remove the held node during the drill; `demo-down` refuses to run while the hold is set, and the safety net (with its limit lowered) alerts without tearing down; after the runbook's release steps (termination protection off, then `forensic-hold release`), `demo-down` completes; the SSM policy is detached again. Record the time from alert to evidence uploaded in the decision log.

### Step 5.2: Full rehearsal and end-to-end verification

**Before starting: decide the name of the verification records** (decision pending; the brief is [Decision 1 of 1](#decision-1-of-1-the-name-of-the-verification-records), after this step's **Test**).

**Do:** write the runbook `docs/runbooks/aws-end-to-end-check.md` in `russetleaf-infra` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)): an ordered list of checks across the whole AWS stack, each with its expected result:

1. **Offline page:** aws.russetleaf.dev serves the offline page with status 503 while the stack is down.
2. **`demo-up`:** the stack comes up, Argo CD syncs, and aws.russetleaf.dev returns 200.
3. **Tracing:** a page request produces one trace in Tempo, covering WordPress, the database and the cache.
4. **Progressive delivery:** an Argo Rollouts canary promotes on passing analysis (and aborts on failing analysis).
5. **Admission policy:** Kyverno rejects an unsigned image.
6. **Runtime security:** a shell in a WordPress pod raises a Falco alert in Slack.
7. **Cost:** OpenCost shows the namespaces' costs for the session.
8. **`demo-down`:** the stack is removed, nothing is left running, and the offline page returns.

Run it once as a rehearsal, fix the runbook where it differed, then run it for real and file a **dated verification record** (each check's result, the stack time used and the session's cost) in `docs/` of `russetleaf-infra`, linked from the decision log. A screen recording is optional. Add the runbook to the [runbook index](../runbooks.md).

**Test:** every check passes in under an hour of stack time, and the verification record is filed and linked from the decision log.

#### Decision 1 of 1: the name of the verification records

Pending the operator; raised by the review of `russetleaf-infra` pull request 113, 2026-12-29.

**The problem:** this step files a dated verification record (each check's result, the stack time used and the session's cost) in `docs/` of `russetleaf-infra`, a public repository. The [naming standard](../standards/naming.md) has no rule for such a record, and the project gives every name rather than leaving it to the reader, so the name needs a rule before the first record is filed. The runbook draft proposes `docs/verification/aws-end-to-end-<YYYY-MM-DD>.md`.

**The standard:** no industry standard found for naming test or verification records in a repository (searched: the project's [naming standard](../standards/naming.md) and [documentation style guide](../standards/documentation.md), and a web search for naming conventions for test and verification records, which found only general records-management guidance). That guidance covers the date part: Harvard Medical School's data management guide says "Use ISO 8601-formatted dates (YYYYMMDD or YYYY-MM-DD)", because "This format makes sure all of your files stay in chronological order", and "Naming conventions should be documented so that others in your lab or department can follow this standard" ([File naming conventions](https://datamanagement.hms.harvard.edu/collect/file-naming-conventions), read 2026-12-29). The project's nearest rule is the naming standard's for dated documents: "Well-Architected review summaries `docs/reviews/well-architected-<YYYY-MM-DD>.md`; project-wide reviews of the decisions against standards `docs/reviews/project-review-<YYYY-MM-DD>.md`".

**Comparable systems:** the Kubernetes conformance program run by the CNCF keeps each product's test results in a folder of their own, by version and product, apart from its other documents: "`X.Y` refers to the kubernetes major and minor version, and `$dir` is a short subdirectory name to hold the results for your product", with "vX.Y/$dir/e2e.log: Test log output (from Sonobuoy)" ([cncf/k8s-conformance, instructions](https://github.com/cncf/k8s-conformance/blob/master/instructions.md), read 2026-12-29).

**Options:**

- **A: a folder of their own.** What gets built: a line in the naming standard's documents rule, "end-to-end verification records `docs/verification/<site>-end-to-end-<YYYY-MM-DD>.md`, in the repository whose stack they verify" (`docs/verification/aws-end-to-end-2027-01-15.md` in `russetleaf-infra`), and the runbook's proposed name confirmed. Cost: about 15 minutes, no money. Risk: low; one more folder name for readers to learn, and `docs/verification/` exists only in `russetleaf-infra` until another site's stack is verified. Work later: none beyond filing the first record under the rule. Departure: none.
- **B: beside the reviews.** What gets built: a line in the naming standard, "end-to-end verification records `docs/reviews/<site>-end-to-end-<YYYY-MM-DD>.md`", and the runbook changed to that name. Cost: about 15 minutes, no money. Risk: low but lasting; `docs/reviews/` holds the Well-Architected and project-wide reviews, which judge the design and its decisions against standards and list findings to fix, while a verification record is the dated result of one run of the stack's checks (pass or fail, stack time, cost), so a reader looking for the latest review finds run records among the reviews, and the quarterly review of that folder has to tell the two kinds apart by name. Work later: any index or tool that lists reviews by folder must filter the records out. Departure: none.

**Recommendation:** **A.** It follows the documented, dated naming the guidance quoted above asks for and the pattern of the naming standard's dated documents, and, like the conformance program, keeps run evidence in a folder of its own rather than mixed with reviews of decisions. Once approved, the rule goes into the naming standard and the decision into the decision log.

### Step 5.3: Documentation

**Do:** add the aws.russetleaf.dev architecture diagram and the latest end-to-end verification record to the hub README; update the Phase 3 design wherever the build differed from it.

**Test:** the hub README explains both sites, with links to the verification record, reports and dashboards.

### Step 5.4: Load, stress and spike tests (capacity data)

**Do:** during a demo, using the k6 Operator on EKS (the same `russetleaf-gitops/perf/` scripts as on premises), run a **load** test, a **stress / breakpoint** test (ramp until failure, and check it recovers on its own), a **spike** test (about 10× suddenly, to time HPA and Karpenter scale-up); for edge tests through CloudFront, keep them small (they count toward the Free plan's 1 million monthly requests) and apply a temporary allow rule for the test source to **both** web ACLs through OpenTofu (on the edge ACL, switch one rule to count mode for the test to stay within five rules), then remove it afterwards. Run the tests at increasing traffic levels; record how the HPA and Karpenter respond (scale-up time, nodes added), where latency or errors start to rise, the bottleneck (PHP workers, RDS Proxy connections, the top SQL statements in **Database Insights**, Valkey, CloudFront cache hit rate), and the cost per hour at each level. These numbers feed the capacity and cost plan (Phase 1 step 8.7).

**Test:** results for at least three traffic levels, the breaking point and recovery, spike scale-up times and cost per hour are recorded in `docs/performance/`, with the bottleneck identified, **cost per 1,000 visitors** calculated, and the temporary WAF rule removed.

### Step 5.5: Register EKS with the on-premises Argo CD hub

**Do:** extend `demo-up` to register the EKS cluster with the on-premises Argo CD (an Argo CD cluster secret using IAM authentication; the EKS API endpoint public but restricted to the main network's address), so the hub's ApplicationSets deploy the AWS overlays; extend `demo-down` to remove the registration first. Keep the per-cluster Argo CD path (step 1.8) as a documented fallback. See [ADR 1022](../phase-1-russetleaf-dev/adr/1022-internal-developer-platform.md).

**Test:** a demo run managed entirely from the on-premises hub: both clusters visible, the AWS overlays synced, and the registration removed cleanly by `demo-down`.

## Ongoing operations (after the build)

| Task | How often | How |
|---|---|---|
| Run a demo (or at least `demo-up` / `demo-down`) | Monthly | Catches broken versions, expired assumptions and drift before a demo does |
| Check versions before the demo | Before each demo | Review the latest version-age report and Renovate's pending updates for `envs/aws` (EKS, add-ons, AMI, RDS and ElastiCache engine versions); keep RDS's MariaDB version matched to the on-premises MariaDB |
| Keep the EKS version in standard support | Before each demo, if a new version is out | Bump the version in `envs/aws`; the stack is rebuilt each demo, so there is no in-place upgrade |
| Clean up old final snapshots | Automatic (step 1.6) | Check that only the last 3 remain |
| Check the always-on edge for drift | Weekly | Scheduled `tofu plan` for `envs/aws-edge` in `russetleaf-infra` CI |
| Check for leftovers | After each demo | Search for resources tagged `Stack=demo`; the Budget and Cost Anomaly alerts in `#rl-costs` are the backstop |
| Review aws.russetleaf.dev alert noise | After each demo | Anything that fired during the demo should have been real; tune or remove alerts that were not |
| Rotate the CloudFront-to-ALB secret header | Every few months | Change the value in `envs/aws-edge`; the next demo picks it up |
| Prowler AWS scan with the stack up | Once per demo | Trigger the `russetleaf-infra` Prowler workflow during the demo; review findings for the demo resources |
| kube-bench scan | Every demo (automatic, in `demo-up`) | Review the summary pull request and any new failures flagged in `#rl-security`; fix in OpenTofu or the node class, or add to the accepted-findings file with a reason |
| Kubescape posture scan | Once per demo | Run the Kubescape CLI against EKS during the demo; save the report in `docs/security/` |
| Review the per-demo cost report | The day after each demo (automatic) | Check the `#rl-costs` report; investigate if cost per hour is well above the ~$0.70 estimate |
| Review costs | After each demo | Cost Explorer filtered by `Site=aws`, compared with the demo hours recorded |

## Progress checklist

| Step | Tier | Est. hours | Done | Date | Actual hours | Done by | Review findings | Stack cost this session | Notes |
|---|---|---|---|---|---|---|---|---|---|
| 0.1 Account, DNS and guardrails | Core | 2–3 | ☐ | | | | | | |
| 0.2 Decisions | Core | 1–2 | ☐ | | | | | | |
| 0.3 Agent workspace and AWS access | Core | 3–5 | ☐ | | | | | | |
| 1.1 CI roles | Core | 2–3 | ☐ | | | | | | |
| 1.2 Always-on edge | Core | 7–10 | ☐ | | | | | | |
| 1.3 Network | Core | 3–5 | ☐ | | | | | | |
| 1.4 EKS cluster | Core | 10–15 | ☐ | | | | | | |
| 1.5 Karpenter infrastructure | Core | 3–5 | ☐ | | | | | | |
| 1.6 RDS for MariaDB + Valkey | Core | 6–10 | ☐ | | | | | | |
| 1.7 App resources + permissions | Core | 4–7 | ☐ | | | | | | |
| 1.8 Argo CD on EKS | Core | 2–3 | ☐ | | | | | | |
| 1.9 CI for AWS environments | Core | 2–4 | ☐ | | | | | | |
| 2.1 AWS root app | Core | 2–3 | ☐ | | | | | | |
| 2.2 Load Balancer Controller, ExternalDNS, storage | Core | 3–5 | ☐ | | | | | | |
| 2.3 Karpenter NodePools | Core | 3–6 | ☐ | | | | | | |
| 2.4 Shared platform overlays | Core | 4–8 | ☐ | | | | | | |
| 2.5 kube-bench + Kubescape scan | Extended | 2–3 | ☐ | | | | | | |
| 3.1 WordPress AWS overlay | Core | 5–9 | ☐ | | | | | | |
| 3.2 Seed + snapshot cycle | Core | 3–5 | ☐ | | | | | | |
| 4.1 Security review | Extended | 5–7 | ☐ | | | | | | |
| 4.2 Cost review | Extended | 2–3 | ☐ | | | | | | |
| 4.3 Istio ambient experiment (optional) | Advanced | 3–5 | ☐ | | | | | | |
| 4.4 Tetragon enforcement (optional) | Advanced | 3–5 | ☐ | | | | | | |
| 5.1 Demo workflows | Core | 6–10 | ☐ | | | | | | |
| 5.1b Rollback drill on EKS | Extended | 2–4 | ☐ | | | | | | |
| 5.1c Forensic hold + forensics drill on EKS | Extended | 3–5 | ☐ | | | | | | |
| 5.2 Rehearsal + end-to-end verification | Core | 3–5 | ☐ | | | | | | |
| 5.3 Documentation | Core | 2–3 | ☐ | | | | | | |
| 5.4 Load, stress and spike tests | Advanced | 6–9 | ☐ | | | | | | |
| 5.5 Register EKS with the Argo CD hub | Advanced | 4–6 | ☐ | | | | | | |

## Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-29 | **EKS Pod Identity for every component that calls AWS** ([step 0.2 spec](../specs/phase-3/0.2-decisions.md#decisions), decision 2: **A**): one IAM role per service account, trusted by `pods.eks.amazonaws.com` with `aws:SourceOrgId` against the confused deputy, through the Pod Identity agent add-on (step 1.4); the VPC CNI's `aws-node` gets its own Pod Identity role, so the node role no longer carries the CNI's permissions; IRSA, with the cluster's IAM OIDC provider, only for a component whose AWS SDK does not support Pod Identity, each such exception recorded here. The seed Job reads russetleaf-onprem's buckets through bucket policies naming its role, with no role chaining. | The operator's answer. AWS's EKS Best Practices Guide: "Unless you have specific usecases for IRSA, we recommend you use EKS Pod Identities when using EKS", and recommends moving `aws-node` off the node role, which otherwise lets "**all** pods running on a node" use the CNI's permissions. Pod Identity works for isolated pods, which get no credentials from the instance metadata service, and its roles' trust does not name a per-cluster OIDC provider, so it does not change with each `demo-up`. |
| 2026-12-29 | **A managed node group, Karpenter and Cilium in chaining mode on EKS, as planned** ([step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#decisions), decision 1: **B**); EKS Auto Mode with the VPC CNI's network policies (option A) is not used. [ADR 3003](adr/3003-cilium-chaining-on-eks.md) stands: its revisit trigger "AWS adds DNS-based policies to the VPC CNI" was met only for nodes launched by EKS Auto Mode, which cannot run Cilium, and the decision is kept; the ADR's 2026-12-29 Update records the revisit and its outcome. | The operator's answer. NIST SP 800-190 §4.4.2 asks for app-aware filtering and detection of traffic flows, which Cilium's layer-7 rules and Hubble give with the same policies and alerts as on premises; Auto Mode's policies have DNS-based rules but no flow visibility and no HTTP rules, and its nodes allow no SSH or SSM access, which step 5.1c's whole-node memory capture needs. |
| 2026-12-29 | **Bottlerocket for the EKS nodes, confirmed by a spike** ([step 0.2 spec](../specs/phase-3/0.2-decisions.md#decisions), decision 5: **B**): both node pools (the managed node group `rl-use1-sys` and Karpenter's general pool) run Bottlerocket EKS AMIs, pinned by version, with the [ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md) kubelet settings in Bottlerocket's TOML settings. A spike of about 2–3 hours is the first task of step 1.4: a Bottlerocket node, Falco's modern eBPF driver, kube-bench's EKS profile and Cilium in chaining mode, against the pass criteria in the [step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#tasks). If the spike fails, option A (Amazon Linux 2023) applies, with the result recorded here. Step 1.4's estimate rises from 8–12 to 10–15 hours for the spike (the Core tier to ~76–126, the phase to ~106–173, and the [roadmap](roadmap.md)'s M1 latest date by one day). Step 5.1c's AVML capture goes through Session Manager to Bottlerocket's control container and then its admin container. | The operator's answer. NIST SP 800-190 §4.5.1: "Whenever possible, organizations should use these minimalistic OSs to reduce their attack surfaces and mitigate the typical risks and hardening activities associated with general-purpose OSs." AWS: "Bottlerocket includes only the essential software to run containers" and "Bottlerocket is also supported by Karpenter"; it matches the on-premises choice of Talos. Falco's support for Bottlerocket is not documented, so the spike tests whether it is possible here before the node pools are written. |
| 2026-12-29 | **Pending the operator: how far the ExternalDNS role's write access reaches** (step 1.7, decision 3 of the [step 1.7 spec](../specs/phase-3/1.7-app-resources-and-permissions.md#decisions)): limited with `route53:ChangeResourceRecordSetsNormalizedRecordNames` to `origin.aws.russetleaf.dev` and `a-origin.aws.russetleaf.dev` (option A, recommended), or the whole `aws.russetleaf.dev` zone (option B). Not yet decided. | Raised by the review of `russetleaf-gitops` pull request #61 (step 2.2): ExternalDNS's `--domain-filter` is then the only limit keeping it off the apex record and the zone's other records. |
| 2026-12-29 | **Phase 2 first, then Phase 3** ([step 0.1 spec](../specs/phase-3/0.1-long-lead-items-and-guardrails.md#decisions), decision 6: **A**), and so decision 1: **B, by decision 6 A**: Phase 3 starts after the whole of Phase 1, and after Phase 2, on Tue, Mar 30, 2027, the first working day after Phase 2's M5 target (Mon, Mar 29, 2027). The [roadmap](roadmap.md) is re-dated (M1 target Sun, Apr 11; M3, Phase 3 complete, Fri, Apr 16, 2027) and its lead-time forecasts with it; the dates stay provisional until decision 5 (the performance factor), and decisions 2 to 5 stay pending. This replaces the plan's "starts after Phase 1's Core tier" and "independent of Phase 2"; the Phase 2 roadmap's decision 1 is answered A with it. | The operator's answer. The agents' rules and workspace are first built in Phase 2 ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md): "Phase 2 (first used here)") and Phase 3's step 0.3 builds on Phase 2 step 1.1b, and the seeded posts show Phase 2's summaries, so running Phase 2 first avoids building the agent workspace twice; a start after the whole of Phase 1 means every Phase 1 step this plan reuses exists when it is needed, and no Phase 1 milestone moves. |
| 2026-12-29 | **The phase's [roadmap](roadmap.md) is written, with three milestones** (M1 the Core tier, ending with steps 3.1, 5.1 and 5.2; M2 the Extended tier; M3 the Advanced tier), and the lead times moved into it from this plan (an agent's choice, open to the operator's change). Its dates are pending: the start ([step 0.1 spec](../specs/phase-3/0.1-long-lead-items-and-guardrails.md#decisions), decision 1), the early start of step 0.1 (decision 2) and the performance factor of 1.0 that sets every date (decision 5) are the operator's. | The plan's **Recommended order** names the first milestone and the order of the tiers. |
| 2026-12-29 | **The Phase 1 steps outside its Core tier that this plan uses are listed** in [their own section](#phase-1-steps-this-plan-uses) (6.2, 7.1–7.6, 7.8, 7.13, 7.14, 8.7, 8.8). | The prerequisites table named only Phase 1 Core steps and called the platform services "stage 4", while steps 1.4, 2.4, 2.5 and later name Phase 1 steps in milestones M6 and M7. |
| 2026-12-29 | Step 4.2's cost report (`tools/demo_cost_report.py` in `russetleaf-infra`) takes a demo's hours from the EKS cluster-hour usage type (`AmazonEKS-Hours:perCluster`) on resources tagged `Stack=demo`, and reports a demo once, after two whole days without cluster hours; its draft workflow `demo-cost-report` is skipped until the Actions variable `DEMO_COST_REPORT_ENABLED` is `true`, set once step 4.2 adds the role and the webhook. The agent's choice. | The hours come from the bill itself, so the workflows keep no record; yesterday's Cost Explorer figures can still be estimated or missing, so one day without hours does not prove a demo has ended (review of `russetleaf-infra` pull request 113). The usage type's name is checked against the first demo's bill. |
| 2026-12-29 | `demo-up` records the demo's start as the VPC tag `DemoStartedAt`, ISO 8601 in UTC, which `tools/demo_stack.py age` reads for the hourly safety net. The agent's choice. | The plan names only "a tag on the VPC"; tag keys are PascalCase in the [naming standard](../standards/naming.md). |
| 2026-12-29 | `demo-down`'s final check (`tools/demo_stack.py leftovers`) does not count RDS snapshots or KMS keys in `PendingDeletion`, and waits 2 minutes, then asks again up to twice, 2 minutes apart, while anything is listed. The agent's choice. | The final snapshot is kept for the next demo's restore and the EKS Secrets key is scheduled for deletion, as steps 1.2, 1.4 and 1.6 plan; the Tagging API goes on listing a deleted resource, such as a terminated instance, for a while (review of `russetleaf-infra` pull request 113). |
| 2026-12-29 | `demo-down` must resume at `tofu destroy` when re-run after a partial teardown: the logical dump is skipped, with a warning, when the RDS instance no longer exists, and each step before `tofu destroy` passes when its work is already done. The agent's choice, a requirement on step 5.1's build. | `envs/aws` is destroyed only by the demo workflows (step 1.9), so the stuck-teardown runbook re-runs `demo-down`, whose dump would otherwise fail once the database is gone (review of `russetleaf-infra` pull request 113). |
| 2026-12-29 | **Pending the operator:** the name of step 5.2's verification records (proposed `docs/verification/aws-end-to-end-<YYYY-MM-DD>.md` in `russetleaf-infra`); the brief is [Decision 1 of 1](#decision-1-of-1-the-name-of-the-verification-records) in step 5.2. | A new kind of name in a public repository, which the naming standard does not cover. |
