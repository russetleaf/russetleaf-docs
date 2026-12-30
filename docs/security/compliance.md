# Compliance scope

Which compliance frameworks RussetLeaf follows, how far, and where the evidence for each is kept; and which frameworks do not apply, with the reason. It is the scope document of [ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md), written in [Phase 1 step 5.12](../phase-1-russetleaf-dev/plan.md#step-512-compliance-scope-and-privacy-gdpr-basics), and is reviewed with the record of processing, quarterly and whenever a component or plugin is added ([Ongoing operations](../phase-1-russetleaf-dev/plan.md#ongoing-operations-after-the-build)).

> [!NOTE]
> This document records the project's own reading of the frameworks. It is not legal advice, and no framework here is certified or audited.

## Frameworks that apply

| Framework | How far | What it covers | Evidence |
|---|---|---|---|
| **CIS Benchmarks** | Followed | CIS Kubernetes Benchmark (kube-bench, Trivy Operator's compliance reports, the Talos hardening notes), CIS AWS Foundations Benchmark (Security Hub CSPM in every account), CIS Docker Benchmark (Trivy's check on each image) | The [statement of applicability](controls-matrix.md), which step 8.5 links to each report |
| **GDPR** | Followed in practice; its territorial reach is stated in [the GDPR's reach](#the-gdprs-reach) | The privacy notice on russetleaf.dev, the [record of processing](../privacy/record-of-processing.md) with its processors list and retention schedule, the data-subject request runbook (`docs/runbooks/data-subject-request.md` in `russetleaf-gitops`), the [personal data breach runbook](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/runbooks/personal-data-breach.md), and no tracking: no analytics, no cookies or browser storage for anonymous visitors, nothing loaded from other domains | The record of processing; the cookie and third-party check in `russetleaf-wordpress` CI and the staging gate; the erasure log and the breach record (kept outside the public repository; where the breach record is kept is pending the operator's decision, [step 5.12 spec](../specs/phase-1/5.12-compliance-and-privacy.md#pending-the-operator), decision 16) |
| **MITRE ATT&CK** | For detection coverage | Each detection (Falco rules, Kubernetes audit alerts, GuardDuty finding types, Hubble drops, CrowdSec) mapped to the ATT&CK for Containers techniques it covers, with the gaps accepted or planned | `docs/security/attack-coverage.md` (steps 7.1 and 7.15) |
| **NIST guidance** | As a reference, not a certification | The Cybersecurity Framework 2.0 functions and categories, with SP 800-190 (application container security) and SP 800-218 (the Secure Software Development Framework) as checklists | The [statement of applicability](controls-matrix.md), completed in step 8.5 |

The [statement of applicability](controls-matrix.md) also lists every control of ISO/IEC 27001:2022 Annex A, as the structure of the project's control matrix, not as a claim of conformity: no certification is sought ([ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md), "Formal certification").

## The GDPR's reach

RussetLeaf is run from the United States by one person, the operator, who is the controller of the site's personal data. The GDPR reaches a controller outside the European Union only when it offers goods or services to people in the Union, or monitors their behavior there (Article 3(2)). The European Data Protection Board's [Guidelines 3/2018 on the territorial scope of the GDPR](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-32018-territorial-scope-gdpr-article-3-version_en) (the final version of November 12, 2019) read both tests narrowly enough that they likely do not reach this site:

- **Offering services:** the Guidelines quote the GDPR's Recital 23, "whereas the mere accessibility of the controller's, processor's or an intermediary's website in the Union … or the use of a language generally used in the third country where the controller is established, is insufficient to ascertain such intention" (Recital 23, as quoted on page 17). The site is in English only, is not directed at any country in the Union, and offers nothing for sale.
- **Monitoring:** "The EDPB does not consider that any online collection or analysis of personal data of individuals in the EU would automatically count as 'monitoring'", while "Online tracking through the use of cookies or other tracking techniques" does (page 20). The site does no tracking, and uses its logs only for security and operations.

So the project's position is that Article 3(2) likely does not apply, and no representative in the Union is named (Article 27). The project **follows the GDPR in practice all the same**: the notice, the record, the retention schedule, the request and breach runbooks and the absence of tracking are what the GDPR asks of a site like this one, and cost little. In the breach runbook, notifying a European supervisory authority is the project's voluntary policy, not a duty it accepts ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27).

The position is checked again under [ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md)'s **When to revisit**: analytics or other tracking, content directed at people in the Union (a translation, prices in euros, a service for them), a newsletter or user accounts reopen it.

## Other laws on personal data

- **New York's breach notification law** (General Business Law §899-aa), given as one example of a residents' law: it protects the private information of New York residents, whoever holds it, so it can apply to any site whose commenters or users include New York residents. It covers an email address only "in combination with a password or security question and answer", so a leak of commenters' email addresses alone is not a breach under it. The statute does not mention password hashes; the project's conservative reading treats a leak of the database's password hashes with the users' email addresses as a breach under it (a notification position pending the operator's decision, [step 5.12 spec](../specs/phase-1/5.12-compliance-and-privacy.md)). Its notices and timing are in the [personal data breach runbook](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/runbooks/personal-data-breach.md#new-yorks-rule).
- **The European rule on cookies** (Article 5(3) of Directive 2002/58/EC, the Directive on privacy and electronic communications), which covers cookies and similar technologies (local and session storage, IndexedDB): anonymous visitors get none from the site, so no consent banner is needed. Cloudflare may set its strictly necessary cookies (`__cf_bm`, `cf_clearance`), and WordPress sets its commenter cookies only for a commenter who ticks the opt-in box on the comment form.

## Frameworks that do not apply

| Framework | Why not | If it ever applied |
|---|---|---|
| **HIPAA** | No health data is collected or held | The encryption, audit logging and access controls carry over; AWS's Business Associate Addendum would be needed, and only HIPAA-eligible AWS services could hold the data |
| **PCI DSS** | No card data: nothing is sold | A hosted payment page (for example Stripe Checkout) keeps card data off the site, so it stays in the smallest PCI DSS self-assessment category, SAQ A |
| **SOC 2, ISO/IEC 27001 certification** | No customers or contracts require an audit | The statement of applicability already applies the controls; an audit would add evidence collection and an auditor |

## References

- European Data Protection Board: ["Guidelines 3/2018 on the territorial scope of the GDPR (Article 3) - version adopted after public consultation"](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-32018-territorial-scope-gdpr-article-3-version_en) and its [PDF](https://www.edpb.europa.eu/system/files/documents/files/file1/edpb_guidelines_3_2018_territorial_scope_after_public_consultation_en_1.pdf) (pages 17–20 quoted), checked 2026-12-28
- European Data Protection Board: ["Data breaches"](https://www.edpb.europa.eu/sme/assess-the-risks/data-breaches_en), checked 2026-12-27
- New York State: ["Section 899-AA, Notification; person without valid authorization has acquired private information"](https://www.nysenate.gov/legislation/laws/GBS/899-AA), checked 2026-12-28
- Stripe: ["What is PCI DSS compliance?"](https://stripe.com/guides/pci-compliance) (Checkout integrations qualify for SAQ A), checked 2026-12-27
- AWS: ["HIPAA Compliance"](https://aws.amazon.com/compliance/hipaa-compliance/), checked 2026-12-27
