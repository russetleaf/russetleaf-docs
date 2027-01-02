# ADR 3006: aws.russetleaf.dev as an on-demand demo stack behind an always-on edge

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** aws.russetleaf.dev, `russetleaf-infra/envs/aws-edge` and `envs/aws`, the demo workflows
- **Phase:** 3

> **Update ([ADR 1072](../../phase-1-russetleaf-dev/adr/1072-project-budgets.md), 2027-01-01):** the project has two budgets. The **$85 a month** of the Update of 2026-12-29 is now the **operating budget's ceiling** during the build, rising to $130 when the development budget closes with the last planned phase and the maintenance AI costs (Claude Pro and `rl-cross-review`'s OpenAI API spend) join the operating budget; it no longer covers all suppliers. The build's tools, Claude Ultra ($200) and `rl-cross-review`'s OpenAI API spend (up to its $20 hard limit), are in the **development budget**, with a ceiling of $240. Every recurring cost is still counted, in one budget or the other, and Phase 3's always-on edge and demo hours are operating costs, so the demo hours remain the variable that keeps the operating total, about $59–82 a month with 20 demo hours, under its ceiling.

> **Update ([Phase 3 decision log](../plan.md#decision-log), 2026-12-29, the last of the day):** WordPress runs on a dedicated Karpenter node pool ([step 1.4 spec](../../specs/phase-3/1.4-eks-cluster.md#decisions), decision 2: C), about three `large` spot nodes during a demo at about $0.031 an hour each (up to $0.077 on demand, for a `c6a.large`), which raises the demo hour to about **$0.90** and the project's month with Phase 3's edge and 20 demo hours to about $58–79 (with the cost report's ~$1 of Cost Explorer requests), still under the $85 ceiling; left running, the full design is about $586–748 a month. Step 2.3 measures the pool's cost with Infracost and OpenCost.
>
> **Update (2026-12-29, AWS WAF's pricing, found by the verifier):** from February 1, 2027, AWS WAF charges "$0.01 per hour per resource (about $7.30 per month)" and "$0.60 per 1 million requests", and "Web ACL, rule, rule group, capacity, body inspection, CAPTCHA, and Challenge charges are removed" ([AWS WAF Pricing](https://aws.amazon.com/waf/pricing/), read 2026-12-29); every group the demo stack's web ACL uses, the WordPress, PHP, SQL database and anonymous IP groups included, is a base protection, not premium ([ADR 3009](3009-edge-waf-on-cloudfront-free-plan.md)'s Update of the same day). The demo stack's WAF then costs $0.01 per demo hour plus its requests, about a cent less per demo hour than the web ACL and per-rule charges, so the figure of about **$0.80 per demo hour** stands at its rounding, and the always-on edge's WAF stays inside the Free plan at $0.
>
> **Update ([Phase 3 decision log](../plan.md#decision-log), 2026-12-29, later the same day):** the demo stack runs three zonal NAT gateways, one per availability zone ([step 1.3 spec](../../specs/phase-3/1.3-network.md#decisions), decision 1: B), which adds about $0.10 to the demo hour: about **$0.80 per demo hour**, and about $55–76 a month for the whole project with Phase 3's edge and 20 demo hours, still under the $85 ceiling.

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-29):** the project's budget is a **ceiling of $85 a month across all suppliers**, replacing $50, with Phase 3's demo hours still the variable that keeps the total under it. Every recurring cost is counted: the always-on total, with the three Google Workspace licenses and the domain's renewal that no table had counted, is about $38–59 a month, and about $53–74 with Phase 3's edge and 20 demo hours. The AWS budget alarm stays at $50 and covers AWS alone; the monthly cost review adds the other suppliers' bills ([step 7.16 spec](../../specs/phase-1/7.16-mail-and-identity-monitoring.md#decisions), decision 4, the operator's answer A with C).

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27):** the project's budget is a **ceiling of $50 a month across all suppliers** (AWS, GitHub, Cloudflare and the others), with Phase 3's demo hours as the variable that keeps the total under it. The AWS budget alarm ($50) covers AWS only, so the monthly cost review adds the other suppliers' bills.

> **Update ([ADR 3010](3010-aws-site-on-a-subdomain.md), 2026-11-10):** the site is `aws.russetleaf.dev`, a subdomain of russetleaf.dev, and `envs/aws-edge` holds the delegated Route 53 zone and its NS and DS records at Cloudflare.

## Context

The full AWS design (EKS, RDS Multi-AZ with RDS Proxy, ElastiCache, NAT Gateways, ALB, WAF) costs roughly $586–748 a month if left running (the first Update above): far too much for the project's budget, a ceiling of $85 a month for the operating budget during the build (the Update of 2027-01-01). But aws.russetleaf.dev should still answer when the stack is down, and bringing it up should be one command, not an afternoon.

## Decision

- **Two OpenTofu root modules:** `envs/aws-edge` (**always on**, about $1/month: the Route 53 zone, ACM certificates, the CloudFront distribution, the offline-page bucket, the media bucket, the log and trace buckets, the RDS final snapshot and the customer-managed KMS key that encrypts it, kept with `prevent_destroy` since a snapshot can be restored only with the key that encrypted it) and `envs/aws` (the **demo stack**: VPC, EKS, Karpenter, RDS, ElastiCache, WAF, queues).
- **CloudFront's error fallback** serves the **offline page** (status 503, pointing to russetleaf.dev) whenever the origin is unreachable, with short error caching and a 2-second origin timeout, so the switch between live and offline needs no DNS changes.
- **`demo-up` and `demo-down` workflows** (GitHub Actions on the on-premises ARC runners): apply, wait for Argo CD and the site, run kube-bench, register with the Argo CD hub; and the reverse, with a final RDS snapshot and an Alertmanager silence. A **safety-net workflow** alerts when the stack has been up longer than its limit.
- **Content between demos:** a final snapshot on destroy restored on the next `demo-up`; media lives in the always-on edge; an optional seed from russetleaf.dev's backups.
- **Cost guardrails:** the russetleaf-aws account's budgets and anomaly detection, a per-demo cost report, and about $0.90 per demo hour (the first Update above).

## Alternatives considered

- **Always on:** the real production pattern, but about $586–748 a month.
- **Route 53 failover routing** to the offline page: works, but needs health checks and DNS TTL waits; CloudFront's error fallback is instant and free.
- **No AWS site; OpenTofu only (plan, Checkov and Infracost in CI, never applied):** costs nothing and still shows the design as reviewed code, but no live demo; a good interim step if Phase 3 is postponed.
- **A smaller always-on AWS stack** (for example, a single small EKS node and no RDS): cheaper, but no longer the production design the site exists to run.

## Consequences

- aws.russetleaf.dev always answers; the full design costs about $0.90 an hour only while demoing.
- The demo workflows become the most exercised OpenTofu paths, so drift and teardown problems surface quickly.
- Anything stored only in the demo stack (Prometheus data, OpenCost data) is lost at `demo-down`; durable data goes to the always-on buckets.

## When to revisit

- aws.russetleaf.dev needs to be always on, or to hold user data: move the full WAF rule set to CloudFront (the Pro plan; [ADR 3009](3009-edge-waf-on-cloudfront-free-plan.md)), consider a warm standby, and revisit [ADR 1018](../../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)'s AWS items.

## Open items

- Phase 3 step 1.2: the always-on edge; step 5.1: the demo workflows and safety net; step 4.2: the cost review.

## References

- AWS: ["Amazon EKS Pricing"](https://aws.amazon.com/eks/pricing/), checked 2026-12-27
- AWS: ["Amazon Route 53 pricing"](https://aws.amazon.com/route53/pricing/) ($0.50 per hosted zone a month; health checks charged per check), checked 2026-12-27
- AWS: ["Amazon VPC pricing"](https://aws.amazon.com/vpc/pricing/) (NAT gateway hours and data processing), checked 2026-12-27
- AWS: ["AWS WAF Pricing"](https://aws.amazon.com/waf/pricing/) (the pricing from February 1, 2027), checked 2026-12-29
- AWS: ["Change response codes returned by CloudFront"](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/custom-error-pages-response-code.html), checked 2026-12-27
- AWS: ["Configuring DNS failover"](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-failover-configuring.html), checked 2026-12-27
- AWS: ["Control how long CloudFront caches errors"](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/custom-error-pages-expiration.html), checked 2026-12-27
- AWS: ["Generate custom error responses"](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/GeneratingCustomErrorResponses.html), checked 2026-12-27
- AWS: ["Origin settings"](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html) (connection timeout of 1 to 10 seconds; 1 to 3 connection attempts), checked 2026-12-27
