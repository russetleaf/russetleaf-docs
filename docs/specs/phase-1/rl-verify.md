# Spec: `rl-verify`, a provider-neutral second verifier

- **Issue:** none yet; opened with the build
- **Plan:** outside the plan steps; project work the operator asked for on 2027-01-01, to replace the Kiro-only proposal the operator set aside the same day ("pilot waits for the new design")
- **Tier / estimate:** project work (`pm`) / 14–20 agent hours for decision 1's option A, with the other decisions' own estimates below
- **Status:** Draft; ten decisions pending the operator. Nothing is built, bought or configured. The quoted passages were read on 2027-01-01 with WebFetch (web pages) or `pdftotext` (the NIST PDFs) by the agent that wrote this spec. The provider table and the facts about each tool come from the research of 2027-01-01, `~/.local/state/russetleaf/research/verifier-provider-neutral-research.md` (outside the repository), and carry that research's URLs
- **Dates:** started 2027-01-01

## Goal

One command, `rl-verify`, reviews a change (a diff, or a branch against its base) with whichever AI provider the project has chosen, and returns findings in one fixed JSON form, whatever the provider. Changing provider (Kiro one month, Codex the next, a self-hosted model later) changes one line of a policy file the operator approves, and nothing else. A scope policy decides, from the change's class and a budget tier, whether a run happens at all, and records every skip. The result is advice to the operator and the agents: `rl-verify` never approves, never merges and never counts toward the merge gate.

## Context

- **What the operator asked for:** "a verifier system that could easily swap out providers, such that it essentially just has one endpoint where is calls the agreed upon vendor. it could be Kiro one month, or Codex another. maybe in the future, i might have self hosted llm, and it would just call that." And: "scope hooks ... depending on a classification system, it may return results, or might not, e.g. maybe only production if our budget is small, but maybe everything if we decide to choose a more robust plan, or host our own llm." The operator leans toward building `rl-verify` thin, with PR-Agent, an open-source AI reviewer under the MIT license, as the likely HTTP back end.
- **What exists now:**
    - The project's own `verifier` agent (`.claude/agents/verifier.md`) checks procedures and quoted standards against the vendors' pages, and the `reviewer` agent reads every agent branch; both are Claude, the same family as the writer ([agent setup README](../../agents/README.md#agents)). The reviewer's "report is evidence, never an approval" (`AGENTS.md`).
    - The merge gate refuses the merge of a production change until the operator approves its head commit; a change is production when a changed file matches the repository's `.github/merge-gate-paths.txt`, read from the base branch, or its **Change** section is filled ([agent merge gate spec](agent-merge-gate.md), decision 6).
    - Agents call GitHub only through `rl-agent-gh`, with a token minted per call, and the App's key sits in the GNOME keyring ([agent merge gate spec](agent-merge-gate.md), Approach part (d)).
    - The earlier Kiro-only proposal (`~/.local/state/russetleaf/briefs/ready/kiro-verifier-proposal.md`, outside the repository) had its decision 1 answered A (a 30-day Kiro pilot) and then set aside the same day; nothing of it was recorded in the repository, and its measurements, credentials and data-use points carry over here where they still apply.
    - LiteLLM is the Phase 2 gateway for every model call, from [Phase 2 step 2.2](../../phase-2-ai-mlops/plan.md#step-22-litellm-gateway); it is in the [supplier register](../../security/suppliers.md) because its releases were compromised twice in 2026, and how it is taken in is pending the operator there.
- **Depends on:** the answers below; the AI provider evaluation procedure, being written on the branch `agent/ai-provider-evaluation` as `docs/security/ai-provider-evaluation.md` (not yet on `main`), which every provider passes before `rl-verify` may call it.
- **Lead times:** an API key or a plan from the chosen provider (decision 5), created by the operator; none waits on a third party's review.

## Scope

- **In:** the command `rl-verify` and its installer; the findings schema; the adapters (command line and HTTP); the scope policy and its classifier; the budget meter, its ledger and its stop; the conflict flow into `open-items.md` and decision briefs; the setup guide for the provider's key; the governance updates (supplier register, threat model, risk register, statement of applicability, [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s exceptions, and an ADR for the second verifier).
- **Out:** replacing the project's Claude `verifier` agent, whose core job (checking procedures and quotes against vendor pages) no candidate back end does; making any AI result a required check or an approval; a GitHub Actions workflow, unless decision 2 says otherwise; the Phase 2 cluster LiteLLM itself (step 2.2), which `rl-verify` can point at once it exists.

## Approach

### The shape

```text
caller (prep or reviewer agent, or the operator)
  -> rl-verify --base <ref> --head <ref>   or   --diff <file>
       1. classify the change (production or not; code, spec, procedure or docs)
       2. read the policy: tier, provider, model, cap
       3. decide: run, or skip (recorded with its reason)
       4. call one adapter:  kiro | codex | http (engine: direct or pr-agent)
       5. validate the adapter's answer against the findings schema
       6. append the run to the ledger; print the findings JSON
```

`rl-verify` is thin: it owns the input, the classification, the policy, the schema, the ledger and the stop. The model call is the adapter's. Nothing in `rl-verify` knows a vendor's name except the adapter the policy names.

### Input

- **The change:** `--base <ref> --head <ref>` in a clean working tree (the diff is `git diff <base>...<head>`), or `--diff <file>` holding a unified diff. An optional `--pr <number>` adds the pull request's body to the prompt as untrusted text, read through `rl-agent-gh pr view`.
- **The class:** worked out by `rl-verify` itself (below). A caller may pass `--class <class>` only to raise it, never to lower it, as the merge gate lets a pull request's body add production but never remove it.
- **The prompt:** read from the installed copy (`~/.local/lib/rl-verify/prompts/<kind>.md`), never from the branch under review, the principle of the merge gate's decision 18, so a change cannot rewrite the instructions that judge it.

### Output: the findings schema

One JSON document per run, the same for every provider, versioned as `rl-verify/v1` and kept as a JSON Schema in `tools/rl_verify/schema/findings-v1.json`:

| Field | Type | Holds |
|---|---|---|
| `schema` | string | `rl-verify/v1` |
| `run_id` | string | A UUID for the run |
| `started_at`, `finished_at` | string | UTC times, ISO 8601 |
| `repo`, `base`, `head` | string | The repository and the two commits (or the diff file's SHA-256) |
| `class` | object | `production` (true or false), `kind` (`code`, `spec`, `procedure` or `docs`), and `source` (`paths`, `change-section` or `caller`) |
| `tier` | string | `small`, `standard` or `full` |
| `outcome` | string | `reviewed`, `skipped-by-policy`, `skipped-by-budget`, `failed` or `partial` |
| `skip_reason` | string or null | Why a run was skipped: the rule that matched, or the ledger's reading against the cap |
| `provider`, `adapter`, `model` | string | Such as `openai`, `http` and the model ID the policy pinned |
| `model_confirmed` | boolean | Whether the provider's own output named the model that answered |
| `tokens` | object or null | `input`, `cached_input`, `output`, `reasoning`, where the provider reports them |
| `credits` | number or null | Plan credits, for providers that count in credits (Kiro) |
| `cost_usd` | number or null | The cost of the run, with `cost_source`: `provider` (reported by the provider or gateway), `computed` (tokens times the policy's price table) or `unknown` |
| `findings` | array | One object per finding (below) |
| `coverage` | object | Files not reviewed and chunks failed, where the engine reports them |

Each finding holds `id`, `file`, `start_line`, `end_line`, `severity` (`critical`, `high`, `medium`, `low` or `info`), `category` (`security`, `correctness`, `departure`, `procedure`, `style`), `claim`, `quotes` (a list of `text` and `url`: the passage the finding rests on, with its URL, or a file and line of the repository), and `grounded` (true only when at least one quote has a URL or a repository line). A finding without a source is kept and marked `grounded: false`. The schema is enforced at the model where the adapter allows it (`codex exec --output-schema`, the `response_format` JSON schema on an OpenAI-compatible endpoint) and by `rl-verify`'s own validation of every answer; an answer that fails validation makes the run `failed`, never a run with no findings.

A SARIF 2.1.0 converter is built only if decision 9 publishes findings to code scanning.

### Adapters

| Adapter | Runs | Reaches | Structured answer | Usage read from |
|---|---|---|---|---|
| `codex` | `codex exec --json --output-schema <schema> --ephemeral -m <model>`, read-only sandbox (the default) | OpenAI with an API key, or any model behind LiteLLM through Codex's `model_providers` setting | Enforced by `--output-schema` | The `turn.completed` event's `usage` tokens; cost computed |
| `http`, engine `direct` | One chat-completions call with `rl-verify`'s own prompt | One OpenAI-compatible base URL: a vendor's API, LiteLLM, vLLM or llama.cpp's server | The `response_format` JSON schema | The response's token counts and, through LiteLLM, its cost header |
| `http`, engine `pr-agent` | PR-Agent's plain diff mode, `--diff-file <file> --json-output <path> review`, with host configuration only | The same base URL, set through `OPENAI__API_BASE` | PR-Agent's `--json-output`, mapped to the schema | The `--json-output` token usage, and `output_run_cost` |
| `kiro` | `kiro-cli chat --no-interactive` with `--model <id>`, in text mode | Kiro, with `KIRO_API_KEY` | Asked for in the prompt and validated, since Kiro documents no schema for the answer | The credits line on stderr, which Kiro prints only in text mode |

- **Command-line adapters** exist for vendors reachable only through their own client: Kiro, whose FAQ forbids "third-party automation harnesses ... that route requests outside of Kiro's native interfaces", and Codex signed in with a ChatGPT plan. A wrapper that only runs `kiro-cli` and reads its output is read as a native interface; the FAQ does not define "harness", so the build confirms that reading with AWS before the Kiro adapter is used (research, section 3).
- **The HTTP adapter** speaks one wire format. Whether the URL is a vendor, the project's LiteLLM or a self-hosted server is configuration, which is what makes a self-hosted model later a change of URL (research, section 4). How it reaches a vendor before Phase 2's LiteLLM exists is decision 6.
- **PR-Agent as the HTTP engine:** PR-Agent already picks its provider by one configuration key through LiteLLM, reviews a raw diff with no pull request and no GitHub token, writes JSON with token usage and a coverage object, runs single-shot calls with no tool use, and keeps approval off and host-only (research, section 7). It does not classify, budget, emit SARIF, host Kiro or a ChatGPT-plan Codex, read files beyond the diff and a few lines of context, or check a quote against its URL (research, section 7.9). Whether it is the engine, or `rl-verify`'s own prompt is, is part of decision 1.
- **Every adapter runs with no GitHub token,** no write access to the repository, and no tools beyond reading files (`codex exec`'s read-only sandbox; Kiro's `--trust-tools` limited to reads; PR-Agent, which has no tools). The diff is untrusted input to the model: OWASP LLM01 says "Indirect prompt injections occur when an LLM accepts input from external sources, such as websites or files." ([OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)), and its mitigations "Restrict the model's access privileges to the minimum necessary for its intended operations." and "Separate and clearly denote untrusted content to limit its influence on user prompts." are built in: the diff and the pull request body are passed inside marked blocks, and the findings are validated against the schema.

### What each provider can and cannot do

From the research of 2027-01-01 only; each cell rests on the URL in its row's last column. "Not found" means the research did not find it on the pages read.

| Provider or back end | How it is reached | Structured answer | Per-run usage | Model pinning | Data use | Scripted use under the terms | License | Sources |
|---|---|---|---|---|---|---|---|---|
| Codex CLI (OpenAI) | `codex exec`, headless; "By default, `codex exec` runs in a read-only sandbox." | `--output-schema`, "Path to a JSON Schema for the model's final response."; `--json` events | `turn.completed` carries input, cached input, output and reasoning tokens; no dollar figure found | `--model`; `model_provider` and `model_providers.<id>.base_url` can point it at LiteLLM | Plus and Pro: "we may use your content to train our models" unless opted out; API and Business: not used for training by default, API inputs kept "for up to 30 days" | `codex exec` and "scriptable workflows" listed on Plus, Pro, Business and API key; "API keys are still the recommended default for automation." | Apache-2.0 | <https://learn.chatgpt.com/docs/non-interactive-mode>, <https://learn.chatgpt.com/docs/developer-commands?surface=cli>, <https://learn.chatgpt.com/docs/auth>, <https://learn.chatgpt.com/docs/pricing>, <https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance>, <https://openai.com/enterprise-privacy/>, <https://github.com/openai/codex> |
| Kiro (Amazon) | `kiro-cli` only; no HTTP API documented | JSON Lines events with `--output-format stream-json`; no schema for the final answer | Credits line on stderr in text mode only ("With `--output-format stream-json`, Kiro does not print the line.") | `--model <id>` | Not in this research; the Kiro proposal records that individual plans' content may be used "for model training" unless opted out | "automation in software development (ex: reviews during CI/CD)" permitted; third-party harnesses "not permitted" | Proprietary (the Kiro proposal) | <https://kiro.dev/pricing>, <https://kiro.dev/docs/cli/headless> |
| LiteLLM (gateway) | One OpenAI-format API in front of OpenAI, Anthropic, Bedrock, vLLM, Ollama and OpenAI-compatible endpoints; llama.cpp through the generic `openai/` route | JSON-schema response format, passed to the back end | Spend per key through `/key/info`; a cost header per response (seen only in search) | Per-key model lists | That of the back end | Not applicable (self-hosted software) | MIT, except `litellm/enterprise/` | <https://docs.litellm.ai/docs/providers>, <https://docs.litellm.ai/docs/proxy/key_budgets>, <https://docs.litellm.ai/docs/proxy/virtual_keys>, <https://docs.litellm.ai/docs/enterprise>, <https://raw.githubusercontent.com/BerriAI/litellm/main/LICENSE> |
| OpenAI API, behind the HTTP adapter | An API key, usage-based | JSON-schema response format | Token counts in the response (not read for this spec) | The model ID per call | Not used for training by default; retained "for up to 30 days" | The documented automation path | Proprietary service | <https://openai.com/enterprise-privacy/>, <https://openai.com/policies/services-agreement/> |
| Anthropic API, behind LiteLLM | `ANTHROPIC_API_KEY` | JSON-schema response format | As LiteLLM | The model ID per call | Not in this research | Not in this research | Proprietary service | <https://docs.litellm.ai/docs/providers/anthropic> |
| Amazon Bedrock, behind LiteLLM | `bedrock/` prefix; boto3 credentials, including `aws_role_name` and `aws_web_identity_token` | As LiteLLM | As LiteLLM | The model ID per call | Not in this research | Not in this research | Proprietary service | <https://docs.litellm.ai/docs/providers/bedrock> |
| Self-hosted vLLM or llama.cpp | `hosted_vllm/` or `openai/` with `api_base`; llama-server offers "OpenAI API compatible chat completions" | llama-server's "Schema-constrained JSON response format" | Tokens only; no money per run | The model the server loads | Stays on the project's hardware | Not applicable | That of the model weights ([ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s Update of 2026-12-29) | <https://docs.litellm.ai/docs/providers/vllm>, <https://docs.litellm.ai/docs/providers/openai_compatible>, <https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md> |
| PR-Agent (engine, not a provider) | Local Python or Docker; plain diff mode with no token and no pull request | `--json-output` with token usage and coverage; the model answers in YAML | Token usage; `output_run_cost` estimate | `[config] model` and `fallback_models` | That of the back end | Not applicable | MIT | <https://raw.githubusercontent.com/qodo-ai/pr-agent/main/docs/docs/usage-guide/plain_diff_mode.md>, <https://raw.githubusercontent.com/qodo-ai/pr-agent/main/docs/docs/commands/review.md>, <https://raw.githubusercontent.com/qodo-ai/pr-agent/main/pr_agent/settings/configuration.toml>, <https://raw.githubusercontent.com/qodo-ai/pr-agent/main/LICENSE> |

What no candidate does, from the same research: check a quoted standard against its URL, read the project's rules beyond what the prompt injects, or run the repository's tests. That stays with the Claude `verifier` and `reviewer` agents and the checks.

A new provider is added only after it passes the AI provider evaluation procedure (`docs/security/ai-provider-evaluation.md`, on the branch `agent/ai-provider-evaluation`): its costs and projected use, its data terms, its license and whether it is paid or open weights, and where it departs from the project's criteria. The procedure's record is linked from the provider's row in the [supplier register](../../security/suppliers.md).

### The scope policy

**The class** is worked out from the change itself, never from the author's word:

- **Production:** a changed file matches the repository's `.github/merge-gate-paths.txt`, read from the base branch (`git show <base>:.github/merge-gate-paths.txt`) with the matcher of `tools/check_merge_gate.py`, or the pull request's **Change** section is filled. This is the merge gate's definition (decision 6 of the [agent merge gate spec](agent-merge-gate.md)), so the two can never disagree.
- **Kind,** the highest that any changed file reaches, in this order: `code` (programs, scripts, workflows, OpenTofu, Kubernetes manifests and charts), `spec` (`docs/specs/`, ADRs, and the decision log), `procedure` (setup guides under `docs/*/setup/` and runbooks), then `docs` (every other Markdown file).

**The tier** is set in the policy file, `tools/rl_verify/policy.toml`, read from the base branch like the paths list. Since `/tools/` is on `russetleaf-docs`' merge-gate list, a change of tier, provider, model or cap is a production change that the operator approves. The tiers:

| Class | `small` | `standard` | `full` |
|---|---|---|---|
| Production, any kind | Run | Run | Run |
| Not production, `code` | Skip | Run | Run |
| Not production, `spec` | Skip | Run | Run |
| Not production, `procedure` | Skip | Run | Run |
| Not production, `docs` | Skip | Skip | Run |

A skip is recorded in the ledger like a run, with `outcome: skipped-by-policy` and the rule that matched, so the operator can see what the verifier did not read. The default tier is decision 7. NIST SP 800-218 leaves the choice to the organization: "Determine whether code review (a person looks directly at the code to find issues) and/or code analysis (tools are used to find issues in code, either in a fully automated way or in conjunction with a person) should be used, as defined by the organization." (PW.7.1, [NIST SP 800-218](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)).

### The budget meter

One ledger, `~/.local/state/russetleaf/verify-usage.jsonl`, takes one line per run or skip, with the fields of the schema except the findings. The monthly total against the cap is the meter, whatever the provider. How each provider's usage is read:

| Provider | Reading | Where it cannot be read |
|---|---|---|
| Codex with an API key | Tokens from `turn.completed`; cost computed from the policy's price table | No dollar figure per run, so the cost is `computed`, reconciled monthly against the vendor's bill |
| Codex with a ChatGPT plan | Tokens as above | The plan's allowance: "Local messages and cloud chats share your plan's usage allowance. Weekly limits may also apply." Whether `codex exec` runs count the same is not stated (research, gaps) |
| HTTP through LiteLLM | The response cost header and `/key/info` spend, in dollars | None, once LiteLLM runs with its database ("Need a postgres database") |
| HTTP direct to a vendor | Token counts in the response, cost computed | The vendor's own figure comes only with its bill |
| Kiro | The credits line on stderr, in text mode; credits times the plan's price per credit | Not in stream-json mode; the account total only through `/usage` or the portal |
| Self-hosted | Tokens only | No money per run; the hardware's cost is in the design's cost table |

**The stop:** before a run, `rl-verify` reads the ledger's total for the month; at the stop set by decision 8 it refuses new runs with `outcome: skipped-by-budget`. It stops on a reading, never a projection, as `CLAUDE.md` does for Claude's usage. Where the back end can enforce a cap itself (a LiteLLM key's `max_budget`, "Once `spend` reaches `max_budget`, the key's requests fail until the budget resets or someone raises it", [LiteLLM key budgets](https://docs.litellm.ai/docs/proxy/key_budgets)), the same cap is set there too, so the stop holds even if the ledger is wrong. The status line's `Pace:` gains a segment such as `verify $12.40/$40 (31%) against line 35%` once `rl-verify` is in use.

### Where it runs

Decision 2 settles it. The research found two risks in running it in GitHub Actions:

- **Comment commands on public repositories:** PR-Agent's Action takes `issue_comment` triggers, and comment overrides such as `--pr_reviewer.extra_instructions=...`; its page "does not say who may trigger commands", so on a public repository any GitHub user who can comment could steer a comment-triggered run (research, section 7.2). `rl-verify` never runs from a comment, wherever it runs.
- **Stored keys in Actions:** PR-Agent's Action needs the model key as a repository secret, and "By default, the `pull_request` event does not have access to repository or organization secrets" for forks, the page suggesting `pull_request_target` with a warning (research, section 7.8). GitHub's own guidance: "Avoid using the `pull_request_target` and `workflow_run` workflow triggers with untrusted pull requests or code content." ([GitHub, secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)).

### Conflicts between the verifier and Claude's work

Never settled automatically:

1. **The agent answers each finding:** fixed (its own call under `AGENTS.md`, "fixes for the findings of the verifier and the reviewer"), or disputed with its own source.
2. **A disputed finding** goes into `open-items.md`'s **Decisions** list, with the verifier's position and source, the provider and model that answered, the agent's position and source, which of the two is grounded in a fetched source, and the operator's minutes and the agent hours the answer unblocks.
3. **A finding in one of the five reserved categories** (security, a departure, the irreversible, money or a new supplier, scope or schedule) becomes a full decision brief, as `AGENTS.md` already requires of a departure found by "a check, the verifier or the reviewer", and the agent stops that line of work until the operator answers: that is `AGENTS.md`'s existing rule, not a new hold.
4. **An ungrounded finding** (`grounded: false`) is listed, never acted on alone.
5. **The pilot's tally** (right, wrong, ungrounded, by kind and model) goes into the pilot report, the basis for continuing, changing provider or stopping.

### What `rl-verify` never does

- It never approves a pull request, never merges, and never counts toward the merge gate: its result is evidence, as the reviewer's is (`AGENTS.md`). It is never a required check.
- It never holds a GitHub token and never writes to a repository. PR-Agent runs only in its local or plain diff mode, which "cannot publish to a hosted platform", with `enable_auto_approval` off (host-only by PR-Agent's design) and labels and description rewrites off.
- It never runs from a pull request comment, and never takes its prompt, policy or provider settings from the branch under review.
- It never sends a secret on purpose: the diff is scanned with `gitleaks`, the secret scanner pre-commit already runs, before it is sent, and a run on a diff where it finds anything is refused.
- It never calls a provider that has not passed the AI provider evaluation procedure and the operator's decision.

## Decisions

Ten decisions, in the order the build needs them, each the operator's under `AGENTS.md`'s "Ask the operator first". Decisions 2 to 10 apply only if decision 1 is answered A or B. The quoted passages were read on 2027-01-01. The NIST SP 800-53 and CSF passages were read on csf.tools, a third-party site that reproduces the NIST text, whose tool returns passages of at most 125 characters, so several are quoted in parts; the NIST PDFs were read through `pdftotext`.

### Decision 1 of 10: build `rl-verify` thin, or adopt PR-Agent whole

Pending the operator (category 4: a new tool; category 5: scope). Estimate: the operator's 5 minutes; unblocks the build (14–20 agent hours for A).

**The problem:** the operator wants one entry point with swappable providers and a scope policy. PR-Agent covers provider choice through LiteLLM, a diff review with no pull request, JSON output with token usage, and no approval, about what the operator called "90%". It does not cover the scope policy, the budget stop, Kiro or a ChatGPT-plan Codex, SARIF, or reading beyond the diff (research, section 7.9). A thin `rl-verify` owns those parts and calls PR-Agent, or its own prompt, behind one adapter interface.

**The standard:**

- NIST SP 800-53 Rev. 5, SR-3(1) Diverse Supply Base ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-3/sr-3-1/)): "Employ a diverse set of sources for the following system components and services:" "[Assignment: organization-defined system components and services]."; its discussion: "Identifying multiple suppliers for replacement components can reduce the probability" "that the replacement component will become unavailable."
- NIST SP 800-53 Rev. 5, SC-29 Heterogeneity ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/)): "Employ a diverse set of information technologies for the following system components in the implementation of the system:"; and "Such diversity protects against common mode failures, including those failures induced by supply chain attacks."
- NIST AI 600-1 ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)), GV-6.2-001: "Document GAI risks associated with system value chain to identify over-reliance on third-party data and to identify fallbacks."; GV-6.2-006: "Establish policies and procedures to test and manage risks related to rollover and fallback technologies for GAI systems, acknowledging that rollover and fallback may include manual processing."
- NIST CSF 2.0, GV.SC-10 ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)): "Cybersecurity supply chain risk management plans include provisions for activities that occur after the conclusion of" (the subcategory goes on to name partnerships and service agreements).
- NIST SP 800-218, PW.7.1 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)): code review or analysis "should be used, as defined by the organization."
- No industry standard requires an abstraction layer as such; the passages above call for diverse sources, fallbacks and exit provisions, which a provider-neutral entry point provides. Sources searched: NIST SP 800-53 Rev. 5 (SA-9, SR-3(1), SR-6, SC-29), NIST CSF 2.0 GV.SC, NIST AI 600-1, NIST SP 800-218, OWASP Top 10 for LLM Applications 2025 (LLM01, LLM03).
- How comparable systems do it: PR-Agent itself chooses the provider by one configuration key ("To use different models, edit these fields in that file:", [PR-Agent, changing a model](https://raw.githubusercontent.com/qodo-ai/pr-agent/main/docs/docs/usage-guide/changing_a_model.md), read by the research).
- The project: [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md), "prefer tools under an **OSI-approved open-source license**". PR-Agent is MIT; `rl-verify` would be the project's own code under GPL-3.0.

**Options:**

- **A: build `rl-verify` thin, with PR-Agent as a candidate HTTP engine.** What gets built: the Approach above; the HTTP adapter with two engines, `direct` (the project's prompt, one call) and `pr-agent` (plain diff mode, host configuration only); the pilot runs both on the same changes for its first week and keeps the one with more grounded, correct findings per dollar. Cost: 14–20 agent hours; $0 beyond the provider (decisions 5 and 8). Risk: more of the project's own code to keep; PR-Agent is "a community-maintained legacy project" whose foundation transfer has no date (research, section 7.7), which the `direct` engine hedges. Work left: the Kiro adapter only if a Kiro month is chosen; SARIF only if decision 9 says so. Departure: none.
- **B: adopt PR-Agent whole, with a small wrapper for the policy and the ledger.** What gets built: PR-Agent in plain diff mode as the only engine; a wrapper for the class, the tier, the ledger and the stop. Cost: 6–8 agent hours; $0 beyond the provider. Risk: providers reachable only through their own client (Kiro; Codex on a ChatGPT plan) are out of reach, so "Kiro one month" is not possible; the project depends on one community project for the whole review. Work left: a command-line adapter later means building A's interface after all. Departure: none.
- **C: build nothing; strengthen the Claude `reviewer` instead.** What gets built: the reviewer run on a different Claude model from the writer, and source-grounded findings. Cost: 4–6 agent hours; $0, in Claude usage the pacing counts. Risk: one vendor family, the case SC-29's "common mode failures" names. Work left: A, if the reviewer keeps missing what a second family would catch. Departure: none.

**Recommendation: A.** SR-3(1) and SC-29 ask for diverse sources so that one supplier's failure is not the system's, and GV-6.2-001 and GV-6.2-006 ask for documented fallbacks: A is the only option where a provider, or PR-Agent itself, can be replaced by editing the policy. B cannot reach Kiro or a ChatGPT-plan Codex, which the operator named. C keeps one family. A's `direct` engine costs about 2 hours more than using PR-Agent alone and removes the single dependency on a project with no stated maintainer base.

### Decision 2 of 10: where `rl-verify` runs: the workstation or GitHub Actions

Pending the operator (category 1: a trust boundary and where a credential lives). Estimate: the operator's 5 minutes; unblocks the installer and the adapters (about 6 agent hours).

**The problem:** on the workstation, agents call `rl-verify` before they open a pull request and the reviewer calls it on every agent branch; the operator's own pull requests are reviewed only when the operator runs it. In GitHub Actions, it reviews every pull request, the operator's included, but the provider's key becomes a stored secret, and the public repositories take pull requests and comments from anyone.

**The standard:**

- GitHub, [secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): "Avoid using the `pull_request_target` and `workflow_run` workflow triggers with untrusted pull requests or code content."; "Any user with write access to your repository has read access to all secrets configured in your repository."; on OpenID Connect, "This will let you stop storing these credentials as long-lived secrets and provide other security benefits."; and "You should therefore make sure that the `GITHUB_TOKEN` is granted the minimum required permissions."
- OWASP, [LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/): "Indirect prompt injections occur when an LLM accepts input from external sources, such as websites or files."; "Implement human-in-the-loop controls for privileged operations to prevent unauthorized actions."
- NIST SP 800-53 Rev. 5, IA-5 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-5/)), g: "Protecting authenticator content from unauthorized disclosure and modification;"
- PR-Agent's Action (research, section 7.8): the model key as a repository secret, triggers `pull_request` and `issue_comment`, and the `pull_request_target` suggestion for forks; its configuration page does not say who may trigger comment commands (section 7.2).
- The project: the merge gate's known gap, "a pull request that edits `merge-gate.yml`, its caller or the tool can weaken the check that judges it" ([agent merge gate spec](agent-merge-gate.md#known-gaps)).

**Options:**

- **A: on the workstation only.** What gets built: `rl-verify` installed by `setup-ubuntu.sh` into `~/.local/bin`, its modules read-only in `~/.local/lib/rl-verify`, as `rl-agent-gh` is; called by the prep agent before `rl-agent-gh pr create`, by the reviewer on every agent branch, and by the operator by hand. Cost: about 6 agent hours (in A's estimate); $0. Risk: the operator's own pull requests are reviewed only by hand; the key is within reach of the agents' Unix user (decision 3). Work left: an Actions trigger, if a provider offers a short-lived credential. Departure: none.
- **B: in GitHub Actions, on `pull_request` only, never `issue_comment` or `pull_request_target`.** What gets built: a reusable workflow in `russetleaf-docs` and callers in each repository, pushed by the operator (the App holds no **Workflows** permission); the key as an environment secret. Cost: about 8–10 agent hours; Actions minutes on the private repository; the operator's pushes. Risk: a `pull_request` run uses the pull request's own merge commit, so a change to what the job runs can read the secret (the merge gate's known gap); fork pull requests get no secrets, so outside contributions are not reviewed. Work left: none. Departure: none named, but IA-5 g is weaker than in A.
- **C: both.** What gets built: A and B. Cost: about 14–16 agent hours; about double the provider's spend. Risk: both sets. Work left: none. Departure: as B.

**Recommendation: A.** GitHub's guidance is to stop storing long-lived secrets where OpenID Connect exists and to keep privileged triggers away from untrusted pull requests; of the candidates in the research, only Bedrock through LiteLLM could take its credentials from GitHub's OpenID Connect (research, section 7.8), and it is not the pilot's provider (decision 5), so in Actions the key would sit where the merge gate spec already records that a pull request can change the code that runs. On the workstation, no comment trigger exists, the prompt and policy come from the installed copy and the base branch, and the key sits beside the App's key under the same controls.

### Decision 3 of 10: where the provider's key is kept and who may use it

Pending the operator (category 1: a credential). Estimate: the operator's 5 minutes, and about 15 minutes of hands to create and store the key; unblocks the adapters' tests against the real provider.

**The problem:** every hosted provider's headless path in the research takes a long-lived key (`CODEX_API_KEY` or `OPENAI_API_KEY`, `KIRO_API_KEY`, a LiteLLM virtual key). The project keeps secrets out of agents' sessions ("Never let a secret pass through a session") and mints GitHub tokens per call.

**The standard:**

- NIST SP 800-53 Rev. 5, IA-5 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-5/)): d, "Establishing and implementing administrative procedures for initial authenticator distribution," "for lost or compromised or damaged authenticators, and for revoking authenticators;"; f, "Changing or refreshing authenticators [Assignment: organization-defined time period by authenticator type]" or when "[Assignment: organization-defined events] occur;"; g, "Protecting authenticator content from unauthorized disclosure and modification;"; h, "Requiring individuals to take, and having devices implement, specific controls to protect authenticators; and".
- OpenAI, as read by the research ([non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)): "Set `CODEX_API_KEY` only for the Codex invocation that needs it."
- The project: `AGENTS.md`, "Never let a secret pass through a session"; the merge gate spec on `rl-agent-gh`: "These are defense in depth in the operator's own account, not a boundary".

**Options:**

- **A: in the GNOME keyring, read only by the installed `rl-verify`, with a spend limit at the provider.** What gets built: the operator creates the key and stores it with `secret-tool` in their own terminal; `rl-verify` reads it and passes it only in the adapter's child environment, never on a command line or in a file; a revocation and compromise runbook (IA-5 d) listed in the runbook index; yearly rotation by a reminder timer and at once on a suspected leak (IA-5 f); the key limited at the provider to the one project or key budget the verifier uses, where the provider allows it (checked in the provider evaluation). Cost: about 2 agent hours; $0. Risk: agents run as the same Unix user and could read the keyring, so the wrapper is defense in depth; the harm is bounded by the provider-side limit and decision 8's cap. Work left: a federated credential, if a provider offers one. Departure: a long-lived credential where the project's pattern is per call, recorded as a controlled deviation: the requirement (the provider offers nothing else), its only use (`rl-verify`), and its controls (the keyring, the wrapper, the spend limit, revocation, rotation).
- **B: no stored key; the operator signs in for each batch.** What gets built: the adapters use a sign-in the operator starts in their own terminal and ends after the batch (Kiro's stored login; Codex's ChatGPT sign-in). Cost: about 1 agent hour; the operator's minutes on every batch. Risk: the stored sign-in is as reachable by agents while it lasts; the operator waits on work, against `CLAUDE.md`'s "The operator never waits on work that does not need them". Work left: none. Departure: from that rule.
- **C: in Bitwarden, fetched per run.** What gets built: `rl-verify` runs `bw get` per run. Cost: about 2 agent hours. Risk: Bitwarden must be unlocked in the agents' session, which exposes every item, not one key. Work left: none. Departure: from "Never let a secret pass through a session".

**Recommendation: A.** It meets IA-5 d and f with a runbook and named rotation events, and g and h by keeping the key out of every agent's session and off command lines, with the provider-side limit bounding the harm that the same-user exposure leaves. B puts the operator's hands on every batch, and C opens the whole vault.

### Decision 4 of 10: the data the provider may see

Pending the operator (category 1: what is sent to a third party). Estimate: the operator's 5 minutes; unblocks the policy's repository list.

**The problem:** a provider receives unmerged diffs and, with `--pr`, pull request bodies. Four of the five working repositories are public, so their content becomes public once merged. `russetleaf-llm-summarizer` is private, and `russetleaf-agent-state` and `russetleaf-onprem-jobs` hold Internal information. Individual plans of some providers may train on what they receive unless the account opts out.

**The standard:**

- NIST SP 800-53 Rev. 5, SA-9 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/)): "Require that providers of external system services comply with organizational security and privacy requirements" (the control goes on to name the organization-defined controls they employ).
- NIST CSF 2.0, GV.SC-05 ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)): "Requirements to address cybersecurity risks in supply chains are established, prioritized, and integrated into contracts" (and other agreements with suppliers and third parties).
- NIST AI 600-1 ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)), GV-6.1-007: "Inventory all third-party entities with access to organizational content and establish approved GAI technology and service provider lists."
- OWASP, [LLM03:2025 Supply Chain](https://genai.owasp.org/llmrisk/llm032025-supply-chain/): "Unclear T&Cs and data privacy policies of the model operators lead to the application’s sensitive data being used" (the example continues on the page); scenario 13, "An LLM operator changes its T&Cs and Privacy Policy to require an explicit opt out from using application data for model training"; and "Carefully vet data sources and suppliers, including T&Cs and their privacy policies, only using trusted suppliers."
- OpenAI, ["How your data is used to improve model performance"](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance): "When you use our services for individuals (Free, Plus, Pro), we may use your content to train our models."; "By default, we don’t use inputs or outputs from ChatGPT Business, ChatGPT Enterprise, ChatGPT Edu, or our API" (the page goes on to say for model improvement).
- Kiro, [data protection](https://kiro.dev/docs/privacy-and-security/data-protection): "We may use certain content from Kiro Free Tier and Kiro individual subscribers for service improvement."; the uses include "to provide better responses to common questions, fix Kiro operational issues, for de-bugging, or for model training."; and "We do not use content from Kiro enterprise users for service improvement."
- The project's [security policy](../../security/policy.md#information-classification): Internal information is "Not published; shared only with the services that need it".

**Options:**

- **A: the four public repositories only; never the private ones.** What gets built: the policy's repository list, which `rl-verify` checks before any run (a run in another clone is refused). Cost: included; $0. Risk: unmerged public content reaches the provider before it is public; the private repository gets no second verifier. Work left: B, once a provider with no-training terms in its agreement is chosen. Departure: none.
- **B: the public repositories and `russetleaf-llm-summarizer`, on a provider whose agreement excludes training; never `russetleaf-agent-state` or `russetleaf-onprem-jobs`.** What gets built: as A, with the private repository added only for providers the evaluation records as excluding training in their terms, not in a setting. Cost: included; $0. Risk: Internal content of one repository at a supplier, retained as its terms allow ("for up to 30 days" for OpenAI's API, research section 2). Work left: the security policy's Internal row names the provider. Departure: none, once the policy's Internal row is updated.
- **C: every repository, the agent-state repository included.** What gets built: no repository list. Cost: $0. Risk: session state and Internal information at a third party, on terms the project controls only by settings. Work left: none. Departure: from the security policy's handling of Internal information.

**Recommendation: A for the pilot, B after it.** SA-9 and GV.SC-05 ask that the provider's obligations be in the agreement; OWASP LLM03 warns that terms change and opt-outs move. Public content bounds the harm if a provider's terms or settings fail, which A keeps for the month the pilot measures the value. B is the right next step for the private repository once the evaluation records no-training terms; the agent-state repository has no code to review and stays out in every option but C.

### Decision 5 of 10: the first provider for the pilot

Pending the operator (category 4: money and a new supplier). Estimate: the operator's 5 minutes, then the provider evaluation (about 1 agent hour) and the key's creation; unblocks the pilot.

**The problem:** the pilot needs one provider to start with. It should be a different family from the Claude writer (the research notes Anthropic "would be the same family as the writer"), its terms should allow scripted use, its data terms should meet decision 4, and its usage should be readable per run for the meter.

**The standard:**

- NIST CSF 2.0, GV.SC-06 ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)): "Planning and due diligence are performed to reduce risks before entering into formal supplier or other third-party" (relationships); GV.SC-07: "The risks posed by a supplier, their products and services, and other third parties are understood, recorded," (and prioritized, assessed, responded to and monitored over the relationship).
- NIST SP 800-53 Rev. 5, SR-6 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/)): "Assess and review the supply chain-related risks associated with suppliers or contractors" "and the system, system component, or system service they provide" "[Assignment: organization-defined frequency]."
- OWASP, [LLM03:2025](https://genai.owasp.org/llmrisk/llm032025-supply-chain/): "Regularly review and audit supplier Security and Access, ensuring no changes in their security posture or T&Cs."
- The vendors, as read by the research: OpenAI, "API keys are still the recommended default for automation." ([auth](https://learn.chatgpt.com/docs/auth)); Kiro's FAQ permits "automation in software development (ex: reviews during CI/CD)" through its own clients ([Kiro pricing](https://kiro.dev/pricing)).

**Options:**

- **A: OpenAI with an API key, through the `codex` adapter and the HTTP adapter.** What gets built: one API key (decision 3); the `codex` adapter with `--output-schema`, and the HTTP adapter's two engines against the same API, so the pilot compares the adapters on one supplier. Cost: usage-based, bounded by decision 8's cap; the price per token is read from OpenAI's price list in the provider evaluation (not read for this spec). Risk: a new supplier; API inputs kept "for up to 30 days"; no dollar figure per run, so the cost is computed from tokens. Work left: a supplier register row; an [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception for the hosted model (the Codex CLI itself is Apache-2.0). Departure: none.
- **B: Kiro on an individual plan, through the `kiro` adapter.** What gets built: the Kiro adapter in text mode; the opt-out set and checked before every run. Cost: a fixed plan; the Kiro proposal recorded Pro+ at $40 a month for 2,000 credits. Risk: content may be used for training unless opted out, and whether an API-key run honors the opt-out was not documented (the Kiro proposal); the answer has no schema; the HTTP engines go untested in the pilot. Work left: an [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception (a proprietary CLI). Departure: none, if the opt-out test passes.
- **C: Codex with a ChatGPT Plus sign-in.** What gets built: the `codex` adapter on a plan sign-in. Cost: a fixed plan (the price was not read for this spec). Risk: "we may use your content to train our models" unless opted out; the plan's allowance is shared with interactive use and its weekly limits, and whether `codex exec` counts the same is not stated, so the meter cannot read it; the page warns against ChatGPT-managed sign-in for public repositories (research, section 2). Work left: as A. Departure: none.

**Recommendation: A.** GV.SC-06 asks for due diligence before the relationship, and SA-9 and GV.SC-05 (decision 4) prefer obligations in the agreement: OpenAI's API excludes training by default in its terms, where B and C rest on an opt-out setting. A is also the only option that exercises both adapter kinds and both HTTP engines in one month, which decision 1's comparison needs, and its tokens per run are readable for the meter. Kiro stays available as a later month through its adapter, once its opt-out test passes.

### Decision 6 of 10: how the HTTP adapter reaches a provider before Phase 2's LiteLLM exists

Pending the operator (category 1: a component that would hold the provider's key, whose releases were compromised twice in 2026; category 5: it moves part of Phase 2 step 2.2's intake earlier). Estimate: the operator's 5 minutes; unblocks the HTTP adapter (about 2 agent hours).

**The problem:** the design's single HTTP URL is meant to be LiteLLM, which fronts every vendor and self-hosted model and enforces per-key budgets. LiteLLM is a Phase 2 cluster component, not yet running, and its intake is pending the operator in the supplier register after its compromised releases. PR-Agent reaches providers through LiteLLM as a Python library, so the `pr-agent` engine brings that package onto the workstation in any case (an inference from PR-Agent's page, "PR-Agent supports LiteLLM's native model providers").

**The standard:**

- NIST SP 800-53 Rev. 5, SR-6 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/)): "Assess and review the supply chain-related risks associated with suppliers or contractors" (and the component they provide, at a defined frequency); its discussion begins "An assessment and review of supplier risk includes security and supply chain risk management processes,".
- NIST AI 600-1 ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)), risk 12: "Value Chain and Component Integration: Non-transparent or untraceable integration of upstream third-party components, including data that has been improperly obtained or not processed and cleaned due to increased automation from GAI; improper supplier vetting across the AI lifecycle; or other issues that diminish transparency or accountability for downstream users."
- LiteLLM, [key budgets](https://docs.litellm.ai/docs/proxy/key_budgets): `max_budget` is the "Cap in USD on the key's spend. `null` removes it."; `budget_duration` is "How often the key's `spend` resets, such as `1mo`. `null` stops resets."
- The project: the [supplier register](../../security/suppliers.md)'s LiteLLM row ("How it is taken in is pending the operator", Phase 2 step 2.2).

**Options:**

- **A: direct to the vendor's OpenAI-compatible endpoint for the pilot; LiteLLM when step 2.2 delivers it.** What gets built: the HTTP adapter with a base URL in the policy (the vendor's API now, the cluster's LiteLLM later); the `pr-agent` engine installed with its dependencies pinned by hash, the LiteLLM library among them. Cost: included; $0. Risk: no gateway-side cap, so the ledger's stop and the provider's own limit (decision 3) carry the budget alone; the LiteLLM library still arrives with PR-Agent, pinned. Work left: switch the URL at step 2.2. Departure: none.
- **B: run the LiteLLM proxy on the workstation now.** What gets built: the proxy in a container pinned by digest, with its Postgres database for virtual keys and budgets; one virtual key with `max_budget` and `budget_duration`. Cost: about 4 more agent hours; $0. Risk: brings forward the intake the supplier register leaves pending, onto the machine that holds every key; one more service to update. Work left: moving to the cluster at step 2.2. Departure: from the Phase 2 plan's order (step 2.2), needing an Update there.
- **C: no HTTP adapter until step 2.2; the `codex` adapter only.** What gets built: the `codex` adapter alone. Cost: about 2 fewer agent hours. Risk: decision 1's engine comparison and PR-Agent's trial wait for Phase 2. Work left: the HTTP adapter at step 2.2. Departure: none.

**Recommendation: A.** SR-6 and AI 600-1's risk 12 ask that upstream components be assessed before they are integrated; A keeps the LiteLLM proxy, which would hold keys, behind the intake decision the supplier register already has pending, while the OpenAI-compatible URL keeps the switch to LiteLLM a one-line change. B's gateway cap is worth having, and is the right answer at step 2.2.

### Decision 7 of 10: the scope policy's default tier

Pending the operator (category 4: money; category 5: scope). Estimate: the operator's 5 minutes; unblocks the policy file.

**The problem:** the tier decides which changes are reviewed (the table under Approach). `russetleaf-docs` alone received 852 commits on `main` in the seven days to 2027-01-01 (the Kiro proposal's measurement), so `full` means thousands of runs a month, and `small` reviews only production changes.

**The standard:**

- NIST SP 800-218, PW.7.1 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)): "Determine whether code review (a person looks directly at the code to find issues) and/or code analysis (tools are used to find issues in code, either in a fully automated way or in conjunction with a person) should be used, as defined by the organization."; its first example: "Follow the organization’s policies or guidelines for when code review should be performed and how it should be conducted."
- NIST SP 800-218, PW.7.2 (same PDF): "Perform the code review and/or code analysis based on the organization’s secure coding standards, and record and triage all discovered issues and recommended remediations in the development team’s workflow or issue tracking system."

**Options:**

- **A: `standard`: production changes, code, specs and procedures; documentation prose skipped.** Cost: included in the build; spend bounded by decision 8, probably a fraction of all pull requests (unmeasured). Risk: prose-only documentation changes get no second verifier (they keep Vale, the style and link checks, and the reviewer). Work left: widen after the pilot. Departure: none.
- **B: `small`: production changes only.** Cost: the least spend. Risk: specs and decision briefs, which carry the quoted standards and the operator's decisions, are not reviewed. Work left: widen after the pilot. Departure: none.
- **C: `full`: every change.** Cost: the most spend; likely to reach decision 8's cap early in the month, after which nothing is reviewed. Risk: the cap turns coverage into first come, first served. Work left: none. Departure: none.

**Recommendation: A.** PW.7.1 leaves the choice to the organization's policy, which the tier is; specs and procedures are where an error reaches the operator's decisions and hands, so a policy that reviews production alone (B) skips the kinds of change a second family most helps with. C spends the cap on prose the existing checks already cover.

### Decision 8 of 10: the monthly budget cap and the stop at the cap

Pending the operator (category 4: money). Estimate: the operator's 5 minutes; unblocks the meter and the stop.

**The problem:** usage-based providers have no plan ceiling, so the cap is the project's. The cost per review is unmeasured until the pilot's first week. The operator accepted $40 for one month of a Kiro pilot before that design was set aside.

**The standard:**

- FinOps Foundation, FinOps Framework, [Budgeting capability](https://www.finops.org/framework/capabilities/budgeting/): "Live execution thresholds are enforced against the budget; spend approaching a budget line triggers a defined response" "such as an alert, approval gate, or throttle, before the overage happens."; and "Being unfavorable to budget requires action as soon as it is detected."
- LiteLLM, [key budgets](https://docs.litellm.ai/docs/proxy/key_budgets): "Once `spend` reaches `max_budget`, the key's requests fail until the budget resets or someone raises it".
- The project: `CLAUDE.md`, a stop "when a window's reading calls for the stop (never a projection)"; the recurring costs rule in `AGENTS.md` (the design's cost table and the overview's monthly total change with the decision).

**Options:**

- **A: $40 a month; a notice at 80% or 10 points ahead of the month's straight line; new runs stop at 90% on the ledger's reading; only the operator raises the cap.** What gets built: the meter, the `Pace:` segment, the notice in `open-items.md`, the stop, and the provider-side limit at $40 where the provider allows one. Cost: included in the build; at most $40 a month (about $480 a year). Risk: reviews stop near the month's end if usage runs high; the ledger's computed cost can differ from the bill (reconciled monthly). Work left: resize from the pilot's measured cost per review. Departure: none.
- **B: $100 a month, same notices and stop.** Cost: at most $100 a month. Risk: paying headroom for an unmeasured need. Work left: as A. Departure: none.
- **C: $20 a month, same notices and stop.** Cost: at most $20 a month. Risk: the pilot may stop before it has enough runs to compare engines. Work left: as A. Departure: none.

**Recommendation: A.** The FinOps Budgeting capability asks for a defined response before the overage: the notice is the alert, the operator's raise is the approval gate, and the stop at 90% of a reading is the throttle, with room for the delay between a run and its reading. $40 is the month's spend the operator already accepted for a pilot, and the first week's measured cost per review settles the second month.

### Decision 9 of 10: whether the verifier's findings are published

Pending the operator (category 1: what is published). Estimate: the operator's 5 minutes; unblocks the output path (and the SARIF converter, about 1 agent hour, only for C).

**The problem:** findings can stay local (the ledger, the agents' reports, `open-items.md`), be posted as a comment on the pull request, or be uploaded as SARIF to code scanning. Four repositories are public, so a comment is public at once. A finding may describe a security weakness before it is fixed, or be wrong; the pilot exists to measure how often.

**The standard:**

- NIST SP 800-218, PW.7.2 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)): "record and triage all discovered issues and recommended remediations in the development team’s workflow or issue tracking system."
- GitHub, [uploading a SARIF file](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/uploading-a-sarif-file-to-github): "You can upload SARIF files generated outside GitHub and see code scanning alerts from third-party tools in your repository."; "For private and internal repositories, code scanning is available when GitHub Code Security features are enabled." The page read does not say who can see the alerts on a public repository; that is checked before C is built.
- The project's [security policy](../../security/policy.md#information-classification): Public content is "Reviewed before publishing; free of anything internal or secret".

**Options:**

- **A: local only.** What gets built: the findings JSON in `~/.local/state/russetleaf/verify/`, each agent's report in `russetleaf-agent-state` naming the run, and disputed findings in `open-items.md` and briefs (PW.7.2's workflow). Cost: included; $0. Risk: the operator's own pull requests show no findings on GitHub; nothing public to point to. Work left: B or C after the pilot's tally. Departure: none.
- **B: a comment on the pull request, with security findings held back until fixed.** What gets built: `rl-agent-gh pr comment` with the non-security findings; security findings local, as in A. Cost: about 1 agent hour; $0. Risk: unreviewed model output published on public repositories, against the policy's "Reviewed before publishing"; the line between security and other findings is the model's own category. Work left: none. Departure: from the security policy's review before publishing, unless the operator reviews each comment.
- **C: SARIF to code scanning.** What gets built: the converter, and the upload, which needs `upload-sarif` in a workflow (so decision 2's B) or the REST upload with a token holding code scanning write. Cost: about 3 agent hours, plus a new App permission; $0 on public repositories. Risk: as B, with alerts persisting in the Security tab; a new permission (category 1). Work left: none. Departure: as B.

**Recommendation: A.** PW.7.2 asks that issues be recorded and triaged in the team's workflow, which `open-items.md` and the briefs are; the security policy asks that public content be reviewed before it is published, which an automatic comment or alert is not. The pilot's tally of right and wrong findings is the evidence for revisiting B or C.

### Decision 10 of 10: the naming rule for installed workstation commands and their keyring items

Pending the operator (the naming standard has no rule for these; `AGENTS.md`: "where it has no rule, propose one and ask the operator"). Estimate: the operator's 2 minutes; unblocks the installer's names.

**The problem:** `rl-agent-push` and `rl-agent-gh` are installed commands, and `GitHub russetleaf-agent-push - app private key` is a keyring item, but the [naming standard](../../standards/naming.md#the-workstation) states no rule for either. This spec needs a command name and a keyring item for each provider's key.

**The standard:** No industry standard found; sources searched: the project's [naming standard](../../standards/naming.md) and [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md), and the [agent push credential spec](agent-push-credential.md) and [agent merge gate spec](agent-merge-gate.md), which name `rl-agent-push`, `rl-agent-gh` and the keyring item without a rule. The naming standard's own general rule: "a name's scope follows the project code, `rl-<scope>-<purpose>[-<detail>]`".

**Options:**

- **A: commands `rl-<purpose>`; keyring items `<service> <name> - <what it holds>`.** What gets built: a rule in the naming standard's "The workstation" section covering `rl-agent-push`, `rl-agent-gh` and `rl-verify`, and the keyring items `OpenAI rl-verify - api key` (or the chosen provider's name), following the existing item. Cost: about 0.5 agent hours; $0. Risk: none found. Work left: none. Departure: none.
- **B: commands `rl-workstation-<purpose>`, with the scope the general rule asks for.** What gets built: the rule, and the two existing commands renamed (`rl-workstation-agent-push`, `rl-workstation-agent-gh`), with their installer, guard hook rules, documents and tests. Cost: about 3 agent hours; $0. Risk: renaming two commands the hooks and rulesets' documents name. Work left: none. Departure: none.

**Recommendation: A.** It records the pattern the two installed commands already follow, where B renames working controls for no security or operational gain; workstation commands serve the whole organization, which the general rule writes with no site.

## Tasks

Written for decisions 1 to 10 answered as recommended; each answer that differs changes the tasks it names.

- [ ] The provider passes the AI provider evaluation procedure (`docs/security/ai-provider-evaluation.md`), and its record is linked from a new supplier register row (decision 5).
- [ ] `tools/rl_verify/` with its tests: the entry point, the input and the findings schema `findings-v1.json`, the classifier (reusing `tools/check_merge_gate.py`'s matcher on the base branch's paths list), the policy reader (`policy.toml` from the base branch) and the schema validation (about 4 hours).
- [ ] The `codex` adapter, with tests against recorded JSON Lines (about 2 hours).
- [ ] The HTTP adapter with the `direct` and `pr-agent` engines, PR-Agent pinned by hash with host configuration only and labels, description rewrites and approval off (about 3 hours).
- [ ] The ledger, the meter, the notice, the stop and the `Pace:` segment in `tools/claude_usage.py`, with tests (about 3 hours).
- [ ] The installer in `scripts/workstation/setup-ubuntu.sh` (the command, the read-only module folder, the guard hook's refusal of writes to both) with its bats test (about 2 hours).
- [ ] A setup guide for the provider's key, with the keyring entry and the provider-side limit, and the revocation runbook listed in the [runbook index](../../runbooks.md) (about 1.5 hours; checked by the verifier before the operator follows it).
- [ ] The prep and reviewer agents' definitions call `rl-verify` (`.claude/agents/`, on the merge gate's list, so a production change the operator approves).
- [ ] Governance: the [supplier register](../../security/suppliers.md), the [threat model](../../security/threat-model.md)'s B7, the [risk register](../../security/risk-register.md), the [statement of applicability](../../security/controls-matrix.md), [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s exceptions, the naming standard (decision 10) and an ADR for the second verifier (about 2 hours).
- [ ] The pilot: one month; both HTTP engines and the `codex` adapter on the same changes in the first week; the pilot report with the tally and the cost per review.

## Acceptance criteria

- [ ] A change with a file on the merge-gate list is classed production, and a `--class` that would lower it is refused.
- [ ] Under the `standard` tier, a prose-only documentation change is skipped, and the ledger shows `skipped-by-policy` with the rule that matched.
- [ ] Switching `provider` in `policy.toml` between `codex` and `http` changes nothing else, and both runs produce JSON that validates against `findings-v1.json`.
- [ ] A provider answer that fails the schema makes the run `failed`, never a run with no findings.
- [ ] At 90% of the cap on the ledger's reading, the next run is `skipped-by-budget`.
- [ ] A run in a clone outside the policy's repository list is refused (decision 4).
- [ ] No adapter process has a GitHub token in its environment, and the provider key appears on no command line (checked with the test suite's process capture).
- [ ] `rl-verify` has no code path that approves, merges or posts to GitHub under decision 9's option A.

## Risks and rollback

- **Wrong findings acted on:** every finding is advice, disputes go to the operator, and ungrounded findings are never acted on alone.
- **Prompt injection through the diff:** no tools beyond reads, no token, marked untrusted blocks, schema validation; the worst case is a misleading finding, which the conflict flow catches.
- **A key leak:** the revocation runbook; the harm is bounded by the provider-side limit and the cap.
- **A compromised dependency** (PR-Agent or the LiteLLM library): pinned by hash, updated through Renovate's reviewed pull requests; the `direct` engine runs without them.
- **Rollback:** remove `rl-verify` from the agents' definitions and uninstall it; revoke the key. Nothing else depends on it, since it gates nothing.
- **Scripts:** the installer's changes follow the [bash script standard](../../standards/bash.md); the programs are Python under `tools/`, with tests.

## Outcome

Filled in when the work is done.
