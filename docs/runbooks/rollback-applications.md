# Runbook: roll back an application release

- **Alert:** none (a runbook for a situation, not an alert)
- **Severity:** critical or warning, from the incident's severity
- **Components:** WordPress (and, from Phase 2, the summarizer), Argo CD, Argo Rollouts (from step 6.2)
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md), [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md), and not yet run against a cluster. A verifier checks every command against the vendors' documentation before the operator follows it, and the first drill ([Rehearsal](#rehearsal)) runs every fix; until then the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

> [!NOTE]
> **Two gaps, closed at the first drill:** (1) WordPress runs as a Deployment until step 6.2 replaces it with an Argo Rollouts `Rollout`, so Fix 1 and the Rollout's checks apply only from step 6.2; until then the revert (Fix 2) is the only way back. (2) The WordPress paths and names here (`apps/wordpress/overlays/onprem/values.yaml`, `bootstrap/onprem/wordpress.yaml`, the label `app.kubernetes.io/name=wordpress`) come from the step 5.2 and step 5.6 branches of `russetleaf-gitops`, not yet merged, and are checked against `main` once they are.

## Summary

Use this runbook when a new release of WordPress breaks russetleaf.dev: during the Argo Rollouts canary (from step 6.2), or after the release was promoted. A release is a change of two digests in `russetleaf-gitops`, both moved by the release bot and promoted by the operator's merge (steps 5.3 and 5.7):

| What | File | Field |
|---|---|---|
| The image | `apps/wordpress/overlays/onprem/values.yaml` | `image.digest` |
| The chart | `bootstrap/onprem/wordpress.yaml` | `targetRevision` of the chart's source |

The Application `wordpress` syncs automatically with `selfHeal`, so the way back is a revert of the promotion commit in Git ([ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md)); `argocd app rollback` is not used, since Argo CD refuses it for an Application with automated sync.

Three cases, each with its fix:

1. **During the canary** (from step 6.2): Fix 1, the canary aborted, then Fix 2, the revert. The abort returns traffic to the previous ReplicaSet but leaves the Rollout's `spec.template` on the new version: Argo Rollouts' page for `abort` says "If the Rollout leaves the aborted state, it will try to go to the new version", so the revert always follows.
2. **After promotion:** Fix 2, the revert alone.
3. **A release labeled `schema-change`:** the new code has already changed the database, so the old code cannot simply run again. Decide within 15 minutes, as the [rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy) sets out: restore the backup the promotion workflow took before the release ([data rollback runbook](rollback-data.md), Fix 1), then Fix 2 here; or fix forward.

## Symptoms

- An automatic canary abort in `#rl-deploys` (from step 6.2), or `[FIRING]` alerts for WordPress in `#rl-onprem-alerts` after a promotion merged.
- `SiteDown`, or Better Stack's check of `https://russetleaf.dev` failing in `#rl-critical`.
- Pages answering `500` or `503`, PHP errors in the WordPress logs, or the WordPress pods in `CrashLoopBackOff`.

## Impact

During the canary, only the canary's share of requests fails, and Argo Rollouts aborts by itself when its analysis fails. After promotion, every request can fail: the site is down or degraded, a SEV1 or SEV2 under `incident-response.md` in `russetleaf-gitops`. A `schema-change` release adds a data risk: restoring the pre-release backup loses every change made since the release (comments, posts, settings).

## Checks

From the workstation, with the WireGuard tunnel up and the operator's kubeconfig:

```bash
nmcli connection up rl-onprem-vpn
kubectl get nodes
```

**Expected:** `Connection successfully activated` (or an error that it is already active), then three nodes `Ready`.

1. **The release running, and its history:**

    ```bash
    kubectl config view --minify -o jsonpath='{..namespace}'; echo
    kubectl config set-context --current --namespace=argocd
    argocd login --core
    argocd app get wordpress --core | grep -E '^(Sync Status|Health Status):'
    argocd app history wordpress --core | tail -5
    kubectl -n wordpress get pods -l app.kubernetes.io/name=wordpress -o wide
    ```

    **Expected:** the current namespace (note it: [Checks after a fix](#checks-after-a-fix) restores it); `Context "admin@rl-onprem" modified.`; no error from `argocd login --core`; the Application's sync and health; its last syncs, each with its commit; the WordPress pods and their state.

2. **During a canary only** (from step 6.2), the Rollout's state:

    ```bash
    kubectl argo rollouts get rollout wordpress -n wordpress
    ```

    **Expected:** the Rollout's `Status`, its current step and weight, and the stable and canary ReplicaSets. `Paused` or `Progressing` with a canary ReplicaSet means a canary is under way: Fix 1. `Degraded` with the message `RolloutAborted` means Argo Rollouts has already aborted it: go to Fix 2.

3. **The promotion commit, and whether it carried the `schema-change` label.** `git fetch` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    git -C ~/GitHub/russetleaf-gitops fetch origin
    git -C ~/GitHub/russetleaf-gitops log -5 --format='%h %ad %s' --date=format:'%Y-%m-%d %H:%M' origin/main -- apps/wordpress/overlays/onprem bootstrap/onprem/wordpress.yaml | cat -n
    gh pr list --repo russetleaf/russetleaf-gitops --state merged --label schema-change --limit 5 --json number,title,mergedAt --jq '.[] | "\(.number) \(.mergedAt) \(.title)"'
    ```

    **Expected:** up to five commits that changed the release, numbered from 1 (the newest), and the last merged pull requests labeled `schema-change`. The broken release is usually commit `1`. If its pull request is in the second list, the release changed the database: see case 3 in the [Summary](#summary).

## Likely causes

- **A plugin or theme update** that fails on the site's data or PHP version.
- **A WordPress core update** whose database upgrade fails or changes what a plugin expects (`schema-change`).
- **An image or chart change:** a missing PHP extension, a changed setting in the chart, a probe that no longer passes.
- **Not the release:** the database, the cache, or the network (check `MariaDBDown`, `HubbleDNSErrors`); the release then only coincides with the fault.

## Fixes

### Fix 1: abort the canary (from step 6.2)

**Risk:** low. **Reversible:** yes. **Command.** Argo Rollouts aborts by itself when the canary's analysis fails; this is for an abort by hand.

```bash
kubectl argo rollouts abort wordpress -n wordpress
kubectl argo rollouts get rollout wordpress -n wordpress
```

**Expected:** a line confirming the abort (its exact text is not documented on Argo Rollouts' page, and is recorded at the first drill), then the Rollout `Degraded` with the canary scaled down and the stable ReplicaSet serving all traffic. Argo Rollouts' page: "This command stops progressing the current rollout and reverts all steps. The previous ReplicaSet will be active." Then Fix 2, so that the Rollout does not try the new version again.

### Fix 2: revert the release in Git

**Risk:** low, except after a `schema-change` release (case 3). **Reversible:** yes, by reverting the revert. **Git change.**

1. **Check the clone,** read-only:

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

2. **Enter the number** of the broken release from Checks, step 3, in a block of its own, not logged, since `read` waits for the answer; the prompt is `Number of the broken release (1-5):`, and the answer is typed:

    ```bash
    read -r -p 'Number of the broken release (1-5): ' n && printf '%s\n' "${n}" >/dev/shm/rl-app-revert-n
    ```

    **Expected:** no output.

3. **Create the revert and push it.** The block reads the number back from `/dev/shm`, since a logged block's variables do not reach the next one, and creates nothing unless the number is 1 to 5 and names a commit. `git pull` and the push each ask for a touch of the YubiKey plugged in (the SSH key, no PIN); the commit is signed through the SSH agent with no prompt:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for _ in 1; do
      git switch main && git pull --ff-only || break
      n="$(cat /dev/shm/rl-app-revert-n 2>/dev/null)"
      [[ "${n}" =~ ^[1-5]$ ]] || { echo "number: ${n:-NONE}, not 1 to 5: nothing created"; break; }
      bad="$(git log -1 --skip=$((n - 1)) --format=%H -- apps/wordpress/overlays/onprem bootstrap/onprem/wordpress.yaml)"
      [ -n "${bad}" ] || { echo "no commit at number ${n}: nothing created"; break; }
      git log -1 --format='%h %s' "${bad}"
      git switch -c "pm-revert-wordpress-${bad:0:7}" &&
        git revert --no-edit "${bad}" &&
        git push -u origin "pm-revert-wordpress-${bad:0:7}"
    done
    rm -f /dev/shm/rl-app-revert-n
    ```

    **Expected:** `Already up to date.` or a fast-forward; the broken release's one-line summary; `Switched to a new branch 'pm-revert-wordpress-<short-sha>'`; a commit whose message starts with `Revert`; the push ending `set up to track 'origin/pm-revert-wordpress-<short-sha>'`. If the summary is not the broken release, undo the branch (the push asks for a touch of the YubiKey), then enter the right number and run this step again:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    short="$(git branch --show-current | sed -n 's/^pm-revert-wordpress-//p')"
    if [ -n "${short}" ]; then
      git switch main
      git branch -D "pm-revert-wordpress-${short}"
      git push origin --delete "pm-revert-wordpress-${short}"
    else
      echo "not on a pm-revert-wordpress branch: nothing undone"
    fi
    ```

    **Expected:** `Switched to branch 'main'`, `Deleted branch pm-revert-wordpress-<short-sha>`, and the remote branch deleted.

4. **Open the pull request** from the repository's template:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    short="$(git branch --show-current | sed -n 's/^pm-revert-wordpress-//p')"
    [ -n "${short}" ] && gh pr create --title "Revert the WordPress release ${short} (emergency change)" --body-file .github/pull_request_template.md || echo "not on a pm-revert-wordpress branch: stop"
    ```

    **Expected:** the pull request's address. Fill in its body on GitHub now (the Change section, as an emergency change).

5. **Wait for the checks and merge.** The last line's `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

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

6. **Let Argo CD apply it,** with a refresh so the Application reads `main` at once:

    ```bash
    argocd app get wordpress --core --refresh >/dev/null && argocd app wait wordpress --core --sync --health --timeout 600
    kubectl -n wordpress get pods -l app.kubernetes.io/name=wordpress -o wide
    ```

    **Expected:** `wordpress` reported `Synced` and `Healthy` within ten minutes, and the WordPress pods `Running` and `Ready` on the previous image. With the Rollout (from step 6.2), the revert makes `spec.template` match the stable ReplicaSet again, and the Rollout returns to `Healthy` without a new canary.

7. **Check** with [Checks after a fix](#checks-after-a-fix).

### Checks after a fix

```bash
curl -sS -o /dev/null -w '%{http_code}\n' https://russetleaf.dev/
kubectl -n argocd get application wordpress -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status,REVISION:.status.sync.revision
kubectl config set-context --current --namespace=default
```

**Expected:** `200`; `wordpress` `Synced` and `Healthy` at the revert's commit; `Context "admin@rl-onprem" modified.` (use the namespace noted in Checks, step 1, if it was not `default`). Sign in to `https://russetleaf.dev/wp-admin/` with the operator's Google Account, as step 5.8 sets up: the dashboard loads. The alerts in [Symptoms](#symptoms) resolve. Record the rollback in the decision log (what, why, how long), and open an issue for the root cause; the next release goes through staging again.

## Escalation

Declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) if the site is down or the revert does not restore it within 15 minutes. If the database is damaged, hand over to the [data rollback runbook](rollback-data.md); if the site is defaced or an administrator account appears that nobody made, to `wordpress-compromise.md` in `russetleaf-gitops` (planned, step 7.14), preserving evidence before any rollback.

## Rehearsal

Monthly in staging, with the rollback drills of the [exercise program](../exercises.md); the first drill comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its times go into the decision log against the expected times ("seconds to a minute" for a canary abort, "a few minutes" for a revert).

1. **A release rolled back by a revert:** a release promoted to staging (`apps/wordpress/overlays/onprem-staging/values.yaml`), then reverted with Fix 2's blocks on that path, and staging synced by its workflow. Expected: the previous image running and the smoke tests passing.
2. **A canary aborted** (once step 6.2 is built): a release whose canary is paused, aborted with Fix 1, then reverted with Fix 2. Expected: the stable ReplicaSet serving throughout, and no new canary after the revert.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy) (decision rules and schema changes), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [Data rollback runbook](rollback-data.md): restoring the pre-release backup
- [Step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)

## References

- Argo CD: ["Automated Sync Policy"](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) ("Rollback cannot be performed against an application with automated sync enabled"), checked 2026-12-27 (the [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) update)
- Argo Rollouts: ["kubectl argo rollouts abort"](https://argo-rollouts.readthedocs.io/en/stable/generated/kubectl-argo-rollouts/kubectl-argo-rollouts_abort/), checked 2026-12-28 (the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)'s facts)
