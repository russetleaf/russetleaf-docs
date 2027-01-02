# NIST SP 800-218 (SSDF) checklist

> [!NOTE]
> Quotes checked by the verifier against SP 800-218 version 1.1 on 2027-01-02: all 42 tasks, the practice and group names, the moved-task notes and the change-log entry match the PDF.

Each practice and task of the Secure Software Development Framework (SSDF), NIST SP 800-218 version 1.1, with whether RussetLeaf meets it, what meets it and the evidence. It is one of the four appendices of the [statement of applicability](controls-matrix.md), written in [Phase 1 step 8.5](../specs/phase-1/8.5-threat-model-and-controls.md) as [ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md) asks ("two checklists as appendices: **SP 800-190** ... and **SP 800-218**"). It is a self-assessment, not a certification.

- **The software in scope** is what the project writes and builds: its OpenTofu modules, Kubernetes manifests and charts' values, scripts and tools, CI workflows, and container images (today `ghcr.io/russetleaf/rl-secret-rotation`; the WordPress image, theme and plugin from steps 5.1 and 5.10). Third-party software the project only runs is covered as components (PW.4).
- **The version mapped** is 1.1, the final version, whose [CSRC page](https://csrc.nist.gov/pubs/sp/800/218/final) gives "Date Published: February 2022". SP 800-218 Rev. 1 is an initial public draft, whose [CSRC page](https://csrc.nist.gov/pubs/sp/800/218/r1/ipd) gives "Date Published: December 17, 2025", and its final address answered 404 on 2027-01-02, so it is not mapped; [improvement I1-173](../phase-1-russetleaf-dev/improvements.md) remaps this page when Rev. 1 is published final.
- **Status:** **Met** (every part of the task is in place, with evidence linked), **Partly met** (the cell names what is missing and the step that adds it), **Not met** (the cell names the step that builds it) or **Not applicable** (with the reason).
- **Evidence** is a file in one of the project's public repositories or a merged change. Results that expire or hold private details (CI artifacts, scanner findings in a console) are linked once the spec's decision 1, how such evidence is kept, is answered; until then no row rests on them.
- **The task** column quotes the publication's Table 1 word for word; the headings are the publication's names of the four groups ("The practices are organized into four groups:", p. 4) and of the practices, written in sentence case as the [documentation style guide](../standards/documentation.md) asks. The tasks PW.3.1, PW.3.2, PW.4.3, PW.4.5 and PW.5.2 are not rows: the table lists each as moved ("PW.3.1: Moved to PO.1.3", "PW.3.2: Moved to PW.4.4", "PW.4.3: Moved to PW.1.3", "PW.4.5: Moved to PW.4.1 and PW.4.4", "PW.5.2: Moved to PW.5.1 as example"), and practice PW.3 was retired ("Deleted PW.3 (merged into PW.4)", p. 27).
- **Kept current** by every step that changes one of the practices below, in the same pull request, as for the statement; `tools/check_controls_evidence.py` checks every row's status, evidence link and reason in pre-commit and CI.

## Prepare the organization (PO)

### Define security requirements for software development (PO.1)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PO.1.1 | "Identify and document all security requirements for the organization’s software development infrastructures and processes, and maintain the requirements over time." | Met | The [security policy](policy.md), `AGENTS.md`'s rules for people and coding agents, and the standards for scripts and documents, kept current by pull request | [Security policy](policy.md), [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md), [bash script standard](../standards/bash.md) |
| PO.1.2 | "Identify and document all security requirements for organization-developed software to meet, and maintain the requirements over time." | Partly met | The design's security sections, each step's spec, the [threat model](threat-model.md) and this statement. Missing: the application security requirements for the WordPress site from OWASP ASVS (step 8.5's ASVS appendix, waiting on the spec's decision 2) | [Threat model](threat-model.md), [Phase 1 design](../phase-1-russetleaf-dev/design.md#security-foundations) |
| PO.1.3 | "Communicate requirements to all third parties who will provide commercial software components to the organization for reuse by the organization’s own software. [Formerly PW.3.1]" | Not applicable | The project reuses no commercial software components; the components it reuses are open source ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)), covered by PW.4.1 and PW.4.4, and its paid services are in the [supplier register](suppliers.md) | |

### Implement roles and responsibilities (PO.2)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PO.2.1 | "Create new roles and alter responsibilities for existing roles as needed to encompass all parts of the SDLC. Periodically review and maintain the defined roles and responsibilities, updating them as needed." | Met | The operator holds every role ([security policy](policy.md#roles-and-responsibilities)); the coding agents' roles (the verifier, the prep agent and the reviewer) and what each may decide are in `AGENTS.md` and [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) | [Security policy](policy.md#roles-and-responsibilities), [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md) |
| PO.2.2 | "Provide role-based training for all personnel with responsibilities that contribute to secure development. Periodically review personnel proficiency and role-based training, and update the training as needed." | Not met | The policy and runbooks read at each yearly review, and the tabletop exercises of step 7.14, as in the statement's control 6.3 | |
| PO.2.3 | "Obtain upper management or authorizing official commitment to secure development, and convey that commitment to all with development-related roles and responsibilities." | Met | The operator, who owns the project, owns and approves the security policy; coding agents receive it through `AGENTS.md` at the start of every session | [Security policy](policy.md), [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md) |

### Implement supporting toolchains (PO.3)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PO.3.1 | "Specify which tools or tool types must or should be included in each toolchain to mitigate identified risks, as well as how the toolchain components are to be integrated with each other." | Met | GitHub Actions as the CI ([ADR 1030](../phase-1-russetleaf-dev/adr/1030-github-actions-ci.md)); the same checks in pre-commit and CI, from shared reusable workflows (gitleaks, Checkov and zizmor; the bash and documentation checks) | [`security-checks.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/security-checks.yml), [`.pre-commit-config.yaml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.pre-commit-config.yaml) |
| PO.3.2 | "Follow recommended security practices to deploy, operate, and maintain tools and toolchains." | Met | Actions pinned by commit and limited by the organization's allow-list, workflow tokens read-only by default, credentials not kept by checkout, zizmor's audit of every workflow, the tools' versions pinned in `.mise.toml` | [`security-checks.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/security-checks.yml), [Actions policy](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/github/actions.tf), [shared Renovate settings](https://github.com/russetleaf/russetleaf-docs/blob/main/renovate/default.json) |
| PO.3.3 | "Configure tools to generate artifacts of their support of secure software development practices as defined by the organization." | Met | Every pull request keeps its checks' results; Checkov's and zizmor's findings go to code scanning; OpenTofu's plans are posted on the pull request before the apply ([step 2.4 spec](../specs/phase-1/2.4-russetleaf-infra-ci.md)) | [`security-checks.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/security-checks.yml), [`opentofu-pr.yml`](https://github.com/russetleaf/russetleaf-infra/blob/main/.github/workflows/opentofu-pr.yml) |

### Define and use criteria for software security checks (PO.4)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PO.4.1 | "Define criteria for software security checks and track throughout the SDLC." | Met | The required checks on `main` in every repository; each check's failing threshold (zizmor at medium severity or higher, Trivy at a critical vulnerability with a fix, every Checkov finding not in a baseline with its reason); the fix deadlines by severity of [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md) | [Rulesets](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/github/rulesets.tf), [`security-checks.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/security-checks.yml) |
| PO.4.2 | "Implement processes, mechanisms, etc. to gather and safeguard the necessary information in support of the criteria." | Partly met | Pull requests and their checks are kept in GitHub and mirrored to GitLab; code scanning keeps the findings. Missing: how results that expire (CI artifacts after 90 days) are kept, the spec's decision 1 | [`gitlab-sync.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/gitlab-sync.yml) |

### Implement and maintain secure environments for software development (PO.5)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PO.5.1 | "Separate and protect each environment involved in software development." | Partly met | CI's AWS roles exist only in russetleaf-shared-services, each limited to its own environment's state; the apply runs only from the protected `apply` environment ([step 2.1 spec](../specs/phase-1/2.1-opentofu-bootstrap.md)); every workload has its own AWS account ([ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md)). Missing: the separate ci and staging environments for the site (steps 5.4 and 5.6) | [CI roles](https://github.com/russetleaf/russetleaf-infra/blob/main/bootstrap/github-roles.tf), [GitHub environments](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/github/environments.tf) |
| PO.5.2 | "Secure and harden development endpoints (i.e., endpoints for software designers, developers, testers, builders, etc.) to perform development-related tasks using a risk-based approach." | Met | The workstation: full-disk encryption, a firewall, automatic updates, ClamAV, security keys for SSH, `sudo` and signing, and no `docker` group ([workstation install guide](../phase-1-russetleaf-dev/setup/workstation-install.md), [workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md)), set up by a script; the CI runners are GitHub's, created new for each job | [`setup-ubuntu.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/workstation/setup-ubuntu.sh), [workstation install guide](../phase-1-russetleaf-dev/setup/workstation-install.md) |

## Protect the software (PS)

### Protect all forms of code from unauthorized access and tampering (PS.1)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PS.1.1 | "Store all forms of code – including source code, executable code, and configuration-as-code – based on the principle of least privilege so that only authorized personnel, tools, services, etc. have access." | Met | Every repository in the GitHub organization, with two-factor authentication required; `main` changed only by pull request with required checks and signed commits; images written to `ghcr.io/russetleaf` only by their workflow on `main` ([ADR 1060](../phase-1-russetleaf-dev/adr/1060-github-organization-and-gitlab-group.md), [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)) | [Rulesets](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/github/rulesets.tf), [`secret-rotation-image.yml`](https://github.com/russetleaf/russetleaf-gitops/blob/main/.github/workflows/secret-rotation-image.yml) |

### Provide a mechanism for verifying software release integrity (PS.2)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PS.2.1 | "Make software integrity verification information available to software acquirers." | Partly met | Every commit is signed; the project's image carries a keyless cosign signature and GitHub's build provenance, verifiable against its workflow on `main` ([ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md)). Missing: the same for the WordPress image (step 5.1) | [`secret-rotation-image.yml`](https://github.com/russetleaf/russetleaf-gitops/blob/main/.github/workflows/secret-rotation-image.yml), [Rulesets](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/github/rulesets.tf) |

### Archive and protect each software release (PS.3)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PS.3.1 | "Securely archive the necessary files and supporting data (e.g., integrity verification information, provenance data) to be retained for each software release." | Met | Each image is kept in `ghcr.io/russetleaf` by digest with its signature, SBOM and provenance attestations; each repository's history is mirrored to GitLab | [`secret-rotation-image.yml`](https://github.com/russetleaf/russetleaf-gitops/blob/main/.github/workflows/secret-rotation-image.yml), [`gitlab-sync.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/gitlab-sync.yml) |
| PS.3.2 | "Collect, safeguard, maintain, and share provenance data for all components of each software release (e.g., in a software bill of materials [SBOM])." | Partly met | The project's image carries a Syft SBOM as a signed attestation. Missing: the WordPress image's SBOM (step 5.1) | [`secret-rotation-image.yml`](https://github.com/russetleaf/russetleaf-gitops/blob/main/.github/workflows/secret-rotation-image.yml) |

## Produce well-secured software (PW)

### Design software to meet security requirements and mitigate security risks (PW.1)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PW.1.1 | "Use forms of risk modeling – such as threat modeling, attack modeling, or attack surface mapping – to help assess the security risk for the software." | Met | The [threat model](threat-model.md) by trust boundary and STRIDE category, and the [risk register](risk-register.md), updated by every step that changes a boundary or adds a risk | [Threat model](threat-model.md), [risk register](risk-register.md) |
| PW.1.2 | "Track and maintain the software’s security requirements, risks, and design decisions." | Met | ADRs, the decision log, the risk register and each step's spec | [Phase 1 decision log](../phase-1-russetleaf-dev/plan.md#decision-log), [risk register](risk-register.md) |
| PW.1.3 | "Where appropriate, build in support for using standardized security features and services (e.g., enabling software to integrate with existing log management, identity management, access control, and vulnerability management systems) instead of creating proprietary implementations of security features and services. [Formerly PW.4.3]" | Met | Secrets from AWS Secrets Manager through External Secrets, certificates from cert-manager, alerts through Prometheus and Alertmanager, sign-in through Google (OIDC); the project writes no security feature of its own | [Cluster secret store](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/external-secrets-aws/overlays/onprem/cluster-secret-store.yaml), [internal CA issuers](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/internal-ca/base/issuers.yaml) |

### Review the software design to verify compliance with security requirements and risk information (PW.2)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PW.2.1 | "Have 1) a qualified person (or people) who were not involved with the design and/or 2) automated processes instantiated in the toolchain review the software design to confirm and enforce that it meets all of the security requirements and satisfactorily addresses the identified risk information." | Met | Automated: Checkov, the tag and Region check and IAM Access Analyzer on every OpenTofu plan before it is applied (`tools/check_plan.py`, [step 2.4 spec](../specs/phase-1/2.4-russetleaf-infra-ci.md)); by review: the read-only reviewer agent on every agent-made pull request, and the operator's approval of every change ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)) | [`check_plan.py`](https://github.com/russetleaf/russetleaf-infra/blob/main/tools/check_plan.py), [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md) |

### Reuse existing, well-secured software when feasible instead of duplicating functionality (PW.4)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PW.4.1 | "Acquire and maintain well-secured software components (e.g., software libraries, modules, middleware, frameworks) from commercial, open-source, and other third-party developers for use by the organization’s software." | Met | Open-source tools by default ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)), each pinned by version or digest and moved by Renovate, under the update deadlines of [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md) | [Shared Renovate settings](https://github.com/russetleaf/russetleaf-docs/blob/main/renovate/default.json) |
| PW.4.2 | "Create and maintain well-secured software components in-house following SDLC processes to meet common internal software development needs that cannot be better met by third-party software components." | Met | The shared bash library, the reusable check workflows and the `s3-bucket` module with its tests, kept under the same checks and reviews as everything else | [`common.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/lib/common.sh), [`s3-bucket` module tests](https://github.com/russetleaf/russetleaf-infra/blob/main/modules/s3-bucket/tests/s3_bucket.tftest.hcl) |
| PW.4.4 | "Verify that acquired commercial, open-source, and all other third-party software components comply with the requirements, as defined by the organization, throughout their life cycles." | Partly met | Base images and their packages scanned by Trivy in each build; Actions limited to the allow-list and audited by zizmor; each Renovate update passes the same checks before merging; the community Loki and Tempo Helm charts verified against their GnuPG provenance signatures in CI's render (`russetleaf-gitops` draft #141, not merged; in-cluster verification pending the operator, [step 7.4 spec](../specs/phase-1/7.4-tracing-tempo.md#decisions), decision 7). Missing: WPScan on WordPress's plugins and theme (step 5.1), and Trivy Operator on running images (step 7.2) | [`secret-rotation-image.yml`](https://github.com/russetleaf/russetleaf-gitops/blob/main/.github/workflows/secret-rotation-image.yml), [Actions policy](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/github/actions.tf) |

### Create source code by adhering to secure coding practices (PW.5)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PW.5.1 | "Follow all secure coding practices that are appropriate to the development languages and environment to meet the organization’s requirements." | Met | The [bash script standard](../standards/bash.md) ([ADR 1048](../phase-1-russetleaf-dev/adr/1048-bash-script-standard.md)) with shellcheck, shfmt and its style check; Python for data processing, with unit tests; Checkov on OpenTofu and manifests | [Bash script standard](../standards/bash.md), [`.pre-commit-config.yaml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.pre-commit-config.yaml) |

### Configure the compilation, interpreter, and build processes to improve executable security (PW.6)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PW.6.1 | "Use compiler, interpreter, and build tools that offer features to improve executable security." | Met | The project compiles nothing; its interpreters run with their safety settings (every bash script under the shared library's error handling, from the bash script standard), and images are built from base images pinned by digest | [`common.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/lib/common.sh), [`Dockerfile`](https://github.com/russetleaf/russetleaf-gitops/blob/main/platform/secret-rotation/image/Dockerfile) |
| PW.6.2 | "Determine which compiler, interpreter, and build tool features should be used and how each should be configured, then implement and use the approved configurations." | Met | The [bash script standard](../standards/bash.md) names the settings every script uses, checked by `tools/check_bash_style.py` in pre-commit and CI | [Bash script standard](../standards/bash.md), [`check_bash_style.py`](https://github.com/russetleaf/russetleaf-docs/blob/main/tools/check_bash_style.py) |

### Review and/or analyze human-readable code to identify vulnerabilities and verify compliance with security requirements (PW.7)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PW.7.1 | "Determine whether code review (a person looks directly at the code to find issues) and/or code analysis (tools are used to find issues in code, either in a fully automated way or in conjunction with a person) should be used, as defined by the organization." | Met | Both: every change is reviewed in a pull request and passes the code analysis of the required checks ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md); `AGENTS.md`) | [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md), [pull request template](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/pull_request_template.md) |
| PW.7.2 | "Perform the code review and/or code analysis based on the organization’s secure coding standards, and record and triage all discovered issues and recommended remediations in the development team’s workflow or issue tracking system." | Met | The checks run on every pull request and block the merge until fixed; a finding accepted instead of fixed is recorded in a baseline with its reason; review findings are fixed in the pull request or recorded in the [improvements list](../phase-1-russetleaf-dev/improvements.md) | [`security-checks.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/security-checks.yml), [`russetleaf-gitops` CI](https://github.com/russetleaf/russetleaf-gitops/blob/main/.github/workflows/ci.yml) |

### Test executable code to identify vulnerabilities and verify compliance with security requirements (PW.8)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PW.8.1 | "Determine whether executable code testing should be performed to find vulnerabilities not identified by previous reviews, analysis, or testing and, if so, which types of testing should be used." | Met | Decided per kind of code: bats tests for every script, unit tests for the Python tools, OpenTofu tests for modules, alert-rule tests, and ZAP's dynamic scan of the site in the promotion gate ([ADR 1048](../phase-1-russetleaf-dev/adr/1048-bash-script-standard.md); step 5.7) | [Bash script standard](../standards/bash.md), [`ci.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/ci.yml) |
| PW.8.2 | "Scope the testing, design the tests, perform the testing, and document the results, including recording and triaging all discovered issues and recommended remediations in the development team’s workflow or issue tracking system." | Partly met | The tests run on every pull request, and each step's acceptance results are recorded in its spec. Missing: ZAP's scan of the site (step 5.7) | [`ci.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/ci.yml), [step 2.2 spec](../specs/phase-1/2.2-talos-cluster.md) |

### Configure software to have secure settings by default (PW.9)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| PW.9.1 | "Define a secure baseline by determining how to configure each setting that has an effect on security or a security-related setting so that the default settings are secure and do not weaken the security functions provided by the platform, network infrastructure, or services." | Partly met | Each component's security settings set in code, with the reason beside them (the nodes' Talos configuration, the charts' values, the AWS Organization's policies). Missing: the baseline checked against the CIS Kubernetes Benchmark (step 7.2) and enforced at admission (step 6.1) | [`talos.tf`](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/onprem/talos.tf), [Organization policies](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/org/scps.tf) |
| PW.9.2 | "Implement the default settings (or groups of default settings, if applicable), and document each setting for software administrators." | Met | Every setting is applied from code and documented in the comment beside it and in its step's spec; the operator is the only administrator | [`talos.tf`](https://github.com/russetleaf/russetleaf-infra/blob/main/envs/onprem/talos.tf), [step 2.2 spec](../specs/phase-1/2.2-talos-cluster.md) |

## Respond to vulnerabilities (RV)

### Identify and confirm vulnerabilities on an ongoing basis (RV.1)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| RV.1.1 | "Gather information from software acquirers, users, and public sources on potential vulnerabilities in the software and third-party components that the software uses, and investigate all credible reports." | Met | Vendors' advisories and CISA's Known Exploited Vulnerabilities catalog posted to `#rl-security` by the `advisory-feed` workflow; Renovate's updates; the reporting contact in `security.txt` ([security policy](policy.md#reporting-a-vulnerability)) | [`advisory-feed.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/advisory-feed.yml), [`security.txt`](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/.well-known/security.txt) |
| RV.1.2 | "Review, analyze, and/or test the software’s code to identify or confirm the presence of previously undetected vulnerabilities." | Partly met | The scans in CI on every change, and OpenSSF Scorecard on each repository. Missing: the scheduled scans of running images and the cluster (Trivy Operator and the Kubescape scan, step 7.2) and of the site (ZAP, step 5.7) | [`scorecard.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/scorecard.yml), [`security-checks.yml`](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/security-checks.yml) |
| RV.1.3 | "Have a policy that addresses vulnerability disclosure and remediation, and implement the roles, responsibilities, and processes needed to support that policy." | Met | The security policy's reporting section and `security.txt` for disclosure; the fix deadlines by severity of [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md) for remediation | [Security policy](policy.md#reporting-a-vulnerability), [`security.txt`](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/.well-known/security.txt) |

### Assess, prioritize, and remediate vulnerabilities (RV.2)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| RV.2.1 | "Analyze each vulnerability to gather sufficient information about risk to plan its remediation or other risk response." | Met | Each vulnerability's severity sets its fix deadline ([ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md)); a vulnerability that is not exploitable is recorded as such ([ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md), VEX) and a risk it leaves goes into the [risk register](risk-register.md) | [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md), [risk register](risk-register.md) |
| RV.2.2 | "Plan and implement risk responses for vulnerabilities." | Met | The fix within its deadline, through Renovate's pull request or a change of its own; an accepted risk recorded with its reason in the risk register | [ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md), [risk register](risk-register.md) |

### Analyze vulnerabilities to identify their root causes (RV.3)

| ID | Task | Status | Implemented by | Evidence |
|---|---|---|---|---|
| RV.3.1 | "Analyze identified vulnerabilities to determine their root causes." | Partly met | The decision log records the cause behind each correction of the way work is done ("The operator found ..."). Missing: postmortems with a root-cause analysis for incidents and vulnerabilities ([ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md), step 8.6) | [Phase 1 decision log](../phase-1-russetleaf-dev/plan.md#decision-log) |
| RV.3.2 | "Analyze the root causes over time to identify patterns, such as a particular secure coding practice not being followed consistently." | Not met | The monthly review of changes and problems ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)), in the [operations table](../phase-1-russetleaf-dev/plan.md#ongoing-operations-after-the-build) once the build is done, as in the statement's control 5.27 | |
| RV.3.3 | "Review the software for similar vulnerabilities to eradicate a class of vulnerabilities, and proactively fix them rather than waiting for external reports." | Not met | The postmortems' follow-ups ([ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md), step 8.6) | |
| RV.3.4 | "Review the SDLC process, and update it if appropriate to prevent (or reduce the likelihood of) the root cause recurring in updates to the software or in new software that is created." | Met | Each rule the operator gives after a problem goes into `AGENTS.md` or a standard in the same session, with its reason in the decision log, and where possible into a check or hook that enforces it | [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md), [Phase 1 decision log](../phase-1-russetleaf-dev/plan.md#decision-log) |

## Summary

On 2026-12-29, of the 42 tasks: 28 Met, 10 Partly met, 3 Not met and 1 Not applicable. Every task not met is owned by a plan step or an ongoing operation.

## References

- NIST: ["SP 800-218, Secure Software Development Framework (SSDF) Version 1.1"](https://csrc.nist.gov/pubs/sp/800/218/final) and its [PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf) (the four groups, p. 4; Table 1, pp. 5–19; the change log, p. 27), checked 2027-01-02: quotes checked word for word
- NIST: ["SP 800-218 Rev. 1 (Initial Public Draft)"](https://csrc.nist.gov/pubs/sp/800/218/r1/ipd), checked 2027-01-02: still an initial public draft (comments closed January 30, 2026)
