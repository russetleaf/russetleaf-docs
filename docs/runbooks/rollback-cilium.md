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

### Fix 1: revert in Git and sync (Argo CD can sync)

1. **Revert the change** in `russetleaf-gitops`: a revert of the commit found in Checks, step 2, through a pull request as an emergency change ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)), merged once its checks pass. The blocks are those of the [CoreDNS rollback runbook](rollback-coredns.md#fix-1-revert-in-git-and-sync-names-still-resolve)'s Fix 1, step 1, with Cilium's paths. First, read-only, the clone's state:

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --porcelain
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`: the commit-signing key is loaded in the SSH agent (commits are signed with the key file `~/.ssh/id_ed25519_russetleaf_git_signing` through `ssh-agent`, not with a YubiKey; [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5, which gives the key's comment, `<hostname> russetleaf git signing`). If `status` prints anything, someone has work in progress in the clone: change nothing, stop and reply `check` in the session. If the count is `0`, load the key with the next block, on its own and not logged, since `ssh-add` prompts; the prompt is `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`, and the answer is the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`. The next blocks switch branches and pull, so they run only in a clone with no one else's work in it: if the `status` check above printed anything, stop and reply `check` in the session, as that check says. Then bring `main` up to date and list the newest commits that touched Cilium; this changes nothing in the cluster or on GitHub. `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    git switch main && git pull --ff-only
    git log -5 --format='%h %s' -- platform/cilium bootstrap/onprem/cilium.yaml | cat -n
    ```

    **Expected:** `Already up to date.` or a fast-forward, then up to five commits, numbered from 1 (the newest). Find the broken one, the commit Checks, step 2, found (usually `1`). Then enter its number, in a block of its own, not logged, since `read` waits for the answer and the next pasted line would become it; the prompt is `Number of the broken commit (1-5):`, and the answer is the number from the list, typed:

    ```bash
    read -r -p 'Number of the broken commit (1-5): ' n
    ```

    **Expected:** the prompt, then the shell prompt again. Then keep the number in memory (`/dev/shm/rl-cilium-revert-n`) and show the chosen commit, read-only, reading the number back from `/dev/shm`:

    ```bash
    printf '%s\n' "${n}" >/dev/shm/rl-cilium-revert-n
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
        git push -u origin "pm-revert-cilium-${bad:0:7}" &&
        rm -f /dev/shm/rl-cilium-revert-n
    done
    ```

    **Expected:** the chosen commit's one-line summary; `Switched to a new branch 'pm-revert-cilium-<short-sha>'`; a commit whose message starts with `Revert`; the push ending `set up to track 'origin/pm-revert-cilium-<short-sha>'`. The number's file in `/dev/shm` is deleted only once the push succeeds. If the push fails (refused, or the SSH connection closed), the branch and its revert commit exist locally and the file is kept: push the existing branch again, which asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    br="$(git branch --show-current)"
    case "${br}" in
      pm-revert-cilium-*) git push -u origin "${br}" && rm -f /dev/shm/rl-cilium-revert-n ;;
      *) echo "not on a pm-revert-cilium branch (${br}): stop" ;;
    esac
    ```

    **Expected:** the push ending `set up to track 'origin/pm-revert-cilium-<short-sha>'`. If the summary is not the broken commit, stop, and undo the branch (the push asks for a touch of the YubiKey):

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

    Then open the pull request and merge it in the browser: the operator keeps no `gh` sign-in, and production merges are made on `https://github.com` in the browser, behind the operator's security-key sign-in ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D). First, read-only, the address of the pull request form, built from the branch's name:

    ```bash
    br="$(git -C ~/GitHub/russetleaf-gitops branch --show-current)"
    case "${br}" in
      pm-revert-cilium-*) echo "https://github.com/russetleaf/russetleaf-gitops/compare/main...${br}?quick_pull=1" ;;
      *) echo "not on a pm-revert-cilium branch (${br}): stop" ;;
    esac
    ```

    **Expected:** one address, `https://github.com/russetleaf/russetleaf-gitops/compare/main...pm-revert-cilium-<short-sha>?quick_pull=1` (`quick_pull=1` opens the form directly, as GitHub's [using query parameters to create a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/using-query-parameters-to-create-a-pull-request) shows). If it prints `not on a pm-revert-cilium branch`, stop: the revert was not created.

    Then, before the form is opened, the incident thread's link (an emergency change links the incident thread, [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)), in this order, since copying the link replaces the clipboard: paste this block first, in a block of its own and not logged, since `read` waits for the answer; then, in Slack, hover over the thread's first message in `#rl-critical`, click the three dots icon, then **Copy link** ([Slack's help article "Forward messages in Slack"](https://slack.com/help/articles/203274767)); then paste the link at the prompt `Link to the incident thread in #rl-critical:` and press Enter:

    ```bash
    read -r -p 'Link to the incident thread in #rl-critical: ' link
    ```

    **Expected:** the prompt, then, after the link is pasted and Enter pressed, the shell prompt again. Then show the link in the same terminal, to copy from there once the body is in the description box:

    ```bash
    printf 'incident thread: %s\n' "${link}"
    ```

    **Expected:** `incident thread:` and one `https://` address; if it is empty, run the `read` block again. Then, in the browser ([creating a pull request](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request), [merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)):

    1. **Open the form:** open the address the block printed, signed in on `https://github.com` as the operator's personal GitHub account. If GitHub asks to sign in, its sign-in page asks, in order, for **Username or email address** (the account's username, from the Bitwarden item `GitHub personal - operator login`) and **Password** (from the same item), then **Sign in**, then a touch of the YubiKey (no PIN). The link the revert block's `git push` printed after `Create a pull request for 'pm-revert-cilium-<short-sha>' on GitHub by visiting:` (`https://github.com/russetleaf/russetleaf-gitops/pull/new/<branch>`) also opens the form, against the repository's default branch, `main`, and may be used instead; the address the block printed stays the main path, since it names `main` itself. **Expected:** the form to open a pull request, with the **base** branch `main` and the **compare** branch `pm-revert-cilium-<short-sha>` (the two branch menus GitHub's page names), a title field, and the description box holding the repository's template (GitHub: "project contributors will automatically see the template's contents in the pull request body", [GitHub's page on creating a pull request template](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository)).
    2. **Type the title and the body:** in the title field, type `Revert the Cilium change <short-sha> (emergency change)`, with the short hash from the branch's name. In the description box, select all of the template's text and replace it with the body below, typed or copied from this page; then put the short hash in place of `<short-sha>`, and the link the terminal showed, copied from the terminal, in place of `<incident-thread-link>`. The body holds no secret, and nothing else is added to it:

        ```text
        ## Summary

        Reverts the Cilium change <short-sha>, which broke the cluster's network (runbook rollback-cilium, Fix 1).

        ## Links

        - **Issue:** none (the incident thread is linked under Type)
        - **Spec:** https://docs.russetleaf.dev/specs/phase-1/3.1-gitops-argocd/

        ## Change

        For a production change ([ADR 1063](https://docs.russetleaf.dev/phase-1-russetleaf-dev/adr/1063-change-management/)).

        - **Type:** emergency (incident thread: <incident-thread-link>)
        - **Risk:** high: it touches Cilium
        - **Impact:** restores Cilium's chart and values as they were before the reverted commit, once the `cilium` Application is synced by hand
        - **Tested:** the required checks; no rehearsal, as an emergency change
        - **Rollback:** revert this pull request; minutes
        - **Window:** when merged (emergency change)
        - **Verified:** added as a comment after the merge

        ## Checklist

        Tick each item, or leave it empty and say why under it.

        - [x] **Docs updated, or not needed:** not needed for a revert
        - [x] **Decisions recorded,** or none made: none
        - [x] **Deferred work recorded,** or none: none
        - [ ] **Checks pass locally:** `pre-commit run --all-files` and markdownlint

          Not run for an emergency revert; CI runs the same checks.
        ```

        **Expected:** the title field holds the title, and the description box holds the body, with no `<short-sha>` or `<incident-thread-link>` left in it.
    3. **Create it:** click **Create pull request** (GitHub's documentation writes it Create Pull Request), not **Create draft pull request** in the button's drop-down (written Create Draft Pull Request there). **Expected:** the pull request's page opens, at `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with the pull request open and its checks starting at the bottom of the page.
    4. **Wait for the checks:** on that page, scroll down to the bottom of the pull request and watch the list of checks. **Expected:** within about five minutes every check is listed, then each shows a green check. The `merge-gate` row (`merge-gate / merge-gate`) passes by itself, as the operator's own change ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 8, answered A); no approval is needed, and GitHub does not let an author approve their own pull request. If it fails, check that the branch does not start with `agent/`, and see the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#if-something-goes-wrong)'s troubleshooting. If another check fails, nothing is merged: fix the cause on the same branch, push it, and wait for the checks again.
    5. **Merge it,** once every check is green, on the same page: scroll down to the bottom of the pull request; click the merge dropdown, select **Squash and merge**, click **Squash and merge**; type a commit message or accept the default message if prompted; if the account has more than one email address associated with it (GitHub's merging page: "the email selector is only shown if you are the pull request author" and "you have more than one email address associated with your account"), click the email address drop-down menu and select the address to use as the Git author email address; then click **Confirm squash and merge**. **Expected:** the pull request shows **Merged**, and the page also shows the text Pull request successfully merged and closed (an on-screen check, recorded from the screen, not GitHub's documented words). The repository setting **Automatically delete head branches** (`deleteBranchOnMerge`, set in the [GitHub organization setup guide](../phase-1-russetleaf-dev/setup/github-organization.md)'s Part 8) deletes the branch on merge unless a rule protects `pm-*` branches, and one does: the ruleset `agent-branches` (`russetleaf-infra`, `envs/github/rulesets.tf`) covers every branch but `agent/**/*` and the default branch, and restricts their creation, update and deletion, with the operator (the organization's owner) and the App `russetleaf-renovate` as its only bypass actors; GitHub's documentation does not say which actor the automatic deletion runs as, which the [agent push credential spec](../specs/phase-1/agent-push-credential.md)'s checks are still to settle. So if the page then offers **Delete branch**, click it (the operator bypasses the ruleset); **Expected:** the branch shown as deleted.

    Then bring the clone's `main` up to date. The block switches branches and pulls, so it first shows the clone's branch and state, and switches and pulls only if the clone holds no changes; `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --porcelain
    cd ~/GitHub/russetleaf-gitops
    if [ -z "$(git status --porcelain)" ]; then
      git switch main && git pull --ff-only && git log -1 --format='%h %s'
    else
      echo "the clone has changes: nothing switched or pulled"
    fi
    ```

    **Expected:** `pm-revert-cilium-<short-sha>` and no `status` output; then `Switched to branch 'main'` (or `Already on 'main'`, if the clone was already on `main`); `main` fast-forwarded; the newest commit is the squashed revert, whose subject is the pull request's title (GitHub usually adds ` (#<n>)`). The local branch `pm-revert-cilium-…` stays and does no harm. If it prints `the clone has changes: nothing switched or pulled`, someone has work in progress in the clone: change nothing, stop and reply `check` in the session.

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

3. **Revert in Git:** run every block of Fix 1, step 1, in order (the read-only check of the clone, the signing key, the list of commits, the number, the summary, the revert, the pull request's address, the incident thread's link, the pull request opened and merged in the browser, and the update of `main`, with the undo block only if the summary is wrong), with the same **Expected**, so that Argo CD does not apply the broken change again. Until the merge, the `cilium` Application shows `OutOfSync`, which is expected.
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
- GitHub: ["Creating a pull request template for your repository"](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository) (the template in the pull request's body: "project contributors will automatically see the template's contents in the pull request body"), checked 2027-01-01
- GitHub: ["Creating a pull request"](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request) (**base**, **compare**, **Create pull request**), checked 2026-12-31
- GitHub: ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) (**Squash and merge**, **Confirm squash and merge**), checked 2026-12-31
- GitHub: ["Using query parameters to create a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/using-query-parameters-to-create-a-pull-request) (the compare address with `quick_pull=1`), checked 2026-12-31
