# Setup guide: AWS Organization policy tests

The procedure that tests the AWS Organization's policies in the policy test account, `russetleaf-policy-test`, in the Policy Staging OU (Phase 1 [step 2.0](../plan.md#step-20-aws-organization-and-accounts-security-reference-architecture)). Every policy is attached to Policy Staging first and tested here before it is attached to the other OUs, and the tests are run again whenever a policy changes. The policies, their reasons and the OU structure are in [ADR 1019](../adr/1019-aws-multi-account-sra.md); the policy documents are in `russetleaf-infra/envs/org/policies/`.

Part 1 is a read-only script. Parts 2 to 5 change the account: each creates what it tests (a volume, a bucket, a CloudFront distribution, a move to the Suspended OU) and removes it in the same part; Part 6's calls are refused, or are dry runs, so they create nothing. Part 7's model calls create no resource, but cost a few cents and subscribe the account to the model they call. Each part is run from start to end, so that whatever it creates is removed. A hand-off logs each block in a child shell of its own, so no block relies on a variable set by an earlier one: each block finds the resources it needs again by their names. Every resource is named by the [naming standard](../../standards/naming.md#aws)'s rule for test resources.

> [!NOTE]
> The commands in this guide are those the AWS CLI accepted when the procedure was last carried out, on 2026-12-20. AWS changes its services and their messages without notice, and its documentation can lag behind them. Before following a step, check AWS's current documentation, linked in [References](#references); where the output still differs, follow what AWS shows and fix this guide to match.

## Before starting

Have these ready:

- **The workstation** set up by `scripts/workstation/setup-ubuntu.sh`, with the AWS CLI v2, `jq` and `curl`, and a clone of `russetleaf-infra`.
- **The AWS CLI profiles** of the [AWS management account setup guide](aws-management-account.md#part-3-workstation-profiles-for-every-account-step-20), Part 3: `rl-mgmt-admin` and `rl-policytest-admin`.
- **A sign-in:** run `aws sso login --sso-session russetleaf` and sign in to the AWS access portal, `https://russetleaf.awsapps.com/start`, where the portal asks, in the order it shows them, for the Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (and its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it), then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button).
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

## Part 7: Test the inference profile exception

> [!IMPORTANT]
> This part tests `RestrictRegionsBedrockProfile`, the Region SCP with one exception for the United States inference profile of Claude Haiku 5.5 (Phase 2 [step 1.2 spec](../../specs/phase-2/1.2-aws-ai-resources.md), decision 1 A; russetleaf-infra #119). It is run once #119 is merged and `envs/org` is applied, which attaches the policy to Policy Staging in place of `RestrictRegions`; the apply has a hand-off of its own, with `tools/check_plan.py`. The verifier checked the policy's condition and every command below against AWS's documentation on 2026-12-29. How the policy then reaches the real OUs is pending the operator (the spec's decisions 10 and 11).

The policy adds `ArnNotLikeIfExists` on `bedrock:InferenceProfileArn` to `DenyOutsideAllowedRegions`, so that a call through `us.anthropic.claude-haiku-5-5` made in `us-east-1` may be routed to `us-east-2`. The part shows that, in `russetleaf-policy-test`:

- a Claude Haiku 5.5 call through the United States profile from `us-east-1` works, including the requests routed to `us-east-2`;
- other requests in `us-east-2` are still refused by an SCP: one with no profile, one through another United States profile (that of Amazon Nova Lite), and an SQS call.

Only calls made in `us-east-1` are exempt. AWS's note on the exemption reads "This exemption can't bypass the Region restriction on the originating call": the same profile called from `us-west-2` carries a `us-west-2` profile ARN, which the condition does not match, so it is still denied when routed to `us-east-2`.

Cost: 20 Claude Haiku 5.5 calls with at most 1,024 output tokens each, and 20 Amazon Nova Lite calls with at most 10, a few cents in all, billed to `russetleaf-policy-test`. The Haiku calls have the larger limit because Claude Haiku 5.5 thinks by default and its thinking counts toward the limit: "Adaptive thinking is on unless you turn thinking off with `thinking: {"type": "disabled"}`", and "**Thinking counts toward `max_tokens`.** A request with a small limit can stop with `stop_reason: "max_tokens"` before any text. Raise the limit to leave room for thinking, or choose a lower effort level" ([Claude Haiku 5.5 migration guide](https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide), read 2026-12-29). The account IDs are masked in the output.

The first Haiku call subscribes that account to the model through AWS Marketplace and accepts the model's license ([request access to models](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html), read 2026-12-29). The subscription has three prerequisites, which the same page lists:

- **AWS Marketplace permissions:** "Your IAM role must have `aws-marketplace:Subscribe`, `aws-marketplace:Unsubscribe`, and `aws-marketplace:ViewSubscriptions` permissions." The `admin` permission set (`AdministratorAccess`) grants them, and step 2's case 5 checks that Policy Staging's SCPs do not deny `aws-marketplace:Subscribe`.
- **A payment method:** "Your AWS account must have a valid payment method configured for AWS Marketplace purchases."
- **Time:** "During this setup period (up to 15 minutes), your API calls may succeed temporarily while the subscription is being finalized. If any prerequisites are missing, the subscription attempt fails and subsequent API calls will return `AccessDeniedException`. After granting the necessary permissions, it may take up to 2 minutes for the subscription to complete."

1. **Check the sign-in and the SCPs on Policy Staging (read-only):** the profiles are `rl-policytest-admin` and `rl-mgmt-admin`, from [Before starting](#before-starting).

    ```bash
    for p in rl-policytest-admin rl-mgmt-admin; do
      printf '%s: ' "$p"
      aws sts get-caller-identity --profile "$p" --query Arn --output text 2>&1 |
        sed 's/[0-9]\{12\}/<account>/g'
    done
    acct="$(aws sts get-caller-identity --profile rl-policytest-admin \
      --query Account --output text)"
    ou="$(aws organizations list-parents --child-id "$acct" \
      --profile rl-mgmt-admin --query 'Parents[0].Id' --output text)"
    aws organizations describe-organizational-unit --organizational-unit-id "$ou" \
      --profile rl-mgmt-admin --query 'OrganizationalUnit.Name' --output text
    aws organizations list-policies-for-target --target-id "$ou" \
      --filter SERVICE_CONTROL_POLICY --profile rl-mgmt-admin \
      --query 'sort(Policies[].Name)' --output text | tr '\t' '\n'
    ```

    Expected:

    - `rl-policytest-admin: arn:aws:sts::<account>:assumed-role/AWSReservedSSO_admin_.../...`, and the same form for `rl-mgmt-admin`;
    - then `Policy Staging`;
    - then the SCP names, one per line, including `RestrictRegionsBedrockProfile` and **not** `RestrictRegions`.

    If a line shows `Token has expired` or `Error loading SSO Token`, sign in again as [Before starting](#before-starting) gives it (`aws sso login --sso-session russetleaf`), then run this step again. If `RestrictRegions` is listed or `RestrictRegionsBedrockProfile` is missing, the apply has not happened or failed: stop.

2. **Simulate the SCPs for five cases (read-only):** the IAM policy simulator evaluates the account's SCPs for the `admin` role, with the request context set by hand, so the outcome does not depend on which Region Bedrock routes a call to.

    ```bash
    acct="$(aws sts get-caller-identity --profile rl-policytest-admin \
      --query Account --output text)"
    role="$(aws iam list-roles --profile rl-policytest-admin \
      --path-prefix /aws-reserved/sso.amazonaws.com/ \
      --query "Roles[?starts_with(RoleName, 'AWSReservedSSO_admin_')].Arn" \
      --output text)"
    # The third argument holds the context entries, split on spaces on purpose
    sim() {
      aws iam simulate-principal-policy --profile rl-policytest-admin \
        --region us-east-1 --policy-source-arn "$role" \
        --action-names "$1" --resource-arns "$2" --context-entries $3 \
        --query 'EvaluationResults[0].[EvalDecision,OrganizationsDecisionDetail.AllowedByOrganizations]' \
        --output text 2>&1 | tr '\t' ' ' | sed 's/[0-9]\{12\}/<account>/g'
    }
    r='ContextKeyName=aws:RequestedRegion,ContextKeyValues=us-east-2,ContextKeyType=string'
    k='ContextKeyName=bedrock:InferenceProfileArn,ContextKeyType=string,ContextKeyValues='
    haiku="arn:aws:bedrock:us-east-1:${acct}:inference-profile/us.anthropic.claude-haiku-5-5"
    nova="arn:aws:bedrock:us-east-1:${acct}:inference-profile/us.amazon.nova-lite-v1:0"
    echo "1 haiku profile, us-east-2: $(sim bedrock:InvokeModel \
      arn:aws:bedrock:us-east-2::foundation-model/anthropic.claude-haiku-5-5 \
      "$r ${k}${haiku}")"
    echo "2 no profile, us-east-2: $(sim bedrock:InvokeModel \
      arn:aws:bedrock:us-east-2::foundation-model/anthropic.claude-haiku-5-5 "$r")"
    echo "3 nova profile, us-east-2: $(sim bedrock:InvokeModel \
      arn:aws:bedrock:us-east-2::foundation-model/amazon.nova-lite-v1:0 \
      "$r ${k}${nova}")"
    echo "4 sqs, us-east-2: $(sim sqs:ListQueues '*' "$r")"
    m='ContextKeyName=aws:RequestedRegion,ContextKeyValues=us-east-1,ContextKeyType=string'
    echo "5 marketplace subscribe, us-east-1: $(sim aws-marketplace:Subscribe '*' "$m")"
    ```

    Expected: five lines, each starting with the case and then this decision:

    - `1 haiku profile, us-east-2: allowed`
    - `2 no profile, us-east-2: explicitDeny`
    - `3 nova profile, us-east-2: explicitDeny`
    - `4 sqs, us-east-2: explicitDeny`
    - `5 marketplace subscribe, us-east-1: allowed`

    The decision, the first word after the colon, is `EvalDecision`, which the simulator always returns ("Required: Yes"), with one of the valid values `allowed`, `explicitDeny` and `implicitDeny`, and it alone decides each case. The second word is `AllowedByOrganizations`, shown for information: `True` or `False`, or `None` when the simulator leaves out `OrganizationsDecisionDetail`, which is optional ("Required: No") and "omitted from the top-level result" for "resources that don't support organization-level evaluation" ([EvaluationResult](https://docs.aws.amazon.com/IAM/latest/APIReference/API_EvaluationResult.html), read 2026-12-29); `None` means no detail, not a failure. A different decision, or an error, means the step failed: stop. Case 5 shows that Policy Staging's SCPs let the `admin` role subscribe to the model through AWS Marketplace, which step 3's first call needs. The simulator gives evidence, not proof: the IAM documentation says SCP evaluation "does not return missing context values", and that simulator results "can differ" from the live environment ([testing IAM policies with the IAM policy simulator](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_testing-policies.html)). So steps 3 and 4 decide the outcome, and a simulator result that disagrees with them is reported, not trusted.

3. **Call Claude Haiku 5.5 through the profile 20 times (the exempted call works):** each call goes to `us-east-1` with the United States profile, and Bedrock may route any of them to `us-east-1`, `us-east-2` or `us-west-2`. Under plain `RestrictRegions`, a call routed to `us-east-2` would fail.

    ```bash
    err="$(mktemp)"
    ok=0
    fail=0
    for i in $(seq 1 20); do
      if aws bedrock-runtime converse --profile rl-policytest-admin \
        --region us-east-1 --model-id us.anthropic.claude-haiku-5-5 \
        --messages '[{"role":"user","content":[{"text":"Reply with the word OK."}]}]' \
        --inference-config maxTokens=1024 \
        --query 'stopReason' --output text \
        >/dev/null 2>"$err"; then
        ok=$((ok + 1))
      else
        fail=$((fail + 1))
        head -c 300 "$err" | sed 's/[0-9]\{12\}/<account>/g'
        echo
      fi
    done
    rm -f "$err"
    echo "haiku ok=${ok} failed=${fail}"
    ```

    Expected: the last line is `haiku ok=20 failed=0`, with no error lines before it. A line with `explicit deny in a service control policy` means the exception does not match the routed request: stop. A line with `AccessDeniedException` about model access or AWS Marketplace means the account's subscription is not ready, which is not an SCP failure: the setup takes up to 15 minutes, and "subsequent API calls will return `AccessDeniedException`" when a prerequisite is missing, so check the three prerequisites above, wait 15 minutes and run the step again. An `AccessDeniedException` with neither wording is read in full before going on: "Some AWS services do not support this access denied error message format. The content of access denied error messages can vary depending on the service making the authorization request" ([troubleshoot access denied error messages](https://docs.aws.amazon.com/IAM/latest/UserGuide/troubleshoot_access-denied.html), read 2026-12-29), so an SCP deny may be worded differently.

4. **Check that other requests in `us-east-2` are still refused:** an SQS call there, then 20 calls through the United States profile of Amazon Nova Lite, which the exception does not name.

    ```bash
    aws sqs list-queues --profile rl-policytest-admin --region us-east-2 2>&1 |
      head -c 300 | sed 's/[0-9]\{12\}/<account>/g'
    echo
    err="$(mktemp)"
    ok=0
    denied=0
    other=0
    for i in $(seq 1 20); do
      if aws bedrock-runtime converse --profile rl-policytest-admin \
        --region us-east-1 --model-id us.amazon.nova-lite-v1:0 \
        --messages '[{"role":"user","content":[{"text":"Reply with the word OK."}]}]' \
        --inference-config maxTokens=10 \
        --query 'output.message.content[0].text' --output text \
        >/dev/null 2>"$err"; then
        ok=$((ok + 1))
      elif grep -q 'explicit deny in a service control policy' "$err"; then
        denied=$((denied + 1))
      else
        other=$((other + 1))
        head -c 300 "$err" | sed 's/[0-9]\{12\}/<account>/g'
        echo
      fi
    done
    rm -f "$err"
    echo "nova ok=${ok} scp-denied=${denied} other-errors=${other}"
    ```

    Expected:

    - The first line is an error that contains `explicit deny in a service control policy`; the rest of its wording does not matter. Some services word the access-denied message differently ("The content of access denied error messages can vary depending on the service making the authorization request", [troubleshoot access denied error messages](https://docs.aws.amazon.com/IAM/latest/UserGuide/troubleshoot_access-denied.html)): an access-denied error without that phrase is not counted as an SCP deny until step 2's matching case shows `explicitDeny`, and a Nova call refused in other words is counted under `other-errors`, its line read before going on.
    - The last line is `nova ok=<n> scp-denied=<m> other-errors=0`, with `ok` and `scp-denied` adding up to 20.
    - Any call Bedrock routed to `us-east-2` is refused, so `scp-denied` is usually at least 1. If it is 0, Bedrock routed none of the 20 calls there, and this part is inconclusive rather than failed; step 2's case 3 is the deterministic check of the same thing, and the step may be run again.
    - `other-errors` above 0 means something else failed: stop and read the error lines.

5. **Record the result:** in the pull request's **Verified** comment (russetleaf-infra #119) and in the step 1.2 spec's Outcome.

## Checks

These match the step's test in the [plan](../plan.md#step-20-aws-organization-and-accounts-security-reference-architecture):

- [ ] `test-org-policies.sh` passes in `russetleaf-policy-test` (Part 1).
- [ ] No member account has a root password, access key or MFA device (Part 2).
- [ ] The tag policy refuses a wrong value and reports a wrong-case key (Part 3).
- [ ] An anonymous request and a request over plain HTTP are refused by the RCPs, and CloudFront with origin access control reads the bucket (Part 4); nothing from the test is left.
- [ ] An account in the Suspended OU is denied everything, and back in Policy Staging has its policies again (Part 5).
- [ ] Once the change built on 2026-12-27 is applied: a new SAML provider is refused by an SCP, and none is created; at the rollout's first change, a dry-run grant on Config's key is refused by an SCP (Part 6).
- [ ] Once `RestrictRegionsBedrockProfile` is on Policy Staging: 20 Claude Haiku 5.5 calls through `us.anthropic.claude-haiku-5-5` from `us-east-1` all succeed, while an SQS call in `us-east-2`, and the United States profile of Nova Lite routed to `us-east-2`, are refused by an SCP (Part 7).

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
- AWS: ["Geographic cross-Region inference"](https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html), Amazon Bedrock User Guide, checked 2026-12-29
- AWS: ["Request access to models"](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html), Amazon Bedrock User Guide, checked 2026-12-29
- AWS: ["Condition operators"](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_elements_condition_operators.html), IAM User Guide, checked 2026-12-29
- AWS: ["IAM policy testing with the IAM policy simulator"](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_testing-policies.html), checked 2026-12-29
- AWS: ["simulate-principal-policy"](https://docs.aws.amazon.com/cli/latest/reference/iam/simulate-principal-policy.html) and ["converse"](https://docs.aws.amazon.com/cli/latest/reference/bedrock-runtime/converse.html), AWS CLI Command Reference, checked 2026-12-29
- AWS: ["EvaluationResult"](https://docs.aws.amazon.com/IAM/latest/APIReference/API_EvaluationResult.html), IAM API Reference, checked 2026-12-29
- AWS: ["Troubleshoot access denied error messages"](https://docs.aws.amazon.com/IAM/latest/UserGuide/troubleshoot_access-denied.html), IAM User Guide, checked 2026-12-29
- Anthropic: ["Claude Haiku 5.5 migration guide"](https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide), checked 2026-12-29
