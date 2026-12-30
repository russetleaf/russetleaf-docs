# Runbook: run a chaos experiment

> [!WARNING]
> **Drafted on 2026-12-30, before Chaos Mesh is installed, and not yet used.** It follows the [step 8.6 spec](../specs/phase-1/8.6-chaos-and-postmortems.md) and the vendor pages it quotes, but no command has been run against a cluster for this runbook; the points to confirm are under [For the build](#for-the-build). Until its first use, the runbook stays **Planned** in the [runbook index](../runbooks.md). Three points wait on the spec's pending decisions and are marked **PENDING**: where an experiment runs first (decision 1), whether it may run unattended (decision 2) and the experiments' names (decision 5).

## Summary

Use this runbook to run one of the chaos experiments in [`docs/chaos/`](../chaos/index.md) on `rl-onprem`: check that the cluster is healthy, start the steady-state measures, start the fault, watch it against the experiment's card, abort it if a threshold is crossed, and record the outcome. It covers attended runs, in staging or in the monthly maintenance window, and the record of an unattended run on a `Schedule`.

Each experiment's card, `docs/chaos/<experiment>.md`, holds what this runbook does not: its hypothesis, its expected outcome with numbers, its blast radius, its abort condition and its manifest. Keep the card open beside this runbook for the whole run.

- **Who runs it:** the operator, at the workstation, with the WireGuard tunnel up and `kubectl` signed in.
- **When:** in staging first where the card says so, **PENDING** the spec's decision 1; in production in the monthly maintenance window, the first Saturday, 09:00–13:00 New York time (reminder `rl-reminder-maintenance-window`); never during an open incident.
- **Attended or scheduled:** under the spec's recommended option for decision 2 (C, **PENDING**), only `mariadb-primary-kill` moves to a weekly `Schedule`, and only after two attended runs have held; every other experiment is run attended with this runbook.
- **Names:** the experiments' names, `<target>-<fault>`, are those the spec's decision 5 proposes, **PENDING** that decision.

## Before the run

1. **Read the card,** and confirm that its last results row (if any) has no open action item that would change this run. Note its abort condition, its expected values and the namespace the run uses: `wordpress-staging` for a staging run, `wordpress` in production.

2. **Announce the run** in `#rl-onprem-alerts`: the experiment's name, the environment, the time it starts and the expected end. In an incident thread, or with any SEV1 or SEV2 open in `#rl-critical`, stop: no experiment runs during an incident.

3. **Check that the cluster is healthy,** step 7.11's read-only checks, from the workstation:

    ```bash
    kubectl get nodes
    kubectl get mariadb -A
    kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide
    kubectl -n argocd get applications
    ```

    **Expected:** three nodes, `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`, each `Ready`; each MariaDB `Ready`, with its primary named and its replica replicating (the `MariaDBReplicationBroken` alert not firing); three CoreDNS pods `Running`, one on each node; every Application `Synced` and `Healthy`. If any check fails, stop: the run does not start, and the card's results table gets no row.

4. **Check that faults can land only where intended:**

    ```bash
    kubectl get ns -o json | jq -r '.items[] | select(.metadata.annotations["chaos-mesh.org/inject"]=="enabled") | .metadata.name'
    ```

    **Expected:** `wordpress`, and `wordpress-staging` while staging exists, and nothing else. Any other namespace means a change outside Git: stop and find its cause before any run.

5. **Run the card's own checks** before the run (for example the `node-disk-fill` card's check that no MariaDB primary is on `rl-onprem-cp01`), each with the **Expected** the card gives. If one fails, stop.

6. **For a staging run, create staging** as step 5.6's on-demand staging procedure sets out, and confirm the experiment's target exists in `wordpress-staging`.

## Start the steady-state measures

Start them 10 minutes before the fault, as the baseline, and keep them running until the system is back to normal: step 7.11's light k6 load (constant arrival rate) on the site, its once-a-second write loop through the database's primary Service and its `kubectl get --raw /readyz` loop against the virtual IP ([step 7.11 spec](../specs/phase-1/7.11-node-failure-drills.md)), with each one's output written to a file under `~/.local/state/russetleaf/chaos/<YYYY-MM-DD>-<experiment>/`. The commands are added here once step 7.11's runbooks are written.

**Expected:** after 10 minutes, the baseline the card's **Expected outcome** compares against: the k6 failure rate, the longest write gap and every `/readyz` check answered. Note the time the baseline ended, in New York time.

## Start the fault

1. **Start the experiment** by merging its manifest to `russetleaf-gitops` and syncing it by hand, as every change to the cluster is made. The path of the experiments' manifests and the Application that syncs them are set at the build ([For the build](#for-the-build)); the sync is:

    ```bash
    argocd app sync <application> --core --timeout 300
    ```

    **Expected:** `Phase: Succeeded`, and the experiment's object created. Note the time, in New York time. An experiment that is not a Chaos Mesh object (the `node-disk-fill` Job) starts the same way.

2. **Confirm the fault was injected:**

    ```bash
    kubectl -n <namespace> get <kind> <experiment>
    kubectl -n <namespace> describe <kind> <experiment>
    kubectl -n <namespace> get events --sort-by=.lastTimestamp | tail -20
    ```

    **Expected:** the object exists, and its status and events show the fault applied to the target the card names, and to no other. If the events name another target, abort at once.

## Watch

Watch the steady-state measures and the card's own measures for the whole fault, and compare each with the card's **Expected outcome**:

- the k6 output, the write loop and the `/readyz` loop;
- the alerts in `#rl-onprem-alerts` and `#rl-critical`, and the outside uptime check;
- the target, with the commands the card gives (for example `kubectl get pods -o wide -w` in the namespace).

Note in the run's folder the time of every event the card's table names: the fault, each alert, each recovery.

Abort at once if any of the card's abort conditions is seen, or if anything happens outside the card's blast radius.

## Abort

1. **Delete the experiment's object;** Chaos Mesh then recovers what it injected, and the `node-disk-fill` Job's pod and files are deleted with it:

    ```bash
    kubectl -n <namespace> delete <kind> <experiment> --wait=true
    ```

    **Expected:** `<kind>.chaos-mesh.org "<experiment>" deleted` (for the Job, `job.batch "node-disk-fill-test" deleted`). Post the abort, with its time and reason, in `#rl-onprem-alerts`.

2. **Keep the delete from being undone:** revert the experiment's manifest in `russetleaf-gitops` in a pull request, so that the next sync does not create it again.

3. **For the switch-port partition of `rl-onprem-cp02`** (decision 4, **PENDING**), turn the port back on, or plug the cable back in; no object deletion stops it.

4. **Check the recovery** with [After the run](#after-the-run). If the system does not return to its baseline within the time the card gives, declare an incident in `#rl-critical` and follow the incident response runbook, `docs/runbooks/incident-response.md` in `russetleaf-gitops` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)).

## After the run

1. **End the fault,** if it has not ended by itself (a `pod-kill` ends at once; a partition or a fill ends when its object is deleted), with the delete under [Abort](#abort), step 1, and revert its manifest as in step 2.

2. **Check that the cluster is back to normal:** run [Before the run](#before-the-run), step 3, again, and the card's own checks after the run.

    **Expected:** the same results as before the run, and the card's **After the run** row met. Stop the steady-state measures 10 minutes after the system is back to normal.

3. **For a staging run, delete staging** as step 5.6's procedure sets out.

4. **Post the end** of the run in `#rl-onprem-alerts`, with the outcome in one line.

## Record the outcome

1. **Write the results file** `docs/chaos/<YYYY-MM-DD>-<experiment>.md`, the date of the run in New York time: each measure's value beside its expected value from the card, the times noted, the outcome stated as **held**, **partly held** or **not held**, and an action item for every surprise.
2. **Add a row** to the card's results table and to the results table in the [chaos experiments index](../chaos/index.md), and update the index's experiments table.
3. **Open an action item for every surprise:** an issue, or a row in the [Phase 1 improvements list](../phase-1-russetleaf-dev/improvements.md), with an owner and a date.
4. **If the run caused a SEV1 or SEV2,** write a postmortem from the [postmortem template](../postmortems/TEMPLATE.md), as [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md) requires.
5. **Commit** the results in a pull request in `russetleaf-docs`.

## An unattended run

Under the spec's recommended option for decision 2 (**PENDING**), a `Schedule` runs `mariadb-primary-kill` weekly once two attended runs have held, at a quiet hour written as `CRON_TZ=America/New_York <cron>`. After each scheduled run, from the alerts and the steady-state dashboards rather than live loops, record it as [Record the outcome](#record-the-outcome) sets out. A scheduled run whose abort condition was met is suspended by reverting its `Schedule` in `russetleaf-gitops`, and the experiment goes back to attended runs until it holds twice again.

## Escalation

If an abort does not return the system to its baseline: declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) and follow the runbook for what failed, from the [runbook index](../runbooks.md): `docs/runbooks/replace-node.md` for a node that does not rejoin, `docs/runbooks/etcd-recovery.md` for lost etcd quorum, the `MariaDBReplicationBroken` alert runbook for a replica that does not rejoin. If Chaos Mesh itself misbehaves (an injection it does not recover), delete the `chaos-mesh` Application, as the spec's rollback sets out.

## For the build

- The path in `russetleaf-gitops` that holds the experiments' manifests, the Application that syncs them, and that it syncs only by hand with no self-heal, so a `kubectl delete` during an abort is not undone before the revert merges.
- The status fields and events Chaos Mesh 2.8.10 shows for an injected and a recovered fault, from the vendor's pages, for [Start the fault](#start-the-fault), step 2.
- The output `kubectl delete` prints for each Chaos Mesh kind.
- The commands of step 7.11's steady-state measures, copied in once its runbooks are written.
- Whether deleting a running `Schedule`'s experiment stops only that run, from the vendor's [scheduling rules](https://chaos-mesh.org/docs/define-scheduling-rules/).

## Related

- [Chaos experiments index](../chaos/index.md) and the [experiment card template](../chaos/TEMPLATE.md)
- [ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md): the reliability practice
- [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md): severities, the incident thread and the runbook index
- [Postmortem template](../postmortems/TEMPLATE.md)
- [Step 8.6 spec](../specs/phase-1/8.6-chaos-and-postmortems.md)

## References

- Chaos Mesh: ["Configure namespace for Chaos experiments"](https://chaos-mesh.org/docs/configure-enabled-namespace/) (FilterNamespace and the `chaos-mesh.org/inject=enabled` annotation), as quoted in the step 8.6 spec, checked 2026-12-28
- Chaos Mesh: ["Define scheduling rules"](https://chaos-mesh.org/docs/define-scheduling-rules/) (`Schedule`, `CRON_TZ`), as quoted in the step 8.6 spec, checked 2026-12-28
- Chaos Mesh: ["Simulate Pod faults"](https://chaos-mesh.org/docs/simulate-pod-chaos-on-kubernetes/) (`pod-kill`), as quoted in the step 8.6 spec, checked 2026-12-28
- Principles of chaos engineering: ["Principles of Chaos Engineering"](https://principlesofchaos.org/) (steady state, blast radius), as quoted in the step 8.6 spec, checked 2026-12-28
