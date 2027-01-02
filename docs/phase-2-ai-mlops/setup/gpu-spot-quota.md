# Setup guide: the GPU quota for fine-tuning

The procedure that requests the G and VT Spot vCPU quota in `russetleaf-onprem` (Phase 2 [step 1.2](../plan.md#step-12-aws-resources-for-the-ai-pipeline)), so that step 4.8 can start one Spot GPU instance ([ADR 2005](../adr/2005-fine-tuning-on-a-rented-gpu.md)). The request is the one the operator chose in the [step 1.2 spec](../../specs/phase-2/1.2-aws-ai-resources.md#decision-3-of-12-the-gpu-quota-for-fine-tuning)'s decision 3 (**A**): **4 vCPUs** of "All G and VT Spot Instance Requests" (quota code `L-3819A6DF`) in `us-east-1`, enough for exactly one g6.xlarge. AWS's default for this quota is **0**, so no G instance can run on Spot until the request is approved, and approval can take days; the wait is a row of the Phase 2 roadmap's [lead times](../roadmap.md#lead-times).

Parts 1 and 2 are read-only. Part 3 submits the request, which costs nothing; it is made once, and Part 2 stops a second request. Part 4 is read-only and is repeated at each weekly review until AWS decides. This guide creates no Bitwarden item.

> [!IMPORTANT]
> This guide was written on 2026-12-29 from AWS's documentation read that day, and checked by the verifier on 2027-01-02, with its findings applied the same day; the pages checked are listed in [References](#references). Screens and labels that AWS's pages do not document (the access portal's sign-in fields, the console's account menu, the search box over the list of quotas, the row's selection button) are marked as checks on the screen: confirm each one when following the guide, and fix the guide where the screen differs.

> [!NOTE]
> The click paths and commands in this guide are those AWS documented when it was written. AWS changes its consoles and services without notice, and its documentation can lag behind the console. Before following a step, check AWS's current documentation, linked in [References](#references); where the screen or the output still differs, follow what AWS shows and fix this guide to match.

## Before starting

Have these ready:

- **The workstation** set up by `scripts/workstation/setup-ubuntu.sh`, with the AWS CLI v2 and `jq`.
- **The AWS CLI profiles** of the [AWS management account setup guide](../../phase-1-russetleaf-dev/setup/aws-management-account.md#part-3-workstation-profiles-for-every-account-step-20), Part 3: `rl-onprem-admin` (the request) and `rl-mgmt-admin` (to read the account's name).
- **The two YubiKeys** and the Bitwarden item `AWS Identity Center russetleaf - operator login`, for the AWS access portal.

## Part 1: Sign in

1. **Sign in to the AWS CLI:**

    ```bash
    aws sso login --sso-session russetleaf
    ```

    The command opens the AWS access portal, `https://russetleaf.awsapps.com/start`, in the browser. The portal asks for the Identity Center user's username, then its password (the order and the field labels are not in AWS's pages read for this guide, so check them on the screen, and enter each value in the field whose label names it), both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (and its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it), then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button). Expected: the terminal prints `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

## Part 2: Check the account and the quota (read-only)

1. **Check that the profile reaches `russetleaf-onprem`:**

    ```bash
    id="$(aws sts get-caller-identity --profile rl-onprem-admin --query Account --output text)"
    aws organizations describe-account --account-id "${id}" --profile rl-mgmt-admin --query Account.Name --output text
    aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text | sed -E 's/[0-9]{12}/<account>/'
    unset id
    ```

    Expected: `russetleaf-onprem`, then `arn:aws:sts::<account>:assumed-role/AWSReservedSSO_admin_<suffix>/<name>@russetleaf.dev` (the account ID masked). IAM Identity Center documents only that the role it creates for a permission set has "a name that begins with `AWSReservedSSO_`", followed by the permission set's name and a unique suffix; the rest of the line (the assumed-role form, and the session name being the user's name) is not in the pages read, so check it on the screen: the line starts with `arn:aws:sts::`, holds `assumed-role/AWSReservedSSO_admin_` and ends with the Identity Center user's name. Any other account name means the profile is wrong: stop, and fix the profile as Part 3 of the AWS management account setup guide gives it. `Token has expired` or `Error loading SSO Token` means the sign-in has lapsed: repeat Part 1.

2. **Check the quota's current value:**

    ```bash
    aws service-quotas get-service-quota --service-code ec2 --quota-code L-3819A6DF \
      --region us-east-1 --profile rl-onprem-admin \
      --query 'Quota.[QuotaName, Value, Adjustable]' --output text
    ```

    Expected: `All G and VT Spot Instance Requests  0.0  True` (the CLI's text output separates the columns with tabs, shown here as two spaces, as in every expected output of this guide). AWS's CLI reference for the command says that "If the applied quota value is not available for a quota, the quota is not retrieved", and its page on viewing quotas that such a quota "is not returned in the response. If this happens, contact Support for the applied quota value." AWS does not name the error `get-service-quota` then reports: this guide assumes that a `NoSuchResourceException` means the applied value is not available and the account has only AWS's default, which the same command with `get-aws-default-service-quota` in place of `get-service-quota` shows as `0.0`. On `NoSuchResourceException`, run that command; if it prints `0.0`, go on to step 3, and Part 3 makes the request (AWS says that "After the request is resolved, the **Applied quota value** for the quota is set to the new value"; whether AWS's advice to contact Support applies before a first request is not documented; Part 4, step 1, shows whether the request was accepted). Any other error, or a default other than `0.0`, means this guide no longer matches AWS: stop, and bring the output to the operator. A value of `4.0` or more means the quota is already in place: skip Part 3, go to the [Checks](#checks), and record the value in the roadmap row (step 4 of Part 4).

3. **Check that no request is already open:**

    ```bash
    aws service-quotas list-requested-service-quota-change-history-by-quota \
      --service-code ec2 --quota-code L-3819A6DF \
      --region us-east-1 --profile rl-onprem-admin \
      --query 'RequestedQuotas[].[Id, DesiredValue, Status, Created]' --output text
    ```

    Expected: nothing (no request yet). A line with `PENDING` or `CASE_OPENED` and `4.0` means the request was already made: do not request again, go to Part 4. A line with `DENIED` or `NOT_APPROVED` means an earlier request was refused: stop, and bring it to the operator, since a new request, or a request for another size, changes decision 3.

## Part 3: Request the increase (console)

The [step 1.2 spec](../../specs/phase-2/1.2-aws-ai-resources.md#approach) makes the request in the Service Quotas console, by AWS's procedure "To request a service quota increase". AWS says "Smaller increases are usually automatically approved while larger requests are submitted to Support"; a request that goes to Support becomes a case whose emails go to the account's root email group, which the account's contacts already route to the operator.

1. **Open the account's console:** open the AWS access portal, `https://russetleaf.awsapps.com/start`. If the portal asks for a sign-in, it asks for the username and the password from the Bitwarden item `AWS Identity Center russetleaf - operator login` (the order and the field labels are not in AWS's pages read for this guide: check them on the screen, and enter each value in the field whose label names it), then a YubiKey touch. On the **Accounts** tab, select `russetleaf-onprem`, then the permission set `admin`. Expected: the AWS Management Console opens. What the account menu at the top right shows is not in AWS's pages read for this guide; check it on the screen: the menu is expected to be the name in the top bar at the right, opening a list of the session's details when chosen (an assumption, not from AWS's pages), and to show the permission set and the user's name, as `admin/<name>@russetleaf.dev`, and the account `russetleaf-onprem`. If it names any other account, stop, sign out, and repeat this step.
2. **Choose the Region:** in the Region selector at the top right of the console, choose **US East (N. Virginia)** (`us-east-1`). Expected: the selector shows **N. Virginia**.
3. **Open the quota:** open the Service Quotas console at `https://console.aws.amazon.com/servicequotas/home`. In the navigation pane, choose **AWS services**. In the search box, enter `Amazon Elastic Compute Cloud (Amazon EC2)` and choose it from the list. Expected: the service's details page opens, with its list of quotas. AWS's pages do not describe a search field over that list; check the screen: if a search field sits above the list, enter `All G and VT Spot Instance Requests` in it; if there is none, scroll the list, page by page if it has pages, to the row. Expected: the row `All G and VT Spot Instance Requests`, with these columns:
    - **Applied quota value:** `0`. The label is AWS's request procedure's ("After the request is resolved, the **Applied quota value** for the quota is set to the new value."); AWS's page on viewing quotas writes the column names in lowercase ("**applied quota value**"), so the label may be lowercase on screen. If the screen shows the column under a longer label, such as **Applied account-level quota value**, follow the screen and fix this guide.
    - **Adjustability:** an account-level adjustment. AWS's request procedure names the "**Adjustability** column"; its page on viewing quotas says whether the quota "is **adjustable** at the account-level or resource-level", so the label may read differently, or in lowercase, on screen.

    If the applied value shows **Not available**, which AWS's page on viewing quotas says the console displays "If the applied quota value or utilization is not available", this guide takes it as the console's form of Part 2's `NoSuchResourceException` (an assumption, as in Part 2): if Part 2, step 2, reported `NoSuchResourceException` and the default check printed `0.0`, go on to step 4; if Part 2, step 2, printed a value instead, stop, and repeat Part 2 once. Any other value: stop, and repeat Part 2 once. If, after that repeat, the screen still differs from what Part 2 found, stop, and bring the output of Part 2 and what the screen shows to the operator.
4. **Request the increase:** select the row. AWS's procedure says only "select the quota from the list"; the control is not described, so check the screen: it is expected to be a button or box at the left end of the row, and **Request increase at account-level** is expected to become available once the row is selected (both assumptions, not from AWS's pages). Choose **Request increase at account-level**. In the form, for **Increase quota value**, enter `4`. Choose **Request**. Expected: the console confirms the request. Then open the **Request history** tab from the service's details page (the page of step 3, with the list of Amazon EC2's quotas), as AWS's procedure gives it, or choose **Dashboard** in the navigation pane; as an alternative, choose the quota's name, `All G and VT Spot Instance Requests`, to open its Details page, which AWS's page on viewing quotas says shows the "**quota increase request history**". Expected: the request for `4` is listed with the status **Pending**. AWS says: "The initial status of a request is **Pending**. After the status changes to **Quota requested**, you'll see the case number with Support." AWS also says that "Smaller increases are usually automatically approved", so the request may already show another status, such as **Quota requested** or an approval, and the quota's applied value may already be `4`. On any status, go to Part 4: its step 1 reads the request's status from the CLI, and its step 3 says what to do for each status AWS documents. If no request for `4` is listed at all, do not request again: go to Part 4, step 1, which shows whether AWS recorded it.

## Part 4: Confirm the request and track it (read-only)

1. **Confirm the request:**

    ```bash
    aws service-quotas list-requested-service-quota-change-history-by-quota \
      --service-code ec2 --quota-code L-3819A6DF \
      --region us-east-1 --profile rl-onprem-admin \
      --query 'RequestedQuotas[].[Id, DesiredValue, Status, CaseId]' --output text
    ```

    Expected: one line with the request's ID, `4.0`, and the status `PENDING` (the CLI's name for the console's **Pending**) or `CASE_OPENED` (Support has a case), with the case ID in the last column once there is one (`None` before). If the line shows `4.0` and `APPROVED`, the request was approved at once. If nothing is printed, AWS recorded no request: do not request again; stop, and bring it to the operator.

2. **Record it:** the request's ID, its status and the date go into the **Status** column of the quota's row in the Phase 2 roadmap's [lead times](../roadmap.md#lead-times) (for example, `Requested 2027-03-04, ID <request ID>, PENDING`), through a pull request, as the [step 1.2 spec](../../specs/phase-2/1.2-aws-ai-resources.md#approach) says. The request ID and the case ID hold no account ID.
3. **Track it at each weekly review:** run step 1 again. AWS's statuses, from the CLI reference: `PENDING` ("under review by Amazon Web Services"), `CASE_OPENED` ("Follow-up on the support case for more information"), `APPROVED`, `DENIED` and `NOT_APPROVED` ("can’t be approved by Service Quotas. Contact Amazon Web Services Support for more details"), `CASE_CLOSED` ("Check the support case correspondence for the outcome of your quota request"). On `APPROVED`, the quota's value is 4 (the [Checks](#checks)). On `DENIED`, `NOT_APPROVED` or a `CASE_CLOSED` without approval, read the case in the Support Center console (`https://support.console.aws.amazon.com/support/home`, signed in to `russetleaf-onprem` as in step 1 of Part 3) and bring the answer to the operator before anything else is requested.
4. **Close the row:** once the quota shows 4, the roadmap row's **Status** becomes `Approved <date>` in the same way.

## Checks

The [step 1.2 spec](../../specs/phase-2/1.2-aws-ai-resources.md#acceptance-criteria)'s criterion for the quota:

- [ ] `aws service-quotas list-requested-service-quota-change-history-by-quota --service-code ec2 --quota-code L-3819A6DF --region us-east-1 --profile rl-onprem-admin` lists the request for 4 vCPUs (`"DesiredValue": 4.0`).
- [ ] Once approved, `aws service-quotas get-service-quota --service-code ec2 --quota-code L-3819A6DF --region us-east-1 --profile rl-onprem-admin --query Quota.Value` prints `4.0`.
- [ ] The roadmap's lead-times row records the request's ID, status and date.

## References

The official pages these steps follow, each checked on the date shown; the verifier checked the guide's claims against them on 2027-01-02. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- AWS: ["Requesting a quota increase"](https://docs.aws.amazon.com/servicequotas/latest/userguide/request-quota-increase.html) (the console procedure, the **Adjustability** column, the **Request history** tab, the statuses, "Smaller increases are usually automatically approved while larger requests are submitted to Support"), checked 2027-01-02
- AWS: ["Viewing service quotas"](https://docs.aws.amazon.com/servicequotas/latest/userguide/gs-request-quota.html) (the column names in lowercase, **Not available**, the Details page's "quota increase request history", the applied value that "is not returned in the response"), checked 2027-01-02
- AWS: ["Spot Instance quotas"](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-spot-limits.html) (the quota's name, default 0 and code `L-3819A6DF`), checked 2027-01-02
- AWS: ["Referencing permission sets in resource policies, Amazon EKS Cluster config maps, and AWS KMS key policies"](https://docs.aws.amazon.com/singlesignon/latest/userguide/referencingpermissionsets.html) (the role name that "begins with `AWSReservedSSO_`"), checked 2027-01-02
- AWS CLI: ["request-service-quota-increase"](https://docs.aws.amazon.com/cli/latest/reference/service-quotas/request-service-quota-increase.html) (the request's output fields and the status values), checked 2027-01-02
- AWS CLI: ["list-requested-service-quota-change-history-by-quota"](https://docs.aws.amazon.com/cli/latest/reference/service-quotas/list-requested-service-quota-change-history-by-quota.html) and ["get-service-quota"](https://docs.aws.amazon.com/cli/latest/reference/service-quotas/get-service-quota.html), checked 2027-01-02
