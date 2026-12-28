# Runbook: roll back Kyverno when it blocks deployments

> [!WARNING]
> **Drafted on 2026-12-28 and not yet checked by the verifier or rehearsed.** The commands come from Kyverno's and Kubernetes' documentation, read on the dates in [References](#references), and from the Kyverno manifests on the `russetleaf-gitops` branch `prep-6.1-kyverno` (step 6.1), but none has been run against a cluster for this runbook. The [rehearsal](#rehearsal) runs every fix in a local cluster first; until then, the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when Kyverno, the cluster's admission policy engine ([Phase 1 step 6.1](../phase-1-russetleaf-dev/plan.md#step-61-kyverno)), refuses requests it should allow: Argo CD syncs failing, pods not created, or every create and update in a namespace timing out because Kyverno is down. Kyverno's webhooks fail closed (`failurePolicy: Fail`, [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md)), so while no admission controller pod answers, the API server refuses every request those webhooks match, outside the namespaces they exclude (`kube-system`, `kyverno` and `argocd`).

What `russetleaf-gitops` holds:

| Object | Where | What matters here |
|---|---|---|
| Application `kyverno` | `bootstrap/onprem/kyverno.yaml`, chart values in `platform/kyverno/` | Three admission controller replicas, one per node, with a PodDisruptionBudget allowing one disruption; webhooks exclude `kube-system`, `kyverno` and `argocd` |
| Application `kyverno-policies` | `platform/kyverno-policies/` | The policies (`ValidatingPolicy`, `MutatingPolicy`, `GeneratingPolicy`, `ImageValidatingPolicy`), their exceptions in `kyverno`, and the backstop |
| The backstop | `platform/kyverno-policies/base/backstop/` | Hand-written `ValidatingAdmissionPolicy` objects named `backstop-<rule>`, which the API server evaluates itself, with no webhook; they stay in place through every fix here |

Kyverno creates its webhook configurations itself, from the policies installed, and also generates `ValidatingAdmissionPolicy` objects from its eligible `ValidatingPolicy` objects; those carry an owner reference to their policy. Kyverno's troubleshooting page: "When Kyverno recovers, its webhooks will be recreated based on the currently-installed policies."

There are two ways back, in order:

1. **Fix 1:** a revert in Git, which Argo CD syncs, when Kyverno answers but a policy or exception is wrong.
2. **Fix 2:** from the workstation, in an emergency, Kyverno's resource webhooks and the admission policies it generated deleted, so requests go through while the cause is found; the backstop stays.

## Symptoms

- Argo CD Applications failing to sync with messages that name a Kyverno policy and the webhook `validate.kyverno.svc-fail` (`denied the request`), or a webhook timeout (`context deadline exceeded`).
- Pods not created: Deployments, StatefulSets or Jobs whose ReplicaSets or Jobs report `FailedCreate` events naming Kyverno.
- Kyverno's admission controller pods not `Ready`, in `CrashLoopBackOff`, or missing.
- Policy Reporter posting a burst of new violations to `#rl-security` after a policy or chart change.

## Impact

While Kyverno's webhooks refuse or time out, no new pod starts in the namespaces they match: a node restart, a rollout or a CronJob run leaves its pods unscheduled, and WordPress cannot scale or replace a failed pod. Pods already running keep running. Argo CD and Kyverno themselves are never blocked, since their namespaces are excluded, so a revert in Git still syncs once Kyverno answers.

During Fix 2, Kyverno's policies are not enforced at all: the backstop still refuses images from unlisted registries, `cluster-admin` bindings outside its list and long-lived token Secrets once it is in `Deny`, but every other rule is off until Kyverno recreates its webhooks. Record the time Fix 2 starts and ends in the incident record ([incident response](incident-response.md)).

## Checks

From the workstation, with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`):

1. **Kyverno's pods and the webhooks it registered:**

    ```bash
    kubectl -n kyverno get deployments,pods -o wide
    kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations | grep -i kyverno
    kubectl -n kyverno logs deployment/kyverno-admission-controller --tail=30
    ```

    **Expected:** `kyverno-admission-controller` `3/3`, one pod on each of `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`, the background, cleanup and reports controllers `1/1`, and the webhook configurations `kyverno-resource-validating-webhook-cfg` and `kyverno-resource-mutating-webhook-cfg` among those listed. Pods not `Ready` with webhooks still registered is the case Fix 2 is for.

2. **What changed:** the last syncs of the two Applications and the commits they applied:

    ```bash
    argocd app history kyverno --core
    argocd app history kyverno-policies --core
    git -C ~/GitHub/russetleaf-gitops log --oneline -5 -- platform/kyverno platform/kyverno-policies bootstrap/onprem/kyverno.yaml bootstrap/onprem/kyverno-policies.yaml
    ```

    **Expected:** the commit that started the refusals, by its time; its policy or exception is the one to revert.

3. **Which policy refuses:** the refusal's message names it. For a refused pod, the controller's events:

    ```bash
    kubectl get events --all-namespaces --field-selector reason=FailedCreate --sort-by=.lastTimestamp | tail -20
    ```

    **Expected:** each line names the policy and its message. A policy name starting with `backstop-` is the backstop, not Kyverno: Fix 2 does not lift it, and the fix is a revert in Git of the backstop's change.

## Fixes

### Fix 1: revert in Git (Kyverno answers)

1. In `~/GitHub/russetleaf-gitops`, on a new branch, revert the commit found in Checks, step 2:

    ```bash
    git -C ~/GitHub/russetleaf-gitops switch main
    git -C ~/GitHub/russetleaf-gitops pull --ff-only
    git -C ~/GitHub/russetleaf-gitops switch -c fix-kyverno-revert
    git -C ~/GitHub/russetleaf-gitops revert --no-edit <commit>
    git -C ~/GitHub/russetleaf-gitops push -u origin fix-kyverno-revert
    ```

    **Expected:** `Your branch is up to date`, `Switched to a new branch 'fix-kyverno-revert'`, one revert commit, and the push printing the address for a pull request. The push asks for a touch of the security key that holds the SSH key.

2. Open the pull request, let its checks pass (`kyverno-test` among them), and squash-merge it, as `AGENTS.md` describes. Argo CD syncs `kyverno-policies` (or `kyverno`) automatically.

    **Expected:** `argocd app get kyverno-policies --core` shows `Synced` and `Healthy` within a few minutes, and the refused workload's pods start (Checks after a fix).

### Fix 2: delete Kyverno's resource webhooks (emergency)

Use this only while requests are refused or time out and Fix 1 cannot wait: Kyverno down, or a policy refusing what keeps the site up.

1. **Delete the two resource webhooks**, the ones Kyverno's troubleshooting page names; Kyverno's other webhooks serve its own objects and stay:

    ```bash
    kubectl delete validatingwebhookconfiguration kyverno-resource-validating-webhook-cfg
    kubectl delete mutatingwebhookconfiguration kyverno-resource-mutating-webhook-cfg
    ```

    **Expected:** a `deleted` line for each of the two webhook configurations. A `NotFound` means Kyverno had not registered it; go on.

2. **Delete the admission policies Kyverno generated**, which hold its rules inside the API server; list them first by their owner, so the backstop is never touched:

    ```bash
    kubectl get validatingadmissionpolicies -o custom-columns=NAME:.metadata.name,OWNER:.metadata.ownerReferences[0].kind
    ```

    **Expected:** each `backstop-<rule>` with `OWNER` `<none>`, and Kyverno's generated ones with `OWNER` `ValidatingPolicy`. Then delete only those owned by a `ValidatingPolicy`, with their bindings, which the API server removes with them through the owner reference:

    ```bash
    kubectl get validatingadmissionpolicies -o json \
      | jq -r '.items[] | select(.metadata.ownerReferences[0].kind == "ValidatingPolicy") | .metadata.name' \
      | xargs -r kubectl delete validatingadmissionpolicy
    kubectl get validatingadmissionpolicies,validatingadmissionpolicybindings
    ```

    **Expected:** one `deleted` line per generated policy, and the list showing only the three `backstop-` policies and their bindings.

3. **Stop Argo CD and Kyverno putting them back** while the cause is found, since Kyverno recreates its webhooks as soon as an admission controller answers:

    ```bash
    argocd app set kyverno --core --sync-policy none
    kubectl -n kyverno scale deployment kyverno-admission-controller --replicas 0
    ```

    **Expected:** the first command returns silently; `deployment.apps/kyverno-admission-controller scaled`. Pods refused earlier now start; their controllers retry within a few minutes.

4. **Bring Kyverno back** once the cause is fixed in Git (Fix 1): turn automated sync on again, which restores three replicas from the chart's values, and let Kyverno recreate its webhooks and generated policies:

    ```bash
    argocd app set kyverno --core --sync-policy automated --auto-prune --self-heal
    argocd app sync kyverno --core
    kubectl -n kyverno rollout status deployment/kyverno-admission-controller --timeout=5m
    kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations | grep -i kyverno
    ```

    **Expected:** the sync `Succeeded`, the rollout reported as `successfully rolled out`, and the two resource webhook configurations listed again.

### Checks after a fix

```bash
kubectl -n kyverno get pods -o wide
kubectl get pods --all-namespaces --field-selector=status.phase!=Running,status.phase!=Succeeded
argocd app list --core
```

**Expected:** Kyverno's pods `Running` and `Ready`, three admission controllers on three nodes; no pod left `Pending` or failing to create; every Application `Synced` and `Healthy`. Policy Reporter posts nothing new to `#rl-security` for the workloads that were refused.

## Escalation

The operator runs every fix; there is no second responder in Phase 1. If neither fix lets pods start, the cause is not Kyverno: check the backstop (Checks, step 3) and the [incident response](incident-response.md) plan.

## Rehearsal

Rehearsed quarterly, in a local cluster, with the rollback drills of the [exercise program](../exercises.md). The first rehearsal comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its results go into the [step 6.1 spec](../specs/phase-1/6.1-kyverno.md).

1. **The cluster:** a local cluster with three nodes, Kyverno and the policies installed from the branch's manifests, and a `ValidatingPolicy` in `Deny` that refuses a test Deployment.
2. **Fix 1:** the refusing policy reverted in Git. Expected: the test Deployment's pods start once the revert syncs.
3. **Fix 2:** the admission controller scaled to zero with the webhooks in place. Expected: a pod create in a matched namespace times out; after steps 1 to 3 it succeeds, the `backstop-` policies still listed; after step 4 the webhooks return.
4. **The drain rule:** one node drained. Expected: two admission controllers still answer, and a pod create succeeds.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [Platform security](../phase-1-russetleaf-dev/adr/1035-platform-security.md): Kyverno's replicas, fail-closed webhooks and the backstop
- [Step 6.1 spec](../specs/phase-1/6.1-kyverno.md)
- `russetleaf-gitops`, `platform/kyverno-policies/README.md`: the policies, the exceptions and the move to enforce

## References

- Argo CD: ["argocd app set Command Reference"](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/) (`--sync-policy` "one of: manual (aliases of manual: none), automated", `--auto-prune`, `--self-heal`, `--core`), checked 2026-12-28
- Kubernetes: ["Validating Admission Policy"](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/), as quoted in the [step 6.1 spec](../specs/phase-1/6.1-kyverno.md), checked 2026-12-27
- Kyverno: ["Troubleshooting"](https://kyverno.io/docs/troubleshooting/) ("API server is blocked": the two resource webhooks deleted by name; "When Kyverno recovers, its webhooks will be recreated based on the currently-installed policies"), checked 2026-12-28
- Kyverno: ["ValidatingPolicy"](https://kyverno.io/docs/policy-types/validating-policy/) (generating `ValidatingAdmissionPolicy` objects), as quoted in the [step 6.1 spec](../specs/phase-1/6.1-kyverno.md), checked 2026-12-27
