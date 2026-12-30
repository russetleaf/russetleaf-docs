# Chaos experiment: node disk fill

The experiment card for filling a node's ephemeral storage until the kubelet reports `DiskPressure`, one of the four experiments of [ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md), built in Phase 1 step 8.6. It states the hypothesis, the measures, the expected outcome, the blast radius and the abort condition before any run, and holds one row per run in its results table; each run also adds a results file `docs/chaos/<YYYY-MM-DD>-node-disk-fill.md`.

> [!IMPORTANT]
> Drafted on 2026-12-29 from the [step 8.6 spec](../specs/phase-1/8.6-chaos-and-postmortems.md), on its decision 3's recommended option (A: an unprivileged Job writing to an `emptyDir`). Decision 3 is **PENDING** the operator, since filling a production node's disk is a production change; the agent's settling of it on 2026-12-28 was withdrawn on 2026-12-29. Five points wait on the spec's pending decisions and are marked **PENDING** below: the method (decision 3), the experiment's name (decision 5), whether it runs in staging first (decision 1), whether its first run may be in production at all (decision 7) and whether it runs attended (decision 2). Nothing has been run.

- **Name:** `node-disk-fill`, and the Job `node-disk-fill-test`, by the spec's proposed `<target>-<fault>` rule and the [naming standard](../standards/naming.md)'s temporary test pod rule, **PENDING** the spec's decision 5.
- **Fault:** a node's ephemeral storage filled from inside one pod.
- **Node:** `rl-onprem-cp01`, which holds no Prometheus. It is chosen as the node expected to hold no MariaDB primary, but the primary can move to any node that runs a replica (a failover, a drain or a restart of the node that held it), so it may be on `rl-onprem-cp01` on the day of a run; the check before every run (below) confirms that it is not.
- **Method:** the spec's decision 3, recommended option A: a Job with no privilege, at the `restricted` Pod Security level, writing to an `emptyDir` (below), **PENDING** the spec's decision 3.

## Why this method

Chaos Mesh fills a disk only through Chaosd, which runs on physical machines: "This document describes how to use Chaosd to simulate disk faults" ([Simulate disk faults](https://chaos-mesh.org/docs/simulate-disk-pressure-in-physical-nodes/)). Talos takes no Chaosd, since "There are no GNU utilities, no shell, no SSH, no packages, nothing you could associate with any other distribution." ([Talos philosophy, v1.14](https://docs.siderolabs.com/talos/v1.14/learn-more/philosophy)), and Chaos Mesh's IOChaos only delays, fails or alters file calls. A pod that writes to an `emptyDir` fills the same filesystem the kubelet watches, needs no privilege and no Kyverno exception, and is the most likely way this cluster's disks fill: a runaway writer inside a pod.

What it tests, and what it does not: under `nodefs` pressure, "the kubelet sorts pods based on their total disk usage (`local volumes + logs and a writable layer of all containers`)" ([Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)), so the filler, the largest user, is expected to be evicted first. The experiment tests the kubelet's handling of a runaway pod; a disk filled from outside any pod (logs of a host service, images) is not tested.

## Hypothesis

In steady-state terms, "the measurable output of a system" ([principlesofchaos.org](https://principlesofchaos.org/)): while one pod fills `rl-onprem-cp01`'s ephemeral storage, the site keeps answering visitors as before, the kubelet evicts only the filler, the node refuses new pods while under pressure, the disk-pressure alert reaches Slack, and the node returns to normal by itself once the filler is gone.

## Steady-state measures

Started 10 minutes before the fault, as the baseline, and kept running until the node is back to normal; the same measures as step 7.11's node-failure drills ([step 7.11 spec](../specs/phase-1/7.11-node-failure-drills.md)):

- the light k6 load (constant arrival rate) on the site, with every failed request and its time;
- the once-a-second write loop through the database's primary Service, with any gap between writes;
- `kubectl get --raw /readyz` against the virtual IP every second;
- the outside uptime check and the alerts in Slack;
- step 8.1's burn rate, if step 8.1 is built;
- on the node: the use of its ephemeral partition, the `DiskPressure` condition and the `node.kubernetes.io/disk-pressure` taint, and the pods evicted.

## Expected outcome

| Measure | Expected |
|---|---|
| k6 failed requests | None beyond the baseline's rate |
| Write loop | No gap over 2 seconds |
| `/readyz` through the virtual IP | Every check answers |
| Pods evicted | Only `node-disk-fill-test`'s pod |
| Node condition and taint | `DiskPressure` `True` and the `node.kubernetes.io/disk-pressure:NoSchedule` taint once the kubelet's `nodefs.available` threshold is crossed (10% by default); both gone within 10 minutes of the eviction |
| Alert | The cluster's disk-pressure alert for the node fires in Slack and resolves |
| etcd | No alarm on any member |
| After the run | The node `Ready` with no taint, its pods unchanged apart from the filler |

## Blast radius

One node, `rl-onprem-cp01`, and the pods on it. The `emptyDir` lies on the node's ephemeral partition, which on Talos also holds the kubelet's and containerd's data and the node's etcd member, so the abort is set well before the partition is full. Whichever namespace the Job runs in, it fills the node's own disk, so a staging run on `rl-onprem-cp01` acts on the same disk as the production pods placed there.

## Abort condition and how to abort

Abort at once if any one of these is seen:

- the node's ephemeral partition at 95% used;
- any etcd alarm (`talosctl -n <rl-onprem-cp01-address> etcd alarm list` prints one);
- any pod other than the filler evicted;
- the site's failed requests above the baseline's rate for more than 1 minute.

To abort, delete the Job; its pod and the `emptyDir` with every file the filler wrote are deleted with it:

```bash
kubectl -n <namespace> delete job node-disk-fill-test --wait=true
```

Then check that the node's partition returns below the threshold and the taint is gone. The [chaos experiment runbook](../runbooks/chaos-experiment.md) (drafted 2026-12-30, **Planned**) gives the start, the watching and the abort in full.

## Where and when

- **Staging first:** **PENDING** the spec's decision 1. Under its options A and B, the first run is in `wordpress-staging` on `rl-onprem-cp01`; under C, in production only. Under every option, the run fills the disk that production shares (blast radius, above), so none is a non-production run in the sense of AWS REL12-BP04; the spec's decision 7 puts that departure, and the controls that prove the abort and the alert before the first run, to the operator (**PENDING**).
- **Production:** in the monthly maintenance window (the first Saturday, 09:00–13:00 New York time), noted in `#rl-onprem-alerts` before it starts, the Job in `wordpress`.
- **Attended or scheduled:** **PENDING** the spec's decision 2. Under its options B and C, this experiment always runs attended, since it acts on a whole node; under A, it also runs on a schedule.
- **Before every run:** step 7.11's read-only checks: three nodes `Ready`, one MariaDB primary and a replicating replica, three CoreDNS pods on three nodes, Argo CD `Synced`; the run does not start if any fails.
- **No MariaDB primary on the node:** before every run, the node of each MariaDB primary (the operator's `status.currentPrimary`, as `platform/mariadb/README.md` in `russetleaf-gitops` reads it) is listed, and the run does not start if any primary is on `rl-onprem-cp01`; running on another node, or moving the primary first, is then a change to this card, reviewed in a pull request.

    ```bash
    kubectl get mariadb -A -o jsonpath='{range .items[*]}{.metadata.namespace}{" "}{.status.currentPrimary}{"\n"}{end}' |
      while read -r ns pod; do
        kubectl -n "${ns}" get pod "${pod}" -o jsonpath='{.metadata.namespace}/{.metadata.name} {.spec.nodeName}{"\n"}'
      done
    ```

    **Expected:** one line for each MariaDB primary (`wordpress/mariadb-<n>`, and the staging database's when it exists), none of them ending in `rl-onprem-cp01`.

## The filler's manifest

The manifest the build adds to `russetleaf-gitops` with step 8.6's `platform/chaos-mesh/`, reviewed in a pull request like every change to the cluster; its image is set at the build (below). It writes 1 GiB every 30 seconds, slowly, so that the partition passes the kubelet's threshold by at most one step before the eviction; it sets no ephemeral-storage request or limit, since a limit would have the kubelet evict the pod at its own limit rather than at the node's threshold, and a `backoffLimit` of 0, so the evicted pod is not replaced.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: node-disk-fill-test
  namespace: <namespace>  # wordpress-staging or wordpress, PENDING decision 1
  labels:
    app.kubernetes.io/name: node-disk-fill-test
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 1800
  ttlSecondsAfterFinished: 3600
  template:
    metadata:
      labels:
        app.kubernetes.io/name: node-disk-fill-test
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/hostname: rl-onprem-cp01
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: fill
          image: <image-with-fallocate>@sha256:<digest>
          command:
            - sh
            - -c
            - |
              i=0
              while true; do
                i=$((i + 1))
                fallocate -l 1073741824 "/fill/block-${i}"
                df -P /fill
                sleep 30
              done
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: fill
              mountPath: /fill
      volumes:
        - name: fill
          emptyDir: {}
```

## For the build

- The image: one from step 6.1's allowed registries that has `sh` and `fallocate`, pinned by digest, and its `fallocate` checked with `-l` in bytes.
- The kubelet's eviction thresholds on `rl-onprem-cp01`, read from its configuration (`kubectl get --raw /api/v1/nodes/rl-onprem-cp01/proxy/configz`), against the defaults this card assumes (`nodefs.available<10%`, `imagefs.available<15%`), and that the `emptyDir`, the kubelet's data and containerd's share one filesystem on Talos.
- The name of the disk-pressure alert in the deployed rules, and that its `for` is shorter than the time the condition is expected to hold; if the filler is evicted and the condition clears first, the expected alert changes and this card says so.
- The labels step 6.1's `require-labels` policy asks for, and any `LimitRange` in the namespace that would add an ephemeral-storage limit to the pod.
- That `talosctl etcd alarm list` is the command the installed Talos version documents.

## Results

One row per run; each run's file holds the measured values beside the expected ones.

| Date | Environment | Outcome (held, partly held, not held) | Results file | Action items |
|---|---|---|---|---|
