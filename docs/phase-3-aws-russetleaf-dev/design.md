# Phase 3 design: aws.russetleaf.dev on EKS

**Phase 3** builds **aws.russetleaf.dev**: the same WordPress site on the full AWS production design (EKS with Karpenter, RDS for MariaDB behind RDS Proxy with IAM authentication, ElastiCache, CloudFront, ALB and AWS WAF), brought up only for demos, with an always-on CloudFront edge that shows an offline page the rest of the time. It is optional, and it **starts after the whole of Phase 1 and after Phase 2** (the operator's decision, the [plan's decision log](plan.md#decision-log), 2026-12-29). It does not run Phase 2's pipeline: aws.russetleaf.dev runs WordPress only. Posts seeded from russetleaf.dev keep the AI summaries Phase 2 generated there, but aws.russetleaf.dev generates none of its own, and the WordPress image's summary-queue plugin does nothing when no queue is configured.

- **Build plan:** [`plan.md`](plan.md)
- **Decisions:** this phase's ADRs, in the `adr/` folder and listed in the [overview's index](../overview.md#architecture-decision-records)
- **Builds on:** [Phase 1 design](../phase-1-russetleaf-dev/design.md), and Phase 2's agent workspace ([Phase 2 step 1.1b](../phase-2-ai-mlops/plan.md#step-11b-agent-workspace-and-guardrails)), on which this phase's agents' workspace (step 0.3) builds; how the two sites compare is in the [overview](../overview.md#the-two-sites)

## Architecture

Diagrams follow the [C4 model](https://c4model.com/): system context, then containers.

### System context

```mermaid
flowchart LR
  visitor(["Visitor"])
  admin(["Admin"])
  op(["Operator"])
  site["aws.russetleaf.dev<br/>WordPress on EKS, demos only"]
  dev["russetleaf.dev<br/>(Phase 1): Argo CD hub,<br/>CI runners, backups to seed from"]
  aws["AWS<br/>russetleaf-aws account and<br/>the Organization's security accounts"]
  gh["GitHub<br/>repos, Actions, GHCR"]
  slack["Slack"]
  visitor -->|HTTPS| site
  admin -->|"ALB OIDC + Google"| site
  op -->|"demo-up / demo-down"| gh
  gh -->|"workflows on on-premises runners"| aws
  dev -->|"Argo CD (hub), seed data"| site
  site --> aws
  site -->|alerts| slack
```

### Containers

```mermaid
flowchart TB
  subgraph edge["Always on: envs/aws-edge (~$1/month)"]
    r53["Route 53"] --> cf["CloudFront + AWS WAF<br/>(flat-rate Free plan)"]
    cf -->|"/wp-content/uploads/*"| media[("S3 media bucket")]
    cf -->|"origin unreachable: 503"| offline[("S3 offline page<br/>points to russetleaf.dev")]
  end
  subgraph demo["Demo stack only: envs/aws (VPC across three AZs)"]
    alb["ALB + AWS WAF<br/>(only CloudFront traffic)"] --> wp["WordPress pods on EKS<br/>(Karpenter nodes across AZs,<br/>Argo Rollouts canaries)"]
    wp --> proxy["RDS Proxy (IAM auth)"] --> rds[("RDS for MariaDB<br/>Multi-AZ")]
    wp --> cache[("ElastiCache Valkey")]
  end
  cf -->|"default: origin.aws.russetleaf.dev"| alb
  rds -.->|"final snapshot on demo-down"| snap[("Snapshot")]
```

## Production design on AWS

### High availability

- **RDS for MariaDB** with **Multi-AZ** turned on. (Aurora does not offer MariaDB; if the site outgrew RDS, Aurora MySQL would be the next step, at the cost of switching engines.) **RDS Proxy** in front of it keeps failovers to seconds.
- At least **2–3 WordPress replicas** spread across availability zones, plus a **HorizontalPodAutoscaler** and **PodDisruptionBudgets**.
- EKS worker nodes in **multiple AZs**, provisioned by **Karpenter** (see Delivery and operations).
- **NAT gateways:** one zonal **NAT gateway in each AZ**, each private subnet routing to its own zone's gateway, so an AZ outage does not cut the other zones' internet egress (the [plan's decision log](plan.md#decision-log), 2026-12-29).
- **What this project actually runs:** this design is highly available within one region **while the demo runs**, with no demo cut to high availability (the single NAT Gateway once planned was removed on 2026-12-29). The on-premises environment, with three control-plane nodes, replicated MariaDB and spread workloads, **survives any single node failure**, but its site power supply and internet connection remain single points of failure ([ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md)). Both are explained, with recovery targets and the changes (and costs) that would add HA, in [ADR 1014](../phase-1-russetleaf-dev/adr/1014-availability-levels.md).

### Traffic and edge

- **Application Load Balancer** through the AWS Load Balancer Controller, with **TLS certificates from ACM**. Its DNS name (`origin.aws.russetleaf.dev`) is managed by **ExternalDNS**.
- **CloudFront** in front of both the site and the S3 media. In this project CloudFront is **always on** (it costs almost nothing idle), so it can show an offline page when the demo stack is down; see [aws.russetleaf.dev between demos](#awsrussetleafdev-between-demos).
- **The ALB accepts only CloudFront traffic:** its security group allows only AWS's CloudFront origin-facing IP list, and a listener rule requires a secret header that CloudFront adds to every request.
- **DNS and DNSSEC:** the site is a subdomain, `aws.russetleaf.dev`, whose Route 53 hosted zone is **delegated** from the russetleaf.dev zone at Cloudflare (NS records for `aws`); Route 53 DNSSEC signing (with a KMS key, about $1/month) signs the subdomain, and its DS record sits in the russetleaf.dev zone, which Cloudflare already signs ([ADR 3010](adr/3010-aws-site-on-a-subdomain.md)).
- **AWS WAF in two places** ([ADR 3009](adr/3009-edge-waf-on-cloudfront-free-plan.md)): on **CloudFront**, through its flat-rate **Free plan** ($0), a web ACL with five rules (core rule set, known bad inputs, IP reputation, a `/wp-login.php` rate limit, `/xmlrpc.php` blocked) protects the edge around the clock; on the **ALB**, during demos only, the full web ACL adds the WordPress, PHP and SQL database rule groups, which the Free plan does not include. In the edge web ACL, the core rule set's `SizeRestrictions_BODY` rule counts instead of blocking, so WordPress's admin can send request bodies over 8 KB through the edge (Phase 3 [step 1.2](../specs/phase-3/1.2-always-on-edge.md#decisions)'s decision 3, the [plan's decision log](plan.md#decision-log), 2026-12-29).

## Database access on AWS

### aws.russetleaf.dev: IAM authentication through RDS Proxy

```mermaid
flowchart LR
  wp["WordPress pods"] -->|"IAM auth token over TLS"| proxy["RDS Proxy"] -->|"pooled connections, IAM<br/>(if the step 1.6 spike's test of the proxy's<br/>own IAM login to the database passes;<br/>else a password from Secrets Manager)"| rds[("RDS for MariaDB")]
```

- **WordPress has no database password.** On each new connection, a small **`db.php` drop-in** in the WordPress image creates a short-lived **IAM auth token** (valid 15 minutes) with the AWS SDK for PHP, using WordPress's **Pod Identity** role, and sends it in place of a password over **TLS**. Creating the token is a local signing step, not an AWS API call, and the drop-in reuses a token for several minutes.
- **The IAM check happens at RDS Proxy.** The proxy is set to `iam_auth = REQUIRED` and `require_tls = true`. WordPress's role is allowed `rds-db:connect` on the proxy's `wordpress` user only.
- **Behind the proxy, end-to-end IAM if step 1.6's spike passes** (Phase 3 [step 1.6](../specs/phase-3/1.6-database-and-cache.md#decisions)'s decision 2: A, the [plan's decision log](plan.md#decision-log), 2026-12-29). The spike sets the proxy's default authentication scheme to IAM (`default_auth_scheme = "IAM_AUTH"`) and turns on IAM database authentication on the instance. If the proxy's own IAM login to the database works, the proxy logs in to RDS as `wordpress` with IAM, its role gets `rds-db:connect` on the instance's `wordpress` user instead of reading a secret, and there is no `wordpress` secret and no rotation; [ADR 3007](adr/3007-rds-mariadb-with-rds-proxy.md) gets an Update note once the test has passed.
- **If that test fails, an ordinary database user behind the proxy.** The proxy logs in to RDS as `wordpress` with a password stored in **Secrets Manager**. OpenTofu sets it with an ephemeral random value through a write-only argument, so it never appears in OpenTofu state. Only the proxy's own IAM role (and the `db-setup` Job) can read it; no WordPress pod, person or Git repo ever holds it. It is **rotated automatically** by Secrets Manager's rotation for MariaDB (the proxy picks up the new value), through the rotation function that [improvement I1-176](../phase-1-russetleaf-dev/improvements.md) builds only in this case. See [ADR 3007](adr/3007-rds-mariadb-with-rds-proxy.md).
- **Why a proxy, not IAM straight to RDS:** WordPress opens a new database connection on almost every page request. AWS recommends direct IAM database authentication only for apps making fewer than about 200 new connections per second, and each IAM-checked connection costs a little extra time. RDS Proxy keeps a pool of connections open to the database, so WordPress's connection churn hits the proxy, not the database. It also hides Multi-AZ failovers from WordPress: a failover takes seconds instead of waiting for DNS to change.
- **The master (admin) user:** `manage_master_user_password = true`, so **RDS generates the master password, stores it in Secrets Manager and rotates it**. Nobody chooses or sees it. It is used only by the one-off database setup Job (below) and for break-glass admin work.
- **Creating the `wordpress` user:** the RDS instance is in private subnets, so OpenTofu (running in GitHub Actions) cannot reach it. A small, idempotent **`db-setup` Job** in `overlays/aws` (an Argo CD PreSync hook) reads the master secret (and the `wordpress` secret, if the step 1.6 spike's test of the proxy's own IAM login to the database fails), connects **straight to the RDS instance over TLS, not through RDS Proxy**, so the master credential never sits on the proxy that every WordPress request passes (Phase 3 [step 1.6](../specs/phase-3/1.6-database-and-cache.md#decisions)'s decision 8: B, the [plan's decision log](plan.md#decision-log), 2026-12-29), then runs `CREATE USER IF NOT EXISTS` (with the AWS authentication plugin if that test passes) and `GRANT ... ON wordpress.*`. Its own Pod Identity role (`rl-aws-db-setup-secrets`) reads only those secrets; one security group rule admits the cluster's pods to the instance on TCP 3306 (boundary B16 in the [threat model](../security/threat-model.md)), a network policy limits the Job to the RDS endpoint, and Argo CD deletes it once it succeeds. Because the user lives in the database, it survives demo teardowns in the final snapshot; the Job only does real work on the very first demo.
- **The seed Job** (seeding aws.russetleaf.dev from russetleaf.dev) connects the same way as WordPress: IAM token through the proxy, with `rds-db:connect` on its own Pod Identity role.

### Risk: confirm IAM tokens work from PHP first (with a fallback)

The one uncertain part of this design is whether **PHP's MariaDB client (mysqlnd)** can send an IAM auth token to RDS Proxy. The token is sent as a clear-text password over TLS, which some clients only allow with extra settings. This is checked by a **short, early test** (Phase 3 step 1.6) before any IAM-specific code is relied on: a small test pod with the WordPress image logs in to the proxy with a token. Until that test passes, the on-premises environment builds only the `password` mode of the `db.php` drop-in.

**If the test fails, the fallback is password login to RDS Proxy with an automatically rotated secret.** It keeps almost every benefit:

| | IAM tokens (preferred) | Fallback: rotated password to the proxy |
|---|---|---|
| App credential | None; a 15-minute token signed by the Pod Identity role | A password, **generated by Secrets Manager**, never seen by a person |
| Proxy auth setting | `iam_auth = REQUIRED` | `iam_auth = DISABLED` (password checked by the proxy) |
| How WordPress gets it | Signs a token itself | **External Secrets** syncs the secret into a Kubernetes Secret |
| Rotation | Not needed (tokens expire) | **Secrets Manager automatic rotation** (for example, every 30 days), using the **alternating-users** strategy: two database users (`wordpress_a`, `wordpress_b`), so the previous credentials keep working until the next rotation and nothing breaks mid-rotation |
| Picking up a new password | n/a | External Secrets refreshes the Secret; **Reloader** (or an Argo Rollouts restart) restarts WordPress so new pods use it |
| Connection pooling, fast failover, TLS | Yes | Yes (still through RDS Proxy) |
| Chart setting | `database.auth: iam` | `database.auth: password` (the same mode the on-premises environment uses) |

Switching between the two is an **overlay change** in `russetleaf-gitops` (`database.auth` and the credential source) plus the proxy's auth setting in `russetleaf-infra`; the WordPress image supports both.

- **Cost:** RDS Proxy is billed per vCPU of the database instance, about $0.015 per vCPU-hour: roughly **$0.03/hour** for a db.t4g.medium (pennies per demo; about $22/month if it ran 24/7).

### How it fits the repos

| Repo | What changes |
|---|---|
| `russetleaf-wordpress` | The `db.php` drop-in (IAM token mode) and a chart setting **`database.auth`**, `password` (the default) or `iam`, plus the RDS CA certificate bundle for TLS |
| `russetleaf-infra` | aws.russetleaf.dev: RDS Proxy (IAM required, TLS required) and its login to the database (IAM, with `rds-db:connect` for the proxy's role, if the step 1.6 spike's test of the proxy's own IAM login to the database passes; otherwise the `wordpress` secret and the proxy's role to read it), `manage_master_user_password`, `rds-db:connect` on the WordPress and seed-Job roles, the `db-setup` Job's role and its security group rule to the instance |
| `russetleaf-gitops` `overlays/aws` | `database.auth: iam`, the proxy endpoint, the `db-setup` PreSync Job, CiliumNetworkPolicy allowing WordPress → the proxy endpoint (by DNS name) |
| `russetleaf-gitops` `overlays/onprem`, `overlays/onprem-staging` | `database.auth: password`, pointing at the MariaDB Operator-generated Secret |
| `russetleaf-gitops` `base/` | Unchanged, except that **no database credential source lives in the base**: each overlay supplies its own |

The WordPress Rollout, Service, HPA and the rest of the base are the same for both sites; only where the credential comes from differs, which is exactly what overlays are for. A `russetleaf-wordpress` release adding the drop-in goes through ci → staging → prod like any other.

**In short:** in the cloud, the database trusts **IAM identities**, so the application has no secret at all; self-hosted, not every secret can be removed, so the design **minimizes, generates, isolates and rotates** them.

## Demo operations

### Demo noise control (aws.russetleaf.dev)

- `demo-down` creates an Alertmanager **silence** for aws.russetleaf.dev before tearing anything down, then posts "aws.russetleaf.dev demo stopped" to `#rl-aws-alerts`.
- `demo-up` posts "aws.russetleaf.dev demo started" once the site returns 200. CloudWatch alarms are created with the demo stack and deleted with it.

## Example Helm values (outline)

These are illustrative aws.russetleaf.dev (AWS overlay) values for the project's own WordPress chart; the exact keys are defined when the chart is written. The russetleaf.dev overlay differs only in the site-specific settings: its domain, the in-cluster MariaDB and Valkey hosts, an HTTPRoute on the Cilium Gateway instead of the ALB Ingress, its own bucket and email settings, scoped keys instead of Pod Identity, and the Prometheus-based canary analysis.

```yaml
image:
  repository: ghcr.io/russetleaf/russetleaf-wordpress
  tag: "1.0.0"                     # bumped by the russetleaf-wordpress release bot

site:
  url: https://aws.russetleaf.dev      # sets WP_HOME and WP_SITEURL

replicas: 3
autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 10
podDisruptionBudget:
  minAvailable: 2
topologySpread: zone               # spread pods across availability zones

database:
  auth: iam                        # on-premises overlays: password (Secret generated by MariaDB Operator)
  host: <proxy-name>.proxy-<id>.us-east-1.rds.amazonaws.com   # RDS Proxy endpoint
  port: 3306
  name: wordpress
  user: wordpress
  region: us-east-1                # for signing the IAM auth token
  tls: true
  caBundle: /etc/ssl/rds/global-bundle.pem   # RDS CA certificates, built into the image

cache:
  host: <valkey-endpoint>
  tls: true
  existingSecret: valkey-auth

media:
  bucket: russetleaf-aws-media
  cdnDomain: aws.russetleaf.dev        # media served through CloudFront

email:
  smtpSecret: ses-smtp             # decision pending (Phase 3 step 1.7): SES API through Pod Identity recommended, no SMTP secret

serviceAccount:
  create: true                     # AWS access (S3, SES) via EKS Pod Identity; no annotation needed

resources:                         # requests + memory limit required by Kyverno (no CPU limit, by design)
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    memory: 512Mi

wpCron:
  enabled: true                    # WP-Cron as a Kubernetes CronJob
  schedule: "*/5 * * * *"

ingress:
  className: alb
  host: origin.aws.russetleaf.dev      # CloudFront's origin; visitors use aws.russetleaf.dev
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
    alb.ingress.kubernetes.io/wafv2-acl-arn: <waf-web-acl-arn>
    external-dns.alpha.kubernetes.io/hostname: origin.aws.russetleaf.dev

rollout:
  canarySteps: [20, 50, 100]
  analysisTemplate: cloudwatch-alb # on-premises overlay: prometheus-cilium-gateway

extraConfig: |
  define('DISALLOW_FILE_MODS', true);
  define('DISABLE_WP_CRON', true);
```

## Estimated monthly AWS costs

These are approximate prices for **`us-east-1`**, on demand unless noted, for a small-to-medium production site (roughly 1 TB/month of CDN traffic). Prices change over time, so confirm with the [AWS Pricing Calculator](https://calculator.aws/) before budgeting.

| Item | Assumed sizing | Est. monthly cost (USD) |
|---|---|---|
| EKS control plane | 1 cluster ($0.10/hr) | ~$73 |
| EKS worker nodes (EC2) | Karpenter general pool, ~3 × t3.medium equivalent across AZs (spot can lower this), plus a small managed node group for Karpenter; and WordPress's dedicated pool `web` (Phase 3 step 1.4 decision 2: C), ~3 × `large` nodes, one per AZ, about $0.031 (spot) to $0.077 (on demand) an hour each for a `c6a.large` | ~$160–$290 |
| EBS for worker nodes | 3 × 20 GB gp3 | ~$5 |
| RDS for MariaDB | db.t4g.medium, Multi-AZ (same price as RDS for MySQL); GuardDuty RDS Protection's login monitoring on it, about $1 per vCPU a month (~$2, Phase 3 step 1.6 decision 3) | ~$95–$97 |
| RDS storage | 50 GB gp3, Multi-AZ | ~$12 |
| RDS Proxy | 2 vCPUs (db.t4g.medium) × ~$0.015/vCPU-hour | ~$22 |
| ElastiCache Valkey | 2 × cache.t4g.small (primary + replica) | ~$37 |
| Application Load Balancer | 1 ALB + light LCU usage | ~$22 |
| NAT Gateways | 3 (one per AZ, demos included) + light data processing | ~$100 |
| Public IPv4 addresses | ~6 (ALB + NAT), $0.005/hr each | ~$22 |
| CloudFront | ~1 TB out / 10M requests (on-demand pricing, or a flat-rate plan; the project uses the Free plan, [ADR 3009](adr/3009-edge-waf-on-cloudfront-free-plan.md)) | $0–$15 |
| AWS WAF | The ALB's web ACL (if left running): through January 2027, 1 web ACL, 7 managed rule groups and 2 custom rules plus requests; from February 2027, AWS WAF's new pricing, $0.01 an hour for the ALB as a protected resource (~$7.30) plus $0.60 per million requests, with no rule charge, since none of its rule groups is premium. The edge's always-on web ACL stays in the CloudFront Free plan at $0 (the always-on cost below) | ~$15; ~$8 from February 2027 |
| S3 (media) | ~50 GB + requests, versioning on | ~$2 |
| Secrets Manager | ~5 secrets | ~$2 |
| KMS key for the demo stack's secrets | `alias/rl-aws-secrets` in `envs/aws-edge`, always on: $1 a month, then $2 and $3 after its first and second yearly rotations (Phase 3 step 1.6 decision 7) | ~$1–$3 |
| Container images | GHCR (free for public images); optional ECR pull-through cache | $0–$1 |
| CloudWatch (EKS audit logs with short retention, metrics read by alarms and Grafana; no Container Insights) | moderate log volume | ~$10 |
| Route 53 | 1 hosted zone + queries | ~$1 |
| ACM certificates | public certificates | $0 |
| SES | low email volume ($0.10 per 1,000) | <$1 |
| Amazon SQS + EventBridge | Karpenter's interruption queue (within free tiers) | <$1 |
| Route 53 Resolver DNS Firewall | One rule group on the VPC: rules for AWS's managed malware and botnet domain lists in front of the named allow-list (Phase 3 [step 1.3](../specs/phase-3/1.3-network.md#decisions)'s decision 5: C; whether they block or only alert in the first demo is pending the operator), $0.60 per million inspected queries at demo volume | <$1 |
| Argo Rollouts, Kyverno, Falco, Trivy Operator, OpenCost, Karpenter, Prometheus/Grafana | run on the existing worker nodes | $0 |
| kube-bench | One Job per node pool, every demo (in `demo-up`) | $0 |
| Loki log storage (S3) | 14-day retention, demo-hours volume | <$1 |
| Tempo trace storage (S3) | 7-day retention, demo-hours volume | <$1 |
| CloudTrail + GuardDuty | Organization trail (management events); GuardDuty, with EKS audit-log monitoring (EKS Protection, a few cents a month, Phase 3 step 1.4 decision 3) | ~$1–5 |
| Security Hub + Config + KMS | Organization-wide standards; focused Config recording; KMS keys for logs and backups | ~$5–15 |
| Alerting (SNS, Amazon Q Developer in chat applications, Slack free plan) | CloudWatch alarms and budget alerts to Slack | $0 |
| **Total** | | **~$586–$748 / month; ~$579–$741 from February 2027** |

The last two rows (CloudTrail and GuardDuty; Security Hub, Config and KMS) are organization-wide services, already counted in the on-premises environment's always-on cost; without them, the demo stack alone is about **$580–$725 / month** if left running, and about **$573–$718** from February 2027, when AWS WAF's pricing changes ([AWS WAF pricing](https://aws.amazon.com/waf/pricing/): "Web ACL, rule, rule group, capacity, body inspection, CAPTCHA, and Challenge charges are removed."). GuardDuty RDS Protection's ~$2 a month in the RDS row is billed only while the instance exists, so it counts toward the demo stack, not the organization-wide rows, and falls within the totals' rounding. GuardDuty EKS Protection (decided on 2026-12-29) is billed per million EKS audit-log events analyzed ($1.60 a million for the first 100 million in `us-east-1`), and only the demo cluster produces them, so it adds a few cents a month at 20 demo hours, after a 30-day free trial in each Region; it stays in the CloudTrail and GuardDuty row's range, leaves the totals unchanged, and is checked on the first bill.

GuardDuty EKS Runtime Monitoring stays off (Phase 3 step 1.4's decision 4, 2026-12-29), since Falco is the runtime detection control; it is billed per vCPU monitored and would have added roughly $10–$20/month at this size, so it adds nothing to the totals.

## aws.russetleaf.dev between demos

### Requirement

When the EKS demo stack is not running, **aws.russetleaf.dev must still answer** with a simple static page, served by CloudFront, that says the AWS demo is offline and links visitors to **russetleaf.dev**. It must switch to the offline page **automatically** when the stack is destroyed, and back to the live site automatically when the stack comes up, with no manual DNS changes.

### Mechanism: an always-on CloudFront edge with error fallback (recommended)

Split the AWS OpenTofu into two root modules in `russetleaf-infra`:

- **`envs/aws-edge` (always on, ~$1/month, plus $1–$3 a month for the secrets key):** the Route 53 hosted zone for aws.russetleaf.dev, ACM certificates, the CloudFront distribution, the S3 bucket holding the offline page, the aws.russetleaf.dev **media bucket**, the secret header value CloudFront sends to the ALB, and the KMS key `alias/rl-aws-secrets` that encrypts the demo stack's secrets (Phase 3 step 1.6 decision 7), kept between demos like the RDS key.
- **`envs/aws` (demo stack):** everything else (VPC, EKS, Karpenter, RDS, ElastiCache, WAF, SQS and the rest). The ALB itself is created by the AWS Load Balancer Controller from the WordPress Ingress, and **ExternalDNS** creates the `origin.aws.russetleaf.dev` record pointing at it.

The CloudFront distribution is set up like this:

| Setting | Value |
|---|---|
| Pricing plan | **Flat-rate Free plan** ($0): CloudFront, the edge web ACL (five rules) and the Route 53 hosted zone ([ADR 3009](adr/3009-edge-waf-on-cloudfront-free-plan.md)) |
| Default behavior (`*`) | Origin `origin.aws.russetleaf.dev` (the ALB), HTTPS only, all HTTP methods; **uncached** (managed `CachingDisabled` policy) with the managed **`AllViewerExceptHostHeader`** origin-request policy, so cookies and query strings reach WordPress on every path, including the admin and sign-in paths |
| Response headers | AWS's managed **`SecurityHeadersPolicy`** (HSTS and the other security headers) |
| `/wp-content/uploads/*` | Origin: the aws.russetleaf.dev media bucket (Origin Access Control) |
| `/offline/*` | Origin: the offline-page bucket (Origin Access Control) |
| Custom error responses | **502, 503, 504 → `/offline/index.html`**, returned with status **503** |
| Error caching (minimum TTL) | **10 seconds**, so the live site returns quickly once the demo is up |
| Origin connection timeout / attempts | **2 seconds / 1 attempt**, so the offline page appears in a few seconds instead of ~30 |
| Origin custom header | `X-Origin-Verify: <secret>` (checked by the ALB listener rule) |

How the switch works:

1. **Demo stack down:** `origin.aws.russetleaf.dev` does not exist, so CloudFront cannot reach the origin and gets a 502. The custom error response serves the offline page instead. Visitors see "The AWS demo of this site is offline. Visit russetleaf.dev to see the live site."
2. **Demo stack up:** Argo CD deploys WordPress, the Load Balancer Controller creates the ALB, and ExternalDNS creates `origin.aws.russetleaf.dev`. Within a minute or so (the DNS record's TTL plus the 10-second error cache), CloudFront reaches the origin and serves the live site.
3. **Demo stack torn down:** removing the Argo CD Applications deletes the Ingress, so the ALB is removed and ExternalDNS deletes the DNS record (run ExternalDNS with `--policy=sync` so it removes records it created). CloudFront falls back to the offline page again.

Returning **503** (rather than 200) tells search engines the site is temporarily unavailable, so they do not index the offline page as the site's content. If the live site is ever broken during a demo (the ALB returns 5xx), visitors see the same offline page rather than an error.

This also works for any HTTP method (logins and form posts get the offline page too), and needs no health checks or DNS changes outside Kubernetes.

**Alternative: Route 53 failover routing.** A primary record pointing at the demo stack with a Route 53 health check, and a secondary record pointing at the offline page. It works, but it is a worse fit here: the primary record would point at resources that are deleted after every demo, health checks add cost (about $0.50–$2/month each), and DNS caching slows the switch. The CloudFront approach needs neither.

### Keeping aws.russetleaf.dev content between demos

Each demo creates a new RDS instance, so content needs a plan:

- **Final snapshot on destroy:** the RDS instance has `skip_final_snapshot = false` with a timestamped final snapshot name, `<instance>-final-<yyyymmddthhmmssz>` in lower case (`rl-aws-wordpress-final-20261227t150000z`), the time being the instance's creation, the demo's start; the next `tofu apply` restores from the most recent snapshot by name (Phase 3 [step 1.6](../specs/phase-3/1.6-database-and-cache.md#decisions)'s decision 1: A, the [plan's decision log](plan.md#decision-log), 2026-12-29). Posts, summaries and settings carry over.
- **The newest 3 final snapshots are kept:** a last step of `demo-down` (step 5.1), run with the demo apply role, keeps the newest 3 final snapshots matching `rl-aws-wordpress-final-*` and deletes the rest; no Lambda function, schedule or new role (Phase 3 [step 1.6](../specs/phase-3/1.6-database-and-cache.md#decisions)'s decision 4: A, the [plan's decision log](plan.md#decision-log), 2026-12-29). Snapshot storage costs a few cents a month for a site this size.
- **Media is never lost:** the aws.russetleaf.dev media bucket lives in `envs/aws-edge`, so uploads survive between demos.
- **Optional: seed from russetleaf.dev.** For the first demo, or to refresh aws.russetleaf.dev with the live site's content, run the **seed Job** (`russetleaf-gitops/apps/seed-from-dev/`, an Argo CD Application set to manual sync, AWS only). It:
    1. downloads the latest backup of russetleaf.dev from its S3 backup bucket (see [russetleaf.dev database backups](../phase-1-russetleaf-dev/design.md#russetleafdev-database-backups))
    2. imports it into RDS for MariaDB through RDS Proxy, logging in with an IAM auth token like WordPress (same engine, so no conversion is needed)
    3. runs `wp search-replace 'russetleaf.dev' 'aws.russetleaf.dev' --all-tables` to fix links and settings
    4. copies the media with `aws s3 sync` from the russetleaf.dev media bucket to the aws.russetleaf.dev media bucket

  Its IAM role (Pod Identity) may only read the russetleaf.dev backup and media buckets, write to the aws.russetleaf.dev media bucket, and `rds-db:connect` through the proxy. After it runs, aws.russetleaf.dev shows the same posts as the live site, and the next final snapshot keeps them.

### Always-on cost for aws.russetleaf.dev

| Item | Est. monthly cost (USD) |
|---|---|
| CloudFront flat-rate Free plan (distribution, edge WAF, Route 53 hosted zone and queries; the plan includes AWS WAF, so AWS WAF's pricing change of February 2027 does not apply to it) | $0 |
| S3 (offline page + aws.russetleaf.dev media) | <$0.50 |
| ACM certificates | $0 |
| RDS final snapshot storage | <$0.25 |
| KMS key for the demo stack's secrets, `alias/rl-aws-secrets`, kept in `envs/aws-edge` between demos: $1 a month, then $2 and $3 after its first and second yearly rotations (Phase 3 [step 1.6](../specs/phase-3/1.6-database-and-cache.md#decisions), decision 7; also in the full design's table above) | ~$1–3 |
| Cost Explorer requests (the daily `demo-cost-report` workflow, a few `GetCostAndUsage` requests a run at $0.01 each; Phase 3 [step 4.2](../specs/phase-3/4.2-cost-review.md#decisions), pending its decisions 1 and 2) | ~$1 |
| **Total** | **~$3–5 / month** (the edge ~$1, the secrets key ~$1–3, the cost report ~$1), as in the [overview](../overview.md#the-two-sites) |

### Short AWS demos

The full AWS design costs roughly **$0.90 an hour** while running (about $0.10 of it the second and third NAT gateways and their addresses, added on 2026-12-29; about $0.003 GuardDuty RDS Protection on the database, decided on 2026-12-29 and to be checked on the first bill; and about $0.09 WordPress's dedicated node pool, three `large` spot nodes at about $0.031 an hour each, up to about $0.23 if Karpenter falls back to on demand, decided on 2026-12-29 and measured with Infracost and OpenCost in Phase 3 step 2.3). From February 2027, the ALB's web ACL costs $0.01 an hour instead of about $0.02 (AWS WAF's new pricing), about $0.20 less at 20 demo hours, within the rounding of the figures below. Run `tofu apply` in `envs/aws`, run the end-to-end verification (Phase 3 step 5.2), then tear it down. The `demo-up` and `demo-down` GitHub Actions workflows in `russetleaf-infra` do this in the right order, and a scheduled safety-net workflow alerts (or tears down) if the stack is left running too long; see [Building it from scratch](../overview.md#building-it-from-scratch). The always-on edge (`envs/aws-edge`) is never destroyed, so aws.russetleaf.dev switches to its offline page automatically.

| Demo time per month | Est. cost |
|---|---|
| 5 hours | ~$5 |
| 10 hours | ~$9 |
| 20 hours | ~$18 |

Together with the on-premises environment (about $38–59 a month always on, of which the $4 GitHub Team plan, the $21 of Google Workspace licenses and the domain's ~$1 are outside the AWS budget) and the always-on cost above (~$3–5, with the cost report's ~$1 of Cost Explorer requests, Phase 3 step 4.2, pending), the total is about **$59–82 a month** at 20 demo hours, under the operating budget's $85 monthly ceiling during the build ([ADR 1072](../phase-1-russetleaf-dev/adr/1072-project-budgets.md); [ADR 3006](adr/3006-on-demand-demo-stack.md)'s Update of 2027-01-01). The build's tools, `rl-verify`'s $20 ChatGPT Plus plan among them, are in the separate development budget. If the AWS accounts are new, their free-tier credits can cover some of this.

> [!NOTE]
> Set an AWS Budget with an email alert (for example, at $25) so a forgotten `tofu destroy` does not run up a bill. NAT Gateways and RDS are the most expensive items to leave running.

## How aws.russetleaf.dev differs in the shared platform

These parts of Phase 1's shared platform sections apply only to the EKS site.

### Sandboxed runtimes (gVisor)

**aws.russetleaf.dev (EKS):** gVisor is not used. AWS does not offer it as a managed option, and installing it through a custom AMI or node user data is not worth it for a demo cluster (the CI runners only run on premises anyway). seccomp `RuntimeDefault` still applies.

### Workload permissions and database security

- S3 and SES access through **EKS Pod Identity** (IRSA only for any component that does not support Pod Identity), not stored AWS access keys. Each role gets only what it needs:
    - WordPress may write to its S3 bucket and `rds-db:connect` as the `wordpress` user through RDS Proxy.
- **No application database password on aws.russetleaf.dev:** WordPress logs in to RDS Proxy with IAM auth tokens; the master password is generated and rotated by RDS. On premises, MariaDB Operator generates and rotates the passwords. See [Database access and credentials](../phase-1-russetleaf-dev/design.md#database-access-and-credentials).
- RDS in **private subnets**, with **TLS required by the server** (`require_secure_transport = ON`) on every connection, including RDS Proxy's and the `db-setup` Job's, and **encrypted with a customer-managed KMS key** ([ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md)).
- ElastiCache for Valkey **encrypted at rest with the same key as RDS**, `alias/rl-aws-rds`, since the cache holds copies of the database's rows, and every secret of the demo stack with the customer managed key `alias/rl-aws-secrets` (Phase 3 [step 1.6](../specs/phase-3/1.6-database-and-cache.md#decisions)'s decisions 6: B and 7: B, the [plan's decision log](plan.md#decision-log), 2026-12-29).

### Intrusion detection and prevention

- **EKS:** audit logs go to **CloudWatch** (already planned), and **GuardDuty's EKS audit-log monitoring** (EKS Protection, on organization-wide by Phase 3 step 1.4's decision 3, 2026-12-29, from GuardDuty's own independent stream of the audit logs) flags known attack patterns automatically. **CloudWatch Logs metric filters** for the persistence alerts (`KubeWorkloadCreatedOutsideArgoCD`, `KubeAdmissionWebhookChanged`, `KubeTokenSecretCreated`) raise CloudWatch alarms to `#rl-security`, created and destroyed with the demo stack.
- **Runtime on the EKS nodes:** **Falco**, with the same rules and process allow-lists as on premises and its alerts to `#rl-security` (Phase 3 step 2.4, [ADR 1017](../phase-1-russetleaf-dev/adr/1017-intrusion-detection-and-prevention.md)), is the runtime detection control; **GuardDuty Runtime Monitoring stays off** (Phase 3 step 1.4's decision 4, 2026-12-29), so no second privileged agent runs on each node, and Security Hub's GuardDuty.7 and GuardDuty.11 are an accepted deviation in the [statement of applicability](../security/controls-matrix.md).

### Compromised containers

The shared runbook ([ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md); the Phase 1 design's [Compromised containers](../phase-1-russetleaf-dev/design.md#compromised-containers)) gains an EKS section:

- **Hold the stack:** annotate the node `karpenter.sh/do-not-disrupt: "true"` so consolidation leaves it alone, and set the **forensic hold** (a `ForensicHold=true` tag set by the `forensic-hold` workflow). While it is set, `demo-down` refuses to run and the safety net alerts without tearing down. A held stack still costs about $0.90 an hour, so the hold is released as soon as capture is done.
- **More can be captured than on premises:** whole-node memory with **AVML** through **SSM Session Manager** (the nodes run Bottlerocket for both node pools if step 1.4's spike confirms it, and Amazon Linux 2023 if it fails, by Phase 3 [step 0.2](../specs/phase-3/0.2-decisions.md#decisions)'s decision 5: B, the [plan's decision log](plan.md#decision-log), 2026-12-29; on Bottlerocket, the session reaches its control container, which runs the SSM agent, and AVML runs from its admin container, enabled for the incident), uploaded straight to the evidence bucket, and an **EBS snapshot** of the node's volume, tagged `ForensicHold=true`.
- **No Session Manager access day to day:** neither node role carries a Systems Manager policy, Karpenter's `rl-aws-karpenter-node` ([step 1.5](../specs/phase-3/1.5-karpenter-infrastructure.md#decisions)'s decision 3: A) nor the managed node group's `rl-aws-eks-node` ([step 1.4](../specs/phase-3/1.4-eks-cluster.md#decisions)'s decision 11: B), both answered on 2026-12-31 (the [plan's decision log](plan.md#decision-log)). The managed node group keeps the control container on, so its SSM agent runs unregistered until it is permitted. Session Manager is opened only during an incident, through the break-glass permission set; whether by attaching the policy to the node's role or by swapping the suspect instance to a forensics-only instance profile is pending the operator ([step 5.1c](../specs/phase-3/5.1c-forensic-hold-and-forensics-drill-on-eks.md#decisions)'s decision 6).
- **Isolate the node:** swap its security groups for an **isolation security group** with no rules, and turn on termination protection.
- **Spot nodes** can be reclaimed with two minutes' warning, so memory is captured first.
- **Logs already kept:** VPC flow logs and Resolver query logs in Log Archive, and EKS audit logs (1 year); the runbook records the time ranges.

Built and rehearsed in Phase 3 step 5.1c.

### Runtime security and compliance scanning

- **kube-bench** (on EKS here; the on-premises cluster runs it too, monthly, with Sidero Labs' skip list for Talos; see [ADR 3001](adr/3001-kube-bench-eks-only.md)) audits the worker nodes against the **CIS Kubernetes Benchmark** with the **EKS profile**. It runs on **every demo**, as a step in the `demo-up` workflow (not a CronJob, since the cluster only lives a few hours):
    - **one Job per node pool** (the managed node group, the Karpenter general pool and WordPress's dedicated pool `web`), each cleaning itself up afterwards
    - **JSON and text output**: the JSON reaches **Loki** automatically through Alloy (a Grafana panel shows pass/fail/warn counts per demo and node pool); both are kept as workflow artifacts
    - a summary committed to `docs/security/kube-bench-eks-<date>.md`, compared with the `eks` section of `docs/security/kube-bench-accepted.yaml` (accepted findings, each with a reason; Phase 1 step 7.2 creates the file with its `onprem` section) so only **new** failures stand out
    - counts posted to `#rl-security`, flagging new failures
    - **EKS:** AWS manages the API server and enables Node and RBAC, plus its own webhook for IAM-based access entries; ABAC cannot be enabled. Under AWS's shared-responsibility model, the control plane is AWS's to secure, which the kube-bench summary states; kube-bench still checks the node-side settings (kubelet anonymous access and authorization mode).

### Backup and recovery

- **Database Insights (Standard)** on RDS: database load and the top SQL statements, free with 7 days of history, used in the load tests.
- Automated **RDS backups** with point-in-time recovery, plus a **final snapshot** each time the aws.russetleaf.dev demo stack is destroyed.

### Node autoscaling (Karpenter)

- **Node autoscaling** with **Karpenter** instead of fixed managed node groups. A small managed node group runs Karpenter itself; Karpenter then creates EC2 nodes directly from a **NodePool**:
    - a **general pool** (spot and on-demand, several instance types) for the platform services, with **consolidation** to remove idle or underused nodes
    - a **dedicated pool `web` for WordPress**, tainted so only WordPress and the node agents run there (host pinning by sensitivity, NIST SP 800-190 §4.3.4; Phase 3 step 1.4 spec, decision 2: C, in place of EKS isolated pods, [ADR 1009](../phase-1-russetleaf-dev/adr/1009-gvisor-sandboxing.md))
    - **interruption handling** through an SQS queue fed by three EventBridge rules (spot interruption warnings, AWS Health scheduled changes, and instance state changes to terminating or stopping), so pods move before AWS reclaims a spot node or retires one for maintenance; instance status check failures need no rule, and no rebalance rule is built, since Karpenter does not act on rebalance recommendations (Phase 3 [step 1.5](../specs/phase-3/1.5-karpenter-infrastructure.md#decisions)'s decision 2: A, the [plan's decision log](plan.md#decision-log), 2026-12-29)

### Encryption in transit

- **EKS:** confirm that Cilium's WireGuard encryption is supported in **chaining mode** with the VPC CNI for the installed Cilium version. If it is, turn it on the same way. If not, record that in the service-mesh ADR (below) and rely on the application-level TLS already on every sensitive connection.

### Admin sign-in

- **CloudFront (aws.russetleaf.dev):** the default behavior is uncached and forwards cookies and query strings, so `/wp-login.php`, `/wp-admin/*` and the OIDC callback path need no separate behaviors ([ADR 3009](adr/3009-edge-waf-on-cloudfront-free-plan.md)).

### Logging

| Piece | What it does | Configuration |
|---|---|---|
| **EKS control plane** (AWS) | API server audit logs | **CloudWatch Logs** (1-day retention), plus a **subscription delivering them through Firehose** to the Log Archive account's Object Lock bucket for **1 year**; the log group and the stream keep AWS-managed encryption, since the year-long record is the Log Archive copy (Phase 3 [step 1.4](../specs/phase-3/1.4-eks-cluster.md#decisions)'s decision 8: A, the [plan's decision log](plan.md#decision-log), 2026-12-29); not duplicated into Loki |

### Slack channels

| Channel | What goes there | Sources |
|---|---|---|
| `#rl-aws-alerts` | All aws.russetleaf.dev warning and critical alerts, plus demo started/stopped messages | Alertmanager (EKS), CloudWatch alarms (ALB, RDS, ElastiCache), uptime checks, demo workflows |

### Uptime checks

- aws.russetleaf.dev must return **either** the live site (200) **or** the offline page (503 with its known text). Either is fine; anything else means the always-on edge is broken.

### Environments

| Environment | Where it runs | Purpose | When it runs | Cost |
|---|---|---|---|---|
| **prod (AWS demo)** | aws.russetleaf.dev | The full production design, for demos | On demand | see the AWS costs |

AWS has no separate staging: aws.russetleaf.dev is already temporary, its OpenTofu is checked with `plan`, `tofu test` and Checkov before each demo, and its application versions have already passed on-premises staging and production.

### Cost alerts

| Alert | Source | Fires when |
|---|---|---|
| Demo left running | The **demo safety-net workflow** | The demo stack has been up longer than its limit (also alerts `#rl-critical`) |

### Cost reports

| Report | How | Where |
|---|---|---|
| **Per-demo actual cost** (AWS) | A **daily** scheduled workflow in `russetleaf-infra` (Cost Explorer data lags ~24 hours) checks for recent demo usage, queries **Cost Explorer** grouped by the `Site` and `Stack` tags, and compares the result with the hours the demo ran and the ~$0.90/hour estimate | "Last demo: $X for Y hours ($Z/hour)" posted to `#rl-costs`, and recorded in the AWS plan's decision log |

### Updates

| Layer | How updates arrive | How they are tested and rolled out | Cadence |
|---|---|---|---|
| **EKS** | Versions bumped in `russetleaf-infra/envs/aws`: cluster version, **pinned EKS add-on versions** (VPC CNI, CoreDNS, kube-proxy, EBS CSI, Pod Identity agent; Renovate cannot track these, so the monthly version-age workflow checks `aws eks describe-addon-versions` for the cluster version and opens a pull request when newer compatible versions exist), **pinned node AMI version**, Bottlerocket for both node pools if step 1.4's spike confirms it and Amazon Linux 2023 if it fails (Phase 3 [step 0.2](../specs/phase-3/0.2-decisions.md#decisions)'s decision 5: B, the [plan's decision log](plan.md#decision-log), 2026-12-29), in Karpenter's node classes (Renovate-tracked, by a custom manager on Bottlerocket's releases, [step 2.3](../specs/phase-3/2.3-karpenter-nodepool.md)) and in the managed node group's launch template (no Renovate rule tracks it: a new version arrives only when the pin is moved by hand in a `russetleaf-infra` pull request, and no step of the Phase 3 plan or its specs schedules that bump; a Renovate custom manager for it is [improvement I1-240](../phase-1-russetleaf-dev/improvements.md#the-list)), RDS and ElastiCache engine versions | The stack is rebuilt every demo, so there are no in-place upgrades; `demo-up` uses the new versions. RDS's MariaDB version is kept **matched to the on-premises MariaDB**, so backups restore cleanly | Before each demo; always in EKS **standard support** |

### Rollback

| Layer | Trigger | Mechanism | Started by | Expected time |
|---|---|---|---|---|
| **EKS demo stack** | Anything wrong during a demo | **`demo-down`** and **`demo-up`** with the previous versions (the stack is rebuilt each time); RDS **point-in-time restore** for data mistakes | Operator | 20–30 minutes |
| **Always-on edge** (CloudFront, DNS) | Site or offline page broken after an edge change | **Git revert** in `envs/aws-edge`, apply the reviewed plan | Operator | Minutes (plus CloudFront propagation) |

### Rollback drills

- **Once on EKS:** an RDS point-in-time restore and a forced canary rollback during a demo.

### Database content

**Same engine on both sites:** aws.russetleaf.dev uses **RDS for MariaDB**, so russetleaf.dev's backups restore into it directly, with no collation rewrites or MySQL compatibility fixes. Pin the on-premises MariaDB to the **same major version** RDS offers (for example, 11.4 LTS), so a dump from one always loads into the other.

### Running costs

| Component | russetleaf.dev (on-premises, 24/7) | aws.russetleaf.dev (AWS, OpenTofu in GitHub) | Est. monthly cost (USD) |
|---|---|---|---|
| aws.russetleaf.dev always-on edge | n/a | Route 53 zone, CloudFront, offline page, media bucket, RDS snapshot (`envs/aws-edge`) | ~$1 |
