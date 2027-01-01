# AI provider evaluation

The procedure that decides whether a new AI model, provider, plan or agent harness meets the project's criteria before it is adopted, and where it knowingly departs from them. It applies to every AI supplier: a hosted model API, a subscription plan, a CLI agent, a gateway or router in front of other providers, and a self-hosted open-weight model. Its first user is the provider-neutral verifier `rl-verify`, whose spec is being written on the branch `agent/rl-verify-spec`; candidates named so far include Amazon Kiro, another Claude model or plan, OpenRouter, OpenAI Codex and a self-hosted open-weight model. It extends the [supplier register](suppliers.md), which lists the suppliers once adopted, and is part of the governance set out in the [security policy](policy.md).

- **Owner:** the operator, who sets the thresholds in [Decisions](#decisions) and decides every departure.
- **Who runs it:** a coding agent fills in the record; the `verifier` agent checks every quote and value against its source; the operator answers the decision briefs it raises.
- **When:** before any AI supplier, model family, plan or harness is first used with the project's content; again when a supplier changes its price, plan, data-use terms or retention (the LLM03 scenario below), when it has an incident that affects the project, and at the supplier register's yearly review.
- **Status of the thresholds:** every threshold is pending the operator, in [Decisions](#decisions). Until a decision is answered, a criterion that depends on it is recorded as **unknown (threshold pending)**, never as **meets**.

## What counts as a candidate

- **A new supplier** (Kiro, OpenAI, OpenRouter): every criterion below.
- **A new model or plan from a supplier already in the register** (another Claude model, a change of Anthropic plan): every criterion below, since a plan decides which terms apply; the supplier register's Anthropic row records that consumer and commercial terms differ on training and retention.
- **A gateway or router** (OpenRouter, LiteLLM): the gateway itself, and each provider it may route a request to, since the request's content reaches both. A router whose routing cannot be pinned to evaluated providers is recorded as **unknown** on every criterion that depends on the provider.
- **A self-hosted open-weight model:** every criterion; cost is the hardware and power, data use and retention are the project's own, and the weights' license falls under the rule for downloaded weights in [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md).

## The standards

Every passage below was read on 2027-01-01 at the URL given. NIST SP 800-53 Revision 5 was read on csf.tools, a third-party site that reproduces NIST's text, because the official catalog pages did not return the text to the agent's fetch tool.

- **NIST SP 800-53 Rev. 5, SA-9 External System Services** ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/)): "Require that providers of external system services comply with organizational security and privacy requirements and employ the following controls: [Assignment: organization-defined controls];" "Define and document organizational oversight and user roles and responsibilities with regard to external system services;" and "Employ the following processes, methods, and techniques to monitor control compliance by external service providers on an ongoing basis: [Assignment: organization-defined processes, methods, and techniques]." Its discussion: "External system services are provided by an external provider, and the organization has no direct control over the implementation of the required controls or the assessment of control effectiveness."
- **NIST SP 800-53 Rev. 5, SR-6 Supplier Assessments and Reviews** ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/)): "Assess and review the supply chain-related risks associated with suppliers or contractors and the system, system component, or system service they provide [Assignment: organization-defined frequency]." Its discussion: "An assessment and review of supplier risk includes security and supply chain risk management processes, foreign ownership, control or influence (FOCI), and the ability of the supplier to effectively assess subordinate second-tier and third-tier suppliers and contractors."
- **NIST SP 800-53 Rev. 5, SR-3(1) Diverse Supply Base** ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-3/sr-3-1/)): "Employ a diverse set of sources for the following system components and services: [Assignment: organization-defined system components and services]."
- **NIST SP 800-53 Rev. 5, SC-29 Heterogeneity** ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/)): "Employ a diverse set of information technologies for the following system components in the implementation of the system: [Assignment: organization-defined system components]." Its discussion: "Such diversity protects against common mode failures, including those failures induced by supply chain attacks."
- **NIST CSF 2.0, GV.SC** ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)):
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
- **OWASP Top 10 for LLM Applications 2025, LLM01 Prompt Injection** ([page](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)): "Indirect prompt injections occur when an LLM accepts input from external sources, such as websites or files."; the mitigations "Restrict the model's access privileges to the minimum necessary for its intended operations." and, under "Define and validate expected output formats", "Specify clear output formats, request detailed reasoning and source citations,".
- **ISO/IEC 27001:2022, Annex A controls 5.19 to 5.23:** the standard is sold, and no public source that quotes the controls' text as the standard's own wording was found. Pages searched on 2027-01-01: UpGuard's and Advisera's pages on control 5.19 (both paraphrase it), the DQS guide to controls 5.19 to 5.23 (refused the fetch with HTTP 403), and a web search whose one quotation came from an uploaded copy of unknown origin, not used. The controls are cited by number and title, checked against the free NIST mapping of SP 800-53 Rev. 5 to ISO/IEC 27001:2022 that the [supplier register](suppliers.md#references) cites: 5.19 Information security in supplier relationships, 5.20 Addressing information security within supplier agreements, 5.21 Managing information security in the ICT supply chain, 5.22 Monitoring, review and change management of supplier services, 5.23 Information security for use of cloud services.

**How the procedure uses them:** SA-9 and SR-6 leave the controls and the frequency to the organization ("organization-defined"); the criteria below and the thresholds in [Decisions](#decisions) are those assignments. GV.SC-06 and GV-6.1-009 make the evaluation a due-diligence step before adoption; GV.SC-07, GV-6.2-004 and LLM03's "Regularly review" make it recur; GV-6.1-007 makes its output an approved-provider entry in the supplier register; GV.SC-10, GV-6.2-001, GV-6.2-006, SR-3(1) and SC-29 are the exit and diversity criteria; LLM01 is the containment criterion.

## The procedure

1. **Open the record.** On a branch, create `docs/security/ai-provider-evaluations/<supplier>-<product>.md` (for example `amazon-kiro.md`) from the [record template](#record-template), with the candidate's name, the role it is evaluated for (the verifier, a coding agent, the Phase 2 summarizer) and the date.
2. **Read every source.** For each criterion in the [criteria](#criteria) table, read the supplier's current pages (pricing, terms, data-use and privacy pages, documentation) and record the value, the URL, the date read and a word-for-word quote where the value rests on a sentence. A value seen only in a search result is marked "(seen only in search)"; a value not found is "not found", with the pages searched. Never fill a value from memory.
3. **Project the use.** Compute the candidate's monthly use and cost at each scope tier with the [projection method](#projection-method). Where a per-run figure cannot be known from the documentation, run a pilot of at least 10 runs on a mix of the three classes, with the project's content that is already Public, and record the measured figures.
4. **Give each criterion a result:** **meets** (the value satisfies the threshold or rule named in the table), **departs** (it does not), or **unknown** (the value was not found, or the threshold is pending in [Decisions](#decisions)).
5. **Have the verifier check the record.** The `verifier` agent reads every URL and confirms each quote and value; the coding agent compares the verifier's quotes with the record, not its summary.
6. **Raise each departure as its own decision brief,** in the fixed form of [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md) ("Decision briefs"): the problem, the standard quoted (the passages above, and the supplier's own text), at least two options, and a recommendation. An **unknown** on a criterion that decides adoption is a departure until it is resolved. The briefs go in the record's Decisions section and in the queue of briefs.
7. **Update the registers in the same pull request:** a row in the [supplier register](suppliers.md) (what it holds or does, criticality, assurance, exit), marked pending until the operator answers the briefs; a row in the [risk register](risk-register.md) for each accepted departure, as an accepted deviation with the requirement that makes it necessary and the controls that limit it; an exception row in [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) when the candidate is not open source; the design's cost table and the overview's monthly total when the candidate adds a recurring cost.
8. **Adopt only after every brief is answered.** The pull request is a draft until then; nothing sends the project's content to the candidate before it merges.
9. **Re-evaluate** at the triggers under **When** above: rerun steps 2 to 7 for the criteria the change touches, and record the new date in the record.

## Criteria

Each criterion gives how it is measured, where the evidence comes from, and the threshold or rule its result is judged against. A threshold marked "Decision N" is pending the operator.

| ID | Criterion | How it is measured | Evidence | Threshold or rule |
|---|---|---|---|---|
| C1 | Plan price | Price per month or per token for the plan the project would use, with tax treatment | The supplier's pricing page | Decision 1 |
| C2 | Overage and hard cap | What happens when the plan's allowance runs out: automatic overage, prepaid top-ups, or a stop; whether a cap can be set, and by whom | Pricing page and billing documentation | Decision 1 (a hard stop is part of every option) |
| C3 | Projected monthly use and cost per scope tier | The [projection method](#projection-method) | The project's Git history and the supplier's price list; the pilot's measured figures | Decision 1 |
| C4 | Usage metering | Whether usage can be read by a program (an API, a per-run figure in the output, a usage command with a documented format) or only in a web console; how fresh the figure is | Documentation of the CLI, API and billing portal | Decision 6 |
| C5 | Training on inputs | Whether the supplier may train on the content sent, under the plan the project would use; the opt-out and whether it holds for automated use | Data-use and privacy pages, terms of service | Decision 2 |
| C6 | Retention | Days the content is kept, for service and for abuse detection; human review | Data-use and privacy pages | Decision 3 |
| C7 | Where data goes | Regions of processing and storage; every sub-processor or upstream model provider a request reaches | Data-use pages, the router's provider list | The [information classification](policy.md#information-classification): Secret information never goes to an AI tool; Internal information as the policy's pending decision 1 settles |
| C8 | License and openness | Open weights under an OSI-approved license, open-source harness, or closed; the license of the client the project installs | The license file or page | [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md): not open source needs a recorded exception; for the verifier, Decision 4 |
| C9 | Authentication and key storage | The credential the project would hold (short-lived through OIDC or minted per call, or a long-lived key), its scope, expiry and revocation, and where it is stored | Authentication documentation | A new credential is always the operator's decision (`AGENTS.md`, "Ask the operator first", security); a secret never passes through an agent's session (`AGENTS.md`, "Never") |
| C10 | Terms on automation and harnesses | Whether scripted use is allowed, and whether the plan may be used through the project's own wrapper or a gateway | Terms of service, plan FAQ | The candidate is usable only through an adapter its terms allow; a restriction decides the adapter kind in C15 |
| C11 | Supply chain of the client | How the client is installed (signed repository, pinned version with checksum, or a script piped to a shell), release signing, and the supplier's incident history | Installation documentation; the supplier's advisories; GitHub advisories | The [security policy](policy.md#acceptable-use)'s acceptable use: software comes only from signed repositories or pinned versions with checksums, or after a recorded decision |
| C12 | Published assurance | Certifications and audit reports | The supplier's trust center | Recorded, as the supplier register does; no threshold |
| C13 | Containment of untrusted input | Whether the model's tools can be limited to read-only, sandboxed, and kept from the network and from credentials; whether its output can be held to a format the entry point validates (LLM01) | CLI and API documentation | Read-only tools, no credentials in the session ([ADR 2004](../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)); output validated against the entry point's schema |
| C14 | Capability fit | Tool use; web access (needed to check quotes against their sources); JSON or schema-constrained output; context size; model pinning, and whether the answer names the model that gave it; the supplier's models per task type (code, specs, documents) | Model and CLI documentation; the pilot | Set by the role: for the verifier, the `rl-verify` spec's requirements |
| C15 | Model family | The family of each model the candidate may answer with, and whether automatic routing can send a request to the writer's family | Model documentation | For the verifier, Decision 5 |
| C16 | Exit | How it is swapped out: an HTTP adapter through one OpenAI-compatible endpoint, or a CLI adapter; data or state held by the supplier; notice and contract end; the fallback while it is down | Terms; the `rl-verify` adapter design | An exit path and a fallback recorded before adoption (GV.SC-10, GV-6.2-006) |

## Projection method

The volume is taken from the merged pull requests on `main` of the four public repos, each squash-merged as one commit, so one commit is one pull request. Each is put in one class by the files it touches, and its size is the lines added plus deleted.

- **Classes:** **docs**, every file is Markdown; **infra-ci**, at least one GitHub Actions workflow, OpenTofu file or Kubernetes manifest (a proxy for production changes, since the pull-request template's **Change** section is not in the Git history); **code**, everything else (Python, Bash, tests, configuration).
- **Command,** run from each clone: `git log origin/main --since=2026-12-01 --until=2027-01-01 --numstat --format=@@%H`, with each commit's files and line counts summed and classed as above.

Measured for December 2026 (`russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress`; read 2027-01-01):

| Class | Pull requests | Lines changed | Median lines per pull request (`russetleaf-docs`) |
|---|---|---|---|
| code | 256 | 60,399 | 153 |
| docs | 753 | 29,879 | 22 |
| infra-ci | 135 | 55,707 | 20 |
| **Total** | **1,144** | **145,985** | |

November 2026 had 370 merged pull requests across the same repos, so December is the busier month; the projection uses December as the upper figure and notes November's as the lower.

**Scope tiers,** the sets of pull requests a reviewer could be run on; which tier `rl-verify` uses is its spec's question, not this page's:

| Tier | What is reviewed | Runs a month (December) |
|---|---|---|
| T1 | infra-ci only | 135 |
| T2 | code and infra-ci | 391 |
| T3 | Every pull request | 1,144 |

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

- Kiro: ["Pricing"](https://kiro.dev/pricing), checked 2027-01-01
```

## Worked example: Amazon Kiro

> [!IMPORTANT]
> This is an example of a filled record, not an evaluation the operator has accepted, and it raises no decision. Every value comes from the project's research notes of 2027-01-01, `~/.local/state/russetleaf/research/kiro-verifier-research.md` and `verifier-provider-neutral-research.md` (outside the repository), which quote the pages named; the `verifier` has not yet checked them for this page. Results that rest on a pending threshold are **unknown (threshold pending)**.

- **Role evaluated for:** the verifier (`rl-verify`), through a CLI adapter.
- **Plan evaluated:** individual plans (Pro to Power); Enterprise noted where it differs.

| ID | Criterion | Value | Source URL | Date read | Result |
|---|---|---|---|---|---|
| C1 | Plan price | Pro "$20 per user / month", "1,000 credits"; Pro+ $40, 2,000 credits; Pro Max $100, 5,000 credits; Power $200, 10,000 credits; "Prices are exclusive of applicable taxes and duties" | https://kiro.dev/pricing | 2027-01-01 | Unknown (threshold pending, Decision 1) |
| C2 | Overage and hard cap | Individual plans: prepaid add-on packs at "$0.04/credit", "Up to 5 add-on credit packs at a time"; when plan and add-on credits are used up, "Kiro pauses usage"; automatic overages only for existing Enterprise subscriptions, "By default, overages are disabled" | https://kiro.dev/pricing and https://kiro.dev/docs/billing/add-on-credits | 2027-01-01 | Meets the hard-stop part of every Decision 1 option; the amount is pending |
| C3 | Projected use per tier | Credits per run are not documented ("Models that share the same credit multiplier won't necessarily consume the same number of credits per task."); break-even in the table below; pilot not run | https://kiro.dev/docs/models | 2027-01-01 | Unknown (pilot not run) |
| C4 | Usage metering | Per turn on stderr, "▸ Credits: 0.42 • Time: 12s" (the page's sample), not printed with `--output-format stream-json`; `/usage` in a non-interactive run prints "the full usage breakdown", format undocumented; no usage API for individual plans found; "Credit usage is updated at least every 5 minutes." | https://kiro.dev/docs/cli/headless, https://kiro.dev/docs/reference/slash-commands and https://kiro.dev/pricing | 2027-01-01 | Unknown (threshold pending, Decision 6) |
| C5 | Training on inputs | Individual subscribers' content may be used "for model training"; opt-out `codeWhisperer.shareCodeWhispererContentWithAWS false`; whether the setting holds for API-key runs on a fresh runner is not documented; Enterprise content is not used | https://kiro.dev/docs/privacy-and-security/data-protection and https://kiro.dev/docs/reference/settings | 2027-01-01 | Unknown (threshold pending, Decision 2; the opt-out's scope not documented) |
| C6 | Retention | Classifier-flagged GPT traffic "retained for up to 30 days"; Free Tier inputs "for up to 60 days"; general retention of individual subscribers' content not found | https://kiro.dev/docs/privacy-and-security/data-protection | 2027-01-01 | Unknown (threshold pending, Decision 3; value not found) |
| C7 | Where data goes | Individual subscribers' content stored in `us-east-1`; inference in `us-east-1`, `us-west-2` and `us-east-2`; AWS Service Terms section 50.3 (read only in fragments) "we may store such AI Content in an AWS region outside of the AWS region where you are using such AI Service" | https://kiro.dev/docs/privacy-and-security/data-protection, https://kiro.dev/docs/models and https://aws.amazon.com/service-terms/ | 2027-01-01 | Unknown (the policy's pending decision 1 on Internal information) |
| C8 | License and openness | "The Kiro IDE and Kiro CLI are each licensed to you as "AWS Content""; closed models, with some open-weight models offered as a hosted service | https://kiro.dev/license and https://kiro.dev/docs/models | 2027-01-01 | Departs ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception needed); for the verifier, Decision 4 |
| C9 | Authentication and key storage | CI credential is `KIRO_API_KEY`, "API keys are long-lived credentials", available only on paid plans; no OIDC or short-lived credential found | https://kiro.dev/docs/getting-started/authentication and https://kiro.dev/docs/cli/headless | 2027-01-01 | Departs (a new long-lived credential; the agents' other credentials are minted per call) |
| C10 | Terms on automation and harnesses | Allowed: "automation in software development (ex: reviews during CI/CD)"; not allowed: "Use through third-party automation harnesses (such as OpenClaw) that route requests outside of Kiro's native interfaces"; "harness" is not defined | https://kiro.dev/pricing | 2027-01-01 | Unknown (whether a wrapper that runs `kiro-cli` is a harness; CLI adapter only, never a gateway) |
| C11 | Supply chain of the client | Kiro's own CI example installs by piping `curl -fsSL https://cli.kiro.dev/install` to `bash`; no official GitHub Action found; a signed package repository not found | https://kiro.dev/docs/cli/headless | 2027-01-01 | Departs (as documented; the acceptable use rule needs a signed source or a pinned version with a checksum) |
| C12 | Published assurance | Not in the research | Not read | 2027-01-01 | Unknown |
| C13 | Containment | `--trust-tools=read_file,grep_search` limits tools; "A trusted tool runs on any path it would ask about, outside the workspace too."; `--sandbox` stops a run that cannot get all requested protection; JSON Lines events, no schema for the final answer | https://kiro.dev/docs/cli/headless | 2027-01-01 | Meets with read-only tools, `--sandbox` and a validating parser (to be tested) |
| C14 | Capability fit | Tool use in headless mode; web fetch governed by "web fetch permissions" (web access itself not confirmed); no JSON Schema for the answer; context limits per model (GPT-5.6 rates double above 272K tokens); `--model <id>` pins, but "If Kiro cannot set the requested model, it writes a warning to stderr and continues the run."; the transcript "names the model that answered"; Kiro's guidance names Sonnet 5.5 for "review, and scoped docs" | https://kiro.dev/docs/cli/headless, https://kiro.dev/docs/getting-started/authentication and https://kiro.dev/docs/models | 2027-01-01 | Unknown (web access and the answering-model check to be tested in the pilot) |
| C15 | Model family | OpenAI, xAI, Amazon and open-weight models offered besides Anthropic's; Auto "may route requests to any Active model", Anthropic's included | https://kiro.dev/docs/models and https://kiro.dev/docs/models/available-models | 2027-01-01 | Unknown (threshold pending, Decision 5; meets only with a pinned model and a check of the model that answered) |
| C16 | Exit | A CLI adapter in `rl-verify` (the only adapter its terms allow); no project data held by the service beyond retention; monthly plan, "Unused credits do not roll over" | https://kiro.dev/pricing and `verifier-provider-neutral-research.md` section 3 | 2027-01-01 | Meets (the adapter is swapped for another) |

Break-even credits per run for the Kiro example, the plan's monthly credits divided by each tier's December runs:

| Plan | Price a month | Credits | T1 (135 runs) | T2 (391 runs) | T3 (1,144 runs) |
|---|---|---|---|---|---|
| Pro | $20 | 1,000 | 7.41 | 2.56 | 0.87 |
| Pro+ | $40 | 2,000 | 14.81 | 5.12 | 1.75 |
| Pro Max | $100 | 5,000 | 37.04 | 12.79 | 4.37 |
| Power | $200 | 10,000 | 74.07 | 25.58 | 8.74 |

Credits above the plan's cost $0.04 each in add-on packs. Until the pilot measures the average credits per run, the monthly cost at each tier is unknown.

## Decisions

The thresholds the criteria are judged against, pending the operator. Each is its own brief; the quotes are those under [The standards](#the-standards), read on 2027-01-01, with the supplier passages from the research notes of the same day. None is answered, and nothing in this page applies a threshold.

1. **Decision 1 of 6: the monthly budget cap for an AI supplier evaluated by this procedure** (pending).

    **The problem.** C1 to C3 need a figure to judge a candidate's price and projected cost against. The project already pays for Claude (its plan and price not recorded: the open item I1-232 of [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)); a second supplier, such as a verifier, adds a recurring cost, and its cost rises with the scope tier, from 135 to 1,144 runs a month on December's volume. Some suppliers stop at the plan's allowance (Kiro's individual plans pause); others bill overage.

    **The standard:**

    - NIST SP 800-53 Rev. 5, SA-9: "Require that providers of external system services comply with organizational security and privacy requirements and employ the following controls: [Assignment: organization-defined controls];" (the cap is one such organization-defined requirement).
    - NIST CSF 2.0, GV.SC-06: "Planning and due diligence are performed to reduce risks before entering into formal supplier or other third-party relationships".
    - No industry standard found that sets an amount; sources searched: NIST SP 800-53 Rev. 5 (SA-9, SR-6), NIST CSF 2.0 GV.SC, NIST AI 600-1 GOVERN 6. Vendor practice, from the research: Kiro's individual plans stop when credits run out ("Kiro pauses usage"); LiteLLM's open-source keys stop at `max_budget` ("the key's requests fail until the budget resets or someone raises it").

    **Options:**

    - **A: a standing cap of $20 a month for all AI suppliers added by this procedure, with a hard stop required.** What gets built: C1 to C3 judged against $20 a month combined, the entry price of the paid plans read so far; a candidate without a hard stop (a plan that pauses, or a spend cap the project sets) departs. Cost: 0.5 hours to record; at most $240 a year. Risk: a tier above the plan's allowance is out of reach until a further brief raises the cap. Work later: a brief to raise it once the pilot measures use. Departure: none.
    - **B: a standing cap of $50 a month, with a hard stop required.** What gets built: as A, at $50. Cost: 0.5 hours; at most $600 a year. Risk: more spent before the pilot shows the value of the reviews. Work later: as A. Departure: none.
    - **C: no standing cap; each candidate's cost decided in its own brief.** What gets built: C1 to C3 recorded only, and every paid candidate raises a money brief. Cost: 0.5 hours now, and a brief per candidate. Risk: no ceiling across several suppliers. Work later: a brief per candidate. Departure: none.

    **Recommendation: A.** SA-9 leaves the requirement to the organization, and GV.SC-06 asks for the due diligence before the relationship starts; a low standing cap with a hard stop bounds the spend before any use is measured, and the pilot's figures then support a brief to raise it with evidence.

2. **Decision 2 of 6: whether a supplier may train on the project's content** (pending).

    **The problem.** C5 needs a rule. Suppliers differ by plan: Kiro's individual plans may use content "for model training" unless a setting is off, and its Enterprise plans do not; the supplier register records that Anthropic does not train under commercial terms and does with the consumer setting on. What the verifier sends includes Internal information (specs, private repositories' content, agent state), as the policy's pending decision 1 sets out for Claude Code.

    **The standard:**

    - OWASP LLM03:2025: "Unclear T&Cs and data privacy policies of the model operators lead to the application's sensitive data being used for model training and subsequent sensitive information exposure."; scenario: "An LLM operator changes its T&Cs and Privacy Policy to require an explicit opt out from using application data for model training, leading to the memorization of sensitive data."; mitigation: "Regularly review and audit supplier Security and Access, ensuring no changes in their security posture or T&Cs."
    - NIST AI 600-1, GV-6.2-007 (part): avoid "non-standard terms that may [...] contribute to unauthorized data collection by vendors or third-parties (e.g., secondary data use)."

    **Options:**

    - **A: no training, by contract.** What gets built: C5 meets only under terms that exclude training (commercial or Enterprise terms, an API under a services agreement). Cost: 0.5 hours; plans under commercial terms may cost more (Kiro's Enterprise credit pooling needs two seats). Risk: lowest. Work later: none. Departure: none.
    - **B: no training, by a setting, checked quarterly.** What gets built: C5 meets under contract terms or with the opt-out setting off, the setting confirmed to hold for the automated use and checked at each quarterly review, as the policy's pending decision 1 recommends for Claude Code. Cost: 0.5 hours now, 15 minutes a quarter per supplier. Risk: a setting can be reset or its terms changed (LLM03's scenario); an opt-out whose scope is undocumented is an unknown, as in the Kiro example. Work later: the quarterly check. Departure: none.
    - **C: training acceptable for Public information only.** What gets built: a candidate that trains gets only Public content (the public repositories' diffs), never Internal. Cost: 0.5 hours, and a filter in the adapter. Risk: a filter mistake sends Internal content. Work later: the filter's tests. Departure: none.

    **Recommendation: B.** It matches the recommendation already before the operator for Claude Code (policy decision 1, option A), so one rule covers every AI supplier, and the quarterly check is LLM03's "Regularly review" in practice; A is the choice if the operator wants the protection in a contract.

3. **Decision 3 of 6: the acceptable retention of the project's content** (pending).

    **The problem.** C6 needs a figure. Values read so far: Anthropic, 30 days under commercial terms and with the consumer setting off, 5 years with it on (supplier register); OpenAI's API, "up to 30 days", with zero data retention for eligible uses (research); Kiro, 30 days for flagged GPT traffic, 60 days for Free Tier inputs, general retention not found.

    **The standard:**

    - NIST AI 600-1, GV-6.1-009 (part): "Update and integrate due diligence processes for GAI acquisition and procurement vendor assessments to include intellectual property, data privacy, security, and other risks."
    - OWASP LLM03:2025: "Carefully vet data sources and suppliers, including T&Cs and their privacy policies, only using trusted suppliers."
    - No industry standard found that sets a number of days; sources searched: NIST AI 600-1 GOVERN 6, NIST SP 800-53 Rev. 5 SA-9, OWASP LLM03:2025.

    **Options:**

    - **A: 30 days at most, abuse-detection retention included.** What gets built: C6 meets at 30 days or less; longer, or not stated, departs. Cost: 0.5 hours. Risk: content held up to 30 days by the supplier. Work later: none. Departure: none.
    - **B: zero retention.** What gets built: C6 meets only under a zero-data-retention agreement. Cost: 0.5 hours; few plans offer it, and OpenAI's is "for eligible endpoints if you have a qualifying use-case". Risk: lowest; most candidates, Anthropic's current plan included, would depart. Work later: a brief for each. Departure: none.
    - **C: any retention, provided training is off (Decision 2).** What gets built: C6 recorded only. Cost: 0.5 hours. Risk: content held for an unknown time. Work later: none. Departure: none.

    **Recommendation: A.** It is the figure the project's current supplier and the API terms read so far meet, so the rule is consistent with what is already accepted for Claude Code, and it turns a retention "not found", as in the Kiro example, into a question for the supplier rather than an acceptance.

4. **Decision 4 of 6: whether a closed model or closed client is acceptable for the verifier** (pending).

    **The problem.** [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) prefers open source and records closed services as exceptions; its Update of 2026-12-29 applies the rule to downloaded weights, and hosted models stay exceptions. Every hosted candidate read so far (Kiro, Codex on a ChatGPT plan, Claude) is closed in its model, and Kiro in its client too; the Phase 2 self-hosted model is open weight but small. C8 needs to know whether a closed candidate can be the verifier at all.

    **The standard:**

    - NIST AI 600-1, GV-6.2-006: "Establish policies and procedures to test and manage risks related to rollover and fallback technologies for GAI systems, acknowledging that rollover and fallback may include manual processing."
    - NIST SP 800-53 Rev. 5, SR-3(1): "Employ a diverse set of sources for the following system components and services: [Assignment: organization-defined system components and services]."
    - NIST CSF 2.0, GV.SC-10: "Cybersecurity supply chain risk management plans include provisions for activities that occur after the conclusion of a partnership or service agreement".

    **Options:**

    - **A: open weights only.** What gets built: the verifier runs only self-hosted open-weight models under an OSI-approved license. Cost: 0.5 hours to record; hardware able to run a capable model is a further money decision. Risk: a small model's reviews may be too weak to be worth running. Work later: the hardware question. Departure: none.
    - **B: closed acceptable as an open-source exception per candidate, with an open-weight fallback adapter.** What gets built: a closed candidate meets C8 once its exception row is recorded in [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md), and `rl-verify` keeps an HTTP adapter able to reach an open-weight model, so the verifier has a fallback when the supplier is lost. Cost: 0.5 hours, plus the fallback adapter in the `rl-verify` build. Risk: reliance on a closed supplier, limited by the fallback. Work later: the fallback tested. Departure: none; an exception row is how that ADR handles a closed service.
    - **C: closed acceptable, no fallback required.** What gets built: the exception row only. Cost: 0.5 hours. Risk: the verifier stops with its supplier. Work later: none. Departure: from GV-6.2-006's fallback.

    **Recommendation: B.** It uses the exception mechanism of [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) for a closed service, and the fallback adapter is what GV-6.2-006, SR-3(1) and GV.SC-10 ask for: a tested fallback, a second source, and a plan for after the relationship ends.

5. **Decision 5 of 6: whether the verifier's model must come from a different family than the writer's** (pending).

    **The problem.** The project's writer is Claude. The research found that models rate their own output higher ("self-preference, where an LLM evaluator scores its own outputs higher than others'", ["LLM Evaluators Recognize and Favor Their Own Generations"](https://arxiv.org/abs/2404.13076)) and that errors are correlated across providers too (["Correlated Errors in Large Language Models"](https://arxiv.org/abs/2506.07962)), both as quoted in the research notes. Some candidates route automatically (Kiro's Auto "may route requests to any Active model", Anthropic's included), so C15 needs a rule.

    **The standard:**

    - NIST SP 800-53 Rev. 5, SC-29: "Employ a diverse set of information technologies for the following system components in the implementation of the system: [Assignment: organization-defined system components]."; "Such diversity protects against common mode failures, including those failures induced by supply chain attacks."
    - NIST SP 800-53 Rev. 5, SR-3(1): "Employ a diverse set of sources for the following system components and services:".

    **Options:**

    - **A: a different family required.** What gets built: C15 meets only when the model is pinned to a non-Anthropic family and the run checks the model that answered; Claude behind `rl-verify` departs. Cost: 0.5 hours; the answering-model check in each adapter. Risk: fewer candidates. Work later: the check's tests. Departure: none.
    - **B: a different family preferred, Claude allowed as the fallback.** What gets built: as A for the main model, with a Claude model allowed when the main one is unavailable, and each such run marked in its report. Cost: as A. Risk: some reviews by the writer's family, marked. Work later: as A. Departure: none.
    - **C: no rule.** What gets built: C15 recorded only. Cost: none. Risk: a same-family verifier shares the writer's blind spots. Work later: none. Departure: none.

    **Recommendation: B.** SC-29 places diversity against "common mode failures", which a second family gives; allowing Claude as a marked fallback keeps the verifier running when the main supplier is down, in line with Decision 4's fallback.

6. **Decision 6 of 6: whether an AI supplier's usage must be readable by a program** (pending).

    **The problem.** C4 needs a rule. The project paces Claude's background work from usage read by a program (`tools/claude_usage.py`). Candidates differ: Codex's `turn.completed` events carry token counts; Kiro prints credits per turn on stderr in text mode only, has an undocumented `/usage` format and no usage API for individual plans; some suppliers show usage only in a web console.

    **The standard:**

    - NIST SP 800-53 Rev. 5, SA-9: "Employ the following processes, methods, and techniques to monitor control compliance by external service providers on an ongoing basis: [Assignment: organization-defined processes, methods, and techniques]."
    - NIST AI 600-1, GV-6.2-004: "Establish policies and procedures for continuous monitoring of third-party GAI systems in deployment."

    **Options:**

    - **A: an account-level usage API required.** What gets built: C4 meets only with an API that returns the account's usage. Cost: 0.5 hours. Risk: rules out individual plans of several suppliers, Kiro's among them. Work later: none. Departure: none.
    - **B: a per-run usage figure in the run's own output required, with a hard stop (Decision 1).** What gets built: C4 meets when each run reports its tokens or credits where the adapter can read them; `rl-verify` keeps its own ledger of runs and usage. Cost: 0.5 hours, and the ledger in the `rl-verify` build. Risk: the ledger can drift from the supplier's bill; the monthly review compares them. Work later: the ledger's monthly comparison. Departure: none.
    - **C: console-only acceptable.** What gets built: C4 recorded only; usage read by hand at the monthly review. Cost: 0.5 hours. Risk: no pacing, and spend seen late. Work later: none. Departure: none.

    **Recommendation: B.** It gives the ongoing monitoring SA-9 and GV-6.2-004 ask for through the run's own figures, which the adapter reads on every run, without ruling out suppliers whose plans have no usage API; the hard stop of Decision 1 bounds what the ledger might miss.

## References

- Advisera: ["ISO 27001 Annex A Control 5.19"](https://advisera.com/iso27001/control-5-19-information-security-in-supplier-relationships/) (paraphrase only; no control text), checked 2027-01-01
- csf.tools: ["SA-9: External System Services"](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/), checked 2027-01-01
- csf.tools: ["SC-29: Heterogeneity"](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/), checked 2027-01-01
- csf.tools: ["SR-3(1): Diverse Supply Base"](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-3/sr-3-1/), checked 2027-01-01
- csf.tools: ["SR-6: Supplier Assessments and Reviews"](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/), checked 2027-01-01
- csf.tools: ["GV.SC: Cybersecurity Supply Chain Risk Management"](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/) (NIST CSF 2.0), checked 2027-01-01
- Kiro: ["Pricing"](https://kiro.dev/pricing), ["Headless mode"](https://kiro.dev/docs/cli/headless), ["Authentication"](https://kiro.dev/docs/getting-started/authentication), ["Models"](https://kiro.dev/docs/models), ["Data protection"](https://kiro.dev/docs/privacy-and-security/data-protection) and ["License"](https://kiro.dev/license), quoted from the project's research notes of 2027-01-01, not read again for this page, checked 2027-01-01
- NIST: ["Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile"](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) (NIST AI 600-1, risk 12, GOVERN 6.1 and 6.2), checked 2027-01-01
- OWASP: ["LLM01:2025 Prompt Injection"](https://genai.owasp.org/llmrisk/llm01-prompt-injection/), checked 2027-01-01
- OWASP: ["LLM03:2025 Supply Chain"](https://genai.owasp.org/llmrisk/llm032025-supply-chain/), checked 2027-01-01
- UpGuard: ["ISO 27001 Control 5.19: Information Security in Supplier Relationships"](https://www.upguard.com/compliance/iso-27001/5-19.md) (paraphrase only; no control text), checked 2027-01-01
