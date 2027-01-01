# Runbook: roll back a broken Cilium change

> [!NOTE]
> The commands in this runbook come from Argo CD's and Cilium's documentation, checked on the dates in [References](#references), and were rehearsed on 2026-12-15 in a local Talos-in-Docker cluster ([step 3.1 spec](../specs/phase-1/3.1-gitops-argocd.md#rehearsal-results)). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when a change to Cilium, the cluster's network, breaks the cluster after it was synced: a new chart version or a change to its values in `russetleaf-gitops` (`platform/cilium/overlays/onprem/values.yaml`). Cilium's Argo CD Application, `cilium`, syncs only by hand, because a broken network can stop Argo CD from syncing the revert ([ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md)).

There is **no Helm release** to roll back: Argo CD uses Helm "only as a template mechanism" and applies the rendered manifests itself, so `helm rollback` and `helm history` find nothing. The two ways back are a revert in Git synced by Argo CD (Fix 1), and, when Argo CD cannot sync, the rollback Kubernetes offers for Cilium's workloads from the workstation (Fix 2). The Kubernetes API server runs on the nodes' host network, so it stays reachable from the workstation over WireGuard even when pod networking is down.

## Symptoms

- After a sync of the `cilium` Application: nodes `NotReady`, pods stuck in `ContainerCreating` or unable to reach each other or the internet, DNS failing in pods.
- Alerts `CiliumAgentNotReady` or `HubblePolicyDropsSpike`, or the site down (step 4.4).
- `cilium-dbg status` on a node reporting errors, or `Cluster health` below 3/3.

## Impact

Pod networking carries everything the cluster serves: the site, Argo CD, monitoring. While it is broken, the site is down or degraded, and Argo CD may be unable to reach Git or apply anything.

## Checks

From the workstation, with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`):

1. **The nodes and Cilium's pods:**

    ```bash
    kubectl get nodes
    kubectl -n kube-system get pods -l k8s-app=cilium -o wide
    kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status | grep -E 'KubeProxyReplacement|Encryption|Cluster health'
    ```

    **Expected,** on a healthy cluster: the three nodes `Ready`; one `cilium` pod per node, `Running` and `1/1` `READY`; then `KubeProxyReplacement:` `True`, the `Encryption:` line, and `Cluster health:` `3/3 reachable`. A broken change shows nodes `NotReady`, pods in `CrashLoopBackOff` or not `Ready`, or `Cluster health` below `3/3`; an `exec` that fails means the agent pod it picked is not running, which is itself the symptom.

2. **What changed:** the last syncs of the `cilium` Application and the commit they applied:

    ```bash
    kubectl config view --minify -o jsonpath='{..namespace}'; echo
    kubectl config set-context --current --namespace=argocd
    argocd app history cilium --core
    git -C ~/GitHub/russetleaf-gitops log --oneline -5 -- platform/cilium bootstrap/onprem/cilium.yaml
    kubectl -n kube-system rollout history daemonset/cilium
    kubectl -n kube-system rollout history deployment/cilium-operator
    ```

    **Expected:** the current namespace first (note it: `set-context` changes the kubeconfig itself, not only this terminal, and [Checks after a fix](#checks-after-a-fix) restores it; an empty line means `default`); `Context "admin@rl-onprem" modified.`; the Application's sync history, with the revision of each sync; the last commits that touched Cilium; the DaemonSet's and the operator Deployment's revisions. Note the commit that broke Cilium; Fix 1 reads it by number, and Fix 2 uses the revisions. A change that touched the operator's pod template shows as a new operator revision at the time of the sync; a change to `cilium-config` alone shows as no new revision of either.

3. **Whether Argo CD can sync:** its pods running, and the `cilium` Application showing a sync status rather than an error:

    ```bash
    kubectl -n argocd get pods
    kubectl -n argocd get application cilium
    ```

    **Expected:** every Argo CD pod `Running` and `Ready`; the Application `cilium` with a `SYNC STATUS` (`Synced` or `OutOfSync`) and a `HEALTH STATUS`. If Argo CD's pods run and the Application answers, use Fix 1; otherwise Fix 2.

## Likely causes

- A Cilium chart upgrade (`targetRevision` in `bootstrap/onprem/cilium.yaml`) that changed a default or needs a values change.
- A values change in `platform/cilium/overlays/onprem/values.yaml`.
- A Talos or kernel change on the nodes that the new Cilium version does not support.

## Fixes

### GitHub CLI jobs in `rl-operator`

> [!IMPORTANT]
> **Rewritten on 2026-12-31 and not yet run:** the operator's own account keeps no GitHub CLI sign-in ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11, answered D on 2026-12-30), so every `gh` command in this runbook runs as the workstation account `rl-operator`, signed in for the job and signed out at its end, and production merges are made in the browser. Before this runbook is used, the verifier checks `gh auth login --web` inside a `sudo -iu rl-operator` terminal (the one-time code, the browser that terminal cannot open, and where the token is kept), as [Part 7 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#a-rare-gh-job-in-rl-operator) sets it out, and the `gh api` call that reads the pull request template (the `Accept: application/vnd.github.raw+json` header) and `gh pr create --body-file -`.

`rl-operator` cannot read the operator's home folder, so the clone, `git`, `kubectl` and `argocd` stay in the operator's own terminal, and only values that are not secret, such as a branch name, are typed across into the second terminal. That terminal is opened, signed in and signed out with these steps; nothing is stored between jobs. No block in that terminal is logged: a log written there lands in `/home/rl-operator` (mode `0750`), which the agent's account cannot read, so each block there runs without the logging wrapper, and the operator reports its result, or the **Expected** line seen, in the reply. PENDING: whether and how these blocks are logged is agent merge gate decision 27, pending the operator ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), written there as "Decision 3 of 3: how blocks run in the `rl-operator` terminal are logged and checked"); until it is answered, this is the interim.

1. **Open a terminal as `rl-operator`,** in a new terminal window, in a block of its own and not logged, since `sudo` asks first for a touch of a YubiKey (`Please touch the device.`) and then for the workstation login password (`[sudo] password for <user>:`), from the Bitwarden item `rl-onprem-ws01 - login`, in that order as checked on the machine on 2026-12-31 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), agent merge gate spec, from `/etc/pam.d/sudo-i`):

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** `Please touch the device.` (touch the YubiKey), then `[sudo] password for <user>:`, then the prompt changes to `rl-operator@` and the workstation's host name.

2. **Check the terminal** (read-only; not logged):

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login`. If `gh` reports a sign-in, an earlier job was not signed out: carry out steps 5 and 6 first.

3. **Sign `gh` in as the operator,** with its minimum scopes, `repo`, `read:org` and `gist`, which this runbook's jobs need and no more:

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
    ```

    The block is its own and not logged: `gh` waits for Enter, and under the logging wrapper's `tee` it does not wait. `gh` prints `! First copy your one-time code: XXXX-XXXX` (eight characters with a hyphen in the middle, which expire after 15 minutes: "The default is 900 seconds or 15 minutes", GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps)) and `Press Enter to open github.com/login/device in your browser...`; press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, signed in on `https://github.com` as the operator's personal GitHub account, open `https://github.com/login/device`, enter the code, and authorize **GitHub CLI**: GitHub's device flow names no buttons, so the button is **Not documented**; it is the one on the page that names **GitHub CLI** and grants it access, not the one that cancels (check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** the terminal prints `✓ Authentication complete.`, `- gh config set -h github.com git_protocol ssh`, `✓ Configured git protocol`, `! Authentication credentials saved in plain text` (the sign that `gh` used its file store, `~/.config/gh/hosts.yml`, rather than a keyring) and `✓ Logged in as` the operator's login (these lines are on screen; not in the manual). If the code expires before it is entered, press Ctrl+C and run the block again. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (a brief not yet in a spec).

4. **Check the sign-in** (not logged); the file's contents are never shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    stat -c '%U %a %n' ~/.config/gh/hosts.yml
    ```

    **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)`, with the scopes asked for; `rl-operator 600 /home/rl-operator/.config/gh/hosts.yml`. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (a brief not yet in a spec).

5. **Sign out** once the job is done (not logged); this revokes the token on GitHub. The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` (each host's accounts, with their `login` and `active` fields), not from a call to the API:

    ```bash
    gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login. If the command exits with an error instead, the token was not revoked and is still stored: check the network and run the block again; never use `--no-revoke`, and do not type `exit` until this step succeeds. If `gh` says no account was given (the login came back empty), read the login with `gh auth status` and type it in: `gh auth logout --hostname github.com --user <login>`. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (a brief not yet in a spec).

6. **Check that nothing is stored** (not logged); no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` and `hosts.yml: no token`. If a token is left, run step 5 again. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (a brief not yet in a spec). Then type `exit`. **Expected:** the prompt returns to the operator's own account.

### Fix 1: revert in Git and sync (Argo CD can sync)

1. **Revert the change** in `russetleaf-gitops`: a revert of the commit found in Checks, step 2, through a pull request as an emergency change ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)), merged in the browser once its checks pass. The blocks are those of the [CoreDNS rollback runbook](rollback-coredns.md#fix-1-revert-in-git-and-sync-names-still-resolve)'s Fix 1, step 1, with Cilium's paths. First, read-only, the clone's state:

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short --untracked-files=no
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`: the commit-signing key is loaded in the SSH agent (commits are signed with the key file `~/.ssh/id_ed25519_russetleaf_git_signing` through `ssh-agent`, not with a YubiKey; [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5, which gives the key's comment, `<hostname> russetleaf git signing`). If `status` prints anything, someone has work in progress in the clone: stop and use a separate clone. If the count is `0`, load the key with the next block, on its own and not logged, since `ssh-add` prompts; the prompt is `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`, and the answer is the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`. Then bring `main` up to date and list the newest commits that touched Cilium; this changes nothing in the cluster or on GitHub. `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    git switch main && git pull --ff-only
    git log -5 --format='%h %s' -- platform/cilium bootstrap/onprem/cilium.yaml | cat -n
    ```

    **Expected:** `Already up to date.` or a fast-forward, then up to five commits, numbered from 1 (the newest). Find the broken one, the commit Checks, step 2, found (usually `1`). Then enter its number, in a block of its own, not logged, since `read` waits for the answer and the next pasted line would become it; the prompt is `Number of the broken commit (1-5):`, and the answer is the number from the list, typed:

    ```bash
    read -r -p 'Number of the broken commit (1-5): ' n && printf '%s\n' "${n}" >/dev/shm/rl-cilium-revert-n
    ```

    **Expected:** no output. Then show the chosen commit, read-only, reading the number back from `/dev/shm`:

    ```bash
    n="$(cat /dev/shm/rl-cilium-revert-n 2>/dev/null)"
    if [[ "${n}" =~ ^[1-5]$ ]]; then git -C ~/GitHub/russetleaf-gitops log -1 --skip=$((n - 1)) --format='%h %s' -- platform/cilium bootstrap/onprem/cilium.yaml; else echo "number: ${n:-NONE}, not 1 to 5"; fi
    ```

    **Expected:** the chosen commit's one-line summary; nothing is created yet. If it is not the broken commit, or the line says `not 1 to 5`, enter the number again (the `read` block) and show it again.

    Then create the revert. The block reads the number back from `/dev/shm`, since a logged block's variables do not reach the next one, and creates nothing unless the number is 1 to 5 and names a commit. The revert commit is signed through the SSH agent with no prompt (the signing key loaded above); only the push asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for _ in 1; do
      n="$(cat /dev/shm/rl-cilium-revert-n 2>/dev/null)"
      [[ "${n}" =~ ^[1-5]$ ]] || { echo "number: ${n:-NONE}, not 1 to 5: nothing created"; break; }
      bad="$(git log -1 --skip=$((n - 1)) --format=%H -- platform/cilium bootstrap/onprem/cilium.yaml)"
      [ -n "${bad}" ] || { echo "no commit at number ${n}: nothing created"; break; }
      git log -1 --oneline "${bad}"
      git switch -c "pm-revert-cilium-${bad:0:7}" &&
        git revert --no-edit "${bad}" &&
        git push -u origin "pm-revert-cilium-${bad:0:7}"
    done
    rm -f /dev/shm/rl-cilium-revert-n
    ```

    **Expected:** the chosen commit's one-line summary; `Switched to a new branch 'pm-revert-cilium-<short-sha>'`; a commit whose message starts with `Revert`; the push ending `set up to track 'origin/pm-revert-cilium-<short-sha>'`. If the summary is not the broken commit, stop, and undo the branch (the push asks for a touch of the YubiKey):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    short="$(git branch --show-current | sed -n 's/^pm-revert-cilium-//p')"
    if [ -n "${short}" ]; then
      git switch main
      git branch -D "pm-revert-cilium-${short}"
      git push origin --delete "pm-revert-cilium-${short}"
    else
      echo "not on a pm-revert-cilium branch: nothing undone"
    fi
    ```

    **Expected:** `Switched to branch 'main'`, `Deleted branch pm-revert-cilium-<short-sha>`, and the remote branch deleted. Then go back to the list above, enter the right number, and create the revert again.

    Then open the pull request, from the `rl-operator` terminal ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator)). First, in the operator's own terminal, read-only, the branch's name:

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    ```

    **Expected:** `pm-revert-cilium-<short-sha>`. Then open the `rl-operator` terminal and sign in, by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator). In that terminal, type the branch's name as shown, at the prompt `Branch of the revert:`, in a block of its own and not logged, since `read` waits for the answer:

    ```bash
    read -r -p 'Branch of the revert: ' br
    ```

    **Expected:** the prompt, then the shell prompt again. Then, in the same terminal (not logged), save it to a file, so later blocks read it back:

    ```bash
    printf '%s\n' "${br}" > ~/rl-revert-branch
    ```

    **Expected:** no output. Then, in the same terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply), open the pull request with the body of the repository's template, read from GitHub, since `rl-operator` cannot read the operator's clone; the block creates nothing unless the branch typed is `pm-revert-cilium-` followed by seven hexadecimal characters:

    ```bash
    br="$(cat ~/rl-revert-branch 2>/dev/null)"
    if printf '%s\n' "${br}" | grep -qxE 'pm-revert-cilium-[0-9a-f]{7}'; then
      gh api repos/russetleaf/russetleaf-gitops/contents/.github/pull_request_template.md -H 'Accept: application/vnd.github.raw+json' \
        | gh pr create -R russetleaf/russetleaf-gitops --base main --head "${br}" --title "Revert the Cilium change ${br#pm-revert-cilium-} (emergency change)" --body-file -
    else
      echo "branch: ${br:-NONE}, not a pm-revert-cilium branch: stop"
    fi
    ```

    **Expected:** the pull request's address, `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`. Fill in the pull request's body on GitHub now (the Change section for an emergency change): open that address, signed in on `https://github.com` as the operator's personal GitHub account; on the **Conversation** tab, the body is the pull request's first comment; in the upper-right corner of that comment, select the horizontal kebab icon (**Show options**), then **Edit**; fill in the Change section; then select **Update comment** at the bottom of the comment. GitHub documents these controls for editing a comment ([managing disruptive comments](https://docs.github.com/en/communities/moderating-comments-and-conversations/managing-disruptive-comments), "Redacting sensitive information"), not for a pull request's description as such, so for the description they are **Not documented**: recognize the menu as the icon at the top right of the first comment, the one that opens **Edit**, and the save button as the one at the bottom of the edit box that saves the text (on the comment page, **Update comment**). **Expected:** the first comment shows the filled Change section. Then, in the same terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply), wait for its checks:

    ```bash
    br="$(cat ~/rl-revert-branch)"
    for _ in $(seq 1 30); do
      [ -n "$(gh pr checks "${br}" -R russetleaf/russetleaf-gitops --json name --jq '.[].name' 2>/dev/null)" ] && break
      sleep 10
    done
    gh pr checks "${br}" -R russetleaf/russetleaf-gitops --watch && gh pr view "${br}" -R russetleaf/russetleaf-gitops --json url --jq .url
    ```

    **Expected:** the checks appear within five minutes (the loop waits for them to register, since `gh pr checks` run at once may find none yet), then every check `pass`, then the pull request's address. If a check fails, do not merge: fix the cause before running the block again. The merge is a production change, so it is made in the browser ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md); [merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)): open that address, signed in on `https://github.com` as the operator's personal GitHub account; scroll down to the bottom of the pull request; click the merge dropdown, select **Squash and merge**, click **Squash and merge**, accept the default commit message, and click **Confirm squash and merge**. **Expected:** the pull request shows **Merged**; the repository deletes the merged branch on GitHub itself (`deleteBranchOnMerge`, set in the [GitHub organization setup guide](../phase-1-russetleaf-dev/setup/github-organization.md)'s Part 8). Then, in the `rl-operator` terminal (not logged), remove the branch file and sign out, by steps 5 and 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator):

    ```bash
    rm -f ~/rl-revert-branch
    ```

    **Expected:** no output. Then, in the operator's own terminal, bring `main` up to date; `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    git -C ~/GitHub/russetleaf-gitops switch main && git -C ~/GitHub/russetleaf-gitops pull --ff-only
    ```

    **Expected:** `Switched to branch 'main'`, then `main` fast-forwarded to the squashed revert; the local branch `pm-revert-cilium-…` stays and does no harm.

2. **Sync Cilium by hand** once the revert is on `main`, after refreshing so Argo CD sees it:

    ```bash
    argocd app get cilium --core --hard-refresh
    argocd app sync cilium --core --timeout 300
    kubectl -n kube-system rollout status ds/cilium --timeout=300s
    ```

    **Expected:** `Phase: Succeeded`, the rollout status reporting that the DaemonSet `cilium` `successfully rolled out`, and the `cilium` Application `Synced` and `Healthy`. If the refresh or the sync fails because Argo CD cannot reach Git or its own components, use Fix 2.

3. **Check** with [Checks after a fix](#checks-after-a-fix).

### Fix 2: roll back Cilium's workloads from the workstation (Argo CD cannot sync)

1. **Roll back the DaemonSet** to its previous revision ([Cilium's upgrade guide](https://docs.cilium.io/en/stable/operations/upgrade/)):

    ```bash
    kubectl -n kube-system rollout undo daemonset/cilium
    kubectl -n kube-system rollout status ds/cilium --timeout=300s
    ```

    **Expected:** `daemonset.apps/cilium rolled back`, then the rollout status reporting that the DaemonSet `cilium` `successfully rolled out`. This reverts only the workloads' pod templates, not ConfigMaps such as `cilium-config`. A broken value in `cilium-config` stays until Fix 1 applies the reverted values.

2. **The operator's Deployment, only if the change touched it.** First, read-only, its state and revisions:

    ```bash
    kubectl -n kube-system get deployment cilium-operator
    kubectl -n kube-system rollout history deployment/cilium-operator
    ```

    **Expected:** the Deployment with its `READY` count, then its revisions. Roll it back only if the broken change touched it: its newest revision dates from the broken sync (Checks, step 2, listed its revisions before the change), or it is not fully `READY`. Otherwise leave it, since an undo would move it to an older revision the change never replaced. To roll it back:

    ```bash
    kubectl -n kube-system rollout undo deployment/cilium-operator
    kubectl -n kube-system rollout status deployment/cilium-operator --timeout=300s
    ```

    **Expected:** `deployment.apps/cilium-operator rolled back`, then the rollout status reporting that the Deployment `cilium-operator` `successfully rolled out`.

3. **Revert in Git:** run every block of Fix 1, step 1, in order (the read-only check of the clone, the signing key, the list of commits, the number, the summary, the revert, the pull request and the merge, with the undo block only if the summary is wrong), with the same **Expected**, so that Argo CD does not apply the broken change again. Until the merge, the `cilium` Application shows `OutOfSync`, which is expected.
4. **Sync once Argo CD works again,** so the ConfigMaps match the reverted values too:

    ```bash
    argocd app get cilium --core --hard-refresh
    argocd app sync cilium --core --timeout 300
    kubectl -n kube-system rollout status ds/cilium --timeout=300s
    ```

    **Expected:** `Phase: Succeeded`; the DaemonSet `cilium` `successfully rolled out`; the Application `Synced` and `Healthy`.
5. **Check** with [Checks after a fix](#checks-after-a-fix).

### Checks after a fix

1. **The nodes and Cilium,** the commands of Checks, step 1:

    ```bash
    kubectl get nodes
    kubectl -n kube-system get pods -l k8s-app=cilium -o wide
    kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status | grep -E 'KubeProxyReplacement|Encryption|Cluster health'
    ```

    **Expected:** the three nodes `Ready`; one `cilium` pod per node, `Running` and `Ready`; `Cluster health:` `3/3 reachable`.

2. **The cluster recovers,** and the kubeconfig's namespace is restored, since Checks, step 2, changed it:

    ```bash
    kubectl -n argocd get applications
    kubectl config set-context --current --namespace=default
    ```

    **Expected:** every Application `Synced` and `Healthy` (an Application left `OutOfSync` by the incident syncs by hand); `Context "admin@rl-onprem" modified.` (use the namespace noted in Checks, step 2, if it was not `default`); the alerts in [Symptoms](#symptoms) resolve.

## Escalation

If neither fix brings the nodes back to `Ready`: declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)). The last resort is applying the previous Cilium version's manifests directly from the workstation (`helm template` of the previous chart version with the previous values, then `kubectl apply --server-side --force-conflicts`), which has **not** been rehearsed; beyond that, rebuilding the cluster ([disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)).

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [Step 3.1 spec](../specs/phase-1/3.1-gitops-argocd.md): the `cilium` Application, and the rehearsal of both fixes

## References

- Argo CD: ["FAQ"](https://argo-cd.readthedocs.io/en/stable/faq/) (Helm used only as a template mechanism), checked 2026-12-15
- Argo CD: ["Helm"](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/), checked 2026-12-15
- Cilium: ["Upgrade Guide"](https://docs.cilium.io/en/stable/operations/upgrade/) (`kubectl rollout undo daemonset/cilium`), checked 2026-12-15
- GitHub: ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) (**Squash and merge**, **Confirm squash and merge**) and ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) (the device flow, `https://github.com/login/device`); GitHub CLI: ["gh auth login"](https://cli.github.com/manual/gh_auth_login) (`--web`, the minimum scopes) and ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) (revocation by default, `--no-revoke`), as the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#references) cites them, checked 2026-12-30; GitHub: the device flow's `expires_in` ("The default is 900 seconds or 15 minutes.") in ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) and the comment's **Show options** menu, **Edit** and **Update comment** in ["Managing disruptive comments"](https://docs.github.com/en/communities/moderating-comments-and-conversations/managing-disruptive-comments); GitHub CLI: ["gh auth status"](https://cli.github.com/manual/gh_auth_status) (`--json hosts`, `--active`, `--hostname`) and its source, [`pkg/cmd/auth/status/status.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/auth/status/status.go) (the `hosts` object, keyed by host, each account with `login` and `active`), checked 2026-12-31; `gh api` with the `Accept: application/vnd.github.raw+json` header and `gh pr create --body-file -` are not yet checked (the verifier reads them before this runbook is used)
