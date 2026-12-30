# RussetLeaf documentation

[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/russetleaf/russetleaf-docs/badge)](https://scorecard.dev/viewer/?uri=github.com/russetleaf/russetleaf-docs)

Design, plans, roadmap and architecture decisions for **RussetLeaf**, an open-source reference implementation of a production-grade WordPress platform, built the way a platform team would build it: a highly available Talos Kubernetes cluster on premises running [russetleaf.dev](https://russetleaf.dev) (Phase 1), AI post summaries with an MLOps lifecycle (Phase 2), and the same site on the full AWS production design for demos (Phase 3).

**Read it as a website:** https://docs.russetleaf.dev

## RussetLeaf in five minutes

- **What the site runs on:** WordPress on a three-node, highly available Talos Kubernetes cluster on premises, running 24/7. Visitors reach it through Cloudflare (DNS, CDN, web application firewall), and Cloudflare Tunnel carries the traffic to the cluster over an outbound-only connection, so no inbound port is opened for the site. AWS provides what is cheap to rent: S3 for media and backups, Secrets Manager, SES for email, and the security services of an AWS Organization built on the AWS Security Reference Architecture.
- **How it is deployed:** everything is code in Git. OpenTofu builds the AWS accounts, Cloudflare and the cluster; GitHub Actions builds, scans and signs the WordPress image and pushes it to GHCR; Argo CD keeps the cluster in step with `russetleaf-gitops`. Each change moves through `ci` (a temporary kind cluster in GitHub Actions), on-demand staging and production, where Argo Rollouts releases it as a canary and rolls it back automatically if errors or latency rise.
- **Where the decisions are:** every significant decision is an architecture decision record (ADR), with the alternatives considered and when it would be revisited, indexed in the [overview](docs/overview.md#architecture-decision-records); smaller decisions are dated in each phase plan's [decision log](docs/phase-1-russetleaf-dev/plan.md#decision-log).

<!-- Keep this section the same as the one on the site's home page, docs/index.md, apart from the links. -->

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
2. The [Phase 1 design's architecture](docs/phase-1-russetleaf-dev/design.md#architecture): the system context and the running parts.
3. Five ADRs that shape the rest: [ADR 1037](docs/phase-1-russetleaf-dev/adr/1037-project-phases.md) (the three phases), [ADR 1020](docs/phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md) (the three-node cluster), [ADR 1019](docs/phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) (the AWS Organization), [ADR 1030](docs/phase-1-russetleaf-dev/adr/1030-github-actions-ci.md) (CI/CD) and [ADR 1032](docs/phase-1-russetleaf-dev/adr/1032-defense-in-depth.md) (defense in depth).
4. The [runbook index](docs/runbooks.md): how the platform is operated when something is wrong.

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
| `russetleaf-docs` (this repo) | Project documentation, planning issues and the docs site, [docs.russetleaf.dev](https://docs.russetleaf.dev) |
| [`russetleaf-gitops`](https://github.com/russetleaf/russetleaf-gitops) | What runs on the clusters (Argo CD's source of truth), plus runbooks and operational docs |
| [`russetleaf-infra`](https://github.com/russetleaf/russetleaf-infra) | OpenTofu for AWS, Cloudflare and the Talos cluster |
| [`russetleaf-wordpress`](https://github.com/russetleaf/russetleaf-wordpress) | The custom WordPress image and its Helm chart |
| `russetleaf-llm-summarizer` | The AI summarizer and its MLOps pipeline (Phase 2) |

The code repos are created in Phase 1 step 1.1 (`russetleaf-llm-summarizer` in Phase 2 step 1.1).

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
