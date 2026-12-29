# Statement of applicability

Every control of ISO/IEC 27001:2022 Annex A and every category of the NIST Cybersecurity Framework 2.0, with whether it applies to RussetLeaf, what implements it, and its status. It is the project's control matrix: started in [Phase 1 step 1.2](../phase-1-russetleaf-dev/plan.md#step-12-security-and-risk-governance) for the system as designed, kept current by **every later step, which updates the rows of the controls it implements in the same pull request**, and completed in step 8.5, which links each control's evidence and adds the CIS Controls, OWASP ASVS, NIST SP 800-190 and SSDF mappings. It answers to the [security policy](policy.md) and treats the risks in the [risk register](risk-register.md).

- **Status:** **Planned** (a later step or document implements it), **Partly implemented** (some of it is built), **Implemented** (built, with evidence still to be linked) or **Not applicable** (with the reason). Step 8.5 adds **Evidenced**.
- **ISO/IEC 27001:2022 controls:** the standard is sold, so it is cited through free pages that were read, listed in the [references](#references). The control numbers are checked against the free NIST mapping of SP 800-53 Rev. 5 to ISO/IEC 27001:2022, which covers 91 of the 93 controls (it maps nothing to 7.6 or 8.34); the titles, and those two numbers, come from ISMS.online's list of Annex A, written in sentence case, and the standard's own wording may differ slightly. No control's wording is quoted here.
- **NIST CSF 2.0 categories** are as NIST publishes them.

## ISO/IEC 27001:2022 controls

### Organizational controls

| Control | Applies | Implemented by | Status |
|---|---|---|---|
| 5.1 Policies for information security | Yes | [Security policy](policy.md) (step 1.2) | Implemented |
| 5.2 Information security roles and responsibilities | Yes | [Security policy](policy.md#roles-and-responsibilities) | Implemented |
| 5.3 Segregation of duties | Yes | With one operator, compensating controls instead ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)) | Implemented |
| 5.4 Management responsibilities | Yes | The operator owns and approves the policy ([security policy](policy.md)) | Implemented |
| 5.5 Contact with authorities | Yes | The breach runbook, with the privacy authority's notification (step 5.12, [ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md)) | Planned |
| 5.6 Contact with special interest groups | Yes | Vendors' security advisories in `#rl-security` (step 1.2: RSS for Kubernetes and WordPress, the `advisory-feed` workflow for Talos, Cilium and Argo CD; [Slack setup guide, Part 5](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-5-security-advisories-in-rl-security)) | Implemented |
| 5.7 Threat intelligence | Yes | Advisories and CISA's Known Exploited Vulnerabilities catalog in `#rl-security`, posted once per day by the hourly `advisory-feed` workflow, which makes up missed runs (step 1.2) | Implemented |
| 5.8 Information security in project management | Yes | Security in every plan step and spec; this statement kept current by each step | Implemented |
| 5.9 Inventory of information and other associated assets | Yes | The [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)'s asset inventory; the [supplier register](suppliers.md) | Implemented |
| 5.10 Acceptable use of information and other associated assets | Yes | [Security policy](policy.md#acceptable-use) | Implemented |
| 5.11 Return of assets | No | One operator, who owns every asset; no one leaves with project assets | Not applicable |
| 5.12 Classification of information | Yes | [Security policy](policy.md#information-classification) | Implemented |
| 5.13 Labelling of information | Yes | Classification follows where information is kept ([security policy](policy.md#information-classification)); no separate labels | Implemented |
| 5.14 Information transfer | Yes | TLS for every connection, encrypted backup copies, no secrets in chat ([ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md), [ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)) | Partly implemented |
| 5.15 Access control | Yes | [ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md); accounts (step 0.1), cluster roles (step 4.7) | Partly implemented |
| 5.16 Identity management | Yes | Google Workspace as the project's identity ([ADR 1059](../phase-1-russetleaf-dev/adr/1059-google-workspace-identity.md)) | Implemented |
| 5.17 Authentication information | Yes | Bitwarden, generated passwords and security keys ([account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md)); Bitwarden's two-step login recovery code and personal API key kept out of the vault, only in the break-glass kit, so someone who reads the unlocked vault cannot sign in to it from elsewhere without a security key (decision log, 2026-12-27; the move of the API key is a hand-off still to be done) | Partly implemented |
| 5.18 Access rights | Yes | Least-privilege roles (step 4.7), quarterly access reviews (operations table); unused CI roles removed, as AWS's IAM best practices advise ("Regularly review and remove unused users, roles, permissions, policies, and credentials"): the plan and apply roles of russetleaf-onprem, Security Tooling and Log Archive, with their state and passphrase access, which [improvement I1-29](../phase-1-russetleaf-dev/improvements.md) restores only for the security accounts when CI plans `envs/security` (decision log, 2026-12-27; `russetleaf-infra` pull request #88) | Partly implemented |
| 5.19 Information security in supplier relationships | Yes | [Supplier register](suppliers.md) | Implemented |
| 5.20 Addressing information security within supplier agreements | Yes | Suppliers' standard terms; data processing terms recorded for processors (step 5.12) | Planned |
| 5.21 Managing information security in the ICT supply chain | Yes | Pinned and signed software, Renovate, the Actions allow-list ([ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md), step 1.1) | Partly implemented |
| 5.22 Monitoring, review and change management of supplier services | Yes | The supplier register's yearly review ([supplier register](suppliers.md)) | Planned |
| 5.23 Information security for use of cloud services | Yes | The AWS Security Reference Architecture ([ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md)): every member account under SCPs and RCPs through its OU, and every account, the management account included, under the declarative policy for EC2, the AI services opt-out and the tag policy from the root, each policy tested in the policy test account first ([AWS Organization policy tests setup guide](../phase-1-russetleaf-dev/setup/aws-policy-tests.md); step 2.0); the security services follow in step 2.1b; the [supplier register](suppliers.md) | Partly implemented |
| 5.24 Information security incident management planning and preparation | Yes | The incident process (`incident-response.md` in `russetleaf-gitops`) and the [runbook index](../runbooks.md) ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md), step 4.4) | Implemented |
| 5.25 Assessment and decision on information security events | Yes | Severity levels and declaring an incident in `#rl-critical`, in `incident-response.md` ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md), step 4.4) | Implemented |
| 5.26 Response to information security incidents | Yes | The incident runbooks (step 7.14) | Planned |
| 5.27 Learning from information security incidents | Yes | Postmortems ([ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md)), the monthly review of changes and problems ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)) | Planned |
| 5.28 Collection of evidence | Yes | Container forensics ([ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md), step 7.13) | Planned |
| 5.29 Information security during disruption | Yes | The break-glass kit (step 0.1), the disaster recovery plan ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)) | Partly implemented |
| 5.30 ICT readiness for business continuity | Yes | Disaster recovery copies and drills (steps 2.5, 7.10, 7.11) | Planned |
| 5.31 Legal, statutory, regulatory and contractual requirements | Yes | Compliance scope and privacy ([ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md), step 5.12) | Planned |
| 5.32 Intellectual property rights | Yes | Licensing ([ADR 1049](../phase-1-russetleaf-dev/adr/1049-licensing.md)), open-source tools ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)) | Implemented |
| 5.33 Protection of records | Yes | Git history and the decision log, mirrored to GitLab; backups with object lock ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)) | Partly implemented |
| 5.34 Privacy and protection of PII | Yes | The record of processing and privacy notice (step 5.12) | Planned |
| 5.35 Independent review of information security | Yes | A yearly self-assessment against this statement, in the [operations table](../phase-1-russetleaf-dev/plan.md#ongoing-operations-after-the-build); with one operator it is a self-assessment, not an independent review | Partly implemented |
| 5.36 Compliance with policies, rules and standards for information security | Yes | The required checks in CI and pre-commit; this statement; the CIS Kubernetes Benchmark checked on the on-premises cluster by kube-bench (monthly and after every upgrade, with Sidero Labs' skip list for Talos) and Trivy Operator's compliance report, with accepted findings in `docs/security/kube-bench-accepted.yaml` (step 7.2, [ADR 3001](../phase-3-aws-russetleaf-dev/adr/3001-kube-bench-eks-only.md)); in AWS, the CIS AWS Foundations Benchmark v5.0.0 standard of Security Hub CSPM in every account (step 2.1b); planned and not built: the AWS Config aggregator in Security Tooling, and the CIS conformance pack the plan names, both pending the operator ([step 2.1b spec](../specs/phase-1/2.1b-organization-security-services.md#pending-decisions-2026-12-28-the-aggregator-and-the-cis-conformance-pack); [project review](../reviews/project-review-2026-12-27.md), finding `1a`) | Partly implemented |
| 5.37 Documented operating procedures | Yes | Setup guides and the [runbook index](../runbooks.md) | Partly implemented |

### People controls

| Control | Applies | Implemented by | Status |
|---|---|---|---|
| 6.1 Screening | No | No staff: one operator | Not applicable |
| 6.2 Terms and conditions of employment | No | No staff: one operator | Not applicable |
| 6.3 Information security awareness, education and training | Yes | The policy and runbooks read at each yearly review; tabletop exercises (step 7.14) | Planned |
| 6.4 Disciplinary process | No | No staff: one operator | Not applicable |
| 6.5 Responsibilities after termination or change of employment | No | No staff: one operator | Not applicable |
| 6.6 Confidentiality or non-disclosure agreements | No | No staff; suppliers' confidentiality is in their terms ([supplier register](suppliers.md)) | Not applicable |
| 6.7 Remote working | Yes | Remote access only over WireGuard ([ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md), step 0.3) | Implemented |
| 6.8 Information security event reporting | Yes | Alerts to Slack and declaring an incident ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md), step 4.4): Alertmanager's alerts to the Slack channels built in step 4.4; the incident runbooks still being written ([runbook index](../runbooks.md)) | Partly implemented |

### Physical controls

| Control | Applies | Implemented by | Status |
|---|---|---|---|
| 7.1 Physical security perimeters | Yes | The equipment is in one room of a private home; theft or damage is risk R12 in the [risk register](risk-register.md) | Implemented |
| 7.2 Physical entry | Yes | A private home's locked entry; risk R12 | Implemented |
| 7.3 Securing offices, rooms and facilities | Yes | A private home; risk R12 | Implemented |
| 7.4 Physical security monitoring | Yes | No monitoring, accepted with risk R12; node disks are encrypted, and each node's firmware asks for its administrator password before setup or its one-time boot menu opens, so a USB stick cannot be started without it ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md#part-5-backups-and-bios-passwords)) | Implemented |
| 7.5 Protecting against physical and environmental threats | Yes | Surge protection ([ADR 1064](../phase-1-russetleaf-dev/adr/1064-server-power-surge-protection.md)) | Implemented |
| 7.6 Working in secure areas | No | No secure areas beyond the home | Not applicable |
| 7.7 Clear desk and clear screen | Yes | The screen locks after 60 minutes, and by hand whenever the operator leaves the workstation ([security policy](policy.md#acceptable-use); longer than the CIS Benchmark's 15 minutes, decision log 2026-12-22) | Implemented |
| 7.8 Equipment siting and protection | Yes | Surge protection ([ADR 1064](../phase-1-russetleaf-dev/adr/1064-server-power-surge-protection.md)) | Implemented |
| 7.9 Security of assets off-premises | Yes | The break-glass kit's copies and the security keys ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md)) | Implemented |
| 7.10 Storage media | Yes | The encrypted `RL-KIT` USB stick ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md)); the [disposal runbook](../runbooks/dispose-equipment.md) | Implemented |
| 7.11 Supporting utilities | Yes | Power without a UPS, risk accepted ([ADR 1064](../phase-1-russetleaf-dev/adr/1064-server-power-surge-protection.md)); improvement I1-14 | Implemented |
| 7.12 Cabling security | Yes | In-home cabling and powerline adapters ([ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md)) | Implemented |
| 7.13 Equipment maintenance | Yes | Firmware and BIOS updates in the [operations table](../phase-1-russetleaf-dev/plan.md#ongoing-operations-after-the-build) | Implemented |
| 7.14 Secure disposal or re-use of equipment | Yes | The [disposal runbook](../runbooks/dispose-equipment.md), to NIST SP 800-88 Rev. 2 | Implemented |

### Technological controls

| Control | Applies | Implemented by | Status |
|---|---|---|---|
| 8.1 User endpoint devices | Yes | The workstation's full-disk encryption, firewall, updates and screen lock ([workstation install guide](../phase-1-russetleaf-dev/setup/workstation-install.md)) | Implemented |
| 8.2 Privileged access rights | Yes | Security keys for `sudo`, with the operator kept out of the workstation's `docker` group so root has no route around the touch (decision log, 2026-12-27), break-glass access, no standing cluster-admin ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md)); the Google Workspace super administrator a separate admin-only account, `<name>-admin@russetleaf.dev`, with the daily account holding no admin role, and one super administrator, an accepted departure from Google's advice of more than one, compensated by self-recovery kept on and checked each quarter, current recovery email and phone, two security keys and Google's support-assisted, DNS-verified administrator recovery, which can take days (the kit's backup codes do not count for an account in Advanced Protection) ([ADR 1059](../phase-1-russetleaf-dev/adr/1059-google-workspace-identity.md), decision log 2026-12-27); in AWS, IAM Identity Center's `admin`, `read-only` and `break-glass` permission sets with time-limited sessions, and centralized root access, so member accounts have no root credentials and an SCP denies their root users outside a root session (step 2.0, [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md)); CI reaches AWS only through short-lived OIDC credentials, with the apply role only from the protected `apply` environment on `main`, after the operator's approval (step 2.1), and the plan role, which reads the state passphrase, only from the `plan` environment, after the operator's approval of each pull request's plan, and on `main` for the `opentofu-drift` workflow (decision log, 2026-12-27; `russetleaf-infra` pull request #88); once the change built on 2026-12-27 is applied, the SCPs also deny member accounts creating or tagging a SAML provider, a second identity provider beside IAM Identity Center, and creating an Identity Center account instance ([project review](../reviews/project-review-2026-12-27.md), finding `1c`; whether the denies join `ProtectIdentityCenterSAML` on every OU at once or form a new SCP, `ProtectIdentityProviders`, staged on Policy Staging first, is a decision pending) | Partly implemented |
| 8.3 Information access restriction | Yes | Least-privilege roles and policies ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md), step 4.7); in russetleaf-onprem, one scoped IAM user per cluster job under `/rl-onprem-cluster/`, each in a group holding a policy for its own bucket or secrets only, checked with the IAM policy simulator, and the database backups' key usable only by the backup, restore and staging users under its policy as written, not by the account's administrators directly ([step 2.3 spec](../specs/phase-1/2.3-aws-and-cloudflare-resources.md)), who can still rewrite that policy or create an access key for one of those users, a gap pending as decision 6 in the [step 2.5 spec](../specs/phase-1/2.5-disaster-recovery-copies.md#decisions) and recorded as [risk R34](risk-register.md) ([project review](../reviews/project-review-2026-12-27.md), finding `7a`); OpenTofu's state and its passphrase readable by CI only through the plan and apply roles of russetleaf-shared-services, the one account whose root module CI plans and applies, each limited to its own state keys ([step 2.1 spec](../specs/phase-1/2.1-opentofu-bootstrap.md), updated 2026-12-27); once the change built on 2026-12-27 is applied, the database backup, restore and staging users reach only the backup bucket's `mariadb/` prefix, its listing included ([project review](../reviews/project-review-2026-12-27.md), finding `7b`); once the replica-recovery change built on 2026-12-27 is applied, the user `rl-onprem-db-physical-backup` reaches only the sibling prefix `mariadb-physical/`, which holds the physical backups with every database user's password hash, out of the other three users' reach ([ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md)) | Partly implemented |
| 8.4 Access to source code | Yes | Organization two-factor authentication, protected `main`, signed commits ([ADR 1060](../phase-1-russetleaf-dev/adr/1060-github-organization-and-gitlab-group.md), step 1.1) | Implemented |
| 8.5 Secure authentication | Yes | Security keys on every account that supports them ([account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md)); Git to GitHub and GitLab only over SSH with the security keys, enforced by Git's address rewriting and a Claude Code hook ([workstation YubiKey guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md); risk R18) | Implemented |
| 8.6 Capacity management | Yes | Monitoring: Prometheus' node, pod and volume metrics and the chart's capacity alerts (step 4.4); the capacity plan (step 8.7) | Partly implemented |
| 8.7 Protection against malware | Yes | ClamAV on the workstation (step 1.2: files at the top level of Downloads scanned when opened, not as they land, and not in its subfolders, tested with the EICAR file; the home folder weekly); signed images, Falco, GuardDuty Malware Protection ([ADR 1017](../phase-1-russetleaf-dev/adr/1017-intrusion-detection-and-prevention.md)); GuardDuty with S3 Protection in every account (step 2.1b) | Partly implemented |
| 8.8 Management of technical vulnerabilities | Yes | Renovate, scanners (from step 5.1), deadlines by severity ([ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md)), the reporting contact in `security.txt` ([security policy](policy.md#reporting-a-vulnerability)), on the docs site; russetleaf.dev's own file comes with step 5.2's image; until then the site has none, a recorded departure from RFC 9116 (improvement I1-67; decision log, 2026-12-27; [project review](../reviews/project-review-2026-12-27.md), finding `9o`) | Partly implemented |
| 8.9 Configuration management | Yes | OpenTofu and GitOps, with drift checks ([ADR 1052](../phase-1-russetleaf-dev/adr/1052-opentofu-instead-of-terraform.md), step 3.1); the on-premises cluster's whole Talos configuration in `russetleaf-infra/envs/onprem` (step 2.2); every root module's state in one encrypted, versioned S3 bucket (step 2.1); the GitHub organization's Actions policy, rulesets and environments in `russetleaf-infra/envs/github`, applied only by CI from the pull request's saved plan after approval in `apply`, with a weekly drift plan reported to `#rl-security` ([step 2.4 spec](../specs/phase-1/2.4-russetleaf-infra-ci.md)) | Partly implemented |
| 8.10 Information deletion | Yes | Retention and erasure (step 5.12), S3 lifecycle rules ([ADR 1042](../phase-1-russetleaf-dev/adr/1042-s3-versioning-lifecycle-and-storage-classes.md); on russetleaf-onprem's buckets since step 2.3) | Partly implemented |
| 8.11 Data masking | Yes | The staging data scrub (step 5.6) | Planned |
| 8.12 Data leakage prevention | Yes | Secret scanning with push protection (step 1.1); egress network policies (step 6.3) | Partly implemented |
| 8.13 Information backup | Yes | Backups with object lock and off-site copies ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md), steps 2.5, 4.5); once the replica-recovery change built on 2026-12-27 is applied, physical backups that MariaDB Operator takes only to rebuild a broken replica, which are not part of disaster recovery ([ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md)); the bucket's replication to the Backup account ([step 2.5](../specs/phase-1/2.5-disaster-recovery-copies.md)) copies them too unless its rule is filtered to `mariadb/`, which step 2.5 decides | Planned |
| 8.14 Redundancy of information processing facilities | Yes | The three-node cluster ([ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md); step 2.2, tested with one node shut down), availability levels ([ADR 1014](../phase-1-russetleaf-dev/adr/1014-availability-levels.md)) | Partly implemented |
| 8.15 Logging | Yes | In AWS, one organization trail of every account's management events and the data events of the state bucket and the database backups (step 2.3), with log file validation, delivered to Log Archive in a bucket with Object Lock (governance mode, 365 days) that `ProtectLogArchiveBuckets` keeps from being changed or emptied; the trail's and Config's KMS keys, `alias/rl-org-cloudtrail` and `alias/rl-org-config`, kept from deletion, disabling, key policy changes, grants and rotation being turned off, and their aliases from being deleted or moved, by everyone but the two accounts' apply roles, by a new SCP, `ProtectLogKeys` (built 2026-12-27; on Policy Staging when the change is applied, and on the real OUs after its rollout, [improvement I1-64](../phase-1-russetleaf-dev/improvements.md); [project review](../reviews/project-review-2026-12-27.md), finding `1d`); and AWS Config recording every supported resource type in every account (step 2.1b); on `rl-onprem`, Loki and Alloy ([ADR 1005](../phase-1-russetleaf-dev/adr/1005-loki-alloy-for-logs.md), step 4.6); planned: WordPress's access log records the visitor's address from `CF-Connecting-IP`, trusted only from the configured proxy range (steps 5.1 and 7.9; the range is pending the operator's decision) | Partly implemented |
| 8.16 Monitoring activities | Yes | Monitoring and alerting on `rl-onprem`: Prometheus, Alertmanager to Slack, the dead man's switch and the outside uptime check (step 4.4); in AWS, GuardDuty and Security Hub CSPM (FSBP and CIS v5.0.0) in every account, IAM Access Analyzer's organization analyzer, and their findings and every break-glass or root sign-in posted to `#rl-security` and `#rl-critical` (step 2.1b), and, once the change built on 2026-12-27 is applied, every session of the break-glass permission set's role, from the console or the CLI, from its STS `AssumeRoleWithSAML` record in the account it opens ([project review](../reviews/project-review-2026-12-27.md), finding `1f`); detections as code ([ADR 1058](../phase-1-russetleaf-dev/adr/1058-security-detections-as-code.md), later steps); three FSBP controls suppressed for the on-premises media distribution only, by a Security Hub automation rule with its reason (CloudFront.4: no origin failover on the Free plan; CloudFront.5: legacy logging unavailable on the Free plan and incompatible with the project's buckets, the bucket's server access logs recording every cache miss instead; CloudFront.17: public images have no authentication by design; [step 5.2 spec](../specs/phase-1/5.2-wordpress-deployment.md#decisions), decision 7A) | Partly implemented |
| 8.17 Clock synchronization | Yes | UTC from named time sources ([security policy](policy.md#time), [ADR 1062](../phase-1-russetleaf-dev/adr/1062-time-zones.md)): the router from Cloudflare's time servers ([server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md), step 1.2); the nodes from `time.cloudflare.com`, Talos's default (step 2.2) | Partly implemented |
| 8.18 Use of privileged utility programs | Yes | Talos has no shell or SSH, and its API answers only the server network and WireGuard (step 2.2); debugging access is restricted ([ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md)) | Partly implemented |
| 8.19 Installation of software on operational systems | Yes | Only through GitOps and admission policies (step 3.1, step 6.1) | Planned |
| 8.20 Networks security | Yes | The server network (step 0.3), Cilium ([ADR 1027](../phase-1-russetleaf-dev/adr/1027-cilium-cni.md)) with WireGuard between the nodes, each node's host firewall with the default action `block`, and the policy keeping pods off the nodes' control ports (step 2.2); the default VPCs deleted in every enabled Region of every AWS account, and VPC Block Public Access in both directions on every account by the declarative policy for EC2 (step 2.0) | Partly implemented |
| 8.21 Security of network services | Yes | Cloudflare's edge and the tunnel, opened from inside the cluster with post-quantum key exchange; the admin hostnames behind Cloudflare Access ([ADR 1044](../phase-1-russetleaf-dev/adr/1044-cilium-gateway-api.md), [step 4.3 spec](../specs/phase-1/4.3-gateway-and-tunnel.md)), and, once the change built on 2026-12-27 is applied, cloudflared refusing an admin request through the tunnel without a valid Access token for that hostname's application; a request that reaches the gateway directly, from a pod, the server network or WireGuard, passes neither check until step 6.3 admits ingress to the gateway from cloudflared only ([project review](../reviews/project-review-2026-12-27.md), finding `3a`; risk R26); the WAF and rate limits (step 2.3) | Partly implemented |
| 8.22 Segregation of networks | Yes | A separate server network ([ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md), step 0.3); network policies (step 6.3) | Partly implemented |
| 8.23 Web filtering | Yes | Egress allowed only to named destinations (step 6.3) | Planned |
| 8.24 Use of cryptography | Yes | The [cryptography inventory](cryptography.md), with the move to post-quantum algorithms; encryption at rest and in transit ([ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md), [ADR 1054](../phase-1-russetleaf-dev/adr/1054-opentofu-state-and-plan-encryption.md)), the internal PKI ([ADR 1028](../phase-1-russetleaf-dev/adr/1028-internal-pki.md); its CA built in step 4.2, the certificates that use it from step 4.5); the nodes' disks in LUKS2 with keys sealed to each node's TPM under Secure Boot (step 2.2); the database backups under their own KMS key and the site's mail signed with DKIM (step 2.3) | Partly implemented |
| 8.25 Secure development life cycle | Yes | Required checks in CI and pre-commit, specs and reviews (step 1.1, [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)); in `russetleaf-infra`, every plan checked before it is applied by Checkov, the tag and Region check and IAM Access Analyzer (`tools/check_plan.py`), tested 2026-12-25 with a deliberately insecure change ([step 2.4 spec](../specs/phase-1/2.4-russetleaf-infra-ci.md)); in `russetleaf-gitops`, the `manifests` job (what Argo CD would apply, schema-checked by kubeconform and scanned by Checkov) is a required check (decision log, 2026-12-27; `russetleaf-infra` pull request #87) | Partly implemented |
| 8.26 Application security requirements | Yes | The design's security sections; the OWASP ASVS mapping (step 8.5) | Planned |
| 8.27 Secure system architecture and engineering principles | Yes | Defense in depth ([ADR 1032](../phase-1-russetleaf-dev/adr/1032-defense-in-depth.md)) | Implemented |
| 8.28 Secure coding | Yes | The bash script standard ([ADR 1048](../phase-1-russetleaf-dev/adr/1048-bash-script-standard.md)), linters and Opengrep | Partly implemented |
| 8.29 Security testing in development and acceptance | Yes | Scanners in CI, ZAP in the promotion gate (step 5.7) | Planned |
| 8.30 Outsourced development | Yes | AI assistance under review ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)) | Implemented |
| 8.31 Separation of development, test and production environments | Yes | Local, ci, staging and production environments ([ADR 1029](../phase-1-russetleaf-dev/adr/1029-on-demand-staging.md), step 5.4) | Planned |
| 8.32 Change management | Yes | [ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md) | Implemented |
| 8.33 Test information | Yes | Scrubbed staging data and test credentials (steps 5.4, 5.6) | Planned |
| 8.34 Protection of information systems during audit testing | Yes | Read-only scans (Prowler, Kubescape) run with read-only roles ([ADR 1007](../phase-1-russetleaf-dev/adr/1007-prowler-not-threatmapper.md), [ADR 1003](../phase-1-russetleaf-dev/adr/1003-kubescape-cli-not-operator.md)); kube-bench, which needs host access, runs as short-lived Jobs in its own privileged namespace with a named Kyverno exception, `kube-bench-host-access` (step 7.2, [ADR 3001](../phase-3-aws-russetleaf-dev/adr/3001-kube-bench-eks-only.md)) | Planned |

## NIST CSF 2.0 categories

### Govern (GV)

| Category | Implemented by | Status |
|---|---|---|
| GV.OC Organizational Context | The [overview](../overview.md) and the policy's scope ([security policy](policy.md#scope)) | Implemented |
| GV.RM Risk Management Strategy | The [risk register](risk-register.md)'s scoring, treatment and review | Implemented |
| GV.RR Roles, Responsibilities, and Authorities | [Security policy](policy.md#roles-and-responsibilities) | Implemented |
| GV.PO Policy | [Security policy](policy.md) | Implemented |
| GV.OV Oversight | The monthly risk review and the yearly self-assessment, in the [operations table](../phase-1-russetleaf-dev/plan.md#ongoing-operations-after-the-build) | Implemented |
| GV.SC Cybersecurity Supply Chain Risk Management | The [supplier register](suppliers.md); the image supply chain ([ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md)) | Partly implemented |

### Identify (ID)

| Category | Implemented by | Status |
|---|---|---|
| ID.AM Asset Management | The disaster recovery plan's asset inventory; the [supplier register](suppliers.md) | Implemented |
| ID.RA Risk Assessment | The [risk register](risk-register.md), the [threat model](threat-model.md), vulnerability scanners | Partly implemented |
| ID.IM Improvement | The improvements list, postmortems, the weekly progress review | Implemented |

### Protect (PR)

| Category | Implemented by | Status |
|---|---|---|
| PR.AA Identity Management, Authentication, and Access Control | Security keys, Workspace identity, least privilege ([ADR 1033](../phase-1-russetleaf-dev/adr/1033-identity-and-access.md), [ADR 1059](../phase-1-russetleaf-dev/adr/1059-google-workspace-identity.md)) | Partly implemented |
| PR.AT Awareness and Training | The yearly policy review; tabletop exercises (step 7.14) | Planned |
| PR.DS Data Security | Encryption, backups and object lock ([ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md), [ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)): encryption at rest built (the nodes' disks in step 2.2, the buckets and the database-backup key in step 2.3, the [cryptography inventory](cryptography.md)); the backups and their copies planned (steps 2.5 and 4.5) | Partly implemented |
| PR.PS Platform Security | Talos, signed images, updates within deadlines ([ADR 1011](../phase-1-russetleaf-dev/adr/1011-update-strategy.md), [ADR 1035](../phase-1-russetleaf-dev/adr/1035-platform-security.md)); containerd's default AppArmor profile on the Talos nodes (step 6.1, [ADR 1015](../phase-1-russetleaf-dev/adr/1015-process-allow-listing.md)) | Partly implemented |
| PR.IR Technology Infrastructure Resilience | The three-node cluster, network segmentation, power ([ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md), [ADR 1040](../phase-1-russetleaf-dev/adr/1040-server-network-and-wireguard.md), [ADR 1064](../phase-1-russetleaf-dev/adr/1064-server-power-surge-protection.md)) | Partly implemented |

### Detect (DE)

| Category | Implemented by | Status |
|---|---|---|
| DE.CM Continuous Monitoring | Monitoring and alerting (step 4.4); GuardDuty in every account (step 2.1b); Falco (a later step, [ADR 1017](../phase-1-russetleaf-dev/adr/1017-intrusion-detection-and-prevention.md)) | Partly implemented |
| DE.AE Adverse Event Analysis | Security detections as code ([ADR 1058](../phase-1-russetleaf-dev/adr/1058-security-detections-as-code.md), step 7.15) | Planned |

### Respond (RS)

| Category | Implemented by | Status |
|---|---|---|
| RS.MA Incident Management | The incident process ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)): the first incident runbooks written ([runbook index](../runbooks.md)), the rest planned | Partly implemented |
| RS.AN Incident Analysis | Forensics and postmortems ([ADR 1045](../phase-1-russetleaf-dev/adr/1045-container-forensics.md), [ADR 1023](../phase-1-russetleaf-dev/adr/1023-reliability-practice.md)) | Planned |
| RS.CO Incident Response Reporting and Communication | The incident thread; breach notification (step 5.12) | Planned |
| RS.MI Incident Mitigation | The incident runbooks (step 7.14) | Planned |

### Recover (RC)

| Category | Implemented by | Status |
|---|---|---|
| RC.RP Incident Recovery Plan Execution | The disaster recovery plan and drills ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md), step 7.10) | Planned |
| RC.CO Incident Recovery Communication | The incident thread and the site's maintenance notice (step 7.14) | Planned |

## References

- NIST: ["The NIST Cybersecurity Framework (CSF) 2.0"](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) (the functions and categories), checked 2026-12-01
- NIST: ["800-53-Rev5-to-ISO 27001-2022 Informative Reference Details"](https://csrc.nist.gov/projects/olir/informative-reference-catalog/details?referenceId=155) and its [crosswalk spreadsheet](https://csrc.nist.gov/csrc/media/Projects/olir/documents/submissions/sp800-53r5-to-iso-27001-mapping-2022-OLIR-2023-10-12-UPDATED.xlsx) (the free NIST mapping of SP 800-53 Rev. 5 to ISO/IEC 27001:2022, version 1.0.0; the Annex A control numbers, for 91 of the 93 controls: it maps no SP 800-53 control to 7.6 or 8.34; ISO/IEC 27001 itself is sold and was not read), checked 2026-12-27
- ISMS.online: ["ISO 27001:2022 Annex A Explained"](https://www.isms.online/iso-27001/annex-a-2022/) (the Annex A control titles, and the numbers of 7.6 and 8.34), checked 2026-12-27
