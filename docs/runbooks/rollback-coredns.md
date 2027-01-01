# Runbook: roll back a broken CoreDNS change

> [!WARNING]
> **Drafted on 2026-12-27 and not yet rehearsed.** The commands come from Kubernetes', CoreDNS's, Argo CD's and Sidero Labs' documentation, checked on the dates in [References](#references), and from the CoreDNS manifests in `russetleaf-gitops` (`platform/coredns`, step 4.5), but none has been run against a cluster for this runbook. The [rehearsal](#rehearsal) runs every fix in a local Talos-in-Docker cluster first; until then, the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

> [!NOTE]
> **Two points pending the operator's decision:** (1) the test pod in Checks, step 3, and in Checks after a fix runs in a temporary namespace `dns-test`, while the [naming standard](../standards/naming.md)'s rule puts a pod that tests a component in that component's namespace (here `kube-system`), and it carries only the `app.kubernetes.io/name` label, while Kyverno (step 6.1) requires `app.kubernetes.io/part-of` and `env` as well; (2) the [runbook index](../runbooks.md) links this file while its status is **Planned**, although the index says Planned runbooks appear as plain paths, and `AGENTS.md` says an existing file is linked.

## Summary

Use this runbook when a change to CoreDNS, the cluster's DNS server, breaks name resolution after it was synced: a new image, a change to its Deployment, or a change to its configuration, the Corefile, in `russetleaf-gitops` (`platform/coredns/base/`). It also covers CoreDNS's objects deleted or replaced by a `talosctl upgrade-k8s`.

CoreDNS runs from the Argo CD Application `coredns`, in `kube-system`, from `platform/coredns/overlays/onprem` (step 4.5, decision log 2026-12-27). Talos deploys its own CoreDNS only during a fresh bootstrap, and `envs/onprem` in `russetleaf-infra` turns it off afterwards (`KubeCoreDNSConfig` `enabled = var.bootstrap_inline_manifests`). The objects:

| Object | Name | Settings that matter here |
|---|---|---|
| ConfigMap | `coredns` | The Corefile, with the `reload` plugin, so a change reaches the running pods without a restart |
| Deployment | `coredns` | Three replicas; required pod anti-affinity on `kubernetes.io/hostname`, so one pod per node; rolling update with `maxSurge: 0` and `maxUnavailable: 1` |
| PodDisruptionBudget | `coredns` | `maxUnavailable: 1`, `unhealthyPodEvictionPolicy: AlwaysAllow` |
| Service | `kube-dns` | `10.96.0.10`, the address every pod's resolver uses |
| ServiceAccount | `coredns` | The pods' identity |
| ClusterRole and ClusterRoleBinding | `system:coredns` | Read access for the `kubernetes` plugin (Services, EndpointSlices, Pods, Namespaces) |

The Application `coredns` syncs only by hand, like Cilium's, and has no resources finalizer, so deleting it leaves CoreDNS running ([ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md)). Argo CD needs cluster DNS itself: its repo server resolves `github.com` to fetch the commit that reverts a change, and its components find each other by Service name (the application controller's default repo server address is `argocd-repo-server:8081`). With every CoreDNS pod failing, Argo CD cannot sync anything, so the revert in Git (Fix 1) works only while at least one CoreDNS pod still answers correctly. Otherwise the way back is from the workstation (Fix 2): the Kubernetes API server runs on the nodes' host network and the kubeconfig names it by address, so `kubectl` works without cluster DNS.

There are three ways back, in order:

1. **Fix 1:** a revert in Git, synced by Argo CD, when names still resolve.
2. **Fix 2:** from the workstation, `kubectl rollout undo` for a change to the pod template, and the last good commit's manifests applied directly for anything else (the Corefile, a deleted object).
3. **Fix 3:** Talos's own CoreDNS turned back on, as a last resort.

## Symptoms

- Pods logging name-resolution failures (`no such host`, `Temporary failure in name resolution`, `SERVFAIL`), for cluster names (`mariadb.<namespace>.svc`), for outside names (`github.com`), or both.
- After a sync of the `coredns` Application: CoreDNS pods in `CrashLoopBackOff`, not `Ready`, or `Pending`, or a rollout that stops with one new pod and two old ones.
- Alerts, any of these:
    - `KubePodCrashLooping`, `KubeDeploymentReplicasMismatch` or `KubeDeploymentRolloutStuck` for `kube-system/coredns`, from `kube-prometheus-stack`'s default rules (step 4.4);
    - `HubbleDNSErrors`, from step 6.3, when Hubble's DNS metrics exist;
    - `ArgoCDAppOutOfSync` for `coredns`, or Applications failing to sync with errors that name `github.com` or `argocd-repo-server`;
    - the outside checks: the site down (Better Stack's check of `https://russetleaf.dev`), or the healthchecks.io check `rl-onprem alertmanager` going silent in `#rl-critical`.
- **Few or no Slack alerts:** Alertmanager resolves Slack's and healthchecks.io's addresses through CoreDNS, so with DNS fully down the cluster's own alerts stop arriving, and the outside checks are the first sign.

## Impact

Every pod that looks up a name depends on CoreDNS: WordPress reaching MariaDB and Valkey, Argo CD reaching GitHub and its own components, Alertmanager reaching Slack, External Secrets reaching AWS, cert-manager reaching its ACME server, and `cloudflared` reconnecting to Cloudflare. Connections already open keep working until they close.

How much breaks depends on the change:

- **A new image or pod template that fails:** the rolling update stops after the first new pod, which never becomes `Ready` and so receives no queries; the two old pods keep serving. Little or no impact, but the cluster runs with two DNS pods instead of three.
- **A Corefile that is valid but wrong** (a wrong `forward` address, a missing plugin): the `reload` plugin loads it into all three pods within about two minutes, with no rollout to stop it, since a ConfigMap change does not change the pod template. Every query is affected.
- **A Corefile that does not parse:** the `reload` plugin keeps the old configuration ("CoreDNS will continue to run the old config and an error message will be printed to the log"), so nothing breaks until a pod restarts; each restarted pod then fails. A latent fault: the next node restart or rollout turns it into an outage, one pod at a time.
- **A Corefile that parses but whose new listener fails** (for example `health` or `prometheus` moved to a port already in use): the `reload` plugin aborts and keeps the old process, but CoreDNS's page notes that the old listener is already closed, so "the health endpoint is broken"; the liveness probe on `/health` (port 8080) then restarts the pods, and each restarted pod reads the new Corefile. Treat it as the Corefile case above.
- **CoreDNS's objects deleted** (pruned by a `talosctl upgrade-k8s`): no DNS at all.

After step 4.7, `kubectl` signs in through Dex at `https://login.russetleaf.dev`, which depends on the cluster's own DNS through Cloudflare Tunnel; a token already cached keeps working until it expires (within the hour). If sign-in fails, use the break-glass admin kubeconfig as the [lost-access runbook](lost-access.md) sets out (planned, step 4.7).

## Checks

From the workstation, with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`):

1. **CoreDNS's pods and objects:** how many pods run, on which nodes, and what the logs say:

    ```bash
    kubectl -n kube-system get deployment,pdb coredns
    kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide
    kubectl -n kube-system get endpointslice -l kubernetes.io/service-name=kube-dns
    kubectl -n kube-system logs -l k8s-app=kube-dns --tail=30 --prefix
    ```

    **Expected:** the Deployment `3/3`, three pods `Running` and `Ready`, one on each of `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`, three endpoint addresses, and `ALLOWED DISRUPTIONS` `1`. A `NotFound` for the Deployment means its objects were deleted: go to Fix 2, step 2. Log lines from `plugin/reload` report a Corefile that failed to load; lines from `plugin/errors` report failing queries.

2. **What changed:** the last syncs of the `coredns` Application, the commits they applied, and the Deployment's revisions:

    ```bash
    kubectl config view --minify -o jsonpath='{..namespace}'; echo
    kubectl config set-context --current --namespace=argocd
    argocd app history coredns --core
    git -C ~/GitHub/russetleaf-gitops log --oneline -5 -- platform/coredns bootstrap/onprem/coredns.yaml
    kubectl -n kube-system rollout history deployment/coredns
    ```

    **Expected:** the current namespace first (note it: `set-context` changes the kubeconfig itself, not only this terminal, and [Checks after a fix](#checks-after-a-fix) restores it); `Context "admin@rl-onprem" modified.`; the Application's sync history; the last commits that touched CoreDNS; the Deployment's revisions. Note the commit that broke CoreDNS; the fixes below read it into a variable by command, and take the commit before it as the last good one. A change to the image or to `base/deployment.yaml`'s pod template appears as a new Deployment revision; a change to `base/configmap.yaml` does not.

3. **Whether names resolve,** from a test pod in a temporary namespace, created and deleted in this step (the [naming standard](../standards/naming.md)'s rule for temporary test pods). The image is the one Kubernetes' DNS debugging guide uses; the pod runs under the restricted Pod Security profile:

    ```bash
    kubectl create namespace dns-test
    kubectl -n dns-test apply -f - <<'EOF'
    apiVersion: v1
    kind: Pod
    metadata:
      name: dns-test
      labels:
        app.kubernetes.io/name: dns-test
    spec:
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: dns-test
          image: registry.k8s.io/e2e-test-images/agnhost:2.39
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
    EOF
    kubectl -n dns-test wait --for=condition=Ready pod/dns-test --timeout=120s
    kubectl -n dns-test exec dns-test -- nslookup kubernetes.default.svc.cluster.local
    kubectl -n dns-test exec dns-test -- nslookup github.com
    for ip in $(kubectl -n kube-system get pods -l k8s-app=kube-dns -o jsonpath='{.items[*].status.podIP}'); do
      echo "CoreDNS pod ${ip}:"
      kubectl -n dns-test exec dns-test -- nslookup kubernetes.default.svc.cluster.local "${ip}"
    done
    kubectl delete namespace dns-test
    ```

    **Expected:** `namespace/dns-test created`, `pod/dns-test created` and `condition met`; each lookup through the Service shows `Server:` with `10.96.0.10` and `Address: 10.96.0.10#53` (the test image's `nslookup` comes from the BIND tools, so its output differs from the sample in Kubernetes' guide); `kubernetes.default.svc.cluster.local` resolves to `10.96.0.1` and `github.com` to public addresses; each CoreDNS pod, asked directly, answers `10.96.0.1`; and the namespace is deleted. A pod that times out or answers `SERVFAIL` is broken. Cluster names that resolve while `github.com` fails point to the `forward` part of the Corefile, or to the router, `10.10.0.1`, which CoreDNS forwards to.

4. **Which fix,** decided from the steps above (no command): if Argo CD's pods run (`kubectl -n argocd get pods`) and step 3 resolved both names through `10.96.0.10`, use Fix 1. Otherwise use Fix 2: for a new Deployment revision found in step 2, Fix 2, step 1; for a Corefile change, a deleted object or anything else, Fix 2, step 2.

## Likely causes

- **A CoreDNS image update** (`newTag` in `platform/coredns/base/kustomization.yaml`, usually a Renovate pull request) that fails to start or behaves differently.
- **A Corefile change** in `platform/coredns/base/configmap.yaml`: a plugin misspelled or removed, a wrong `forward` target, a change to the `kubernetes` plugin's zones.
- **A Deployment change** in `platform/coredns/base/deployment.yaml`: a memory limit too low (pods `OOMKilled`), a probe on the wrong port, an affinity or toleration change that leaves pods `Pending`.
- **A `talosctl upgrade-k8s` before the hand-over was finished:** with Talos's CoreDNS off, an upgrade prunes every CoreDNS object still in Talos's inventory, and before the hand-over it applies Talos's own two-replica Deployment over Argo CD's (`russetleaf-infra`, `envs/onprem` README, "Handing Cilium, Argo CD and CoreDNS over to Argo CD").
- **Not CoreDNS:** the router (`10.10.0.1`) not answering, so only outside names fail, or pod networking down, so nothing reaches `10.96.0.10`: for the latter, use the [Cilium rollback runbook](rollback-cilium.md).

## Fixes

Whatever the fix, never drain or restart a second node while CoreDNS is being repaired: see [Draining nodes](#draining-nodes).

### GitHub CLI jobs in `rl-operator`

> [!IMPORTANT]
> **Rewritten on 2026-12-31 and not yet run:** the operator's own account keeps no GitHub CLI sign-in ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11, answered D on 2026-12-30), so every `gh` command in this runbook runs as the workstation account `rl-operator`, signed in for the job and signed out at its end, and production merges are made in the browser. Before this runbook is used, the verifier checks `gh auth login --web` inside a `sudo -iu rl-operator` terminal (the one-time code, the browser that terminal cannot open, and where the token is kept), as [Part 7 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#a-rare-gh-job-in-rl-operator) sets it out, and the `gh api` call that reads the pull request template (the `Accept: application/vnd.github.raw+json` header) and `gh pr create --body-file -`.

`rl-operator` cannot read the operator's home folder, so the clone, `git`, `kubectl`, `argocd` and `talosctl` stay in the operator's own terminal, and only values that are not secret, such as a branch name, are typed across into the second terminal. That terminal is opened, signed in and signed out with these steps; nothing is stored between jobs. No block in that terminal is logged: a log written there lands in `/home/rl-operator` (mode `0750`), which the agent's account cannot read, so each block there runs without the logging wrapper, and the operator reports its result, or the **Expected** line seen, in the reply. PENDING: whether and how these blocks are logged is agent merge gate decision 27, pending the operator ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), written there as "Decision 3 of 3: how blocks run in the `rl-operator` terminal are logged and checked"); until it is answered, this is the interim.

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

### Fix 1: revert in Git and sync (names still resolve)

1. **Revert the change** in `russetleaf-gitops`, through a pull request as an emergency change ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)). First, read-only, the clone's state:

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short --untracked-files=no
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`: the commit-signing key is loaded in the SSH agent (commits are signed with the key file `~/.ssh/id_ed25519_russetleaf_git_signing` through `ssh-agent`, not with a YubiKey; [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5, which gives the key's comment, `<hostname> russetleaf git signing`). If `status` prints anything, someone has work in progress in the clone: stop and use a separate clone. If the count is `0`, load the key with the next block, on its own and not logged, since `ssh-add` prompts; the prompt is `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`, and the answer is the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`. Then bring `main` up to date and list the newest commits that touched CoreDNS; this changes nothing in the cluster or on GitHub. `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    git switch main && git pull --ff-only
    git log -5 --format='%h %s' -- platform/coredns bootstrap/onprem/coredns.yaml | cat -n
    ```

    **Expected:** `Already up to date.` or a fast-forward, then up to five commits, numbered from 1 (the newest). Find the broken one, the commit Checks, step 2, found (usually `1`). Then enter its number, in a block of its own, not logged, since `read` waits for the answer and the next pasted line would become it; the prompt is `Number of the broken commit (1-5):`, and the answer is the number from the list, typed:

    ```bash
    read -r -p 'Number of the broken commit (1-5): ' n && printf '%s\n' "${n}" >/dev/shm/rl-coredns-revert-n
    ```

    **Expected:** no output. Then show the chosen commit, read-only, reading the number back from `/dev/shm`:

    ```bash
    n="$(cat /dev/shm/rl-coredns-revert-n 2>/dev/null)"
    if [[ "${n}" =~ ^[1-5]$ ]]; then git -C ~/GitHub/russetleaf-gitops log -1 --skip=$((n - 1)) --format='%h %s' -- platform/coredns bootstrap/onprem/coredns.yaml; else echo "number: ${n:-NONE}, not 1 to 5"; fi
    ```

    **Expected:** the chosen commit's one-line summary; nothing is created yet. If it is not the broken commit, or the line says `not 1 to 5`, enter the number again (the `read` block) and show it again.

    Then create the revert. The block reads the number back from `/dev/shm`, since a logged block's variables do not reach the next one, and creates nothing unless the number is 1 to 5 and names a commit. The revert commit is signed through the SSH agent with no prompt (the signing key loaded above); only the push asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for _ in 1; do
      n="$(cat /dev/shm/rl-coredns-revert-n 2>/dev/null)"
      [[ "${n}" =~ ^[1-5]$ ]] || { echo "number: ${n:-NONE}, not 1 to 5: nothing created"; break; }
      bad="$(git log -1 --skip=$((n - 1)) --format=%H -- platform/coredns bootstrap/onprem/coredns.yaml)"
      [ -n "${bad}" ] || { echo "no commit at number ${n}: nothing created"; break; }
      git log -1 --oneline "${bad}"
      git switch -c "pm-revert-coredns-${bad:0:7}" &&
        git revert --no-edit "${bad}" &&
        git push -u origin "pm-revert-coredns-${bad:0:7}"
    done
    rm -f /dev/shm/rl-coredns-revert-n
    ```

    **Expected:** the chosen commit's one-line summary; `Switched to a new branch 'pm-revert-coredns-<short-sha>'`; a commit whose message starts with `Revert`; the push ending `set up to track 'origin/pm-revert-coredns-<short-sha>'`. If the summary is not the broken commit, stop, and undo the branch (the push asks for a touch of the YubiKey):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    short="$(git branch --show-current | sed -n 's/^pm-revert-coredns-//p')"
    if [ -n "${short}" ]; then
      git switch main
      git branch -D "pm-revert-coredns-${short}"
      git push origin --delete "pm-revert-coredns-${short}"
    else
      echo "not on a pm-revert-coredns branch: nothing undone"
    fi
    ```

    **Expected:** `Switched to branch 'main'`, `Deleted branch pm-revert-coredns-<short-sha>`, and the remote branch deleted. Then go back to the list above, enter the right number, and create the revert again.

    Then open the pull request, from the `rl-operator` terminal ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator)). First, in the operator's own terminal, read-only, the branch's name:

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    ```

    **Expected:** `pm-revert-coredns-<short-sha>`. Then open the `rl-operator` terminal and sign in, by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator). In that terminal, type the branch's name as shown, at the prompt `Branch of the revert:`, in a block of its own and not logged, since `read` waits for the answer:

    ```bash
    read -r -p 'Branch of the revert: ' br
    ```

    **Expected:** the prompt, then the shell prompt again. Then, in the same terminal (not logged), save it to a file, so later blocks read it back:

    ```bash
    printf '%s\n' "${br}" > ~/rl-revert-branch
    ```

    **Expected:** no output. Then, in the same terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply), open the pull request with the body of the repository's template, read from GitHub, since `rl-operator` cannot read the operator's clone; the block creates nothing unless the branch typed is `pm-revert-coredns-` followed by seven hexadecimal characters:

    ```bash
    br="$(cat ~/rl-revert-branch 2>/dev/null)"
    if printf '%s\n' "${br}" | grep -qxE 'pm-revert-coredns-[0-9a-f]{7}'; then
      gh api repos/russetleaf/russetleaf-gitops/contents/.github/pull_request_template.md -H 'Accept: application/vnd.github.raw+json' \
        | gh pr create -R russetleaf/russetleaf-gitops --base main --head "${br}" --title "Revert the CoreDNS change ${br#pm-revert-coredns-} (emergency change)" --body-file -
    else
      echo "branch: ${br:-NONE}, not a pm-revert-coredns branch: stop"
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

    **Expected:** `Switched to branch 'main'`, then `main` fast-forwarded to the squashed revert; the local branch `pm-revert-coredns-…` stays and does no harm.

2. **Sync CoreDNS by hand** once the revert is on `main`, after refreshing so Argo CD sees it:

    ```bash
    argocd app get coredns --core --hard-refresh
    argocd app sync coredns --core --timeout 300
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    ```

    **Expected:** `Phase: Succeeded`, the rollout status reporting `deployment "coredns" successfully rolled out`, and the `coredns` Application `Synced` and `Healthy`. If the refresh or the sync fails with an error that names `github.com` or `argocd-repo-server`, Argo CD cannot resolve names: use Fix 2.

3. **If the change was to the Corefile,** restart the pods so each one starts with the restored Corefile rather than waiting for the `reload` plugin:

    ```bash
    kubectl -n kube-system rollout restart deployment/coredns
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    ```

    **Expected:** `deployment.apps/coredns restarted`, then `deployment "coredns" successfully rolled out`.

4. **Check** with [Checks after a fix](#checks-after-a-fix).

Argo CD's own rollback (`argocd app rollback coredns <id>`) is also available, since the Application has no automated sync and Argo CD refuses a rollback only for "an application with automated sync enabled". It is not used: it needs the repo server like any sync, and it leaves `main` ahead of the cluster, while the project's rule is a revert in Git ([ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md)).

### Fix 2: roll back from the workstation (Argo CD cannot sync)

Fix 2 changes the cluster outside GitOps, which is allowed only in a SEV1 ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md); decision log, 2026-12-28). Before step 1, declare a SEV1 in `#rl-critical`, or raise a SEV2 to a SEV1, and post each command in the incident thread. If names still resolve and Argo CD can sync, use Fix 1 instead.

1. **A change to the pod template** (a new image, resources, probes, affinity): roll the Deployment back to its previous revision:

    ```bash
    kubectl -n kube-system rollout undo deployment/coredns
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    ```

    **Expected:** `deployment.apps/coredns rolled back`, then `deployment "coredns" successfully rolled out`. With `maxSurge: 0`, the Deployment replaces one pod at a time, each on its own node. `rollout undo` restores only the pod template: Kubernetes states that "when you roll back to an earlier revision, only the Deployment's Pod template part is rolled back". A change to the ConfigMap, the PodDisruptionBudget, the Service or the replica count stays; for those, go on to step 2.

2. **A change to the Corefile, a deleted object, or anything else:** apply the last good commit's manifests directly, from a temporary worktree at a fixed path, `/tmp/rl-coredns-good`. The workstation resolves names through its own resolver, so `git fetch` works while the cluster's DNS is down; it asks for a touch of the YubiKey plugged in (the SSH key, no PIN). First see what the apply would change:

    ```bash
    git -C ~/GitHub/russetleaf-gitops fetch origin
    bad="$(git -C ~/GitHub/russetleaf-gitops log -1 --format=%H origin/main -- platform/coredns bootstrap/onprem/coredns.yaml)"
    git -C ~/GitHub/russetleaf-gitops log -1 --oneline "${bad}"
    git -C ~/GitHub/russetleaf-gitops worktree add --detach /tmp/rl-coredns-good "${bad}~1"
    kubectl diff --server-side --force-conflicts -k /tmp/rl-coredns-good/platform/coredns/overlays/onprem; echo "diff exit: $?"
    ```

    **Expected:** the broken commit's one-line summary (if it is not, stop and remove the worktree with the last line of the next block); a `Preparing worktree (detached HEAD` line; the diff showing the broken change reversed and nothing else (a missing object appears in full); `diff exit: 1`, which means differences were found. `--force-conflicts` is needed because Argo CD's field manager owns the fields, and a dry run under another manager would otherwise be refused with a conflict. Then apply under Argo CD's own field manager, `argocd-controller`, so Argo CD keeps sole ownership of every field: applied under the `kubectl` manager, the fields would be shared, since "when two or more appliers set a field to the same value, they share ownership of that field", and a field later removed from Git would stay on the live object. Then restart the pods so each one starts with the restored Corefile, and remove the worktree:

    ```bash
    kubectl apply --server-side --force-conflicts --field-manager=argocd-controller -k /tmp/rl-coredns-good/platform/coredns/overlays/onprem
    kubectl -n kube-system rollout restart deployment/coredns
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    git -C ~/GitHub/russetleaf-gitops worktree remove /tmp/rl-coredns-good
    ```

    **Expected:** each object `serverside-applied`; `deployment.apps/coredns restarted`; `deployment "coredns" successfully rolled out`; no output from the worktree removal.

3. **Revert in Git,** so that Argo CD does not apply the broken change again: run every block of Fix 1, step 1, in order (the read-only check of the clone, the signing key, the list of commits, the number, the summary, the revert, the pull request and the merge, with the undo block only if the summary is wrong), with the same **Expected**. Until the merge, the `coredns` Application shows `OutOfSync`, which is expected.
4. **Sync once Argo CD works again,** so the cluster matches `main`:

    ```bash
    argocd app get coredns --core --hard-refresh
    argocd app sync coredns --core --timeout 300
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    ```

    **Expected:** `Phase: Succeeded`; `deployment "coredns" successfully rolled out`; the Application `Synced` and `Healthy`.
5. **Check** with [Checks after a fix](#checks-after-a-fix).

### Fix 3: return to Talos's own CoreDNS (last resort)

> [!WARNING]
> An outline, **not rehearsed**, for when Fix 1 and Fix 2 both fail (the workstation's clone or GitHub unavailable as well, for example). It changes the Talos machine configuration, so declare a SEV1 in `#rl-critical` first (changes outside GitOps are allowed only in a SEV1: [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md); decision log, 2026-12-28) and follow `docs/runbooks/emergency-change.md` (planned, step 7.14). The rehearsal confirms each step before this is relied on.

Talos's manifest controller creates an object only when it is missing and not listed in Talos's inventory, the ConfigMap `kube-system/talos-bootstrap-manifests-inventory` (Talos 1.14's source, `manifest_apply.go`: "check if the resource is already in the inventory, if so, skip applying it"), and it never changes an existing one. Turning Talos's CoreDNS back on therefore re-creates the CoreDNS objects only because the hand-over removed them from the inventory, and only once broken objects of the same names are deleted. For every object that exists, it backfills the inventory instead ("backfill the inventory if the resource is missing"), so turning the inline manifests back on also puts Cilium's, Argo CD's and the root Application's objects, and CoreDNS's Service, ServiceAccount and RBAC, back into the inventory; the hand-back in step 6 removes all of them.

1. **Read-only: the inventory,** which must not list CoreDNS's objects:

    ```bash
    kubectl -n kube-system get configmap talos-bootstrap-manifests-inventory -o json | jq -r '.data | keys[]' | grep -E 'coredns|kube-dns' || echo "no CoreDNS entries"
    ```

    **Expected:** `no CoreDNS entries`. A line naming `coredns` or `kube-dns` means Talos would skip those objects: stop, since Fix 3 cannot work, and escalate.
2. **Delete the broken objects** that Talos re-creates, leaving the Service `kube-dns`, so `10.96.0.10` stays as it is:

    ```bash
    kubectl -n kube-system delete deployment coredns
    kubectl -n kube-system delete configmap coredns
    ```

    **Expected:** `deployment.apps "coredns" deleted from kube-system namespace` and `configmap "coredns" deleted from kube-system namespace` (the wording is to be confirmed on screen, since it has not been rehearsed: an older `kubectl` prints `deployment.apps "coredns" deleted` and `configmap "coredns" deleted`, without the namespace; either form means the object is gone).
3. **Sign in and load the credentials** for `envs/onprem` in `russetleaf-infra`. First the AWS sessions:

    ```bash
    for p in rl-shared-admin rl-onprem-admin; do aws sts get-caller-identity --profile "${p}" --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'; done
    ```

    **Expected:** two `assumed-role/AWSReservedSSO_admin_` lines. If either fails, run `aws sso login --sso-session russetleaf` on its own: the AWS access portal, `https://russetleaf.awsapps.com/start`, asks for the IAM Identity Center user's name and password from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of the primary YubiKey, and its FIDO2 PIN from `YubiKeys - PINs` if the browser asks. Then enter the folder, where direnv reads the state passphrase from Secrets Manager with `rl-shared-admin` (no prompt):

    ```bash
    cd ~/GitHub/russetleaf-infra/envs/onprem
    ```

    **Expected:** the `direnv: loading` lines that direnv prints, which are not pasted. Then the passphrase and Bitwarden's status:

    ```bash
    env | grep -E '^TF_VAR_state_passphrase=' | cut -d= -f1
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    **Expected:** `TF_VAR_state_passphrase`, `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. On `project vault: NO`, stop: the data folder holds another account, and nothing below may run. Only if `LOCKED`, unlock it with the next block, on its own and not logged, since `bw unlock` prompts; the prompt is `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)), and the answer is the project account's master password, typed from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    **Expected:** no output. Then the provider credentials, as the folder's README reads them. Its exports must last in the terminal for the plan and the apply, so this block is copied on its own and not logged (a logged block runs in a child shell); it sets the data folder itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    cf_item='Cloudflare russetleaf - rl-onprem-opentofu API token'
    export CLOUDFLARE_API_TOKEN="$(bw get password "${cf_item}")"
    export TF_VAR_cloudflare_account_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
    export TF_VAR_cloudflare_zone_id="$(bw get item "${cf_item}" | jq -r '.fields[]? | select(.name == "Zone ID") | .value')"
    export TF_VAR_operator_email="$(bw get username 'Google Workspace russetleaf - operator login')"
    export TF_VAR_google_oauth_client_id="$(bw get username 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_google_oauth_client_secret="$(bw get password 'Google Workspace russetleaf - rl-onprem-access OAuth client')"
    export TF_VAR_slack_onprem_alerts_webhook_url="$(bw get notes 'Slack russetleaf #rl-onprem-alerts - incoming webhook')"
    unset cf_item
    ```

    **Expected:** no output.
4. **Turn Talos's CoreDNS on:** plan with the inline manifests on, check the plan, and apply it. Sidero Labs' reference for `KubeCoreDNSConfig`: "By default, CoreDNS deployment is enabled. Set to false to disable the CoreDNS deployment."

    ```bash
    tofu init -no-color >/dev/null && echo "init ok"
    tofu plan -no-color -var bootstrap_inline_manifests=true -out=coredns-fix3.tfplan 2>&1 | grep -E '^Plan:|^No changes|Error'
    tofu show -json coredns-fix3.tfplan > /dev/shm/coredns-fix3.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/coredns-fix3.json; rm -f /dev/shm/coredns-fix3.json
    ```

    **Expected:** `init ok`; a `Plan:` line that changes only the three nodes' machine configurations; `0 problem(s)`. Read the plan (`tofu show -no-color coredns-fix3.tfplan`) and confirm that only the inline manifests and `KubeCoreDNSConfig` change, then apply it:

    ```bash
    tofu apply -no-color coredns-fix3.tfplan 2>&1 | grep -E '^Apply complete|Error'; rm coredns-fix3.tfplan
    ```

    **Expected:** an `Apply complete!` line with the same counts as the plan.
5. **Wait for Talos's objects,** and lock Bitwarden:

    ```bash
    kubectl -n kube-system get deployment,configmap coredns
    kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide
    ```

    Then lock Bitwarden and clear the variables, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock; unset BW_SESSION CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    **Expected:** the Deployment `coredns` with Talos's settings (`2/2`, a soft anti-affinity), the ConfigMap present, two pods `Running` and `Ready` (they may share a node), then, from the second block, `Your vault is locked.`. Until the hand-back, sync nothing in `coredns` and run no `talosctl upgrade-k8s`, which re-applies every bootstrap manifest with forced ownership ("Talos forces ownership of all fields it applies, even if they have a different field manager"), Cilium's and Argo CD's included.
6. **Hand back to Argo CD** once the broken change is reverted in Git (Fix 1, step 1): sync `coredns` (the block in Fix 2, step 4), then apply `envs/onprem` again with the inline manifests off, so `bootstrap_inline_manifests` takes its default, `false`. First run step 3's blocks again, in the same order, every time: step 5's second block always locks the vault and clears the provider variables, so they are gone even in the same terminal. Then plan, check and apply; the block first confirms the terminal is in `~/GitHub/russetleaf-infra/envs/onprem`, where step 3's `cd` left it, and that the provider variables are set:

    ```bash
    if [ "$(pwd)" = "${HOME}/GitHub/russetleaf-infra/envs/onprem" ] && [ -n "${CLOUDFLARE_API_TOKEN:-}" ] && [ -n "${TF_VAR_state_passphrase:-}" ]; then
      tofu init -no-color >/dev/null && echo "init ok"
      tofu plan -no-color -out=coredns-handback.tfplan 2>&1 | grep -E '^Plan:|^No changes|Error'
      tofu show -json coredns-handback.tfplan > /dev/shm/coredns-handback.json
      AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/coredns-handback.json; rm -f /dev/shm/coredns-handback.json
    else
      echo "not in envs/onprem, or the credentials are not loaded: run step 3's blocks again"
    fi
    ```

    **Expected:** `init ok`; a `Plan:` line that changes only the three nodes' machine configurations; `0 problem(s)`. The other line means step 3's blocks were not run again: run them, then this block. Read the plan (`tofu show -no-color coredns-handback.tfplan`) and confirm that only the inline manifests and `KubeCoreDNSConfig` change back, then apply it:

    ```bash
    tofu apply -no-color coredns-handback.tfplan 2>&1 | grep -E '^Apply complete|Error'; rm coredns-handback.tfplan
    ```

    **Expected:** an `Apply complete!` line with the same counts as the plan. Lock Bitwarden and clear the variables with step 5's second block. Then remove every entry Talos added back, repeating until a dry run prunes nothing. The dry run's output holds the full objects, Secrets included, so it stays in memory and is never printed. The dry run targets the version the cluster already runs, read from `kubectl version` rather than written into the block, so it upgrades nothing and stays right after the next Kubernetes upgrade:

    ```bash
    k8s="$(kubectl version -o json | jq -r '.serverVersion.gitVersion')"; echo "Kubernetes ${k8s}"
    [ -n "${k8s}" ] && [ "${k8s}" != null ] && talosctl -n 10.10.0.13 -e 10.10.0.13 upgrade-k8s --to "${k8s#v}" --dry-run > /dev/shm/upgrade-k8s-dry-run.txt 2>&1
    grep -c '< Pruned' /dev/shm/upgrade-k8s-dry-run.txt
    python3 ~/GitHub/russetleaf-gitops/tools/talos_handover.py /dev/shm/upgrade-k8s-dry-run.txt
    python3 ~/GitHub/russetleaf-gitops/tools/talos_handover.py /dev/shm/upgrade-k8s-dry-run.txt --apply
    ```

    **Expected:** `Kubernetes v<version>`, the version the cluster runs (an empty version or `null` means the API server did not answer: the dry run is skipped, and `grep` reports the file missing); a count of the objects Talos would prune (Cilium's, Argo CD's, the root Application's and CoreDNS's); the tool listing each inventory entry, then removing it. Then sync the four Applications, so Argo CD owns what Talos no longer does:

    ```bash
    for app in argocd cilium coredns root; do
      argocd app get "${app}" --core --hard-refresh >/dev/null && argocd app sync "${app}" --core --timeout 300 >/dev/null && echo "${app}: synced" || echo "${app}: NOT synced"
    done
    ```

    **Expected:** `argocd: synced`, `cilium: synced`, `coredns: synced`, `root: synced`. A `NOT synced` line: read `argocd app get <name> --core` and fix the cause before going on. Then check that a dry run prunes nothing:

    ```bash
    k8s="$(kubectl version -o json | jq -r '.serverVersion.gitVersion')"; echo "Kubernetes ${k8s}"
    [ -n "${k8s}" ] && [ "${k8s}" != null ] && talosctl -n 10.10.0.13 -e 10.10.0.13 upgrade-k8s --to "${k8s#v}" --dry-run > /dev/shm/upgrade-k8s-dry-run.txt 2>&1
    grep -c '< Pruned' /dev/shm/upgrade-k8s-dry-run.txt
    ```

    **Expected:** `Kubernetes v<version>`, then `0`. A larger count: run the first block above again (the version, the dry run, the count, the tool, the tool with `--apply`), then the sync block, then this block, until it prints `0`. Then delete the dry run's output, which holds Secrets:

    ```bash
    shred -u /dev/shm/upgrade-k8s-dry-run.txt && echo "dry run deleted"
    ```

    **Expected:** `dry run deleted`.

### Checks after a fix

1. **Three pods on three nodes:**

    ```bash
    kubectl -n kube-system get deployment,pdb coredns
    kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide
    ```

    **Expected:** the Deployment `3/3`; three pods `Running` and `Ready`, on `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`, one each; the PodDisruptionBudget's `ALLOWED DISRUPTIONS` `1`. A pod `Pending` while its node is down is expected, and it starts when the node returns.

2. **Names resolve,** from a test pod created and deleted here:

    ```bash
    kubectl create namespace dns-test
    kubectl -n dns-test run dns-test --image=registry.k8s.io/e2e-test-images/agnhost:2.39 --restart=Never --labels=app.kubernetes.io/name=dns-test --overrides='{"apiVersion":"v1","spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":65534,"runAsGroup":65534,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"dns-test","image":"registry.k8s.io/e2e-test-images/agnhost:2.39","securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]}}}]}}'
    kubectl -n dns-test wait --for=condition=Ready pod/dns-test --timeout=120s
    kubectl -n dns-test exec dns-test -- nslookup kubernetes.default.svc.cluster.local
    kubectl -n dns-test exec dns-test -- nslookup github.com
    kubectl delete namespace dns-test
    ```

    **Expected:** `namespace/dns-test created`, `pod/dns-test created`, `condition met`; both lookups show `Address: 10.96.0.10#53`, with `kubernetes.default.svc.cluster.local` resolving to `10.96.0.1` and `github.com` to public addresses; `namespace "dns-test" deleted`.
3. **The cluster recovers,** and the kubeconfig's namespace is restored:

    ```bash
    kubectl -n argocd get applications
    kubectl config set-context --current --namespace=default
    ```

    **Expected:** every Application `Synced` and `Healthy` (an Application left `OutOfSync` by the incident syncs by hand); `Context "admin@rl-onprem" modified.` (use the namespace noted in Checks, step 2, if it was not `default`); the alerts in [Symptoms](#symptoms) resolve.

## Draining nodes

Drain, restart or upgrade one node at a time. Each node runs one CoreDNS pod, and with no fourth node, the pod of a drained node stays `Pending` until that node accepts pods again (`kubectl uncordon`). The PodDisruptionBudget allows one pod down at a time, so while the first node's pod is `Pending`, the budget refuses the eviction of a second, and a second drain waits. Before the next node, check that `kubectl -n kube-system get pdb coredns` shows `ALLOWED DISRUPTIONS` `1` and all three pods are `Ready`.

The budget does not block a drain because of a broken pod: with `unhealthyPodEvictionPolicy: AlwaysAllow`, a running pod that is not yet healthy "can be evicted regardless of whether the criteria in a PDB is met", which Kubernetes describes as the way "cluster managers can easily evict misbehaving applications", such as pods in `CrashLoopBackOff`.

During a CoreDNS incident, drain nothing until [Checks after a fix](#checks-after-a-fix) pass: a drained node takes one of the pods that still answer.

## Escalation

If no fix brings name resolution back: declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)), if not already declared, and use Fix 3. Beyond that, rebuild the cluster ([disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)), where Talos's CoreDNS serves DNS during the bootstrap until Argo CD takes it over.

## Rehearsal

Rehearsed quarterly, in a local Talos-in-Docker cluster, with the rollback drills of the [exercise program](../exercises.md). The first rehearsal comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its results go into the [step 4.5 spec](../specs/phase-1/4.5-database-and-cache.md).

1. **The cluster:** `talosctl cluster create docker --name rl-rehearsal --workers 2 --kubernetes-version 1.36.8`, so the cluster has the three nodes the required anti-affinity needs, with Argo CD following a temporary branch of `russetleaf-gitops`, as in the [step 3.1 rehearsal](../specs/phase-1/3.1-gitops-argocd.md#rehearsal-results), and CoreDNS handed over to Argo CD by the `envs/onprem` README's procedure.
2. **Fix 1:** a harmless change (a pod annotation) synced, then reverted in Git and synced. Expected: one pod replaced at a time, and every lookup answered throughout. Then `kubectl -n kube-system rollout restart deployment/coredns` and `argocd app get coredns --core`: expected `Synced`, since the restart's annotation belongs to the `kubectl-rollout` field manager, which server-side diff leaves alone (inferred, to be confirmed).
3. **Fix 2, step 1:** an image tag that does not exist, synced. Expected: the rollout stops with one pod in `ErrImagePull` and two serving, then `rollout undo` restores three pods.
4. **Fix 2, step 2, a Corefile that does not parse:** synced. Expected: a `plugin/reload` error in the logs, lookups still answered, and after `kubectl -n kube-system rollout restart deployment/coredns`, one pod failing and two serving; the direct apply restores three.
5. **Fix 2, step 2, a Corefile that is valid but wrong** (`forward . 192.0.2.1`, an address reserved for documentation): synced. Expected: within about two minutes and with no rollout, outside names fail on all three pods while cluster names resolve; the direct apply restores them. Record the time the `reload` plugin took.
6. **Fix 2, step 2, deleted objects:** the Deployment and the ConfigMap deleted. Expected: the direct apply re-creates them.
7. **The drain rule:** one node drained, then a second. Expected: the first node's pod `Pending`; the second drain refused by the budget until `kubectl uncordon` returns the first node to service.
8. **Fix 3:** the Deployment and ConfigMap deleted, and Talos's CoreDNS turned on in the rehearsal cluster's machine config. Expected, from Talos's source and to be confirmed: Talos re-creates them without a `talosctl upgrade-k8s`, as long as the inventory has no CoreDNS entries, and backfills the inventory with Cilium's, Argo CD's and the root Application's objects (compare `talos-bootstrap-manifests-inventory` before and after). Then the hand-back, until a dry run prunes nothing.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [Cilium rollback runbook](rollback-cilium.md): the same pattern for the cluster's network
- [Step 4.5 spec](../specs/phase-1/4.5-database-and-cache.md): the CoreDNS changeover
- `russetleaf-gitops`, `platform/coredns/README.md`: the CoreDNS objects and the hand-over from Talos

## References

- Argo CD: ["Automated Sync Policy"](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) ("Rollback cannot be performed against an application with automated sync enabled"), checked 2026-12-27
- Argo CD: ["argocd-application-controller Command Reference"](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-application-controller/) (`--repo-server`, default `argocd-repo-server:8081`), checked 2026-12-27
- Argo CD: ["argocd app rollback Command Reference"](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/), checked 2026-12-27
- Argo CD: ["Sync Options"](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/) (server-side apply with `--force-conflicts`), checked 2026-12-27
- CoreDNS: ["reload"](https://coredns.io/plugins/reload/) (a 30-second check with 15 seconds of jitter; an invalid Corefile leaves the old configuration running; a failed listener breaks the health endpoint), checked 2026-12-27
- GitHub: ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) (**Squash and merge**, **Confirm squash and merge**) and ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) (the device flow, `https://github.com/login/device`); GitHub CLI: ["gh auth login"](https://cli.github.com/manual/gh_auth_login) (`--web`, the minimum scopes) and ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) (revocation by default, `--no-revoke`), as the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#references) cites them, checked 2026-12-30; GitHub: the device flow's `expires_in` ("The default is 900 seconds or 15 minutes.") in ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) and the comment's **Show options** menu, **Edit** and **Update comment** in ["Managing disruptive comments"](https://docs.github.com/en/communities/moderating-comments-and-conversations/managing-disruptive-comments); GitHub CLI: ["gh auth status"](https://cli.github.com/manual/gh_auth_status) (`--json hosts`, `--active`, `--hostname`) and its source, [`pkg/cmd/auth/status/status.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/auth/status/status.go) (the `hosts` object, keyed by host, each account with `login` and `active`), checked 2026-12-31; `gh api` with the `Accept: application/vnd.github.raw+json` header and `gh pr create --body-file -` are not yet checked (the verifier reads them before this runbook is used)
- Kubernetes: ["kubectl diff"](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/) (`--force-conflicts`; exit status 1 when differences are found), checked 2026-12-27
- Kubernetes: ["Server-Side Apply"](https://kubernetes.io/docs/reference/using-api/server-side-apply/) (shared ownership of fields set to the same value), checked 2026-12-27
- Kubernetes: ["ConfigMaps"](https://kubernetes.io/docs/concepts/configuration/configmap/) (mounted ConfigMaps are updated automatically, after the kubelet's sync period and cache delay), checked 2026-12-27
- Kubernetes: ["Debugging DNS Resolution"](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/) (the test pod's image, `nslookup`, the `k8s-app=kube-dns` label), checked 2026-12-27
- Kubernetes: ["Deployments"](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) (rolling back; "only the Deployment's Pod template part is rolled back"), checked 2026-12-27
- Kubernetes: ["kubectl drain"](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/), checked 2026-12-27
- Kubernetes: ["Specifying a Disruption Budget for your Application"](https://kubernetes.io/docs/tasks/run-application/configure-pdb/) (`unhealthyPodEvictionPolicy: AlwaysAllow`), checked 2026-12-27
- Sidero Labs: ["KubeCoreDNSConfig"](https://docs.siderolabs.com/talos/v1.14/reference/configuration/kubernetes/kubecorednsconfig), checked 2026-12-27
- Sidero Labs: ["Upgrading Kubernetes"](https://docs.siderolabs.com/kubernetes-guides/advanced-guides/upgrading-kubernetes) (bootstrap manifests re-applied by server-side apply with forced ownership; pruning; the inventory), checked 2026-12-27
