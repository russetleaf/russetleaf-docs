# Runbook: roll back a secret after a rotation broke a service

- **Alert:** none (a runbook for a situation, not an alert); often follows `SecretRotationFailed`
- **Severity:** critical or warning, from the incident's severity
- **Components:** AWS Secrets Manager, External Secrets (the `ClusterSecretStore` `external-secrets-aws`), the in-cluster passwords and the rotation job (`platform/secret-rotation`)
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md) and the manifests in `russetleaf-gitops` (`platform/mariadb`, `platform/secret-rotation`), and not yet run against a cluster. A verifier checks every command against the vendors' documentation before the operator follows it, and the first drill ([Rehearsal](#rehearsal)) runs every fix; until then the runbook stays **Planned** in the [runbook index](../runbooks.md). WordPress, which reads `wordpress-db-active`, runs as a Deployment from step 5.2 (not yet merged) until step 6.2 replaces it with a Rollout, so the restart command in Fix 2 changes then. Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when a new value of a secret breaks the service that uses it. The project's secrets come from two places, each with its own way back:

| Where the value comes from | Examples | Way back |
|---|---|---|
| **AWS Secrets Manager**, through an `ExternalSecret` on the store `external-secrets-aws` | The backup and restore keys (`rl/onprem/wordpress/db-backup-access-key`), the tunnel token, the Slack token | **Fix 1:** the `ExternalSecret`'s `remoteRef.version` set to `AWSPREVIOUS`, in Git, then forward again once the rotation is fixed |
| **Generated in the cluster** by External Secrets' `Password` generator ([ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md)) | The WordPress database users `wordpress_a` and `wordpress_b`, root, Valkey's users | **Fix 2:** `wordpress-db-active` pointed back at the other database user, as the rotation job does |

Secrets Manager keeps the earlier value under the staging label `AWSPREVIOUS` (AWS: "The current version – AWSCURRENT The previous version – AWSPREVIOUS The pending version (during rotation) – AWSPENDING"), and External Secrets reads a staging label from `remoteRef.version` ("The version field on the remoteRef of the ExternalSecret will normally consider the version to be a VersionStage"). Every Application syncs automatically with `selfHeal`, so a change made with `kubectl edit` would be undone at once: the change goes through Git.

The previous value helps only while the service that issued it still accepts it: an AWS access key that a rotation has deactivated or deleted, or a Cloudflare token that was revoked, cannot be restored this way. Then the way out is forward: a new credential, through the [credential leak runbook](credential-leak.md)'s replacement steps for that credential.

## Symptoms

- `SecretRotationFailed` in `#rl-security`, or a service failing just after a rotation (scheduled, by hand, or by OpenTofu replacing a key).
- Pods logging authentication errors (`Access denied`, `InvalidAccessKeyId`, `401`), a backup Job failing (`MariaDBBackupTooOld`), the tunnel down, or Slack alerts no longer arriving.
- An `ExternalSecret` not `SecretSynced` (`kubectl get externalsecrets -A`).

## Impact

The service that reads the secret cannot authenticate: from a missed backup (the backup key) to the site down (the database user WordPress connects as). Map it to a severity with `incident-response.md` in `russetleaf-gitops`.

## Checks

From the workstation, with the WireGuard tunnel up and the operator's kubeconfig:

```bash
nmcli connection up rl-onprem-vpn
kubectl get nodes
```

**Expected:** `Connection successfully activated` (or an error that it is already active), then three nodes `Ready`.

1. **Every `ExternalSecret`, its source and its refresh policy,** read-only:

    ```bash
    kubectl get externalsecrets -A -o custom-columns=NAMESPACE:.metadata.namespace,NAME:.metadata.name,STORE:.spec.secretStoreRef.name,POLICY:.spec.refreshPolicy,INTERVAL:.spec.refreshInterval,STATUS:.status.conditions[0].reason
    ```

    **Expected:** each `ExternalSecret`. Those with `STORE` `external-secrets-aws` read Secrets Manager (Fix 1) and use the default refresh policy (`POLICY` empty, a periodic refresh); those with no store and `POLICY` `OnChange` are the generated passwords in `wordpress` (Fix 2), which only a change to their spec or the `force-sync` annotation refreshes. Note the broken service's `ExternalSecret`.

2. **For a Secrets Manager secret, its versions,** without any value. First check the AWS session, changing nothing:

    ```bash
    aws sts get-caller-identity --profile rl-onprem-readonly --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    ```

    **Expected:** `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_read-only_<suffix>/<session name>`. If it fails, sign in with the next block, on its own and not logged: the AWS access portal, `https://russetleaf.awsapps.com/start`, asks for the IAM Identity Center user's name and password from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of the primary YubiKey, and its FIDO2 PIN from `YubiKeys - PINs` if the browser asks:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    **Expected:** `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`. Then enter the secret's name at the prompt, in a block of its own, not logged; the prompt is `Secrets Manager name (such as rl/onprem/wordpress/db-backup-access-key):`, and the answer is the `remoteRef.key` of the `ExternalSecret` from step 1 (`kubectl -n <namespace> get externalsecret <name> -o jsonpath='{.spec.data[*].remoteRef.key}'` shows it):

    ```bash
    read -r -p 'Secrets Manager name (such as rl/onprem/wordpress/db-backup-access-key): ' s && printf '%s\n' "${s}" >/dev/shm/rl-secret-name
    ```

    **Expected:** no output. Then:

    ```bash
    s="$(cat /dev/shm/rl-secret-name 2>/dev/null)"
    aws secretsmanager list-secret-version-ids --profile rl-onprem-readonly --region us-east-1 --secret-id "${s}" \
      --query 'Versions[].[VersionId,join(`,`,VersionStages),CreatedDate]' --output text
    ```

    **Expected:** one line per version, with its ID, its staging labels and its date: one marked `AWSCURRENT`, and the one before it `AWSPREVIOUS`. If no version carries `AWSPREVIOUS`, the secret has had only one value: Fix 1 cannot apply, so go forward with a new credential.

3. **For the WordPress database users, the active user:**

    ```bash
    kubectl -n wordpress get secret wordpress-db-active -o jsonpath='{.data.username}' | base64 -d; echo
    kubectl -n wordpress get jobs -l app.kubernetes.io/name=secret-rotation --sort-by=.metadata.creationTimestamp | tail -3
    ```

    **Expected:** `wordpress_a` or `wordpress_b`; the last rotation Jobs with their results. A failed Job stops at its first failed check, before the old user's password changes, so the user not named here still has a working password.

## Likely causes

- **A rotation whose new value the service does not accept yet** (a key not yet propagated, a token with too few permissions).
- **A rotation job that failed halfway** (`SecretRotationFailed`).
- **An `ExternalSecret` change in Git** that regenerated a generated password ([`platform/mariadb/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/mariadb/README.md), "Changing these objects").

## Fixes

### Fix 1: a Secrets Manager secret back to `AWSPREVIOUS`

**Risk:** low, while the previous value is still valid at its issuer. **Reversible:** yes. **Git change.**

1. **Check the clone,** read-only:

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short --untracked-files=no
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`: the commit-signing key is loaded in the SSH agent (the key file `~/.ssh/id_ed25519_russetleaf_git_signing`, through `ssh-agent`, not a YubiKey; [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5). If `status` prints anything, stop and use a separate clone. If the count is `0`, load the key with the next block, on its own and not logged, since `ssh-add` prompts; the prompt is `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`, and the answer is the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`.

2. **Make the branch and find the file** that defines the `ExternalSecret`. `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    s="$(cat /dev/shm/rl-secret-name 2>/dev/null)"
    git switch main && git pull --ff-only && git switch -c "pm-secret-previous-$(date -u +%Y%m%d%H%M)"
    grep -rln -- "key: ${s}$" platform apps
    ```

    **Expected:** `Switched to a new branch 'pm-secret-previous-<time>'`, then the file or files whose `remoteRef` names the secret.

3. **Set the previous version.** Open the file:

    ```bash
    vim <file from step 2>
    ```

    Under each `remoteRef` with `key: <the secret's name>`, add a line `version: AWSPREVIOUS` at the same indentation as `key`, and save. Then check and commit; the commit is signed through the SSH agent with no prompt, and the push asks for a touch of the YubiKey:

    ```bash
    cd ~/GitHub/russetleaf-gitops
    git diff
    git commit -am "Secret $(cat /dev/shm/rl-secret-name) back to AWSPREVIOUS (emergency change)"
    git push -u origin "$(git branch --show-current)"
    gh pr create --title "$(git log -1 --format=%s)" --body-file .github/pull_request_template.md
    ```

    **Expected:** a diff that adds only `version: AWSPREVIOUS` lines; the commit; the push; the pull request's address. Fill in its body on GitHub now (the Change section, as an emergency change).

4. **Wait for the checks and merge.** The last line's `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-gitops
    for _ in $(seq 1 30); do
      [ -n "$(gh pr checks --json name --jq '.[].name' 2>/dev/null)" ] && break
      sleep 10
    done
    gh pr checks --watch && gh pr merge --squash
    git switch main && git pull --ff-only
    ```

    **Expected:** every check `pass`; the merge; `main` fast-forwarded.

5. **Let Argo CD apply it, and force External Secrets to read the secret now.** Enter the `ExternalSecret`'s namespace and name at the prompt, in a block of its own, not logged; the prompt is `Namespace and name of the ExternalSecret (such as wordpress mariadb-backup-s3):`:

    ```bash
    read -r -p 'Namespace and name of the ExternalSecret (such as wordpress mariadb-backup-s3): ' es && printf '%s\n' "${es}" >/dev/shm/rl-secret-es
    ```

    **Expected:** no output. Then refresh the Application that owns it, wait for its sync, and set External Secrets' documented annotation, which "If supported by the configured `refreshPolicy`, you can manually trigger a refresh":

    ```bash
    read -r ns name < /dev/shm/rl-secret-es
    app="$(kubectl -n "${ns}" get externalsecret "${name}" -o jsonpath='{.metadata.labels.argocd\.argoproj\.io/instance}')"
    echo "Application: ${app:-NONE}"
    kubectl config set-context --current --namespace=argocd >/dev/null
    argocd login --core
    argocd app get "${app}" --core --refresh >/dev/null && argocd app wait "${app}" --core --sync --timeout 600 >/dev/null && echo "synced"
    kubectl -n "${ns}" get externalsecret "${name}" -o jsonpath='{range .spec.data[*]}{.remoteRef.key} {.remoteRef.version}{"\n"}{end}'
    policy="$(kubectl -n "${ns}" get externalsecret "${name}" -o jsonpath='{.spec.refreshPolicy}')"
    echo "refreshPolicy: ${policy:-Periodic (the default)}"
    if [ "${policy}" = CreatedOnce ]; then
      echo "CreatedOnce: the annotation does not refresh it: stop"
    else
      kubectl -n "${ns}" annotate externalsecret "${name}" force-sync="$(date +%s)" --overwrite
      kubectl -n "${ns}" wait externalsecret "${name}" --for=condition=Ready --timeout=120s
    fi
    kubectl config set-context --current --namespace=default >/dev/null
    ```

    **Expected:** the Application's name (if it prints `NONE`, Argo CD tracks the object by annotation rather than label: find the Application with `kubectl -n argocd get applications` and refresh it by name); no error from `argocd login --core`; `synced`; each `remoteRef` with `AWSPREVIOUS`; `refreshPolicy: Periodic (the default)`; `externalsecret.external-secrets.io/<name> annotated`; `condition met`. If it prints `CreatedOnce: ... stop`, External Secrets writes that Secret only once and refreshes it neither on a change nor on the annotation: stop, and escalate (the Secret is recreated by deleting it, which changes the service's credentials at once, a decision for the incident).

6. **Restart what reads the Secret,** if it reads it once at start (an environment variable): `kubectl -n <namespace> rollout restart deployment/<name>`, then `kubectl -n <namespace> rollout status deployment/<name> --timeout=300s`. A Secret mounted as a file is updated in the pod by the kubelet without a restart, within about a minute. A CronJob (the backup) reads it at its next run: start one by hand to check it, as in the [data rollback runbook](rollback-data.md), Fix 1, step 2. **Expected:** `successfully rolled out`, then the service working again.

7. **Forward again** once the rotation is fixed: revert this pull request's commit through the same steps (a branch, `git revert --no-edit <commit>`, a pull request, the merge), then step 5's blocks. **Expected:** each `remoteRef` with no `version`, which External Secrets reads as `AWSCURRENT`.

### Fix 2: the WordPress database user back to the other user

**Risk:** low; the rotation job does the same switch. **Reversible:** yes. **Command** (Argo CD ignores the data of `wordpress-db-active`).

1. **Check that the other user's password works,** from the MariaDB client pod in [`platform/mariadb/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/mariadb/README.md), "The client pod". First the pod, changing nothing:

    ```bash
    kubectl -n wordpress get pod mariadb-client-test
    ```

    **Expected:** `Error from server (NotFound)`; then create it from the clone on `main`:

    ```bash
    kubectl apply -f ~/GitHub/russetleaf-gitops/platform/mariadb/tests/client-test.yaml
    kubectl -n wordpress wait pod/mariadb-client-test --for=condition=Ready --timeout=120s
    ```

    **Expected:** `pod/mariadb-client-test created`, then `condition met`. Then log in as the user that is not active; the password goes from its Secret into the client's environment through a pipe and is never shown:

    ```bash
    cur="$(kubectl -n wordpress get secret wordpress-db-active -o jsonpath='{.data.username}' | base64 -d)"
    other="$([ "${cur}" = wordpress_a ] && echo b || echo a)"
    echo "active: ${cur}; testing: wordpress_${other}"
    kubectl -n wordpress get secret "mariadb-wordpress-${other}" -o jsonpath='{.data.password}' | base64 -d \
      | kubectl -n wordpress exec -i mariadb-client-test -- sh -c \
        "MYSQL_PWD=\"\$(cat)\" mariadb -h mariadb-primary.wordpress.svc.cluster.local -u wordpress_${other} --ssl --ssl-ca=/etc/russetleaf/internal-ca/ca.crt -N -e 'SELECT 1'"
    ```

    **Expected:** the active and the tested user, then `1`. An `ERROR 1045` means the other user's password does not work either: stop, and run the rotation job again by hand ([`platform/secret-rotation/README.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/secret-rotation/README.md), "Running it by hand"), which always starts from the user `wordpress-db-active` names.

2. **Point `wordpress-db-active` at the other user,** copying its Secret's data through a pipe, and restart WordPress so it reads the new value:

    ```bash
    cur="$(kubectl -n wordpress get secret wordpress-db-active -o jsonpath='{.data.username}' | base64 -d)"
    other="$([ "${cur}" = wordpress_a ] && echo b || echo a)"
    kubectl -n wordpress get secret "mariadb-wordpress-${other}" -o json \
      | jq '{data: {username: .data.username, password: .data.password}}' \
      | kubectl -n wordpress patch secret wordpress-db-active --type merge --patch-file /dev/stdin
    kubectl -n wordpress get secret wordpress-db-active -o jsonpath='{.data.username}' | base64 -d; echo
    kubectl -n wordpress rollout restart deployment/wordpress
    kubectl -n wordpress rollout status deployment/wordpress --timeout=300s
    ```

    **Expected:** `secret/wordpress-db-active patched`; the other user's name; `deployment.apps/wordpress restarted`; `successfully rolled out`.

3. **Delete the client pod:**

    ```bash
    kubectl delete -f ~/GitHub/russetleaf-gitops/platform/mariadb/tests/client-test.yaml
    ```

    **Expected:** `pod "mariadb-client-test" deleted`.

4. **Forward again** once the cause is fixed: run the rotation job by hand, which rotates from the user now active:

    ```bash
    job="secret-rotation-manual-$(date -u +%Y%m%d%H%M)"
    kubectl -n wordpress create job --from=cronjob/secret-rotation "${job}"
    kubectl -n wordpress logs -f --pod-running-timeout=2m "job/${job}"
    ```

    **Expected:** `job.batch/secret-rotation-manual-<time> created`, then the log's headings, ending with `Rotated: wordpress users (wordpress_<a or b> now active) root valkey`, the other user now active. If it fails, follow `SecretRotationFailed.md` in `russetleaf-gitops`.

Root's password and Valkey's users have no way back: MariaDB Operator reverts a failed root change by itself, and a broken Valkey password is fixed forward by running the rotation job again.

### Checks after a fix

```bash
kubectl get externalsecrets -A -o custom-columns=NAMESPACE:.metadata.namespace,NAME:.metadata.name,STATUS:.status.conditions[0].reason
curl -sS -o /dev/null -w '%{http_code}\n' https://russetleaf.dev/
rm -f /dev/shm/rl-secret-name /dev/shm/rl-secret-es
```

**Expected:** every `ExternalSecret` `SecretSynced`; `200`; the broken service working (its logs without authentication errors, a backup Job completing). Record the rollback in the decision log (what, why, how long), and open an issue for the rotation's root cause.

## Escalation

Declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) if the site is down or the previous value is no longer valid. If the secret may have leaked, the [credential leak runbook](credential-leak.md) takes over: a leaked value is never rolled back to.

## Rehearsal

Monthly in staging, with the rollback drills of the [exercise program](../exercises.md); the first drill comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its time goes into the decision log against the expected "minutes".

1. **Fix 1:** a staging Secrets Manager entry given a new, wrong value (`aws secretsmanager put-secret-value`, which moves `AWSCURRENT` and leaves the earlier value as `AWSPREVIOUS`), the staging pod failing, then Fix 1. Expected: External Secrets serves the earlier value to the pod, and the forward step restores the current one.
2. **Fix 2:** in production's quiet hours or in staging once it has two users, the switch to the other user. Expected: WordPress serves throughout its rolling restart.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1047](../phase-1-russetleaf-dev/adr/1047-in-cluster-credentials-and-rotation.md) and the [runbook index](../runbooks.md)
- [Credential leak runbook](credential-leak.md)
- [Step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)

## References

- AWS: ["What's in a Secrets Manager secret?"](https://docs.aws.amazon.com/secretsmanager/latest/userguide/whats-in-a-secret.html) (the staging labels), checked 2026-12-28 (the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)'s facts)
- External Secrets: ["AWS Secrets Manager"](https://external-secrets.io/latest/provider/aws-secrets-manager/) (`remoteRef.version` as a staging label), checked 2026-12-28 (the step 7.8 spec's facts)
- External Secrets: ["ExternalSecret"](https://external-secrets.io/latest/api/externalsecret/) (the `force-sync` annotation and `refreshPolicy`), checked 2026-12-28 (the step 7.8 spec's facts)
