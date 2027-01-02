# Spec: `rl-cross-review`, a provider-neutral second verifier

- **Issue:** none yet; opened with the build
- **Plan:** outside the plan steps; project work the operator asked for on 2027-01-01, to replace the Kiro-only proposal the operator set aside the same day ("pilot waits for the new design")
- **Tier / estimate:** project work (`pm`) / 12–18 agent hours for decision 1's option D (answered), with the other decisions' own estimates below
- **Status:** Draft; all twelve decisions answered on 2027-01-01 (D, A, A, A, C, A, A, B, A, A, A and B). The engine and the documents were merged to `main` in [pull request #1171](https://github.com/russetleaf/russetleaf-docs/pull/1171) (8ef83c22): `tools/rl_cross_review/` with its tests, the [setup guide](../../phase-1-russetleaf-dev/setup/rl-cross-review.md), the [credential compromise runbook](../../runbooks/rl-cross-review-key-compromise.md), the governance updates and [ADR 1071](../../phase-1-russetleaf-dev/adr/1071-second-verifier-rl-verify.md); nothing is installed, bought or configured. Decisions 13 to 18 were answered on 2027-01-01 (A, A, A, settled by the budget restructure, C and A; [Decisions 13 to 18](#decisions-13-to-18)), built on `agent/rl-verify-codex` and merged to `main` in [pull request #1218](https://github.com/russetleaf/russetleaf-docs/pull/1218) (c545b9bb), with the rename to `rl-cross-review`: the `codex` adapter inside the confinement, the setup guide's signature check with `cosign`, and the AppArmor profile and `cosign` in `setup-ubuntu.sh`. Decisions 19 and 20 were answered A on 2027-01-01 and built on the same branch, merged in the same pull request: the session bus passed into the confinement was filtered to the Secret Service with xdg-dbus-proxy (superseded by decision 23), and the Codex binary is installed root-owned at `/usr/local/bin/codex`, the only path the adapter runs ([Decisions 19 and 20](#decisions-19-and-20)). Decisions 21 to 23 were answered on 2027-01-02 (B, A and A; [Decisions 21 to 23](#decisions-21-to-23)): the names of the OpenAI organization, project and key, the $20 hard limit reviewed after the pilot's first week, and no session bus in the confinement. The tool was renamed from `rl-verify` to `rl-cross-review` on 2027-01-01 (the agent naming rule, answer B). The `codex` adapter refuses to run until the confinement's check on the workstation is recorded. The quoted passages were read on 2027-01-01 with WebFetch (web pages) or `pdftotext` (the NIST PDFs) by the agents that wrote and corrected this spec. The provider table and the facts about each tool come from the research of 2027-01-01, `~/.local/state/russetleaf/research/verifier-provider-neutral-research.md` (outside the repository), and carry that research's URLs
- **Dates:** started 2027-01-01

## Goal

One command, `rl-cross-review`, reviews a change (a diff, or a branch against its base) with whichever AI provider the project has chosen, and returns findings in one fixed JSON form, whatever the provider. Changing provider (Kiro one month, Codex the next, a self-hosted model later) changes one line of a policy file the operator approves, and nothing else. A scope policy decides, from the change's class and a budget tier, whether a run happens at all, and records every skip. The result is advice to the operator and the agents: `rl-cross-review` never approves, never merges and never counts toward the merge gate.

## Context

- **What the operator asked for:** "a verifier system that could easily swap out providers, such that it essentially just has one endpoint where is calls the agreed upon vendor. it could be Kiro one month, or Codex another. maybe in the future, i might have self hosted llm, and it would just call that." And: "scope hooks ... depending on a classification system, it may return results, or might not, e.g. maybe only production if our budget is small, but maybe everything if we decide to choose a more robust plan, or host our own llm." The operator first leaned toward building `rl-cross-review` thin, with PR-Agent, an open-source AI reviewer under the MIT license, as the likely HTTP back end, then answered decision 1 D on 2027-01-01: `rl-cross-review` with the project's own engine only, PR-Agent left as an improvement ([I1-251](../../phase-1-russetleaf-dev/improvements.md#the-list)).
- **What exists now:**
    - The project's own `rl-agent-verifier` agent (`.claude/agents/verifier.md`) checks procedures and quoted standards against the vendors' pages, and the `rl-agent-reviewer` agent reads every agent branch; both are Claude, the same family as the writer ([agent setup README](../../agents/README.md#agents)). The reviewer's "report is evidence, never an approval" (`AGENTS.md`).
    - The merge gate refuses the merge of a production change until the operator approves its head commit; a change is production when a changed file matches the repository's `.github/merge-gate-paths.txt`, read from the base branch, or its **Change** section is filled ([agent merge gate spec](agent-merge-gate.md), decision 6).
    - Agents call GitHub only through `rl-agent-gh`, with a token minted per call, and the App's key sits in the GNOME keyring ([agent merge gate spec](agent-merge-gate.md), Approach part (d)).
    - The earlier Kiro-only proposal (`~/.local/state/russetleaf/briefs/ready/kiro-verifier-proposal.md`, outside the repository) had its decision 1 answered A (a 30-day Kiro pilot) and then set aside the same day; nothing of it was recorded in the repository, and its measurements, credentials and data-use points carry over here where they still apply.
- **Separate from Phase 2:** the operator's instruction of 2027-01-01 is that `rl-cross-review` is separate from Phase 2. Nothing in this spec depends on a Phase 2 component or step: `rl-cross-review`'s HTTP endpoint is its own configurable URL in its own policy, and its local open-weight model server is its own, chosen through the AI provider evaluation procedure like any provider (decision 6).
- **Depends on:** the answers below; the AI provider evaluation procedure, being written on the branch `agent/ai-provider-evaluation` as `docs/security/ai-provider-evaluation.md` (not yet on `main`, pull request #1159), which every provider passes before `rl-cross-review` may call it.
- **What the two specs own:** the provider evaluation owns the monthly ceiling across AI suppliers (its decision 1), the training and retention rules (its decisions 2 and 3), the closed-model rule with its tested open-weight fallback (its decision 4), the model-family rule (its decision 5) and the volume measurement (its projection method). This spec owns the classes and tiers, what happens when the verifier's allowance runs out and how the operator is told, the credential's storage and the adapters. Where this spec needs one of those rules, it cites the evaluation's decision rather than deciding it again.
- **Lead times:** the OpenAI API account used only by `rl-cross-review`, with its own email, its project, hard spend limit and key ([the OpenAI terms decision](#the-openai-terms-decision), answered B), created by the operator from the [setup guide](../../phase-1-russetleaf-dev/setup/rl-cross-review.md); none waits on a third party's review.

## Scope

- **In:** the command `rl-cross-review` and its installer; the findings schema; the adapters (command line and HTTP); the scope policy and its classifier; the budget meter, its ledger and its stop; the conflict flow into `open-items.md` and decision briefs; the setup guide for the provider's account and sign-in (decision 5, C), or its key under decision 5's A; the governance updates (supplier register, threat model, risk register, statement of applicability, [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s exceptions, and an ADR for the second verifier).
- **Out:** replacing the project's Claude `rl-agent-verifier` agent, whose core job (checking procedures and quotes against vendor pages) no candidate back end does; making any AI result a required check or an approval; a GitHub Actions workflow (decision 2, answered A: the workstation only); any Phase 2 component or step (the operator's instruction of 2027-01-01).

## Approach

### The shape

```text
caller (prep or reviewer agent, or the operator)
  -> rl-cross-review --base <ref> --head <ref>   or   --diff <file>
       1. classify the change (production or not; code, spec, procedure or docs)
       2. read the policy: tier, provider, fallback, model
       3. decide: run, or skip (recorded with its reason)
       4. call one adapter:  kiro | codex | http (engine: direct)
       5. validate the adapter's answer against the findings schema
       6. append the run to the ledger; print the findings JSON
```

`rl-cross-review` is thin: it owns the input, the classification, the policy, the schema, the ledger and the stop. The model call is the adapter's. Nothing in `rl-cross-review` knows a vendor's name except the adapter the policy names.

### Input

- **The change:** `--base <ref> --head <ref>` in a clean working tree (the diff is `git diff <base>...<head>`), or `--diff <file>` holding a unified diff. An optional `--pr <number>` adds the pull request's body to the prompt as untrusted text, read through `rl-agent-gh pr view`.
- **The class:** worked out by `rl-cross-review` itself (below). A caller may pass `--class <class>` only to raise it, never to lower it, as the merge gate lets a pull request's body add production but never remove it.
- **The prompt:** read from the installed copy (`~/.local/lib/rl-cross-review/prompts/<kind>.md`), never from the branch under review, the principle of the merge gate's decision 18, so a change cannot rewrite the instructions that judge it.

### Output: the findings schema

One JSON document per run, the same for every provider, versioned as `rl-cross-review/v1` and kept as a JSON Schema in `tools/rl_cross_review/schema/findings-v1.json`:

| Field | Type | Holds |
|---|---|---|
| `schema` | string | `rl-cross-review/v1` |
| `run_id` | string | A UUID for the run |
| `started_at`, `finished_at` | string | UTC times, ISO 8601 |
| `repo`, `base`, `head` | string | The repository and the two commits (or the diff file's SHA-256) |
| `class` | object | `production` (true or false), `kind` (`code`, `spec`, `procedure` or `docs`), `source` (`paths`, `change-section`, `caller`, or `none` for a change that is not production and that no caller raised), and `reasons` (a list of texts: each matching path with its pattern, a filled Change section, a raise by the caller, or the unreadable paths list that made it production) |
| `tier` | string | `small`, `standard` or `full` |
| `outcome` | string | `reviewed`, `unconfirmed-model`, `skipped-by-policy`, `skipped-by-budget`, `failed` or `partial` |
| `skip_reason` | string or null | Why a run was skipped: the rule that matched, or the provider's refusal for a usage limit |
| `provider`, `adapter`, `model` | string | Such as `openai`, `http` and the model ID the policy pinned |
| `model_confirmed` | boolean | Whether the provider's own output named the model that answered, and it was the model pinned |
| `model_answered` | string or null | The model the provider's output named, where it names one |
| `model_family` | string | The family of the pinned model, from the policy's provider table: such as `openai`, `anthropic` or `open-weight` |
| `fallback` | boolean | True when the run used the policy's fallback provider instead of the main one |
| `tokens` | object or null | `input`, `cached_input`, `cache_write_input`, `output`, `reasoning`, where the provider reports them; null when it reports none, which for Codex includes a `turn.completed` whose counts are all zero, since its `Usage` type ("Describes the usage of tokens during a turn.") derives `Default`, so a turn whose backend reports nothing carries zero counts: an inference from `#[derive(Default)]`, since the source states no rule for it (the verifier, reading `codex-rs/exec/src/exec_events.rs` at tag `rust-v0.180.0`, checked 2027-01-02). So no run is ever recorded as free |
| `credits` | number or null | Plan credits, for providers that count in credits (Kiro) |
| `cost_usd` | number or null | The cost of the run, with `cost_source`: `provider` (reported by the provider or gateway), `computed` (tokens times the policy's price table) or `unknown` |
| `findings` | array | One object per finding (below) |
| `coverage` | object | Files not reviewed and chunks failed, where the engine reports them |
| `notices` | array | Texts every report that cites the run repeats: "Fallback run, writer's family (Claude)", a fallback passed over or failed, a split diff, an answer that failed the schema, usage not reported, and the `unconfirmed-model` handling |

Each finding holds `id`, `file`, `start_line`, `end_line`, `severity` (`critical`, `high`, `medium`, `low` or `info`), `category` (`security`, `correctness`, `departure`, `procedure`, `style`), `claim`, `quotes` (a list of `text` and `url`: the passage the finding rests on, with its URL, or a file and line of the repository), and `grounded` (true only when at least one quote has a URL or a repository line). A finding without a source is kept and marked `grounded: false`. The schema is enforced at the model where the adapter allows it (`codex exec --output-schema`, the `response_format` JSON schema on an OpenAI-compatible endpoint) and by `rl-cross-review`'s own validation of every answer; an answer that fails validation makes the run `failed`, never a run with no findings.

**When the model is not confirmed:** some providers go on with another model when the pinned one cannot be set (Kiro: "If Kiro cannot set the requested model, it writes a warning to stderr and continues the run.", [Kiro headless mode](https://kiro.dev/docs/cli/headless)). When `model_confirmed` is false, the run's outcome is `unconfirmed-model`: its findings are kept in the ledger and the report, but each is handled as an ungrounded finding is (listed, never acted on alone), the run does not count in the pilot's tally of right and wrong findings, and three such runs in a row for one provider raise an open item for the operator. Kiro's headless page documents no record of the model that answered: neither the text output, the `stream-json` records nor the stderr credits line is described as naming one. A Kiro run therefore has `model_answered: null`, `model_confirmed: false` and the outcome `unconfirmed-model`, unless the build finds a documented record; the absence of the stderr warning is not taken as confirmation. The rule of the provider evaluation's decision 5 on model families (pull request #1159) is checked against `model_answered`, never against the pinned ID alone.

**A fallback run is marked:** the policy names one main provider and the fallback order of the provider evaluation's decision 4 (pull request #1159, answered B): an open-weight adapter first, then Claude, with each run marked with the model that answered, then review by hand. The fallback is used only when the main provider fails (a pause of the main provider's plan for a usage limit is not a failure: the run is `skipped-by-budget` and flagged, as under The budget meter). A run through a fallback sets `fallback: true`, its `model_family` and its `model_answered`; when that family is `anthropic`, the writer's family, the run's findings carry the line "Fallback run, writer's family (Claude)" in every report and `open-items.md` entry that cites them, so the operator weighs them as a same-family review. When the Claude fallback fails too, the run is `failed`, recorded in the ledger, and the change is reviewed by hand, by the Claude `rl-agent-verifier` and `rl-agent-reviewer` agents and the operator. The provider evaluation's decision 5, answered B, prefers a different family from the writer and allows the Claude fallback, marked as above.

**Findings stay local** (decision 9, answered A on 2027-01-01): each run's findings JSON is written to `~/.local/state/russetleaf/verify/`, each agent's report in `russetleaf-agent-state` names the run, and disputed findings go to `open-items.md` and decision briefs (the conflict flow below), with skipped production reviews flagged there (decision 8). Nothing is posted to a pull request or uploaded to code scanning, so no SARIF converter is built.

### Adapters

| Adapter | Runs | Reaches | Structured answer | Usage read from |
|---|---|---|---|---|
| `codex` | `codex exec --json --output-schema <schema> --ephemeral -m <model>`, read-only sandbox (the default) | OpenAI's API, with the key of a project used only by `rl-cross-review`, read from the GNOME keyring and passed as `CODEX_API_KEY` to the one run ([the OpenAI terms decision](#the-openai-terms-decision), answered B) | Enforced by `--output-schema` | The `turn.completed` event's `usage` tokens, which the test run confirms before the pilot, priced at the API's rates |
| `http`, engine `direct` | One chat-completions call with `rl-cross-review`'s own prompt; a diff over the policy's size limit is split file by file, one call per file, and the findings merged into one document (a part that fails makes the run `partial`, with the file in `coverage`) | One OpenAI-compatible base URL, `rl-cross-review`'s own setting in its policy: the local open-weight model server used only by `rl-cross-review` (decision 6, A), or OpenAI's API with the same project key (the provider `openai-direct`) | The `response_format` JSON schema | The response's token counts, priced at the provider's rates where the policy gives them |
| `kiro` | `kiro-cli chat --v3 --sandbox --no-interactive --trust-tools=read_file,grep_search --model <id>`, in text mode, inside the confinement decision 11 settles | Kiro, with `KIRO_API_KEY` | Asked for in the prompt and validated, since Kiro documents no schema for the answer | The credits line on stderr, which Kiro prints only in text mode |

- **Command-line adapters** exist for vendors reachable only through their own client, or whose client adds what the project's engine lacks: Kiro, whose FAQ forbids "third-party automation harnesses ... that route requests outside of Kiro's native interfaces", and Codex, first chosen for a ChatGPT plan's sign-in (decision 5, C) and kept on the API key for its agent loop beside the `direct` engine. A wrapper that only runs `kiro-cli` and reads its output is read as a native interface; the FAQ does not define "harness", so the build confirms that reading with AWS before the Kiro adapter is used (research, section 3).
- **The Kiro command's flags:** Kiro's page says to "add `--v3` or `--v2` so the run does not depend on the default", and `--sandbox` is "Require the local command sandbox and exit if protection cannot start" ([Kiro headless mode](https://kiro.dev/docs/cli/headless)). The same page says "A trusted tool runs on any path it would ask about, outside the workspace too.", so a run limited to reading tools can still read files outside the clone, such as the files of the GNOME keyring or the credential caches; the page does not say that `--sandbox` limits what the reading tools reach. Decision 11, answered A on 2027-01-01, closes that gap with a project control: the Kiro adapter runs `kiro-cli` under `bubblewrap`, with a new empty home directory, the clone mounted read-only, only the Kiro key in its environment, and no other part of the operator's home, and a test shows that a read of a file outside the clone fails. Codex on Linux uses the same `bubblewrap` sandbox ([Codex sandboxing](https://learn.chatgpt.com/docs/sandboxing)), so the build installs it already. The Kiro adapter is built only if a Kiro month is chosen (decision 5, answered C, made Codex the pilot); a draft existed at commit 782f5737 on `agent/rl-verify-engine` and was removed, and its confinement is kept as `tools/rl_cross_review/confine.py`. Its test, `RealConfinement` in `tools/tests/test_rl_cross_review_adapters.py`, runs on the workstation once the AppArmor profile `bwrap-userns-restrict` is in place, since the workstation sets `kernel.apparmor_restrict_unprivileged_userns = 1` and `bubblewrap` cannot start user namespaces without it; the test skips where `bubblewrap` cannot start, and fails instead with `RL_CROSS_REVIEW_REQUIRE_BWRAP=1`.
- **The `codex` adapter on the API key ([the OpenAI terms decision](#the-openai-terms-decision), answered B, replacing decision 5's C):**
    - **The account:** an OpenAI API organization with a project used only by `rl-cross-review`, signed in with its own email group and both YubiKeys; one project key, stored by the operator in the GNOME keyring in their own terminal, never in an agent's session (decision 3, A). Codex is never signed in: `rl-cross-review` reads the key for each run and sets it as `CODEX_API_KEY` in that run's environment alone ("set `CODEX_API_KEY` only for the Codex invocation that needs it", [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)), with `forced_login_method="api"` ("Only allow ChatGPT login or only allow API key login.") and the credential store `ephemeral` ("keeps credentials in memory only for the current process", [auth](https://learn.chatgpt.com/docs/auth)), so Codex stores the key nowhere.
    - **The key lasts until revoked:** revocation is by deleting the key at the project, in the runbook, and rotation is a yearly new key (The provider's key, below).
    - **Training and retention:** "data sent to the OpenAI API is not used to train or improve OpenAI models (unless you explicitly opt in to share data with us)", and "abuse monitoring logs are generated for all API feature usage and retained for up to 30 days" ([API data controls](https://developers.openai.com/api/docs/guides/your-data)); with an API key, Codex's "usage follows your API organization’s retention and data-sharing settings" ([auth](https://learn.chatgpt.com/docs/auth)). That meets the provider evaluation's decision 2, answered B, by default, and its decision 3's C6 (30 days at most) from a stated figure; the organization's data controls are checked quarterly for an opt-in.
    - **The spend:** usage-based at the API's Standard prices, under the project's monthly hard limit with **Enforce a hard limit** on ("Reaching a project hard limit returns a `429` error with the `project_spend_limit_exceeded` code.", [spend limits](https://developers.openai.com/api/docs/guides/spend-limits)), $20 by decision 22 (answered A, 2027-01-02), within the provider evaluation's $40 line; the prepaid credits, with automatic reload off, are a second stop.
    - **The test run:** one real `codex exec --json` run with the key, before the pilot, confirms that the `turn.completed` event carries the token counts the meter prices, and records the model Codex requested (decision 15's condition).
    - **CI/CD is not this path:** `rl-cross-review` runs only on the workstation (decision 2, answered A), and "Don’t expose Codex execution in untrusted or public environments." ([auth](https://learn.chatgpt.com/docs/auth)) is met by the same answer; the page's warning, "Do not set `OPENAI_API_KEY` or `CODEX_API_KEY` as a job-level environment variable in workflows that check out or run repository-controlled code" ([non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)), is met by the key being set for the one `codex exec` only, which runs in an empty folder, never the clone.
- **The HTTP adapter** speaks one wire format, to one OpenAI-compatible base URL that is `rl-cross-review`'s own setting in its policy. Whether the URL is a vendor's API or a local model server is configuration, which is what makes a self-hosted model later a change of URL (research, section 4). The policy configures it twice: against OpenAI's API with the same project key (the provider `openai-direct`, for the pilot's comparison of the engines, outside the fallback order), and against the local open-weight model server of decision 6, answered A, the first fallback.
- **The open-weight fallback (decision 6, answered A):** the provider evaluation's decision 4 (pull request #1159), answered B, accepts a closed model as an [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception with a fallback order, an open-weight adapter first, then Claude, each Claude run marked with the model that answered, then review by hand, the fallback "tested at each yearly review". `rl-cross-review` has one local open-weight model server on the workstation, used only by `rl-cross-review`, started for the fallback test and when Codex is down. The server and the model are chosen through the AI provider evaluation procedure like any provider, the model under the license rule of [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s Update of 2026-12-29; the test runs in the build's tests, once in the pilot, and at each yearly review, so the fallback is known to work before it is needed.
- **PR-Agent is not built in** (decision 1, answered D): the HTTP adapter has the one `direct` engine. PR-Agent picks its provider by one configuration key through LiteLLM, reviews a raw diff with no pull request and no GitHub token, writes JSON with token usage and a coverage object, runs single-shot calls with no tool use, and keeps approval off and host-only (research, section 7); it does not classify, budget, emit SARIF, host Kiro or a ChatGPT-plan Codex, read files beyond the diff and a few lines of context, or check a quote against its URL (research, section 7.9). Qodo has donated it to the open-source community, and it "now lives in the PR-Agent org on GitHub" ([PR-Agent](https://github.com/The-PR-Agent/pr-agent), read 2027-01-01). Adding it as a second engine behind the same adapter interface is [I1-251](../../phase-1-russetleaf-dev/improvements.md#the-list), about 2 agent hours, if the pilot's findings disappoint on large diffs.
- **Every adapter runs with no GitHub token in its environment and no write access to the repository.** The HTTP adapter's `direct` engine calls the model with no tools at all (one call, or one call per file when a large diff is split). The `codex` adapter runs in `codex exec`'s default sandbox ("By default, `codex exec` runs in a read-only sandbox.", [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)); which paths that sandbox lets the model read was not found on the page, and the build checks it before the adapter is used. The Kiro adapter is limited to reading tools, whose reach outside the clone is decision 11. The diff is untrusted input to the model: OWASP LLM01 says "Indirect prompt injections occur when an LLM accepts input from external sources, such as websites or files." ([OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)), and its mitigations "Restrict the model’s access privileges to the minimum necessary for its intended operations." and "Separate and clearly denote untrusted content to limit its influence on user prompts." are built in: the diff and the pull request body are passed inside marked blocks, and the findings are validated against the schema.

### What each provider can and cannot do

From the research of 2027-01-01 only; each cell rests on the URL in its row's last column. "Not found" means the research did not find it on the pages read.

| Provider or back end | How it is reached | Structured answer | Per-run usage | Model pinning | Data use | Scripted use under the terms | License | Sources |
|---|---|---|---|---|---|---|---|---|
| Codex CLI (OpenAI) | `codex exec`, headless; "By default, `codex exec` runs in a read-only sandbox." | `--output-schema`, "Path to a JSON Schema for the model's final response."; `--json` events | `turn.completed` carries input, cached input, output and reasoning tokens; no dollar figure found; whether it does under a ChatGPT sign-in is not documented, so a test run checks it (decision 5, C); on a plan, "Activity in ChatGPT and Codex counts toward your usage allowance." | `--model`; `model_provider` and `model_providers.<id>.base_url` can point it at another OpenAI-compatible URL | Plus and Pro: "we may use your content to train our models" unless opted out, and "When you use Codex with a personal ChatGPT account, your ChatGPT model-training preference applies to your Codex conversations."; API and Business: not used for training by default, API inputs kept "for up to 30 days" | `codex exec` and "scriptable workflows" listed on Plus, Pro, Business and API key; "API keys are still the recommended default for automation."; for ChatGPT-managed sign-in in CI/CD, "Use this path only if you specifically need to run as your Codex account." and "Do not use this workflow for public or open-source repositories." (no reason given) | Apache-2.0 | <https://learn.chatgpt.com/docs/non-interactive-mode>, <https://learn.chatgpt.com/docs/developer-commands?surface=cli>, <https://learn.chatgpt.com/docs/auth>, <https://learn.chatgpt.com/docs/pricing>, <https://help.openai.com/en/articles/12642688>, <https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance>, <https://openai.com/enterprise-privacy/>, <https://github.com/openai/codex> |
| Kiro (Amazon) | `kiro-cli` only; no HTTP API documented | JSON Lines events with `--output-format stream-json`; no schema for the final answer | Credits line on stderr in text mode only ("With `--output-format stream-json`, Kiro does not print the line.") | `--model <id>`; "If Kiro cannot set the requested model, it writes a warning to stderr and continues the run."; a record of the model that answered not found | "We may use certain content from Kiro Free Tier and Kiro individual subscribers for service improvement."; the uses include "fix Kiro operational issues, for de-bugging, or for model training."; "We do not use content from Kiro enterprise users for service improvement."; general retention of individual subscribers' content not found ([data protection](https://kiro.dev/docs/privacy-and-security/data-protection)) | "automation in software development (ex: reviews during CI/CD)" permitted; third-party harnesses "not permitted" | Proprietary (the Kiro proposal) | <https://kiro.dev/pricing>, <https://kiro.dev/docs/cli/headless>, <https://kiro.dev/docs/privacy-and-security/data-protection> |
| OpenAI API, behind the HTTP adapter | An API key, usage-based | JSON-schema response format | Token counts in the response (not read for this spec) | The model ID per call | Not used for training by default; retained "for up to 30 days" | The documented automation path | Proprietary service | <https://openai.com/enterprise-privacy/>, <https://openai.com/policies/services-agreement/> |
| Anthropic API (fallback only, as the provider evaluation's decision 5, answered B, allows) | `ANTHROPIC_API_KEY`; the adapter that reaches it is settled in the build, after the provider evaluation reads Anthropic's pages | Not in this research | Not in this research | The model ID per call | Not in this research | Not in this research | Proprietary service | Not read for this spec |
| A local open-weight model server (decision 6, A) | An OpenAI-compatible chat-completions URL on the workstation, `rl-cross-review`'s own; the server is chosen through the provider evaluation, and llama.cpp's `llama-server`, which offers "OpenAI API compatible chat completions", is one candidate | On that candidate, a "Schema-constrained JSON response format" | Tokens only; no money per run | The model the server loads | Stays on the workstation | Not applicable | That of the server and the model weights ([ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s Update of 2026-12-29) | <https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md> |
| PR-Agent (engine, not a provider; not built, [I1-251](../../phase-1-russetleaf-dev/improvements.md#the-list)) | Local Python or Docker; plain diff mode with no token and no pull request | `--json-output` with token usage and coverage; the model answers in YAML | Token usage; `output_run_cost` estimate | `[config] model` and `fallback_models` | That of the back end | Not applicable | MIT | <https://github.com/The-PR-Agent/pr-agent> (its home since Qodo donated it to the community; read 2027-01-01), <https://raw.githubusercontent.com/qodo-ai/pr-agent/main/docs/docs/usage-guide/plain_diff_mode.md>, <https://raw.githubusercontent.com/qodo-ai/pr-agent/main/docs/docs/commands/review.md>, <https://raw.githubusercontent.com/qodo-ai/pr-agent/main/pr_agent/settings/configuration.toml>, <https://raw.githubusercontent.com/qodo-ai/pr-agent/main/LICENSE> |

What no candidate does, from the same research: check a quoted standard against its URL, read the project's rules beyond what the prompt injects, or run the repository's tests. That stays with the Claude `rl-agent-verifier` and `rl-agent-reviewer` agents and the checks.

A new provider is added only after it passes the AI provider evaluation procedure (`docs/security/ai-provider-evaluation.md`, on the branch `agent/ai-provider-evaluation`): its costs and projected use, its data terms, its license and whether it is paid or open weights, and where it departs from the project's criteria. The procedure's record is linked from the provider's row in the [supplier register](../../security/suppliers.md).

**The Anthropic row** is used only as the policy's marked fallback, after the open-weight adapter, as the provider evaluation's decisions 4 and 5 (both answered B) allow; it is never the main provider, since decision 5, answered B, prefers a different family from the Claude writer.

### The scope policy

**The class** is worked out from the change itself, never from the author's word:

- **Production:** a changed file matches the repository's `.github/merge-gate-paths.txt`, read from the base branch (`git show <base>:.github/merge-gate-paths.txt`) with the matcher of `tools/check_merge_gate.py`, or the pull request's **Change** section is filled. This is the merge gate's definition (decision 6 of the [agent merge gate spec](agent-merge-gate.md)), so the two can never disagree.
- **Kind,** the highest that any changed file reaches, in this order: `code` (programs, scripts, workflows, OpenTofu, Kubernetes manifests and charts), `spec` (`docs/specs/`, every `docs/**/adr/` folder, and a phase plan `docs/phase-*/plan.md`, which holds the decision log), `procedure` (Markdown under `docs/**/setup/` or `docs/**/runbooks/`, and the [runbook index](../../runbooks.md)), then `docs` (every other Markdown file). These are the rules the provider evaluation's `tools/ai_provider_volume.py` applies, so its measured volume is this classifier's.

**The tier** is set in the policy file, `tools/rl_cross_review/policy.toml`. `rl-cross-review` reads it only from the installed copy, `~/.local/lib/rl-cross-review/policy.toml`, which `scripts/workstation/setup-ubuntu.sh` installs read-only with the command and the prompts (decision 12, answered B on 2027-01-01), never from the base branch or the branch under review; a change takes effect after it merges and the setup script is run again. A check compares the installed copy with `main` of `russetleaf-docs` and reports a mismatch on the `Pace:` line. Since `/tools/` is on `russetleaf-docs`' merge-gate list, a change of tier, provider, fallback or model is a production change that the operator approves. The tiers:

| Class | `small` | `standard` | `full` |
|---|---|---|---|
| Production, any kind | Run | Run | Run |
| Not production, `code` | Skip | Run | Run |
| Not production, `spec` | Skip | Run | Run |
| Not production, `procedure` | Skip | Run | Run |
| Not production, `docs` | Skip | Skip | Run |

**The repository list** is defined by visibility (decision 4, answered A): the public repositories, `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`. `russetleaf-llm-summarizer` joins the list when [Phase 2 step 1.1](../../phase-2-ai-mlops/plan.md#step-11-the-russetleaf-llm-summarizer-repo) makes it public, as that step says ("then **make it public**"); until then a run in it is refused, as a run in `russetleaf-agent-state`, `russetleaf-onprem-jobs` or any other clone is. Adding a private repository is a later brief ([I1-252](../../phase-1-russetleaf-dev/improvements.md#the-list)).

A skip is recorded in the ledger like a run, with `outcome: skipped-by-policy` and the rule that matched, so the operator can see what the verifier did not read. The policy file's default tier is `standard` (decision 7, answered A on 2027-01-01). NIST SP 800-218 leaves the choice to the organization: "Determine whether code review (a person looks directly at the code to find issues) and/or code analysis (tools are used to find issues in code, either in a fully automated way or in conjunction with a person) should be used, as defined by the organization." (PW.7.1, [NIST SP 800-218](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)).

### The budget meter

One ledger, `~/.local/state/russetleaf/verify-usage.jsonl`, takes one line per run or skip, with the fields of the schema except the findings. On the OpenAI API ([the OpenAI terms decision](#the-openai-terms-decision), answered B), the ledger reads the token counts from each run's `turn.completed` event (the `codex` adapter) or the response's `usage` (the `direct` engine), records each run's cost computed from the policy's price table, and counts runs and spend in each five-hour window, each week and each month (decision 8, answered B). The spend sits inside the monthly ceiling across AI suppliers that the provider evaluation's decision 1 sets (pull request #1159, answered B: $40 a month with a hard stop), which this spec does not set. Under that procedure's decision 6, answered B, each provider gives a figure per run and a hard stop. How each provider's usage is read:

| Provider | Reading | Where it cannot be read |
|---|---|---|
| Codex with an API key (the pilot) | Tokens from `turn.completed`, confirmed by the test run before the pilot; cost computed from the policy's price table | No dollar figure per run, so the cost is `computed`, reconciled monthly against the project's usage page and the bill |
| Codex with a ChatGPT plan (decision 5, C, replaced by the OpenAI terms decision's B) | Tokens from `turn.completed`, confirmed by the test run before the pilot; the runs in each five-hour window and each week, counted against the plan's allowance; no cost per run, since the plan is a flat $20 a month | What is left of the allowance: "Local messages and cloud chats share your plan’s usage allowance. Weekly limits may also apply." and "Activity in ChatGPT and Codex counts toward your usage allowance."; for Plus, the pricing page estimates GPT-6.2 Sol at 17-180 local messages per five hours ([pricing](https://learn.chatgpt.com/docs/pricing)). The account is used only by `rl-cross-review`, so nothing else spends it. The plan's credit table runs at 25 times the API's dollar figures for GPT-6.2 Sol, and no dollar-per-token price is published for the plan |
| HTTP to a vendor's API | Token counts in the response, cost computed | The vendor's own figure comes only with its bill |
| Kiro | The credits line on stderr, in text mode; credits times the plan's price per credit | Not in stream-json mode; the account total only through `/usage` or the portal |
| HTTP to the local open-weight model server (decision 6, A) | Tokens only | No money per run; it runs on the workstation |

**The stop (decision 8, answered B: record, notify and flag):**

- **The hard stop is the project's hard limit:** "Reaching a project hard limit returns a `429` error with the `project_spend_limit_exceeded` code." ([spend limits](https://developers.openai.com/api/docs/guides/spend-limits)), $20 a month by decision 22 (answered A, 2027-01-02); "Enforcement is not instantaneous, so recorded spend can slightly exceed the configured amount." The prepaid credits, with automatic reload off, stop runs too once spent (`credit_balance_exhausted`). Under the provider evaluation's three layers, the hard limit is the provider's stop, this ledger the second, and the monthly review the third.
- **A refused run is recorded:** a run the provider refuses for a usage or spend limit is recorded as `outcome: skipped-by-budget`, with the refusal in `skip_reason`, production changes included. `rl-cross-review` acts on that actual refusal, a reading, never a projection, as `CLAUDE.md` does for Claude's usage.
- **The notice:** the first refusal in a five-hour window writes a notice to `open-items.md`: the limit is reached, when it resets (the next monthly cycle), and that a higher limit is the operator's option (decision 7's answer).
- **The flag:** the batched merge hand-off in `open-items.md` marks each production pull request whose review was skipped "not reviewed by rl-cross-review (paused)". It is a flag, not a hold: the operator may approve before the rerun, and `rl-cross-review` never counts toward the merge gate.
- **The rerun-first queue:** when the window resets, `rl-cross-review` reruns the skipped production reviews first, before new runs, and clears each flag as its review completes.

The status line's `Pace:` gains a segment such as `verify 41 runs this week`, with `paused until HH:MM` during a pause, once `rl-cross-review` is in use.

### Where it runs

On the workstation only (decision 2, answered A on 2027-01-01): `setup-ubuntu.sh` installs `rl-cross-review` into `~/.local/bin`, with its modules read-only in `~/.local/lib/rl-cross-review`, as `rl-agent-gh` is; the prep agent calls it before `rl-agent-gh pr create`, the reviewer on every agent branch, and the operator by hand. No GitHub Actions workflow is built. The research found two risks in running it in GitHub Actions, which that answer avoids:

- **Comment commands on public repositories:** PR-Agent's Action takes `issue_comment` triggers, and comment overrides such as `--pr_reviewer.extra_instructions=...`; its page "does not say who may trigger commands", so on a public repository any GitHub user who can comment could steer a comment-triggered run (research, section 7.2). `rl-cross-review` never runs from a comment, wherever it runs.
- **Stored keys in Actions:** PR-Agent's Action needs the model key as a repository secret, and "By default, the `pull_request` event does not have access to repository or organization secrets" for forks, the page suggesting `pull_request_target` with a warning (research, section 7.8). GitHub's own guidance: "Avoid using the `pull_request_target` and `workflow_run` workflow triggers with untrusted pull requests or code content." ([GitHub, secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)).

### The provider's key

Decision 3, answered A on 2027-01-01: the operator creates the key and stores it in the GNOME keyring with `secret-tool`, in their own terminal; `rl-cross-review` reads it and passes it only in the adapter's child environment, never on a command line or in a file. A long-lived key departs from the project's pattern of credentials minted per call, and is recorded as a controlled deviation:

- **The requirement that makes it necessary:** the provider offers nothing else; no candidate provider for the pilot offers a short-lived or federated credential to a workstation command (decisions 2 and 3).
- **Its only use:** `rl-cross-review`, through the installed command; no other program or agent reads the keyring item.
- **The controls that limit it:**
    - **The keyring:** the key is held in the GNOME keyring and never passes through an agent's session (`AGENTS.md`, "Never let a secret pass through a session").
    - **The wrapper:** only the installed `rl-cross-review`, from its read-only module folder, reads the item, and passes it to the adapter's child environment alone. Agents run as the same Unix user, so the wrapper is defense in depth, not a boundary.
    - **The spend limit:** the project's monthly hard limit with **Enforce a hard limit** on, and prepaid credits with automatic reload off, the provider-side stops the AI provider evaluation procedure defines, $20 by decision 22 (answered A, 2027-01-02), so a leaked key can spend no more than that limit (less any slight overrun the provider allows).
    - **The key's reach:** a key of a project used only by `rl-cross-review`, with **Restricted** permissions to the endpoints the two adapters call where the platform offers them; Codex is run with `forced_login_method="api"` and the credential store `ephemeral`, so it never stores the key.
    - **Revocation:** a revocation and compromise runbook (IA-5 d), listed in the [runbook index](../../runbooks.md).
    - **Rotation:** yearly, by a reminder timer, and at once on a suspected leak (IA-5 f).

The key path above is the pilot's, by the OpenAI terms decision's answer B on 2027-01-01. It replaced the ChatGPT sign-in of decision 5's answer C, recorded here as it was written, as decided history:

- **The departure:** from decision 3's answer A, an API key stored with `secret-tool`; and from OpenAI's recommendation, "API keys are still the recommended default for automation." ([auth](https://learn.chatgpt.com/docs/auth)), a recommendation rather than a "must".
- **The requirement that makes it necessary:** the operator chose a flat plan (decision 5, C), and Codex reaches a ChatGPT plan only through a ChatGPT sign-in; the plan has no API key.
- **Its only use:** `rl-cross-review`, through the installed command and its `codex` adapter, on a ChatGPT Plus account used by nothing else, with its own email.
- **The controls that limit it:**
    - **The keyring:** the operator runs `codex login` in their own terminal, with Codex's credential store set to the OS keyring, never the plaintext `~/.codex/auth.json` ("Codex caches login details locally in a plaintext file at `~/.codex/auth.json` or in your OS-specific credential store.", [auth](https://learn.chatgpt.com/docs/auth)); the sign-in never passes through an agent's session. IA-5 g: "Protecting authenticator content from unauthorized disclosure and modification;".
    - **The wrapper:** as for the key, only the installed `rl-cross-review` runs the adapter; agents run as the same Unix user, so it is defense in depth, not a boundary.
    - **The spend limit:** the flat plan with no overage: no credits bought and automatic reload off, so the plan pauses at its limit ("You only pay for new credits when you confirm a purchase or use automatic reload.", [OpenAI](https://help.openai.com/en/articles/12642688)); a leaked sign-in can spend the allowance, never money beyond the $20, with the ledger's count in front.
    - **Training:** "Improve the model for everyone" turned off and checked quarterly (the provider evaluation's decision 2, answered B).
    - **Where it runs:** the workstation only (decision 2, A), never CI/CD, the path whose page says "Do not use this workflow for public or open-source repositories." ([non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)).
    - **Revocation:** by signing out, in the revocation and compromise runbook (IA-5 d); since "Codex refreshes tokens automatically during use before they expire" ([auth](https://learn.chatgpt.com/docs/auth)), the sign-in does not lapse by itself.
    - **Rotation:** a yearly sign-out and new sign-in, by the reminder timer, and at once on a suspected leak (IA-5 f).

### Conflicts between the verifier and Claude's work

Never settled automatically:

1. **The agent answers each finding:** fixed (its own call under `AGENTS.md`, "fixes for the findings of the verifier and the reviewer"), or disputed with its own source.
2. **A disputed finding** goes into `open-items.md`'s **Decisions** list, with the verifier's position and source, the provider and model that answered, the agent's position and source, which of the two is grounded in a fetched source, and the operator's minutes and the agent hours the answer unblocks.
3. **A finding in one of the five reserved categories** (security, a departure, the irreversible, money or a new supplier, scope or schedule) becomes a full decision brief, as `AGENTS.md` already requires of a departure found by "a check, the verifier or the reviewer", and the agent stops that line of work until the operator answers: that is `AGENTS.md`'s existing rule, not a new hold.
4. **An ungrounded finding** (`grounded: false`) is listed, never acted on alone.
5. **The pilot's tally** (right, wrong, ungrounded, by kind and model) goes into the pilot report, the basis for continuing, changing provider or stopping.

### What `rl-cross-review` never does

- It never approves a pull request, never merges, and never counts toward the merge gate: its result is evidence, as the reviewer's is (`AGENTS.md`). It is never a required check.
- It never holds a GitHub token and never writes to a repository. If PR-Agent is ever added as an engine ([I1-251](../../phase-1-russetleaf-dev/improvements.md#the-list)), it runs only in its plain diff mode, where "Because there is no hosting platform to push to, `review` writes its findings, including any fixes," to its output instead ([PR-Agent, plain diff mode](https://raw.githubusercontent.com/qodo-ai/pr-agent/main/docs/docs/usage-guide/plain_diff_mode.md)), with `enable_auto_approval` off (host-only by PR-Agent's design) and labels and description rewrites off.
- It never runs from a pull request comment, and never takes its prompt from the branch under review; where it reads its policy and provider settings from is decision 12.
- It never sends a secret on purpose: the diff is scanned with `gitleaks`, the secret scanner pre-commit already runs, before it is sent, and a run on a diff where it finds anything is refused.
- It never calls a provider that has not passed the AI provider evaluation procedure and the operator's decision.

## Decisions

Twelve decisions, in the order the build needs them, each the operator's under `AGENTS.md`'s "Ask the operator first". All twelve were answered on 2027-01-01; decision 1 was answered D (the project's own engine only), and decisions 2 to 12 apply to that build. Decisions 11 and 12 were added on 2027-01-01 from the verifier's findings on this spec. Each brief follows the form of the decision-brief skill (`.agents/skills/decision-brief/SKILL.md`, proposed on its own branch): a Recommendation heading, **Why:** and **Why not the others:**. The quoted passages were read on 2027-01-01. The NIST SP 800-53 and CSF passages were read on csf.tools, a third-party site that reproduces the NIST text, whose tool returns passages of at most 125 characters, so several are quoted in parts; the NIST PDFs were read through `pdftotext`.

### Decision 1 of 12: build `rl-cross-review` thin, or adopt PR-Agent whole

Answered by the operator on 2027-01-01: <!-- vale off -->D, our own engine only<!-- vale on -->. (Category 4: a new tool; category 5: scope. It unblocks the build, 12–18 agent hours for D.)

**The problem:** the operator wants one entry point with swappable providers and a scope policy. PR-Agent covers provider choice through LiteLLM, a diff review with no pull request, JSON output with token usage, and no approval, about what the operator called "90%". It does not cover the scope policy, the budget stop, Kiro or a ChatGPT-plan Codex, SARIF, or reading beyond the diff (research, section 7.9). A thin `rl-cross-review` owns those parts and calls PR-Agent, or its own prompt, behind one adapter interface.

**The standard:**

- NIST SP 800-53 Rev. 5, SR-3(1) Diverse Supply Base ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-3/sr-3-1/)): "Employ a diverse set of sources for the following system components and services:" "[Assignment: organization-defined system components and services]."; its discussion: "Identifying multiple suppliers for replacement components can reduce the probability" "that the replacement component will become unavailable."
- NIST SP 800-53 Rev. 5, SC-29 Heterogeneity ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/)): "Employ a diverse set of information technologies for the following system components in the implementation of the system:"; and "Such diversity protects against common mode failures, including those failures induced by supply chain attacks."
- NIST AI 600-1 ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)), GV-6.2-001: "Document GAI risks associated with system value chain to identify over-reliance on third-party data and to identify fallbacks."; GV-6.2-006: "Establish policies and procedures to test and manage risks related to rollover and fallback technologies for GAI systems, acknowledging that rollover and fallback may include manual processing."
- NIST CSF 2.0, GV.SC-10 ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)): "Cybersecurity supply chain risk management plans include provisions for activities that occur after the conclusion of" (the subcategory goes on to name partnerships and service agreements).
- NIST SP 800-218, PW.7.1 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)): code review or analysis "should be used, as defined by the organization."
- No industry standard requires an abstraction layer as such; the passages above call for diverse sources, fallbacks and exit provisions, which a provider-neutral entry point provides. Sources searched: NIST SP 800-53 Rev. 5 (SA-9, SR-3(1), SR-6, SC-29), NIST CSF 2.0 GV.SC, NIST AI 600-1, NIST SP 800-218, OWASP Top 10 for LLM Applications 2025 (LLM01, LLM03).
- How comparable systems do it: PR-Agent itself chooses the provider by one configuration key ("To use different models, edit these fields in that file:", [PR-Agent, changing a model](https://raw.githubusercontent.com/qodo-ai/pr-agent/main/docs/docs/usage-guide/changing_a_model.md), read by the research).
- The project: [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md), "prefer tools under an **OSI-approved open-source license**". PR-Agent is MIT; `rl-cross-review` would be the project's own code under GPL-3.0.

**Options:**

- **A: build `rl-cross-review` thin, with PR-Agent as a candidate HTTP engine.** What gets built: the Approach above; the HTTP adapter with two engines, `direct` (the project's prompt, one call) and `pr-agent` (plain diff mode, host configuration only); the pilot runs both on the same changes for its first week and keeps the one with more grounded, correct findings per dollar. Cost: 14–20 agent hours; $0 beyond the provider (decisions 5 and 8). Risk: more of the project's own code to keep; a dependency on PR-Agent, which the `direct` engine hedges (when first put, the research read PR-Agent as "a community-maintained legacy project" with no dated foundation transfer, research section 7.7; the donation has since happened, under **What changed** below). Work left: the Kiro adapter only if a Kiro month is chosen; SARIF only if decision 9 says so. Departure: none.
- **B: adopt PR-Agent whole, with a small wrapper for the policy and the ledger.** What gets built: PR-Agent in plain diff mode as the only engine; a wrapper for the class, the tier, the ledger and the stop. Cost: 6–8 agent hours; $0 beyond the provider. Risk: providers reachable only through their own client (Kiro; Codex on a ChatGPT plan) are out of reach, so "Kiro one month" is not possible; the project depends on one community project for the whole review. Work left: a command-line adapter later means building A's interface after all. Departure: none.
- **C: build nothing; strengthen the Claude `reviewer` instead.** What gets built: the reviewer run on a different Claude model from the writer, and source-grounded findings. Cost: 4–6 agent hours; $0, in Claude usage the pacing counts. Risk: one vendor family, the case SC-29's "common mode failures" names. Work left: A, if the reviewer keeps missing what a second family would catch. Departure: from the provider evaluation's decision 5 (pull request #1159) under its options A and B, which require or prefer a verifier of a different family from the writer.
- **D: build `rl-cross-review` thin with the project's own engine only.** What gets built: the policy, the tiers, the ledger and the stop, the adapter interface, and one `direct` engine (the project's own prompt, with a large diff split file by file). Cost: about 12–18 agent hours, about 2 fewer than A; $0 beyond the provider. Risk: the project's prompt may do worse than PR-Agent's tuned one on large diffs; the pilot shows that against the Claude reviewer's findings. Work left: an Improvement row to add PR-Agent as an engine (about 2 hours through the same interface) if the pilot's findings disappoint ([I1-251](../../phase-1-russetleaf-dev/improvements.md#the-list)). Departure: none.

**What changed** when the brief was put again on 2027-01-01:

- PR-Agent's transfer to the community is done: its README reads "Qodo has donated PR-Agent to the open-source community" and says it "now lives in the PR-Agent org on GitHub" ([PR-Agent](https://github.com/The-PR-Agent/pr-agent), read 2027-01-01). Its last merges were on 2026-12-30, and its latest release is v0.51.0 of 30 November.
- The operator asked whether building the project's own was enough, which added D.
- Decisions 4 and 5 of the AI provider evaluation procedure (pull request #1159), both answered B, rule out C.

### Recommendation: D, build `rl-cross-review` thin with the project's own engine only

**Why:**

- SR-3(1) asks for "a diverse set of sources" and SC-29 names diversity against "common mode failures": both are met by diverse providers through the adapter interface, in A and D alike; a second engine on the same provider adds no provider diversity.
- GV-6.2-006 asks for policies to "test and manage risks related to rollover and fallback technologies": the fallback goes through the same adapter interface, to the open-weight model the provider evaluation's decision 4 names, with or without a second engine.
- The stated fact that PR-Agent is active (merges on 2026-12-30) and community-owned: no hedge against its loss is needed, and it stays a 2-hour improvement through the same interface.

**Why not the others:**

- **A, thin with PR-Agent as a candidate engine:** about 2 more hours, and a second set of calls in the pilot week, for a comparison that matters only if the project's prompt is weak.
- **B, adopt PR-Agent whole:** it cannot reach Kiro or a ChatGPT-plan Codex, which the operator named, and it leaves PR-Agent as a single dependency.
- **C, strengthen the Claude reviewer:** it keeps one family, which the provider evaluation's decisions 4 and 5, answered B, rule out.

### Decision 2 of 12: where `rl-cross-review` runs: the workstation or GitHub Actions

Answered by the operator on 2027-01-01: A, on the workstation only. (Category 1: a trust boundary and where a credential lives. It unblocks the installer and the adapters, about 6 agent hours.)

**The problem:** on the workstation, agents call `rl-cross-review` before they open a pull request and the reviewer calls it on every agent branch; the operator's own pull requests are reviewed only when the operator runs it. In GitHub Actions, it reviews every pull request, the operator's included, but the provider's key becomes a stored secret, and the public repositories take pull requests and comments from anyone.

**The standard:**

- GitHub, [secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): "Avoid using the `pull_request_target` and `workflow_run` workflow triggers with untrusted pull requests or code content."; "Any user with write access to your repository has read access to all secrets configured in your repository."; on OpenID Connect, "This will let you stop storing these credentials as long-lived secrets and provide other security benefits."; and "You should therefore make sure that the `GITHUB_TOKEN` is granted the minimum required permissions."
- OWASP, [LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/): "Indirect prompt injections occur when an LLM accepts input from external sources, such as websites or files."; "Implement human-in-the-loop controls for privileged operations to prevent unauthorized actions."
- NIST SP 800-53 Rev. 5, IA-5 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-5/)), g: "Protecting authenticator content from unauthorized disclosure and modification;"
- PR-Agent's Action (research, section 7.8): the model key as a repository secret, triggers `pull_request` and `issue_comment`, and the `pull_request_target` suggestion for forks; its configuration page does not say who may trigger comment commands (section 7.2).
- The project: the merge gate's known gap, "a pull request that edits `merge-gate.yml`, its caller or the tool can weaken the check that judges it" ([agent merge gate spec](agent-merge-gate.md#known-gaps)).

**Options:**

- **A: on the workstation only.** What gets built: `rl-cross-review` installed by `setup-ubuntu.sh` into `~/.local/bin`, its modules read-only in `~/.local/lib/rl-cross-review`, as `rl-agent-gh` is; called by the prep agent before `rl-agent-gh pr create`, by the reviewer on every agent branch, and by the operator by hand. Cost: about 6 agent hours (in decision 1's estimate for D); $0. Risk: the operator's own pull requests are reviewed only by hand; the key is within reach of the agents' Unix user (decision 3). Work left: an Actions trigger, if a provider offers a short-lived credential. Departure: none.
- **B: in GitHub Actions, on `pull_request` only, never `issue_comment` or `pull_request_target`.** What gets built: a reusable workflow in `russetleaf-docs` and callers in each repository, pushed by the operator (the App holds no **Workflows** permission); the key as an environment secret. Cost: about 8–10 agent hours; Actions minutes on the private repository; the operator's pushes. Risk: a `pull_request` run uses the pull request's own merge commit, so a change to what the job runs can read the secret (the merge gate's known gap); fork pull requests get no secrets, so outside contributions are not reviewed; the key's protection under IA-5 g is weaker than in A. Work left: none. Departure: none.
- **C: both.** What gets built: A and B. Cost: about 14–16 agent hours; about double the provider's spend. Risk: both sets. Work left: none. Departure: as B.

**What changed:** decision 1 was answered D on 2027-01-01, which lowers the build total to 12–18 agent hours; this decision's options and the recommendation are unchanged.

### Recommendation: A, on the workstation only

**Why:**

- GitHub's secure use reference says "Any user with write access to your repository has read access to all secrets configured in your repository." and recommends OpenID Connect to "stop storing these credentials as long-lived secrets": no candidate provider for the pilot offers that path, so in Actions the key would be a long-lived stored secret.
- The research's own inference, not a vendor statement, is that of the candidates only Bedrock through LiteLLM could take its credentials from GitHub's OpenID Connect, since LiteLLM's Bedrock page lists `aws_web_identity_token` (research, section 7.8); Bedrock is not the pilot's provider (decision 5).
- The merge gate spec's known gap says a pull request can change the code that judges it; a `pull_request` run with the key would share that gap, which IA-5 g ("Protecting authenticator content from unauthorized disclosure") asks to avoid.
- OWASP LLM01 warns of indirect injection from files; on the workstation no comment trigger exists, and the prompt comes from the installed copy.

**Why not the others:**

- **B, in GitHub Actions:** it puts a long-lived key where a pull request can change what reads it, and fork pull requests still get no review.
- **C, both:** it carries B's exposure of the key and about doubles the provider's spend, for the one gain of reviewing the operator's own pull requests without a by-hand run.

### Decision 3 of 12: where the provider's key is kept and who may use it

Answered by the operator on 2027-01-01: A, the GNOME keyring with a provider-side limit. (Category 1: a credential. The operator's hands, about 15 minutes, create and store the key; it unblocks the adapters' tests against the real provider. The controlled deviation is recorded under The provider's key, in the Approach. Decision 5, answered C, replaces the key with a ChatGPT sign-in in the keyring for the pilot; its own controlled deviation is recorded in the same section, and the key path applies again if the pilot switches to decision 5's A.)

**The problem:** every hosted provider's headless path in the research takes a long-lived key (`CODEX_API_KEY` or `OPENAI_API_KEY`, `KIRO_API_KEY`, a LiteLLM virtual key). The project keeps secrets out of agents' sessions ("Never let a secret pass through a session") and mints GitHub tokens per call.

**The standard:**

- NIST SP 800-53 Rev. 5, IA-5 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-5/)): d, "Establishing and implementing administrative procedures for initial authenticator distribution," "for lost or compromised or damaged authenticators, and for revoking authenticators;"; f, "Changing or refreshing authenticators [Assignment: organization-defined time period by authenticator type]" or when "[Assignment: organization-defined events] occur;"; g, "Protecting authenticator content from unauthorized disclosure and modification;"; h, "Requiring individuals to take, and having devices implement, specific controls to protect authenticators; and".
- OpenAI, [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode): "For other automation environments, set `CODEX_API_KEY` only for the Codex invocation that needs it".
- The project: `AGENTS.md`, "Never let a secret pass through a session"; the merge gate spec on `rl-agent-gh`: "These are defense in depth in the operator's own account, not a boundary".

**Options:**

- **A: in the GNOME keyring, read only by the installed `rl-cross-review`, with a spend limit at the provider.** What gets built: the operator creates the key and stores it with `secret-tool` in their own terminal; `rl-cross-review` reads it and passes it only in the adapter's child environment, never on a command line or in a file; a revocation and compromise runbook (IA-5 d) listed in the runbook index; yearly rotation by a reminder timer and at once on a suspected leak (IA-5 f); the key limited at the provider to the one project or key budget the verifier uses, where the provider allows it (checked in the provider evaluation). Cost: about 2 agent hours; $0. Risk: agents run as the same Unix user and could read the keyring, so the wrapper is defense in depth; the harm is bounded by the provider-side limit and decision 8's share. Work left: a federated credential, if a provider offers one. Departure: a long-lived credential where the project's pattern is per call, recorded as a controlled deviation: the requirement (the provider offers nothing else), its only use (`rl-cross-review`), and its controls (the keyring, the wrapper, the spend limit, revocation, rotation).
- **B: no stored key; the operator signs in for each batch.** What gets built: the adapters use a sign-in the operator starts in their own terminal and ends after the batch (Kiro's stored login; Codex's ChatGPT sign-in). Cost: about 1 agent hour; the operator's minutes on every batch. Risk: the stored sign-in is as reachable by agents while it lasts; the operator waits on work, against `CLAUDE.md`'s "The operator never waits on work that does not need them". Work left: none. Departure: from that rule.
- **C: in Bitwarden, fetched per run.** What gets built: `rl-cross-review` runs `bw get` per run. Cost: about 2 agent hours. Risk: Bitwarden must be unlocked in the agents' session, which exposes every item, not one key. Work left: none. Departure: from "Never let a secret pass through a session".

**What changed:** the AI provider evaluation procedure's hard stop is now defined (the provider's cap, or a prepaid balance with auto-recharge off, plus the ledger), which is the provider-side limit A relies on; decision 2, answered A, keeps the key on the workstation. The recommendation is unchanged.

### Recommendation: A, the GNOME keyring with a provider-side limit

**Why:**

- IA-5 d asks for procedures "for revoking authenticators" and f for refreshing them at defined events: A brings a revocation runbook and named rotation events (yearly, and at once on a suspected leak).
- IA-5 g and h ask that authenticator content be protected: the key stays out of every agent's session and off command lines, and OpenAI's page says to set the key "only for the Codex invocation that needs it", which the child-only environment does.
- The stated fact that agents run as the same Unix user makes the wrapper defense in depth; the provider-side limit and decision 8's stop bound what a leak can cost.

**Why not the others:**

- **B, a sign-in per batch:** it puts the operator's hands on every batch, against `CLAUDE.md`'s "The operator never waits on work that does not need them", and the live sign-in is as reachable while it lasts.
- **C, Bitwarden per run:** it needs the vault unlocked in the agents' session, which exposes every item, against "Never let a secret pass through a session".

### Decision 4 of 12: which repositories `rl-cross-review` may send to a provider

Answered by the operator on 2027-01-01: A, the four public repositories only. (Category 1: what is sent to a third party. It unblocks the policy's repository list, defined under The scope policy.)

**The problem:** a provider receives unmerged diffs and, with `--pr`, pull request bodies. Four of the five working repositories are public, so their content becomes public once merged. `russetleaf-llm-summarizer` is private, and `russetleaf-agent-state` and `russetleaf-onprem-jobs` hold Internal information. This decision sets only which repositories `rl-cross-review` may send from. Whether a provider may train on what it receives, and how long it may keep it, are the provider evaluation's decisions 2 and 3 (pull request #1159), answered B (no training, checked quarterly) and A (30 days of retention at most), which every provider passes before `rl-cross-review` calls it; the passages below on training show why the repository list still matters, since those rules rest on a provider's terms and settings.

**The standard:**

- NIST SP 800-53 Rev. 5, SA-9 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/)): "Require that providers of external system services comply with organizational security and privacy requirements" (the control goes on to name the organization-defined controls they employ).
- NIST CSF 2.0, GV.SC-05 ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)): "Requirements to address cybersecurity risks in supply chains are established, prioritized, and integrated into contracts" (and other agreements with suppliers and third parties).
- NIST AI 600-1 ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)), GV-6.1-007: "Inventory all third-party entities with access to organizational content and establish approved GAI technology and service provider lists."
- OWASP, [LLM03:2025 Supply Chain](https://genai.owasp.org/llmrisk/llm032025-supply-chain/): "Unclear T&Cs and data privacy policies of the model operators lead to the application’s sensitive data being used" (the example continues on the page); scenario 13, "An LLM operator changes its T&Cs and Privacy Policy to require an explicit opt out from using application data for model training"; and "Carefully vet data sources and suppliers, including T&Cs and their privacy policies, only using trusted suppliers."
- OpenAI, ["How your data is used to improve model performance"](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance): "When you use our services for individuals (Free, Plus, Pro), we may use your content to train our models."; "By default, we don’t use inputs or outputs from ChatGPT Business, ChatGPT Enterprise, ChatGPT Edu, or our API" (the page goes on to say for model improvement).
- Kiro, [data protection](https://kiro.dev/docs/privacy-and-security/data-protection): "We may use certain content from Kiro Free Tier and Kiro individual subscribers for service improvement."; the uses include "to provide better responses to common questions, fix Kiro operational issues, for de-bugging, or for model training."; and "We do not use content from Kiro enterprise users for service improvement."
- The project's [security policy](../../security/policy.md#information-classification): Internal information is "Not published; shared only with the services that need it".

**Options:**

- **A: the four public repositories only; never the private ones.** What gets built: the policy's repository list, which `rl-cross-review` checks before any run (a run in another clone is refused). Cost: included; $0. Risk: unmerged public content reaches the provider before it is public; the private repository gets no second verifier. Work left: B, as a later brief once a provider has passed the provider evaluation's decisions 2 and 3, as answered, and the pilot has shown the reviews' value. Departure: none.
- **B: the public repositories and `russetleaf-llm-summarizer`; never `russetleaf-agent-state` or `russetleaf-onprem-jobs`.** What gets built: as A, with the private repository on the list. Cost: included; $0. Risk: Internal content of one repository at a supplier, under the provider evaluation's rules of no training, checked quarterly (its decision 2, B), and at most 30 days of retention (its decision 3, A), such as OpenAI's API, whose inputs are kept "for up to 30 days" (research section 2). Work left: the provider's configuration recorded, since the security policy's decision 1, answered A, sends Internal information only to a tool with a recorded configuration. Departure: none, once that configuration is recorded.
- **C: every repository, the agent-state repository included.** What gets built: no repository list. Cost: $0. Risk: session state and Internal information at a third party; a prompt injection or a provider's change of terms reaches the project's working notes, not only code. Work left: none. Departure: from the security policy's handling of Internal information ("Not published; shared only with the services that need it"), since the agent-state repository holds no code a verifier needs.

**What changed** when the brief was put on 2027-01-01: the AI provider evaluation procedure's decisions 2 (B, no training, checked quarterly) and 3 (A, 30 days of retention at most) and the security policy's decision 1 (A, Internal information goes only to a tool with a recorded configuration) are now answered, so the requirements this brief called pending exist, and B departs from nothing once a provider passes them. A was kept, to hold the pilot to content that becomes public on merge; B is the next brief after the pilot ([I1-252](../../phase-1-russetleaf-dev/improvements.md#the-list)).

### Recommendation: A, the four public repositories only

**Why:**

- OWASP LLM03 warns that "Unclear T&Cs and data privacy policies of the model operators lead to the application’s sensitive data being used", and that an operator can change its terms to require an opt-out: sending only content that becomes public on merge bounds the harm if a provider's terms or settings fail, since the provider evaluation's decisions 2 and 3, as answered, rest on those terms and settings.
- SA-9 and GV.SC-05 ask that providers meet the organization's requirements through their agreements: the provider evaluation now sets those requirements (pull request #1159), and A sends nothing the security policy classes Internal while the pilot tests whether a provider meets them.
- NIST AI 600-1 GV-6.1-007 asks for an inventory of "third-party entities with access to organizational content": A keeps that list to one provider and public content for the pilot.

**Why not the others:**

- **B, the public repositories and `russetleaf-llm-summarizer`:** it is the work left for later, a later brief once a provider has passed the evaluation's training and retention rules and the pilot has shown the value.
- **C, every repository:** it sends the agent-state repository's working notes, which hold no code to review, against the security policy's "shared only with the services that need it".

### Decision 5 of 12: the first provider for the pilot

**Replaced on 2027-01-01** by [the OpenAI terms decision](#the-openai-terms-decision), answered B: the OpenAI API with a project key and a hard spend limit (this decision's option A, with the limit's amount pending the operator); the answer below is kept as decided history.

Answered by the operator on 2027-01-01: C, separate Plus account in the keyring. (Category 4: money and a new supplier; category 1: a credential, since C changes decision 3's answer. The brief was put again twice; its final form follows, and the brief as first put is kept below it. It unblocks the test run, the provider evaluation of the Plus plan, the setup guide and the pilot.)

**The problem:** the pilot needs one provider to start with, under the provider evaluation's rules (pull request #1159): a different family from the Claude writer preferred (its decision 5, B); no training, checked quarterly, and at most 30 days of retention (its decisions 2, B, and 3, A); a closed model only as an [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception with the fallback order (its decision 4, B); and a figure per run with a hard stop within a $40 monthly ceiling (its decisions 6 and 1, both B). The operator asked what the monthly cost and plan would be, and pointed out that a flat plan costs less per token than paying as used; a flat plan is reached through a ChatGPT sign-in, not an API key, which changes decision 3's answer.

**The standard:**

- NIST CSF 2.0, GV.SC-06 ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)): "Planning and due diligence are performed to reduce risks before entering into formal supplier or other third-party" (relationships).
- NIST SP 800-53 Rev. 5, IA-5 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ia/ia-5/)), g: "Protecting authenticator content from unauthorized disclosure and modification;"
- OpenAI, [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode), under the heading "Use ChatGPT-managed auth in CI/CD (advanced)": "Use this path only if you specifically need to run as your Codex account." and "Do not use this workflow for public or open-source repositories." The page gives no reason.
- OpenAI, [auth](https://learn.chatgpt.com/docs/auth): "Codex caches login details locally in a plaintext file at `~/.codex/auth.json` or in your OS-specific credential store."; "For sign in with ChatGPT sessions, Codex refreshes tokens automatically during use before they expire, so active sessions usually continue without requiring another browser login."; "Don’t expose Codex execution in untrusted or public environments."; and "API keys are still the recommended default for automation."
- OpenAI, [usage and credits](https://help.openai.com/en/articles/12642688): "Activity in ChatGPT and Codex counts toward your usage allowance." and "You only pay for new credits when you confirm a purchase or use automatic reload."
- OpenAI, [Codex pricing](https://learn.chatgpt.com/docs/pricing): "Local messages and cloud chats share your plan’s usage allowance. Weekly limits may also apply."; for Plus, GPT-6.2 Sol is estimated at 17-180 local messages per five hours. The plan's credit table runs at 25 times the API's dollar figures for GPT-6.2 Sol, and no dollar-per-token price is published for the plan.
- OpenAI, ["How your data is used to improve model performance"](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance): "When you use Codex with a personal ChatGPT account, your ChatGPT model-training preference applies to your Codex conversations."
- Prices, read on 2027-01-01: OpenAI's API, `gpt-6.2-sol` $2.00 per 1M input tokens and $10.00 per 1M output tokens ([OpenAI API pricing](https://developers.openai.com/api/docs/pricing)); ChatGPT Plus "$20" a month ([ChatGPT pricing](https://chatgpt.com/pricing)).

**Options:**

- **A: the OpenAI API with a key and a $20 hard limit.** What gets built: one API key in the keyring (decision 3, A); the `codex` adapter and the HTTP adapter's `direct` engine against the same API. Cost: about 4 agent hours (in decision 1's estimate for D); usage-based at the API's prices, never more than the $20 limit. Risk: a new supplier; API inputs kept "for up to 30 days"; the cost per run is computed from tokens. Work left: a supplier register row; an [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception for the hosted model. Departure: none.
- **B: Codex on the operator's own ChatGPT Plus sign-in.** What gets built: the `codex` adapter on the operator's existing sign-in. Cost: about 2 agent hours; the plan's $20 a month. Risk: "Activity in ChatGPT and Codex counts toward your usage allowance.", so the verifier and the operator's own use spend one allowance and the meter cannot tell them apart; the training setting and the sign-in are those of the operator's own account. Work left: as A. Departure: from decision 3's answer A (a sign-in in place of a key).
- **C: Codex on a separate ChatGPT Plus account used only by `rl-cross-review`, in the keyring.**
    - The account has its own email.
    - `codex login` is run in the operator's own terminal, with the credential store set to the OS keyring.
    - "Improve the model for everyone" is turned off and checked quarterly.
    - No credits are bought and automatic reload is off, so the plan pauses at its limit.
    - One real `codex exec --json` run before the pilot confirms that `turn.completed` carries the token counts. If it does not, the pilot switches to A.
    - Cost: about 2 agent hours, plus about 20 minutes of the operator's time; $20 a month flat.
    - Risk: the allowance is an estimate, not a dollar figure, and what is left of it cannot be read; the sign-in refreshes itself until revoked; the HTTP adapter has no vendor to call in the pilot.
    - Departure: from decision 3's answer A, a sign-in in place of an API key, recorded as a controlled deviation: used only by `rl-cross-review`, kept in the keyring, a flat plan with no overage as the spend limit, and revocation by signing out.

**What changed** across the two times the brief was put again:

- The operator raised the plan's lower cost per token: the plan's credit table runs at 25 times the API's dollar figures for GPT-6.2 Sol, and no dollar-per-token price is published for the plan.
- The public-repositories warning is confined to CI/CD use of a ChatGPT sign-in; `rl-cross-review` runs only on the workstation (decision 2, A).
- The credential store can be the keyring.
- The per-run figure under a sign-in is undocumented, hence the test run.

### Recommendation: C, a separate ChatGPT account in the keyring, subject to a usage test

**Why:**

- OpenAI's "Do not use this workflow for public or open-source repositories" sits under "Use ChatGPT-managed auth in CI/CD", so a workstation run is not that workflow; C avoids the case the vendor warns against.
- IA-5 g asks that authenticator content be protected: C keeps the sign-in in the keyring, as decision 3 does for a key, and limits what a leak reaches to the verifier's own account.
- It gives the lower cost per token the operator asked for, at a flat $20 with no overage, and the test run ensures the provider evaluation's decision 6 per-run figure exists before the pilot relies on it.

**Why not the others:**

- **A, the API key:** no departure, and still the fallback if C's test fails, but fewer reviews for the same $20.
- **B, the operator's own sign-in:** exposes the operator's whole ChatGPT account and shares the operator's personal allowance, for the same $20 C spends on a separate account.

#### As first put

The brief as first put on 2027-01-01, kept as it was:

**The problem:** the pilot needs one provider to start with. The provider evaluation (pull request #1159) sets the rules it must meet, all answered there: a different family from the Claude writer preferred, with the fallback (its decision 5, B); no training, checked quarterly, and at most 30 days of retention (its decisions 2, B, and 3, A); a closed model only as an [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception with the fallback order of an open-weight adapter, then Claude marked with the model that answered, then review by hand (its decision 4, B); and a figure per run with a hard stop, within a $40 monthly ceiling (its decisions 6 and 1, both B). This decision picks, among candidates the research found, the one to put through that evaluation first.

**The standard:**

- NIST CSF 2.0, GV.SC-06 ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/)): "Planning and due diligence are performed to reduce risks before entering into formal supplier or other third-party" (relationships); GV.SC-07: "The risks posed by a supplier, their products and services, and other third parties are understood, recorded," (and prioritized, assessed, responded to and monitored over the relationship).
- NIST SP 800-53 Rev. 5, SR-6 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/)): "Assess and review the supply chain-related risks associated with suppliers or contractors" "and the system, system component, or system service they provide" "[Assignment: organization-defined frequency]."
- OWASP, [LLM03:2025](https://genai.owasp.org/llmrisk/llm032025-supply-chain/): "Regularly review and audit supplier Security and Access, ensuring no changes in their security posture or T&Cs."
- The vendors, as read by the research: OpenAI, "API keys are still the recommended default for automation." ([auth](https://learn.chatgpt.com/docs/auth)); Kiro's FAQ permits "automation in software development (ex: reviews during CI/CD)" through its own clients ([Kiro pricing](https://kiro.dev/pricing)).
- Prices, read on 2027-01-01: OpenAI's API, per 1M tokens at the standard tier, `gpt-6.2-sol` $2.00 input, $0.10 cached input and $10.00 output, and `gpt-5.3-codex` $1.75 input, $0.175 cached input and $14.00 output ([OpenAI API pricing](https://developers.openai.com/api/docs/pricing); `openai.com/api/pricing` now shows only the ChatGPT plans); ChatGPT Plus "$20" a month, with "Expanded access to Codex on desktop, web, and mobile." ([ChatGPT pricing](https://chatgpt.com/pricing)); Kiro Pro+ $40 a month for 2,000 credits, with add-on credits at "$0.04/credit" (the provider evaluation's Kiro example, from [Kiro pricing](https://kiro.dev/pricing)).
- Data terms, read on 2027-01-01: OpenAI, "By default, we don’t use inputs or outputs from ChatGPT Business, ChatGPT Enterprise, ChatGPT Edu, or our API" and "When you use our services for individuals (Free, Plus, Pro), we may use your content to train our models." ([OpenAI](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance)); Kiro, "We may use certain content from Kiro Free Tier and Kiro individual subscribers for service improvement.", with no general retention of individual subscribers' content found ([Kiro data protection](https://kiro.dev/docs/privacy-and-security/data-protection)).

**Options:**

- **A: OpenAI with an API key, through the `codex` adapter and the HTTP adapter.** What gets built: one API key (decision 3); the `codex` adapter with `--output-schema`, and the HTTP adapter's `direct` engine against the same API, so the policy's switch between the two adapters is exercised on one supplier. Cost: about 4 agent hours for the two adapters (in decision 1's estimate for D); money usage-based at the prices above (such as $2.00 per 1M input tokens and $10.00 per 1M output tokens on `gpt-6.2-sol`), never more than decision 8's share, since the cost per run is measured only in the pilot's first week. Risk: a new supplier; API inputs kept "for up to 30 days"; no dollar figure per run, so the cost is computed from tokens. Work left: a supplier register row; an [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception for the hosted model (the Codex CLI itself is Apache-2.0). Departure: none.
- **B: Kiro on an individual plan, through the `kiro` adapter.** What gets built: the Kiro adapter in text mode; the opt-out set and checked before every run. Cost: about 2 agent hours for the adapter, plus decision 11's confinement; $40 a month for Pro+ (2,000 credits), with add-on credits at $0.04 each up to the share. Risk: content may be used for training unless opted out, and whether an API-key run honors the opt-out was not documented (the Kiro proposal); general retention not found, so it departs the provider evaluation's decision 3, answered A; the answer has no schema; no record of the model that answered is documented, so every run is `unconfirmed-model` until the build finds one; the reading tools reach outside the clone (decision 11); the HTTP adapter goes untested in the pilot. Work left: an [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) exception (a proprietary CLI). Departure: from the provider evaluation's decision 3, answered A (retention not found); none on training if the opt-out test passes.
- **C: Codex with a ChatGPT Plus sign-in.** What gets built: the `codex` adapter on a plan sign-in. Cost: about 2 agent hours; $20 a month, fixed. Risk: "we may use your content to train our models" unless opted out, so it meets the provider evaluation's decision 2, answered B, only through that setting, checked quarterly; the plan's allowance is shared with the operator's interactive use and its weekly limits, and whether `codex exec` counts the same is not stated, so the meter cannot read the allowance; a sign-in in place of a key changes decision 3's answer; the page warns against ChatGPT-managed sign-in for public repositories (research, section 2); the HTTP adapter goes untested. Work left: as A. Departure: none.

**What changed:** the provider evaluation's decisions 1 to 6 are answered (1, 2, 4, 5 and 6 B; 3 A), so the options now name the answered rules rather than their options; Kiro's missing retention is a departure from decision 3 as answered. The recommendation is unchanged.

**Recommendation as first put: A, OpenAI with an API key**

**Why:**

- OpenAI's data page says "By default, we don’t use inputs or outputs from ... our API" for training: A meets the provider evaluation's decision 2, answered B, by default, where Kiro's individual plan and ChatGPT Plus meet it only through an opt-out setting the quarterly check must find still set, and A's "up to 30 days" meets its decision 3, answered A, where Kiro's retention was not found at all.
- GV.SC-06 asks for "Planning and due diligence ... before entering into formal supplier" relationships: A's per-token prices are published, so the pilot's cost follows from its measured tokens, and decision 8's share bounds it from the first run.
- The stated fact that A is the only option that exercises both adapter kinds (the `codex` adapter and the HTTP adapter's `direct` engine) on one supplier in one month, so the policy's switch between them is tested in the pilot, with tokens per run readable for the meter (the provider evaluation's decision 6).

**Why not the others:**

- **B, Kiro on an individual plan:** its training rule rests on a setting, its retention was not found, its runs cannot confirm the model that answered, and its reading tools reach outside the clone until decision 11 is answered; it stays available as a later month.
- **C, Codex with ChatGPT Plus:** it trains unless opted out, and its allowance is shared with interactive use, so the meter cannot read what the verifier spent.

### Decision 6 of 12: what `rl-cross-review`'s HTTP adapter calls, and when it is built

Answered by the operator on 2027-01-01: A, local open-weight model on the workstation. (Category 4: a new tool, chosen through the provider procedure; category 5: scope. It unblocks the HTTP adapter and the fallback test, about 3 agent hours, plus about 1 for the evaluation of the server and the model.) The brief was put again in a new form with no link to Phase 2, on the operator's instruction of 2027-01-01 that `rl-cross-review` is separate from Phase 2; the final form follows, and the brief as first put is kept below it.

**The problem:** decision 1's answer D built the project's own engine on an HTTP adapter, with one configurable OpenAI-compatible URL of `rl-cross-review`'s own. Decision 5's answer C puts the pilot on the `codex` adapter, so the HTTP adapter has no provider. The provider evaluation's decision 4, answered B (pull request #1159), puts an open-weight model first in the fallback order, and only the HTTP adapter can reach it.

**The standard:**

- NIST AI 600-1 ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)), GV-6.2-006: "Establish policies and procedures to test and manage risks related to rollover and fallback technologies for GAI systems, acknowledging that rollover and fallback may include manual processing."
- NIST AI 600-1 (same PDF), GV-6.2-001: "Document GAI risks associated with system value chain to identify over-reliance on third-party data and to identify fallbacks."
- NIST SP 800-53 Rev. 5, SR-6 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/)): "Assess and review the supply chain-related risks associated with suppliers or contractors".
- No industry standard sets when an adapter with no provider should be built.

**Options:**

- **A: build the adapter now with a local open-weight model as its first provider.** What gets built: the HTTP adapter with its base URL in `rl-cross-review`'s own policy, and one local open-weight model server used only by `rl-cross-review`, started for the fallback test and when Codex is down; the server and the model are chosen through the provider procedure like any provider. Cost: about 3 agent hours, plus about 1 for the evaluation; $0; a few GB of disk. Risk: a small local model's reviews are weak, a stopgap rung marked with the model that answered; one more program on the workstation. Work left: nothing; a larger model or another vendor later is a URL change. Departure: none.
- **B: a mock server only.** What gets built: the adapter, tested against a mock server. Cost: about 2 agent hours. Risk: the open-weight rung is missing until a model is chosen. Work left: choosing the model through the procedure. Departure: from the provider evaluation's decision 4 order until a model is chosen.
- **C: no adapter until a provider needs it.** What gets built: nothing now. Cost: about 3 fewer agent hours. Risk: decision 1's engine not built, and the open-weight rung missing. Work left: the adapter, when a second provider is chosen. Departure: from the provider evaluation's decision 4 order.

**What changed:** Phase 2 is removed from this decision on the operator's instruction of 2027-01-01 that `rl-cross-review` is separate from Phase 2; the first form asked how the adapter reaches a vendor before a Phase 2 gateway exists.

### Recommendation: A, the HTTP adapter with a local open-weight model

**Why:**

- GV-6.2-006 asks for procedures "to test and manage risks related to rollover and fallback technologies"; A is the only option that builds and tests the provider evaluation's decision 4 first fallback rung.
- SR-6 asks that supply chain risks be assessed; A's local server and model go through the provider procedure like any provider.
- It keeps `rl-cross-review`'s one endpoint under its own control, so a larger self-hosted model or another vendor later is a URL change, not a rebuild.

**Why not the others:**

- **B, a mock only:** saves about an hour but departs from the provider evaluation's decision 4 order until a model is chosen.
- **C, no adapter:** departs from the same order and leaves decision 1's engine not built.

#### As first put

The brief as first put on 2027-01-01, titled "how the HTTP adapter reaches a provider before Phase 2's LiteLLM exists", kept as it was:

Pending the operator (category 1: a component that would hold the provider's key, whose releases were compromised twice in 2026; category 5: it moves part of Phase 2 step 2.2's intake earlier). Estimate: the operator's 5 minutes; unblocks the HTTP adapter (about 2 agent hours).

**The problem:** the design's single HTTP URL is meant to be LiteLLM, which fronts every vendor and self-hosted model and enforces per-key budgets. LiteLLM is a Phase 2 cluster component, not yet running, and its intake is pending the operator in the supplier register after its compromised releases. Under decision 1's answer D no PR-Agent engine is built, so the LiteLLM library does not reach the workstation with it; it would if [I1-251](../../phase-1-russetleaf-dev/improvements.md#the-list) adds PR-Agent, which reaches providers through LiteLLM as a Python library (an inference from PR-Agent's page, "PR-Agent supports LiteLLM's native model providers").

**The standard:**

- NIST SP 800-53 Rev. 5, SR-6 ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-6/)): "Assess and review the supply chain-related risks associated with suppliers or contractors" (and the component they provide, at a defined frequency); its discussion begins "An assessment and review of supplier risk includes security and supply chain risk management processes,".
- NIST AI 600-1 ([PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)), risk 12: "Value Chain and Component Integration: Non-transparent or untraceable integration of upstream third-party components, including data that has been improperly obtained or not processed and cleaned due to increased automation from GAI; improper supplier vetting across the AI lifecycle; or other issues that diminish transparency or accountability for downstream users."
- LiteLLM, [key budgets](https://docs.litellm.ai/docs/proxy/key_budgets): `max_budget` is the "Cap in USD on the key's spend. `null` removes it."; `budget_duration` is "How often the key's `spend` resets, such as `1mo`. `null` stops resets."
- The project: the [supplier register](../../security/suppliers.md)'s LiteLLM row ("How it is taken in is pending the operator", Phase 2 step 2.2).

**Options:**

- **A: direct to the vendor's OpenAI-compatible endpoint for the pilot; LiteLLM when step 2.2 delivers it.** What gets built: the HTTP adapter with a base URL in the policy (the vendor's API now, the cluster's LiteLLM later), with the `direct` engine only (decision 1, D). Cost: included; $0. Risk: no gateway-side cap, so the ledger's stop and the provider's own limit (decision 3) carry the budget alone. Work left: switch the URL at step 2.2. Departure: none.
- **B: run the LiteLLM proxy on the workstation now.** What gets built: the proxy in a container pinned by digest, with its Postgres database for virtual keys and budgets; one virtual key with `max_budget` and `budget_duration`. Cost: about 4 more agent hours; $0. Risk: brings forward the intake the supplier register leaves pending, onto the machine that holds every key; one more service to update. Work left: moving to the cluster at step 2.2. Departure: from the Phase 2 plan's order (step 2.2), needing an Update there.
- **C: no HTTP adapter until step 2.2; the `codex` adapter only.** What gets built: the `codex` adapter alone. Cost: about 2 fewer agent hours. Risk: the `direct` engine and the open-weight fallback test wait for Phase 2. Work left: the HTTP adapter at step 2.2. Departure: none.

**Recommendation as first put: A, direct to the vendor until step 2.2**

**Why:**

- SR-6 asks that "the supply chain-related risks associated with suppliers" be assessed, and AI 600-1's risk 12 names "improper supplier vetting": A keeps the LiteLLM proxy, which would hold keys, behind the intake decision the supplier register already has pending.
- The stated fact that the adapter takes one OpenAI-compatible base URL keeps the move to LiteLLM at step 2.2 a one-line change, and the same URL reaches the local llama.cpp fallback.
- LiteLLM's `max_budget` would add a gateway-side cap; until then decision 3's provider-side limit and decision 8's stop carry the budget, as the FinOps quote under decision 8 asks.

**Why not the others:**

- **B, the LiteLLM proxy on the workstation now:** it brings forward an intake the supplier register leaves pending, onto the machine that holds every key; its cap is the right answer at step 2.2.
- **C, no HTTP adapter until step 2.2:** it leaves decision 1's `direct` engine and the open-weight fallback the provider evaluation's decision 4 asks for untested until Phase 2.

### Decision 7 of 12: the scope policy's default tier

Answered by the operator on 2027-01-01: A, `standard`, to finish the project quickly, with a higher plan tier bought this month if the allowance proves too small. (Category 4: money; category 5: scope. It unblocks the policy file.) The brief was put again after decision 5's answer; its final form follows, and the brief as first put is kept below it.

**The problem:** the tier decides which changes are reviewed (the table under Approach). On December's volume, measured by the provider evaluation's projection method (pull request #1159), `small` is 277 runs a month (about 9 a day), `standard` 1,074 (about 35 a day) and `full` 1,156 (about 37 a day). Decision 5's answer C replaced the $40 API ceiling with a flat $20 plan, so extra runs cost nothing until the allowance runs out; then the plan pauses, and reviews are skipped until it resets.

**The standard:**

- NIST SP 800-218, PW.7.1 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)): "Determine whether code review (a person looks directly at the code to find issues) and/or code analysis (tools are used to find issues in code, either in a fully automated way or in conjunction with a person) should be used, as defined by the organization."; its first example: "Follow the organization’s policies or guidelines for when code review should be performed and how it should be conducted."
- NIST SP 800-218, PW.7.2 (same PDF): "Perform the code review and/or code analysis based on the organization’s secure coding standards, and record and triage all discovered issues and recommended remediations in the development team’s workflow or issue tracking system."
- OpenAI, [Codex pricing](https://learn.chatgpt.com/docs/pricing): for Plus, GPT-6.2 Sol is estimated at 17-180 local messages per five hours, and "Local messages and cloud chats share your plan’s usage allowance. Weekly limits may also apply." The weekly limit is not published.

**Options** (no cost beyond the $20 in each):

- **A: `standard`: production changes, code, specs and procedures; documentation prose skipped.** Cost: included in the build; $0 beyond the plan. Risk: about 35 runs a day fits the five-hour estimate even at its low end if spread across the day, but the unpublished weekly limit could pause the plan late in the week. Work left: none. Departure: none.
- **B: `small` for the pilot's first week, then a widening brief with the allowance measured.** Cost: included in the build; $0 beyond the plan. Risk: specs, procedures and decision briefs get no second verifier in the first week (they keep the Claude `rl-agent-verifier` and `rl-agent-reviewer` agents and the checks). Work left: the widening brief after the first week. Departure: none.
- **C: `full`: every change.** Cost: included in the build; $0 beyond the plan. Risk: as A, plus 82 more runs of documentation prose. Work left: none. Departure: none.

**What changed:** decision 5 was answered C, so the allowance decides the tier, not the cost per run.

### Recommendation: B, `small` for one week, then widen on measured use

**Why:**

- PW.7.1 leaves the choice of review "as defined by the organization", and its example says to follow "the organization’s policies or guidelines for when code review should be performed": the tier is that policy, and it can start narrow and widen on evidence.
- The stated fact that OpenAI does not publish the weekly limit: one week at `small` shows a run's use of the allowance before `standard` is trusted.
- PW.7.2 asks that discovered issues be recorded and triaged: the first week's recorded runs give the widening brief real figures.

**Why not the others:**

- **A, `standard`:** it likely fits, but the unpublished weekly limit could pause production reviews in the first week.
- **C, `full`:** A's risk, plus documentation prose that the style checks cover.

#### As first put

The brief as first put on 2027-01-01, kept as it was:

Pending the operator (category 4: money; category 5: scope). Estimate: the operator's 5 minutes; unblocks the policy file.

**The problem:** the tier decides which changes are reviewed (the table under Approach). The provider evaluation's projection method (pull request #1159) measures December 2026 across `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress` with `tools/ai_provider_volume.py`, which classes each squash-merged pull request on `main` by this spec's classifier, with the merge gate's own matcher (`tools/check_merge_gate.py`) on each repository's `.github/merge-gate-paths.txt`:

| Tier | Runs a month (December) | Median lines | p90 lines | Most a run may cost on average at $40 a month |
|---|---|---|---|---|
| `small` | 277 | 71 | 618 | $0.144 |
| `standard` | 1,074 | 31.5 | 261 | $0.037 |
| `full` | 1,156 | 28 | 245 | $0.035 |

The last column is the provider evaluation's ceiling (its decision 1, answered B, $40 a month) divided by the tier's runs, with decision 8's share the whole ceiling; the stop comes at 90% of the share, so a little less in practice. The method's caveats: the clones could not be fetched on 2027-01-01, so any merge of 2026-12-31 is missing until a rerun with `--fetch`; the production count is a lower bound, since a filled **Change** section is not in the Git history; and all 630 spec pull requests are in `russetleaf-docs`, where a change that records a decision also edits the phase plan's decision log, which is classed as a spec (how many are specs for that reason alone was not measured). The cost per run is unmeasured until the pilot's first week.

**The standard:**

- NIST SP 800-218, PW.7.1 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)): "Determine whether code review (a person looks directly at the code to find issues) and/or code analysis (tools are used to find issues in code, either in a fully automated way or in conjunction with a person) should be used, as defined by the organization."; its first example: "Follow the organization’s policies or guidelines for when code review should be performed and how it should be conducted."
- NIST SP 800-218, PW.7.2 (same PDF): "Perform the code review and/or code analysis based on the organization’s secure coding standards, and record and triage all discovered issues and recommended remediations in the development team’s workflow or issue tracking system."

**Options:**

- **A: `standard`: production changes, code, specs and procedures; documentation prose skipped.** Cost: included in the build; 1,074 runs a month on December's volume, $0.037 a run on average at $40. Risk: if a run costs more than that, the share is spent before the month ends, and the stop then skips production changes too; 630 of the runs are spec pull requests, many of them decision-log edits; prose-only documentation changes get no second verifier (they keep Vale, the style and link checks, and the reviewer). Work left: none. Departure: none.
- **B: `small`: production changes only, for the pilot.** Cost: included in the build; 277 runs a month on December's volume, $0.144 a run on average at $40. Risk: specs, procedures and decision briefs, which carry the quoted standards and the operator's decisions, get no second verifier (they keep the Claude `rl-agent-verifier` and `rl-agent-reviewer` agents and the checks). Work left: a brief to widen to `standard` once the pilot's first week has measured the cost per run (the provider evaluation's `F`, `t` and `O`) and 1,074 runs fit the share; the change of tier is a production change of `policy.toml` that the operator approves. Departure: none.
- **C: `full`: every change.** Cost: included in the build; 1,156 runs a month on December's volume, $0.035 a run on average at $40, only 82 runs more than A (documentation prose, median 4 lines). Risk: as A, the share spent before the month ends and production changes skipped after it. Work left: none. Departure: none.

**What changed:** this brief first cited counts by file type (135, 391 and 753 of 1,144 pull requests), which mapped onto the tiers only roughly. Measured by the classifier itself, `standard` is 1,074 runs, 93% of `full`, so it no longer saves what it was meant to save, and at $40 it leaves under four cents a run. The recommendation moved from A (`standard`) to B (`small`).

**Recommendation as first put: B, `small`, widened by a brief once the cost per run is measured**

**Why:**

- PW.7.1 leaves the choice of review "as defined by the organization", and its example says to follow "the organization’s policies or guidelines for when code review should be performed": the tier is that policy, and it can start narrow and widen on evidence.
- The measured volume: at $40 a month, `standard` leaves $0.037 a run on average against $0.144 at `small`, and the cost per run is unknown until the pilot measures it. Under `standard`, a higher cost spends the share before the month ends, and the stop then skips the production changes the merge gate holds for the operator's approval; `small` keeps those reviewed all month.
- PW.7.2 asks that discovered issues be recorded and triaged: starting at `small` gives the pilot measured per-run figures, so the brief to widen to `standard` rests on evidence rather than a projection.

**Why not the others:**

- **A, `standard`:** at 93% of `full`'s volume it no longer saves what it was meant to save, and its 630 spec runs, many of them decision-log edits, can spend the share before late-month production changes are reviewed; the value of reviewing specs stays within reach through the widening brief.
- **C, `full`:** it carries A's risk for 82 more runs of documentation prose that Vale, the style and link checks and the reviewer already cover.

### Decision 8 of 12: what happens when `rl-cross-review`'s allowance runs out, and how the operator is told

Answered by the operator on 2027-01-01: B, record, notify and flag skipped production reviews. (Category 4: money; category 5: scope. It unblocks the meter, the notice, the flag and the rerun queue, about 3 agent hours.) The brief was put again after decisions 5 and 7 were answered; its final form follows, and the brief as first put, titled "the verifier's share of the AI supplier ceiling, and how its stop works", is kept below it.

**The problem:** decision 5's answer C is a flat $20 plan that pauses at its limit, and decision 7's answer A reviews about 35 changes a day. Codex publishes no remaining allowance, so there is no dollar meter. When the plan pauses, reviews are skipped, production ones included, and the operator merges production changes through the merge gate.

**The standard:**

- NIST SP 800-218, PW.7.2 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)): "Perform the code review and/or code analysis based on the organization’s secure coding standards, and record and triage all discovered issues and recommended remediations in the development team’s workflow or issue tracking system."
- OpenAI, [usage and credits](https://help.openai.com/en/articles/12642688): "If you continue using Codex after reaching a limit, Codex can automatically use credits you already have. You only pay for new credits when you confirm a purchase or use automatic reload."
- OpenAI, [Codex pricing](https://learn.chatgpt.com/docs/pricing): "Local messages and cloud chats share your plan’s usage allowance. Weekly limits may also apply."
- The project: `CLAUDE.md`, a stop "when a window's reading calls for the stop (never a projection)"; this spec, under What `rl-cross-review` never does: it "never counts toward the merge gate".

**Options:**

- **A: record and notify only.** What gets built: the ledger counts runs per five-hour window and per week, and records a run refused for a usage limit as `skipped-by-budget`; the first refusal in a window writes a notice to `open-items.md`: paused, when it resets, and a higher tier as the operator's option. Cost: about 2 agent hours; $0. Risk: a production change merged during a pause goes unreviewed, and is seen only in the ledger or the notice. Work left: none. Departure: none.
- **B: A, plus a flag.** What gets built: as A, and the batched merge hand-off in `open-items.md` marks each production pull request "not reviewed by rl-cross-review (paused)"; when the window resets, `rl-cross-review` reruns those reviews first. Cost: about 3 agent hours; $0. Risk: the operator may approve before the rerun; it is a flag, not a hold. Work left: none. Departure: none.
- **C: hold the operator's approval of a production change until it is reviewed.** What gets built: a hold on the approval until a review exists. Cost: about 4 agent hours; $0. Risk: an outage or a pause stops production merges. Work left: none. Departure: from this spec's "never counts toward the merge gate" and from `AGENTS.md`'s "evidence, never an approval".

**What changed:** the $40 ceiling gave way to a flat plan whose allowance cannot be read, so the old share options (a notice at 80%, a stop at 90%) no longer apply; the LiteLLM quote is dropped.

### Recommendation: B, record, notify and flag skipped production reviews

**Why:**

- PW.7.2 asks to "record and triage all discovered issues" in the team's workflow: B records every skip and puts the skipped production review in front of the operator at approval.
- `CLAUDE.md` stops on "a window's reading ... (never a projection)": B reacts to an actual refusal, a reading, not a projection of the allowance.
- The result stays evidence, never a gate, as this spec and `AGENTS.md` require, and the rerun-first rule closes the gap once the window resets.

**Why not the others:**

- **A, record and notify only:** the operator would learn of an unreviewed production change from a notice, not at approval.
- **C, hold the approval:** delivery would wait on OpenAI's availability, and it departs from the evidence rule.

#### As first put

The brief as first put on 2027-01-01, kept as it was:

Pending the operator (category 4: money). Estimate: the operator's 5 minutes; unblocks the meter and the stop.

**The problem:** the provider evaluation's decision 1 (pull request #1159) sets one monthly ceiling for every AI supplier the project adds, answered B there: $40 a month with a hard stop, the figure the operator accepted for the set-aside Kiro pilot; the amount is that decision's, not this one's. The existing Claude plan, which the writer and the Claude `rl-agent-verifier` and `rl-agent-reviewer` agents use, is outside that ceiling in every one of its options, so the share meters only what `rl-cross-review` spends through the providers it calls, fallback runs included. Usage-based providers have no plan ceiling, so `rl-cross-review` needs its own share of that ceiling to meter against, and a stop that holds whatever the amount. The cost per review is unmeasured until the pilot's first week. The stop mechanics are the same in every option: a notice in `open-items.md` at 80% of the share, new runs refused at 90% on the ledger's reading, and only the operator raises the share.

**The standard:**

- FinOps Foundation, FinOps Framework, [Budgeting capability](https://www.finops.org/framework/capabilities/budgeting/): "Live execution thresholds are enforced against the budget; spend approaching a budget line triggers a defined response" "such as an alert, approval gate, or throttle, before the overage happens."; and "Being unfavorable to budget requires action as soon as it is detected."
- LiteLLM, [key budgets](https://docs.litellm.ai/docs/proxy/key_budgets): "Once `spend` reaches `max_budget`, the key's requests fail until the budget resets or someone raises it".
- The project: `CLAUDE.md`, a stop "when a window's reading calls for the stop (never a projection)"; the recurring costs rule in `AGENTS.md` (the design's cost table and the overview's monthly total change with the decision).
- No industry standard found that sets an amount; sources searched: the FinOps Framework's Budgeting capability, NIST SP 800-53 Rev. 5 (SA-9), NIST CSF 2.0 GV.SC. The amount of the ceiling is the provider evaluation's decision 1.

**Options:**

- **A: the whole ceiling while `rl-cross-review` is the only AI supplier added under it.** What gets built: the meter against the ceiling's amount, the `Pace:` segment, the notice at 80%, the stop at 90%, and the provider-side limit set to the same amount where the provider allows one; the brief that adds a second supplier under the ceiling splits it. Cost: included in the build (about 3 agent hours); at most the ceiling a month ($40, about $480 a year, under the provider evaluation's decision 1, answered B). Risk: reviews stop near the month's end if usage runs high; the ledger's computed cost can differ from the bill (reconciled monthly). Work left: the split, when a second supplier is added. Departure: none.
- **B: half of the ceiling, the rest held for other AI suppliers.** What gets built: as A, against half the amount. Cost: as A; at most half the ceiling a month ($20 at a $40 ceiling). Risk: the pilot may stop before it has enough runs to weigh the `direct` engine's findings against the Claude reviewer's, while the held half has no supplier to use it. Work left: as A. Departure: none.
- **C: no share of its own; the stop at the ceiling's total across every AI supplier.** What gets built: a meter that sums every supplier's spend, which needs each other supplier's usage read by a program. Cost: about 2 more agent hours; at most the ceiling a month. Risk: one supplier's use stops another's without a decision; a supplier whose use cannot be read makes the total unknown. Work left: the readers for each supplier. Departure: none.

**What changed:** the provider evaluation's decision 1 recommended $40 a month, where it first recommended $20, so the amounts in options A and B above doubled; it is now answered B, $40 with a hard stop. The recommendation is unchanged.

**Recommendation as first put: A, the whole ceiling while `rl-cross-review` is the only supplier under it**

**Why:**

- The FinOps Budgeting capability asks that "spend approaching a budget line triggers a defined response" such as "an alert, approval gate, or throttle, before the overage happens": the 80% notice is the alert, the operator's raise is the approval gate, and the stop at 90% of a reading is the throttle, with room for the delay between a run and its reading.
- "Being unfavorable to budget requires action as soon as it is detected.": the stop acts on the ledger's reading before each run, never on a projection, as `CLAUDE.md` does for Claude's usage.
- No industry standard sets an amount, so the amount stays where the provider evaluation's decision 1 puts it, and A spends no part of it on a split that has no second supplier yet.

**Why not the others:**

- **B, half of the ceiling:** it holds money for suppliers that do not exist while the pilot may run out of runs.
- **C, the ceiling's total across suppliers:** it lets one supplier's use stop another's without a decision, and needs a usage reader for every supplier.

### Decision 9 of 12: whether the verifier's findings are published

Answered by the operator on 2027-01-01: A, local only. (Category 1: what is published. It unblocks the output path; no SARIF converter is built.)

**The problem:** findings can stay local (the ledger, the agents' reports, `open-items.md`), be posted as a comment on the pull request, or be uploaded as SARIF to code scanning. Four repositories are public, so a comment is public at once. A finding may describe a security weakness before it is fixed, or be wrong; the pilot exists to measure how often.

**The standard:**

- NIST SP 800-218, PW.7.2 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf)): "record and triage all discovered issues and recommended remediations in the development team’s workflow or issue tracking system."
- GitHub, [uploading a SARIF file](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/uploading-a-sarif-file-to-github): "You can upload SARIF files generated outside GitHub and see code scanning alerts from third-party tools in your repository."; "For private and internal repositories, code scanning is available when GitHub Code Security features are enabled for the repository." The page read does not say who can see the alerts on a public repository; that is checked before C is built.
- The project's [security policy](../../security/policy.md#information-classification): Public content is "Reviewed before publishing; free of anything internal or secret".

**Options:**

- **A: local only.** What gets built: the findings JSON in `~/.local/state/russetleaf/verify/`, each agent's report in `russetleaf-agent-state` naming the run, and disputed findings in `open-items.md` and briefs (PW.7.2's workflow). Cost: included; $0. Risk: the operator's own pull requests show no findings on GitHub; nothing public to point to. Work left: B or C after the pilot's tally. Departure: none.
- **B: a comment on the pull request, with security findings held back until fixed.** What gets built: `rl-agent-gh pr comment` with the non-security findings; security findings local, as in A. Cost: about 1 agent hour; $0. Risk: unreviewed model output published on public repositories, against the policy's "Reviewed before publishing"; the line between security and other findings is the model's own category. Work left: none. Departure: from the security policy's review before publishing, unless the operator reviews each comment.
- **C: SARIF to code scanning.** What gets built: the converter, and the upload, which needs `upload-sarif` in a workflow (decision 2's B, which the operator did not choose) or the REST upload with a token holding code scanning write. Cost: about 3 agent hours, plus a new App permission; $0 on public repositories. Risk: as B, with alerts persisting in the Security tab; a new permission (category 1). Work left: none. Departure: as B.

**What changed:** decision 2, answered A, rules out C's workflow path, leaving only a new App permission for C; decision 8, answered B, already puts skipped production reviews in `open-items.md`, which fits A. The recommendation is unchanged.

### Recommendation: A, local only

**Why:**

- PW.7.2 asks to "record and triage all discovered issues and recommended remediations in the development team’s workflow or issue tracking system": `open-items.md`, the agents' reports and the briefs are that workflow.
- The security policy says Public content is "Reviewed before publishing; free of anything internal or secret": an automatic comment or alert on a public repository is published unreviewed.
- The stated fact that the pilot exists to measure how often findings are wrong: its tally is the evidence for revisiting B or C.

**Why not the others:**

- **B, a comment on the pull request:** it publishes unreviewed model output, and the line between security and other findings is the model's own category.
- **C, SARIF to code scanning:** it publishes as B does, keeps the alerts in the Security tab, and needs a new App permission or an Actions workflow.

### Decision 10 of 12: the naming rule for installed workstation commands and their keyring items

Answered by the operator on 2027-01-01: A, commands `rl-<purpose>`. (The naming standard had no rule for these; `AGENTS.md`: "where it has no rule, propose one and ask the operator". The rule is added to the [naming standard](../../standards/naming.md#the-workstation)'s "The workstation" section; it unblocks the installer's names.)

**The problem:** `rl-agent-push` and `rl-agent-gh` are installed commands, and `GitHub russetleaf-agent-push - app private key` is a keyring item, but the [naming standard](../../standards/naming.md#the-workstation) states no rule for either. This spec needs a command name and a keyring item for each provider's key.

**The standard:** No industry standard found; sources searched: the project's [naming standard](../../standards/naming.md) and [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md), and the [agent push credential spec](agent-push-credential.md) and [agent merge gate spec](agent-merge-gate.md), which name `rl-agent-push`, `rl-agent-gh` and the keyring item without a rule. The naming standard's own general rule, in full: "a name's scope follows the project code, `rl-<scope>-<purpose>[-<detail>]`, as in [ADR 1041](../../phase-1-russetleaf-dev/adr/1041-naming-convention.md)'s `rl-onprem-cp01`. The scope is a site code for anything that belongs to one site, even while only one site exists and even inside a container that belongs to that site; names for things that serve the whole organization carry no site." Its workstation section already names systemd user units `rl-<purpose>.service` and second user accounts `rl-<role>`, with no scope.

**Options:**

- **A: commands `rl-<purpose>`; keyring items `<service> <name> - <what it holds>`.** What gets built: a rule in the naming standard's "The workstation" section covering `rl-agent-push`, `rl-agent-gh` and `rl-cross-review`, and the keyring items `OpenAI rl-cross-review - api key` (or the chosen provider's name), following the existing item. Cost: about 0.5 agent hours; $0. Risk: none found. Work left: none. Departure: none.
- **B: commands `rl-workstation-<purpose>`, with the scope the general rule asks for.** What gets built: the rule, and the two existing commands renamed (`rl-workstation-agent-push`, `rl-workstation-agent-gh`), with their installer, guard hook rules, documents and tests. Cost: about 3 agent hours; $0. Risk: renaming two commands the hooks and rulesets' documents name. Work left: none. Departure: none.

**What changed** since the brief was written: decision 5 was answered C on 2027-01-01, so the pilot's credential is a Codex sign-in whose keyring entry Codex itself names, not an item the project names; the item rule in option A applies to the API key only if the pilot switches to decision 5's A, and to later items. The command rule is unchanged, and so is the recommendation.

### Recommendation: A, commands `rl-<purpose>`

**Why:**

- The naming standard's rule says the scope "is a site code for anything that belongs to one site" and that "names for things that serve the whole organization carry no site": an installed workstation command belongs to no site and serves the whole organization, so `<scope>` has nothing to hold and is dropped, as in `rl-<purpose>`.
- The same standard's workstation section already names systemd user units `rl-<purpose>.service` and second accounts `rl-<role>` with no scope, so A extends a rule the standard already applies on the workstation.
- The stated fact that `rl-agent-push` and `rl-agent-gh` already follow A, so the rule records them rather than changing them.

**Why not the others:**

- **B, `rl-workstation-<purpose>`:** "workstation" is not a site code in the standard, and B renames two working controls that hooks and documents name, for no security or operational gain.

### Decision 11 of 12: how far the Kiro adapter's reading tools may reach

Answered by the operator on 2027-01-01: A, confinement that sees only the clone. (Category 1: a trust boundary, and what is sent to a third party. It unblocks the Kiro adapter, about 2 agent hours for the confinement, needed only if a Kiro month is chosen.)

**The problem:** the Kiro adapter runs `kiro-cli` headless with only reading tools trusted. Kiro's page says "A trusted tool runs on any path it would ask about, outside the workspace too.", so a trusted `read_file` can read any file the agents' Unix user can, such as the files of the GNOME keyring, `~/.aws` and the SSH configuration. The diff is untrusted: a prompt injection in it could ask the model to read such a file and send its content to Kiro, inside a request the provider keeps. `--sandbox` is "Require the local command sandbox and exit if protection cannot start"; the page does not say that it limits the reading tools' paths.

**The standard:**

- OWASP, [LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/): "Indirect prompt injections occur when an LLM accepts input from external sources, such as websites or files."; "Restrict the model’s access privileges to the minimum necessary for its intended operations."
- NIST SP 800-53 Rev. 5, AC-6 Least Privilege ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-6/)): "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users)" (the control goes on: that are necessary to accomplish assigned tasks).
- Kiro, [headless mode](https://kiro.dev/docs/cli/headless): "A trusted tool runs on any path it would ask about, outside the workspace too."; `--trust-tools` takes "a comma-separated list of tool IDs"; `--sandbox`, "Require the local command sandbox and exit if protection cannot start" (the page's flags table).
- Comparable production systems: `codex exec` documents "By default, `codex exec` runs in a read-only sandbox." ([non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)), a limit on writes; which paths its reads reach was not found either, and the build checks it for the `codex` adapter.

**Options:**

- **A: run `kiro-cli` inside a confinement that sees only the clone.** What gets built: the adapter starts `kiro-cli` with `bubblewrap` (or a rootless container), a new empty home directory, the clone mounted read-only, the Kiro key passed in its environment alone, and no other part of the operator's home; a test that a read of a file outside the clone fails. Cost: about 2 agent hours; $0. Risk: Kiro may need files the confinement hides (its own settings and login), found in the build. Work left: a supplier register note that the confinement is a project control, not Kiro's. Departure: none.
- **B: accept the reach, with read-only tools and `--sandbox`, as a controlled deviation.** What gets built: the adapter as written, recorded as a controlled deviation (the requirement: Kiro's reading tools; its only use: `rl-cross-review`; its controls: read-only tools, `--sandbox`, `gitleaks` on the diff). Cost: none beyond the adapter; $0. Risk: a prompt injection can send any file the user can read to Kiro, credential caches included; `gitleaks` scans the diff, not what the model reads. Work left: A, if a leak is suspected. Departure: from AC-6 and LLM01's least privilege.
- **C: no Kiro adapter until Kiro documents a path limit for reading tools.** What gets built: nothing for Kiro now. Cost: saves about 2 agent hours; $0. Risk: the operator's "Kiro one month" waits on Kiro's documentation. Work left: A or the documented limit, when a Kiro month is chosen. Departure: none.

**What changed:** decision 5, answered C, made Codex the pilot's provider, so the Kiro adapter is needed only for a later Kiro month; and the verifier found that Codex on Linux uses the same `bubblewrap` sandbox ([Codex sandboxing](https://learn.chatgpt.com/docs/sandboxing)), so A's confinement uses a tool the build already installs. The recommendation is unchanged.

### Recommendation: A, a confinement that sees only the clone

**Why:**

- Kiro's own page says a trusted tool "runs on any path it would ask about, outside the workspace too", so the reading tools alone do not meet LLM01's "minimum necessary for its intended operations"; a review needs the clone and nothing else.
- AC-6 asks for "only authorized accesses ... (or processes acting on behalf of users)": the confinement makes the clone the only thing the process can read, whatever the model is asked to do.
- The stated fact that `--sandbox` is documented as a command sandbox, not a path limit on reading tools, so it cannot be counted on for this.

**Why not the others:**

- **B, accept the reach:** a prompt injection in a public pull request could send credential files to a third party, a departure from least privilege with no control that covers what the model reads.
- **C, no Kiro adapter:** it keeps the risk out, but holds back the Kiro month the operator named for a limit A provides at about 2 hours.

### Decision 12 of 12: where `rl-cross-review` reads its policy file from

Answered by the operator on 2027-01-01: B, the installed copy only. (Category 1: a control over what judges a change. It unblocks the policy reader, in decision 1's estimate, and the check that the installed copy matches `main`.)

**The problem:** the policy file, `tools/rl_cross_review/policy.toml`, sets the tier, the provider, the model and the verifier's share. If `rl-cross-review` read it from the branch under review, a change could lower its own tier or point at another provider. The merge gate faced the same question for its own tools, and its decision 18 (answered B, 2026-12-30) checks them out from the base branch on `russetleaf-docs`' own pull requests, "so a pull request that edits `tools/check_merge_gate.py` is judged by the copy already reviewed onto `main`" ([agent merge gate spec](agent-merge-gate.md)). That answer covers only the gate's own tools, not a policy file under `/tools/`, so the choice for `rl-cross-review` is the operator's. A change to the file is a production change under either copy, since `/tools/` is on `russetleaf-docs`' merge-gate list.

**The standard:**

- NIST SP 800-53 Rev. 5, CM-5 Access Restrictions for Change ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-5/)): "Define, document, approve, and enforce physical and logical access restrictions associated with changes to the system."
- OWASP, [LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/): "Restrict the model’s access privileges to the minimum necessary for its intended operations."
- The project's precedent: decision 18 of the [agent merge gate spec](agent-merge-gate.md) (base branch for the gate's tools) and its decision 6 (the paths list "read from the base branch"); `rl-agent-gh` loads its modules "only from the installed folder `~/.local/lib/rl-agent-gh`" (the same spec, Approach).

**Options:**

- **A: from the base branch of the change under review.** What gets built: `git show <base>:tools/rl_cross_review/policy.toml`, as the paths list is read; the file held in `russetleaf-docs` and read from that repository's `main` for changes in the other repositories. Cost: included; $0. Risk: a run in another repository needs a current `russetleaf-docs` clone to read `main` from, and a stale clone reads an old policy. Work left: none. Departure: none.
- **B: from the installed copy only.** What gets built: `setup-ubuntu.sh` installs the policy with the command into `~/.local/lib/rl-cross-review/`, read-only, as the prompts are; a change takes effect after it merges and the setup script is run again. Cost: included; $0. Risk: the installed policy lags `main` until the script is rerun, so an approved change does not act at once. Work left: a check that the installed copy matches `main`, reported in the `Pace:` line. Departure: none.
- **C: from the working tree of the branch under review.** What gets built: a plain file read. Cost: saves under an hour. Risk: a change can lower its own tier, raise its own share or switch provider, and be judged by its own settings until the merge gate catches the path. Work left: none. Departure: from CM-5 and from the principle of merge-gate decision 18.

**What changed:** decision 8, answered B on 2027-01-01, removed the dollar share, so the policy file no longer holds one: it sets the tier, the provider, the fallback and the model. The recommendation is unchanged.

### Recommendation: B, the installed copy only

**Why:**

- CM-5 asks that access restrictions on changes be enforced: the installed copy is read-only, changed only by the setup script after the production change merges, so no branch can change the policy that judges it.
- It matches the project's precedent for `rl-agent-gh`, whose modules load "only from the installed folder", and it keeps the prompt and the policy in one place, the installed copy, where the Approach already reads the prompt.
- It works the same in all five repositories with no dependency on a current `russetleaf-docs` clone, where A reads a stale policy from a stale clone.

**Why not the others:**

- **A, the base branch:** it follows decision 18's principle, but a run in another repository reads whatever `russetleaf-docs` clone is at hand, which may be out of date.
- **C, the working tree:** a change could lower its own tier or switch its provider, which CM-5 and decision 18's principle exist to prevent.

## Decisions 13 to 18

Six points the operator decides under `AGENTS.md`'s "Ask the operator first", found on 2027-01-01: decisions 13 to 15 by the build of the engine, decision 16 while the governance was written, and decisions 17 and 18 by the reviewer's findings on the joined branch. All six were answered on 2027-01-01: decisions 13, 14, 15 and 18 A, decision 17 C, and decision 16 by [ADR 1072](../../phase-1-russetleaf-dev/adr/1072-project-budgets.md), the budget restructure ([pull request #1174](https://github.com/russetleaf/russetleaf-docs/pull/1174)). The `codex` adapter now runs `codex exec` inside the confinement (decision 13), and still refuses to run until the confinement's check on the workstation is recorded in the policy's `read_reach_checked`; the setup guide's Step 18 checks the binary's signature with `cosign` (decision 17), and `setup-ubuntu.sh` loads the AppArmor profile Step 22 needs (decision 18). The passages were read on 2027-01-01 with WebFetch, and the Codex source by the verifier and the agents. The agent's own choices are listed after the briefs, each open to the operator's change.

### Decision 13 of 18: how far the `codex` adapter's reads may reach

Answered by the operator on 2027-01-01: A, the `bubblewrap` confinement around `codex exec`. (Category 1: a trust boundary, and what is sent to a third party. It unblocks the `codex` adapter, about 2 agent hours.)

**What the build does:** `tools/rl_cross_review/adapters/codex.py` starts `codex exec` only through `tools/rl_cross_review/confine.py`: the new empty temporary folder is the working folder `/work`, the home is a new empty `/home/rl-cross-review`, and only the Codex binary, the answer schema, the Codex home and, until decision 23 removed it, the session bus's socket are mounted, each read-only. The Codex home keeps its own full path inside, since Codex names its keyring entry from that path (the account `cli|` and the first 16 hexadecimal characters of the SHA-256 of the path, [`storage.rs`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/login/src/auth/storage.rs) at `rust-v0.180.0`), and read-only so that nothing the model is steered to do can leave instructions, skills or settings for later runs. The folder under `/run` that `/etc/resolv.conf` links to is mounted read-only so names resolve, never `/run` itself. A missing `bwrap` or Codex binary refuses the run. The test `RealCodexConfinement` runs the adapter's own `bwrap` command with a stand-in binary and checks that a read of a file outside the folder fails, that the home is empty and that the Codex home cannot be written; it is skipped where `bwrap` cannot start, as on the workstation until decision 18's profile is loaded. Whether Codex's own sandbox starts inside the confinement (nested user namespaces), and whether Codex runs with its home read-only, are found at the adapter's first real run; if either fails, the run fails closed and a brief follows. The bus passed in is unfiltered, and the reviewer found on 2027-01-01 that it reaches more than the brief said: besides the whole Secret Service, `org.freedesktop.systemd1`, `org.gnome.Shell` and the desktop portal, so a process inside could ask the user's systemd manager to start a transient unit outside every namespace. The confinement limits files, not what a process asks the bus for; under [decision 19](#decision-19-of-20-what-the-confinements-session-bus-may-reach), answered A, the bus was filtered to the Secret Service with xdg-dbus-proxy, and under [decision 23](#decision-23-of-23-whether-the-confinement-still-mounts-the-filtered-session-bus-now-that-codex-runs-on-an-api-key), answered A on 2027-01-02, no bus is passed in at all.

**The problem:** the `codex` adapter runs `codex exec` in its read-only sandbox, in an empty temporary folder rather than the clone, with project instructions off (`project_doc_max_bytes=0`) and the diff on standard input, so the branch under review gives Codex no instructions. But the diff is untrusted, and a prompt injection in it could ask the model to read a file of the operator's (the files of the keyring, `~/.aws`, the SSH configuration) and put its content in a request OpenAI keeps. Codex's pages say what the read-only mode forbids, not what it lets the model read, so the reach of its reads is the question decision 11 answered for Kiro.

**The standard:**

- OWASP, [LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/): "Indirect prompt injections occur when an LLM accepts input from external sources, such as websites or files."; "Restrict the model’s access privileges to the minimum necessary for its intended operations."
- NIST SP 800-53 Rev. 5, AC-6 Least Privilege ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-6/)): "Employ the principle of least privilege, allowing only authorized accesses for users" "(or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks."
- OpenAI, [Codex sandboxing](https://learn.chatgpt.com/docs/sandboxing): "`read-only`: The agent can inspect files, but it can’t edit files or run commands without approval."; "The sandbox determines which files and network resources commands can access."; "On Linux and WSL2, install bubblewrap with your package manager first:"; the only path control the page documents is for writes: "writable roots let you extend the places it can modify without removing the sandbox entirely." No setting that limits the paths the model may read was found.
- OpenAI, [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode): "By default, `codex exec` runs in a read-only sandbox."
- How comparable production systems handle the question: this spec's decision 11 put Kiro's reading tools in a `bubblewrap` confinement that sees only the clone, for the same reason. Anthropic's Claude Code sandbox limits writes and network access by default but not reads, and says so: with it on, "commands can read most of your files, including many credentials. You can [deny access] to specific files."; it adds "Bash sandboxing isn't a security boundary." and, for a boundary, "run it in a [container or virtual machine]" ([Claude Code, Bash sandboxing](https://code.claude.com/docs/en/sandboxing)). Both vendors' agent sandboxes therefore leave reads open by default, and the boundary for reads is a confinement or a container the operator adds.
- The session bus: the adapter keeps `DBUS_SESSION_BUS_ADDRESS` and `XDG_RUNTIME_DIR` in the child's environment (`ENV_KEEP` in `tools/rl_cross_review/adapters/__init__.py`), so that Codex reaches the OS keyring (Secret Service) for its sign-in. The Secret Service is one service for every item in the operator's keyring: a process on the bus can ask for any unlocked item, not only Codex's entry, whose service is `Codex Auth` in Codex's source at `rust-v0.180.0` ([`storage.rs`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/login/src/auth/storage.rs)).

**Options:**

- **A: run `codex exec` inside the same `bubblewrap` confinement as decision 11.** What gets built: the adapter starts `codex exec` through `tools/rl_cross_review/confine.py`, with the empty working folder in place of the clone (the diff is on standard input), a new empty home, the Codex binary mounted read-only, and the session bus passed through for the keyring sign-in; a test that a read of a file outside the folder fails. Cost: about 2 agent hours; $0. Risk: Codex's own `bubblewrap` sandbox inside a second one may not start (nested user namespaces), and the keyring sign-in may need more of the home than the confinement shows; both are found in the build, and the workstation needs the AppArmor profile of decision 18. The session bus passed through for the keyring sign-in reaches the whole Secret Service, every unlocked item in the operator's keyring (the GitHub App's key among them), not only Codex's entry: the confinement limits files, not what a process asks the bus for, and nothing in A limits the bus, so a prompt injection that gets the model to run a D-Bus client inside the confinement could still read any unlocked item. Work left: a limit on the bus (a filter that passes only the Secret Service calls for Codex's entry), if one is chosen later. Departure: none from the file reach; the bus stays open as today.
- **B: accept the reach as a controlled deviation.** What gets built: the adapter as it is, with the requirement (Codex's model may inspect files), its only use (`rl-cross-review`), and its controls (the read-only sandbox, the empty working folder, project instructions off, `gitleaks` on the diff and the pull request body) recorded. Cost: about 0.5 agent hours; $0. Risk: a prompt injection in a public pull request could have the model read any file the operator's user can read and send it to OpenAI; `gitleaks` scans the diff, not what the model reads. The same session bus reaches the whole Secret Service and every unlocked item in it, and nothing limits it today. Work left: A, if a leak is suspected. Departure: from AC-6 and LLM01's least privilege.
- **C: the API path (decision 5's A) with no tools.** What gets built: the HTTP adapter's `direct` engine against OpenAI's API with a key, which gives the model no tools and so no reads at all. Cost: about 1 agent hour for the switch and the key's setup guide part; usage priced at the API's rates within the $20 hard limit, in place of the flat plan. Risk: fewer reviews for the same $20 (decision 5's brief); a long-lived key, under decision 3's controls. Work left: none. Departure: from decision 5's answer C.

### Recommendation: A, the `bubblewrap` confinement around `codex exec`

**Why:**

- LLM01 asks to "Restrict the model’s access privileges to the minimum necessary", and a review needs only the diff it is given: A leaves the model nothing else to read.
- AC-6 allows "only authorized accesses ... (or processes acting on behalf of users)": the confinement makes that true whatever the model is asked, where the read-only sandbox limits only writes.
- The stated fact that decision 11 chose the same control for Kiro and `tools/rl_cross_review/confine.py` already builds it, so the cost is the integration and its test.

**Why not the others:**

- **B, accept the reach:** it leaves credential files within reach of a prompt injection in a public pull request, with no control over what the model reads.
- **C, the API path:** it removes the reads entirely, but reverses decision 5's answer and spends the $20 on fewer reviews; it stays the fallback if A cannot start.

### Decision 14 of 18: the model the policy pins for the `codex` adapter

Answered by the operator on 2027-01-01: A, `gpt-6.2-sol`. (Category 4: money, since the model sets how many reviews the flat plan allows; category 5: scope. It unblocks the pilot's first run.) `policy.toml` keeps `model = "gpt-6.2-sol"`, and its "pending the operator" comment is replaced by the answer.

**The problem:** `policy.toml` must pin one model (`-m`), and the spec names `gpt-6.2-sol` for the Plus plan. The source policy holds `gpt-6.2-sol`, marked pending. A change of model is a production change of the policy that the operator approves, so the first pin is the operator's too.

**The standard:**

- OpenAI, [Codex pricing](https://learn.chatgpt.com/docs/pricing), the estimated local messages per five hours on Plus: GPT-6.3 Astra 18-150, GPT-6.2 Astra 6-50, GPT-6.2 Sol 17-180, GPT-6 Astra 5-45, GPT-6.1 Sol 15-160, GPT-6.1 Terra 35-285, GPT-6 Sol 15-150 and GPT-6 Luna 350-3,000; and "Local messages and cloud chats share your plan’s usage allowance. Weekly limits may also apply."
- No industry standard found that sets which model a reviewer uses; sources searched: NIST SP 800-218 (PW.7), NIST AI 600-1 and the OWASP Top 10 for LLM Applications 2025, as read for this spec's decisions 1 and 7.
- How comparable production systems handle the question: PR-Agent pins the model in its configuration file, "To use different models, edit these fields in that file:", the `[config]` keys `model` and `fallback_models`, and "The current default model and fallback tier are defined in the configuration file." ([PR-Agent, changing a model](https://raw.githubusercontent.com/qodo-ai/pr-agent/main/docs/docs/usage-guide/changing_a_model.md)): one reviewed setting, as `policy.toml`'s `model` is here, with the choice of model left to the operator of the reviewer.

**Options:**

- **A: `gpt-6.2-sol`, the model this spec's prices and decision 7 rest on.** What gets built: nothing new; `policy.toml` keeps `model = "gpt-6.2-sol"`, and its "pending the operator" comment is removed. Cost: about 0.1 agent hours; $0 beyond the plan; about 17-180 local messages per five hours. Risk: none new; the tier's run count (about 35 a day) fits the low end only if spread across the day. Work left: none. Departure: none.
- **B: a model with a larger allowance, such as GPT-6.1 Terra (35-285) or GPT-6 Luna (350-3,000).** What gets built: `policy.toml`'s `model` set to the chosen ID, and this spec's figures that rest on GPT-6.2 Sol (decision 7's run count against the allowance, the price table) restated for it. Cost: about 0.5 agent hours; $0 beyond the plan. Risk: the quality of its reviews is not measured, and the spec's figures rest on GPT-6.2 Sol. Work left: the pilot's tally weighs it. Departure: none.
- **C: the newest model, GPT-6.3 Astra (18-150).** What gets built: as B, for GPT-6.3 Astra. Cost: about 0.5 agent hours; $0 beyond the plan. Risk: an allowance like A's at its high end, and unmeasured reviews. Work left: as B. Departure: none.

### Recommendation: A, `gpt-6.2-sol`

**Why:**

- The pricing page's estimate of 17-180 local messages per five hours for GPT-6.2 Sol is the figure decision 7's tier rests on, so A keeps the answered decisions consistent.
- The stated fact that every figure in this spec (the price table, decision 5's comparison) is for GPT-6.2 Sol; changing the model later is one reviewed line of the policy.

**Why not the others:**

- **B, a larger allowance:** more reviews, but of unmeasured quality, a choice the pilot's tally can make with evidence.
- **C, the newest model:** a similar allowance, with no figure in this spec behind it.

### Decision 15 of 18: whether a `codex` run that names no model stays `unconfirmed-model`

Answered by the operator on 2027-01-01: A, keep the rule until the test run. (Category 2: a departure from this spec's rule is one option. It decides whether Codex runs count in the pilot's tally.)

**The operator's condition:** if the test run (the setup guide's Steps 22 and 23) finds nothing that names the model that answered, the follow-up brief proposes how Codex runs are brought into conformance with NIST SP 800-53 Rev. 5 AU-3, whose records establish the "Source of the event" ([AU-3](https://csf.tools/reference/nist-sp-800-53/r5/au/au-3/)), with options such as Codex's session record, the API path (decision 5's option A, whose response carries `model`), or the honest record "requested: gpt-6.2-sol; answered: not reported by the provider" as a controlled deviation. Until that brief is answered, every Codex run stays `unconfirmed-model`, as the rule says.

**The problem:** the spec's rule makes a run `unconfirmed-model` when "the provider's own output" does not name the pinned model, and the provider evaluation's decision 5 is checked "against `model_answered`, never against the pinned ID alone". No Codex JSON event names the model, so under the rule every Codex run is `unconfirmed-model`, its findings are handled as ungrounded ones are, and none counts in the pilot's tally.

**The standard:**

- OpenAI, [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode): the events are "`thread.started`, `turn.started`, `turn.completed`, `turn.failed`, `item.*`, and `error`"; the page documents no event that names the model.
- Codex's source, [`codex-rs/exec/src/exec_events.rs`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/exec/src/exec_events.rs) at tag `rust-v0.180.0`, read by the verifier: no JSON event carries the model.
- No industry standard found on confirming which model answered; sources searched: NIST AI 600-1 (GV-6.2), the OWASP Top 10 for LLM Applications 2025 (LLM03), as read for this spec.
- How comparable production systems handle the question: gateways that may route a request to another model report the model used in each response, as OpenRouter's does, whose example response notes that its `model` field may name another provider's model, depending on the model "that ends up being used" ([OpenRouter, API reference](https://openrouter.ai/docs/api/reference/overview)); an OpenAI-compatible response carries a `model` field, which the HTTP adapter reads. A system that records only the model it asked for cannot tell a substitution from the pin, which is the case this spec's rule exists for.

**Options:**

- **A: keep the rule until the test run.** What gets built: nothing more; the engine already reads a `model` field if one appears. The test run checks Codex's other output (its stderr header, or the session's record) for the model, and a new brief follows if it finds one. Cost: $0; the test run's half hour, already planned. Risk: if nothing names the model, no Codex run counts in the pilot. Work left: the brief after the test run. Departure: none.
- **B: count the `-m` pin, with no error or warning, as confirmation for Codex.** What gets built: a rule in the engine for the `codex` adapter. Cost: about 0.5 agent hours. Risk: a run on another model than the pin would be counted as confirmed, which is the case the rule exists for. Work left: none. Departure: from this spec's rule and the provider evaluation's decision 5 ("never against the pinned ID alone").
- **C: switch to decision 5's A, the API, whose response carries `model`.** What gets built: as decision 13's option C. Cost: about 1 agent hour; usage priced at the API's rates within $20. Risk: fewer reviews for the money. Work left: none. Departure: from decision 5's answer C.

### Recommendation: A, keep the rule until the test run

**Why:**

- The provider evaluation's decision 5 is checked "against `model_answered`, never against the pinned ID alone": A keeps that rule, and B is exactly the pinned ID alone.
- The stated fact that the test run is already planned before the pilot, so A costs nothing and decides on what Codex actually prints.

**Why not the others:**

- **B, count the pin:** it departs from the rule for the one case the rule is meant to catch.
- **C, the API path:** it answers the question by reversing decision 5, which the test run may show is unnecessary.

### Decision 16 of 18: the $20 plan and the project's $85 monthly ceiling

Answered on 2027-01-01 by [ADR 1072](../../phase-1-russetleaf-dev/adr/1072-project-budgets.md), the budget restructure (merged in [pull request #1174](https://github.com/russetleaf/russetleaf-docs/pull/1174)), which the operator decided and which replaces the options below: the $20 ChatGPT Plus plan is a development-budget cost within that budget's $240 ceiling while the project is being built, and moves to the operating budget after it. None of options A to C is taken; the cost figures in the [overview](../../overview.md), the [Phase 1 design](../../phase-1-russetleaf-dev/design.md)'s cost table and the [Phase 3 design](../../phase-3-aws-russetleaf-dev/design.md) follow that ADR in that pull request. (Category 4: money; category 5: schedule.)

**The problem:** decision 5's answer C adds $20 a month. The project's budget is "a ceiling of $85 a month across all suppliers, and every recurring cost is counted", with "Phase 3's demo hours stay the variable that keeps the total under it" ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-29). With the $20, the on-premises environment's always-on total is about $58–79 a month. With Phase 3's own always-on cost, which the [overview](../../overview.md) gives as ~$3–5 (the edge, the secrets key and the cost report's Cost Explorer requests), and 20 demo hours at ~$0.90 an hour (~$18), the total is about $79–102, so the high end passes $85 by up to $17. The AI provider evaluation's $40 ceiling for AI suppliers (its decision 1, answered B) does not say whether it sits inside the $85. The Claude plan is in neither the Phase 1 design's cost table nor the overview's total; whether and how it is counted is pending the operator in the budget restructure, and this brief neither counts it nor decides it.

**The standard:**

- FinOps Foundation, FinOps Framework, [Budgeting capability](https://www.finops.org/framework/capabilities/budgeting/) (read 2027-01-01): "Being unfavorable to budget requires action as soon as it is detected."; "When forecasts begin to appear that they will exceed budgets, collaboration between Personas must be done"; and the responses it lists: "Take corrective action to optimize", "Approve adjustment to budget" and "Deny adjustment and collaborate on corrective adjustments to be made".
- How comparable production systems handle the question: AWS Budgets alerts on the forecast as well as on the spend, "You can choose to be alerted for both actual (after accruing) and forecasted (before accruing) spends.", and a budget can "apply an action" at a threshold ([AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html), read 2027-01-01). A forecast that passes the budget is acted on before the money is spent, by a change of plan or of budget, as the FinOps responses above list; the project's monthly cost review compares the total with every supplier's bill (`AGENTS.md`, "Recurring costs").
- No industry standard sets an amount; sources searched: the FinOps Framework's Budgeting capability and the AWS Budgets guide. The amount is the operator's, as the decision of 2026-12-29 records.

**Options:**

- **A: keep the $85 ceiling, and let Phase 3's demo hours take up the $20, as the decision of 2026-12-29 says.** What gets built: nothing; the figures stay as written, with the demo hours that fit: about 26 a month at the low end ((85 − 58 − 3) ÷ 0.90) and about 1 at the high end ((85 − 79 − 5) ÷ 0.90). Cost: $0 more. Risk: at the high end of the forecast, Phase 3 has about one demo hour a month; the high end rests on estimates (Security Hub, Config and KMS at $5–15) that the monthly cost review replaces with bills before Phase 3 starts. Work left: the monthly review's comparison, as now. Departure: none.
- **B: raise the ceiling to $100 a month.** What gets built: the decision log row, [ADR 3006](../../phase-3-aws-russetleaf-dev/adr/3006-on-demand-demo-stack.md)'s Update and the overview. Cost: up to $15 a month more ($180 a year). Risk: at the forecast's high end, $100 holds about 17 demo hours ((100 − 79 − 5) ÷ 0.90), not 20. Work left: none. Departure: from the decision of 2026-12-29 ($85), recorded as its update.
- **C: count `rl-cross-review`'s plan only against the AI provider evaluation's $40 ceiling, outside the $85, as the Claude plan is outside the cost table.** What gets built: the $20 moved out of the design's total into a separate line for AI suppliers. Cost: $0 more on paper; the money spent is the same as A's. Risk: two ceilings whose sum is what the project spends, and the monthly review checks both. Work left: a line for AI suppliers in the overview. Departure: from "every recurring cost is counted" (2026-12-29).

**What changed** on 2027-01-01, from the reviewer's findings: the figures use the overview's Phase 3 always-on figure of ~$3–5, where the brief first used ~$2 for the edge alone, so the high end rises from about $99 to about $102, and the demo hours that fit under option A fall from about 27 and 4 to about 26 and 1. The Claude plan's absence from the totals is named as pending in the budget restructure. The recommendation is unchanged.

### Recommendation: A, keep the ceiling and let the demo hours take up the $20

**Why:**

- The Budgeting capability says "Being unfavorable to budget requires action as soon as it is detected": the forecast's high end passes the ceiling now, and A is the corrective action the project already chose for this case, demo hours as the variable.
- The stated fact that the high end rests on estimates the bills replace before Phase 3: the monthly review shows whether the demo hours are truly squeezed before any are lost, and B stays open then, as AWS Budgets' forecast alerts act before the spend.
- A departs from nothing, where B changes a decision three days old and C removes a cost from the total the decision of 2026-12-29 counts.

**Why not the others:**

- **B, raise the ceiling:** it spends more before the bills show that the high end is real, and at the high end it still holds fewer than 20 demo hours.
- **C, a separate AI ceiling:** the money is spent either way, and the project's one total would no longer be what the project pays.

### Decision 17 of 18: how the Codex binary is checked before install

Answered by the operator on 2027-01-01: C, verify the Sigstore signature with `cosign`. (Category 1: a control on the integrity of software that holds a credential and reads every diff; category 4: it adds a tool. It unblocks the setup guide's Step 18, about 1.5 agent hours, plus the verifier's check of the changed step.)

**What the build found,** with the release's real assets fetched on 2027-01-01 into an empty scratch folder and never run: the bundle `codex-x86_64-unknown-linux-musl.sigstore` is in Sigstore's older format (the keys `base64Signature`, `cert` and `rekorBundle`), and signs the bare binary inside `codex-x86_64-unknown-linux-musl.tar.gz` (SHA-256 `046cfe6da4cb02263537141873d63f8a7b457062aabc4a47d99a08c37ccec51b`). Its certificate holds the Subject Alternative Name `https://github.com/openai/codex/.github/workflows/rust-release.yml@refs/tags/rust-v0.180.0` and the issuer `https://token.actions.githubusercontent.com`, GitHub Actions' token issuer: the signing action's `COSIGN_OIDC_ISSUER`, `https://oauth2.sigstore.dev/auth`, quoted in this brief, is not the issuer in the certificate, since the job signs with its GitHub Actions identity. `cosign verify-blob` 3.1.7 (the version `russetleaf-gitops` pins) with that identity and issuer printed `Verified OK`, with and without `--new-bundle-format=false` (which it reports as deprecated); with the issuer `https://oauth2.sigstore.dev/auth` it failed ("none of the expected identities matched what was in the certificate"), and with another file it failed ("error verifying bundle"). The setup guide's Step 18 pins the identity and issuer from the certificate, passes no bundle-format flag, and installs only if the check passes. The release also signs its package archives the same way; the guide uses the bare binary's archive, as before. This does not change the recommendation: option C planned that the identity be read from the workflow and confirmed against a bundle before it is pinned.

**The problem:** the [setup guide](../../phase-1-russetleaf-dev/setup/rl-cross-review.md)'s Step 18 installs the Codex CLI's release binary from GitHub, pinned to `rust-v0.180.0`, the version the engine was read against. The binary runs as the operator, reads the ChatGPT sign-in from the keyring and sees every diff `rl-cross-review` sends. The release publishes a Sigstore bundle for each binary and a checksum manifest for its package archives, but OpenAI documents no way to check either (no signing identity to verify against), so the guide as written checks the download by HTTPS from `github.com/openai/codex` only; verifying the bundle once OpenAI documents its identity is [I1-255](../../phase-1-russetleaf-dev/improvements.md#the-list).

**The standard:**

- NIST SP 800-53 Rev. 5, SI-7 Software, Firmware, and Information Integrity ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/si/si-7/)): "Employ integrity verification tools to detect unauthorized changes to the following software, firmware, and information:" "[Assignment: organization-defined software, firmware, and information]; and"; its discussion: "Unauthorized changes to software, firmware, and information can occur due to errors or malicious activity."
- NIST SP 800-53 Rev. 5, SI-7(15) Code Authentication ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/si/si-7/si-7-15/)): "Implement cryptographic mechanisms to authenticate the following software or firmware components prior to installation:"; and "Code authentication provides assurance that the software and firmware have not been tampered with."
- The release, read on 2027-01-01 ([GitHub API, release `rust-v0.180.0`](https://api.github.com/repos/openai/codex/releases/tags/rust-v0.180.0), published 2026-12-23): the assets `codex-x86_64-unknown-linux-musl.tar.gz` and `codex-x86_64-unknown-linux-musl.sigstore`, and `codex-package_SHA256SUMS`, whose entries are the package archives (such as `codex-package-x86_64-unknown-linux-musl.tar.gz`), not the bare binary's archive.
- The release workflow at the tag ([`rust-release.yml`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/workflows/rust-release.yml) and its action [`linux-code-sign`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/.github/actions/linux-code-sign/action.yml)): it runs `cosign sign-blob` with `--bundle`, writing each artifact's bundle beside it, in jobs with `id-token: write`, and sets `COSIGN_OIDC_ISSUER` to `https://oauth2.sigstore.dev/auth`; it states no certificate identity, so the identity a verifier pins is read from the workflow and a bundle, not documented by OpenAI.
- Sigstore, [verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/): `cosign verify-blob <file> --bundle artifact.sigstore.json --certificate-identity=name@example.com --certificate-oidc-issuer=https://accounts.example.com`. Cosign is Apache-2.0 ([`sigstore/cosign`](https://github.com/sigstore/cosign)).
- How comparable production systems handle the question: the project's own setup script (`scripts/workstation/setup-ubuntu.sh`) installs the GitHub CLI, Claude Code, mise and Docker from signed apt repositories, each key's fingerprint pinned in the script and a key with any other fingerprint removed and the script stopped, a cryptographic check against a key pinned in the project; a vendor binary with a published Sigstore bundle is checked with `cosign verify-blob` against the expected identity and issuer, as Sigstore's page shows.

**Options:**

- **A: HTTPS only until OpenAI documents the Sigstore identity (I1-255).** What gets built: nothing; Step 18 as written. Cost: 0 agent hours; $0. Risk: a changed asset on the release, or a compromised release process, installs unnoticed; HTTPS shows only that the file came from GitHub. Work left: I1-255, when OpenAI documents the identity. Departure: from SI-7(15)'s cryptographic authentication "prior to installation", recorded as a controlled deviation: the requirement (no documented identity), its only use (this binary), and its controls (the pinned version, HTTPS from `github.com/openai/codex`, and a version change as a production change).
- **B: check the published `codex-package_SHA256SUMS` against the archive.** What gets built: Step 18 downloads `codex-package-x86_64-unknown-linux-musl.tar.gz` and `codex-package_SHA256SUMS` from the same release and runs `sha256sum --check --ignore-missing`, and the guide records the archive's hash at the pinned version, so a later change of both files is caught; the package's layout is read in the build. Cost: about 0.5 agent hours; $0. Risk: the manifest comes from the same release as the archive, so it catches a damaged or swapped archive, not a compromised release process; a hash is integrity (SI-7), not authentication (SI-7(15)). Work left: C or I1-255 for authentication. Departure: from SI-7(15) in part, as A's controlled deviation with the hash added.
- **C: verify the Sigstore bundle with `cosign` against the identity read from the release workflow.** What gets built: `cosign` installed on the workstation (a new tool, Apache-2.0, added by the setup script); Step 18 downloads the bundle with the archive and runs `cosign verify-blob` with the certificate identity of the `rust-release` workflow at the tag and its issuer, both read from the workflow and confirmed against the bundle's certificate before they are pinned in the guide; the install stops if the check fails. Cost: about 1.5 agent hours, plus the verifier's check; $0. Risk: the identity is inferred, not documented, and the workflow names Sigstore's own issuer, so what the certificate holds is read from a bundle before it is pinned; a change to OpenAI's workflow fails the check closed, and the install waits for a reread. Work left: the identity read again at each version change; I1-255 closes when OpenAI documents it. Departure: none from SI-7(15); a new tool, open source under [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md).

### Recommendation: C, verify the Sigstore bundle with `cosign`

**Why:**

- SI-7(15) asks to "authenticate the following software or firmware components prior to installation" with cryptographic mechanisms: of the three options only C authenticates the binary, by the release workflow's signature, rather than by the host it came from (A) or a hash from the same release (B).
- The binary holds the verifier's credential and reads every diff, the case SI-7's "malicious activity" covers; the project already checks the GitHub CLI against pinned key fingerprints, and C is the same kind of check.
- The stated fact that the identity is read from the workflow and confirmed against a bundle before it is pinned, and that the check fails closed, keeps the undocumented identity from becoming a silent pass.

**Why not the others:**

- **A, HTTPS only:** it departs from SI-7(15) while a signature is published on the same release.
- **B, the checksum manifest:** it catches damage but not a compromised release process, since the hash and the archive come from the same place.

### Decision 18 of 18: the AppArmor profile that lets `bubblewrap` create user namespaces

Answered by the operator on 2027-01-01: A, Ubuntu's `bwrap-userns-restrict` profile. (Category 1: a change to a kernel security restriction on the workstation. It unblocks the setup guide's Step 22, the `codex` adapter's sandbox, and the confinement of decisions 11 and 13, about 0.5 agent hours.) `scripts/workstation/setup-ubuntu.sh` installs `bubblewrap`, `apparmor-profiles` and `apparmor-utils`, copies the profile to `/etc/apparmor.d/` with mode 0644 and loads it with `apparmor_parser -r`, as the sandboxing page gives, with its bats test; where AppArmor is not running (a container), it installs the profile and does not load it. The setup guide's Step 22 keeps the page's four commands for a workstation where the warning still shows, and stops rather than turn the restriction off.

**The problem:** Codex's Linux sandbox uses `bubblewrap`, and so does the project's own confinement for the Kiro adapter and, under decision 13's option A, for `codex exec`. The workstation runs Ubuntu 24.04, which sets `kernel.apparmor_restrict_unprivileged_userns = 1`, so an unconfined program, `bwrap` included, cannot create the user namespace it needs. OpenAI's page gives Ubuntu's extra AppArmor profile `bwrap-userns-restrict` for this, loaded by hand; loading it lets `/usr/bin/bwrap` create user namespaces on the workstation, for any program that runs it.

**The standard:**

- NIST SP 800-53 Rev. 5, CM-7 Least Functionality ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-7/)): "Configure the system to provide only [Assignment: organization-defined mission-essential capabilities] ; and" and "Prohibit or restrict the use of the following functions, ports, protocols, software, and/or services:"; its discussion: "Some of the functions and services routinely provided by default may not be necessary to support essential" "organizational missions, functions, or operations."
- Ubuntu, [restricted unprivileged user namespaces](https://ubuntu.com/blog/ubuntu-23-10-restricted-unprivileged-user-namespaces): unprivileged user namespaces "expose kernel interfaces that are normally restricted to processes with privileged capabilities (root) to use by unprivileged users."; with the restriction, "unprivileged processes will only be able to create user namespaces if they are confined and have the “userns,” rule in their AppArmor profile"; and "The best way forward is for the vendors/developers themselves to provide an AppArmor profile".
- Ubuntu, [understanding AppArmor user namespace restriction](https://discourse.ubuntu.com/t/understanding-apparmor-user-namespace-restriction/58007): the restriction works by "restricting the use of unprivileged user namespaces to applications that have a legitimate use for them."; "a purpose-built bwrap profile can allow Nautilus to continue to function as intended."; and the steps "should only be followed by system administrators that have a strong grasp of AppArmor configuration".
- OpenAI, [Codex sandboxing](https://learn.chatgpt.com/docs/sandboxing): "If no `bwrap` executable is available, Codex falls back to a bundled helper, but that helper requires support for unprivileged user namespace creation."; "On distributions that restrict this AppArmor setting, prefer loading the `bwrap` AppArmor profile" "so `bwrap` can keep working without disabling the restriction globally."; "On Ubuntu 24.04, Codex may still warn that it can't create the needed user namespace after `bubblewrap` is installed."; the page's commands install `apparmor-profiles` and `apparmor-utils`, copy `/usr/share/apparmor/extra-profiles/bwrap-userns-restrict` to `/etc/apparmor.d/`, and load it with `apparmor_parser -r`; only if that fails does it offer `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`.
- How comparable production systems handle the question: Ubuntu's own desktop programs that use `bwrap` (Nautilus, and Flatpak, `libgnome-desktop` and `bubblejail`, the Discourse page notes) rely on a `bwrap` profile rather than on turning the restriction off; Anthropic's Claude Code sandbox documents an AppArmor profile for `bubblewrap` on Ubuntu in its troubleshooting page ([Claude Code, Bash sandboxing](https://code.claude.com/docs/en/sandboxing)). Both keep the restriction for every other program.

**Options:**

- **A: install `bwrap-userns-restrict` as the sandboxing page gives.** What gets built: the setup guide's Step 22 runs the page's three commands, each in a block of its own, and `setup-ubuntu.sh` installs and loads the same profile, with its bats test, so a rebuilt workstation has it. Cost: about 0.5 agent hours; the operator's 5 minutes; $0. Risk: any program running as the operator, a coding agent included, can create user namespaces through `/usr/bin/bwrap`, a narrower opening than turning the restriction off, and as confined as Ubuntu's profile makes `bwrap`'s children (read from the profile file in the build); the profile comes from the `apparmor-profiles` package and changes with its updates. Work left: the profile read again when the package changes it. Departure: none; the restriction stays on for every other program.
- **B: no profile.** What gets built: nothing. Cost: 0 agent hours; $0. Risk: Codex "falls back to a bundled helper", which also "requires support for unprivileged user namespace creation", so under the restriction Codex's sandbox does not start and Codex warns at startup; whether `codex exec` then refuses or runs without its read-only sandbox is not documented, and the Kiro confinement and decision 13's option A cannot start at all. Work left: A or C before the pilot. Departure: from OpenAI's recommendation for Ubuntu 24.04, a recommendation rather than a "must".
- **C: a project-written profile for `bwrap` only.** What gets built: an AppArmor profile in the repository, written for `/usr/bin/bwrap` with no more than `rl-cross-review` needs, installed and loaded by `setup-ubuntu.sh`, with a bats test and the verifier's check. Cost: about 3 agent hours; $0. Risk: the Discourse page's warning that such profiles "should only be followed by system administrators that have a strong grasp of AppArmor configuration" and "may interfere with future updates that will distribute this file in the apparmor package"; a mistake in it can weaken the restriction more than Ubuntu's profile does. Work left: the profile kept in step with AppArmor and `bubblewrap` releases. Departure: from Ubuntu's advice that "vendors/developers themselves" provide the profile.

### Recommendation: A, Ubuntu's `bwrap-userns-restrict` profile

**Why:**

- CM-7 asks to "Prohibit or restrict" functions not needed: A keeps the restriction on for every program and opens user namespaces to `bwrap` alone, the narrow exception Ubuntu's page describes as "restricting the use of unprivileged user namespaces to applications that have a legitimate use for them".
- Ubuntu says "The best way forward is for the vendors/developers themselves to provide an AppArmor profile", and A uses the profile Ubuntu ships and OpenAI names, as Ubuntu's own `bwrap` users do.
- The stated fact that the read-only sandbox, the Kiro confinement and decision 13's option A all need `bwrap` to start, so without a profile the pilot's controls do not exist.

**Why not the others:**

- **B, no profile:** the sandboxes and the confinement cannot start, and what Codex does then is not documented.
- **C, a project-written profile:** about 3 more hours for a profile the project must keep in step with AppArmor, with more room for a mistake than Ubuntu's own.

### The agent's choices of 2027-01-01

- **The setup guide downloads the Codex CLI with `curl`,** not the GitHub CLI as the draft did, since the operator's own account holds no GitHub CLI sign-in once the merge gate is in force ([agent merge gate spec](agent-merge-gate.md#decisions), decision 11); how the download is checked is decision 17.
- **Risk R47's rating and treatment are proposed,** not recorded: likelihood 2, impact 2, score 4, Accept, pending the operator, as the register does for R46, since a risk's rating and its treatment are the operator's decision.
- **The steps for decision 5's A** (an API key) in the setup guide and the runbook are written with that switch, if it is made ([I1-253](../../phase-1-russetleaf-dev/improvements.md#the-list)), so that their click paths are read from OpenAI's pages then, rather than written now unverified.
- **The Codex home is `~/.local/share/rl-cross-review/codex`** in the policy, the guide and the runbook, and every `codex` command in them sets `CODEX_HOME` as a prefix, so each copied block sets what it needs and the operator's shell never holds the variable.
- **The ADR for the second verifier is numbered 1071,** since 1069 and 1070 are named in pending briefs (the step 7.2 spec and the agent push credential spec); the number is a label and can change before merge.
- **The cost figures in the overview and the Phase 3 design use Phase 3's ~$3–5 always on,** as decision 16 now does, so the documents and the brief give the same total ($79–102 at 20 demo hours).
- **Under decision 13's answer, the Codex home is mounted read-only at its own path,** and the folder under `/run` that `/etc/resolv.conf` links to is mounted read-only; both follow from the answer (the keyring entry is named from the home's path; names must resolve for Codex to reach OpenAI), and neither widens what the model can read beyond Codex's own settings.
- **Under decision 17's answer, `cosign` is installed by `setup-ubuntu.sh` with `mise` at 3.1.7,** the version `russetleaf-gitops` already pins, with `mise` verifying the release's checksum, as the script installs Opengrep and Vale; and `check-tools.sh --system` checks `bwrap` and `cosign`.

## Decisions 19 and 20

Two points the operator decides, from the reviewer's findings 1 and 7 on pull request #1175 (head 05024901), 2027-01-01. Both were answered on 2027-01-01 (A and A). The quoted passages were read on 2027-01-01 with WebFetch and checked word for word by the verifier agent the same day.

### Decision 19 of 20: what the confinement's session bus may reach

**Superseded by [decision 23](#decision-23-of-23-whether-the-confinement-still-mounts-the-filtered-session-bus-now-that-codex-runs-on-an-api-key)** (answered A on 2027-01-02): once Codex took the project key for each run alone, nothing in the confinement needed the keyring, so no bus is passed in; `busproxy.py`, the tests `RealBusFilter` and `RealFilteredConfinement`, and the package `xdg-dbus-proxy` were removed. The record below is kept as it was answered.

Answered by the operator on 2027-01-01: A, filter the bus with xdg-dbus-proxy. (Category 1: a trust boundary.) Built on `agent/rl-verify-codex`: `tools/rl_cross_review/busproxy.py` starts, for each run, `xdg-dbus-proxy "$DBUS_SESSION_BUS_ADDRESS" <temporary socket> --filter --talk=org.freedesktop.secrets` with the write end of a pipe as its `--fd` ("Write to FD when the proxies are ready, and stop when it is closed.", the manual page), waits for it to be ready, and the `codex` adapter mounts the proxy's socket in the confinement at the real socket's path; after the run, even one that fails or times out, the pipe is closed, which stops the proxy, and the proxy is waited for and killed if it has not stopped. A missing `xdg-dbus-proxy`, or one that exits or stays silent, refuses the run before Codex starts. `setup-ubuntu.sh` installs the Ubuntu package `xdg-dbus-proxy`, with its bats test, and `check-tools.sh --system` checks it. The test `RealBusFilter` passed on the workstation on 2027-01-01: through the real proxy on the real session bus, `org.freedesktop.systemd1` is neither listed nor reachable, while the unfiltered bus reaches it; `RealFilteredConfinement` checks the same from inside the adapter's own confinement, and runs once decision 18's profile is loaded.

**The problem:** `rl-cross-review`'s `codex` adapter runs `codex exec` inside the project's `bubblewrap` confinement (decision 13, answered A on 2027-01-01). The confinement mounts only an empty folder, an empty home, the Codex binary, the answer schema, the Codex home and the session bus's socket, so Codex can reach its ChatGPT sign-in in the GNOME keyring. The bus socket was passed in unfiltered. The reviewer found on 2027-01-01 that it reaches not only the Secret Service but also `org.freedesktop.systemd1` (the user's systemd manager), `org.gnome.Shell` and the desktop portal. systemd documents that its manager's `StartTransientUnit()` "may be used to create and start a transient unit", and that such a unit runs "with the service manager as its parent process", so a prompt injection in a diff that gets a command run inside the confinement could ask the user's manager to start a unit whose parent is the manager, not the confinement: outside its namespaces, with the operator's full file access. That last step is reasoned from the systemd pages, not stated by them. The confinement limits files, not what a process asks the bus for.

**The standard:**

- OWASP Top 10 for LLM Applications, [LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/): "Restrict the model’s access privileges to the minimum necessary for its intended operations."
- NIST SP 800-53 Rev. 5, AC-6 Least Privilege ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-6/)): "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks."
- NIST SP 800-53 Rev. 5, SC-39 Process Isolation ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-39/)): "Maintain a separate execution domain for each executing system process."; its discussion: "Process isolation technologies, including sandboxing or virtualization, logically separate software and firmware from other software, firmware, and data." and "Process isolation helps limit the access of potentially untrusted software to other system resources."
- systemd, [org.freedesktop.systemd1](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.systemd1.html): "StartTransientUnit() may be used to create and start a transient unit which will be released as soon as it is not running or referenced anymore or the system is rebooted."; [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html): "It will run in a clean and detached execution environment, with the service manager as its parent process." and `--user`: "Talk to the service manager of the calling user, rather than the service manager of the system."
- xdg-dbus-proxy, [manual page for Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/xdg-dbus-proxy.1.html) (package `xdg-dbus-proxy` 0.1.5-1ubuntu0.3): "xdg-dbus-proxy is a filtering proxy for D-Bus connections."; "The default initial policy is that the the user is only allowed to TALK to the bus itself" (the page repeats "the"); "All other clients are invisible."; `--filter`: "Enable filtering"; `--talk=NAME`: "Set the TALK policy for the given name." Its [repository](https://github.com/flatpak/xdg-dbus-proxy): "It was originally part of the flatpak project, but it has been broken out as a standalone module to facilitate using it in other contexts."; Ubuntu's [copyright file](https://changelogs.ubuntu.com/changelogs/pool/main/x/xdg-dbus-proxy/xdg-dbus-proxy_0.1.5-1ubuntu0.3/copyright) gives its license as LGPL-2.1+.
- Codex's source at tag `rust-v0.180.0` ([`storage.rs`](https://raw.githubusercontent.com/openai/codex/rust-v0.180.0/codex-rs/login/src/auth/storage.rs)): four storage modes, `File`, `Keyring`, `Auto` and `Ephemeral`; the file mode writes `$CODEX_HOME/auth.json`, and "tempfile creates a private (0600 on Unix) file in the same filesystem." OpenAI, [Authentication](https://learn.chatgpt.com/docs/auth): "If you use file-based storage, treat `~/.codex/auth.json` like a password: it contains access tokens."; "Codex refreshes tokens automatically during use before they expire"; and, for CI, "let Codex refresh `auth.json` during normal runs and then keep the updated file for the next job."
- How comparable production systems handle the question: <!-- vale off -->Flatpak, which lists `bubblewrap` among the technologies it uses ("The bubblewrap utility from Project Atomic, which lets unprivileged users set up and run containers", [Under the hood](https://docs.flatpak.org/en/latest/under-the-hood.html)), filters the session bus by default ([Sandbox Permissions](https://docs.flatpak.org/en/latest/sandbox-permissions.html)): "D-Bus access is filtered by default."; "Furthermore, it is only allowed to talk to names matching those patterns, the bus itself `org.freedesktop.DBus` and portal APIs of the form `org.freedesktop.portal.*`."; "Access to the entire bus with `--socket=system-bus` or `--socket=session-bus` stops the filtering and using them is a security risk."; "It is recommended to use the minimum required talk-name permissions."<!-- vale on --> The filtering proxy of option A came out of the Flatpak project, as its repository says; the pages read do not say which proxy Flatpak runs today.

**Options:**

- **A: filter the bus with xdg-dbus-proxy, passing only the Secret Service.** What gets built: `setup-ubuntu.sh` installs the Ubuntu package `xdg-dbus-proxy` (LGPL-2.1+, a new open-source tool); for each run the adapter starts the proxy with `--filter --talk=org.freedesktop.secrets`, mounts its socket into the confinement in place of the real one, and stops it after the run; a test that a call to `org.freedesktop.systemd1` through the proxy fails; a bats test for the package. Cost: about 3 agent hours; $0. Risk: the Secret Service still answers for every unlocked item, not only Codex's entry (decision 13's recorded residual); whether Codex's keyring client needs a name beyond `org.freedesktop.secrets` is found at the first real run, which fails closed. Work left: the Secret Service reach, as decision 13 recorded. Departure: none.
- **B: no bus at all; Codex's sign-in kept in file storage in its own Codex home.** What gets built: the guide signs in with `cli_auth_credentials_store = "file"`; the adapter passes no bus and mounts the Codex home writable, since Codex refreshes `auth.json` during runs; the adapter's refusal of a plaintext `auth.json` is removed; the runbook, risk R47 and the threat model changed to match. Cost: about 2 agent hours plus the verifier's check of the guide; $0. Risk: the sign-in sits at rest as a mode 0600 file that every program running as the operator (coding agents included) can read at any time, not only while the keyring is unlocked; inside the confinement the process the model steers can read it, and a writable Codex home lets settings be left for later runs. Work left: nothing for the bus. Departure: from decision 5's answer as built (the sign-in in the OS keyring, no plaintext `auth.json`) and from OpenAI's advice to treat the file "like a password".
- **C: keep the open bus as a recorded controlled deviation.** What gets built: the deviation recorded in this spec and the threat model, with its requirement (Codex's keyring sign-in), its only use (`rl-cross-review`) and its controls (the file confinement, Codex's read-only sandbox, `gitleaks` on the diff, public repositories only). Cost: about 0.5 agent hours; $0. Risk: a prompt injection that gets a command run inside the confinement can ask the user's systemd manager for a transient unit and leave the confinement, with the operator's full file access. Work left: A or B. Departure: from LLM01 and AC-6's least privilege, from SC-39's process isolation, and from Flatpak's practice that an unfiltered session bus "is a security risk".

**What changed:** decision 13 was answered A on the Secret Service risk alone (its brief said the bus "reaches every unlocked keyring item"); the reviewer found that the bus reaches any service on the operator's session bus, the user's systemd manager among them. Decision 13's answer stands; this decision limits the bus it left open.

### Recommendation: A, filter the bus with xdg-dbus-proxy

**Why:**

- LLM01 asks to restrict the model's access "to the minimum necessary for its intended operations", and AC-6 allows only accesses "necessary to accomplish assigned organizational tasks": Codex needs one service on the bus, the Secret Service, and A passes that one and hides the rest ("All other clients are invisible.").
- SC-39's process isolation is there to "limit the access of potentially untrusted software to other system resources"; an open bus lets the confined process ask the user's systemd manager, which starts units "with the service manager as its parent process", to run code outside the confinement.
- Flatpak filters the session bus by default and calls full bus access "a security risk"; A applies the same rule with the proxy that came out of the Flatpak project.

**Why not the others:**

- **B, no bus:** removes the bus but moves the sign-in to a file every program of the operator's can read at any time, a departure from decision 5's keyring storage.
- **C, the open bus:** leaves a path out of the confinement that undoes decision 13's answer.

### Decision 20 of 20: where the Codex binary is installed, so it cannot be replaced after its signature check

Answered by the operator on 2027-01-01: A, a root-owned path the adapter alone runs. (Category 1: a control on the integrity of software that holds a credential.) Built on `agent/rl-verify-codex`: the setup guide's Step 18 checks the signature, then installs the verified binary with `sudo install -o root -g root -m 0755 ... /usr/local/bin/codex` only if the check passed, and checks it with `stat`; Steps 1 and 21 check that path. The policy names `codex_bin = "/usr/local/bin/codex"`, and the `codex` adapter's `find_codex` refuses a run when the policy names another path, or when the binary's real path is missing, not an executable file, not owned by root, or writable by its group or others, as `rl-agent-gh` checks its own `gh` binary; tests cover each refusal and a link to a writable file.

**The problem:** the setup guide's Step 18 installs the Codex CLI only after `cosign verify-blob` authenticates its Sigstore bundle (decision 17, answered C). It installs the binary to `~/.local/bin/codex`, a folder the operator's own user owns. After the check, anything running as the operator, a coding agent included, can replace that file, and nothing checks it again before `rl-cross-review` runs it with the ChatGPT sign-in and every diff. The signature check covers install time only.

**The standard:**

- NIST SP 800-53 Rev. 5, SI-7 Software, Firmware, and Information Integrity ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/si/si-7/)): "Employ integrity verification tools to detect unauthorized changes to the following software, firmware, and information:"; its discussion: "Unauthorized changes to software, firmware, and information can occur due to errors or malicious activity."
- NIST SP 800-53 Rev. 5, CM-5 Access Restrictions for Change ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-5/)): "Define, document, approve, and enforce physical and logical access restrictions associated with changes to the system."
- NIST SP 800-53 Rev. 5, SI-7(15) Code Authentication ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/si/si-7/si-7-15/)): "Implement cryptographic mechanisms to authenticate the following software or firmware components prior to installation:"
- How comparable production systems handle the question: the project's own precedent for a binary that handles a credential is the GitHub CLI behind `rl-agent-gh` ([agent merge gate spec](agent-merge-gate.md#decisions), decision 2, answered A): `setup-ubuntu.sh` installs `gh` at the root-owned `/usr/bin/gh` and stops if root does not own it or anyone else can write to it, and `rl-agent-gh` runs only that path, because a `gh` under the operator's home, where agents can write, could be replaced ([threat model](../../security/threat-model.md) B7, risk R43). Distribution packages install programs root-owned under `/usr` for the same reason.

**Options:**

- **A: install to a root-owned path, and run only that path.** What gets built: Step 18 installs the verified binary with `sudo install -o root -g root -m 0755 ... /usr/local/bin/codex`; the policy names `/usr/local/bin/codex`; the adapter refuses a binary that is not at that path, not owned by root, or writable by its group or others, as `rl-agent-gh` does for `/usr/bin/gh`; tests for the refusal; Steps 1 and 21 checked at the new path. Cost: about 1.5 agent hours; $0. Risk: each update of the binary needs `sudo`, so the operator's touch; a process that gains root can still replace it. Work left: nothing. Departure: none.
- **B: keep `~/.local/bin/codex`, and check the binary's SHA-256 before every run.** What gets built: the policy pins the binary's SHA-256 at the pinned version, and the adapter hashes the binary before each run and refuses a mismatch; tests. Cost: about 1 agent hour; $0. Risk: the check and the run are two steps, so a process running as the operator can swap the file between them; the policy and the binary sit where the same user can change both. Work left: A, if a swap is suspected. Departure: meets SI-7's detection but not CM-5's access restriction.
- **C: keep it as it is, as a recorded controlled deviation.** What gets built: the deviation recorded, with its controls (the cosign check at install, the pinned version). Cost: about 0.3 agent hours; $0. Risk: any program running as the operator can replace the binary after install, unseen. Work left: A or B. Departure: from CM-5's access restrictions and from the project's own precedent for `/usr/bin/gh`.

### Recommendation: A, a root-owned path that the adapter alone runs

**Why:**

- CM-5 asks to "enforce physical and logical access restrictions associated with changes to the system": a root-owned binary changes only through `sudo`, behind the security key's touch, which no coding agent holds.
- SI-7 names "malicious activity" as a cause of unauthorized change; a binary that carries the ChatGPT sign-in and reads every diff warrants the control the project already chose for `gh`.
- It makes decision 17's signature check last beyond install time, which SI-7(15), a check "prior to installation", does not cover by itself.

**Why not the others:**

- **B, a hash before each run:** detects rather than prevents, and leaves a window between the check and the run.
- **C, as it is:** the signature check would protect only the moment of install.

## The OpenAI terms decision

Answered by the operator on 2027-01-01: **B, the OpenAI API with a key in its own project and a hard spend limit.** It replaces decision 5's answer C (a ChatGPT Plus sign-in): `rl-cross-review` runs on an OpenAI API organization and a project used only by it, with one project key in the GNOME keyring as decision 3 designed, the project's monthly hard limit with **Enforce a hard limit** on, and no ChatGPT Plus plan. The `codex` adapter takes the key as `CODEX_API_KEY` for each run only, with `forced_login_method="api"` and the credential store `ephemeral`, and the HTTP adapter's `direct` engine is configured against the same API and key as the provider `openai-direct` (decision 5's option A), outside the fallback order. The account keeps its group `russetleaf-cross-review-openai@russetleaf.dev` and its Bitwarden item `OpenAI rl-cross-review - login`, now for the API organization's sign-in; the key is the keyring item `OpenAI rl-cross-review - api key`. (Categories 2 and 4: a departure from a supplier's terms and from the provider evaluation's C6, and money and a supplier's terms. The operator's hands, about 50 minutes, follow the [setup guide](../../phase-1-russetleaf-dev/setup/rl-cross-review.md).)

**Left by this decision, each put to the operator as its own brief in [Decisions 21 to 23](#decisions-21-to-23):**

- **The hard limit's amount** (the brief's "Leaves"): answered by decision 22 (A, 2027-01-02): $20 a month, reviewed after the pilot's first week against the measured tokens per run.
- **The names** of the API organization, the project and the key: answered by decision 21 (B, 2027-01-02): the organization `russetleaf-cross-review`, the project `rl-cross-review` and the key `rl-cross-review-<YYYY>`, by the [naming standard](../../standards/naming.md#agents-and-their-tools)'s new rows.
- **The session bus in the confinement:** answered by decision 23 (A, 2027-01-02): no bus is passed in, since with the key in the child's environment and the credential store `ephemeral`, Codex needs no keyring.

The brief as put to the operator, all pages read on 2027-01-01:

### The problem

`rl-cross-review` runs `codex exec` from a script on the workstation, signed in to a ChatGPT Plus account used only by the tool (decision 5, answered C). OpenAI's Terms of Use for individuals, which govern a Plus account, forbid programmatic extraction of Output, while OpenAI's Codex pages list `codex exec` and scriptable workflows on Plus and recommend an API key for automation. Separately, the provider evaluation's criterion C6 (its decision 3, answered A: 30 days at most, "longer, or not stated, departs") needs a retention figure, and OpenAI states none for Codex CLI sessions under Plus. Both are departures the operator decides before the pilot (`AGENTS.md`, "Ask the operator first", items 2 and 4).

### The standard

- NIST CSF 2.0, GV.SC-05: "Requirements to address cybersecurity risks in supply chains are established, prioritized, and integrated into contracts" (and other agreements with suppliers) ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/))
- NIST CSF 2.0, GV.SC-06: "Planning and due diligence are performed to reduce risks before entering into formal supplier or other third-party" (relationships) ([csf.tools](https://csf.tools/reference/nist-csf/v2-0/gv/gv-sc/))
- NIST SP 800-53 Rev. 5, SA-9 a: "Require that providers of external system services comply with organizational security and privacy requirements" ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/))
- OpenAI Terms of Use (individuals), "Using our Services", under "What you cannot do": "Automatically or programmatically extract data or Output (defined below)." The same terms say "Our Business Terms govern use of ChatGPT Enterprise, our APIs, and our other services for businesses and developers." Effective January 1, 2026 ([Terms of Use](https://openai.com/policies/terms-of-use/); the same text at [the row terms](https://openai.com/policies/row-terms-of-use/))
- OpenAI Service Terms, preamble: "If there is a conflict between the Service Terms and your Agreement, the Service Terms will control." The Service Terms hold no section on the Codex CLI or scripted use; their only Codex section, "4. Codex and Code Generation", says only "Output generated by code generation features of our Services, including OpenAI Codex, may be subject to third party licenses" ([Service Terms](https://openai.com/policies/service-terms/), updated December 14, 2026)
- OpenAI Usage Policies: no passage on automation of a developer tool, scraping or usage limits; the nearest is "breaking or circumventing our rules and safeguards" ([Usage Policies](https://openai.com/policies/usage-policies/), effective December 17, 2026)
- OpenAI Services Agreement (the Business Terms), which "only applies to use of OpenAI’s APIs, ChatGPT Enterprise, ChatGPT Business, ChatGPT for Clinicians, and other services": its restriction is narrower, "extract data from the Services other than as permitted through the Services" ([Services Agreement](https://openai.com/policies/services-agreement/))
- OpenAI, Codex pricing: the feature table marks "Codex SDK, `codex exec`, and scriptable workflows" as available on Plus, and "Codex access tokens for trusted automation" as not available on Plus; the Plus column of the page's condensed list marks "Retention and residency" and "No default training" as not available; "If you use Codex with an API key, API pricing applies instead of your ChatGPT limits." ([Codex pricing](https://learn.chatgpt.com/docs/pricing))
- OpenAI, Codex non-interactive mode: "Non-interactive mode lets you run Codex from scripts (for example, continuous integration (CI) jobs)"; under "Use ChatGPT-managed auth in CI/CD (advanced)": "API keys are the right default for automation because they are simpler to provision and rotate." and "Use this path only if you specifically need to run as your Codex account." ([Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode))
- OpenAI, Codex authentication: "Use API key authentication for programmatic Codex CLI workflows, such as CI/CD jobs." and "API keys are still the recommended default for automation."; with an API key, "usage follows your API organization’s retention and data-sharing settings instead." ([Authentication](https://learn.chatgpt.com/docs/auth))
- Retention under Plus: the OpenAI privacy policy gives no period for kept content and does not name Codex ([privacy policy](https://openai.com/policies/row-privacy-policy/), "4. Retention"); the Help Center's Codex article says "If you are signed into ChatGPT, chats you keep (unarchived or archived) are saved in your account until you delete them." and does not name the Codex CLI ([Codex chats](https://help.openai.com/en/articles/20001333-how-to-archive-and-delete-chats-in-codex))
- Retention under the API: "abuse monitoring logs are generated for all API feature usage and retained for up to 30 days"; "the Responses API has a 30 day Application State retention period by default"; "data sent to the OpenAI API is not used to train or improve OpenAI models" ([Data controls in the OpenAI platform](https://developers.openai.com/api/docs/guides/your-data))
- API spend limit: "A project hard limit applies only to API traffic billed to that project."; "Reaching a project hard limit returns a `429` error with the `project_spend_limit_exceeded` code."; "Enforcement is not instantaneous, so recorded spend can slightly exceed the configured amount." ([Spend limits](https://developers.openai.com/api/docs/guides/spend-limits))
- API prices, Standard tier: `gpt-6.2-sol` $2.00 per 1M input tokens, $0.10 per 1M cached input tokens, $10.00 per 1M output tokens ([API pricing](https://developers.openai.com/api/docs/pricing))
- Comparable production systems: OpenAI's own pages route automation to API keys and keep a ChatGPT sign-in in automation as an "advanced" path "only if you specifically need to run as your Codex account". No other vendor's terms were read.

### Options

- **A: Stay on Plus with the documented `codex exec` use, as a controlled deviation.** Builds nothing new; a decision-log row and a supplier-register note recording two controlled deviations (the Terms of Use clause and C6). Cost: about 1 agent hour; $20 a month. Risk: OpenAI may suspend the account under its own terms; review content kept for an unstated time. Departure: OpenAI's Terms of Use; the provider evaluation's C6; OpenAI's "API keys are still the recommended default for automation".
- **B: The OpenAI API with a key in its own project and a hard spend limit.** Builds: an API organization and a project used only by `rl-cross-review`, one project key in the GNOME keyring (decision 3, A), the project's monthly hard limit; the policy switched to the key, for the `codex` adapter and the HTTP adapter's `direct` engine. Cost: about 2 agent hours and 30 minutes of the operator's time. Money, usage-based at `gpt-6.2-sol` prices, estimated (no run measured yet): about $0.04 a run on the `direct` engine (10,000 input and 2,000 output tokens) and about $0.09 a run on the `codex` adapter (60,000 input, 40,000 of them cached, and 5,000 output), so the `standard` tier's 1,074 runs a month would cost about $43 to $101; a $20 hard limit covers about 210 to 500 runs, around the `small` tier's 277, and the $40 line for AI suppliers about 430 to 1,000. Risk: at the hard limit, reviews are skipped, recorded and flagged (decision 8, B); spend "can slightly exceed" the limit. Leaves: the operator's choice of the limit and possibly the tier, once the pilot's first week measures tokens per run. Departure: none.
- **C: Hold the pilot until OpenAI confirms in writing.** Builds a support request; no runs until it is answered. Cost: about 0.5 agent hours and 10 minutes of the operator's time. Risk: no answer, or a long wait. Departure: none.

### Recommendation: B, the OpenAI API with a key and a hard spend limit

- The Terms of Use forbid "Automatically or programmatically extract data or Output", while the API is governed by the Business Terms and OpenAI's own Codex pages say "API keys are still the recommended default for automation"; B is the use OpenAI documents as permitted, which GV.SC-05 and SA-9 a ask the project to hold suppliers to by agreement.
- B meets C6 from a stated figure ("retained for up to 30 days"), where Plus has none.
- The project hard limit returns a `429` once the project reaches the amount set, the hard stop the provider evaluation's decision 6 asks for, and the cost per run is computed from tokens.

## Decisions 21 to 23

The points the OpenAI terms decision left to the operator, put as briefs on 2027-01-02, with all pages read on 2027-01-01.

### Decision 21 of 23: the names of `rl-cross-review`'s OpenAI API organization, project and key

Answered by the operator on 2027-01-02: B, the guide's names with the key's year. (Category 5, by the naming standard's own rule for a kind of thing it does not cover.) Recorded: three rows in the [naming standard](../../standards/naming.md#agents-and-their-tools)'s "Agents and their tools" table: an organization that a tool's account holds at a supplier is `russetleaf-<tool>`, the tool named without its `rl-` prefix (`russetleaf-cross-review`); a project inside it is the tool's name (`rl-cross-review`); an API key is `<tool>-<YYYY>`, the year it is created (`rl-cross-review-2027`), and a second key in the same year takes a letter (`rl-cross-review-2027b`). The keyring item keeps its name, `OpenAI rl-cross-review - api key`, since it holds whichever key is current. The [setup guide](../../phase-1-russetleaf-dev/setup/rl-cross-review.md)'s Steps 9, 15, 17 and 19 name them, its "Pending the operator" note is removed, and the [credential compromise runbook](../../runbooks/rl-cross-review-key-compromise.md)'s delete step and the rotation reminder's task name the key with its year.

**The problem:** the OpenAI terms decision moved `rl-cross-review` to the OpenAI API: an API organization held by the tool's own account (`russetleaf-cross-review-openai@russetleaf.dev`), a project used only by the tool, with its monthly hard limit, and one project key. The operator types the three names into OpenAI's forms in the setup guide's Steps 9, 15, 17 and 19. The naming standard had rules for the tool (`rl-cross-review`), its account's group, its Bitwarden item and its keyring item, but none for an organization, a project or a key at a supplier, and it says a kind it does not cover gets a rule first. The guide proposed the organization `russetleaf-cross-review` and the project and key `rl-cross-review`, pending the operator.

**The standard:**

- The project's [naming standard](../../standards/naming.md), opening paragraph: "something this standard does not cover gets a rule here first, proposed to the operator and recorded in the decision log, and only then a name." and "A rule for a kind of thing names every provider it applies to; a new provider's thing of the same kind follows the existing rule, or a new rule is proposed to the operator before it is named."
- The [naming standard](../../standards/naming.md#general-rules), "General rules": "**The project code:** `russetleaf` names the project's top-level containers and identities, the few names read outside any one system (the GitHub organization and repos, the GitLab group and its projects, the AWS accounts, the Google Cloud project, the Cloudflare Zero Trust team name, the internal Google groups); `rl` names everything inside them."; "**Numbers are never reused:** a replacement gets the next number, so old logs and records keep pointing at the old thing."; "**A name says what the thing is for,** not what runs it, who made it or what hardware it is on"
- The naming standard, "Google Workspace": "**Tool accounts at a supplier:** an account that one project tool holds at a supplier signs in with its own internal group, `russetleaf-<tool>-<supplier>@russetleaf.dev`, the tool named without its `rl-` prefix"; "The workstation": "**SSH keys** carry the year"
- [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md), "Decision": "**Two levels, one project code:** `russetleaf-` names the project's top-level containers and identities, the few names read outside any one system and written out in full (the GitHub organization and repos, the GitLab group, the AWS accounts, the Google groups that receive their root email, the GitHub Apps that act for the project); `rl-` names everything inside them"
- Microsoft Cloud Adoption Framework, ["Define your naming convention"](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/azure-best-practices/resource-naming): "Most Azure resource names can't be changed after creation. Include only information that remains constant in the name."; its naming components include "**Workload, application, or project**", "Name of a workload or project that the resource is a part of."
- OpenAI, ["How can I change my API platform's organization name?"](https://help.openai.com/en/articles/9106908-how-can-i-change-my-api-platforms-org-name): "Under Details, enter the new Organization name, then select Save." and "Your organization ID is unique and cannot be changed."
- OpenAI, ["Managing projects in the API platform"](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform): "Projects organize work within an API organization."; "Each project has its own API keys:"; a project owner may "rename the project, set its spend limits, and archive it."; "Every organization includes a Default project, which can’t be deleted." The article has no passage on naming keys.
- No industry standard found for naming an organization, a project or a key at a supplier; sources searched: the Microsoft Cloud Adoption Framework's naming page (above, the nearest, which [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md) already cites), OpenAI's two help articles above. Comparable production systems: the Cloud Adoption Framework names a resource by the workload it belongs to; the project's own standard names the top-level containers at AWS, GitHub, GitLab and Google Cloud with `russetleaf-` and what is inside them with `rl-`.

**Options:**

- **A: The guide's names, as two rules.** Builds: two rows in the naming standard's "Agents and their tools" table: an organization that a tool's account holds at a supplier is `russetleaf-<tool>`, the tool named without its `rl-` prefix as its account's group is (`russetleaf-cross-review`); a project or an API key inside it is the tool's name (`rl-cross-review`); a decision-log row; the guide's "Pending the operator" note removed. Cost: about 0.5 agent hours; $0. Risk: after the yearly rotation (IA-5 f) the new key has the same name as the one it replaces, so OpenAI's key list and any record by key name do not tell the two apart. Leaves: nothing. Departure: none.
- **B: The guide's names, with the key's year.** Builds: as A, except that a key is `<tool>-<YYYY>`, the year it is created, as SSH keys carry the year (`rl-cross-review-2027`), and the next key takes the next year; the guide's Step 19, the rotation reminder's text and the key-compromise runbook's "delete the key" step name it. The keyring item keeps its name, `OpenAI rl-cross-review - api key`, since it holds whichever key is current. Cost: about 0.7 agent hours; $0. Risk: a second key made in the same year (after a compromise) needs a suffix the rule must give (`rl-cross-review-2027b`). Leaves: nothing. Departure: none.
- **C: The tool's name for all three.** Builds: one row: an organization, project and key at a supplier all take the tool's name (`rl-cross-review`); the guide's Steps 9 and 15 changed. Cost: about 0.5 agent hours; $0. Risk: the organization, a top-level container read outside the project (OpenAI's invoices, its mail to the group), carries the inner `rl-` code. Leaves: nothing. Departure: from [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md)'s "Two levels, one project code" (`russetleaf-` for top-level containers).

### Recommendation: B, the guide's names, with the key's year

**Why:**

- [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md)'s two levels give `russetleaf-` to "the project's top-level containers and identities" and `rl-` to "everything inside them": the API organization is the top-level container at OpenAI, held by the account whose group is `russetleaf-cross-review-openai`, and the project and key sit inside it.
- The standard's "Numbers are never reused: a replacement gets the next number, so old logs and records keep pointing at the old thing" and its "SSH keys carry the year" apply to a key that is replaced every year: with the year in the name, the runbook deletes the right key when two exist during a rotation or a compromise.
- The Cloud Adoption Framework keeps "only information that remains constant" in a name: a key is never renamed, only replaced, so its creation year stays true for its whole life.
- OpenAI lets an organization and a project be renamed ("enter the new Organization name"; "rename the project"), and only the organization ID "cannot be changed", so any of the names can be corrected within minutes.

**Why not the others:**

- **A, the guide's names, as two rules:** the same names except the key, which after the first rotation is indistinguishable from the key it replaced.
- **C, the tool's name for all three:** puts the inner `rl-` code on a top-level container, against [ADR 1065](../../phase-1-russetleaf-dev/adr/1065-naming-standard.md)'s two levels.

### Decision 22 of 23: the monthly hard spend limit of the `rl-cross-review` project

Answered by the operator on 2027-01-02: A, $20, reviewed after the first week. (Category 4: money.) Recorded: the setup guide's Steps 16 and 18 stay as written ($20 of prepaid credits, a $20 monthly hard limit with **Enforce a hard limit** on, and the alert at $15 only if the form shows one), with their "pending the operator" notes replaced by this answer; the week-one review is a task below and the **Deferred** row [I1-260](../../phase-1-russetleaf-dev/improvements.md#the-list): one week after the pilot's first run, the ledger's measured tokens per run are checked against the limit, and a new brief is written only if the limit or the tier should change.

**The problem:** `rl-cross-review` now runs on the OpenAI API, billed by tokens, under a project hard limit with **Enforce a hard limit** on and prepaid credits with automatic reload off. The amount was open. The policy's provider is the `codex` adapter, the agentic path; the `direct` engine (`openai-direct`) is configured for the pilot's comparison only. The cost figures are the project's estimate from token counts, with no run measured yet (the test run records the first): `gpt-6.2-sol` at about $0.040 a direct review and $0.094 an agentic review. The policy's tier is `standard` (decision 7, answered A), about 1,074 runs a month: about $43 on the direct path and about $101 on the agentic path; the `small` tier's 277 runs would be about $11 and $26. [ADR 1072](../../phase-1-russetleaf-dev/adr/1072-project-budgets.md)'s development budget holds a $40 monthly line for AI suppliers, which Claude's plan sits outside. A comparison with Kiro (read 2027-01-01) found Kiro's cost per review not computable and Kiro failing the 30-day retention test, so it changes none of the options.

**The standard:**

- AWS Well-Architected Framework, Cost Optimization, [COST02-BP05 "Implement cost controls"](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/cost_govern_usage_controls.html): "A common first step in implementing cost controls is to set up notifications when cost or usage events occur outside of policies."; "After you know the workload and environment limits, you can enforce governance."
- NIST SP 800-53 Rev. 5, [SA-9](https://csf.tools/reference/nist-sp-800-53/r5/sa/sa-9/) b: "Define and document organizational oversight and user roles and responsibilities with regard to external system services"
- OpenAI, [Spend limits](https://developers.openai.com/api/docs/guides/spend-limits): "A project hard limit applies only to API traffic billed to that project."; "Reaching a project hard limit returns a `429` error with the `project_spend_limit_exceeded` code."; "Enforcement is not instantaneous, so recorded spend can slightly exceed the configured amount."; "Spend alerts do not enforce a cap."; "Use spend alerts to get notified before spend reaches a hard limit."; "Otherwise, the limit resets with the next monthly cycle."
- OpenAI, ["How can I set up prepaid billing?"](https://help.openai.com/en/articles/8264644-how-can-i-set-up-prepaid-billing): auto-reload "is turned on by default during setup."; "Turn it off if you do not want automatic credit purchases."; "The minimum purchase is $5, and the default amount is $10."; "API access may not stop immediately after your credits run out."; "Do not rely on the prepaid balance as an instantaneous spending cutoff."; "Purchased credits expire after one year."
- OpenAI, [API pricing](https://developers.openai.com/api/docs/pricing) (per 1M tokens, short context): `gpt-6.2-sol` Standard $2.00 input, $0.10 cached input, $10.00 output, Batch $1.00, $0.05, $5.00; `gpt-6.1-terra` Standard $1.00, $0.05, $5.00; "model token rates for eligible background requests are 30% below Standard for the 2‑hour completion window"
- OpenAI, [Batch API](https://developers.openai.com/api/docs/guides/batch): "50% cost discount compared to synchronous APIs"; <!-- vale off -->"For now, the completion window can only be set to `24h`."<!-- vale on -->; "The service is ideal for processing jobs that don't require immediate responses."
- No industry standard found that sets the amount of a spend limit; sources searched: NIST SP 800-53 Rev. 5 (SA-9, PM-3), the AWS Well-Architected Cost Optimization pillar (COST02-BP05, above). Comparable production systems: AWS's own guidance is to notify first and enforce once the workload's limits are known, which is the shape of a starting figure reviewed against measured use.

**Options:**

- **A: $20, reviewed after the pilot's first week.** Builds: nothing new: the guide's Steps 16 and 18 as written ($20 of credits, a $20 monthly hard limit, the spend alert at $15 where the form offers one: OpenAI's spend-limits page names no alert field, and the guide's Step 18 sets it only if shown); after the first week of runs, the ledger's measured tokens per run checked against the limit, and a new brief only if the limit or the tier should change. Cost: about 0.5 agent hours for the review; at most $20 a month, half of [ADR 1072](../../phase-1-russetleaf-dev/adr/1072-project-budgets.md)'s $40 line. Risk: at the estimate, the `codex` path reaches $20 after about 212 runs, around day 6 of a `standard` month, and the later reviews are skipped, recorded and flagged until the monthly reset (decision 8, B); spend "can slightly exceed" the limit. Leaves: the week-one review; buying credits by hand each month while automatic reload is off. Departure: none.
- **B: $40, the whole line for AI suppliers.** Builds: the guide's $20 figures changed to $40: Steps 16 and 18 (credits, hard limit, the alert at $30), Step 19 (the key's spend limit), Part 10 and the Checks list, and the spec's and the design's cost rows. Cost: about 0.5 agent hours; at most $40 a month, all of [ADR 1072](../../phase-1-russetleaf-dev/adr/1072-project-budgets.md)'s line. Risk: still short of the `standard` tier on the `codex` path at the estimate (about 425 runs, around day 12); a leaked key can spend twice as much before the stop; any other AI supplier then needs its own money brief. Leaves: the same week-one review; buying credits by hand each month. Departure: none (at the line, not over it).
- **C: $20 on a cheaper model, `gpt-6.1-terra`.** Builds: the policy's model and prices changed to `gpt-6.1-terra` for both providers, with the guide's Steps 16 and 18 as written. Batch is not used: its window is 24 hours, while a review is needed before the pull request opens, and Codex sends its own synchronous requests, so only the `direct` path could be batched at all; the background discount's 2-hour window is not used for the same reason. Cost: about 1 agent hour; at most $20 a month. Risk: about 425 agentic or 1,000 direct reviews for $20 at the estimate, on a model whose review quality nothing in the spec has measured. Leaves: reopening decision 14. Departure: from decision 14's answer A (the policy pins `gpt-6.2-sol`, the model the spec's figures rest on).

### Recommendation: A, $20, reviewed after the pilot's first week

**Why:**

- COST02-BP05 puts notification first and enforcement "After you know the workload and environment limits": no run has been measured yet, and A starts with the $15 spend alert and a $20 hard stop, then sets the amount from the first week's measured tokens.
- OpenAI's hard limit returns `429 project_spend_limit_exceeded`, which the ledger records as `skipped-by-budget` with production reviews flagged and rerun first (decision 8, B), so a limit reached early costs missed advice, not an unreviewed merge going unnoticed.
- The hard limit bounds the harm of a leaked key (the spec's risks); at $20 that bound is half of B's, and OpenAI warns that neither the limit nor the credits stop spend instantly ("Do not rely on the prepaid balance as an instantaneous spending cutoff").
- A keeps $20 of [ADR 1072](../../phase-1-russetleaf-dev/adr/1072-project-budgets.md)'s $40 line free, so raising the limit after week one needs no new money brief.

**Why not the others:**

- **B, $40, the whole line for AI suppliers:** doubles the exposure before any run is measured, and still does not cover the `standard` tier on the `codex` path at the estimate.
- **C, $20 on a cheaper model, `gpt-6.1-terra`:** reopens decision 14 and trades review quality for price before the pilot has measured either.

### Decision 23 of 23: whether the confinement still mounts the filtered session bus, now that Codex runs on an API key

Answered by the operator on 2027-01-02: A, no bus in the confinement. (Category 1: a security control and a trust boundary; it withdraws what decision 19, answered A, built.) Built on `agent/rl-verify-codex-rebuilt`: the `codex` adapter mounts no bus socket and keeps `DBUS_SESSION_BUS_ADDRESS` and `XDG_RUNTIME_DIR` from Codex's child (`NO_BUS_ENV` in `tools/rl_cross_review/adapters/codex.py`; the brief named the first, and the second is removed with it, since a bus client falls back to `$XDG_RUNTIME_DIR/bus` when no address is set); `tools/rl_cross_review/busproxy.py` and the adapter's use of it are removed, and the tests `RealBusFilter` and `RealFilteredConfinement` are replaced by `RealNoBusInConfinement`, which checks that no bus socket exists inside the confinement, that the two variables are not set and that a bus client run inside reaches no bus; the Ubuntu package `xdg-dbus-proxy` is removed from `setup-ubuntu.sh` and `check-tools.sh --system`, with their bats tests; decision 19's record, the acceptance criterion, the [threat model](../../security/threat-model.md)'s B7 row and risk R47 in the [risk register](../../security/risk-register.md) are updated. **The assumption:** the control holds for a session bus on a path socket, Ubuntu 24.04's default at `$XDG_RUNTIME_DIR/bus`. The confinement shares the network namespace (`--share-net`, so Codex reaches OpenAI), and Linux keeps abstract sockets in the network namespace rather than the file system, so a bus on an abstract socket would stay reachable from inside; the adapter refuses a run when the host's `DBUS_SESSION_BUS_ADDRESS` names one (`abstract=`, or `tmpdir=`, which older D-Bus versions served from an abstract socket), with a unit test, found by the reviewer on 2027-01-02. **The fallback:** if the test run shows that Codex needs a session bus to start, the run fails closed before any review, and option C below (the proxy with `--filter` and no `--talk`) is put to the operator.

**The problem:** `rl-cross-review`'s `codex` adapter runs `codex exec` inside the project's `bubblewrap` confinement (decision 13, A). Decision 19 (answered A) passed the session bus into it through `xdg-dbus-proxy` with `--filter --talk=org.freedesktop.secrets`, because Codex then signed in with a ChatGPT session kept in the GNOME keyring. Under the OpenAI terms decision's B, `rl-cross-review` itself reads the project key from the keyring, outside the confinement, and passes it as `CODEX_API_KEY` to the one run, with the credential store `ephemeral` and `forced_login_method="api"`: nothing inside the confinement needs the keyring any more. The filtered bus still lets the confined process, which a prompt injection in a diff may steer, call the Secret Service, which answers for every unlocked item (decision 13's recorded residual), among them the project key itself and the agents' GitHub App key (`GitHub russetleaf-agent-push - app private key`, a keyring item by the naming standard). The builder recommended removing the bus; that changes a built control, so it came to the operator.

**The standard:**

- NIST SP 800-53 Rev. 5, [CM-7 Least Functionality](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-7/): "Configure the system to provide only [Assignment: organization-defined mission-essential capabilities]"; its discussion: "Some of the functions and services routinely provided by default may not be necessary to support essential organizational missions, functions, or operations."
- NIST SP 800-53 Rev. 5, [AC-6 Least Privilege](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-6/): "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks."; its discussion: "The principle of least privilege is also applied to system processes, ensuring that the processes have access to systems and operate at privilege levels no higher than necessary to accomplish organizational missions or business functions."
- NIST SP 800-53 Rev. 5, [SC-39 Process Isolation](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-39/): "Maintain a separate execution domain for each executing system process."; its discussion: "Process isolation helps limit the access of potentially untrusted software to other system resources."
- `bubblewrap`, [README](https://github.com/containers/bubblewrap), "Limitations": "Everything mounted into the sandbox can potentially be used to escalate privileges. For example, if you bind a D-Bus socket into the sandbox, it can be used to execute commands via systemd. You can use xdg-dbus-proxy to filter D-Bus communication."; "Sandbox security": "bubblewrap is not a complete, ready-made sandbox with a specific security policy."
- xdg-dbus-proxy, [manual page for Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/xdg-dbus-proxy.1.html): "xdg-dbus-proxy is a filtering proxy for D-Bus connections."; "The default initial policy is that the the user is only allowed to TALK to the bus itself" (the page repeats "the"); "All other clients are invisible."; `--talk=NAME`: "Set the TALK policy for the given name."
- Secret Service API, ["Locking and Unlocking"](https://specifications.freedesktop.org/secret-service/latest/unlocking.html): "The secrets of locked items cannot be accessed."; "A service may choose to unlock items or collections just for a single client application. Alternatively the service may choose to allow any client application to access items or collections unlocked by another client application."
- OpenAI, [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode): "For other automation environments, set `CODEX_API_KEY` only for the Codex invocation that needs it"
- Comparable production systems: `bubblewrap`'s own README names a bound D-Bus socket as a privilege-escalation path and xdg-dbus-proxy as the way to narrow it; Flatpak, which uses both, filters the bus to the names an application declares (decision 19's brief, with its quotes). A process that needs no bus name gets no `--talk` at all under that model.

**Options:**

- **A: No bus in the confinement.** Builds: the `codex` adapter mounts no bus socket and removes `DBUS_SESSION_BUS_ADDRESS` from the child's environment; `busproxy.py` and the adapter's use of it removed, with `RealBusFilter` and `RealFilteredConfinement` replaced by a test that no bus socket exists inside the confinement; the Ubuntu package `xdg-dbus-proxy` removed from `setup-ubuntu.sh` and `check-tools.sh --system` with their bats tests; decision 19's record, the acceptance criterion, the threat model's B7 and risk R47 updated. Cost: about 2 agent hours; $0. Risk: if Codex needs a session bus to start even with the `ephemeral` store, the test run fails closed before any review, and C is then the fallback. Leaves: nothing. Departure: none (it withdraws decision 19's built control, whose requirement, the keyring sign-in, is gone).
- **B: Keep the filtered bus as decision 19 built it.** Builds: a note in the spec and the threat model that the bus stays. Cost: about 0.3 agent hours; $0. Risk: a command run inside the confinement can ask the Secret Service for any unlocked item, the agents' GitHub App key and the project key among them, with no task left that needs it. Leaves: A or C. Departure: from CM-7 and AC-6 (a service no task needs), and it cannot be recorded as a controlled deviation, since no requirement makes it necessary.
- **C: Keep the proxy, with no name passed.** Builds: the adapter starts `xdg-dbus-proxy` with `--filter` and no `--talk`, so the confined process sees only the bus itself ("All other clients are invisible."); the tests changed to check that `org.freedesktop.secrets` is unreachable too. Cost: about 0.5 agent hours; $0. Risk: a proxy process and an installed package kept for every run with no function; the confined process still holds a bus connection. Leaves: A, once the test run shows Codex starts without a bus. Departure: from CM-7's "provide only [...] mission-essential capabilities", in a small way (a component kept that nothing uses).

### Recommendation: A, no bus in the confinement

**Why:**

- CM-7 asks for "only" the capabilities the mission needs and AC-6 for access "no higher than necessary": with the key passed as `CODEX_API_KEY`, as OpenAI advises "only for the Codex invocation that needs it", Codex needs nothing on the bus.
- `bubblewrap`'s README says "Everything mounted into the sandbox can potentially be used to escalate privileges" and names the D-Bus socket first; A mounts no bus socket at all, which serves SC-39's aim to "limit the access of potentially untrusted software to other system resources".
- The Secret Service spec allows a service to "allow any client application to access items or collections unlocked by another client application": the filtered bus leaves the agents' GitHub App key one call away from a steered process, and A removes that call.
- A fails closed: if Codex does need a bus, the test run shows it before any review, and C is a 0.5-hour fallback.

**Why not the others:**

- **B, keep the filtered bus as decision 19 built it:** keeps every unlocked keyring item reachable from the confinement for no remaining task.
- **C, keep the proxy, with no name passed:** closes the keyring path too, but keeps a process and a package running for nothing; it is the fallback if A's test run fails.

## Tasks

Written for decisions 1 to 12 as answered (decision 5, C: Codex on a separate ChatGPT Plus account in the keyring, replaced on 2027-01-01 by the OpenAI terms decision's B, the OpenAI API with a project key and a hard spend limit, for which the tasks below are rewritten; decision 6, A: a local open-weight model on the workstation; decision 7, A: the `standard` tier; decision 8, B: record, notify and flag skipped production reviews; decision 9, A: findings local only; decision 10, A: commands `rl-<purpose>`; decision 11, A: a confinement that sees only the clone; decision 12, B: the installed copy of the policy only), and the provider evaluation's decisions 1 to 6 (pull request #1159) as answered there.

- [ ] A setup guide, [`docs/phase-1-russetleaf-dev/setup/rl-cross-review.md`](../../phase-1-russetleaf-dev/setup/rl-cross-review.md) (rewritten on 2027-01-01 for the OpenAI terms decision's B, with the names of decision 21 and the hard limit of decision 22, and merged in [pull request #1218](https://github.com/russetleaf/russetleaf-docs/pull/1218) with its `nav` entry; the verifier's check of the rewritten account part is in progress; remaining: that check, then doing the guide's steps), written before any of it is done and checked by the verifier against OpenAI's current pages, linked from this spec and the `nav`: the OpenAI account used only by `rl-cross-review`, with its own email and a test sign-in with each second factor; the organization's data controls; prepaid credits with automatic reload off; the project `rl-cross-review` with its monthly hard limit; the project key stored with `secret-tool` in the operator's own terminal; the Codex home with the credential store `ephemeral` and `forced_login_method = "api"`, and no stored sign-in (decisions 3 and 5, and the OpenAI terms decision; about 1.5 hours).
- [ ] The test run: one real `codex exec --json` run with the project key before the pilot, confirming that the `turn.completed` event carries the token counts the meter prices, with the result recorded in this spec (about 0.5 hours). The run also records the model Codex requested and whether anything in its output names the model that answered; if nothing does, the follow-up brief proposes how Codex runs conform to AU-3's "Source of the event" (decision 15's condition).
- [ ] The OpenAI API passes the AI provider evaluation procedure (`docs/security/ai-provider-evaluation.md`), with criterion C6 recorded from the API's stated retention ("retained for up to 30 days", [API data controls](https://developers.openai.com/api/docs/guides/your-data)) and the organization's data controls as Step 15 of the setup guide records them, and its record is linked from the supplier register's OpenAI row, listed as pending the build (the OpenAI terms decision).
- [ ] `tools/rl_cross_review/` with its tests (built on `agent/rl-verify-build`, merged in #1171 as `tools/rl_verify/`, and renamed `tools/rl_cross_review/` with its tests in [pull request #1218](https://github.com/russetleaf/russetleaf-docs/pull/1218); the merge gate's paths list is read always at `origin/main`, never at the caller's `--base` or the head's merge base; remaining: the `Pace:` line's report of a policy mismatch, which shows the policy check's text once the ledger task adds the segment): the entry point, the input and the findings schema `findings-v1.json` (with `model_answered`, `model_family` and `fallback`), the classifier (reusing `tools/check_merge_gate.py`'s matcher on the base branch's paths list), the policy reader (`policy.toml` only from the installed copy in `~/.local/lib/rl-cross-review/`, decision 12, B), the check that the installed policy matches `main` of `russetleaf-docs`, with a mismatch reported on the `Pace:` line, the `unconfirmed-model` rule, the fallback marking, the schema validation, and the local output: each run's findings JSON in `~/.local/state/russetleaf/verify/`, named by its run in the calling agent's report, with disputed findings passed to `open-items.md` and decision briefs and nothing posted to GitHub (decision 9, A) (about 4 hours).
- [ ] The `codex` adapter on the project key (the OpenAI terms decision, B: the key from the keyring as `CODEX_API_KEY` for the one run, `forced_login_method="api"`, the credential store `ephemeral`, a run refused with no key, and the cost computed from the policy's prices; built on `agent/rl-verify-codex`, merged in [pull request #1218](https://github.com/russetleaf/russetleaf-docs/pull/1218) as `tools/rl_cross_review/adapters/codex.py`), with tests against recorded JSON Lines (the test run's among them; built on `agent/rl-verify-engine` against fixtures written from the documented events, with `codex exec` run in an empty temporary folder, never the clone, inside the `bubblewrap` confinement of decision 13, answered A, built on `agent/rl-verify-codex`, and refusing to run until the policy's `read_reach_checked` records the check below; the test run and the read-reach check remain), a check that Codex stores no sign-in or key on the workstation (the setup guide's Step 23), and the read-reach check: `RealCodexConfinement` run on the workstation with `RL_CROSS_REVIEW_REQUIRE_BWRAP=1` once decision 18's profile is loaded, its result recorded in this spec and its place set in `read_reach_checked` before the adapter is used (about 2 hours).
- [x] The HTTP adapter with the `direct` engine only (decision 1, D; built on `agent/rl-verify-engine`): the project's prompt, a diff over the policy's size limit split file by file with one call per file and the findings merged, and a failed part recorded in `coverage` with the run `partial`; its base URL in `rl-cross-review`'s own policy, pointed at the local open-weight model server (decision 6, A) and, with the project key, at OpenAI's API as the provider `openai-direct` (the OpenAI terms decision, B; about 2 hours).
- [ ] The local open-weight model server and its model, chosen through the AI provider evaluation procedure like any provider, the model under an OSI-approved license by [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s Update of 2026-12-29; installed on the workstation, used only by `rl-cross-review`, and started only for the fallback test and when Codex is down (decision 6, A; about 1 hour for the evaluation, 1 for the install).
- [ ] The open-weight fallback test: the HTTP adapter's `direct` engine run against the local model server, in the test suite (skipped with a recorded reason when the server is not running), once in the pilot, and yearly after it by a reminder to run it by hand, as the provider evaluation's decision 4 asks (about 1 hour).
- [ ] The Kiro adapter, only if a Kiro month is chosen: `kiro-cli chat --v3 --sandbox --no-interactive --trust-tools=read_file,grep_search` inside the confinement of decision 11, answered A: `bubblewrap` with a new empty home directory, the clone mounted read-only, only the Kiro key in its environment and no other part of the operator's home, with a test that a read of a file outside the clone fails, and a note in the supplier register's row for Kiro, when it is added, that the confinement is a project control, not Kiro's (about 2 hours, plus 2 for the confinement).
- [ ] The ledger, the notice, the flag, the rerun-first queue and the `Pace:` segment in `tools/claude_usage.py`, with tests: the ledger reads the token counts from `turn.completed` and counts runs in each five-hour window and each week; a run refused for a usage limit is `skipped-by-budget`; the first refusal in a window writes the notice to `open-items.md`; the batched merge hand-off marks each production pull request whose review was skipped "not reviewed by rl-cross-review (paused)"; and the skipped production reviews rerun first when the window resets (decisions 5 and 8; about 3 hours).
- [ ] The installer in `scripts/workstation/setup-ubuntu.sh` (the command in `~/.local/bin`, the read-only module folder `~/.local/lib/rl-cross-review`, the guard hook's refusal of writes to both) with its bats test; no GitHub Actions workflow (decision 2, A) (about 2 hours).
- [x] `bubblewrap` with Ubuntu's AppArmor profile `bwrap-userns-restrict` installed and loaded (decision 18, A), and `cosign` at a pinned version (decision 17, C), in `scripts/workstation/setup-ubuntu.sh`, with bats tests (built on `agent/rl-verify-codex`; about 1 hour).
- [x] No session bus in the confinement (decision 23, A, superseding decision 19's filter, which was built on `agent/rl-verify-codex`): the `codex` adapter mounts no bus socket and keeps `DBUS_SESSION_BUS_ADDRESS` and `XDG_RUNTIME_DIR` from Codex's child (`NO_BUS_ENV`); `tools/rl_cross_review/busproxy.py` and its tests removed, with the test `RealNoBusInConfinement` in their place; the Ubuntu package `xdg-dbus-proxy` removed from `setup-ubuntu.sh` and `check-tools.sh --system`, with their bats tests (built on `agent/rl-verify-codex-rebuilt`; about 2 hours).
- [x] The Codex binary installed root-owned at `/usr/local/bin/codex`, the only path the `codex` adapter runs (decision 20, A): the setup guide's Steps 1, 18 and 21, the policy's `codex_bin`, and the adapter's refusal with tests (built on `agent/rl-verify-codex`; about 1.5 hours).
- [ ] The revocation and compromise runbook for the provider's credential, [`docs/runbooks/rl-cross-review-key-compromise.md`](../../runbooks/rl-cross-review-key-compromise.md) (written on 2027-01-01 and listed in the index, rewritten that day for the project key; not yet checked by the verifier) (IA-5 d: delete the key at the project, remove the keyring item, create and store a new key from the setup guide, and check the ledger against the project's usage page for spend the ledger does not show), listed in the [runbook index](../../runbooks.md) (about 1 hour; checked by the verifier).
- [ ] The reminders: the yearly rotation (IA-5 f), a new project key, as `rl-reminder-rotate-rl-cross-review-key.service` and `rl-reminder-rotate-rl-cross-review-key.timer`, the timer a year after the key is created, its text naming the key to replace and the new key's name by decision 21's rule (in 2028, "replace `rl-cross-review-2027` with `rl-cross-review-2028`"); and the quarterly check that the API organization's data controls share no data with OpenAI (the provider evaluation's decision 2, B), unless that procedure's own quarterly review carries it; in `scripts/workstation/reminders/`, installed by `scripts/workstation/setup-ubuntu.sh`, with the reminder test the other units have (about 0.5 hours).
- [ ] The prep and reviewer agents' definitions call `rl-cross-review`: the prep agent before `rl-agent-gh pr create`, the reviewer on every agent branch (decision 2, A; `.claude/agents/`, on the merge gate's list, so a production change the operator approves).
- [ ] Governance, in the same pull request as the engine (written on 2027-01-01 on `agent/rl-verify-build`, merged in #1171: the [supplier register](../../security/suppliers.md)'s OpenAI row, linked to the guide and the runbook; the [threat model](../../security/threat-model.md)'s B7, its data flow and three threats matched to the engine, with the read reach confined under decision 13's answer A; risk R47 in the [risk register](../../security/risk-register.md), its rating pending the operator; the [statement of applicability](../../security/controls-matrix.md)'s 5.17, 5.22 and 8.25; a row in the [cryptography inventory](../../security/cryptography.md); [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s exception; the naming standard's rules for the account's group and Bitwarden item (decision 10); [ADR 1071](../../phase-1-russetleaf-dev/adr/1071-second-verifier-rl-verify.md) for the second verifier; and the $20 in the design's cost table and the overview's total, counted under the development budget by pull request #1174's budget ADR (decision 16); the statement of applicability's SI-7(15) and CM-7 notes and the cryptography inventory's Sigstore row for decisions 17 and 18, built on `agent/rl-verify-codex` and merged in [pull request #1218](https://github.com/russetleaf/russetleaf-docs/pull/1218), which also renamed the items merged in #1171 to `rl-cross-review`, rewrote the supplier row and R47 for the OpenAI API key, and added decision 21's names to the naming standard; remaining: the supplier row completed from the provider evaluation's record, and R47's rating once the operator sets it) (about 2 hours).
- [ ] The week-one review of the hard limit (decision 22, A; [I1-260](../../phase-1-russetleaf-dev/improvements.md#the-list)): one week after the pilot's first run, the ledger's measured tokens and cost per run, by adapter, checked against the project's $20 monthly hard limit and the `standard` tier's runs; a new decision brief is written only if the limit or the tier should change, and the result is recorded in this spec either way (about 0.5 hours).
- [ ] The pilot: one month on the policy's provider, with the `direct` engine's findings on large diffs weighed against the Claude `rl-agent-reviewer` agent's findings on the same changes; the pilot report with the tally, the cost per review, and whether [I1-251](../../phase-1-russetleaf-dev/improvements.md#the-list)'s trigger (the findings disappoint on large diffs) is met.

## Acceptance criteria

- [ ] A change with a file on the merge-gate list is classed production, and a `--class` that would lower it is refused.
- [ ] Under the default `standard` tier (decision 7, A), a prose-only documentation change is skipped, and under `small` a change that is not production is; each skip shows in the ledger as `skipped-by-policy` with the rule that matched.
- [ ] Before the pilot, the test run's `turn.completed` event with the project key carries the token counts, recorded in this spec.
- [ ] Codex stores no sign-in or key: the Codex home folder that `rl-cross-review` uses holds no `auth.json`, the keyring holds no `Codex Auth` entry, and a `codex` provider that names no key, or whose key is missing from the keyring, refuses the run.
- [ ] A run refused with `project_spend_limit_exceeded` is recorded as `skipped-by-budget` (the OpenAI terms decision, B, and decision 8, B).
- [ ] Switching `provider` in `policy.toml` between `codex` and `http` (the HTTP adapter pointed at the local open-weight model server in the pilot) changes nothing else, and both runs produce JSON that validates against `findings-v1.json`.
- [ ] A provider answer that fails the schema makes the run `failed`, never a run with no findings.
- [ ] The `direct` engine splits a diff over the policy's size limit file by file and merges the findings into one document that validates against `findings-v1.json`; a part that fails makes the run `partial`, with its file in `coverage`.
- [ ] The HTTP adapter's `direct` engine, pointed at the local open-weight model server, returns JSON that validates against `findings-v1.json`, with `model_family: open-weight`.
- [ ] A run whose output does not name the pinned model has `model_confirmed: false` and `outcome: unconfirmed-model`; its findings keep the `grounded` value the engine computes, carry the notice that each is handled as an ungrounded finding is (listed, never acted on alone), and are kept out of the pilot's tally.
- [ ] A run through the policy's fallback has `fallback: true`, and a fallback of family `anthropic` carries the line "Fallback run, writer's family (Claude)" in its report and its `model_answered`; the policy tries the `anthropic` fallback only after the open-weight adapter has failed, and a failed Claude fallback makes the run `failed` for review by hand (the provider evaluation's decisions 4 and 5, answered B).
- [ ] A policy file edited in the clone changes nothing until the setup script installs it (decision 12, B); when the installed policy differs from `main` of `russetleaf-docs`, the `Pace:` line reports the mismatch.
- [ ] Under the `codex` adapter, `codex exec` runs only under `bubblewrap`, with an empty working folder, an empty home and only the binary, the answer schema and the Codex home mounted read-only, and a read of a file outside the folder fails (decision 13, A; `RealCodexConfinement`).
- [ ] No session bus reaches the confinement: no bus socket exists inside (neither the caller's nor `$XDG_RUNTIME_DIR/bus`), Codex's child has neither `DBUS_SESSION_BUS_ADDRESS` nor `XDG_RUNTIME_DIR`, and a bus client run inside reaches no bus (decision 23, A; `RealNoBusInConfinement`, once decision 18's profile is loaded). If the test run shows that Codex needs a bus to start, the run fails closed and decision 23's option C, the proxy with no `--talk`, goes to the operator as the fallback.
- [ ] The setup guide's Step 18 installs the Codex binary only after `cosign verify-blob` prints `Verified OK` against the pinned identity and issuer (decision 17, C).
- [ ] The Codex binary is `root:root 755 /usr/local/bin/codex`, and the `codex` adapter refuses a run with any other path, or with a binary not owned by root or writable by its group or others (decision 20, A).
- [ ] Under the Kiro adapter, `kiro-cli` runs under `bubblewrap` with an empty home directory and the clone read-only, its environment holds only the Kiro key, and a read of a file outside the clone (such as a file under the operator's home) fails (decision 11, A).
- [ ] A run the provider refuses for a usage limit is recorded as `skipped-by-budget`; the first such refusal in a five-hour window writes one notice to `open-items.md`, and a second in the same window writes none (decision 8, B).
- [ ] A production pull request whose review was skipped for a usage limit is marked "not reviewed by rl-cross-review (paused)" in the batched merge hand-off, nothing holds its approval, and when the window resets its review runs before any new run and the mark is cleared.
- [ ] A run in a clone outside the policy's repository list, the public repositories, is refused, `russetleaf-llm-summarizer` included while it is private (decision 4, A).
- [ ] No adapter process has a GitHub token in its environment, and no provider credential (the project key) appears on a command line (checked with the test suite's process capture).
- [ ] `rl-cross-review` has no code path that approves, merges or posts to GitHub under decision 9's option A.

## Risks and rollback

- **Wrong findings acted on:** every finding is advice, disputes go to the operator, and ungrounded findings are never acted on alone.
- **Prompt injection through the diff:** no GitHub token, no write access, no tools for the HTTP adapter's `direct` engine, a confinement for the `codex` adapter (decision 13) and the Kiro adapter (decision 11), marked untrusted blocks, schema validation; the worst case for the HTTP engines is a misleading finding, which the conflict flow catches.
- **A credential leak:** the revocation runbook; the harm is bounded by the project's hard limit and the prepaid credits with automatic reload off ($20, decision 22, A), less any slight overrun the provider allows.
- **The hard limit under the `standard` tier:** the brief's estimate puts the `standard` tier's runs at about $43 to $101 a month, above a $20 limit; the limit stops the runs, and the response is the notice on the first refusal and the week-one review of decision 22, which brings a new brief for a higher limit or a smaller tier only if the measured tokens per run call for one (decision 7), with skipped production reviews flagged and rerun first (decision 8).
- **No per-run token counts through Codex:** the cost cannot be computed for `codex` runs; the `direct` engine reads the API's own `usage` and stays available (the test run records which).
- **A compromised dependency:** the `direct` engine brings in neither PR-Agent nor the LiteLLM library (decision 1, D); the dependencies it and the other adapters do use are pinned by hash and updated through Renovate's reviewed pull requests.
- **The project's prompt weaker than PR-Agent's on large diffs:** the pilot weighs the `direct` engine's findings against the Claude `rl-agent-reviewer` agent's; if they disappoint, [I1-251](../../phase-1-russetleaf-dev/improvements.md#the-list) adds PR-Agent as an engine through the same adapter interface (about 2 agent hours).
- **Rollback:** remove `rl-cross-review` from the agents' definitions and uninstall it; delete the project key at OpenAI and remove its keyring item. Nothing else depends on it, since it gates nothing.
- **Scripts:** the installer's changes follow the [bash script standard](../../standards/bash.md); the programs are Python under `tools/`, with tests.

## Outcome

Filled in when the work is done.
