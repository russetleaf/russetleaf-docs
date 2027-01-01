# Runbook: dispose of or reuse equipment

> [!NOTE]
> The commands in this runbook come from each tool's documentation, checked on the dates in [References](#references). The nodes' firmware setup screens differ by manufacturer and are not documented by the manufacturers for these models in a form this runbook can quote, so the BIOS steps name the setting, not the menu path, and say how to recognize the button that saves it: record the labels the screen shows at the first use, and fix the step. When a screen differs from this runbook, follow what the screen shows.

> [!WARNING]
> Two points of this runbook are pending the operator's decisions in the [step 7.11 spec](../specs/phase-1/7.11-node-failure-drills.md#decisions) (decisions 3 and 4): whether the ATA security erase of a SATA drive (Part 3, step 4) counts as a NIST **Purge**, and which destruction technique and recycler Part 7 uses. Until they are answered, a SATA drive leaving the project is destroyed (Part 7) rather than erased, and the recycler is chosen at the time with the operator.

## Summary

Use this runbook when a piece of RussetLeaf's equipment leaves the project's control (sold, given away, recycled, returned under warranty) or is reused for something outside the project: a node (`rl-onprem-cp01` to `rl-onprem-cp03`), the workstation `rl-onprem-ws01`, the router `rl-onprem-rt01`, a drive taken out of any of them, a USB stick, or a YubiKey. It removes the device from the project's systems, erases what it holds, and records how, as ISO/IEC 27001:2022 Annex A control 7.14 (secure disposal or re-use of equipment) expects.

The erasure follows NIST SP 800-88 Rev. 2, *Guidelines for Media Sanitization* (September 2025), which defines three levels:

- **Clear:** "applies logical techniques to sanitize data in all user-addressable storage locations for protection against simple, non-invasive data recovery techniques using the same interface that is available to the user".
- **Purge:** "applies physical or logical techniques to render target data recovery infeasible using state-of-the-art laboratory techniques".
- **Destroy:** "renders target data recovery infeasible using state-of-the-art laboratory techniques and results in the subsequent inability to use the media to store data".

NIST also says: "When possible, the purge sanitization method should be used instead of the clear sanitization method" (section 3.1.2). Every drive in the project has held **internal** or **secret** information ([security policy](../security/policy.md#information-classification)): the nodes' disks hold the cluster's Secrets and the database, and the workstation's disk holds the operator's keys and sessions. So every drive that leaves the project is **purged** with the drive's own sanitize command, after the operating system's own wipe; a drive that cannot be purged, and any USB stick or memory card, is **destroyed**.

## Symptoms

- A node, the workstation or the router is being replaced, sold, given away, recycled or returned for repair.
- A drive is being removed from a device, for an upgrade or because it failed.
- A USB stick or a YubiKey is being retired.

## Impact

| Device | What it holds | If disposed of without this runbook |
|---|---|---|
| A node | Talos's machine configuration (with the cluster's certificates and keys), etcd (every Kubernetes Secret), the database and volumes | The cluster's secrets and the site's data, if the key of the disk encryption is also recovered |
| The workstation | The SSH and signing key handles, the Git sessions, a `gh` token in `rl-operator`'s home only while a by-hand job runs ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11), Bitwarden's local copy, downloads | Sessions and files usable to reach the project's accounts |
| The router | The admin login, the WireGuard private keys and the network's configuration | Remote access to the server network until the keys are replaced |
| A YubiKey | The FIDO2 credentials of every account it is registered with | A second factor for each account, if its PIN is known |
| A USB stick | Whatever was copied to it, such as the encrypted `RL-KIT` | The encrypted data, open to offline attack |

## Checks

These are read-only; nothing changes until Part 1.

1. **Identify the device:** its hostname or name, make, model and serial number (on its label), and the Bitwarden items named after it (`<hostname> - <purpose>`). Start the record (Part 8 lists its fields) with these and the date, as a note on the workstation; every part below adds its outcome to it. **Expected:** the label's serial number and model match the [design](../phase-1-russetleaf-dev/design.md#on-premises-hardware)'s hardware table.
2. **Decide the outcome:** **reuse inside the project** (Part 2 only, or the [replace-node](#related) runbook for a node that rejoins the cluster), **leaves the project** (every part that applies to the device), or **destroy** (Part 7 after Parts 1 and 2). Write the outcome in the record.
3. **Check the Talos context and the node,** for a node, from the workstation:

    ```bash
    talosctl config info
    talosctl --nodes <node-ip> version
    ```

    **Expected:** `config info` shows the context `rl-onprem` with the three nodes' addresses as endpoints, and `version` shows a **Server** section whose node is `<node-ip>`. If either differs, stop: the wrong cluster or node is selected.

4. **Check that nothing depends on the device alone:** for a node, the cluster is healthy and the other two nodes are up:

    ```bash
    talosctl --nodes <other-node-ip> etcd members
    kubectl get nodes
    ```

    **Expected:** three etcd members, and all three nodes `Ready`. For the workstation, a second computer can reach the accounts ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md#a-second-or-replacement-workstation)).

5. **Find the drive type of the device** before choosing Part 3's path: the [design](../phase-1-russetleaf-dev/design.md#on-premises-hardware) lists each device's drive by size only (`rl-onprem-cp02` has a 256 GB SSD), and the [Talos nodes setup guide](../phase-1-russetleaf-dev/setup/talos-nodes.md#part-6-start-talos-and-enroll-its-keys) names `rl-onprem-cp02`'s disk `sda` (a Micron MTFDDAK256TDL), where the other two nodes have `nvme0n1`: an `sd` name points to a SATA drive, and Part 3, step 1's `TRAN` column confirms it. For a SATA drive, check whether it supports the ATA SANITIZE feature set (read-only; it matters to decision 3's option B), in the Ubuntu live session of Part 3, with the drive's name from Part 3, step 1 (here `sda`):

    ```bash
    sudo hdparm -I /dev/sda | grep 'SANITIZE feature set'
    ```

    **Expected:** a line `SANITIZE feature set` if the drive supports it, and no output if it does not; note which in the record. A SATA drive is destroyed (Part 7) until the operator answers decision 3 (the warning above).

6. **Have a USB stick with Ubuntu Desktop** (the same release as the workstation) for Part 3, written as in the [workstation install guide](../phase-1-russetleaf-dev/setup/workstation-install.md). Its **Try Ubuntu** button starts the live session ([Ubuntu](https://ubuntu.com/desktop/docs/en/24.04/tutorial/try-ubuntu-desktop/)).

## Likely causes

- A hardware failure, or an upgrade to larger or faster hardware.
- The end of the hardware's support (no more firmware updates).
- A YubiKey that is lost and later found, or replaced ([break-glass kit compromise runbook](break-glass-kit-compromise.md)).

## Fixes

### Part 1: Remove a node from the cluster

1. **Reset the node through Talos,** from the workstation, which cordons and drains it, takes it out of etcd and wipes its disks:

    ```bash
    talosctl --nodes <node-ip> reset --graceful --wipe-mode all
    ```

    `--graceful` (the default) is described as "if true, attempt to cordon/drain node and leave etcd (if applicable)"; `--wipe-mode all` is the default of the modes `all`, `system-disk` and `user-disks`, which this runbook reads as every disk. **Expected:** the command reports the reset's progress, and the node powers off when it is done (without `--reboot`, the node shuts down).

2. **Delete its Kubernetes Node object,** which the reset may leave behind (Sidero Labs, "Scaling down": "It is still necessary to remove the node from Kubernetes"; the "Resetting a machine" page says the reset removes it, so the two pages differ):

    ```bash
    kubectl delete node <hostname>
    ```

    **Expected:** `node "<hostname>" deleted`, or `Error from server (NotFound)`, which means the reset already removed it; both are correct.

3. **Check the cluster:**

    ```bash
    talosctl --nodes <other-node-ip> etcd members
    kubectl get nodes
    ```

    **Expected:** two etcd members, neither of them the reset node, and the other two nodes `Ready`. Two control-plane nodes keep etcd's quorum but cannot lose another: replace the node soon ([ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md)).

4. **Remove its address reservation** on the router (`rl-onprem-rt01`). Sign in to the router from the workstation: bring the tunnel up and check it:

    ```bash
    nmcli connection up rl-onprem-vpn
    ping -c 3 10.10.0.1
    ```

    **Expected:** a line starting `Connection successfully activated (D-Bus active path:`, then three replies from `10.10.0.1`. Open `https://10.10.0.1` in the browser, accept the self-signed certificate warning for this address only, and log in with the Bitwarden item `rl-onprem-rt01 - admin login`. Go to **Network → LAN → Address Reservation**; in the node's row (its hostname in the description, its address `10.10.0.11`, `10.10.0.12` or `10.10.0.13`), select the delete icon in the **Operation** column, then confirm the dialog with its **Yes** or **OK** button (the dialog is not documented by TP-Link; it is the button that confirms the deletion). **Expected:** the node's row is gone from the list.

5. **Remove the node from the configuration** in `russetleaf-infra`, through a pull request: its entry in the map `nodes` in `envs/onprem/locals.tf`. The talosconfig's endpoints are built from that map (`envs/onprem/talos.tf`: `endpoints = [for node in local.nodes : node.address]`), so its address leaves them too. CI does not plan `envs/onprem`, so the plan is run and checked here, before the merge, and applied from `main` after it (the `envs/onprem` README's Parts 4 to 6).

    First, read-only, the clone's state and the commit-signing key:

    ```bash
    git -C ~/GitHub/russetleaf-infra branch --show-current
    git -C ~/GitHub/russetleaf-infra status --short --untracked-files=no
    ssh-add -l | grep -c 'russetleaf git signing'
    ```

    **Expected:** a branch name, no `status` output, and `1`. If `status` prints anything, someone has work in progress in the clone: stop and use a separate clone. If the count is `0`, load the key with the next block, on its own and not logged, since `ssh-add` prompts `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`; the answer is the passphrase in the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`. Then bring `main` up to date and start a branch named for the node (here `rl-onprem-cp02`; the name follows the [naming standard](../standards/naming.md)'s rule for work outside a plan step); `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-infra
    git switch main && git pull --ff-only
    git switch -c pm-remove-rl-onprem-cp02
    ```

    **Expected:** `Already up to date.` or a fast-forward, then `Switched to a new branch 'pm-remove-rl-onprem-cp02'`. Then open the file with `vim envs/onprem/locals.tf` and delete the node's whole entry in `nodes`, from its line `"rl-onprem-cp02" = {` to its closing `}`; save with `:wq`. Then check the change and commit it:

    ```bash
    cd ~/GitHub/russetleaf-infra
    tofu fmt -check envs/onprem && echo "format ok"
    git diff --stat
    git diff envs/onprem/locals.tf | grep -c '^-.*"rl-onprem-cp02"'
    git add envs/onprem/locals.tf
    git commit -S -m "envs/onprem: remove rl-onprem-cp02, which leaves the project"
    ```

    **Expected:** `format ok`; `envs/onprem/locals.tf | 6 ------` and `1 file changed, 6 deletions(-)` (one file, only the node's six lines deleted); `1`; then the commit, signed through the SSH agent with no prompt.

    Then plan it, in the operator's own terminal, with the WireGuard tunnel up (`nmcli connection up rl-onprem-vpn`) and signed in to AWS: if `aws sts get-caller-identity --profile rl-onprem-admin` fails, `aws sso login --sso-session russetleaf` opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and its password, both in the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of a YubiKey, its MFA device, and then, if it appears, an approval screen for a client whose name begins with `botocore-client-`, where the operator selects its allow button; the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set, which the AWS provider uses. Change to the folder, on a line of its own, so that direnv loads its `.envrc` (the state passphrase) when the prompt returns:

    ```bash
    cd ~/GitHub/russetleaf-infra/envs/onprem
    ```

    Then check whether the Bitwarden CLI is already unlocked in this terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    **Expected:** `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. Unlock it only if it prints `Bitwarden LOCKED`, in a block of its own, not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. The block sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then load the Cloudflare token, the Cloudflare account's and zone's IDs, the operator's address, the Google OAuth client and the Slack webhook, without showing them. The exports must last in the terminal for the plan and the apply, so this block is copied on its own and not logged (a logged block runs in a child shell); it prints only `Syncing complete.`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw sync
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

    Then check that each is set, initialize, plan, save the plan as text for review, and check it with `tools/check_plan.py`, whose JSON input holds sensitive values in clear, so it is written to memory, never shown, and deleted at once:

    ```bash
    for v in TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url; do
      [ -n "${!v}" ] && echo "${v} set" || echo "${v} EMPTY"
    done
    tofu init
    tofu plan -out=onprem.tfplan
    tofu show -no-color onprem.tfplan > /dev/shm/onprem-plan.txt
    tofu show -json onprem.tfplan > /dev/shm/onprem-plan.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/onprem-plan.json; rm -f /dev/shm/onprem-plan.json
    ```

    **Expected:** each of the eight names followed by `set`; `OpenTofu has been successfully initialized!`; in the saved plan (`/dev/shm/onprem-plan.txt`, read in the session), only the resources keyed by `rl-onprem-cp02` destroyed (its machine configuration and its apply) and the client configuration updated in place to the two remaining endpoints, nothing else; then `0 problem(s)`. Anything else: stop, delete the plan (`rm onprem.tfplan /dev/shm/onprem-plan.txt`), and bring it to the session. Otherwise push the branch; the push asks for a touch of the YubiKey plugged in:

    ```bash
    git -C ~/GitHub/russetleaf-infra push -u origin pm-remove-rl-onprem-cp02
    ```

    **Expected:** the push ending `set up to track 'origin/pm-remove-rl-onprem-cp02'`.

    > [!IMPORTANT]
    > **Rewritten on 2026-12-31 and not yet run:** the operator's own account keeps no GitHub CLI sign-in ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11, answered D on 2026-12-30), so the pull request is opened and watched from a second terminal as the workstation account `rl-operator`, signed in for the job and signed out at its end, and merged in the browser. Before this runbook is used, the verifier checks `gh auth login --web` inside a `sudo -iu rl-operator` terminal (the one-time code, the browser that terminal cannot open, and where the token is kept), as [Part 7 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#a-rare-gh-job-in-rl-operator) sets it out, and the `gh api` call that reads the pull request template (the `Accept: application/vnd.github.raw+json` header) and `gh pr create --body-file -`.

    Keep the operator's own terminal open, with the saved plan and the credentials, for the apply below. `rl-operator` cannot read the operator's home folder, so it reads the pull request template from GitHub, and nothing but the branch's name, written in the commands, crosses between the terminals. No block in that terminal is logged: a log written there lands in `/home/rl-operator` (mode `0750`), which the agent's account cannot read, so each block there runs without the logging wrapper, and the operator reports its result, or the **Expected** line seen, in the reply. PENDING: whether and how these blocks are logged is agent merge gate decision 27, pending the operator ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), written there as "Decision 3 of 3: how blocks run in the `rl-operator` terminal are logged and checked"); until it is answered, this is the interim. Open the `rl-operator` terminal, in a new terminal window, in a block of its own and not logged, since `sudo` asks first for a touch of a YubiKey (`Please touch the device.`) and then for the workstation login password (`[sudo] password for <user>:`), from the Bitwarden item `rl-onprem-ws01 - login`, in that order as checked on the machine on 2026-12-31 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), agent merge gate spec, from `/etc/pam.d/sudo-i`):

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** `Please touch the device.` (touch the YubiKey), then `[sudo] password for <user>:`, then the prompt changes to `rl-operator@` and the workstation's host name. Then, in that terminal, check it (read-only; not logged):

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login`. If `gh` reports a sign-in, an earlier job was not signed out: run the two sign-out blocks at the end of this step first. Then sign `gh` in as the operator, with its minimum scopes, `repo`, `read:org` and `gist`, which this job needs and no more:

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
    ```

    The block is its own and not logged: `gh` waits for Enter, and under the logging wrapper's `tee` it does not wait. `gh` prints `! First copy your one-time code: XXXX-XXXX` (eight characters with a hyphen in the middle, which expire after 15 minutes: "The default is 900 seconds or 15 minutes", GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps)) and `Press Enter to open github.com/login/device in your browser...`; press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, signed in on `https://github.com` as the operator's personal GitHub account, open `https://github.com/login/device`, enter the code, and authorize **GitHub CLI**: GitHub's device flow names no buttons, so the button is **Not documented**; it is the one on the page that names **GitHub CLI** and grants it access, not the one that cancels (check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** the terminal prints `✓ Authentication complete.`, `- gh config set -h github.com git_protocol ssh`, `✓ Configured git protocol`, `! Authentication credentials saved in plain text` (the sign that `gh` used its file store, `~/.config/gh/hosts.yml`, rather than a keyring) and `✓ Logged in as` the operator's login (these lines are on screen; not in the manual). If the code expires before it is entered, press Ctrl+C and run the block again. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (a brief not yet in a spec). Then check the sign-in (not logged); the file's contents are never shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    stat -c '%U %a %n' ~/.config/gh/hosts.yml
    ```

    **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)`; `rl-operator 600 /home/rl-operator/.config/gh/hosts.yml`. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (a brief not yet in a spec). Then, in the same terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply), open the pull request with the body of the repository's template:

    ```bash
    gh api repos/russetleaf/russetleaf-infra/contents/.github/pull_request_template.md -H 'Accept: application/vnd.github.raw+json' \
      | gh pr create -R russetleaf/russetleaf-infra --base main --head pm-remove-rl-onprem-cp02 --title "envs/onprem: remove rl-onprem-cp02, which leaves the project" --body-file -
    ```

    **Expected:** the pull request's address, `https://github.com/russetleaf/russetleaf-infra/pull/<n>`. Fill in its body on GitHub (the summary, and the Change section, since this is a production change): open that address, signed in on `https://github.com` as the operator's personal GitHub account; on the **Conversation** tab, the body is the pull request's first comment; in the upper-right corner of that comment, select the horizontal kebab icon (**Show options**), then **Edit**; fill in the summary and the Change section; then select **Update comment** at the bottom of the comment. GitHub documents these controls for editing a comment ([managing disruptive comments](https://docs.github.com/en/communities/moderating-comments-and-conversations/managing-disruptive-comments), "Redacting sensitive information"), not for a pull request's description as such, so for the description they are **Not documented**: recognize the menu as the icon at the top right of the first comment, the one that opens **Edit**, and the save button as the one at the bottom of the edit box that saves the text (on the comment page, **Update comment**). **Expected:** the first comment shows the filled summary and Change section. Then, in the same terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply), wait for its checks:

    ```bash
    for _ in $(seq 1 30); do
      [ -n "$(gh pr checks pm-remove-rl-onprem-cp02 -R russetleaf/russetleaf-infra --json name --jq '.[].name' 2>/dev/null)" ] && break
      sleep 10
    done
    gh pr checks pm-remove-rl-onprem-cp02 -R russetleaf/russetleaf-infra --watch && gh pr view pm-remove-rl-onprem-cp02 -R russetleaf/russetleaf-infra --json url --jq .url
    ```

    **Expected:** every check `pass`, then the pull request's address. If a check fails, do not merge: bring it to the session. The merge is a production change, so it is made in the browser ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md); [merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)): open that address, signed in on `https://github.com` as the operator's personal GitHub account; scroll down to the bottom of the pull request; click the merge dropdown, select **Squash and merge**, click **Squash and merge**, accept the default commit message, and click **Confirm squash and merge**. **Expected:** the pull request shows **Merged**. Then, in the `rl-operator` terminal (not logged), sign out; this revokes the token on GitHub. The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` (each host's accounts, with their `login` and `active` fields), not from a call to the API:

    ```bash
    gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login. If the command exits with an error instead, the token was not revoked and is still stored: check the network and run the block again; never use `--no-revoke`, and do not type `exit` until this block succeeds. If `gh` says no account was given (the login came back empty), read the login with `gh auth status` and type it in: `gh auth logout --hostname github.com --user <login>`. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (a brief not yet in a spec). Then check that nothing is stored (not logged); no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` and `hosts.yml: no token`. If a token is left, run the sign-out block again. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (a brief not yet in a spec). Then type `exit` and close the window. **Expected:** the prompt returns to the operator's own account. Then apply the saved plan, which matches the merged change, from `main`, in the operator's own terminal, the one that made the plan:

    ```bash
    git -C ~/GitHub/russetleaf-infra switch main && git -C ~/GitHub/russetleaf-infra pull --ff-only
    tofu apply onprem.tfplan
    rm onprem.tfplan /dev/shm/onprem-plan.txt
    talosctl config info
    ```

    **Expected:** `Switched to branch 'main'` and a fast-forward to the merged change; `Apply complete!`, with the changes the plan showed; then `talosctl config info` listing the two remaining nodes' addresses as endpoints. If the apply refuses the plan as stale, plan again from `main` with the block above. Then lock Bitwarden and clear the secrets from the shell, in a block of its own, not logged, since `unset` must act on the terminal itself:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock
    unset BW_SESSION TF_VAR_state_passphrase CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    **Expected:** `Your vault is locked.`

Talos's reset is the operating system's own wipe. The disk was encrypted and sealed to the node's TPM (step 2.2), so the data left on it cannot be read without that TPM; the drive's own purge (Part 3) still follows, because the drive may keep copies of old blocks that neither Talos nor the encryption ever overwrote.

### Part 2: Clear the firmware

In the BIOS setup of a node or the workstation (the key to open it is shown at power-on), with the device's BIOS administrator password (Bitwarden item `<hostname> - firmware administrator`, which the setup screen asks for when the setup opens). The manufacturers do not document these screens for these models in a form this runbook can quote; each setting is saved by the button that saves the page (on Dell's setup, a button at the bottom of the page, likely **Apply**; on Lenovo's, the save-and-exit key the screen's footer names), and the machine restarts after the last one.

1. **Clear the TPM,** which destroys the keys that sealed the disk encryption: in the security section, the TPM page's clear setting, then the page's save button. **Expected:** after the restart, the TPM page shows the TPM as enabled with no owner, or asks to activate it again.
2. **Restore the Secure Boot keys to the factory defaults,** removing the Talos keys enrolled in step 2.2: in the Secure Boot section, the key-management page's option to restore the factory keys, then the save button. **Expected:** the key list shows the manufacturer's default keys only (no key whose name mentions Talos or Sidero).
3. **Load the factory default settings,** then **remove the BIOS administrator password,** so the next owner can use the machine: the setup's button that restores the default settings, then the administrator password page with the old password and an empty new one, then the save button. **Expected:** the next power-on opens the setup without asking for a password.

Record the labels the screen shows for each, and fix this part.

### Part 3: Purge the drives

Boot the device from the Ubuntu Desktop USB stick (the boot menu's key is shown at power-on), select **Try Ubuntu**, connect it to the internet, and open a terminal. `sudo` in the live session asks for no password.

1. **Find the drives and their type** (read-only):

    ```bash
    lsblk -d -o NAME,TRAN,MODEL,SERIAL,SIZE
    ```

    **Expected:** each drive on one line; `TRAN` shows `nvme` for an NVMe drive and `sata` for a SATA drive. Match the serial number to the record, so only the right drive is erased. The live USB stick itself shows `usb`; never erase it.

2. **An NVMe drive: check that it supports sanitize** (read-only), after installing `nvme-cli`; the live session may have no package lists, so they are fetched first:

    ```bash
    sudo apt-get update
    sudo apt-get install --yes nvme-cli
    sudo nvme id-ctrl /dev/nvme0 -H | grep -i -A4 'sanicap'
    ```

    **Expected:** the package installs, and the `Sanitize Capabilities` lines show crypto erase or block erase as supported (this check's command and output are not yet confirmed against nvme-cli's documentation; record what the screen shows). If neither is supported, use step 3's format, and if that is refused too, **destroy** the drive (Part 7).

3. **An NVMe drive: sanitize it** with a cryptographic erase, on the controller device `/dev/nvme0`, then follow its progress:

    ```bash
    sudo nvme sanitize /dev/nvme0 --sanact=start-crypto-erase
    sudo nvme sanitize-log -H /dev/nvme0
    ```

    Run `sudo nvme sanitize-log -H /dev/nvme0` again until the sanitize status is `0x1`, "The most recent sanitize operation completed successfully" (`0x2` means "A sanitize operation is currently in progress"; `0x3`, "The most recent sanitize operation failed"). **Expected:** status `0x1`.

    If the drive refuses the crypto erase, run the same command with `--sanact=start-block-erase`. If it refuses both, use a format with secure erase, which first shows a warning and waits before it starts:

    ```bash
    sudo nvme format /dev/nvme0n1 --ses=1
    ```

    (`--ses=1` is "User Data Erase: All user data shall be erased".) **Expected:** after the warning's delay, a line reporting success.

4. **A SATA drive** (only once the operator has answered decision 3 to accept the ATA security erase; until then, Part 7): never through a USB enclosure ("Do not attempt to do this through a USB interface!", the ATA Secure Erase page), only connected directly. Check the drive's security state first (read-only):

    ```bash
    sudo hdparm -I /dev/sda
    ```

    **Expected:** in the **Security** section, **supported**, **not enabled**, **not locked** and **not frozen** (and **supported: enhanced erase** for the enhanced erase). If it shows **frozen** ("then you cannot continue to the next step"), the firmware locked the security commands at power-on: suspend the live session to RAM and wake it, which often unfreezes the drive, then run the check again:

    ```bash
    echo -n mem | sudo tee /sys/power/state
    ```

    If it stays frozen, try another computer, and if it is frozen there too, **destroy** the drive (Part 7). On the Lenovo M710q, the ATA page notes that the BIOS does not allow changing a drive password that is blank; if the next step is refused there, use another computer. Otherwise set a temporary drive password, then run the enhanced erase (or `--security-erase`, if **enhanced erase** is not supported), which removes the password again:

    ```bash
    sudo hdparm --user-master u --security-set-pass rl-erase /dev/sda
    sudo hdparm --user-master u --security-erase-enhanced rl-erase /dev/sda
    ```

    The password `rl-erase` is not a secret: it exists only for the erase. Do not power the drive off between the two commands, since a drive left with a password is locked (Escalation has the recovery). **Expected:** the erase command returns after some minutes, and `sudo hdparm -I /dev/sda` shows **not enabled** again ("After a successful erasure the drive security should automatically be set to disabled").

5. **Verify,** making the kernel read the drive again first, since it may still list the old partitions:

    ```bash
    sudo blockdev --rereadpt /dev/<drive>
    sudo udevadm settle
    lsblk -o NAME,SIZE,FSTYPE,PARTLABEL /dev/<drive>
    sudo blkid /dev/<drive>; echo $?
    ```

    **Expected:** `lsblk` shows the drive with **no partitions** (Talos's `EFI`, `META`, `STATE` and `EPHEMERAL` are gone), and `blkid` prints only `2` (nothing identified). Record the drive's serial number, the command and tool version used (`nvme version` or `hdparm -V`) and the result.

The workstation's drive is purged the same way, after its accounts are cleaned up (Part 4).

### Part 4: Retire the workstation's access

Before purging its drive (Part 3), on a second computer that already reaches the accounts:

1. **Delete its keys on GitHub and GitLab:** on GitHub, the profile picture, **Settings → SSH and GPG keys**; under **SSH keys** (authentication and signing), select **Delete** next to each `rl-onprem-ws01 ...` key. On GitLab, the avatar, **Edit profile → Access → SSH keys**; next to each `rl-onprem-ws01 ...` key, select **Remove**, then **Delete**. **Expected:** each account lists only the keys of machines in use.
2. **Remove its WireGuard peer** from the router: from a computer plugged into the server network's switch, open `https://10.10.0.1`, log in with the Bitwarden item `rl-onprem-rt01 - admin login`, go to **VPN → Site-to-Site VPN**, select **Edit** next to the tunnel `rl_onprem_vpn` (underscores, because the ER605 refuses hyphens; [naming standard](../standards/naming.md#systems-that-refuse-hyphens)), then the delete icon next to the peer `rl_onprem_ws01`, and **OK** on the tunnel's form (the delete control's label is not documented by TP-Link; record it at the first use). **Expected:** the tunnel lists no peer `rl_onprem_ws01`.
3. **Sign out of its sessions:**
    - **Bitwarden:** Bitwarden documents no per-device sign-out; its sign-out is account-wide: "deauthorize sessions from the Account settings page of your web vault to force logout on all devices" ([Bitwarden security FAQs](https://bitwarden.com/help/security-faqs/)). First, read-only, in the web app, **Settings → Security → Devices** lists each device with **Recently active** and **First login**: check that `rl-onprem-ws01`'s entry is there. Then, on the account settings page of the web app, select the button that ends every session (Bitwarden's words: "deauthorize sessions"); it asks for the master password of the project's account, typed from memory, before it confirms. The page's place in the menu, its section and the labels of the dialog are Not documented on Bitwarden's page: record them at the first use.

        > [!WARNING]
        > Ending the sessions logs out **every** device of the account, not only the workstation: the desktop app and the web app on the second computer, and the Bitwarden CLI, which then needs `bw login --apikey` again with the API key from the break-glass kit ([workstation Bitwarden setup guide](../phase-1-russetleaf-dev/setup/workstation-bitwarden.md#part-2-the-cli), Part 2, step 2), and each app a new two-step login with a YubiKey. Have the kit and a YubiKey at hand before selecting it.

        **Expected:** the web app returns to the login screen; after logging in again on the second computer, **Settings → Security → Devices** shows `rl-onprem-ws01` no longer recently active.
    - **Google Workspace:** in the Admin console, **Menu → Directory → Users**, select the operator's account, then **Security**; **Sign-in cookies → Reset**, then **Done**. The account is signed out of every device and browser; sign in again on the second computer. **Expected:** the workstation's browser is signed out.
    - **The personal Google Account:** **Security & sign-in**, then **Manage all devices** under "**Your devices**"; select the workstation and **Sign out**. **Expected:** the workstation is no longer listed as signed in.
    - **GitHub:** **Settings → Sessions**; for the workstation's web session, select **See more**, then **Revoke session**. **Expected:** the session is gone from the list. The workstation keeps no GitHub CLI token between jobs, since `rl-operator` signs out and revokes at the end of each ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11); to check, **Settings → Applications → Authorized OAuth Apps**: if **GitHub CLI** is listed, select the horizontal kebab icon (the **…** menu) next to it, then **Revoke** (GitHub: "click [the horizontal kebab icon], then click **Revoke**", GitHub's [page on reviewing authorized OAuth apps](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps)). What a listed entry means (for example, whether it shows a sign-out that did not revoke) is not documented on that page. A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking access for **GitHub CLI**, not the one that cancels. **Expected:** **GitHub CLI** is not listed.
    - **Slack:** at `https://my.slack.com/account`, select **Sign out all other sessions**. **Expected:** **Access Logs** (at the top right of the same page) shows no later activity from the workstation.
4. **Archive its Bitwarden items** (`rl-onprem-ws01 - login`, `rl-onprem-ws01 - disk encryption`, `rl-onprem-ws01 - RussetLeaf Git signing key`, and any other `rl-onprem-ws01 - ...` item): in the web app, select each item's options menu, then **Archive** (the labels from the screen) (Bitwarden's item archiving, on paid plans from version 2026.2.1). Archiving keeps the items for the record, unlike deleting them. **Expected:** the items no longer appear in the vault's main list and appear under **Archive**.

### Part 5: Reset the router

1. **Export its configuration** first, if it is being replaced by a router that takes the same settings: sign in as in Part 1, step 4, go to **System Tools → Management → Backup & Restore**, choose **Export unencrypted configuration file** in the **Backup** section, and download it. Encrypt it in memory and remove the download from the disk; `gpg` asks for the kit passphrase (from memory: it is never written down) twice, and once more for the check:

    ```bash
    dl="$(ls -1t ~/Downloads/* | head -n 1)" && ls -l "${dl}"
    ```

    **Expected:** the router's file, about 250 KB, with the time it was downloaded; if it shows another file, stop and move the router's file to be the newest. Then:

    ```bash
    dl="$(ls -1t ~/Downloads/* | head -n 1)"
    rl_tmp=/dev/shm/rl-router
    mkdir -p -m 700 "${rl_tmp}"
    cfg="${rl_tmp}/rl-onprem-rt01-config-$(date +%F).bin"
    cp "${dl}" "${cfg}"
    shred -u "${dl}"
    gpg --yes --symmetric --cipher-algo AES256 --s2k-digest-algo SHA512 --s2k-count 65011712 \
      --output "${cfg}.gpg" "${cfg}"
    gpgconf --reload gpg-agent
    gpg --decrypt "${cfg}.gpg" | cmp - "${cfg}" && echo "Encrypted copy verified"
    rm "${cfg}"
    ```

    **Expected:** `Encrypted copy verified`. Keep the `.gpg` file for the new router, then delete `/dev/shm/rl-router`.

2. **Restore the factory defaults:** on **System Tools → Management → Factory Default Restore**, select **Factory Restore**, and confirm the dialog with its **OK** or **Yes** button (TP-Link's configuration guide documents the page and the button, not the dialog; it is the button that confirms the restore). This removes the admin login, the WireGuard keys and the network's configuration. **Expected:** the router restarts, the browser loses the page, and afterwards the router answers only at its factory address, `http://192.168.0.1`, with the first-login page.
3. **Replace the WireGuard keys** on the new router and the workstation, rather than importing the old private keys, since the old router held them. The steps are those of the [server network setup guide, Part 4](../phase-1-russetleaf-dev/setup/server-network.md#part-4-wireguard-for-the-workstation), steps 1 to 5 and 8, written out here; the new router has its own key pair, so the workstation's profile is replaced too.
    1. **Remove the old profile and make a new key pair** on the workstation. First, read-only, what exists:

        ```bash
        nmcli -f NAME,TYPE connection show | grep -E '^rl-onprem-vpn ' || echo "no rl-onprem-vpn profile"
        ls -l ~/.config/wireguard/ 2>&1
        ```

        **Expected:** one line, `rl-onprem-vpn` with the type `wireguard`, and `No such file or directory` for the folder (the guide's step 6 deleted the files). Then delete the profile, which also deletes its netplan file, and generate the new keys:

        ```bash
        nmcli connection delete rl-onprem-vpn
        mkdir -p ~/.config/wireguard && chmod 700 ~/.config/wireguard
        wg genkey | tee ~/.config/wireguard/rl-onprem-vpn.key | wg pubkey > ~/.config/wireguard/rl-onprem-vpn.pub
        chmod 600 ~/.config/wireguard/rl-onprem-vpn.key
        cat ~/.config/wireguard/rl-onprem-vpn.pub
        ```

        **Expected:** `Connection 'rl-onprem-vpn' (<uuid>) successfully deleted.`, then the new public key, 44 characters ending in `=`: it is not secret, and goes to the router in the next step.
    2. **The tunnel and the peer on the new router,** from a computer plugged into the server network's switch, signed in at `https://10.10.0.1` with the new router's admin login: **VPN → Site-to-Site VPN**, then **Add**, with **WireGuard** as the type. The tunnel: **Name** `rl_onprem_vpn`, **Status** Enabled, **Interface** **WAN1** (if the screen shows it), **Listen on Port** (or **Port**) `51820`, **Local IP Address** `10.10.99.1`, and the router's own **Private Key** and **Public Key** left as generated. The peer, in the same form: **Name** `rl_onprem_ws01`, **Public Key** the workstation's new public key from step 3.1, **Endpoint** and **Endpoint Port** empty, **Allowed Address** `10.10.99.2/32`, **Pre-Shared Key** (or **Preshared Key**) empty for now, **Persistent Keepalive** empty, **Status** Enabled. **Save** the peer, then **OK** on the tunnel's form. **Expected:** the tunnel `rl_onprem_vpn` listed, **Enabled**, with the peer `rl_onprem_ws01`. Note the tunnel's **Public Key** and the router's WAN address (**Status → System Status → System Status**), both public, for the next step.
    3. **Write the client profile and import it** on the workstation, with the router's public key and WAN address from step 3.2 in the first two lines; the private key is read from its file, never shown or typed:

        ```bash
        router_public_key='<the new router tunnel public key>'
        wan_address='<the new router WAN address>'
        (
          umask 077
          cat > ~/.config/wireguard/rl-onprem-vpn.conf <<EOF
        [Interface]
        PrivateKey = $(cat ~/.config/wireguard/rl-onprem-vpn.key)
        Address = 10.10.99.2/24

        [Peer]
        PublicKey = ${router_public_key}
        Endpoint = ${wan_address}:51820
        AllowedIPs = 10.10.0.0/24
        PersistentKeepalive = 25
        EOF
        )
        grep -v PrivateKey ~/.config/wireguard/rl-onprem-vpn.conf
        nmcli connection import type wireguard file ~/.config/wireguard/rl-onprem-vpn.conf
        nmcli connection modify rl-onprem-vpn connection.autoconnect no
        nmcli connection up rl-onprem-vpn
        ping -c 3 10.10.0.1
        rm ~/.config/wireguard/rl-onprem-vpn.*
        ```

        **Expected:** the profile without its key line, showing the router's public key and `Endpoint = <WAN address>:51820`; `Connection 'rl-onprem-vpn' (<uuid>) successfully added.`; a line starting `Connection successfully activated (D-Bus active path:`; three replies from `10.10.0.1`; and the key files deleted (NetworkManager keeps its own copy, readable only by root). If the ping gets no reply, run `sudo wg show` (a YubiKey touch, then the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`): no `latest handshake` line under the peer means the tunnel is not reaching the router's WAN address.
    4. **Add the preshared key,** generated on the workstation and pasted into the router through the tunnel, never typed or copied to another computer, with `tools/wireguard_psk.py` from the `russetleaf-docs` clone on `main`. Refresh `sudo` first, on its own, since it prompts: `sudo -v`, which asks for a YubiKey touch (the key blinks; no PIN), then the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`. **Expected:** the prompt returns with no message. Then check, read-only apart from the tunnel already up:

        ```bash
        r=~/GitHub/russetleaf-docs
        echo "clone: $(git -C "${r}" branch --show-current), tool: $([ -f "${r}/tools/wireguard_psk.py" ] && echo present || echo MISSING), local changes: $(git -C "${r}" status --porcelain tools/wireguard_psk.py | wc -l)"
        sudo wg show rl-onprem-vpn | grep -E '^peer|latest handshake|preshared key' | sed -E 's/^peer: .*/peer: (the router)/'
        f="$(sudo grep -l '^ *name: "rl-onprem-vpn"$' /etc/netplan/*.yaml)"
        sudo stat -c '%U %a %n' ${f}
        echo "public keys: $(sudo grep -c '^ *public: ' ${f}), shared keys: $(sudo grep -c '^ *shared: ' ${f}), passthrough keys: $(sudo grep -c 'preshared-key' ${f})"
        sudo netplan get >/dev/null && echo "netplan reads the files"
        ```

        **Expected:** `clone: main, tool: present, local changes: 0`; `peer: (the router)` with a `latest handshake` line and no `preshared key` line; one netplan file `root 600 /etc/netplan/90-NM-<uuid>.yaml`; `public keys: 1, shared keys: 0, passthrough keys: 0`; `netplan reads the files`. If any differs, stop. Then generate the key, add it to the netplan file, and regenerate the profile:

        ```bash
        (umask 077; wg genpsk > /dev/shm/rl-onprem-vpn.psk)
        if sudo python3 -I ~/GitHub/russetleaf-docs/tools/wireguard_psk.py add; then
          p="$(nmcli -f NAME,FILENAME connection show | awk '$1 == "rl-onprem-vpn" {print $2}')"
          if sudo netplan generate && sudo nmcli connection reload && [ "$(sudo grep -c '^preshared-key=' "${p}")" = 1 ]; then
            echo "profile regenerated, preshared-key lines in the profile: 1"
            wl-copy -n < /dev/shm/rl-onprem-vpn.psk >/dev/null 2>&1 && echo "key on the clipboard"
          else
            echo "PROFILE NOT REGENERATED WITH THE KEY: run the fallback below"
          fi
        else
          shred -u /dev/shm/rl-onprem-vpn.psk && echo "REFUSED: key file shredded, nothing changed"
        fi
        ```

        **Expected:** `/etc/netplan/90-NM-<uuid>.yaml updated: the peer's shared key added`, `profile regenerated, preshared-key lines in the profile: 1`, and `key on the clipboard`; copy nothing else until the key is pasted. A refusal prints the tool's reason, then `REFUSED: key file shredded, nothing changed`: stop there. Then, with the tunnel still up, sign in at `https://10.10.0.1` from the workstation, open **VPN → Site-to-Site VPN**, **Edit** next to `rl_onprem_vpn`, **Edit** next to the peer `rl_onprem_ws01`, paste the key into **Pre-Shared Key** (or **Preshared Key**), then **Save** on the peer and **OK** on the tunnel's form. **Expected:** the peer saved with its key field filled; the page may stop answering as the tunnel loses its session. Then reconnect and check:

        ```bash
        wl-copy --clear && echo "clipboard cleared"
        nmcli connection down rl-onprem-vpn >/dev/null; nmcli connection up rl-onprem-vpn >/dev/null && echo "tunnel: up"
        ping -c 3 10.10.0.1 | tail -2
        sudo wg show rl-onprem-vpn | grep -E 'latest handshake|preshared key'
        shred -u /dev/shm/rl-onprem-vpn.psk && echo "key file shredded"
        ```

        **Expected:** `clipboard cleared`, `tunnel: up`, three packets received, `preshared key: (hidden)` with a `latest handshake` a few seconds ago, and `key file shredded`.

        **Fallback,** if there is no handshake: remove the key from both ends. From a computer plugged into the server network's switch, sign in at `https://10.10.0.1` and clear the peer's **Pre-Shared Key** (**Save**, then **OK**); then, on the workstation, after `sudo -v`:

        ```bash
        wl-copy --clear && echo "clipboard cleared"
        sudo python3 -I ~/GitHub/russetleaf-docs/tools/wireguard_psk.py remove
        sudo netplan generate && sudo nmcli connection reload && echo "profile regenerated"
        nmcli connection down rl-onprem-vpn >/dev/null; nmcli connection up rl-onprem-vpn >/dev/null && echo "tunnel: up"
        ping -c 3 10.10.0.1 | tail -2
        rm -f /dev/shm/rl-onprem-vpn.psk; [ -e /dev/shm/rl-onprem-vpn.psk ] && echo "KEY FILE LEFT" || echo "no key file left"
        ```

        **Expected:** `clipboard cleared`, the tool's line that the preshared key was removed, `profile regenerated`, `tunnel: up`, three packets received, and `no key file left`; then bring the failure to the session before trying again.

    **Expected,** at the end: with the tunnel up, `ping -c 3 10.10.0.1` answers, and `sudo wg show rl-onprem-vpn` shows `preshared key: (hidden)`.
4. **Archive its Bitwarden items** (`rl-onprem-rt01 - admin login` and any other `rl-onprem-rt01 - ...` item), as in Part 4, step 4, and delete the old configuration backups from the kit folders on Google Drive and OneDrive once the new router's backup is made. **Expected:** the items are under **Archive**, and each kit folder holds only the new router's backup.

### Part 6: Reset a YubiKey

1. **Remove the key from every account first,** with a second security key at hand, and check that every account still has a second key afterwards:
    - **Google Workspace:** in the Admin console, **Menu → Directory → Users**, the operator's account, **Security**, the **Passkeys & security keys** section; hover over the key's row, select **Remove**, then **Remove** again, and **Done**.
    - **The personal Google Account:** **Security & sign-in**, **Passkeys and security keys**; next to the key, **Edit**, then **Remove this key**.
    - **GitHub:** **Settings → Password and authentication**; in **Two-factor methods**, **Edit** next to **Security keys**, then the trash can icon next to the key; and **Settings → SSH and GPG keys**, **Delete** next to each SSH key of that YubiKey.
    - **GitLab:** **Edit profile → Access → Password and authentication**, the trash can icon next to the key in **WebAuthn devices**; and **Edit profile → Access → SSH keys**, **Remove**, then **Delete**, for each of its SSH keys.
    - **AWS root** (the management account's root user, Bitwarden item `AWS russetleaf-management - root login`): the account name at the top right, then **Security credentials** (and **Continue to Security credentials** if asked); in **Multi-factor authentication (MFA)**, select the key's device, then **Remove**, and **Remove** again. AWS emails the root address to confirm. AWS requires the remaining key to stay registered ([ADR 1056](../phase-1-russetleaf-dev/adr/1056-aws-root-mfa-two-security-keys.md)).
    - **The workstation:** its line in `/etc/u2f_mappings` (`sudo vim /etc/u2f_mappings`, asking for the workstation login password from `rl-onprem-ws01 - login`) and its SSH key handles in `~/.ssh` ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md)).

    **Expected:** each account lists one remaining security key (the other YubiKey), and a sign-in with it works.

2. **Reset each application** on the key, with it the only key inserted:

    ```bash
    ykman fido reset
    ykman oath reset
    ykman openpgp reset
    ykman piv reset
    ykman otp delete 1
    ykman otp delete 2
    ```

    `ykman fido reset` "wipes all FIDO credentials on the YubiKey, including FIDO U2F credentials, and removes the PIN code"; the reset "is triggered immediately after the YubiKey is inserted, and it requires that the YubiKey be touched", so follow what the screen asks, without delay, and touch the key. `ykman openpgp reset` "wipes all OpenPGP data, and sets all PINs to their default values" ("The attestation key and certificate are not reset"). `ykman otp delete` "Deletes the configuration for the YubiKey in the specified slot, 1 or 2"; a slot that holds nothing answers so. Each command asks for confirmation (none is given `--force`, "Confirm the action without prompting"). If `ykman piv reset` is not available in the installed `ykman` (Yubico notes it is not in version 5.4.0), record that and skip it: the project stores nothing in PIV. **Expected:** each command confirms its reset or deletion.

3. **Remove the key's PIN** from the `YubiKeys - PINs` item in Bitwarden, and update [ADR 1056](../phase-1-russetleaf-dev/adr/1056-aws-root-mfa-two-security-keys.md)'s key names if a replacement takes a new name. Then **check the item** ([check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item)): search for `YubiKeys - PINs`; exactly one item is found, without the retired key's PIN, and the remaining key's PIN, read from the item, unlocks it (`ykman fido info` asks nothing; a FIDO2 sign-in that asks for the PIN accepts it). **Expected:** the item holds only the remaining key's PIN, and it works.

### Part 7: Destroy

For a drive that cannot be purged (Part 3), a failed drive that no longer accepts commands, a SATA drive until the operator answers decision 3, and every USB stick and memory card (whose controllers give no erase command whose result can be checked). NIST SP 800-88 Rev. 2 lists disintegrate, incinerate, melt, pulverize and shred as the techniques "commonly associated with the destroy sanitization method", and says "Pulverize and shred techniques for ISM should be avoided for anything but the lowest security categories of data" (section 3.1.3); it also warns that bending, cutting or drilling a hole "may only partly damage" the media. The project's drives hold internal and secret information, so:

1. **Take it to an electronics recycler that destroys drives by disintegration, incineration or melting** (not shredding or pulverizing), and that issues a **certificate of sanitization** (NIST section 4.6 and its sample form in Appendix C) with the drive's manufacturer, model and serial number, the method (Destroy), the technique, the equipment used and the person who verified it (NIST section 4.5.1 verifies destruction by "inspecting the remnants of a destruction technique and identifying the equipment used with it"). Which recycler is chosen is pending the operator's decision 4 (the warning above). **Expected:** a certificate naming the drive's serial number, the technique and the equipment.
2. **Keep the certificate with the record.**

### Part 8: Record the disposal

1. **Record it** in the plan's [decision log](../phase-1-russetleaf-dev/plan.md#decision-log), with the fields of the sample certificate of sanitization in NIST SP 800-88 Rev. 2, Appendix C, and section 4.6:
    - the date, the device, its make, model and serial number;
    - the **media source** (the device it came from, such as `rl-onprem-cp02`);
    - the **classification** of what it held (internal or secret, [security policy](../security/policy.md#information-classification));
    - the method for each drive (purge or destroy), the technique and the tool with its version (Part 3's command, or destruction with the certificate from the recycler);
    - the **verification** (Part 3, step 5, or the certificate) and the **validation** (who checked the record and when);
    - the **destination**: internal reuse, external reuse, recycling facility, manufacturer, or other;
    - who did it.

    **Expected:** the decision-log row holds every field above.

2. **Update the inventories:** the hardware table in the [design](../phase-1-russetleaf-dev/design.md#on-premises-hardware), the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md#what-exists-and-where-its-copies-are), and the [server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md), through a pull request. **Expected:** no document lists the device as in use.

## Escalation

- **The Talos reset fails, or the node no longer responds:** the node cannot leave etcd by itself. Find its member ID with `talosctl --nodes <other-node-ip> etcd members`, remove it with `talosctl --nodes <other-node-ip> etcd remove-member <member-id>` (Sidero Labs: "Use this command only if you want to remove a member which is in broken state"), delete its Node object, then purge its drive (Part 3) or destroy it (Part 7).
- **A SATA drive is left locked** with the temporary password (powered off between Part 3, step 4's two commands, or an erase that failed): remove the password, then start step 4 again:

    ```bash
    sudo hdparm --user-master u --security-disable rl-erase /dev/sda
    ```

    (`hdparm`: "Disable drive locking, using password PWD".) **Expected:** `sudo hdparm -I /dev/sda` shows **not enabled** and **not locked**.

- **The device was lost or stolen instead:** this runbook does not apply; treat it as an incident, and replace every credential the device held ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md); the [break-glass kit compromise runbook](break-glass-kit-compromise.md) for a YubiKey).

## Related

- `docs/runbooks/replace-node.md` in `russetleaf-gitops` (planned, step 7.11): a node that is reset and rejoins the cluster
- [Risk register](../security/risk-register.md) (R12, the site's equipment stolen or damaged) and the [statement of applicability](../security/controls-matrix.md) (7.10, 7.14)
- [Runbook index](../runbooks.md)

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitHub: ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request) (**Squash and merge**, **Confirm squash and merge**) and ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) (the device flow, `https://github.com/login/device`); GitHub CLI: ["gh auth login"](https://cli.github.com/manual/gh_auth_login) (`--web`, the minimum scopes) and ["gh auth logout"](https://cli.github.com/manual/gh_auth_logout) (revocation by default, `--no-revoke`), as the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#references) cites them, checked 2026-12-30; GitHub: the device flow's `expires_in` ("The default is 900 seconds or 15 minutes.") in ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps), ["Reviewing your authorized OAuth apps"](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps) (the horizontal kebab icon, then **Revoke**; no confirmation dialog named) and the comment's **Show options** menu, **Edit** and **Update comment** in ["Managing disruptive comments"](https://docs.github.com/en/communities/moderating-comments-and-conversations/managing-disruptive-comments); GitHub CLI: ["gh auth status"](https://cli.github.com/manual/gh_auth_status) (`--json hosts`, `--active`, `--hostname`) and its source, [`pkg/cmd/auth/status/status.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/auth/status/status.go) (the `hosts` object, keyed by host, each account with `login` and `active`), checked 2026-12-31; `gh api` with the `Accept: application/vnd.github.raw+json` header and `gh pr create --body-file -` are not yet checked (the verifier reads them before this runbook is used)
- NIST: ["Guidelines for Media Sanitization (SP 800-88 Rev. 2)"](https://csrc.nist.gov/pubs/sp/800/88/r2/final) and its [PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-88r2.pdf), September 2025 (the glossary's Clear, Purge, Destroy and cryptographic erase; sections 3.1.2, 3.1.3, 4.5.1 and 4.6; Appendix C, the sample certificate of sanitization), checked 2026-12-28
- Sidero Labs: ["Resetting a machine"](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/lifecycle-management/resetting-a-machine), ["Scaling down"](https://docs.siderolabs.com/talos/v1.14/deploy-and-manage-workloads/scaling-down) and the [CLI reference](https://docs.siderolabs.com/talos/v1.14/reference/cli) (`reset`, `etcd members`, `etcd remove-member`), checked 2026-12-28
- nvme-cli: ["nvme-sanitize"](https://raw.githubusercontent.com/linux-nvme/nvme-cli/v2.8/Documentation/nvme-sanitize.txt) (v2.8, Ubuntu 24.04's version), ["nvme-sanitize-log"](https://manpages.ubuntu.com/manpages/noble/man1/nvme-sanitize-log.1.html) (Ubuntu 24.04) and ["nvme-format"](https://raw.githubusercontent.com/linux-nvme/nvme-cli/master/Documentation/nvme-format.txt), checked 2026-12-28
- `hdparm`: ["hdparm(8)"](https://man7.org/linux/man-pages/man8/hdparm.8.html) (`--security-set-pass`, `--security-erase`, `--security-erase-enhanced`, `--security-disable`, `--user-master`), checked 2026-12-28; the Linux kernel ATA wiki (archived): ["ATA Secure Erase"](https://archive.kernel.org/oldwiki/ata.wiki.kernel.org/index.php/ATA_Secure_Erase.html) (the `hdparm -I` security lines, the frozen state and suspend, the USB warning, and the password cleared after the erase), checked 2026-12-28; the `hdparm` 9.65 source, ["identify.c"](https://sources.debian.org/data/main/h/hdparm/9.65%2Bds-1/identify.c) (the `hdparm -I` line `SANITIZE feature set`), checked 2026-12-28
- util-linux: ["lsblk(8)"](https://man7.org/linux/man-pages/man8/lsblk.8.html), ["blkid(8)"](https://man7.org/linux/man-pages/man8/blkid.8.html) and ["blockdev(8)"](https://man7.org/linux/man-pages/man8/blockdev.8.html), checked 2026-12-28
- Ubuntu: ["Try Ubuntu Desktop"](https://ubuntu.com/desktop/docs/en/24.04/tutorial/try-ubuntu-desktop/), checked 2026-12-28
- Yubico: ["FIDO commands"](https://docs.yubico.com/software/yubikey/tools/ykman/FIDO_Commands.html), ["OATH commands"](https://docs.yubico.com/software/yubikey/tools/ykman/OATH_Commands.html), ["OpenPGP commands"](https://docs.yubico.com/software/yubikey/tools/ykman/OpenPGP_Commands.html), ["PIV commands"](https://docs.yubico.com/software/yubikey/tools/ykman/PIV_Commands.html) and ["OTP commands"](https://docs.yubico.com/software/yubikey/tools/ykman/OTP_Commands.html), checked 2026-12-28
- Bitwarden: ["Manage devices"](https://bitwarden.com/help/manage-devices/) and ["Keep your vault tidy with item archiving"](https://bitwarden.com/blog/keep-your-vault-tidy-with-item-archiving/), checked 2026-12-28; ["Security FAQs"](https://bitwarden.com/help/security-faqs/) ("deauthorize sessions from the Account settings page of your web vault to force logout on all devices"), checked 2026-12-29
- TP-Link: ["ER605 User Guide"](https://static.tp-link.com/upload/manual/2024/202407/20240724/1910013755_ER605(UN)_UG.pdf) (revision 2.20.0, 2024: System Tools, Management and Time Settings), checked 2026-12-01; the ["System Tools" configuration guide](https://www.tp-link.com/us/configuration-guides/system_tools) (**Factory Default Restore**, **Factory Restore**; its model list does not include the ER605), checked 2026-12-28
- NIST: ["800-53-Rev5-to-ISO 27001-2022 Informative Reference Details"](https://csrc.nist.gov/projects/olir/informative-reference-catalog/details?referenceId=155) and its [crosswalk spreadsheet](https://csrc.nist.gov/csrc/media/Projects/olir/documents/submissions/sp800-53r5-to-iso-27001-mapping-2022-OLIR-2023-10-12-UPDATED.xlsx) (the free NIST mapping of SP 800-53 Rev. 5 to ISO/IEC 27001:2022, version 1.0.0; Annex A control 7.14 by number; ISO/IEC 27001 itself is sold and was not read), checked 2026-12-27
