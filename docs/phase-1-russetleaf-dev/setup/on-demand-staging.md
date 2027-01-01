# On-demand staging setup guide

The step-by-step procedure for the parts of on-demand staging (Phase 1 [step 5.6](../plan.md#step-56-on-demand-staging), [spec](../../specs/phase-1/5.6-on-demand-staging.md)) that are done by hand: the order in which its changes are merged and applied, the Argo CD account `staging-test`'s token and the Slack bot token's copy in Secrets Manager, the first run of the workflow `staging-test` with the step's acceptance tests, and the two tokens' renewals. Staging itself is code: the Applications `mariadb-staging`, `wordpress-staging` and `staging-test`, the scrub, the smoke tests and ZAP's plan in `russetleaf-gitops`, the keys, secrets, service token and Access policy in `russetleaf-infra/envs/onprem`, the chart's `cache.enabled` in `russetleaf-wordpress`, and the workflow in `russetleaf-onprem-jobs`.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

> [!IMPORTANT]
> Checked by the verifier seven times on 2026-12-28 and by the reviewer twice, with every finding applied. Still pending the operator, and not handed over until answered: Part 5 step 1's reading of the release's version (decision 21, whose facts changed on 2026-12-31: the operator's own `gh` token, which its option A would have widened, no longer exists), Part 2 item 4's rehearsal (decision 20), and where Part 5 step 4 downloads the results artifact (decision 28 of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#pending-decisions-2026-12-31-the-by-hand-gh-jobs)). Part 3 and Part 7 follow decision 6 (answered A on 2026-12-28); the findings of the verifier on their commands are applied (`--plaintext`, the group's join and leave, the sign-in screens, the read-only checks, `--prompts-enabled` and the sign-out), and so are the hand-off findings of the final check by the verifier (each part's step 0 of read-only checks, the sign-ins written out in full, the reminder moved by the coding agent, the token IDs copied by the coding agent, the Secret's digest compared with Secrets Manager's, `argocd logout --prompts-enabled=false`); the changed blocks get one more check by the verifier before the hand-over. The blocks changed by the second review's fixes (Part 2 item 2 sub-step 1 and item 4 sub-step 6, the read-only checks of the clone) get one more check by the verifier before the hand-over. The findings D1 to D7 of the verifier on Parts 3 and 7 are applied (the admin AWS session checked before step 6, the production Application's `403` with its existence checked in step 0, the reminder a month before the expiry, the Google and AWS screens' wording, and step 0's stop conditions). Part 2 item 4's sub-steps 1, 4 and 5 were rebuilt on 2026-12-31 as browser steps, since the operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 11, answered D); the verifier checked them against GitHub's documentation on 2026-12-31, with every finding applied, and the screens GitHub's pages do not describe are marked as on-screen checks. The same day, the `gh` lines left the read-only checks of Parts 1, 3 and 7, and Part 5's steps 1, 2 and 4 were rebuilt as browser steps (the run started from **Run workflow**, watched on its page, and its results downloaded from **Artifacts**); those changes go through the verifier before the hand-over.

## What to have ready

- Steps 4.5 (MariaDB Operator, the backups and the restore key), 4.6 (Loki), 5.2 (the chart) and 5.5 (the runners, the private repository `russetleaf-onprem-jobs` and its dispatch path) done.
- The Cloudflare API token `rl-onprem-opentofu` with the permission **Access: Service Tokens Write**, which the [Cloudflare Zero Trust setup guide](cloudflare-zero-trust.md#part-3-create-the-api-token-once) gives it when it is created.
- The workstation with the WireGuard tunnel up, the operator's kubeconfig, the Argo CD and AWS CLIs, the browser signed in on `https://github.com` as the operator's personal GitHub account (the operator keeps no `gh` sign-in for routine work: [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 11, answered D), and the Bitwarden CLI signed in to the project's account in its own data folder (Part 1 checks each but the browser's GitHub sign-in, which GitHub asks for when a page needs it: the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey, no PIN).
- At least one release of `russetleaf-wordpress` with its image and chart digests in staging's references (`apps/wordpress/overlays/onprem-staging/values.yaml` and `bootstrap/onprem/wordpress-staging.yaml`), for Part 5.

## Part 1: Read-only checks

Nothing here changes anything. Each block sets what it needs itself, since a hand-off logs each block in a child shell where an `export` does not last. First the tunnel, the cluster and the AWS session:

```bash
nmcli -t -f NAME,STATE connection show --active | grep '^rl-onprem-vpn:' || echo "WireGuard tunnel DOWN"
kubectl get nodes -o name
kubectl get namespace wordpress-staging actions-runner-controller-runners -o name
argocd version --client --short
aws sts get-caller-identity --profile rl-onprem-readonly --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
```

Expected: `rl-onprem-vpn:activated`; the three nodes; `namespace/wordpress-staging` and `namespace/actions-runner-controller-runners` (the first exists once `russetleaf-gitops`'s change is synced, Part 2); Argo CD's client version; `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_read-only_<suffix>/<session name>`. If the tunnel is down, bring it up with `nmcli connection up rl-onprem-vpn` (Expected: `Connection successfully activated`). If the AWS command fails (an expired or missing session), sign in with the block below: it opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-` (AWS's pages do not name its button): select the button that allows the access; the screen decides. The profiles `rl-onprem-readonly` and `rl-onprem-admin` are the account `russetleaf-onprem` with the permission sets `read-only` and `admin`; one sign-in serves both.

```bash
aws sso login --sso-session russetleaf
```

Expected: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

Then the Bitwarden CLI: the block sets its data folder, checks that it is signed in to the project's account, and whether it is unlocked; only yes or no is printed, never the address:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
```

Expected: `project vault: yes` and `Bitwarden unlocked`. If it prints `project vault: NO`, stop until the Bitwarden CLI sign-in of the [account sign-in guide](account-sign-in.md) has been done in this data folder. If it prints `Bitwarden LOCKED`, unlock it with this block, on its own and not logged, since `bw unlock` asks `Master password:` for the Bitwarden master password of the project's account, typed from memory. Then run the check block again:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
export BW_SESSION="$(bw unlock --raw)"
```

## Part 2: The order of the changes

Each change goes through its own pull request, merged when its checks pass, in this order, since each needs the one before:

1. **`russetleaf-wordpress`'s `cache.enabled`** (branch `prep-5.6-staging`): the chart's switch for the object cache and `WP_REDIS_DISABLED` in the image. Its release gives the image and chart digests staging names (step 5.3's release workflow).
2. **`russetleaf-infra`'s `envs/onprem` change** (branch `prep-5.6-staging`): the staging user narrowed to the staging media bucket and its key created, the backup key's statement for the restore user only, the staging Secrets Manager entries, and the service token with its Access policy. Its pull request is merged when its checks pass; the operator then applies `envs/onprem` from `main`, with the commands of `envs/onprem`'s README (its Parts 1, 4, 5 and 6), copied here:

    1. **Read-only checks, then the switch to `main`: the clone's branch and state, and the Cloudflare token's reach.** The clone is shared, so the block first prints the branch checked out and stops if `git status --short --untracked-files=no` shows any change to tracked files, switching to `main` only when there is none. Untracked files are left out ("--untracked-files=no: Show no untracked files", [`git status`](https://git-scm.com/docs/git-status)) because the clone always holds agents' worktrees under `.claude/worktrees/`, which are untracked, and a switch never loses untracked files: it is aborted only "if the operation leads to loss of local changes" ([`git switch`](https://git-scm.com/docs/git-switch)). The token `rl-onprem-opentofu` needs **Access: Service Tokens** (Edit on the dashboard, Write in the API, [Cloudflare's API token permissions](https://developers.cloudflare.com/fundamentals/api/reference/permissions/)); an existing token gains it in a working session (editing a token is not documented by Cloudflare, so that session follows the screen). Listing service tokens needs Read or Write, so a `success` here shows the token reaches them; creating the token in the apply then shows Write:

        ```bash
        git -C ~/GitHub/russetleaf-infra branch --show-current
        if [ -n "$(git -C ~/GitHub/russetleaf-infra status --short --untracked-files=no)" ]; then
          echo "russetleaf-infra has uncommitted changes: stop"
        else
          git -C ~/GitHub/russetleaf-infra switch main && git -C ~/GitHub/russetleaf-infra pull --ff-only \
            && git -C ~/GitHub/russetleaf-infra branch --show-current || echo "switch or pull FAILED: stop"
        fi
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        if [ "$(bw status | jq -r .status)" != unlocked ]; then
          echo "Bitwarden LOCKED: unlock it as in Part 1, then run this block again"
        else
          bw sync
          item='Cloudflare russetleaf - rl-onprem-opentofu API token'
          token="$(bw get password "${item}")"
          account_id="$(bw get item "${item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
          if [ -z "${token}" ] || [ -z "${account_id}" ]; then
            echo "token or account ID EMPTY in Bitwarden: stop"
          else
            printf 'Authorization: Bearer %s\n' "${token}" | curl -s --header @- "https://api.cloudflare.com/client/v4/accounts/${account_id}/access/service_tokens" | jq '{success, errors: [.errors[]?.message]}'
          fi
          unset item token account_id
        fi
        ```

        Expected: the branch checked out (whatever it is), then, on a clean tree, the pull asks for a touch of a YubiKey (the SSH key), then `main`; `russetleaf-infra has uncommitted changes: stop` means another session or person has work in progress there: stop and ask before going on, never discard it. `switch or pull FAILED: stop`, after Git's own message (for example `Not possible to fast-forward, aborting.` or a refused touch), means `main` is not up to date: stop. Then `Syncing complete.`; `"success": true` and `"errors": []`. `"success": false` with an authentication error means the token lacks the permission: stop until the working session has added it.
    2. **The terminal's variables.** First, on its own and not logged, since the `cd` must last in the terminal (direnv loads the state passphrase when the prompt returns):

        ```bash
        cd ~/GitHub/russetleaf-infra/envs/onprem
        ```

        Then, also on its own and not logged, since its exports must last in the terminal:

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

        Then the check and `tofu init`:

        ```bash
        for v in TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url; do
          [ -n "${!v}" ] && echo "${v} set" || echo "${v} EMPTY"
        done
        ls onprem.auto.tfvars
        tofu init
        ```

        Expected: each of the eight names followed by `set`; `onprem.auto.tfvars`; `OpenTofu has been successfully initialized!`. An `EMPTY` passphrase means direnv has not loaded it (`direnv allow` not given for the folder, or the prompt has not returned since the `cd`).
    3. **Plan, saved as text and checked:**

        ```bash
        tofu plan -out=onprem.tfplan
        tofu show -no-color onprem.tfplan > <scratchpad>/onprem-plan.txt
        tofu show -json onprem.tfplan > /dev/shm/onprem-plan.json
        AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/onprem-plan.json; rm -f /dev/shm/onprem-plan.json
        ```

        Expected in the plan: an update in place of `aws_iam_group_policy.cluster["staging"]` (two statements removed) and of `aws_kms_key.db_backups` (the statement `RestoreRead` with one principal); `aws_iam_access_key.cluster["staging"]`, five `aws_secretsmanager_secret.staging`, three secret versions, `cloudflare_zero_trust_access_service_token.staging_test` and `cloudflare_zero_trust_access_policy.staging_test` created; an update in place of `cloudflare_zero_trust_access_application.admin["staging.russetleaf.dev"]` (a second policy); nothing destroyed. `tools/check_plan.py`: `0 problem(s)`. The plan's text is read from the scratchpad file, never pasted; `<scratchpad>` is a placeholder the agent replaces with its scratch folder's path when it hands the step over (as written, the line is not valid bash).
    4. **Apply:**

        ```bash
        tofu apply onprem.tfplan
        rm onprem.tfplan
        ```

        Expected: `Apply complete!` with the plan's counts. Then the two policies read back, read-only (the Checks' first item):

        ```bash
        aws iam get-group-policy --profile rl-onprem-readonly --group-name rl-onprem-staging --policy-name rl-onprem-staging \
          --query 'PolicyDocument.Statement[].Resource' --output json
        key="$(aws kms describe-key --profile rl-onprem-readonly --region us-east-1 --key-id alias/rl-onprem-db-backups --query KeyMetadata.KeyId --output text)"
        aws kms get-key-policy --profile rl-onprem-readonly --region us-east-1 --key-id "${key}" --policy-name default --query Policy --output text \
          | jq -r '.Statement[] | select(.Sid == "RestoreRead") | .Principal.AWS' | sed -E 's/::[0-9]{12}:/::<account>:/'
        unset key
        ```

        Expected: only the staging media bucket's ARNs (the bucket and `/*`) in the staging user's policy; then one principal for `RestoreRead`, `arn:aws:iam::<account>:user/rl-onprem-cluster/rl-onprem-db-restore` (the cluster users have the path `/rl-onprem-cluster/`, `local.cluster_path` in `iam.tf`). The account ID is masked in the output. `get-group-policy` returns `PolicyDocument`, and `get-key-policy` returns the fields `Policy` and `PolicyName`, so `--query Policy` keeps only the policy's JSON string for `jq`; for `--policy-name`, AWS says "Valid values are `default` and `AWS_RAM`" ([`get-key-policy`](https://docs.aws.amazon.com/cli/latest/reference/kms/get-key-policy.html)); if `read-only` is refused either call, use `--profile rl-onprem-admin`.
    5. **Finish,** on its own and not logged, since `unset` must act on the terminal itself:

        ```bash
        bw lock
        unset BW_SESSION CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
        ```

        Expected: `Your vault is locked.`
3. **`russetleaf-gitops`'s change** (branch `prep-5.6-staging`), with its follow-ups once steps 4.5, 5.5 and 4.6 are on `main` ([improvement I1-100](../improvements.md)): the staging runner pods' account and token mounts, and Loki's network policy rule. Argo CD syncs `staging-test` and the AppProjects; `mariadb-staging` and `wordpress-staging` appear `OutOfSync` and `Missing`, and stay so until a run.
4. **`envs/onprem`'s pinned values commit** (`gitops_values_ref` in `locals.tf`) moved to the merged commit, since Argo CD's values changed (the local account and its rules). The operator always opens this pull request with the sub-steps below, even when Renovate has opened its own: Renovate rebuilds its pull request's body on every run and leaves it alone only when the hash of the body it would write matches the hash of the pull request's current body (one of five conditions) (`existingPrBodyHash === newPrBodyHash`, [Renovate's pull request worker](https://github.com/renovatebot/renovate/blob/main/lib/workers/repository/update/pr/index.ts)), so a Change section added to Renovate's pull request by hand would be gone after its next run. Renovate's pull request, if any, is closed after the merge (sub-step 5).
    1. **Read-only, Renovate's pull request, the clone and the signing key:**

        ```bash
        git -C ~/GitHub/russetleaf-infra status --short --untracked-files=no | wc -l
        git -C ~/GitHub/russetleaf-infra branch --show-current
        ssh-add -l | grep -c 'russetleaf git signing'
        ```

        Expected: `0` (no uncommitted change to tracked files; the agents' untracked worktrees are left out, as in step 2's sub-step 1), `main`, and `1`. Then, in the browser, since the operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 11, answered D), open Renovate's open pull requests for the pin, signed in on `https://github.com` as the operator's personal GitHub account: [`https://github.com/russetleaf/russetleaf-infra/pulls?q=is%3Apr+is%3Aopen+author%3Aapp%2Frussetleaf-renovate+russetleaf-gitops+in%3Atitle`](https://github.com/russetleaf/russetleaf-infra/pulls?q=is%3Apr+is%3Aopen+author%3Aapp%2Frussetleaf-renovate+russetleaf-gitops+in%3Atitle). If GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). Expected: an empty list, or one pull request, Renovate's; note its number if there is one. `author:app/<name>` finds pull requests opened by a GitHub App, and `in:title` limits the word to the title ([searching issues and pull requests](https://docs.github.com/en/search-github/searching-on-github/searching-issues-and-pull-requests)). Renovate names the pin `russetleaf-gitops` (`depNameTemplate` in the repository's `renovate.json`), and its default title for a digest update is built from `commitMessageTopic: '{{{depName}}} digest'` and `commitMessageExtra: 'to {{newDigestShort}}'` ([Renovate's configuration options](https://github.com/renovatebot/renovate/blob/main/lib/config/options/index.ts)), so its pull request reads `Update russetleaf-gitops digest to <short commit>` (an earlier one in this repository had exactly that title), opened by `russetleaf-renovate`. If such a pull request is listed, go on with sub-steps 2 to 5 all the same; sub-step 5 closes Renovate's pull request once the operator's own is merged. If the `ssh-add` line printed `0`, load the signing key with the next block, on its own and not logged, since it prompts; otherwise skip it.

        ```bash
        ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
        ```

        It asks `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:` for the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`. Expected: `Identity added: …`.
    2. **The change, on a new branch,** with the new commit checked to be a full 40-character hash before anything is written, so a failed fetch never pins an empty value:

        ```bash
        git -C ~/GitHub/russetleaf-gitops fetch --quiet origin main
        sha="$(git -C ~/GitHub/russetleaf-gitops rev-parse origin/main)"
        if [[ "${sha}" =~ ^[0-9a-f]{40}$ ]]; then
          cd ~/GitHub/russetleaf-infra && git pull --ff-only && git switch -c 5.6-gitops-values-ref \
            && sed -i -E "s/(gitops_values_ref = \")[0-9a-f]{40}(\")/\1${sha}\2/" envs/onprem/locals.tf \
            && git diff --stat
        else
          echo "gitops commit NOT FOUND: nothing changed"
        fi
        ```

        Expected: the fetch and the pull each ask for a touch of a YubiKey (the SSH key); `1 file changed, 1 insertion(+), 1 deletion(-)`. On `gitops commit NOT FOUND`, stop.
    3. **The checks the pull request's checklist names,** on the changed tree, then the commit and the push:

        ```bash
        cd ~/GitHub/russetleaf-infra && [ "$(git branch --show-current)" = 5.6-gitops-values-ref ] \
          && pre-commit run --all-files \
          && git commit -S -am "envs/onprem: gitops_values_ref to $(git -C ~/GitHub/russetleaf-gitops rev-parse origin/main) (step 5.6's Argo CD account)" \
          && git push -u origin 5.6-gitops-values-ref
        ```

        Expected: every hook `Passed` or `Skipped`; the commit, signed with no prompt; the push asks for a touch of a YubiKey (the SSH key), then prints `branch '5.6-gitops-values-ref' set up to track …`. A failed hook stops the block before the commit.
    4. **The pull request,** its body written from `russetleaf-infra`'s template (`.github/pull_request_template.md`, its sections in order) to a file in `/dev/shm`, copied to the clipboard and pasted into the pull request form in the browser, where the operator opens and merges pull requests ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decisions 2 and 11, answered A and D). The issue is step 5.6's in `russetleaf-docs`, [#41](https://github.com/russetleaf/russetleaf-docs/issues/41) ("[P1] 5.6 On-demand staging", found with `gh issue list -R russetleaf/russetleaf-docs --search '5.6 in:title'` when this guide was written). The risk is high by the template's own text ("touches … Argo CD"), so the window is the monthly maintenance window ([ADR 1063](../adr/1063-change-management.md)):

        ```bash
        sha="$(git -C ~/GitHub/russetleaf-gitops rev-parse origin/main)"
        b=/dev/shm/rl-pr-body-gitops-values-ref.md
        {
          printf '## Summary\n\nMoves the pinned Argo CD values commit (`gitops_values_ref` in `envs/onprem/locals.tf`) to russetleaf-gitops %s, which adds the Argo CD local account `staging-test` and its rules for step 5.6, so a fresh bootstrap gets them.\n\n' "${sha}"
          printf '## Links\n\n- **Issue:** https://github.com/russetleaf/russetleaf-docs/issues/41\n- **Spec:** https://docs.russetleaf.dev/specs/phase-1/5.6-on-demand-staging/\n\n'
          printf '## Change\n\nA production change ([ADR 1063](https://docs.russetleaf.dev/phase-1-russetleaf-dev/adr/1063-change-management/)).\n\n- **Type:** normal\n- **Risk:** high: it touches Argo CD (the template'"'"'s rule), though only the pinned values a fresh bootstrap uses; Argo CD already runs these values through its self-management, and inline manifests are off (`bootstrap_inline_manifests` is false), so the running cluster is not changed\n- **Impact:** none expected on the running cluster; a fresh bootstrap gets the staging-test account; no effect on security or privacy beyond the account step 5.6 adds\n- **Tested:** the required checks; the pin is a local, so no plan shows it before the merge; rehearsal: pending the operator'"'"'s decision (spec open decision 20), since ADR 1063 asks a high-risk change for one and the values reach a cluster only on a fresh bootstrap; after the merge, the plan in this guide'"'"'s Part 2 item 4 is expected to show no changes\n- **Rollback:** revert this pull request and apply `envs/onprem`, about 15 minutes\n- **Window:** the monthly maintenance window, the first Saturday of the month, 09:00-13:00 New York time\n- **Verified:** (added as a comment after the merge and apply)\n\n'
          printf '## Checklist\n\nTick each item, or leave it empty and say why under it.\n\n- [x] **Docs updated, or not needed:** not needed; the setup guide `on-demand-staging.md` describes this step\n- [x] **Decisions recorded,** or none made: none made\n- [x] **Deferred work recorded,** or none: none\n- [ ] **Checks pass locally:** `pre-commit run --all-files` and markdownlint\n\n  `pre-commit run --all-files` passes; markdownlint is not run on the workstation (it needs sudo) and runs in CI\n'
        } > "${b}"
        [ -s "${b}" ] && echo "body written: $(wc -l < "${b}") lines"
        unset sha b
        ```

        Expected: `body written: <n> lines`. Then, in the browser ([using query parameters to create a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/using-query-parameters-to-create-a-pull-request), [creating a pull request](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request)), with the body copied only after the sign-in, since copying the Bitwarden password replaces the clipboard:

        1. **Open the form:** open [`https://github.com/russetleaf/russetleaf-infra/compare/main...5.6-gitops-values-ref?quick_pull=1`](https://github.com/russetleaf/russetleaf-infra/compare/main...5.6-gitops-values-ref?quick_pull=1) (`quick_pull=1` opens the form directly), signed in on `https://github.com` as the operator's personal GitHub account; if GitHub asks to sign in, it asks for the password from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN). Expected: the form to open a pull request, with the **base** branch `main` and the **compare** branch `5.6-gitops-values-ref` (the two branch menus GitHub's page names), a title field, and the description box holding the repository's template.
        2. **Copy the body** to the clipboard and check the copy, in the terminal. This needs a Wayland session (the workstation's GNOME desktop) and the `wl-clipboard` package, which `scripts/workstation/setup-ubuntu.sh` installs. `wl-copy` stays running to serve the clipboard, so its output is discarded; it copies the file as it is, final newline included, and `wl-paste -n` adds no newline of its own, so the comparison checks the exact bytes:

            ```bash
            b=/dev/shm/rl-pr-body-gitops-values-ref.md
            [ -s "${b}" ] && wl-copy < "${b}" >/dev/null 2>&1 && wl-paste -n | cmp -s - "${b}" && echo "body copied" || echo "body NOT copied"
            unset b
            ```

            Expected: `body copied`. On `body NOT copied`, run the block that writes the body again, then this one. Copy nothing else until the body is pasted in sub-step 3, since a new copy replaces it.
        3. **Type the title and paste the body:** in the title field, type `envs/onprem: gitops_values_ref for step 5.6`. Click in the description box, select all of the template's text (Ctrl+A), and paste the body (Ctrl+V) in its place. Expected: the description box starts with `## Summary` and holds a `## Change` heading with the **Type**, **Risk**, **Impact**, **Tested**, **Rollback**, **Window** and **Verified** lines, and no `<!--` from the template is left.
        4. **Create it:** click **Create pull request** (GitHub's documentation writes it Create Pull Request), not **Create draft pull request** in the button's drop-down (written Create Draft Pull Request there). Expected: the pull request's page opens, at `https://github.com/russetleaf/russetleaf-infra/pull/<number>`, with the pull request open and its checks starting at the bottom of the page. Note the number. Then delete the body file:

            ```bash
            rm -f /dev/shm/rl-pr-body-gitops-values-ref.md && echo "body file deleted"
            ```

            Expected: `body file deleted`. If the pull request was not created, keep the file, and open the form (sub-step 1) and copy the body (sub-step 2) again.
    5. **The merge,** in the maintenance window, once the checks pass, in the browser ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)). The merged commit's subject is typed, so it is the same whatever GitHub's default squash message would be:

        1. **Open the pull request:** open `https://github.com/russetleaf/russetleaf-infra/pull/<number>`, with the number noted in sub-step 4, signed in as in sub-step 4. Expected: the pull request `envs/onprem: gitops_values_ref for step 5.6`, open.
        2. **Wait for the checks:** scroll down to the bottom of the pull request and watch the list of checks. Expected: every check listed shows a green check. The `merge-gate` row (`merge-gate / merge-gate`) passes by itself, as the operator's own change from a branch that does not start with `agent/` ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 8, answered A); no approval is needed, and GitHub does not let an author approve their own pull request. If a check fails, nothing is merged: stop, and bring the failure to the session.
        3. **Merge it,** once every check is green, on the same page: click the merge dropdown, select **Squash and merge**, click **Squash and merge**; in the commit message's title field, which already holds the single commit's subject, usually with `(#<number>)` added by GitHub after a space, replace its text with `envs/onprem: gitops_values_ref for step 5.6 (#<number>)`, with the pull request's number (an on-screen check: GitHub's page says to "type a commit message or accept the default message" and names no separate title field); if the account has more than one email address associated with it, click the email address drop-down menu and select the address to use as the Git author email address; then click **Confirm squash and merge**. Expected: the pull request shows **Merged** (an on-screen check: GitHub's page does not describe the screen after the merge). If the page then offers **Delete branch**, click it; Expected: the branch shown as deleted.
        4. **Close Renovate's pull request,** only if sub-step 1 listed one ([closing a pull request](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/closing-a-pull-request)): open the search of sub-step 1 again, [`https://github.com/russetleaf/russetleaf-infra/pulls?q=is%3Apr+is%3Aopen+author%3Aapp%2Frussetleaf-renovate+russetleaf-gitops+in%3Atitle`](https://github.com/russetleaf/russetleaf-infra/pulls?q=is%3Apr+is%3Aopen+author%3Aapp%2Frussetleaf-renovate+russetleaf-gitops+in%3Atitle), and click Renovate's pull request. At the bottom of its **Conversation** tab, type `Superseded by #<number>` in the comment box, with the number of the pull request merged above, and click **Comment** (GitHub's page names the **Comment** button only for comments on the **Files changed** tab, so the label here is an on-screen check). Then, with the comment box empty, click **Close pull request**, below the comment box (while the box holds text, the button usually reads **Close with comment**, an on-screen difference; posting the comment first keeps the label **Close pull request** that GitHub's page names). Expected: the comment shown in the conversation, then the pull request shown as **Closed**. If the search lists no pull request, Renovate had not opened one, and nothing is closed.
    6. **The apply,** with step 2's sub-steps written out again for this second plan. First, the clone back on `main` with the merge pulled, and the vault (step 2's sub-step 5 locked it):

        ```bash
        git -C ~/GitHub/russetleaf-infra branch --show-current
        if [ -n "$(git -C ~/GitHub/russetleaf-infra status --short --untracked-files=no)" ]; then
          echo "russetleaf-infra has uncommitted changes: stop"
        else
          git -C ~/GitHub/russetleaf-infra switch main && git -C ~/GitHub/russetleaf-infra pull --ff-only \
            && git -C ~/GitHub/russetleaf-infra branch --show-current \
            && git -C ~/GitHub/russetleaf-infra log -1 --format=%s || echo "switch or pull FAILED: stop"
        fi
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
        ```

        Expected: the branch checked out, `5.6-gitops-values-ref` (any other branch means someone has switched the clone since sub-step 2: stop and ask), then, with no uncommitted change to tracked files, the pull asks for a touch of a YubiKey (the SSH key); `main`; `switch or pull FAILED: stop` means `main` is not up to date: stop; the merged commit's subject, `envs/onprem: gitops_values_ref for step 5.6 (#<number>)`, typed in sub-step 5.3 (`russetleaf-infra has uncommitted changes: stop` means work in progress there: stop and ask, never discard it); most likely `Bitwarden LOCKED`, since step 2's sub-step 5 locked the vault. Only on `Bitwarden LOCKED`, unlock it with this block, on its own and not logged, since it prompts: `bw unlock` asks `Master password:` for the project account's master password, typed from memory.

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        export BW_SESSION="$(bw unlock --raw)"
        ```

        Expected: the prompt returns with no output. Then, on its own and not logged, since the `cd` must last in the terminal:

        ```bash
        cd ~/GitHub/russetleaf-infra/envs/onprem
        ```

        Then, also on its own and not logged, since its exports must last in the terminal:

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

        Then the check, `tofu init` and the plan:

        ```bash
        for v in TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url; do
          [ -n "${!v}" ] && echo "${v} set" || echo "${v} EMPTY"
        done
        tofu init
        tofu plan -no-color -out=onprem.tfplan 2>&1 | grep -E '^(No changes|Plan:|Error)'
        tofu show -no-color onprem.tfplan > <scratchpad>/onprem-plan-values-ref.txt
        tofu show -json onprem.tfplan > /dev/shm/onprem-plan.json
        AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/onprem-plan.json; rm -f /dev/shm/onprem-plan.json
        ```

        Expected: each of the eight names followed by `set`; `OpenTofu has been successfully initialized!`; most likely `No changes. Your infrastructure matches the configuration.`, since `gitops_values_ref` feeds only the `data.http` read of Argo CD's values (`manifests.tf`), and those values reach a resource only when `bootstrap_inline_manifests` is true, which it is not by default (`variables.tf`); this is read from the code, not yet seen on the screen, and the screen decides; `tools/check_plan.py`: `0 problem(s)`. The plan's text is read from the scratchpad file (`<scratchpad>` is replaced by the agent with its scratch folder's path at hand-off). On `No changes`, skip the apply and delete the plan file:

        ```bash
        rm onprem.tfplan
        ```

        Otherwise, after the agent has read the plan's text and found only what the merge explains, apply it:

        ```bash
        tofu apply onprem.tfplan
        rm onprem.tfplan
        ```

        Expected: `Apply complete!` with the plan's counts. Then finish, on its own and not logged, since `unset` must act on the terminal itself:

        ```bash
        bw lock
        unset BW_SESSION CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
        ```

        Expected: `Your vault is locked.`
5. **`russetleaf-onprem-jobs`'s workflow** `.github/workflows/staging-test.yml`, from `russetleaf-gitops/onprem-jobs/staging-test.yml` ([improvement I1-99](../improvements.md)).

## Part 3: The Argo CD account's token

The account `staging-test` exists once Part 2's third change is synced. Its token lasts 90 days ([ADR 1061](../adr/1061-credential-rotation.md)) and goes straight from Argo CD into Secrets Manager, as JSON with the field `token`; it is never shown or written to a file. Argo CD: `argocd account generate-token` "Generate account token", with `-a, --account` "Account name. Defaults to the current account." and `-e, --expires-in` "Duration before the token will expire. (Default: No expiration)" ([`argocd account generate-token`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_generate-token/)).

> [!NOTE]
> **Decision 6 (answered by the operator on 2026-12-28: A):** the token is made after step 4.7, by a member of `russetleaf-platform-admin@` signed in to `argocd-server` through Dex (step 4.7's public client `argocd-cli`), with a 90-day expiry. Argo CD's account commands do not work in `--core` mode ("Some server-side operations — such as generating project tokens or managing accounts — are not available in `--core` mode", [Argo CD, user management](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/)), so the steps sign in through a port-forward. Argo CD lets an account's own token make further tokens for that account with any expiry, so a leaked token is handled by deleting it and checking the account's token list (Part 7), never by waiting for it to expire. Part 3 waits for step 4.7 to be built.

**Step 0. Read-only checks,** changing nothing: the tunnel, the cluster, the CLIs, the AWS session and the secret's versions (Part 1's first block, with the secret added):

```bash
nmcli -t -f NAME,STATE connection show --active | grep '^rl-onprem-vpn:' || echo "WireGuard tunnel DOWN"
kubectl get nodes -o name
kubectl get namespace wordpress-staging actions-runner-controller-runners -o name
argocd version --client --short
aws sts get-caller-identity --profile rl-onprem-readonly --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
aws secretsmanager describe-secret --profile rl-onprem-readonly --region us-east-1 \
  --secret-id rl/onprem/actions-runner-controller-runners/argocd-staging-test-token \
  --query '{Name: Name, Versions: VersionIdsToStages}' --output json
```

If kubelogin's cached token has expired, the first `kubectl` command opens the browser at the cluster's sign-in: Cloudflare Access's login page, only when the browser has no Access session, where the operator chooses Google and the account `<name>@russetleaf.dev`; then Google's sign-in for `<name>@russetleaf.dev`, which asks for its password, from the Bitwarden item `Google Workspace russetleaf - operator login`, then a touch of a YubiKey (and its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it).

Expected: `rl-onprem-vpn:activated`; the three nodes; `namespace/wordpress-staging` and `namespace/actions-runner-controller-runners`; Argo CD's client version; `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_read-only_<suffix>/<session name>`; then the secret's name, `rl/onprem/actions-runner-controller-runners/argocd-staging-test-token`, and `"Versions": null` (or `{}`) before its first value. If the secret already has a version (an earlier run stopped after its write), go on: step 5 adds a new version and makes it current. OpenTofu creates the secret with no version, and AWS says "Secrets Manager only returns fields that have a value in the response"; a version listed with `AWSCURRENT` does not by itself prove a value is stored: "The `VersionIdsToStages` field in the response includes every version ID that has a staging label attached, even if that version doesn’t contain a secret value. In contrast, `ListSecretVersionIds` only returns versions that contain a secret value. To check whether a secret version contains a value, call GetSecretValue." ([`describe-secret`](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/describe-secret.html)). The check of the token's use (step 6) reads the value with `get-secret-value`. If a namespace is `NotFound`, or `describe-secret` answers `ResourceNotFoundException`, stop: Part 2's changes are not yet applied and synced. If it prints `WireGuard tunnel DOWN`, bring the tunnel up with `nmcli connection up rl-onprem-vpn` (Expected: `Connection successfully activated`) and run the block again. If either AWS command fails (an expired or missing session), sign in with the block below, on its own and not logged, since it waits for the browser, then run the check block again. It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-` (AWS's pages do not name its button): select the button that allows the access; the screen decides. The profiles `rl-onprem-readonly` and `rl-onprem-admin` are the account `russetleaf-onprem` with the permission sets `read-only` and `admin`; one sign-in serves both:

```bash
aws sso login --sso-session russetleaf
```

Expected: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

1. **Join `russetleaf-platform-admin@` for the length of this part** ([spec 4.7](../../specs/phase-1/4.7-cluster-access.md), decision 3B: the operator joins the group when needed and leaves after). Every `argocd` command below reaches `argocd-server` through a port-forward, which needs `create` on `pods/portforward` in `argocd`; only `platform-admin` grants it, so without the group the port-forward is refused. Group membership is changed in the Admin console signed in as the admin-only account, since the daily account holds no admin role. In a private browser window, open `https://admin.google.com` and sign in as `<name>-admin@russetleaf.dev`: the page asks for the password, from the Bitwarden item `Google Workspace russetleaf - super admin login`, then for a security key: touch a YubiKey (and enter its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it). Then, as Google gives the steps ([Add or invite users to a group](https://knowledge.workspace.google.com/admin/groups/add-or-invite-users-to-a-group)): **Menu → Directory → Users**, click the name of the user whose email address is `<name>@russetleaf.dev` (the daily account), and at the top click **Groups**. First the read-only check: if `russetleaf-platform-admin@russetleaf.dev` is already listed, an earlier run left the operator in the group; do not add it again, go on, and still leave the group at this part's last step. Otherwise click **Add user to groups**, enter `russetleaf-platform-admin`, select the group when it appears, and click **Add**. Expected: `russetleaf-platform-admin@russetleaf.dev` listed on the account's **Groups** page (Google's page does not describe the list after **Add**; the screen decides). Keep the window open for the last step. Dex reads the groups at each sign-in, so the membership reaches the cluster and Argo CD only at the next sign-in, which the next two steps make.
2. **Sign in to the cluster again, with the new group, check the port-forward right, and check that production's Application exists,** changing nothing. `kubectl oidc-login clean` deletes kubelogin's cached tokens, which still hold the groups of the last sign-in; the next `kubectl` command then opens kubelogin's own sign-in in the browser, through the kubeconfig. The Application is read here, with the group, and not in step 0: the daily `operator` role cannot read Applications, since Argo CD's chart (`argo-helm`) is installed with `createAggregateRoles` false, so the chart adds no rules for Argo CD's resources to the cluster's aggregated roles:

    ```bash
    kubectl oidc-login clean
    kubectl auth can-i create pods/portforward -n argocd
    kubectl -n argocd get application wordpress -o name
    ```

    The sign-in screens come in this order, which no vendor documents as a whole, so the screen decides: first Cloudflare Access's login page, only when the browser has no Access session, where the operator chooses Google and the account `<name>@russetleaf.dev`; then Google's sign-in for `<name>@russetleaf.dev`, which asks for its password, from the Bitwarden item `Google Workspace russetleaf - operator login`, then a touch of a YubiKey (and its FIDO2 PIN, from `YubiKeys - PINs`, if the browser asks for it); Dex shows no approval screen.

    Expected: `Deleted the token cache from <folder>`, and a line about the keyring (`Deleted the token cache from the keyring`, or `Could not delete the token cache from the keyring: <reason>` when nothing is kept there; either is fine), the messages of kubelogin's source ([`clean.go`](https://github.com/int128/kubelogin/blob/master/pkg/usecases/clean/clean.go)); then, after the sign-in, `yes`; then `application.argoproj.io/wordpress`, the production Application that step 6 checks the token is refused. A `no`, or a `Forbidden` error for the Application, means the token lacks the group: check the account's **Groups** page in the Admin console, then run this block again. If it is `NotFound`, stop: production is not deployed, and step 6's refusal would prove nothing.
3. **Sign in to Argo CD through Dex,** a block of its own since it waits for the browser. With `--port-forward`, no server address is given: Argo CD's source accepts no argument then and names the context `port-forward` (`if len(args) != 1 && !clientOpts.PortForward && !clientOpts.Core {` and `server = "port-forward"`, [`login.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/login.go)), although the reference's usage line reads `argocd login SERVER [flags]` ([`argocd login`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/)). `--plaintext` is needed on every `argocd` command here: `argocd-server` runs with `server.insecure: true` (`russetleaf-gitops`, `platform/argocd/overlays/onprem/values.yaml`), serving plain HTTP behind the tunnel, and the client still tries TLS through a port-forward unless told not to (`apiclient.go`):

    ```bash
    argocd login --plaintext --port-forward --port-forward-namespace argocd --sso
    ```

    It opens the browser at Dex's sign-in. The sign-in screens come in this order, which no vendor documents as a whole, so the screen decides: first Cloudflare Access's login page, only when the browser has no Access session, where the operator chooses Google and the account `<name>@russetleaf.dev`; then Google's sign-in for `<name>@russetleaf.dev`, which asks for its password, from the Bitwarden item `Google Workspace russetleaf - operator login`, then a touch of a YubiKey (and its FIDO2 PIN, from `YubiKeys - PINs`, if the browser asks for it); Dex shows no approval screen.

    Expected: `Performing authorization_code flow login: <url>`, `Opening system default browser for authentication`, then `'<name>@russetleaf.dev' logged in successfully` and `Context 'port-forward' updated` (the source's messages).
4. **Check the account,** changing nothing (the secret's versions are step 0's):

    ```bash
    argocd account get --plaintext --port-forward --port-forward-namespace argocd --account staging-test
    ```

    Expected: the lines `Name:` `staging-test`, `Enabled:` `true` and `Capabilities:` `apiKey`, then `Tokens:` and either `NONE` or a table with the columns `ID`, `ISSUED AT` and `EXPIRING AT`, one row per token, its `EXPIRING AT` a date and time, `never` for a token without an expiry, or followed by `(expired)` once it has passed (the source's `printAccountDetails`, [`account.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/account.go)); on the first run, `Tokens:` shows `NONE`. A token listed here means one was made before: stop, and run Part 7 instead, which lists the tokens, makes a new one and deletes the old ones.
5. **Put a new token straight into Secrets Manager,** never shown. The write needs the admin AWS session (the profile `rl-onprem-admin`), so the block first checks it and makes no token when it has expired, since a token made by a write that then fails would be lost:

    ```bash
    if aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text >/dev/null; then
      argocd account generate-token --plaintext --port-forward --port-forward-namespace argocd \
          --account staging-test --expires-in 2160h \
        | jq -Rc '{token: .}' \
        | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
            --secret-id rl/onprem/actions-runner-controller-runners/argocd-staging-test-token \
            --secret-string file:///dev/stdin --query VersionId --output text
      argocd account get --plaintext --port-forward --port-forward-namespace argocd --account staging-test
    else
      echo "AWS session EXPIRED: no token made"
    fi
    ```

    Expected: a version ID, then the account's details, with one row under `Tokens:`, its `EXPIRING AT` about 90 days from now. If `generate-token` answers `permission denied`, the signed-in account is not in `russetleaf-platform-admin@`: in the Admin console window kept open from step 1, look on the daily account's **Groups** page for `russetleaf-platform-admin@russetleaf.dev`; if it is missing, click **Add user to groups**, enter `russetleaf-platform-admin`, select the group when it appears, and click **Add**; then run step 2's block, step 3's block and this block again.

    If it prints `AWS session EXPIRED: no token made` (after the AWS CLI's own error line, which `get-caller-identity` writes to standard error, so it appears before it), sign in with this block, on its own and not logged, since it waits for the browser, then run the block above again. It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-` (AWS's pages do not name its button): select the button that allows the access; the screen decides. One sign-in serves both profiles, `rl-onprem-readonly` and `rl-onprem-admin`:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    Expected of the sign-in: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

    The reminder `rl-reminder-argocd-staging-token` is set a month before that `EXPIRING AT`, at 09:30 New York time: the coding agent creates it in the background, by a pull request that adds `scripts/workstation/reminders/rl-reminder-argocd-staging-token.timer` and `.service` ([improvement I1-101](../improvements.md)) and the reminder's row in the table of the plan's step 1 setup script, as `AGENTS.md`'s reminders rule and the plan's [moving a dated reminder](../plan.md#moving-a-dated-reminder) give, and merges it once its checks pass. Once the coding agent reports it merged (the rest of this part does not wait for it), the operator installs it in the `russetleaf-docs` clone, `~/GitHub/russetleaf-docs`. The block first prints the branch and stops if any tracked file is changed, since the clone is shared; `git pull` asks for a touch of a YubiKey (the SSH key's, unless a connection to GitHub opened in the last 10 minutes is reused), and `sudo` in the setup script prompts `[sudo] password for <user>` for the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`, whenever it asks:

    ```bash
    cd ~/GitHub/russetleaf-docs
    git branch --show-current
    if [ -n "$(git status --short --untracked-files=no)" ]; then
      echo "tracked files CHANGED: not switching"
    else
      if git switch main && git pull --ff-only; then
        scripts/workstation/setup-ubuntu.sh
        systemctl --user list-timers rl-reminder-argocd-staging-token.timer --all --no-pager
      else
        echo "switch or pull FAILED: stop"
      fi
    fi
    ```

    Expected: the branch's name, or an empty line when the clone is on a detached HEAD (any branch is fine, since the block switches to `main`); then, after the pull and the script, which ends without an error, the timer `rl-reminder-argocd-staging-token.timer` with its **NEXT** column a month before that `EXPIRING AT`, at 09:30 New York time (shown in the workstation's own time zone). If it prints `tracked files CHANGED: not switching`, stop: someone has work in progress in the clone, and the install waits until it is committed. `switch or pull FAILED: stop`, after Git's own message (for example `Not possible to fast-forward, aborting.` or a refused touch), means `main` is not up to date and the script has not run: stop.
6. **Check that it works, and only for staging:** External Secrets syncs it into the runners' namespace within an hour (`refreshInterval: 1h`), or at once with a force-sync annotation. The block forces the sync, waits for the ExternalSecret to be `Ready`, then reads the token from Secrets Manager and compares the SHA-256 digest of the Kubernetes Secret `staging-test-argocd-token`'s key `token` (the ExternalSecret's target and `secretKey` in `russetleaf-gitops`, `platform/staging-test/base/externalsecrets.yaml`) with that of Secrets Manager's field `token`, printing only `match` or `DIFFER`; since `Ready` may still be the previous sync's, the comparison is tried for up to a minute. It then calls Argo CD through a port-forward and prints only the HTTP codes and the Application names. The port-forward and the token stay inside this one block, which ends by stopping the port-forward. The block first checks the admin AWS session (the profile `rl-onprem-admin`, which reads the token) and checks nothing when it has expired:

    ```bash
    if aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text >/dev/null; then
      kubectl -n actions-runner-controller-runners annotate externalsecret staging-test-argocd-token force-sync="$(date +%s)" --overwrite
      kubectl -n actions-runner-controller-runners wait externalsecret/staging-test-argocd-token --for=condition=Ready --timeout=120s
      t="$(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
        --secret-id rl/onprem/actions-runner-controller-runners/argocd-staging-test-token \
        --query SecretString --output text | jq -j .token)"
      s="$(printf '%s' "${t}" | sha256sum | cut -d' ' -f1)"
      result=DIFFER
      for _ in 1 2 3 4 5 6; do
        k="$(kubectl -n actions-runner-controller-runners get secret staging-test-argocd-token -o jsonpath='{.data.token}' | base64 -d | sha256sum | cut -d' ' -f1)"
        if [ -n "${t}" ] && [ "${k}" = "${s}" ]; then
          result=match
          break
        fi
        sleep 10
      done
      echo "Kubernetes Secret against Secrets Manager: ${result}"
      kubectl -n argocd port-forward svc/argocd-server 18080:80 >/dev/null 2>&1 &
      pf=$!
      sleep 3
      if [ -n "${t}" ]; then
        printf 'Authorization: Bearer %s\n' "${t}" | curl -s --header @- 'http://127.0.0.1:18080/api/v1/applications?projects=staging' | jq -r '.items[].metadata.name'
        printf 'Authorization: Bearer %s\n' "${t}" | curl -s -o /dev/null -w 'production Application: HTTP %{http_code}\n' --header @- 'http://127.0.0.1:18080/api/v1/applications/wordpress'
      else
        echo "token EMPTY in Secrets Manager"
      fi
      unset t s k result
      kill "${pf}"
    else
      echo "AWS session EXPIRED: nothing checked"
    fi
    ```

    Expected: `externalsecret.external-secrets.io/staging-test-argocd-token annotated`, then `externalsecret.external-secrets.io/staging-test-argocd-token condition met`; `Kubernetes Secret against Secrets Manager: match`; `mariadb-staging` and `wordpress-staging`; then `production Application: HTTP 403`, and nothing else. These Expected lines hold when decision 15 of the [step 5.6 spec](../../specs/phase-1/5.6-on-demand-staging.md#decisions) is answered A, the account keeping `get` on `staging/*` as built. Answered B (no `get`), the same block prints no Application names, since Argo CD's `List` returns only the Applications the caller may `get` (its `List` calls `Enforce` with `rbac.ActionGet` for each Application, in the source file cited below), and still `production Application: HTTP 403`; an empty list then proves only the refusal, not the staging access, so with answer B this step is rewritten before it is followed, to prove `sync` on `staging/*` another way. Without a `project`, Argo CD answers `403` both when the account has no rule for an Application and when no such Application exists, so that a caller cannot learn which Applications exist (`getAppEnforceRBAC` in Argo CD's source, [`server/application/application.go`](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go); Argo CD's [API docs](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/), "How to Avoid 403 Errors for Missing Applications"); step 2's check that `wordpress` exists is what makes the `403` a refusal of a real Application. If it prints `AWS session EXPIRED: nothing checked` (after the AWS CLI's own error line, which `get-caller-identity` writes to standard error, so it appears before it), sign in with the block below, on its own and not logged, since it waits for the browser. It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-` (AWS's pages do not name its button): select the button that allows the access; the screen decides. One sign-in serves both profiles, `rl-onprem-readonly` and `rl-onprem-admin`:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    Expected of the sign-in: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`. Then run this step's block again, not step 5's, whose token is already stored.

    If it prints `DIFFER`, the Secret does not hold the new token yet: run `kubectl -n actions-runner-controller-runners describe externalsecret staging-test-argocd-token`, whose **Events** give the sync's error, and run the block again once it is fixed. A `token EMPTY in Secrets Manager` means step 5's write stored no token: run step 5 again. If the staging Applications are not listed, or the production one answers anything other than `403`, stop: the account's rules are wrong.
7. **Leave `russetleaf-platform-admin@`, and sign out of Argo CD.** In the Admin console window kept open from the first step (signed in as `<name>-admin@russetleaf.dev`; if it has signed out, open `https://admin.google.com` in a private browser window and sign in as `<name>-admin@russetleaf.dev`: the page asks for the password, from the Bitwarden item `Google Workspace russetleaf - super admin login`, then for a security key: touch a YubiKey, and enter its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it), as Google gives the steps ([Remove or ban users from a group](https://knowledge.workspace.google.com/admin/groups/remove-or-ban-users-from-a-group)): **Menu → Directory → Groups**, click the name of the group whose email address is `russetleaf-platform-admin@russetleaf.dev`, then **Members**; point to `<name>@russetleaf.dev` and click **Remove**, then click **Remove Members** to confirm. Expected: `<name>@russetleaf.dev` no longer listed among the members. Close the private window. Then, on the workstation, the Argo CD context's token and kubelogin's cached tokens, which still carry the group, are removed:

    ```bash
    argocd logout --plaintext --prompts-enabled=false port-forward
    kubectl oidc-login clean
    ```

    Expected: `Logged out from 'port-forward'` (`argocd logout` takes the context's name, [`logout.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/logout.go)). Before it, the source first tries to revoke the token on the server at the context's name, which is not an address with a port-forward, so the warnings `failed to check the TLS config settings for the server` and `failed to invalidate token on server` most likely appear (read from the source, not yet seen on the screen); the session token then stays valid on the server until it expires, but is gone from the workstation's `~/.config/argocd/config`. Then `Deleted the token cache from <folder>`, and a line about the keyring: `Deleted the token cache from the keyring`, or `Could not delete the token cache from the keyring: <reason>` when nothing is kept there; either is fine. The next `kubectl` sign-in carries the operator's own groups only.

## Part 4: The Slack bot token's copy

The staging runner posts the run's result to `#rl-onprem-staging` with Slack `russetleaf-bot`'s token, copied from Bitwarden into Secrets Manager under the runners' namespace (step 6.1's rule on `ExternalSecret` keys). The bot must be a member of `#rl-onprem-staging`, which the [Slack and outside monitoring guide](slack-and-monitoring.md) sets up for Alertmanager.

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
if [ "$(bw status | jq -r .status)" != unlocked ]; then
  echo "Bitwarden LOCKED: unlock it as in Part 1, then run this block again"
else
  bw sync
  v="$(bw get password 'Slack russetleaf - bot token')"
  if [ -z "${v}" ]; then
    echo "bot token EMPTY in Bitwarden: stop"
  else
    printf '%s' "${v}" | jq -Rn '{token: input}' \
      | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
        --secret-id rl/onprem/actions-runner-controller-runners/slack-bot-token \
        --secret-string file:///dev/stdin --query Name --output text
    t="$(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
      --secret-id rl/onprem/actions-runner-controller-runners/slack-bot-token \
      --query SecretString --output text | jq -r .token)"
    [ "${t}" = "${v}" ] && echo "copy matches Bitwarden" || echo "copy DIFFERS"
    printf 'Authorization: Bearer %s\n' "${t}" | curl -s -X POST --header @- https://slack.com/api/auth.test | jq '{ok, error}'
  fi
  unset v t
fi
```

Expected: `Syncing complete.`; `rl/onprem/actions-runner-controller-runners/slack-bot-token`; `copy matches Bitwarden`; `"ok": true` and `"error": null` (Slack's `auth.test` "Checks authentication & identity", its token "passed as an HTTP Authorization header"; the value read back from Secrets Manager works). A new bot token, after a leak, is copied here again with the same block (the [credential leak runbook](../../runbooks/credential-leak.md) lists the copy).

The bot's membership of `#rl-onprem-staging` is checked by hand in Slack: an API check would need a read scope (`users.conversations` needs the bot scopes `channels:read`, `groups:read`, `im:read` and `mpim:read`, [Slack, `users.conversations`](https://docs.slack.dev/reference/methods/users.conversations)), and the bot has only `chat:write`; adding a scope to it is the operator's decision, not this guide's. In the Slack app, open `#rl-onprem-staging`, click the channel's name in the channel header, then the **Agents & apps** tab (Slack gives this route for adding an app to a channel, "clicking the channel name in the channel header" "then selecting the Agents & apps tab"; that the tab also lists the channel's apps is inferred from it, not stated, [Guide to apps in Slack](https://slack.com/help/articles/360001537467-Guide-to-apps-in-Slack)). Expected: `russetleaf-bot` listed. If it is not, add it the way the same page gives, "by mentioning the app in a message sent to the channel": send a message in `#rl-onprem-staging` that mentions `@russetleaf-bot`, and accept Slack's offer to add it (the wording of that offer is not documented on the page; the screen decides). Then check the **Agents & apps** tab again.

## Part 5: The first run and the acceptance tests

The step's test ([plan](../plan.md#step-56-on-demand-staging)): a run by hand brings staging up behind Access with production's posts and no real address, passes the smoke tests, and removes everything afterwards.

1. **Start the run** with the release staging names, in the browser, since the operator keeps no `gh` sign-in for routine work ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 11, answered D):

    > [!IMPORTANT]
    > **Pending the operator:** how the release's version is read waits on decision 21 of the [step 5.6 spec](../../specs/phase-1/5.6-on-demand-staging.md#decisions), whose facts changed with decision 11 (the operator's own `gh` token, which its option A would have widened, no longer exists). Sub-step 2 reads it on the package's page in the browser, which needs no token; until decision 21 is answered, this step is not handed over.

    1. **Read the digest** staging names, from staging's values on `russetleaf-gitops`'s `main`; the fetch asks for a touch of a YubiKey (the SSH key). The digest is copied to the clipboard only in sub-step 4, after the browser's sign-in, since copying the Bitwarden password replaces the clipboard:

        ```bash
        git -C ~/GitHub/russetleaf-gitops fetch --quiet origin main
        digest="$(git -C ~/GitHub/russetleaf-gitops show origin/main:apps/wordpress/overlays/onprem-staging/values.yaml | sed -nE 's/^  digest: (sha256:[0-9a-f]{64})$/\1/p' | head -n 1)"
        echo "staging digest ${digest:-NO DIGEST}"
        unset digest
        ```

        **Expected:** `staging digest sha256:<64 hex>`. `NO DIGEST`: staging's values still hold the placeholder; nothing is started.

    2. **Find the release's version** for that digest, in the browser ([viewing packages](https://docs.github.com/en/packages/learn-github-packages/viewing-packages)), signed in on `https://github.com` as the operator's personal GitHub account; if GitHub asks to sign in, it asks for the account's password, from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey (no PIN): open `https://github.com/russetleaf`, click the **Packages** tab under the organization name, type `russetleaf-wordpress` in the search field, and click the package. On the package's page, find the version whose digest is the one sub-step 1 printed, and note its release tag, `v<x.y.z>` (how the page lists versions, their digests and their tags is an on-screen check: GitHub's page says only that it gives "metadata for each version, such as the publication date"). **Expected:** one tag of the form `v<x.y.z>` on that version. No such version, or no `v<x.y.z>` tag: the image has no release tag; nothing is started.

    3. **Open the workflow** ([manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)): open `https://github.com/russetleaf/russetleaf-onprem-jobs/actions/workflows/staging-test.yml`, the repo's **Actions** tab with `staging-test` selected in the left sidebar, signed in as in sub-step 2 (the repository is private, so GitHub asks to sign in here if it has not yet: the password from the Bitwarden item `GitHub personal - operator login`, then a touch of the YubiKey, no PIN). **Expected:** the workflow's list of runs, with a **Run workflow** button above it.

    4. **Copy the digest** to the clipboard and check the copy, in the terminal, now that the sign-in is done. This needs a Wayland session (the workstation's GNOME desktop) and the `wl-clipboard` package, which `scripts/workstation/setup-ubuntu.sh` installs; `wl-copy` stays running to serve the clipboard, so its output is discarded:

        ```bash
        digest="$(git -C ~/GitHub/russetleaf-gitops show origin/main:apps/wordpress/overlays/onprem-staging/values.yaml | sed -nE 's/^  digest: (sha256:[0-9a-f]{64})$/\1/p' | head -n 1)"
        [ -n "${digest}" ] && printf '%s' "${digest}" | wl-copy >/dev/null 2>&1 && [ "$(wl-paste -n)" = "${digest}" ] && echo "digest copied: ${digest}" || echo "digest NOT copied"
        unset digest
        ```

        **Expected:** `digest copied: sha256:<64 hex>`, the same value sub-step 1 printed. On `digest NOT copied`, run the block again. Copy nothing else until the digest is pasted in sub-step 5.

    5. **Start the workflow:** on the workflow's page from sub-step 3, above the list of runs, click **Run workflow**; in the **Branch** dropdown leave `main`; in the input fields, type the version from sub-step 2 in `version` and paste the digest from the clipboard in `digest` (the fields are labeled from the workflow's inputs, an on-screen check); click **Run workflow**. **Expected:** within a few seconds, a new run at the top of the list, started by the operator's account with the event `workflow_dispatch` (where the new run appears is an on-screen check: GitHub's page does not say). Click it. **Expected:** its page, at `https://github.com/russetleaf/russetleaf-onprem-jobs/actions/runs/<id>`; keep it open for steps 2 and 4.

2. **Watch it,** while it runs (about an hour), on the run's page from step 1 ([viewing workflow run history](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history): "Logs include the status for each job and step in a workflow"); click the job to follow its steps. **Expected:** each step ticked in order: the inputs, the database and its restore, the scrub, staging WordPress, the smoke tests, ZAP, the soak, the PHP errors, the deletion, the results and the post; then the run's status **Success** with a green check (the screen's wording is an on-screen check). Watch only this run, never the newest run in the list, which may be another one.
3. **While staging is up** (between the scrub and the deletion), check it from a browser and the cluster. Open `https://staging.russetleaf.dev`: the Access login page lists its login methods (the one-time PIN and Google); choose the one-time PIN, enter the operator's Workspace address and select **Send login code**; Cloudflare emails a PIN to that address (the inbox of the Bitwarden item `Google Workspace russetleaf - operator login`); paste it into the login page and select **Sign in** (Cloudflare: "On the Access login page, enter your email address and select **Send login code**", "Paste the PIN into the Access login page and select **Sign in**", and "This secure PIN expires 10 minutes after the initial request", [one-time PIN login](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/one-time-pin/); how the page lists the two methods is the screen's). Expected: the site shows production's posts. Then the nodes' memory, recorded in the plan's checklist row for step 5.6:

    ```bash
    kubectl top nodes
    kubectl -n wordpress-staging get pods -o wide
    ```

    Expected: each node's memory use; `wordpress-…`, `mariadb-0` and the running test Job's pod on `rl-onprem-cp01`.
4. **After the run,** the results and the cleanup.

    > [!IMPORTANT]
    > **Pending the operator:** where the results artifact is downloaded, straight to `/dev/shm` with `gh run download -D`, or through the browser's `~/Downloads` as written below, where a possible credential lands on persistent disk before it is moved, is decision 28 of the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md#pending-decisions-2026-12-31-the-by-hand-gh-jobs)'s pending decisions. Until it is answered, this step is not handed over.

    First download the results, in the browser ([downloading workflow artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)): on the run's page from step 1, in the **Artifacts** section, click `staging-results`. **Expected:** the browser saves `staging-results.zip` in `~/Downloads` (the artifact is zipped at upload, `actions/upload-artifact`'s `archive` defaulting to `true`, "Whether to zip the artifact files before upload", [upload-artifact](https://github.com/actions/upload-artifact); the file's name is an on-screen check). Then check them and the cleanup; the block moves the file into memory, `/dev/shm`, at once, extracts it there with Python's `zipfile` module, and deletes it at the end. The browser has already written the file to `~/Downloads` on disk before the move, and `mv` to another file system copies it and deletes the original without overwriting it; that matters only if the results ever hold a secret, which the scrub's and ZAP's checks below are there to rule out:

    ```bash
    kubectl -n wordpress-staging get all,pvc,mariadb,restores
    kubectl -n argocd get applications.argoproj.io \
      -o jsonpath='{range .items[?(@.spec.project=="staging")]}{.metadata.name} {.status.sync.status} {.status.health.status}{"\n"}{end}'
    t="$(mktemp -d -p /dev/shm)"
    d="${t}/results"
    zip="$(ls -t ~/Downloads/staging-results*.zip 2>/dev/null | head -n 1)"
    if [ -z "${zip}" ]; then
      echo "results NOT DOWNLOADED: the results are not checked"
    elif mv "${zip}" "${t}/staging-results.zip" && python3 -m zipfile -e "${t}/staging-results.zip" "${d}"; then
      find "${d}" -type f -printf '%P\n'
      cat "$(find "${d}" -name summary.md | head -n 1)"
      af="$(find "${d}" -type f \( -name '*.md' -o -name '*.log' -o -name '*.json' \) | wc -l)"
      if [ "${af}" -eq 0 ]; then
        echo "results NOT FOUND: the addresses are not checked"
      else
        find "${d}" -type f \( -name '*.md' -o -name '*.log' -o -name '*.json' \) -exec grep -h -E -o '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}' {} + 2>/dev/null | grep -v -E '@(example\.invalid|russetleaf\.dev)$' | wc -l
      fi
      sec="$(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
        --secret-id rl/onprem/wordpress-staging/cloudflare-service-token --query SecretString --output text | jq -r '.client_secret // empty')"
      zf="$(find "${d}" -type f \( -name 'staging-zap.log' -o -name 'zap-report*.json' \) | wc -l)"
      if [ -z "${sec}" ]; then
        echo "client secret NOT READ: the ZAP output is not checked"
      elif [ "${zf}" -eq 0 ]; then
        echo "ZAP output NOT FOUND: the ZAP output is not checked"
      else
        echo "ZAP output files: ${zf}; client secret in them: $(find "${d}" -type f \( -name 'staging-zap.log' -o -name 'zap-report*.json' \) -exec grep -c -F -- "${sec}" {} + 2>/dev/null | awk -F: '{n += $NF} END {print n + 0}')"
      fi
    else
      echo "results NOT EXTRACTED: the results are not checked"
    fi
    rm -rf "${t}"
    unset t d zip sec zf af
    ```

    Python's `zipfile` command line extracts the archive into the folder named: `-e`, "Extract `zipfile` into target directory." ([Python's `zipfile` module, command-line options](https://docs.python.org/3/library/zipfile.html#command-line-options)); the block lists the files and finds `summary.md` wherever it is in the archive.

    Expected: `No resources found in wordpress-staging namespace.`; both staging Applications `OutOfSync Missing`; the list of the results' files, among them `summary.md`, `staging-zap.log` and `zap-report.json`; the summary, with `PASS` for the inputs, the syncs, the restore, the scrub's check (`no address outside example.invalid and russetleaf.dev`), every smoke check, ZAP (`PASS` with or without warnings), the soak and the PHP errors, `Nothing left in wordpress-staging: PASS` and `Result: passed`; then `0`, no address outside the allow-list in the results; then `ZAP output files: 2; client secret in them: 0` (`results NOT DOWNLOADED`, `results NOT EXTRACTED` or `results NOT FOUND` means nothing was checked: stop and find why, and download the artifact again if needed; `ZAP output NOT FOUND` means the artifact lacks ZAP's log and report, so nothing was checked: stop and find why before the step counts as passed), which shows the service token's secret, sent only in ZAP's request headers, reached neither its log nor its report (the spec's first ZAP point, confirmed at this first run; only the count is printed, never the value). Any other count means the run's artifact holds the secret: stop, and treat it as a leaked credential with the [credential leak runbook](../../runbooks/credential-leak.md). `#rl-onprem-staging` shows `staging-test passed for russetleaf-wordpress v<x.y.z>` with the same lines.
5. **The failure cases** (the plan's test), each a run like step 1 with a test release whose staging bump points at a test image: one with a plugin file altered (the smoke test's `File manifest` line `FAIL`, `changed <file>`), and one whose plugin cannot load (`Plugins: loaded by russetleaf-loader.php` or a page `FAIL`). Expected for each: the run's conclusion `failure`, staging still deleted (step 4's first two checks), and `#rl-onprem-staging` showing `staging-test failed` with the failing line. How ZAP's planted finding is made is pending (the spec's open decision 9).

## Part 6: Every year: refreshing the service token

The service token `rl-onprem-staging-test` lasts a year. A month before it expires, the reminder `rl-reminder-staging-service-token` asks for this part. Refreshing "Refreshes the expiration of a service token" ([Cloudflare API, refresh a service token](https://developers.cloudflare.com/api/resources/zero_trust/subresources/access/subresources/service_tokens/methods/refresh/)), to a year from now, and keeps its client ID and secret, so nothing else changes:

```bash
export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
if [ "$(bw status | jq -r .status)" != unlocked ]; then
  echo "Bitwarden LOCKED: unlock it as in Part 1, then run this block again"
else
  bw sync
  item='Cloudflare russetleaf - rl-onprem-opentofu API token'
  token="$(bw get password "${item}")"
  account_id="$(bw get item "${item}" | jq -r '.fields[]? | select(.name == "Account ID") | .value')"
  if [ -z "${token}" ] || [ -z "${account_id}" ]; then
    echo "token or account ID EMPTY in Bitwarden: stop"
  else
    api="https://api.cloudflare.com/client/v4/accounts/${account_id}/access/service_tokens"
    id="$(printf 'Authorization: Bearer %s\n' "${token}" | curl -s --header @- "${api}" | jq -r '.result[] | select(.name == "rl-onprem-staging-test") | .id')"
    if [ -z "${id}" ]; then
      echo "service token rl-onprem-staging-test NOT FOUND: stop"
    else
      printf 'Authorization: Bearer %s\n' "${token}" | curl -s -X POST --header @- "${api}/${id}/refresh" | jq '{success, expires_at: .result.expires_at}'
    fi
  fi
  unset item token account_id api id
fi
```

Expected: `Syncing complete.`, then `"success": true` and an `expires_at` a year from today. Set the reminder's date to a month before it (`scripts/workstation/reminders/rl-reminder-staging-service-token.timer`, by a pull request, then a rerun of `scripts/workstation/setup-ubuntu.sh`). `expires_at` is a read-only attribute in the provider (5.30.0, with no description), so the next `envs/onprem` plan most likely shows the refreshed value as a change made outside OpenTofu, not as a planned change; this has not been seen on the screen yet, and the screen decides.

## Part 7: About every 60 days: the Argo CD token

The token expires 90 days after it is made ([ADR 1061](../adr/1061-credential-rotation.md) lists it as rotated every 90 days, since that is its expiry). A month before it expires, at 09:30 New York time, the reminder `rl-reminder-argocd-staging-token` asks for this part (the plan's [moving a dated reminder](../plan.md#moving-a-dated-reminder): "a month before an expiry"), so with that month's notice the token is replaced about every 60 days. Part 3's step 5 creates the reminder; if it does not exist yet ([improvement I1-101](../improvements.md) not done), step 5's pull request below creates its two files. It also runs at once, outside the schedule, whenever the token may have leaked. The new token is checked before the old ones are deleted, so the runner is never left without a working token.

**Step 0. Read-only checks,** changing nothing: the tunnel, the cluster, the CLIs, the AWS session and the secret's versions (Part 1's first block, with the secret added):

```bash
nmcli -t -f NAME,STATE connection show --active | grep '^rl-onprem-vpn:' || echo "WireGuard tunnel DOWN"
kubectl get nodes -o name
kubectl get namespace wordpress-staging actions-runner-controller-runners -o name
argocd version --client --short
aws sts get-caller-identity --profile rl-onprem-readonly --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
aws secretsmanager describe-secret --profile rl-onprem-readonly --region us-east-1 \
  --secret-id rl/onprem/actions-runner-controller-runners/argocd-staging-test-token \
  --query '{Name: Name, Versions: VersionIdsToStages}' --output json
```

If kubelogin's cached token has expired, the first `kubectl` command opens the browser at the cluster's sign-in: Cloudflare Access's login page, only when the browser has no Access session, where the operator chooses Google and the account `<name>@russetleaf.dev`; then Google's sign-in for `<name>@russetleaf.dev`, which asks for its password, from the Bitwarden item `Google Workspace russetleaf - operator login`, then a touch of a YubiKey (and its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it).

Expected: `rl-onprem-vpn:activated`; the three nodes; `namespace/wordpress-staging` and `namespace/actions-runner-controller-runners`; Argo CD's client version; `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_read-only_<suffix>/<session name>`; then the secret's name, `rl/onprem/actions-runner-controller-runners/argocd-staging-test-token`, and its versions, one of them with `AWSCURRENT`. If `Versions` is `null` or `{}`, no token was ever stored: stop, and run Part 3 instead. OpenTofu creates the secret with no version, and AWS says "Secrets Manager only returns fields that have a value in the response"; a version listed with `AWSCURRENT` does not by itself prove a value is stored: "The `VersionIdsToStages` field in the response includes every version ID that has a staging label attached, even if that version doesn’t contain a secret value. In contrast, `ListSecretVersionIds` only returns versions that contain a secret value. To check whether a secret version contains a value, call GetSecretValue." ([`describe-secret`](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/describe-secret.html)). The check of the token's use (step 6) reads the value with `get-secret-value`. If a namespace is `NotFound`, or `describe-secret` answers `ResourceNotFoundException`, stop: Part 2's changes are not yet applied and synced. If it prints `WireGuard tunnel DOWN`, bring the tunnel up with `nmcli connection up rl-onprem-vpn` (Expected: `Connection successfully activated`) and run the block again. If either AWS command fails (an expired or missing session), sign in with the block below, on its own and not logged, since it waits for the browser, then run the check block again. It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-` (AWS's pages do not name its button): select the button that allows the access; the screen decides. The profiles `rl-onprem-readonly` and `rl-onprem-admin` are the account `russetleaf-onprem` with the permission sets `read-only` and `admin`; one sign-in serves both:

```bash
aws sso login --sso-session russetleaf
```

Expected: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

1. **Join `russetleaf-platform-admin@` for the length of this part** ([spec 4.7](../../specs/phase-1/4.7-cluster-access.md), decision 3B: the operator joins the group when needed and leaves after). Every `argocd` command below reaches `argocd-server` through a port-forward, which needs `create` on `pods/portforward` in `argocd`; only `platform-admin` grants it, so without the group the port-forward is refused. Group membership is changed in the Admin console signed in as the admin-only account, since the daily account holds no admin role. In a private browser window, open `https://admin.google.com` and sign in as `<name>-admin@russetleaf.dev`: the page asks for the password, from the Bitwarden item `Google Workspace russetleaf - super admin login`, then for a security key: touch a YubiKey (and enter its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it). Then, as Google gives the steps ([Add or invite users to a group](https://knowledge.workspace.google.com/admin/groups/add-or-invite-users-to-a-group)): **Menu → Directory → Users**, click the name of the user whose email address is `<name>@russetleaf.dev` (the daily account), and at the top click **Groups**. First the read-only check: if `russetleaf-platform-admin@russetleaf.dev` is already listed, an earlier run left the operator in the group; do not add it again, go on, and still leave the group at this part's last step. Otherwise click **Add user to groups**, enter `russetleaf-platform-admin`, select the group when it appears, and click **Add**. Expected: `russetleaf-platform-admin@russetleaf.dev` listed on the account's **Groups** page (Google's page does not describe the list after **Add**; the screen decides). Keep the window open for the last step. Dex reads the groups at each sign-in, so the membership reaches the cluster and Argo CD only at the next sign-in, which the next two steps make.
2. **Sign in to the cluster again, with the new group, check the port-forward right, and check that production's Application exists,** changing nothing. `kubectl oidc-login clean` deletes kubelogin's cached tokens, which still hold the groups of the last sign-in; the next `kubectl` command then opens kubelogin's own sign-in in the browser, through the kubeconfig. The Application is read here, with the group, and not in step 0: the daily `operator` role cannot read Applications, since Argo CD's chart (`argo-helm`) is installed with `createAggregateRoles` false, so the chart adds no rules for Argo CD's resources to the cluster's aggregated roles:

    ```bash
    kubectl oidc-login clean
    kubectl auth can-i create pods/portforward -n argocd
    kubectl -n argocd get application wordpress -o name
    ```

    The sign-in screens come in this order, which no vendor documents as a whole, so the screen decides: first Cloudflare Access's login page, only when the browser has no Access session, where the operator chooses Google and the account `<name>@russetleaf.dev`; then Google's sign-in for `<name>@russetleaf.dev`, which asks for its password, from the Bitwarden item `Google Workspace russetleaf - operator login`, then a touch of a YubiKey (and its FIDO2 PIN, from `YubiKeys - PINs`, if the browser asks for it); Dex shows no approval screen.

    Expected: `Deleted the token cache from <folder>`, and a line about the keyring (`Deleted the token cache from the keyring`, or `Could not delete the token cache from the keyring: <reason>` when nothing is kept there; either is fine), the messages of kubelogin's source ([`clean.go`](https://github.com/int128/kubelogin/blob/master/pkg/usecases/clean/clean.go)); then, after the sign-in, `yes`; then `application.argoproj.io/wordpress`, the production Application that step 6 checks the token is refused. A `no`, or a `Forbidden` error for the Application, means the token lacks the group: check the account's **Groups** page in the Admin console, then run this block again. If it is `NotFound`, stop: production is not deployed, and step 6's refusal would prove nothing.
3. **Sign in to Argo CD through Dex,** a block of its own since it waits for the browser. With `--port-forward`, no server address is given: Argo CD's source accepts no argument then and names the context `port-forward` (`if len(args) != 1 && !clientOpts.PortForward && !clientOpts.Core {` and `server = "port-forward"`, [`login.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/login.go)), although the reference's usage line reads `argocd login SERVER [flags]` ([`argocd login`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/)). `--plaintext` is needed on every `argocd` command here: `argocd-server` runs with `server.insecure: true` (`russetleaf-gitops`, `platform/argocd/overlays/onprem/values.yaml`), serving plain HTTP behind the tunnel, and the client still tries TLS through a port-forward unless told not to (`apiclient.go`):

    ```bash
    argocd login --plaintext --port-forward --port-forward-namespace argocd --sso
    ```

    It opens the browser at Dex's sign-in. The sign-in screens come in this order, which no vendor documents as a whole, so the screen decides: first Cloudflare Access's login page, only when the browser has no Access session, where the operator chooses Google and the account `<name>@russetleaf.dev`; then Google's sign-in for `<name>@russetleaf.dev`, which asks for its password, from the Bitwarden item `Google Workspace russetleaf - operator login`, then a touch of a YubiKey (and its FIDO2 PIN, from `YubiKeys - PINs`, if the browser asks for it); Dex shows no approval screen.

    Expected: `Performing authorization_code flow login: <url>`, `Opening system default browser for authentication`, then `'<name>@russetleaf.dev' logged in successfully` and `Context 'port-forward' updated` (the source's messages).
4. **List the account's tokens,** changing nothing (the secret's versions are step 0's):

    ```bash
    argocd account get --plaintext --port-forward --port-forward-namespace argocd --account staging-test
    ```

    Expected: the lines `Name:` `staging-test`, `Enabled:` `true` and `Capabilities:` `apiKey`, then `Tokens:` and either `NONE` or a table with the columns `ID`, `ISSUED AT` and `EXPIRING AT`, one row per token, its `EXPIRING AT` a date and time, `never` for a token without an expiry, or followed by `(expired)` once it has passed (the source's `printAccountDetails`, [`account.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/account.go)). Note the ID of every token listed now. Any token this procedure did not make (an unexpected `ISSUED AT`, or `EXPIRING AT` shown as `never`) means the account's token was used to make another, and the [credential leak runbook](../../runbooks/credential-leak.md) applies.
5. **Put a new token straight into Secrets Manager,** never shown. The write needs the admin AWS session (the profile `rl-onprem-admin`), so the block first checks it and makes no token when it has expired, since a token made by a write that then fails would be lost:

    ```bash
    if aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text >/dev/null; then
      argocd account generate-token --plaintext --port-forward --port-forward-namespace argocd \
          --account staging-test --expires-in 2160h \
        | jq -Rc '{token: .}' \
        | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
            --secret-id rl/onprem/actions-runner-controller-runners/argocd-staging-test-token \
            --secret-string file:///dev/stdin --query VersionId --output text
      argocd account get --plaintext --port-forward --port-forward-namespace argocd --account staging-test
    else
      echo "AWS session EXPIRED: no token made"
    fi
    ```

    Expected: a version ID, then the account's details, with one more row under `Tokens:` than in step 4, its `EXPIRING AT` about 90 days from now. If `generate-token` answers `permission denied`, the signed-in account is not in `russetleaf-platform-admin@`: in the Admin console window kept open from step 1, look on the daily account's **Groups** page for `russetleaf-platform-admin@russetleaf.dev`; if it is missing, click **Add user to groups**, enter `russetleaf-platform-admin`, select the group when it appears, and click **Add**; then run step 2's block, step 3's block and this block again.

    If it prints `AWS session EXPIRED: no token made` (after the AWS CLI's own error line, which `get-caller-identity` writes to standard error, so it appears before it), sign in with this block, on its own and not logged, since it waits for the browser, then run the block above again. It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-` (AWS's pages do not name its button): select the button that allows the access; the screen decides. One sign-in serves both profiles, `rl-onprem-readonly` and `rl-onprem-admin`:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    Expected of the sign-in: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

    The reminder `rl-reminder-argocd-staging-token` moves to a month before the new `EXPIRING AT`, at 09:30 New York time: the coding agent makes that change in the background, by a pull request that edits `scripts/workstation/reminders/rl-reminder-argocd-staging-token.timer` and `.service` (or creates the two files, while [improvement I1-101](../improvements.md) is not done) and the reminder's row in the table of the plan's step 1 setup script, as `AGENTS.md`'s reminders rule and the plan's [moving a dated reminder](../plan.md#moving-a-dated-reminder) give, and merges it once its checks pass. Once the coding agent reports it merged (the rest of this part does not wait for it), the operator installs it in the `russetleaf-docs` clone, `~/GitHub/russetleaf-docs`. The block first prints the branch and stops if any tracked file is changed, since the clone is shared; `git pull` asks for a touch of a YubiKey (the SSH key's, unless a connection to GitHub opened in the last 10 minutes is reused), and `sudo` in the setup script prompts `[sudo] password for <user>` for the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`, whenever it asks:

    ```bash
    cd ~/GitHub/russetleaf-docs
    git branch --show-current
    if [ -n "$(git status --short --untracked-files=no)" ]; then
      echo "tracked files CHANGED: not switching"
    else
      if git switch main && git pull --ff-only; then
        scripts/workstation/setup-ubuntu.sh
        systemctl --user list-timers rl-reminder-argocd-staging-token.timer --all --no-pager
      else
        echo "switch or pull FAILED: stop"
      fi
    fi
    ```

    Expected: the branch's name, or an empty line when the clone is on a detached HEAD (any branch is fine, since the block switches to `main`); then, after the pull and the script, which ends without an error, the timer `rl-reminder-argocd-staging-token.timer` with its **NEXT** column a month before the new `EXPIRING AT`, at 09:30 New York time (shown in the workstation's own time zone). If it prints `tracked files CHANGED: not switching`, stop: someone has work in progress in the clone, and the install waits until it is committed. `switch or pull FAILED: stop`, after Git's own message (for example `Not possible to fast-forward, aborting.` or a refused touch), means `main` is not up to date and the script has not run: stop.
6. **Check that it works, and only for staging:** External Secrets syncs it into the runners' namespace within an hour (`refreshInterval: 1h`), or at once with a force-sync annotation. The block forces the sync, waits for the ExternalSecret to be `Ready`, then reads the token from Secrets Manager and compares the SHA-256 digest of the Kubernetes Secret `staging-test-argocd-token`'s key `token` (the ExternalSecret's target and `secretKey` in `russetleaf-gitops`, `platform/staging-test/base/externalsecrets.yaml`) with that of Secrets Manager's field `token`, printing only `match` or `DIFFER`; since `Ready` may still be the previous sync's, the comparison is tried for up to a minute. It then calls Argo CD through a port-forward and prints only the HTTP codes and the Application names. The port-forward and the token stay inside this one block, which ends by stopping the port-forward. The block first checks the admin AWS session (the profile `rl-onprem-admin`, which reads the token) and checks nothing when it has expired:

    ```bash
    if aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text >/dev/null; then
      kubectl -n actions-runner-controller-runners annotate externalsecret staging-test-argocd-token force-sync="$(date +%s)" --overwrite
      kubectl -n actions-runner-controller-runners wait externalsecret/staging-test-argocd-token --for=condition=Ready --timeout=120s
      t="$(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
        --secret-id rl/onprem/actions-runner-controller-runners/argocd-staging-test-token \
        --query SecretString --output text | jq -j .token)"
      s="$(printf '%s' "${t}" | sha256sum | cut -d' ' -f1)"
      result=DIFFER
      for _ in 1 2 3 4 5 6; do
        k="$(kubectl -n actions-runner-controller-runners get secret staging-test-argocd-token -o jsonpath='{.data.token}' | base64 -d | sha256sum | cut -d' ' -f1)"
        if [ -n "${t}" ] && [ "${k}" = "${s}" ]; then
          result=match
          break
        fi
        sleep 10
      done
      echo "Kubernetes Secret against Secrets Manager: ${result}"
      kubectl -n argocd port-forward svc/argocd-server 18080:80 >/dev/null 2>&1 &
      pf=$!
      sleep 3
      if [ -n "${t}" ]; then
        printf 'Authorization: Bearer %s\n' "${t}" | curl -s --header @- 'http://127.0.0.1:18080/api/v1/applications?projects=staging' | jq -r '.items[].metadata.name'
        printf 'Authorization: Bearer %s\n' "${t}" | curl -s -o /dev/null -w 'production Application: HTTP %{http_code}\n' --header @- 'http://127.0.0.1:18080/api/v1/applications/wordpress'
      else
        echo "token EMPTY in Secrets Manager"
      fi
      unset t s k result
      kill "${pf}"
    else
      echo "AWS session EXPIRED: nothing checked"
    fi
    ```

    Expected: `externalsecret.external-secrets.io/staging-test-argocd-token annotated`, then `externalsecret.external-secrets.io/staging-test-argocd-token condition met`; `Kubernetes Secret against Secrets Manager: match`; `mariadb-staging` and `wordpress-staging`; then `production Application: HTTP 403`, and nothing else. These Expected lines hold when decision 15 of the [step 5.6 spec](../../specs/phase-1/5.6-on-demand-staging.md#decisions) is answered A, the account keeping `get` on `staging/*` as built. Answered B (no `get`), the same block prints no Application names, since Argo CD's `List` returns only the Applications the caller may `get` (its `List` calls `Enforce` with `rbac.ActionGet` for each Application, in the source file cited below), and still `production Application: HTTP 403`; an empty list then proves only the refusal, not the staging access, so with answer B this step is rewritten before it is followed, to prove `sync` on `staging/*` another way. Without a `project`, Argo CD answers `403` both when the account has no rule for an Application and when no such Application exists, so that a caller cannot learn which Applications exist (`getAppEnforceRBAC` in Argo CD's source, [`server/application/application.go`](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go); Argo CD's [API docs](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/), "How to Avoid 403 Errors for Missing Applications"); step 2's check that `wordpress` exists is what makes the `403` a refusal of a real Application. If it prints `AWS session EXPIRED: nothing checked` (after the AWS CLI's own error line, which `get-caller-identity` writes to standard error, so it appears before it), sign in with the block below, on its own and not logged, since it waits for the browser. It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-` (AWS's pages do not name its button): select the button that allows the access; the screen decides. One sign-in serves both profiles, `rl-onprem-readonly` and `rl-onprem-admin`:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    Expected of the sign-in: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`. Then run this step's block again, not step 5's, whose token is already stored.

    If it prints `DIFFER`, the Secret does not hold the new token yet: run `kubectl -n actions-runner-controller-runners describe externalsecret staging-test-argocd-token`, whose **Events** give the sync's error, and run the block again once it is fixed. A `token EMPTY in Secrets Manager` means step 5's write stored no token: run step 5 again. If the staging Applications are not listed, or the production one answers anything other than `403`, stop: the account's rules are wrong.
7. **Delete each old token by its ID** (`argocd account delete-token --account <account-name> ID`, [`argocd account delete-token`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/)), one command per ID noted in step 4, each a block of its own and not logged, since it asks for confirmation. `--prompts-enabled` makes it ask; without it, the command deletes at once. In a hand-off, the coding agent reads each ID from step 4's log, writes it into the command in place of `<ID>`, and copies one command per ID, one at a time; the operator pastes each command unchanged and types nothing into it. Followed without a coding agent, the operator types the ID in place of `<ID>`, read from step 4's output:

    ```bash
    argocd account delete-token --plaintext --port-forward --port-forward-namespace argocd --prompts-enabled --account staging-test <ID>
    ```

    It asks `Are you sure you want to delete '<ID>' token? [y/n]` (the source's prompt); answer `y`. Expected: nothing printed, no error. An answer `n` prints `The command to delete '<ID>' was cancelled.` and deletes nothing.
8. **List the tokens again,** changing nothing:

    ```bash
    argocd account get --plaintext --port-forward --port-forward-namespace argocd --account staging-test
    ```

    Expected: the account's details, with one row under `Tokens:`, the token made in step 5 (its `ISSUED AT` today, its `EXPIRING AT` about 90 days from now). A row with an ID noted in step 4 means its deletion did not happen: run step 7 again for that ID.
9. **Leave `russetleaf-platform-admin@`, and sign out of Argo CD.** In the Admin console window kept open from the first step (signed in as `<name>-admin@russetleaf.dev`; if it has signed out, open `https://admin.google.com` in a private browser window and sign in as `<name>-admin@russetleaf.dev`: the page asks for the password, from the Bitwarden item `Google Workspace russetleaf - super admin login`, then for a security key: touch a YubiKey, and enter its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it), as Google gives the steps ([Remove or ban users from a group](https://knowledge.workspace.google.com/admin/groups/remove-or-ban-users-from-a-group)): **Menu → Directory → Groups**, click the name of the group whose email address is `russetleaf-platform-admin@russetleaf.dev`, then **Members**; point to `<name>@russetleaf.dev` and click **Remove**, then click **Remove Members** to confirm. Expected: `<name>@russetleaf.dev` no longer listed among the members. Close the private window. Then, on the workstation, the Argo CD context's token and kubelogin's cached tokens, which still carry the group, are removed:

    ```bash
    argocd logout --plaintext --prompts-enabled=false port-forward
    kubectl oidc-login clean
    ```

    Expected: `Logged out from 'port-forward'` (`argocd logout` takes the context's name, [`logout.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/logout.go)). Before it, the source first tries to revoke the token on the server at the context's name, which is not an address with a port-forward, so the warnings `failed to check the TLS config settings for the server` and `failed to invalidate token on server` most likely appear (read from the source, not yet seen on the screen); the session token then stays valid on the server until it expires, but is gone from the workstation's `~/.config/argocd/config`. Then `Deleted the token cache from <folder>`, and a line about the keyring: `Deleted the token cache from the keyring`, or `Could not delete the token cache from the keyring: <reason>` when nothing is kept there; either is fine. The next `kubectl` sign-in carries the operator's own groups only.

## Checks

- [ ] `envs/onprem`'s apply: the staging user's policy lists only the staging media bucket, and the backup key's policy names only the restore user for `kms:Decrypt` (Part 2).
- [ ] The Argo CD account `staging-test` lists the staging Applications and is refused the production one (Part 3).
- [ ] The Slack bot token's copy matches Bitwarden and passes `auth.test` (Part 4).
- [ ] A run by hand passes, staging shows production's posts behind Access, the results hold no address outside the allow-list, nothing is left in `wordpress-staging`, and `#rl-onprem-staging` shows the result (Part 5).
- [ ] The two failure runs fail and still delete staging (Part 5).
- [ ] The nodes' peak memory during the run is in the plan's checklist (Part 5).

## If something goes wrong

- **The run stopped before deleting staging:** follow the runbook `StagingLeftRunning` in `russetleaf-gitops` (`docs/runbooks/StagingLeftRunning.md`), which deletes both Applications with cascade.
- **The scrub fails on an erasure request:** a request not yet handled in production (any status but `request-completed`) stops staging runs until it is handled there, and, until step 5.12's erasure log exists, no past erasure is re-applied ([improvement I1-102](../improvements.md)).
- **The token check in Part 3 answers `401`:** the token in Secrets Manager is not one Argo CD issued (a wrong value, or deleted); make a new one with Part 7, which also deletes the wrong one.

## References

Read on 2026-12-28 for this guide; every other page linked above is checked by the verifier before the guide is used.

- Argo CD, [`argocd account generate-token`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_generate-token/), checked 2026-12-28.
- Argo CD, [`argocd account delete-token`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/), checked 2026-12-28.
- Argo CD's source, [`account.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/account.go), [`login.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/login.go) and [`logout.go`](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/logout.go), checked 2026-12-28.
- kubelogin's source, [`clean.go`](https://github.com/int128/kubelogin/blob/master/pkg/usecases/clean/clean.go), checked 2026-12-28.
- Google Workspace Help, [Add or invite users to a group](https://knowledge.workspace.google.com/admin/groups/add-or-invite-users-to-a-group) and [Remove or ban users from a group](https://knowledge.workspace.google.com/admin/groups/remove-or-ban-users-from-a-group), checked 2026-12-28.
- Argo CD, [user management](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/) and [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/), checked 2026-12-28.
- AWS CLI, [`secretsmanager describe-secret`](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/describe-secret.html), checked 2026-12-28.
- GitHub, [Manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) (**Run workflow**, the **Branch** dropdown, the input fields), [Viewing workflow run history](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history), [Downloading workflow artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts) (the **Artifacts** section) and [Viewing packages](https://docs.github.com/en/packages/learn-github-packages/viewing-packages), with [`actions/upload-artifact`](https://github.com/actions/upload-artifact) (`archive`) and Python's [`zipfile` command-line options](https://docs.python.org/3/library/zipfile.html#command-line-options), for Part 5, checked 2026-12-31.
- GitHub, [Searching issues and pull requests](https://docs.github.com/en/search-github/searching-on-github/searching-issues-and-pull-requests) (`author:app/<name>`, `in:title`), [Using query parameters to create a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/using-query-parameters-to-create-a-pull-request) (`quick_pull=1`), [Creating a pull request](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request), [Merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) and [Closing a pull request](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/closing-a-pull-request), for Part 2 item 4, checked 2026-12-31.
- Slack, [`users.conversations`](https://docs.slack.dev/reference/methods/users.conversations), checked 2026-12-28.
- Cloudflare, [API token permissions](https://developers.cloudflare.com/fundamentals/api/reference/permissions/), checked 2026-12-28.
- Slack, [`auth.test`](https://docs.slack.dev/reference/methods/auth.test), checked 2026-12-28.
- Slack, [Guide to apps in Slack](https://slack.com/help/articles/360001537467-Guide-to-apps-in-Slack), checked 2026-12-28.
- GitHub, [Authorizing OAuth apps](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) (the device flow), checked 2026-12-28.
- AWS CLI, [`kms get-key-policy`](https://docs.aws.amazon.com/cli/latest/reference/kms/get-key-policy.html), checked 2026-12-28.
- Cloudflare's OpenTofu provider 5.30.0, [`cloudflare_zero_trust_access_service_token`](https://github.com/cloudflare/terraform-provider-cloudflare/blob/v5.30.0/docs/resources/zero_trust_access_service_token.md) and [`cloudflare_zero_trust_access_policy`](https://github.com/cloudflare/terraform-provider-cloudflare/blob/v5.30.0/docs/resources/zero_trust_access_policy.md), checked 2026-12-28.
- OWASP ZAP, [Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/), [Replacer job](https://www.zaproxy.org/docs/desktop/addons/replacer/automation/), [Alert Filters](https://www.zaproxy.org/docs/desktop/addons/alert-filters/) and [`exitStatus` job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/), checked 2026-12-28.
