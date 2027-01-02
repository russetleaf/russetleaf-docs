# AI provider evaluation

The procedure that decides whether a new AI model, provider, plan or agent harness meets the project's criteria before it is adopted, and where it knowingly departs from them. It applies to every AI supplier: a hosted model API, a subscription plan, a CLI agent, a gateway or router in front of other providers, and a self-hosted open-weight model. Its first user is the provider-neutral verifier `rl-verify`, whose spec was merged in [pull request #1160](https://github.com/russetleaf/russetleaf-docs/pull/1160) ([`rl-verify` spec](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/specs/phase-1/rl-verify.md)). The first candidate is **OpenAI ChatGPT Plus**, at $20 a month, used through the Codex CLI by `rl-verify`, the supplier the operator chose as `rl-verify`'s provider ([`rl-verify` spec](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/specs/phase-1/rl-verify.md#decisions), decision 5, answered C on 2027-01-01) and listed, pending this evaluation, in the [supplier register](suppliers.md)'s OpenAI row; its record is owed before `rl-verify` is adopted. Other candidates named so far: another Claude model or plan, OpenRouter, the OpenAI API with a key, and a self-hosted open-weight model. Amazon Kiro was a candidate and is set aside. The [worked example](#worked-example-the-openai-chatgpt-plan-and-its-command-line-client) below fills the criteria for ChatGPT Plus, as a starting point for its record. It extends the [supplier register](suppliers.md), which lists the suppliers once adopted, and is part of the governance set out in the [security policy](policy.md).

- **Owner:** the operator, who sets the thresholds in [Decisions](#decisions) and decides every departure.
- **Who runs it:** a coding agent fills in the record; the `verifier` agent checks every quote and value against its source; the operator answers the decision briefs it raises.
- **When:** before any AI supplier, model family, plan or harness is first used with the project's content; again when a supplier changes its price, plan, data-use terms or retention (the LLM03 scenario below), when it has an incident that affects the project, and at the supplier register's yearly review.
- **Status of the thresholds:** all six decisions were answered on 2027-01-01 (1: B, $40 a month across the AI suppliers added by this procedure, with a hard stop; 2: B, no training, by contract terms or an opt-out setting checked quarterly; 3: A, retention of 30 days at most; 4: B, closed as an [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception with a fallback order; 5: B, a different model family preferred, with that fallback order; 6: B, a per-run usage figure with the hard stop of Decision 1), in [Decisions](#decisions). A criterion whose value is not found is recorded as **unknown**, never as **meets**.
- **What this page owns, and what the `rl-verify` spec owns:** this page owns the monthly ceiling across AI suppliers, the training and retention rules, the rule on closed models and clients, the model-family rule and the method that measures the volume of changes. The change classes and the scope tiers (`small`, `standard` and `full`) are the `rl-verify` spec's ("The scope policy"), and which tier `rl-verify` uses is that spec's decision 7; this page measures the classes and tiers as that spec defines them.

## What counts as a candidate

- **A new supplier** (OpenAI, OpenRouter): every criterion below.
- **A new model or plan from a supplier already in the register** (another Claude model, a change of Anthropic plan): every criterion below, since a plan decides which terms apply; the supplier register's Anthropic row records that consumer and commercial terms differ on training and retention.
- **A gateway or router** (OpenRouter, LiteLLM): the gateway itself, and each provider it may route a request to, since the request's content reaches both. A router whose routing cannot be pinned to evaluated providers is recorded as **unknown** on every criterion that depends on the provider.
- **A self-hosted open-weight model:** every criterion; cost is the hardware and power, data use and retention are the project's own, and the weights' license falls under the rule for downloaded weights in [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md).

## The standards

Every passage below was read on 2027-01-01 at the URL given. NIST SP 800-53 Revision 5 was read on csf.tools, a third-party site that reproduces NIST's text, because the official catalog pages did not return the text to the agent's fetch tool.

- **NIST SP 800-53 Rev. 5, SA-9 External System Services** ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/)): "Require that providers of external system services comply with organizational security and privacy requirements and employ the following controls: [Assignment: organization-defined controls];" "Define and document organizational oversight and user roles and responsibilities with regard to external system services;" and "Employ the following processes, methods, and techniques to monitor control compliance by external service providers on an ongoing basis: [Assignment: organization-defined processes, methods, and techniques]." Its discussion: "External system services are provided by an external provider, and the organization has no direct control over the implementation of the required controls or the assessment of control effectiveness."
- **NIST SP 800-53 Rev. 5, SR-6 Supplier Assessments and Reviews** ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/)): "Assess and review the supply chain-related risks associated with suppliers or contractors and the system, system component, or system service they provide [Assignment: organization-defined frequency]." Its discussion: "An assessment and review of supplier risk includes security and supply chain risk management processes, foreign ownership, control or influence (FOCI), and the ability of the supplier to effectively assess subordinate second-tier and third-tier suppliers and contractors."
- **NIST SP 800-53 Rev. 5, SR-3(1) Diverse Supply Base** ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-3/sr-3-1/)): "Employ a diverse set of sources for the following system components and services: [Assignment: organization-defined system components and services]."
- **NIST SP 800-53 Rev. 5, SC-29 Heterogeneity** ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/)): "Employ a diverse set of information technologies for the following system components in the implementation of the system: [Assignment: organization-defined system components]." Its discussion: "Such diversity protects against common mode failures, including those failures induced by supply chain attacks."
- **NIST CSF 2.0, GV.SC** ([NIST CSWP 29](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf), the text as csf.tools reproduces it, [csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)):
    - GV.SC-06: "Planning and due diligence are performed to reduce risks before entering into formal supplier or other third-party relationships"
    - GV.SC-07: "The risks posed by a supplier, their products and services, and other third parties are understood, recorded, prioritized, assessed, responded to, and monitored over the course of the relationship"
    - GV.SC-10: "Cybersecurity supply chain risk management plans include provisions for activities that occur after the conclusion of a partnership or service agreement"
- **NIST AI 600-1, Generative AI Profile** ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf), read from the PDF's text):
    - Risk 12: "Value Chain and Component Integration: Non-transparent or untraceable integration of upstream third-party components, including data that has been improperly obtained or not processed and cleaned due to increased automation from GAI; improper supplier vetting across the AI lifecycle; or other issues that diminish transparency or accountability for downstream users."
    - GOVERN 6.1: "Policies and procedures are in place that address AI risks associated with third-party entities, including risks of infringement of a third-party's intellectual property or other rights."
    - GV-6.1-005: "Implement a use-cased based supplier risk assessment framework to evaluate and monitor third-party entities' performance and adherence to content provenance standards and technologies to detect anomalies and unauthorized changes; services acquisition and value chain risk management; and legal compliance."
    - GV-6.1-007: "Inventory all third-party entities with access to organizational content and establish approved GAI technology and service provider lists."
    - GV-6.1-009 (part): "Update and integrate due diligence processes for GAI acquisition and procurement vendor assessments to include intellectual property, data privacy, security, and other risks." and "Assess GAI vendors, open-source or proprietary GAI tools, or GAI service providers against incident or vulnerability databases."
    - GOVERN 6.2: "Contingency processes are in place to handle failures or incidents in third-party data or AI systems deemed to be high-risk."
    - GV-6.2-001: "Document GAI risks associated with system value chain to identify over-reliance on third-party data and to identify fallbacks."
    - GV-6.2-004: "Establish policies and procedures for continuous monitoring of third-party GAI systems in deployment."
    - GV-6.2-006: "Establish policies and procedures to test and manage risks related to rollover and fallback technologies for GAI systems, acknowledging that rollover and fallback may include manual processing."
    - GV-6.2-007 (part): "Review vendor contracts and avoid arbitrary or capricious termination of critical GAI technologies or vendor services and non-standard terms that may amplify or defer liability in unexpected ways and/or contribute to unauthorized data collection by vendors or third-parties (e.g., secondary data use)."
- **OWASP Top 10 for LLM Applications 2025, LLM03:2025 Supply Chain** ([page](https://genai.owasp.org/llmrisk/llm032025-supply-chain/)): the risk "Unclear T&Cs and data privacy policies of the model operators lead to the application's sensitive data being used for model training and subsequent sensitive information exposure."; the scenario "An LLM operator changes its T&Cs and Privacy Policy to require an explicit opt out from using application data for model training, leading to the memorization of sensitive data."; the mitigations "Carefully vet data sources and suppliers, including T&Cs and their privacy policies, only using trusted suppliers." and "Regularly review and audit supplier Security and Access, ensuring no changes in their security posture or T&Cs."
- **OWASP Top 10 for LLM Applications 2025, LLM01 Prompt Injection** ([page](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)): "Indirect prompt injections occur when an LLM accepts input from external sources, such as websites or files."; the mitigations "Restrict the model’s access privileges to the minimum necessary for its intended operations." and, under "Define and validate expected output formats", "Specify clear output formats, request detailed reasoning and source citations, and use deterministic code to validate adherence to these formats."
- **ISO/IEC 27001:2022, Annex A controls 5.19 to 5.23:** the standard is sold, and no public source that quotes the controls' text as the standard's own wording was found. Pages searched on 2027-01-01: UpGuard's and Advisera's pages on control 5.19 (both paraphrase it), the DQS guide to controls 5.19 to 5.23 (refused the fetch with HTTP 403), and a web search whose one quotation came from an uploaded copy of unknown origin, not used. The controls are cited by number and title, checked against the free NIST mapping of SP 800-53 Rev. 5 to ISO/IEC 27001:2022 that the [supplier register](suppliers.md#references) cites: 5.19 Information security in supplier relationships, 5.20 Addressing information security within supplier agreements, 5.21 Managing information security in the ICT supply chain, 5.22 Monitoring, review and change management of supplier services, 5.23 Information security for use of cloud services.

**How the procedure uses them:** SA-9 and SR-6 leave the controls and the frequency to the organization ("organization-defined"); the criteria below and the thresholds in [Decisions](#decisions) are those assignments. GV.SC-06 and GV-6.1-009 make the evaluation a due-diligence step before adoption; GV.SC-07, GV-6.2-004 and LLM03's "Regularly review" make it recur; GV-6.1-007 makes its output an approved-provider entry in the supplier register; GV.SC-10, GV-6.2-001, GV-6.2-006, SR-3(1) and SC-29 are the exit and diversity criteria; LLM01 is the containment criterion.

## The procedure

1. **Open the record.** On a branch, create `docs/security/ai-provider-evaluations/<supplier>-<product>.md` (for example `openai-chatgpt-plus.md`) from the [record template](#record-template), with the candidate's name, the role it is evaluated for (the verifier, a coding agent, the Phase 2 summarizer) and the date.
2. **Read every source.** For each criterion in the [criteria](#criteria) table, read the supplier's current pages (pricing, terms, data-use and privacy pages, documentation) and record the value, the URL, the date read and a word-for-word quote where the value rests on a sentence. A value seen only in a search result is marked "(seen only in search)"; a value not found is "not found", with the pages searched; a value the agent infers from a page rather than reads on it is marked "(inference)". Never fill a value from memory.
3. **Project the use.** Compute the candidate's monthly use and cost at each scope tier with the [projection method](#projection-method). Where a per-run figure cannot be known from the documentation, a pilot measures it:
    1. **Raise a pilot brief first,** in the fixed form (step 6), before anything is bought or created: the plan and its cost in money for the pilot's month, the credential the pilot needs (its kind, scope, expiry and revocation, from C9), and where it is stored (a Bitwarden item named by the [naming standard](../standards/naming.md#bitwarden), such as `OpenAI russetleaf - API key`). A new credential and a new cost are the operator's decisions (`AGENTS.md`, "Ask the operator first").
    2. **Once the operator has answered, and has created and stored the key,** check it as the [documentation style guide's setup-guide rules](../standards/documentation.md#setup-guides) require of every Bitwarden item: the item is found by its exact name, and the key works when used once (one pilot run that returns an answer). The key is read into the operator's own terminal, never shown to or pasted into an agent's session (`AGENTS.md`, "Never").
    3. **Run at least 10 runs** on a mix of the classes, with the project's content that is already Public only (the public repositories' merged diffs), and record the measured figures.
4. **Give each criterion a result:** **meets** (the value satisfies the threshold or rule named in the table), **departs** (it does not), or **unknown** (the value was not found, or could not be confirmed without the pilot).
5. **Have the verifier check the record.** The `verifier` agent reads every URL and confirms each quote and value; the coding agent compares the verifier's quotes with the record, not its summary.
6. **Raise each departure as its own decision brief,** in the fixed form of [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md) ("Decision briefs") and the `decision-brief` skill: the problem, the standard quoted (the passages above, and the supplier's own text), at least two options, and a recommendation with its reasons. An **unknown** on a criterion that decides adoption is a departure until it is resolved. The briefs go in the record's Decisions section and in the queue of briefs.
7. **Update the governance in the same pull request,** each marked pending until the operator answers the briefs:
    - a row in the [supplier register](suppliers.md) (what it holds or does, criticality, assurance, exit);
    - the [information classification](policy.md#information-classification)'s **Internal** row and the [acceptable use](policy.md#acceptable-use) section, naming the supplier and the terms under which Internal information may reach it, as the security policy's decision 1 sets out (answered A on 2027-01-01: Internal information may reach an AI tool whose recorded configuration meets the policy);
    - the [threat model](threat-model.md): the trust boundary the supplier adds (the project's content leaving the workstation or CI for the supplier), its data flow and its threats;
    - the [statement of applicability](controls-matrix.md): the evidence for ISO/IEC 27001:2022 controls 5.19 to 5.23 and NIST CSF 2.0 GV.SC that the record gives;
    - a row in the [risk register](risk-register.md) for each accepted departure, as an accepted deviation with the requirement that makes it necessary, that it is used only for that, and the controls that limit it;
    - when the candidate is not open source, an exception in [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md), a row in its exceptions table and a section written out in full in the structure of the Claude exception of draft [pull request #1155](https://github.com/russetleaf/russetleaf-docs/pull/1155): **What is used**, **Why it is not open source**, **Open-source alternatives**, **Why it is kept** and **What limits the dependence**;
    - for each credential the supplier needs, its Bitwarden item named by the [naming standard](../standards/naming.md#bitwarden), with a check step right after the step that creates it (found by its exact name, and works when used once), in the setup guide that creates it;
    - the design's cost table and the overview's monthly total when the candidate adds a recurring cost;
    - a row in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log) recording the operator's answers, the date and the reason.
8. **Adopt only after every brief is answered.** The pull request is a draft until then; nothing sends the project's content to the candidate before it merges, except a pilot under step 3 that the operator has approved in its brief and that sends Public content only.
9. **Re-evaluate** at the triggers under **When** above: rerun steps 2 to 7 for the criteria the change touches, and record the new date in the record.

## Criteria

Each criterion gives how it is measured, where the evidence comes from, and the threshold or rule its result is judged against. Each threshold names the decision in [Decisions](#decisions) that set it.

| ID | Criterion | How it is measured | Evidence | Threshold or rule |
|---|---|---|---|---|
| C1 | Plan price | Price per month or per token for the plan the project would use, with tax treatment | The supplier's pricing page | At most $40 a month, before tax, together with every other AI supplier added by this procedure (Decision 1, answered B) |
| C2 | Overage and hard cap | What happens when the plan's allowance runs out: automatic overage, prepaid top-ups, or a stop; whether a cap can be set, and by whom | Pricing page and billing documentation | A hard stop at or below the $40 a month ceiling, set by the project; a candidate without one departs (Decision 1, answered B) |
| C3 | Projected monthly use and cost per scope tier | The [projection method](#projection-method) | The project's Git history and the supplier's price list; the pilot's measured figures | The projected cost at the tier in use, with every other AI supplier added by this procedure, at most $40 a month (Decision 1, answered B) |
| C4 | Usage metering | Whether usage can be read by a program (an API, a per-run figure in the output, a usage command with a documented format) or only in a web console; how fresh the figure is | Documentation of the CLI, API and billing portal | Each run reports its tokens or credits where the adapter can read them; `rl-verify` keeps a ledger of runs and usage, compared with the supplier's bill at the monthly review; the hard stop of Decision 1 (C2) applies, in the three layers defined under Decision 1's answer in [Decisions](#decisions) (Decision 6, answered B) |
| C5 | Training on inputs | Whether the supplier may train on the content sent, under the plan the project would use; the opt-out and whether it holds for automated use | Data-use and privacy pages, terms of service | No training on the project's content, under terms that exclude it or with the opt-out setting off; the setting confirmed to cover automated use and checked at each quarterly review; an opt-out whose scope for automated runs is undocumented is unknown (Decision 2, answered B) |
| C6 | Retention | Days the content is kept, for service and for abuse detection; human review | Data-use and privacy pages | 30 days at most, abuse-detection retention included; longer, or not stated, departs (Decision 3, answered A) |
| C7 | Where data goes | Regions of processing and storage; every sub-processor or upstream model provider a request reaches | Data-use pages, the router's provider list | The [information classification](policy.md#information-classification): Secret information never goes to an AI tool; Internal information only as the policy's decision 1 sets out (answered A on 2027-01-01: with the tool's recorded configuration) |
| C8 | License and openness | Open weights under an OSI-approved license, open-source harness, or closed; the license of the client the project installs | The license file or page | [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md): not open source needs a recorded exception; a closed model or client meets once its exception is recorded in that ADR, with the role's fallback order of C16 (Decision 4, answered B) |
| C9 | Authentication and key storage | The credential the project would hold (short-lived through OIDC or minted per call, or a long-lived key), its scope, expiry and revocation, and where it is stored | Authentication documentation | A new credential is always the operator's decision (`AGENTS.md`, "Ask the operator first", security); a secret never passes through an agent's session (`AGENTS.md`, "Never"); a Bitwarden item with a check step (step 7) |
| C10 | Terms on automation and harnesses | Whether scripted use is allowed, and whether the plan may be used through the project's own wrapper or a gateway | Terms of service, plan FAQ | The candidate is usable only through an adapter its terms allow; a restriction decides the adapter kind in C16 |
| C11 | Supply chain of the client | How the client is installed (signed repository, pinned version with checksum, or a script piped to a shell), release signing, and the supplier's incident history | Installation documentation; the supplier's advisories; GitHub advisories | The [security policy](policy.md#acceptable-use)'s acceptable use: software comes only from signed repositories or pinned versions with checksums, or after a recorded decision |
| C12 | Published assurance | Certifications and audit reports | The supplier's trust center | Recorded, as the supplier register does; no threshold |
| C13 | Containment of untrusted input | Whether the model's tools can be limited to read-only, sandboxed, and kept from the network and from credentials; whether its output can be held to a format the entry point validates (LLM01) | CLI and API documentation; the pilot | Read-only tools, no credentials in the session ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)); output validated against the entry point's schema |
| C14 | Capability fit | Tool use; web access (needed to check quotes against their sources); JSON or schema-constrained output; context size; model pinning, and whether the answer names the model that gave it; the supplier's models per task type (code, specs, documents) | Model and CLI documentation; the pilot | Set by the role: for the verifier, the `rl-verify` spec's requirements |
| C15 | Model family | The family of each model the candidate may answer with, and whether automatic routing can send a request to the writer's family | Model documentation | The main model pinned to a non-Anthropic family, and each run checks the model that answered; while it is unavailable, Decision 4's fallback order (C16) applies, each run marked in its report with the model that answered, or as unconfirmed where the output names none (Decision 5, answered B) |
| C16 | Exit | How it is swapped out: an HTTP adapter through one OpenAI-compatible endpoint, or a CLI adapter; data or state held by the supplier; notice and contract end; the fallback while it is down | Terms; the `rl-verify` adapter design | An exit path, and the role's fallback order, recorded before adoption (GV.SC-10, GV-6.2-006): an open-weight adapter first, then Claude, each run marked in its report with the model that answered, then by hand under the same rules and checks, or Claude Code through Amazon Bedrock after a recorded decision; the fallback tested at each yearly review (Decision 4, answered B) |

## Projection method

The volume is measured by `tools/ai_provider_volume.py`, whose docstring holds the rules and whose tests are in `tools/tests/test_ai_provider_volume.py`, so anyone can reproduce the figures. Its rules:

- **What is a pull request:** a commit on the first-parent line of `origin/main` (`git log --first-parent`) whose subject ends with "(#N)", the mark GitHub gives a squash merge; a commit without the mark (a direct push before the rulesets) is not counted.
- **The period:** from `--since` to `--until`, each a date at midnight New York time (`America/New_York`, [ADR 1062](../phase-1-russetleaf-dev/adr/1062-time-zones.md)), by the commit date, which is the merge time of a squash merge.
- **Size:** lines added plus deleted against the first parent. A renamed file (Git's rename detection, `-M`) is classed by both its old and its new path, as the merge gate does, with the lines Git reports for it; a binary file counts toward the class but adds no lines, and the number of binary files is printed.
- **Class,** by the `rl-verify` spec's classifier: **production** when a changed path matches the repository's `.github/merge-gate-paths.txt`, read from `origin/main` with the merge gate's own matcher (`tools/check_merge_gate.py`). A filled **Change** section also makes a change production, but pull-request bodies are not in the Git history, so the production count is a lower bound; and the lists were added on 2026-12-30, so today's list is applied to the whole period. Otherwise the highest kind any changed path reaches: **code** (every file that is not Markdown), **spec** (`docs/specs/`, every `docs/**/adr/` folder, and a phase plan `docs/phase-*/plan.md`, which holds the decision log), **procedure** (Markdown under `docs/**/setup/` or `docs/**/runbooks/`, and the [runbook index](../runbooks.md)), then **docs** (every other Markdown file). Docs pull requests that touch `docs/security/` are counted apart, as a subset of docs.
- **Median and p90:** the median is the middle size (the mean of the two middle sizes for an even count); the p90 is the nearest-rank 90th percentile.
- **Fetch first:** `--fetch` runs `git fetch origin` in each clone before counting; without it, the figures are as of each clone's last fetch, and the tool prints each `origin/main` commit and its date.

Run from the `russetleaf-docs` clone, with the four public repositories cloned beside it:

```bash
python3 tools/ai_provider_volume.py --fetch --since 2026-12-01 --until 2027-01-01 \
    ../russetleaf-docs ../russetleaf-gitops ../russetleaf-infra ../russetleaf-wordpress
```

Measured for December 2026, across `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`, on 2027-01-01. The clones could not be fetched that day (the SSH connection was closed), so the figures are as of each clone's last fetch, earlier on 2027-01-01; the last merge each `origin/main` shows is of 2026-12-30, so any merge of 2026-12-31 not yet fetched is missing. Rerun with `--fetch` to reproduce them in full.

| Class | Pull requests | Lines changed | Median lines | p90 lines |
|---|---|---|---|---|
| production | 277 | 89,097 | 71 | 618 |
| code | 132 | 27,692 | 137 | 490 |
| spec | 630 | 27,161 | 24 | 101 |
| procedure | 35 | 1,870 | 10 | 88 |
| docs | 82 | 814 | 4 | 23 |
| of docs: `docs/security/` | 21 | 320 | 12 | 34 |
| **Total** | **1,156** | **146,634** | 28 | 245 |

All 630 spec pull requests are in `russetleaf-docs`, where a change that records a decision also edits a phase plan, which holds the decision log and is classed as a spec; how many spec pull requests are spec only because of the plan was not measured. November 2026 is not used as a lower figure: only 25 of its commits carry the squash-merge mark, since most of the month's work reached `main` before the rulesets required pull requests.

**Scope tiers,** the `rl-verify` spec's sets of changes a reviewer is run on (which tier `rl-verify` uses is that spec's decision 7):

| Tier | What is reviewed | Runs a month (December) | Median lines | p90 lines |
|---|---|---|---|---|
| `small` | Production changes only | 277 | 71 | 618 |
| `standard` | Production, and code, specs and procedures that are not production | 1,074 | 31.5 | 261 |
| `full` | Every change | 1,156 | 28 | 245 |

**Tokens per run,** for a supplier priced by token: `input = F + t × L`, `output = O`, where `F` is the fixed context of a run (instructions, the rules and spec it reads, tool results), `L` the lines changed, `t` the tokens per changed line including surrounding context, and `O` the answer. Monthly tokens at a tier are the sum over its runs, `N × F + t × ΣL + N × O`. `F`, `t` and `O` are measured in the pilot (step 3), from the supplier's own per-run usage figures; no value is assumed here. Monthly cost is the tokens times the price per token on the supplier's price list read that day.

**Credits per run,** for a supplier priced by credits whose cost per run is not documented: the break-even figure is the plan's monthly credits divided by the tier's runs, the most a run may use on average before the plan runs out. The pilot's measured average is compared with it, and any excess is priced at the supplier's overage or top-up rate.

**Other runs:** the verifier's current work also checks procedures and quotes outside pull requests; those runs are not in the Git history, and are counted from the agents' reports in `russetleaf-agent-state` when a candidate is evaluated for that work.

## Record template

Copy this into the record file, one row per criterion, in the order of the [criteria](#criteria) table.

```markdown
# AI provider evaluation: <supplier> <product>

- **Role evaluated for:** <the verifier, a coding agent, the summarizer>
- **Plan evaluated:** <plan name and tier>
- **Evaluated:** <YYYY-MM-DD>, by <agent or person>; verifier check <YYYY-MM-DD>
- **Thresholds in force:** <the Decisions of the AI provider evaluation page and their answers>

| ID | Criterion | Value (quoted where it rests on a sentence) | Source URL | Date read | Result |
|---|---|---|---|---|---|
| C1 | Plan price | <value> | <url> | <YYYY-MM-DD> | <meets, departs or unknown> |

## Projection

<the tier table with runs, tokens or credits, and cost>

## Decisions

<one decision brief per departure, in the fixed form>

## References

- OpenAI: ["Chat and file retention in ChatGPT"](https://help.openai.com/en/articles/8983778-chat-and-file-retention-policies-in-chatgpt), checked 2027-01-01
```

## Worked example: the OpenAI ChatGPT plan and its command-line client

> [!IMPORTANT]
> ChatGPT Plus is the supplier the operator chose as `rl-verify`'s provider ([`rl-verify` spec](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/specs/phase-1/rl-verify.md#decisions), decision 5, answered C on 2027-01-01). This section shows how each criterion is filled and judged, on that supplier; it is not the record. The record, `docs/security/ai-provider-evaluations/openai-chatgpt-plus.md`, is owed before `rl-verify` is adopted, and starts from these values. This example is not an evaluation the operator has accepted, and it raises no decision; the departures and unknowns it shows become the record's briefs. Every value was read on the pages named on 2027-01-01, except where a cell says it comes from the `rl-verify` spec's research of the same day; the `verifier` has not yet checked them for this page. The results are judged against the thresholds the operator set on 2027-01-01 in [Decisions](#decisions).

- **Role evaluated for:** the verifier (`rl-verify`), through its `codex` adapter (`codex exec`), on the workstation only.
- **Plan evaluated:** ChatGPT Plus, on an account used only by `rl-verify`, signed in with ChatGPT; the OpenAI API with a key is noted where it differs, since it is the `rl-verify` spec's fallback (decision 5's A).

| ID | Criterion | Value | Source URL | Date read | Result |
|---|---|---|---|---|---|
| C1 | Plan price | Plus: "$20" "/ month"; monthly plans; the page has no sentence about taxes | https://chatgpt.com/pricing | 2027-01-01 | Meets ($20 against the $40 ceiling, Decision 1, answered B); the tax treatment is not stated |
| C2 | Overage and hard cap | "You only pay for new credits when you confirm a purchase or use automatic reload."; "If automatic reload is available, go to Settings > Usage in ChatGPT or Usage & Billing in the Codex app to turn it on."; for Plus at the plan's limit: "Use personal credits if eligible, or wait for a reset." | https://help.openai.com/en/articles/12642688 | 2027-01-01 | Meets with no credits bought and automatic reload off, which the `rl-verify` setup guide checks (the plan then waits for its reset; Decision 1, answered B) |
| C3 | Projected use per tier | A flat price, so the cost does not grow with runs; the allowance is "local messages per five-hour period", given as ranges per model (for Plus, "18-150" for one model and "350-3,000" for another), and "These estimates are not fixed message limits; check your usage dashboard for current limits and reset times."; how many messages a `codex exec` run uses is not documented; runs per window in the table below; test run and pilot not run | https://learn.chatgpt.com/docs/pricing | 2027-01-01 | Unknown (whether the allowance covers the tier in use; the cost is within the ceiling at every tier) |
| C4 | Usage metering | With `--json`, "`stdout` becomes a JSON Lines (JSONL) stream."; the page's sample of the `turn.completed` event carries `"usage":{"input_tokens":24763,"cached_input_tokens":24448,"output_tokens":122,"reasoning_output_tokens":0}`; whether it does under a ChatGPT sign-in is not documented; "Local messages and cloud chats share your plan’s usage allowance." | https://learn.chatgpt.com/docs/non-interactive-mode and https://learn.chatgpt.com/docs/pricing | 2027-01-01 | Unknown (Decision 6, answered B: the `rl-verify` spec's test run, one real `codex exec --json` run on the account, confirms the token counts before the pilot; if they are missing, the spec switches to an API key) |
| C5 | Training on inputs | "When you use our services for individuals (Free, Plus, Pro), we may use your content to train our models."; "To opt out, turn off **Improve the model for everyone** under **Settings > Data controls** in ChatGPT."; "your ChatGPT model-training preference applies to your Codex conversations." | https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance | 2027-01-01 | Meets once the setting is off on the account and recorded, and checked at each quarterly review (Decision 2, answered B; the page names Codex conversations, so the setting's scope covers the CLI's runs); not yet recorded |
| C6 | Retention | "Regular and archived chats remain saved to your account until you delete them."; deleted chats are purged within 30 days, "unless the chat was already de-identified and disassociated from your account" or "OpenAI must retain it longer for security or legal obligations."; temporary chats: "OpenAI may keep a copy for up to 30 days for safety purposes."; neither page says how long Codex CLI conversations are kept, and the data controls FAQ names Codex only for the training preference | https://help.openai.com/en/articles/8983778-chat-and-file-retention-policies-in-chatgpt and https://help.openai.com/en/articles/7730893-data-controls-faq | 2027-01-01 | Departs (Decision 3, answered A: the retention of Codex CLI conversations under a ChatGPT sign-in is not stated, and saved chats are kept until deleted; a question for the supplier) |
| C7 | Where data goes | The regions of processing and storage are not stated on the pages read (the data controls FAQ, the chat retention article and the training article) | https://help.openai.com/en/articles/7730893-data-controls-faq | 2027-01-01 | Unknown (the policy's decision 1, answered A: Internal information needs the tool's recorded configuration, and none is recorded for this account yet) |
| C8 | License and openness | The client: "This repository is licensed under the Apache-2.0 License."; the models Codex answers with on the plan are OpenAI's hosted models (inference: the pages read publish no weights for them) | https://github.com/openai/codex and https://learn.chatgpt.com/docs/pricing | 2027-01-01 | The client meets; the model departs until an [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception is recorded (Decision 4, answered B); none is recorded for OpenAI |
| C9 | Authentication and key storage | A ChatGPT sign-in: "Codex caches login details locally in a plaintext file at `~/.codex/auth.json` or in your OS-specific credential store."; `cli_auth_credentials_store` chooses `file`, `keyring`, `auto` or `ephemeral`; "Codex refreshes tokens automatically during use before they expire"; no expiry stated; "run `codex logout` to clear the current credentials."; no short-lived or per-call credential for the plan found | https://learn.chatgpt.com/docs/auth | 2027-01-01 | Departs (a sign-in that lasts until signed out, where the agents' other credentials are minted per call); the credential itself is the operator's answer to the `rl-verify` spec's decision 5 (C: an account used only by `rl-verify`, its sign-in in the keyring) |
| C10 | Terms on automation and harnesses | The Terms of Use for individuals, under "What you cannot do": "Automatically or programmatically extract data or Output (defined below)."; the Codex pages list `codex exec` and "scriptable workflows" on Plus, and "API keys are still the recommended default for automation." (both from the `rl-verify` spec's research, not read again for this page); under the API key option, "Great for automation in shared environments like CI." | https://openai.com/policies/row-terms-of-use/ and https://learn.chatgpt.com/docs/pricing | 2027-01-01 | Unknown (whether the terms' "programmatically extract ... Output" reaches `codex exec` runs under a Plus sign-in, which OpenAI's own Codex pages offer on Plus; a question for the supplier; CLI adapter only, through OpenAI's own client, never a gateway) |
| C11 | Supply chain of the client | The README's install pipes `curl -fsSL https://chatgpt.com/codex/install.sh` to `sh`, or uses npm, Homebrew, or "the latest GitHub Release"; it mentions no signing, checksum or attestation; the `rl-verify` setup guide pins the release `rust-v0.180.0` from GitHub and does not use the install script, and how the download is checked is the `rl-verify` spec's decision 17, pending (HTTPS only, the release's `codex-package_SHA256SUMS`, or its Sigstore bundle verified with `cosign`) | https://github.com/openai/codex | 2027-01-01 | Unknown until the `rl-verify` spec's decision 17 is answered (a pinned version with a checksum meets the acceptable use rule; HTTPS alone needs that recorded decision) |
| C12 | Published assurance | Listed: "SOC 2 Type 2", "ISO/IEC 27001:2022" and others; the ISO/IEC 27001 certificate is "for OpenAI's API, ChatGPT Enterprise, and ChatGPT Edu services."; the 2026 SOC 2 Type 2 report names no products on the page; the consumer plans and Codex are not named | https://trust.openai.com/ | 2027-01-01 | Recorded (whether the consumer plans and Codex are in scope is not stated) |
| C13 | Containment | "By default, `codex exec` runs in a read-only sandbox."; in that mode "The agent can inspect files, but it can't edit files or run commands without approval."; which files it may read, and whether it reaches the network, are not stated; on Linux the sandbox uses `bubblewrap`; `--output-schema` requests "a final response that conforms to a JSON Schema."; whether `rl-verify` runs `codex exec` inside its own `bubblewrap` confinement that sees only the clone is the `rl-verify` spec's decision 13, pending (recommended A, that confinement) | https://learn.chatgpt.com/docs/non-interactive-mode and https://learn.chatgpt.com/docs/sandboxing | 2027-01-01 | Unknown until the build tests the read paths, the confinement and the schema check |
| C14 | Capability fit | A JSON Schema for the answer (`--output-schema`); JSON Lines events (`--json`), among them "web searches" as an item type, with no web search flag on the page; the model pinned with `-m` (from the `rl-verify` spec's research); no flag or event that records which model answered | https://learn.chatgpt.com/docs/non-interactive-mode | 2027-01-01 | Unknown (web access and the answering-model check to be tested in the pilot) |
| C15 | Model family | The models the plan lists for Codex are OpenAI's own (the pricing page's table names GPT models only), a family other than the writer's; the model is pinned with `-m`, and no record of the model that answered is documented | https://learn.chatgpt.com/docs/pricing and https://learn.chatgpt.com/docs/non-interactive-mode | 2027-01-01 | Unknown (Decision 5, answered B: meets with a non-Anthropic model pinned and a check of the model that answered, for which no record is documented; to be tested in the pilot) |
| C16 | Exit | The `codex` adapter is swapped for the HTTP adapter (the OpenAI API with a key, or another OpenAI-compatible URL); the fallback order starts with the local open-weight model server (the `rl-verify` spec's decision 6, answered A); no project data held by the service beyond C6's retention; a monthly plan | https://chatgpt.com/pricing | 2027-01-01 | Unknown (Decision 4, answered B: the exit path is recorded, but the role's fallback order is not yet built or tested) |

Runs per five-hour window for the ChatGPT Plus example, each tier's December runs spread evenly over the 144 windows of a 30-day month, and the plan's price per run if the allowance covers them:

| Tier | Runs a month | Runs per window, on average | Price per run |
|---|---|---|---|
| `small` | 277 | 1.9 | $0.072 |
| `standard` | 1,074 | 7.5 | $0.019 |
| `full` | 1,156 | 8.0 | $0.017 |

Runs do not arrive evenly: merges come in batches, so a window can hold many times the average, and how many of the plan's local messages one `codex exec` run uses is not documented. The pilot measures both; a tier whose runs pass the allowance waits for the reset (C2), and the `rl-verify` spec's improvement I1-253 switches to the OpenAI API with a key, priced by token by the [projection method](#projection-method), if the allowance proves too small.

## Decisions

The thresholds the criteria are judged against. Each is its own brief, answerable on its own; every quote in a brief was read on 2027-01-01 at the URL beside it. All six were answered by the operator on 2027-01-01, and their thresholds apply to C1 to C6, C8, C15 and C16. Each brief is kept below its answer as the record of the question as it was put.

**Order:** the security policy's decision 1 ([how the information classification covers the AI coding agent](policy.md#decisions)) came first, since Decisions 2 and 3 follow its answer (answered A on 2027-01-01); then Decisions 1 to 6 below, in order.

**Decision 1 of 6: the monthly ceiling across AI suppliers added by this procedure**

**Answered by the operator on 2027-01-01: B,** in the operator's words "B, $40 ceiling". C1 to C3 are judged against $40 a month, before tax, across every AI supplier added by this procedure, and a candidate without a hard stop at or below that figure departs; the existing Claude plan (Ultra) stays outside the ceiling. Recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log). The brief below is kept as the record of the question as it was put.

**What changed** after the answer: the brief's reasons for $40 rested on a Kiro pilot, and Kiro is set aside. The reason now: the supplier chosen, ChatGPT Plus, is a flat $20 a month with no credits bought and automatic reload off ([`rl-verify` spec](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/specs/phase-1/rl-verify.md#decisions), decision 5, answered C), so it meets the ceiling with a stop built into the plan; the $40 leaves $20 under the same hard stop for the OpenAI API with a key, which replaces the plan if the test run shows no per-run token counts or the plan's allowance proves too small (improvement I1-253, on `main`), so that switch needs no new money brief. The answer, B at $40, is unchanged.

**What a hard stop means:** this records what the vendors' billing documentation, read and verified on 2027-01-01, establishes; it is not a new choice. A hard stop is three layers together:

- **(a) The provider's own cap,** or a prepaid balance no larger than the ceiling with auto-recharge off, set a little below the ceiling.
- **(b) The `rl-verify` ledger,** which refuses a run when the month's recorded spend plus the run's per-run limit would pass the budget.
- **(c) The monthly review,** which compares the ledger with each supplier's bill.

No metered provider guarantees that spend never passes its cap. OpenAI: "Enforcement isn't instantaneous, so recorded spending can slightly exceed the configured amount." (<https://help.openai.com/en/articles/9186755-managing-your-work-in-the-api-platform-with-projects>) AWS: "Blocking stops new requests. It doesn't stop Amazon Bedrock work that is already running." (<https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-action-block-bedrock.html>) With the three layers, the charge above the ceiling is bounded by one run in flight plus the provider's billing lag; taxes and card fees fall outside any cap. Every provider's setup guide turns the cap on and auto-recharge off, each with an **Expected** check. A flat plan with its metered (pay-per-use) option off, or a self-hosted model, is the only case with no documented overshoot.

**The problem:** C1 to C3 need a figure to judge a candidate's price and projected cost against. A second AI supplier, such as a verifier, adds a recurring cost that rises with the scope tier: on December 2026's volume, 277 runs a month at `small`, 1,074 at `standard` and 1,156 at `full` ([projection method](#projection-method)). The ceiling covers only suppliers added by this procedure: the existing Claude plan is outside it in every option below. That plan is now recorded as Ultra ([pull request #1163](https://github.com/russetleaf/russetleaf-docs/pull/1163)); it stays outside the ceiling, since it is the project's main coding tool, adopted before this procedure, and not a supplier this procedure adds. The operator accepted $40 a month for the Kiro pilot, which is now set aside. What each ceiling can afford depends on the measured cost per run, which no candidate has yet: for Kiro's plans, the break-even credits per run at each ceiling are $20 (1,000 credits): 3.61 at `small`, 0.93 at `standard`, 0.87 at `full`; $40 (2,000 credits): 7.22, 1.86 and 1.73; $50 (2,000 credits and $10 of add-on packs, 250 credits): 8.12, 2.09 and 1.95.

**The standard:**

- NIST SP 800-53 Rev. 5, SA-9: "Require that providers of external system services comply with organizational security and privacy requirements and employ the following controls: [Assignment: organization-defined controls];" (<https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/>)
- NIST CSF 2.0, GV.SC-06: "Planning and due diligence are performed to reduce risks before entering into formal supplier or other third-party relationships" ([NIST CSWP 29](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf))
- No industry standard found that sets an amount; sources searched: NIST SP 800-53 Rev. 5 (SA-9, SR-6), NIST CSF 2.0 GV.SC, NIST AI 600-1 GOVERN 6.
- Kiro, add-on credits: "Kiro pauses usage until you purchase more add-on credits or your plan resets at the start of the next billing cycle." (<https://kiro.dev/docs/billing/add-on-credits>); Kiro Enterprise: "By default, overages are disabled." (<https://kiro.dev/docs/enterprise/subscription-management>)
- Comparable production systems: LiteLLM, the gateway Phase 2 runs, gives each virtual key a `max_budget` with a reset period, "sending an explicit `"budget_duration": null` creates a key whose budget never resets" (<https://docs.litellm.ai/docs/proxy/virtual_keys>), so spend is capped per key by the operator of the gateway.

**Options:**

- **A: $20 a month, with a hard stop required.** Builds: C1 to C3 judged against $20 a month across the suppliers added, a candidate without a hard stop departing. Cost: 0.5 hours, at most $240 a year. Risk: at Kiro's break-even, `standard` and `full` need under one credit a run, likely out of reach until a further brief. Leaves: a brief to raise it once the pilot measures use. Departure: none.
- **B: $40 a month, with a hard stop required.** Builds: as A, at $40, the figure the operator accepted for the Kiro pilot. Cost: 0.5 hours, at most $480 a year. Risk: `full` still needs under 2 credits a run on Kiro's Pro+ plan. Leaves: as A. Departure: none.
- **C: $50 a month, with a hard stop required.** Builds: as A, at $50. Cost: 0.5 hours, at most $600 a year. Risk: more spent before the pilot shows the value of the reviews. Leaves: as A. Departure: none.
- **D: no standing ceiling; each candidate's cost decided in its own brief.** Builds: C1 to C3 recorded only, and every paid candidate raises a money brief. Cost: 0.5 hours now and about 0.5 hours a candidate, no set limit in money. Risk: no ceiling across several suppliers. Leaves: a brief per candidate. Departure: none.

**What changed:** the operator accepted $40 a month for the set-aside Kiro pilot, and the volume is now measured by the `rl-verify` spec's tiers. The recommendation moved from A ($20) to B ($40).

### Recommendation: B, $40 a month with a hard stop

**Why:**

- SA-9 leaves the requirement to the organization ("organization-defined controls"), and no standard sets an amount, so the figure is the operator's; $40 is the figure the operator has already accepted for this kind of spend.
- GV.SC-06 asks for the due diligence before the relationship starts: a ceiling with a hard stop, which Kiro's individual plans already provide ("Kiro pauses usage"), bounds the spend before any use is measured.
- $40 leaves $0.144 a run on average at `small` (277 runs) for a supplier priced by token, and buys Kiro's Pro+ plan, whose break-even is 7.22 credits a run at `small`: room for the pilot to measure, whose figures then support a brief with evidence.

**Why not the others:**

- **A, $20 a month:** leaves $0.072 a run at `small` (3.61 credits on Kiro's Pro plan), but under one credit a run at `standard` and `full`, so the brief that widens `rl-verify`'s tier from `small` to `standard` (its decision 7) would need a raise at once.
- **C, $50 a month:** spends more before the value of a second reviewer is shown, for only 0.9 more credits a run at `small`.
- **D, no standing ceiling:** gives no bound across several suppliers, which GV.SC-06's due diligence before the relationship is meant to give.

**Decision 2 of 6: whether an AI supplier may train on the project's content**

**Answered by the operator on 2027-01-01: B.** C5 meets when the supplier does not train on the project's content, either under terms that exclude training or with the opt-out setting off; the setting must be confirmed to cover the automated use, and it is checked at each quarterly review. An opt-out whose scope for automated runs is not documented leaves C5 **unknown**. Recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log). The brief below is kept as the record of the question as it was put.

**The problem:** C5 needs a rule. Suppliers differ by plan: Kiro may use individual subscribers' content for model training unless a setting is off, and does not use Enterprise content; Anthropic does not train under commercial terms and does with the consumer setting on. What a verifier sends includes Internal information (specs, private repositories' content, agent state) unless the security policy's pending decision 1 is answered B. This decision follows that answer: if it is answered A or C, Internal information may reach an approved AI tool and this rule protects it; if it is answered B, only Public information reaches any AI tool, and option C below becomes the rule in effect, since training on Public content exposes nothing that is not already published.

**The standard:**

- OWASP LLM03:2025: "Unclear T&Cs and data privacy policies of the model operators lead to the application's sensitive data being used for model training and subsequent sensitive information exposure."; scenario: "An LLM operator changes its T&Cs and Privacy Policy to require an explicit opt out from using application data for model training, leading to the memorization of sensitive data."; mitigation: "Regularly review and audit supplier Security and Access, ensuring no changes in their security posture or T&Cs." (<https://genai.owasp.org/llmrisk/llm032025-supply-chain/>)
- NIST AI 600-1, GV-6.2-007 (part): avoid "non-standard terms that may amplify or defer liability in unexpected ways and/or contribute to unauthorized data collection by vendors or third-parties (e.g., secondary data use)." (<https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf>)
- Kiro: "Kiro may use this content, for example, to provide better responses to common questions, fix Kiro operational issues, for de-bugging, or for model training."; "We do not use content from Kiro enterprise users for service improvement." (<https://kiro.dev/docs/privacy-and-security/data-protection>)
- Anthropic: "We will train new models using data from Free, Pro, Max, and Ultra accounts when this setting is on"; "Anthropic does not train generative models using code or prompts sent to Claude Code under commercial terms" (<https://code.claude.com/docs/en/data-usage>)
- Comparable production systems: OpenAI's API, "data sent to the OpenAI API is not used to train or improve OpenAI models" unless the customer opts in (<https://developers.openai.com/api/docs/guides/your-data>); the commercial offers of all three suppliers read exclude training by their terms, and the individual plans rely on a setting.

**Options:**

- **A: no training, by contract.** Builds: C5 meets only under terms that exclude training (commercial or Enterprise terms, an API under a services agreement). Cost: 0.5 hours; commercial plans may cost more in money (Kiro's Enterprise plans are bought through AWS). Risk: lowest. Leaves: nothing. Departure: none for new suppliers; the Claude account itself would depart if it is a consumer plan, which is not recorded.
- **B: no training, by a setting, checked quarterly.** Builds: C5 meets under contract terms or with the opt-out setting off, the setting confirmed to hold for the automated use and checked at each quarterly review, as the policy's pending decision 1 recommends for Claude Code. Cost: 0.5 hours now, 15 minutes a quarter per supplier, no money. Risk: a setting can be reset or its terms changed (LLM03's scenario); an opt-out whose scope is undocumented is an unknown, as in the Kiro example. Leaves: the quarterly check. Departure: none.
- **C: training acceptable for Public information only.** Builds: a candidate that trains gets only Public content (the public repositories' diffs), never Internal. Cost: 0.5 hours, and about 2 hours for a filter in the adapter with its tests, no money. Risk: a filter mistake sends Internal content. Leaves: the filter's tests. Departure: none.

### Recommendation: B, no training, by a setting checked quarterly

**Why:**

- It matches the recommendation already before the operator for Claude Code (the policy's pending decision 1, option A), so one rule covers every AI supplier.
- The quarterly check is LLM03's "Regularly review and audit supplier Security and Access, ensuring no changes in their security posture or T&Cs" in practice, and it catches the scenario LLM03 names, a change to an explicit opt-out.
- An opt-out whose scope for automated runs is not documented stays **unknown**, so B does not accept Kiro's setting without evidence.

**Why not the others:**

- **A, no training, by contract:** the stronger protection, at a higher price in money; the choice if the operator wants it in a contract rather than a setting.
- **C, Public information only:** rests on a filter that one mistake defeats; it is the rule in effect only if the policy's decision 1 is answered B.

**Decision 3 of 6: the acceptable retention of the project's content by an AI supplier**

**Answered by the operator on 2027-01-01: A,** in the operator's words "A, 30 days at most". C6 meets at 30 days or less, abuse-detection retention included; longer, or not stated, departs. The Claude plan (Ultra, with the training setting off) meets it at 30 days. Recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log). The brief below is kept as the record of the question as it was put.

**What changed** after the answer: the brief's reasons counted OpenAI's API among the suppliers whose standard retention is 30 days, but the supplier chosen for `rl-verify` is ChatGPT Plus, a consumer plan, which OpenAI's API terms do not govern. Codex follows the terms of the sign-in: "When you sign in with ChatGPT, Codex usage follows your ChatGPT workspace permissions, role-based access control (RBAC), and ChatGPT Enterprise retention and residency settings." and "With an API key, usage follows your API organization's retention and data-sharing settings instead." ([OpenAI: "Authentication"](https://learn.chatgpt.com/docs/auth), read 2027-01-01). For ChatGPT, OpenAI states "Regular and archived chats remain saved to your account until you delete them"; once a chat is deleted, "OpenAI schedules it for permanent deletion from its systems within 30 days," "unless the chat was already de-identified and disassociated from your account or OpenAI must retain it longer for security or legal obligations."; and of temporary chats, "OpenAI may keep a copy for up to 30 days for safety purposes." ([OpenAI: "Chat and file retention in ChatGPT"](https://help.openai.com/en/articles/8983778-chat-and-file-retention-policies-in-chatgpt), read 2027-01-01). Neither page names Codex, and the data controls page applies the personal workspace's settings to "ChatGPT Free, Plus, or Pro" ([OpenAI: "Data controls in ChatGPT"](https://help.openai.com/en/articles/7730893-data-controls-faq), read 2027-01-01). So thirty days is not a figure every supplier read offers: how long OpenAI keeps a Codex run made with a ChatGPT Plus sign-in is not stated, and the one stated rule for saved chats keeps them until deleted. Under the answer, ChatGPT Plus's C6 departs until its record finds a stated figure of 30 days or less, or the operator answers the departure as its own brief, as the `rl-verify` spec's checklist already requires. The Claude plan's terms, an open item when the brief was put, are recorded (Ultra, with the training setting off). The answer, A, is unchanged.

**The problem:** C6 needs a figure. Values read so far: Anthropic, 30 days under commercial terms and for consumer accounts with the training setting off, 5 years with it on, and 5 years for transcripts sent with `/feedback`, `/bug` or `/share`. The project's Claude plan is now recorded as Ultra with the training setting off, which gives 30 days ([pull request #1163](https://github.com/russetleaf/russetleaf-docs/pull/1163)), and the 5-year feedback upload is turned off in every repo's Claude Code settings by that pull request and by [`russetleaf-gitops` #157](https://github.com/russetleaf/russetleaf-gitops/pull/157), [`russetleaf-infra` #211](https://github.com/russetleaf/russetleaf-infra/pull/211), [`russetleaf-llm-summarizer` #24](https://github.com/russetleaf/russetleaf-llm-summarizer/pull/24) and [`russetleaf-wordpress` #55](https://github.com/russetleaf/russetleaf-wordpress/pull/55). Other suppliers: OpenAI's API, abuse-monitoring logs "retained for up to 30 days"; Kiro, 30 days for all traffic to two Claude models and for flagged traffic to OpenAI's, 60 days for Free Tier inputs, general retention not found. This decision follows the security policy's pending decision 1: if it is answered B, only Public information reaches an AI tool, and retention of Public content matters little, so option C below would be enough.

**The standard:**

- NIST AI 600-1, GV-6.1-009 (part): "Update and integrate due diligence processes for GAI acquisition and procurement vendor assessments to include intellectual property, data privacy, security, and other risks." (<https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf>)
- OWASP LLM03:2025: "Carefully vet data sources and suppliers, including T&Cs and their privacy policies, only using trusted suppliers." (<https://genai.owasp.org/llmrisk/llm032025-supply-chain/>)
- No industry standard found that sets a number of days; sources searched: NIST AI 600-1 GOVERN 6, NIST SP 800-53 Rev. 5 SA-9, OWASP LLM03:2025.
- Anthropic, for commercial users: "Standard: 30-day retention period"; for consumer users who allow data use, "5-year retention period" (<https://code.claude.com/docs/en/data-usage>)
- Kiro: "For Anthropic Claude Fable 5.2 and Claude Fable 5.1, all traffic will be retained for up to 30 days" (<https://kiro.dev/docs/privacy-and-security/data-protection>)
- Comparable production systems: OpenAI's API keeps abuse-monitoring logs "retained for up to 30 days", and "Eligible customers may have their customer content excluded from these abuse monitoring logs." (<https://developers.openai.com/api/docs/guides/your-data>); Anthropic offers zero retention only to qualified Enterprise accounts. Thirty days is the standard figure of every supplier read.

**Options:**

- **A: 30 days at most, abuse-detection retention included.** Builds: C6 meets at 30 days or less; longer, or not stated, departs. Cost: 0.5 hours, no money. Risk: content held up to 30 days by the supplier. Leaves: nothing. Departure: none, if the Claude account is on commercial terms or has the training setting off; a consumer account with it on (5 years) would depart.
- **B: zero retention.** Builds: C6 meets only under a zero-data-retention agreement. Cost: 0.5 hours; zero retention is offered only to qualifying accounts, at commercial prices (Anthropic's only on Claude for Enterprise). Risk: lowest. Leaves: a brief for each supplier that departs. Departure: from [ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s choice of Claude Code as the coding agent and from the supplier register's accepted Anthropic row, since Anthropic's standard terms (30 days) would fail the rule until the project moves to an Enterprise plan with zero retention or changes its coding agent.
- **C: any retention, provided training is off (Decision 2).** Builds: C6 recorded only. Cost: 0.5 hours, no money. Risk: content held for an unknown time. Leaves: nothing. Departure: none.

### Recommendation: A, 30 days at most

**Why:**

- No standard sets the days, so the rule rests on GV-6.1-009's due diligence on data privacy and LLM03's vetting of T&Cs: A makes retention something each record must find and state.
- Thirty days is the standard retention of every supplier read (Anthropic's commercial terms, OpenAI's API, Kiro's Claude traffic; OpenAI's API terms do not govern a ChatGPT Plus account, whose retention for Codex runs is not stated, as **What changed** under the answer above sets out), so A turns a retention "not found", as in the Kiro example, into a question for the supplier rather than an acceptance.
- This recommendation depends on the Claude plan's terms, which are not recorded (draft pull request #1155's open item on the Claude plan): if the account is a consumer plan with the training setting on, its 5-year retention departs from A, and that departure is raised as its own brief.

**Why not the others:**

- **B, zero retention:** departs from the accepted Claude setup and would rule out nearly every candidate, for a protection few plans offer.
- **C, any retention:** leaves the time the content is held unknown, which GV-6.1-009's data-privacy due diligence is meant to find.

**Decision 4 of 6: whether a closed model or closed client is acceptable for an AI supplier**

**Answered by the operator on 2027-01-01: B,** in the operator's words "B, closed as exception with fallback". A closed model or client meets C8 once its exception is recorded in [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md), and C16 needs each role's fallback order recorded before adoption: an open-weight adapter first, then Claude, each run marked in its report with the model that answered, then by hand under the same rules and checks, or Claude Code through Amazon Bedrock after a recorded decision; the fallback is tested at each yearly review. Recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log). The brief below is kept as the record of the question as it was put.

**The problem:** C8 needs to know whether a closed candidate can be adopted at all, for any role. [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) prefers open source and records closed services as exceptions; its Update of 2026-12-29 applies the rule to downloaded weights, and hosted models stay exceptions. Every hosted candidate read so far is closed in its model; Kiro's and Claude Code's clients are closed, and the Codex CLI is Apache-2.0. The Phase 2 self-hosted model is open weight but small.

**The standard:**

- NIST AI 600-1, GV-6.2-006: "Establish policies and procedures to test and manage risks related to rollover and fallback technologies for GAI systems, acknowledging that rollover and fallback may include manual processing." (<https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf>)
- NIST SP 800-53 Rev. 5, SR-3(1): "Employ a diverse set of sources for the following system components and services: [Assignment: organization-defined system components and services]." (<https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-3/sr-3-1/>)
- NIST CSF 2.0, GV.SC-10: "Cybersecurity supply chain risk management plans include provisions for activities that occur after the conclusion of a partnership or service agreement" ([NIST CSWP 29](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf))
- Vendors: "The Kiro IDE and Kiro CLI are each licensed to you as “AWS Content” under the AWS Customer Agreement" (<https://kiro.dev/license>); "This repository is licensed under the Apache-2.0 License." (<https://github.com/openai/codex>)
- Comparable production systems: the project's own Phase 2 summarizer reaches a closed model through LiteLLM and "can fall back to the self-hosted model" ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s Amazon Bedrock row in draft pull request #1155); PR-Agent, the likely HTTP engine of `rl-verify`, picks its provider through LiteLLM by one setting (the `rl-verify` spec).

**Options:**

- **A: open weights only.** Builds: every AI supplier added runs open-weight models under an OSI-approved license, self-hosted. Cost: 0.5 hours to record; hardware able to run a capable model is a further money decision, likely thousands of dollars. Risk: a small model's output may be too weak to be worth running. Leaves: the hardware question. Departure: none.
- **B: closed acceptable as an exception per candidate, with a fallback order.** Builds: a closed candidate meets C8 once its exception is recorded in [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) (step 7), and each role keeps one fallback order while the supplier is lost: an open-weight adapter first (the Phase 2 self-hosted model, or a hosted open-weight model through an HTTP adapter), then Claude, with each run marked in its report with the model that answered; if both are down, the work goes on as draft pull request #1155's Claude exception sets out for the loss of Anthropic, by hand with the same rules and checks, or with Claude Code through Amazon Bedrock after a recorded decision. Cost: 0.5 hours, plus about 2 hours per role for the fallback adapter and its test, no money beyond what the fallback uses. Risk: reliance on a closed supplier, limited by the fallback. Leaves: the fallback tested at each yearly review. Departure: none; an exception is how [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) handles a closed service.
- **C: closed acceptable, no fallback required.** Builds: the exception only. Cost: 0.5 hours, no money. Risk: the role stops with its supplier. Leaves: nothing. Departure: from GV-6.2-006's fallback and GV.SC-10's exit provisions.

### Recommendation: B, closed as an exception, with a fallback order

**Why:**

- It uses [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s exception mechanism for a closed service, the way its exception for Claude and hosted models already does.
- The fallback order is what GV-6.2-006 asks for (a tested fallback, "may include manual processing", which the last step is), SR-3(1) a second source, and GV.SC-10 a plan for after the relationship ends.
- Putting an open-weight adapter ahead of Claude keeps the fallback in a different family from the writer, in line with Decision 5.

**Why not the others:**

- **A, open weights only:** needs hardware not yet decided, and small open-weight models may not be worth running.
- **C, no fallback:** departs from GV-6.2-006 and GV.SC-10, and a role stops whenever its supplier does.

**Decision 5 of 6: whether an AI reviewer's model must come from a different family than the writer's**

**Answered by the operator on 2027-01-01: B,** in the operator's words "B, different family preferred with fallback". C15 meets when the main model is pinned to a non-Anthropic family and each run checks the model that answered; while it is unavailable, Decision 4's fallback order applies, each run marked in its report with the model that answered, or as unconfirmed where the output names none. The project's own Claude-based `verifier` and `reviewer` agents review the Claude writer's work in the same family, and are a recorded departure from this rule until `rl-verify` takes that role. Recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log). The brief below is kept as the record of the question as it was put.

**The problem:** C15 needs a rule. The project's writer is Claude. Research found that models rate their own output higher ("self-preference, where an LLM evaluator scores its own outputs higher than others'", ["LLM Evaluators Recognize and Favor Their Own Generations"](https://arxiv.org/abs/2404.13076)) and that errors are correlated across providers too (["Correlated Errors in Large Language Models"](https://arxiv.org/abs/2506.07962)), both as quoted in the project's research notes. Some candidates route automatically: Kiro's Auto "may route requests to any Active model available to the user's Kiro profile", which includes Anthropic's models (an inference from the models the page lists).

**The standard:**

- NIST SP 800-53 Rev. 5, SC-29: "Employ a diverse set of information technologies for the following system components in the implementation of the system: [Assignment: organization-defined system components]."; "Such diversity protects against common mode failures, including those failures induced by supply chain attacks." (<https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/>)
- NIST SP 800-53 Rev. 5, SR-3(1): "Employ a diverse set of sources for the following system components and services: [Assignment: organization-defined system components and services]." (<https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-3/sr-3-1/>)
- Kiro: Auto "may route requests to any Active model available to the user's Kiro profile" (<https://kiro.dev/docs/models/available-models>); "If Kiro cannot set the requested model, it writes a warning to stderr and continues the run." (<https://kiro.dev/docs/cli/headless>), so a pinned model needs a check of the model that answered.
- Comparable production systems: no vendor guidance found on choosing a reviewer's family apart from the writer's; pages searched: Kiro's models pages, OpenAI's Codex non-interactive page, Anthropic's data-usage page. The research papers above are evidence, not a standard.

**Options:**

- **A: a different family required.** Builds: C15 meets only when the model is pinned to a non-Anthropic family and the run checks the model that answered; Claude behind `rl-verify` departs. Cost: 0.5 hours, and about 1 hour per adapter for the answering-model check, no money. Risk: fewer candidates, and no review while the main supplier is down. Leaves: the check's tests. Departure: none.
- **B: a different family preferred, with Decision 4's fallback order.** Builds: as A for the main model; while it is unavailable, the fallback order of Decision 4 B, an open-weight adapter first, then Claude, each run marked in its report with the model that answered; if both are down, draft pull request #1155's Claude exception applies (by hand, or Claude Code through Amazon Bedrock after a recorded decision). Cost: as A. Risk: some reviews by the writer's family, marked. Leaves: as A. Departure: none.
- **C: no rule.** Builds: C15 recorded only. Cost: no hours, no money. Risk: a same-family reviewer shares the writer's blind spots. Leaves: nothing. Departure: none.

### Recommendation: B, a different family preferred, with the fallback order

**Why:**

- SC-29 places diversity against "common mode failures", which a second family gives for the main model.
- The fallback order keeps the reviewer running when the main supplier is down (SR-3(1)'s diverse sources), and an open-weight model first keeps even the fallback outside the writer's family.
- Marking each run with the model that answered, or as unconfirmed where the output names none (Kiro's headless page documents no such record), guards against Kiro's documented behavior of continuing on another model when the pinned one cannot be set.

**Why not the others:**

- **A, a different family required:** stops reviews whenever the main supplier is down, for no gain over a marked fallback.
- **C, no rule:** leaves the common-mode failure SC-29 names unaddressed.

**Decision 6 of 6: whether an AI supplier's usage must be readable by a program**

**Answered by the operator on 2027-01-01: B,** in the operator's words "B, per-run figure with hard stop". C4 meets when each run reports its tokens or credits where the adapter can read them; `rl-verify` keeps its own ledger of runs and usage, compared with the supplier's bill at the monthly review, and the hard stop of Decision 1 applies, as defined under Decision 1's answer. Recorded in the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log). The brief below is kept as the record of the question as it was put.

**The problem:** C4 needs a rule. The project paces Claude's background work from usage read by a program (`tools/claude_usage.py`). Candidates differ: Codex's `turn.completed` events carry token counts; Kiro prints credits per turn on stderr in text mode only and has no usage API for individual plans; some suppliers show usage only in a web console.

**The standard:**

- NIST SP 800-53 Rev. 5, SA-9: "Employ the following processes, methods, and techniques to monitor control compliance by external service providers on an ongoing basis: [Assignment: organization-defined processes, methods, and techniques]." (<https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/>)
- NIST AI 600-1, GV-6.2-004: "Establish policies and procedures for continuous monitoring of third-party GAI systems in deployment." (<https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf>)
- OpenAI Codex: event types "include `thread.started`, `turn.started`, `turn.completed`, `turn.failed`, `item.*`, and `error`", the sample `turn.completed` carrying `input_tokens`, `cached_input_tokens` and `output_tokens` (<https://learn.chatgpt.com/docs/non-interactive-mode>)
- Kiro: the stderr line "▸ Credits: 0.42 • Time: 12s", and with `--output-format stream-json`, "Kiro does not print the line" (<https://kiro.dev/docs/cli/headless>)
- Comparable production systems: LiteLLM, which Phase 2 runs: "Every request made with the key adds its cost to the key's `spend`." and "Once `spend` reaches `max_budget`, the key's requests fail until the budget resets or someone raises it" (<https://docs.litellm.ai/docs/proxy/key_budgets>), a per-request ledger on the caller's side.

**Options:**

- **A: an account-level usage API required.** Builds: C4 meets only with an API that returns the account's usage. Cost: 0.5 hours, no money. Risk: rules out individual plans of several suppliers, Kiro's among them. Leaves: nothing. Departure: none.
- **B: a per-run usage figure in the run's own output required, with a hard stop (Decision 1).** Builds: C4 meets when each run reports its tokens or credits where the adapter can read them; `rl-verify` keeps its own ledger of runs and usage. Cost: 0.5 hours, and about 2 hours for the ledger in the `rl-verify` build, no money. Risk: the ledger can drift from the supplier's bill; the monthly review compares them. Leaves: the ledger's monthly comparison. Departure: none.
- **C: console-only acceptable.** Builds: C4 recorded only; usage read by hand at the monthly review. Cost: 0.5 hours now and about 15 minutes a month, no money. Risk: no pacing, and spend seen late. Leaves: nothing. Departure: none.

### Recommendation: B, a per-run figure with a hard stop

**Why:**

- It gives the ongoing monitoring SA-9 and GV-6.2-004 ask for through the run's own figures, which the adapter reads on every run.
- It does not rule out suppliers whose plans have no usage API, as Codex's events and Kiro's text-mode line show per-run figures exist.
- The hard stop of Decision 1 bounds what the ledger might miss.

**Why not the others:**

- **A, an account-level usage API:** rules out individual plans for a figure the run already reports.
- **C, console-only:** sees spend a month late, which is not the ongoing monitoring SA-9 asks for.

## References

- Advisera: ["ISO 27001 Annex A Control 5.19"](https://advisera.com/iso27001/control-5-19-information-security-in-supplier-relationships/) (paraphrase only; no control text), checked 2027-01-01
- Anthropic: ["Data usage"](https://code.claude.com/docs/en/data-usage), checked 2027-01-01
- AWS: ["AWS Service Terms"](https://aws.amazon.com/service-terms/) (section 50.3), checked 2027-01-01
- csf.tools: ["SA-9: External System Services"](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/), checked 2027-01-01
- csf.tools: ["SC-29: Heterogeneity"](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/), checked 2027-01-01
- csf.tools: ["SR-3(1): Diverse Supply Base"](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-3/sr-3-1/), checked 2027-01-01
- csf.tools: ["SR-6: Supplier Assessments and Reviews"](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/), checked 2027-01-01
- csf.tools: ["GV.SC: Cybersecurity Supply Chain Risk Management"](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/) (NIST CSF 2.0), checked 2027-01-01
- Kiro: ["Pricing"](https://kiro.dev/pricing), ["Add-on credits"](https://kiro.dev/docs/billing/add-on-credits), ["Subscription management"](https://kiro.dev/docs/enterprise/subscription-management), ["Headless mode"](https://kiro.dev/docs/cli/headless), ["Authentication"](https://kiro.dev/docs/getting-started/authentication), ["Models"](https://kiro.dev/docs/models), ["Available models"](https://kiro.dev/docs/models/available-models), ["Data protection"](https://kiro.dev/docs/privacy-and-security/data-protection), ["Compliance validation"](https://kiro.dev/docs/privacy-and-security/compliance-validation/), ["Settings"](https://kiro.dev/docs/reference/settings) and ["License"](https://kiro.dev/license), checked 2027-01-01
- LiteLLM: ["Virtual key budgets"](https://docs.litellm.ai/docs/proxy/key_budgets) and ["Virtual keys"](https://docs.litellm.ai/docs/proxy/virtual_keys), checked 2027-01-01
- NIST: ["The NIST Cybersecurity Framework (CSF) 2.0"](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) (NIST CSWP 29, GV.SC), checked 2027-01-01
- NIST: ["Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile"](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) (NIST AI 600-1, risk 12, GOVERN 6.1 and 6.2), checked 2027-01-01
- OpenAI: ["Codex"](https://github.com/openai/codex) (Apache-2.0), ["Non-interactive mode"](https://learn.chatgpt.com/docs/non-interactive-mode) and ["Your data"](https://developers.openai.com/api/docs/guides/your-data), checked 2027-01-01
- OpenAI: ["Authentication"](https://learn.chatgpt.com/docs/auth) (the terms a Codex sign-in follows), ["Chat and file retention in ChatGPT"](https://help.openai.com/en/articles/8983778-chat-and-file-retention-policies-in-chatgpt) and ["Data controls in ChatGPT"](https://help.openai.com/en/articles/7730893-data-controls-faq) (the consumer plans' retention and training setting), checked 2027-01-01
- OWASP: ["LLM01:2025 Prompt Injection"](https://genai.owasp.org/llmrisk/llm01-prompt-injection/), checked 2027-01-01
- OWASP: ["LLM03:2025 Supply Chain"](https://genai.owasp.org/llmrisk/llm032025-supply-chain/), checked 2027-01-01
- UpGuard: ["ISO 27001 Control 5.19: Information Security in Supplier Relationships"](https://www.upguard.com/compliance/iso-27001/5-19.md) (paraphrase only; no control text), checked 2027-01-01
