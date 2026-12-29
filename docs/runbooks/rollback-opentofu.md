# Runbook: roll back an OpenTofu change

- **Alert:** none (a runbook for a situation, not an alert)
- **Severity:** critical or warning, from the incident's severity
- **Components:** the OpenTofu root modules in `russetleaf-infra` (`bootstrap/`, `envs/github`, `envs/onprem`, `envs/org`, `envs/security`), its CI workflows, `tools/check_plan.py`
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md), the workflows in `russetleaf-infra` and `envs/onprem`'s README, and not yet run. A verifier checks every command and GitHub screen against the vendors' documentation before the operator follows it, and the first drill ([Rehearsal](#rehearsal)) runs every fix; until then the runbook stays **Planned** in the [runbook index](../runbooks.md). **Gap to close at the first drill:** Fix 2 writes out the credentials for `envs/onprem` only; the blocks for `bootstrap/`, `envs/org` and `envs/security` are copied in from each folder's README then. Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook when an OpenTofu apply in `russetleaf-infra` causes a problem: a setting changed in AWS, Cloudflare, GitHub or the Talos machine configs that breaks something. The way back is a revert in Git, then a **new saved plan, reviewed before it is applied** ([rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy)): reverting the code does not always undo the infrastructure cleanly, and a revert's plan can destroy or replace what the change created.

Two safeguards apply to every revert:

- **`prevent_destroy`** on the stateful resources (the state bucket; the media, backup, log and trace buckets; the KMS keys; the Secrets Manager entries; the Talos machine secrets): a plan that would delete one fails, so deleting it needs a deliberate, separate code change.
- **The stop rule:** if the new plan destroys or replaces any stateful resource, stop and escalate, whatever the plan's other changes.

The root modules take two paths:

| Root module | Planned and applied by | Fix |
|---|---|---|
| `envs/github` | CI: `opentofu-pr` saves the plan on the pull request; `opentofu-apply` applies exactly that plan after the merge, once the operator approves it in the `apply` environment | Fix 1 |
| `bootstrap/`, `envs/onprem`, `envs/org`, `envs/security` | The operator, from the workstation, on `main` after the merge; CI checks only formatting and validation | Fix 2 |

## Symptoms

- A service failing just after an apply: sign-in refused (IAM or Identity Center), a bucket refusing a write, a DNS record or tunnel route missing, a branch protection changed, a node's machine config rejected.
- `opentofu-drift` (weekly, `envs/github`) reporting drift after a change made outside OpenTofu.
- A security alert in `#rl-security` (GuardDuty, Security Hub, Access Analyzer) naming a resource the apply changed.

## Impact

From none (a tag) to the site down (a DNS record, the tunnel) or access lost (an IAM change). A revert that destroys and recreates a resource can lose its data or change its identifiers, which is why the plan is read first. Map it to a severity with `incident-response.md` in `russetleaf-gitops`.

## Checks

1. **Which root module and which commit:** the newest commits that touched each root module. `git fetch` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    git -C ~/GitHub/russetleaf-infra fetch origin
    for r in bootstrap envs/github envs/onprem envs/org envs/security; do
      echo "== ${r}"
      git -C ~/GitHub/russetleaf-infra log -3 --format='%h %ad %s' --date=format:'%Y-%m-%d %H:%M' origin/main -- "${r}" modules
    done
    ```

    **Expected:** each root module with its three newest commits. The broken change is the commit whose apply came just before the first symptom; a change to `modules/` affects every root module that uses the module.

2. **For `envs/github`, the runs of `opentofu-apply`:**

    ```bash
    gh run list --repo russetleaf/russetleaf-infra --workflow opentofu-apply.yml --limit 5
    ```

    **Expected:** the last runs of `opentofu-apply`, each with its commit's title and its result.

3. **Enter the commit** for the fixes, at its prompt, in a block of its own, not logged, since `read` waits for the answer. The prompt is `Short hash of the broken commit:`, and the answer is typed from step 1:

    ```bash
    read -r -p 'Short hash of the broken commit: ' h && printf '%s\n' "${h}" >/dev/shm/rl-tofu-hash
    ```

    **Expected:** no output.

## Likely causes

- **A setting changed by the apply** that a service depends on (a policy, a record, a rule).
- **A resource replaced** rather than changed in place (a new identifier that something else still references).
- **A provider upgrade** that changed a default.
- **Not OpenTofu:** a change made by hand in a console, which the drift check or the next plan shows.

## Fixes

### Common: create the revert and its pull request

**Risk:** low; nothing is applied until the plan is read. **Reversible:** yes. **Git change.**

1. **Check the clone,** read-only:

    ```bash
    git -C ~/GitHub/russetleaf-infra branch --show-current
    git -C ~/GitHub/russetleaf-infra status --short --untracked-files=no
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`: the commit-signing key is loaded in the SSH agent (the key file `~/.ssh/id_ed25519_russetleaf_git_signing`, through `ssh-agent`, not a YubiKey; [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5). If `status` prints anything, stop and use a separate clone. If the count is `0`, load the key with the next block, on its own and not logged, since `ssh-add` prompts; the prompt is `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`, and the answer is the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`.

2. **Create the revert, push it and open the pull request.** The block reads the hash back from `/dev/shm` and creates nothing unless it names a commit on `main`. `git pull` and the push each ask for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-infra
    for _ in 1; do
      git switch main && git pull --ff-only || break
      h="$(cat /dev/shm/rl-tofu-hash 2>/dev/null)"
      bad="$(git rev-parse --verify --quiet "${h}^{commit}")"
      [ -n "${bad}" ] && git merge-base --is-ancestor "${bad}" main || { echo "hash: ${h:-NONE}, not a commit on main: nothing created"; break; }
      git log -1 --format='%h %s' "${bad}"
      git switch -c "pm-revert-tofu-${bad:0:7}" &&
        git revert --no-edit "${bad}" &&
        git push -u origin "pm-revert-tofu-${bad:0:7}" &&
        gh pr create --title "Revert ${bad:0:7} (emergency change)" --body-file .github/pull_request_template.md
    done
    ```

    **Expected:** `Already up to date.` or a fast-forward; the broken commit's one-line summary; `Switched to a new branch 'pm-revert-tofu-<short-sha>'`; a commit whose message starts with `Revert`; the push; the pull request's address. Fill in its body on GitHub now (the Change section, as an emergency change, with the plan's summary once it exists). If the summary is not the broken commit, close the pull request on GitHub, delete the branch (`git switch main`, `git branch -D pm-revert-tofu-<short-sha>`, `git push origin --delete pm-revert-tofu-<short-sha>`), enter the right hash (Checks, step 3) and run this step again.

3. **Wait for the checks:**

    ```bash
    cd ~/GitHub/russetleaf-infra
    for _ in $(seq 1 30); do
      [ -n "$(gh pr checks --json name --jq '.[].name' 2>/dev/null)" ] && break
      sleep 10
    done
    gh pr checks --watch
    ```

    **Expected:** every check `pass`. Then, for `envs/github`, Fix 1; for any other root module, Fix 2.

### Fix 1: `envs/github`, through CI

1. **Read the revert's plan** before merging. On GitHub, from `https://github.com/russetleaf/russetleaf-infra`: **Pull requests**, the revert's pull request, its **Checks** tab, the workflow `opentofu-pr`, its **Summary**, the section headed `envs/github plan`. **Expected:** the changes the broken commit made, undone, and nothing else. Look for any resource marked to be destroyed or replaced (`-/+` or `-`): if one holds something that cannot be recreated (a repository, its settings history), stop and escalate.
2. **Merge,** and let `opentofu-apply` apply that plan:

    ```bash
    cd ~/GitHub/russetleaf-infra
    gh pr merge --squash
    git switch main && git pull --ff-only
    gh run list --repo russetleaf/russetleaf-infra --workflow opentofu-apply.yml --limit 1
    ```

    **Expected:** the merge; `main` fast-forwarded (`git pull` asks for a touch of the YubiKey); the newest `opentofu-apply` run, `waiting`. On GitHub, from `https://github.com/russetleaf/russetleaf-infra`: **Actions**, the workflow `opentofu-apply` in the left-hand list, its newest run (titled with the revert's commit), **Review deployments**, tick `apply`, then **Approve and deploy**. **Expected:** the dialog closes and the run page shows the `apply-github` job running instead of waiting, with the approval and its reviewer listed on the page (the exact wording is confirmed at the first drill); the job then ends `success`, applying exactly the saved plan; OpenTofu refuses a plan whose state changed since ("Saved plan is stale"), in which case update the branch and run the revert's checks again.
3. **Check** with [Checks after a fix](#checks-after-a-fix). **Expected:** as there, with the run of `opentofu-apply` for the revert listed `success` by `gh run list --repo russetleaf/russetleaf-infra --workflow opentofu-apply.yml --limit 1`.

### Fix 2: the other root modules, from the workstation

**Risk:** medium; read the plan in full before applying. **Reversible:** yes, by another revert and plan.

1. **Merge the revert:**

    ```bash
    cd ~/GitHub/russetleaf-infra
    gh pr merge --squash
    git switch main && git pull --ff-only
    ```

    **Expected:** the merge, then `main` fast-forwarded (`git pull` asks for a touch of the YubiKey plugged in, the SSH key, no PIN).

2. **Sign in to AWS.** First check whether the sessions are open, changing nothing:

    ```bash
    for p in rl-shared-admin rl-onprem-admin; do aws sts get-caller-identity --profile "${p}" --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'; done
    ```

    **Expected:** two `assumed-role/AWSReservedSSO_admin_` lines. If either fails, sign in with the next block, on its own and not logged: the AWS access portal, `https://russetleaf.awsapps.com/start`, asks for the IAM Identity Center user's name and password from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of the primary YubiKey, and its FIDO2 PIN from `YubiKeys - PINs` if the browser asks:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    **Expected:** `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

3. **For `envs/onprem`: enter the folder and load its credentials.** The `cd` makes direnv read the state passphrase from Secrets Manager with `rl-shared-admin` (no prompt):

    ```bash
    cd ~/GitHub/russetleaf-infra/envs/onprem
    ```

    **Expected:** the `direnv: loading` lines that direnv prints, which are not pasted. Then the passphrase and Bitwarden's status:

    ```bash
    env | grep -E '^TF_VAR_state_passphrase=' | cut -d= -f1
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    **Expected:** `TF_VAR_state_passphrase`, `project vault: yes`, then `Bitwarden unlocked` or `Bitwarden LOCKED`. On `project vault: NO`, stop. Only if `LOCKED`, unlock it with the next block, on its own and not logged; the prompt is `Master password:`, and the answer is the project account's master password, typed from memory:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    **Expected:** no output. Then the provider credentials, in a block copied on its own and not logged, since its exports must last in the terminal for the plan and the apply:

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

    **Expected:** no output. For `bootstrap/`, `envs/org` or `envs/security`, the folder's own prerequisites apply instead (the gap in the warning above).

4. **Plan, save the plan's text, check it, and look for destroyed or replaced resources.** The JSON holds sensitive values in clear, so it goes to memory and is deleted at once; `tools/check_plan.py` runs with the root module's AWS profile, since direnv gives one to OpenTofu only:

    ```bash
    tofu init -no-color >/dev/null && echo "init ok"
    tofu plan -no-color -out=revert.tfplan 2>&1 | grep -E '^Plan:|^No changes|Error'
    tofu show -no-color -plan=revert.tfplan > /dev/shm/rl-tofu-revert.txt
    tofu show -json -plan=revert.tfplan > /dev/shm/rl-tofu-revert.json
    jq -r '.resource_changes[] | select(.change.actions | index("delete")) | "\(.change.actions | join("+")) \(.address)"' /dev/shm/rl-tofu-revert.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/rl-tofu-revert.json; rm -f /dev/shm/rl-tofu-revert.json
    ```

    **Expected:** `init ok`; a `Plan:` line; the list of resources the plan deletes or replaces (`delete`, `delete+create` or `create+delete`), ideally empty; `0 problem(s)`. **Stop** if the list names any stateful resource (a bucket, a KMS key, a Secrets Manager entry, `talos_machine_secrets`, a DNS zone): escalate, and delete the plan (`rm revert.tfplan`). If `check_plan.py` reports a policy unknown until the apply, run it again with `--allow-unknown <address>` only for a policy the plan names, and check that policy right after the apply. Then read the whole plan, `less /dev/shm/rl-tofu-revert.txt`: it undoes the broken commit's changes and nothing else.

5. **Apply the saved plan,** and delete the plan and its text:

    ```bash
    tofu apply -no-color revert.tfplan 2>&1 | grep -E '^Apply complete|Error'
    rm -f revert.tfplan /dev/shm/rl-tofu-revert.txt
    ```

    **Expected:** an `Apply complete!` line with the same counts as the plan.

6. **Lock Bitwarden and clear the variables,** in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock; unset BW_SESSION CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    **Expected:** `Your vault is locked.`

7. **Check** with [Checks after a fix](#checks-after-a-fix). **Expected:** as there, with the second plan of the root module showing `No changes.`

### Checks after a fix

```bash
rm -f /dev/shm/rl-tofu-hash
git -C ~/GitHub/russetleaf-infra log -1 --format='%h %s' origin/main
```

**Expected:** the revert's squashed commit at the top of `main`. Then the check that the symptom is gone (the sign-in works, the record resolves, the service writes), and, for a root module applied by hand, a second plan shows `No changes.` Record the rollback in the decision log (what, why, how long), and open an issue for the root cause.

## Escalation

Declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)) if a revert's plan would destroy a stateful resource, if the site is down, or if access is lost (then `lost-access.md`, planned, step 4.7). A state problem (a stuck lock, a state to restore) goes to the [OpenTofu state runbook](https://github.com/russetleaf/russetleaf-infra/blob/main/docs/runbooks/opentofu-state.md) in `russetleaf-infra`.

## Rehearsal

Monthly, with the rollback drills of the [exercise program](../exercises.md); the first drill comes before this runbook is marked **Written** in the [runbook index](../runbooks.md), and its time goes into the decision log against the expected "minutes to an hour".

1. **Fix 1:** a harmless change in `envs/github` (a repository's description), applied by CI, then reverted with Fix 1.
2. **Fix 2:** a harmless change in `envs/onprem` (a tag on a staging resource), applied, then reverted with Fix 2, its plan checked and applied.
3. **The stop rule:** a change whose plan would replace a resource under `prevent_destroy`, planned only. Expected: the plan fails with OpenTofu's `prevent_destroy` error, and nothing is applied.

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [OpenTofu state runbook](https://github.com/russetleaf/russetleaf-infra/blob/main/docs/runbooks/opentofu-state.md) in `russetleaf-infra`
- [Step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)

## References

- OpenTofu: ["Resource Behavior"](https://opentofu.org/docs/language/resources/behavior/) (`prevent_destroy`), checked 2026-12-27 (the [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) references)
