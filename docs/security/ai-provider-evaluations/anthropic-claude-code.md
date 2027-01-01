# AI provider evaluation: Claude, the coding agent

The evaluation record of Claude Code, the project's coding agent ([ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)), made with the [AI provider evaluation](../ai-provider-evaluation.md) procedure at the operator's order of 2027-01-01 that Claude Code be held to the same governance as the suppliers the procedure adds. Claude Code was adopted before the procedure existed, so this record is a re-evaluation of a supplier in use, not a step before adoption: nothing here stops its use, and each result below that departs, or that rests on a pending threshold, is raised as a brief in [Decisions](#decisions) or named as pending.

- **Role evaluated for:** the coding agent: Claude Code on the workstation, with its subagents (`prep`, `reviewer`, `scanner`, `verifier`) and hooks ([agent setup README](../../agents/README.md)).
- **Plan evaluated:** Anthropic's Ultra plan, a consumer plan under Anthropic's Consumer Terms, with the model-improvement setting ("Help improve our AI models") off, as the operator confirmed on 2027-01-01.
- **Evaluated:** 2027-01-01, by a coding agent (Claude Code, the supplier evaluated); every source was fetched with `curl` that day. Verifier check: not yet done (procedure step 5).
- **Thresholds in force:**
    - Decision 1 of the procedure, **answered B** by the operator on 2027-01-01: $40 a month with a hard stop, for the suppliers the procedure adds. As the decision states, the existing Claude plan sits outside that ceiling.
    - Decisions 2 to 6 of the procedure: **pending**. Each result that rests on one says "pending decision N" and what it would be under that decision's recommended option.
    - The [security policy](../policy.md)'s decision 1, answered A by the operator on 2027-01-01 ("A, recorded configuration, on the Ultra plan"): Claude Code is the one AI tool Internal information may pass through, under the recorded configuration (the setting off, the `/feedback` reports and session surveys turned off in each repository's `.claude/settings.json`, a quarterly check). Recorded on the branch `agent/policy-ai-classification`, not yet merged.

**A note on independence:** the agent that filled in this record runs on the supplier it evaluates. The `verifier` agent that checks it (step 5) runs on Claude too. That is the same-family question of the procedure's Decision 5, and the reason the operator's answers, not this record's results, are what count.

| ID | Criterion | Value (quoted where it rests on a sentence) | Source URL | Date read | Result |
|---|---|---|---|---|---|
| C1 | Plan price | Ultra: "For your longest tasks", "$200", "Per month"; "Prices shown don’t include applicable tax. Price and plans are subject to change at Anthropic's discretion." The price is not in the [design](../../phase-1-russetleaf-dev/design.md#cost)'s cost table or the [overview](../../overview.md)'s monthly total, whose $85 ceiling is "across all suppliers" ([ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s Update of 2026-12-29) | https://claude.com/pricing | 2027-01-01 | Outside Decision 1's ceiling, as Decision 1 states; departs from the rule that every recurring cost is counted (Decision 1 of 6 in [Decisions](#decisions)) |
| C2 | Overage and hard cap | Usage stops at the plan's limits unless usage credits are turned on: "Instead of being blocked when you reach one of your plan's limits, you can switch to consumption-based pricing at standard API rates and continue your work without interruption."; with them on, "Your usage continues until you reach your monthly spend limit, or your balance runs out with auto-reload off."; the limit is set by the account holder: "Click “Adjust limit” to control costs with a monthly spend limit. You can also select “Set to unlimited” if you prefer no spending restrictions." Whether usage credits are off on the operator's account is not recorded | https://claude.com/pricing and https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans | 2027-01-01 | Unknown: a hard stop exists while usage credits are off, which is not recorded (Decision 2 of 6 in [Decisions](#decisions)) |
| C3 | Projected use and cost | A flat price: the pacing in `tools/claude_usage.py` runs background work to "a target line from the week's start to 99.9% at the weekly reset", so the plan's weekly allowance is the projected use by design, and the cost is $200 a month while usage credits are off. The procedure's scope tiers count pull requests reviewed and do not apply to a coding agent | `tools/claude_usage.py` and `tools/claude_open_items_hook.py` (their docstrings); https://claude.com/pricing | 2027-01-01 | Meets at the flat price while usage credits stay off (C2); outside Decision 1's ceiling |
| C4 | Usage metering | Read by a program after every response: the status line's input carries "`rate_limits.five_hour.used_percentage`, `rate_limits.seven_day.used_percentage`" ("Percentage of the 5-hour or 7-day rate limit consumed, from 0 to 100"), which appear "only for" `claude.ai` "Pro, Max, and Ultra subscribers" and "only after the first API response in the session"; `tools/claude_usage.py` saves them and the hooks pace and stop on them. The session's `cost.total_cost_usd` is an "Estimated session cost in USD, computed client-side at list price" that "May differ from your actual bill." | https://code.claude.com/docs/en/statusline | 2027-01-01 | Pending decision 6; under its recommended option B (a per-run figure with a hard stop), meets once C2's hard stop is recorded |
| C5 | Training on inputs | "We will train new models using data from Free, Pro, Max, and Ultra accounts when this setting is on (including when you use Claude Code from these accounts)."; the pricing page's "Model training" row for Ultra: "Opt-out". The setting is off (the operator, 2027-01-01), and the security policy's decision 1 checks it quarterly | https://code.claude.com/docs/en/data-usage and https://claude.com/pricing | 2027-01-01 | Pending decision 2; under its recommended option B (no training, by a setting checked quarterly), meets; under option A (by contract), departs, since consumer terms rest on the setting |
| C6 | Retention | Sessions: "Users who don't allow data use for model improvement: 30-day retention period" (5 years with the setting on). Uploads by choice: "Transcripts shared via `/feedback`, or via `/bug` and `/share`, which report through the same path, are retained for 5 years."; a transcript shared after a session survey: "Shared transcripts are retained for up to 6 months." Both are turned off in russetleaf-docs's `.claude/settings.json` (`DISABLE_FEEDBACK_COMMAND` and `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY`, docs pull request #1163), and not yet in the other four repositories. On the workstation: "Claude Code clients store session transcripts locally in plaintext under" `~/.claude/projects/` "for 30 days by default" | https://code.claude.com/docs/en/data-usage | 2027-01-01 | Pending decision 3; under its recommended option A (30 days at most), meets for sessions opened in russetleaf-docs, and departs for sessions opened in the other four repositories until their settings carry the two lines (work the security policy's decision 1 already orders); the risk of Internal information held 30 days under a setting is Decision 3 of 6 in [Decisions](#decisions) |
| C7 | Where data goes | "Claude Code runs locally. To interact with the LLM, Claude Code sends data over the network. This data includes all user prompts and model outputs, encrypted in transit via TLS 1.2+."; personal data "is transferred to our servers in the US, or to other countries outside the European Economic Area (“EEA”) and the UK"; error reports, "error messages and stack traces from Claude Code's own internals, sent to a third-party error tracking service over TLS", on for Ultra sign-ins, with secrets, file paths and email addresses redacted; metrics, "sent to Anthropic and to third-party logging infrastructure over TLS", which "never include your code, prompts, or file paths". Neither is turned off in the project's settings. The sub-processor list is in Anthropic's trust center, which did not return text to `curl` | https://code.claude.com/docs/en/data-usage and https://www.anthropic.com/legal/privacy | 2027-01-01 | Meets the information classification as the security policy's decision 1 settles it (Internal information under the recorded configuration, never Secret); the regions are not pinned and the sub-processors were not read; the error reports and metrics are Decision 6 of 6 in [Decisions](#decisions) |
| C8 | License and openness | Proprietary; [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s exceptions table holds the row "**Claude Code** and hosted models (Claude, Amazon Bedrock) \| Proprietary \| Open-weight models (Phase 2 runs one with llama.cpp)", which draft [pull request #1155](https://github.com/russetleaf/russetleaf-docs/pull/1155) rewrites as a full section in the structure step 7 of the procedure asks for | [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) | 2027-01-01 | Meets [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) (the exception is recorded); pending decision 4: under its recommended option B (closed as an exception, with a fallback order), meets once the coding agent's fallback is tested (C16) |
| C9 | Authentication and key storage | A sign-in to the Claude account (`claude.ai`), not an API key: "On Linux, credentials are stored in" `~/.claude/.credentials.json` "with file mode `0600`." The file is not among the paths the project's `permissions.deny` rules in `.claude/settings.json` or the guard hook's `CREDENTIAL_PATHS` (`tools/claude_guard_hook.py`) refuse, while [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) says "credentials are excluded through the agent's permission settings" | https://code.claude.com/docs/en/authentication | 2027-01-01 | Departs: the agent's own credential is readable by the agent's tools (Decision 4 of 6 in [Decisions](#decisions)) |
| C10 | Terms on automation and harnesses | The Consumer Terms forbid, "Except when you are accessing our Services via an Anthropic API Key or where we otherwise explicitly permit it, to access the Services through automated or non-human means, whether through a bot, script, or otherwise."; the pricing page: "Claude Code is included in all paid plans." The project runs its agents inside Claude Code (subagents, hooks, scheduled resumes), Anthropic's own client, and no wrapper or gateway | https://www.anthropic.com/legal/consumer-terms and https://claude.com/pricing | 2027-01-01 | Meets (inference: Claude Code is the interface the plan includes; Claude Code's legal and compliance page was not read, since the guard hook refused the command that fetched it) |
| C11 | Supply chain of the client | "Claude Code publishes signed apt, dnf, and apk repositories."; the setup script installs from the stable apt channel with the key's fingerprint pinned (`CLAUDE_CODE_KEY_FPR` in `scripts/workstation/setup-ubuntu.sh`); "apt, dnf, and apk continue to require a manual upgrade because those commands need elevated privileges." | https://code.claude.com/docs/en/setup | 2027-01-01 | Meets (a signed repository, as the acceptable use rule requires) |
| C12 | Published assurance | The certifications article lists "ISO 27001:2022 (Information Security Management)", "ISO/IEC 42001:2023 (AI Management Systems)" and "SOC 2 Type I & Type II", and says "This article is about our commercial products such as Claude for Work and the Anthropic API."; for consumer plans, including "when accounts from those plans use Claude Code", it points to the consumer privacy collection, which lists no certification. The trust center's page did not return text to `curl` (its content is loaded by script) | https://privacy.claude.com/en/articles/10015870-what-certifications-has-anthropic-obtained, https://privacy.claude.com/en/collections/10663362-consumers and https://trust.anthropic.com/ | 2027-01-01 | Recorded; the certifications read are stated for the commercial products, and none was found stated for the consumer plan the project uses |
| C13 | Containment of untrusted input | The coding agent writes files and runs commands by design; its limits are the `permissions.deny` rules, the guard hook, auto mode's checks, pull requests only with the rulesets and the merge gate. Claude Code's Bash sandbox is not turned on; its page says, without it, "commands can read most of your files, including many credentials." | https://code.claude.com/docs/en/sandboxing | 2027-01-01 | Departs from C13's rule (read-only tools, no credentials reachable) by the role's nature (Decision 5 of 6 in [Decisions](#decisions)) |
| C14 | Capability fit | Tool use, web access, subagents and hooks, all in daily use; the status line's input names the model that answered ("`model.id`, `model.display_name`", "Current model identifier and display name"); context "Up to 1M" "varies by model" on the pricing page | https://code.claude.com/docs/en/statusline and https://claude.com/pricing | 2027-01-01 | Meets (the role's requirements are [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s, which the project is built on) |
| C15 | Model family | Anthropic's Claude family only (the pricing page's Ultra models: Fable, Opus, Sonnet and Haiku); no automatic routing to another family | https://claude.com/pricing | 2027-01-01 | Pending decision 5; it applies to reviewers, not to the writer; under its recommended option B, the project's `verifier` and `reviewer` agents, which run on Claude, the writer's family, depart until a reviewer of another family (`rl-verify`) is the main one and Claude only its marked fallback |
| C16 | Exit | The exit path the [supplier register](../suppliers.md) records: "The work goes on by hand, slower, with the same rules and checks"; or Claude Code through Amazon Bedrock after a recorded decision. The rules are plain Markdown in Git (`AGENTS.md`, [ADR 1068](../../phase-1-russetleaf-dev/adr/1068-agent-instruction-layers.md)). Data held by Anthropic: sessions for 30 days (C6). A monthly plan. The fallback has not been tested | The supplier register; https://claude.com/pricing | 2027-01-01 | Pending decision 4; under its recommended option B, departs until the fallback is tested (GV-6.2-006), which its option B puts at each yearly review |

## Projection

The procedure's projection method counts the pull requests a reviewer would be run on, by scope tier, and prices them by token or credit. Claude Code is the writer, not a reviewer, and its plan has a flat price, so the method's tiers do not apply. What applies:

| Measure | Value | Source |
|---|---|---|
| Price a month | $200, before tax | [Anthropic pricing](https://claude.com/pricing) |
| Use a month | The plan's weekly allowance: the pacing targets 99.9% of the weekly limit at each reset | `tools/claude_usage.py` (docstring) |
| Cost beyond the price | $0 while usage credits are off; with them on, standard API rates up to the monthly spend limit the account holder sets | [Manage usage credits](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans) |
| How use is read | Percentages of the five-hour and seven-day windows, after each response, in the status line's input; saved by `tools/claude_usage.py` to `~/.local/state/russetleaf/usage.json` | [Status line](https://code.claude.com/docs/en/statusline) |

## Decisions

Each brief below is pending the operator. The quotes were read on 2027-01-01, fetched with `curl` at the URL beside each. Step 7 of the procedure (the governance updates) follows the answers; until then, nothing in the governance documents changes because of this record.

**Decision 1 of 6: the Ultra plan's price in the cost table and the monthly total**

**The problem:** C1. The Ultra plan costs $200 a month, a recurring cost that the [design](../../phase-1-russetleaf-dev/design.md#cost)'s cost table and the [overview](../../overview.md)'s monthly total (about $38 to $59 always on) do not count. [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s Update of 2026-12-29 sets "a **ceiling of $85 a month across all suppliers**" and says "Every recurring cost is counted". `AGENTS.md` ("Recurring costs") asks that a cost change update the cost table and the monthly total, and that the monthly review check the total against every supplier's bill. Counting $200 inside the $85 ceiling is impossible, and the procedure's Decision 1 (answered B) already places the Claude plan outside the ceiling for AI suppliers.

**The standard:**

- NIST CSF 2.0, GV.SC-07: "The risks posed by a supplier, their products and services, and other third parties are understood, recorded, prioritized, assessed, responded to, and monitored over the course of the relationship" (<https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/>)
- No industry standard found that sets how a project's budget counts a subscription; sources searched: NIST SP 800-53 Rev. 5 SA-9, NIST CSF 2.0 GV.SC.
- Anthropic: Ultra, "$200", "Per month"; "Prices shown don’t include applicable tax. Price and plans are subject to change at Anthropic's discretion." (<https://claude.com/pricing>)
- Comparable production systems: the project's own practice, in [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s Update: "The AWS budget alarm stays at $50 and covers AWS alone; the monthly cost review adds the other suppliers' bills", a ceiling that covers some costs while the review sees them all.

**Options:**

- **A: count it, and raise the ceiling to $285 across all suppliers.** Builds: a Claude row in the design's cost table, the overview's monthly total at about $238 to $259 always on, and an Update to [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md) raising the ceiling. Cost: 1 hour, no new money (the plan is already paid). Risk: a ceiling $200 higher no longer constrains the demo hours, which it exists to limit. Leaves: nothing. Departure: none.
- **B: count it, outside the $85 ceiling.** Builds: a Claude row in the cost table, the overview's total shown as the ceiling's total plus the Claude plan (about $238 to $259 in all), and an Update to [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md) saying the ceiling covers every supplier but the coding agent's plan, whose flat price and hard stop (Decision 2) are checked at the monthly review. Cost: 1 hour, no new money. Risk: two figures to read. Leaves: nothing. Departure: from [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s "across all suppliers", by the Update the operator would approve.
- **C: leave it out of the cost table.** Builds: nothing; the price stays in this record only. Cost: none. Risk: the monthly review never checks the largest recurring bill. Leaves: the gap. Departure: from `AGENTS.md`'s recurring-cost rule and [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s "Every recurring cost is counted".

### Recommendation: B, count it, outside the $85 ceiling

**Why:**

- GV.SC-07 asks that a supplier's risks be "recorded" and "monitored over the course of the relationship"; B puts the plan's price where the monthly review checks it against the bill.
- It matches the procedure's Decision 1, answered B, which already places the Claude plan outside the AI ceiling, so one rule holds in both places.
- The $85 ceiling exists to keep the variable cost, the demo hours, in check; the Claude plan is flat, and Decision 2's hard stop holds it flat.

**Why not the others:**

- **A, raise the ceiling to $285:** the ceiling would no longer limit the demo hours.
- **C, leave it out:** the monthly review would not see the largest recurring cost.

**Decision 2 of 6: usage credits off as the plan's hard stop**

**The problem:** C2. The procedure's Decision 1 (answered B) requires a hard stop for the suppliers it adds; the Claude plan sits outside that decision, but it has the same exposure. The plan stops at its limits only while usage credits are off; once turned on, use continues at API rates up to a monthly spend limit the account holder sets, or without one ("Set to unlimited"). The operator's account's setting is not recorded, and nothing checks it.

**The standard:**

- NIST SP 800-53 Rev. 5, SA-9: "Employ the following processes, methods, and techniques to monitor control compliance by external service providers on an ongoing basis: [Assignment: organization-defined processes, methods, and techniques ] ." (<https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/>)
- No industry standard found that sets a spending cap; sources searched: NIST SP 800-53 Rev. 5 SA-9, NIST CSF 2.0 GV.SC.
- Anthropic: "Instead of being blocked when you reach one of your plan's limits, you can switch to consumption-based pricing at standard API rates and continue your work without interruption."; "Click “Adjust limit” to control costs with a monthly spend limit. You can also select “Set to unlimited” if you prefer no spending restrictions." (<https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans>)
- Comparable production systems: the supplier in the procedure's worked example, whose individual plans pause usage by default when their credits run out (as the procedure quotes it), and the project's pacing, which already stops background work before each window's limit (`tools/claude_usage.py`).

**Options:**

- **A: usage credits off, in the recorded configuration, checked quarterly.** Builds: the security policy's recorded configuration names usage credits off at **Settings > Usage**, checked with the model-improvement setting at each quarterly review. Cost: 0.5 hours, 2 minutes a quarter, no money. Risk: work stops at a weekly limit until the reset. Leaves: nothing. Departure: none.
- **B: usage credits on, with a $40 monthly spend limit.** Builds: as A, with usage credits on and the limit at the procedure's Decision 1 figure, the spend counted in the monthly total. Cost: 0.5 hours, up to $40 a month. Risk: $40 of API rates buys little use. Leaves: the monthly check of the spend. Departure: none.
- **C: no rule.** Builds: nothing. Cost: none. Risk: usage credits turned on without a limit bill at API rates with no ceiling. Leaves: nothing. Departure: from the principle of the procedure's Decision 1, a hard stop for every AI supplier.

### Recommendation: A, usage credits off, checked quarterly

**Why:**

- SA-9 asks for ongoing monitoring by "organization-defined processes"; the quarterly check the security policy's decision 1 already sets covers this setting at 2 minutes' cost.
- Anthropic's page shows the stop is the default behavior ("Instead of being blocked") and that only turning usage credits on removes it, so A keeps the stop the plan already gives.
- The pacing already stops background work before each limit, so a stop at the weekly limit costs little.

**Why not the others:**

- **B, a $40 spend limit:** adds spend for little use, and the pacing already plans the work to the allowance.
- **C, no rule:** leaves a possible uncapped bill unchecked.

**Decision 3 of 6: a risk-register row for Internal information held by Anthropic**

**The problem:** C6. Under the security policy's decision 1 (answered A), Internal information (account names, internal hostnames, logs, cluster output, private repositories' content) passes through Claude Code, and Anthropic keeps each session for 30 days because, and only while, a setting is off. A setting can be turned on by mistake, reset, or its terms changed. The [risk register](../risk-register.md) has R14 (an AI assistant's harmful change) but no row for Internal information held by the supplier, and step 7 of the procedure asks for a row for each accepted departure.

**The standard:**

- OWASP LLM03:2025: "Unclear T&Cs and data privacy policies of the model operators lead to the application’s sensitive data being used for model training and subsequent sensitive information exposure."; "Regularly review and audit supplier Security and Access, ensuring no changes in their security posture or T&Cs." (<https://genai.owasp.org/llmrisk/llm032025-supply-chain/>)
- NIST SP 800-53 Rev. 5, RA-3: "Conduct a risk assessment, including: Identifying threats to and vulnerabilities in the system;" and "Document risk assessment results in [Assignment: security and privacy plans , risk assessment report , [Assignment: organization-defined document ] ] ;" (<https://csf.tools/reference/nist-sp-800-53/r5/ra/ra-3/>)
- Anthropic: "Users who allow data use for model improvement: 5-year retention period to support model development and safety improvements"; "Users who don't allow data use for model improvement: 30-day retention period" (<https://code.claude.com/docs/en/data-usage>)
- Comparable production systems: Anthropic's commercial terms keep the same 30 days by contract ("Standard: 30-day retention period", the same page), and zero retention only on Claude for Enterprise.

**Options:**

- **A: a new row, R47, treated by Reduce.** Builds: a row "Internal information is held by Anthropic for 30 days, and for 5 years if the model-improvement setting is turned on", with the controls of the recorded configuration (the setting off and checked quarterly, the two feedback variables in each repository, Secret information never sent, LLM03's review at each change of terms). Cost: 0.5 hours, no money. Risk: the residual risk is the setting's, between checks. Leaves: nothing. Departure: none.
- **B: move to commercial terms.** Builds: a Team seat or API billing, so the 30 days and no training hold by contract; the row records the contract as the control. Cost: 2 hours, and money at Team or API prices, a further brief. Risk: lowest. Leaves: reworking the pacing, which reads the subscription's windows. Departure: none.
- **C: no row.** Builds: nothing; the policy's text is the only record. Cost: none. Risk: the risk is not rated or reviewed. Leaves: nothing. Departure: from step 7 of the procedure and RA-3's documented results.

### Recommendation: A, a new risk-register row

**Why:**

- RA-3 asks that the risk be identified and its result documented; the register is where the project documents it, and its review dates bring it back.
- LLM03's scenario is exactly a setting or its terms changing; the row names the quarterly review as the control LLM03 gives ("Regularly review and audit supplier Security and Access").
- It costs no money and matches the security policy's answer A, which chose the setting over a contract.

**Why not the others:**

- **B, commercial terms:** costs money and reworks the pacing for a protection the policy's answer chose not to buy.
- **C, no row:** leaves the risk unrated, against RA-3.

**Decision 4 of 6: Claude Code's own credential in the deny rules**

**The problem:** C9. Claude Code stores its sign-in to the Claude account (`claude.ai`) in `~/.claude/.credentials.json`. The project's `permissions.deny` rules and the guard hook refuse the AWS, GitHub CLI, Kubernetes, Talos, Bitwarden, Argo CD and Git credential files, but not this one, so the agent's own tools can read the token that bills the Ultra plan and reaches the account's sessions. [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) says "credentials are excluded through the agent's permission settings", and `AGENTS.md` ("Never print a file that can hold a credential") lists the files by kind; this file is missing from both lists.

**The standard:**

- NIST SP 800-53 Rev. 5, IA-5 (part): "Protecting authenticator content from unauthorized disclosure and modification;" (<https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-5/>)
- NIST SP 800-53 Rev. 5, AC-6: "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks." (<https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-6/>)
- Anthropic: "On Linux, credentials are stored in" `~/.claude/.credentials.json` "with file mode `0600`." (<https://code.claude.com/docs/en/authentication>); "commands can read most of your files, including many credentials." (<https://code.claude.com/docs/en/sandboxing>)
- Comparable production systems: the project's own deny rules for every other credential file it holds (`.claude/settings.json`), described in risk R18.

**Options:**

- **A: add the file to the deny rules, the guard hook and `AGENTS.md`'s list.** Builds: `Read` and `Edit` deny rules for `~/.claude/.credentials.json` in each repository's `.claude/settings.json`, the path in the guard hook's `CREDENTIAL_PATHS` with its tests, and the file named in `AGENTS.md`'s list. Cost: 2 hours, no money. Risk: as for the other files, a script that opens the file itself is not caught. Leaves: nothing. Departure: none.
- **B: A, and Claude Code's Bash sandbox with the credential files denied.** Builds: A, and the sandbox turned on with a filesystem rule denying every credential path, so Bash commands cannot read them either. Cost: about 6 hours, with tests of every workflow the agents run (`rl-agent-push`, `rl-agent-gh`, the SSH agent, pre-commit). Risk: workflows that break under the sandbox. Leaves: nothing. Departure: none.
- **C: record the gap as a controlled deviation.** Builds: a risk-register row. Cost: 0.5 hours. Risk: the token stays readable. Leaves: the gap. Departure: from [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s "credentials are excluded".

### Recommendation: A, add the file to the deny rules, the guard hook and the list

**Why:**

- IA-5 asks that authenticator content be protected from "unauthorized disclosure", and AC-6 limits a process acting for the user to what its task needs; no task of an agent reads its own sign-in token.
- It closes a gap against [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s own rule with the project's existing mechanism, at no cost.
- B's sandbox is the stronger control, and is Decision 5's question for every path, not only this one.

**Why not the others:**

- **B, with the sandbox:** the right question, but for all credential paths at once, which Decision 5 raises.
- **C, a deviation:** accepts a gap that a deny rule closes in 2 hours.

**Decision 5 of 6: containment of the coding agent**

**The problem:** C13. The procedure's rule is "Read-only tools, no credentials in the session"; the coding agent writes files, runs commands and reaches the network by the nature of its role, and the workstation holds credential files its commands could read, limited today by the deny rules and the guard hook, which `CLAUDE.md` calls defense in depth, "not a complete control". Claude Code offers a Bash sandbox (`bubblewrap` on Linux) that the project has not turned on. The verifier and reviewer roles can be read-only; the writer cannot.

**The standard:**

- OWASP LLM06:2025 Excessive Agency: "Limit the permissions that LLM extensions are granted to other systems to the minimum necessary in order to limit the scope of undesirable actions." (<https://genai.owasp.org/llmrisk/llm062025-excessive-agency/>)
- NIST SP 800-53 Rev. 5, AC-6: "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks." (<https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-6/>)
- Anthropic: "commands can read most of your files, including many credentials. You can deny access to specific files."; "To turn on Bash sandboxing, run `/sandbox` in Claude Code and choose a sandbox mode. On Linux and WSL2, install two packages first." (<https://code.claude.com/docs/en/sandboxing>)
- Comparable production systems: [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s Phase 2 GitHub Action, which runs in CI with job-level permissions and returns pull requests only, a writer contained by the runner rather than by the workstation.

**Options:**

- **A: record the writer's write access as a controlled deviation from C13.** Builds: a risk-register row naming the requirement (the role writes), that write access is used only for the worktrees and branches the agents own, and the controls (pull requests only, the rulesets, the merge gate, the deny rules, the guard hook, auto mode's checks); C13's rule then reads "for reviewer roles" in the procedure. Cost: 1 hour, no money. Risk: a command that reads a credential file without naming it (a script) is not caught. Leaves: nothing. Departure: from C13's rule, recorded as controlled.
- **B: A, and Claude Code's Bash sandbox turned on, with every credential path denied.** Builds: A, the two packages in the setup script, the sandbox mode in each repository's settings, filesystem deny rules for the credential paths, and the network allowlist the agents' work needs, with a test of each workflow. Cost: about 8 hours, no money. Risk: workflows that break under the sandbox. Leaves: keeping the network allowlist current. Departure: none beyond A's.
- **C: no change.** Builds: nothing; C13 stays **departs**. Cost: none. Risk: as today. Leaves: the open departure. Departure: from C13's rule, not recorded as controlled.

### Recommendation: B, a controlled deviation and the sandbox

**Why:**

- LLM06 and AC-6 ask for the minimum permissions the task needs; the writer needs its worktree and the network it uses, not the home folder's credential files, which the sandbox can deny to every command, scripts included.
- Anthropic's own page says that without the sandbox "commands can read most of your files, including many credentials", the gap the guard hook's docstring names ("a script that opens a file itself is not caught").
- The write access itself cannot be removed from a writer, so it is recorded as a controlled deviation, with the controls that limit it, as `AGENTS.md` requires.

**Why not the others:**

- **A, the deviation only:** records the gap without closing the part a sandbox closes.
- **C, no change:** leaves a departure unrecorded, against `AGENTS.md`'s rule on accepted deviations.

**Decision 6 of 6: Claude Code's error reports and metrics to third-party services**

**The problem:** C7. With an Ultra sign-in, Claude Code sends error reports to "a third-party error tracking service" and metrics "to Anthropic and to third-party logging infrastructure". Anthropic redacts secrets, file paths and email addresses from error reports, and says metrics never carry code, prompts or file paths. The project's settings turn off neither. The security policy's decision 1 approved Claude Code, not the third parties, and their names are in the trust center, which did not return text to `curl`.

**The standard:**

- NIST AI 600-1, GV-6.1-007: "Inventory all third-party entities with access to organizational content and establish approved GAI technology and service provider lists." (<https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf>, read from the PDF's text)
- NIST SP 800-53 Rev. 5, SA-9: "Require that providers of external system services comply with organizational security and privacy requirements and employ the following controls: [Assignment: organization-defined controls ] ;" (<https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/>)
- Anthropic: "**Error reports**: error messages and stack traces from Claude Code's own internals, sent to a third-party error tracking service over TLS. Claude Code redacts known patterns of secrets, file paths, email addresses, and other personal information before anything leaves your machine. Set `DISABLE_ERROR_REPORTING=1` to opt out."; "**Metrics**: latency, reliability, and usage patterns, sent to Anthropic and to third-party logging infrastructure over TLS. Metrics never include your code, prompts, or file paths. Set `DISABLE_TELEMETRY=1` to opt out."; "Setting `DISABLE_TELEMETRY` or `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` also disables feature-flag evaluation, which can make Remote Control unavailable; `DISABLE_ERROR_REPORTING` doesn't." (<https://code.claude.com/docs/en/data-usage>)
- Comparable production systems: Anthropic's defaults for its cloud providers: "By default, error reporting, telemetry, and bug reporting are disabled when using Amazon Bedrock, Google Cloud's Agent Platform, Microsoft Foundry, or Claude Platform on AWS." (the same page)

**Options:**

- **A: turn off error reports only.** Builds: `DISABLE_ERROR_REPORTING` set to `1` under `env` in each repository's `.claude/settings.json`, beside the two feedback variables. Cost: 0.5 hours, no money. Risk: metrics still go to third parties, without content by Anthropic's statement. Leaves: nothing. Departure: none.
- **B: turn off error reports and metrics.** Builds: A, and `DISABLE_TELEMETRY` set to `1`. Cost: 0.5 hours, no money. Risk: feature flags stop, so features that need them, such as Remote Control, may not work. Leaves: nothing. Departure: none.
- **C: leave both on, and record the third parties.** Builds: the third parties named in the supplier register once read from the trust center. Cost: 1 hour, no money. Risk: error messages, redacted by pattern, reach a service the project has not assessed. Leaves: the trust center read by hand. Departure: none.

### Recommendation: A, turn off error reports only

**Why:**

- GV-6.1-007 asks for an inventory of third parties "with access to organizational content"; error reports are the one flow that carries the project's text (error messages), redacted only by pattern, and A removes it.
- Anthropic states metrics "never include your code, prompts, or file paths", so they carry no organizational content, and turning them off would also stop feature flags.
- It follows the same mechanism as the two feedback variables the security policy's decision 1 already set.

**Why not the others:**

- **B, both off:** stops feature flags for flows that carry no project content.
- **C, both on:** leaves redacted-by-pattern error text with a service not assessed, against SA-9's requirement that providers meet the organization's requirements.

## References

- Anthropic: ["Authentication"](https://code.claude.com/docs/en/authentication), ["Data usage"](https://code.claude.com/docs/en/data-usage), ["Sandboxing"](https://code.claude.com/docs/en/sandboxing), ["Advanced setup"](https://code.claude.com/docs/en/setup) and ["Status line"](https://code.claude.com/docs/en/statusline), checked 2027-01-01
- Anthropic: ["Pricing"](https://claude.com/pricing) and ["Manage usage credits for paid Claude plans"](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans), checked 2027-01-01
- Anthropic: ["Consumer Terms of Service"](https://www.anthropic.com/legal/consumer-terms) and ["Privacy Policy"](https://www.anthropic.com/legal/privacy), checked 2027-01-01
- Anthropic: ["What Certifications has Anthropic obtained?"](https://privacy.claude.com/en/articles/10015870-what-certifications-has-anthropic-obtained), the ["Consumers"](https://privacy.claude.com/en/collections/10663362-consumers) collection and the ["Anthropic Trust Center"](https://trust.anthropic.com/) (no text returned to `curl`), checked 2027-01-01
- csf.tools: ["AC-6: Least Privilege"](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-6/), ["IA-5: Authenticator Management"](https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-5/), ["RA-3: Risk Assessment"](https://csf.tools/reference/nist-sp-800-53/r5/ra/ra-3/) and ["SA-9: External System Services"](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/) (NIST SP 800-53 Rev. 5), checked 2027-01-01
- csf.tools: ["GV.SC: Cybersecurity Supply Chain Risk Management"](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/) (NIST CSF 2.0), checked 2027-01-01
- NIST: ["Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile"](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) (NIST AI 600-1, GV-6.1-007), checked 2027-01-01
- OWASP: ["LLM03:2025 Supply Chain"](https://genai.owasp.org/llmrisk/llm032025-supply-chain/) and ["LLM06:2025 Excessive Agency"](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/), checked 2027-01-01
