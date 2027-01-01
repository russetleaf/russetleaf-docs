# Chaos experiments

The record of the chaos experiments run on the on-premises cluster `rl-onprem` with Chaos Mesh: the four experiments of [ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md), each written down before its first run as an experiment card, and each run's outcome measured against the card's hypothesis. Use this page to find an experiment's card, its latest result and the rules every experiment follows; run an experiment with the [chaos experiment runbook](../runbooks/chaos-experiment.md).

> [!IMPORTANT]
> Drafted on 2026-12-30 from the [step 8.6 spec](../specs/phase-1/8.6-chaos-and-postmortems.md), before Chaos Mesh is installed; nothing has been run. Three points wait on the spec's pending decisions and are marked **PENDING** below: what "staging first" means for each experiment (decision 1), which experiments may run unattended on a `Schedule` (decision 2) and the experiments' names (decision 5). The method of the disk fill (decision 3), the way `rl-onprem-cp02` is partitioned (decision 4) and the first production run of the node-level faults (decision 7) are pending as well, and are marked on their cards.

## How an experiment is kept

- **Before the first run, a card:** each experiment has a card, `docs/chaos/<experiment>.md`, copied from the [experiment card template](TEMPLATE.md) (a pre-decision draft until the spec's decisions 3, 5, 1 and 2 are answered and it is redrawn from the [node disk fill card](node-disk-fill.md)), with its hypothesis in steady-state terms, its steady-state measures, its expected outcome with numbers, its blast radius, its abort condition and how to abort. The card is reviewed in a pull request before the experiment's manifest reaches the cluster.
- **Each run, a results file:** `docs/chaos/<YYYY-MM-DD>-<experiment>.md`, the date of the run in New York time ([ADR 1062](../phase-1-russetleaf-dev/adr/1062-time-zones.md)), with each measure's value beside its expected value, the outcome stated as held, partly held or not held, and an action item for every surprise. The run also adds a row to its card's results table and updates the [experiments table](#experiments) below.
- **Every surprise, an action item:** an issue, or a row in the [Phase 1 improvements list](../phase-1-russetleaf-dev/improvements.md), with an owner and a date.
- **An experiment that causes an incident:** the run is aborted, the incident is handled under the incident response runbook (`docs/runbooks/incident-response.md` in `russetleaf-gitops`), and a SEV1 or SEV2 gets a postmortem from the [postmortem template](../postmortems/TEMPLATE.md) ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)).

## Rules for every experiment

- **The hypothesis is about the measurable output:** in the words of the principles of chaos engineering, "Focus on the measurable output of a system, rather than internal attributes of the system." ([principlesofchaos.org](https://principlesofchaos.org/)). The site keeps answering, writes keep succeeding and the API keeps answering, measured with step 7.11's light k6 load, its once-a-second write loop and its `/readyz` loop ([step 7.11 spec](../specs/phase-1/7.11-node-failure-drills.md)).
- **The blast radius is stated and kept small:** "it is the responsibility and obligation of the Chaos Engineer to ensure the fallout from experiments are minimized and contained." ([principlesofchaos.org](https://principlesofchaos.org/)). Each experiment acts on one pod or one node.
- **Faults land only in two namespaces:** Chaos Mesh's FilterNamespace is on, and only `wordpress` and `wordpress-staging` carry the annotation `chaos-mesh.org/inject=enabled`, so "Chaos Mesh only injects faults to namespaces containing the annotation" ([Configure namespace for Chaos experiments](https://chaos-mesh.org/docs/configure-enabled-namespace/)), whatever an experiment's selector says.
- **Experiments are YAML in Git:** each experiment's object is reviewed in a pull request in `russetleaf-gitops` and synced by Argo CD; Chaos Dashboard is not installed.
- **Every run starts from a healthy cluster:** step 7.11's read-only checks pass first (three nodes `Ready`, one MariaDB primary and a replicating replica, three CoreDNS pods on three nodes, every Argo CD Application `Synced` and `Healthy`), or the run does not start.
- **Where and when:** each experiment runs first in staging where staging can show its fault, then in production in the monthly maintenance window (the first Saturday, 09:00–13:00 New York time), noted in `#rl-onprem-alerts` before it starts. Which experiments have a staging run is **PENDING** the spec's decision 1, and which may later run unattended on a `Schedule` is **PENDING** its decision 2 (see the table below).

## Experiments

Names are those the spec's decision 5 proposes, `<target>-<fault>`, **PENDING** that decision. The staging and scheduling columns show the spec's recommended options (decision 1, B; decision 2, C), each **PENDING**.

| Experiment | Fault | Blast radius | Staging run (decision 1, **PENDING**) | Unattended `Schedule` (decision 2, **PENDING**) | Card | Latest result |
|---|---|---|---|---|---|---|
| `cp02-partition` | `rl-onprem-cp02` cut off from the other two nodes (how: decision 4, **PENDING**) | One node | Pod-level partition only; the switch-port run has none (decision 7, **PENDING**) | No, attended only | Not yet written | Not yet run |
| `mariadb-primary-kill` | PodChaos `pod-kill` on the current MariaDB primary in `wordpress` | One pod | Yes, in a production-shaped staging | Weekly, once it has passed twice attended | Not yet written | Not yet run |
| `node-disk-fill` | A node's ephemeral storage filled until the kubelet reports `DiskPressure` (how: decision 3, **PENDING**) | One node, `rl-onprem-cp01` | None that does not share production's disk (decision 7, **PENDING**) | No, attended only | [Node disk fill](node-disk-fill.md) (draft) | Not yet run |
| `wordpress-canary-pod-kill` | PodChaos `pod-kill` on one canary pod during step 6.2's first canary pause | One pod | Yes, in a production-shaped staging | No, run by hand during a canary | Not yet written | Not yet run |

## Results

One row per run, newest first, each linking its results file.

| Date | Experiment | Environment | Outcome (held, partly held, not held) | Results file | Action items |
|---|---|---|---|---|---|

## Related

- [ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md): the reliability practice, the four experiments and the postmortems
- [Chaos experiment runbook](../runbooks/chaos-experiment.md): how to start, watch, abort and record a run
- [Experiment card template](TEMPLATE.md)
- [Postmortem template](../postmortems/TEMPLATE.md)
- [Step 8.6 spec](../specs/phase-1/8.6-chaos-and-postmortems.md): the decisions, the Chaos Mesh settings and the experiments' design
