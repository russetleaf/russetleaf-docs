# Runbook: roll back Kyverno when it blocks deployments

> [!WARNING]
> **Drafted on 2026-12-28; the findings of the verifier on that day are applied, and it is not yet rehearsed.** The commands come from Kyverno's, Argo CD's and Kubernetes' documentation, read on the dates in [References](#references), and from the Kyverno manifests on the `russetleaf-gitops` branch `prep-6.1-kyverno` (step 6.1), but none has been run against a cluster for this runbook. The [rehearsal](#rehearsal) runs every fix in a local cluster first; until then, the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when Kyverno, the cluster's admission policy engine ([Phase 1 step 6.1](../phase-1-russetleaf-dev/plan.md#step-61-kyverno)), refuses requests it should allow: Argo CD syncs failing, pods not created, or every create and update in a namespace timing out because Kyverno is down. Kyverno's webhooks fail closed (`failurePolicy: Fail`, [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md)), so while no admission controller pod answers, the API server refuses every request those webhooks match outside the namespaces they exclude (`kube-system`, `kyverno` and `argocd`).

What `russetleaf-gitops` holds:

| Object | Where | What matters here |
|---|---|---|
| Application `root` | `bootstrap/onprem/root.yaml` | Manages every other Application with automated sync, pruning and self-heal, so a change to a child Application's sync policy is undone unless `root`'s own automated sync is stopped first |
| Application `kyverno` | `bootstrap/onprem/kyverno.yaml`, chart values in `platform/kyverno/` | Three admission controller replicas, one per node, with a PodDisruptionBudget allowing one disruption; webhooks exclude `kube-system`, `kyverno` and `argocd`; `ValidatingAdmissionPolicy` generation on, `MutatingAdmissionPolicy` generation off (the chart's flags `--generateValidatingAdmissionPolicy=true` and `--generateMutatingAdmissionPolicy=false`) |
| Application `kyverno-policies` | `platform/kyverno-policies/` | The policies (`ValidatingPolicy`, `MutatingPolicy`, `GeneratingPolicy`, `ImageValidatingPolicy`), their exceptions in `kyverno`, and the backstop |
| The backstop | `platform/kyverno-policies/base/backstop/` | Hand-written `ValidatingAdmissionPolicy` objects and bindings named `backstop-<rule>`, which the API server evaluates itself, with no webhook; they stay in place through every fix here |

Kyverno creates its webhook configurations itself, from the policies installed; its troubleshooting page says "When Kyverno recovers, its webhooks will be recreated based on the currently-installed policies." A `ValidatingPolicy` whose own `autogen` asks for it is also turned into a generated `ValidatingAdmissionPolicy` and a binding named `vpol-<policy>`; both are owned by the `ValidatingPolicy` (Kyverno `release-1.20`, `pkg/admissionpolicy/builder.go`). None of the project's policies asks for it today, so normally there are none.

There are two ways back, in order:

1. **Fix 1:** a revert in Git, which Argo CD syncs, when Kyverno answers but a policy or exception is wrong.
2. **Fix 2:** from the workstation, in an emergency: Argo CD's automated sync stopped, Kyverno's admission controller scaled to zero, and its resource webhooks deleted, so requests go through while the cause is found; the backstop stays.

## Access

Every command below runs as one of two cluster identities ([step 4.7 spec](../specs/phase-1/4.7-cluster-access.md)):

- **The operator's own sign-in (the normal path):** `kubectl` and `argocd --core` sign in through kubelogin and Dex, which opens a browser at Google sign-in: the account from the Bitwarden item `Google Workspace russetleaf - operator login`, its password, then a touch of the security key. The fixes change cluster objects, so the operator first joins the Workspace group `russetleaf-platform-admin@` (step 4.7's elevation, decision 3B), then clears kubelogin's cache so the next command signs in again with the new group:

    ```bash
    kubectl oidc-login clean
    kubectl auth whoami
    ```

    **Expected:** the browser opens for the sign-in above; `kubectl auth whoami` then lists the operator's user with the `platform-admin` group among its groups. Leave the group once the incident is over, and run `kubectl oidc-login clean` again.

- **The break-glass kubeconfig, only if Dex cannot sign in:** Dex runs as pods in a namespace Kyverno sees, so while Kyverno refuses pods, a Dex pod that restarts may not come back, and the sign-in above fails. Then use the admin kubeconfig from the Bitwarden item `rl-onprem - break-glass kubeconfig`; using it fires the alert `KubeBreakGlassAdminUsed` in `#rl-security` and `#rl-critical`, which is expected here and noted in the incident record. Check Bitwarden first:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    echo "Bitwarden $(bw status | jq -r '.status')"
    echo "project vault: $(bw status | jq -r '(.userEmail // "") | if endswith("@russetleaf.dev") then "yes" else "NO" end')"
    ```

    **Expected:** `Bitwarden unlocked` and `project vault: yes`. On `project vault: NO`, stop: this is not the project's vault. On `Bitwarden locked`, run this block on its own and not logged, which asks for `Master password:` (the project account's master password, typed from memory):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    **Expected:** the prompt `Master password:`, then the shell prompt again. Then write the kubeconfig to memory and point `kubectl` at it, in a block of its own and not logged, so the variable stays in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    (umask 077 && bw get notes 'rl-onprem - break-glass kubeconfig' > /dev/shm/rl-break-glass-kubeconfig)
    export KUBECONFIG=/dev/shm/rl-break-glass-kubeconfig
    kubectl auth whoami
    ```

    **Expected:** `kubectl auth whoami` lists the user `admin` and the group `system:masters`. When the incident is over, in a block of its own and not logged:

    ```bash
    shred -u /dev/shm/rl-break-glass-kubeconfig
    unset KUBECONFIG
    bw lock
    unset BW_SESSION
    ```

    **Expected:** `Your vault is locked.`

The `argocd --core` commands read Argo CD's objects in the namespace of the current kubeconfig context, so they first set that namespace to `argocd`, as the [Cilium rollback runbook](rollback-cilium.md) does; this changes the kubeconfig's current context, and the last block of the fix sets it back.

## Symptoms

- Argo CD Applications failing to sync with messages that name a Kyverno policy and a Kyverno webhook: for the CEL policy types the webhook names start with the policy type, such as `vpol.validate.kyverno.svc-fail` (`ValidatingPolicy`), `ivpol.validate.kyverno.svc-fail` (`ImageValidatingPolicy`) or `mpol.mutate.kyverno.svc-fail` (`MutatingPolicy`), with `denied the request`, or a webhook timeout (`context deadline exceeded`).
- A refusal naming a `ValidatingAdmissionPolicy` or binding whose name starts with `vpol-`: a generated policy of Kyverno's; one starting with `backstop-` is the backstop.
- Pods not created: Deployments, StatefulSets or Jobs whose ReplicaSets or Jobs report `FailedCreate` events naming Kyverno.
- Kyverno's admission controller pods not `Ready`, in `CrashLoopBackOff`, or missing.
- Policy Reporter posting a burst of new violations to `#rl-security` after a policy or chart change.

## Impact

While Kyverno's webhooks refuse or time out, no new pod starts in the namespaces they match: a node restart, a rollout or a CronJob run leaves its pods unscheduled, and WordPress cannot scale or replace a failed pod. Pods already running keep running. The webhooks' namespace exclusion keeps Argo CD's and Kyverno's own pods out of reach, but it applies only to namespaced objects. Kubernetes: "If the object itself is a namespace, the matching is performed on object.metadata.labels. If the object is another cluster scoped resource, it never skips the webhook" ([Kubernetes: Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/#matching-requests-namespaceselector)). So Argo CD's cluster-scoped objects (ClusterRoles, CRDs, the Applications' namespaces) still go through Kyverno's webhooks, and a sync that changes them can be refused too.

During Fix 2, Kyverno's policies are not enforced at all: the backstop still refuses images from unlisted registries, `cluster-admin` bindings outside its list and long-lived token Secrets once it is in `Deny`, but every other rule is off until Kyverno is back. Record the time Fix 2 starts and ends in the incident record ([incident response](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)).

## Checks

From the workstation, with the WireGuard tunnel up and signed in as in [Access](#access). First, read-only, the tunnel and the context:

```bash
nmcli connection show --active | grep rl-onprem-vpn
kubectl config current-context
kubectl get nodes
```

**Expected:** the line for `rl-onprem-vpn`; the context `admin@rl-onprem` (the break-glass kubeconfig) or the operator's own context for `rl-onprem`; three nodes `Ready`. If `rl-onprem-vpn` is not listed, bring it up with `nmcli connection up rl-onprem-vpn` (Expected: `Connection successfully activated`) and run the block again.

1. **Kyverno's pods and the webhooks it registered:**

    ```bash
    kubectl -n kyverno get deployments,pods -o wide
    kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations | grep -i kyverno
    kubectl -n kyverno logs deployment/kyverno-admission-controller --tail=30
    ```

    **Expected:** `kyverno-admission-controller` `3/3`, one pod on each of `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`; the background, cleanup and reports controllers `1/1`; and among the webhook configurations `kyverno-resource-validating-webhook-cfg`, `kyverno-resource-mutating-webhook-cfg` and `kyverno-policy-validating-webhook-cfg`. Pods not `Ready` with webhooks still registered is the case Fix 2 is for.

2. **What changed:** the last syncs of the two Applications and the commits they applied:

    ```bash
    kubectl config set-context --current --namespace=argocd
    argocd app history kyverno --core
    argocd app history kyverno-policies --core
    git -C ~/GitHub/russetleaf-gitops log --oneline -5 -- platform/kyverno platform/kyverno-policies bootstrap/onprem/kyverno.yaml bootstrap/onprem/kyverno-policies.yaml
    ```

    **Expected:** `Context "<context>" modified.`, then each Application's history with its revisions and times, and the commits; the one that started the refusals, by its time, is the one to revert.

3. **Which policy refuses:** the refusal's message names it. For a refused pod, the controllers' events:

    ```bash
    kubectl get events --all-namespaces --field-selector reason=FailedCreate --sort-by=.lastTimestamp | tail -20
    ```

    **Expected:** each line names the policy and its message. A name starting with `backstop-` is the backstop, not Kyverno: Fix 2 does not lift it, and the fix is a revert in Git of the backstop's change.

## Fixes

### Fix 1: revert in Git (Kyverno answers)

1. **Read-only, the clone and the signing key:**

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short --untracked-files=no
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`. If `status` prints anything, someone has work in progress in the clone: stop and use a separate clone. If the count is `0`, load the signing key, in a block of its own and not logged, which asks for `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:` (the passphrase from the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`):

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<host> russetleaf git signing)`.

2. **The revert**, on a branch named by the naming standard (`pm-<short description>`), of the newest commit on `main` that touched Kyverno's files, which the block shows before changing anything; `git pull` and `git push` each ask for a touch of the security key that holds the SSH key, and the signed revert commit asks for nothing once the signing key is loaded:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    git switch main && git pull --ff-only
    bad="$(git log -1 --format=%H -- platform/kyverno platform/kyverno-policies bootstrap/onprem/kyverno.yaml bootstrap/onprem/kyverno-policies.yaml)"
    git log -1 --oneline "${bad}"
    git switch -c "pm-revert-kyverno-${bad:0:7}"
    git revert --no-edit "${bad}"
    git push -u origin "pm-revert-kyverno-${bad:0:7}"
    ```

    **Expected:** `Already up to date.` or a fast-forward; the commit's one-line summary, which must be the one Checks, step 2, found (if not, the cause is an older commit and this fix does not apply as written; stop: switch back to `main`, delete the new branch with `git branch -D` and its name, and start this step again with the right hash); `Switched to a new branch 'pm-revert-kyverno-<short-sha>'`; a commit whose message starts with `Revert`; the push ending `set up to track 'origin/pm-revert-kyverno-<short-sha>'`.

3. **The pull request,** as an emergency change ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)), its body written from the repository's template into a file in memory. The block holds a here-document, which ends only at an `EOF` at the very start of a line, so a hand-off copies it without this list's four-space indent:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    b=/dev/shm/rl-pr-body.md
    bad="$(git branch --show-current | sed -n 's/^pm-revert-kyverno-//p')"
    cat > "${b}" <<'EOF'
    ## Summary

    Reverts the change that made Kyverno refuse requests it should allow (runbook rollback-kyverno, Fix 1).

    ## Links

    - **Issue:** none (the incident thread is linked under Type)
    - **Spec:** https://docs.russetleaf.dev/specs/phase-1/6.1-kyverno/

    ## Change

    For a production change ([ADR 1063](https://docs.russetleaf.dev/phase-1-russetleaf-dev/adr/1063-change-management/)).

    - **Type:** emergency (the incident thread in #rl-critical)
    - **Risk:** high: it changes a security control (Kyverno's policies)
    - **Impact:** restores the policy set as it was before the reverted commit
    - **Tested:** the required checks, `kyverno-test` among them; no rehearsal, as an emergency change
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
    EOF
    [ -n "${bad}" ] && gh pr create --title "Revert ${bad}: Kyverno refusing requests (emergency change)" --body-file "${b}" && rm -f "${b}"
    ```

    **Expected:** the pull request's address; nothing if the branch is not a `pm-revert-kyverno-` branch (then stop and check `git branch --show-current`). Then wait for its checks to register and pass, and merge it:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for i in $(seq 1 30); do [ -n "$(gh pr checks --json name --jq '.[].name' 2>/dev/null)" ] && break; sleep 10; done
    gh pr checks --watch && gh pr merge --squash && git switch main && git pull --ff-only
    ```

    **Expected:** every check `pass`; the merge; `main` fast-forwarded to the squashed revert (`git pull` asks for a touch). Argo CD syncs `kyverno-policies` (or `kyverno`) automatically.

4. **Check:** `argocd app get kyverno-policies --core` shows `Synced` and `Healthy` within a few minutes, and [Checks after a fix](#checks-after-a-fix) pass.

### Fix 2: stop Kyverno's resource webhooks (emergency)

Use this only while requests are refused or time out and Fix 1 cannot wait: Kyverno down, or a policy refusing what keeps the site up. The order matters: Argo CD's self-heal would put back any change to the `kyverno` Application while `root` syncs automatically, and Kyverno recreates its webhooks as soon as an admission controller answers.

1. **Stop the automated syncs,** `root` first, then `kyverno`:

    ```bash
    kubectl config set-context --current --namespace=argocd
    argocd app set root --core --sync-policy none
    argocd app set kyverno --core --sync-policy none
    argocd app get root --core | grep -i 'sync policy'
    argocd app get kyverno --core | grep -i 'sync policy'
    ```

    **Expected:** `Context "<context>" modified.`; the two `set` commands return silently; both Applications show `Sync Policy: Manual` (Argo CD's alias of `none`).

2. **Scale the admission controller to zero:**

    ```bash
    kubectl -n kyverno scale deployment kyverno-admission-controller --replicas 0
    kubectl -n kyverno get deployment kyverno-admission-controller
    ```

    **Expected:** `deployment.apps/kyverno-admission-controller scaled`, then `0/0`.

3. **Delete the two resource webhook configurations**, the ones Kyverno's troubleshooting page names; Kyverno's policy webhook stays:

    ```bash
    kubectl delete validatingwebhookconfiguration kyverno-resource-validating-webhook-cfg
    kubectl delete mutatingwebhookconfiguration kyverno-resource-mutating-webhook-cfg
    ```

    **Expected:** a `deleted` line for each. A `NotFound` means Kyverno had not registered it; go on.

4. **List any admission policies Kyverno generated,** with their owners, so the backstop is never touched:

    ```bash
    kubectl get validatingadmissionpolicies -o 'custom-columns=NAME:.metadata.name,OWNER:.metadata.ownerReferences[0].kind'
    kubectl get validatingadmissionpolicybindings -o 'custom-columns=NAME:.metadata.name,OWNER:.metadata.ownerReferences[0].kind'
    ```

    **Expected:** each `backstop-<rule>` with `OWNER` `<none>`, and nothing else, since none of the project's policies asks for generation; a generated one shows `OWNER` `ValidatingPolicy` and, for a binding, a name starting with `vpol-`. Only if any is owned by a `ValidatingPolicy`, delete those, policies and bindings both:

    ```bash
    for kind in validatingadmissionpolicies validatingadmissionpolicybindings; do
      kubectl get "${kind}" -o json \
        | jq -r '.items[] | select(.metadata.ownerReferences[0].kind == "ValidatingPolicy") | .metadata.name' \
        | xargs -r kubectl delete "${kind}"
    done
    kubectl get validatingadmissionpolicies,validatingadmissionpolicybindings
    ```

    **Expected:** a `deleted` line for each generated object, and the list showing only the three `backstop-` policies and their bindings. Pods refused earlier now start; their controllers retry within a few minutes.

5. **Bring Kyverno back** once the cause is fixed in Git, in this order. First merge the revert ([Fix 1](#fix-1-revert-in-git-kyverno-answers), steps 1 to 3; its checks run in CI, not in the cluster), so `main` no longer holds the bad policy: `kyverno-policies` keeps its own automated sync, so as soon as Kyverno answers again it applies whatever `main` holds. While the admission controller is at zero, Kyverno's policy webhook (`kyverno-policy-validating-webhook-cfg`, failing closed on the creation and update of policies) refuses any change to a policy, so the revert cannot sync yet either; first remove the bad policy by hand, which that webhook does not match (it covers creation and update, not deletion). Type the policy's name and kind as Checks, step 3, showed them, in a block of its own and not logged, since `read` waits for the answer:

    ```bash
    read -r -p 'Kind and name of the bad policy (for example: validatingpolicy require-labels): ' kind name && printf '%s %s\n' "${kind}" "${name}" > /dev/shm/rl-kyverno-bad-policy
    ```

    **Expected:** the prompt, then the shell prompt again. Then delete it:

    ```bash
    read -r kind name < /dev/shm/rl-kyverno-bad-policy
    case "${kind}" in
      validatingpolicy | imagevalidatingpolicy | mutatingpolicy | generatingpolicy | policyexception)
        kubectl get "${kind}" "${name}" --all-namespaces -o name 2>/dev/null | head -1
        if [ "${kind}" = policyexception ]; then kubectl -n kyverno delete policyexception "${name}"; else kubectl delete "${kind}" "${name}"; fi ;;
      *) echo "kind ${kind} not one of Kyverno's policy kinds: nothing deleted" ;;
    esac
    rm -f /dev/shm/rl-kyverno-bad-policy
    ```

    **Expected:** the object's name, then a `deleted` line. Then turn the syncs on again, `kyverno` first, then `root`:

    ```bash
    kubectl config set-context --current --namespace=argocd
    argocd app set kyverno --core --sync-policy automated --auto-prune --self-heal
    argocd app sync kyverno --core
    kubectl -n kyverno rollout status deployment/kyverno-admission-controller --timeout=5m
    argocd app set root --core --sync-policy automated --auto-prune --self-heal
    kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations | grep -i kyverno
    ```

    **Expected:** the sync `Succeeded`; the rollout reported as successfully rolled out; `root`'s command returns silently; the two resource webhook configurations listed again. `kyverno-policies` then syncs the reverted `main` (`argocd app get kyverno-policies --core` shows `Synced`). Set the context's namespace back:

    ```bash
    kubectl config set-context --current --namespace=default
    ```

    **Expected:** `Context "<context>" modified.`

### Checks after a fix

```bash
kubectl config set-context --current --namespace=argocd
kubectl -n kyverno get pods -o wide
kubectl get pods --all-namespaces --field-selector=status.phase!=Running,status.phase!=Succeeded
argocd app list --core
kubectl config set-context --current --namespace=default
```

**Expected:** Kyverno's pods `Running` and `Ready`, three admission controllers on three nodes; no pod left `Pending` or failing to create; every Application `Synced` and `Healthy`, with `root` and `kyverno` on automated sync. Policy Reporter posts nothing new to `#rl-security` for the workloads that were refused.

## Escalation

The operator runs every fix; there is no second responder in Phase 1. If neither fix lets pods start, the cause is not Kyverno: check the backstop (Checks, step 3) and the [incident response](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md) plan.

## Rehearsal

Rehearsed quarterly, in a local cluster, with the rollback drills of the [exercise program](../exercises.md). The first rehearsal comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its results go into the [step 6.1 spec](../specs/phase-1/6.1-kyverno.md).

1. **The cluster:** a local cluster with three nodes, a `root` Application with automated sync managing `kyverno` and `kyverno-policies`, Kyverno and the policies installed from the branch's manifests, and a `ValidatingPolicy` in `Deny` that refuses a test Deployment.
2. **Fix 1:** the refusing policy reverted in Git. Expected: the test Deployment's pods start once the revert syncs.
3. **Fix 2:** the admission controller scaled to zero with the webhooks in place. Expected: a pod create in a matched namespace times out; after steps 1 to 4 it succeeds, `root` does not put `kyverno` back, and the `backstop-` policies are still listed; after step 5 the webhooks return.
4. **The drain rule:** one node drained. Expected: two admission controllers still answer, and a pod create succeeds.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [Platform security](../phase-1-russetleaf-dev/adr/1035-platform-security.md): Kyverno's replicas, fail-closed webhooks and the backstop
- [Step 6.1 spec](../specs/phase-1/6.1-kyverno.md) and [step 4.7 spec](../specs/phase-1/4.7-cluster-access.md)
- `russetleaf-gitops`, `platform/kyverno-policies/README.md`: the policies, the exceptions and the move to enforce

## References

- Argo CD: ["argocd app set Command Reference"](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/) (`--sync-policy` "one of: manual (aliases of manual: none), automated", `--auto-prune`, `--self-heal`, `--core`), checked 2026-12-28
- Kubernetes: ["Dynamic Admission Control"](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/#matching-requests-namespaceselector) ("If the object is another cluster scoped resource, it never skips the webhook"), checked 2026-12-28
- Kubernetes: ["Validating Admission Policy"](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/), as quoted in the [step 6.1 spec](../specs/phase-1/6.1-kyverno.md), checked 2026-12-27
- Kyverno: ["Troubleshooting"](https://kyverno.io/docs/troubleshooting/) ("API server is blocked": the two resource webhooks deleted by name; "When Kyverno recovers, its webhooks will be recreated based on the currently-installed policies"), checked 2026-12-28
- Kyverno: `pkg/admissionpolicy/builder.go` on the `release-1.20` branch of `kyverno/kyverno` (the generated policy and its `vpol-` binding owned by the `ValidatingPolicy`), read by the verifier, checked 2026-12-28
- Kyverno: ["ValidatingPolicy"](https://kyverno.io/docs/policy-types/validating-policy/) (generating `ValidatingAdmissionPolicy` objects), as quoted in the [step 6.1 spec](../specs/phase-1/6.1-kyverno.md), checked 2026-12-27
