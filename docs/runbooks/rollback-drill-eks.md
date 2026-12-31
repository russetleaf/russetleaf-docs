# Runbook: rollback drill on EKS

- **Alert:** none (a drill run during one aws.russetleaf.dev demo, not an alert)
- **Severity:** none; the demo site may answer errors for a few minutes in Parts 1 and 2
- **Components:** the WordPress Rollout and its `AnalysisTemplate` `wordpress-cloudwatch`, the RDS instance and RDS Proxy `rl-aws-wordpress`, the Valkey replication group `rl-aws-valkey` (the object cache), the backup bucket `rl-aws-db-backups-<suffix>`, the release workflow of `russetleaf-wordpress`
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md), [ADR 3007](../phase-3-aws-russetleaf-dev/adr/3007-rds-mariadb-with-rds-proxy.md), the [step 1.6 spec](../specs/phase-3/1.6-database-and-cache.md#decisions)'s decisions 1 (names) and 2 (end-to-end IAM), the [step 1.2 spec](../specs/phase-3/1.2-always-on-edge.md#decisions)'s decision 5 (the dumps in russetleaf-aws only)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 5.1b spec](../specs/phase-3/5.1b-rollback-drill-on-eks.md), before `envs/aws`, the WordPress AWS overlay (step 3.1), the dump Job (step 5.1) and the demo's EKS cluster exist, and not yet run. Every command marked **Verifier** (the RDS, RDS Proxy, S3 and client commands) is checked by the verifier against AWS's and the tools' documentation before the drill, as `AGENTS.md` requires of any procedure. **Open points**, each settled before the drill: (1) how the broken image passes the cluster's image-signature policy, since images are signed only by `russetleaf-wordpress`'s build workflow on `main` (Part 1, step 1; pending the operator, in the spec); (2) under end-to-end IAM (decision 2, **A**, if the spike passes), the proxy's role may connect only to the original instance's resource ID, so the proxy cannot log in to the restored instance until that permission covers it (Part 2, step 7; pending the operator, in the spec); (3) the dump Job's image, service account and dump options, which step 5.1 sets (Part 4); (4) which instance "a fresh instance" in the plan means for the dump restore: Part 4 is written for the demo's own instance `rl-aws-wordpress`, which `demo-up` creates anew, but a second instance restored for the drill is the other reading (Part 4; a question pending the operator, in the spec); (5) how the object cache is flushed: the spec's `FLUSHALL` with Valkey's token, or `wp cache flush` in a WordPress pod as Part 2, step 8, and Part 4, step 5, are written (pending the operator, decision 3 in the spec); (6) who opens and merges the drill's two pull requests in `russetleaf-gitops`, and from which branch (Part 1, steps 2 and 6): the spec does not say, and since the operator's own account keeps no `gh` sign-in, a pull request the operator opens is opened and merged in the browser ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11, answered D), while one an agent opens from an `agent/` branch waits for the operator's approval in `merge-gate` (pending, to be settled in the spec). Until the first drill, the runbook's status in the [runbook index](../runbooks.md) is **Planned; drafted 2026-12-29**. Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook once per year, and at step 5.1b, to run every AWS rollback path on a live demo and time it:

1. **Part 1, canary:** a WordPress version that answers `500` on the home page, released through the usual pull request to `overlays/aws`, aborted by the Rollout's CloudWatch analysis (ALB 5xx rate, target response time), then reverted in Git.
2. **Part 2, point-in-time restore:** a marker written, a manual snapshot, RDS restored to a moment before the marker into `rl-aws-wordpress-pitr-<yyyymmdd>`, RDS Proxy pointed at it, the object cache flushed, the marker checked absent; then the proxy pointed back and the restored instance deleted.
3. **Part 3, `schema-change` release:** a dry run of the release workflow with the `schema-change` label, showing the manual snapshot taken first.
4. **Part 4, dump restore:** the latest logical dump in the backup bucket loaded through RDS Proxy into the demo's instance, which `demo-up` created fresh (the disaster-recovery path when snapshots are unavailable), the object cache flushed and the site checked.

Each part's time goes into the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log). Part 2 is the procedure `rollback-data.md`'s RDS section is written from, with the drill's corrections.

## Symptoms

None; a scheduled drill. Run it during a demo started by `demo-up`, with at least 2 hours of the demo left.

## Impact

The demo site answers `500` on its home page to part of the traffic until the canary aborts (Part 1), and errors while the proxy's target changes (Part 2, steps 7 and 11). Content written during Parts 2 and 4 is lost by design. No data outside the demo is touched; the always-on edge and its buckets are not changed.

## Checks

1. **The AWS session and the clones,** changing nothing. If the first command fails, sign in with `aws sso login --sso-session russetleaf`, in a block of its own: it opens the AWS access portal, whose address is in the Bitwarden item `AWS Identity Center russetleaf - operator login`; it asks for the IAM Identity Center user's name and then its password, both from that item, then a touch of the primary YubiKey, and its FIDO2 PIN from `YubiKeys - PINs` if the browser asks. The profile `rl-aws-admin` is russetleaf-aws with the `admin` permission set.

    ```bash
    aws sts get-caller-identity --profile rl-aws-admin --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-wordpress branch --show-current
    ```

    **Expected:** an ARN with `AWSReservedSSO_admin_`; `main` twice.

2. **The demo is up,** and the cluster is the demo's:

    ```bash
    kubectl config current-context
    kubectl argo rollouts get rollout wordpress -n wordpress
    curl -sS -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/
    ```

    **Expected:** a context whose name ends in `cluster/rl-use1`; the Rollout `Healthy`, its stable revision and image noted in the drill's notes; `200`.

3. **The database and the proxy,** read-only (**Verifier**):

    ```bash
    aws rds describe-db-instances --profile rl-aws-admin --region us-east-1 --query 'DBInstances[].[DBInstanceIdentifier,DBInstanceStatus,BackupRetentionPeriod,LatestRestorableTime]' --output text
    aws rds describe-db-proxy-targets --profile rl-aws-admin --region us-east-1 --db-proxy-name rl-aws-wordpress --query 'Targets[].[RdsResourceId,Type,TargetHealth.State]' --output text
    ```

    **Expected:** one instance, `rl-aws-wordpress  available  7  <time>`; one target, `rl-aws-wordpress  RDS_INSTANCE  AVAILABLE`. Another instance, or a target that is not `AVAILABLE`, means an earlier drill was not cleaned up: stop, and remove it first.

## Likely causes

Not applicable: the drill causes each failure on purpose.

## Fixes

Each part is timed: write the UTC time (`date -u +%H:%M:%S`) at the start and end of each in the drill's notes.

### Part 1: A broken version aborted by the canary

**Risk:** medium: part of the demo's traffic gets `500` on the home page until the abort. **Reversible:** yes, by the revert in step 6.

> [!NOTE]
> **Written for decision 1's option B, pending decision 1.** This part assumes a broken image admitted by a one-off Kyverno `PolicyException` (the step 5.1b spec's decision 1, option **B**), while the spec recommends option **C**, a failure caused by configuration in the overlay with the same signed image. If the operator chooses C, step 1 is replaced before the drill by a change to a value in `overlays/aws` (for example a wrong database host in the WordPress `ConfigMap`), step 2 releases that change instead of a new digest, and steps 3 to 6 stay as written; if A, step 1's plugin becomes a fault switch read from an environment variable that step 2 sets.

1. **The broken image.** It is the current release with one must-use plugin added, `wp-content/mu-plugins/drill-broken-home.php`, which answers `500` on the home page only, so the health endpoints stay up and the pods become ready, and only the analysis can stop the release:

    ```php
    <?php
    /**
     * Rollback drill only (Phase 3 step 5.1b): answers 500 on the home page, so the
     * Rollout's CloudWatch analysis sees ALB 5xx errors and aborts the release.
     *
     * This program is licensed under the terms of the GNU General Public License v3.0.
     *
     * @package RussetLeaf
     */

    defined( 'ABSPATH' ) || exit;

    add_action(
        'template_redirect',
        static function () {
            if ( is_front_page() ) {
                status_header( 500 );
                nocache_headers();
                exit;
            }
        }
    );
    ```

    How this image is built and signed is open point (1), pending the operator: the build workflow signs only from `main`, and the cluster admits only signed images. Once that decision is answered, this step gives the image's digest, written `<broken digest>` below. **Expected:** a digest of the form `sha256:<64 hex digits>`, and `cosign verify` (with the identity the decision sets) printing `The cosign claims were validated`.

2. **Release it** through the usual pull request to `overlays/aws` in `russetleaf-gitops`, changing only the image digest from the stable one (Checks, step 2) to `<broken digest>`, on a branch `drill/broken-home-<yyyymmdd>`. The overlay's image field is set by step 3.1; this step names it once that overlay exists. Merge it once its checks pass, and note the time of the merge. Pending: who opens and merges this pull request, and from which branch, is open point (6); the spec does not say. If the operator opens it from the `drill/` branch, it is opened and merged in the browser, and the `merge-gate` row passes by itself as the operator's own change ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 8, answered A); if it fails, check that the branch does not start with `agent/`, and see the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#if-something-goes-wrong)'s troubleshooting. **Expected:** the pull request merged; within 3 minutes, `kubectl argo rollouts get rollout wordpress -n wordpress` shows a new revision `Progressing` at its first canary step.

3. **Send traffic** to the home page, so the analysis has errors to count:

    ```bash
    for i in $(seq 1 600); do curl -sS -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/; sleep 0.5; done | sort | uniq -c
    ```

    **Expected:** after about 5 minutes, counts of `200` and `500`, the `500` share about the canary's weight.

4. **Watch the abort:**

    ```bash
    kubectl argo rollouts get rollout wordpress -n wordpress
    kubectl -n wordpress get analysisrun --sort-by=.metadata.creationTimestamp
    ```

    **Expected:** the Rollout `Degraded`, with `RolloutAborted` and the stable revision serving all traffic; the newest `AnalysisRun` `Failed`. Note the time of the abort: the time from the merge to the abort is Part 1's result. If the analysis passes, stop the traffic, run `kubectl argo rollouts abort wordpress -n wordpress`, and record that the analysis did not catch the error.

5. **The site is whole again:**

    ```bash
    curl -sS -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/
    ```

    **Expected:** `200`.

6. **Revert in Git,** since an aborted Rollout still holds the broken version in `spec.template` and would try it again: a pull request in `russetleaf-gitops` that reverts the one in step 2 (`git revert <merge commit>` on a branch `drill/revert-broken-home-<yyyymmdd>`), merged once its checks pass. Pending: who opens and merges it is open point (6), as for step 2; if the operator opens it from the `drill/` branch, it is opened and merged in the browser, and the `merge-gate` row passes by itself as the operator's own change ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 8, answered A); if it fails, check that the branch does not start with `agent/`, and see the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#if-something-goes-wrong)'s troubleshooting. **Expected:** `kubectl argo rollouts get rollout wordpress -n wordpress` shows `Healthy` on the stable image from Checks, step 2.

### Part 2: Point-in-time restore of RDS

**Risk:** medium: the site loses its database for a few minutes while the proxy's target changes. **Reversible:** yes: the original instance is not changed, and steps 11 and 12 put it back.

1. **Note the restore time, then write a marker** after it, through WordPress (the marker is an option, read back in step 9):

    ```bash
    date -u +%Y-%m-%dT%H:%M:%SZ | tee /dev/shm/rl-drill-restore-time
    sleep 60
    pod="$(kubectl -n wordpress get pod -l app.kubernetes.io/name=wordpress --field-selector=status.phase=Running -o name | head -1)"
    kubectl -n wordpress exec "${pod}" -- wp option add rl_drill_marker "written $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    kubectl -n wordpress exec "${pod}" -- wp option get rl_drill_marker
    ```

    **Expected:** the restore time in the form `2027-04-12T15:00:00Z`; `Success: Added 'rl_drill_marker' option.`; then `written <time>`, a minute after the restore time.

2. **Take a manual snapshot,** the way back if the drill goes wrong, named by the [naming standard](../standards/naming.md)'s rule for RDS snapshots (`<instance>-<kind>-<yyyymmddthhmmssz>`, lower case) and tagged `Stack=demo`, so the leftovers check finds it if it is forgotten (**Verifier**):

    ```bash
    snap="rl-aws-wordpress-manual-$(date -u +%Y%m%dt%H%M%Sz)"
    printf '%s\n' "${snap}" >/dev/shm/rl-drill-snapshot
    aws rds create-db-snapshot --profile rl-aws-admin --region us-east-1 --db-instance-identifier rl-aws-wordpress --db-snapshot-identifier "${snap}" --tags Key=Stack,Value=demo --query 'DBSnapshot.[DBSnapshotIdentifier,Status]' --output text
    aws rds wait db-snapshot-available --profile rl-aws-admin --region us-east-1 --db-snapshot-identifier "${snap}"
    ```

    **Expected:** `rl-aws-wordpress-manual-<time>  creating`; the wait returns with no output once the snapshot is `available`.

3. **Wait until the restore time can be reached** (RDS reaches a time only once its transaction logs up to it are uploaded, usually within 5 minutes) (**Verifier**):

    ```bash
    aws rds describe-db-instances --profile rl-aws-admin --region us-east-1 --db-instance-identifier rl-aws-wordpress --query 'DBInstances[0].LatestRestorableTime' --output text
    cat /dev/shm/rl-drill-restore-time
    ```

    **Expected:** the first time later than the second; if not, run the block again after a minute.

4. **The source instance's settings,** read-only, which the restore copies explicitly (**Verifier**):

    ```bash
    aws rds describe-db-instances --profile rl-aws-admin --region us-east-1 --db-instance-identifier rl-aws-wordpress --query 'DBInstances[0].[DBSubnetGroup.DBSubnetGroupName,DBParameterGroups[0].DBParameterGroupName,join(`,`,VpcSecurityGroups[].VpcSecurityGroupId),IAMDatabaseAuthenticationEnabled,KmsKeyId]' --output text | sed -E 's/:[0-9]{12}:/:<account>:/'
    ```

    **Expected:** `rl-aws-wordpress  rl-aws-wordpress  sg-<id>  <True or False>  arn:aws:kms:us-east-1:<account>:key/<id>` (the key of `alias/rl-aws-rds`, which the restored instance keeps).

5. **Restore** to the noted time, into an instance named by the RDS naming rule with the `pitr` purpose and the date, single-AZ for the drill, tagged `Stack=demo` because it is outside OpenTofu (**Verifier**: every option of `restore-db-instance-to-point-in-time`, and whether `--enable-iam-database-authentication` is needed when the source has it):

    ```bash
    t="$(cat /dev/shm/rl-drill-restore-time)"
    target="rl-aws-wordpress-pitr-$(date -u +%Y%m%d)"
    printf '%s\n' "${target}" >/dev/shm/rl-drill-target
    sg="$(aws rds describe-db-instances --profile rl-aws-admin --region us-east-1 --db-instance-identifier rl-aws-wordpress --query 'DBInstances[0].VpcSecurityGroups[].VpcSecurityGroupId' --output text)"
    iam="$(aws rds describe-db-instances --profile rl-aws-admin --region us-east-1 --db-instance-identifier rl-aws-wordpress --query 'DBInstances[0].IAMDatabaseAuthenticationEnabled' --output text)"
    if [ "${iam}" = True ]; then iamflag=--enable-iam-database-authentication; else iamflag=--no-enable-iam-database-authentication; fi
    # shellcheck disable=SC2086 # the security group IDs are a list, split on purpose
    aws rds restore-db-instance-to-point-in-time --profile rl-aws-admin --region us-east-1 \
      --source-db-instance-identifier rl-aws-wordpress \
      --target-db-instance-identifier "${target}" \
      --restore-time "${t}" \
      --db-subnet-group-name rl-aws-wordpress \
      --db-parameter-group-name rl-aws-wordpress \
      --vpc-security-group-ids ${sg} \
      --no-multi-az --no-publicly-accessible "${iamflag}" \
      --tags Key=Stack,Value=demo \
      --query 'DBInstance.[DBInstanceIdentifier,DBInstanceStatus]' --output text
    aws rds wait db-instance-available --profile rl-aws-admin --region us-east-1 --db-instance-identifier "${target}"
    ```

    **Expected:** `rl-aws-wordpress-pitr-<yyyymmdd>  creating`; the wait returns with no output, usually within 20 minutes (the AWS CLI's waiter gives up after 60 checks 30 seconds apart; if it does, run the wait line again).

6. **Check the proxy's target before the change** (**Verifier**):

    ```bash
    aws rds describe-db-proxy-targets --profile rl-aws-admin --region us-east-1 --db-proxy-name rl-aws-wordpress --query 'Targets[].[RdsResourceId,TargetHealth.State]' --output text
    ```

    **Expected:** `rl-aws-wordpress  AVAILABLE`, only.

7. **Point the proxy at the restored instance:** remove the original from the proxy's default target group and register the restored one. Open point (2) applies here under end-to-end IAM: until it is answered, this step is run only if step 4 printed `False` for IAM database authentication (the proxy logs in with its secret, whose password the restored database still holds) (**Verifier**):

    ```bash
    target="$(cat /dev/shm/rl-drill-target)"
    aws rds deregister-db-proxy-targets --profile rl-aws-admin --region us-east-1 --db-proxy-name rl-aws-wordpress --db-instance-identifiers rl-aws-wordpress
    aws rds register-db-proxy-targets --profile rl-aws-admin --region us-east-1 --db-proxy-name rl-aws-wordpress --db-instance-identifiers "${target}" --query 'DBProxyTargets[].[RdsResourceId,TargetHealth.State]' --output text
    ```

    **Expected:** no output from the first command; `rl-aws-wordpress-pitr-<yyyymmdd>  REGISTERING` (or `UNAVAILABLE` at first) from the second. Then run step 6's command again until it shows `rl-aws-wordpress-pitr-<yyyymmdd>  AVAILABLE`, only.

8. **Flush the object cache,** since Valkey still holds the marker and every other value from before the restore. Written for decision 3's option A (`wp cache flush`), pending the operator; option B replaces this block with the spec's `FLUSHALL` with Valkey's token over TLS (**Verifier**: that the Redis Object Cache plugin's flush empties the cache Valkey holds for the site, as the spec's `FLUSHALL` would, without handling Valkey's token):

    ```bash
    pod="$(kubectl -n wordpress get pod -l app.kubernetes.io/name=wordpress --field-selector=status.phase=Running -o name | head -1)"
    kubectl -n wordpress exec "${pod}" -- wp cache flush
    ```

    **Expected:** `Success: The cache was flushed.`

9. **The marker is gone,** and the site serves the earlier data:

    ```bash
    pod="$(kubectl -n wordpress get pod -l app.kubernetes.io/name=wordpress --field-selector=status.phase=Running -o name | head -1)"
    kubectl -n wordpress exec "${pod}" -- wp option get rl_drill_marker
    curl -sS -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/
    ```

    **Expected:** `Error: Could not get 'rl_drill_marker' option. Does it exist?`; `200`. Note the time: the time from step 5 to here is Part 2's result.

10. **Record the time** in the drill's notes (no command). **Expected:** the start of step 5 and the end of step 9 written down.

11. **Point the proxy back** at the original instance, which OpenTofu manages (**Verifier**):

    ```bash
    target="$(cat /dev/shm/rl-drill-target)"
    aws rds deregister-db-proxy-targets --profile rl-aws-admin --region us-east-1 --db-proxy-name rl-aws-wordpress --db-instance-identifiers "${target}"
    aws rds register-db-proxy-targets --profile rl-aws-admin --region us-east-1 --db-proxy-name rl-aws-wordpress --db-instance-identifiers rl-aws-wordpress --query 'DBProxyTargets[].[RdsResourceId,TargetHealth.State]' --output text
    ```

    **Expected:** as step 7, with `rl-aws-wordpress`; then step 6's command shows `rl-aws-wordpress  AVAILABLE`, only. Flush the cache again with step 8's block, then remove the marker, which the original instance still holds:

    ```bash
    pod="$(kubectl -n wordpress get pod -l app.kubernetes.io/name=wordpress --field-selector=status.phase=Running -o name | head -1)"
    kubectl -n wordpress exec "${pod}" -- wp option delete rl_drill_marker
    ```

    **Expected:** `Success: Deleted 'rl_drill_marker' option.`

12. **Delete the restored instance** (**Verifier**):

    ```bash
    target="$(cat /dev/shm/rl-drill-target)"
    aws rds delete-db-instance --profile rl-aws-admin --region us-east-1 --db-instance-identifier "${target}" --skip-final-snapshot --delete-automated-backups --query 'DBInstance.DBInstanceStatus' --output text
    aws rds wait db-instance-deleted --profile rl-aws-admin --region us-east-1 --db-instance-identifier "${target}"
    rm -f /dev/shm/rl-drill-target /dev/shm/rl-drill-restore-time
    ```

    **Expected:** `deleting`; the wait returns with no output. The manual snapshot stays until the end of Part 4.

### Part 3: The `schema-change` release takes the snapshot first

**Risk:** low: a dry run. **Reversible:** yes.

1. **Run the release workflow's dry run with the `schema-change` label.** The workflow, its dry-run input and the step that takes the RDS snapshot are built by Phase 1 step 5.7 and Phase 3 step 3.1; this step names them once they exist. **Expected:** the run's log shows the snapshot step before any step that changes the demo.

2. **The snapshot exists,** read-only (**Verifier**):

    ```bash
    aws rds describe-db-snapshots --profile rl-aws-admin --region us-east-1 --db-instance-identifier rl-aws-wordpress --snapshot-type manual --query 'reverse(sort_by(DBSnapshots,&SnapshotCreateTime))[].[DBSnapshotIdentifier,SnapshotCreateTime,Status]' --output text
    ```

    **Expected:** a snapshot taken by the dry run, newer than Part 2's, `available`, and created before the run's first changing step. Delete it as Part 4, step 7, deletes Part 2's.

### Part 4: Restore from the latest logical dump

**Risk:** medium: the demo's database is overwritten from the dump. **Reversible:** yes, from Part 2's manual snapshot.

Written for the reading that "a fresh instance" is the demo's own instance; which instance the dump goes into is open point (4), pending the operator. If the answer is a second instance, this part is rewritten before the drill to create it, point the proxy at it, and delete it afterwards, as Part 2 does for the restored instance.

1. **The backup bucket and its newest dump,** read-only (**Verifier**):

    ```bash
    b="$(aws s3api list-buckets --profile rl-aws-admin --query "Buckets[?starts_with(Name, 'rl-aws-db-backups-')].Name" --output text)"
    printf '%s\n' "${b}" >/dev/shm/rl-drill-bucket
    aws s3 ls --profile rl-aws-admin --recursive "s3://${b}/" | sort | tail -3
    ```

    **Expected:** one bucket name, `rl-aws-db-backups-<suffix>`; the last three dumps, the newest from the last `demo-down`. Write its key (the last column of the last line) in a block of its own, not logged; the prompt is `Dump key:`:

    ```bash
    read -r -p 'Dump key: ' k && printf '%s\n' "${k}" >/dev/shm/rl-drill-dump-key
    ```

    **Expected:** no output.

2. **Write a second marker,** which the dump does not hold:

    ```bash
    pod="$(kubectl -n wordpress get pod -l app.kubernetes.io/name=wordpress --field-selector=status.phase=Running -o name | head -1)"
    kubectl -n wordpress exec "${pod}" -- wp option add rl_drill_dump_marker "written $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    kubectl -n wordpress exec "${pod}" -- wp post list --post_type=post --post_status=publish --format=count
    ```

    **Expected:** `Success: Added 'rl_drill_dump_marker' option.`; the number of published posts, noted.

3. **Start the client pod,** with the image and service account of step 5.1's dump Job, which already reaches the proxy with an IAM token and passes the namespace's policies (open point (3): `<dump job image>` and `<dump job service account>` are filled in when step 5.1 builds the Job):

    ```bash
    kubectl -n wordpress run db-restore-drill --image='<dump job image>' --restart=Never \
      --overrides='{"apiVersion":"v1","spec":{"serviceAccountName":"<dump job service account>"}}' \
      --command -- sleep 3600
    kubectl -n wordpress wait pod/db-restore-drill --for=condition=Ready --timeout=180s
    ```

    **Expected:** `pod/db-restore-drill created`, then `condition met`.

4. **Load the dump through the proxy,** streamed from the bucket to the pod, with an IAM token made inside the pod by its own role and passed in an environment variable, never on a command line (**Verifier**: `generate-db-auth-token`, the MariaDB client's `--enable-cleartext-plugin` and TLS options with RDS Proxy's ACM certificate, and `MYSQL_PWD`):

    ```bash
    b="$(cat /dev/shm/rl-drill-bucket)"; k="$(cat /dev/shm/rl-drill-dump-key)"
    proxy="$(aws rds describe-db-proxies --profile rl-aws-admin --region us-east-1 --db-proxy-name rl-aws-wordpress --query 'DBProxies[0].Endpoint' --output text)"
    start="$(date -u +%H:%M:%S)"
    aws s3 cp --profile rl-aws-admin "s3://${b}/${k}" - \
      | kubectl -n wordpress exec -i db-restore-drill -- env PROXY="${proxy}" sh -c '
          MYSQL_PWD="$(aws rds generate-db-auth-token --hostname "${PROXY}" --port 3306 --username wordpress --region us-east-1)"
          export MYSQL_PWD
          gunzip -c | mariadb --host="${PROXY}" --port=3306 --user=wordpress --ssl --ssl-verify-server-cert --enable-cleartext-plugin wordpress
        '
    echo "started ${start}, finished $(date -u +%H:%M:%S)"
    ```

    **Expected:** no output from the load, then the start and end times. An error such as `Access denied` or `TLS/SSL error` stops the drill: the demo's database is unchanged if the load failed before its first statement; otherwise go back with Part 2's manual snapshot (Escalation).

5. **Flush the object cache and check** that the site came back with its content:

    ```bash
    pod="$(kubectl -n wordpress get pod -l app.kubernetes.io/name=wordpress --field-selector=status.phase=Running -o name | head -1)"
    kubectl -n wordpress exec "${pod}" -- wp cache flush
    kubectl -n wordpress exec "${pod}" -- wp option get rl_drill_dump_marker
    kubectl -n wordpress exec "${pod}" -- wp post list --post_type=post --post_status=publish --format=count
    curl -sS -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/
    ```

    **Expected:** `Success: The cache was flushed.`; `Error: Could not get 'rl_drill_dump_marker' option. Does it exist?`; the same number of posts as in step 2; `200`. Then open `https://aws.russetleaf.dev/` in the browser: the home page and a post show their content and images. Note the time: from step 4's start to here is Part 4's result.

6. **Remove the client pod** and the drill's files:

    ```bash
    kubectl -n wordpress delete pod db-restore-drill
    rm -f /dev/shm/rl-drill-bucket /dev/shm/rl-drill-dump-key
    ```

    **Expected:** `pod "db-restore-drill" deleted`.

7. **Delete the manual snapshots** of Parts 2 and 3, now that the site is checked (**Verifier**):

    ```bash
    snap="$(cat /dev/shm/rl-drill-snapshot)"
    aws rds delete-db-snapshot --profile rl-aws-admin --region us-east-1 --db-snapshot-identifier "${snap}" --query 'DBSnapshot.Status' --output text
    rm -f /dev/shm/rl-drill-snapshot
    ```

    **Expected:** `deleted`. Delete Part 3's snapshot the same way, by its name from Part 3, step 2.

### Checks after the drill

```bash
aws rds describe-db-instances --profile rl-aws-admin --region us-east-1 --query 'DBInstances[].DBInstanceIdentifier' --output text
aws rds describe-db-proxy-targets --profile rl-aws-admin --region us-east-1 --db-proxy-name rl-aws-wordpress --query 'Targets[].[RdsResourceId,TargetHealth.State]' --output text
aws rds describe-db-snapshots --profile rl-aws-admin --region us-east-1 --db-instance-identifier rl-aws-wordpress --snapshot-type manual --query 'DBSnapshots[].DBSnapshotIdentifier' --output text
kubectl argo rollouts get rollout wordpress -n wordpress
```

**Expected:** `rl-aws-wordpress` only; `rl-aws-wordpress  AVAILABLE`; no manual snapshot; the Rollout `Healthy` on the stable image. After the demo's `demo-down`, its final check, `tools/demo_stack.py leftovers`, lists nothing but the kept final snapshots. Write the four times in the decision log, and correct this runbook, `rollback-data.md` and the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md) wherever the drill differed.

## Escalation

If the site does not come back after Part 2 or Part 4: point the proxy back at `rl-aws-wordpress` (Part 2, step 11), and if its data is damaged, restore it from Part 2's manual snapshot into a new instance and point the proxy at that one, as in Part 2, steps 5 to 9, with `restore-db-instance-from-db-snapshot` in place of the point-in-time restore. The demo's data is a copy of russetleaf.dev's, so the last resort is `demo-down` and `demo-up`, which re-seeds it (the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md): "re-seed from russetleaf.dev"). Declare an incident in `#rl-critical` only if the drill touched anything outside the demo stack.

## Rehearsal

This runbook is itself the drill: first at Phase 3 step 5.1b, then yearly with the [exercise program](../exercises.md). The first run's date goes into the [runbook index](../runbooks.md), and the restore from the Backup account's copy is added once Phase 1 step 2.5 replicates the dumps there (the step 1.2 spec's decision 5).

## Related

- [Step 5.1b spec](../specs/phase-3/5.1b-rollback-drill-on-eks.md) and the [Phase 3 plan's step 5.1b](../phase-3-aws-russetleaf-dev/plan.md#step-51b-rollback-drill-on-eks)
- [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- `rollback-data.md` and `rollback-applications.md` (Phase 1 step 7.8, drafted, not yet merged)
- `demo-teardown-stuck.md` in `russetleaf-infra`, for a restored instance or snapshot left behind after `demo-down`

## For the verifier

The pages each command marked **Verifier** is checked against before the drill; each moves to [References](#references), with the date it was checked, once the verifier has read it:

- AWS CLI: [`restore-db-instance-to-point-in-time`](https://docs.aws.amazon.com/cli/latest/reference/rds/restore-db-instance-to-point-in-time.html), [`create-db-snapshot`](https://docs.aws.amazon.com/cli/latest/reference/rds/create-db-snapshot.html), [`register-db-proxy-targets`](https://docs.aws.amazon.com/cli/latest/reference/rds/register-db-proxy-targets.html), [`deregister-db-proxy-targets`](https://docs.aws.amazon.com/cli/latest/reference/rds/deregister-db-proxy-targets.html), [`describe-db-proxy-targets`](https://docs.aws.amazon.com/cli/latest/reference/rds/describe-db-proxy-targets.html), [`generate-db-auth-token`](https://docs.aws.amazon.com/cli/latest/reference/rds/generate-db-auth-token.html), [`delete-db-instance`](https://docs.aws.amazon.com/cli/latest/reference/rds/delete-db-instance.html)
- AWS: [Restoring a DB instance to a specified time](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html), [Using TLS/SSL with RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.howitworks.html#rds-proxy-security.tls), [Creating and using an IAM policy for IAM database access](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.IAMPolicy.html) (open point (2): the policy names the instance's resource ID)
- WP-CLI: [`wp option`](https://developer.wordpress.org/cli/commands/option/)

## References

- AWS: ["Using SSL/TLS to encrypt a connection to a DB instance or cluster"](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html) ("Amazon RDS Proxy uses certificates from the AWS Certificate Manager (ACM)."), checked 2026-12-29
- Argo Rollouts: ["kubectl argo rollouts abort"](https://argo-rollouts.readthedocs.io/en/stable/generated/kubectl-argo-rollouts/kubectl-argo-rollouts_abort/) ("Note the 'spec.template' still represents the new rollout version."), checked 2026-12-28 (the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)'s facts)
- WP-CLI: ["wp cache flush"](https://developer.wordpress.org/cli/commands/cache/flush/) ("Flushes the object cache."), checked 2026-12-28 (the step 7.8 spec's facts)
