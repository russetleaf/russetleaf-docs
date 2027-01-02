# Setup guide: the always-on edge's steps by hand

The parts of Phase 3 [step 1.2](../plan.md#step-12-always-on-edge-envsaws-edge) that OpenTofu does not do, for the always-on edge of `aws.russetleaf.dev` in `russetleaf-aws` ([step 1.2 spec](../../specs/phase-3/1.2-always-on-edge.md)): the check of the CloudFront flat-rate **Free plan** subscription that `envs/aws-edge` makes; the checks of the **DS record** that `envs/aws-edge` writes in the russetleaf.dev zone at Cloudflare, and its removal by hand if the chain of trust breaks; the request for **SES production access**; and the **external uptime check** in Better Stack. Everything else in the step (the zone, its delegation and DNSSEC signing, the certificates, buckets, keys, the distribution and its web ACL, the SES identity) is built by `russetleaf-infra`'s `envs/aws-edge` through pull requests.

Parts 1 and 2 are read-only. Part 4 submits a review request to AWS once, and its own read-only check first stops a second one. Part 3 is read-only unless the chain of trust is broken. Part 5 creates two monitors in Better Stack. This guide creates no Bitwarden item.

> [!IMPORTANT]
> Verified against the vendors' documentation on 2027-01-02, except these points, listed under [For the verifier](#for-the-verifier): in Part 2, the apply role's permissions for the subscription (pending step 1.2 decision 14), without which the pipeline cannot make it; in Part 3, the output of `dig` and `delv` exactly as shown, and the DS record's TTL and timing (pending step 1.2 decision 15); in Part 4, whether a second `put-account-details` during a review fails; and Part 5 (pending step 1.2 decision 10), which follows that decision's recommendation until it is answered. The decisions are in the [step 1.2 spec](../../specs/phase-3/1.2-always-on-edge.md#decisions), and the pages read are listed in [References](#references).

> [!NOTE]
> The click paths and commands in this guide are those the vendors documented when it was written. Providers change their consoles and services without notice, and their own documentation can lag behind the console. Before following a step, check the provider's current documentation, linked in [References](#references); where the screen or the output still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The workstation** set up by `scripts/workstation/setup-ubuntu.sh`, with the AWS CLI v2, `jq`, `curl`, `dig` and `delv` (`command -v dig delv` prints both paths; Ubuntu's `bind9-dnsutils` package provides them).
- **The AWS CLI profiles** `rl-aws-admin` (the work) and `rl-mgmt-admin` (to read account names and the account's root email group), from the [AWS management account setup guide](../../phase-1-russetleaf-dev/setup/aws-management-account.md#part-3-workstation-profiles-for-every-account-step-20), Part 3, run again once Phase 3 step 0.1 has created `russetleaf-aws`.
- **The two YubiKeys**, the Bitwarden item `AWS Identity Center russetleaf - operator login`, and Google Authenticator on the operator's phone, which holds Better Stack's code.
- **`envs/aws-edge` applied** by its pipeline (Phase 3 [step 1.1](../plan.md#step-11-ci-roles-for-the-aws-environments)'s apply role): the distribution `rl-aws-edge` and its Free plan subscription, the web ACL `rl-aws-edge`, the zone `aws.russetleaf.dev`, its key-signing key `rl_aws_ksk`, and the DS record at Cloudflare.

## Part 1: Sign in and check the state (read-only)

1. **Sign in to the AWS CLI:**

    ```bash
    aws sso login --sso-session russetleaf
    ```

    The command opens the AWS access portal, `https://russetleaf.awsapps.com/start`, in the browser. The portal asks, in the order it shows them, for the Identity Center user's **Username**, then its **Password**, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (and its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it), then approval on a screen for the client whose name begins with `botocore-client-` (select its allow button). Expected: the terminal prints `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

2. **Check the account and the edge's resources:**

    ```bash
    id="$(aws sts get-caller-identity --profile rl-aws-admin --query Account --output text)"
    aws organizations describe-account --account-id "${id}" --profile rl-mgmt-admin --query Account.Name --output text
    aws cloudfront list-distributions --profile rl-aws-admin \
      --query "DistributionList.Items[?Comment=='rl-aws-edge'].[Id, Status]" --output text
    aws wafv2 list-web-acls --scope CLOUDFRONT --region us-east-1 --profile rl-aws-admin \
      --query "WebACLs[?Name=='rl-aws-edge'].Name" --output text
    aws route53 list-hosted-zones-by-name --dns-name aws.russetleaf.dev --profile rl-aws-admin \
      --query "HostedZones[?Name=='aws.russetleaf.dev.'].[Id, Config.PrivateZone]" --output text
    unset id
    ```

    Expected, in order: `russetleaf-aws`; one line with the distribution's ID and `Deployed`; `rl-aws-edge`; one line `/hostedzone/<zone ID>  False` (the CLI's text output separates columns with tabs, shown as two spaces in every expected output of this guide). Any other account name: stop, the profile is wrong. A missing resource, or a distribution `InProgress`: stop, and wait for `envs/aws-edge`'s apply to finish. `Token has expired` or `Error loading SSO Token`: repeat step 1.

## Part 2: Check the flat-rate plan subscription (read-only)

[ADR 3009](../adr/3009-edge-waf-on-cloudfront-free-plan.md) subscribes the distribution with OpenTofu when the AWS provider can manage the subscription, and the [step 1.2 spec](../../specs/phase-3/1.2-always-on-edge.md#approach) does the same when "the AWS provider pinned at build time supports it". It does: the provider has had the resource `aws_pricingplanmanager_subscription` since v6.69.0 (October 14, 2026), inside the pin `~> 6.75`, as Phase 1's [step 5.2 spec](../../specs/phase-1/5.2-wordpress-deployment.md) already uses it. So `envs/aws-edge` makes the subscription through `modules/cloudfront-edge` (`russetleaf-infra` pull request #115; `plan_family = "CloudFront"`, `plan_tier = var.pricing_plan_tier`, whose default is `"FREE"` and whose validation allows `FREE`, `PRO`, `BUSINESS` and `PREMIUM`, and in `resource_arns` the distribution, the web ACL and the hosted zone), reviewed in its pull request's plan like every other resource, and this part only checks the result. The apply role's permissions for the resource are decision 14 of the step 1.2 spec, pending the operator; until it is answered, the pipeline cannot apply the subscription, and this part's check stops at its first line. Since the variable allows paid tiers, a pull request could move the plan to one; under that decision's recommended option A, the apply role's deny of `UpdateSubscription` (and of `ApprovePaidSubscription`) is what stops a paid tier being applied by the pipeline.

For the CloudFront plan family, AWS's getting-started page lists "A CloudFront distribution ARN (required)" and "An AWS WAF web ACL ARN (required)", and, optionally, "A Route 53 hosted zone ARN"; the API's endpoint is in the Region `us-east-1`; and "Free plan subscriptions are always activated immediately". The Free plan, from AWS's page: a monthly usage allowance of 1 million requests and 100 GB of data transfer (AWS: "Usage allowances are not hard limits"); 5 WAF rules, 5 cache behaviors and 50 records per attached hosted zone; and 3 Free plans per AWS account, a quota that AWS says "can't be increased".

1. **Check the subscription and what it covers:**

    ```bash
    aws pricing-plan-manager list-subscriptions --region us-east-1 --profile rl-aws-admin \
      --query 'subscriptionSummaries[].[planFamily, planTier, status, length(resourceArns)]' --output text
    aws pricing-plan-manager list-subscriptions --region us-east-1 --profile rl-aws-admin \
      --query 'subscriptionSummaries[].resourceArns[]' --output text | tr '\t' '\n' | cut -d: -f3,6 | cut -d/ -f1
    ```

    Expected: one line `CloudFront  FREE  ACTIVE  3`, then the three services and resource types the subscription covers, one per line, in any order: `cloudfront:distribution`, `wafv2:global`, `route53:hostedzone`. While the first line shows `SYNC_IN_PROGRESS` (AWS: "This typically takes 2–5 minutes"), wait five minutes and run it again. No line at all: the apply of `envs/aws-edge` has not made the subscription; stop, and check the log of the apply. `FAILED`: AWS says to "Review the `statusReason` field" and to cancel the failed subscription and create it again; stop, and bring the reason to the operator. Any tier other than `FREE`, or a second subscription: stop, and bring it to the operator, since a paid tier is a cost decision.

The method (OpenTofu, under [ADR 3009](../adr/3009-edge-waf-on-cloudfront-free-plan.md) and the spec) is recorded in the Phase 3 plan's [decision log](../plan.md#decision-log), in its row of 2027-01-02, as the step asks.

## Part 3: The DS record at Cloudflare and the chain of trust

`envs/aws-edge` signs the zone, makes the key-signing key `rl_aws_ksk` active, and only then writes the DS record for `aws` in the russetleaf.dev zone at Cloudflare (the module's `depends_on`), the order the [step 1.2 spec](../../specs/phase-3/1.2-always-on-edge.md#approach) sets so "the chain of trust is never broken by a DS record that points at no key". The record is managed only in code ([ADR 3010](../adr/3010-aws-site-on-a-subdomain.md)), never added or edited in Cloudflare's dashboard; this part checks it, and gives the one change made by hand, its removal, for when the chain is broken.

1. **Check Route 53's side:**

    ```bash
    zone="$(aws route53 list-hosted-zones-by-name --dns-name aws.russetleaf.dev --profile rl-aws-admin \
      --query "HostedZones[?Name=='aws.russetleaf.dev.'].Id | [0]" --output text)"
    aws route53 get-dnssec --hosted-zone-id "${zone##*/}" --region us-east-1 --profile rl-aws-admin \
      --query '[Status.ServeSignature, KeySigningKeys[].[Name, Status, KeyTag, DSRecord]]' --output text
    unset zone
    ```

    Expected: `SIGNING`, then one line `rl_aws_ksk  ACTIVE  <key tag>  <key tag> 13 2 <digest>` (algorithm 13, ECDSAP256SHA256; digest type 2, SHA-256, as AWS's page names them). Note the key tag and the last 8 characters of the digest for step 2; they are public values. Anything else: stop, the DS record must not be relied on.

2. **Check the record Cloudflare serves:**

    ```bash
    ns="$(dig +short NS russetleaf.dev | head -n 1)"
    echo "asking ${ns}"
    dig +norecurse +short DS aws.russetleaf.dev @"${ns}"
    dig +norecurse DS aws.russetleaf.dev @"${ns}" | grep -E '^aws\.russetleaf\.dev\.'
    unset ns
    ```

    Expected: `asking <name>.ns.cloudflare.com.`, then one line `<key tag> 13 2 <digest>` that matches step 1's DS record exactly (the digest may be shown in upper case or split by spaces), then the same record with its TTL, `3600`. No line means the DS record is missing: stop, and check the log of the apply.

3. **Check it in Cloudflare's dashboard (read-only):** in the Cloudflare dashboard, `https://dash.cloudflare.com`, sign in as the [Cloudflare Zero Trust guide](../../phase-1-russetleaf-dev/setup/cloudflare-zero-trust.md) gives it, select the account, then the zone `russetleaf.dev`, then **DNS**, then **Records** (Cloudflare's link "Go to **Records**"). Expected: four `NS` rows named `aws` and one `DS` row named `aws`, with the comment `DNSSEC chain of trust to Route 53 (russetleaf-infra modules/cloudfront-edge)`. Change nothing.
4. **Check that resolvers validate the subdomain:** the step's test.

    ```bash
    dig +dnssec aws.russetleaf.dev SOA @1.1.1.1 | grep -E '^;; flags:'
    delv @1.1.1.1 aws.russetleaf.dev SOA 2>&1 | head -n 1
    ```

    Expected: a flags line that contains `ad` (for example `;; flags: qr rd ra ad; QUERY: 1, ANSWER: 2, AUTHORITY: 0, ADDITIONAL: 1`), then `; fully validated`. AWS says resolvers "don't see it until the NS record for the zone expires", and the delegation's NS records have a TTL of 86400 seconds: a result without `ad` within the first day, with no `SERVFAIL`, is the wait; run it again the next day.

5. **If the chain is broken** (`dig aws.russetleaf.dev SOA @1.1.1.1` answers `status: SERVFAIL`, or `delv` reports a validation failure, while step 1 shows the key active): remove the DS record first, as AWS's rollback says ("remove the DS from the parent zone, wait for the DS TTL"). In the Cloudflare dashboard, on the **Records** page of step 3, on the `DS` row named `aws`, select **Edit**, then **Delete**, then **Delete** again to confirm. Expected: the row is gone, and within the record's TTL (3600 seconds) `dig aws.russetleaf.dev SOA @1.1.1.1` answers `status: NOERROR`. Then tell the coding agent at once: the next apply of `envs/aws-edge` writes the record again, so no apply runs until a pull request fixes the cause or removes the record from the code (an emergency change, [ADR 1063](../../phase-1-russetleaf-dev/adr/1063-change-management.md)).

## Part 4: Request SES production access

A new account's SES is in the sandbox, which sends only to verified addresses, and "The sandbox status for your account is unique per each AWS Region". The plan requests production access once the domain identity shows **Verified**, which AWS says gets a request approved faster; "The AWS Support team provides an initial response to your request within 96 hours". The request is made as Phase 1 made russetleaf.dev's ([step 2.3 spec](../../specs/phase-1/2.3-aws-and-cloudflare-resources.md)): mail type `TRANSACTIONAL` (WordPress's password resets and notices), the site's address, English, the account's root email group as the additional contact, and no use-case description.

1. **Check the identity and the account (read-only):**

    ```bash
    aws sesv2 get-email-identity --email-identity aws.russetleaf.dev --region us-east-1 --profile rl-aws-admin \
      --query '[VerifiedForSendingStatus, DkimAttributes.Status]' --output text
    aws sesv2 get-account --region us-east-1 --profile rl-aws-admin \
      --query '[ProductionAccessEnabled, Details.ReviewDetails.Status]' --output text
    ```

    Expected: `True  SUCCESS`, then `False  None`. `False  <something other than SUCCESS>` on the first line: the identity is not verified yet (AWS searches for the records "for up to 72 hours"); wait and run it again. `True` first on the second line: production access is already granted; skip to the [Checks](#checks). `PENDING` on the second line: the request is already under review; skip to step 3.

2. **Request it:** the contact address is read from the Organization and passed on without being shown.

    ```bash
    id="$(aws sts get-caller-identity --profile rl-aws-admin --query Account --output text)"
    contact="$(aws organizations describe-account --account-id "${id}" --profile rl-mgmt-admin --query Account.Email --output text)"
    [ -n "${contact}" ] && [ "${contact}" != "None" ] &&
      aws sesv2 put-account-details --region us-east-1 --profile rl-aws-admin \
        --production-access-enabled \
        --mail-type TRANSACTIONAL \
        --website-url https://aws.russetleaf.dev \
        --additional-contact-email-addresses "${contact}" \
        --contact-language EN &&
      echo "request submitted"
    unset id contact
    ```

    Expected: `request submitted`, with no other output (the call returns nothing). An error that the details are under review means a request was already made: go to step 3.

3. **Check the request and record it:**

    ```bash
    aws sesv2 get-account --region us-east-1 --profile rl-aws-admin \
      --query '[ProductionAccessEnabled, Details.MailType, Details.ReviewDetails.Status, Details.ReviewDetails.CaseId]' --output text
    ```

    Expected: `False  TRANSACTIONAL  PENDING  <case ID or None>`. The coding agent records the date and the status in the **Status** column of the SES row of the Phase 3 roadmap's [lead times](../roadmap.md#lead-times). At each weekly review, the same command is run until it shows `True  TRANSACTIONAL  GRANTED`. AWS's statuses: `PENDING`, `GRANTED`, `DENIED` (bring AWS's answer, from the Support Center case, to the operator), and `FAILED` ("An internal error occurred and we didn't receive your appeal. You can submit your appeal again": repeat step 2).

The request names the root email group as a contact: AWS's correspondence about the review goes there and to the account's own address, which already reach the operator, so nothing on that address needs confirming.

## Part 5: The external uptime check

Better Stack watches `aws.russetleaf.dev` from outside, through CloudFront, the path visitors take, and posts to Slack when it fails. Its monitors check status codes or text, not both: Better Stack's API reference lists a monitor that "Checks that the URL returns one of `expected_status_codes`" and one that "Checks that the page contains `required_keyword`". The step's check ("200 or 503 with the offline page's text") is therefore two monitors, each named by the address it checks ([naming standard](../../standards/naming.md#outside-monitoring-services)):

- `https://aws.russetleaf.dev`, up on **200** (a demo is running) or **503** (the offline page, served by the distribution's error responses);
- `https://aws.russetleaf.dev/offline/index.html`, up while the page contains `The AWS demo is offline`, which the distribution's `/offline/*` behavior serves from the offline bucket at all times.

Better Stack's free plan has one Slack integration, to `#rl-critical` ([Slack and outside monitoring guide](../../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-4-the-outside-monitoring-services), Part 4); whether the check must also post to `#rl-aws-alerts` is decision 10 of the [step 1.2 spec](../../specs/phase-3/1.2-always-on-edge.md#decisions), pending. These steps follow its recommendation, `#rl-critical` only.

<!-- vale off -->
<!-- Better Stack's labels in this list use "me", "us" and "we". -->

1. **Sign in** at `https://betterstack.com/users/sign-in` with the Workspace address, selecting **Send me a magic link** (Better Stack emails a sign-in link to the Workspace address), then the authenticator code from Better Stack's entry in Google Authenticator on the phone. <!-- style: allow -->
2. **Check that they do not exist yet:** select **Incidents** (Better Stack's uptime product), then **Monitors** in its menu. Expected: the list has the monitor for `https://russetleaf.dev` and none for `aws.russetleaf.dev`. If one exists, open it, select **Configure**, check its settings against step 3 or 4, and select **Save changes** instead of **Create monitor**.
3. **Create the status monitor:** select **Create monitor**, then:

    - **Alert us when:** the option that alerts when the URL returns an HTTP status other than the expected ones (the form's label is not in Better Stack's documentation; the API calls this monitor type `expected_status_code`). <!-- style: allow -->
    - **URL to monitor:** `https://aws.russetleaf.dev`.
    - **Expected status codes:** `200` and `503` (the field appears once that option is chosen; its label is not documented).
    - **How should we escalate incidents?:** keep **Notify the primary responder**, which also triggers every integration, so the Slack integration posts to `#rl-critical`; under **How should we notify the primary responder?**, none of **Call**, **SMS**, **E-mail**, **Push notification** and **Critical alert**. <!-- style: allow -->
    - **Advanced settings:** **Check frequency** `3 minutes` (as for `https://russetleaf.dev`); the other settings at their defaults.

    Select **Create monitor**. Expected: the monitor shows **Up** within a few minutes (the offline page answers 503 while no demo runs).
4. **Create the offline page monitor:** select **Create monitor**, then:

    - **Alert us when:** **URL doesn't contain keyword**. <!-- style: allow -->
    - **URL to monitor:** `https://aws.russetleaf.dev/offline/index.html`.
    - **Keyword to find on the page:** `The AWS demo is offline` (Better Stack's keyword lookups are case-insensitive).
    - **How should we escalate incidents?** and **Advanced settings:** as in step 3. <!-- style: allow -->

    Select **Create monitor**. Expected: **Up** within a few minutes.
5. **Test the alert** (the step's test, "pointing it at a wrong URL"): open the monitor `https://aws.russetleaf.dev`, select **Configure**, change **URL to monitor** to `https://aws.russetleaf.dev/xmlrpc.php` (which the edge web ACL blocks with 403, a code the monitor does not accept), and select **Save changes**. Expected: within about 6 minutes (two checks), the monitor shows **Down**, and an incident message appears in `#rl-critical`, which notifies the phone. Then select **Configure** again, set **URL to monitor** back to `https://aws.russetleaf.dev`, and select **Save changes**. Expected: the monitor returns to **Up**; if its incident stays open, open it under **Incidents** and resolve it.

<!-- vale on -->

## Checks

The test of [step 1.2](../plan.md#step-12-always-on-edge-envsaws-edge) for these parts, with the [spec](../../specs/phase-3/1.2-always-on-edge.md#acceptance-criteria)'s criteria:

- [ ] `aws pricing-plan-manager list-subscriptions --region us-east-1 --profile rl-aws-admin` shows one `CloudFront` subscription, `FREE` and `ACTIVE`, with the distribution, the web ACL `rl-aws-edge` and the zone.
- [ ] `dig +dnssec aws.russetleaf.dev SOA @1.1.1.1` shows the `ad` flag, and `delv @1.1.1.1 aws.russetleaf.dev SOA` reports `fully validated`.
- [ ] `aws sesv2 get-email-identity --email-identity aws.russetleaf.dev --region us-east-1 --profile rl-aws-admin` shows `"VerifiedForSendingStatus": true`, and `aws sesv2 get-account` shows the review `PENDING` or `GRANTED`, recorded in the roadmap's lead-times row.
- [ ] Both Better Stack monitors show **Up**, and the test of Part 5 posted to `#rl-critical`.

## For the verifier

Checked against the vendors' pages on 2027-01-02. Confirmed: the `list-subscriptions` command, its output fields and statuses, the `us-east-1` endpoint, the ARN forms of the three covered resources (the hosted zone's `arn:aws:route53:::hostedzone/<ID>` in AWS's own example), and the provider resource's arguments (`plan_family`, `plan_tier`, `resource_arns`); the `get-dnssec` fields and statuses; Cloudflare's **Edit**, **Delete** and confirming **Delete**; the `sesv2` options, fields and review statuses. Left open, for the next check or for the operator's run to settle:

- Part 2: the permissions of `rl-aws-github-edge-apply` for `aws_pricingplanmanager_subscription`, step 1.2 decision 14, pending the operator; AWS's authorization reference lists no resource types and "no service-specific condition keys" for the service, so the role cannot be held to the edge's subscription by ARN or by the `Stack` tag. The operator's profile `rl-aws-admin` is the `admin` permission set, with `AdministratorAccess`, so Part 2's read-only check needs no new grant.
- Part 3: the output of `dig` and `delv` exactly as shown (the `delv` manual page says only that "Records returned by **delv** are either fully validated or were not signed", and gives no sample output). The DS record's TTL and timing in `modules/cloudfront-edge` (`russetleaf-infra` pull request #115) differ from what AWS recommends, step 1.2 decision 15, pending the operator.
- Part 4: that a second `put-account-details` during a review fails rather than resubmitting; AWS's page says only that "you can't edit your details until the review is complete".
- Part 5, not checked in full while decision 10 is pending: Better Stack's form labels, above all the status-code option and its **Expected status codes** field, which its documentation does not name; whether **Notify the primary responder** triggers the Slack integration; whether an incident resolves by itself; the two checks before **Down**; and whether the free plan's Slack integration can post one monitor to a second channel. Confirmed: the keyword monitor's labels in step 4 and its **Create monitor** button, "The keyword lookup is case-insensitive", and the API's monitor types.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- AWS: ["CloudFront flat-rate pricing plans"](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html) (the Free plan's allowances and limits, "Free plans per AWS account", the unsupported features), checked 2027-01-02
- AWS: ["Getting started with the PricingPlanManager API"](https://docs.aws.amazon.com/PricingPlanManager/latest/UserGuide/getting-started-pricingplanmanager-api.html) (the endpoint, the statuses, the CloudFront plan family's required and optional resources, the hosted zone's ARN form), checked 2027-01-02
- AWS CLI: ["list-subscriptions"](https://docs.aws.amazon.com/cli/latest/reference/pricing-plan-manager/list-subscriptions.html), checked 2027-01-02
- AWS: ["Actions, resources, and condition keys for AWS PricingPlanManager Service"](https://docs.aws.amazon.com/service-authorization/latest/reference/list_pricing-plan-manager.html) (the actions, no resource types for them, no service-specific condition keys), checked 2027-01-02
- HashiCorp: [AWS provider v6.69.0 release notes](https://github.com/hashicorp/terraform-provider-aws/releases/tag/v6.69.0) ("New Resource: aws_pricingplanmanager_subscription") and the resource's [documentation](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/pricingplanmanager_subscription.html.markdown), checked 2027-01-02
- AWS: ["Enabling DNSSEC signing and establishing a chain of trust"](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-configuring-dnssec-enable-signing.html) (the DS record's values, the TTLs, the rollback) and the CLI's ["get-dnssec"](https://docs.aws.amazon.com/cli/latest/reference/route53/get-dnssec.html) (the signing and key statuses), checked 2027-01-02
- Cloudflare: ["Delegate subdomains"](https://developers.cloudflare.com/dns/manage-dns-records/how-to/subdomains-outside-cloudflare/) (the NS and DS records for a delegated subdomain) and ["Create DNS records"](https://developers.cloudflare.com/dns/manage-dns-records/how-to/create-dns-records/) (editing and deleting a record), checked 2027-01-02
- AWS: ["Production access and sending limits in Amazon SES"](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html), checked 2027-01-02
- AWS CLI: ["put-account-details"](https://docs.aws.amazon.com/cli/latest/reference/sesv2/put-account-details.html), ["get-account"](https://docs.aws.amazon.com/cli/latest/reference/sesv2/get-account.html) and ["get-email-identity"](https://docs.aws.amazon.com/cli/latest/reference/sesv2/get-email-identity.html), checked 2027-01-02
- ISC: [BIND 9 manual pages](https://bind9.readthedocs.io/en/stable/manpages.html) (`delv`), checked 2027-01-02
- Better Stack: ["Keyword monitor"](https://betterstack.com/docs/uptime/keyword-monitor/), ["Uptime monitor"](https://betterstack.com/docs/uptime/uptime-monitor/), ["Create a new monitor" (API)](https://betterstack.com/docs/uptime/api/create-a-new-monitor/) (the monitor types), ["Slack integration"](https://betterstack.com/docs/uptime/slack/) and ["Pricing"](https://betterstack.com/pricing) (the free plan's "Basic single-channel integration"), checked 2027-01-02 for the labels and types named under [For the verifier](#for-the-verifier); Part 5 as a whole waits on decision 10
