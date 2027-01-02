# RussetLeaf documentation

Design, plans, roadmap and architecture decisions for **RussetLeaf**, an open-source reference implementation of a production-grade WordPress platform, built the way a platform team would build it: a highly available Talos Kubernetes cluster on premises running [russetleaf.dev](https://russetleaf.dev) (Phase 1), AI post summaries with an MLOps lifecycle (Phase 2), and the same site on the full AWS production design for demos (Phase 3).

**Read it as a website:** https://docs.russetleaf.dev

## Contents

- [`docs/index.md`](docs/index.md): start here
- [`docs/overview.md`](docs/overview.md): the phases, shared design, security, compliance, effort, repositories and the index of all ADRs
- [`docs/runbooks.md`](docs/runbooks.md): the index of every runbook ([on the site](https://docs.russetleaf.dev/runbooks/))
- `docs/strategy/`: the strategy documents (Phase 1 step 8.7), drafts: the [technical roadmap](docs/strategy/roadmap.md) and the [build-versus-buy analysis](docs/strategy/build-vs-buy.md); the capacity and cost plan and the migration plan follow once the step's decisions are answered
- `docs/phase-1-russetleaf-dev/`, `docs/phase-2-ai-mlops/`, `docs/phase-3-aws-russetleaf-dev/`: each phase's `design.md`, `plan.md`, roadmap and `adr/`
- [`docs/specs/TEMPLATE.md`](docs/specs/TEMPLATE.md): the short spec written before each build step
- [`tools/plan_to_issues.py`](tools/plan_to_issues.py): creates the GitHub milestones and one issue per step from a phase's plan and roadmap
- [`docs/standards/bash.md`](docs/standards/bash.md): the bash script standard every repo follows, with [`AGENTS.md`](AGENTS.md) (read by every Claude Code session through `CLAUDE.md`)
- [`scripts/workstation/`](scripts/workstation/): `setup-ubuntu.sh` sets up an Ubuntu 24.04 workstation for the project, and `check-tools.sh` reports every tool's version (see the plan's workstation setup)

## The repositories

| Repo | Purpose |
|---|---|
| `russetleaf-docs` (this repo) | Project documentation, planning issues and the docs site |
| [`russetleaf-gitops`](https://github.com/russetleaf/russetleaf-gitops) | What runs on the clusters (Argo CD's source of truth), plus runbooks and operational docs |
| [`russetleaf-infra`](https://github.com/russetleaf/russetleaf-infra) | OpenTofu for AWS, Cloudflare and the Talos cluster |
| [`russetleaf-wordpress`](https://github.com/russetleaf/russetleaf-wordpress) | The custom WordPress image and its Helm chart |
| `russetleaf-llm-summarizer` | The AI summarizer and its MLOps pipeline (Phase 2) |

The code repos are created in Phase 1 step 1.1 (`russetleaf-llm-summarizer` in Phase 2 step 1.1).

## aws.russetleaf.dev on AWS (Phase 3)

[aws.russetleaf.dev](https://aws.russetleaf.dev) is the same WordPress site as russetleaf.dev, from the same image, chart and GitOps base, on the full AWS production design: EKS with Karpenter, RDS for MariaDB behind RDS Proxy with IAM authentication, ElastiCache for Valkey, CloudFront, an Application Load Balancer and AWS WAF. It runs only for demos. `demo-up` builds the demo stack and restores the database from the last demo's final snapshot; `demo-down` takes a new final snapshot and removes the stack. Between demos, an always-on edge (about $1 a month, plus $1–$3 a month for the secrets key and about $1 a month of Cost Explorer requests for the daily demo cost report, pending Phase 3 [step 4.2](docs/specs/phase-3/4.2-cost-review.md#decisions)'s decisions 1 and 2) answers with an offline page that points to russetleaf.dev, returning 503 so search engines do not index it. Argo CD on russetleaf.dev deploys both sites, each from its own overlay ([ADR 3006](docs/phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)).

| | russetleaf.dev (Phase 1) | aws.russetleaf.dev (Phase 3) |
|---|---|---|
| **Runs** | Always, on premises | During demos only |
| **Cluster** | Talos Kubernetes, three nodes | EKS: a managed node group for the system pods and Karpenter, Karpenter's nodes for the workloads |
| **Database** | MariaDB, replicated, managed by MariaDB Operator | RDS for MariaDB, Multi-AZ, behind RDS Proxy; WordPress signs in with IAM tokens and holds no password |
| **Cache** | Valkey in the cluster | ElastiCache for Valkey |
| **Edge** | Cloudflare Tunnel | CloudFront with an edge web ACL, always on; the ALB's full web ACL during demos |
| **Infrastructure code** | `russetleaf-infra`, `envs/onprem` | `russetleaf-infra`, `envs/aws-edge` (always on) and `envs/aws` (the demo stack) |

```mermaid
flowchart TB
  visitor(["Visitor"])
  cfdns["Cloudflare: russetleaf.dev zone"]
  hub["Argo CD hub on russetleaf.dev"]
  subgraph edge["Always on: envs/aws-edge"]
    r53["Route 53: aws.russetleaf.dev,<br/>DNSSEC"]
    cdn["CloudFront + edge web ACL<br/>(AWS WAF, flat-rate Free plan)"]
    offline[("S3: offline page")]
    media[("S3: media")]
    obs[("S3: Loki and Tempo")]
  end
  subgraph demo["Demo stack only: envs/aws (VPC across three AZs)"]
    alb["ALB + full web ACL<br/>(CloudFront traffic only)"]
    subgraph eks["EKS cluster"]
      sys["Managed node group:<br/>system pods, Karpenter"]
      wp["Karpenter nodes:<br/>WordPress pods"]
    end
    proxy["RDS Proxy<br/>(IAM auth, TLS)"]
    rds[("RDS for MariaDB<br/>Multi-AZ")]
    cache[("ElastiCache for Valkey")]
  end
  subgraph security["The Organization's security accounts"]
    logs[("Log Archive: EKS audit,<br/>VPC flow and Resolver query logs")]
  end
  visitor -->|HTTPS| cdn
  cfdns -.->|"NS and DS records for aws"| r53
  r53 --> cdn
  cdn -->|"/wp-content/uploads/*"| media
  cdn -->|"origin error: custom error response, 503"| offline
  cdn -->|"default, with the origin header"| alb
  alb --> wp
  wp -->|"IAM token"| proxy --> rds
  wp --> cache
  wp -->|uploads| media
  eks -->|"logs and traces"| obs
  eks -->|"audit log through Firehose"| logs
  hub -->|"syncs the aws overlay"| eks
  rds -.->|"final snapshot on demo-down"| snap[("Snapshot")]
```

**Records and reports** (each the latest, updated by the step that writes it):

- The end-to-end verification record: `docs/verification/aws-end-to-end-<YYYY-MM-DD>.md`, from [step 5.2](docs/specs/phase-3/5.2-full-rehearsal-and-end-to-end-verification.md) (the name its runbook's draft proposes, pending the plan's decision).
- The security review checklist: `docs/reviews/aws-security-review-<YYYY-MM-DD>.md`, from [step 4.1](docs/specs/phase-3/4.1-security-review.md) (option A of its decision 2, pending the operator).
- The kube-bench summary for EKS, `docs/security/kube-bench-eks-<date>.md` in `russetleaf-gitops`, and the Kubescape report with its scores beside the on-premises baseline, from [step 2.5](docs/specs/phase-3/2.5-kube-bench-and-kubescape.md).
- The dashboards' descriptions, from [step 2.4](docs/specs/phase-3/2.4-shared-platform-overlays.md).
- The design: the [Phase 3 design](docs/phase-3-aws-russetleaf-dev/design.md), with [ADR 3003](docs/phase-3-aws-russetleaf-dev/adr/3003-cilium-chaining-on-eks.md) (Cilium in chaining mode), [ADR 3007](docs/phase-3-aws-russetleaf-dev/adr/3007-rds-mariadb-with-rds-proxy.md) (RDS Proxy with IAM authentication), [ADR 3009](docs/phase-3-aws-russetleaf-dev/adr/3009-edge-waf-on-cloudfront-free-plan.md) (the edge web ACL) and [ADR 3010](docs/phase-3-aws-russetleaf-dev/adr/3010-aws-site-on-a-subdomain.md) (the subdomain).

## Building the docs site locally

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-docs.txt
zensical serve          # http://localhost:8000
zensical build --strict # what CI runs: fails on broken links and anchors
```

Planned and built with the help of Claude (Anthropic's AI assistant); every decision is reviewed and owned by the project's maintainer.

## License

Licensed under the GNU General Public License v3.0: see [`LICENSE`](LICENSE). It covers everything in this repo: the documentation, the scripts and the tools. The one exception is the RussetLeaf **name and logo**, which are reserved (copyright Steven Scully, all rights reserved) and kept only in `brand/` folders; forks may use everything else, under a name and logo of their own ([ADR 1049](docs/phase-1-russetleaf-dev/adr/1049-licensing.md)).
