# Runbook: roll back a broken configuration change

- **Alert:** none (a runbook for a situation, not an alert)
- **Severity:** critical or warning, from the incident's severity
- **Components:** Argo CD, the overlays, policies and routing in `russetleaf-gitops`
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md) and the manifests in `russetleaf-gitops`, and not yet run against a cluster. A verifier checks every command against the vendors' documentation before the operator follows it, and the first drill ([Rehearsal](#rehearsal)) runs every fix; until then the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when a merged change to the cluster's configuration in `russetleaf-gitops` breaks something after Argo CD synced it: an overlay's values, a Kubernetes object's settings, a policy (Kyverno from step 6.1, network policies from step 6.3) or routing (Gateway API routes, the Cloudflare Tunnel's targets). A new version of a chart or an image is not configuration: use the [platform rollback runbook](rollback-platform.md) or the [application rollback runbook](rollback-applications.md).

The default way back is a revert in Git ([rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy)): the revert goes through a pull request as an emergency change ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)), and Argo CD applies it. Every Application under `bootstrap/onprem/` syncs automatically with `selfHeal`, except `cilium` and `coredns` (manual sync, each with its own runbook) and the staging Applications (synced by the `staging-test` workflow), so a revert reaches the cluster at Argo CD's next refresh, which Fix 1 asks for at once.

There are two ways back, in order:

1. **Fix 1:** a revert in Git, applied by Argo CD.
2. **Fix 2:** the last good commit's manifests applied from the workstation, when the broken change stops Argo CD itself from syncing (a network policy that cuts Argo CD off from GitHub or the API server, for example), followed by Fix 1.

## Symptoms

- An Application `Degraded`, `OutOfSync` or failing to sync in `#rl-deploys`, shortly after a merge to `main`.
- Alerts that began after the merge: `ArgoCDAppOutOfSync`, `SiteDown`, `TunnelDown`, `HubblePolicyDropsSpike`, or the outside checks (Better Stack's check of `https://russetleaf.dev`, the healthchecks.io check `rl-onprem alertmanager`) in `#rl-critical`.
- Pods refused at admission (a policy), connections dropped (a network policy), or pages answering `404` or `503` (routing).

## Impact

From one component degraded to the site down, depending on what the change touched. A broken network policy or admission policy can also stop Argo CD from applying the fix, which is why Fix 2 exists. Map it to a severity with `incident-response.md` in `russetleaf-gitops`: the site down or data at risk is SEV1; a lost redundancy or a degraded component is SEV2.

## Checks

From the workstation, with the WireGuard tunnel up and the operator's kubeconfig:

```bash
nmcli connection up rl-onprem-vpn
kubectl get nodes
```

**Expected:** `Connection successfully activated` (or an error that it is already active), then three nodes `Ready`.

1. **Which Applications are unhealthy:**

    ```bash
    kubectl -n argocd get applications -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status,REVISION:.status.sync.revision
    ```

    **Expected:** each Application with its sync and health status and the commit it runs. Note every Application that is not `Synced` and `Healthy`, and the commit it shows.

2. **What changed:** the affected Application's sync history and the newest commits on `main`. `argocd ... --core` reads the kubeconfig's current namespace, so the block sets it to `argocd` first:

    ```bash
    kubectl config view --minify -o jsonpath='{..namespace}'; echo
    kubectl config set-context --current --namespace=argocd
    argocd login --core
    for app in $(kubectl -n argocd get applications -o jsonpath='{range .items[?(@.status.health.status!="Healthy")]}{.metadata.name}{" "}{end}'); do
      echo "== ${app}"
      argocd app history "${app}" --core | tail -5
    done
    git -C ~/GitHub/russetleaf-gitops fetch origin
    git -C ~/GitHub/russetleaf-gitops log -10 --format='%h %ad %s' --date=format:'%Y-%m-%d %H:%M' origin/main
    ```

    **Expected:** the current namespace (note it: `set-context` changes the kubeconfig itself, and [Checks after a fix](#checks-after-a-fix) restores it); `Context "admin@rl-onprem" modified.`; no error from `argocd login --core`, which sets the `argocd` CLI to reach the cluster through the kubeconfig; for each unhealthy Application, its last syncs with their commits; then the ten newest commits on `main`, with their times. The broken commit is usually the newest one whose time is just before the first symptom, and whose hash an unhealthy Application shows. `git fetch` asks for a touch of the YubiKey plugged in (the SSH key, no PIN).

3. **What the commit changed,** read-only. Enter the commit's short hash at the prompt, in a block of its own, not logged, since `read` waits for the answer; the prompt is `Short hash of the broken commit:`, and the answer is typed from the list above:

    ```bash
    read -r -p 'Short hash of the broken commit: ' h && printf '%s\n' "${h}" >/dev/shm/rl-config-revert-hash
    ```

    **Expected:** no output. Then show the commit's files:

    ```bash
    h="$(cat /dev/shm/rl-config-revert-hash 2>/dev/null)"
    git -C ~/GitHub/russetleaf-gitops show --stat --format='%h %s' "${h}" -- 2>&1 | head -30
    ```

    **Expected:** the commit's one-line summary and the files it changed. If the files are a chart's or an image's version, use the platform or application runbook instead.

4. **Which fix:** if Argo CD's pods run (`kubectl -n argocd get pods`) and its Applications other than the broken one still sync (step 1 shows recent revisions), use Fix 1. If Argo CD cannot reach GitHub or the API server because of the change, use Fix 2.

## Likely causes

- **A values or settings change** that a component rejects or misbehaves with (a wrong resource limit, a probe on the wrong port, a wrong address).
- **A network policy** that drops traffic the change did not expect (step 6.3): Hubble shows the drops.
- **An admission policy** that refuses pods (step 6.1): `kubectl get events -A --field-selector reason=PolicyViolation` lists them. When Kyverno itself blocks deployments, use `rollback-kyverno.md` (planned, step 6.1).
- **A routing change:** a route that points to a missing Service or port, or a hostname removed.

## Fixes

### Fix 1: revert in Git (Argo CD works)

**Risk:** low; the revert restores a state that ran before. **Reversible:** yes, by reverting the revert. **Git change.**

1. **Check the clone,** read-only:

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short --untracked-files=no
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`: the commit-signing key is loaded in the SSH agent (commits are signed with the key file `~/.ssh/id_ed25519_russetleaf_git_signing` through `ssh-agent`, not with a YubiKey; [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5). If `status` prints anything, someone has work in progress in the clone: stop and use a separate clone. If the count is `0`, load the key with the next block, on its own and not logged, since `ssh-add` prompts; the prompt is `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`, and the answer is the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`.

2. **Create the revert and push it.** The block reads the hash from Checks, step 3, back from `/dev/shm`, since a logged block's variables do not reach the next one, and creates nothing unless the hash names a commit on `main`. `git pull` and the push each ask for a touch of the YubiKey plugged in (the SSH key, no PIN); the commit is signed through the SSH agent with no prompt:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for _ in 1; do
      git switch main && git pull --ff-only || break
      h="$(cat /dev/shm/rl-config-revert-hash 2>/dev/null)"
      bad="$(git rev-parse --verify --quiet "${h}^{commit}")"
      [ -n "${bad}" ] && git merge-base --is-ancestor "${bad}" main || { echo "hash: ${h:-NONE}, not a commit on main: nothing created"; break; }
      git log -1 --format='%h %s' "${bad}"
      git switch -c "pm-revert-config-${bad:0:7}" &&
        git revert --no-edit "${bad}" &&
        git push -u origin "pm-revert-config-${bad:0:7}"
    done
    ```

    **Expected:** `Already up to date.` or a fast-forward; the broken commit's one-line summary; `Switched to a new branch 'pm-revert-config-<short-sha>'`; a commit whose message starts with `Revert`; the push ending `set up to track 'origin/pm-revert-config-<short-sha>'`. If `git revert` reports a conflict, a later commit changed the same lines: run `git revert --abort`, then revert the later commits too (newest first) or fix forward. If the summary is not the broken commit, undo the branch (the push asks for a touch of the YubiKey):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    short="$(git branch --show-current | sed -n 's/^pm-revert-config-//p')"
    if [ -n "${short}" ]; then
      git switch main
      git branch -D "pm-revert-config-${short}"
      git push origin --delete "pm-revert-config-${short}"
    else
      echo "not on a pm-revert-config branch: nothing undone"
    fi
    ```

    **Expected:** `Switched to branch 'main'`, `Deleted branch pm-revert-config-<short-sha>`, and the remote branch deleted. Then enter the right hash (Checks, step 3) and run this step again.

3. **Open the pull request** from the repository's template; the block reads the short hash back from the branch's name:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    short="$(git branch --show-current | sed -n 's/^pm-revert-config-//p')"
    [ -n "${short}" ] && gh pr create --title "Revert the configuration change ${short} (emergency change)" --body-file .github/pull_request_template.md || echo "not on a pm-revert-config branch: stop"
    ```

    **Expected:** the pull request's address. Fill in its body on GitHub now (the Change section, as an emergency change).

4. **Wait for the checks and merge.** The last line's `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for _ in $(seq 1 30); do
      [ -n "$(gh pr checks --json name --jq '.[].name' 2>/dev/null)" ] && break
      sleep 10
    done
    gh pr checks --watch && gh pr merge --squash
    git switch main && git pull --ff-only
    ```

    **Expected:** the checks appear within five minutes, then every check `pass`; the merge; `Switched to branch 'main'`, then `main` fast-forwarded to the squashed revert. The repository deletes a merged branch on GitHub itself; the local branch stays and does no harm. If a check fails, nothing is merged: fix the cause before running the block again.

5. **Let Argo CD apply it:** a refresh makes each affected Application read `main` now rather than at its next poll, and its automated sync applies the revert. Enter the Application's name from Checks, step 1, at the prompt, in a block of its own, not logged; the prompt is `Application to refresh:`:

    ```bash
    read -r -p 'Application to refresh: ' a && printf '%s\n' "${a}" >/dev/shm/rl-config-revert-app
    ```

    **Expected:** no output. Then:

    ```bash
    a="$(cat /dev/shm/rl-config-revert-app 2>/dev/null)"
    argocd app get "${a}" --core --refresh >/dev/null && argocd app wait "${a}" --core --sync --health --timeout 600
    rm -f /dev/shm/rl-config-revert-app
    ```

    **Expected:** the Application reported `Synced` and `Healthy` within ten minutes. For `cilium` or `coredns` (manual sync), use their own runbooks instead; for a staging Application, `argocd app sync <name> --core`. Repeat the two blocks for each affected Application.

6. **Check** with [Checks after a fix](#checks-after-a-fix).

### Fix 2: apply the last good manifests from the workstation (Argo CD cannot sync)

**Risk:** medium; it changes the cluster outside Git, so declare an incident in `#rl-critical` first, record every command in its thread, and follow `emergency-change.md` (planned, step 7.14). **Reversible:** yes. **Command, then a Git change** (Fix 1).

1. **See what the last good commit would change,** from a temporary worktree at a fixed path, `/tmp/rl-config-good`, for the folder the broken commit changed (a Kustomize folder with a `kustomization.yaml`). Enter the folder at the prompt, in a block of its own, not logged; the prompt is `Folder to restore (such as platform/cloudflared/overlays/onprem):`, and the answer is the overlay folder of the files Checks, step 3, listed:

    ```bash
    read -r -p 'Folder to restore (such as platform/cloudflared/overlays/onprem): ' d && printf '%s\n' "${d}" >/dev/shm/rl-config-good-dir
    ```

    **Expected:** no output. Then, read-only (`git fetch` asks for a touch of the YubiKey):

    ```bash
    d="$(cat /dev/shm/rl-config-good-dir 2>/dev/null)"
    h="$(cat /dev/shm/rl-config-revert-hash 2>/dev/null)"
    git -C ~/GitHub/russetleaf-gitops fetch origin
    bad="$(git -C ~/GitHub/russetleaf-gitops rev-parse --verify --quiet "${h}^{commit}")"
    git -C ~/GitHub/russetleaf-gitops log -1 --format='%h %s' "${bad}"
    git -C ~/GitHub/russetleaf-gitops worktree add --detach /tmp/rl-config-good "${bad}~1"
    kubectl diff --server-side --force-conflicts --field-manager=argocd-controller -k "/tmp/rl-config-good/${d}"; echo "diff exit: $?"
    ```

    The block uses the hash entered in Checks, step 3. The diff and the apply below use server-side apply under Argo CD's field manager, which matches only the Applications that sync with `ServerSideApply=true`: on `main` on 2026-12-29, `argocd`, `cert-manager`, `cilium`, `cloudflared`, `external-secrets`, `gateway-api`, `ingress`, `mariadb-operator`, `mariadb-operator-crds`, `monitoring`, `prometheus-operator-crds` and `trust-manager` (`grep -l 'ServerSideApply=true' bootstrap/onprem/*.yaml` in the clone lists them now). For any other Application, Argo CD applies client-side: leave out `--server-side --force-conflicts --field-manager=argocd-controller` in this step and the next, so `kubectl` keeps the `last-applied-configuration` annotation Argo CD compares against. **Expected:** the broken commit's one-line summary (if it is not, stop and remove the worktree with `git -C ~/GitHub/russetleaf-gitops worktree remove /tmp/rl-config-good`); a `Preparing worktree (detached HEAD` line; the diff showing the broken change reversed and nothing else; `diff exit: 1`, which means differences were found. A folder rendered by Helm through Argo CD (a chart's `values.yaml`, with no `kustomization.yaml`) cannot be applied this way: escalate.

2. **Apply under Argo CD's field manager,** `argocd-controller`, so Argo CD keeps sole ownership of the fields once it syncs again, and remove the worktree:

    ```bash
    d="$(cat /dev/shm/rl-config-good-dir 2>/dev/null)"
    kubectl apply --server-side --force-conflicts --field-manager=argocd-controller -k "/tmp/rl-config-good/${d}"
    git -C ~/GitHub/russetleaf-gitops worktree remove /tmp/rl-config-good
    ```

    **Expected:** each object `serverside-applied` (or `configured` and `unchanged`, applied client-side), then no output from the worktree removal. An object the broken commit **added** (a new network policy, for example) is not removed by an apply: delete it by name (`kubectl -n <namespace> delete <kind> <name>`), recorded in the incident thread.

3. **Revert in Git,** so that Argo CD does not apply the broken change again: run every block of Fix 1 in order, with the same **Expected**. Then `rm -f /dev/shm/rl-config-good-dir`.
4. **Check** with [Checks after a fix](#checks-after-a-fix).

### Checks after a fix

```bash
kubectl -n argocd get applications -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status
curl -sS -o /dev/null -w '%{http_code}\n' https://russetleaf.dev/
rm -f /dev/shm/rl-config-revert-hash
kubectl config set-context --current --namespace=default
```

**Expected:** every Application `Synced` and `Healthy`; `200`; `Context "admin@rl-onprem" modified.` (use the namespace noted in Checks, step 2, if it was not `default`). The alerts in [Symptoms](#symptoms) resolve within their own evaluation times. Record the rollback in the decision log (what, why, how long) and open an issue for the root cause ([rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy)).

## Escalation

Declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) if the site is down or the fix does not work within 15 minutes. If the broken component is Cilium or CoreDNS, use the [Cilium rollback runbook](rollback-cilium.md) or the [CoreDNS rollback runbook](rollback-coredns.md); if it is Kyverno, `rollback-kyverno.md` (planned, step 6.1); if Argo CD itself does not run, the [platform rollback runbook](rollback-platform.md), Fix 2.

## Rehearsal

Monthly in staging, with the rollback drills of the [exercise program](../exercises.md); the first drill comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its time goes into the decision log against the expected "minutes".

1. **Fix 1:** a harmless but visible change to a staging overlay (an extra label on the staging WordPress Deployment, from step 5.6's branch, not yet merged) merged, then reverted with Fix 1. Expected: the label gone after the refresh, and the time from the first block to `Synced` recorded.
2. **Fix 2:** in a local kind cluster with Argo CD, a network policy that blocks Argo CD's repo server from GitHub, merged to a temporary branch; Fix 2 applied from the workstation, then the policy deleted by name. Expected: Argo CD syncs again.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [Platform rollback runbook](rollback-platform.md) and [application rollback runbook](rollback-applications.md)
- [Step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)
