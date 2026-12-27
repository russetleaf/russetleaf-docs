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

2. **What changed:** the last syncs of the `cilium` Application and the commit they applied:

    ```bash
    kubectl config set-context --current --namespace=argocd
    argocd app history cilium --core
    git -C ~/GitHub/russetleaf-gitops log --oneline -5 -- platform/cilium bootstrap/onprem/cilium.yaml
    ```

3. **Whether Argo CD can sync:** its pods running, and the `cilium` Application showing a sync status rather than an error:

    ```bash
    kubectl -n argocd get pods
    kubectl -n argocd get application cilium
    ```

    If Argo CD's pods run and the Application answers, use Fix 1; otherwise Fix 2.

## Likely causes

- A Cilium chart upgrade (`targetRevision` in `bootstrap/onprem/cilium.yaml`) that changed a default or needs a values change.
- A values change in `platform/cilium/overlays/onprem/values.yaml`.
- A Talos or kernel change on the nodes that the new Cilium version does not support.

## Fixes

### Fix 1: revert in Git and sync (Argo CD can sync)

1. **Revert the change** in `russetleaf-gitops`: a revert of the commit found in Checks, step 2, through a pull request as an emergency change ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)), merged once its checks pass:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    git switch main && git pull
    git switch -c revert-cilium-<short-sha>
    git revert --no-edit <sha>
    git push -u origin revert-cilium-<short-sha>
    ```

2. **Sync Cilium by hand** once the revert is on `main`, after refreshing so Argo CD sees it:

    ```bash
    argocd app get cilium --core --hard-refresh
    argocd app sync cilium --core --timeout 300
    kubectl -n kube-system rollout status ds/cilium --timeout=300s
    ```

    Expected: `Phase: Succeeded`, the rollout status reporting the DaemonSet rolled out, and the `cilium` Application `Synced` and `Healthy`.

### Fix 2: roll back Cilium's workloads from the workstation (Argo CD cannot sync)

1. **Roll back the DaemonSet,** and the operator's Deployment if the change touched it, to their previous revision ([Cilium's upgrade guide](https://docs.cilium.io/en/stable/operations/upgrade/)):

    ```bash
    kubectl -n kube-system rollout undo daemonset/cilium
    kubectl -n kube-system rollout status ds/cilium --timeout=300s
    kubectl -n kube-system rollout undo deployment/cilium-operator
    ```

    This reverts only the workloads' pod templates, not ConfigMaps such as `cilium-config`. A broken value in `cilium-config` stays until Fix 1 applies the reverted values.
2. **Revert in Git** as in Fix 1, step 1, so that Argo CD does not apply the broken change again; until then the `cilium` Application shows `OutOfSync`, which is expected.
3. **Sync once Argo CD works again,** as in Fix 1, step 2, so the ConfigMaps match the reverted values too.

## Escalation

If neither fix brings the nodes back to `Ready`: declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)). The last resort is applying the previous Cilium version's manifests directly from the workstation (`helm template` of the previous chart version with the previous values, then `kubectl apply --server-side --force-conflicts`), which has **not** been rehearsed; beyond that, rebuilding the cluster ([disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)).

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [Step 3.1 spec](../specs/phase-1/3.1-gitops-argocd.md): the `cilium` Application, and the rehearsal of both fixes

## References

- Argo CD: ["FAQ"](https://argo-cd.readthedocs.io/en/stable/faq/) (Helm used only as a template mechanism), checked 2026-12-15
- Argo CD: ["Helm"](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/), checked 2026-12-15
- Cilium: ["Upgrade Guide"](https://docs.cilium.io/en/stable/operations/upgrade/) (`kubectl rollout undo daemonset/cilium`), checked 2026-12-15
