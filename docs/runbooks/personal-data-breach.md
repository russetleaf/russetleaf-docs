# Runbook: a personal data breach

> [!IMPORTANT]
> Drafted on 2026-12-28, before the step 5.12 build. Its text was checked by the verifier on 2026-12-28; it is not yet rehearsed in a tabletop. Where the breach record is kept, and for how long, is pending the operator's decision ([step 5.12 spec](../specs/phase-1/5.12-compliance-and-privacy.md#pending-the-operator), decision 16). Where this runbook itself lives, in this repository and on the docs site or in `russetleaf-gitops` as [ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md) places runbooks, is also pending the operator (the same spec, decision 20); until that answer, the file stays here, left out of the docs site (`exclude_docs` in `mkdocs.yml`, no `nav` entry) and linked by its full GitHub URL, and it moves if the answer places it in `russetleaf-gitops`. This is the project's own procedure, not legal advice.

## Summary

A **personal data breach** is any security incident that destroys, loses, alters, discloses or gives access to personal data without authority: a leaked database dump, a compromised WordPress admin, logs exposed to the public, a lost workstation holding an export, a processor's breach that reaches the project's data. The [record of processing](../privacy/record-of-processing.md) lists every kind of personal data the project holds and where.

The order is fixed: **contain** the incident first, through `incident-response.md` in `russetleaf-gitops` and the runbook for the cause; then **assess** what personal data was involved and the risk to the people it belongs to; **record** it, always; and **notify** where the assessment calls for it, within the deadlines below. Notifying a European supervisory authority is the project's **voluntary policy**, not a duty it accepts: the GDPR likely does not reach the site ([compliance scope](../security/compliance.md#the-gdprs-reach)), but the project follows its practice. New York's law applies to its own residents ([New York's rule](#new-yorks-rule)).

## Symptoms

- A security incident under any runbook of the [security incidents](../runbooks.md#security-incidents) group touches a place in the record of processing: the database, its backups or exports, the logs, the media bucket, Slack.
- A credential that reads personal data leaks: the database restore key of `rl-onprem-db-restore`, the database passwords, an admin's Google Account ([credential leak runbook](credential-leak.md)).
- A processor reports a breach affecting the project's account (AWS, Cloudflare, GitHub, Google, Slack).
- Someone reports seeing another person's data on the site, or the project's data elsewhere.

## Impact

| What was exposed | Likely risk to the people | Severity |
|---|---|---|
| Users' email addresses with their password hashes (a database dump, the database itself) | High: where New York residents are affected, a New York breach as well on the project's conservative reading (the statute does not mention hashes; the reading is pending the operator's decision); people may reuse the password elsewhere | SEV1 |
| The email addresses, IP addresses and names of people who commented, in bulk | Risk: spam, phishing aimed at them, a link between a person and their address | SEV2 |
| An export zip sent to the wrong person, or readable by others | Risk to that one person; high if the zip reached someone who knows them | SEV2 |
| Visitors' IP addresses in logs, for a few days | Usually unlikely to result in a risk | SEV3 |
| An encrypted copy whose key was not exposed (an `age`-encrypted R2 copy, an SSE-KMS dump) | Unlikely to result in a risk: the data is unintelligible without the key | SEV3 |

The severities are those of `incident-response.md`; the higher of this table and the incident's own severity applies.

## Checks

1. **Note the time the operator became aware** of the breach: the deadlines run from it: 72 hours for the EU authorities, and each affected state's own deadline (New York's 30 days where New York residents are affected).
2. **Contain first,** through `incident-response.md` and the runbook for the cause (the [credential leak runbook](credential-leak.md), `wordpress-compromise.md`, `compromised-container.md`, `cluster-compromise.md`); preserve evidence before deleting anything.
3. **Assess,** for the breach record:
    - which kinds of personal data, from the record of processing, and in which places;
    - roughly how many people, and where they live, as far as it can be told (a comment's IP address and language are weak signs, not proof);
    - whether the data was encrypted, and whether its key was exposed too;
    - whether it was only exposed, or also changed or lost;
    - the likely consequences for the people, and whether the risk is **none**, **some** or **high**.

## Likely causes

- **A leaked credential** that reads personal data: the database restore or backup keys, the database passwords, an admin's Google Account or a session cookie ([credential leak runbook](credential-leak.md)).
- **A compromised WordPress site or container** that can read the database or the media bucket (`wordpress-compromise.md`, `compromised-container.md`).
- **A misconfiguration** that makes private data public: an export left in the media distribution's readable prefix, a log or bucket opened to the internet, a debug page or backup file served by the site.
- **A mistake by the operator:** an export or reply sent to the wrong address, a copy of personal data left on a lost or shared device.
- **A processor's breach** that reaches the project's account or data (AWS, Cloudflare, GitHub, Google, Slack).

## Fixes

### Record the breach

Every breach is recorded, notified or not, as GDPR Article 33(5) asks: the facts, its effects, the assessment above, the decisions on notifying with their reasons, and the action taken. The record holds personal data and incident details, so it is kept **outside the public repository**; where, and for how long, is pending the operator's decision ([step 5.12 spec](../specs/phase-1/5.12-compliance-and-privacy.md#pending-the-operator), decision 16). A breach that is not notified keeps its record with the reason it was not.

### Notify the data protection authorities

The project's voluntary policy, as above. Notify **as soon as possible and within 72 hours** of becoming aware, unless the breach is unlikely to result in a risk to the people; a notice sent later gives the reason for the delay.

- **Which authorities:** a controller with no establishment in the European Union notifies the supervisory authority of every member state whose residents are affected (European Data Protection Board, Guidelines 9/2022). The authorities and their contact details are on the Board's [members page](https://www.edpb.europa.eu/about-edpb/about-edpb/members_en).
- **What the notice says:** the nature of the breach (the kinds of data, and the approximate number of people and records), the contact point (`privacy@russetleaf.dev`), the likely consequences, and the measures taken or proposed, including those that reduce the harm. What is not known within 72 hours follows later, in phases; the first notice is not held back for it.

### Tell the people affected

When the risk to them is **high**, tell the people affected without undue delay, by email from `privacy@russetleaf.dev`, in plain language: what happened, what data, the likely consequences, what the project has done, and what they can do (for example, change a password used elsewhere). They need not be told individually when the data was encrypted and its key not exposed, or when later measures have removed the high risk; where telling each would take disproportionate effort, a public notice on russetleaf.dev replaces it.

### New York's rule

Each American state's breach-notification law protects that state's residents, wherever the site's operator is; the laws of the states where the affected people live apply. New York's is set out below as one worked example; it is not the only one that covers online credentials (California's Civil Code §1798.82, for example, also covers "a username or email address, in combination with a password or security question and answer"). The other states' laws that apply are assessed at the time and kept with the breach record outside the public repo.

New York's General Business Law §899-aa protects its residents' "private information", which includes "a user name or e-mail address in combination with a password or security question and answer" that would permit access to an online account; an email address alone is not covered. When it applies:

- **Notify the New York residents affected** in the most expedient time possible and without unreasonable delay, and within **30 days** of discovering the breach, unless a law enforcement agency determines that notice would impede a criminal investigation.
- **Notify the state:** the attorney general, the department of state and the division of state police, about the timing, content and distribution of the notices and the approximate number of people affected, with a copy of the template of the notice sent to the people affected; and the consumer reporting agencies when more than 5,000 New York residents are notified at one time.
- **An inadvertent disclosure by someone authorized** that the operator reasonably determines is not likely to result in misuse of the information, or financial harm to the people affected, or emotional harm in the case of an unknown disclosure of online credentials, needs no notice, but the determination is **documented in writing and kept for at least five years**; when it concerns more than 500 New York residents, it is sent to the attorney general within 10 days.

### Afterwards

- Reset or rotate anything the breach exposed, as the cause's runbook says.
- Review the record of processing: a breach often shows data kept longer, or in more places, than needed.
- Write a postmortem, as for any SEV1 or SEV2 incident.

## Escalation

- **Residents of another state or country** whose laws are not covered here: take legal advice before the deadlines above run out.
- **A processor's breach:** ask the processor for the facts this runbook's assessment needs, and keep its notice with the breach record.
- **Law enforcement:** a law enforcement agency's determination that notice would impede a criminal investigation, which delays New York's notices, is recorded with who determined it and until when.

## Related

- [Record of processing](../privacy/record-of-processing.md).
- Data-subject request runbook: `docs/runbooks/data-subject-request.md` in `russetleaf-gitops`.
- [Credential leak runbook](credential-leak.md).
- [Compliance scope](../security/compliance.md).
- [ADR 1036](../phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy.md): the GDPR basics.

## References

- European Data Protection Board: ["Data breaches"](https://www.edpb.europa.eu/sme/assess-the-risks/data-breaches_en) (72 hours; notices in phases; telling individuals when the risk is high; recording every breach), checked 2026-12-28
- European Data Protection Board: ["Members"](https://www.edpb.europa.eu/about-edpb/about-edpb/members_en) (the supervisory authorities), checked 2026-12-28
- European Data Protection Board: Guidelines 9/2022 on personal data breach notification under GDPR (notification by a controller not established in the Union), read through the step 5.12 spec's verifier check, checked 2026-12-27
- California Public Law (a secondary copy of the code, "updated Jan. 1, 2026"): ["California Civil Code Section 1798.82"](https://california.public.law/codes/civil_code_section_1798.82) (online credentials in the definition of personal information), checked 2026-12-28; official text to be confirmed on [California Legislative Information](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.82)
- New York State: ["Section 899-AA, Notification; person without valid authorization has acquired private information"](https://www.nysenate.gov/legislation/laws/GBS/899-AA), checked 2026-12-28
