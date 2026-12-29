# AWS security review checklist (draft)

This is the draft checklist for the security review of aws.russetleaf.dev, [Phase 3 step 4.1](../phase-3-aws-russetleaf-dev/plan.md#step-41-security-review), written before the review demo as the [step 4.1 spec](../specs/phase-3/4.1-security-review.md)'s approach asks: one check per item of the plan's **Do** list, in its order, each with its command or console path, its expected result and an empty result. During the demo, the operator runs each check and the result and evidence are filled in; the checklist is then filed under its dated name.

**Status:** Draft, not yet run. Two decisions it follows are pending the operator, and the draft is written at each one's recommendation:

- **Decision 1 (PENDING, drafted at A):** Amazon Inspector scans the EKS nodes, agentless, for the review demo only ([step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions), decision 1). Under B, check C5 is replaced by the line that node vulnerabilities rest on the pinned Bottlerocket AMI, updated through Renovate.
- **Decision 2 (PENDING, drafted at A):** the checklist is filed beside the other reviews as `docs/reviews/aws-security-review-<YYYY-MM-DD>.md`, the date being the demo's ([step 4.1 spec](../specs/phase-3/4.1-security-review.md#decisions), decision 2). This draft carries the name `aws-security-review-draft.md` until then; under B it moves to `docs/security/aws-security-review-<YYYY-MM-DD>.md`.

Decisions already made that the checks rest on: GuardDuty EKS Protection is on ([step 1.4 spec](../specs/phase-3/1.4-eks-cluster.md#decisions), decision 3: A), so check C17 checks it and the [ATT&CK mapping](#attck-mapping-of-guardduty-eks-protection-findings) below lists its finding types; GuardDuty Runtime Monitoring is off and Falco is the runtime control (the same spec, decision 4: B), so Security Hub's GuardDuty.7 and GuardDuty.11 are expected as `FAILED` and suppressed, an accepted deviation ([statement of applicability](../security/controls-matrix.md), risk R41 in the [risk register](../security/risk-register.md)); no SSM policy is on the node role ([step 1.5 spec](../specs/phase-3/1.5-karpenter-infrastructure.md#decisions), decision 3).

## How the checklist is used

1. **Before the demo:** each command is tried on the on-premises cluster where the same check exists there (C12's Kyverno `impersonate` rejection, fork bomb and exfiltration test, and C22's Falco `kubectl exec` alert), and the verifier checks every command and console path against the vendor's current documentation, as `AGENTS.md` requires for every procedure handed to the operator. The names marked "from the build" (a log group, a bucket, a workflow file) are filled in from the built modules before the hand-off.
2. **During the demo,** in the spec's order, so the slow scans run while the quick checks are done: start the Prowler workflow (C25) and Inspector (C5); run the ZAP baseline scan (C1) and the header check (C2); then checks C3 to C24 in order; then the runbook rehearsal (C26).
3. **Results:** each check's **Result** is `pass`, `fail` or `n/a` with one line of what was seen; each **Evidence** names where the proof is ([evidence list](#evidence-list)). Account IDs, addresses and ARNs are masked in anything filed ([security policy](../security/policy.md#why-account-ids-are-not-published)).
4. **Findings:** a finding fixed in OpenTofu or the manifests gets a pull request, linked from its check; a finding that would be accepted is a departure from a standard and goes to the operator as a decision brief, never written here as accepted. Security Hub's critical and high findings are each fixed or briefed.

Every command runs from the workstation with the russetleaf-aws read-only profile (`AWS_PROFILE=<russetleaf-aws read-only profile>`, from the build) and the context `rl-use1`, unless the check names another account.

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

## The checks

### Part C1: ZAP baseline scan through CloudFront

A passive scan, which sends no attack payloads and stays well inside the CloudFront Free plan's monthly requests. Docker runs through `sudo` on the workstation (decision log, 2026-12-27); the `sudo` prompt asks for a security-key touch, then the workstation login password.

```bash
mkdir -p ~/rl-zap && sudo docker run --rm -v ~/rl-zap:/zap/wrk:rw ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://aws.russetleaf.dev -r zap-baseline.html -J zap-baseline.json
```

- **Expected:** the report lists no alert with risk High; each Medium alert is named in the result. A request blocked by AWS WAF is itself a result, recorded.
- **Result:**
- **Evidence:** E1.

### Part C2: Security headers

The ZAP baseline's passive header rules (C1) are the header-checking tool; `curl` shows the headers themselves.

```bash
curl -sI https://aws.russetleaf.dev | grep -i -E '^(strict-transport-security|x-content-type-options|x-frame-options|referrer-policy|x-xss-protection|set-cookie):'
```

- **Expected:** `strict-transport-security`, `x-content-type-options`, `x-frame-options`, `referrer-policy` and `x-xss-protection`, the headers of CloudFront's managed `SecurityHeadersPolicy`; no `set-cookie` (C13 relies on the same output).
- **Result:**
- **Evidence:** E2.

### Part C3: EKS component hardening

```bash
aws eks describe-cluster --name rl-use1 --query 'cluster.{encryption:encryptionConfig,publicAccess:resourcesVpcConfig.endpointPublicAccess,privateAccess:resourcesVpcConfig.endpointPrivateAccess,publicCidrs:resourcesVpcConfig.publicAccessCidrs,authMode:accessConfig.authenticationMode,logging:logging.clusterLogging}'
kubectl --context rl-use1 get namespaces -L pod-security.kubernetes.io/enforce,pod-security.kubernetes.io/enforce-version
kubectl --context rl-use1 -n wordpress get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.automountServiceAccountToken}{"\n"}{end}'
```

From a test pod, the kubelet's read-only port on one managed node-group node and one Karpenter node (the node addresses from `kubectl --context rl-use1 get nodes -o wide`):

```bash
kubectl --context rl-use1 -n default run rl-review-curl --rm -i --restart=Never --image=<curl image, from the build> -- curl -s -m 5 -o /dev/null -w '%{http_code}\n' http://<node-ip>:10255/pods
```

- **Expected:** `encryption` lists `secrets` with the key behind `alias/rl-aws-eks-secrets`; `privateAccess` `true`; `publicCidrs` the one `/32` of the main network (masked in the evidence); `authMode` `API`; `logging` with `audit` enabled; every namespace has an `enforce` label and an `enforce-version` that is a pinned version, never `latest`; every WordPress pod shows `false`; the read-only port gives `000` (refused) on both nodes.
- **Result:**
- **Evidence:** E3.

### Part C4: Security Hub score and critical and high findings

Run with the Security Tooling account's read-only profile, the delegated administrator, so that the findings of russetleaf-aws are seen as aggregated there:

```bash
aws securityhub get-findings --filters '{"AwsAccountId":[{"Value":"<russetleaf-aws account ID>","Comparison":"EQUALS"}],"SeverityLabel":[{"Value":"CRITICAL","Comparison":"EQUALS"},{"Value":"HIGH","Comparison":"EQUALS"}],"RecordState":[{"Value":"ACTIVE","Comparison":"EQUALS"}],"WorkflowStatus":[{"Value":"NEW","Comparison":"EQUALS"},{"Value":"NOTIFIED","Comparison":"EQUALS"}]}' --query 'Findings[].{control:Compliance.SecurityControlId,title:Title,severity:Severity.Label,status:Compliance.Status}' --output table
```

The score: in the Security Hub CSPM console, the **Summary** page's security score for russetleaf-aws (the console path is checked by the verifier before the hand-off).

- **Expected:** no critical or high finding without an explanation; GuardDuty.7 and GuardDuty.11 absent from the list because the automation rule of decision 4 suppresses them; the score recorded here and in the plan's progress checklist notes.
- **Result:**
- **Evidence:** E4.

### Part C5: Amazon Inspector on the nodes (decision 1, PENDING at A)

Under option A, the operator turns on Inspector's EC2 scanning for russetleaf-aws for this demo, agentless: in the Amazon Inspector console, **General settings** > **EC2 scanning settings** > **Scan Mode** > **Edit**, **Hybrid scanning**, **Save changes** (as the delegated administrator, where one is set). The hand-off's full steps, with its read-only checks first, are written once the decision is answered.

```bash
aws inspector2 list-coverage --filter-criteria '{"resourceType":[{"comparison":"EQUALS","value":"AWS_EC2_INSTANCE"}]}' --query 'coveredResources[].{id:resourceId,status:scanStatus.statusCode,reason:scanStatus.reason,mode:scanMode}' --output table
aws inspector2 list-findings --filter-criteria '{"resourceType":[{"comparison":"EQUALS","value":"AWS_EC2_INSTANCE"}],"findingStatus":[{"comparison":"EQUALS","value":"ACTIVE"}]}' --query 'findings[].{severity:severity,title:title,resource:resources[0].id}' --output table
```

- **Expected:** each node listed, with a coverage status; findings recorded by severity, each critical or high one fixed by a newer Bottlerocket AMI or briefed. If Inspector returns no inventory (Bottlerocket's EROFS root partition is outside the agentless method's `ext3`, `ext4`, `xfs` and `ntfs`), the coverage status it shows is the result, and the review falls back to option B for this demo. Inspector is turned off before `demo-down`.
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
curl -s -m 10 -o /dev/null -w '%{http_code}\n' https://origin.aws.russetleaf.dev/
```

- **Expected:** `000` (no answer, since the ALB's security group admits only CloudFront's origin-facing prefix list); a `403` from the listener rule that requires `X-Origin-Verify` is also a pass.
- **Result:**
- **Evidence:** E7.

### Part C8: RDS, RDS Proxy and Valkey unreachable from outside the VPC

```bash
aws rds describe-db-instances --query 'DBInstances[].{id:DBInstanceIdentifier,public:PubliclyAccessible}' --output table
aws rds describe-db-proxies --query 'DBProxies[].{name:DBProxyName,endpoint:Endpoint}' --output table
aws elasticache describe-replication-groups --query 'ReplicationGroups[].{id:ReplicationGroupId,tls:TransitEncryptionEnabled}' --output table
nc -z -w 5 <RDS Proxy endpoint> 3306; echo "proxy: $?"
nc -z -w 5 <RDS instance endpoint> 3306; echo "instance: $?"
nc -z -w 5 <Valkey endpoint> 6379; echo "valkey: $?"
```

- **Expected:** `public` `False` for the instance; each `nc` exits non-zero (the endpoints resolve to private addresses that the workstation does not reach).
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
aws rds describe-db-instances --query 'DBInstances[].MasterUserSecret.{status:SecretStatus}' --output table
aws secretsmanager describe-secret --secret-id <master user secret ARN, from the previous command's full output> --query '{rotation:RotationEnabled,last:LastRotatedDate}'
```

- **Expected:** no password key and no password variable for WordPress (IAM tokens through RDS Proxy); the master user secret `active`, `rotation` `true`.
- **Result:**
- **Evidence:** E10.

### Part C11: No pod holds an AWS key

```bash
kubectl --context rl-use1 get pods -A -o json | jq -r '.items[] | select([.spec.containers[].env[]?.name] | any(. == "AWS_ACCESS_KEY_ID" or . == "AWS_SECRET_ACCESS_KEY")) | .metadata.namespace + "/" + .metadata.name'
aws eks list-pod-identity-associations --cluster-name rl-use1 --query 'associations[].{ns:namespace,sa:serviceAccount}' --output table
```

- **Expected:** the first command prints nothing; every component that calls AWS has a Pod Identity association.
- **Result:**
- **Evidence:** E11.

### Part C12: ADR 1034 checks

Each test's manifest is the one used on premises, tried there first; each is removed by its cleanup line.

- **Fork bomb:** a test pod runs a fork bomb and stops at the PID limit set by `settings.kubernetes.pod-pids-limit`; the node stays `Ready`. Cleanup: `kubectl --context rl-use1 -n default delete pod rl-review-forkbomb`.
- **Persistence alarm:** a CronJob created by hand (`kubectl --context rl-use1 -n default create cronjob rl-review-cron --image=<curl image, from the build> --schedule='*/5 * * * *' -- true`) raises `KubeWorkloadCreatedOutsideArgoCD`, its CloudWatch alarm reaching Slack. Cleanup: `kubectl --context rl-use1 -n default delete cronjob rl-review-cron`.
- **Impersonation:** Kyverno rejects a Role that grants `impersonate` (`kubectl --context rl-use1 apply --dry-run=server -f <the on-premises test Role>`).
- **Exfiltration test:** the on-premises test, run from a WordPress pod, is blocked.
- **Expected:** all four as written.
- **Result:**
- **Evidence:** E12.

### Part C13: ADR 1036 checks

- The privacy notice is linked from every page (open `https://aws.russetleaf.dev` and follow the footer link).
- No cookies for a visitor: C2's output has no `set-cookie`.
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
```

- **Expected:** three Kyverno admission pods on nodes in three zones; the ValidatingAdmissionPolicy backstops present and bound; metrics-server's arguments without `--kubelet-insecure-tls`, and Prometheus's kubelet scrape with TLS verification on; the admission plugins enabled for Kubernetes 1.37 recorded here from AWS's documentation, with its URL; the cluster PKI noted as AWS's responsibility.
- **Result:**
- **Evidence:** E14.

### Part C15: Access entries and audit logs

```bash
aws eks list-access-entries --cluster-name rl-use1 --output table
aws eks list-associated-access-policies --cluster-name rl-use1 --principal-arn <each access entry's principal> --output table
```

The demo's audit logs in Log Archive, with the Log Archive account's read-only profile:

```bash
aws s3 ls s3://<Log Archive audit-log bucket, from the build>/<prefix of rl-aws-eks-audit>/$(date -u +%Y/%m/%d)/ | tail -n 3
```

- **Expected:** the view, edit and cluster-admin permission-set roles mapped to `AmazonEKSViewPolicy`, `AmazonEKSEditPolicy` and `AmazonEKSClusterAdminPolicy`, plus `rl-aws-github-demo-apply` at cluster scope; no other cluster-admin; authentication mode `API` (C3); objects from today in the audit-log prefix.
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

A sample EKS finding, with the russetleaf-aws profile, to reach `#rl-security`:

```bash
aws guardduty create-sample-findings --detector-id <russetleaf-aws detector ID> --finding-types 'Execution:Kubernetes/ExecInKubeSystemPod'
```

The cluster under audit-log monitoring: in the GuardDuty console, **Protection plans** > **EKS Protection**, `rl-use1` listed (the console path is checked by the verifier before the hand-off).

- **Expected:** `EKS_AUDIT_LOGS` `ENABLED` for russetleaf-aws; GuardDuty.5 `PASSED` for every account; `rl-use1` listed under EKS audit-log monitoring; the sample finding in `#rl-security`, its time recorded; any real EKS finding during the demo explained against the [mapping below](#attck-mapping-of-guardduty-eks-protection-findings).
- **Result:**
- **Evidence:** E17.

### Part C18: AWS WAF at the edge and the ALB

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/xmlrpc.php
for i in $(seq 1 <the rule's limit plus 10, from the build>); do curl -s -o /dev/null -w '%{http_code} ' https://aws.russetleaf.dev/wp-login.php; done; echo
aws cloudfront get-distribution --id <distribution ID, from the build> --query 'Distribution.DistributionConfig.WebACLId' --output text
aws wafv2 get-web-acl-for-resource --resource-arn <ALB ARN, from the build> --query 'WebACL.Name' --output text
```

The ALB's own rules: `aws wafv2 get-sampled-requests` on the ALB web ACL's `/xmlrpc.php` and `/wp-login.php` rules for the test's time window. The Route 53 zone shows under the Free plan: in the CloudFront console, the distribution's plan page ([ADR 3009](../phase-3-aws-russetleaf-dev/adr/3009-edge-waf-on-cloudfront-free-plan.md); the path is checked by the verifier).

- **Expected:** `403` for `/xmlrpc.php`; `/wp-login.php` answers `200` until the limit, then `403` or `429`; the edge web ACL attached to the distribution; the ALB web ACL attached to the ALB, with its sampled requests showing its rules matched; the zone under the plan.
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

The `kubectl exec` raises a Falco alert, expected (C22 uses it).

- **Expected:** the request fails (`000`); `hubble observe` shows only expected drops, the `example.com` request among them.
- **Result:**
- **Evidence:** E20.

### Part C21: Kyverno enforces

```bash
kubectl --context rl-use1 -n default run rl-review-unsigned --image=docker.io/library/nginx:latest --dry-run=server
```

- **Expected:** refused by Kyverno (an unlisted registry, a `:latest` tag and no signature); the on-premises rejection tests already passed on EKS in step 2.4.
- **Result:**
- **Evidence:** E21.

### Part C22: Falco alerts fire on EKS

```bash
kubectl --context rl-use1 -n wordpress exec deploy/wordpress -- id
```

- **Expected:** a Falco alert for the shell in `#rl-security`, prefixed as Falcosidekick sends it, within a minute; its time recorded.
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

Following the AWS WAF section of `emergency-vulnerability.md` (written in this step, checked by the verifier before the demo): a custom block rule on the edge web ACL for a test path (`/rl-review-block-test`), made in the console as in an emergency and recorded in a test incident thread.

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://aws.russetleaf.dev/rl-review-block-test
```

- **Expected:** `403` while the rule is in place; then the rule removed through an OpenTofu pull request, linked here, and the same request no longer `403`. The edge web ACL holds five rules, the Free plan's limit, so the runbook says whether the custom rule replaces a rule for its duration or goes into a rule's scope-down statement.
- **Result:**
- **Evidence:** E26.

## ATT&CK mapping of GuardDuty EKS Protection findings

Each finding type GuardDuty lists for EKS Protection, against the MITRE ATT&CK for Containers technique it detects. These go into the ATT&CK detection map, `docs/security/attack-coverage.md`, once that file exists ([step 4.1 spec](../specs/phase-3/4.1-security-review.md#tasks)); until then this table holds them.

- **Finding types:** AWS, EKS Protection finding types (<https://docs.aws.amazon.com/guardduty/latest/ug/guardduty-finding-types-eks-audit-logs.html>), read 2026-12-29: "The following findings are specific to Amazon EKS resources and have a **resource\_type** of `EKSCluster`." Each finding's feature is "EKS audit logs".
- **Techniques:** MITRE ATT&CK, Containers matrix (<https://attack.mitre.org/matrices/enterprise/containers/>), version 20, read 2026-12-29. Version 20 replaces the tactic Defense Evasion with Stealth (TA0005) and Defense Impairment (TA0112); GuardDuty's finding names keep the older `DefenseEvasion` prefix.
- **Mapping method:** the part of the name before the colon is GuardDuty's threat purpose, which names the ATT&CK tactic; the technique is chosen from the finding's description. The technique column is a draft for the verifier to check against each technique's page before the map is filed.

| Finding type | GuardDuty's description | ATT&CK tactic | ATT&CK technique (draft) |
|---|---|---|---|
| `CredentialAccess:Kubernetes/MaliciousIPCaller` | An API commonly used to access credentials or secrets was invoked from a known malicious IP address | Credential Access (TA0006) | T1552.007 Container API |
| `CredentialAccess:Kubernetes/MaliciousIPCaller.Custom` | The same, from an IP address on a custom threat list | Credential Access (TA0006) | T1552.007 Container API |
| `CredentialAccess:Kubernetes/SuccessfulAnonymousAccess` | The same, invoked by an unauthenticated user | Credential Access (TA0006) | T1552.007 Container API; T1078.001 Default Accounts |
| `CredentialAccess:Kubernetes/TorIPCaller` | The same, from a Tor exit node IP address | Credential Access (TA0006) | T1552.007 Container API |
| `CredentialAccess:Kubernetes/AnomalousBehavior.SecretsAccessed` | A Kubernetes API commonly used to access secrets was invoked in an anomalous way | Credential Access (TA0006) | T1552.007 Container API |
| `DefenseEvasion:Kubernetes/MaliciousIPCaller` | An API commonly used to evade defensive measures was invoked from a known malicious IP address | Stealth (TA0005), Defense Impairment (TA0112) | T1070 Indicator Removal; T1685 Disable or Modify Tools |
| `DefenseEvasion:Kubernetes/MaliciousIPCaller.Custom` | The same, from an IP address on a custom threat list | Stealth (TA0005), Defense Impairment (TA0112) | T1070 Indicator Removal; T1685 Disable or Modify Tools |
| `DefenseEvasion:Kubernetes/SuccessfulAnonymousAccess` | The same, invoked by an unauthenticated user | Stealth (TA0005), Defense Impairment (TA0112) | T1070 Indicator Removal; T1078.001 Default Accounts |
| `DefenseEvasion:Kubernetes/TorIPCaller` | The same, from a Tor exit node IP address | Stealth (TA0005), Defense Impairment (TA0112) | T1070 Indicator Removal; T1685 Disable or Modify Tools |
| `Discovery:Kubernetes/MaliciousIPCaller` | An API commonly used to discover resources was invoked from an IP address | Discovery (TA0007) | T1613 Container and Resource Discovery |
| `Discovery:Kubernetes/MaliciousIPCaller.Custom` | The same, from an IP address on a custom threat list | Discovery (TA0007) | T1613 Container and Resource Discovery |
| `Discovery:Kubernetes/SuccessfulAnonymousAccess` | The same, invoked by an unauthenticated user | Discovery (TA0007) | T1613 Container and Resource Discovery; T1078.001 Default Accounts |
| `Discovery:Kubernetes/TorIPCaller` | The same, from a Tor exit node IP address | Discovery (TA0007) | T1613 Container and Resource Discovery |
| `Discovery:Kubernetes/AnomalousBehavior.PermissionChecked` | A user checked their access permission in an anomalous way | Discovery (TA0007) | T1069 Permission Groups Discovery |
| `Execution:Kubernetes/ExecInKubeSystemPod` | A command was executed inside a pod within the `kube-system` namespace | Execution (TA0002) | T1609 Container Administration Command |
| `Execution:Kubernetes/AnomalousBehavior.ExecInPod` | A command was executed inside a pod in an anomalous way | Execution (TA0002) | T1609 Container Administration Command |
| `Execution:Kubernetes/AnomalousBehavior.WorkloadDeployed` | A workload was launched in an anomalous way | Execution (TA0002) | T1610 Deploy Container |
| `Impact:Kubernetes/MaliciousIPCaller` | An API commonly used to tamper with resources was invoked from a known malicious IP address | Impact (TA0040) | T1485 Data Destruction; T1496.001 Compute Hijacking |
| `Impact:Kubernetes/MaliciousIPCaller.Custom` | The same, from an IP address on a custom threat list | Impact (TA0040) | T1485 Data Destruction; T1496.001 Compute Hijacking |
| `Impact:Kubernetes/SuccessfulAnonymousAccess` | The same, invoked by an unauthenticated user | Impact (TA0040) | T1485 Data Destruction; T1078.001 Default Accounts |
| `Impact:Kubernetes/TorIPCaller` | The same, from a Tor exit node IP address | Impact (TA0040) | T1485 Data Destruction; T1496.001 Compute Hijacking |
| `Persistence:Kubernetes/MaliciousIPCaller` | An API commonly used to obtain persistent access was invoked from a known malicious IP address | Persistence (TA0003) | T1098.006 Additional Container Cluster Roles |
| `Persistence:Kubernetes/MaliciousIPCaller.Custom` | The same, from an IP address on a custom threat list | Persistence (TA0003) | T1098.006 Additional Container Cluster Roles |
| `Persistence:Kubernetes/SuccessfulAnonymousAccess` | An API commonly used to obtain high-level permissions was invoked by an unauthenticated user | Persistence (TA0003) | T1098.006 Additional Container Cluster Roles; T1078.001 Default Accounts |
| `Persistence:Kubernetes/TorIPCaller` | The same as the first, from a Tor exit node IP address | Persistence (TA0003) | T1098.006 Additional Container Cluster Roles |
| `Persistence:Kubernetes/AnomalousBehavior.WorkloadDeployed!ContainerWithSensitiveMount` | A workload was deployed in an anomalous way, with a sensitive host path mounted inside it | Persistence (TA0003), Privilege Escalation (TA0004) | T1610 Deploy Container; T1611 Escape to Host |
| `PrivilegeEscalation:Kubernetes/AnomalousBehavior.RoleBindingCreated` | A RoleBinding or ClusterRoleBinding to an overly permissive role or sensitive namespace was created or modified | Privilege Escalation (TA0004) | T1098.006 Additional Container Cluster Roles |
| `PrivilegeEscalation:Kubernetes/AnomalousBehavior.RoleCreated` | A highly permissive Role or ClusterRole was created or modified in an anomalous way | Privilege Escalation (TA0004) | T1098.006 Additional Container Cluster Roles |
| `PrivilegeEscalation:Kubernetes/AnomalousBehavior.WorkloadDeployed!PrivilegedContainer` | A workload was launched with a privileged container in an anomalous way | Privilege Escalation (TA0004) | T1610 Deploy Container; T1611 Escape to Host |
| `Policy:Kubernetes/AdminAccessToDefaultServiceAccount` | The default service account was granted admin privileges | Persistence (TA0003), Privilege Escalation (TA0004) | T1098.006 Additional Container Cluster Roles |
| `Policy:Kubernetes/AnonymousAccessGranted` | The `system:anonymous` user was granted API permission | Initial Access (TA0001), Persistence (TA0003) | T1078.001 Default Accounts |
| `Policy:Kubernetes/ExposedDashboard` | The dashboard for a Kubernetes cluster was exposed to the internet | Initial Access (TA0001) | T1133 External Remote Services |
| `Policy:Kubernetes/KubeflowDashboardExposed` | The Kubeflow dashboard for a Kubernetes cluster was exposed to the internet | Initial Access (TA0001) | T1133 External Remote Services |

**Overlap with the project's own detections,** for the map: `Execution:Kubernetes/ExecInKubeSystemPod` and `Execution:Kubernetes/AnomalousBehavior.ExecInPod` overlap Falco's `kubectl exec` rule (C22); the `RoleBindingCreated` and `RoleCreated` findings overlap the `KubeRBACChangedOutsideArgoCD` alert and Kyverno's rules on roles; `Execution:Kubernetes/AnomalousBehavior.WorkloadDeployed` overlaps `KubeWorkloadCreatedOutsideArgoCD` (C12); the two `WorkloadDeployed!` findings describe pods that Kyverno's privileged and host-path rules refuse at admission, so on this cluster they would show an admission bypass. The `MaliciousIPCaller`, `TorIPCaller` and `SuccessfulAnonymousAccess` families need GuardDuty's threat intelligence and have no equivalent in the project's detections; with the API endpoint restricted to one `/32` and anonymous access off, they are expected only if that restriction fails.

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
| E14 | The Kyverno pods' zones, the backstop list, metrics-server's arguments, the admission plugins with AWS's URL | This checklist |
| E15 | The access entries and policies, the audit-log objects' listing | This checklist |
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

## Documents updated when the checklist is filed

In the same pull request as the filed checklist, as the spec's approach sets: the [statement of applicability](../security/controls-matrix.md)'s rows for aws.russetleaf.dev set to tested with the checklist's date; the Prowler result in [ADR 1007](../phase-1-russetleaf-dev/adr/1007-prowler-not-threatmapper.md)'s AWS open item; the Security Hub score in the plan's progress checklist notes; the [runbook index](../runbooks.md)'s dates for the two runbooks' AWS sections.
