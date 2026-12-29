# Runbook: restore lost or corrupted data

- **Alert:** none (a runbook for a situation, not an alert)
- **Severity:** critical
- **Components:** MariaDB and MariaDB Operator (`platform/mariadb`), the backup bucket `rl-onprem-db-backups-9qod2kqx`, the media bucket, the rotation job, Valkey (the object cache)
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md), [ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md), [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md) and the manifests in `russetleaf-gitops` (`platform/mariadb`), and not yet run against a cluster. **Open point:** MariaDB Operator v26.10.2's documentation shows `targetRecoveryTime` only with `backupRef`, so Fix 1, step 3, checks the `Restore` CRD in the cluster before the restore relies on `s3` with `targetRecoveryTime`. WordPress runs as a Deployment from step 5.2 (not yet merged) until step 6.2 replaces it with a Rollout, so the `deployment/wordpress` commands change then. A verifier checks every command against the vendors' documentation before the operator follows it, and the first drill ([Rehearsal](#rehearsal)) runs every fix; until then the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when russetleaf.dev's data is lost or corrupted: posts or settings deleted or overwritten, a plugin or a `schema-change` release that damaged the database, or media files deleted or replaced. The [rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy) sets the ways back:

1. **Fix 1, the database:** a MariaDB restore from the logical dumps in S3 (every 6 hours, kept 30 days, so at most 6 hours lost), with a `Restore` resource and `targetRecoveryTime`; then the current passwords re-applied by the rotation job, and the object cache flushed.
2. **Fix 2, media files:** S3 objects returned to their previous versions in the media bucket.
3. **RDS** (snapshots, point-in-time restore) belongs to aws.russetleaf.dev, in Phase 3.

The dump holds only the `wordpress` database, not the `mysql` schema, so a restore brings back no user or password ([`platform/mariadb/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/mariadb/README.md), "How the passwords behave"). [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md) still has the current passwords re-applied after every restore, so the procedure does not depend on what a dump holds. The object cache is flushed afterwards, since Valkey still holds values from before the restore (WP-CLI: "Flushes the object cache.").

Never restore an etcd snapshot to recover data: it takes the whole cluster back, and the data is not in etcd.

## Symptoms

- Content missing or wrong on the site, reported or seen in the admin area.
- Database errors on the site after a release or a plugin change.
- Images missing (`404` from `media.russetleaf.dev`) or replaced.

## Impact

Data written since the backup the restore uses is lost: comments, posts and settings. While the restore runs, WordPress is stopped (Fix 1, step 6), so the site is down while the restore runs. A SEV1 under `incident-response.md` in `russetleaf-gitops`: data is at risk.

## Checks

From the workstation, with the WireGuard tunnel up and the operator's kubeconfig:

```bash
nmcli connection up rl-onprem-vpn
kubectl -n wordpress get mariadb mariadb
kubectl -n wordpress get backups
```

**Expected:** `Connection successfully activated` (or an error that it is already active); the `MariaDB` `mariadb` `READY` `True`; the `Backup` `wordpress-6h`.

1. **The AWS session,** changing nothing:

    ```bash
    aws sts get-caller-identity --profile rl-onprem-readonly --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    ```

    **Expected:** `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_read-only_<suffix>/<session name>`. If it fails, sign in with the next block, on its own and not logged: the AWS access portal, `https://russetleaf.awsapps.com/start`, asks for the IAM Identity Center user's name and password from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of the primary YubiKey, and its FIDO2 PIN from `YubiKeys - PINs` if the browser asks:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    **Expected:** `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

2. **The dumps available,** newest last:

    ```bash
    aws s3 ls --profile rl-onprem-readonly "s3://rl-onprem-db-backups-9qod2kqx/mariadb/" | sort | tail -12
    ```

    **Expected:** the last dumps, each `backup.<UTC time>.sql.gz`. Choose the time to restore to: the last moment known good, in UTC (for a `schema-change` release, just before the promotion workflow's backup finished). The restore does not stop at that moment: the operator restores the newest whole dump taken at or before it ("Only backups strictly before or at `targetRecoveryTime` will be matched."), so everything written after that dump is lost. Note the dump that matches.

3. **Which fix:** database content, Fix 1; media files, Fix 2 (no command). **Expected:** one fix chosen and noted in the incident thread; both, if the database and the media were damaged.

## Likely causes

- **A release or plugin update** that changed or damaged the database (a `schema-change` release).
- **A mistake in the admin area or with `wp-cli`** (content deleted or overwritten).
- **A compromise** (injected content, a rogue administrator): use `wordpress-compromise.md` (planned, step 7.14) first, preserving evidence; the restore comes later in that runbook.

## Fixes

### Fix 1: restore MariaDB from a dump

**Risk:** high: it replaces the database's content with the dump's. **Reversible:** only through the backup taken in step 2. **Command,** recorded in the incident thread.

1. **Declare the incident** in `#rl-critical`, and write down the chosen restore time and the dump it matches (no command). **Expected:** the incident thread open, with both in its first message.

2. **Back up the current state first,** so the restore can be undone and the damaged data examined later:

    ```bash
    job="wordpress-6h-manual-$(date -u +%Y%m%d%H%M)"
    kubectl -n wordpress create job --from=cronjob/wordpress-6h "${job}"
    kubectl -n wordpress wait "job/${job}" --for=condition=Complete --timeout=600s
    aws s3 ls --profile rl-onprem-readonly "s3://rl-onprem-db-backups-9qod2kqx/mariadb/" | sort | tail -1
    ```

    **Expected:** the Job created, `condition met`, and the newest dump named for the current UTC time.

3. **Check the `Restore` resource's fields** at the operator's installed version, read-only:

    ```bash
    kubectl explain restore.spec --api-version=k8s.mariadb.com/v1alpha1 | grep -E '^ +(s3|targetRecoveryTime|backupRef|mariaDbRef|database)'
    kubectl explain restore.spec.s3 --api-version=k8s.mariadb.com/v1alpha1 | grep -E '^ +(bucket|prefix|endpoint|region|tls|accessKeyIdSecretKeyRef|secretAccessKeySecretKeyRef)'
    ```

    **Expected:** `mariaDbRef`, `s3` and `targetRecoveryTime` among the fields of `spec`, and the seven fields of `s3`. If `targetRecoveryTime` or `s3` is missing, stop: the manifest below does not apply, and the restore is written with the fields the CRD shows (escalate).

4. **Create the restore key's Secret,** from the restore IAM user, which may only list and read the bucket (`platform/mariadb/tests/restore-test.yaml` holds the same `ExternalSecret`). First check, read-only, that its Secrets Manager entry exists (the name only, no value):

    ```bash
    aws secretsmanager describe-secret --profile rl-onprem-readonly --region us-east-1 --secret-id rl/onprem/wordpress/db-restore-access-key --query Name --output text
    ```

    **Expected:** `rl/onprem/wordpress/db-restore-access-key`. A `ResourceNotFoundException` means the restore key was never created or was deleted: stop, and create it with `russetleaf-infra/envs/onprem` (`iam.tf`, `secrets.tf`) before going on. Then the `ExternalSecret`:

    ```bash
    kubectl apply -f - <<'EOF'
    apiVersion: external-secrets.io/v1
    kind: ExternalSecret
    metadata:
      name: mariadb-restore-s3
      namespace: wordpress
    spec:
      refreshInterval: 1h
      secretStoreRef:
        kind: ClusterSecretStore
        name: external-secrets-aws
      target:
        name: mariadb-restore-s3
        creationPolicy: Owner
      data:
        - secretKey: access-key-id
          remoteRef:
            key: rl/onprem/wordpress/db-restore-access-key
            property: access_key_id
        - secretKey: secret-access-key
          remoteRef:
            key: rl/onprem/wordpress/db-restore-access-key
            property: secret_access_key
    EOF
    kubectl -n wordpress wait externalsecret mariadb-restore-s3 --for=condition=Ready --timeout=120s
    ```

    **Expected:** `externalsecret.external-secrets.io/mariadb-restore-s3 created`, then `condition met`.

5. **Enter the restore time** at the prompt, in a block of its own, not logged; the prompt is `Restore the newest dump at or before (UTC, such as 2027-01-15T06:30:00Z):`, and the answer is the time from Checks, step 2, typed in that form:

    ```bash
    read -r -p 'Restore the newest dump at or before (UTC, such as 2027-01-15T06:30:00Z): ' t && printf '%s\n' "${t}" >/dev/shm/rl-restore-time
    ```

    **Expected:** no output.

6. **Stop WordPress,** so nothing writes to the database while it is replaced. The Applications `wordpress` and `root` sync automatically with `selfHeal`, which would put the replicas back at once, so their automated sync is turned off first, `root` before `wordpress` (`root` would otherwise restore `wordpress`'s policy from Git); both are recorded in the incident thread, and step 8 turns them back on:

    ```bash
    kubectl config set-context --current --namespace=argocd >/dev/null
    argocd login --core
    argocd app set root --core --sync-policy none
    argocd app set wordpress --core --sync-policy none
    kubectl -n wordpress scale deployment/wordpress --replicas=0
    kubectl -n wordpress wait pod -l app.kubernetes.io/name=wordpress --for=delete --timeout=300s
    kubectl -n wordpress get deployment wordpress
    ```

    **Expected:** no error from `argocd login --core` or from the two `argocd app set` lines; `deployment.apps/wordpress scaled`; the wait returns once the pods are gone (or at once, with `no matching resources found`); the Deployment with `READY` `0/0`. The site answers with Cloudflare's error page until step 8. Whether self-heal holds off exactly this way is confirmed at the first drill.

7. **Restore,** with a `Restore` named for the time it runs:

    ```bash
    t="$(cat /dev/shm/rl-restore-time 2>/dev/null)"
    name="wordpress-restore-$(date -u +%Y%m%d%H%M)"
    if [[ "${t}" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]]; then
      sed -e "s/@NAME@/${name}/" -e "s/@TIME@/${t}/" <<'EOF' | kubectl apply -f -
    apiVersion: k8s.mariadb.com/v1alpha1
    kind: Restore
    metadata:
      name: @NAME@
      namespace: wordpress
    spec:
      mariaDbRef:
        name: mariadb
      targetRecoveryTime: "@TIME@"
      s3:
        bucket: rl-onprem-db-backups-9qod2kqx
        prefix: mariadb
        endpoint: s3.us-east-1.amazonaws.com
        region: us-east-1
        accessKeyIdSecretKeyRef:
          name: mariadb-restore-s3
          key: access-key-id
        secretAccessKeySecretKeyRef:
          name: mariadb-restore-s3
          key: secret-access-key
        tls:
          enabled: true
      podSecurityContext:
        runAsNonRoot: true
        runAsUser: 999
        runAsGroup: 999
        fsGroup: 999
        seccompProfile:
          type: RuntimeDefault
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        runAsNonRoot: true
    EOF
      kubectl -n wordpress wait "restore/${name}" --for=condition=Complete --timeout=1800s
      kubectl -n wordpress get "restore/${name}"
    else
      echo "time: ${t:-NONE}, not in the form 2027-01-15T06:30:00Z: nothing restored"
    fi
    ```

    **Expected:** `restore.k8s.mariadb.com/wordpress-restore-<time> created`; `condition met` within 30 minutes; the `Restore` with `COMPLETE` `True`. The security contexts are the backup's, which the restore Job inherits. If the wait times out, read the Job's logs (`kubectl -n wordpress logs job/<restore name>`) and escalate; WordPress stays stopped meanwhile.

8. **Start WordPress again,** by turning automated sync back on for `wordpress`, then `root`, with the policies Git holds for both (automated, prune and self-heal), so Argo CD restores the replicas from Git:

    ```bash
    argocd app set wordpress --core --sync-policy automated --auto-prune --self-heal
    argocd app set root --core --sync-policy automated --auto-prune --self-heal
    argocd app wait wordpress --core --sync --health --timeout 600
    kubectl -n wordpress get deployment wordpress
    kubectl config set-context --current --namespace=default >/dev/null
    ```

    **Expected:** no error from the two `argocd app set` lines; `wordpress` reported `Synced` and `Healthy`; the Deployment back at its replica count from Git (`2/2`). `kubectl -n argocd get application root wordpress -o jsonpath='{range .items[*]}{.metadata.name} {.spec.syncPolicy.automated}{"\n"}{end}'` shows both with `prune` and `selfHeal` `true`.

9. **Re-apply the current passwords,** by a run of the rotation job by hand:

    ```bash
    job="secret-rotation-manual-$(date -u +%Y%m%d%H%M)"
    kubectl -n wordpress create job --from=cronjob/secret-rotation "${job}"
    kubectl -n wordpress logs -f --pod-running-timeout=2m "job/${job}"
    ```

    **Expected:** `job.batch/secret-rotation-manual-<time> created`, then the log's headings, ending with `Rotated: wordpress users (wordpress_<a or b> now active) root valkey`. If it fails, follow `SecretRotationFailed.md` in `russetleaf-gitops`.

10. **Flush the object cache:**

    ```bash
    kubectl -n wordpress exec deploy/wordpress -- wp cache flush
    ```

    **Expected:** `Success: The cache was flushed.` (The rotation run restarts Valkey too, which empties it; the flush makes sure.)

11. **Remove the restore key's Secret,** and the time file:

    ```bash
    kubectl -n wordpress delete externalsecret mariadb-restore-s3
    rm -f /dev/shm/rl-restore-time
    ```

    **Expected:** `externalsecret.external-secrets.io "mariadb-restore-s3" deleted`; its Secret goes with it (`creationPolicy: Owner`).

12. **Check** with [Checks after a fix](#checks-after-a-fix).

### Fix 2: return media files to their previous versions

**Risk:** low: S3 keeps every version. **Reversible:** yes. **Command.**

1. **The media bucket's name,** read-only:

    ```bash
    aws s3api list-buckets --profile rl-onprem-readonly --query "Buckets[?starts_with(Name, 'rl-onprem-media-')].Name" --output text
    ```

    **Expected:** one name, `rl-onprem-media-<suffix>`. Then enter it and the object's key (the path after `https://media.russetleaf.dev/`) at the prompts, in a block of its own, not logged; the prompts are `Media bucket:` and `Object key:`:

    ```bash
    read -r -p 'Media bucket: ' b && printf '%s\n' "${b}" >/dev/shm/rl-media-bucket
    read -r -p 'Object key: ' k && printf '%s\n' "${k}" >/dev/shm/rl-media-key
    ```

    **Expected:** no output.

2. **The object's versions and delete markers,** read-only:

    ```bash
    b="$(cat /dev/shm/rl-media-bucket)"; k="$(cat /dev/shm/rl-media-key)"
    aws s3api list-object-versions --profile rl-onprem-readonly --bucket "${b}" --prefix "${k}" \
      --query '{versions: Versions[?Key==`'"${k}"'`].[VersionId,IsLatest,LastModified,Size], deleteMarkers: DeleteMarkers[?Key==`'"${k}"'`].[VersionId,IsLatest,LastModified]}' --output table
    ```

    **Expected:** the object's versions and any delete markers, each with its ID and date. A delete marker with `IsLatest` `True` means the object was deleted; a newer version with `IsLatest` `True` means it was overwritten.

3. **Enter the version ID** to act on, in a block of its own, not logged; the prompt is `Version ID (the delete marker to remove, or the version to restore):`:

    ```bash
    read -r -p 'Version ID (the delete marker to remove, or the version to restore): ' v && printf '%s\n' "${v}" >/dev/shm/rl-media-version
    ```

    **Expected:** no output. Then, with the `admin` permission set (the same AWS access portal session), either remove the delete marker, which brings the previous version back as the current one, or copy the earlier version over the current one:

    ```bash
    b="$(cat /dev/shm/rl-media-bucket)"; k="$(cat /dev/shm/rl-media-key)"; v="$(cat /dev/shm/rl-media-version)"
    if aws s3api list-object-versions --profile rl-onprem-readonly --bucket "${b}" --prefix "${k}" --query "DeleteMarkers[?VersionId=='${v}'].VersionId" --output text | grep -q .; then
      aws s3api delete-object --profile rl-onprem-admin --bucket "${b}" --key "${k}" --version-id "${v}"
    else
      src="$(jq -rn --arg k "${k}" '$k | @uri' | sed 's/%2F/\//g')"
      aws s3api copy-object --profile rl-onprem-admin --bucket "${b}" --key "${k}" --copy-source "${b}/${src}?versionId=${v}"
    fi
    rm -f /dev/shm/rl-media-bucket /dev/shm/rl-media-key /dev/shm/rl-media-version
    ```

    **Expected:** for a delete marker, a reply with `"DeleteMarker": true` and its version ID; for a copy, a reply with a new `VersionId`. The copy source's key is URL-encoded (`jq`'s `@uri`, with the `/` between folders kept), as S3 requires for `--copy-source`, so a key with spaces or other special characters is found. Then `curl -sS -o /dev/null -w '%{http_code}\n' https://media.russetleaf.dev/<key>` prints `200` (Cloudflare may serve the old answer until its cache expires).

### Checks after a fix

```bash
curl -sS -o /dev/null -w '%{http_code}\n' https://russetleaf.dev/
kubectl -n wordpress get mariadb mariadb
```

**Expected:** `200`; the `MariaDB` `READY` `True`. Then sign in to `https://russetleaf.dev/wp-admin/` with the operator's Google Account (step 5.8): the dashboard loads, and a page known to have changed after the restore time shows the restored version. Record the rollback in the decision log (what, why, how long, and how much data was lost), and open an issue for the root cause.

## Escalation

Declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) before Fix 1. If no dump in the backup bucket is usable, restore from the copies in the Backup account or in Cloudflare R2, as the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md) sets out. If personal data may have been exposed, `personal-data-breach.md` (planned, step 5.12) applies.

## Rehearsal

Monthly in staging, with the restore test of the [exercise program](../exercises.md); the first drill comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its time goes into the decision log against the expected "15 minutes to a few hours".

1. **Fix 1 in staging:** a page changed in staging's database after a known dump, then Fix 1 against staging's `MariaDB` and backup. Expected: the `Restore` completes, WordPress signs in afterwards, and the changed page shows the restored version once the cache is flushed (the step 7.8 acceptance criteria). This drill also settles the open point on `s3` with `targetRecoveryTime`.
2. **Fix 2:** an object in the staging media bucket deleted, then its delete marker removed. Expected: the object served again.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md) and the [runbook index](../runbooks.md)
- [Restore deleted resources runbook](restore-deleted-resources.md): when the objects, not only the data, were deleted
- [Application rollback runbook](rollback-applications.md): `schema-change` releases
- [Step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)

## References

- MariaDB Operator v26.10.2: ["Logical backups"](https://github.com/mariadb-operator/mariadb-operator/blob/v26.10.2/docs/logical_backup.md) (restoring with `targetRecoveryTime`), checked 2026-12-28 (the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)'s facts)
- WP-CLI: ["wp cache flush"](https://developer.wordpress.org/cli/commands/cache/flush/), checked 2026-12-28 (the step 7.8 spec's facts)
