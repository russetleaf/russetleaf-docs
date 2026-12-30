# ADR 1063: Change management through pull requests, with standard, normal and emergency changes

- **Status:** Accepted
- **Date:** 2026-12-01
- **Applies to:** both
- **Phase:** 1 (step 1.1 for the pull request templates and the `change` label; every change to production from then on). Phase 3 applies the same rule to aws.russetleaf.dev.

> **Update (step 1.2, 2026-12-01):** PeopleCert, which owns ITIL, now offers **ITIL (Version 5)** ("The new ITIL is here!") alongside ITIL 4, with a bridge course from ITIL 4. Its certification page gives no retirement date for ITIL 4 and still offers the ITIL 4 Change Enablement practice, so this ADR's ITIL 4 change types stay as they are. The **problem** paragraph below adds the problem management of ITIL, with the `problem` label. ITIL Version 5's practice material is checked at the yearly self-assessment, and the references are updated if it renames or changes change enablement.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** until on-demand staging exists (Phase 1 step 5.6), the rehearsal for a medium-risk application change is the ci kind test of step 5.4, named in the pull request's **Change** section ([step 5.3 spec](../../specs/phase-1/5.3-image-promotion.md#decisions), decision 3; [decision log](../plan.md#decision-log)); from step 5.6 on, staging is the rehearsal as below.

> **Update (step 9.2, 2026-12-27):** the project cites only what it has read, and the *ITIL 4 Change Enablement Practice Guide* and ISO/IEC 27001:2022 are sold, not free to read. This ADR's ITIL and ISO terms come from the public pages in its [references](#references), not from the full paid texts: the ITIL change types and change authority from AWS's *Change enablement in the cloud* guide and ITSM.tools' summary, and the wording of control 8.32 from HT Black's summary, which quotes the standard. ISO's own catalog page for ISO/IEC 27001 refused automated reading when checked, so it is not cited.

> **Update ([decision log](../plan.md#decision-log), 2026-12-28):** the emergency row's outside-GitOps clause now says a SEV1 only, matching [ADR 1046](1046-incident-response-and-runbook-index.md), which this ADR already said applies unchanged outside GitOps; the row had read as allowing a SEV2 too (the operator's answer C to [step 6.1](../../specs/phase-1/6.1-kyverno.md)'s decision 13, which found the two ADRs disagreeing).

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** from Phase 1 step 8.2, an emergency change made through Git is also marked by the **`emergency` label** on its pull request, alongside **emergency** on the **Type** line of its **Change** section, which is free text: the DORA metrics workflow counts the labeled pull requests, and those that link an incident thread, in the deployment rework rate ([ADR 1021](1021-slos-and-error-budgets.md)). The monthly review of changes looks at DORA's **change fail rate**, its current name for what this ADR called the change failure rate ([DORA's software delivery performance metrics](https://dora.dev/guides/dora-metrics/)).

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** the standard change catalog listed patch updates of platform charts with those of GitHub Actions and the `.mise.toml` tools, but the shared Renovate preset auto-merges only the last two, and a platform chart's patch can touch Cilium or Argo CD, which this ADR rates high risk. Platform chart patches are normal changes, merged by the operator; the catalog row is corrected.

> **Update ([decision log](../plan.md#decision-log), 2026-12-30):** the operator answered D to decision brief 259 ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 1): background coding agents are to open and merge pull requests as a GitHub App of their own, never through the operator's sign-in, and a required check `merge-gate` in each repository is to refuse a production change's merge until the operator's approving review covers the pull request's head commit, with no bypass for the App. Once applied, the normal change's change authority (the operator's merge) is enforced by GitHub for agents' pull requests, rather than by the agents' instructions and the guard hook alone, and the separation of duties below gains a separation between the operator and the agents, though still not a second person. The operator's own pull requests pass through the check itself, not a bypass: the spec's decision 8, answered A on 2026-12-30, keeps the required checks with no bypass list. Until the gate is applied, this ADR stands as written.

> **Update ([decision log](../plan.md#decision-log), 2026-12-30):** the operator answered A to the [agent merge gate spec](../../specs/phase-1/agent-merge-gate.md)'s decision 6: once the gate is applied, a production change is also identified by the merge gate's path lists, one per repository at `.github/merge-gate-paths.txt`, which the required check `merge-gate` reads from the base branch, never from the pull request. A pull request is production when any changed file matches its repository's list or its **Change** section is filled; the body can only add, never make a matching pull request non-production. The lists are kept in step with [What counts as a production change](#what-counts-as-a-production-change) below, which stays the definition: a change to that section changes the lists in the same pull request, and the monthly review of changes checks the two against each other.

## Context

Changes are the most common cause of outages and security regressions in a working system, which is why the main frameworks the project follows all require a defined change process:

- **ITIL 4** treats it as the **change enablement** practice. Its purpose, as AWS summarizes the ITIL 4 practice guide, is "to maximize the number of successful service and product changes by properly assessing risks". ITIL 4 sorts changes into **standard** (low risk, pre-authorized, following a known procedure), **normal** (assessed and authorized before they are made) and **emergency** (urgent, made at once to prevent or resolve a major incident). The **change authority** that approves each kind is set by its risk, instead of one board approving everything.
- **ISO/IEC 27001:2022** has Annex A control **8.32, Change management**: "Changes to information processing facilities and information systems should be subject to change management procedures", as HT Black quotes it.
- **The AICPA's 2017 Trust Services Criteria** (the SOC 2 criteria) has **CC8.1**, covering how changes to infrastructure, data, software and procedures are authorized, designed, documented, tested, approved and implemented.
- **NIST SP 800-53 Rev. 5** has **CM-3, Configuration Change Control**: define which changes are controlled, review and approve them with security and privacy impact in mind, document the decisions, implement them, keep the records, and monitor and review the activity. **CM-3(2)** adds testing, validating and documenting changes before they are finished. **CM-4, Impact Analyses**, requires the security and privacy impact to be analyzed before implementation, with **CM-4(1)**, separate test environments. **CM-5, Access Restrictions for Change**, requires enforced limits on who and what can make changes.

These frameworks say what a change process must achieve, not that it needs a change advisory board (CAB) or a ticket separate from the code. DORA's research, carried out with Google Cloud, found that "change approvals are best implemented through peer review during the development process". It found "no evidence" that a more formal external review process lowered change failure rates. It also found that such processes slow delivery, which leads to larger and riskier releases.

The project already makes most production changes this way. Every change to the cluster, the AWS accounts, Cloudflare and the applications is a pull request, with required checks and a squash merge. A direct push to `main` is refused, and Argo CD and OpenTofu apply only what is merged. Images go through ci tests and staging before production ([ADR 1029](1029-on-demand-staging.md)), updates follow [ADR 1011](1011-update-strategy.md), and rollbacks follow [ADR 1016](1016-rollback-strategy.md). Emergency changes outside GitOps have their own narrow rule in [ADR 1046](1046-incident-response-and-runbook-index.md). What was missing is a written process that ties these together: which changes count, how risk is judged, what a change must show before it is approved, and how changes are reviewed afterwards. Without that, the controls exist but cannot be shown to meet 8.32, CC8.1 or CM-3. The project also has one operator, so the usual separation between the person who writes a change and the person who approves it is not available, and has to be compensated for.

## Decision

**The pull request is the request for change.** One record holds the reason, the risk, the test evidence, the approval (the merge), the implementation (Argo CD or OpenTofu applying the merged commit) and the verification. A separate change ticket or board is not used.

### What counts as a production change

Production is everything russetleaf.dev runs on and the controls that protect it:

- the cluster and its nodes;
- the router and the server network;
- the AWS accounts;
- Cloudflare;
- the Google Workspace settings;
- the GitHub organization and GitLab group;
- the CI workflows and the shared configuration in `russetleaf-docs` (the reusable workflows, the Renovate preset, the shared scripts);
- the secrets these use.

Changes to the documentation alone, to tests alone, or to local and ci clusters are not production changes. They still go through pull requests.

### Change types

| Type | What it is | Change authority | Record |
|---|---|---|---|
| **Standard** | A low-risk change made by a proven procedure in the catalog below; pre-authorized | The procedure itself: automation or a runbook, once its checks pass | The pull request or the automation's run, plus the runbook's own record where it keeps one |
| **Normal** | Every production change that is not standard or emergency | The operator, by merging once the required checks pass and the pull request's **Change** section is complete | The pull request |
| **Emergency** | A change needed at once to end or contain a SEV1 or SEV2 incident ([ADR 1046](1046-incident-response-and-runbook-index.md)) | The operator, as the incident's responder | The pull request and the incident thread; outside GitOps (a SEV1 only, under [ADR 1046](1046-incident-response-and-runbook-index.md)'s rule), the thread, then a pull request within 24 hours |

**The standard change catalog.** A change type joins the catalog only by a normal change to this list, once its procedure exists in code or a runbook and has run as a normal change at least three times without failing or being rolled back:

| Standard change | Procedure |
|---|---|
| Patch updates of GitHub Actions and the `.mise.toml` tools that Renovate merges once the required checks pass, three days after their release | [ADR 1011](1011-update-strategy.md); the Renovate preset in `russetleaf-docs` |
| Image promotions to production through the promotion pipeline, once ci, staging and the promotion gates pass | Step 5.7's `promote-to-prod` workflow |
| Scheduled rotations of machine credentials | [ADR 1061](1061-credential-rotation.md); the credential inventory's runbook (step 4.2) |

### What a normal change shows before it is merged

Each item goes in the **Change** section of the pull request's body. Every repo's pull request template has the section; in `russetleaf-docs`, it applies to pull requests that change the workflows, the Renovate preset or the shared scripts.

- **Type and risk:** **low** (no visible effect on the site or its security controls if it fails, and an easy rollback), **medium** (a visible effect on the site or one environment if it fails, with a tested rollback) or **high**. A change is high risk if:
    - it can take the site down or lose data;
    - it changes a security control: identity and access, network or admission policy, branch rules, the Actions policy, encryption or logging;
    - it touches Talos, etcd, Cilium, Argo CD, storage or the databases;
    - or it cannot be undone (a deletion, a data migration, destroying a key).
- **Impact:** what could break, and the change's effect on security and privacy, as CM-4 requires.
- **Tested:** the required checks for every change. For medium- and high-risk changes, also the rehearsal: staging for the applications; a local Talos-in-Docker or kind cluster for Talos, Kubernetes and the platform components.
- **Rollback:** how the change is undone and about how long that takes. A change that cannot be undone takes a backup or snapshot first and names it.
- **Window:** high-risk changes are made in a maintenance window, in New York time ([ADR 1062](1062-time-zones.md)). The monthly window is the **first Saturday of each month, 09:00–13:00**, announced by the desktop reminder `rl-reminder-maintenance-window` at 08:00; a high-risk change that cannot wait for it gets a one-time window, set with the operator and written in its pull request (decision log, 2026-12-27). The operator must be free to watch the result for at least two hours afterwards. Low- and medium-risk changes are made when the operator can watch them apply.
- **Verified:** what showed the change worked, such as Argo CD `Synced` and `Healthy`, quiet alerts and the site's checks. This is added as a comment after the merge. A change that fails verification is rolled back, and the comment says so.

**Changes made by hand.** This covers console settings, the router, and anything else not yet in code; the GitHub organization's settings, for example, stay by hand until step 2.4. The record is the pull request that updates the setup guide or runbook describing the setting. It is opened before the change and merged once the change is verified. A change by hand that changes no document, such as an action in a console, gets an issue in `russetleaf-docs` with the `change` label and the same fields. The issue is closed once the change is verified.

**Problems.** A cause that recurs, behind more than one incident or failed change, is a **problem**, the project's own narrower rule, based on the problem of ITIL (a cause or potential cause of one or more incidents): it gets an issue with the `problem` label in the repo where its fix belongs ([GitHub organization setup guide](../setup/github-organization.md#part-11-the-change-and-problem-labels)), linking the incidents and changes it caused. Open problems are reviewed monthly with the month's changes, and each one's fix is decided there.

**Emergency changes.** Through Git, they follow the normal path, shortened: the pull request links the incident thread, can skip the window and the rehearsal, and still needs the required checks, which no one can bypass. Outside GitOps, they follow [ADR 1046](1046-incident-response-and-runbook-index.md)'s rule unchanged, which allows them only in a SEV1; a SEV2 goes through Git, or is raised to a SEV1 first. Both are reviewed in the incident's postmortem.

**Unauthorized changes are detected and reversed:**

- Argo CD's self-heal and its alerts for resources created or changed outside Git ([ADR 1046](1046-incident-response-and-runbook-index.md)).
- The weekly OpenTofu drift check for the AWS and Cloudflare resources.
- From step 2.4, the same drift check for the GitHub organization's settings.

**Review.** In the monthly maintenance window, the operator reviews the month's production changes that failed, were rolled back or were made as emergencies, and records what changes as a result in the decision log. From step 8.2, the change fail rate and the deployment rework rate from the DORA metrics workflow are part of that review.

**Records** are kept for the life of the repos: the pull requests and Git history on GitHub, with the history mirrored to GitLab, and the incident threads in Slack.

**Separation of duties.** The project has one operator, so no second person approves changes. The controls that make up for it:

- each repo's `main` ruleset, which has no bypass list: no one, organization owners included, can push to `main` directly or merge without the required checks passing. An owner can still change the ruleset, and GitHub's audit log records any change;
- ci and staging gates for the applications;
- drift detection;
- the monthly review.

In Phase 1 most changes are written with Claude and reviewed by the operator before merging. That is a review, but not an independent approval.

## Alternatives considered

- **A separate request for change (RFC) ticket and a change advisory board (CAB),** in the style of earlier ITIL versions: a ticket in a service-management tool for each change, approved at a regular board meeting. This is common in large organizations with separate development and operations teams. Here it would repeat what the pull request already records. It would delay every change until the next meeting. With one operator, the board would be the same person who wrote the change. DORA's research found such boards slow delivery without lowering change failure rates.
- **Pull requests with no written change process,** as before this decision. Every change was already reviewed and recorded. But nothing defined which changes need a rehearsal, a rollback plan or a window, and how risk was judged and changes reviewed was left to memory. Nothing could show that the 8.32, CC8.1 and CM-3 requirements are met.
- **A service-management product** (for example, ServiceNow or Jira Service Management) for change records: a full change workflow, but at a cost, not open source ([ADR 1053](1053-open-source-tools-by-default.md)), and a second record kept beside the pull request.

## Consequences

- Each production change carries its risk, test evidence, rollback plan and verification in the record that already approves and applies it, so the evidence for 8.32, CC8.1 and CM-3 is the Git history.
- Pull requests take a few more minutes to write. Low-risk changes need only a line per item, and standard changes need nothing beyond their procedure.
- High-risk changes wait for a maintenance window and need a rehearsal first, which slows platform and Talos work but matches what [ADR 1011](1011-update-strategy.md) already asks of upgrades.
- Changes by hand need a document update or a `change` issue, which keeps the setup guides current with the real settings.
- The standard change catalog grows only from proven procedures, so automation earns its pre-authorization.
- With one operator, approval is self-approval; the compensating controls above are the project's answer, and an auditor would note it.

## When to revisit

- A second person starts making changes: require an approving review from someone other than the author for normal changes (GitHub's branch rules support this), and for emergency changes afterwards.
- The project takes on customers or contracts that require a SOC 2 or ISO/IEC 27001 audit: check the process against the auditor's expectations, including the separation of duties.
- The change fail rate stays high in the monthly reviews: tighten the risk criteria or require rehearsals for medium-risk changes.

## Open items

- Step 5.7: the promotion pipeline exists, so its catalog entry applies from then on.
- Step 7.14: `docs/runbooks/emergency-change.md` links this ADR for emergency changes through Git.
- Step 8.2: the change fail rate and the deployment rework rate join the monthly review, and the `emergency` label is created in every repo and named in the pull request templates.
- Step 8.5: the control matrix maps ISO/IEC 27001:2022 8.32, SOC 2 CC8.1 and NIST CM-3, CM-4 and CM-5 to this ADR.

## References

- AICPA & CIMA: ["2017 Trust Services Criteria (With Revised Points of Focus – 2022)"](https://www.aicpa-cima.com/resources/download/2017-trust-services-criteria-with-revised-points-of-focus-2022) (criterion CC8.1; the document needs a free account), checked 2026-12-01
- AWS: ["Change enablement in ITIL®4"](https://docs.aws.amazon.com/wellarchitected/latest/change-enablement-in-the-cloud/change-enablement-in-itil4.html) (the practice's purpose, quoting the ITIL 4 practice guide), checked 2026-12-27
- AWS: ["Change enablement in the cloud"](https://docs.aws.amazon.com/wellarchitected/latest/change-enablement-in-the-cloud/change-enablement-cloud.html) (the ITIL standard change: documented and proven, pre-authorized, usually low risk; change models), checked 2026-12-27
- DORA: ["DORA's software delivery performance metrics"](https://dora.dev/guides/dora-metrics/) (the change fail rate and the deployment rework rate), checked 2026-12-27
- DORA: ["Streamlining change approval"](https://dora.dev/capabilities/streamlining-change-approval/), checked 2026-12-01
- HT Black: ["ISO 27001 Change Management Explained | Annex A 8.32"](https://hightable.io/iso27001-annex-a-8-32-change-management) (by Stuart Barker; quotes the wording of ISO/IEC 27001:2022 Annex A control 8.32), checked 2026-12-27
- ITSM.tools: ["Change Enablement in ITIL 4: Definition, Practice & Best Approaches"](https://itsm.tools/change-enablement/) (by Sophie Danby; ITIL 4's standard, normal and emergency changes, and change authority assigned by risk), checked 2026-12-27
- NIST: ["Security and Privacy Controls for Information Systems and Organizations (SP 800-53 Rev. 5)"](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) (controls CM-3, CM-3(2), CM-4, CM-4(1) and CM-5), checked 2026-12-01
- NIST: ["Guide for Security-Focused Configuration Management of Information Systems (SP 800-128)"](https://csrc.nist.gov/pubs/sp/800/128/upd1/final), checked 2026-12-01
- PeopleCert: ["ITIL certifications"](https://www.peoplecert.org/browse-certifications/it-governance-and-service-management/ITIL-1) (ITIL Version 5 and ITIL 4 offered together), checked 2026-12-01; rechecked 2026-12-29 in a review of this ADR's sources: ITIL (Version 5) is released and offered, so the yearly self-assessment named in the Update of step 1.2 reads its change enablement material
