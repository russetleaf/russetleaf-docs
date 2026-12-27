# Runbook: roll back a broken CoreDNS change

> [!WARNING]
> **Drafted on 2026-12-27 and not yet rehearsed.** The commands come from Kubernetes', CoreDNS's, Argo CD's and Sidero Labs' documentation, checked on the dates in [References](#references), and from the CoreDNS manifests in `russetleaf-gitops` (`platform/coredns`, step 4.5), but none has been run against a cluster for this runbook. The [rehearsal](#rehearsal) runs every fix in a local Talos-in-Docker cluster first; until then, the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when a change to CoreDNS, the cluster's DNS server, breaks name resolution after it was synced: a new image, a change to its Deployment, or a change to its configuration, the Corefile, in `russetleaf-gitops` (`platform/coredns/base/`). It also covers CoreDNS's objects deleted or replaced by a `talosctl upgrade-k8s`.

CoreDNS runs from the Argo CD Application `coredns`, in `kube-system`, from `platform/coredns/overlays/onprem` (step 4.5, decision log 2026-12-27). Talos deploys its own CoreDNS only during a fresh bootstrap, and `envs/onprem` in `russetleaf-infra` turns it off afterwards (`KubeCoreDNSConfig` `enabled = var.bootstrap_inline_manifests`). The objects:

| Object | Name | Settings that matter here |
|---|---|---|
| ConfigMap | `coredns` | The Corefile, with the `reload` plugin, so a change reaches the running pods without a restart |
| Deployment | `coredns` | Three replicas; required pod anti-affinity on `kubernetes.io/hostname`, so one pod per node; rolling update with `maxSurge: 0` and `maxUnavailable: 1` |
| PodDisruptionBudget | `coredns` | `maxUnavailable: 1`, `unhealthyPodEvictionPolicy: AlwaysAllow` |
| Service | `kube-dns` | `10.96.0.10`, the address every pod's resolver uses |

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
- **CoreDNS's objects deleted** (pruned by a `talosctl upgrade-k8s`): no DNS at all.

After step 4.7, `kubectl` signs in through Dex at `https://login.russetleaf.dev`, which depends on the cluster's own DNS through Cloudflare Tunnel; a token already cached keeps working until it expires (within the hour). If sign-in fails, use the break-glass admin kubeconfig as `docs/runbooks/lost-access.md` sets out (planned, step 4.7).

## Checks

From the workstation, with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`):

1. **CoreDNS's pods and objects:** how many pods run, on which nodes, and what the logs say:

    ```bash
    kubectl -n kube-system get deployment,pdb coredns
    kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide
    kubectl -n kube-system get endpointslice -l kubernetes.io/service-name=kube-dns
    kubectl -n kube-system logs -l k8s-app=kube-dns --tail=30 --prefix
    ```

    Healthy: the Deployment `3/3`, three pods `Running` and `Ready`, one on each of `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`, three endpoint addresses, and `ALLOWED DISRUPTIONS` `1`. A `NotFound` for the Deployment means its objects were deleted: go to Fix 2, step 2. Log lines from `plugin/reload` report a Corefile that failed to load; lines from `plugin/errors` report failing queries.

2. **What changed:** the last syncs of the `coredns` Application, the commits they applied, and the Deployment's revisions:

    ```bash
    kubectl config set-context --current --namespace=argocd
    argocd app history coredns --core
    git -C ~/GitHub/russetleaf-gitops log --oneline -5 -- platform/coredns bootstrap/onprem/coredns.yaml
    kubectl -n kube-system rollout history deployment/coredns
    ```

    Note the commit that broke CoreDNS (`<sha>`) and the commit before it, the last good one (`<good-sha>`). A change to the image or to `base/deployment.yaml`'s pod template appears as a new Deployment revision; a change to `base/configmap.yaml` does not.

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

    Healthy: each lookup through the Service names the server `10.96.0.10`; `kubernetes.default.svc.cluster.local` resolves to `10.96.0.1` and `github.com` to public addresses; each CoreDNS pod, asked directly, answers `10.96.0.1`; and the namespace is deleted. A pod that times out or answers `SERVFAIL` is broken. Cluster names that resolve while `github.com` fails point to the `forward` part of the Corefile, or to the router, `10.10.0.1`, which CoreDNS forwards to.

4. **Which fix:** if Argo CD's pods run (`kubectl -n argocd get pods`) and step 3 resolved both names through `10.96.0.10`, use Fix 1. Otherwise use Fix 2: for a new Deployment revision found in step 2, Fix 2, step 1; for a Corefile change, a deleted object or anything else, Fix 2, step 2.

## Likely causes

- **A CoreDNS image update** (`newTag` in `platform/coredns/base/kustomization.yaml`, usually a Renovate pull request) that fails to start or behaves differently.
- **A Corefile change** in `platform/coredns/base/configmap.yaml`: a plugin misspelled or removed, a wrong `forward` target, a change to the `kubernetes` plugin's zones.
- **A Deployment change** in `platform/coredns/base/deployment.yaml`: a memory limit too low (pods `OOMKilled`), a probe on the wrong port, an affinity or toleration change that leaves pods `Pending`.
- **A `talosctl upgrade-k8s` before the hand-over was finished:** with Talos's CoreDNS off, an upgrade prunes every CoreDNS object still in Talos's inventory, and before the hand-over it applies Talos's own two-replica Deployment over Argo CD's (`russetleaf-infra`, `envs/onprem` README, "Handing Cilium, Argo CD and CoreDNS over to Argo CD").
- **Not CoreDNS:** the router (`10.10.0.1`) not answering, so only outside names fail, or pod networking down, so nothing reaches `10.96.0.10`: for the latter, use the [Cilium rollback runbook](rollback-cilium.md).

## Fixes

Whatever the fix, never drain or restart a second node while CoreDNS is being repaired: see [Draining nodes](#draining-nodes).

### Fix 1: revert in Git and sync (names still resolve)

1. **Revert the change** in `russetleaf-gitops`: a revert of the commit found in Checks, step 2, through a pull request as an emergency change ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)), merged once its checks pass:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    git switch main && git pull
    git switch -c revert-coredns-<short-sha>
    git revert --no-edit <sha>
    git push -u origin revert-coredns-<short-sha>
    ```

2. **Sync CoreDNS by hand** once the revert is on `main`, after refreshing so Argo CD sees it:

    ```bash
    argocd app get coredns --core --hard-refresh
    argocd app sync coredns --core --timeout 300
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    ```

    Expected: `Phase: Succeeded`, the rollout status reporting `deployment "coredns" successfully rolled out`, and the `coredns` Application `Synced` and `Healthy`. If the refresh or the sync fails with an error that names `github.com` or `argocd-repo-server`, Argo CD cannot resolve names: use Fix 2.

3. **If the change was to the Corefile,** restart the pods so each one starts with the restored Corefile rather than waiting for the `reload` plugin:

    ```bash
    kubectl -n kube-system rollout restart deployment/coredns
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    ```

4. **Check** as in [Checks after a fix](#checks-after-a-fix).

Argo CD's own rollback (`argocd app rollback coredns <id>`) is also available, since the Application has no automated sync and Argo CD refuses a rollback only for "an application with automated sync enabled". It is not used: it needs the repo server like any sync, and it leaves `main` ahead of the cluster, while the project's rule is a revert in Git ([ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md)).

### Fix 2: roll back from the workstation (Argo CD cannot sync)

1. **A change to the pod template** (a new image, resources, probes, affinity): roll the Deployment back to its previous revision:

    ```bash
    kubectl -n kube-system rollout undo deployment/coredns
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    ```

    Expected: `deployment.apps/coredns rolled back`, then `deployment "coredns" successfully rolled out`. With `maxSurge: 0`, the Deployment replaces one pod at a time, each on its own node. `rollout undo` restores only the pod template: Kubernetes states that "when you roll back to an earlier revision, only the Deployment's Pod template part is rolled back". A change to the ConfigMap, the PodDisruptionBudget, the Service or the replica count stays; for those, go on to step 2.

2. **A change to the Corefile, a deleted object, or anything else:** apply the last good commit's manifests directly, from a temporary worktree of the workstation's clone. The workstation resolves names through its own resolver, so `git fetch` works while the cluster's DNS is down. First see what the apply would change:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    git fetch origin
    good="$(mktemp -d)"
    git worktree add --detach "${good}" <good-sha>
    kubectl diff --server-side -k "${good}/platform/coredns/overlays/onprem"
    ```

    Expected: the diff shows the broken change reversed, and nothing else (a missing object appears in full). Then apply, and restart the pods so each one starts with the restored Corefile:

    ```bash
    kubectl apply --server-side --force-conflicts -k "${good}/platform/coredns/overlays/onprem"
    kubectl -n kube-system rollout restart deployment/coredns
    kubectl -n kube-system rollout status deployment/coredns --timeout=300s
    git worktree remove "${good}"
    ```

    Expected: each object `serverside-applied`, then `deployment "coredns" successfully rolled out`. The apply runs under `kubectl`'s own field manager; Argo CD's next sync takes the fields back, since Argo CD applies with `--force-conflicts`.

3. **Revert in Git** as in Fix 1, step 1, so that Argo CD does not apply the broken change again; until then the `coredns` Application shows `OutOfSync`, which is expected.
4. **Sync once Argo CD works again,** as in Fix 1, step 2, so the cluster matches `main` and Argo CD owns every field again.
5. **Check** as in [Checks after a fix](#checks-after-a-fix).

### Fix 3: return to Talos's own CoreDNS (last resort)

> [!WARNING]
> An outline, **not rehearsed**, for when Fix 1 and Fix 2 both fail (the workstation's clone or GitHub unavailable as well, for example). It changes the Talos machine configuration, so declare an incident in `#rl-critical` first and follow `docs/runbooks/emergency-change.md` (planned, step 7.14). The rehearsal confirms each step before this is relied on.

Talos's manifest controller creates only the objects that are missing; it never changes an existing one on its own (`russetleaf-infra`, `envs/onprem` README). Turning Talos's CoreDNS back on therefore does nothing while broken objects of the same names exist, so they are deleted first.

1. **Delete the broken objects** that Talos re-creates, leaving the Service `kube-dns`, so `10.96.0.10` stays as it is:

    ```bash
    kubectl -n kube-system delete deployment coredns
    kubectl -n kube-system delete configmap coredns
    ```

2. **Turn Talos's CoreDNS on:** plan and apply `envs/onprem` in `russetleaf-infra` with `-var bootstrap_inline_manifests=true`, by that folder's README (the AWS sign-in, the state passphrase from Bitwarden, and the plan checked with `tools/check_plan.py` before the apply). The variable also puts back the inline manifests of Cilium, Argo CD and the root Application; Talos creates nothing from them, since their objects exist. Sidero Labs' reference for `KubeCoreDNSConfig`: "By default, CoreDNS deployment is enabled. Set to false to disable the CoreDNS deployment."
3. **Wait for Talos's objects:** the Deployment `coredns` returns with Talos's settings (two replicas, the soft anti-affinity), and its pods become `Ready`. Check as in [Checks after a fix](#checks-after-a-fix), except that two pods are expected, and they may share a node.
4. **Leave Talos's CoreDNS alone until it is handed back:** no sync of the `coredns` Application, and no `talosctl upgrade-k8s`, which re-applies every bootstrap manifest with forced ownership ("Talos forces ownership of all fields it applies, even if they have a different field manager"), Cilium's and Argo CD's included.
5. **Hand CoreDNS back to Argo CD** once the broken change is reverted in Git: the hand-over in `russetleaf-infra`'s `envs/onprem` README ("Handing Cilium, Argo CD and CoreDNS over to Argo CD"): a sync of `coredns`, `envs/onprem` applied with the default `bootstrap_inline_manifests = false`, and the CoreDNS objects removed from Talos's inventory with `tools/talos_handover.py`, until a `talosctl upgrade-k8s --dry-run` prunes nothing.

### Checks after a fix

1. **Three pods on three nodes:**

    ```bash
    kubectl -n kube-system get deployment,pdb coredns
    kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide
    ```

    Expected: the Deployment `3/3`; three pods `Running` and `Ready`, on `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`, one each; the PodDisruptionBudget's `ALLOWED DISRUPTIONS` `1`. A pod `Pending` while its node is down is expected, and it starts when the node returns.

2. **Names resolve:** run the block in Checks, step 3, again. Expected: both names resolve through `10.96.0.10`, each of the three pods answers directly, and the namespace `dns-test` is deleted.
3. **The cluster recovers:** `kubectl -n argocd get applications` shows the Applications `Synced` again (an Application left `OutOfSync` by the incident syncs by hand), and the alerts in [Symptoms](#symptoms) resolve.

## Draining nodes

Drain, restart or upgrade one node at a time. Each node runs one CoreDNS pod, and with no fourth node, the pod of a drained node stays `Pending` until that node accepts pods again (`kubectl uncordon`). The PodDisruptionBudget allows one pod down at a time, so while the first node's pod is `Pending`, the budget refuses the eviction of a second, and a second drain waits. Before the next node, check that `kubectl -n kube-system get pdb coredns` shows `ALLOWED DISRUPTIONS` `1` and all three pods are `Ready`.

The budget does not block a drain because of a broken pod: with `unhealthyPodEvictionPolicy: AlwaysAllow`, a running pod that is not yet healthy "can be evicted regardless of whether the criteria in a PDB is met", which Kubernetes describes as the way "cluster managers can easily evict misbehaving applications", such as pods in `CrashLoopBackOff`.

During a CoreDNS incident, drain nothing until [Checks after a fix](#checks-after-a-fix) pass: a drained node takes one of the pods that still answer.

## Escalation

If no fix brings name resolution back: declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)), if not already declared, and use Fix 3. Beyond that, rebuild the cluster ([disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)), where Talos's CoreDNS serves DNS during the bootstrap until Argo CD takes it over.

## Rehearsal

Rehearsed quarterly, in a local Talos-in-Docker cluster, with the rollback drills of the [exercise program](../exercises.md). The first rehearsal comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its results go into the [step 4.5 spec](../specs/phase-1/4.5-database-and-cache.md).

1. **The cluster:** `talosctl cluster create docker --name rl-rehearsal --workers 2`, so the cluster has the three nodes the required anti-affinity needs, with Argo CD following a temporary branch of `russetleaf-gitops`, as in the [step 3.1 rehearsal](../specs/phase-1/3.1-gitops-argocd.md#rehearsal-results), and CoreDNS handed over to Argo CD by the `envs/onprem` README's procedure.
2. **Fix 1:** a harmless change (a pod annotation) synced, then reverted in Git and synced. Expected: one pod replaced at a time, and every lookup answered throughout.
3. **Fix 2, step 1:** an image tag that does not exist, synced. Expected: the rollout stops with one pod in `ErrImagePull` and two serving, then `rollout undo` restores three pods.
4. **Fix 2, step 2, a Corefile that does not parse:** synced. Expected: a `plugin/reload` error in the logs, lookups still answered, and after `kubectl -n kube-system rollout restart deployment/coredns`, one pod failing and two serving; the direct apply restores three.
5. **Fix 2, step 2, a Corefile that is valid but wrong** (`forward . 192.0.2.1`, an address reserved for documentation): synced. Expected: within about two minutes and with no rollout, outside names fail on all three pods while cluster names resolve; the direct apply restores them. Record the time the `reload` plugin took.
6. **Fix 2, step 2, deleted objects:** the Deployment and the ConfigMap deleted. Expected: the direct apply re-creates them.
7. **The drain rule:** one node drained, then a second. Expected: the first node's pod `Pending`; the second drain refused by the budget until `kubectl uncordon` returns the first node to service.
8. **Fix 3:** the Deployment and ConfigMap deleted, and Talos's CoreDNS turned on in the rehearsal cluster's machine config. Expected, to be confirmed: Talos re-creates them without a `talosctl upgrade-k8s`. Then the hand-back, until a dry run prunes nothing.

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
- CoreDNS: ["reload"](https://coredns.io/plugins/reload/) (a 30-second check; an invalid Corefile leaves the old configuration running), checked 2026-12-27
- Kubernetes: ["ConfigMaps"](https://kubernetes.io/docs/concepts/configuration/configmap/) (mounted ConfigMaps are updated automatically, after the kubelet's sync period and cache delay), checked 2026-12-27
- Kubernetes: ["Debugging DNS Resolution"](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/) (the test pod's image, `nslookup`, the `k8s-app=kube-dns` label), checked 2026-12-27
- Kubernetes: ["Deployments"](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) (rolling back; "only the Deployment's Pod template part is rolled back"), checked 2026-12-27
- Kubernetes: ["kubectl drain"](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/), checked 2026-12-27
- Kubernetes: ["Specifying a Disruption Budget for your Application"](https://kubernetes.io/docs/tasks/run-application/configure-pdb/) (`unhealthyPodEvictionPolicy: AlwaysAllow`), checked 2026-12-27
- Sidero Labs: ["KubeCoreDNSConfig"](https://docs.siderolabs.com/talos/v1.14/reference/configuration/kubernetes/kubecorednsconfig), checked 2026-12-27
- Sidero Labs: ["Upgrading Kubernetes"](https://docs.siderolabs.com/kubernetes-guides/advanced-guides/upgrading-kubernetes) (bootstrap manifests re-applied by server-side apply with forced ownership; pruning; the inventory), checked 2026-12-27
