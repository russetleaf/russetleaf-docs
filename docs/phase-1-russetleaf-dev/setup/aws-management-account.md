# Setup guide: the AWS management account

The step-by-step procedure for the AWS **management account**: creating it (Phase 1 [step 0.1](../plan.md#step-01-accounts-tools-and-budget-alert)), then the one-time console setup of the Organization and IAM Identity Center that lets OpenTofu take over ([step 2.0](../plan.md#step-20-aws-organization-and-accounts-security-reference-architecture)). The account's role is described in the Phase 1 design's [AWS account structure](../design.md#aws-account-structure-and-best-practices-security-reference-architecture), and the reasoning in [ADR 1019](../adr/1019-aws-multi-account-sra.md).

The management account owns the Organization and the bill, and sets the guardrails for every other account. It is the one account those guardrails cannot restrict, so it **runs nothing**: no workloads, no OpenTofu state, no IAM users. People reach it only through IAM Identity Center; its root user is kept for the few tasks only root can do, and for break-glass.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **A new email address** for the account's root user, used for nothing else: a **Google group** on russetleaf.dev with the operator as its member, created by the [Google Workspace setup guide](google-workspace.md#part-4-groups) (for example `<aws-account-group>@russetleaf.dev`, named in Bitwarden). The mail reaches the operator's Workspace mailbox, but the address is unique to this account and does not depend on one mailbox.
- **Bitwarden open** (the project's password manager), with a new entry for the account, so the root password is generated there and never typed or reused.
- **Two YubiKeys** for root ([ADR 1056](../adr/1056-aws-root-mfa-two-security-keys.md)), registered as security keys, so losing one never locks the account and root can never be phished:
    - **`yubikey-primary`**, carried on the keychain, for root sign-ins, and **`yubikey-backup`** as the backup, kept in the safe with the printed break-glass kit ([break-glass kit setup guide](break-glass-kit.md)), never in the same place as the other.
    - **A FIDO2 PIN on each key** (a [PIN](account-sign-in.md#generated-passwords-and-passphrases): 8 digits, `0-9` only; set with Yubico Authenticator or `ykman fido access change-pin`), so a lost key cannot be used without it.
    - **No authenticator app** on root: AWS accepts any registered device, so a code from an app (TOTP) would make root as phishable as that code. With only security keys registered, Security Hub's CIS control IAM.6 (hardware MFA for root) passes.
    - **The Workspace account that receives the root email** is enrolled in Google's **Advanced Protection Program**, with security keys enforced ([Google Workspace setup guide](google-workspace.md)): the root email address is AWS's recovery path when both keys are lost, so that mailbox must not be phishable.
    - **Not in Bitwarden:** Bitwarden can store passkeys, but it also holds the root password, so a root factor there would put both factors in one vault.
    - **No recovery codes:** AWS has none for root MFA. With both keys lost, AWS's recovery checks the root email address and then calls the account's phone number, so both must stay current.
- **Firefox** on the workstation, not in a private window, with the YubiKeys in the workstation's own USB ports (AWS: security keys do not work in a virtual machine, a remote connection or a private window). AWS's table of supported browsers lists Firefox on Linux as unsupported, but signing in to AWS as root with a YubiKey works in Firefox on Ubuntu 24.04 (checked 2026-12-06); if registering a key fails, stop and record the message rather than switching browsers.
- **A payment card and a phone** for AWS's identity check (a small temporary charge, then an SMS or voice call). The advanced sign-up below requires a payment method.

## Part 1: Create the account (step 0.1)

1. **Sign up with "Sign up for AWS (advanced)"**, at `https://signin.aws.amazon.com/signup?request_type=register`, not the "Sign up for AWS (new)" experience: the new one creates no root user, opts the account into AWS Organizations and IAM Identity Center with AWS managing the Organization's SCPs and RCPs, and does not offer IAM Access Analyzer, none of which the design can use ([ADR 1019](../adr/1019-aws-multi-account-sra.md)). Enter the new email address as the **root user email address** and **`russetleaf-management`** as the **AWS account name**, choose **Verify email address**, then enter the code AWS emails and choose **Verify**.
2. **Root password:** generate an [account password](account-sign-in.md#generated-passwords-and-passphrases) (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`) in a new Bitwarden item, `AWS russetleaf-management - root login`, with the root user email address as its **Username**, and save it. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for `AWS russetleaf-management - root login`; exactly one item is found, with its **Username** and **Password** filled, without revealing or copying the password. Then paste the password, copied from the item, in both fields, and choose **Continue**; it **works** when the root sign-ins with each key (the checks of this part) succeed with it.
3. **Account plan:** choose the **Paid account plan**. The Free plan closes the account automatically after six months or when its credits are used, and moves to the paid plan anyway when the account creates its organization in step 18, so it gains nothing here.
4. **Contact information:** enter the operator's name, address and phone number, and read and accept the **AWS Customer Agreement**. (The page offered no choice of account type on 2026-12-06.)
5. **Payment and identity:** add the card, then complete the SMS or voice check (**Send SMS**, enter the code, **Continue**), and any CAPTCHA shown.
6. **Support plan:** choose **Basic** (free), then **Complete sign up**. Paid support is not needed for this project. Activation usually takes a few minutes, and can take up to 24 hours; AWS emails the root address when it is done.
7. **Signed in as the root user:** completing the sign-up signs the root user in to the console. If it does not, or the session has ended, go to `https://console.aws.amazon.com/`, choose **Root user**, enter the email address under **Root user email address**, choose **Next**, then enter the password and choose **Sign in**.
8. **MFA on root,** before anything else: choose the account name on the right of the navigation bar, then **Security credentials**. On the root user's security credentials page (titled "My security credentials"), under **Multi-factor authentication (MFA)**, choose **Assign MFA device**. With only **`yubikey-primary`** plugged in (the browser asks for a key as soon as **Next** is chosen), enter the **Device name** `yubikey-primary`, choose **Passkey or Security Key**, and choose **Next**; enter the key's PIN and touch it when asked, then choose **Continue** (AWS's last step of the passkey setup: "Choose **Continue**."). Before the second key, **sign out and sign in again as root with `yubikey-primary`**: AWS adds another MFA device only from a session that signed in with MFA, and refuses it otherwise ("To complete this action, please ensure that you are authenticated with an MFA device that is enabled for this user"). Then register **`yubikey-backup`** the same way, named `yubikey-backup`, with only `yubikey-backup` plugged in before choosing **Next**. Each device needs its own name, and a name cannot be edited: to change one, remove the device and register it again while the other key is still registered. Root can have up to eight MFA devices; register no authenticator app. Then sign out and sign in as root once with each key, with only that key plugged in, to confirm MFA is asked for and both keys work.
9. **No root access keys:** on the same security credentials page, confirm the **Access keys** section is empty. Never create one: the root user only ever signs in to the console.
10. **Billing access for Identity Center roles:** choose the account name, then **Account**. Under **IAM user and role access to Billing information**, choose **Edit**, select **Activate IAM access**, and choose **Update**. Only root can do this; without it, the admin role from Part 2 cannot see budgets or costs.
11. **Alternate contacts:** on the same **Account** page, scroll to **Alternate contacts** and choose **Edit**. For the **Billing**, **Operations** and **Security** contacts, enter the operator's name, the title `Operator`, the account's group address as the email, and the operator's phone number, then choose **Update**. AWS's notices then reach a person through the same protected mailbox. (OpenTofu manages these from step 2.0.)
12. **Billing preferences:** in **Billing and Cost Management → Billing preferences**:
    - In **Invoice delivery preferences**, the first section on the page, choose **Edit**, select **PDF invoices delivery by email**, and choose **Update**. The invoices go to the root email and to the billing contact from step 11, both the group address.
    - In **Alert preferences**, choose **Edit**, select **Receive AWS Free Tier usage alerts** and **Receive CloudWatch billing alerts**, leave the additional email address field empty (the alerts go to the root email, the group address), and choose **Update**. AWS warns that the CloudWatch billing alerts preference "can't be deactivated at a later time"; the project wants it on for good.
13. **The budget, a bridge until OpenTofu manages it:** this budget is created by hand, now, so that unexpected spending is reported from the account's first day, weeks before OpenTofu can sign in to the account (OpenTofu needs IAM Identity Center, set up in Part 2, and running it as root would need root access keys, which the account never has). It is temporary in how it is managed, not in what it does: in step 2.0, Part 2's hand-over (step 11) imports it into OpenTofu, which manages it from then on; after that, change it only through OpenTofu, never in the console. First open **Billing and Cost Management → Cost Explorer** once (it shows "Welcome to AWS Cost Management… Please check back in 24 hours"): opening it for the first time enables Cost Explorer, which the Budgets console reads costs from (until then, the Budgets console shows a banner asking for `ce:` permissions, even for root), and sets up Cost Anomaly Detection (step 14). Then, in **Billing and Cost Management → Budgets**, choose **Create budget**. Under **Budget setup**, choose **Customize (advanced)**; under **Budget types**, choose **Cost budget**, then **Next**. Set the **Budget name** to **`rl-org-budget`** (the [AWS naming convention](../adr/1065-naming-standard.md)), **Period** to **Monthly**, **Budget renewal type** to **Recurring budget**, the start to the current month (AWS: "Choose the start date or period to begin tracking against your budgeted amount"; budget times are in UTC), **Budgeting method** to **Fixed**, and the amount to **$50**, then **Next**. Choose **Add an alert threshold** twice: **85** **% of budgeted amount**, **Actual**, and **100** **% of budgeted amount**, **Forecasted**, each with the account's group address under **Email recipients**, then **Next**. Skip the optional actions page with **Next**, review the settings, and choose **Create budget**. AWS emails a verification link to each new recipient from an `@aws.com` address; open it **while signed in to this account as root**, within 12 hours. AWS sends no alerts to an address until it is verified; the budget's page shows each recipient as **Active** once it is (**Pending** before, with **Resend verification**; AWS: "**Active**: The recipient confirmed the address ... The address receives notifications."). Because this is the management account, the budget covers every account the Organization creates later (consolidated billing).
14. **Cost Anomaly Detection, also a bridge:** like the budget, this is set by hand now and imported into OpenTofu in Part 2's hand-over (step 11), which manages it from then on; after that, change it only through OpenTofu. In **Billing and Cost Management → Cost Anomaly Detection**, enabling Cost Explorer (step 13) set up a monitor of AWS services (on the **Cost monitors** tab) and a daily alert subscription (on the **Alert subscriptions** tab), named on screen, for example `Default-Services-Monitor` and `Default-Services-Subscription`. They can take a day to appear in a new account. Leave their names: Part 2's hand-over renames the monitor to `rl-org-anomaly-services` and replaces the subscription with `rl-org-anomaly-daily` (the AWS provider for OpenTofu replaces a subscription whose name changes) ([AWS naming convention](../adr/1065-naming-standard.md)). The monitor defines what is watched and has no recipients; select the subscription, choose **Edit**, set its **recipients** to the group address, under **Threshold**, set **amount above expected spend** to **$10** and **percent above expected spend** to **20**, combined with **AND**, so an alert needs both to be exceeded (these labels and the defaults of $100 and 40% are **not documented**: AWS's pages describe only "Absolute thresholds" and "Percentage thresholds", combined "by choosing **AND** or **OR** from the dropdown list" ([Getting started with AWS Cost Anomaly Detection](https://docs.aws.amazon.com/cost-management/latest/userguide/getting-started-ad.html)); the labels are as the screen showed them, and the screen is the check), so an unusual charge is reported long before the $50 budget's first alert, and choose **Save**.
15. **Region:** choose the AWS logo to go to **Console Home** (on global pages such as Billing, Account or IAM, the Region menu shows **Global** and cannot be changed), and check that the navigation bar shows **United States (N. Virginia)**, `us-east-1`, the project's region (a new account starts there); if it shows another Region, choose the Region name and then **United States (N. Virginia)**. The SCPs in step 2.0 allow only `us-east-1` and `us-west-2`. The console reports that a number of Regions are not enabled for the account: these are AWS's opt-in Regions, disabled by default; leave them disabled, since the project uses none of them.
16. **The break-glass kit** ([disaster recovery plan](../disaster-recovery.md#break-glass-kit)): in **Bitwarden**, the kit's working copy, the item `AWS russetleaf-management - root login` already holds the **root email** (its **Username**) and the **root password**; add to its **Notes** the **account ID** (on the root user's security credentials page, under **Account details**, next to **AWS account ID**) and **which MFA devices are registered** (`yubikey-primary` and `yubikey-backup`), and save. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): it is **found** (searching for `AWS russetleaf-management - root login` finds exactly one item, with its **Username**, **Password** and **Notes** filled, nothing revealed), and it **works**: the account ID in its **Notes** is the same, digit for digit, as the **AWS account ID** on the security credentials page, and the root password was already used from it in step 8's sign-ins. Put the YubiKey back in the safe. The printed copy and the encrypted cloud copies are made later, once, at the end of step 0.1, when Bitwarden holds the other accounts' recovery details too ([break-glass kit setup guide](break-glass-kit.md)).
17. **Check the account is standalone:** open **AWS Organizations**; it offers **Create an organization**, and no organization exists. Open **IAM Identity Center**; it offers **Enable**. If either already exists, the account did not come from the advanced sign-up: stop, and do not continue until it is replaced.
18. **Create the Organization** now, rather than in step 2.0, because its account quota has a lead time (step 19): open **AWS Organizations** and choose **Create an organization**. Every organization the console creates has **all features** enabled, and the console also turns on service control policies, leaving AWS's `FullAWSAccess` attached to the root, and attaches to the root an SCP that prevents member accounts from leaving the Organization or closing themselves: "Organizations turns on service control policies (SCPs) and attaches an SCP to the root that denies both the `organizations:LeaveOrganization` and `account:CloseAccount` actions for all member accounts" ([AWS Organizations: default security controls](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_security_default_controls.html); these controls apply to organizations created in the console after July 10, 2026). AWS's page gives the policy no name; the console shows it as `DenyLeaveAndCloseAccount`. **Expected:** the Organization's root has two SCPs attached, `FullAWSAccess` and `DenyLeaveAndCloseAccount` (the page does not document where the console shows them; the screen is the check). OpenTofu imports the policy in step 2.0 (Part 2, step 11) and attaches it to the Policy Staging OU and the real OUs with the other SCPs; whether the console's attachment to the root is kept and imported, or removed, is a decision pending the operator ([step 2.0 spec](../../specs/phase-1/2.0-aws-organization.md#pending-decisions-2026-12-29-the-console-attaches-denyleaveandcloseaccount-to-the-root)), so leave it as the console set it. If AWS emails the root address to verify it, follow the link within 24 hours (accounts can be created without it, but not invited). The Organization has no member accounts and no guardrails until step 2.0, and costs nothing.
19. **Request the account quota:** step 2.0 creates six member accounts, seven with the management account, and a new Organization may allow fewer: "Newly created accounts and organizations might experience a quota below the default of 10 accounts", and "Only the Management account of an organization can submit this quota increase request" ([Organizations quotas](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_reference_limits.html)). Larger requests go to AWS Support, which takes days rather than minutes, so the request is made here, weeks before step 2.0 needs it. With the console in **United States (N. Virginia)**, `us-east-1`, where AWS keeps the Organizations quotas, open **Service Quotas**, choose **AWS services** in the navigation pane, then **AWS Organizations**, then the quota **Maximum number of accounts**. If its **Applied account-level quota value** is below 10, choose **Request increase at account-level**, enter `10` under **Increase quota value**, and choose **Request**. The request starts as **Pending**; once AWS Support takes it, the **Request history** tab shows **Quota requested** with a support case, and AWS emails the root address. Record the request in the [roadmap](../roadmap.md)'s lead times, and check it there at each weekly review until it is approved. Once the **Applied account-level quota value** shows `10`, resolve the support case, which can stay open after the value is applied: on the quota's **Request history** tab, choose the case number, which opens it in the Support Center; if a banner offers **Use the old experience**, choose it; then choose **Resolve case**, and **Ok** in the dialog. The case shows **Resolved**, the request's status becomes **Case closed**, and the applied value stays `10`.
20. **Sign out.** Nothing else is done in this account until step 2.0.

**Checks:**

- [ ] Signing in as root asks for MFA, and both YubiKeys work (sign in once with each); the root user's MFA list shows **no authenticator app**.
- [ ] Both YubiKeys have a FIDO2 PIN.
- [ ] The Workspace account that receives the root email is enrolled in **Advanced Protection**, with security keys enforced.
- [ ] The root user's **Security credentials** page shows **no access keys**.
- [ ] **IAM user and role access to Billing information** is on.
- [ ] **Invoice delivery preferences** are set to **PDF invoices delivery by email**, and **Receive CloudWatch billing alerts** is on.
- [ ] The budget **`rl-org-budget`** ($50) exists with its two alerts (85% of actual, 100% of forecast), each to the group address, shown as **Active**.
- [ ] The Cost Anomaly Detection alert subscription sends to the group address.
- [ ] **AWS Organizations** shows the new Organization with **all features** and the management account as its only account, and **IAM Identity Center** offers **Enable**.
- [ ] **Service Quotas** shows **Maximum number of accounts** at 10 or more, or a request for 10 in its **Request history**. The value shown is not proof on its own: a request can still be open while the value reads 10. Step 2.0's account creation is the test.
- [ ] The **alternate contacts** are set, with the group address.
- [ ] **Bitwarden** has the account ID, root login and MFA notes (the printed and encrypted copies follow at the end of step 0.1).

## Part 2: Bootstrap the AWS Organization and Identity Center (step 2.0)

OpenTofu manages the Organization from step 2.0, but it needs a way to sign in first. An organization-wide IAM Identity Center can only be **enabled in the console**, so this part is done by hand once, as root, and OpenTofu imports the result. Two settings in it **cannot be changed later**: the AWS access portal address (step 4) and the operator's Identity Center username (step 6).

1. **Sign in as root** (with MFA), and choose **US East (N. Virginia), `us-east-1`** in the console's region menu: Identity Center is created in the region the console shows. **Check the starting state first:** **AWS Organizations** shows the Organization from Part 1 with only the management account, **IAM Identity Center** offers **Enable**, and **Service Quotas** shows **Maximum number of accounts** at 10 or more (Part 1, step 19). If the quota is still below 10, continue, but the accounts in step 2.0 wait for it. If an Identity Center instance already exists, or the Organization has other accounts, stop: the steps below assume a standalone account from Part 1, and an account created with "Sign up for AWS (new)" carries AWS-managed policies and accounts that this design cannot use.
2. **Enable IAM Identity Center:** open **IAM Identity Center** and choose **Enable**. Under **Instance configuration**, choose **Single-Region instance** (a multi-Region instance adds a KMS key and its charges, which the design does not need). Leave the **Enable multi-account permissions** toggle on, as it starts (AWS: "By default, your instance has multi-account permissions enabled"; turning it off suits Identity Center "only for application authentication and user management", and the design assigns permission sets in every account). Choose **Enable**. The instance's region, `us-east-1`, cannot be changed later without deleting the instance.
3. **Identity source:** nothing to choose: a new instance uses the **Identity Center directory**, which the design uses.
4. **The AWS access portal address:** AWS documents this path: choose **Dashboard** in the navigation pane, find the **Settings summary** section, choose the **Customize** button below the AWS access portal URL, enter `russetleaf` (giving `https://russetleaf.awsapps.com/start`) and choose **Save** ([Customize the AWS access portal URL](https://docs.aws.amazon.com/singlesignon/latest/userguide/howtochangeURL.html)). If the dashboard shows no **Customize** button, use the path the screen showed when the procedure was last carried out: in **Settings summary**, **Go to settings**; on the **Identity source** tab, open the **Actions** menu and choose **Customize AWS access portal URL**; enter `russetleaf` and choose **Save**. This **cannot be changed again** (AWS: "If you change the AWS access portal URL, you cannot edit it later"). **Expected:** **Settings summary** shows `https://russetleaf.awsapps.com/start`. Record the address in the break-glass kit: in Bitwarden, add it to the **Notes** of the item `AWS russetleaf-management - root login`, and save. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): it is **found** (searching for `AWS russetleaf-management - root login` finds exactly one item, its **Notes** filled, nothing revealed), and it **works**: open the address copied from the item's **Notes** in a new tab; the AWS access portal's sign-in page opens.
5. **MFA settings:** choose **Settings**, the **Authentication** tab, and **Configure** in the **Multi-factor authentication** section, then set, and choose **Save changes**:
    - **Prompt users for MFA:** **Every time they sign in (always-on)**. A new instance may start with the context-aware option, so check that always-on is the one selected.
    - **Users can authenticate with these MFA types:** **Security keys and built-in authenticators** on, **Authenticator apps** off: Identity Center is signed in to daily, so it keeps phishing-resistant factors only (decision log, 2026-11-05).
    - **If a user does not yet have a registered MFA device:** **Require them to register an MFA device at sign in**.
    - **Who can manage MFA devices:** **Users can add and manage their own MFA devices**, so the operator registers the backup key from the access portal.
6. **The operator's user:** choose **Users**, then **Add user**, and enter: **Username** `<name>@russetleaf.dev`, the operator's Workspace address (it **cannot be changed later**); **Password**: **Send an email to this user with password setup instructions**; **Email address** and **Confirm email address**: the same Workspace address; **First name**, **Last name** and **Display name**: the operator's. Choose **Next**, **Next** again (no groups), and **Add user**. Then, in the operator's Workspace mailbox, open the invitation (its subject starts "Invitation to join"; it expires in seven days) and choose **Accept invitation**:
    - **Password:** generate an [account password](account-sign-in.md#generated-passwords-and-passphrases) (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`) in a new Bitwarden item, **`AWS Identity Center russetleaf - operator login`**, with the username and the portal address, and save it. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): with the app showing the project's account (the Workspace address, at the top right or bottom left, depending on the app's version), search for `AWS Identity Center russetleaf - operator login`; exactly one item is found, with its **Username**, **Password** and website (the portal address) filled, without revealing or copying the password. Then paste the password, copied from the item, twice and choose **Set new password**; it **works** when the sign-ins with each key, below, succeed with it.
    - **First MFA device:** at the first sign-in, Identity Center asks to register one: choose **Security key**, insert **`yubikey-primary`**, enter its PIN and touch it. The device gets a default name: in the access portal, choose **MFA devices** near the top right of the page (or the user's name, then **Security**, if the screen shows that instead), and next to the device choose **Rename**, enter `yubikey-primary` and **Save**.
    - **Backup key:** in the access portal, choose **MFA devices** near the top right of the page (AWS's documented path; the screen showed it as the user's name in the top right corner, then **Security**, when the procedure was last carried out), then, on the **Multi-factor authentication (MFA) devices** page, **Register device**, then **Security key**, and register **`yubikey-backup`** the same way; rename its default name to `yubikey-backup` (**Rename**, then **Save**). A phone passkey is optional ([account sign-in setup guide](account-sign-in.md#the-rule)).
    - Sign out of the access portal and sign in once with each key on its own.
7. **A bootstrap admin permission set:** choose **Permission sets** (under **Multi-account permissions**), then **Create permission set**. Under **Permission set type**, choose **Predefined permission set**; under **Policy for predefined permission set**, choose **AdministratorAccess**, then **Next**. On **Specify permission set details**, set **Permission set name** to **`admin`** (the name OpenTofu manages it under) and **Session duration** to **4 hours**, then **Next** and **Create**.
8. **Assign it:** choose **AWS accounts** (under **Multi-account permissions**), select the checkbox of the management account, and choose **Assign users or groups**. On the **Users** tab, select the operator's user, then **Next**; select the **`admin`** permission set, then **Next** and **Submit**. Leave the page open until the assignment finishes, which can take a few minutes.
9. **Sign in from the workstation:** run the command below and answer its prompts as shown. AWS CLI 2.22 and later open the browser to sign in with **PKCE**: sign in to the access portal: it asks, in the order it shows them, for the Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (and its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it); then allow access for the client whose name starts with `botocore-client-`. With one account and one role, the CLI selects both itself (it prints which) instead of asking.

    ```bash
    aws configure sso
    #   SSO session name (Recommended):                          russetleaf
    #   SSO start URL [None]:                                     https://russetleaf.awsapps.com/start
    #   SSO region [None]:                                        us-east-1
    #   SSO registration scopes [None]:                           sso:account:access
    #   (the browser opens: sign in, then allow botocore-client-...)
    #   Default client Region [None]:                             us-east-1
    #   CLI default output format (json if not specified) [None]: json
    #   Profile name [<account-id>_admin]:                        rl-mgmt-admin
    #   (the CLI prints how to use the profile, then asks:)
    #   Configure AWS skills and the AWS MCP server for your AI coding agent(s)? [y/n/never]: never
    ```

    The last question is **not documented** in AWS's [Configuring IAM Identity Center authentication with the AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html) (checked 2026-12-29), so its wording above is as the screen showed it, and the screen is the check; if it does not appear, there is nothing to answer. Asked by recent versions of the AWS CLI, it would set up an AWS MCP server and AWS skills for AI coding agents on the workstation, Claude Code among them, giving an agent its own way into AWS; changes to AWS go through OpenTofu and pull requests instead, so the answer is `never`, which the CLI records in `~/.aws/cli/agent-toolkit/state.json` so the question is not asked again.

    Then check the profile:

    ```bash
    aws sts get-caller-identity --profile rl-mgmt-admin
    ```

    The `Arn` is `arn:aws:sts::<management account ID>:assumed-role/AWSReservedSSO_admin_<suffix>/<session name>`. Later sign-ins, once the session expires, use `aws sso login --sso-session russetleaf`.
10. **Sign out of the root user.** From here on, people use the AWS access portal and the `rl-mgmt-admin` profile; root is used only for break-glass and root-only tasks.
11. **Hand over to OpenTofu:** in `russetleaf-infra/envs/org/`, import the consolidated budget and Cost Anomaly Detection's monitor and alert subscription from Part 1, steps 13 and 14 (the bridges; the import renames the monitor to `rl-org-anomaly-services` and replaces the subscription with `rl-org-anomaly-daily`, with the same settings), the Organization, the `DenyLeaveAndCloseAccount` SCP the console created (its attachment to the root waits on the pending decision named in Part 1, step 18), the `admin` permission set with its `AdministratorAccess` policy attachment (a separate resource, `aws_ssoadmin_managed_policy_attachment`), the operator's user and the account assignment, with `import` blocks that look up each ID (so no ID is written in the repo), so OpenTofu manages them from then on; the import also adds the project's default tags to the SCP and the permission set, and `tofu plan` shows no changes afterwards. Everything else in step 2.0 (OUs, accounts, SCPs, RCPs, the other permission sets) is created by OpenTofu.

**Checks:**

- [ ] The Organization exists with **all features** enabled, and the management account is its only account so far.
- [ ] Signing in to the **AWS access portal** asks for MFA every time, works with each YubiKey on its own, and shows the management account with the `admin` role; **Settings → Authentication** shows **Every time they sign in (always-on)** and authenticator apps off.
- [ ] `aws sts get-caller-identity --profile rl-mgmt-admin` returns the management account, with an `assumed-role/AWSReservedSSO_admin_...` ARN.
- [ ] No IAM users exist in the management account, and root still has no access keys.
- [ ] The account quota is at least 10, or its increase request shows `PENDING`, `CASE_OPENED` or `APPROVED`.
- [ ] After the import, `tofu plan` in `envs/org` proposes no changes to the imported resources.

## Part 3: Workstation profiles for every account (step 2.0)

Once OpenTofu has created the member accounts and assigned the operator's permission sets in them, the workstation gets one profile per account and permission set, named by the [naming standard](../../standards/naming.md#aws): `rl-<account code>-admin` and `rl-<account code>-readonly`. Each profile is six lines in `~/.aws/config` (its header and five settings) that name the `russetleaf` session from Part 2, step 9, an account ID and a role, so they are generated from the Organization's list of accounts rather than typed into `aws configure sso` once per profile. The file holds no secrets.

1. **Generate the profiles** into a file in the private folder `/dev/shm/rl-aws-profiles` (in memory, readable only by the operator), skipping `rl-mgmt-admin`, which Part 2 created. The folder has a fixed name so that steps 2 and 3, which a hand-off logs in child shells of their own, find the file without a variable carried from this block:

    ```bash
    rm -rf /dev/shm/rl-aws-profiles && mkdir -m 700 /dev/shm/rl-aws-profiles
    out=/dev/shm/rl-aws-profiles/aws-profiles.ini
    aws organizations list-accounts --profile rl-mgmt-admin --query 'Accounts[].[Name,Id]' --output text | sort |
      while read -r name id; do
        case "${name}" in
          russetleaf-management) code=mgmt ;;
          russetleaf-security-tooling) code=security ;;
          russetleaf-log-archive) code=logs ;;
          russetleaf-backup) code=backup ;;
          russetleaf-shared-services) code=shared ;;
          russetleaf-onprem) code=onprem ;;
          russetleaf-policy-test) code=policytest ;;
          *) echo "No account code for ${name}; add it to the naming standard first" >&2; continue ;;
        esac
        for role in admin read-only; do
          profile="rl-${code}-${role/read-only/readonly}"
          [[ "${profile}" == rl-mgmt-admin ]] && continue
          printf '[profile %s]\nsso_session = russetleaf\nsso_account_id = %s\nsso_role_name = %s\nregion = us-east-1\noutput = json\n' \
            "${profile}" "${id}" "${role}"
        done
      done >"${out}"
    echo "${out}"
    ```

    Expected: the file's path, and no "No account code" message.

2. **Check the file** before adding it:

    ```bash
    out=/dev/shm/rl-aws-profiles/aws-profiles.ini
    wc -l <"${out}"
    grep -c '^\[profile rl-' "${out}"
    grep -cvE '^(\[profile rl-[a-z]+-(admin|readonly)\]|sso_session = russetleaf|sso_account_id = [0-9]{12}|sso_role_name = (admin|read-only)|region = us-east-1|output = json)$' "${out}"
    grep '^\[profile' "${out}" | sort -u | wc -l
    grep -c '^\[profile' ~/.aws/config
    ```

    Expected, with the seven accounts of Phase 1: `78` (13 profiles of 6 lines), `13`, `0` (no line outside the six forms), `13` (no name twice), and `1` (only `rl-mgmt-admin` so far, so nothing is added twice).

3. **Add the profiles,** keeping a copy of the file as it was:

    ```bash
    out=/dev/shm/rl-aws-profiles/aws-profiles.ini
    if [ -s "${out}" ]; then
      cp -p ~/.aws/config ~/.aws/config.bak
      cat "${out}" >>~/.aws/config
      grep -c '^\[profile' ~/.aws/config
      rm -r /dev/shm/rl-aws-profiles
    else
      echo "profiles file missing or empty: run step 1 again"
    fi
    ```

    Expected: `14`. The folder is removed by its fixed name, never by a path worked out from a variable. `profiles file missing or empty` means step 1 did not write the file, and nothing is added.

4. **Sign in with each profile:** after `aws sso login --sso-session russetleaf` if the session has expired, every profile returns its own account and role, without a further sign-in, since all of them share the session:

    ```bash
    for profile in $(grep -o '^\[profile [^]]*' ~/.aws/config | cut -d' ' -f2); do
      printf '%s ' "${profile}"
      aws sts get-caller-identity --profile "${profile}" --query Arn --output text | grep -o 'AWSReservedSSO_[a-z-]*'
    done
    ```

    Expected: 14 lines, each profile ending `-admin` with `AWSReservedSSO_admin` and each ending `-readonly` with `AWSReservedSSO_read-only`. Then delete the copy:

    ```bash
    rm ~/.aws/config.bak && echo "copy deleted"
    ```

    Expected: `copy deleted`. If a profile failed above, keep the copy instead and restore it with `cp -p ~/.aws/config.bak ~/.aws/config` before running steps 1 to 3 again.

**Checks:**

- [ ] `aws sts get-caller-identity --profile rl-onprem-admin` returns the russetleaf-onprem account with an `AWSReservedSSO_admin_...` role.
- [ ] Every profile in `~/.aws/config` signs in to its own account with its own role (step 4).

## Part 4: Delete the default VPCs (step 2.0)

AWS creates a default VPC in every Region of every new account, with an internet gateway and a public subnet in each Availability Zone, and instances launched there receive public addresses. AWS's startup security baseline says: "If you do not use the default VPCs, delete them in each Region, including Regions where you do not plan to deploy workloads", since "they introduce risk of unintended exposure of resources" ([ACCT.09](https://docs.aws.amazon.com/prescriptive-guidance/latest/aws-startup-security-baseline/acct-09.html)). Nothing in the project uses them: Phase 3 builds its own VPC in its own code. `scripts/aws/delete-default-vpcs.sh`, in the `russetleaf-infra` repo, deletes the default VPC in every Region enabled in each account, through the profiles of Part 3, the management account included. It deletes the subnets, then detaches and deletes the internet gateway, then deletes the VPC, in the order of AWS's command-line procedure; deleting the VPC also deletes its default security group, route table and network ACL. It leaves alone a default VPC that has a network interface, those managed by AWS services included, since something is using it, and reports it with exit code `65`.

The `RestrictRegions` SCP denies every request outside `us-east-1` and `us-west-2`, with no exception for the operator's roles, so the script cannot reach the other Regions of an account in an OU that has it: in step 2.0, `russetleaf-policy-test`, in Policy Staging. For that account the SCP is detached from the OU for the few minutes the script takes, and attached again in the same block (decision log, 2026-12-20). The other member accounts are done before the policies are attached to their OUs. SCPs never apply to the management account.

1. **Sign in,** if the session has expired: run `aws sso login --sso-session russetleaf` and sign in to the AWS access portal, `https://russetleaf.awsapps.com/start`, as the IAM Identity Center user in the Bitwarden item `AWS Identity Center russetleaf - operator login`, with a YubiKey (Part 2, step 9).
2. **Check which OUs have the `RestrictRegions` SCP,** and which accounts are in them:

    ```bash
    p=rl-mgmt-admin
    root="$(aws organizations list-roots --profile "${p}" --query 'Roots[0].Id' --output text)"
    aws organizations list-organizational-units-for-parent --profile "${p}" --parent-id "${root}" \
      --query 'OrganizationalUnits[].[Id,Name]' --output text |
      while IFS=$'\t' read -r id name; do
        echo "${name}: $(aws organizations list-policies-for-target --profile "${p}" --target-id "${id}" \
          --filter SERVICE_CONTROL_POLICY --query 'Policies[].Name' --output text) |" \
          "$(aws organizations list-accounts-for-parent --profile "${p}" --parent-id "${id}" \
            --query 'Accounts[].Name' --output text)"
      done
    ```

    Expected: `RestrictRegions` only on Policy Staging, whose only account is `russetleaf-policy-test`. If another OU has it, handle its accounts as in step 4.

3. **Delete the default VPCs in the accounts the SCP does not restrict,** from the `russetleaf-infra` clone:

    ```bash
    scripts/aws/delete-default-vpcs.sh --apply --profile rl-mgmt-admin --profile rl-backup-admin \
      --profile rl-logs-admin --profile rl-onprem-admin --profile rl-security-admin --profile rl-shared-admin
    ```

    Expected: a `==> rl-<account code>-admin in <Region>` line for each enabled Region of each account (17 at the time of writing), each followed by `Deleted vpc-<ID>, 1 internet gateway(s) and <n> subnet(s).`, and exit code `0`. Exit code `65`, with `has <n> network interface(s)`, means a default VPC is in use: find what uses it (`aws ec2 describe-network-interfaces --include-managed-resources --profile <profile> --region <Region> --filters Name=vpc-id,Values=<VPC ID>`) before going further.

4. **Delete them in `russetleaf-policy-test`,** with the SCP detached from Policy Staging only while the script runs. First the policy and OU IDs, read-only:

    ```bash
    p=rl-mgmt-admin
    root="$(aws organizations list-roots --profile "${p}" --query 'Roots[0].Id' --output text)"
    ou="$(aws organizations list-organizational-units-for-parent --profile "${p}" --parent-id "${root}" \
      --query "OrganizationalUnits[?Name=='Policy Staging'].Id" --output text)"
    scp="$(aws organizations list-policies --profile "${p}" --filter SERVICE_CONTROL_POLICY \
      --query "Policies[?Name=='RestrictRegions'].Id" --output text)"
    echo "${ou} ${scp}"
    ```

    Expected: one `ou-` ID and one `p-` ID. Then detach, wait until the account reaches `eu-west-1`, delete, and attach again; the attach runs even if a command before it fails:

    ```bash
    p=rl-mgmt-admin
    root="$(aws organizations list-roots --profile "${p}" --query 'Roots[0].Id' --output text)"
    ou="$(aws organizations list-organizational-units-for-parent --profile "${p}" --parent-id "${root}" \
      --query "OrganizationalUnits[?Name=='Policy Staging'].Id" --output text)"
    scp="$(aws organizations list-policies --profile "${p}" --filter SERVICE_CONTROL_POLICY \
      --query "Policies[?Name=='RestrictRegions'].Id" --output text)"
    [[ "${ou}" =~ ^ou- ]] && [[ "${scp}" =~ ^p- ]] &&
    aws organizations detach-policy --profile "${p}" --policy-id "${scp}" --target-id "${ou}" &&
      timeout 300 bash -c 'until aws ec2 describe-vpcs --profile rl-policytest-admin --region eu-west-1 >/dev/null 2>&1; do sleep 5; done' &&
      scripts/aws/delete-default-vpcs.sh --apply --profile rl-policytest-admin
    aws organizations attach-policy --profile "${p}" --policy-id "${scp}" --target-id "${ou}"
    aws organizations list-policies-for-target --profile "${p}" --target-id "${ou}" \
      --filter SERVICE_CONTROL_POLICY --query 'Policies[].Name' --output text
    ```

    Expected: the same `Deleted vpc-...` lines for each Region of `rl-policytest-admin`, then the OU's SCPs with `RestrictRegions` among them. AWS documents an SCP change as taking effect immediately, but Organizations is eventually consistent, so the wait loop allows up to five minutes.

5. **Check:**

    ```bash
    aws ec2 describe-vpcs --profile rl-policytest-admin --region eu-west-1
    scripts/aws/delete-default-vpcs.sh --profile rl-mgmt-admin --profile rl-backup-admin \
      --profile rl-logs-admin --profile rl-onprem-admin --profile rl-security-admin --profile rl-shared-admin
    scripts/aws/delete-default-vpcs.sh --profile rl-policytest-admin --region us-east-1 --region us-west-2
    ```

    Expected: the first command is refused with `UnauthorizedOperation`, so the SCP applies again; then `No default VPC.` for every Region.

If a default VPC is ever needed, `aws ec2 create-default-vpc` creates a new one; AWS cannot restore a deleted one.

**Checks:**

- [ ] `scripts/aws/delete-default-vpcs.sh` reports `No default VPC.` in every enabled Region of every account that the `RestrictRegions` SCP does not restrict, and in `us-east-1` and `us-west-2` of the accounts it does.
- [ ] `RestrictRegions` is attached to Policy Staging again, and `russetleaf-policy-test` is refused in `eu-west-1`.

## Part 5: Verify the per-account budgets' email recipients (step 2.0)

OpenTofu's per-account budgets (`envs/org/budgets.tf`) send each member account's alerts to that account's group address. AWS Budgets registers each new address as an AWS User Notifications email contact in the management account and sends it a verification email, and "only verified addresses receive budget notifications" ([AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-email-recipients.html)), as with the consolidated budget in Part 1, step 13. The link expires after 12 hours and works only while signed in to the management account, so the browser is signed in before the emails are sent. Do this part right after every apply that adds a budget recipient. AWS allows at most five activation attempts per contact, so the emails are sent once, and only to inactive contacts.

1. **Check the account and the contacts:**

    ```bash
    me="$(aws sts get-caller-identity --profile rl-mgmt-admin \
      --query Account --output text)"
    mgmt="$(aws organizations describe-organization --profile rl-mgmt-admin \
      --query Organization.MasterAccountId --output text)"
    [ "${me}" = "${mgmt}" ] && echo "management account: yes"
    aws notificationscontacts list-email-contacts \
      --profile rl-mgmt-admin --region us-east-1 \
      --query 'emailContacts[].[name,status]' --output text | sort
    ```

    Expected: `management account: yes`, then one line for each contact, named after its account; a new budget's recipient is `inactive`.

2. **Sign in to the management account in the browser:** open the AWS access portal, `https://russetleaf.awsapps.com/start`, sign in as the IAM Identity Center user in the Bitwarden item `AWS Identity Center russetleaf - operator login` with a YubiKey, expand `russetleaf-management` and choose the `admin` permission set's console link.
3. **Send the verification emails** to the inactive contacts only:

    ```bash
    for arn in $(aws notificationscontacts list-email-contacts \
        --profile rl-mgmt-admin --region us-east-1 \
        --query "emailContacts[?status=='inactive'].arn" \
        --output text); do
      aws notificationscontacts send-activation-code \
        --profile rl-mgmt-admin --region us-east-1 --arn "${arn}" &&
        echo "sent ${arn##*/}"
    done
    ```

    Expected: one `sent <contact ID>` line for each inactive contact. On a `ThrottlingException`, do not run the loop again, since it would send again to the contacts already done; send to the others one at a time with `send-activation-code --arn`.
4. **Verify each address:** in each group mailbox, open the email `Verify <address> for AWS accountId <management account ID>` from AWS (check spam; it can take a few minutes), and choose **Verify email** in the browser signed in at step 2.
5. **Check:** run the `list-email-contacts` command of step 1 again. Expected: every contact `active`.

**Checks:**

- [ ] Every User Notifications email contact in the management account is `active`.

## Part 6: Check the payment method (quarterly)

The management account's payment method pays for every account in the Organization: "Every organization in AWS Organizations has a *management account* that pays the charges of all the *member accounts*" ([AWS: consolidated billing](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/consolidated-billing.html)). "AWS charges your default payment method automatically at the beginning of each month", and for a card that fails AWS documents no retry with another payment method, only "you can use the console to update your payment method and make a payment" ([AWS: making payments](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/manage-making-a-payment.html)). After a payment fails, AWS can suspend the account, and "If you do not pay all amounts owed within 30 days of account suspension, AWS can close your account" ([AWS Non-Payment and Service Continuity Terms](https://aws.amazon.com/legal/non-payment-and-service-continuity-terms/)). A closed management account takes every member account with it (risk R21 in the [risk register](../../security/risk-register.md)), so the payment method is checked every quarter, when the desktop reminder `rl-reminder-aws-payment` appears (the first day of January, April, July and October, at 09:00 New York time).

The `admin` permission set reaches the Billing console's pages because IAM access to billing information was activated in Part 1. Billing transfer is not used, so the management account's own payment preferences apply.

1. **Sign in to the management account in the browser:** open the AWS access portal, `https://russetleaf.awsapps.com/start`, sign in as the IAM Identity Center user in the Bitwarden item `AWS Identity Center russetleaf - operator login` with a YubiKey, expand `russetleaf-management` and choose the `admin` permission set's console link.

    Expected: the console opens, and the account menu at the top right shows `russetleaf-management` and the `admin` role.

2. **Open the payment methods:** open the Billing and Cost Management console at `https://console.aws.amazon.com/costmanagement/`, and in the navigation pane choose **Payment preferences** ([AWS: payment preferences](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/manage-payment-method.html)).

    Expected: the payment methods are listed in the **Payment method** section (AWS's pages also call it **Payment methods**), with one marked as the default.

3. **Check the default payment method:** it is the card the operator means to pay with, it shows no **Verify** action (which AWS shows for an unverified card), and it does not expire before the next quarterly check.

    Expected: all three hold. If they do, go to step 4. Otherwise ([AWS: managing credit cards](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/manage-cc.html)):

    - **The same card with a new expiry date:** select the card, choose **Edit**, update the expiration date, and choose **Save changes**.
    - **A new card:** choose **Add payment method**, enter the card's details and its billing address, choose to make it the default at **Set as default payment method**, and choose **Add payment method**. Then remove the old card: select it, choose **Delete**, and choose **Delete** in the **Delete payment method** dialog box (a default card cannot be deleted, which is why the new one is made the default first).
    - **An unverified card:** choose **Verify** and follow the prompts.

    "When you add or update your credit card, AWS charges any unpaid invoices from the previous month to the new card." Expected after any change: the default card in the **Payment method** section is valid past the next quarterly check, with no **Verify** action.

4. **Check for unpaid invoices:** in the navigation pane choose **Payments**.

    Expected: the **Payments due** table is empty; "If there are no invoices that are listed, you don't need to do anything at this time." If an invoice is listed, select it, choose **Complete payment**, then **Verify and pay**, and check that the table is empty afterwards ([AWS: making payments](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/manage-making-a-payment.html)).

**Checks:**

- [ ] The default payment method is valid past the next quarterly check, and no payment is due.

## If something goes wrong

- **Lost `yubikey-primary`:** sign in with `yubikey-backup`, remove the lost key from root (and from the Google Account, Identity Center and every other account it is registered with), and register a replacement (with a PIN) right away.
- **Lost the phone:** root is not affected. If Identity Center has a phone passkey, remove it, signing in with a YubiKey.
- **Lost both YubiKeys:** on the root sign-in page, choose **Troubleshoot MFA**, then **Sign in using alternative factors**. AWS sends a link to the root email address, then calls the phone number on the account. There are no recovery codes, which is why the root email address and the phone number are kept current in the break-glass kit. If neither works, contact AWS Support.
- **The management account is compromised or lost:** follow the [disaster recovery plan](../disaster-recovery.md#scenarios) ("Management account compromised or lost").

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- AWS: ["Customizing your AWS payment preferences"](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/manage-payment-method.html), ["Managing credit cards"](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/manage-cc.html), ["Making payments"](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/manage-making-a-payment.html) and ["Consolidated billing for AWS Organizations"](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/consolidated-billing.html), checked 2026-12-20
- AWS: ["AWS Non-Payment and Service Continuity Terms"](https://aws.amazon.com/legal/non-payment-and-service-continuity-terms/), checked 2026-12-20
- AWS: ["Sign up for AWS (advanced)"](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-creating.html), checked 2026-12-06
- AWS: ["Compare sign-up options"](https://docs.aws.amazon.com/accounts/latest/reference/sign-up-for-aws.html), checked 2026-12-06
- AWS: ["Root user best practices for your AWS account"](https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html), checked 2026-11-12
- AWS: ["Multi-factor authentication for AWS account root user"](https://docs.aws.amazon.com/IAM/latest/UserGuide/enable-mfa-for-root.html), checked 2026-11-12
- AWS: ["Enable a passkey or security key for the root user (console)"](https://docs.aws.amazon.com/IAM/latest/UserGuide/enable-fido-mfa-for-root.html), checked 2026-12-29
- AWS: ["Delete access keys for the root user"](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user_manage_delete-key.html), checked 2026-11-12
- AWS: ["Configuring IAM Identity Center authentication with the AWS CLI"](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html), checked 2026-12-29
- AWS: ["Quotas for AWS Organizations"](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_reference_limits.html), checked 2026-12-08
- AWS: ["Requesting a quota increase"](https://docs.aws.amazon.com/servicequotas/latest/userguide/request-quota-increase.html), checked 2026-12-08
- AWS: ["Legacy experience: Updating, resolving, and reopening your case"](https://docs.aws.amazon.com/awssupport/latest/user/monitoring-your-case.html), checked 2026-12-21
- AWS: ["Overview of managing access permissions (activating access to the Billing and Cost Management console)"](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/control-access-billing.html), checked 2026-11-12
- AWS: ["Update the alternate contacts for your AWS account"](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-update-contact-alternate.html), checked 2026-11-12
- AWS: ["Customizing your Billing preferences"](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/billing-pref.html), checked 2026-12-29
- AWS: ["Creating a cost budget"](https://docs.aws.amazon.com/cost-management/latest/userguide/create-cost-budget.html), checked 2026-12-29
- AWS: ["Verifying email recipients for budget notifications"](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-email-recipients.html), checked 2026-12-29
- AWS: ["send-activation-code"](https://docs.aws.amazon.com/cli/latest/reference/notificationscontacts/send-activation-code.html) and ["list-email-contacts"](https://docs.aws.amazon.com/cli/latest/reference/notificationscontacts/list-email-contacts.html), AWS CLI reference, checked 2026-12-20
- AWS: ["Free Tier plans"](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html), checked 2026-12-06
- AWS: ["Supported configurations for using passkeys and security keys"](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_mfa_fido_supported_configurations.html), checked 2026-12-06
- AWS: ["Managed policies for your organization" (Sign up for AWS (new))](https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html), checked 2026-12-06
- AWS: ["Enabling Cost Explorer"](https://docs.aws.amazon.com/cost-management/latest/userguide/ce-enable.html), checked 2026-12-06
- AWS: ["Getting started with AWS Cost Anomaly Detection"](https://docs.aws.amazon.com/cost-management/latest/userguide/getting-started-ad.html), checked 2026-12-29
- AWS: ["Editing your alert preferences (Cost Anomaly Detection)"](https://docs.aws.amazon.com/cost-management/latest/userguide/edit-alert-pref.html), checked 2026-12-29
- AWS: ["Choosing your Region"](https://docs.aws.amazon.com/awsconsolehelpdocs/latest/gsg/select-region.html), checked 2026-11-12
- AWS: ["Creating an organization with AWS Organizations"](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_org_create.html) and ["Default security controls"](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_security_default_controls.html), checked 2026-12-29
- AWS: ["Enable IAM Identity Center"](https://docs.aws.amazon.com/singlesignon/latest/userguide/enable-identity-center.html), checked 2026-12-29
- AWS: ["Configure MFA in IAM Identity Center"](https://docs.aws.amazon.com/singlesignon/latest/userguide/mfa-configure.html), checked 2026-12-03
- AWS: ["Register an MFA device for users"](https://docs.aws.amazon.com/singlesignon/latest/userguide/how-to-register-device.html), checked 2026-11-12
- AWS: ["Add users to your Identity Center directory"](https://docs.aws.amazon.com/singlesignon/latest/userguide/addusers.html), checked 2026-12-03
- AWS: ["Create a permission set"](https://docs.aws.amazon.com/singlesignon/latest/userguide/howtocreatepermissionset.html), checked 2026-12-03
- AWS: ["Assign user or group access to AWS accounts"](https://docs.aws.amazon.com/singlesignon/latest/userguide/assignusers.html), checked 2026-12-03
- AWS: ["Configuring IAM Identity Center authentication with the AWS CLI"](https://docs.aws.amazon.com/cli/latest/userguide/sso-configure-profile-token.html), checked 2026-12-03
- AWS: ["AWS account root user (centrally manage root access for member accounts)"](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user.html), checked 2026-11-12
- AWS: ["Default VPCs"](https://docs.aws.amazon.com/vpc/latest/userguide/default-vpc.html), ["Work with your default VPC and default subnets"](https://docs.aws.amazon.com/vpc/latest/userguide/work-with-default-vpc.html#deleting-default-vpc) and ["Delete your VPC"](https://docs.aws.amazon.com/vpc/latest/userguide/delete-vpc.html#delete-vpc-cli), checked 2026-12-20
- AWS: ["ACCT.09 Delete unused VPCs, subnets, and security groups"](https://docs.aws.amazon.com/prescriptive-guidance/latest/aws-startup-security-baseline/acct-09.html), checked 2026-12-20
- AWS: ["Customize the AWS access portal URL"](https://docs.aws.amazon.com/singlesignon/latest/userguide/howtochangeURL.html), checked 2026-12-29
- AWS: ["Configure MFA device enforcement"](https://docs.aws.amazon.com/singlesignon/latest/userguide/how-to-configure-mfa-device-enforcement.html), checked 2026-12-03
- AWS: ["Allow users to register their own MFA devices"](https://docs.aws.amazon.com/singlesignon/latest/userguide/how-to-allow-user-registration.html), checked 2026-12-03
- AWS: ["Register MFA devices in the AWS access portal"](https://docs.aws.amazon.com/singlesignon/latest/userguide/user-device-registration.html), checked 2026-12-29
- AWS: ["Accept the invitation to join IAM Identity Center"](https://docs.aws.amazon.com/singlesignon/latest/userguide/howtoactivateaccount.html), checked 2026-12-03
- Terraform AWS provider (the OpenTofu provider is the same code): ["aws_ssoadmin_managed_policy_attachment"](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ssoadmin_managed_policy_attachment), checked 2026-12-03
