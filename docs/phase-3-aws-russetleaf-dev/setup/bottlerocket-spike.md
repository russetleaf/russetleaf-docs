# Setup guide: Bottlerocket spike

The procedure for the first task of Phase 3 [step 1.4](../plan.md#step-14-eks-cluster): a throwaway EKS cluster on Bottlerocket nodes, checked against the four pass criteria of the [step 1.4 spec](../../specs/phase-3/1.4-eks-cluster.md#tasks), plus the AVML memory check that step 5.1c needs, then destroyed in the same sitting. Decision 5 of the [step 0.2 spec](../../specs/phase-3/0.2-decisions.md#decisions) chose Bottlerocket for both node pools if this spike passes, and Amazon Linux 2023 if any criterion fails within the 3-hour time box.

The root module is `spikes/bottlerocket/` in `russetleaf-infra`: a VPC with one NAT gateway, the cluster `rl-use1` (Kubernetes 1.37), the managed node group `rl-use1-sys` (two `t3.medium` nodes on a pinned Bottlerocket release, with the kubelet settings of [ADR 1034](../../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md) in Bottlerocket's TOML settings), Cilium in chaining mode with WireGuard ([ADR 3003](../adr/3003-cilium-chaining-on-eks.md)) and Falco with the modern eBPF driver. Every resource is tagged `Spike=bottlerocket`, and the state is local and encrypted ([ADR 1054](../../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md)). Each part runs from start to end in one terminal; each block sets the variables it needs itself, except the blocks in Part 1 that set the OpenTofu variables and the folder for the rest of the session.

> [!NOTE]
> The commands in this guide are taken from the vendors' documentation, linked in [References](#references), and have not yet been carried out. AWS, Bottlerocket, Cilium, Falco and kube-bench change their tools and messages without notice, and their documentation can lag behind them. Before following a step, check the current documentation; where the output still differs, follow what the tool shows and fix this guide to match.

## Cost

Prices for US East (N. Virginia) (`us-east-1`), read on 2026-12-29 from AWS's price data behind each pricing page:

| Item | Rate | Per hour |
| --- | --- | --- |
| EKS cluster, standard support ([Amazon EKS pricing](https://aws.amazon.com/eks/pricing/)) | $0.10 per cluster-hour | $0.100 |
| Two `t3.medium` On-Demand nodes ([EC2 On-Demand pricing](https://aws.amazon.com/ec2/pricing/on-demand/)) | $0.0416 per instance-hour | $0.083 |
| One NAT gateway ([Amazon VPC pricing](https://aws.amazon.com/vpc/pricing/)) | $0.045 per hour | $0.045 |
| The NAT gateway's public IPv4 address ([Amazon VPC pricing](https://aws.amazon.com/vpc/pricing/)) | $0.005 per hour | $0.005 |
| 48 GiB of gp3 volumes, 24 GiB per node ([Amazon EBS pricing](https://aws.amazon.com/ebs/pricing/)) | $0.08 per GB-month | $0.005 |
| **Total while running** | | **about $0.24** |

NAT data processing adds $0.045 per GB: the images, the Bottlerocket host containers and the AVML download come to roughly 2 GB, about $0.09 once. A 3-hour spike costs about $0.80.

## Before starting

Have these ready:

- **The workstation** set up by `scripts/workstation/setup-ubuntu.sh`, with `jq`, the Bitwarden CLI, and `mise install` run in `russetleaf-infra` (OpenTofu, the AWS CLI and `kubectl`).
- **A clone of `russetleaf-infra`** at `~/GitHub/russetleaf-infra`, checked out at a commit that has `spikes/bottlerocket/`.
- **The AWS CLI profile** `rl-aws-admin` for the russetleaf-aws account and the `admin` permission set, generated as in Part 3 of the [AWS management account setup guide](../../phase-1-russetleaf-dev/setup/aws-management-account.md#part-3-workstation-profiles-for-every-account-step-20).
- **The vCPU quota** for On-Demand Standard instances in russetleaf-aws raised to 16 (Phase 3 step 0.1); the spike needs 4.
- **About 3 hours,** the spike's time box; the cluster costs about $0.24 an hour until Part 9 destroys it.

## Part 1: Sign in and prepare the folder

1. **Sign in to AWS:**

    ```bash
    aws sso login --sso-session russetleaf
    ```

    Expected: a browser opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (and its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it), then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button). The terminal prints `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

2. **Check the account, the branch, the quota, the Bottlerocket release, that nothing is left from an earlier run, and Bitwarden:**

    ```bash
    p=(--profile rl-aws-admin --region us-east-1)
    aws sts get-caller-identity "${p[@]}" --query Arn --output text
    git -C ~/GitHub/russetleaf-infra branch --show-current
    ls ~/GitHub/russetleaf-infra/spikes/bottlerocket/versions.tf
    aws service-quotas get-service-quota "${p[@]}" --service-code ec2 \
      --quota-code L-1216C47A --query Quota.Value --output text
    aws ssm get-parameter "${p[@]}" \
      --name /aws/service/bottlerocket/aws-k8s-1.37/x86_64/latest/image_version \
      --query Parameter.Value --output text
    aws eks list-clusters "${p[@]}" --query clusters --output text
    aws resourcegroupstaggingapi get-resources "${p[@]}" \
      --tag-filters Key=Spike,Values=bottlerocket \
      --query 'length(ResourceTagMappingList)' --output text
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    Expected: an ARN with `assumed-role/AWSReservedSSO_admin_` in the russetleaf-aws account; the branch that holds the spike; the path of `versions.tf`; `16.0` (at least `4.0`); `1.72.0-6924331` or a later release (Part 2 plans with whatever this prints, and Part 8 records it); no output from `list-clusters`; `0`; `Bitwarden unlocked`. If a cluster or a tagged resource is listed, an earlier run was not destroyed: run Part 9 before going on.

3. **Unlock Bitwarden, only if the last line printed `Bitwarden LOCKED`:**

    ```bash
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Expected: `bw unlock` asks for the Bitwarden master password, from memory, and returns to the prompt with nothing printed.

4. **Set the OpenTofu variables for this terminal.** This block is copied on its own and not logged: it sets variables with `$(...)` for the rest of the session, which a logged block, run in a child shell, would lose.

    ```bash
    export AWS_PROFILE=rl-aws-admin
    export TF_VAR_state_passphrase="$(bw get password 'OpenTofu russetleaf - state passphrase')"
    export TF_VAR_aws_account_id="$(aws sts get-caller-identity --query Account --output text)"
    export TF_VAR_organization_id="$(aws organizations describe-organization --query Organization.Id --output text)"
    export TF_VAR_public_access_cidrs="[\"$(curl -fsS https://checkip.amazonaws.com)/32\"]"
    export KUBECONFIG="${HOME}/.kube/rl-use1-spike"
    ```

    Expected: the prompt returns with nothing printed. The values stay in this terminal and are never shown: the main network's public address limits the cluster's public endpoint (the step 1.4 spec, "Endpoint"), and the account and Organization IDs stay out of the repository.

5. **Check that each variable is set, without showing its value:**

    ```bash
    env | grep -E '^(AWS_PROFILE|KUBECONFIG|TF_VAR_[a-z_]+)=' | cut -d= -f1 | sort
    ```

    Expected: six names, `AWS_PROFILE`, `KUBECONFIG`, `TF_VAR_aws_account_id`, `TF_VAR_organization_id`, `TF_VAR_public_access_cidrs` and `TF_VAR_state_passphrase`. If one is missing, repeat step 4.

6. **Go to the spike's folder and stay there, then trust its tool file and install the Cilium CLI.** The `cd` is copied on its own and not logged, so the terminal stays in the folder:

    ```bash
    cd ~/GitHub/russetleaf-infra/spikes/bottlerocket
    ```

    Expected: the prompt returns in `~/GitHub/russetleaf-infra/spikes/bottlerocket`. Then, in the same terminal:

    ```bash
    mise trust .mise.toml
    mise install
    ```

    Expected: `mise trust` reports the file trusted, and `mise install` installs `cilium-cli@0.20.3` (or reports it already installed). When the prompt returns, mise puts `cilium` on the path.

7. **Check the tools:**

    ```bash
    cilium version --client
    tofu version | head -1
    kubectl version --client | head -1
    ```

    Expected: `cilium-cli: v0.20.3`, an OpenTofu `v1.13` version, and a `kubectl` `v1.37` client.

## Part 2: Plan, check and apply

1. **Initialize and plan, with the release Part 1 found:**

    ```bash
    rel="$(aws ssm get-parameter --region us-east-1 \
      --name /aws/service/bottlerocket/aws-k8s-1.37/x86_64/latest/image_version \
      --query Parameter.Value --output text)"
    echo "Bottlerocket release: ${rel}"
    tofu init -input=false -no-color
    tofu plan -input=false -no-color -var "bottlerocket_release_version=${rel}" \
      -out=spike.tfplan 2>&1 | grep -E '^(Plan:|No changes|Error)'
    tofu show -no-color spike.tfplan > ~/.local/state/russetleaf/handoff/bottlerocket-spike-plan.txt
    ```

    Expected: the release; `OpenTofu has been successfully initialized!`; `Plan: 35 to add, 0 to change, 0 to destroy.` (the count may differ by one or two with the provider version). The plan's text is saved for the agent, who reads it, searches it for secrets first, confirms what it creates, and deletes it after Part 9; wait for the agent's reply before step 3.

2. **Check the plan with `tools/check_plan.py`:**

    ```bash
    tofu show -json -plan=spike.tfplan > /dev/shm/bottlerocket-spike-plan.json
    AWS_PROFILE=rl-aws-admin python3 ~/GitHub/russetleaf-infra/tools/check_plan.py /dev/shm/bottlerocket-spike-plan.json
    rm -f /dev/shm/bottlerocket-spike-plan.json
    ```

    Expected: `0 problem(s)`. The JSON holds sensitive values in clear, so it is written to memory and deleted at once. If the check reports a problem, stop here and tell the agent.

3. **Apply the saved plan,** once the agent has confirmed the plan's text and the check printed `0 problem(s)`:

    ```bash
    tofu apply -input=false -no-color spike.tfplan 2>&1 | grep -E '^(Apply complete|Error)'
    rm -f spike.tfplan
    tofu output -no-color
    ```

    Expected: after about 15 to 20 minutes, `Apply complete! Resources: 35 added, 0 changed, 0 destroyed.`, then the outputs: `cluster_name = "rl-use1"`, the add-on versions and `node_group_release_version`. A Slack alert for the VPC Block Public Access exclusion may arrive in `#rl-security`: the exclusion is expected ([ADR 1019](../../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md) alerts on every exclusion).

4. **Write the spike's kubeconfig:**

    ```bash
    aws eks update-kubeconfig --region us-east-1 --name rl-use1 \
      --alias rl-use1-spike --kubeconfig "${HOME}/.kube/rl-use1-spike"
    kubectl config current-context
    ```

    Expected: `Added new context rl-use1-spike to ...`, then `rl-use1-spike`.

## Part 3: Criterion 1, a Bottlerocket node

1. **Read the nodes and each kubelet's configuration:**

    ```bash
    kubectl get nodes -o wide
    for n in $(kubectl get nodes -o name); do
      kubectl get --raw "/api/v1/nodes/${n#node/}/proxy/configz" |
        jq -c '.kubeletconfig | {seccompDefault, podPidsLimit, evictionHard}'
    done
    ```

    Expected: two nodes, `STATUS` `Ready`, named by instance ID (`i-<17 hex characters>.ec2.internal`), `OS-IMAGE` `Bottlerocket OS 1.72.0 (aws-k8s-1.37)` (or the release Part 2 planned with); then, for each node, `{"seccompDefault":true,"podPidsLimit":4096,"evictionHard":{"imagefs.available":"15%","memory.available":"300Mi","nodefs.available":"10%","nodefs.inodesFree":"5%"}}`.

    **Pass** when every line matches. **Fail** when a node is not `Ready`, the OS image is not Bottlerocket, or a value differs.

## Part 4: Criterion 2, Falco's modern eBPF driver

1. **Check Falco's pods and the driver's messages:**

    ```bash
    kubectl -n falco get pods -o wide
    for fp in $(kubectl -n falco get pods -l app.kubernetes.io/name=falco -o name); do
      echo "== ${fp}"
      kubectl -n falco logs "${fp}" -c falco | grep -i -E 'modern|bpf|driver|error' | head -20
    done
    ```

    Expected: one `falco` pod per node, `2/2` `Running` (Falco and falcoctl's follower); in each pod's log, a line naming the modern BPF probe as the event source and no line with `error`. If the pods are in `CrashLoopBackOff` or the log shows a driver error, record the error's line, then go to step 3.

2. **Start a shell in a test pod and look for the alert.** First create the test pod:

    ```bash
    kubectl create namespace falco-shell-test
    kubectl apply -f manifests/falco-shell-test.yaml
    kubectl -n falco-shell-test wait --for=condition=Ready pod/falco-shell-test --timeout=120s
    ```

    Expected: `namespace/falco-shell-test created`, `pod/falco-shell-test created`, `pod/falco-shell-test condition met`.

    Then start the shell, in a block of its own, since `-it` attaches the terminal and would take any line pasted after it as its input:

    ```bash
    kubectl -n falco-shell-test exec -it falco-shell-test -- sh -c 'exit 0'
    ```

    Expected: the prompt returns with nothing printed. Then look for the alert and delete the test namespace:

    ```bash
    sleep 10
    node="$(kubectl -n falco-shell-test get pod falco-shell-test -o jsonpath='{.spec.nodeName}')"
    fp="$(kubectl -n falco get pods -l app.kubernetes.io/name=falco \
      --field-selector "spec.nodeName=${node}" -o name)"
    kubectl -n falco logs "${fp}" -c falco |
      grep 'A shell was spawned in a container with an attached terminal'
    kubectl delete namespace falco-shell-test
    ```

    Expected: at least one line with `Notice A shell was spawned in a container with an attached terminal`, with `process=sh` (the output of the "Terminal shell in container" rule); then the message that the test namespace is deleted.

    **Pass** when step 1 shows no driver error and this step shows the alert.

3. **Only if step 1 showed a driver error: one diagnostic retry without least privilege.** This learns whether the chart's four capabilities are the cause. Running Falco privileged on EKS departs from the Phase 1 [step 7.1 spec](../../specs/phase-1/7.1-falco.md), so the result goes to the operator as a decision brief; the criterion counts as failed until then. The change goes through a saved plan, the check and the apply, as Part 2 does. First plan it:

    ```bash
    rel="$(tofu output -raw node_group_release_version)"
    tofu plan -input=false -no-color -var "bottlerocket_release_version=${rel}" \
      -var falco_least_privileged=false -out=falco.tfplan 2>&1 | grep -E '^(Plan:|No changes|Error)'
    tofu show -no-color falco.tfplan > ~/.local/state/russetleaf/handoff/bottlerocket-spike-falco-plan.txt
    ```

    Expected: `Plan: 0 to add, 1 to change, 0 to destroy.` The plan's text is saved for the agent, who reads it, searches it for secrets first, confirms that the one change is Falco's `helm_release` with least privilege turned off, and deletes it afterwards; wait for the agent's reply before the apply below. Then check the plan with `tools/check_plan.py`:

    ```bash
    tofu show -json -plan=falco.tfplan > /dev/shm/bottlerocket-spike-falco-plan.json
    AWS_PROFILE=rl-aws-admin python3 ~/GitHub/russetleaf-infra/tools/check_plan.py /dev/shm/bottlerocket-spike-falco-plan.json
    rm -f /dev/shm/bottlerocket-spike-falco-plan.json
    ```

    Expected: `0 problem(s)`. The JSON holds sensitive values in clear, so it is written to memory and deleted at once. `check_plan.py` checks the resources a plan creates or updates, here the one `helm_release` update, so the agent's reading of the plan's text is the review of what the change does. If the check reports a problem, stop here and tell the agent, and delete the plan with `rm -f falco.tfplan`. Then, once the agent has confirmed the plan's text, apply the saved plan:

    ```bash
    tofu apply -input=false -no-color falco.tfplan 2>&1 | grep -E '^(Apply complete|Error)'
    rm -f falco.tfplan
    sleep 60
    kubectl -n falco get pods -o wide
    ```

    Expected: `Apply complete! Resources: 0 added, 1 changed, 0 destroyed.`, and the pods' state, which the agent records. Then repeat steps 1 and 2.

## Part 5: Criterion 3, kube-bench's EKS profile

1. **Run kube-bench's EKS Job on a node and save its report:**

    ```bash
    kubectl create namespace kube-bench
    kubectl apply -f manifests/kube-bench-job.yaml
    kubectl -n kube-bench wait --for=condition=complete job/kube-bench --timeout=300s ||
      kubectl -n kube-bench describe job kube-bench | tail -20
    kubectl -n kube-bench logs job/kube-bench > ~/.local/state/russetleaf/handoff/bottlerocket-spike-kube-bench.txt
    grep -E '^\[INFO\] 3 |^== Summary|checks (PASS|FAIL|WARN|INFO)' \
      ~/.local/state/russetleaf/handoff/bottlerocket-spike-kube-bench.txt
    kubectl delete namespace kube-bench
    ```

    Expected: `job.batch/kube-bench condition met`; then the worker-node section's heading, `[INFO] 3 Worker Node Security Configuration`, the heading of the benchmark `eks-1.5.0` that `manifests/kube-bench-job.yaml` passes with `--benchmark` (kube-bench's `cfg/` folder also holds `eks-1.7.0` and `eks-1.8.0`, which its platform table does not yet list; under `eks-1.8.0` the heading reads `[INFO] 3 Worker Nodes`), a `== Summary ... ==` heading for each target, and counts of `checks PASS`, `checks FAIL`, `checks WARN` and `checks INFO`; then `namespace "kube-bench" deleted`. The full report stays in the saved file, which the agent reads: each `[FAIL]` or `[WARN]` caused by Bottlerocket (a file or a service that does not exist there) is listed, with the reason, for step 2.5's accepted findings.

    **Pass** when the Job completes and the report has the worker-node section. **Fail** when the Job fails or the section is missing.

## Part 6: Criterion 4, Cilium in chaining mode

1. **Check Cilium's status and encryption:**

    ```bash
    cilium status --wait --wait-duration 5m
    cilium encrypt status
    for cp in $(kubectl -n kube-system get pods -l k8s-app=cilium -o name); do
      kubectl -n kube-system exec "${cp}" -c cilium-agent -- cilium-dbg status | grep Encryption
      kubectl -n kube-system exec "${cp}" -c cilium-agent -- ip -s link show cilium_wg0
    done
    ```

    Expected: `cilium status` shows `Cilium: OK`, `Operator: OK`, `Hubble Relay: OK` and `DaemonSet cilium Desired: 2, Ready: 2/2`; `cilium encrypt status` (a command of the Cilium CLI, `cilium-cli`, not of the agent's `cilium-dbg`) shows WireGuard encryption enabled; for each Cilium pod, `Encryption: Wireguard [cilium_wg0 (Pubkey: <...>, Port: 51871, Peers: 1)]` (Cilium's WireGuard page: the number of peers "should correspond to a number of nodes subtracted by one"), then the `cilium_wg0` interface with its `RX` and `TX` byte counters, which step 3 compares.

2. **Run the connectivity test:**

    ```bash
    cilium connectivity test 2>&1 | tail -25
    kubectl delete namespace cilium-test-1 --ignore-not-found
    ```

    Expected: after about 10 to 15 minutes, `✅ [cilium-test-1] All <n> tests (<m> actions) successful, <k> tests skipped, 0 scenarios skipped.`; the layer 7 tests may be skipped, since Cilium's chaining page lists layer 7 policy as limited with chaining. If a test fails, the lines above the summary name it; the agent records each failed test.

3. **Show WireGuard's traffic between the nodes** (for decision 9 of the step 1.4 spec, option A):

    ```bash
    for cp in $(kubectl -n kube-system get pods -l k8s-app=cilium -o name); do
      kubectl -n kube-system exec "${cp}" -c cilium-agent -- ip -s link show cilium_wg0
    done
    ```

    Expected: on each node, `RX` and `TX` byte counters on `cilium_wg0` well above those in step 1, since the connectivity test sent pod traffic between the nodes through the WireGuard interface.

    **Pass** when `cilium status` is green, the connectivity test reports no failed test, and encryption is enabled.

## Part 7: The AVML check (recorded, not a pass criterion)

Step 5.1c captures a node's memory with AVML from Bottlerocket's admin container, reached through the control container, which runs the SSM agent. This part checks whether Bottlerocket's kernel lockdown lets AVML read memory. It uses SSM Run Command (`AWS-RunShellScript`, run by the control container), so no Session Manager plugin is needed on the workstation. The capture is written to the node's data volume and deleted at once; only its size and the result are kept. The path of the data volume inside the admin container, `/.bottlerocket/rootfs/local`, is not documented by Bottlerocket: the admin container's page and the README name `/.bottlerocket/rootfs` as the host's root file system, but not its `local` folder, so step 2 prints the folder's free space before writing to it, and a missing folder is recorded as the result.

1. **Find a node and check that SSM sees it:**

    ```bash
    p=(--profile rl-aws-admin --region us-east-1)
    id="$(aws ec2 describe-instances "${p[@]}" \
      --filters Name=tag:eks:nodegroup-name,Values=rl-use1-sys Name=instance-state-name,Values=running \
      --query 'Reservations[0].Instances[0].InstanceId' --output text)"
    echo "node: ${id}"
    aws ssm describe-instance-information "${p[@]}" \
      --filters "Key=InstanceIds,Values=${id}" \
      --query 'InstanceInformationList[].[InstanceId,PingStatus,PlatformName]' --output text
    ```

    Expected: `node: i-<17 hex characters>`; then the same ID, `Online` and `Bottlerocket`.

2. **Enable the admin container, then run AVML in it:**

    ```bash
    p=(--profile rl-aws-admin --region us-east-1)
    id="$(aws ec2 describe-instances "${p[@]}" \
      --filters Name=tag:eks:nodegroup-name,Values=rl-use1-sys Name=instance-state-name,Values=running \
      --query 'Reservations[0].Instances[0].InstanceId' --output text)"
    admin="$(cat <<'EOF'
    set -u
    out=/.bottlerocket/rootfs/local/rl-avml-test
    mkdir -p "${out}"
    echo "kernel: $(uname -r)"
    echo "lockdown: $(cat /sys/kernel/security/lockdown 2>&1)"
    df -h /.bottlerocket/rootfs/local | tail -1
    cd /tmp
    curl -fsSL -o avml https://github.com/microsoft/avml/releases/download/v0.21.0/avml
    echo "e75597dcdcaaa8475fdc61643effb050f72aaa9cff677c7271386a9781bf4460  avml" | sha256sum -c
    chmod 0755 avml
    ./avml --compress "${out}/memory.lime"
    echo "avml exit: $?"
    ls -l "${out}" 2>&1
    rm -rf "${out}" /tmp/avml
    EOF
    )"
    b64="$(printf '%s\n' "${admin}" | base64 -w0)"
    remote="apiclient exec admin bash -c \"\$(echo ${b64} | base64 -d)\""
    params="$(jq -cn --arg c "${remote}" \
      '{commands: ["apiclient set host-containers.admin.enabled=true", "sleep 90", $c], executionTimeout: ["1800"]}')"
    cmd="$(aws ssm send-command "${p[@]}" --instance-ids "${id}" \
      --document-name AWS-RunShellScript --comment rl-use1-avml-test \
      --parameters "${params}" --query Command.CommandId --output text)"
    echo "command: ${cmd}"
    for _ in $(seq 1 180); do
      s="$(aws ssm get-command-invocation "${p[@]}" --command-id "${cmd}" \
        --instance-id "${id}" --query Status --output text 2>/dev/null)"
      case "${s}" in Success | Failed | Cancelled | TimedOut) break ;; esac
      sleep 10
    done
    echo "status: ${s}"
    aws ssm get-command-invocation "${p[@]}" --command-id "${cmd}" --instance-id "${id}" \
      --query '[StandardOutputContent,StandardErrorContent]' --output text
    ```

    Expected: `command: <ID>`, then, after a few minutes, `status: Success` and the admin container's output: `kernel: 6.<n>...`; `lockdown: none [integrity] confidentiality` or similar, with the active mode in brackets; the data volume's free space (about 18 GiB); `avml: OK` from `sha256sum`; `avml exit: 0`; and a `memory.lime` of roughly 1 to 4 GiB in the listing. The agent records the lockdown mode, the exit code of AVML and any error it printed.

    **Result:** AVML can read memory when the exit code is `0` and the file has a size of at least a few hundred MiB. If AVML fails (for example, `Operation not permitted` on `/proc/kcore`), the result goes to the operator before step 5.1c, as the step 1.4 spec says, since it bears on the forensics of [ADR 1045](../../phase-1-russetleaf-dev/adr/1045-container-forensics.md).

## Part 8: Record the result

1. **Tell the agent the spike's outcome** with the reply `next` (every **Expected** matched) or the lines that differed. The agent reads the saved plan and kube-bench report, and records in the Phase 3 plan's decision log, in one row: pass or fail for each criterion, the Bottlerocket release and add-on versions (from `tofu output`), whether WireGuard showed a peer, the AVML result with the lockdown mode, and the kube-bench checks for step 2.5. On a pass, steps 1.4 and 1.5 keep Bottlerocket; on a failure, the step 1.4 spec's fallback applies (Amazon Linux 2023 for both node pools).

## Part 9: Destroy and check that nothing is left

1. **Plan the destroy and save its text for review:**

    ```bash
    cd ~/GitHub/russetleaf-infra/spikes/bottlerocket
    tofu plan -destroy -input=false -no-color -out=destroy.tfplan 2>&1 | grep -E '^(Plan:|No changes|Error)'
    tofu show -no-color destroy.tfplan > ~/.local/state/russetleaf/handoff/bottlerocket-spike-destroy-plan.txt
    ```

    Expected: `Plan: 0 to add, 0 to change, 35 to destroy.` (the same count Part 2 added; on a retry after a partial destroy, the count of what is left). The plan passes no `bottlerocket_release_version`: a destroy plan does not use the release, and the variable's default is valid, whereas `tofu output -raw node_group_release_version` can fail on a retry once the node group is gone. The plan's text is saved for the agent, who reads it, searches it for secrets first, confirms that every resource is to be destroyed and none created, and deletes it after this part; wait for the agent's reply before step 3.

2. **Check the destroy plan with `tools/check_plan.py`:**

    ```bash
    cd ~/GitHub/russetleaf-infra/spikes/bottlerocket
    tofu show -json -plan=destroy.tfplan > /dev/shm/bottlerocket-spike-destroy-plan.json
    AWS_PROFILE=rl-aws-admin python3 ~/GitHub/russetleaf-infra/tools/check_plan.py /dev/shm/bottlerocket-spike-destroy-plan.json
    rm -f /dev/shm/bottlerocket-spike-destroy-plan.json
    ```

    Expected: `0 problem(s)`. The JSON holds sensitive values in clear, so it is written to memory and deleted at once. `check_plan.py` checks only the resources a plan creates or updates, so on a plan that only destroys, `0 problem(s)` holds by construction; the review that counts is the agent's reading of the plan's text in step 1. If the check reports a problem, stop here and tell the agent.

3. **Apply the saved destroy plan,** once the agent has confirmed the plan's text and the check printed `0 problem(s)`:

    ```bash
    cd ~/GitHub/russetleaf-infra/spikes/bottlerocket
    tofu apply -input=false -no-color destroy.tfplan 2>&1 | grep -E '^(Destroy complete|Apply complete|Error)'
    rm -f destroy.tfplan
    ```

    Expected: after about 15 minutes, `Apply complete! Resources: 0 added, 0 changed, 35 destroyed.` If the destroy stops with an error (a network interface still in use, for example), the saved plan is stale and cannot be applied again: run steps 1 to 3 again, which plan only what is left.

4. **Check that nothing is left:**

    ```bash
    p=(--profile rl-aws-admin --region us-east-1)
    aws eks list-clusters "${p[@]}" --query clusters --output text
    aws ec2 describe-instances "${p[@]}" --filters Name=tag:Spike,Values=bottlerocket \
      Name=instance-state-name,Values=pending,running,stopping,stopped \
      --query 'Reservations[].Instances[].InstanceId' --output text
    aws ec2 describe-nat-gateways "${p[@]}" --filter Name=tag:Spike,Values=bottlerocket \
      Name=state,Values=pending,available,deleting --query 'NatGateways[].NatGatewayId' --output text
    aws ec2 describe-addresses "${p[@]}" --filters Name=tag:Spike,Values=bottlerocket \
      --query 'Addresses[].AllocationId' --output text
    aws ec2 describe-volumes "${p[@]}" --filters Name=tag:Spike,Values=bottlerocket \
      --query 'Volumes[].VolumeId' --output text
    aws ec2 describe-vpcs "${p[@]}" --filters Name=tag:Spike,Values=bottlerocket \
      --query 'Vpcs[].VpcId' --output text
    for r in rl-aws-eks-cluster-test rl-aws-eks-node-test rl-aws-eks-vpc-cni-test; do
      aws iam get-role "${p[@]}" --role-name "${r}" 2>&1 | grep -o NoSuchEntity || echo "${r} LEFT"
    done
    tofu state list | wc -l
    ```

    Expected: no output from the six `describe` and `list` commands; `NoSuchEntity` three times; `0`. A NAT gateway may show as `deleting` for a few minutes; run the block again until it is gone.

5. **Remove the local files.** The state's backup file still holds the state from before the destroy:

    ```bash
    cd ~/GitHub/russetleaf-infra/spikes/bottlerocket
    rm -f terraform.tfstate terraform.tfstate.backup "${HOME}/.kube/rl-use1-spike"
    rm -rf .terraform
    ls terraform.tfstate terraform.tfstate.backup .terraform "${HOME}/.kube/rl-use1-spike"
    ```

    Expected: `ls` prints `ls: cannot access 'terraform.tfstate': No such file or directory`, and the same line for `terraform.tfstate.backup`, `.terraform` and the kubeconfig's full path. `git status` cannot show this, since the state files and `.terraform` are ignored by Git.

6. **Clear the variables in this terminal:**

    ```bash
    unset TF_VAR_state_passphrase TF_VAR_aws_account_id TF_VAR_organization_id TF_VAR_public_access_cidrs KUBECONFIG AWS_PROFILE
    ```

    Expected: the prompt returns with nothing printed.

## References

- AWS, [Create nodes with optimized Bottlerocket AMIs](https://docs.aws.amazon.com/eks/latest/userguide/eks-optimized-ami-bottlerocket.html): the control container "runs the AWS Systems Manager agent that you can use to run commands or start shell sessions"; the admin container is recommended "only for development and testing scenarios", checked 2026-12-29.
- AWS, [Retrieve recommended Bottlerocket AMI IDs](https://docs.aws.amazon.com/eks/latest/userguide/retrieve-ami-id-bottlerocket.html): the parameter path `/aws/service/bottlerocket/aws-k8s-<version>/<architecture>/latest/image_id`; the page shows `image_id` only, and this guide reads its sibling `image_version` for the node group's release, checked 2026-12-29.
- AWS, [Amazon EBS pricing](https://aws.amazon.com/ebs/pricing/): gp3 storage at $0.08 per GB-month in US East (N. Virginia), from the page's price data published 2026-12-29, checked 2026-12-29.
- Bottlerocket, [README](https://github.com/bottlerocket-os/bottlerocket/blob/develop/README.md), "Control container" and "Admin container": `apiclient set host-containers.admin.enabled=true`, `apiclient exec admin bash` and `enter-admin-container`, checked 2026-12-29.
- Bottlerocket, [host-containers settings](https://bottlerocket.dev/en/os/1.70.x/api/settings/host-containers/): `enabled`, "If `true` the container starts automatically at boot", and `superpowered`, which "effectively grants the container root access to the host", checked 2026-12-29.
- Bottlerocket, [admin container](https://github.com/bottlerocket-os/bottlerocket-admin-container): "The admin container is disabled by default in Bottlerocket.", checked 2026-12-29.
- Cilium 1.20, [WireGuard transparent encryption](https://docs.cilium.io/en/v1.20/security/network/encryption-wireguard/): `cilium-dbg status | grep Encryption`, with the sample `Encryption: Wireguard [cilium_wg0 (Pubkey: <..>, Port: 51871, Peers: 2)]`, checked 2026-12-29.
- Falco, the `falco` chart 9.2.2's [values](https://github.com/falcosecurity/charts/blob/falco-9.2.2/charts/falco/values.yaml) (`tty`, `driver.kind`, `driver.modernEbpf.leastPrivileged`) and the [default rules](https://github.com/falcosecurity/rules/blob/main/rules/falco_rules.yaml) ("Terminal shell in container", output "A shell was spawned in a container with an attached terminal"), checked 2026-12-29.
- kube-bench, [Running kube-bench](https://github.com/aquasecurity/kube-bench/blob/main/docs/running.md) (the EKS Job, `job-eks.yaml`, and its report in the pod's log) and its [platforms](https://github.com/aquasecurity/kube-bench/blob/main/docs/platforms.md) (`eks-1.0.1` to `eks-1.5.0`; the [`cfg/`](https://github.com/aquasecurity/kube-bench/tree/main/cfg) folder also holds `eks-1.7.0` and `eks-1.8.0`), at release v0.17.0, checked 2026-12-29.
- Microsoft, [AVML](https://github.com/microsoft/avml) release [v0.21.0](https://github.com/microsoft/avml/releases/tag/v0.21.0): the `avml` binary's SHA-256 digest `e75597dcdcaaa8475fdc61643effb050f72aaa9cff677c7271386a9781bf4460`; release v0.22.0 publishes no binaries, checked 2026-12-29.
