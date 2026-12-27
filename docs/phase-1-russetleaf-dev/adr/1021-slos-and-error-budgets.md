# ADR 1021: SLOs with error budgets that gate promotions; DORA metrics

- **Status:** Accepted; updated by a design review and by the operator's decision of 2026-12-27 ([decision log](../plan.md#decision-log))
- **Date:** 2026-11-01
- **Applies to:** russetleaf.dev (and aws.russetleaf.dev during demos)
- **Phase:** 1 (site and API SLOs). Later: Phase 2 adds summary freshness and quality.

> **Update (design review, 2026-11-02):** Availability and latency SLIs are measured at the **ingress inside the cluster**, so site internet connection outages do not burn the error budget (the external uptime check still alerts on them). The error-budget policy has an **exclusion process** for documented external incidents (for example, ISP or Bedrock outages): an annotation linking the incident record removes that window from the budget calculation.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** **The decision changed.** DORA now defines **five** software delivery metrics rather than the original four keys, and the operator decided that step 8.2 follows them. DORA's definitions ([DORA's software delivery performance metrics](https://dora.dev/guides/dora-metrics/)): **change lead time**, "The amount of time it takes for a change to go from committed to version control to deployed in production"; **deployment frequency**, "The number of deployments over a given period or the time between deployments"; **failed deployment recovery time**, "The time it takes to recover from a deployment that fails and requires immediate intervention"; **change fail rate**, "The ratio of deployments that require immediate intervention following a deployment"; and **deployment rework rate**, "The ratio of deployments that are unplanned but happen as a result of an incident in production". Failed deployment recovery time replaces time to restore and is computed from the rollback records; deployment rework rate is computed from the deployments whose pull request is an emergency change under [ADR 1063](1063-change-management.md), marked by the `emergency` label, or links an incident. The time to restore any outage, whatever its cause, stays in the incident process ([ADR 1046](1046-incident-response-and-runbook-index.md)): the incident thread's timeline and the postmortem record it. Argo CD keeps only a limited sync history per Application ("How many items to keep in revision history (default 10)", [`argocd app create`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)), so step 8.2 derives deployments from Git (the promotion commits on `russetleaf-gitops` `main` and the release tags) and Argo CD's notifications, which lets the metrics be computed back to go-live.

## Context

Alerting was threshold-based (error spikes, latency, freshness of backups), and promotions to production depended only on CI and staging results. There were no explicit reliability targets, no way to balance shipping changes against reliability, and no measurement of how well delivery works.

## Decision

- Define **SLOs** with SLIs for the site (availability 99.5%, latency 95% under 1 s), the AI summaries (freshness 99% within 15 minutes, quality 95% online-evaluation pass rate) and the on-premises Kubernetes API (99.9%), over 28-day windows.
- Generate recording rules and **multi-window, multi-burn-rate alerts** with **Sloth** from SLO definitions in Git; fast burn pages `#rl-critical`, slow burn tickets the site channel; retire threshold alerts the SLOs replace.
- **Error-budget policy enforced in automation:** when a budget is exhausted, `promote-to-prod` blocks promotions except `fix` or `reliability` changes until it recovers.
- Compute DORA's five **software delivery performance metrics** (change lead time, deployment frequency, change fail rate, failed deployment recovery time and deployment rework rate) from Git and GitHub (pull requests, promotion commits, release tags), Argo CD's notifications and the rollback and incident records, published to Prometheus and Grafana.

## Alternatives considered

- **Pyrra:** similar to Sloth, with a UI; Sloth's plain rule generation fits the GitOps flow with less to run.
- **Grafana's SLO feature (Grafana Cloud):** managed and polished, but a hosted service; the self-hosted stack is the point here.
- **Threshold alerts only:** simple but noisy, and says nothing about whether reliability is good enough to keep shipping.
- **A manual error-budget policy:** easy to ignore; automation makes the policy real.

## Consequences

- Paging becomes based on user impact rather than individual symptoms.
- Shipping slows automatically when reliability suffers, which is the intended trade-off.
- SLO targets need tuning in the first months (too strict blocks everything; too loose means nothing).
- DORA trends become visible and reviewable, with the same definitions DORA's research uses, so they can be compared with its published benchmarks.
- Emergency-change pull requests need the `emergency` label for the deployment rework rate to count them; a missing label leaves a deployment out of it, which the monthly review of changes catches ([ADR 1063](1063-change-management.md)).

## When to revisit

- The targets prove unrealistic for on-premises hardware (power and internet outages count against availability).
- More services join the platform: SLOs become part of the golden-path template.

## Open items

- Phase 1 step 8.1: SLO definitions, Sloth rules, dashboards, the promotion gate; tune targets after the first month.
- Phase 1 step 8.2: the DORA workflow and dashboard with the five metrics, and the `emergency` label in every repo.

## References

- Google: ["Alerting on SLOs"](https://sre.google/workbook/alerting-on-slos/), checked 2026-12-27
- Google: ["Error Budget Policy for Service Reliability"](https://sre.google/workbook/error-budget-policy/), checked 2026-12-27
- Sloth: ["Easy and simple Prometheus SLO (service level objectives) generator"](https://github.com/slok/sloth), checked 2026-12-27
- Prometheus community: ["Pyrra: Making SLOs with Prometheus manageable, accessible, and easy to use for everyone"](https://github.com/pyrra-dev/pyrra), checked 2026-12-27
- Grafana Labs: ["Grafana SLO"](https://grafana.com/docs/grafana-cloud/alerting-and-irm/slo/), checked 2026-12-27
- Argo CD: ["Application Specification Reference"](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/) (`revisionHistoryLimit`), checked 2026-12-27
- Argo CD: ["argocd app create Command Reference"](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/) (the default of 10), checked 2026-12-27
- Argo CD: ["Triggers and Templates Catalog"](https://argo-cd.readthedocs.io/en/stable/operator-manual/notifications/catalog/) (the `on-deployed` trigger), checked 2026-12-27
- DORA: ["DORA's software delivery performance metrics"](https://dora.dev/guides/dora-metrics/), checked 2026-12-27
