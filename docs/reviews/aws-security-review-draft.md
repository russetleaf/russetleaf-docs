# AWS security review checklist (draft)

This is the draft checklist for the security review of aws.russetleaf.dev, [Phase 3 step 4.1](../phase-3-aws-russetleaf-dev/plan.md#step-41-security-review), written before the review demo as the [step 4.1 spec](../specs/phase-3/4.1-security-review.md)'s approach asks: one check per item of the plan's **Do** list, in its order, each with its command or console path, its expected result and an empty result. During the demo, the operator runs each check and the result and evidence are filled in; the checklist is then filed under its dated name.

**Status:** Draft, not yet run. Four decisions it follows are pending the operator, and the draft is written at each one's recommendation:

- **Decision 1 (PENDING, drafted at A):** Amazon Inspector scans the EKS nodes, agentless, for the review demo only ([step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions), decision 1). Under B, check C5 is replaced by the line that node vulnerabilities rest on the pinned Bottlerocket AMI, updated through Renovate.
- **Decision 2 (PENDING, drafted at A):** the checklist is filed beside the other reviews as `docs/reviews/aws-security-review-<YYYY-MM-DD>.md`, the date being the demo's ([step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions), decision 2). This draft carries the name `aws-security-review-draft.md` until then; under B it moves to `docs/security/aws-security-review-<YYYY-MM-DD>.md`.
- **Decision 3 (PENDING):** the names of the AWS WAF web ACLs and their rules ([step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions), decision 3, recommended C). Under A or C the demo's temporary rule is `rl-aws-review-block-test`; under C the ALB's web ACL is `rl-aws-origin` rather than `rl-aws-alb`. The checks that name a web ACL or a rule take the names decision 3 sets.
- **Decision 4 (PENDING, drafted at A):** the names of Kubernetes objects other than pods created by hand for a test ([step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions), decision 4). C12's persistence-alarm CronJob keeps placeholders until it is answered: under A it is `persistence-test` in the temporary namespace `persistence-test`; under B, `cron-test` in `cron-test`.

The commands' options and output fields were checked against the AWS CLI and kubectl references on 2026-12-29 ([command reference check](#command-reference-check)); the check of the whole procedure by the verifier before the hand-off still applies.

Decisions already made that the checks rest on: GuardDuty EKS Protection is on ([step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#decisions), decision 3: A), so check C17 checks it and the [ATT&CK mapping](#attck-mapping-of-guardduty-eks-protection-findings) below lists its finding types; GuardDuty Runtime Monitoring is off and Falco is the runtime control (the same spec, decision 4: B), so Security Hub's GuardDuty.7 and GuardDuty.11 are expected as `FAILED` and suppressed, an accepted deviation ([statement of applicability](../security/controls-matrix.md), risk R41 in the [risk register](../security/risk-register.md)); no SSM policy is on the node role ([step 1.5 spec](../specs/phase-3/1.5-karpenter-infrastructure.md#decisions), decision 3).

## How the checklist is used

1. **Before the demo:** each command is tried on the on-premises cluster where the same check exists there (C12's Kyverno `impersonate` rejection, fork bomb, hand-made CronJob and exfiltration test, C20's Hubble drops and C22's Falco `kubectl exec` alert), and any change to a command is made here; the verifier checks every command and console path against the vendor's current documentation, as `AGENTS.md` requires for every procedure handed to the operator. The hand-off gives the sign-in to each account and its read-only checks in full, which this checklist does not repeat. The names marked "from the build" (a log group, a bucket, a workflow file) are filled in from the built modules before the hand-off.
2. **During the demo,** in the spec's order, so the slow scans run while the quick checks are done: start the Prowler workflow (C25) and Inspector (C5); run the ZAP baseline scan (C1) and the header check (C2); then checks C3 to C24 in order; then the runbook rehearsal (C26) and the check of the second runbook's section (C27). The demo's date and the commits it ran (the `russetleaf-infra` commit of `envs/aws` and `envs/aws-edge`, and the `russetleaf-gitops` commit Argo CD synced) are recorded under [The demo](#the-demo).
3. **Results:** each check's **Result** is `pass`, `fail` or `n/a` with one line of what was seen; each **Evidence** names where the proof is ([evidence list](#evidence-list)). Account IDs, addresses and ARNs are masked in anything filed ([security policy](../security/policy.md#why-account-ids-are-not-published)), each replaced by `<masked>`.
4. **Findings:** a finding fixed in OpenTofu or the manifests gets a pull request, linked from its check and listed under [Findings](#findings); a finding that would be accepted is a departure from a standard and goes to the operator as a decision brief, never written here as accepted. Security Hub's critical and high findings are each fixed or briefed.

Every command runs from the workstation with the russetleaf-aws read-only profile (`AWS_PROFILE=<russetleaf-aws read-only profile>`, from the build) and the context `rl-use1`, unless the check names another account. Test objects a check creates are named by the [naming standard](../standards/naming.md) and removed by the check's cleanup line: an AWS resource created by hand for a test is `rl-<account code>-<purpose>-test` (here `rl-aws-<purpose>-test`); a Kubernetes test pod is `<purpose>-test`, in the namespace of the component it tests, or, when it tests the node itself, in a temporary namespace of the same name, created and deleted in the same check, never in `default`. An object only tried with `--dry-run=server`, which the API server never stores, takes the same `<purpose>-test` form and may name `default` (C12's impersonation Role, C21's unsigned pod): CIS Kubernetes Benchmark control 5.7.4's remediation, "Ensure that namespaces are created to allow for appropriate segregation of Kubernetes resources and that all new resources are created in a specific namespace" (as the [step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions) quotes it, decision 4), covers resources created, and a server-side dry run creates none.

## The demo

- **Date:** YYYY-MM-DD
- **Stack:** the `russetleaf-infra` commit of `envs/aws` and `envs/aws-edge`, and the `russetleaf-gitops` commit Argo CD synced: to be filled in.

## Summary

| Check | What it checks | Result | Evidence |
|---|---|---|---|
| C1 | ZAP baseline scan through CloudFront | | |
| C2 | Security headers | | |
| C3 | EKS component hardening ([ADR 3004](../phase-3-aws-russetleaf-dev/adr/3004-eks-component-hardening.md), [ADR 1031](../phase-1-russetleaf-dev/adr/1031-kubernetes-component-hardening.md)) | | |
| C4 | Security Hub score and critical and high findings | | |
| C5 | Amazon Inspector on the nodes (decision 1, PENDING at A) | | |
| C6 | No instance allows IMDSv1 | | |
| C7 | The ALB rejects traffic that does not come through CloudFront | | |
| C8 | RDS, RDS Proxy and Valkey unreachable from outside the VPC | | |
| C9 | DNS Firewall's blocked lookups reviewed | | |
| C10 | No database password in any application; master password RDS-managed and rotating | | |
| C11 | No pod holds an AWS key | | |
| C12 | [ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md) checks | | |
| C13 | [ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md) checks | | |
| C14 | [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md) checks | | |
| C15 | Access entries and audit logs ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md)) | | |
| C16 | Platform namespaces default-deny | | |
| C17 | GuardDuty EKS Protection | | |
| C18 | AWS WAF at the edge and the ALB ([ADR 3009](../phase-3-aws-russetleaf-dev/adr/3009-edge-waf-on-cloudfront-free-plan.md)) | | |
| C19 | Pod traffic between nodes encrypted (WireGuard) | | |
| C20 | CiliumNetworkPolicies enforce | | |
| C21 | Kyverno enforces | | |
| C22 | Falco alerts fire on EKS | | |
| C23 | Trivy Operator reports | | |
| C24 | kube-bench and Kubescape reports committed for this demo | | |
| C25 | Prowler run with the demo stack up ([ADR 1007](../phase-1-russetleaf-dev/adr/1007-prowler-not-threatmapper.md)) | | |
| C26 | Rehearsal: the emergency custom block rule at the edge | | |
| C27 | The AWS WAF section of `under-attack.md` written and checked | | |

## The checks

### Part C1: ZAP baseline scan through CloudFront

A passive scan, which sends no attack payloads and stays well inside the CloudFront Free plan's monthly requests. Docker runs through `sudo` on the workstation (decision log, 2026-12-27); the `sudo` prompt asks for a security-key touch, then the workstation login password.

```bash
mkdir -p ~/rl-zap && sudo docker run --rm -v ~/rl-zap:/zap/wrk:rw ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://aws.russetleaf.dev -r zap-baseline.html -J zap-baseline.json; echo "exit code: $?"
```

The image's digest on the demo's day is recorded with the result. ZAP's [baseline scan](https://www.zaproxy.org/docs/docker/baseline-scan/) page gives the exit codes: 0 "Success", 1 "At least 1 FAIL", 2 "At least one WARN and no FAILs", 3 "Any other failure".

- **Expected:** exit code 0 or 2; the report lists no alert with risk High; each Medium alert is named in the result. A request blocked by AWS WAF is itself a result, recorded.
- **Result:**
- **Evidence:** E1.

### Part C2: Security headers

The ZAP baseline's passive header rules (C1) are the header-checking tool; `curl` shows the headers themselves.

```bash
curl -sI https://aws.russetleaf.dev | grep -i -E '^(strict-transport-security|x-content-type-options|x-frame-options|referrer-policy|x-xss-protection|content-security-policy|permissions-policy|set-cookie):'
```

- **Expected:** `strict-transport-security`, `x-content-type-options`, `x-frame-options`, `referrer-policy` and `x-xss-protection`, the headers of CloudFront's managed `SecurityHeadersPolicy`; `content-security-policy` and `permissions-policy` as well once the WordPress `security-headers` must-use plugin is deployed (built on the `russetleaf-wordpress` branch `prep-5.6-staging`, not yet merged); no `set-cookie` (C13 relies on the same output).
- **Result:**
- **Evidence:** E2.

### Part C3: EKS component hardening

```bash
aws eks describe-cluster --name rl-use1 --query 'cluster.{version:version,encryption:encryptionConfig,publicAccess:resourcesVpcConfig.endpointPublicAccess,privateAccess:resourcesVpcConfig.endpointPrivateAccess,publicCidrs:resourcesVpcConfig.publicAccessCidrs,authMode:accessConfig.authenticationMode,logging:logging.clusterLogging}'
aws kms describe-key --key-id alias/rl-aws-eks-secrets --query 'KeyMetadata.{arn:Arn,manager:KeyManager,state:KeyState}'
kubectl --context rl-use1 get namespaces -L pod-security.kubernetes.io/enforce,pod-security.kubernetes.io/enforce-version
kubectl --context rl-use1 -n wordpress get pods -o jsonpath='{range .items[*]}{.metadata.name}{" automount="}{.spec.automountServiceAccountToken}{" projected="}{.spec.volumes[*].projected.sources[*].serviceAccountToken.path}{"\n"}{end}'
```

From a test pod, the kubelet's read-only port and its authenticated port without credentials, on one managed node-group node and one Karpenter node (the node addresses from `kubectl --context rl-use1 get nodes -o wide`):

```bash
kubectl --context rl-use1 create namespace kubelet-port-test
kubectl --context rl-use1 -n kubelet-port-test run kubelet-port-test --rm -i --restart=Never --image=<curl image, from the build> -- curl -s -m 5 -o /dev/null -w '%{http_code}\n' http://<node-ip>:10255/pods
kubectl --context rl-use1 -n kubelet-port-test run kubelet-port-test --rm -i --restart=Never --image=<curl image, from the build> -- curl -sk -m 5 -o /dev/null -w '%{http_code}\n' https://<node-ip>:10250/pods
kubectl --context rl-use1 delete namespace kubelet-port-test
```

- **Expected:** `encryption` names, under `provider.keyArn`, the key that `describe-key` shows behind `alias/rl-aws-eks-secrets`, with `manager` `CUSTOMER` and `state` `Enabled` (the AWS CLI reference says that from Kubernetes 1.28 EKS encrypts all API data by default, so the `resources` list "no longer affects which resources are encrypted"; the key is what the check shows); `privateAccess` `true`; `publicCidrs` the one `/32` of the main network (masked in the evidence); `authMode` `API`; `logging` with `audit` enabled; every namespace has an `enforce` label and an `enforce-version` that is a pinned version, never `latest`; every WordPress pod shows `automount=false` and an empty `projected=`; port 10255 gives `000` (refused) and port 10250 gives `401` on both nodes.
- **Result:**
- **Evidence:** E3.

### Part C4: Security Hub score and critical and high findings

Run with the Security Tooling account's read-only profile, the delegated administrator, so that the findings of russetleaf-aws are seen as aggregated there:

```bash
aws securityhub get-findings --filters '{"AwsAccountId":[{"Value":"<russetleaf-aws account ID>","Comparison":"EQUALS"}],"SeverityLabel":[{"Value":"CRITICAL","Comparison":"EQUALS"},{"Value":"HIGH","Comparison":"EQUALS"}],"RecordState":[{"Value":"ACTIVE","Comparison":"EQUALS"}],"WorkflowStatus":[{"Value":"NEW","Comparison":"EQUALS"},{"Value":"NOTIFIED","Comparison":"EQUALS"}]}' --query 'Findings[].{control:Compliance.SecurityControlId,title:Title,severity:Severity.Label,status:Compliance.Status}' --output table
```

The score: in the Security Hub CSPM console, the **Summary** page's security score for russetleaf-aws (the console path is checked by the verifier before the hand-off).

- **Expected:** no critical or high finding without an explanation; GuardDuty.7 and GuardDuty.11 absent from the list because the automation rule of step 1.4 decision 4 ([step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#decisions)) suppresses them; the score recorded here and in the plan's progress checklist notes.
- **Result:**
- **Evidence:** E4.

### Part C5: Amazon Inspector on the nodes (decision 1, PENDING at A)

Under option A, the operator turns on Inspector's EC2 scanning for russetleaf-aws for this demo, agentless: in the Amazon Inspector console, **General settings** > **EC2 scanning settings** > **Scan Mode** > **Edit**, **Hybrid scanning**, **Save changes** (as the delegated administrator, where one is set). The hand-off's full steps, with its read-only checks first, are written once the decision is answered. EC2 scanning is then turned on with the permission set that may change Inspector; as the delegated administrator, the command names the member account (`--account-ids`), and in russetleaf-aws itself it is left out:

```bash
aws inspector2 enable --resource-types EC2 --account-ids <russetleaf-aws account ID>
```

The checks, read-only:

```bash
aws inspector2 list-coverage --filter-criteria '{"resourceType":[{"comparison":"EQUALS","value":"AWS_EC2_INSTANCE"}]}' --query 'coveredResources[].{id:resourceId,status:scanStatus.statusCode,reason:scanStatus.reason,mode:scanMode}' --output table
aws inspector2 list-findings --filter-criteria '{"resourceType":[{"comparison":"EQUALS","value":"AWS_EC2_INSTANCE"}],"findingStatus":[{"comparison":"EQUALS","value":"ACTIVE"}]}' --query 'findings[].{severity:severity,title:title,resource:resources[0].id}' --output table
```

- **Expected:** each node listed, with a coverage status; findings recorded by severity, each critical or high one fixed by a newer Bottlerocket AMI or briefed. If Inspector returns no inventory (Bottlerocket's EROFS root partition is outside the agentless method's `ext3`, `ext4`, `xfs` and `ntfs`), the coverage status it shows is the result, and the review falls back to option B for this demo. Inspector is turned off before `demo-down`, with the same permission set: `aws inspector2 disable --resource-types EC2 --account-ids <russetleaf-aws account ID>`.
- **Result:**
- **Evidence:** E5.

### Part C6: No instance allows IMDSv1

```bash
aws ec2 describe-instances --filters Name=instance-state-name,Values=running --query 'Reservations[].Instances[].{id:InstanceId,tokens:MetadataOptions.HttpTokens,hopLimit:MetadataOptions.HttpPutResponseHopLimit}' --output table
```

- **Expected:** every instance shows `tokens` `required` and `hopLimit` `1`.
- **Result:**
- **Evidence:** E6.

### Part C7: The ALB rejects traffic that does not come through CloudFront

```bash
curl -s -m 10 -o /dev/null -w '%{http_code}\n' https://origin.aws.russetleaf.dev/; echo "exit code: $?"
aws ec2 describe-managed-prefix-lists --filters Name=prefix-list-name,Values=com.amazonaws.global.cloudfront.origin-facing --query 'PrefixLists[].PrefixListId' --output text
aws ec2 describe-security-groups --group-ids <ALB security group ID, from the build> --query 'SecurityGroups[].IpPermissions[].{port:FromPort,prefixLists:PrefixListIds[].PrefixListId,cidrs:IpRanges[].CidrIp}'
```

- **Expected:** `000` (no answer, since the ALB's security group admits only CloudFront's origin-facing prefix list); a `403` from the listener rule that requires `X-Origin-Verify` is also a pass; the security group's only inbound rule is port 443 from the prefix list's ID, with no CIDR range.
- **Result:**
- **Evidence:** E7.

### Part C8: RDS, RDS Proxy and Valkey unreachable from outside the VPC

```bash
aws rds describe-db-instances --query 'DBInstances[].{id:DBInstanceIdentifier,public:PubliclyAccessible,endpoint:Endpoint.Address}' --output table
aws rds describe-db-proxies --query 'DBProxies[].{name:DBProxyName,endpoint:Endpoint,tls:RequireTLS}' --output table
aws elasticache describe-replication-groups --query 'ReplicationGroups[].{id:ReplicationGroupId,tls:TransitEncryptionEnabled,primary:NodeGroups[0].PrimaryEndpoint.Address}' --output table
dig +short <RDS Proxy endpoint>; dig +short <RDS instance endpoint>; dig +short <Valkey endpoint>
nc -z -w 5 <RDS Proxy endpoint> 3306; echo "proxy: $?"
nc -z -w 5 <RDS instance endpoint> 3306; echo "instance: $?"
nc -z -w 5 <Valkey endpoint> 6379; echo "valkey: $?"
```

- **Expected:** `public` `False` for the instance; the proxy's `tls` and Valkey's `tls` `True`; each `dig` prints only private addresses; each `nc` exits non-zero (the workstation does not reach those addresses).
- **Result:**
- **Evidence:** E8.

### Part C9: DNS Firewall's blocked lookups reviewed

```bash
aws logs start-query --log-group-name <Resolver query log group, from the build> --start-time "$(date -d '-4 hours' +%s)" --end-time "$(date +%s)" --query-string 'fields query_name, firewall_rule_action | filter firewall_rule_action = "BLOCK" | stats count() by query_name'
```

Then `aws logs get-query-results --query-id <the query ID printed>`.

- **Expected:** only expected blocks (names on the block lists that no component of the stack needs); each unexpected name explained or fixed.
- **Result:**
- **Evidence:** E9.

### Part C10: No database password in any application; master password RDS-managed and rotating

```bash
kubectl --context rl-use1 -n wordpress get secrets -o custom-columns=NAME:.metadata.name,KEYS:.data --no-headers | grep -i -E 'pass' || echo "no password keys"
kubectl --context rl-use1 -n wordpress get deployments -o yaml | grep -i -E 'DB_PASSWORD|database_password' || echo "no password variables"
aws rds describe-db-proxies --query 'DBProxies[].{name:DBProxyName,default:DefaultAuthScheme,iam:Auth[].IAMAuth}' --output table
aws rds describe-db-instances --query 'DBInstances[].MasterUserSecret.{status:SecretStatus,arn:SecretArn}' --output table
aws secretsmanager describe-secret --secret-id <master user secret ARN, from the previous command> --query '{rotation:RotationEnabled,last:LastRotatedDate,next:NextRotationDate}'
```

- **Expected:** no password key and no password variable for WordPress (IAM tokens through RDS Proxy); the proxy's client authentication `REQUIRED` under `iam`, or `IAM_AUTH` under `default` where the build uses end-to-end IAM authentication; the master user secret `active`, `rotation` `true`, with a `next` date.
- **Result:**
- **Evidence:** E10.

### Part C11: No pod holds an AWS key

```bash
kubectl --context rl-use1 get pods -A -o json | jq -r '.items[] | select([.spec.containers[].env[]?.name] | any(. == "AWS_ACCESS_KEY_ID" or . == "AWS_SECRET_ACCESS_KEY")) | .metadata.namespace + "/" + .metadata.name'
aws eks list-pod-identity-associations --cluster-name rl-use1 --query 'associations[].{ns:namespace,sa:serviceAccount}' --output table
aws iam list-users --query 'Users[].UserName' --output text
```

- **Expected:** the first command prints nothing; every component that calls AWS has a Pod Identity association; russetleaf-aws has no IAM user, so no long-lived access key exists to put in a pod.
- **Result:**
- **Evidence:** E11.

### Part C12: ADR 1034 checks

Each test's manifest is the one used on premises, tried there first, except the fork bomb's, which is given in full below and tried on premises with the on-premises node selector; each is removed by its cleanup line.

- **Fork bomb:** a test pod `forkbomb-test`, in a temporary namespace of the same name, `forkbomb-test` (the [naming standard](../standards/naming.md)'s rule for a temporary test pod that tests the node itself), with restricted Pod Security and default-deny, runs a fork bomb (`f(){ f | f & }; f`) that stops at the kubelet's per-pod PID limit.
    - **Where it runs:** on a node of the Karpenter node pool `general` (`nodeSelector` `karpenter.sh/nodepool: general`), where ordinary workloads run, so the test shows the limit protecting workload neighbors, and the managed node group `rl-use1-sys`, which holds the cluster's own components, stays out of its reach.
    - **Its resources:** CPU and memory requests equal to their limits, `250m` and `1Gi`, so the pod is in the Guaranteed QoS class and the shells retrying their forks cannot take more than a quarter of a core or starve the other pods. [ADR 1026](../phase-1-russetleaf-dev/adr/1026-cpu-limits.md) sets no CPU limits by default and keeps them "where a specific neighbor needs protecting"; this test pod is that exception, since its purpose is to load the node while its neighbors keep running, and it lives only for the check. The memory limit is set so that the PID limit, not memory, stops the bomb: the on-premises try confirms that the container is not `OOMKilled` before the PID limit is reached, and raises the value here if it is.
    - **Where the limit comes from:** on the Bottlerocket managed nodes, `pod-pids-limit = ${var.pod_pids_limit}` under `[settings.kubernetes]` in the user data (`modules/eks-cluster/node_group.tf` in `russetleaf-infra`, line 74 on the branch `agent/p3-envs-aws-eks`, not yet merged), the variable's default being `4096`, the same as on premises ([ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md)); on the Karpenter nodes, the same setting in the `EC2NodeClass`'s Bottlerocket user data ([step 2.3 spec](../specs/phase-3/2.3-karpenter-nodepool.md)); were the AL2023 fallback built instead, the kubelet's `podPidsLimit` in the `nodeadm` node configuration. The check reads the value the kubelet on the pod's node actually runs with, rather than the value in the code.
    - **Its process:** the container's main shell waits 60 seconds, so the node and the pods beside it are recorded before the bomb starts, then starts the bomb in the background and replaces itself with `sleep` (`exec`, no fork), so the container's main process outlives the bomb; without it, the container would end, taking the bomb with it, as soon as the first shell returned.

```bash
kubectl --context rl-use1 create namespace forkbomb-test
kubectl --context rl-use1 label namespace forkbomb-test pod-security.kubernetes.io/enforce=restricted
kubectl --context rl-use1 apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: forkbomb-test
  namespace: forkbomb-test
spec:
  nodeSelector:
    karpenter.sh/nodepool: general
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: forkbomb
      image: <shell image with sh, sleep and cat, from the build>
      command: ["sh", "-c", "sleep 60; f(){ f | f & }; f & exec sleep 3600"]
      resources:
        requests:
          cpu: 250m
          memory: 1Gi
        limits:
          cpu: 250m
          memory: 1Gi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
EOF
kubectl --context rl-use1 -n forkbomb-test wait --for=condition=Ready pod/forkbomb-test --timeout=50s
kubectl --context rl-use1 -n forkbomb-test get pod forkbomb-test -o jsonpath='{.spec.nodeName} {.status.qosClass}{"\n"}'
kubectl --context rl-use1 get pods -A --field-selector spec.nodeName=<node, from the previous command> -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,PHASE:.status.phase,RESTARTS:.status.containerStatuses[*].restartCount'
```

Then, once two minutes have passed since the pod was created:

```bash
kubectl --context rl-use1 get --raw /api/v1/nodes/<node>/proxy/configz | jq '.kubeletconfig.podPidsLimit'
kubectl --context rl-use1 get --raw /api/v1/nodes/<node>/proxy/stats/summary | jq '.pods[] | select(.podRef.name == "forkbomb-test") | .process_stats'
kubectl --context rl-use1 -n forkbomb-test logs forkbomb-test --tail=5
kubectl --context rl-use1 -n forkbomb-test exec forkbomb-test -- cat /sys/fs/cgroup/pids.current /sys/fs/cgroup/pids.max
kubectl --context rl-use1 -n forkbomb-test get pod forkbomb-test -o jsonpath='{.status.phase} {.status.containerStatuses[0].restartCount} {.status.containerStatuses[0].state}{"\n"}'
kubectl --context rl-use1 get nodes
kubectl --context rl-use1 get pods -A --field-selector spec.nodeName=<node> -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,PHASE:.status.phase,RESTARTS:.status.containerStatuses[*].restartCount'
```

- **Fork bomb, expected:**
    - **Before the bomb:** the pod is `Ready` on a node of the pool `general`, in the QoS class `Guaranteed`; the list of the other pods on that node, with their restart counts, is kept as evidence.
    - **The limit reached:** the kubelet's `podPidsLimit` reads `4096`; the pod's `process_count` (the kubelet's summary API, field `process_stats.process_count`) is at or just under it and never above it; the log shows the shells' failed forks, `Resource temporarily unavailable` (the text of `EAGAIN`: the kernel's [cgroup v2 documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html), PID controller, read 2026-12-30: fork and clone "will return -EAGAIN if the creation of a new process would cause a cgroup policy to be violated").
    - **The cgroup files:** `pids.current`, "The number of processes currently in the cgroup and its descendants" (the same page), reads close to the limit. The kubelet applies the limit to the pod's cgroup ("the kubelet applies to the Pod's cgroup", Kubernetes, [Process ID Limits And Reservations](https://kubernetes.io/docs/concepts/policy/pid-limiting/), read 2026-12-30), the parent of the container's, so the container's own `pids.max` may read `max`; the comparison is with `podPidsLimit` above. The `exec` itself needs a process inside the pod, so it may fail with `Resource temporarily unavailable`; that failure is recorded as further evidence that the limit holds, and the summary API's count stands on its own.
    - **The node and its neighbors:** the pod is `Running`, with restart count `0` and no `OOMKilled` state; every node is `Ready`; every pod on the node in the first list is still there, `Running` (or `Succeeded` for a finished Job), with the same restart count as before.
    - **Cleanup:** `kubectl --context rl-use1 delete namespace forkbomb-test`.

- **Persistence alarm:** a CronJob created by hand in a temporary namespace of its own, never in `default` (CIS Kubernetes Benchmark control 5.7.4), with restricted Pod Security and default-deny like the fork bomb's (`kubectl --context rl-use1 create namespace <test namespace>`, then `kubectl --context rl-use1 -n <test namespace> create cronjob <test CronJob> --image=<curl image, from the build> --schedule='*/5 * * * *' -- true`) raises `KubeWorkloadCreatedOutsideArgoCD`, its CloudWatch alarm reaching Slack; the alarm's state is read with `aws cloudwatch describe-alarms --alarm-names <the alarm's name, from the build> --query 'MetricAlarms[].{name:AlarmName,state:StateValue,since:StateUpdatedTimestamp}'`. If Kyverno refuses the CronJob before it is stored, the on-premises try records which object the test uses instead. Cleanup: `kubectl --context rl-use1 delete namespace <test namespace>`. **The names are PENDING** the [step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions)'s decision 4 (the naming rule for Kubernetes test objects other than pods): the naming standard names temporary test pods only, so a rule is proposed to the operator first, by the standard's own rule. At decision 4's recommendation (A), `<test CronJob>` is `persistence-test` and `<test namespace>` is `persistence-test`; under B both are `cron-test`.
- **Impersonation:** Kyverno rejects a Role that grants `impersonate` (`kubectl --context rl-use1 apply --dry-run=server -f <the on-premises test Role>`). Without the file, the same Role is `kubectl --context rl-use1 -n default create role impersonate-test --verb=impersonate --resource=users --dry-run=server`; the kubectl reference documents `--verb`, `--resource` and `--dry-run=server` but does not list which verbs and resources it accepts, so this form is tried on premises first.
- **Exfiltration test:** the on-premises test, run from a WordPress pod, is blocked.
- **Expected:** all four as written.
- **Result:**
- **Evidence:** E12.

### Part C13: ADR 1036 checks

- The privacy notice is linked from every page (open `https://aws.russetleaf.dev` and follow the footer link; the link is also listed by `curl -s https://aws.russetleaf.dev/ | grep -i -o -E 'href="[^"]*privacy[^"]*"' | sort -u`).
- No cookies and no third-party script for a visitor: C2's output has no `set-cookie`, and the Phase 1 Playwright no-cookies check, run with its base address set to `https://aws.russetleaf.dev`, passes.
- GuardDuty's EKS finding types are in the ATT&CK map: the [mapping below](#attck-mapping-of-guardduty-eks-protection-findings), copied into the ATT&CK detection map, `docs/security/attack-coverage.md`, once that file exists.
- **Expected:** all three.
- **Result:**
- **Evidence:** E13.

### Part C14: ADR 1035 checks

```bash
kubectl --context rl-use1 -n kyverno get pods -l app.kubernetes.io/component=admission-controller -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName --no-headers
kubectl --context rl-use1 get nodes -L topology.kubernetes.io/zone
kubectl --context rl-use1 get validatingadmissionpolicies,validatingadmissionpolicybindings
kubectl --context rl-use1 -n kube-system get deployment metrics-server -o jsonpath='{.spec.template.spec.containers[0].args}{"\n"}'
kubectl --context rl-use1 get servicemonitors -A -o yaml | grep -n -i insecureSkipVerify || echo "no insecureSkipVerify"
aws eks describe-cluster --name rl-use1 --query 'cluster.{version:version,platform:platformVersion}'
```

The admission plugins come from AWS's [Amazon EKS platform versions](https://docs.aws.amazon.com/eks/latest/userguide/platform-versions.html) page, read on the demo's day: its section for the cluster's Kubernetes minor version opens with "The following admission controllers are enabled for all" that version's platform versions (the wording of the `1.37` section, read 2026-12-30), and the page says EKS upgrades existing clusters to the latest platform version by itself, so the cluster's `platformVersion` is recorded with the list.

- **Expected:** three Kyverno admission pods on nodes in three zones; the ValidatingAdmissionPolicy backstops present and bound; metrics-server's arguments without `--kubelet-insecure-tls`, and Prometheus's kubelet scrape with TLS verification on; the admission plugins enabled for the cluster's Kubernetes version and its platform version recorded here, with the page's URL; the cluster PKI noted as AWS's responsibility.
- **Result:**
- **Evidence:** E14.

### Part C15: Access entries and audit logs

```bash
aws eks list-access-entries --cluster-name rl-use1 --output table
aws eks list-associated-access-policies --cluster-name rl-use1 --principal-arn <each access entry's principal> --query 'associatedAccessPolicies[].{policy:policyArn,scope:accessScope.type}' --output table
kubectl --context rl-use1 get clusterrolebindings -o json | jq -r '.items[] | select(.roleRef.name == "cluster-admin") | .metadata.name + " " + ([.subjects[]?.name] | join(","))'
```

The demo's audit logs in Log Archive, with the Log Archive account's read-only profile:

```bash
aws s3 ls s3://<Log Archive audit-log bucket, from the build>/<prefix of rl-aws-eks-audit>/$(date -u +%Y/%m/%d)/ | sed -n '1p;$p'
aws s3 ls s3://<Log Archive audit-log bucket, from the build>/<prefix of rl-aws-eks-audit>/$(date -u +%Y/%m/%d)/ | wc -l
```

The first and last objects' times and the count are recorded; the bucket's name and prefix are masked where they carry an account ID.

- **Expected:** the view, edit and cluster-admin permission-set roles mapped to `AmazonEKSViewPolicy`, `AmazonEKSEditPolicy` and `AmazonEKSClusterAdminPolicy`, plus `rl-aws-github-demo-apply` at cluster scope; no other cluster-admin, and no `cluster-admin` ClusterRoleBinding beyond the ones Kubernetes creates itself (each one named in the result); authentication mode `API` (C3); objects from today in the audit-log prefix.
- **Result:**
- **Evidence:** E15.

### Part C16: Platform namespaces default-deny

```bash
kubectl --context rl-use1 get ciliumclusterwidenetworkpolicies
kubectl --context rl-use1 get ciliumnetworkpolicies -A
```

- **Expected:** the cluster-wide default-deny baseline present, and each platform namespace with its own policies; nothing admitted beyond them (C20 shows it).
- **Result:**
- **Evidence:** E16.

### Part C17: GuardDuty EKS Protection

EKS Protection is on organization-wide ([step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#decisions), decision 3: A). Run with the Security Tooling account's read-only profile, the GuardDuty delegated administrator:

```bash
aws guardduty list-detectors --query 'DetectorIds[0]' --output text
aws guardduty get-member-detectors --detector-id <detector ID> --account-ids <russetleaf-aws account ID> --query 'MemberDataSourceConfigurations[].Features[?Name==`EKS_AUDIT_LOGS`]'
aws securityhub get-findings --filters '{"ComplianceSecurityControlId":[{"Value":"GuardDuty.5","Comparison":"EQUALS"}],"RecordState":[{"Value":"ACTIVE","Comparison":"EQUALS"}]}' --query 'Findings[].{account:AwsAccountId,status:Compliance.Status}' --output table
```

With the russetleaf-aws profile, the account's own view of the feature, the EKS findings during the demo, and a sample EKS finding to reach `#rl-security`:

```bash
aws guardduty get-detector --detector-id <russetleaf-aws detector ID> --query 'Features[?Name==`EKS_AUDIT_LOGS`].[Name,Status]' --output text
aws guardduty list-findings --detector-id <russetleaf-aws detector ID> --finding-criteria '{"Criterion":{"resource.resourceType":{"Eq":["EKSCluster"]},"service.archived":{"Eq":["false"]}}}'
aws guardduty create-sample-findings --detector-id <russetleaf-aws detector ID> --finding-types 'Execution:Kubernetes/ExecInKubeSystemPod'
```

Sample findings are marked as samples; each is archived once its Slack message is recorded.

The cluster under audit-log monitoring: in the GuardDuty console, **Protection plans** > **EKS Protection**, `rl-use1` listed (the console path is checked by the verifier before the hand-off).

- **Expected:** `EKS_AUDIT_LOGS` `ENABLED` for russetleaf-aws; GuardDuty.5 `PASSED` for every account; `rl-use1` listed under EKS audit-log monitoring; the sample finding in `#rl-security`, its time recorded; any real EKS finding during the demo explained against the [mapping below](#attck-mapping-of-guardduty-eks-protection-findings).
- **Result:**
- **Evidence:** E17.

### Part C18: AWS WAF at the edge and the ALB

The web ACLs are `rl-aws-edge` at the edge ([step 1.2 spec](../specs/phase-3/1.2-always-on-edge.md)) and `rl-aws-origin` on the ALB ([step 1.7 spec](../specs/phase-3/1.7-app-resources-and-permissions.md), which names it `rl-aws-alb`; `rl-aws-origin` is decision 3's recommended option C, PENDING); the rules are `rl-aws-wp-login-rate`, the rate-based rule on `/wp-login.php`, and `rl-aws-xmlrpc-block`, the block on `/xmlrpc.php`. The names of the web ACLs and rules are pending the operator under the naming rule of the [step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions)'s decision 3; under options A and B the ALB's web ACL stays `rl-aws-alb`.

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://aws.russetleaf.dev/xmlrpc.php
for i in $(seq 1 <the rule's limit plus 10, from the build>); do curl -s -o /dev/null -w '%{http_code} ' https://aws.russetleaf.dev/wp-login.php; done; echo
aws cloudfront get-distribution --id <distribution ID, from the build> --query 'Distribution.DistributionConfig.WebACLId' --output text
aws wafv2 get-web-acl-for-resource --resource-arn <ALB ARN, from the build> --query 'WebACL.Name' --output text
aws wafv2 list-web-acls --scope CLOUDFRONT --region us-east-1 --query 'WebACLs[].[Name,Id]' --output text
aws wafv2 list-web-acls --scope REGIONAL --region us-east-1 --query 'WebACLs[].[Name,Id]' --output text
```

Each web ACL's rules and the rate rule's limit: `aws wafv2 get-web-acl --name <name> --scope <CLOUDFRONT or REGIONAL> --region us-east-1 --id <id> --query 'WebACL.Rules[].Name'`. `get-web-acl-for-resource` does not take a CloudFront distribution (its reference: "For Amazon CloudFront, don’t use this call"), so the edge's attachment is read from the distribution instead. Requests blocked at the edge never reach the ALB, so the ALB's rules are checked by their configuration and their sampled requests, for a window inside the last three hours, the limit the reference sets:

```bash
aws wafv2 get-sampled-requests --web-acl-arn <ALB web ACL ARN, from the build> --rule-metric-name <the rule's metric name, from the build> --scope REGIONAL --region us-east-1 --time-window StartTime=<start, UTC, such as 2027-01-15T14:00Z>,EndTime=<end, UTC> --max-items 100
```

The Route 53 zone shows under the Free plan: in the CloudFront console, the distribution's plan page ([ADR 3009](../phase-3-aws-russetleaf-dev/adr/3009-edge-waf-on-cloudfront-free-plan.md); the path is checked by the verifier).

- **Expected:** `403` for `/xmlrpc.php`; `/wp-login.php` answers `200` until the limit, then `403` or `429`; the edge web ACL attached to the distribution; the ALB web ACL attached to the ALB; the `rl-aws-xmlrpc-block` and `rl-aws-wp-login-rate` rules present in both `rl-aws-edge` and `rl-aws-origin` (name PENDING decision 3, above); the ALB's sampled requests listed for its rules (none blocked is expected while the edge blocks first); the zone under the plan.
- **Result:**
- **Evidence:** E18.

### Part C19: Pod traffic between nodes encrypted (WireGuard)

```bash
kubectl --context rl-use1 -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg encrypt status
```

- **Expected:** `Encryption: Wireguard`, with a peer for each other node; otherwise the ADR that explains why not is cited (the [step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#decisions)'s WireGuard result).
- **Result:**
- **Evidence:** E19.

### Part C20: CiliumNetworkPolicies enforce

```bash
kubectl --context rl-use1 -n wordpress exec deploy/wordpress -- curl -s -m 5 -o /dev/null -w '%{http_code}\n' https://example.com
hubble observe --verdict DROPPED --since 15m
```

The `kubectl exec` raises a Falco alert, expected (C22 uses it). It may also raise GuardDuty's `Execution:Kubernetes/AnomalousBehavior.ExecInPod`; if it does, C17 records and explains it.

- **Expected:** the request fails (`000`); `hubble observe` shows only expected drops, the `example.com` request among them.
- **Result:**
- **Evidence:** E20.

### Part C21: Kyverno enforces

```bash
kubectl --context rl-use1 get clusterpolicies
kubectl --context rl-use1 -n default run unsigned-test --image=docker.io/library/nginx:latest --dry-run=server
```

- **Expected:** every ClusterPolicy ready; the pod refused by Kyverno (an unlisted registry, a `:latest` tag and no signature); the on-premises rejection tests already passed on EKS in step 2.4.
- **Result:**
- **Evidence:** E21.

### Part C22: Falco alerts fire on EKS

```bash
kubectl --context rl-use1 -n wordpress exec deploy/wordpress -- id
```

- **Expected:** a Falco alert for the shell in `#rl-security`, prefixed as Falcosidekick sends it, within a minute; its time recorded. A GuardDuty `Execution:Kubernetes/AnomalousBehavior.ExecInPod` finding for the same `kubectl exec`, if one appears, is recorded and explained under C17.
- **Result:**
- **Evidence:** E22.

### Part C23: Trivy Operator reports

```bash
kubectl --context rl-use1 get vulnerabilityreports -A
kubectl --context rl-use1 get configauditreports -A
```

- **Expected:** a report for each workload; critical vulnerabilities in the project's own images fixed or briefed.
- **Result:**
- **Evidence:** E23.

### Part C24: kube-bench and Kubescape reports committed for this demo

- **Expected:** the `demo-up` run's kube-bench summary pull request merged (`docs/security/kube-bench-eks-<date>.md`) and a Kubescape scan of this demo committed in `docs/security/` with its summary, as [step 2.5](../phase-3-aws-russetleaf-dev/plan.md#step-25-kube-bench-and-kubescape-scan) sets.
- **Result:**
- **Evidence:** E24.

### Part C25: Prowler run with the demo stack up

```bash
gh workflow run <Prowler workflow file, from Phase 1 step 7.5> -R russetleaf/russetleaf-infra
gh run list -R russetleaf/russetleaf-infra --workflow <Prowler workflow file> --limit 1
```

- **Expected:** the run finishes, covering EKS, RDS, ElastiCache, the ALB and the rest of `envs/aws`; each finding fixed in OpenTofu or explained; the result written into [ADR 1007](../phase-1-russetleaf-dev/adr/1007-prowler-not-threatmapper.md)'s AWS open item.
- **Result:**
- **Evidence:** E25.

### Part C26: Rehearsal of the emergency custom block rule at the edge

Following the AWS WAF section of `emergency-vulnerability.md` (written in this step, checked by the verifier before the demo): a custom block rule `rl-aws-review-block-test` (its name, like the web ACL's, pending the operator under the [step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions)'s decision 3, the naming rule for WAF web ACLs and rules) on the edge web ACL `rl-aws-edge` for a test path (`/rl-review-block-test`), made in the console as in an emergency and recorded in a test incident thread.

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/rl-review-block-test
```

- **Expected:** `403` while the rule is in place; then the rule removed through an OpenTofu pull request, linked here, and the same request no longer `403`. The edge web ACL holds five rules, the Free plan's limit, so the runbook says whether the custom rule replaces a rule for its duration or goes into a rule's scope-down statement.
- **Result:**
- **Evidence:** E26.

### Part C27: The AWS WAF section of under-attack.md

The second runbook's AWS WAF section, a tighter rate-based rule on `/wp-login.php` made through an OpenTofu pull request, or in an emergency in the console and brought back into OpenTofu the same day, as the [step 4.1 spec](../specs/phase-3/4.1-security-review.md#approach) sets. It is not rehearsed in this demo; the check is that it exists and was verified.

- **Expected:** the section written in `under-attack.md`, its console path checked by the verifier, and its date in the [runbook index](../runbooks.md).
- **Result:**
- **Evidence:** E27.

## ATT&CK mapping of GuardDuty EKS Protection findings

Each finding type GuardDuty lists for EKS Protection, against the MITRE ATT&CK for Containers technique it detects. These go into the ATT&CK detection map, `docs/security/attack-coverage.md`, once that file exists ([step 4.1 spec](../specs/phase-3/4.1-security-review.md#tasks)); until then this table holds them.

- **Finding types:** AWS, EKS Protection finding types (<https://docs.aws.amazon.com/guardduty/latest/ug/guardduty-finding-types-eks-audit-logs.html>), read 2026-12-29: "The following findings are specific to Amazon EKS resources and have a **resource\_type** of `EKSCluster`." Each finding's feature is "EKS audit logs". The **Severity** column is each type's default severity on the same page. Checked again on 2026-12-30: the page lists 33 finding types, and the 33 rows below match them name for name and severity for severity, the two starred severities included ("This finding's default severity is Medium. However, if a RoleBinding or ClusterRoleBinding involves the ClusterRoles `admin` or `cluster-admin`, the severity is High"; "The default severity is Low. However, if the workload contains a potentially suspicious image name, such as a known pentest tool, or a container running a potentially suspicious command at launch, such as reverse shell commands, then the severity of this finding type will be considered as Medium").
- **Runtime Monitoring finding types are not in the table:** AWS, GuardDuty Runtime Monitoring finding types (<https://docs.aws.amazon.com/guardduty/latest/ug/findings-runtime-monitoring.html>), read 2026-12-30, lists the `Runtime/` types, generated "based on the operating system-level behavior from Amazon EC2 hosts and containers in your Amazon EKS clusters"; Runtime Monitoring is off and Falco is the runtime control ([step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#decisions), decision 4: B), so no `Runtime/` type is expected on this cluster. None of the 33 EKS Protection types appears on that page.
- **Techniques:** MITRE ATT&CK, Containers matrix (<https://attack.mitre.org/matrices/enterprise/containers/>), version 20, read 2026-12-29. Since version 19, ATT&CK splits Defense Evasion into Stealth (TA0005) and Defense Impairment (TA0112): MITRE ATT&CK, Updates, April 2026 (<https://attack.mitre.org/resources/updates/updates-april-2026/>), read 2026-12-30: "The biggest changes in ATT&CK v19 are the split of the Defense Evasion Tactic in Enterprise ATT&CK into the Stealth and Defense Impairment Tactics". GuardDuty's finding names keep the older `DefenseEvasion` prefix.
- **Mapping method:** the part of the name before the colon is GuardDuty's threat purpose, which names the ATT&CK tactic; the technique is chosen from the finding's description. The technique column is a draft for the verifier to check against each technique's page before the map is filed.

| Finding type | Severity | GuardDuty's description | ATT&CK tactic | ATT&CK technique (draft) |
|---|---|---|---|---|
| `CredentialAccess:Kubernetes/MaliciousIPCaller` | High | An API commonly used to access credentials or secrets was invoked from a known malicious IP address | Credential Access (TA0006) | T1552.007 Container API; T1078 Valid Accounts |
| `CredentialAccess:Kubernetes/MaliciousIPCaller.Custom` | High | The same, from an IP address on a custom threat list | Credential Access (TA0006) | T1552.007 Container API; T1078 Valid Accounts |
| `CredentialAccess:Kubernetes/SuccessfulAnonymousAccess` | High | The same, invoked by an unauthenticated user | Credential Access (TA0006) | T1552.007 Container API; T1078.001 Default Accounts |
| `CredentialAccess:Kubernetes/TorIPCaller` | High | The same, from a Tor exit node IP address | Credential Access (TA0006) | T1552.007 Container API; T1078 Valid Accounts |
| `CredentialAccess:Kubernetes/AnomalousBehavior.SecretsAccessed` | Medium | A Kubernetes API commonly used to access secrets was invoked in an anomalous way | Credential Access (TA0006) | T1552.007 Container API |
| `DefenseEvasion:Kubernetes/MaliciousIPCaller` | High | An API commonly used to evade defensive measures was invoked from a known malicious IP address | Stealth (TA0005), Defense Impairment (TA0112) | T1070 Indicator Removal; T1685 Disable or Modify Tools |
| `DefenseEvasion:Kubernetes/MaliciousIPCaller.Custom` | High | The same, from an IP address on a custom threat list | Stealth (TA0005), Defense Impairment (TA0112) | T1070 Indicator Removal; T1685 Disable or Modify Tools |
| `DefenseEvasion:Kubernetes/SuccessfulAnonymousAccess` | High | The same, invoked by an unauthenticated user | Stealth (TA0005), Defense Impairment (TA0112) | T1070 Indicator Removal; T1078.001 Default Accounts |
| `DefenseEvasion:Kubernetes/TorIPCaller` | High | The same, from a Tor exit node IP address | Stealth (TA0005), Defense Impairment (TA0112) | T1070 Indicator Removal; T1685 Disable or Modify Tools |
| `Discovery:Kubernetes/MaliciousIPCaller` | Medium | An API commonly used to discover resources was invoked from an IP address | Discovery (TA0007) | T1613 Container and Resource Discovery |
| `Discovery:Kubernetes/MaliciousIPCaller.Custom` | Medium | The same, from an IP address on a custom threat list | Discovery (TA0007) | T1613 Container and Resource Discovery |
| `Discovery:Kubernetes/SuccessfulAnonymousAccess` | Medium | The same, invoked by an unauthenticated user | Discovery (TA0007) | T1613 Container and Resource Discovery; T1078.001 Default Accounts |
| `Discovery:Kubernetes/TorIPCaller` | Medium | The same, from a Tor exit node IP address | Discovery (TA0007) | T1613 Container and Resource Discovery |
| `Discovery:Kubernetes/AnomalousBehavior.PermissionChecked` | Low | A user checked their access permission in an anomalous way | Discovery (TA0007) | T1069 Permission Groups Discovery |
| `Execution:Kubernetes/ExecInKubeSystemPod` | Medium | A command was executed inside a pod within the `kube-system` namespace | Execution (TA0002) | T1609 Container Administration Command |
| `Execution:Kubernetes/AnomalousBehavior.ExecInPod` | Medium | A command was executed inside a pod in an anomalous way | Execution (TA0002) | T1609 Container Administration Command |
| `Execution:Kubernetes/AnomalousBehavior.WorkloadDeployed` | Low (Medium for a suspicious image or command) | A workload was launched in an anomalous way | Execution (TA0002) | T1610 Deploy Container |
| `Impact:Kubernetes/MaliciousIPCaller` | High | An API commonly used to tamper with resources was invoked from a known malicious IP address | Impact (TA0040) | T1485 Data Destruction; T1496.001 Compute Hijacking |
| `Impact:Kubernetes/MaliciousIPCaller.Custom` | High | The same, from an IP address on a custom threat list | Impact (TA0040) | T1485 Data Destruction; T1496.001 Compute Hijacking |
| `Impact:Kubernetes/SuccessfulAnonymousAccess` | High | The same, invoked by an unauthenticated user | Impact (TA0040) | T1485 Data Destruction; T1078.001 Default Accounts |
| `Impact:Kubernetes/TorIPCaller` | High | The same, from a Tor exit node IP address | Impact (TA0040) | T1485 Data Destruction; T1496.001 Compute Hijacking |
| `Persistence:Kubernetes/MaliciousIPCaller` | Medium | An API commonly used to obtain persistent access was invoked from a known malicious IP address | Persistence (TA0003) | T1098.006 Additional Container Cluster Roles; T1053.007 Container Orchestration Job; T1543.005 Container Service |
| `Persistence:Kubernetes/MaliciousIPCaller.Custom` | Medium | The same, from an IP address on a custom threat list | Persistence (TA0003) | T1098.006 Additional Container Cluster Roles; T1053.007 Container Orchestration Job; T1543.005 Container Service |
| `Persistence:Kubernetes/SuccessfulAnonymousAccess` | High | An API commonly used to obtain high-level permissions was invoked by an unauthenticated user | Persistence (TA0003) | T1098.006 Additional Container Cluster Roles; T1053.007 Container Orchestration Job; T1078.001 Default Accounts |
| `Persistence:Kubernetes/TorIPCaller` | Medium | The same as the first, from a Tor exit node IP address | Persistence (TA0003) | T1098.006 Additional Container Cluster Roles; T1053.007 Container Orchestration Job; T1543.005 Container Service |
| `Persistence:Kubernetes/AnomalousBehavior.WorkloadDeployed!ContainerWithSensitiveMount` | High | A workload was deployed in an anomalous way, with a sensitive host path mounted inside it | Persistence (TA0003), Privilege Escalation (TA0004) | T1610 Deploy Container; T1611 Escape to Host |
| `PrivilegeEscalation:Kubernetes/AnomalousBehavior.RoleBindingCreated` | Medium (High for `admin` or `cluster-admin`) | A RoleBinding or ClusterRoleBinding to an overly permissive role or sensitive namespace was created or modified | Privilege Escalation (TA0004) | T1098.006 Additional Container Cluster Roles |
| `PrivilegeEscalation:Kubernetes/AnomalousBehavior.RoleCreated` | Low | A highly permissive Role or ClusterRole was created or modified in an anomalous way | Privilege Escalation (TA0004) | T1098.006 Additional Container Cluster Roles |
| `PrivilegeEscalation:Kubernetes/AnomalousBehavior.WorkloadDeployed!PrivilegedContainer` | High | A workload was launched with a privileged container in an anomalous way | Privilege Escalation (TA0004) | T1610 Deploy Container; T1611 Escape to Host |
| `Policy:Kubernetes/AdminAccessToDefaultServiceAccount` | High | The default service account was granted admin privileges | Persistence (TA0003), Privilege Escalation (TA0004) | T1098.006 Additional Container Cluster Roles |
| `Policy:Kubernetes/AnonymousAccessGranted` | High | The `system:anonymous` user was granted API permission | Initial Access (TA0001), Persistence (TA0003) | T1078.001 Default Accounts; T1098.006 Additional Container Cluster Roles |
| `Policy:Kubernetes/ExposedDashboard` | Medium | The dashboard for a Kubernetes cluster was exposed to the internet | Initial Access (TA0001) | T1133 External Remote Services |
| `Policy:Kubernetes/KubeflowDashboardExposed` | Medium | The Kubeflow dashboard for a Kubernetes cluster was exposed to the internet | Initial Access (TA0001) | T1133 External Remote Services |

**Overlap with the project's own detections,** for the map: `Execution:Kubernetes/ExecInKubeSystemPod` and `Execution:Kubernetes/AnomalousBehavior.ExecInPod` overlap Falco's `kubectl exec` rule (C22); the `RoleBindingCreated` and `RoleCreated` findings overlap the `KubeRBACChangedOutsideArgoCD` alert and Kyverno's rules on roles; `Execution:Kubernetes/AnomalousBehavior.WorkloadDeployed` overlaps `KubeWorkloadCreatedOutsideArgoCD` (C12); the two `WorkloadDeployed!` findings describe pods that Kyverno's privileged and host-path rules refuse at admission, so on this cluster they would show an admission bypass. The `MaliciousIPCaller`, `TorIPCaller` and `SuccessfulAnonymousAccess` families need GuardDuty's threat intelligence and have no equivalent in the project's detections; with the API endpoint restricted to one `/32` and anonymous access off, they are expected only if that restriction fails.

**Techniques no EKS finding type covers,** for the map's list of uncovered techniques, where the project's other detections (Falco, the audit alerts, Hubble, CrowdSec, Kyverno) are named or the gap is accepted or planned: T1190 Exploit Public-Facing Application; T1059.013 Container CLI/API; T1204.003 Malicious Image; T1136.001 Local Account; T1525 Implant Internal Image; T1068 Exploitation for Privilege Escalation; T1612 Build Image on Host; T1036 Masquerading; T1110 Brute Force; T1528 Steal Application Access Token; T1552.001 Credentials In Files; T1046 Network Service Discovery; T1550.001 Application Access Token; T1499 Endpoint Denial of Service; T1490 Inhibit System Recovery; T1498 Network Denial of Service; T1496.002 Bandwidth Hijacking. An accepted gap is a decision for the operator, as [How the checklist is used](#how-the-checklist-is-used) sets for findings.

## Evidence list

Each item is saved in this checklist (command output, masked) or named by where it is kept, as the [step 4.1 spec](../specs/phase-3/4.1-security-review.md#approach) sets. Account IDs, addresses and ARNs are masked in everything filed.

| ID | Evidence | Kept where |
|---|---|---|
| E1 | ZAP baseline report: alert counts by risk, each High and Medium alert by name | Summary in this checklist; the report as a workflow artifact, as the spec sets |
| E2 | The `curl -sI` header lines | This checklist |
| E3 | `describe-cluster` output, the namespace labels, the WordPress pods' token setting, the read-only port's codes | This checklist |
| E4 | Security Hub's score and the critical and high findings table | This checklist; the score also in the plan's progress checklist notes |
| E5 | Inspector's coverage status and findings by severity (decision 1, PENDING at A) | This checklist |
| E6 | The instances' metadata options table | This checklist |
| E7 | The HTTP code from the origin | This checklist |
| E8 | The data services' tables and `nc` exit codes | This checklist |
| E9 | The Logs Insights result of blocked names, each explained | This checklist |
| E10 | The Secret and variable checks, the master secret's status and rotation | This checklist |
| E11 | The AWS key search and the Pod Identity associations | This checklist |
| E12 | Each [ADR 1034](../phase-1-russetleaf-dev/adr/1034-kubernetes-threat-model-coverage.md) test's outcome; the persistence alarm's Slack message time | This checklist; the Slack message's time |
| E13 | The privacy-notice link, C2's cookie check, the ATT&CK mapping | This checklist and the ATT&CK detection map |
| E14 | The Kyverno pods' zones, the backstop list, metrics-server's arguments, the platform version and its admission plugins with AWS's URL | This checklist |
| E15 | The access entries and policies; the audit-log objects' count and first and last times | This checklist |
| E16 | The policy lists | This checklist |
| E17 | `EKS_AUDIT_LOGS` status, GuardDuty.5's status, the sample finding's Slack time | This checklist; the Slack message's time |
| E18 | The WAF HTTP codes, the web ACL attachments, the sampled requests | This checklist |
| E19 | `cilium-dbg encrypt status` output | This checklist |
| E20 | The blocked request and the `hubble observe` drops | This checklist |
| E21 | Kyverno's refusal message | This checklist |
| E22 | The Falco alert's Slack time | The Slack message's time |
| E23 | The Trivy Operator report counts | This checklist |
| E24 | The kube-bench summary and Kubescape report | Links to the committed files |
| E25 | The Prowler run's findings, each fixed or explained | The workflow run and its artifact; [ADR 1007](../phase-1-russetleaf-dev/adr/1007-prowler-not-threatmapper.md)'s AWS open item |
| E26 | The `403`, the incident thread's time, the OpenTofu pull request that removed the rule | This checklist; the pull request link |
| E27 | The `under-attack.md` section's verifier check and its date in the runbook index | Links to the runbook and the index |

## Documents updated when the checklist is filed

In the same pull request as the filed checklist, as the spec's approach sets: the [statement of applicability](../security/controls-matrix.md)'s rows for aws.russetleaf.dev set to tested with the checklist's date; the Prowler result in [ADR 1007](../phase-1-russetleaf-dev/adr/1007-prowler-not-threatmapper.md)'s AWS open item; the Security Hub score in the plan's progress checklist notes; the [runbook index](../runbooks.md)'s dates for the two runbooks' AWS sections.

## Findings

Filled in at the demo: each finding with its check, what was found, and its pull request or decision brief. A finding that would be accepted is brought to the operator as a decision and is never written here as accepted.

## Command reference check

Each command's options and the output fields its `--query` reads were checked on 2026-12-29 against the AWS CLI command reference (`https://docs.aws.amazon.com/cli/latest/reference/<service>/<command>.html`) and the kubectl reference (`https://kubernetes.io/docs/reference/kubectl/generated/`), with the Security Hub filter names from the API's [AwsSecurityFindingFilters](https://docs.aws.amazon.com/securityhub/1.0/APIReference/API_AwsSecurityFindingFilters.html) page.

- **Corrected:** C3's expected result, which relied on `encryptionConfig` listing `secrets`; the reference warns that from Kubernetes 1.28 that field "no longer affects which resources are encrypted", so the check now compares `provider.keyArn` with the key behind the alias. C18's ALB sampled requests now give the command's required options (`--web-acl-arn`, `--rule-metric-name`, `--scope`, `--time-window`, `--max-items`) and the three-hour limit; C18 reads the edge's attachment from the distribution, since `get-web-acl-for-resource` does not take a CloudFront distribution. C10 reads the proxy's `DefaultAuthScheme` as well as `Auth[].IAMAuth`, since the reference gives both.
- **Documented, as written:** `eks describe-cluster` (C14's `cluster.platformVersion` from the Amazon EKS platform versions page's own example, read 2026-12-30), `list-access-entries`, `list-associated-access-policies`, `list-pod-identity-associations`; `securityhub get-findings` (`AwsAccountId`, `SeverityLabel`, `RecordState`, `WorkflowStatus`, `ComplianceSecurityControlId`); `inspector2 enable`, `disable`, `list-coverage` (`resourceType`, `scanMode` in the output), `list-findings` (`resourceType`, `findingStatus`); `ec2 describe-managed-prefix-lists` (`prefix-list-name`); `rds describe-db-instances` (`MasterUserSecret`), `describe-db-proxies` (`RequireTLS`); `elasticache describe-replication-groups` ("valid for Valkey or Redis OSS only"); `logs start-query` (epoch seconds; its `queryId` goes to `get-query-results`, whose own page was not read); `kms describe-key` (an alias name with `alias/`; `KeyManager` `CUSTOMER`); `ec2 describe-instances` (`instance-state-name`; `MetadataOptions`), `describe-security-groups` (`IpPermissions[].PrefixListIds`); `iam list-users`; `wafv2 list-web-acls` (`--scope CLOUDFRONT` with `--region us-east-1`), `get-web-acl` (`WebACL.Rules[].Name`); `secretsmanager describe-secret` (`NextRotationDate`); `cloudwatch describe-alarms`; `guardduty get-member-detectors`, `get-detector` (`EKS_AUDIT_LOGS` in `Features`), `list-findings` (`resource.resourceType`, `service.archived`), `create-sample-findings`; `wafv2 get-web-acl-for-resource`, `get-sampled-requests`; `cloudfront get-distribution` (`Distribution.DistributionConfig.WebACLId`); `kubectl run` (`--rm` needs `-i`, which every use has; `--dry-run=server`), `kubectl create cronjob`, `kubectl exec` (`TYPE/NAME` runs in the first pod; `-c`).
- **Not documented on the pages read:** `kubectl create role --verb=impersonate --resource=users` (C12's fallback; the page documents the flags but lists no accepted verbs or resources), so it is tried on premises first. Not checked here: `cilium-dbg encrypt status` and `hubble observe` (Cilium's documentation), `gh workflow run` and `gh run list` (the GitHub CLI's), C12's fork-bomb commands `kubectl label`, `kubectl wait`, `kubectl logs`, `kubectl get pods --field-selector spec.nodeName=` and `kubectl get --raw` through the node proxy (the kubelet's `configz` and `stats/summary`; the summary's `process_stats.process_count` field was read on 2026-12-30 in the kubelet's `stats/v1alpha1` API types, <https://github.com/kubernetes/kubelet/blob/master/pkg/apis/stats/v1alpha1/types.go>), `aws s3 ls`, `dig`, `nc`, `jq` and `curl`; the verifier covers them with the rest of the procedure.
