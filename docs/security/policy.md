# Security policy

The rules that protect RussetLeaf's systems and the information in them, and who is responsible for what. The [ADRs](../overview.md#architecture-decision-records) record how each rule is implemented and why; this policy states the rules in one place, as ISO/IEC 27001:2022 Annex A control 5.1 and the NIST Cybersecurity Framework 2.0's Policy category (GV.PO) expect. It is part of the security governance set up in [Phase 1 step 1.2](../phase-1-russetleaf-dev/plan.md#step-12-security-and-risk-governance), with the [risk register](risk-register.md), the [statement of applicability](controls-matrix.md), the [threat model](threat-model.md), the [supplier register](suppliers.md) and the [cryptography inventory](cryptography.md).

- **Owner:** the operator, who approves this policy and every change to it.
- **Review:** yearly, and after a significant change to the system, an incident, or a finding of the yearly self-assessment.

## Scope

- **russetleaf.dev:** the on-premises cluster and its nodes, the server network and router, and the services the site uses.
- **The project's accounts:** AWS, Cloudflare, Google Workspace, GitHub, GitLab, Slack, Bitwarden and the outside monitoring services ([supplier register](suppliers.md)).
- **The workstation** `rl-onprem-ws01`, and the security keys and the break-glass kit.
- **The code, documents and data** in the project's repositories, password manager and storage.
- **aws.russetleaf.dev,** from Phase 3, under the same rules.

## Principles

- **Defense in depth** at every trust boundary in the [threat model](threat-model.md), so an attack that gets past one control meets another ([ADR 1032](../phase-1-russetleaf-dev/adr/1032-defense-in-depth.md)).
- **Least privilege:** every person, workload and tool gets only the access it needs, for as long as it needs it ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md)).
- **Phishing-resistant sign-in:** security keys wherever a service supports them, and a second factor on every account ([account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md)).
- **Everything as code and through review:** every change to production is a pull request that passes the required checks ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)).
- **Secrets never in Git, chat or logs:** they live in Bitwarden or AWS Secrets Manager ([ADR 1050](../phase-1-russetleaf-dev/adr/1050-secrets-manager-and-external-secrets.md)), and machine credentials are rotated on a schedule ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md)).
- **Verified software:** images and tools are pinned, signed or checked against their published checksums ([ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md)), and open source by default ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)).
- **Cryptography is inventoried and kept current:** symmetric encryption at rest; post-quantum or hybrid key exchange wherever a tool offers it; every use of cryptography in the [cryptography inventory](cryptography.md), with its plan for the move to post-quantum algorithms (NIST IR 8547).
- **Risks are assessed and treated, not ignored:** every known risk is in the [risk register](risk-register.md) with its treatment.

## Roles and responsibilities

| Role | Who | Responsible for |
|---|---|---|
| Owner and operator | The operator | Every system and account; approving changes, this policy, accepted risks and exceptions; all work on hardware and accounts |
| Supervised AI assistant | Claude, through Claude Code | Writing code and documents as the operator directs, within Claude Code's permission settings; never holding secrets or signing in to accounts ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)) |
| Subagents | The `rl-agent-verifier` and `rl-agent-prep` agents | Checking procedures against vendors' documentation; preparing work in an isolated worktree for review ([`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md)) |

With one operator, no second person approves changes; the compensating controls are in [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md).

## Acceptable use

- The project's accounts are used only for the project, and the operator's personal accounts never hold project data or credentials, except the four accounts shared with the operator's personal use, kept in the `Shared accounts` collection ([account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md)).
- A security key or the project's password manager is used for every sign-in; passwords are not reused, written down outside the break-glass kit, or shared.
- No secret, credential, personal data of others or private detail is pasted into an AI tool, a chat, an issue or a public repository.
- Claude Code (Anthropic), the coding agent, is the one AI tool that Internal information may pass through, and only under this recorded configuration (decision 1 under [Decisions](#decisions), answered A on 2027-01-01):
    - **The account:** the operator's Anthropic account is on the Ultra plan, a consumer plan, so its model-improvement setting at [`claude.ai/settings/data-privacy-controls`](https://claude.ai/settings/data-privacy-controls) stays off. With it off, Anthropic does not train on the sessions and keeps them for 30 days, as its [Data usage](https://code.claude.com/docs/en/data-usage) page states for consumer accounts: "We will train new models using data from Free, Pro, Max, and Ultra accounts when this setting is on (including when you use Claude Code from these accounts)", and "Users who don’t allow data use for model improvement: 30-day retention period".
    - **The uploads:** each repository's Claude Code settings (`.claude/settings.json`) set `DISABLE_FEEDBACK_COMMAND` and `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY` to `1`, which turn off the `/feedback` reports, whose transcripts Anthropic keeps for 5 years, and the session quality surveys. A session reads the settings of the repository it is opened in, so the other four repositories' settings need the same two lines ([`russetleaf-gitops` #157](https://github.com/russetleaf/russetleaf-gitops/pull/157), [`russetleaf-infra` #211](https://github.com/russetleaf/russetleaf-infra/pull/211), [`russetleaf-llm-summarizer` #24](https://github.com/russetleaf/russetleaf-llm-summarizer/pull/24) and [`russetleaf-wordpress` #55](https://github.com/russetleaf/russetleaf-wordpress/pull/55)); russetleaf-docs's have them from 2027-01-01.
    - **The check:** the setting is checked at each quarterly review ([Ongoing operations](../phase-1-russetleaf-dev/plan.md#ongoing-operations-after-the-build)); a setting found on is turned off at once and the finding recorded in the decision log, and a change of plan or of Anthropic's terms reopens this decision.
    - **Secret information never** passes through it, as the [classification](#information-classification) sets out.
- Software is installed on the workstation only from the sources the [setup script](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/workstation/setup-ubuntu.sh) uses (signed repositories, pinned versions with checksums), or after a recorded decision.
- The workstation locks after 60 minutes without input, and is locked by hand (`Super`+`L`) whenever the operator leaves it, so it is never left unlocked unattended.

## Information classification

| Level | What it covers | Where it may be kept | Handling |
|---|---|---|---|
| **Public** | The code, documents, ADRs, plans and the published site | The public repositories, their GitLab mirrors, the docs site, russetleaf.dev | Reviewed before publishing; free of anything internal or secret |
| **Internal** | Account names and IDs, internal hostnames and addresses, logs, monitoring data, Slack messages, private notes | Slack, the private GitHub repositories (`russetleaf-onprem-jobs` and `russetleaf-agent-state`, which holds the coding agent's resume file and full list of open items, never a secret) and the private GitLab mirrors, Bitwarden, the cluster's logs and metrics; Claude Code (Anthropic), which Internal information may pass through under the recorded configuration in [Acceptable use](#acceptable-use): the Ultra plan, a consumer plan, with its model-improvement setting off, giving the 30-day retention Anthropic states for users who do not allow data use, checked at each quarterly review | Not published; shared only with the services that need it |
| **Secret** | Passwords, keys, tokens, recovery codes, the break-glass kit, personal data of the site's visitors | Bitwarden, AWS Secrets Manager, the break-glass kit, the encrypted databases | Never in Git, chat, AI tools or logs; encrypted at rest and in transit; access logged where the service allows |

Personal data is further governed by the [record of processing](../phase-1-russetleaf-dev/plan.md#step-512-compliance-scope-and-privacy-gdpr-basics) (step 5.12).

### Why account IDs are not published

AWS account IDs and the Organization ID are **Internal**: placeholders such as `<account-id>` stand in for them in the repositories, and the real values are read from OpenTofu's outputs and Bitwarden. Keeping them out of the public repositories is **defense in depth, not a control**. It denies an outsider an easy first step, and nothing the project protects depends on it.

- **AWS does not treat account IDs as secret:** "While account IDs, like any identifying information, should be used and shared carefully, they are not considered secret, sensitive, or confidential information" (AWS, ["View AWS account identifiers"](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-identifiers.html)). AWS's own pages write placeholder IDs, such as `111122223333` in the examples of its ["Default key policy"](https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-default.html) page.
- **The community is split, leaning toward "not a secret, but not published":** Plerion holds that "For practical reasons, AWS account IDs should be treated as confidential" (["The Final Answer: AWS Account IDs Are Secrets"](https://plerion.com/blog/the-final-answer-aws-account-ids-are-secrets)). Trivy removed its rule that reported account IDs as secrets, a rule taken from AWS Labs' `git-secrets`, its maintainer writing "We just followed their approach, and the document says differently" ([Trivy discussion 4491](https://github.com/aquasecurity/trivy/discussions/4491)); `git-secrets` still lists account ID assignments among the patterns that `git secrets --register-aws` adds ([`git-secrets`](https://github.com/awslabs/git-secrets)).
- **An ID alone enables reconnaissance:** with an account ID, AWS's error messages confirm which IAM user names exist, "provided we have a given AWS Account ID", a vector Rhino Security Labs rates "low risk in itself – most useful as part of a larger campaign" (["Using AWS Account ID's for IAM User Enumeration"](https://rhinosecuritylabs.com/aws/aws-iam-user-enumeration/)). The same works for roles: "Given any valid AWS account ID and a well-tailored wordlist, you can enumerate the account's existing roles without restrictions", and the target account "will not see anything in their CloudTrail logs until you successfully assume a misconfigured role" (["Assume the Worst: Enumerating AWS Roles through 'AssumeRole'"](https://rhinosecuritylabs.com/aws/assume-worst-aws-assume-role-enumeration/)).
- **It is the first step of attacks on loosely trusted roles:** Unit 42 "found the customer's production AWS account ID from the customer's GitHub page", and "With the account ID, researchers were able to enumerate the misconfigured IAM Roles by attempting to assume a list of role names" (Palo Alto Networks Unit 42, ["Misconfigured IAM Roles Lead to Thousands of Compromised Cloud Workloads"](https://unit42.paloaltonetworks.com/iam-roles-compromised-workloads/)). For a role trusted through OIDC whose trust policy checks only the audience claim, "anyone with knowledge of the AWS account ID and the ARN of this role can use their own GitLab account and assume the gitlab role in this account" (Pwned Labs, ["Abusing Identity Providers in AWS"](https://pwnedlabs.io/blog/abusing-identity-providers-in-aws)). The example is GitLab's; the same holds for any identity provider that many users share, GitHub's included, and the project's CI roles are trusted through GitHub's.
- **Keeping IDs private costs almost nothing:** a placeholder in a document and a value read at run time deny that first step at the project's main outside trust boundary, the GitHub workflows' OIDC roles (B6 in the [threat model](threat-model.md)).
- **It is not a control:** account IDs leak in many ways (AWS's error messages and ARNs, resources shared with other accounts, screenshots, suppliers and partners), and can be discovered. The protection is the trust policies themselves: each CI role trusts `token.actions.githubusercontent.com` only with the audience `sts.amazonaws.com`, the organization's and the repository's IDs (`repository_owner_id`, `repository_id`) and a literal `sub` for a pull request, the protected `apply` environment, or `main` with a named workflow ([step 2.1 spec](../specs/phase-1/2.1-opentofu-bootstrap.md)). Those conditions stay as strict whether or not an ID is known. The rule is never the reason a role is safe: a reviewer checks every trust policy on its own merits, as if its account ID were public.
- **Bucket names:** AWS's account regional namespace puts the account ID in every bucket name, which the project declined for this reason ([ADR 1065](../phase-1-russetleaf-dev/adr/1065-naming-standard.md)).

## Time

- **Machine time is UTC,** and schedules people set are in New York time ([ADR 1062](../phase-1-russetleaf-dev/adr/1062-time-zones.md)).
- **The nodes** synchronize with `time.cloudflare.com` over Network Time Security, Talos's default, which step 2.2 keeps.
- **The workstation** synchronizes with `ntp.ubuntu.com` through `systemd-timesyncd`, Ubuntu's default.
- **The router** synchronizes with Cloudflare's time servers over NTP, by address (`162.159.200.1` and `162.159.200.123`), since the ER605 takes no names and has no Network Time Security, with its clock in UTC ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)).

## Vulnerabilities and advisories

- Vulnerabilities are fixed within the deadlines in [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md), counted from the advisory or finding: one in CISA's Known Exploited Vulnerabilities catalog, or critical, within 7 days (48 hours for WordPress core, plugins and themes); high within 30 days; medium within 90 days; low at the next routine update. Where no fix exists in time, the risk is reduced another way and recorded in the [risk register](risk-register.md). The weekly progress review lists any past their deadline.
- `#rl-security` receives the security advisories of Talos, Kubernetes, Cilium, Argo CD and WordPress, and CISA's Known Exploited Vulnerabilities catalog ([Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-5-security-advisories-in-rl-security)). Each advisory that affects a component in use gets an issue with its severity and deadline; the others are noted as not applicable in the channel.

## Reporting a vulnerability

Vulnerabilities in the project's sites, code or documents are reported by email to `security@russetleaf.dev`, the contact published in `https://docs.russetleaf.dev/.well-known/security.txt` (RFC 9116). The operator acknowledges a report within 7 days, fixes what it finds within the deadlines above, and credits the reporter if they wish. The project has no bug bounty. The file's `Expires` date is renewed yearly ([Ongoing operations](../phase-1-russetleaf-dev/plan.md#ongoing-operations-after-the-build)).

## Malware protection

- **The cluster:** signed images built from source, admission policies, runtime detection with Falco from step 7.1, and Trivy scans.
- **Uploads:** GuardDuty Malware Protection scans objects added to the media bucket ([ADR 1017](../phase-1-russetleaf-dev/adr/1017-intrusion-detection-and-prevention.md)).
- **The workstation:** ClamAV scans the home folder weekly, and each file at the top level of Downloads when it is opened (decision log, 2026-12-01); ClamAV's on-access recipe for a downloads folder is non-recursive, so a file in a subfolder of Downloads, or one never opened, waits for the weekly scan. It finds known malware only; the defenses against a targeted attack are the security keys, signed software sources and automatic updates.

## Decisions

Decisions on this policy put to the operator, from the [project review](../reviews/project-review-2026-12-27.md)'s finding `9a` (2026-12-28), each kept with its answer as the record. The quotes were read on 2026-12-28, and Anthropic's again on 2027-01-01. None is pending.

1. **Decision 1 of 1: how the information classification covers the AI coding agent** (answered A by the operator on 2027-01-01: "A, recorded configuration, on the Ultra plan"; built in [Acceptable use](#acceptable-use) and the classification's **Internal** row).

    **The problem.** Claude Code, the coding agent on the workstation ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)), sends every prompt, answer, file and command output it reads to Anthropic's API, so Internal information (account names, internal hostnames and addresses, logs, cluster output) passes through Anthropic ([supplier register](suppliers.md)). The classification above keeps Secret information out of "AI tools", but its **Internal** row does not list the AI tool among the places Internal information may be kept, nor say under which terms. Anthropic's terms differ by account: under commercial terms its models are not trained on Claude Code's data, while consumer accounts are trained on when a setting is on, with 5 years' retention. Which account the operator uses is not recorded in the repository; the operator states it with the answer.

    **The standard:**
    - NIST AI 600-1, GV-6.1-007 ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)): "Inventory all third-party entities with access to organizational content and establish approved GAI technology and service provider lists." GV-6.1-010: "Update GAI acceptable use policies to address proprietary and open-source GAI technologies and data, and contractors, consultants, and other third-party personnel."
    - NIST CSF 2.0, GV.SC-07 ([NIST CSWP 29](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf)): "The risks posed by a supplier, their products and services, and other third parties are understood, recorded, prioritized, assessed, responded to, and monitored over the course of the relationship".
    - Anthropic, ["Data usage"](https://code.claude.com/docs/en/data-usage): "Anthropic does not train generative models using code or prompts sent to Claude Code under commercial terms"; for consumer accounts, "We will train new models using data from Free, Pro, Max, and Ultra accounts when this setting is on"; retention for commercial users, "Standard: 30-day retention period"; "Transcripts shared via `/feedback`, or via `/bug` and `/share`, which report through the same path, are retained for 5 years."

    **Options:**
    - **A: Internal information may pass through the AI tool, under a recorded configuration.** What gets built: the classification's Internal row names Anthropic's Claude Code, with model training off (commercial terms, or the consumer setting off, checked at each quarterly review) and 30-day retention; the acceptable use section says so; feedback and transcript uploads turned off for the project (`DISABLE_FEEDBACK_COMMAND=1` and `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1`, the variables Anthropic's page names). Whether the repository's Claude Code settings already turn these off is not confirmed in this brief: the guard hook refused the read, likely a false match on `.env` in the command's filter; the change that builds this option checks it. Cost: 1–1.5 hours, $0. Risk: Internal information held by Anthropic for up to 30 days. Work later: the setting checked quarterly; the supplier register's yearly review. Departure: none.
    - **B: only Public information goes to the AI tool.** What gets built: Internal information kept out of every agent session, so account names, logs, plan output and cluster output are masked before the agent reads them, or the agent does no AWS or cluster work. Cost: tens of hours of rework of the hand-off rules, and most of the agent's work on AWS and the cluster lost. Risk: a rule that the hand-off logs and plan reviews break daily, so it would not hold. Work later: masking for every new tool. Departure: none.
    - **C: as A, but only under commercial terms.** What gets built: A's changes, with the agent run under Anthropic's commercial terms (a Team or API account) or through Amazon Bedrock in the Organization, so the protection is contractual, not an account setting. Cost: A's hours plus a commercial plan's price per seat or per token, to be compared before choosing; a decision on money and possibly a supplier change. Risk: as A. Work later: as A. Departure: none.

    **Recommendation: A.** It records the AI tool as an approved provider, as GV-6.1-007 asks, and updates the acceptable use rules, as GV-6.1-010 asks, at no cost, with the training setting that Anthropic's page names as the protection. C is the choice if the operator wants that protection in a contract rather than in a setting.

    **Answer: A, on the Ultra plan** (2027-01-01). The operator's account is on Anthropic's Ultra plan, a consumer plan, so the protection is the model-improvement setting, kept off and checked at each quarterly review. Anthropic's [Data usage](https://code.claude.com/docs/en/data-usage) page, read again on 2027-01-01, names the Ultra plan among the consumer plans: "We will train new models using data from Free, Pro, Max, and Ultra accounts when this setting is on (including when you use Claude Code from these accounts)", and gives the retention with the setting off: "Users who don’t allow data use for model improvement: 30-day retention period". The same page names the two variables: "To opt out, set the DISABLE_FEEDBACK_COMMAND environment variable to 1", and "To disable these surveys, set CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1". The check the brief left open is done: russetleaf-docs's `.claude/settings.json` set neither variable before this change, which adds both under `env`.

## Exceptions

An exception to this policy is recorded in the plan's [decision log](../phase-1-russetleaf-dev/plan.md#decision-log), with its reason, its risk in the [risk register](risk-register.md) and a review date.

## References

- NIST: ["The NIST Cybersecurity Framework (CSF) 2.0"](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) (the Policy category, GV.PO), checked 2026-12-01
- NIST: ["800-53-Rev5-to-ISO 27001-2022 Informative Reference Details"](https://csrc.nist.gov/projects/olir/informative-reference-catalog/details?referenceId=155) and its [crosswalk spreadsheet](https://csrc.nist.gov/csrc/media/Projects/olir/documents/submissions/sp800-53r5-to-iso-27001-mapping-2022-OLIR-2023-10-12-UPDATED.xlsx) (the free NIST mapping of SP 800-53 Rev. 5 to ISO/IEC 27001:2022, version 1.0.0; Annex A controls 5.1, 5.10, 5.12, 8.7 and 8.17 by number; ISO/IEC 27001 itself is sold and was not read), checked 2026-12-27
- NIST: ["Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile"](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) (NIST AI 600-1, GV-6.1-007 and GV-6.1-010), checked 2026-12-28
- Anthropic: ["Data usage"](https://code.claude.com/docs/en/data-usage) (Claude Code's training policy, retention and feedback uploads), checked 2027-01-01
- IETF: ["RFC 9116: A File Format to Aid in Security Vulnerability Disclosure"](https://www.rfc-editor.org/rfc/rfc9116.html), checked 2026-12-01
- Sidero Labs: ["Time synchronization"](https://docs.siderolabs.com/talos/v1.14/networking/configuration/time) (the default time server and Network Time Security), checked 2026-12-01
- AWS: ["View AWS account identifiers"](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-identifiers.html), checked 2026-12-27
- AWS: ["Default key policy"](https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-default.html) (the placeholder account ID `111122223333`), checked 2026-12-27
- AWS Labs: ["awslabs/git-secrets"](https://github.com/awslabs/git-secrets) (the patterns `--register-aws` adds), checked 2026-12-27
- Aqua Security: ["AWS Account ID detected as a secret although it's not a secret"](https://github.com/aquasecurity/trivy/discussions/4491) (Trivy discussion 4491), checked 2026-12-27
- Palo Alto Networks Unit 42: ["Unit 42 Cloud Threat Report: Misconfigured IAM Roles Lead to Thousands of Compromised Cloud Workloads"](https://unit42.paloaltonetworks.com/iam-roles-compromised-workloads/), checked 2026-12-27
- Plerion: ["The Final Answer: AWS Account IDs Are Secrets"](https://plerion.com/blog/the-final-answer-aws-account-ids-are-secrets), checked 2026-12-27
- Pwned Labs: ["Abusing Identity Providers in AWS"](https://pwnedlabs.io/blog/abusing-identity-providers-in-aws), checked 2026-12-27
- Rhino Security Labs: ["Assume the Worst: Enumerating AWS Roles through 'AssumeRole'"](https://rhinosecuritylabs.com/aws/assume-worst-aws-assume-role-enumeration/), checked 2026-12-27
- Rhino Security Labs: ["Using AWS Account ID's for IAM User Enumeration"](https://rhinosecuritylabs.com/aws/aws-iam-user-enumeration/), checked 2026-12-27
