# Runbook: forensics drill on EKS

- **Alert:** none (a drill run during one aws.russetleaf.dev demo; it starts with a Falco alert the drill causes on purpose)
- **Severity:** none; the demo site keeps serving from a replacement pod, and one node is held and then cut off
- **Components:** a WordPress pod and the Karpenter node it runs on (Bottlerocket), the node role `rl-aws-karpenter-node`, the detached policy `rl-aws-node-ssm-incident`, the security group `rl-use1-isolation`, the `forensic-hold` workflow and the hold checks in `demo-down` and the safety net (`russetleaf-infra`), the toolkit image `rl-forensics`, the evidence bucket `rl-org-forensic-evidence-<suffix>` in the Log Archive account
- **Related decisions:** [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md); the [step 5.1c spec](../specs/phase-3/5.1c-forensic-hold-and-forensics-drill-on-eks.md#decisions)'s decision 1 (the hold's credential, pending); the [step 1.5 spec](../specs/phase-3/1.5-karpenter-infrastructure.md#decisions)'s decision 3 (no SSM policy on the node role, pending, option A assumed here as the plan has it); the [Phase 1 step 7.13 spec](../specs/phase-1/7.13-compromised-container.md) (the toolkit, the evidence bucket and the permission sets `forensic-upload` and `forensic-read`); the [Phase 3 decision log](../phase-3-aws-russetleaf-dev/plan.md#decision-log), 2026-12-29 (Bottlerocket nodes)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 5.1c spec](../specs/phase-3/5.1c-forensic-hold-and-forensics-drill-on-eks.md), before `envs/aws`, the demo workflows (step 5.1), the toolkit and evidence bucket (Phase 1 step 7.13) and the demo's EKS cluster exist, and not yet run. Every command marked **Verifier** (the Systems Manager, Bottlerocket, AVML, EC2, IAM, S3 and kubelet commands) is checked by the verifier against AWS's, Bottlerocket's and the tools' documentation before the drill, as `AGENTS.md` requires of any procedure. **Open points**, each settled before the drill: (1) the credential the `forensic-hold` workflow uses to set and release the hold is the spec's **decision 1, pending the operator** (Part 2, step 2, and Part 8, step 4); until it is answered, those steps name the workflow and its inputs only; (2) how the admin container gets the AVML binary, since the DNS Firewall allow-list blocks downloads from unknown domains and nothing in the cluster holds the evidence bucket's credentials (Part 4, step 5); (3) whether S3 accepts the AVML image's upload through a presigned URL with an unsigned `Content-MD5` header, which Object Lock requires on every upload with a retention period (Part 4, step 7); (4) whether Bottlerocket's kernel lockdown lets AVML read memory, which [Phase 3 step 1.4](../specs/phase-3/1.4-eks-cluster.md#tasks)'s spike answers first. Until the first drill, the runbook stays **Planned** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook once per year, and at Phase 3 step 5.1c, to run the compromised-container procedure on a live EKS demo and time it from the alert to the last evidence uploaded:

1. **Part 1, the alert:** a marker string placed in a WordPress pod's process memory and a file in its `/tmp`, through an interactive shell that Falco reports.
2. **Part 2, freeze:** the node annotated `karpenter.sh/do-not-disrupt: "true"`, the forensic hold set, Argo CD's automation frozen.
3. **Part 3, contain and capture the pod:** the shared steps of `compromised-container.md` (Phase 1 step 7.13) with the toolkit pod.
4. **Part 4, whole-node memory:** the Session Manager policy attached to the node's role through the break-glass permission set, a Session Manager session to Bottlerocket's control container, the admin container enabled, AVML run from a root shell, and the image uploaded to the evidence bucket with a presigned URL. A spot node can be reclaimed with two minutes' warning, so memory comes first.
5. **Part 5, the kubelet checkpoint API,** tried once on the quarantined pod; the result goes into [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md).
6. **Part 6, disk:** an EBS snapshot of each of the node's volumes, tagged `ForensicHold=true`.
7. **Part 7, isolate:** every network interface of the instance moved to `rl-use1-isolation`, termination protection on, and the VPC flow log and Resolver query log time ranges recorded.
8. **Part 8, the hold, then release:** `demo-down` refuses and the safety net alerts without tearing down; then termination protection off, the policy detached, the hold released, and `demo-down` completes.

The time from the alert to the last upload goes into the [Phase 3 decision log](../phase-3-aws-russetleaf-dev/plan.md#decision-log). Parts 2 and 4 to 8 are the procedure the EKS section of `compromised-container.md` is written from, with the drill's corrections.

## Symptoms

None; a scheduled drill. Run it during a demo started by `demo-up`, with at least 2 hours of the demo left, after Phase 1 step 7.13's drill on premises has passed.

## Impact

The pod chosen is cut off and replaced, so the site keeps serving. One node is held, then cut off from the network: its other pods are rescheduled once Kubernetes marks it `NotReady`. The held stack keeps costing about $0.70 an hour until the release in Part 8, and the safety net keeps alerting until then. The evidence holds a WordPress process's memory, which can contain personal data: it goes only to the evidence bucket, under its 1-year Object Lock retention, as [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) and the record of processing set.

## Checks

1. **The AWS session and the cluster,** changing nothing. If the first command fails, sign in with `aws sso login --sso-session russetleaf`, in a block of its own: it opens the AWS access portal, whose address is in the Bitwarden item `AWS Identity Center russetleaf - operator login`; it asks for the IAM Identity Center user's name and then its password, both from that item, then a touch of the primary YubiKey, and its FIDO2 PIN from `YubiKeys - PINs` if the browser asks. The profile `rl-aws-admin` is russetleaf-aws with the `admin` permission set.

    ```bash
    aws sts get-caller-identity --profile rl-aws-admin --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    kubectl config current-context
    kubectl -n wordpress get pods -o wide
    curl -sS -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/
    ```

    **Expected:** an ARN with `AWSReservedSSO_admin_`; a context whose name ends in `cluster/rl-use1`; the WordPress pods `Running`, with their nodes; `200`.

2. **Nothing is held, and the policy is attached to nothing** (**Verifier**):

    ```bash
    aws resourcegroupstaggingapi get-resources --profile rl-aws-admin --region us-east-1 --tag-filters Key=ForensicHold,Values=true --query 'ResourceTagMappingList[].ResourceARN' --output text
    acct="$(aws sts get-caller-identity --profile rl-aws-admin --query Account --output text)"
    aws iam list-entities-for-policy --profile rl-aws-admin --policy-arn "arn:aws:iam::${acct}:policy/rl-aws-node-ssm-incident" --query '[PolicyRoles,PolicyUsers,PolicyGroups]' --output text
    aws ec2 describe-security-groups --profile rl-aws-admin --region us-east-1 --filters Name=group-name,Values=rl-use1-isolation --query 'SecurityGroups[0].[GroupId,length(IpPermissions),length(IpPermissionsEgress)]' --output text
    ```

    **Expected:** no output from the first command (an ARN means an earlier hold was not released: stop, and release it first); no output from the second; the group's ID, then `0  0` (no ingress, no egress rules).

## Likely causes

Not applicable: the drill causes the alert on purpose.

## Fixes

Write the UTC time (`date -u +%H:%M:%S`) at each step's start in the drill's notes file, `~/rl-forensics/<yyyymmdd>/notes.md`, with who did what and from which machine, as the chain of custody in [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) asks.

### Part 1: The alert

**Risk:** low: one pod runs a shell and a `sleep`. **Reversible:** yes; the pod is replaced in Part 3.

1. **Choose the pod** on a Karpenter node (not the managed node group `rl-use1-sys`), and note its name, node and instance ID:

    ```bash
    pod="$(kubectl -n wordpress get pod -l app.kubernetes.io/name=wordpress --field-selector=status.phase=Running -o name | head -1)"
    node="$(kubectl -n wordpress get "${pod}" -o jsonpath='{.spec.nodeName}')"
    printf 'pod %s\nnode %s\n' "${pod}" "${node}"
    kubectl get node "${node}" -o jsonpath='{.metadata.labels.karpenter\.sh/nodepool}{" "}{.metadata.labels.karpenter\.sh/capacity-type}{" "}{.spec.providerID}{"\n"}'
    ```

    **Expected:** the pod and node names; then the node pool's name, `spot` or `on-demand`, and `aws:///us-east-1<zone>/i-<id>`. Write the instance ID `i-<id>` in the notes; later blocks set `id="i-<id>"` from it. If the node pool is empty, the pod is on `rl-use1-sys`: choose another pod.

2. **Place the marker and cause the alert,** with an interactive shell, which Falco's terminal-shell rule reports:

    ```bash
    marker="rl-drill-$(date -u +%Y%m%dt%H%M%Sz)"
    printf '%s\n' "${marker}" | tee -a ~/rl-forensics/marker
    kubectl -n wordpress exec -it "${pod}" -- sh -c "echo ${marker} > /tmp/rl-drill; RL_DRILL_MARKER=${marker} nohup sleep 600 >/dev/null 2>&1 & exit"
    ```

    **Expected:** the marker, of the form `rl-drill-20270412t150000z`; the shell exits. Within a minute, a Falco alert in `#rl-security` names the pod. Note the alert's time: the drill's clock starts there.

### Part 2: Freeze

**Risk:** low. **Reversible:** yes, in Part 8.

1. **Keep Karpenter off the node:**

    ```bash
    kubectl annotate node "${node}" karpenter.sh/do-not-disrupt=true
    ```

    **Expected:** `node/<node> annotated`.

2. **Set the forensic hold** with the `forensic-hold` workflow in `russetleaf-infra` (open point (1): its credential is the step 5.1c spec's decision 1, pending the operator; its input name is set when step 5.1c builds the workflow):

    ```bash
    gh workflow run forensic-hold.yml -R russetleaf/russetleaf-infra -f action=set
    ```

    **Expected:** the run is created; once it finishes, `#rl-security` has the hold's message, and the tagging query of Checks, step 2 prints the VPC's ARN.

3. **Freeze Argo CD:** turn off auto-sync and self-heal on the root Application, then on `wordpress`, as the shared freeze step of `compromised-container.md` gives (Phase 1 step 7.13). **Expected:** both Applications show `Auto sync is not enabled`.

### Part 3: Contain and capture the pod

**Risk:** low: the pod leaves its Service and a replacement starts. **Reversible:** the quarantined pod is deleted after Part 8.

Run the shared contain, capture and export steps of `compromised-container.md` (Phase 1 step 7.13) on `${pod}`, in its order: the label `rl/quarantine=true`, the Rollout's selector label removed, the node cordoned (never drained); the toolkit pod pinned to `${node}` with `nodeName`; `gcore` on the container's processes, the network state, the process list, the writable layer and the pod's YAML, events and image digest; the hashes and the upload with the `forensic-upload` session. **Expected:** as that runbook gives, and a replacement pod `Running` on another node, with `curl` of the site still `200`. On EKS, `tcpdump` from the toolkit pod replaces `talosctl pcap`.

### Part 4: Whole-node memory

**Risk:** medium: a root shell on the node, and the Session Manager policy on the node role until Part 8. **Reversible:** yes, the policy is detached in Part 8.

1. **The node's role,** read-only (**Verifier**):

    ```bash
    id="i-<id>"
    aws ec2 describe-instances --profile rl-aws-admin --region us-east-1 --instance-ids "${id}" --query 'Reservations[0].Instances[0].IamInstanceProfile.Arn' --output text
    ```

    **Expected:** an ARN ending in `instance-profile/rl-aws-karpenter-node`, whose role has the same name.

2. **Attach the Session Manager policy** through the break-glass permission set, with the profile `rl-aws-break-glass` (russetleaf-aws with `break-glass`; signing in to it follows the break-glass procedure of Phase 1 step 2.0, and the use is recorded in the notes) (**Verifier**):

    ```bash
    acct="$(aws sts get-caller-identity --profile rl-aws-break-glass --query Account --output text)"
    aws iam attach-role-policy --profile rl-aws-break-glass --role-name rl-aws-karpenter-node --policy-arn "arn:aws:iam::${acct}:policy/rl-aws-node-ssm-incident"
    ```

    **Expected:** no output.

3. **Wait for the node to register** with Systems Manager (its agent, in Bottlerocket's control container, retries on its own) (**Verifier**):

    ```bash
    id="i-<id>"
    aws ssm describe-instance-information --profile rl-aws-admin --region us-east-1 --filters "Key=InstanceIds,Values=${id}" --query 'InstanceInformationList[].[InstanceId,PingStatus]' --output text
    ```

    **Expected:** `i-<id>  Online`; if nothing prints, run the block again after a minute. Note the time: from step 2 to here is the delay option A of the step 1.5 spec's decision 3 costs, which the drill measures.

4. **Open a session** to the control container, then enable and enter the admin container (**Verifier**: `start-session`, and Bottlerocket's `enable-admin-container`, `enter-admin-container` and `sheltie`):

    ```bash
    aws ssm start-session --profile rl-aws-admin --region us-east-1 --target i-<id>
    ```

    In the session, one command at a time:

    ```bash
    enable-admin-container
    enter-admin-container
    sudo sheltie
    ```

    **Expected:** the session opens in the control container; the admin container starts; `sheltie` gives a root shell on the host (`id -u` prints `0`).

5. **Get AVML onto the host** (open point (2)): the source and the pinned SHA-256 are set before the drill. **Expected:** `sha256sum /local/rl-forensics/avml` prints the pinned checksum.

6. **Capture the memory** from the root shell (**Verifier**: the AVML option `--compress`, and the space on `/local`):

    ```bash
    mkdir -p /local/rl-forensics
    df -h /local
    /local/rl-forensics/avml --compress "/local/rl-forensics/$(hostname)-memory.lime.compressed"
    sha256sum /local/rl-forensics/*-memory.lime.compressed
    ```

    **Expected:** free space on `/local` above the node's memory (4 GiB on a `t3.medium`); AVML ends without an error; a SHA-256 line, written in the notes. An error that names kernel lockdown is open point (4): record it, skip to Part 5, and the capture's gap goes to [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) and to the operator as a decision. Writing the image to `/local` changes the data volume Part 6 snapshots; the notes record the file's path, size and time.

7. **Upload it with a presigned URL,** made on the workstation with the `forensic-upload` session (profile `rl-logs-forensic-upload`, the Log Archive account with `forensic-upload`) and valid for 15 minutes, so no credential reaches the node (open point (3); **Verifier**: the presigned `put_object` URL and the `Content-MD5` header). On the workstation, in a second terminal:

    ```bash
    bucket="$(aws s3api list-buckets --profile rl-logs-forensic-upload --query "Buckets[?starts_with(Name, 'rl-org-forensic-evidence-')].Name | [0]" --output text)"
    key="eks/$(date -u +%Y%m%d)/i-<id>-memory.lime.compressed"
    url="$(AWS_PROFILE=rl-logs-forensic-upload python3 -c 'import sys, boto3; print(boto3.client("s3", region_name="us-east-1").generate_presigned_url("put_object", Params={"Bucket": sys.argv[1], "Key": sys.argv[2]}, ExpiresIn=900))' "${bucket}" "${key}")"
    printf 'f=$(ls /local/rl-forensics/*-memory.lime.compressed); curl -sS -o /dev/null -w "%%{http_code}\\n" -H "Content-MD5: $(openssl dgst -md5 -binary "$f" | base64)" --upload-file "$f" %q\n' "${url}" >/dev/shm/rl-forensics-upload
    wl-copy -n </dev/shm/rl-forensics-upload >/dev/null 2>&1
    printf '%s\n' "${key}" >>~/rl-forensics/keys
    ```

    Then paste the clipboard into the admin container (not the `sheltie` shell, which has no `curl`; the host's `/local` is under `/.bottlerocket/rootfs/local` there, so the pasted line's path is changed to that when the build confirms it). **Expected:** `200`. Note the time: this is the drill's evidence-uploaded time. Delete the file on the workstation with `rm -f /dev/shm/rl-forensics-upload`.

### Part 5: The kubelet checkpoint API

**Risk:** low. **Reversible:** not needed; a checkpoint only reads the container.

1. **Try a checkpoint** of the quarantined pod's WordPress container through the API server's node proxy (**Verifier**: the kubelet checkpoint API, its `POST` and whether EKS's kubelet enables the `ContainerCheckpoint` feature):

    ```bash
    kubectl create --raw "/api/v1/nodes/${node}/proxy/checkpoint/wordpress/${pod#pod/}/wordpress" -f /dev/null
    ```

    **Expected:** either a JSON answer naming a checkpoint archive under `/var/lib/kubelet/checkpoints/`, or an error such as `checkpointing is disabled` or a `404`. Record the answer in the notes; it goes into [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) after the drill.

### Part 6: Disk

**Risk:** low. **Reversible:** the snapshots are kept as evidence; they are not part of the demo stack.

1. **Snapshot each of the node's volumes,** tagged `ForensicHold=true` and not `Stack=demo`, so `demo-down` neither destroys them nor counts them as part of the stack (**Verifier**):

    ```bash
    id="i-<id>"
    for v in $(aws ec2 describe-instances --profile rl-aws-admin --region us-east-1 --instance-ids "${id}" --query 'Reservations[0].Instances[0].BlockDeviceMappings[].Ebs.VolumeId' --output text); do
      aws ec2 create-snapshot --profile rl-aws-admin --region us-east-1 --volume-id "${v}" \
        --description "Forensic evidence, ${id}, $(date -u +%Y-%m-%dT%H:%M:%SZ)" \
        --tag-specifications 'ResourceType=snapshot,Tags=[{Key=ForensicHold,Value=true}]' \
        --query '[SnapshotId,VolumeId,State]' --output text
    done
    ```

    **Expected:** one line for each volume (two on Bottlerocket: the OS volume and the data volume), `snap-<id>  vol-<id>  pending`. Write the snapshot IDs in the notes.

### Part 7: Isolate

**Risk:** medium: the node loses its network, so its other pods move once it is `NotReady`, and the Session Manager session ends. **Reversible:** the node is not returned to service; `demo-down` removes it in Part 8.

1. **Move every network interface** of the instance to the isolation group. With the VPC CNI, pods' addresses are on secondary interfaces, which changing the instance's groups alone would leave open (**Verifier**):

    ```bash
    id="i-<id>"
    sg="$(aws ec2 describe-security-groups --profile rl-aws-admin --region us-east-1 --filters Name=group-name,Values=rl-use1-isolation --query 'SecurityGroups[0].GroupId' --output text)"
    for eni in $(aws ec2 describe-network-interfaces --profile rl-aws-admin --region us-east-1 --filters "Name=attachment.instance-id,Values=${id}" --query 'NetworkInterfaces[].NetworkInterfaceId' --output text); do
      aws ec2 modify-network-interface-attribute --profile rl-aws-admin --region us-east-1 --network-interface-id "${eni}" --groups "${sg}"
    done
    aws ec2 describe-network-interfaces --profile rl-aws-admin --region us-east-1 --filters "Name=attachment.instance-id,Values=${id}" --query 'NetworkInterfaces[].[NetworkInterfaceId,PrivateIpAddress,join(`,`,Groups[].GroupName)]' --output text
    ```

    **Expected:** every interface listed with `rl-use1-isolation` alone. Write the interface IDs and addresses in the notes, for the flow log search.

2. **Turn on termination protection** (**Verifier**):

    ```bash
    id="i-<id>"
    aws ec2 modify-instance-attribute --profile rl-aws-admin --region us-east-1 --instance-id "${id}" --disable-api-termination
    aws ec2 describe-instance-attribute --profile rl-aws-admin --region us-east-1 --instance-id "${id}" --attribute disableApiTermination --query 'DisableApiTermination.Value' --output text
    ```

    **Expected:** `True`. Termination protection does not stop a spot reclaim, which is why memory came first.

3. **Record the log ranges:** in the notes, the VPC flow log and Resolver query log time ranges, from 30 minutes before the alert to now, in UTC, with the interface IDs and addresses from step 1. Both logs are in the Log Archive account, kept 1 year (Phase 3 step 1.3).

### Part 8: The hold, then release

**Risk:** low. **Reversible:** yes.

1. **`demo-down` refuses** while the hold is set:

    ```bash
    gh workflow run demo-down.yml -R russetleaf/russetleaf-infra
    ```

    **Expected:** the run fails at its first step with `Forensic hold set: release it with the forensic-hold workflow before demo-down`, and destroys nothing.

2. **The safety net alerts without tearing down:** set the repository variable `DEMO_MAX_HOURS` to `0` and run the safety net by hand:

    ```bash
    gh variable set DEMO_MAX_HOURS -R russetleaf/russetleaf-infra --body 0
    gh workflow run demo-safety-net.yml -R russetleaf/russetleaf-infra
    ```

    **Expected:** messages in `#rl-costs` and `#rl-critical`, and the stack still up (`kubectl get nodes` answers). Then set it back: `gh variable set DEMO_MAX_HOURS -R russetleaf/russetleaf-infra --body 6`. The workflow's file name is set when step 5.1 builds it.

3. **Turn off termination protection and detach the policy** (**Verifier**):

    ```bash
    id="i-<id>"
    aws ec2 modify-instance-attribute --profile rl-aws-admin --region us-east-1 --instance-id "${id}" --no-disable-api-termination
    acct="$(aws sts get-caller-identity --profile rl-aws-break-glass --query Account --output text)"
    aws iam detach-role-policy --profile rl-aws-break-glass --role-name rl-aws-karpenter-node --policy-arn "arn:aws:iam::${acct}:policy/rl-aws-node-ssm-incident"
    aws iam list-entities-for-policy --profile rl-aws-admin --policy-arn "arn:aws:iam::${acct}:policy/rl-aws-node-ssm-incident" --query '[PolicyRoles,PolicyUsers,PolicyGroups]' --output text
    ```

    **Expected:** no output from the first two commands, and none from the last: the policy is attached to nothing.

4. **Release the hold** (open point (1), as Part 2, step 2):

    ```bash
    gh workflow run forensic-hold.yml -R russetleaf/russetleaf-infra -f action=release
    ```

    **Expected:** the release message in `#rl-security`; the tagging query of Checks, step 2 prints nothing for the stack (the snapshots of Part 6 keep their tag, and are not part of the stack).

5. **Turn Argo CD's automation back on** and delete the quarantined pod, as the hand-off step of `compromised-container.md` gives, once the evidence is checked (Checks after the drill). Then run `demo-down` at the demo's end as usual. **Expected:** `demo-down` completes.

### Checks after the drill

On the workstation, with the `forensic-read` session (profile `rl-logs-forensic-read`), the memory image downloaded to `/dev/shm`, checked and deleted:

```bash
bucket="$(aws s3api list-buckets --profile rl-logs-forensic-read --query "Buckets[?starts_with(Name, 'rl-org-forensic-evidence-')].Name | [0]" --output text)"
key="$(tail -1 ~/rl-forensics/keys)"
aws s3 cp --profile rl-logs-forensic-read "s3://${bucket}/${key}" /dev/shm/rl-memory.lime.compressed
sha256sum /dev/shm/rl-memory.lime.compressed
rm -f /dev/shm/rl-memory.lime.compressed
aws ec2 describe-snapshots --profile rl-aws-admin --region us-east-1 --owner-ids self --filters Name=tag:ForensicHold,Values=true --query 'Snapshots[].[SnapshotId,State]' --output text
```

**Expected:** the same SHA-256 as Part 4, step 6; the snapshots `completed`. The marker from Part 1 is searched for in the image during the analysis, with the AVML tools to decompress it, after the drill, from a machine that the `forensic-read` session downloads to; finding it is the drill's memory test. Write in the decision log the time from the alert to the upload in Part 4, step 7, and the registration delay of Part 4, step 3; record the checkpoint result in [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md); and correct this runbook and `compromised-container.md` wherever the drill differed.

## Escalation

If the node is reclaimed or terminated before Part 4 ends, record it and what was captured; the pod-level capture of Part 3 stands, and the next drill uses an on-demand node. If the hold cannot be released (the workflow fails), the stack keeps costing: release it by hand only through the credential decision 1 sets, and raise it in `#rl-critical` if the stack stays up longer than the demo's planned end. If anything outside the demo stack changed (the node role's policies in another account, the evidence bucket's settings), declare an incident in `#rl-critical`.

## Rehearsal

This runbook is itself the drill: first at Phase 3 step 5.1c, then yearly with the [exercise program](../exercises.md). The first run's date goes into the [runbook index](../runbooks.md).

## Related

- [Step 5.1c spec](../specs/phase-3/5.1c-forensic-hold-and-forensics-drill-on-eks.md) and the [Phase 3 plan's step 5.1c](../phase-3-aws-russetleaf-dev/plan.md#step-51c-forensic-hold-and-forensics-drill-on-eks)
- [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) and the [Phase 1 step 7.13 spec](../specs/phase-1/7.13-compromised-container.md)
- `compromised-container.md` in `russetleaf-gitops` (Phase 1 step 7.13, planned), whose EKS section this drill's corrected steps become
- `demo-teardown-stuck.md` in `russetleaf-infra`, for a stack `demo-down` leaves behind after the release

## For the verifier

The pages each command marked **Verifier** is checked against before the drill; each moves to [References](#references), with the date it was checked, once the verifier has read it:

- AWS CLI: [`get-resources`](https://docs.aws.amazon.com/cli/latest/reference/resourcegroupstaggingapi/get-resources.html), [`list-entities-for-policy`](https://docs.aws.amazon.com/cli/latest/reference/iam/list-entities-for-policy.html), [`attach-role-policy`](https://docs.aws.amazon.com/cli/latest/reference/iam/attach-role-policy.html), [`detach-role-policy`](https://docs.aws.amazon.com/cli/latest/reference/iam/detach-role-policy.html), [`describe-instance-information`](https://docs.aws.amazon.com/cli/latest/reference/ssm/describe-instance-information.html), [`start-session`](https://docs.aws.amazon.com/cli/latest/reference/ssm/start-session.html), [`create-snapshot`](https://docs.aws.amazon.com/cli/latest/reference/ec2/create-snapshot.html), [`modify-network-interface-attribute`](https://docs.aws.amazon.com/cli/latest/reference/ec2/modify-network-interface-attribute.html), [`modify-instance-attribute`](https://docs.aws.amazon.com/cli/latest/reference/ec2/modify-instance-attribute.html)
- AWS: [Uploading objects to an Object Lock enabled bucket](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html#object-lock-put-object) (open point (3)), [Uploading objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/PresignedUrlUploadObject.html), [Logging session activity](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-logging.html)
- Bottlerocket: the control and admin containers, `enable-admin-container`, `enter-admin-container` and `sheltie`, and the kernel lockdown setting (open point (4))
- Microsoft: [AVML](https://github.com/microsoft/avml) (`acquire --compress`, its memory sources, open point (2) on where the binary comes from)
- Kubernetes: [Kubelet Checkpoint API](https://kubernetes.io/docs/reference/node/kubelet-checkpoint-api/)
- Falco: the terminal-shell rule that Part 1 relies on

## References

- AWS: ["Object Lock considerations"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html) ("The `Content-MD5` or `x-amz-sdk-checksum-algorithm` header is required for any request to upload an object with a retention period configured using Object Lock."), checked 2026-12-29
- Microsoft: ["AVML - Acquire Volatile Memory for Linux"](https://github.com/microsoft/avml) ("If the kernel feature kernel_lockdown is enabled, AVML will not be able to acquire memory."; with no source given, it "tries `/proc/kcore`, then `/dev/crash`, then `/dev/mem` until validation succeeds"), checked 2026-12-29
