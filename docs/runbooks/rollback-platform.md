# Runbook: roll back a platform component

- **Alert:** none (a runbook for a situation, not an alert)
- **Severity:** critical or warning, from the incident's severity
- **Components:** the platform components under `platform/` in `russetleaf-gitops` (such as Argo CD, cert-manager, External Secrets, MariaDB Operator, the monitoring stack, Valkey and `cloudflared`)
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md) and the Applications in `russetleaf-gitops` (`bootstrap/onprem/`), and not yet run against a cluster. A verifier checks every command against the vendors' documentation before the operator follows it, and the first drill ([Rehearsal](#rehearsal)) runs every fix; until then the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when a new version of a platform component, or a change to its chart's values, breaks the component or the workloads that depend on it after Argo CD synced it. Each component is an Argo CD Application defined in `bootstrap/onprem/<name>.yaml`, from `platform/<name>/`; Renovate opens one pull request per component, merged by hand ([design, update strategy](../phase-1-russetleaf-dev/design.md#update-strategy)).

Three components have their own runbooks, because the usual way back depends on them:

- **Cilium:** the [Cilium rollback runbook](rollback-cilium.md).
- **CoreDNS:** the [CoreDNS rollback runbook](rollback-coredns.md).
- **Kyverno:** `rollback-kyverno.md` (planned, step 6.1).

For the others, the way back is a revert of the version or values in Git (Fix 1), which their automated sync applies. **Argo CD itself** is the exception: when a change breaks Argo CD, it cannot sync its own revert, so its workloads are rolled back from the workstation with `kubectl rollout undo` first (Fix 2), then the revert follows, as the [rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy) sets out. Argo CD renders the charts with Helm but keeps no Helm release, so `helm rollback` does not apply.

Two kinds of change need more than the revert:

- **An upgrade of Argo CD or External Secrets** can change the labels or annotations they write on the database users' `ExternalSecret`s, and External Secrets then generates new passwords ([`platform/mariadb/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/mariadb/README.md), "Changing these objects"). Its revert can do the same, so a run of the rotation job follows (Fix 1, step 6).
- **A chart that installs CRDs** (`mariadb-operator-crds`, `prometheus-operator-crds`, `gateway-api`): a revert does not always take a CRD back, since a newer CRD may already store objects at a version the older one does not serve. Fix 1, step 1, checks for it.

## Symptoms

- The component's Application `Degraded` or failing to sync in `#rl-deploys`, after a Renovate pull request or a values change merged.
- The component's pods in `CrashLoopBackOff`, not `Ready`, or the workloads that use it failing (certificates not issued, Secrets not refreshed, metrics or logs missing, the tunnel down).
- For Argo CD itself: no Application syncs, the `argocd` commands fail, or `ArgoCDAppOutOfSync` fires for many Applications at once.

## Impact

From a missing dashboard (the monitoring stack) to the site down (`cloudflared`, the gateway, MariaDB Operator). Existing Kubernetes Secrets keep working while External Secrets is down, and existing certificates while cert-manager is down, until they expire or must be refreshed. Map it to a severity with `incident-response.md` in `russetleaf-gitops`.

## Checks

From the workstation, with the WireGuard tunnel up and the operator's kubeconfig:

```bash
nmcli connection up rl-onprem-vpn
kubectl get nodes
```

**Expected:** `Connection successfully activated` (or an error that it is already active), then three nodes `Ready`.

1. **Which Applications are unhealthy, and whether Argo CD runs:**

    ```bash
    kubectl -n argocd get pods
    kubectl -n argocd get applications -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status,REVISION:.status.sync.revision
    ```

    **Expected:** Argo CD's pods `Running` and `Ready`; each Application with its status and commit. Argo CD's pods failing, or every Application stuck at an old revision, means Argo CD itself is broken: Fix 2.

2. **What changed:** the component's sync history and the commits that touched it. `argocd ... --core` reads the kubeconfig's current namespace, so the block sets it to `argocd` first. Enter the Application's name at the prompt first, in a block of its own, not logged; the prompt is `Application (such as cert-manager):`, and the answer is the name from step 1:

    ```bash
    read -r -p 'Application (such as cert-manager): ' a && printf '%s\n' "${a}" >/dev/shm/rl-platform-app
    ```

    **Expected:** no output. Then, read-only (`git fetch` asks for a touch of the YubiKey plugged in, the SSH key, no PIN):

    ```bash
    a="$(cat /dev/shm/rl-platform-app 2>/dev/null)"
    kubectl config view --minify -o jsonpath='{..namespace}'; echo
    kubectl config set-context --current --namespace=argocd
    argocd login --core
    argocd app history "${a}" --core | tail -5
    git -C ~/GitHub/russetleaf-gitops fetch origin
    git -C ~/GitHub/russetleaf-gitops log -5 --format='%h %ad %s' --date=format:'%Y-%m-%d %H:%M' origin/main -- "platform/${a}" "bootstrap/onprem/${a}.yaml" | cat -n
    ```

    **Expected:** the current namespace (note it: [Checks after a fix](#checks-after-a-fix) restores it); `Context "admin@rl-onprem" modified.`; no error from `argocd login --core`; the Application's last syncs; up to five commits that changed the component, numbered from 1 (the newest). The broken change is usually `1`, and usually a Renovate pull request whose title names the new version.

3. **The component's pods and events,** for the record and to confirm the cause:

    ```bash
    a="$(cat /dev/shm/rl-platform-app 2>/dev/null)"
    ns="$(kubectl -n argocd get application "${a}" -o jsonpath='{.spec.destination.namespace}')"
    echo "namespace: ${ns}"
    kubectl -n "${ns}" get pods
    kubectl -n "${ns}" get events --sort-by=.lastTimestamp | tail -15
    ```

    **Expected:** the Application's namespace, its pods and its latest events (image pulls, failed probes, refused admission). Note them in the incident thread.

## Likely causes

- **A new chart or image version** with a changed default, a removed setting or a bug: the release notes in the Renovate pull request say which.
- **A values change** that the new chart reads differently.
- **A CRD change** that the controller and the stored objects disagree on.
- **A dependency:** a component that needs another one's newer version (a controller that needs newer CRDs, for example).

## Fixes

### Fix 1: revert in Git (Argo CD works)

**Risk:** low, except for CRDs (step 1). **Reversible:** yes, by reverting the revert. **Git change.**

1. **For a chart that installs CRDs only,** check whether the broken version added a stored version that the older CRD would drop. Read-only:

    ```bash
    kubectl get crd -o custom-columns=NAME:.metadata.name,STORED:.status.storedVersions | grep -E 'mariadb|monitoring.coreos.com|gateway.networking.k8s.io'
    ```

    **Expected:** each CRD with its stored versions. If the release notes of the broken version list a new API version and it appears here, a revert would leave objects the older CRD cannot serve: stop, and escalate; fix forward instead.

2. **Check the clone,** read-only:

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short --untracked-files=no
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`: the commit-signing key is loaded in the SSH agent (the key file `~/.ssh/id_ed25519_russetleaf_git_signing`, through `ssh-agent`, not a YubiKey; [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5). If `status` prints anything, stop and use a separate clone. If the count is `0`, load the key with the next block, on its own and not logged, since `ssh-add` prompts; the prompt is `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`, and the answer is the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`.

3. **Enter the number** of the broken commit from Checks, step 2, in a block of its own, not logged; the prompt is `Number of the broken commit (1-5):`, and the answer is typed:

    ```bash
    read -r -p 'Number of the broken commit (1-5): ' n && printf '%s\n' "${n}" >/dev/shm/rl-platform-revert-n
    ```

    **Expected:** no output.

4. **Create the revert and push it.** The block reads the Application and the number back from `/dev/shm`, and creates nothing unless the number is 1 to 5 and names a commit. `git pull` and the push each ask for a touch of the YubiKey plugged in (the SSH key, no PIN); the commit is signed through the SSH agent with no prompt:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for _ in 1; do
      git switch main && git pull --ff-only || break
      a="$(cat /dev/shm/rl-platform-app 2>/dev/null)"
      n="$(cat /dev/shm/rl-platform-revert-n 2>/dev/null)"
      [ -n "${a}" ] || { echo "no Application entered: nothing created"; break; }
      [[ "${n}" =~ ^[1-5]$ ]] || { echo "number: ${n:-NONE}, not 1 to 5: nothing created"; break; }
      bad="$(git log -1 --skip=$((n - 1)) --format=%H -- "platform/${a}" "bootstrap/onprem/${a}.yaml")"
      [ -n "${bad}" ] || { echo "no commit at number ${n}: nothing created"; break; }
      git log -1 --format='%h %s' "${bad}"
      git switch -c "pm-revert-${a}-${bad:0:7}" &&
        git revert --no-edit "${bad}" &&
        git push -u origin "pm-revert-${a}-${bad:0:7}"
    done
    rm -f /dev/shm/rl-platform-revert-n
    ```

    **Expected:** `Already up to date.` or a fast-forward; the broken commit's one-line summary; `Switched to a new branch 'pm-revert-<application>-<short-sha>'`; a commit whose message starts with `Revert`; the push ending `set up to track 'origin/pm-revert-<application>-<short-sha>'`. If the summary is not the broken commit, undo the branch (the push asks for a touch of the YubiKey), then enter the right number and run this step again:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    a="$(cat /dev/shm/rl-platform-app 2>/dev/null)"
    b="$(git branch --show-current)"
    if [ -n "${a}" ] && [[ "${b}" == "pm-revert-${a}-"* ]]; then
      git switch main
      git branch -D "${b}"
      git push origin --delete "${b}"
    else
      echo "not on a pm-revert-${a} branch: nothing undone"
    fi
    ```

    **Expected:** `Switched to branch 'main'`, `Deleted branch pm-revert-<application>-<short-sha>`, and the remote branch deleted.

5. **Open the pull request, wait for the checks and merge.** First the pull request, from the repository's template:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    a="$(cat /dev/shm/rl-platform-app 2>/dev/null)"
    b="$(git branch --show-current)"
    [[ -n "${a}" && "${b}" == "pm-revert-${a}-"* ]] && gh pr create --title "Revert ${a} ${b##*-} (emergency change)" --body-file .github/pull_request_template.md || echo "not on a pm-revert branch: stop"
    ```

    **Expected:** the pull request's address. Fill in its body on GitHub now (the Change section, as an emergency change). Then wait and merge; the last line's `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for _ in $(seq 1 30); do
      [ -n "$(gh pr checks --json name --jq '.[].name' 2>/dev/null)" ] && break
      sleep 10
    done
    gh pr checks --watch && gh pr merge --squash
    git switch main && git pull --ff-only
    ```

    **Expected:** the checks appear within five minutes, then every check `pass`; the merge; `main` fast-forwarded to the squashed revert. If a check fails, nothing is merged: fix the cause before running the block again.

6. **Let Argo CD apply it,** then, for Argo CD or External Secrets only, run the rotation job:

    ```bash
    a="$(cat /dev/shm/rl-platform-app 2>/dev/null)"
    argocd app get "${a}" --core --refresh >/dev/null && argocd app wait "${a}" --core --sync --health --timeout 900
    ```

    **Expected:** the Application reported `Synced` and `Healthy` within fifteen minutes. If the reverted component is `argocd` or `external-secrets`, run the rotation job by hand, so WordPress gets the passwords External Secrets may have regenerated:

    ```bash
    job="secret-rotation-manual-$(date -u +%Y%m%d%H%M)"
    kubectl -n wordpress create job --from=cronjob/secret-rotation "${job}"
    kubectl -n wordpress logs -f --pod-running-timeout=2m "job/${job}"
    ```

    **Expected:** `job.batch/secret-rotation-manual-<time> created`, then the log's headings, ending with `Rotated: wordpress users (wordpress_<a or b> now active) root valkey` ([`platform/secret-rotation/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/secret-rotation/README.md), "Running it by hand"). If it fails, follow `SecretRotationFailed.md` in `russetleaf-gitops`.

7. **Check** with [Checks after a fix](#checks-after-a-fix).

### Fix 2: roll back Argo CD from the workstation (Argo CD is broken)

**Risk:** medium; it changes the cluster outside Git, so declare an incident in `#rl-critical` first and record every command in its thread. **Reversible:** yes. **Command, then a Git change** (Fix 1).

1. **Argo CD's workloads and their revisions,** read-only:

    ```bash
    kubectl -n argocd get deployments,statefulsets
    for w in $(kubectl -n argocd get deployments,statefulsets -o name); do
      echo "== ${w}"
      kubectl -n argocd rollout history "${w}" | tail -3
    done
    ```

    **Expected:** each Deployment (such as `argocd-server`, `argocd-repo-server`, `argocd-applicationset-controller`, `argocd-notifications-controller`, `argocd-redis`) and the StatefulSet `argocd-application-controller`, each with its last revisions. The workloads whose pods fail, and whose newest revision came with the broken change, are the ones to roll back.

2. **Roll each broken workload back** to its previous revision. Enter the workloads at the prompt, in a block of its own, not logged; the prompt is `Workloads to roll back (such as deployment/argocd-server statefulset/argocd-application-controller):`, and the answer is the names from step 1, separated by spaces:

    ```bash
    read -r -p 'Workloads to roll back (such as deployment/argocd-server statefulset/argocd-application-controller): ' w && printf '%s\n' "${w}" >/dev/shm/rl-argocd-undo
    ```

    **Expected:** no output. Then:

    ```bash
    for w in $(cat /dev/shm/rl-argocd-undo 2>/dev/null); do
      kubectl -n argocd rollout undo "${w}" && kubectl -n argocd rollout status "${w}" --timeout=300s
    done
    rm -f /dev/shm/rl-argocd-undo
    ```

    **Expected:** for each workload, `rolled back`, then `successfully rolled out` (for the StatefulSet, `partitioned roll out complete` or `statefulset rolling update complete`). `rollout undo` restores only the Pod template: a change to a ConfigMap (such as `argocd-cm`), a CRD or RBAC stays, and is reverted by Fix 1.

3. **Revert in Git:** run every block of Fix 1 from step 2, with the Application `argocd` (enter it in Checks, step 2's prompt). Until the merge, `argocd` shows `OutOfSync`, which is expected; once Argo CD syncs the revert, its workloads match `main` again.
4. **Check** with [Checks after a fix](#checks-after-a-fix).

### Checks after a fix

```bash
kubectl -n argocd get applications -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status
curl -sS -o /dev/null -w '%{http_code}\n' https://russetleaf.dev/
rm -f /dev/shm/rl-platform-app
kubectl config set-context --current --namespace=default
```

**Expected:** every Application `Synced` and `Healthy`; `200`; `Context "admin@rl-onprem" modified.` (use the namespace noted in Checks, step 2, if it was not `default`). The alerts in [Symptoms](#symptoms) resolve. Record the rollback in the decision log (what, why, how long), and open an issue for the root cause; the version stays out until it has been tried in a local cluster, as the update strategy sets for minor and major versions.

## Escalation

Declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) if the site is down, or if neither fix restores the component within 15 minutes. For a CRD that cannot go back, fix forward with the component's vendor documentation. If Argo CD cannot be repaired from the workstation, rebuild it from the bootstrap: the inline manifests in `russetleaf-infra/envs/onprem` (`bootstrap_inline_manifests`, in that folder's README).

## Rehearsal

Monthly in staging, with the rollback drills of the [exercise program](../exercises.md): platform components are shared by staging and production, so the drill uses a local kind cluster with Argo CD following a temporary branch of `russetleaf-gitops`. The first drill comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its time goes into the decision log against the expected "minutes".

1. **Fix 1:** a component's chart moved to a version whose image tag does not exist, synced, then reverted. Expected: the component's pods back on the earlier version.
2. **Fix 2:** `argocd-repo-server`'s image set to a tag that does not exist, synced, then rolled back with `kubectl rollout undo`. Expected: Argo CD syncs again, then the revert brings `argocd` back to `Synced`.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [Cilium rollback runbook](rollback-cilium.md) and [CoreDNS rollback runbook](rollback-coredns.md)
- [Configuration rollback runbook](rollback-configuration.md): a change that is not a version
- [Step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)

## References

- Argo CD: ["Helm"](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/) ("The lifecycle of the application is handled by Argo CD instead of Helm."), checked 2026-12-27 (the [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) update)
- Kubernetes: ["Deployments"](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) (rolling back; only the Pod template is rolled back), checked 2026-12-27 (the [CoreDNS rollback runbook](rollback-coredns.md))
