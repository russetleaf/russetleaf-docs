# Runbook: forensics drill on EKS

- **Alert:** none (a drill run during one aws.russetleaf.dev demo; it starts with a Falco alert the drill causes on purpose)
- **Severity:** none; the demo site keeps serving from a replacement pod, and one node is held and then cut off
- **Components:** a WordPress pod and the Karpenter node it runs on (Bottlerocket), the node role `rl-aws-karpenter-node`, the detached policy `rl-aws-node-ssm-incident`, the security group `rl-use1-isolation`, the `forensic-hold` workflow and the hold checks in `demo-down` and the safety net (`russetleaf-infra`), the toolkit image `rl-forensics`, the evidence bucket `rl-org-forensic-evidence-<suffix>` in the Log Archive account
- **Related decisions:** [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md); the [step 5.1c spec](../specs/phase-3/5.1c-forensic-hold-and-forensics-drill-on-eks.md#decisions)'s decision 1 (the hold's credential, pending); the [step 1.5 spec](../specs/phase-3/1.5-karpenter-infrastructure.md#decisions)'s decision 3 (no SSM policy on the node role, pending, option A assumed here as the plan has it); the [Phase 1 step 7.13 spec](../specs/phase-1/7.13-compromised-container.md) (the toolkit, the evidence bucket and the permission sets `forensic-upload` and `forensic-read`); the [Phase 3 decision log](../phase-3-aws-russetleaf-dev/plan.md#decision-log), 2026-12-29 (Bottlerocket nodes)

> [!WARNING]
> **Draft until rehearsed.** Drafted on 2026-12-29 from the [step 5.1c spec](../specs/phase-3/5.1c-forensic-hold-and-forensics-drill-on-eks.md), before `envs/aws`, the demo workflows (step 5.1), the toolkit and evidence bucket (Phase 1 step 7.13) and the demo's EKS cluster exist, and not yet run. Every command marked **Verifier** (the Systems Manager, Bottlerocket, AVML, EC2, IAM, S3 and kubelet commands) is checked by the verifier against AWS's, Bottlerocket's and the tools' documentation before the drill, as `AGENTS.md` requires of any procedure. **Open points**, each settled before the drill: (1) the credential the `forensic-hold` workflow uses to set and release the hold is the spec's **decision 1, pending the operator** (Part 2, step 2, and Part 8, step 5); until it is answered, those steps name the workflow and its inputs only; (2) how the AVML binary reaches the node past the DNS Firewall is **decision 2, pending** (Part 4, step 5); (3) the checksum header Object Lock requires on the memory image's upload is **decision 3, pending** (Part 4, step 7, written for its recommended option B); (4) whether Bottlerocket's kernel lockdown lets AVML read memory, which [Phase 3 step 1.4](../specs/phase-3/1.4-eks-cluster.md#tasks)'s spike answers first; (5) how long the evidence snapshots are kept after `demo-down` is **decision 4, pending** (Part 6 and Checks after the drill); (6) which resources keep the hold set is **decision 5, pending** (Checks, step 2, and Part 8, written for its recommended option A, the stack's resources with the tag); (7) **unwritten dependency:** Part 2, step 3, Part 3 and Part 8, step 6 run steps of `compromised-container.md` (Phase 1 step 7.13), which is not written yet; copying them in is the **Deferred** row I1-188 of the [improvements list](../phase-1-russetleaf-dev/improvements.md), due before the drill; (8) the workstation profile names `rl-aws-break-glass`, `rl-logs-forensic-upload` and `rl-logs-forensic-read` (Part 4, steps 2 and 7, Part 8 and Checks after the drill) wait on a naming rule **pending the operator**, decision 2 of the step 7.14 spec ([pull request #520](https://github.com/russetleaf/russetleaf-docs/pull/520)), and are written for its recommended option A ([step 5.1c spec](../specs/phase-3/5.1c-forensic-hold-and-forensics-drill-on-eks.md#decisions)); (9) attaching the Session Manager policy to the shared node role (Part 4, step 2) departs from the EKS guide's advice to remove a compromised node's role, which is **decision 6, pending the operator**; Part 4, step 2 is written as the plan has it, and its recommended option B replaces it with a swap of the suspect instance's profile. Until the first drill, the runbook is **Written (draft until rehearsed; rehearsal pending)** in the [runbook index](../runbooks.md). Tools change their commands without notice: where a command's output differs, follow what the tool shows and fix this runbook to match.

## Summary

Use this runbook once per year, and at Phase 3 step 5.1c, to run the compromised-container procedure on a live EKS demo and time it from the alert to the last evidence uploaded:

1. **Part 1, the alert:** a marker string placed in a WordPress pod's process memory and a file in its `/tmp`, through an interactive shell that Falco reports.
2. **Part 2, freeze:** the node annotated `karpenter.sh/do-not-disrupt: "true"`, the forensic hold set, Argo CD's automation frozen.
3. **Part 3, contain and capture the pod:** the shared steps of `compromised-container.md` (Phase 1 step 7.13) with the toolkit pod.
4. **Part 4, whole-node memory:** the Session Manager policy attached to the node's role through the break-glass permission set, a Session Manager session to Bottlerocket's control container, the admin container enabled, AVML run from a root shell, and the image uploaded to the evidence bucket with a presigned URL. A spot node can be reclaimed with two minutes' warning, so memory comes first.
5. **Part 5, the kubelet checkpoint API,** tried once on the quarantined pod; the result goes into [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md).
6. **Part 6, disk:** an EBS snapshot of each of the node's volumes, tagged `ForensicHold=true`.
7. **Part 7, isolate:** every network interface of the instance moved to `rl-use1-isolation`, termination protection on (an on-demand node only; AWS does not allow it on a Spot Instance), and the VPC flow log and Resolver query log time ranges recorded.
8. **Part 8, the hold, then release:** `demo-down` refuses and the safety net alerts without tearing down, with `DEMO_MAX_HOURS` restored from its saved value; then termination protection off (on an on-demand node), the policy detached, the hold released, and `demo-down` completes.

The time from the alert to the last upload goes into the [Phase 3 decision log](../phase-3-aws-russetleaf-dev/plan.md#decision-log). Parts 2 and 4 to 8 are the procedure the EKS section of `compromised-container.md` is written from, with the drill's corrections.

## Symptoms

None; a scheduled drill. Run it during a demo started by `demo-up`, with at least 2 hours of the demo left, after Phase 1 step 7.13's drill on premises has passed.

## Impact

The pod chosen is cut off and replaced, so the site keeps serving. One node is held, then cut off from the network: its other pods are rescheduled once Kubernetes marks it `NotReady`. The held stack keeps costing about $0.90 an hour until the release in Part 8, and the safety net keeps alerting until then. The evidence holds a WordPress process's memory, which can contain personal data: it goes only to the evidence bucket, under its 1-year Object Lock retention, as [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) and the record of processing set.

## Checks

1. **The AWS session and the cluster,** changing nothing. If the first command fails, sign in with `aws sso login --sso-session russetleaf`, in a block of its own: it opens the AWS access portal, whose address is in the Bitwarden item `AWS Identity Center russetleaf - operator login`; it asks for the IAM Identity Center user's name and then its password, both from that item, then a touch of the primary YubiKey, and its FIDO2 PIN from `YubiKeys - PINs` if the browser asks. The profile `rl-aws-admin` is russetleaf-aws with the `admin` permission set.

    ```bash
    aws sts get-caller-identity --profile rl-aws-admin --query Arn --output text | sed -E 's/::[0-9]{12}:/::<account>:/'
    kubectl config current-context
    kubectl -n wordpress get pods -o wide
    curl -sS -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/
    ```

    **Expected:** an ARN with `AWSReservedSSO_admin_`; a context whose name ends in `cluster/rl-use1`; the WordPress pods `Running`, with their nodes; `200`.

2. **Nothing in the stack is held, and the policy is attached to nothing** (**Verifier**; the tag filters follow decision 5's recommended option A, **pending the operator**):

    ```bash
    aws resourcegroupstaggingapi get-resources --profile rl-aws-admin --region us-east-1 --tag-filters Key=ForensicHold,Values=true Key=Stack,Values=demo --query 'ResourceTagMappingList[].ResourceARN' --output text
    acct="$(aws sts get-caller-identity --profile rl-aws-admin --query Account --output text)"
    aws iam list-entities-for-policy --profile rl-aws-admin --policy-arn "arn:aws:iam::${acct}:policy/rl-aws-node-ssm-incident" --query '[PolicyRoles,PolicyUsers,PolicyGroups]' --output text
    aws ec2 describe-security-groups --profile rl-aws-admin --region us-east-1 --filters Name=group-name,Values=rl-use1-isolation --query 'SecurityGroups[0].[GroupId,length(IpPermissions),length(IpPermissionsEgress)]' --output text
    ```

    **Expected:** no output from the first command (an ARN means an earlier hold was not released: stop, and release it first); no output from the second; the group's ID, then `0  0` (no ingress, no egress rules).

## Likely causes

Not applicable: the drill causes the alert on purpose.

## Fixes

Write the UTC time (`date -u +%H:%M:%S`) at each step's start in the drill's notes file, `~/rl-forensics/<yyyymmdd>/notes.md`, with who did what and from which machine, as the chain of custody in [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) asks.

### GitHub CLI jobs in `rl-operator`

> [!IMPORTANT]
> **Rewritten on 2026-12-31 and not yet run:** the operator's own account keeps no GitHub CLI sign-in ([agent merge gate spec](../specs/phase-1/agent-merge-gate.md), decision 11, answered D on 2026-12-30), so every `gh` command in this runbook (Part 2, step 2, and Part 8, steps 1 to 3 and 5) runs as the workstation account `rl-operator`, signed in for the job and signed out at its end. Before the drill, the verifier checks `gh auth login --web` inside a `sudo -iu rl-operator` terminal (the one-time code, the browser that terminal cannot open, and where the token is kept), as [Part 7 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#a-rare-gh-job-in-rl-operator) sets it out. This is not open point (1): that point is the credential the `forensic-hold` workflow itself uses, not the operator's sign-in that starts it.

`rl-operator` cannot read the operator's home folder, so the notes, `kubectl` and `aws` stay in the operator's own terminal, and only values that are not secret, such as the saved value of `DEMO_MAX_HOURS`, are written into the notes by hand. The second terminal is opened, signed in and signed out with these steps; nothing is stored between jobs. No block in that terminal is logged: a log written there lands in `/home/rl-operator` (mode `0750`), which the agent's account cannot read, so each block there runs without the logging wrapper, and the operator reports its result, or the **Expected** line seen, in the reply. PENDING: whether and how these blocks are logged is agent merge gate decision 27, pending the operator ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), written there as "Decision 27 of 27: how blocks run in the `rl-operator` terminal are logged and checked"); until it is answered, this is the interim.

1. **Open a terminal as `rl-operator`,** in a new terminal window, in a block of its own and not logged, since `sudo` asks first for a touch of a YubiKey (`Please touch the device.`) and then for the workstation login password (`[sudo] password for <user>:`), from the Bitwarden item `rl-onprem-ws01 - login`, in that order as checked on the machine on 2026-12-31 ([pull request #1132](https://github.com/russetleaf/russetleaf-docs/pull/1132), agent merge gate spec, from `/etc/pam.d/sudo-i`):

    ```bash
    sudo -iu rl-operator
    ```

    **Expected:** `Please touch the device.` (touch the YubiKey), then `[sudo] password for <user>:`, then the prompt changes to `rl-operator@` and the workstation's host name.

2. **Check the terminal** (read-only; not logged):

    ```bash
    whoami
    command -v gh
    gh auth status 2>&1 | head -n 1
    ```

    **Expected:** `rl-operator`; `/usr/bin/gh`; and `You are not logged into any GitHub hosts. To log in, run: gh auth login`. If `gh` reports a sign-in, an earlier job was not signed out: carry out steps 5 and 6 first.

3. **Sign `gh` in as the operator.** `gh` always requests `repo`, `read:org` and `gist`, its fixed minimum; the job itself needs `repo`, which GitHub's REST pages for starting a workflow and reading and setting a repository variable each require: [Create a workflow dispatch event](https://docs.github.com/en/rest/actions/workflows) (`gh workflow run`) and [variables](https://docs.github.com/en/rest/actions/variables) (`gh variable set`), each "...need the repo scope to use this endpoint.":

    ```bash
    gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --web
    ```

    The block is its own and not logged: `gh` waits for Enter, and under the logging wrapper's `tee` it does not wait. `gh` prints `! First copy your one-time code: XXXX-XXXX` (eight characters with a hyphen in the middle, which expire after 15 minutes: "The default is 900 seconds or 15 minutes", GitHub's [device flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps)) and `Press Enter to open github.com/login/device in your browser...` (the address may show in full, as `https://github.com/login/device`); press Enter (a terminal opened with `sudo -iu` cannot open the browser, so `gh` may report that it failed, and keeps waiting). In the browser, signed in on `https://github.com` as the operator's personal GitHub account, open `https://github.com/login/device`, enter the code, and authorize **GitHub CLI**: GitHub's device flow names no buttons, so the button is **Not documented**; it is the one on the page that names **GitHub CLI** and grants it access, not the one that cancels (check on the screen). If GitHub asks to confirm access (its **sudo mode**), choose the security key and touch the YubiKey (no PIN). **Expected:** the terminal prints `✓ Authentication complete.`, `- gh config set -h github.com git_protocol ssh`, `✓ Configured git protocol`, `! Authentication credentials saved in plain text` (the sign that `gh` used its file store, `~/.config/gh/hosts.yml`, rather than a keyring) and `✓ Logged in as` the operator's login (Not verified: these lines come from `gh`'s source code, not its manual). If the code expires before it is entered, press Ctrl+C and run the block again. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

4. **Check the sign-in** (not logged); the file's contents are never shown:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    stat -c '%U %a %n' ~/.config/gh/hosts.yml
    gh api user --jq '"login: \(.login), id: \(.id)"'
    ```

    **Expected:** `Logged in to github.com account`, the operator's login and `(/home/rl-operator/.config/gh/hosts.yml)`, with the scopes asked for; `rl-operator 600 /home/rl-operator/.config/gh/hosts.yml`; then `login:` and the operator's own login, and `id:` and the operator's numeric account ID, the same as the `operator_github_id` of `envs/github/actions.tf` that [Part 4, **Apply the variable**, step 1 of the agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#apply-the-variable) reads. If another login or ID is shown, `gh` is signed in as the wrong account: sign out (step 5) and stop. Not verified: the `Token scopes` line comes from `gh`'s source code, not its manual, and may differ for an expiring credential (see step 6). PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

5. **Sign out** once the job is done (not logged); this revokes the token on GitHub. The login comes from `gh`'s own record of the sign-in, `gh auth status --json hosts` (each host's accounts, with their `login` and `active` fields), not from a call to the API:

    ```bash
    gh auth logout --hostname github.com --user "$(gh auth status --active --hostname github.com --json hosts --jq '.hosts["github.com"][]? | select(.active) | .login')"
    ```

    **Expected:** `✓ Logged out of github.com account` and the operator's login, possibly after a line `✓ Revoked GitHub CLI OAuth token for <login> (github.com)`. `gh` revokes only a token that starts `gho_`: for any other token it removes the local copy, warns with one of the lines "GitHub App token was not revoked.", "Personal access token was not revoked." or "Authentication token was not revoked.", and still exits 0 ([`gh auth logout` source](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/auth/logout/logout.go)). Any line that ends "was not revoked." means the token is still live on GitHub: stop, and before going on, deal with it by the line shown, in the browser signed in on `https://github.com` as the operator's personal GitHub account:

    - **"Personal access token was not revoked."** (`gh` then prints `  Revoke it at https://github.com/settings/tokens`): delete the token, as GitHub's [page on managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) sets out ("click your profile picture, then click **Settings**", "In the left sidebar, click **Developer settings**", "under **Personal access tokens**, click either **Fine-grained tokens** or **Tokens (classic)**", "To the right of the personal access token you want to delete, click **Delete**."): click the profile picture, then **Settings**; in the left sidebar, **Developer settings**; under **Personal access tokens**, **Tokens (classic)** (`https://github.com/settings/tokens`) or **Fine-grained tokens** (`https://github.com/settings/personal-access-tokens`), looking in both when unsure which kind the token was; to the right of the token used for this job, click **Delete**. The confirmation dialog is **Not documented**: its final button is the one that names deleting the token, not the one that cancels (check on the screen). **Expected:** the token is listed on neither page.
    - **"GitHub App token was not revoked."** (`gh` then prints "Revoke it through the app that issued it."): a user token, which starts `ghu_`, ends when the app's authorization is revoked, as GitHub's [page on reviewing and revoking authorization of GitHub Apps](https://docs.github.com/en/apps/using-github-apps/reviewing-and-revoking-authorization-of-github-apps) sets out ("click your profile picture, then click **Settings**", "In the "Integrations" section of the sidebar, click **Applications**", "Click the **Authorized GitHub Apps** tab", "click **Revoke**"): click the profile picture, then **Settings**; in the "Integrations" section of the sidebar, **Applications** (`https://github.com/settings/applications`); the **Authorized GitHub Apps** tab; next to the app the sign-in went through, click **Revoke**. A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking the app's access, not the one that cancels (check on the screen). **Expected:** the app is no longer listed on the tab. An installation token, which starts `ghs_`, is not revoked from that page: if no app the sign-in went through is listed there, change nothing, stop and reply `check` in the session.
    - **"Authentication token was not revoked."**: change nothing, stop and reply `check` in the session.

    If the command exits with an error instead, the token was not revoked and is still stored: check the network and run the block again. If it fails again, revoke the GitHub CLI's OAuth token in the browser: open `https://github.com/settings/applications` (**Settings → Applications → Authorized OAuth Apps**); if **GitHub CLI** is listed, select the horizontal kebab icon (the **…** menu) next to it, then **Revoke** (GitHub: "click [the horizontal kebab icon], then click **Revoke**", GitHub's [page on reviewing authorized OAuth apps](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps)). A confirmation dialog, if one appears, is **Not documented**: its final button is the one that names revoking access for **GitHub CLI**, not the one that cancels. **Expected:** **GitHub CLI** is not listed. The local copy is then still stored: stop and reply `check` in the session; never use `--no-revoke` (with it, `gh` warns "Authentication token was not revoked." and the token stays valid on GitHub), and do not type `exit` until this step succeeds. If the login comes back empty, `gh` runs as if no account were named (`--user ""`): with one account signed in, it logs that account out, with the output above; with no sign-in at all, it prints `not logged in to any hosts` (it prints `not logged in to github.com` only when other hosts are signed in), and there is nothing to revoke, so go on to step 6; with several accounts, it prompts for one: choose the operator's login with the arrow keys and Enter. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)).

6. **Check that nothing is stored** (not logged); no token is shown:

    ```bash
    gh auth status 2>&1 | head -n 1
    if [ -f ~/.config/gh/hosts.yml ] && grep -q 'oauth_token' ~/.config/gh/hosts.yml; then echo "hosts.yml: token LEFT"; else echo "hosts.yml: no token"; fi
    ```

    **Expected:** `You are not logged into any GitHub hosts. To log in, run: gh auth login` and `hosts.yml: no token`. If a token is left, run step 5 again. Not verified: `gh` now requests expiring credentials by default ("By default, `gh` requests expiring credentials and refreshes them automatically. Use `--no-expiring` to prefer a non-expiring token", [`gh auth login` manual](https://cli.github.com/manual/gh_auth_login)), so the credential stored may be an access token with a refresh token, which this check may not catch (the decision 23 brief reads in `gh`'s source that the file keeps the pair under `refreshable_oauth_token`, which the `oauth_token` match also finds, but that a keyring keeps it under `gh:_refreshable:github.com`, which no step here looks at), and the `Token scopes` line (step 4) and the sign-out output (step 5) may differ from those shown; whether to pass `--no-expiring` is left to agent merge gate decision 23 (token storage), pending the operator. PENDING: how `rl-operator`'s `gh` token is stored (keyring or plain file) and checked after sign-out is agent merge gate decision 23, pending the operator (its brief is on [pull request #1136](https://github.com/russetleaf/russetleaf-docs/pull/1136)). Then type `exit`. **Expected:** the prompt returns to the operator's own account.

### Part 1: The alert

**Risk:** low: one pod runs a shell and a `sleep`. **Reversible:** yes; the pod is replaced in Part 3.

1. **Choose the pod** on a Karpenter node (not the managed node group `rl-use1-sys`), and note its name, node and instance ID:

    ```bash
    pod="$(kubectl -n wordpress get pod -l app.kubernetes.io/name=wordpress --field-selector=status.phase=Running -o name | head -1)"
    node="$(kubectl -n wordpress get "${pod}" -o jsonpath='{.spec.nodeName}')"
    printf 'pod %s\nnode %s\n' "${pod}" "${node}"
    kubectl get node "${node}" -o jsonpath='{.metadata.labels.karpenter\.sh/nodepool}{" "}{.metadata.labels.karpenter\.sh/capacity-type}{" "}{.spec.providerID}{"\n"}'
    ```

    **Expected:** the pod and node names; then the node pool's name, `spot` or `on-demand`, and `aws:///us-east-1<zone>/i-<id>`. Write the instance ID `i-<id>` and the capacity type in the notes; later blocks set `id="i-<id>"` from it. If the node pool is empty, the pod is on `rl-use1-sys`: choose another pod. Prefer a pod on an `on-demand` node when one runs WordPress: AWS does not allow termination protection on a Spot Instance ("You can't enable termination protection for Spot Instances", [`modify-instance-attribute`](https://docs.aws.amazon.com/cli/latest/reference/ec2/modify-instance-attribute.html)), so on a `spot` node Part 7, step 2 and Part 8, step 4 skip it, and the evidence rests on the memory image, the snapshots and the isolation alone.

2. **Place the marker and cause the alert,** with an interactive shell, which Falco's terminal-shell rule reports:

    ```bash
    marker="rl-drill-$(date -u +%Y%m%dt%H%M%Sz)"
    printf '%s\n' "${marker}" | tee -a ~/rl-forensics/marker
    kubectl -n wordpress exec -it "${pod}" -- sh -c "echo ${marker} > /tmp/rl-drill; RL_DRILL_MARKER=${marker} nohup sleep 600 >/dev/null 2>&1 & exit"
    ```

    **Expected:** the marker, of the form `rl-drill-20270412t150000z`; the shell exits. Within a minute, a Falco alert in `#rl-security` names the pod. Note the alert's time: the drill's clock starts there.

    No GuardDuty finding is expected: GuardDuty Runtime Monitoring, which raises runtime findings such as `Execution:Runtime/ReverseShell`, stays off on the EKS nodes, and Falco is the runtime detection control ([Phase 3 step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#decisions), decision 4: **B**; the [Phase 3 decision log](../phase-3-aws-russetleaf-dev/plan.md#decision-log), 2026-12-29). The drill therefore starts from Falco's alert alone, and does not read GuardDuty.

### Part 2: Freeze

**Risk:** low. **Reversible:** yes, in Part 8.

1. **Keep Karpenter off the node:**

    ```bash
    kubectl annotate node "${node}" karpenter.sh/do-not-disrupt=true
    ```

    **Expected:** `node/<node> annotated`.

2. **Set the forensic hold** with the `forensic-hold` workflow in `russetleaf-infra` (open point (1): its credential is the step 5.1c spec's decision 1, pending the operator; its input name is set when step 5.1c builds the workflow). Open the `rl-operator` terminal and sign in, by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator), then, in that terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

    ```bash
    gh workflow run forensic-hold.yml -R russetleaf/russetleaf-infra -f action=set
    ```

    **Expected:** on a terminal, `✓ Created workflow_dispatch event for forensic-hold.yml at main` and the run's address (the format of `pkg/cmd/workflow/run/run.go` in GitHub CLI's source); the run is listed at `https://github.com/russetleaf/russetleaf-infra/actions/workflows/forensic-hold.yml`; once it finishes, `#rl-security` has the hold's message, and the tagging query of Checks, step 2, run in the operator's own terminal, prints the VPC's ARN. Then sign out, by steps 5 and 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator).

3. **Freeze Argo CD** (**pending: unwritten dependency**, open point (7)): turn off auto-sync and self-heal on the root Application, then on `wordpress`. The commands are the shared freeze step of `compromised-container.md` (Phase 1 step 7.13), not written yet; they are copied in here in full once it is (improvements list row I1-188), and the drill does not start before then. **Expected:** both Applications show `Auto sync is not enabled`.

### Part 3: Contain and capture the pod

**Risk:** low: the pod leaves its Service and a replacement starts. **Reversible:** the quarantined pod is deleted after Part 8.

**Pending: unwritten dependency** (open point (7)). The steps below are `compromised-container.md`'s shared contain, capture and export steps (Phase 1 step 7.13), not written yet; they are copied in here in full, with their commands and **Expected** results, once it is (improvements list row I1-188), and the drill does not start before then. What they do, on `${pod}`, in order: the label `rl/quarantine=true`, the Rollout's selector label removed, the node cordoned (never drained); the toolkit pod pinned to `${node}` with `nodeName`; `gcore` on the container's processes, the network state, the process list, the writable layer and the pod's YAML, events and image digest; the hashes and the upload with the `forensic-upload` session. **Expected:** each copied step's own result, and a replacement pod `Running` on another node, with `curl` of the site still `200`. On EKS, `tcpdump` from the toolkit pod replaces `talosctl pcap`.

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

    **Pending: decision 6** (open point (9)). The node role is shared by every Karpenter node, so this attach lets all of them register with Systems Manager until Part 8, and it departs from the EKS guide's "remove those roles from the instance" ([Incident response and forensics](https://docs.aws.amazon.com/eks/latest/best-practices/incident-response-and-forensics.html)). The step stands as written only if the operator chooses option A, a controlled deviation; under the recommended option B it becomes a swap of the suspect instance's profile to a forensics-only one, written when the decision is answered.

3. **Wait for the node to register** with Systems Manager (its agent, in Bottlerocket's control container, retries on its own) (**Verifier**):

    ```bash
    id="i-<id>"
    aws ssm describe-instance-information --profile rl-aws-admin --region us-east-1 --filters "Key=InstanceIds,Values=${id}" --query 'InstanceInformationList[].[InstanceId,PingStatus]' --output text
    ```

    **Expected:** `i-<id>  Online`; if nothing prints, run the block again after a minute. Note the time: from step 2 to here is the delay option A of the step 1.5 spec's decision 3 costs, which the drill measures.

4. **Open a session** to the control container, then enable and enter the admin container, as [Bottlerocket's README](https://github.com/bottlerocket-os/bottlerocket#admin-container) documents: "you can enable the admin container from the default control container like this: `enable-admin-container`", then "execute commands from the control container like this: `apiclient exec admin bash`", and "Once you're in the admin container, you can run `sheltie` to get a full root shell in the Bottlerocket host" (its log section runs it as `sudo sheltie`). The README also documents `enter-admin-container` for an interactive session; this runbook uses `apiclient exec admin bash`, the form step 7 uses too (**Verifier**: `start-session`):

    ```bash
    aws ssm start-session --profile rl-aws-admin --region us-east-1 --target i-<id>
    ```

    In the session, one command at a time:

    ```bash
    enable-admin-container
    apiclient exec admin bash
    sudo sheltie
    ```

    **Expected:** the session opens in the control container; the admin container starts, and `apiclient exec admin bash` gives a shell in it; `sheltie` gives a root shell on the host (`id -u` prints `0`).

5. **Get AVML onto the host** (**pending: decision 2**, open point (2)): the commands are written once decision 2 is answered; under its recommended option C, a presigned `GET` URL for the pinned binary in the evidence bucket is made and used in one logged block on the workstation, as step 7 does for the upload. **Expected:** `sha256sum /local/mnt/rl-forensics/avml` prints the pinned checksum.

6. **Capture the memory** from the root shell into `/local/mnt/rl-forensics`, the host folder the admin container sees through its documented bind mount: "Both bootstrap and superpowered host containers are configured with the" `/.bottlerocket/rootfs/mnt` "bind mount that points to" `/mnt` "in the host, which itself is a bind mount of" `/local/mnt` ([Bottlerocket's README](https://github.com/bottlerocket-os/bottlerocket#mount-propagations-in-bootstrap-and-superpowered-containers); the admin container is a superpowered host container) (**Verifier**: the AVML option `--compress`, and the space on `/local`):

    ```bash
    mkdir -p /local/mnt/rl-forensics
    df -h /local
    /local/mnt/rl-forensics/avml --compress "/local/mnt/rl-forensics/$(hostname)-memory.lime.compressed"
    sha256sum /local/mnt/rl-forensics/*-memory.lime.compressed
    ```

    **Expected:** free space on `/local` above the node's memory (4 GiB on a `t3.medium`); AVML ends without an error; a SHA-256 line, written in the notes. An error that names kernel lockdown is open point (4): record it, skip to Part 5, and the capture's gap goes to [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) and to the operator as a decision. Writing the image to `/local` changes the data volume Part 6 snapshots; the notes record the file's path, size and time.

7. **Upload it with a presigned URL** (**pending: decision 3**, open point (3); written for its recommended option B, the `Content-MD5` value signed into the URL). The URL is made on the workstation with the `forensic-upload` session (profile `rl-logs-forensic-upload`, the Log Archive account with `forensic-upload`), valid for 15 minutes, and used in the same block, so no credential reaches the node, the screen or the clipboard: one non-interactive Session Manager command reads the image's MD5 digest in the admin container, the URL is signed with it, and a second command uploads the image from the admin container (not the `sheltie` shell, which is assumed to have no `curl`), which sees the host's `/local/mnt` at `/.bottlerocket/rootfs/mnt` through the bind mount step 6 quotes. `apiclient exec admin` is documented in [Bottlerocket's README](https://github.com/bottlerocket-os/bottlerocket#admin-container). **Not documented: check on the screen** before the drill: the `AWS-StartNonInteractiveCommand` session document (Session Manager's [session document schema](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-schema.html) documents the `NonInteractiveCommands` session type, but no page read names this AWS-owned document, its `command` parameter, or its use on Bottlerocket's control container), and `openssl` and `curl` in the admin container (the README names no tools in it; run `apiclient exec admin bash -c 'command -v openssl curl'` in the step 4 session first, and stop if either is missing). **Verifier:** the presigned `put_object` URL with `ContentMD5`, and whether Session Manager's log records the command and so the URL, which has expired by the time anyone reads it. On the workstation, in a second terminal:

    ```bash
    id="i-<id>"
    run_on_node() { aws ssm start-session --profile rl-aws-admin --region us-east-1 --target "${id}" --document-name AWS-StartNonInteractiveCommand --parameters "$(jq -cn --arg s "$1" '{command: ["apiclient exec admin bash -c " + ($s | @sh)]}')"; }
    md5="$(run_on_node 'f=$(ls /.bottlerocket/rootfs/mnt/rl-forensics/*-memory.lime.compressed); printf "md5=%s\n" "$(openssl dgst -md5 -binary "$f" | base64)"' | sed -n 's/^md5=//p' | tr -d '\r')"
    printf 'Content-MD5 %s\n' "${md5}"
    bucket="$(aws s3api list-buckets --profile rl-logs-forensic-upload --query "Buckets[?starts_with(Name, 'rl-org-forensic-evidence-')].Name | [0]" --output text)"
    key="eks/$(date -u +%Y%m%d)/${id}-memory.lime.compressed"
    url="$(AWS_PROFILE=rl-logs-forensic-upload python3 -c 'import sys, boto3; print(boto3.client("s3", region_name="us-east-1").generate_presigned_url("put_object", Params={"Bucket": sys.argv[1], "Key": sys.argv[2], "ContentMD5": sys.argv[3]}, ExpiresIn=900))' "${bucket}" "${key}" "${md5}")"
    run_on_node "f=\$(ls /.bottlerocket/rootfs/mnt/rl-forensics/*-memory.lime.compressed); curl -sS -o /dev/null -w 'http %{http_code}\n' -H 'Content-MD5: ${md5}' --upload-file \"\$f\" '${url}'"
    unset url
    printf '%s\n' "${key}" >>~/rl-forensics/keys
    ```

    **Expected:** `Content-MD5` followed by a 24-character Base64 value, which goes in the notes; then, among the session's start and end lines, `http 200`. Note the time: this is the drill's evidence-uploaded time. A single `PUT` takes at most 5 GB, so a node whose compressed image is larger needs a multipart upload instead, which the drill's notes record.

### Part 5: The kubelet checkpoint API

**Risk:** low. **Reversible:** not needed; a checkpoint only reads the container.

1. **Try a checkpoint** of the quarantined pod's WordPress container through the API server's node proxy (**Verifier**: the kubelet checkpoint API, its `POST` and whether EKS's kubelet enables the `ContainerCheckpoint` feature):

    ```bash
    kubectl create --raw "/api/v1/nodes/${node}/proxy/checkpoint/wordpress/${pod#pod/}/wordpress" -f /dev/null
    ```

    **Expected:** either a JSON answer naming a checkpoint archive under `/var/lib/kubelet/checkpoints/`, or an error such as `checkpointing is disabled` or a `404`. Record the answer in the notes; it goes into [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md) after the drill.

### Part 6: Disk

**Risk:** low. **Reversible:** the snapshots are kept as evidence; they are not part of the demo stack. How long they are kept, and at what cost, is **decision 4, pending the operator** (open point (5)); its recommended option C deletes a drill's snapshots once the checks after the drill pass, and keeps an incident's for 1 year.

1. **Snapshot each of the node's volumes,** tagged `ForensicHold=true` and not `Stack=demo`, so `demo-down` neither destroys them nor, under decision 5's recommended option A (**pending**), counts them as part of the stack (**Verifier**):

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

    **Why the instance keeps running:** AWS advises stopping it first: "If you create a snapshot of a volume that serves as the root device for an Amazon EC2 instance, we recommend that you stop the instance before taking the snapshot", and a snapshot "does not include data that has been cached by applications or the operating system" ([Create Amazon EBS snapshots](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-creating-snapshot.html)). The drill snapshots the volumes of the running instance on purpose: stopping it would end every process and clear its memory, the volatile evidence the investigation still needs, and lose the running state until the node is isolated in Part 7; a running snapshot is crash-consistent, as after a sudden power loss, which is enough for a forensic copy of the disk, and the memory image of Part 4 holds what the cache held. The notes record that the snapshots were taken with the instance running.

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

2. **Turn on termination protection** on an on-demand node. AWS does not allow it on a Spot Instance: "You can't enable termination protection for Spot Instances" ([`modify-instance-attribute`](https://docs.aws.amazon.com/cli/latest/reference/ec2/modify-instance-attribute.html)), and the EKS guide gives the same warning ([Incident response and forensics](https://docs.aws.amazon.com/eks/latest/best-practices/incident-response-and-forensics.html)), so the block reads the instance's lifecycle first and skips the change on a Spot Instance (**Verifier**):

    ```bash
    id="i-<id>"
    life="$(aws ec2 describe-instances --profile rl-aws-admin --region us-east-1 --instance-ids "${id}" --query 'Reservations[0].Instances[0].InstanceLifecycle' --output text)"
    printf 'lifecycle %s\n' "${life}"
    if [ "${life}" = spot ]; then
      printf 'Spot Instance: no termination protection; the evidence rests on the snapshots and the isolation\n'
    else
      aws ec2 modify-instance-attribute --profile rl-aws-admin --region us-east-1 --instance-id "${id}" --disable-api-termination
      aws ec2 describe-instance-attribute --profile rl-aws-admin --region us-east-1 --instance-id "${id}" --attribute disableApiTermination --query 'DisableApiTermination.Value' --output text
    fi
    ```

    **Expected:** on an on-demand node, `lifecycle None` (the field is absent for on-demand instances), then `True`; on a Spot node, `lifecycle spot`, then the line saying there is no termination protection, written in the notes. On a Spot node nothing stops AWS from reclaiming or anyone from terminating the instance, which is why memory came first and the snapshots of Part 6 came before the isolation; if the instance is gone before Part 8, follow Escalation.

3. **Record the log ranges:** in the notes, the VPC flow log and Resolver query log time ranges, from 30 minutes before the alert to now, in UTC, with the interface IDs and addresses from step 1. Both logs are in the Log Archive account, kept 1 year (Phase 3 step 1.3).

### Part 8: The hold, then release

**Risk:** low. **Reversible:** yes.

1. **`demo-down` refuses** while the hold is set. Open the `rl-operator` terminal and sign in, by steps 1 to 4 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator); it stays open, signed in, until step 5. In that terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

    ```bash
    gh workflow run demo-down.yml -R russetleaf/russetleaf-infra
    ```

    **Expected:** `✓ Created workflow_dispatch event for demo-down.yml at main` and the run's address; then, on the workflow's Actions page, `https://github.com/russetleaf/russetleaf-infra/actions/workflows/demo-down.yml` (signed in on `https://github.com` as the operator's personal GitHub account), the newest run fails at its first step with `Forensic hold set: release it with the forensic-hold workflow before demo-down`, and destroys nothing.

2. **The safety net alerts without tearing down:** save the repository variable `DEMO_MAX_HOURS` to a file in `rl-operator`'s home folder, set it to `0` and run the safety net by hand (the workflow's file name is set when step 5.1 builds it), in the `rl-operator` terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply). The block changes the variable and starts the run only once the saved value is checked, since each command after the check is chained to it with `&&`:

    ```bash
    gh variable get DEMO_MAX_HOURS -R russetleaf/russetleaf-infra >~/demo-max-hours
    test -s ~/demo-max-hours && printf 'saved %s\n' "$(cat ~/demo-max-hours)" \
      && gh variable set DEMO_MAX_HOURS -R russetleaf/russetleaf-infra --body 0 \
      && gh workflow run demo-safety-net.yml -R russetleaf/russetleaf-infra
    ```

    **Expected:** `saved <hours>`, the value in force before the drill, which the operator writes in the notes by hand (the value is not secret; `rl-operator` cannot write to the notes); then the line `gh variable set` prints for the change (on screen; not in the manual), then `✓ Created workflow_dispatch event for demo-safety-net.yml at main` and the run's address. If `saved` does not print, nothing after it ran: the variable is unchanged and no run started; stop and find the value in the repository's settings. Then messages in `#rl-costs` and `#rl-critical`, and the stack still up (`kubectl get nodes`, in the operator's own terminal, answers).

3. **Restore `DEMO_MAX_HOURS`** from the saved value, in the `rl-operator` terminal (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

    ```bash
    gh variable set DEMO_MAX_HOURS -R russetleaf/russetleaf-infra --body "$(cat ~/demo-max-hours)"
    gh variable get DEMO_MAX_HOURS -R russetleaf/russetleaf-infra
    ```

    **Expected:** the value printed is the one saved in step 2, as written in the notes.

4. **Turn off termination protection and detach the policy,** in the operator's own terminal (**Verifier**):

    ```bash
    id="i-<id>"
    life="$(aws ec2 describe-instances --profile rl-aws-admin --region us-east-1 --instance-ids "${id}" --query 'Reservations[0].Instances[0].InstanceLifecycle' --output text)"
    [ "${life}" = spot ] || aws ec2 modify-instance-attribute --profile rl-aws-admin --region us-east-1 --instance-id "${id}" --no-disable-api-termination
    acct="$(aws sts get-caller-identity --profile rl-aws-break-glass --query Account --output text)"
    aws iam detach-role-policy --profile rl-aws-break-glass --role-name rl-aws-karpenter-node --policy-arn "arn:aws:iam::${acct}:policy/rl-aws-node-ssm-incident"
    aws iam list-entities-for-policy --profile rl-aws-admin --policy-arn "arn:aws:iam::${acct}:policy/rl-aws-node-ssm-incident" --query '[PolicyRoles,PolicyUsers,PolicyGroups]' --output text
    ```

    **Expected:** no output from the commands that change the instance and the role (on a Spot node, the termination protection change is skipped, as in Part 7, step 2), and none from the last: the policy is attached to nothing.

5. **Release the hold** (open point (1), as Part 2, step 2), in the `rl-operator` terminal from step 1 (not logged, the interim until decision 27 is answered; the operator reports the result in the reply):

    ```bash
    gh workflow run forensic-hold.yml -R russetleaf/russetleaf-infra -f action=release
    rm -f ~/demo-max-hours
    ```

    **Expected:** the release message in `#rl-security`; the tagging query of Checks, step 2, run in the operator's own terminal, prints nothing (under decision 5's recommended option A, **pending**, it counts only the stack's resources; the snapshots of Part 6 keep their tag and are not part of the stack). Then sign out, by steps 5 and 6 of [GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator).

6. **Turn Argo CD's automation back on** and delete the quarantined pod (**pending: unwritten dependency**, open point (7)), once the evidence is checked (Checks after the drill). The commands are the hand-off step of `compromised-container.md` (Phase 1 step 7.13), not written yet; they are copied in here in full once it is (improvements list row I1-188). Then run `demo-down` at the demo's end as usual. **Expected:** `demo-down` completes.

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

**Expected:** the same SHA-256 as Part 4, step 6; the snapshots `completed`. What then happens to the snapshots is **decision 4, pending the operator**: under its recommended option C, a drill's snapshots are deleted here, by ID from the notes, once these checks pass. The marker from Part 1 is searched for in the image during the analysis, with the AVML tools to decompress it, after the drill, from a machine that the `forensic-read` session downloads to; finding it is the drill's memory test. Write in the decision log the time from the alert to the upload in Part 4, step 7, and the registration delay of Part 4, step 3; record the checkpoint result in [ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md); and correct this runbook and `compromised-container.md` wherever the drill differed.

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

- AWS CLI: [`get-resources`](https://docs.aws.amazon.com/cli/latest/reference/resourcegroupstaggingapi/get-resources.html), [`list-entities-for-policy`](https://docs.aws.amazon.com/cli/latest/reference/iam/list-entities-for-policy.html), [`attach-role-policy`](https://docs.aws.amazon.com/cli/latest/reference/iam/attach-role-policy.html), [`detach-role-policy`](https://docs.aws.amazon.com/cli/latest/reference/iam/detach-role-policy.html), [`describe-instance-information`](https://docs.aws.amazon.com/cli/latest/reference/ssm/describe-instance-information.html), [`start-session`](https://docs.aws.amazon.com/cli/latest/reference/ssm/start-session.html), [`create-snapshot`](https://docs.aws.amazon.com/cli/latest/reference/ec2/create-snapshot.html), [`modify-network-interface-attribute`](https://docs.aws.amazon.com/cli/latest/reference/ec2/modify-network-interface-attribute.html), [`describe-instances`](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-instances.html) (the `InstanceLifecycle` field, Part 7, step 2)
- AWS: [Uploading objects to an Object Lock enabled bucket](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html#object-lock-put-object) (open point (3)), [Uploading objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/PresignedUrlUploadObject.html), [Logging session activity](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-logging.html)
- AWS Systems Manager: the `AWS-StartNonInteractiveCommand` session document (not documented in the pages read; checked on the screen) and what Session Manager logs of a non-interactive command (Part 4, step 7)
- Bottlerocket: the tools in the admin container (`openssl`, `curl`; not documented in the README; checked on the screen), and the kernel lockdown setting (open point (4))
- Microsoft: [AVML](https://github.com/microsoft/avml) (`acquire --compress`, its memory sources, open point (2) on where the binary comes from)
- Kubernetes: [Kubelet Checkpoint API](https://kubernetes.io/docs/reference/node/kubelet-checkpoint-api/)
- Falco: the terminal-shell rule that Part 1 relies on
- GitHub CLI: [`gh auth login`](https://cli.github.com/manual/gh_auth_login) run with `--web` inside a `sudo -iu rl-operator` terminal, [`gh auth logout`](https://cli.github.com/manual/gh_auth_logout), and the scopes [`gh workflow run`](https://cli.github.com/manual/gh_workflow_run), [`gh variable get`](https://cli.github.com/manual/gh_variable_get) and [`gh variable set`](https://cli.github.com/manual/gh_variable_set) need ([GitHub CLI jobs in `rl-operator`](#github-cli-jobs-in-rl-operator))

## References

- AWS: ["Object Lock considerations"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html) ("The `Content-MD5` or `x-amz-sdk-checksum-algorithm` header is required for any request to upload an object with a retention period configured using Object Lock."), checked 2026-12-29
- AWS CLI: [`modify-instance-attribute`](https://docs.aws.amazon.com/cli/latest/reference/ec2/modify-instance-attribute.html) ("You can't enable termination protection for Spot Instances."), checked 2026-12-29
- AWS: ["Create Amazon EBS snapshots"](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-creating-snapshot.html) ("If you create a snapshot of a volume that serves as the root device for an Amazon EC2 instance, we recommend that you stop the instance before taking the snapshot."), checked 2026-12-29
- AWS: [Amazon EKS Best Practices Guide, "Incident response and forensics"](https://docs.aws.amazon.com/eks/latest/best-practices/incident-response-and-forensics.html) ("remove those roles from the instance to prevent further damage from the attack"; "You cannot enable termination protection on a Spot instance."), checked 2026-12-29
- AWS: ["Session document schema"](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-schema.html) (the `sessionType` values include `NonInteractiveCommands`; the page does not name `AWS-StartNonInteractiveCommand`), checked 2026-12-29
- Bottlerocket: [README](https://github.com/bottlerocket-os/bottlerocket) ("Once you've enabled the admin container, you can either access it through SSH or execute commands from the control container like this:" `apiclient exec admin bash`; "Once you're in the admin container, you can run `sheltie` to get a full root shell in the Bottlerocket host."; the bind mount of `/local/mnt` at `/.bottlerocket/rootfs/mnt` in superpowered host containers, quoted in Part 4, step 6), checked 2026-12-29
- GitHub: ["Authorizing OAuth apps"](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) (the device flow's `expires_in`: "The default is 900 seconds or 15 minutes."; no buttons named on the device page); GitHub CLI: ["gh auth status"](https://cli.github.com/manual/gh_auth_status) (`--json hosts`, `--active`, `--hostname`) and its source, [`pkg/cmd/auth/status/status.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/auth/status/status.go) (the `hosts` object, keyed by host, each account with `login` and `active`), and [`pkg/cmd/workflow/run/run.go`](https://github.com/cli/cli/blob/trunk/pkg/cmd/workflow/run/run.go) (on a terminal, `Created workflow_dispatch event for <workflow> at <ref>`, then the run's address), checked 2026-12-31
- Microsoft: ["AVML - Acquire Volatile Memory for Linux"](https://github.com/microsoft/avml) ("If the kernel feature kernel_lockdown is enabled, AVML will not be able to acquire memory."; with no source given, it "tries `/proc/kcore`, then `/dev/crash`, then `/dev/mem` until validation succeeds"), checked 2026-12-29
