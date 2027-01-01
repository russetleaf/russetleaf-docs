# Chaos experiment: <what is broken>

<!--
The experiment card of ADR 1023 (docs/phase-1-russetleaf-dev/adr/1023-reliability-practice.md), built in
Phase 1 step 8.6 (docs/specs/phase-1/8.6-chaos-and-postmortems.md). Drafted on 2026-12-30 from the
node-disk-fill card (docs/chaos/node-disk-fill.md); three points wait on the step 8.6 spec's pending
decisions and are marked PENDING: the experiment's name (decision 5), whether it runs in staging first
(decision 1) and whether it runs attended or on a Schedule (decision 2). Replace each PENDING line with
the answer once the decision is recorded in the spec.

Copy this file to docs/chaos/<experiment>.md, named by the rule PENDING decision 5 (proposed:
<target>-<fault>, such as mariadb-primary-kill), add it to the experiments table in docs/chaos/index.md
and to the nav in mkdocs.yml, and fill in every section before the experiment's manifest reaches the
cluster. The card is reviewed in a pull request; a change to its hypothesis, measures, blast radius or
abort after a run is a new pull request, and the results already recorded keep the card they were run
against. Delete these comments.
-->

> [!WARNING]
> **A pre-decision draft, not yet the template to copy.** The [step 8.6 spec](../specs/phase-1/8.6-chaos-and-postmortems.md) draws this template from the [node disk fill card](node-disk-fill.md) once its decisions 3, 5, 1 and 2 are answered. This draft, written on 2026-12-30 before those answers, is redrawn then; until it is, no experiment card is copied from it. Remove this warning when the template is redrawn.

The experiment card for <the fault, in one sentence>, one of the four experiments of [ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md), built in Phase 1 step 8.6. It states the hypothesis, the measures, the expected outcome, the blast radius and the abort condition before any run, and holds one row per run in its results table; each run also adds a results file `docs/chaos/<YYYY-MM-DD>-<experiment>.md`.

- **Name:** `<target>-<fault>`, the same for this card, the experiment's object and its `Schedule` if it has one, **PENDING** the [step 8.6 spec](../specs/phase-1/8.6-chaos-and-postmortems.md)'s decision 5.
- **Fault:** <what Chaos Mesh, or the method this card names, does: the kind (such as PodChaos `pod-kill` or NetworkChaos `partition`) and its action>.
- **Target:** <the namespace, and the selector that picks the target: labels, a node, a pod>.
- **Method:** <Chaos Mesh, or the other way this card uses, and why; link the vendor's page for the fault>.

## Why this method

<Why this fault, injected this way, tests what the hypothesis states, with the vendor's page quoted for what the fault does; and what the experiment does not test.>

## Hypothesis

In steady-state terms, "the measurable output of a system" ([principlesofchaos.org](https://principlesofchaos.org/)): while <the fault>, <what visitors, writers and the API see, stated so the measures below can prove or disprove it>.

## Steady-state measures

Started 10 minutes before the fault, as the baseline, and kept running until the system is back to normal; the same measures as step 7.11's node-failure drills ([step 7.11 spec](../specs/phase-1/7.11-node-failure-drills.md)), with this experiment's own added at the end:

- the light k6 load (constant arrival rate) on the site, with every failed request and its time;
- the once-a-second write loop through the database's primary Service, with any gap between writes;
- `kubectl get --raw /readyz` against the virtual IP every second;
- the outside uptime check and the alerts in Slack;
- step 8.1's burn rate, if step 8.1 is built;
- <this experiment's own measures: the target's state, the events, the metric that shows the fault>.

## Expected outcome

| Measure | Expected |
|---|---|
| k6 failed requests | <a number, or none beyond the baseline's rate> |
| Write loop | <the longest gap, in seconds> |
| `/readyz` through the virtual IP | <every check answers, or the longest gap> |
| <this experiment's measure> | <a number or a state, and within what time> |
| Alerts | <which alert fires and resolves, or none> |
| After the run | <the state the system returns to by itself> |

## Blast radius

<The namespace, the node and the pods the fault can reach, and what shares them with production (a node's disk, an etcd member). State it so the abort condition below can be checked against it.>

## Abort condition and how to abort

Abort at once if any one of these is seen:

- <a measure past a stated threshold, such as writes failing for more than 2 minutes>;
- <the alert or state that means the fault has gone beyond its blast radius>.

To abort, delete the experiment's object; Chaos Mesh then recovers what it injected:

```bash
kubectl -n <namespace> delete <kind> <experiment> --wait=true
```

Then check that <the measure> returns to its baseline. The [chaos experiment runbook](../runbooks/chaos-experiment.md) gives the start, the watching and the abort in full.

## Where and when

- **Staging first:** **PENDING** the step 8.6 spec's decision 1. <Under the spec's options: whether staging can show this fault, and where the first run is.>
- **Production:** in the monthly maintenance window (the first Saturday, 09:00–13:00 New York time), noted in `#rl-onprem-alerts` before it starts.
- **Attended or scheduled:** **PENDING** the step 8.6 spec's decision 2. <Under the spec's options: whether this experiment always runs attended, or may move to a `Schedule` written as `CRON_TZ=America/New_York <cron>` once it has passed attended.>
- **Before every run:** step 7.11's read-only checks: three nodes `Ready`, one MariaDB primary and a replicating replica, three CoreDNS pods on three nodes, Argo CD `Synced`; the run does not start if any fails. <Any check this experiment adds, with its command and its **Expected**.>

## The experiment's manifest

The manifest the build adds to `russetleaf-gitops`, reviewed in a pull request like every change to the cluster.

```yaml
apiVersion: chaos-mesh.org/v1alpha1
kind: <kind>
metadata:
  name: <experiment>  # PENDING decision 5
  namespace: <namespace>  # wordpress-staging or wordpress, PENDING decision 1
spec:
  <the fault's fields, from the vendor's page for the fault>
```

## For the build

- <What is checked at the build before the first run: labels, thresholds, the alert's name, the image.>

## Results

One row per run; each run's file holds the measured values beside the expected ones.

| Date | Environment | Outcome (held, partly held, not held) | Results file | Action items |
|---|---|---|---|---|
