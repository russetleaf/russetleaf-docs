# Setup guide: AWS Well-Architected review

> [!WARNING]
> **Draft, not yet carried out.** Written on 2026-12-28 from AWS's pages and checked once by the verifier; the procedure has never been followed, so every label marked "not documented" below is a guess until the screen confirms it. It also uses names the naming standard does not cover yet (the permission set `well-architected`, the tag `ManagedBy=console`, the tags `Site=shared` and `Env=shared` on this workload, and the milestone names `<YYYY-MM-DD>-before-fixes` and `<YYYY-MM-DD>-after-fixes`), proposed to the operator and pending a naming decision ([step 9.2 spec](../../specs/phase-1/9.2-documentation.md#decisions), decision 6); each use below is marked "name pending". Where the PDF report is kept after the summary is pending the operator too (decision 7). Until the names are decided, the guide is left out of the docs site (`exclude_docs` in `mkdocs.yml`, no `nav` entry) and linked by its full GitHub URL, as brief 291's answer A (2026-12-30) sets for drafts whose names wait on a pending decision; it is not handed to the operator until those names are approved and the guide is checked again.

The procedure that reviews the project's design against the AWS Well-Architected Framework in the free AWS Well-Architected Tool (Phase 1 [step 9.2](../plan.md#step-92-documentation-and-polish), then yearly, as the plan's [ongoing operations](../plan.md#ongoing-operations-after-the-build) set). The review is one workload, `rl-org-platform-review`, in the Security Tooling account, `russetleaf-security-tooling`, in the US East (N. Virginia) Region (`us-east-1`), answered Security pillar first; a milestone keeps its state before any fix, for the next year's comparison; and only a Markdown summary goes into the repository, the PDF report staying outside it ([step 9.2 spec](../../specs/phase-1/9.2-documentation.md#decisions), decisions 1 and 2). The reasons for the review are in [ADR 1019](../adr/1019-aws-multi-account-sra.md) and the design's [account- and resource-level best practices](../design.md#account--and-resource-level-best-practices).

The workload is defined and answered with the `well-architected` permission set (name pending, above), which grants only the Well-Architected Tool's write actions the review uses, on top of read access, and is assigned to the operator in `russetleaf-security-tooling` alone (decision 1A); the read-only checks use the `read-only` permission set, whose AWS managed policy, `ReadOnlyAccess`, includes `wellarchitected:List*` and specific `Get` actions (among them `GetWorkload`, `GetLensReview`, `GetLensReviewReport` and `GetMilestone`). Trusted Advisor, Jira, profiles, review templates and sharing stay off, so the review creates no service-linked role and no Organizations access.

> [!NOTE]
> The click paths in this guide come from AWS's documentation, checked on 2026-12-28; the procedure has not been carried out yet, so none has been seen on screen. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen differs, follow what it shows and fix this guide to match.

> [!IMPORTANT]
> Everything typed into the workload (its fields, every note) is printed in the workload report, which can be shared with anyone. Never type an AWS account ID, an IP address, an email address or a person's name into it; describe the design in the project's own terms (account names such as `russetleaf-onprem`, host names such as `rl-onprem-cp01`), as the public documents do. A milestone cannot be edited or deleted on its own once saved (Part 4), so check before saving one.

## Before starting

Have these ready:

- **The workstation** set up by `scripts/workstation/setup-ubuntu.sh`, with the AWS CLI v2, a clone of `russetleaf-docs` and Firefox.
- **The AWS CLI profile** `rl-security-readonly`, from the [AWS management account setup guide](aws-management-account.md#part-3-workstation-profiles-for-every-account-step-20), Part 3.
- **The `well-architected` permission set** (name pending, the warning at the top), applied from `russetleaf-infra/envs/org` and assigned to the operator in `russetleaf-security-tooling` only. Part 1 checks that it is there. Before the first run, its actions are compared with the AWS managed policy `WellArchitectedConsoleFullAccess`, since AWS warns that a policy narrower than the console's minimum "won't function as intended" ([identity-based policy examples](https://docs.aws.amazon.com/wellarchitected/latest/userguide/security_iam_id-based-policy-examples.html)); a missing action shows as an `AccessDeniedException` ([If something goes wrong](#if-something-goes-wrong)).
- **The design documents open** in a second browser tab, to answer from: the [Phase 1 design](../design.md), the [statement of applicability](../../security/controls-matrix.md), the [threat model](../../security/threat-model.md), the [runbook index](../../runbooks.md) and the [improvements list](../improvements.md).
- **About 6 to 10 hours** for the first review, over several sittings. The number of questions is an estimate (about 60 across six pillars), not checked against AWS's pages. The tool saves each answer, so a sitting can end at any question (Part 3).

## Part 1: Check the state

Read-only steps that confirm which account and permission set the review uses, and whether the workload already exists.

1. **Sign in to the AWS CLI:**

    ```bash
    aws sso login --sso-session russetleaf
    ```

    Expected: Firefox opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (no PIN), then approval on a screen that shows the client name beginning with `botocore-client-` (AWS does not document the approval button's label; it is the button that allows the request on that screen); the terminal then reports the sign-in (AWS's page shows no sample output; the line seen so far is `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`).

2. **Check the profile, its account and look for the workload.** No command prints an account ID:

    ```bash
    p=(--profile rl-security-readonly --region us-east-1)
    aws sts get-caller-identity "${p[@]}" --query Arn --output text |
      grep -o 'AWSReservedSSO_[a-z-]*'
    aws account get-account-information "${p[@]}" --query AccountName --output text
    aws wellarchitected list-workloads "${p[@]}" \
      --workload-name-prefix rl-org-platform-review \
      --query 'WorkloadSummaries[].[WorkloadName,ImprovementStatus]' --output text
    echo "check done"
    ```

    Expected: `AWSReservedSSO_read-only`, then `russetleaf-security-tooling` (the account's name; not yet confirmed that `ReadOnlyAccess` allows `account:GetAccountInformation`: if it is refused, check instead that `rl-security-readonly` is the Security Tooling profile in `~/.aws/config`, by its name and comment, without printing its account ID), then, at the first review, nothing until `check done`. At a yearly review, one line, `rl-org-platform-review` and its improvement status (tab-separated): skip Part 2 and go to Part 3. Any other account name means the profile is wrong: stop and fix the profile first. A workload with any other name that starts with `rl-org-platform-review` means a name was mistyped earlier: stop, and find out where it came from before going on.

3. **Check the permission set in the access portal:** open `https://russetleaf.awsapps.com/start` in Firefox (signed in by step 1), choose the **Accounts** tab, and select `russetleaf-security-tooling` to expand it.

    Expected: the account lists the project's permission sets for it, `admin`, `break-glass`, `read-only` and `well-architected` (name pending) (a fact of the project's configuration, not of AWS's documentation). If `well-architected` is missing, the change in `russetleaf-infra/envs/org` has not been applied: stop here, since `admin` is far broader than the review needs and the management account runs nothing ([ADR 1019](../adr/1019-aws-multi-account-sra.md)).

## Part 2: Define the workload

Done once, at the first review. AWS's page: [Defining a workload in AWS WA Tool](https://docs.aws.amazon.com/wellarchitected/latest/userguide/define-workload.html).

1. **Open the console in Security Tooling:** in the access portal's **Accounts** tab, under `russetleaf-security-tooling`, choose `well-architected` (name pending).

    Expected: the AWS Management Console opens (AWS documents only that the console opens, not in which Region). Check the Region selector in the navigation bar: if it does not show **United States (N. Virginia)**, choose that Region, since a workload belongs to the Region it is defined in. The account menu shows the role and the account; whether it shows the account's name or its ID is not documented, and an ID shown there is never copied anywhere.

2. **Start the definition:** open `https://console.aws.amazon.com/wellarchitected/`; on the first visit, in the **Define a workload** section, choose **Define workload**; otherwise, in the left navigation pane, choose **Workloads**, then **Define workload**.

    Expected: the first page of the definition, with the **Name** box first. The page's title and the step names in the definition's left panel are not documented; the labels named below are the ones AWS's page gives.

3. **Fill in the properties,** in the order the page shows them:

    - **Name:** `rl-org-platform-review` ([naming standard](../../standards/naming.md#aws)).
    - **Description:** `RussetLeaf Phase 1: russetleaf.dev on the on-premises Talos cluster, with its AWS Organization`.
    - **Review owner:** `platform operator` (a role, never a person's name or email address, since the field is printed in the report).
    - **Environment:** **Production**.
    - **Regions:** select **AWS Regions** and choose the two Regions the SCPs allow, one at a time: **US East (N. Virginia)**, then the Oregon Region (`us-west-2`; the label of its entry is not documented, so choose the entry that names Oregon or `us-west-2`); select **Non-AWS regions** too and enter `on-premises`.
    - **Account IDs:** leave empty (decision 2: no account ID in the report; the box also feeds Trusted Advisor, which stays off).
    - **Application:** leave empty.
    - **Architectural design:** `https://docs.russetleaf.dev/phase-1-russetleaf-dev/design/`. AWS's pages disagree on this box's label (the definition page says **Architectural design**, the tutorial **Architectural diagram**); use the box that asks for the design's address.
    - **Industry type** and **Industry:** leave empty.
    - **Trusted Advisor:** leave **Activate Trusted Advisor** unselected (the tutorial calls it **Activate Trusted Advisor Support**; the screen shows one of the two).
    - **Jira:** leave **Override account level settings** unselected.
    - **Pillar priority:** if the page offers a way to order the pillars, put **Security** first, then **Reliability**, **Operational Excellence**, **Cost Optimization**, **Performance Efficiency** and **Sustainability**. The console's control for it is not documented; step 6 checks the order, and the improvement plan lists items in this order.
    - **Tags:** choose **Add new tag** four times, and enter the **Key** and **Value** pairs `Project` `russetleaf`, `Site` `shared`, `Env` `shared` and `ManagedBy` `console` (the last three pending the naming decision in the warning at the top). These labels are documented only for **Manage tags** on an existing workload ([tagging](https://docs.aws.amazon.com/wellarchitected/latest/userguide/tagging.html)); if the definition page has no tag controls, add the tags after step 5, on the workload's **Manage tags** page.

    Then choose **Next**.

    Expected: the profile step (AWS's pages write it **Apply Profile** and **Apply profile**; the case is a screen check). If the page stays on the properties with a message under a box, correct that box and choose **Next** again.

4. **Skip the profile:** select no profile and choose **Next**.

    Expected: the lens step, with **AWS Well-Architected Framework** already selected under **Lens Catalog**.

5. **Keep the Framework lens alone and define the workload:** leave **AWS Well-Architected Framework** selected and select no other lens, then choose **Define workload**.

    Expected: the workload's details page, titled `rl-org-platform-review`, with a **Start reviewing** button. An `AccessDeniedException` message means the `well-architected` permission set lacks an action: see [If something goes wrong](#if-something-goes-wrong).

6. **Check the workload, its tags and its pillar order from the CLI:**

    ```bash
    p=(--profile rl-security-readonly --region us-east-1)
    arn="$(aws wellarchitected list-workloads "${p[@]}" \
      --workload-name-prefix rl-org-platform-review \
      --query 'WorkloadSummaries[0].WorkloadArn' --output text)"
    aws wellarchitected list-tags-for-resource "${p[@]}" \
      --workload-arn "${arn}" --query Tags --output json
    aws wellarchitected get-workload "${p[@]}" --workload-id "${arn##*/}" \
      --query 'Workload.[WorkloadName,ReviewOwner,Environment,length(AccountIds || `[]`)]' \
      --output text
    aws wellarchitected get-workload "${p[@]}" --workload-id "${arn##*/}" \
      --query 'Workload.PillarPriorities' --output text
    ```

    Expected: the four tags, `"Env": "shared"`, `"ManagedBy": "console"`, `"Project": "russetleaf"` and `"Site": "shared"` (the values of `Env`, `ManagedBy` and `Site` pending, the warning at the top), in the order the API returns them (not necessarily this one); then `rl-org-platform-review`, `platform operator`, `PRODUCTION` and `0` on one line, separated by tabs (no account ID recorded); then the pillar identifiers with `security` first. If `security` is not first, edit the workload (**Workloads**, select it, **Edit**, then **Save**) and set the order there; the control is not documented.

## Part 3: Answer the questions, the security pillar first

AWS's page: [Tutorial: Document an AWS Well-Architected Tool workload](https://docs.aws.amazon.com/wellarchitected/latest/userguide/tutorial.html), step 2. The pillars are answered in this order, which is the order of priority for the project: **Security**, **Reliability**, **Operational Excellence**, **Cost Optimization**, **Performance Efficiency** and **Sustainability**.

1. **Start the review:** on the workload's details page, choose **Start reviewing** (at a yearly review, or after a pause, **Continue reviewing**).

    Expected: the first question of the review, with its best practices as check boxes, the question list in the left panel, and a **Notes** box.

2. **Go to the Security pillar:** in the left panel, under the Security pillar, choose its first question, `SEC 1`.

    Expected: the question `SEC 1` with its best practices.

3. **Answer each question** from the design documents, never from memory:

    - Select each best practice the project follows as built (or, at a yearly review, as running), not as planned; a practice planned in a later step is left unselected, and the step is named in **Notes**.
    - For the details of a best practice, choose **Info** and read the panel on the right.
    - A best practice that does not apply: choose the button labeled `Mark best practice(s) that don't apply to this workload` (AWS's exact label, shown here as code) and select the practice. AWS makes the reason optional; the project's rule is to select a reason and write why in the details box, so the report shows it.
    - A question that does not apply, or one where the project follows none of the practices: choose **Question does not apply to this workload** or **None of these**, and write the reason in **Notes**, as AWS's tutorial asks.
    - In **Notes**, name the document or ADR the answer rests on (such as `statement of applicability; design, Organization-wide guardrails`), and nothing private (the warning at the top of this guide).

    Then choose **Next**. After the last Security question, go on with the first Reliability question (`REL 1`) from the left panel, and so on in the order above.

    Expected: each **Next** shows the next question in the pillar. To stop, choose **Save and exit**; to resume, choose **Workloads** in the left navigation pane, select `rl-org-platform-review`, then **Continue reviewing**, and go to the first unanswered question in the left panel.

4. **Check that every question is answered and count the risks:**

    ```bash
    p=(--profile rl-security-readonly --region us-east-1)
    id="$(aws wellarchitected list-workloads "${p[@]}" \
      --workload-name-prefix rl-org-platform-review \
      --query 'WorkloadSummaries[0].WorkloadId' --output text)"
    aws wellarchitected get-lens-review "${p[@]}" --workload-id "${id}" \
      --lens-alias wellarchitected \
      --query 'LensReview.PillarReviewSummaries[].[PillarName,RiskCounts.UNANSWERED || `0`,RiskCounts.HIGH || `0`,RiskCounts.MEDIUM || `0`,RiskCounts.NONE || `0`,RiskCounts.NOT_APPLICABLE || `0`]' \
      --output text
    ```

    Expected: six lines, one per pillar, tab-separated: the pillar's name, `0` unanswered questions, then its counts of high-risk, medium-risk, no-risk and not-applicable questions (the summary's table in Part 6 takes these counts; its **Questions** column is their sum). A pillar with unanswered questions goes back to step 3.

## Part 4: Save the milestone before any fix

A milestone records the workload's state and cannot be changed later: "After a milestone is saved, you cannot change the workload data that was recorded", and AWS documents no way to delete a single milestone, only that "When you delete a workload, its associated milestones are also deleted" ([Saving a milestone](https://docs.aws.amazon.com/wellarchitected/latest/userguide/milestones-save.html)). Text saved in a milestone can therefore be removed only by deleting the whole workload.

1. **Check the workload for private text first:** read every field of the workload's **Properties** tab and every question's **Notes** (the left panel, question by question) for an account ID, an IP address, an email address or a person's name.

    Expected: none found. Anything found is removed first ([If something goes wrong](#if-something-goes-wrong)), and this step is repeated.

2. **Save it:** on the workload's details page, in the **Workload overview** section, choose **Save milestone**; in the **Milestone name** box, enter `<YYYY-MM-DD>-before-fixes` (name pending, the warning at the top), with the review's date (such as `2027-01-19-before-fixes`), and choose **Save**.

    Expected: the milestone appears on the workload's **Milestones** tab.

## Part 5: Read the improvement plan and the report

AWS's pages: the tutorial's step 3, and [Generate a workload report in AWS Well-Architected Tool](https://docs.aws.amazon.com/wellarchitected/latest/userguide/workloads-report.html).

1. **Open the improvement plan:** on the workload's **Overview** tab, in the **Lenses** section, choose **AWS Well-Architected Framework**, then the **Improvement plan** tab.

    Expected: the **Improvement plan overview** with the counts of high and medium risks, and under **Improvement items** the questions with risks, high risks first; expanding **Recommended improvement items** lists the missing best practices, each linked to AWS's guidance.

2. **Set the improvement status:** choose the workload's name in the breadcrumbs at the top of the page, then the **Properties** tab; in the **Workload status** section, choose **Not Started** in the improvement status list.

    Expected: the status shows **Not Started**. The tutorial does not say whether the list saves at once or needs a button; if a **Save** button appears, choose it.

3. **Generate the report:** in the left navigation pane, choose **Workloads**, select `rl-org-platform-review` and choose **View details**; select the **AWS Well-Architected Framework** lens and choose **Generate report**, then download it.

    Expected: a PDF in `~/Downloads/`. AWS documents its contents: "The report contains your responses to the workload questions, your notes, and the current number of high and medium risks identified", with each question's improvement plan where risks were found. Whether it also prints the workload's properties (the review owner, the Regions, any account IDs) is not documented. Keep it outside the repository (decision 2A), and never attach it to an issue or a pull request. Where it is kept once the summary is written is pending the operator ([step 9.2 spec](../../specs/phase-1/9.2-documentation.md#decisions), decision 7).

## Part 6: Write the summary

The summary is the only part of the review in the repository: `docs/reviews/well-architected-<YYYY-MM-DD>.md` ([naming standard](../../standards/naming.md)), dated with the milestone of Part 4.

1. **Create the file on a branch,** in the `russetleaf-docs` clone. `git pull` goes over SSH and asks for a touch of the primary YubiKey (no PIN, no password):

    ```bash
    cd ~/GitHub/russetleaf-docs
    git switch main && git pull --ff-only
    git switch -c 9.2-well-architected-review
    vim docs/reviews/well-architected-<YYYY-MM-DD>.md
    ```

    Write it from this outline, and save with `:wq`:

    ```markdown
    # Well-Architected review, <Month D, YYYY>

    The project's review against the AWS Well-Architected Framework lens, in the AWS Well-Architected Tool (workload `rl-org-platform-review`, milestone `<YYYY-MM-DD>-before-fixes`), done with the [Well-Architected review setup guide](../phase-1-russetleaf-dev/setup/well-architected-review.md). The PDF report is kept outside the repository.

    ## Risks by pillar

    | Pillar | Questions | High | Medium | None | Not applicable |
    |---|---|---|---|---|---|
    | Security | | | | | |
    | Reliability | | | | | |
    | Operational Excellence | | | | | |
    | Cost Optimization | | | | | |
    | Performance Efficiency | | | | | |
    | Sustainability | | | | | |

    ## High-risk items

    | Question | Best practices missing | Outcome |
    |---|---|---|
    | `SEC <n>`: <question> | <practices> | Fixed in <pull request link>, or improvement `I1-<n>`, or the risk-register entry approved by the operator |

    ## Medium-risk items

    <!-- Each with its outcome, as above, or "recorded for the next review". -->

    ## Compared with the last review

    <!-- From the second review: the risk counts against the last milestone. -->
    ```

    Expected: `Switched to branch 'main'`, the pull, `Switched to a new branch '9.2-well-architected-review'`, then the file saved. Part 3, step 4 gives the counts by pillar; the improvement plan of Part 5 gives the items.

2. **Check the summary for private details** before committing, since the checks read only text that looks like a secret:

    ```bash
    grep -nE '[0-9]{12}|@|([0-9]{1,3}\.){3}[0-9]{1,3}' \
      docs/reviews/well-architected-<YYYY-MM-DD>.md || echo "nothing found"
    ```

    Expected: `nothing found`; any line printed is checked, and the value replaced with the project's own name for it.

3. **Commit, push and open the pull request.** `git commit` signs with the Git signing key through `ssh-agent`: if the key is not unlocked in this desktop session, run `ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing` first, in its own block, and enter the key's passphrase from the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key` ([workstation YubiKey setup guide](workstation-yubikey.md)). `git push` asks for a touch of the primary YubiKey (no PIN, no password). The pull request's body is written from the repo's template:

    ```bash
    git add docs/reviews/well-architected-<YYYY-MM-DD>.md
    git commit -m "Well-Architected review, <YYYY-MM-DD>: the summary"
    git push -u origin 9.2-well-architected-review
    body="$(mktemp)"
    cp .github/pull_request_template.md "${body}"
    vim "${body}"
    gh pr create --title "$(git log -1 --format=%s)" --body-file "${body}"
    rm -f "${body}"
    gh pr checks --watch
    ```

    Expected: the commit's one-line summary, the push's `branch '9.2-well-architected-review' set up to track 'origin/9.2-well-architected-review'`, the pull request's address, then every check passing. Merge it with `gh pr merge --squash` once they pass, then `git switch main && git pull --ff-only` (a touch).

## Part 7: Fix or record the high-risk items

Every high-risk item ends with one of three outcomes, recorded in the summary's **Outcome** column:

- **Fixed:** the change made through a pull request, and the question's answer updated (step 1).
- **Recorded:** a row in the [improvements list](../improvements.md), with its **Kind** and, for **Deferred**, its **Due** step.
- **Accepted:** accepting a high risk is a departure from an AWS guide, so it goes to the operator as a decision first, with the guide's text, and only after the operator's answer into the [risk register](../../security/risk-register.md).

1. **Update the answers of fixed items:** on the improvement plan (Part 5, step 1), choose the question, select the best practices now followed, add the pull request to **Notes**, and choose **Save and exit**.

    Expected: the improvement plan's high-risk count drops by one for each fixed question.

2. **Save the second milestone and set the status,** once every high-risk item has its outcome: check the workload for private text (Part 4, step 1), save a milestone named `<YYYY-MM-DD>-after-fixes` (name pending), as in Part 4, with the date the last item closed; then, on the **Properties** tab, in the **Workload status** section, choose **In Progress** if recorded items remain open, **Risk Acknowledged** if the only remaining items are risks the operator accepted, or **Complete** if every item is fixed. As in Part 5, if a **Save** button appears, choose it.

    Expected: two milestones on the **Milestones** tab, the chosen status shown, and the summary's table showing an outcome for every high-risk item.

## The yearly review

The review is repeated every year with the same workload, so each year's milestones sit beside the last ones: Part 1, then Part 3 (going through every question again, since the platform has changed, with **Continue reviewing** and the left panel), then Parts 4 to 7, with a new summary file. The summary's **Compared with the last review** section compares the risk counts with the last `-before-fixes` milestone, read on the **Milestones** tab.

## Checks

These match the plan's [step 9.2](../plan.md#step-92-documentation-and-polish) test and the spec's acceptance criteria:

- [ ] `aws wellarchitected list-workloads --profile rl-security-readonly --region us-east-1 --workload-name-prefix rl-org-platform-review` lists one workload, with no account IDs recorded (Part 2, step 6).
- [ ] Every pillar has `0` unanswered questions (Part 3, step 4).
- [ ] `aws wellarchitected list-milestones --profile rl-security-readonly --region us-east-1 --workload-id <workload-id> --query 'MilestoneSummaries[].MilestoneName'` lists `<YYYY-MM-DD>-before-fixes`, and `<YYYY-MM-DD>-after-fixes` once Part 7 is done.
- [ ] `docs/reviews/well-architected-<YYYY-MM-DD>.md` exists, and each high-risk item in it has a fix, an improvement row or an operator-approved risk-register entry.
- [ ] No PDF of the report is in any repository: `git ls-files '*.pdf'` prints nothing in `russetleaf-docs`.

## If something goes wrong

- **`AccessDeniedException` when defining the workload, answering a question or saving a milestone:** the `well-architected` permission set lacks an action the console calls. AWS's guide says full access "is required to define workloads, delete workloads, view workloads, and update workloads" ([identity-based policy examples](https://docs.aws.amazon.com/wellarchitected/latest/userguide/security_iam_id-based-policy-examples.html)); the fallback decided for this case is `wellarchitected:*` alone, without the managed policy's Organizations and IAM actions (decision 1A), changed in `russetleaf-infra/envs/org` through a pull request. Never use `admin` for the review instead.
- **The workload is not in the list:** workloads belong to a Region; check that the Region selector shows **United States (N. Virginia)**.
- **The name is refused as a duplicate:** the workload already exists (names are compared without spaces and case); go back to Part 1, step 2.
- **Something private was typed into the workload:** edit the field or the note at once (**Workloads**, select the workload, **Edit**, then **Save**; or the question's **Notes**), and do not generate a report until it is gone. If a milestone was already saved with it, the milestone keeps it, and AWS documents no way to delete a single milestone: only deleting the whole workload removes it. Bring that choice to the operator, and record the outcome in the decision log.

## References

- AWS: ["Defining a workload in AWS WA Tool"](https://docs.aws.amazon.com/wellarchitected/latest/userguide/define-workload.html), checked 2026-12-28
- AWS: ["Edit a workload in AWS Well-Architected Tool"](https://docs.aws.amazon.com/wellarchitected/latest/userguide/workloads-edit.html), checked 2026-12-28
- AWS: ["Generate a workload report in AWS Well-Architected Tool"](https://docs.aws.amazon.com/wellarchitected/latest/userguide/workloads-report.html), checked 2026-12-28
- AWS: ["Saving a milestone"](https://docs.aws.amazon.com/wellarchitected/latest/userguide/milestones-save.html), checked 2026-12-28
- AWS: ["Tagging your AWS WA Tool resources"](https://docs.aws.amazon.com/wellarchitected/latest/userguide/tagging.html), checked 2026-12-28
- AWS: ["Tutorial: Document an AWS Well-Architected Tool workload"](https://docs.aws.amazon.com/wellarchitected/latest/userguide/tutorial.html), checked 2026-12-28
- AWS: ["Well-Architected Tool, identity-based policy examples"](https://docs.aws.amazon.com/wellarchitected/latest/userguide/security_iam_id-based-policy-examples.html), checked 2026-12-28
- AWS: ["ReadOnlyAccess"](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/ReadOnlyAccess.html) (AWS managed policy reference), checked 2026-12-28
- AWS: ["Signing in to the AWS access portal"](https://docs.aws.amazon.com/singlesignon/latest/userguide/howtosigninprocedure.html), checked 2026-12-28
- AWS CLI: ["get-lens-review"](https://docs.aws.amazon.com/cli/latest/reference/wellarchitected/get-lens-review.html), checked 2026-12-28
- AWS CLI: ["get-workload"](https://docs.aws.amazon.com/cli/latest/reference/wellarchitected/get-workload.html), checked 2026-12-28
- AWS CLI: ["list-milestones"](https://docs.aws.amazon.com/cli/latest/reference/wellarchitected/list-milestones.html), checked 2026-12-28
- AWS CLI: ["list-workloads"](https://docs.aws.amazon.com/cli/latest/reference/wellarchitected/list-workloads.html), checked 2026-12-28
