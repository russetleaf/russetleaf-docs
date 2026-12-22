# Supplier register

Every outside service RussetLeaf depends on: what it holds or does, how critical it is, what assurance it publishes, and how the project carries on without it, as ISO/IEC 27001:2022 Annex A controls 5.19 to 5.23 and the NIST Cybersecurity Framework 2.0's Cybersecurity Supply Chain Risk Management category (GV.SC) expect. It is part of the governance set up in [Phase 1 step 1.2](../phase-1-russetleaf-dev/plan.md#step-12-security-and-risk-governance), and the processors of visitors' personal data are also listed in the record of processing (step 5.12).

- **Criticality:** **high**, the site or the project stops without it; **medium**, a capability is lost until it returns or is replaced; **low**, an inconvenience.
- **Assurance:** where the supplier publishes its certifications and audit reports; the certifications found there are recorded at the first yearly review, not assumed. The software the project runs (Talos, Kubernetes, WordPress and the platform components) is covered by the image supply chain ([ADR 1013](../phase-1-russetleaf-dev/adr/1013-image-supply-chain.md)) and the [threat model](threat-model.md), not here.
- **Review:** yearly, when a supplier is added or its terms change, and when a supplier has an incident that affects the project. Risk R10 in the [risk register](risk-register.md) covers losing a supplier.

| Supplier | What it holds or does | Criticality | Where its assurance is published | If it is lost |
|---|---|---|---|---|
| **AWS** | The Organization and its accounts: backups, media storage, Secrets Manager, email sending, the security services (GuardDuty, Security Hub CSPM, Config, CloudTrail, IAM Access Analyzer, and Amazon Q Developer in chat applications, which posts their alerts to Slack), the OpenTofu state ([ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md)) | High | AWS Artifact, in the management account | Restore from the copies held at Cloudflare R2 ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)); rebuild the accounts from OpenTofu |
| **Bitwarden** | Every credential, and the project's vault ([security policy](policy.md)) | High | Bitwarden's compliance page | The encrypted vault export and the printed break-glass kit ([break-glass kit setup guide](../phase-1-russetleaf-dev/setup/break-glass-kit.md)) |
| **Cloudflare** | DNS and the registration of russetleaf.dev, the tunnel to the cluster, the WAF, R2 backup copies | High | Cloudflare's trust hub | DNS and registration transfer to another registrar; the site is reachable only through the tunnel, so a replacement ingress is a new design decision |
| **GitHub** | Every repository, the issues and the board, CI, the container registry, GitHub Pages for the docs site | High | GitHub's trust center | The GitLab mirrors of every repository ([ADR 1060](../phase-1-russetleaf-dev/adr/1060-github-organization-and-gitlab-group.md)); CI and the registry move with them |
| **Google Workspace** | The project's identity and email, sign-in to the other services ([ADR 1059](../phase-1-russetleaf-dev/adr/1059-google-workspace-identity.md)) | High | Google's compliance reports manager | Each service's own recovery (security keys, recovery codes in the break-glass kit); email moves with the domain at Cloudflare |
| **The internet provider** | The site's internet connection | High | None published | The site is down until it returns; risk R9 in the [risk register](risk-register.md) |
| **GitLab** | The private mirrors of every repository | Medium | GitLab's trust center | Another mirror host; the repositories remain on GitHub and in the clones |
| **Slack** | Alerts, deploy notifications and the incident threads | Medium | Slack's trust center | Alerts by email to the Workspace address until another chat service is set up |
| **The outside monitoring services** | The uptime check and the dead man's switch for alerting ([Slack and monitoring setup guide](../phase-1-russetleaf-dev/setup/slack-and-monitoring.md)) | Medium | The services' published security pages | Another monitoring service; until then, outages are noticed only by visiting the site |
| **Sidero Labs** | Image Factory: the signed Talos images the nodes install and upgrade from, and the Secure Boot keys the nodes trust ([ADR 1067](../phase-1-russetleaf-dev/adr/1067-talos-secure-boot-keys.md)) | Medium | Sidero Labs' security page | The nodes keep running; upgrades wait, or images are built and signed with the project's own keys through Talos's `imager` |
| **Microsoft** | OneDrive, which holds one encrypted copy of the break-glass kit | Low | Microsoft's service trust portal | The other copies of the kit (Google Drive, the printed copy) |

## References

- NIST: ["The NIST Cybersecurity Framework (CSF) 2.0"](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) (GV.SC Cybersecurity Supply Chain Risk Management), checked 2026-12-01
- ISO/IEC 27001:2022, *Information security, cybersecurity and privacy protection: Information security management systems: Requirements*, Annex A controls 5.19 to 5.23 (a paid standard; not quoted here)
