# Runbook: upgrade Talos and Kubernetes

- **Alert:** none (a planned procedure, run in a maintenance window)
- **Severity:** not applicable; a failed upgrade becomes an incident (SEV2, or SEV1 if the site is down)
- **Components:** Talos on `rl-onprem-cp01`, `rl-onprem-cp02` and `rl-onprem-cp03`, etcd, Kubernetes, `russetleaf-infra/envs/onprem`
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md), [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md), [ADR 1015](../phase-1-russetleaf-dev/adr/1015-process-allow-listing.md)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md) and the "Upgrading Talos" section of `envs/onprem/README.md` on `russetleaf-infra`'s step 6.1 branch (`step-6.1-talos-window`, verified on 2026-12-27, not yet merged), and not yet followed. A verifier checks every command against Sidero Labs' documentation before the operator follows it, and the first Talos patch upgrade after step 7.8 follows this runbook and adds anything it missed; until then the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

> [!IMPORTANT]
> **Pending the operator's decision** (decision 1 of the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md#decisions)): where the local rehearsal of an upgrade, and the `talosctl rollback` drill, run. Talos does not upgrade in containers (Sidero Labs: "For example `upgrade`, `reset`, and similar APIs don't apply in container mode."), so the Talos-in-Docker cluster the plan names cannot rehearse it. Part 2 is left without a location until the decision is recorded.

## Summary

Use this runbook for every Talos or Kubernetes upgrade of `rl-onprem`: Talos patches monthly, Kubernetes minor versions quarterly ([design, update strategy](../phase-1-russetleaf-dev/design.md#update-strategy)), each in a maintenance window ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)). The order:

1. **Part 1:** the cluster's health, then an etcd snapshot and an on-demand MariaDB backup.
2. **Part 2:** the local rehearsal (location pending).
3. **Part 3:** the new machine configs applied with OpenTofu (`envs/onprem`), which changes nothing on the nodes until each one is upgraded.
4. **Part 4:** Talos upgraded one node at a time, `rl-onprem-cp02`, `rl-onprem-cp01`, then `rl-onprem-cp03`, each checked before the next.
5. **Part 5:** Kubernetes upgraded with `talosctl upgrade-k8s`, only if its version changes.
6. **Part 6:** the kube-bench run (step 7.2) and the record.

A Talos upgrade does not change the Kubernetes version. Sidero Labs' upgrade guide sets the order of versions: "the recommended upgrade path is to always upgrade to the latest patch release of all intermediate minor releases". The **stop conditions** are in [When to stop](#when-to-stop): a node that does not come back healthy goes to `rollback-talos.md` (planned, step 7.8), a failed Kubernetes upgrade to `rollback-kubernetes.md` (planned, step 7.8), a lost etcd quorum to `etcd-recovery.md` (planned, step 7.10).

The commands run from the workstation, in a terminal in `~/GitHub/russetleaf-infra/envs/onprem` on the branch with the new version, with the WireGuard tunnel up and the operator's talosconfig and kubeconfig.

## Symptoms

Not applicable: a planned procedure. Renovate's `Talos` group pull request in `russetleaf-infra` (which raises `talos_version` in `locals.tf` and `talosctl` in `.mise.toml` together, and never merges by itself) starts it.

## Impact

Each node restarts once, so for a few minutes the cluster runs on two nodes: etcd keeps its quorum, MariaDB fails over if its primary's node restarts, and the site stays up. Talos "will refuse to upgrade a control plane node if that upgrade would cause a loss of quorum for etcd".

## Checks

### Part 1: Health and backups

1. **The tunnel, the branch and the cluster's health,** read-only:

    ```bash
    nmcli connection up rl-onprem-vpn
    git -C ~/GitHub/russetleaf-infra branch --show-current
    kubectl get nodes
    talosctl -n 10.10.0.11,10.10.0.12,10.10.0.13 -e 10.10.0.12 etcd status
    kubectl -n argocd get applications -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status
    for n in 11 12 13; do talosctl -n 10.10.0.$n -e 10.10.0.$n version | grep -E 'Tag:'; done
    ```

    **Expected:** `Connection successfully activated` (or already active); the branch with the new version; three nodes `Ready`; three etcd members with one leader and no errors; every Application `Synced` and `Healthy`; each node's client and server `Tag:` lines, the server's showing the running version (such as `v1.14.8`). Anything else: stop, and fix it before the window.

2. **An etcd snapshot,** kept on the workstation (until step 2.5's job replaces it):

    ```bash
    install -d -m 700 ~/.local/state/russetleaf/etcd
    talosctl -n 10.10.0.11 -e 10.10.0.11 etcd snapshot ~/.local/state/russetleaf/etcd/rl-onprem-etcd-$(date -u +%Y%m%dT%H%M%SZ).snapshot
    chmod 600 ~/.local/state/russetleaf/etcd/*.snapshot
    ls -l ~/.local/state/russetleaf/etcd/ | tail -2
    ```

    **Expected:** `etcd snapshot saved to ...` with its size, and the newest file, mode `-rw-------`, a few tens of megabytes.

3. **An on-demand MariaDB backup:**

    ```bash
    job="wordpress-6h-manual-$(date -u +%Y%m%d%H%M)"
    kubectl -n wordpress create job --from=cronjob/wordpress-6h "${job}"
    kubectl -n wordpress wait "job/${job}" --for=condition=Complete --timeout=600s
    ```

    **Expected:** `job.batch/wordpress-6h-manual-<time> created`, then `condition met`.

### Part 2: The local rehearsal

**Pending the operator's decision** (see the note at the top): the upgrade from the running version to the new one, and a `talosctl rollback`, rehearsed on a local cluster before the window. Until the decision is recorded, this part has no location and no commands; Sidero Labs documents a QEMU cluster as its local platform that runs a full Talos install.

## Likely causes

Not applicable. For the failures an upgrade can meet, see [When to stop](#when-to-stop).

## Fixes

The upgrade itself.

### Part 3: Apply the new machine configs

1. **Sign in to AWS.** First check whether the sessions are open, changing nothing:

    ```bash
    for p in rl-shared-admin rl-onprem-admin; do aws sts get-caller-identity --profile "${p}" --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'; done
    ```

    **Expected:** two `assumed-role/AWSReservedSSO_admin_` lines. If either fails, sign in with the next block, on its own and not logged: the AWS access portal, `https://russetleaf.awsapps.com/start`, asks for the IAM Identity Center user's name and password from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a touch of the primary YubiKey, and its FIDO2 PIN from `YubiKeys - PINs` if the browser asks:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    **Expected:** `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

2. **Enter the folder,** where direnv reads the state passphrase from Secrets Manager with `rl-shared-admin` (no prompt):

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

    **Expected:** no output. Then the provider credentials, in a block copied on its own and not logged, since its exports must last in the terminal:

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

    **Expected:** no output.

3. **Validate, plan and check.** The configs are rendered and validated in memory, then the plan's JSON is checked and deleted at once, since it holds sensitive values in clear:

    First a saved plan limited to the schematic and the configs' data, checked like any plan:

    ```bash
    tofu init -no-color >/dev/null && echo "init ok"
    tofu plan -no-color -target=talos_image_factory_schematic.this -target=data.talos_machine_configuration.node -out=render.tfplan 2>&1 | grep -E '^Plan:|^No changes|Error'
    tofu show -no-color -plan=render.tfplan > /dev/shm/rl-render-plan.txt
    tofu show -json -plan=render.tfplan > /dev/shm/rl-render-plan.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/rl-render-plan.json; rm -f /dev/shm/rl-render-plan.json
    ```

    **Expected:** `init ok`; a `Plan:` line that creates at most the schematic (Image Factory returns the same one for the same extensions) and changes nothing else; `0 problem(s)`. Read it, `less /dev/shm/rl-render-plan.txt`, then apply the saved plan:

    ```bash
    tofu apply -no-color render.tfplan 2>&1 | grep -E '^Apply complete|Error'
    rm -f render.tfplan /dev/shm/rl-render-plan.txt
    ```

    **Expected:** an `Apply complete!` line with the plan's counts. Then validate the configs and make the full plan:

    ```bash
    configs_dir="$(mktemp -d -p /dev/shm)"
    tofu output -json machine_configs > "${configs_dir}/all.json"
    for n in rl-onprem-cp01 rl-onprem-cp02 rl-onprem-cp03; do
      jq -r --arg n "${n}" '.[$n]' "${configs_dir}/all.json" > "${configs_dir}/${n}.yaml"
      talosctl validate --config "${configs_dir}/${n}.yaml" --mode metal --strict
    done
    shred -u "${configs_dir}"/* && rmdir "${configs_dir}"
    tofu plan -no-color -out=upgrade.tfplan 2>&1 | grep -E '^Plan:|^No changes|Error'
    tofu show -no-color -plan=upgrade.tfplan > /dev/shm/rl-upgrade-plan.txt
    tofu show -json -plan=upgrade.tfplan > /dev/shm/rl-upgrade-plan.json
    AWS_PROFILE=rl-onprem-admin python3 ../../tools/check_plan.py /dev/shm/rl-upgrade-plan.json; rm -f /dev/shm/rl-upgrade-plan.json
    ```

    **Expected:** three lines `... is valid for metal mode`; a `Plan:` line that changes the three `talos_machine_configuration_apply` resources (and the schematic, if it changed) and never replaces `talos_machine_secrets`; `0 problem(s)`. Read the plan, `less /dev/shm/rl-upgrade-plan.txt`: the installer image's new version, and nothing the branch does not change.

4. **Apply,** save the installer image, and delete the plan:

    ```bash
    tofu apply -no-color upgrade.tfplan 2>&1 | grep -E '^Apply complete|Error'
    tofu output -raw installer_image > ~/.local/state/russetleaf/talos-installer-image.txt
    cat ~/.local/state/russetleaf/talos-installer-image.txt; echo
    rm -f upgrade.tfplan /dev/shm/rl-upgrade-plan.txt
    ```

    **Expected:** `Apply complete!` with the plan's counts (Talos applies the new configs without a reboot); then `factory.talos.dev/metal-installer-secureboot/<64 hexadecimal characters>:v<new version>`.

5. **Lock Bitwarden and clear the variables,** in a block of its own, not logged:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw lock; unset BW_SESSION CLOUDFLARE_API_TOKEN TF_VAR_cloudflare_account_id TF_VAR_cloudflare_zone_id TF_VAR_operator_email TF_VAR_google_oauth_client_id TF_VAR_google_oauth_client_secret TF_VAR_slack_onprem_alerts_webhook_url
    ```

    **Expected:** `Your vault is locked.`

### Part 4: Upgrade Talos, one node at a time

The upgrade runs with `talosctl` at the version the cluster runs, not the branch's new pin: "We recommend using the version that matches the current running version of the cluster". `talosctl` 1.14 cordons and drains the node from the client (`--drain`, on by default: "drain the Kubernetes node before rebooting (cordon + evict pods)") and makes it schedulable again when it exits, so an interrupted run can leave the node cordoned, while Sidero Labs' upgrade page says the node "cordons itself in Kubernetes". With Secure Boot, the node installs the image in its other boot slot and restarts through the firmware.

Repeat steps 1 to 3 for each node, in this order: `rl-onprem-cp02` (`10.10.0.12`), `rl-onprem-cp01` (`10.10.0.11`), `rl-onprem-cp03` (`10.10.0.13`).

1. **Enter the node** at the prompt, in a block of its own, not logged; the prompt is `Node address (10.10.0.12, then 10.10.0.11, then 10.10.0.13):`:

    ```bash
    read -r -p 'Node address (10.10.0.12, then 10.10.0.11, then 10.10.0.13): ' ip && printf '%s\n' "${ip}" >/dev/shm/rl-upgrade-node
    ```

    **Expected:** no output.

2. **Upgrade it,** after checking that the saved image is the Secure Boot installer (an empty `--image` installs the plain installer):

    ```bash
    ip="$(cat /dev/shm/rl-upgrade-node 2>/dev/null)"
    running="$(talosctl -n "${ip}" -e "${ip}" version | awk '/Server:/ { s = 1 } s && /Tag:/ { print $2; exit }')"
    echo "node ${ip} runs ${running:-UNKNOWN}"
    if [[ "${ip}" =~ ^10\.10\.0\.1[123]$ && "${running}" =~ ^v[0-9.]+$ ]] && grep -qE '^factory\.talos\.dev/metal-installer-secureboot/[0-9a-f]{64}:v[0-9.]+$' ~/.local/state/russetleaf/talos-installer-image.txt; then
      mise exec "talosctl@${running#v}" -- talosctl -n "${ip}" -e "${ip}" upgrade --image "$(cat ~/.local/state/russetleaf/talos-installer-image.txt)" --wait
    else
      echo "NODE, RUNNING VERSION OR INSTALLER IMAGE MISSING: not upgraded"
    fi
    ```

    **Expected:** the node's running version; the upgrade's progress, ending with the node back and `post check passed`. Ten to fifteen minutes per node.

3. **Check the node** before the next one:

    ```bash
    ip="$(cat /dev/shm/rl-upgrade-node 2>/dev/null)"
    node="$(kubectl get nodes -o jsonpath="{range .items[?(@.status.addresses[0].address=='${ip}')]}{.metadata.name}{end}")"
    echo "== ${node} (${ip})"
    talosctl -n "${ip}" -e "${ip}" version | grep -E 'Tag:'
    kubectl get node "${node}"
    talosctl -n 10.10.0.11,10.10.0.12,10.10.0.13 -e "${ip}" etcd status
    talosctl -n "${ip}" -e "${ip}" get securitystate
    talosctl -n "${ip}" -e "${ip}" get pcrlockstatus
    talosctl -n "${ip}" -e "${ip}" service cri
    talosctl -n "${ip}" -e "${ip}" get volumestatus
    talosctl -n "${ip}" -e "${ip}" read /proc/cmdline | tr ' ' '\n' | grep -E '^(security|selinux)='
    kubectl --server https://10.10.0.10:6443 get --raw /readyz; echo
    kubectl -n kube-system get daemonset cilium
    kubectl -n kube-system get pdb coredns
    kubectl -n wordpress get mariadb mariadb -o jsonpath='{.status.replication}' | jq -c
    curl -sS -o /dev/null -w '%{http_code}\n' https://russetleaf.dev/
    ```

    **Expected:** the node's name; the server `Tag:` at the new version; the node `Ready`, without `SchedulingDisabled`; three etcd members with one leader; `SECUREBOOT` `true`; one `pcrlockstatus` resource (from v1.14.9 on; this resource and its output are to be confirmed at the first drill, and until then `securitystate` above is the check that counts); `cri` `Running` and healthy; every volume `ready`; `security=apparmor` and `selinux=0`; `ok` from the virtual IP; Cilium's DaemonSet with three pods ready; once CoreDNS is the project's own (step 4.5), its budget with `ALLOWED DISRUPTIONS` `1` and three pods `Ready`; both MariaDB members replicating (`slaveIORunning` and `slaveSQLRunning` `true`); `200`. If the node shows `SchedulingDisabled`, `kubectl uncordon <node>`, then check again. Anything else failing: stop ([When to stop](#when-to-stop)). Only then the next node, from step 1.

After the third node: `rm -f /dev/shm/rl-upgrade-node`.

### Part 5: Upgrade Kubernetes (only if its version changes)

Only to a version in the new Talos version's support matrix, and after every node runs the new Talos version.

1. **Enter the new Kubernetes version** at the prompt, in a block of its own, not logged; the prompt is `New Kubernetes version (such as 1.37.1):`:

    ```bash
    read -r -p 'New Kubernetes version (such as 1.37.1): ' k && printf '%s\n' "${k}" >/dev/shm/rl-upgrade-k8s
    ```

    **Expected:** no output.

2. **A dry run first,** which must prune nothing; its output holds the full objects, Secrets included, so it stays in memory and is never printed:

    ```bash
    k="$(cat /dev/shm/rl-upgrade-k8s 2>/dev/null)"
    [[ "${k}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "version: ${k:-NONE}, not in the form 1.37.1"; false; } &&
      talosctl -n 10.10.0.13 -e 10.10.0.13 upgrade-k8s --to "${k}" --dry-run > /dev/shm/upgrade-k8s-dry-run.txt 2>&1
    grep -c '< Pruned' /dev/shm/upgrade-k8s-dry-run.txt
    shred -u /dev/shm/upgrade-k8s-dry-run.txt && echo "dry run deleted"
    ```

    **Expected:** `0`, then `dry run deleted`. The `< Pruned` marker is taken from the project's hand-over procedure (`envs/onprem/README.md`), not from Sidero Labs' documentation, and is to be confirmed at the first drill against a dry run that does prune something. A larger count means objects handed over to Argo CD are still in Talos's inventory, and the upgrade would delete them: stop, and follow "Handing Cilium and Argo CD over to Argo CD" in `envs/onprem/README.md` first.

3. **Upgrade:**

    ```bash
    k="$(cat /dev/shm/rl-upgrade-k8s 2>/dev/null)"
    talosctl -n 10.10.0.13 -e 10.10.0.13 upgrade-k8s --to "${k}"
    kubectl version
    kubectl get nodes
    kubectl -n argocd get applications -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status
    rm -f /dev/shm/rl-upgrade-k8s
    ```

    **Expected:** the upgrade's progress, with no object `Pruned`; the server version at the new version; three nodes `Ready` at the new kubelet version; every Application `Synced` and `Healthy`.

### Part 6: After the upgrade

1. **kube-bench** on each node, once step 7.2 has added it: the command is written in from step 7.2's runbook when that step is built. **Expected:** no new failures against the last run.
2. **The record:** the timings and anything this runbook missed go into the decision log and into this runbook, in a pull request (no command). **Expected:** a decision-log row with the date, the versions before and after, each node's upgrade time and anything that went wrong, and a pull request open for any correction to this runbook.

## When to stop

- **A node does not come back healthy** after its upgrade (any check in Part 4, step 3, failing): upgrade no other node, and roll the node back with `rollback-talos.md` (planned, step 7.8): `talosctl -n <address> -e <address> rollback`, which "will update the boot reference and reboot", then the same node checks.
- **etcd loses its quorum:** recover from the snapshot taken in Part 1 with `etcd-recovery.md` (planned, step 7.10).
- **Kubernetes misbehaves after Part 5:** a minor version cannot be downgraded, so `rollback-kubernetes.md` (planned, step 7.8) restores the Part 1 snapshot with `talosctl bootstrap --recover-from`.
- **The site is down:** declare an incident in `#rl-critical` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)).

## Escalation

Declare an incident in `#rl-critical` when a stop condition is met. Sidero Labs' documentation and its community channels are the vendor's support for Talos.

## Rehearsal

Every upgrade follows this runbook; the local rehearsal is Part 2 (location pending). The first Talos patch upgrade after step 7.8 is this runbook's first use, and anything it missed is added (the step 7.8 acceptance criteria); the runbook is then marked **Written** in the [runbook index](../runbooks.md).

## Related

- [Rollback strategy](../phase-1-russetleaf-dev/design.md#rollback-strategy), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) and the [runbook index](../runbooks.md)
- [CoreDNS rollback runbook](rollback-coredns.md) ("Draining nodes") and [Cilium rollback runbook](rollback-cilium.md)
- [Step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md), decision 1
- `russetleaf-infra`, `envs/onprem/README.md`: the root module, and the hand-over from Talos to Argo CD

## References

- Sidero Labs: ["Upgrading Talos Linux" (v1.14)](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/lifecycle-management/upgrading-talos) (the running `talosctl` version, the quorum check, the cordon, `talosctl rollback`), checked 2026-12-28 (the [step 7.8 spec](../specs/phase-1/7.8-rollback-runbooks-and-drills.md)'s facts)
- Sidero Labs: ["Docker" (v1.14)](https://docs.siderolabs.com/talos/v1.14/platform-specific-installations/local-platforms/docker) (no upgrade in container mode), checked 2026-12-28 (the step 7.8 spec's facts)
- Sidero Labs: ["Disaster recovery" (v1.14)](https://docs.siderolabs.com/talos/v1.14/build-and-extend-talos/cluster-operations-and-maintenance/disaster-recovery) (`bootstrap --recover-from`), checked 2026-12-28 (the step 7.8 spec's facts)
- Sidero Labs: [`talosctl` 1.14's `upgrade.go`](https://raw.githubusercontent.com/siderolabs/talos/release-1.14/cmd/talosctl/cmd/talos/upgrade.go) (`--drain`), checked 2026-12-28 (the step 7.8 spec)
