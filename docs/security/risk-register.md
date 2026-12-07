# Risk register

Every known risk to RussetLeaf's systems, information and delivery, with how it is treated, as ISO/IEC 27001:2022 (clauses 6.1.2 and 6.1.3, risk assessment and treatment) and the NIST Cybersecurity Framework 2.0 (Risk Management Strategy, GV.RM, and Risk Assessment, ID.RA) expect. It is part of the governance set up in [Phase 1 step 1.2](../phase-1-russetleaf-dev/plan.md#step-12-security-and-risk-governance), under the [security policy](policy.md).

## How risks are scored and reviewed

- **Likelihood** (L), over the next year: 1 rare, 2 unlikely, 3 possible, 4 likely, 5 almost certain.
- **Impact** (I), if it happens: 1 negligible (no visible effect), 2 minor (a few hours of the operator's time), 3 moderate (the site down for hours, or days of rework), 4 major (data lost or exposed, or the site down for days), 5 severe (an account or the whole site lost, or personal data breached).
- **Score** = L × I: 1–4 low, 5–9 medium, 10–16 high, 20–25 critical. A high or critical risk needs a treatment that reduces it, or an acceptance recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log).
- **Treatment:** reduce (controls), accept (with the reason), transfer (to a supplier or insurer) or avoid (stop the activity).
- **Residual score:** the score once the treatment's controls are in place. While a control is still planned, the risk's score stays as assessed.
- **Owner:** the operator, for every risk, as the project has one operator ([security policy](policy.md#roles-and-responsibilities)).
- **Review:** security and operational risks monthly, in the maintenance window, with the month's changes ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)); project risks weekly, in the progress review. A new risk is added when a decision, incident, change or finding reveals one.

## Security and operational risks

| ID | Risk | L | I | Score | Treatment | Controls | Residual | Next review |
|---|---|---|---|---|---|---|---|---|
| R1 | **A project account is taken over** (GitHub, Google Workspace, AWS root, Cloudflare, Bitwarden) | 2 | 5 | 10 | Reduce | Security keys on every account, Advanced Protection, the break-glass kit ([account sign-in setup guide](../phase-1-russetleaf-dev/setup/account-sign-in.md), [ADR 1056](../phase-1-russetleaf-dev/adr/1056-aws-root-mfa-two-security-keys.md)); the lost-access runbook (step 4.7) | 5 | 2027-01-04 |
| R2 | **A credential leaks** (a token, key or secret in a repo, log or chat) | 2 | 5 | 10 | Reduce | Secret scanning with push protection, gitleaks in pre-commit and CI, scheduled rotation ([ADR 1061](../phase-1-russetleaf-dev/adr/1061-credential-rotation.md)); the credential-leak runbook (step 4.2) | 5 | 2027-01-04 |
| R3 | **The supply chain is compromised** (a dependency, action, image or tool) | 3 | 4 | 12 | Reduce | Pinned versions and digests, Renovate's minimum release age, the Actions allow-list, signed images with SBOMs ([ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md)); the supply-chain runbook (step 7.14) | 6 | 2027-01-04 |
| R4 | **A WordPress plugin or core vulnerability is exploited** | 3 | 4 | 12 | Reduce | WPScan and Trivy, security releases within 48 hours, the WAF, a read-only image and admission policies (steps 5.1, 6.1); the WordPress-compromise and emergency-vulnerability runbooks (step 7.14) | 6 | 2027-01-04 |
| R5 | **Data is lost** (database corruption, a failed restore, a deleted bucket) | 2 | 5 | 10 | Reduce | Backups with object lock, copies in another account and provider, restore drills ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md), steps 4.5, 2.5, 7.10) | 4 | 2027-01-04 |
| R6 | **A change breaks the site** | 4 | 3 | 12 | Reduce | Change management through pull requests with checks, ci and staging, rollback runbooks ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md), [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md)) | 6 | 2027-01-04 |
| R7 | **A node fails** | 3 | 3 | 9 | Reduce | Three-node highly available cluster ([ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md)); the replace-node runbook and drill (step 7.11) | 3 | 2027-01-04 |
| R8 | **A power event restarts the whole cluster** | 3 | 3 | 9 | Accept | Surge protection, the cold-start runbook (step 7.11); an uninterruptible power supply is improvement I1-14 ([ADR 1064](../phase-1-russetleaf-dev/adr/1064-server-power-surge-protection.md)) | 9 | 2027-01-04 |
| R9 | **The site's internet connection fails** | 3 | 3 | 9 | Accept | The outside uptime check alerts; a second site is Phase 3's aws.russetleaf.dev | 9 | 2027-01-04 |
| R10 | **A supplier is lost or unavailable** (an outage, a closed account, a changed plan) | 2 | 4 | 8 | Reduce | GitLab mirrors of every repo, exit plans in the [supplier register](suppliers.md), backups outside the supplier ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)) | 4 | 2027-01-04 |
| R11 | **The workstation is compromised or lost** | 2 | 5 | 10 | Reduce | Full-disk encryption, security keys for SSH and `sudo`, signed software sources, automatic updates, ClamAV, no secrets in files ([security policy](policy.md)) | 5 | 2027-01-04 |
| R12 | **The site's equipment is stolen or damaged** | 1 | 4 | 4 | Reduce | Encrypted node disks, backups held off site ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)), the [disposal runbook](../runbooks/dispose-equipment.md) | 3 | 2027-01-04 |
| R13 | **Visitors' personal data is exposed** | 2 | 4 | 8 | Reduce | Minimal collection, encryption, the privacy basics and breach runbook (step 5.12) | 4 | 2027-01-04 |
| R14 | **An AI assistant makes a harmful change or gives wrong steps** | 3 | 3 | 9 | Reduce | Supervised work with review of every change, Claude Code's permission settings, the verifier for every procedure, rework tracked ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)) | 6 | 2027-01-04 |
| R15 | **AWS costs run over budget** | 2 | 2 | 4 | Reduce | The monthly budget alert ([AWS management account setup guide](../phase-1-russetleaf-dev/setup/aws-management-account.md)), OpenCost (step 7.3) | 2 | 2027-01-04 |
| R16 | **A security advisory reaches the operator late,** because GitHub starts scheduled workflow runs late or drops them (the `advisory-feed` workflow ran once in its first 20 hourly slots, 2026-12-04) | 4 | 2 | 8 | Accept | Each run posts every day since the last successful one, up to seven ([Slack setup guide, Part 5](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md#part-5-security-advisories-in-rl-security)); RSS for Kubernetes and WordPress does not depend on GitHub. From 2026-12-04 to 2026-12-07 GitHub ran the schedule about three times a day, never more than about 10 hours apart, and no day was missed; an outside trigger was rejected (decision log, 2026-12-07) | 4 | 2027-01-04 |
| R17 | **Encrypted data recorded today is decrypted later,** when RSA or elliptic-curve cryptography is broken ("harvest now, decrypt later"; NIST deprecates both after 2030, and ONCD, NSA and CISA urged a faster move on 2026-12-02) | 2 | 4 | 8 | Reduce | The [cryptography inventory](cryptography.md): symmetric encryption at rest everywhere; post-quantum hybrid key exchange where offered (SSH, browser TLS); the copies in Cloudflare R2, the only long-lived data that would have been encrypted to an elliptic-curve key, encrypted with `age` to a post-quantum hybrid key from step 2.5 (decision log, 2026-12-07) | 4 | 2027-01-04 |

## Project risks

| ID | Risk | L | I | Score | Treatment | Controls | Residual | Next review |
|---|---|---|---|---|---|---|---|---|
| P1 | **The schedule slips** past the roadmap's latest dates | 4 | 3 | 12 | Reduce | Time tracking and the weekly progress review, which re-baselines the roadmap when off track ([roadmap](../phase-1-russetleaf-dev/roadmap.md#tracking-and-reporting)) | 6 | 2026-12-14 |
| P2 | **The scope grows** without the estimates following | 4 | 3 | 12 | Reduce | A decision that adds scope raises the step's estimate in the same change (decision log, 2026-12-01) | 6 | 2026-12-14 |
| P3 | **The operator is unavailable** for weeks (one operator, no second approver) | 3 | 4 | 12 | Accept | Documents written for a build from scratch, the break-glass kit, a part-time pace; with one operator there is no stand-in | 12 | 2026-12-14 |
| P4 | **The documents drift from what is built** | 3 | 3 | 9 | Reduce | Each step updates its documents and the statement of applicability in the same pull request; the yearly self-assessment | 6 | 2026-12-14 |

## References

- NIST: ["The NIST Cybersecurity Framework (CSF) 2.0"](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) (GV.RM Risk Management Strategy, ID.RA Risk Assessment), checked 2026-12-01
- ISO/IEC 27001:2022, *Information security, cybersecurity and privacy protection: Information security management systems: Requirements*, clauses 6.1.2 and 6.1.3 (a paid standard; not quoted here)
