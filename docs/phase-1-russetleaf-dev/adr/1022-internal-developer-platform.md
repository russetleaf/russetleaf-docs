# ADR 1022: Internal developer platform (Backstage, golden paths, multi-tenancy) and hub-and-spoke Argo CD

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** the on-premises cluster as the platform; aws.russetleaf.dev as a managed spoke
- **Phase:** 1 (Backstage, the golden path, multi-tenancy, the Argo CD hub with a local spoke cluster). Later: Phase 3 adds EKS as a second spoke.

## Context

The project had become a capable platform (GitOps, signed supply chain, policies, observability, SLOs), but only for the services it was built around. A platform's real test is whether **other engineers** can use it easily and safely. Separately, each cluster ran its own Argo CD, so there was no single place to manage both.

## Decision

- **Backstage** as the developer portal (catalog, TechDocs, links to dashboards, runbooks and SLOs), with PostgreSQL run by **CloudNativePG**.
- **A golden-path software template** that creates a complete new service (repo, CI with the full supply-chain pipeline, a Kyverno-compliant chart, CiliumNetworkPolicies, SLOs, dashboard, alerts, runbook stub, ApplicationSet registration).
- **Proof:** create a **second, different service** from the template and measure time to first production deploy.
- **Multi-tenancy:** per-tenant namespaces, Argo CD projects, quotas and limit ranges, RBAC, Kyverno policies and OpenCost showback.
- **Hub-and-spoke Argo CD:** the on-premises Argo CD manages EKS during demos (registered by `demo-up` with IAM authentication, EKS API endpoint restricted to the main network), using ApplicationSets with cluster generators; the per-cluster Argo CD remains the fallback.

## Alternatives considered

- **Port or Cortex (hosted portals):** less to run, but hosted services; Backstage is the open-source standard.
- **Templates without a portal** (for example, Copier or Cookiecutter plus a docs site): lighter, but no catalog or ownership view; acceptable fallback if Backstage's upkeep proves too much.
- **AWS Service Catalog** (teams launch pre-approved AWS products, built from CloudFormation or OpenTofu, from a curated portfolio with parameter and permission constraints; Control Tower's Account Factory is built on it): covers only AWS resources, while the golden path creates a whole service (repo, CI, chart, policies, SLOs, dashboards) deployed through GitOps, and there is one operator and no teams to give AWS self-service to. Not to be confused with Backstage's catalog, which lists components and their owners. Revisit if many teams need to launch approved AWS resources (for example, databases or buckets) on their own; a Backstage template could then call Service Catalog products.
- **Per-cluster Argo CD only:** simpler networking, but no fleet view; kept as fallback.
- **Kargo or Argo CD's own multi-cluster tooling as the hub:** possible later; ApplicationSets cover two clusters well.

## Consequences

- The platform's value is demonstrated by a second service built on it, with a measured onboarding time.
- Backstage is a sizeable application to run and upgrade (Node.js plugins, PostgreSQL); about 1–1.5 GB of memory on `rl-onprem-cp03`.
- The EKS API endpoint is reachable from the main network during demos (restricted by address and IAM).
- One Argo CD view for both clusters.

## When to revisit

- Backstage upkeep outweighs its value for a solo project: fall back to templates plus a docs site.
- More clusters: consider a dedicated management cluster or a managed Argo CD.

## Open items

- Phase 1 steps 8.3, 8.4 and 8.8; Phase 3 step 5.5.

## References

- Backstage: ["Backstage Software Templates"](https://backstage.io/docs/features/software-templates/), checked 2026-12-27
- CloudNativePG: ["CloudNativePG"](https://cloudnative-pg.io/docs/current/), checked 2026-12-27
- Argo CD: ["Cluster Generator"](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/), checked 2026-12-27
- AWS: ["Cluster API server endpoint"](https://docs.aws.amazon.com/eks/latest/userguide/cluster-endpoint.html), checked 2026-12-27
- AWS: ["What Is Service Catalog?"](https://docs.aws.amazon.com/servicecatalog/latest/adminguide/introduction.html), checked 2026-12-27
- AWS: ["Provision accounts in the Service Catalog console, with Account Factory"](https://docs.aws.amazon.com/controltower/latest/userguide/provision-as-end-user.html), checked 2026-12-27
