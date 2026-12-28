# Setup guide: AWS Organization policy tests

The procedure that tests the AWS Organization's policies in the policy test account, `russetleaf-policy-test`, in the Policy Staging OU (Phase 1 [step 2.0](../plan.md#step-20-aws-organization-and-accounts-security-reference-architecture)). Every policy is attached to Policy Staging first and tested here before it is attached to the other OUs, and the tests are run again whenever a policy changes. The policies, their reasons and the OU structure are in [ADR 1019](../adr/1019-aws-multi-account-sra.md); the policy documents are in `russetleaf-infra/envs/org/policies/`.

Part 1 is a read-only script. Parts 2 to 5 change the account: each creates what it tests (a volume, a bucket, a CloudFront distribution, a move to the Suspended OU) and removes it in the same part; Part 6's calls are refused, or are dry runs, so they create nothing. Each part is run from start to end, so that whatever it creates is removed. A hand-off logs each block in a child shell of its own, so no block relies on a variable set by an earlier one: each block finds the resources it needs again by their names. Every resource is named by the [naming standard](../../standards/naming.md#aws)'s rule for test resources.

> [!NOTE]
> The commands in this guide are those the AWS CLI accepted when the procedure was last carried out, on 2026-12-20. AWS changes its services and their messages without notice, and its documentation can lag behind them. Before following a step, check AWS's current documentation, linked in [References](#references); where the output still differs, follow what AWS shows and fix this guide to match.

## Before starting

Have these ready:

- **The workstation** set up by `scripts/workstation/setup-ubuntu.sh`, with the AWS CLI v2, `jq` and `curl`, and a clone of `russetleaf-infra`.
- **The AWS CLI profiles** of the [AWS management account setup guide](aws-management-account.md#part-3-workstation-profiles-for-every-account-step-20), Part 3: `rl-mgmt-admin` and `rl-policytest-admin`.
- **A sign-in:** run `aws sso login --sso-session russetleaf` and sign in to the AWS access portal, `https://russetleaf.awsapps.com/start`, where the portal asks, in the order it shows them, for the Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (no PIN), then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button).
- **The policies applied** to Policy Staging (`tofu apply` in `russetleaf-infra/envs/org`), and `russetleaf-policy-test` in Policy Staging.

## Part 1: Run the read-only tests

`scripts/aws/test-org-policies.sh`, in `russetleaf-infra`, changes nothing. It checks:

- **The Region restriction:** a live request in `eu-west-1` is refused.
- **Every SCP deny,** through the IAM policy simulator, which evaluates SCPs but not RCPs, with the request set in `us-east-1` so that the Region SCP cannot produce the deny on its own: IAM users and access keys, passwords, the Identity Center SAML provider, leaving the Organization and closing the account, and the security services (denied to the read-only role, allowed to the admin role, the SCP's exception). An action that should be allowed is checked as a control. In `russetleaf-onprem`, users under the `/rl-onprem-cluster/` path are expected to be allowed.
- **The identity-provider and log-key denies** of the change built on 2026-12-27 ([project review](../../reviews/project-review-2026-12-27.md), findings `1c` and `1d`), once it is applied: `iam:CreateSAMLProvider` and `iam:TagSAMLProvider` on a SAML provider that is not Identity Center's, and `sso:CreateInstance`; and `ProtectLogKeys`'s five key actions (`kms:ScheduleKeyDeletion`, `kms:DisableKey`, `kms:PutKeyPolicy`, `kms:CreateGrant`, `kms:DisableKeyRotation`) on a simulated key whose `kms:ResourceAliases` context holds `alias/rl-org-cloudtrail` or `alias/rl-org-config`, the same action on a key with another alias as a control that must stay allowed, and `kms:DeleteAlias` and `kms:UpdateAlias` on `alias/rl-org-config`. The SCPs still on Policy Staging alone (`ProtectLogKeys`, and `ProtectIdentityProviders` if option B of finding `1c` is chosen, a decision pending) are tested only in `russetleaf-policy-test`; in another account the script prints a warning that they are not tested there, until the rollout's first change turns the check on ([improvement I1-64](../improvements.md)). Part 6 adds the live tests.
- **The declarative policy for EC2,** in both Regions: VPC Block Public Access, the instance metadata defaults, the serial console, and the snapshot and AMI public access blocks, each `ManagedBy` `declarative-policy`.
- **No default VPC** in either Region.
- **The AI services opt-out and the tag policy,** as effective policies.

1. **Run it:**

    ```bash
    cd ~/GitHub/russetleaf-infra
    scripts/aws/test-org-policies.sh
    ```

    Expected: every test passes, and the script exits `0`. Exit code `65` means a test failed; the failed test is named in red.

2. **In another account,** for the rollout to the other OUs, pass its profile: `scripts/aws/test-org-policies.sh --profile rl-onprem-admin`. Once the AI services opt-out policy is attached to the root, `--all-accounts` checks it in every account, the management account included.

## Part 2: Check that no member account has root credentials

The member accounts are created after centralized root access is enabled, so they have no root password, access keys or MFA devices. This block opens a root session in each member account with AWS's audit task policy, which lasts 15 minutes at most, and reads the three. The credentials stay in a child shell, inside the parentheses, in the operator's terminal and are never printed.

1. **Check each member account:**

    ```bash
    mgmt="$(aws sts get-caller-identity --profile rl-mgmt-admin \
      --query Account --output text)"
    aws organizations list-accounts --profile rl-mgmt-admin \
      --query 'Accounts[].[Id,Name]' --output text | sort -k2 |
      while read -r id name; do
        [ "${id}" = "${mgmt}" ] && continue
        (
          unset AWS_PROFILE
          tp='arn=arn:aws:iam::aws:policy/root-task/IAMAuditRootUserCredentials'
          creds="$(aws sts assume-root --profile rl-mgmt-admin \
            --region us-east-1 --target-principal "${id}" \
            --task-policy-arn "${tp}" --duration-seconds 900 \
            --query Credentials --output json)"
          AWS_ACCESS_KEY_ID="$(jq -r .AccessKeyId <<<"${creds}")"
          AWS_SECRET_ACCESS_KEY="$(jq -r .SecretAccessKey <<<"${creds}")"
          AWS_SESSION_TOKEN="$(jq -r .SessionToken <<<"${creds}")"
          export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
          login="$(aws iam get-login-profile --region us-east-1 2>&1 |
            grep -o NoSuchEntity || echo 'PASSWORD EXISTS')"
          keys="$(aws iam list-access-keys --region us-east-1 \
            --query 'length(AccessKeyMetadata)' --output text)"
          mfa="$(aws iam list-mfa-devices --region us-east-1 \
            --query 'length(MFADevices)' --output text)"
          echo "${name}: login ${login}, access keys ${keys}, MFA devices ${mfa}"
        )
      done
    ```

    Expected: one line for each member account, each ending `login NoSuchEntity, access keys 0, MFA devices 0`.

## Part 3: Test the tag policy

The tag policy enforces the values of `Project`, `Site` and `Env` on EC2 resources, which refuses a resource created with a wrong value, and reports the four keys, with the case of each key (`ManagedBy`, not `managedby`), without refusing anything. The test volume is 1 GiB in `us-east-1`, named `rl-use1-tag-policy-test`.

1. **Check the account and that no test volume is left, then try a wrong value:**

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    aws sts get-caller-identity "${p[@]}" --query Arn --output text
    aws ec2 describe-volumes "${p[@]}" \
      --filters Name=tag:Name,Values=rl-use1-tag-policy-test \
      --query 'Volumes[].VolumeId' --output text
    az="$(aws ec2 describe-availability-zones "${p[@]}" \
      --filters Name=zone-type,Values=availability-zone \
      --query 'AvailabilityZones[0].ZoneName' --output text)"
    echo "zone: ${az}"
    tags='ResourceType=volume,Tags=[{Key=Name,Value=rl-use1-tag-policy-test},'
    tags+='{Key=Env,Value=bogus}]'
    aws ec2 create-volume "${p[@]}" --availability-zone "${az}" \
      --size 1 --tag-specifications "${tags}" \
      --query VolumeId --output text
    ```

    Expected: an ARN with `assumed-role/AWSReservedSSO_admin_`; no output from `describe-volumes` (no test volume is left); `zone: us-east-1a`; then a blank line and `An error occurred (TagPolicyViolation) when calling the CreateVolume operation`, with no volume created.

2. **Create a volume with a wrong-case key, and read its compliance:**

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    az="$(aws ec2 describe-availability-zones "${p[@]}" \
      --filters Name=zone-type,Values=availability-zone \
      --query 'AvailabilityZones[0].ZoneName' --output text)"
    tags='ResourceType=volume,Tags=[{Key=Name,Value=rl-use1-tag-policy-test},'
    tags+='{Key=managedby,Value=opentofu}]'
    [[ "${az}" =~ ^us-east-1[a-z]$ ]] &&
      vol="$(aws ec2 create-volume "${p[@]}" --availability-zone "${az}" \
        --size 1 --tag-specifications "${tags}" \
        --query VolumeId --output text)"
    echo "volume: ${vol:-none}"
    [ -n "${vol:-}" ] &&
      aws ec2 wait volume-available "${p[@]}" --volume-ids "${vol}"
    aws resourcegroupstaggingapi get-resources "${p[@]}" \
      --resource-type-filters ec2:volume \
      --tag-filters Key=Name,Values=rl-use1-tag-policy-test \
      --include-compliance-details \
      --query 'ResourceTagMappingList[].ComplianceDetails' --output json
    ```

    Expected: `volume: vol-` followed by 17 characters, then one entry with `"NoncompliantKeys": ["managedby"]`, `"KeysWithNoncompliantValues": []`, the four keys under `MissingTagKeys` (`Site`, `Project`, `ManagedBy`, `Env`) and `"ComplianceStatus": false`. If the list is empty, the report has not caught up: wait five minutes and run the last command again, with the block's first line (`p=`) before it.

3. **Delete the volume:**

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    vol="$(aws ec2 describe-volumes "${p[@]}" \
      --filters Name=tag:Name,Values=rl-use1-tag-policy-test \
      --query 'Volumes[0].VolumeId' --output text)"
    echo "deleting: ${vol:-none}"
    [[ "${vol:-}" =~ ^vol-[0-9a-f]{17}$ ]] &&
      aws ec2 delete-volume "${p[@]}" --volume-id "${vol}" &&
      aws ec2 wait volume-deleted "${p[@]}" --volume-ids "${vol}"
    aws ec2 describe-volumes "${p[@]}" \
      --filters Name=tag:Name,Values=rl-use1-tag-policy-test \
      --query 'Volumes[].VolumeId' --output text
    echo "check done"
    ```

    Expected: `deleting: vol-...`, then nothing until `check done`.

## Part 4: Test the resource control policies

The three RCPs apply to the account's resources, whoever calls them: the identity perimeter refuses principals from outside the Organization, the secure transport policy refuses requests over plain HTTP, and the confused deputy policy refuses AWS services acting for a resource outside the Organization. The test bucket, `rl-policytest-rcp-test-<8 random characters>`, is made public by its own policy, so that only the RCPs stand between it and an anonymous caller; CloudFront with origin access control, named `rl-policytest-rcp-test`, then reads it as an AWS service. CloudFront may refuse a new account until AWS Support verifies it (AWS documents this only on re:Post); `russetleaf-policy-test` was not asked, on 2026-12-20.

The test needs the account to have no account-level S3 Block Public Access, which would block the public bucket policy. The account keeps its own setting, all four settings on (`envs/security`, step 2.1b), rather than the Organization's S3 policy, which would refuse the change ("`PutPublicAccessBlock` and `DeletePublicAccessBlock` operations will return an "Access Denied" error when the account is managed by organization-level policies"), so the first step turns it off and the last turns it on again.

1. **Check the account and that nothing from an earlier test is left, then turn off the account-level Block Public Access:**

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    aws sts get-caller-identity "${p[@]}" --query Arn --output text
    aws s3api list-buckets "${p[@]}" --query 'Buckets[].Name' --output text
    aws cloudfront list-distributions "${p[@]}" \
      --query 'DistributionList.Items[].Comment' --output text
    aws cloudfront list-origin-access-controls "${p[@]}" \
      --query 'OriginAccessControlList.Items[].Name' --output text
    acct="$(aws sts get-caller-identity "${p[@]}" --query Account --output text)"
    aws s3control get-public-access-block "${p[@]}" --account-id "${acct}" \
      --query 'PublicAccessBlockConfiguration.*' --output text
    left="$(aws s3api list-buckets "${p[@]}" --no-paginate --output text \
      --query "length(Buckets[?starts_with(Name, 'rl-policytest-rcp-test-')])")"
    left_cf="$(aws cloudfront list-distributions "${p[@]}" --no-paginate --output text \
      --query "length(DistributionList.Items[?Comment=='rl-policytest-rcp-test'] || \`[]\`)")"
    left_oac="$(aws cloudfront list-origin-access-controls "${p[@]}" --no-paginate --output text \
      --query "length(OriginAccessControlList.Items[?Name=='rl-policytest-rcp-test'] || \`[]\`)")"
    if [ "${left}" = 0 ] && [ "${left_cf}" = 0 ] && [ "${left_oac}" = 0 ]; then
      aws s3control delete-public-access-block "${p[@]}" --account-id "${acct}"
      aws s3control get-public-access-block "${p[@]}" --account-id "${acct}" \
        2>&1 | grep -o 'NoSuch[A-Za-z]*'
    else
      echo "leftovers from an earlier test (buckets ${left}, distributions ${left_cf}, origin access controls ${left_oac}): run step 6 first, nothing changed"
    fi
    ```

    Expected: the ARN; no buckets (no output); `None` for the distributions and for the origin access controls; `True` four times, the account's own setting; then `NoSuchPublicAccessBlockConfiguration` once it is deleted, which also rules out an Organization-level setting. The delete runs only when no test resource is left; otherwise the block prints `leftovers from an earlier test …` and changes nothing. If the delete is refused with "Access Denied", the Organization's S3 policy applies to the account: stop, since it should not, and check its attachments in `envs/org`.

2. **Create the bucket with a public-read policy:**

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    left="$(aws s3api list-buckets "${p[@]}" --no-paginate --output text \
      --query "length(Buckets[?starts_with(Name, 'rl-policytest-rcp-test-')])")"
    if [ "${left}" = 0 ]; then
      b="rl-policytest-rcp-test-$(tr -dc 'a-z0-9' </dev/urandom | head -c 8)"
      echo "bucket: ${b}"
      f=/dev/shm/rl-rcp-test.txt
      printf 'rcp test\n' >"${f}"
      aws s3api create-bucket "${p[@]}" --bucket "${b}" \
        --query Location --output text
      aws s3api put-object "${p[@]}" --bucket "${b}" --key test.txt \
        --body "${f}" --query ETag --output text
      bpa='BlockPublicAcls=true,IgnorePublicAcls=true,'
      bpa+='BlockPublicPolicy=false,RestrictPublicBuckets=false'
      aws s3api put-public-access-block "${p[@]}" --bucket "${b}" \
        --public-access-block-configuration "${bpa}"
      pol="$(jq -nc --arg r "arn:aws:s3:::${b}/test.txt" '{
        Version: "2012-10-17",
        Statement: [{Sid: "PublicReadTest", Effect: "Allow", Principal: "*",
          Action: "s3:GetObject", Resource: $r}]}')"
      aws s3api put-bucket-policy "${p[@]}" --bucket "${b}" --policy "${pol}"
      aws s3api get-bucket-policy-status "${p[@]}" --bucket "${b}" \
        --query PolicyStatus.IsPublic --output text
    else
      echo "a test bucket already exists (${left}): nothing created; use the block below, or step 6 to start again"
    fi
    ```

    Expected: the bucket's name, `/` and its name, an entity tag, then `True`. The block creates a bucket only when no test bucket exists, so running it again never makes a second one (the later steps find the bucket by its prefix, and step 6 deletes one): S3 rates the policy public, so S3 itself would let anyone read the object. If `put-bucket-policy` fails because `BlockPublicPolicy` prevents it, the bucket's setting has not taken effect yet: wait a minute and run this block, which finds the bucket again by name (a logged block's variables do not reach the next one) and repeats the policy's last three commands:

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    b="$(aws s3api list-buckets "${p[@]}" \
      --query "Buckets[?starts_with(Name, 'rl-policytest-rcp-test-')].Name | [0]" --no-paginate --output text)"
    if [[ "${b}" =~ ^rl-policytest-rcp-test-[a-z0-9]{8}$ ]]; then
      pol="$(jq -nc --arg r "arn:aws:s3:::${b}/test.txt" '{
        Version: "2012-10-17",
        Statement: [{Sid: "PublicReadTest", Effect: "Allow", Principal: "*",
          Action: "s3:GetObject", Resource: $r}]}')"
      aws s3api put-bucket-policy "${p[@]}" --bucket "${b}" --policy "${pol}"
      aws s3api get-bucket-policy-status "${p[@]}" --bucket "${b}" \
        --query PolicyStatus.IsPublic --output text
    else
      echo "bucket: NONE (step 2's first part did not create it)"
    fi
    ```

    Expected: `True`.

    The `| [0]` queries in this part use `--no-paginate`: with `--output text`, the AWS CLI "runs the query once on *each page* of the output", so "the query includes the first matching element on each page which can result in unexpected extra output" ([AWS CLI output format](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-output-format.html)); with one request there is one page, so one value.

3. **Request the object three ways:**

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    b="$(aws s3api list-buckets "${p[@]}" \
      --query "Buckets[?starts_with(Name, 'rl-policytest-rcp-test-')].Name | [0]" --no-paginate --output text)"
    if [[ "${b}" =~ ^rl-policytest-rcp-test-[a-z0-9]{8}$ ]]; then
      curl -s -o /dev/null -w 'anonymous HTTPS: %{http_code}\n' \
        "https://${b}.s3.us-east-1.amazonaws.com/test.txt"
      aws s3api get-object "${p[@]}" --bucket "${b}" --key test.txt \
        --endpoint-url http://s3.us-east-1.amazonaws.com /dev/null
      aws s3api get-object "${p[@]}" --bucket "${b}" --key test.txt \
        /dev/null --query ContentLength --output text
    else
      echo "bucket: NONE (run step 2 first)"
    fi
    ```

    Expected:

    - `anonymous HTTPS: 403`: the identity perimeter refuses a caller outside the Organization. S3 returns only a generic Access Denied to such a caller, so the deny is attributed by elimination: the bucket policy allows it, Block Public Access is off for policies, ACLs are disabled, and SCPs do not apply to anonymous callers.
    - A blank line, then `An error occurred (AccessDenied) when calling the GetObject operation: User: arn:aws:sts::<account ID>:assumed-role/AWSReservedSSO_admin_<suffix>/<user> is not authorized to perform: s3:GetObject on resource: "arn:aws:s3:::<bucket>/test.txt" with an explicit deny in a resource control policy: arn:aws:organizations::<management account ID>:policy/<organization ID>/resource_control_policy/<policy ID>`. The policy ID is that of `SecureTransport` (`aws organizations describe-policy --policy-id <policy ID> --profile rl-mgmt-admin`).
    - `9`: the same signed request over HTTPS succeeds, the control.

4. **Create the origin access control and the CloudFront distribution:**

    ```bash
    unset dist domain
    p=(--profile rl-policytest-admin --region us-east-1)
    b="$(aws s3api list-buckets "${p[@]}" \
      --query "Buckets[?starts_with(Name, 'rl-policytest-rcp-test-')].Name | [0]" --no-paginate --output text)"
    oc='Name=rl-policytest-rcp-test,SigningProtocol=sigv4,'
    oc+='SigningBehavior=always,OriginAccessControlOriginType=s3'
    oac=
    if [[ "${b}" =~ ^rl-policytest-rcp-test-[a-z0-9]{8}$ ]]; then
      oac="$(aws cloudfront create-origin-access-control "${p[@]}" \
        --origin-access-control-config "${oc}" \
        --query OriginAccessControl.Id --output text)"
    else
      echo "bucket: NONE, nothing created"
    fi
    echo "oac: ${oac}"
    cfg="$(jq -nc --arg b "${b}" --arg oac "${oac}" \
      --arg ref "rl-policytest-rcp-test-$(date +%s)" '{
      CallerReference: $ref, Comment: "rl-policytest-rcp-test",
      Enabled: true, PriceClass: "PriceClass_100",
      Origins: {Quantity: 1, Items: [{Id: "s3",
        DomainName: ($b + ".s3.us-east-1.amazonaws.com"),
        OriginAccessControlId: $oac,
        S3OriginConfig: {OriginAccessIdentity: ""}}]},
      DefaultCacheBehavior: {TargetOriginId: "s3",
        ViewerProtocolPolicy: "https-only",
        CachePolicyId: "658327ea-f89d-4fab-a63d-7e88639e58f6"}}')"
    [[ "${oac}" =~ ^E[A-Z0-9]+$ ]] &&
      read -r dist domain < <(aws cloudfront create-distribution "${p[@]}" \
        --distribution-config "${cfg}" \
        --query 'Distribution.[Id,DomainName]' --output text)
    echo "distribution: ${dist:-none} ${domain:-}"
    ```

    Expected: `oac: E...`, then `distribution: E... <name>.cloudfront.net`. If `create-distribution` is refused because the account must be verified, open a case with AWS Support, record it in the roadmap's [lead times](../roadmap.md#lead-times), and at step 6 delete only the origin access control, the object, the policy and the bucket.

5. **Read the object through CloudFront:** the bucket policy is replaced by one that allows only this distribution, as AWS's origin access control guide gives it; the wait for the distribution to deploy takes 5 to 15 minutes, 35 at most.

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    b="$(aws s3api list-buckets "${p[@]}" \
      --query "Buckets[?starts_with(Name, 'rl-policytest-rcp-test-')].Name | [0]" --no-paginate --output text)"
    read -r dist domain < <(aws cloudfront list-distributions "${p[@]}" \
      --query "DistributionList.Items[?Comment=='rl-policytest-rcp-test'] | [0].[Id,DomainName]" --no-paginate --output text)
    if [[ "${dist:-}" =~ ^E[A-Z0-9]+$ ]] && [[ "${b}" =~ ^rl-policytest-rcp-test-[a-z0-9]{8}$ ]]; then
      acct="$(aws sts get-caller-identity "${p[@]}" \
        --query Account --output text)"
      pol="$(jq -nc --arg r "arn:aws:s3:::${b}/test.txt" \
        --arg src "arn:aws:cloudfront::${acct}:distribution/${dist}" '{
        Version: "2012-10-17",
        Statement: [{Sid: "CloudFrontReadTest", Effect: "Allow",
          Principal: {Service: "cloudfront.amazonaws.com"},
          Action: "s3:GetObject", Resource: $r,
          Condition: {StringEquals: {"AWS:SourceArn": $src}}}]}')"
      aws s3api put-bucket-policy "${p[@]}" --bucket "${b}" --policy "${pol}"
      aws cloudfront wait distribution-deployed "${p[@]}" --id "${dist}"
      curl -s -w '\nCloudFront: %{http_code}\n' "https://${domain}/test.txt"
    else
      echo "no distribution from step 4, or no bucket: stop"
    fi
    ```

    Expected: `rcp test`, a blank line, then `CloudFront: 200`. CloudFront reads the bucket as an AWS service, over HTTPS, so the identity perimeter and the secure transport policy let it through, and the confused deputy policy does not block it. AWS does not document whether CloudFront's requests carry `aws:SourceAccount` and `aws:SourceOrgID`, so this shows that the confused deputy policy does not block the Organization's own distribution, not that it compared the Organization. A `CloudFront: 000` means the new name does not resolve yet: after a minute, run this block, which finds the distribution's name again itself:

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    domain="$(aws cloudfront list-distributions "${p[@]}" \
      --query "DistributionList.Items[?Comment=='rl-policytest-rcp-test'] | [0].DomainName" --no-paginate --output text)"
    if [[ "${domain:-}" == *.cloudfront.net ]]; then
      curl -s -w '\nCloudFront: %{http_code}\n' "https://${domain}/test.txt"
    else
      echo "no distribution from step 4: stop"
    fi
    ```

    Expected: as above, `rcp test`, a blank line, then `CloudFront: 200`.

6. **Delete everything:** a distribution must be disabled, and the change deployed, before it can be deleted, which is another wait of 5 to 15 minutes.

    ```bash
    p=(--profile rl-policytest-admin --region us-east-1)
    f=/dev/shm/rl-rcp-test.txt
    acct="$(aws sts get-caller-identity "${p[@]}" --query Account --output text)"
    b="$(aws s3api list-buckets "${p[@]}" \
      --query "Buckets[?starts_with(Name, 'rl-policytest-rcp-test-')].Name | [0]" --no-paginate --output text)"
    dist="$(aws cloudfront list-distributions "${p[@]}" \
      --query "DistributionList.Items[?Comment=='rl-policytest-rcp-test'] | [0].Id" --no-paginate --output text)"
    oac="$(aws cloudfront list-origin-access-controls "${p[@]}" \
      --query "OriginAccessControlList.Items[?Name=='rl-policytest-rcp-test'] | [0].Id" --no-paginate --output text)"
    echo "bucket: ${b}  distribution: ${dist}  oac: ${oac}"
    if [[ "${dist}" =~ ^E[A-Z0-9]+$ ]]; then
      aws cloudfront get-distribution-config "${p[@]}" --id "${dist}" \
        --output json >"${f}.json"
      etag="$(jq -r .ETag "${f}.json")"
      jq '.DistributionConfig | .Enabled = false' "${f}.json" >"${f}.off.json"
      etag="$(aws cloudfront update-distribution "${p[@]}" --id "${dist}" \
        --if-match "${etag}" --distribution-config "file://${f}.off.json" \
        --query ETag --output text)"
      aws cloudfront wait distribution-deployed "${p[@]}" --id "${dist}"
      aws cloudfront delete-distribution "${p[@]}" --id "${dist}" \
        --if-match "${etag}"
    else
      echo "no distribution to delete"
    fi
    if [[ "${oac}" =~ ^E[A-Z0-9]+$ ]]; then
      etag="$(aws cloudfront get-origin-access-control "${p[@]}" \
        --id "${oac}" --query ETag --output text)"
      aws cloudfront delete-origin-access-control "${p[@]}" --id "${oac}" \
        --if-match "${etag}"
    else
      echo "no origin access control to delete"
    fi
    if [[ "${b}" =~ ^rl-policytest-rcp-test-[a-z0-9]{8}$ ]]; then
      aws s3api delete-object "${p[@]}" --bucket "${b}" --key test.txt
      aws s3api delete-bucket-policy "${p[@]}" --bucket "${b}"
      aws s3api delete-bucket "${p[@]}" --bucket "${b}"
    else
      echo "no bucket to delete"
    fi
    rm -f -- "${f}" "${f}.json" "${f}.off.json"
    aws s3api list-buckets "${p[@]}" --query 'Buckets[].Name' --output text
    aws cloudfront list-distributions "${p[@]}" \
      --query 'DistributionList.Items[].Comment' --output text
    aws cloudfront list-origin-access-controls "${p[@]}" \
      --query 'OriginAccessControlList.Items[].Name' --output text
    aws s3control put-public-access-block "${p[@]}" --account-id "${acct}" \
      --public-access-block-configuration 'BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true'
    aws s3control get-public-access-block "${p[@]}" --account-id "${acct}" \
      --query 'PublicAccessBlockConfiguration.*' --output text
    echo "cleanup done"
    ```

    Expected: first the test's bucket, distribution and origin access control, found again by name since a logged block's variables do not reach the next one; then no buckets (no output), `None`, `None`, `True` four times (the account's Block Public Access on again, as `envs/security` sets it, so its next plan shows no change), `cleanup done`. Each deletion runs only when its resource was found, so after step 4 was refused the block prints `no distribution to delete` and still deletes the origin access control, the object, the policy and the bucket. If the origin access control is reported still in use, the distribution's deletion has not finished: wait a minute and run the whole block again; what is already gone prints `no … to delete`.

## Part 5: Test account suspension

The Suspended OU has the `DenyAll` SCP: moving a compromised account there is the first step of containing it. The test moves `russetleaf-policy-test` there and back. While it is there, it also loses Policy Staging's other policies (the RCPs, the declarative policy for EC2, the AI services opt-out and the tag policy), and a declarative policy's settings roll back while it is detached, so the last step checks they are in force again. The account has no VPCs or buckets, so nothing is exposed meanwhile, and SCPs never apply to the management account, so the move back cannot be blocked. OpenTofu places the account in Policy Staging, so a `tofu apply` in `envs/org` also moves it back.

1. **Check the OUs and where the account is:**

    ```bash
    r=(--profile rl-mgmt-admin)
    root="$(aws organizations list-roots "${r[@]}" \
      --query 'Roots[0].Id' --output text)"
    susp="$(aws organizations list-organizational-units-for-parent \
      "${r[@]}" --parent-id "${root}" \
      --query "OrganizationalUnits[?Name=='Suspended'].Id" --output text)"
    stage="$(aws organizations list-organizational-units-for-parent \
      "${r[@]}" --parent-id "${root}" \
      --query "OrganizationalUnits[?Name=='Policy Staging'].Id" \
      --output text)"
    pt="$(aws organizations list-accounts "${r[@]}" \
      --query "Accounts[?Name=='russetleaf-policy-test'].Id" --output text)"
    echo "Suspended: ${susp}  Policy Staging: ${stage}"
    parent="$(aws organizations list-parents "${r[@]}" --child-id "${pt}" \
      --query 'Parents[0].Id' --output text)"
    [ "${parent}" = "${stage}" ] && echo "in Policy Staging: yes"
    aws organizations list-policies-for-target "${r[@]}" \
      --target-id "${susp}" --filter SERVICE_CONTROL_POLICY \
      --query 'Policies[].Name' --output text
    aws s3api list-buckets --profile rl-policytest-admin \
      --query 'length(Buckets)' --output text
    ```

    Expected: the two OU IDs, `in Policy Staging: yes`, `FullAWSAccess` and `DenyAll`, then `0`.

2. **Move the account to Suspended and check it is denied:**

    ```bash
    r=(--profile rl-mgmt-admin)
    root="$(aws organizations list-roots "${r[@]}" \
      --query 'Roots[0].Id' --output text)"
    susp="$(aws organizations list-organizational-units-for-parent \
      "${r[@]}" --parent-id "${root}" \
      --query "OrganizationalUnits[?Name=='Suspended'].Id" --output text)"
    stage="$(aws organizations list-organizational-units-for-parent \
      "${r[@]}" --parent-id "${root}" \
      --query "OrganizationalUnits[?Name=='Policy Staging'].Id" \
      --output text)"
    pt="$(aws organizations list-accounts "${r[@]}" \
      --query "Accounts[?Name=='russetleaf-policy-test'].Id" --output text)"
    aws organizations move-account "${r[@]}" --account-id "${pt}" \
      --source-parent-id "${stage}" --destination-parent-id "${susp}"
    denied=no
    for i in $(seq 18); do
      if aws s3api list-buckets --profile rl-policytest-admin 2>&1 \
        | grep -q 'explicit deny in a service control policy'; then
        denied=yes
        echo "denied after check ${i}"
        break
      fi
      sleep 10
    done
    echo "denied by the SCP: ${denied}"
    aws s3api list-buckets --profile rl-policytest-admin
    aws ec2 describe-vpcs --profile rl-policytest-admin --region us-east-1
    aws sts get-caller-identity --profile rl-policytest-admin \
      --query Arn --output text
    ```

    Expected: `denied after check <n>` and `denied by the SCP: yes`; an `AccessDenied` for `ListBuckets` and an `UnauthorizedOperation` for `DescribeVpcs`, each with an explicit deny in a service control policy (EC2 may give an encoded message instead); then the ARN, since AWS answers `GetCallerIdentity` whatever the policies. If the loop ends with `denied by the SCP: no`, run step 3 at once, so the account does not stay in Suspended.

3. **Move the account back and check its policies:**

    ```bash
    r=(--profile rl-mgmt-admin)
    root="$(aws organizations list-roots "${r[@]}" \
      --query 'Roots[0].Id' --output text)"
    susp="$(aws organizations list-organizational-units-for-parent \
      "${r[@]}" --parent-id "${root}" \
      --query "OrganizationalUnits[?Name=='Suspended'].Id" --output text)"
    stage="$(aws organizations list-organizational-units-for-parent \
      "${r[@]}" --parent-id "${root}" \
      --query "OrganizationalUnits[?Name=='Policy Staging'].Id" \
      --output text)"
    pt="$(aws organizations list-accounts "${r[@]}" \
      --query "Accounts[?Name=='russetleaf-policy-test'].Id" --output text)"
    aws organizations move-account "${r[@]}" --account-id "${pt}" \
      --source-parent-id "${susp}" --destination-parent-id "${stage}"
    allowed=no
    for i in $(seq 18); do
      if aws s3api list-buckets --profile rl-policytest-admin \
        >/dev/null 2>&1; then
        allowed=yes
        echo "allowed after check ${i}"
        break
      fi
      sleep 10
    done
    echo "allowed again: ${allowed}"
    parent="$(aws organizations list-parents "${r[@]}" --child-id "${pt}" \
      --query 'Parents[0].Id' --output text)"
    if [ "${parent}" = "${stage}" ]; then
      echo "in Policy Staging: yes"
    else
      echo "in Policy Staging: NO, parent is ${parent}"
    fi
    aws ec2 describe-vpcs --profile rl-policytest-admin --region us-east-1 \
      --query 'length(Vpcs)' --output text
    for reg in us-east-1 us-west-2; do
      aws ec2 describe-vpc-block-public-access-options \
        --profile rl-policytest-admin --region "${reg}" --query \
        'VpcBlockPublicAccessOptions.[InternetGatewayBlockMode,ManagedBy]' \
        --output text
      aws ec2 get-serial-console-access-status \
        --profile rl-policytest-admin --region "${reg}" \
        --query '[SerialConsoleAccessEnabled,ManagedBy]' --output text
    done
    for t in DECLARATIVE_POLICY_EC2 AISERVICES_OPT_OUT_POLICY TAG_POLICY
    do
      aws organizations describe-effective-policy "${r[@]}" \
        --policy-type "${t}" --target-id "${pt}" \
        --query 'EffectivePolicy.PolicyType' --output text
    done
    ```

    Expected: `allowed after check <n>`, `allowed again: yes`, `in Policy Staging: yes`, `0`; for each Region `block-bidirectional` with `declarative-policy`, then `False` with `declarative-policy`; then the three policy types. If a Region still shows `account` or `off`, wait 2 minutes and run the block's lines from `r=` to `pt=` again, followed by the lines from `for reg` on.

## Part 6: Live tests of the identity-provider and log-key denies

> [!IMPORTANT]
> This part is written for the change built on 2026-12-27 ([project review](../../reviews/project-review-2026-12-27.md), findings `1c` and `1d`), whose apply is pending, and goes through the verifier, checked against AWS's current documentation, before it is used for the first time. Its first step is also the last step of that change's hand-off; its second belongs to the first change of `ProtectLogKeys`'s rollout ([improvement I1-64](../improvements.md)).

Part 1 simulates every deny. These two live calls add evidence that AWS refuses the real request, and each is safe whatever the answer: the first sends a document IAM would reject as SAML metadata, so nothing is created even if the SCP failed, and the second is a dry run, which "will always fail" in KMS (the [AWS KMS Developer Guide](https://docs.aws.amazon.com/kms/latest/developerguide/testing-permissions.html)). Three denied calls are never made live: `sso:CreateInstance`, which has no dry run and would create an Identity Center account instance if the deny failed, and `kms:ScheduleKeyDeletion` and `kms:PutKeyPolicy` on a log key, which KMS cannot dry-run and which would really change the key.

1. **After the change is applied: a new SAML provider in `russetleaf-policy-test` is refused.** The metadata document is placeholder text, not SAML metadata:

    ```bash
    doc="<x>$(printf '%01000d' 0)</x>"
    aws iam create-saml-provider --profile rl-policytest-admin \
      --name rl-policytest-saml-test --saml-metadata-document "${doc}" 2>&1 |
      grep -oE 'AccessDenied|with an explicit deny in a service control policy' | sort -u
    aws iam list-saml-providers --profile rl-policytest-admin \
      --query "SAMLProviderList[?ends_with(Arn, '/rl-policytest-saml-test')] | length(@)" \
      --output text
    unset doc
    ```

    Expected: `AccessDenied`, `with an explicit deny in a service control policy`, then `0`. If the first lines are missing and the error is `InvalidInput`, IAM checked the document before the SCP, so the SCP was not tested; nothing was created. If the count is not `0`, delete the provider with `aws iam delete-saml-provider --profile rl-policytest-admin --saml-provider-arn <arn>` and stop: the deny failed.

2. **In the rollout's first change, once `ProtectLogKeys` is attached to `russetleaf-log-archive`: a grant on Config's key is refused.** The key's ID and the account's ID are looked up and never shown:

    ```bash
    key="$(aws kms describe-key --profile rl-logs-admin --region us-east-1 \
      --key-id alias/rl-org-config --query KeyMetadata.KeyId --output text)"
    id="$(aws sts get-caller-identity --profile rl-logs-admin --query Account --output text)"
    aws kms create-grant --profile rl-logs-admin --region us-east-1 --key-id "${key}" \
      --grantee-principal "arn:aws:iam::${id}:root" --operations Decrypt --dry-run 2>&1 |
      grep -oE 'AccessDeniedException|DryRunOperationException|with an explicit deny in a service control policy' |
      sort -u
    unset key id
    ```

    Expected: `AccessDeniedException` and `with an explicit deny in a service control policy`. `DryRunOperationException` means the call would have been allowed: stop, the deny failed. `AccessDeniedException` without the SCP line means something else refused it, so the SCP was not shown to work: stop and check the message.

## Checks

These match the step's test in the [plan](../plan.md#step-20-aws-organization-and-accounts-security-reference-architecture):

- [ ] `test-org-policies.sh` passes in `russetleaf-policy-test` (Part 1).
- [ ] No member account has a root password, access key or MFA device (Part 2).
- [ ] The tag policy refuses a wrong value and reports a wrong-case key (Part 3).
- [ ] An anonymous request and a request over plain HTTP are refused by the RCPs, and CloudFront with origin access control reads the bucket (Part 4); nothing from the test is left.
- [ ] An account in the Suspended OU is denied everything, and back in Policy Staging has its policies again (Part 5).
- [ ] Once the change built on 2026-12-27 is applied: a new SAML provider is refused by an SCP, and none is created; at the rollout's first change, a dry-run grant on Config's key is refused by an SCP (Part 6).

## If something goes wrong

- **A long command arrives in pieces** (`command not found` for a word such as `--query`): the lines were broken by the paste. Nothing runs whole, and the guards in each block stop a broken run before it creates anything; check with the read-only command at the start of the part, and paste the block again.
- **The terminal closes during Part 4:** run step 6 again in a new terminal: it finds the bucket, distribution and origin access control again by name, deletes each one it finds, and turns the account's Block Public Access on again.
- **The account stays in Suspended:** run Part 5, step 3; if the move fails, `tofu apply` in `russetleaf-infra/envs/org` moves the account back to Policy Staging.

## References

- AWS: ["MoveAccount"](https://docs.aws.amazon.com/organizations/latest/APIReference/API_MoveAccount.html), checked 2026-12-20
- AWS: ["Declarative policies"](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_declarative.html), checked 2026-12-20
- AWS: ["Resource control policies (RCPs)"](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_rcps.html), checked 2026-12-20
- AWS: ["Service control policies (SCPs)"](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html), checked 2026-12-20
- AWS: ["Troubleshoot access denied (403 Forbidden) errors in Amazon S3"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-403-errors.html), checked 2026-12-20
- AWS: ["Blocking public access to your Amazon S3 storage"](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html), checked 2026-12-20
- AWS: ["Restrict access to an Amazon S3 origin"](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html), checked 2026-12-20
- AWS: ["DistributionConfig"](https://docs.aws.amazon.com/cloudfront/latest/APIReference/API_DistributionConfig.html), CloudFront API reference, checked 2026-12-20
- AWS: ["Use managed cache policies"](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-cache-policies.html), checked 2026-12-20
- AWS: ["GetCallerIdentity"](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html), checked 2026-12-20
- AWS: ["Use Service Control Policies to control account instance creation"](https://docs.aws.amazon.com/singlesignon/latest/userguide/control-account-instance.html), IAM Identity Center User Guide, checked 2026-12-27
- AWS: ["Testing your permissions"](https://docs.aws.amazon.com/kms/latest/developerguide/testing-permissions.html), AWS KMS Developer Guide, checked 2026-12-27
- AWS: ["AWS global condition context keys"](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html), checked 2026-12-20
- AWS: ["Setting the output format in the AWS CLI"](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-output-format.html), checked 2026-12-28
- AWS: ["Using the pagination options in the AWS CLI"](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-pagination.html), checked 2026-12-28
