# RussetLeaf

RussetLeaf is an open-source reference implementation of a production-grade WordPress platform, designed, planned and built the way a platform team would build it. It covers infrastructure as code, GitOps, layered security, observability, tested delivery and operations, with every significant decision recorded. This site is the project's documentation: how the platform works, why it is built that way, and how the build is planned and tracked.

The live site it runs is **[russetleaf.dev](https://russetleaf.dev)**.

## RussetLeaf in five minutes

- **What the site runs on:** WordPress on a three-node, highly available Talos Kubernetes cluster on premises, running 24/7. Visitors reach it through Cloudflare (DNS, CDN, web application firewall), and Cloudflare Tunnel carries the traffic to the cluster over an outbound-only connection, so no inbound port is opened for the site. AWS provides what is cheap to rent: S3 for media and backups, Secrets Manager, SES for email, and the security services of an AWS Organization built on the AWS Security Reference Architecture.
- **How it is deployed:** everything is code in Git. OpenTofu builds the AWS accounts, Cloudflare and the cluster; GitHub Actions builds, scans and signs the WordPress image and pushes it to GHCR; Argo CD keeps the cluster in step with `russetleaf-gitops`. Each change moves through `ci` (a temporary kind cluster in GitHub Actions), on-demand staging and production, where Argo Rollouts releases it as a canary and rolls it back automatically if errors or latency rise.
- **Where the decisions are:** every significant decision is an architecture decision record (ADR), with the alternatives considered and when it would be revisited, indexed in the [overview](overview.md#architecture-decision-records); smaller decisions are dated in each phase plan's [decision log](phase-1-russetleaf-dev/plan.md#decision-log).

<!-- Keep this section the same as the one in the repo's README.md, apart from the links. -->

```mermaid
flowchart LR
  visitor(["Visitors"]) -->|HTTPS| cf["Cloudflare<br/>DNS, CDN, WAF, Access"]
  cf -->|"Cloudflare Tunnel<br/>(outbound only)"| gw
  subgraph onprem["On premises: three-node Talos Kubernetes cluster"]
    gw["Cilium Gateway"] --> wp["WordPress<br/>(Argo Rollouts canaries)"]
    wp --> db[("MariaDB<br/>primary and replica")]
    wp --> cache[("Valkey")]
    argo["Argo CD"] -.->|syncs| wp
    plat["Platform: Cilium, Kyverno, cert-manager,<br/>External Secrets, Falco"]
    obs["Prometheus, Grafana,<br/>Loki, Tempo"]
  end
  subgraph github["GitHub"]
    repos["Git repositories"] --> actions["GitHub Actions<br/>build, scan, sign"]
    actions --> ghcr[["GHCR<br/>signed images"]]
  end
  subgraph aws["AWS Organization"]
    s3[("S3<br/>media, backups")]
    sm["Secrets Manager"]
    ses["SES"]
  end
  repos -->|"russetleaf-gitops"| argo
  ghcr -->|"signed images, by digest"| wp
  wp -->|uploads| s3
  wp --> ses
  db -->|backups| s3
  plat -->|"External Secrets"| sm
  obs -->|alerts| slack["Slack"]
```

For a newcomer, read in this order:

1. This page.
2. The [Phase 1 design's architecture](phase-1-russetleaf-dev/design.md#architecture): the system context and the running parts.
3. Five ADRs that shape the rest: [ADR 1037](phase-1-russetleaf-dev/adr/1037-project-phases.md) (the three phases), [ADR 1020](phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md) (the three-node cluster), [ADR 1019](phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) (the AWS Organization), [ADR 1030](phase-1-russetleaf-dev/adr/1030-github-actions-ci.md) (CI/CD) and [ADR 1032](phase-1-russetleaf-dev/adr/1032-defense-in-depth.md) (defense in depth).
4. The [runbook index](runbooks.md): how the platform is operated when something is wrong.

## The three phases

| Phase | What it builds | Status |
|---|---|---|
| **[1. russetleaf.dev](phase-1-russetleaf-dev/design.md)** | WordPress on a three-node, highly available Talos Kubernetes cluster on premises, running 24/7, with the AWS Organization it uses | In progress ([roadmap](phase-1-russetleaf-dev/roadmap.md)) |
| **[2. AI summaries and MLOps](phase-2-ai-mlops/design.md)** | AI-generated post summaries with an LLM gateway, a self-hosted model and a full MLOps lifecycle | Planned (optional; draft [roadmap](phase-2-ai-mlops/roadmap.md)) |
| **[3. aws.russetleaf.dev](phase-3-aws-russetleaf-dev/design.md)** | The same site on the full AWS production design (EKS, RDS, CloudFront), brought up only for demos | Planned (optional) |

## Where to start

- **[Overview](overview.md):** the phases, how the two sites compare, defense in depth, the threat model, compliance, effort and the repositories.
- **[Phase 1 design](phase-1-russetleaf-dev/design.md):** the architecture of russetleaf.dev, with diagrams.
- **[Bash script standard](standards/bash.md):** how every script in the project is written, tested and checked.
- **[Runbooks](runbooks.md):** every runbook in the project (incidents, security, recovery, rollback and alerts), with the step that writes it and how it is rehearsed.
- **[Architecture decision records](overview.md#architecture-decision-records):** every significant decision, with the alternatives considered and when it would be revisited.
- **[Phase 1 plan](phase-1-russetleaf-dev/plan.md)** and **[roadmap](phase-1-russetleaf-dev/roadmap.md):** the build steps, each with a test, estimates against actual hours, and milestones with target and actual dates.

## How this documentation is kept

- Written as Markdown in the [`russetleaf-docs`](https://github.com/russetleaf/russetleaf-docs) repo, reviewed in pull requests, and published here by GitHub Actions; the build fails on any broken link.
- Diagrams are written as code (Mermaid, following the C4 model) next to the text they illustrate.
- Each build step starts with a short spec and ends with its actual hours and what changed; each milestone ends with a short retro.
- Planned and built with the help of Claude (Anthropic's AI assistant); every decision is reviewed and owned by the project's maintainer.
