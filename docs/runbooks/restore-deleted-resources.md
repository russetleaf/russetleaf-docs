# Runbook: restore resources deleted by mistake

- **Alert:** none (a runbook for a situation, not an alert)
- **Severity:** critical or warning, from what was deleted
- **Components:** Argo CD, MariaDB (`platform/mariadb`), the rotation job, the Kubernetes audit log (step 4.6)
- **Related decisions:** [ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md), and not yet run against a cluster. **Gaps closed at the first drill:** the audit-log query in Checks, step 3, waits for step 4.6's labels on `main`; the staging names (`wordpress-staging`, the Applications `wordpress-staging` and `mariadb-staging`) come from the step 5.6 branch of `russetleaf-gitops`, and WordPress's from step 5.2's, both not yet merged; WordPress runs as a Deployment until step 6.2 replaces it with a Rollout. A verifier checks every command against the vendors' documentation before the operator follows it, and the first drill ([Rehearsal](#rehearsal)) runs every fix; until then the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when a namespace, a volume or another resource was deleted by mistake. Everything in the cluster is described in Git, so the objects come back from Argo CD; what Git does not hold comes back from its own source:

| What was lost | How it comes back |
|---|---|
| Kubernetes objects (Deployments, Services, ConfigMaps, policies) | Argo CD recreates them from Git: at once for an Application with `selfHeal`, by a sync for the others |
| The database's data (its volume deleted with its claim, since the `local-path` StorageClass deletes a volume's data with it) | The [data rollback runbook](rollback-data.md), Fix 1 |
| Media files | Untouched: they live in S3; a deleted object comes back by the data rollback runbook, Fix 2 |
| Generated Secrets (the database users' passwords, Valkey's users) | External Secrets generates new ones, MariaDB Operator applies them, and the rotation job fills `wordpress-db-active` |
| The object cache | Empty, and refills by itself |

**Never an etcd snapshot** ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)): restoring one takes the whole cluster back to the snapshot's moment, undoing every change since in every namespace (rotated Secrets, certificates, leases) to bring back one object that Git already describes. etcd snapshots are for a lost quorum (`etcd-recovery.md`, planned, step 7.10) and a failed Kubernetes upgrade.

## Symptoms

- An Application `Missing`, `OutOfSync` or `Progressing` in `#rl-deploys`, with no merge before it.
- `SiteDown`, `MariaDBDown`, or pods `Pending` for a missing claim or Secret.
- A namespace or object that `kubectl get` no longer finds.

## Impact

From nothing (an object Argo CD recreated within seconds) to the site down with its data lost back to the last dump (the `wordpress` namespace with MariaDB's claims). Map it to a severity with `incident-response.md` in `russetleaf-gitops`.

## Checks

From the workstation, with the WireGuard tunnel up and the operator's kubeconfig:

```bash
nmcli connection up rl-onprem-vpn
kubectl get nodes
```

**Expected:** `Connection successfully activated` (or an error that it is already active), then three nodes `Ready`.

1. **What Argo CD sees missing:**

    ```bash
    kubectl config view --minify -o jsonpath='{..namespace}'; echo
    kubectl config set-context --current --namespace=argocd
    argocd login --core
    kubectl -n argocd get applications -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status
    ```

    **Expected:** the current namespace (note it: [Checks after a fix](#checks-after-a-fix) restores it); `Context "admin@rl-onprem" modified.`; no error from `argocd login --core`; each Application. Those `OutOfSync` or `Missing` hold the deleted objects. For each, `argocd app resources <name> --core | grep -v Synced` lists the objects missing from the cluster.

2. **Whether data was lost:** the claims, and the namespaces with their age:

    ```bash
    kubectl get pvc -A
    kubectl get namespaces --sort-by=.metadata.creationTimestamp | tail -5
    ```

    **Expected:** the claims, among them `storage-mariadb-0` and `storage-mariadb-1` in `wordpress`. A claim missing, or created within the last minutes, means its data is gone: Fix 2 follows Fix 1. A namespace created within the last minutes was recreated by Argo CD after a deletion.

3. **Who deleted it, and when,** from the Kubernetes audit log in Loki (step 4.6), in Grafana's **Explore** at `https://monitoring.russetleaf.dev`, for the last hour, filtered to `delete` requests on the object's namespace. The exact query (the stream's labels) is written in at the first drill, once step 4.6 is on `main`. **Expected:** the user or service account and the time of the deletion, noted in the incident thread. A deletion nobody can account for is a security incident: preserve evidence first, and follow `cluster-compromise.md` (planned, step 7.14).

## Likely causes

- **A command run against the wrong context or namespace** (`kubectl delete`).
- **An Application deleted with its resources finalizer**, which deletes everything it manages (the `mariadb` and `wordpress` Applications carry it; Argo CD never prunes or deletes the namespace `wordpress` or the `MariaDB` itself, which carry `Prune=false,Delete=false`).
- **A drill or a staging teardown** that reached further than intended.

## Fixes

### Fix 1: let Argo CD recreate the objects

**Risk:** low. **Reversible:** not applicable. **Command** (a sync of what Git already holds).

1. **Sync each Application that is missing objects.** Applications with `selfHeal` recreate them within their next reconcile; a sync starts it at once. Enter the Applications at the prompt, in a block of its own, not logged; the prompt is `Applications to sync (such as mariadb wordpress):`, and the answer is the names from Checks, step 1, separated by spaces, in their sync-wave order (`mariadb` before `wordpress`):

    ```bash
    read -r -p 'Applications to sync (such as mariadb wordpress): ' a && printf '%s\n' "${a}" >/dev/shm/rl-restore-apps
    ```

    **Expected:** no output. Then:

    ```bash
    for app in $(cat /dev/shm/rl-restore-apps 2>/dev/null); do
      argocd app get "${app}" --core --refresh >/dev/null &&
        argocd app sync "${app}" --core --timeout 600 >/dev/null &&
        argocd app wait "${app}" --core --health --timeout 900 >/dev/null &&
        echo "${app}: synced and healthy" || echo "${app}: NOT healthy"
    done
    rm -f /dev/shm/rl-restore-apps
    ```

    **Expected:** each Application `synced and healthy`. A `NOT healthy` line for `mariadb` after its claims were deleted is expected: the new, empty volumes start an empty database; go on to Fix 2. For any other, read `argocd app get <name> --core` and fix the cause.

2. **Fill `wordpress-db-active`,** which Argo CD recreates empty, and give WordPress the new passwords, with a run of the rotation job by hand (its first run fills the Secret):

    ```bash
    kubectl -n wordpress get secret wordpress-db-active -o json | jq -r '.data // {} | keys | join(" ")'
    job="secret-rotation-manual-$(date -u +%Y%m%d%H%M)"
    kubectl -n wordpress create job --from=cronjob/secret-rotation "${job}"
    kubectl -n wordpress logs -f --pod-running-timeout=2m "job/${job}"
    ```

    **Expected:** an empty line (the Secret recreated empty) or `password username`; the Job created; its log ending with `Rotated: wordpress users (wordpress_<a or b> now active) root valkey`. Run it only once the `MariaDB` is `READY` `True` (after Fix 2, if the data was lost).

### Fix 2: restore the data

**Risk:** see the data rollback runbook. **Command.**

If MariaDB's claims were deleted, its data is gone and the recreated `MariaDB` is empty: restore the newest dump with the [data rollback runbook](rollback-data.md), Fix 1, choosing as the restore time the moment of the deletion from Checks, step 3. Its step 2 (a backup of the current state) can be left out, since the current state is empty. Then run Fix 1, step 2, here.

First, read-only, the recreated database and its claims:

```bash
kubectl -n wordpress get mariadb mariadb
kubectl -n wordpress get pvc storage-mariadb-0 storage-mariadb-1
```

**Expected:** the `MariaDB` `READY` `True` with an empty `wordpress` database, and both claims `Bound`, created minutes ago. If the `MariaDB` is not ready, wait for it before the restore. After the data rollback runbook's Fix 1, **Expected:** its `Restore` `COMPLETE` `True`, WordPress serving again, and a post written before the matched dump visible on the site; after Fix 1, step 2, here, **Expected:** as there.

### Checks after a fix

```bash
kubectl -n argocd get applications -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status
curl -sS -o /dev/null -w '%{http_code}\n' https://russetleaf.dev/
kubectl config set-context --current --namespace=default
```

**Expected:** every Application `Synced` and `Healthy`; `200`; `Context "admin@rl-onprem" modified.` (use the namespace noted in Checks, step 1, if it was not `default`). Then sign in to `https://russetleaf.dev/wp-admin/` (step 5.8): the dashboard loads, with the restored content. Record the recovery in the decision log (what, why, how long, and how much data was lost), and open an issue for the cause.

## Escalation

Declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) if the site is down or data was lost. If Argo CD itself was deleted, rebuild it from the bootstrap (the inline manifests in `russetleaf-infra/envs/onprem`, `bootstrap_inline_manifests`, in that folder's README), then run Fix 1. If the whole cluster is lost, the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md) applies.

## Rehearsal

Quarterly, by deleting the staging namespace with staging deployed, with the drills of the [exercise program](../exercises.md); the first drill comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its time goes into the decision log.

1. **Staging deployed** by its workflow, then `kubectl delete namespace wordpress-staging`.
2. **Fix 1** with the Applications `mariadb-staging` and `wordpress-staging` (both manual sync, so the sync is what recreates them), then **Fix 2** against staging's `MariaDB` and backup.
3. **Expected** (the step 7.8 acceptance criterion): the namespace back, its MariaDB data restored, the smoke tests passing, and the time recorded.

## Related

- [Data rollback runbook](rollback-data.md) and the [runbook index](../runbooks.md)
- [Disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md) and [ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)
- [Step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)
