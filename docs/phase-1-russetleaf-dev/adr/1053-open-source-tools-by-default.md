# ADR 1053: Open-source tools by default, and the recorded exceptions

- **Status:** Accepted
- **Date:** 2026-11-06
- **Applies to:** all repos, both sites, and the operator's workstation
- **Phase:** 1. Later phases apply the same rule to the tools they add.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** WPScan's exception now covers queries **weekly and on pull requests that change the plugin lock file**, one call for WordPress and one per plugin from WordPress's directory, about six a scan, within the free daily limit of 25 ([step 5.1 spec](../../specs/phase-1/5.1-wordpress-image.md#decisions), decision 4; [decision log](../plan.md#decision-log)).

> **Update (2026-12-29, ADR review):** the WPScan row's "Non-commercial use like this project's is allowed" was the agent's reading, not the operator's. WPScan's pricing page says "The WPScan API requires a paid license for commercial use" ([WPScan: "Pricing"](https://wpscan.com/pricing/), read 2026-12-29), and whether the project's use is commercial is a license question for the operator: decision 15 of the [step 5.1 spec](../../specs/phase-1/5.1-wordpress-image.md#decisions), pending.

> **Update ([Phase 2 decision log](../../phase-2-ai-mlops/plan.md#decision-log), 2026-12-29):** the rule covers **model weights the project downloads and runs**, such as Phase 2's self-hosted model, which therefore runs under an OSI-approved license (SmolLM3-3B, Apache-2.0, with Qwen3-4B-Instruct-2507 and Granite 3.3 2B Instruct as the alternatives). Hosted models reached through an API (Claude, Amazon Bedrock) stay in the exceptions below ([Phase 2 step 1.1 spec](../../specs/phase-2/1.1-summarizer-repo.md#decisions), decision 2, answered A by the operator).

> **Update ([decision log](../plan.md#decision-log), 2027-01-01):** at the operator's request, the one row "Claude Code and hosted models (Claude, Amazon Bedrock)" is replaced by a row for **Claude**, whose columns are written out in full under [The Claude exception](#the-claude-exception), and a row for **Amazon Bedrock**. Claude has been the project's coding agent since Phase 1 began. The decision is unchanged: both stay exceptions. The Anthropic account is on the **Ultra** plan, under the recorded configuration of the [security policy](../../security/policy.md#decisions)'s decision 1 (answered A by the operator on 2027-01-01, "A, a recorded configuration on the Ultra plan"). **ChatGPT Plus**, `rl-verify`'s provider, is added to the exceptions by [pull request #1171](https://github.com/russetleaf/russetleaf-docs/pull/1171) (`rl-verify`), not by this change, so it has no row here until that pull request merges.

## Context

The project's own code and documentation are GPL v3.0 ([ADR 1049](1049-licensing.md)), and it is published so others can read and reuse how the platform is built. Most of its tools are open source, but a review on 2026-11-06 found some that are not, or that have moved away from open source:

- **Terraform** moved to HashiCorp's source-available Business Source License in 2023; **OpenTofu** is the open-source fork.
- **Semgrep** moved features from its free Community Edition into its paid product in late 2024, and put its maintained rules under a license that is not open source; **Opengrep** is the open-source fork of the engine, maintained by several security companies.
- **LocalStack**, the planned AWS stand-in for tests, has changed its free-tier terms over time and moves features into paid tiers; the design's fallback, **MinIO**, cut back its free edition in 2025 (its web console removed, and free builds no longer published).
- **Material for MkDocs**, the theme of this documentation site, is open source (MIT) but reaches **end of life on May 5, 2027**; its team now builds **Zensical**, an open-source (MIT) successor that reads the same `mkdocs.yml`.

There was no rule for choosing between an open-source tool and one that is not, so these were found by chance.

## Decision

**The rule:** prefer tools under an **OSI-approved open-source license**. When a tool is not open source, or its license changes, either switch to an open-source alternative or add the tool to the exceptions below with the reason it is kept. A tool that is open source at its core but sells extra features (open core) is fine when only the open parts are used.

**Switches made now** (nothing that uses them has been built yet):

| Was | Now | License | Notes |
|---|---|---|---|
| Terraform | **OpenTofu** | MPL 2.0 | [ADR 1052](1052-opentofu-instead-of-terraform.md) |
| Semgrep Community Edition | **Opengrep** | LGPL 2.1 | The same engine and rule syntax, installed by the setup script with `mise`. Rules: the project's own, plus outside rule sets only where their license allows it (Semgrep's maintained rules are not open source). |
| LocalStack (with MinIO and ElasticMQ as the fallback) | **Moto** in server mode | Apache 2.0 | One container (`motoserver/moto`) stands in for S3, SQS and Secrets Manager in the ci tests and the local Compose environment; no account or token. The setup script no longer installs a LocalStack CLI. |
| Material for MkDocs (with MkDocs) | **Zensical** | MIT | Reads the existing `mkdocs.yml`; `zensical build --strict` fails on broken pages and anchors, as `mkdocs build --strict` did (checked on this site). Pinned in `requirements-docs.txt`. |

**Recorded exceptions:**

| Tool or service | Why it is not open source | Open-source alternative | Why it is kept |
|---|---|---|---|
| **GitHub** (repos, Actions, GHCR, code scanning) | A hosted service | Forgejo, GitLab Community Edition | Free for public repos and the integrations the pipeline relies on ([ADR 1030](1030-github-actions-ci.md)); the GitLab mirror of every repo limits the dependence |
| **AWS**, **Cloudflare**, **Google** (sign-in), **Google Workspace** (the project's identity and mail, [ADR 1059](1059-google-workspace-identity.md)) | Hosted services | Self-hosted equivalents | The platform is built on them by design ([ADR 1019](1019-aws-multi-account-sra.md)); their free tiers cover most of it |
| **Slack**, and **Amazon Q Developer** (AWS notifications into Slack) | Hosted services | Mattermost, Zulip | Free, with phone notifications and the integrations already in use; a self-hosted chat server would be one more thing to keep running, and would be down when the cluster is |
| **Claude** (Anthropic): Claude Code with its subagents and hooks, the Anthropic account it signs in with, and the Claude models; in Phase 2 also the Claude Code GitHub Action and Claude Haiku 5.5 on Amazon Bedrock | Proprietary: Claude Code's license reserves all rights, Anthropic's terms forbid reverse engineering it, and the project uses the models as a hosted service, through Anthropic's API or Amazon Bedrock ([The Claude exception](#the-claude-exception)) | Open-source agent harnesses (Aider, OpenCode, OpenHands), with a hosted model or with an open-weight coding model such as Qwen3-Coder run locally | The coding agent that builds every phase ([ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)), whose permission settings and hooks carry the project's guardrails. The instructions stay tool-neutral, so the dependence is limited; whether an open-source harness is a practical replacement is an open item for the operator ([The Claude exception](#the-claude-exception)) |
| **Amazon Bedrock** (Phase 2) | A hosted service, whose models (Claude Haiku 5.5, Amazon Nova Lite) are proprietary | Open-weight models (Phase 2 runs SmolLM3-3B with llama.cpp) | The Phase 2 summaries' main model, behind the LiteLLM gateway, which can fall back to the self-hosted model ([Phase 2 design](../../phase-2-ai-mlops/design.md)) |
| **Google Authenticator** (only to set up GitHub's two-factor sign-in and GitLab's recovery codes, after which the entries are deleted, and for the uptime checker if codes are all it offers; not used for the AWS root user, [ADR 1056](1056-aws-root-mfa-two-security-keys.md)) | A proprietary app | **Aegis** (Android, GPL 3.0: no cloud sync, encrypted local backups) or **Ente Auth** (iOS, Android and desktop, AGPL 3.0: optional end-to-end-encrypted sync) | The operator's choice, with cloud sync on and the Google Account under Advanced Protection. Either alternative is a drop-in replacement if it is changed later |
| **Better Stack** (the external uptime checks, [design](../design.md#alerting-and-notifications-slack)) | A hosted, proprietary service | Uptime Kuma, Gatus (self-hosted) | Watching the site from outside needs a service outside the platform: a self-hosted checker on premises would go down with what it watches, and no hosted open-source checker offers a free plan with Slack (UptimeRobot's free plan has none). Its free plan is for personal projects, as this one is. The heartbeat service, healthchecks.io, is open source (BSD-3-Clause), and a different provider, so one outage cannot silence both checks |
| **WPScan** (WordPress plugin vulnerabilities) | Its CLI is under its own source-available license, and its vulnerability data comes from a commercial service with a free daily limit | None with the same coverage; Wordfence Intelligence offers a free (not open-source) vulnerability feed | Non-commercial use like this project's is allowed, and the free limit covers a weekly scan; revisit if the limit or terms change |

**Open core, used only for the open parts:** Infracost (the CLI is Apache 2.0; prices come from its free hosted pricing service), CrowdSec (the engine is MIT; the console and paid blocklists are not used), LiteLLM (the MIT core; not its enterprise features). **Copyleft licenses** such as the AGPL (Grafana, Loki, Tempo, k6) are open source; running unmodified copies puts no obligations on the project.

### The Claude exception

Claude, Anthropic's coding agent and models, has built the project since Phase 1 began: Claude edits the repos through Claude Code, and the operator reviews every change and does all work on hardware and accounts ([ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)). The row above gives each column in short; this section gives each in full.

**What is used:**

- **Claude Code,** the CLI, on the operator's workstation, installed from Anthropic's signed apt repository by the setup script ("Claude Code publishes signed apt, dnf, and apk repositories."; [Advanced setup](https://code.claude.com/docs/en/setup#install-with-linux-package-managers)), with its subagents (the `prep`, `reviewer`, `scanner` and `verifier` agents in `.claude/agents/`) and its hooks (`tools/claude_*_hook.py`, configured in `.claude/settings.json`), as the [agent setup README](../../agents/README.md) lists them.
- **The Anthropic account** that Claude Code signs in with, whose usage windows the pacing is built on (`CLAUDE.md`, "Pacing and usage"; `tools/claude_usage.py`). It is on Anthropic's **Ultra** plan, a consumer plan, at $200 a month, with its model-improvement (data-use) setting off, checked at each quarterly review: the recorded configuration of the [security policy](../../security/policy.md#decisions)'s decision 1, answered A by the operator on 2027-01-01. The price is in the design's cost table and the overview's monthly total, in the development budget of [ADR 1072](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/phase-1-russetleaf-dev/adr/1072-project-budgets.md), merged in [pull request #1174](https://github.com/russetleaf/russetleaf-docs/pull/1174) on 2027-01-01 ([improvement I1-249](../improvements.md#the-list), done).
- **The Claude models** that Claude Code calls through Anthropic's API.
- **In Phase 2:** the **Claude Code GitHub Action** in `russetleaf-llm-summarizer` and `russetleaf-gitops` ([Phase 2 plan](../../phase-2-ai-mlops/plan.md#step-11b-agent-workspace-and-guardrails), step 1.1b), and **Claude Haiku 5.5** on Amazon Bedrock as the summaries' main model, reached through AWS under AWS's terms ([Phase 2 design](../../phase-2-ai-mlops/design.md)).

**Why it is not open source:**

- **Claude Code's license reserves every right:** its repository's license file reads "© Anthropic PBC. All rights reserved. Use is subject to Anthropic's Commercial Terms of Service." ([`anthropics/claude-code` license](https://github.com/anthropics/claude-code/blob/main/LICENSE.md)). No OSI-approved license is offered.
- **Anthropic's terms forbid what an open-source license allows:** the Commercial Terms say "Customer may not and must not attempt to [...] reverse engineer or duplicate the Services" ([Commercial Terms of Service](https://www.anthropic.com/legal/commercial-terms), section D.4); the Consumer Terms forbid "To decompile, reverse engineer, disassemble, or otherwise reduce our Services to human-readable form, except when these restrictions are prohibited by applicable law", and say "The Services are owned, operated, and provided by us" ([Consumer Terms of Service](https://www.anthropic.com/legal/consumer-terms), sections 3 and 10). Anthropic's Claude Code page assigns the Consumer Terms to its "Free, Pro, Max, and Ultra" plans and the Commercial Terms to "Team, Enterprise, and API users" ([Data usage](https://code.claude.com/docs/en/data-usage)); the project's account is on the Ultra plan, so the Consumer Terms govern its use.
- **The models are a hosted service:** the project uses them through Anthropic's API or Amazon Bedrock, and Anthropic's Claude Code page says "Claude Code runs locally. To interact with the LLM, Claude Code sends data over the network." ([Data usage](https://code.claude.com/docs/en/data-usage)); the project downloads no Claude weights, so the rule for downloaded weights in the Update of 2026-12-29 does not apply to them.

**Open-source alternatives:**

- **Agent harnesses:** Aider ("aider is AI pair programming in your terminal", Apache-2.0, which "can connect to almost any LLM, including local models"; [Aider](https://github.com/Aider-AI/aider)), OpenCode ("The open source coding agent.", MIT; [OpenCode](https://github.com/anomalyco/opencode)) and OpenHands, which its README calls "The self-hosted developer control center for coding agents and automations", one that "can connect to multiple 'agent backends'" (MIT; [OpenHands](https://github.com/OpenHands/OpenHands)). The README of Aider names Claude among its models ("Aider works best with Claude 3.7 Sonnet, DeepSeek R1 & Chat V3, OpenAI o1, o3-mini & GPT-4o,"), so it can run against a hosted model as well as against a local one.
- **Open-weight coding models,** which one of those harnesses can run locally: Qwen3-Coder ([Qwen3-Coder](https://github.com/QwenLM/Qwen3-Coder)), whose smaller instruction-tuned model is published under Apache-2.0, and whose model card says "For local use, applications such as Ollama, LMStudio, MLX-LM, llama.cpp, and KTransformers have also supported Qwen3." ([its model card](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct)); llama.cpp is the runtime Phase 2 already uses.

**Why it is kept:**

- **Technical:** the project's working method is built on it. [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) names Claude Code "as the coding agent, used interactively on the workstation, where its permission settings enforce the rules below", and the four defined agents and the hooks the [agent setup README](../../agents/README.md) lists are Claude Code's subagent and hook features; a replacement harness would need each rebuilt and tested again.
- **Security:** the guardrails that hold every time run in Claude Code's hooks and permission settings: `tools/claude_guard_hook.py` enforces Git over SSH with the security keys, refuses reads of credential files and refuses `gh pr merge` on a production change, and `permissions.deny` in `.claude/settings.json` backs it ([agent setup README](../../agents/README.md#hooks)). These hooks are written for Claude Code, so a change of harness would mean rebuilding and testing them again in the new tool, or resting on GitHub's side of the [agent merge gate](../../specs/phase-1/agent-merge-gate.md) alone. Anthropic's published assurance (SOC 2 Type II and ISO/IEC 27001 among it) is recorded in the [supplier register](../../security/suppliers.md).
- **Operational:** the pacing runs background agents to the usage windows, with a stop before each limit and a scheduled resume, so background agents keep working while the operator is away (`CLAUDE.md`, "Pacing and usage"); `tools/claude_usage.py` and `tools/claude_open_items_hook.py` enforce it. The work that needs no decision goes on while the operator answers the next one (`CLAUDE.md`, "Agents and waiting").

**What limits the dependence:**

- **Everything the agents use is plain Markdown and code in Git:** the plans, specs, ADRs, standards and decision log are in the repos, mirrored to GitLab ([ADR 1060](1060-github-organization-and-gitlab-group.md)), and none is held in a Claude service; a session's memory is never the only place a rule lives ([ADR 1068](1068-agent-instruction-layers.md)).
- **The shared rules are in `AGENTS.md`,** "a format most coding agents read, so the choice of tool can change without rewriting them" ([ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)); Codex, for one, reads it: "Codex reads `AGENTS.md` files before doing any work." ([OpenAI: "Custom instructions with AGENTS.md"](https://learn.chatgpt.com/docs/agent-configuration/agents-md)).
- **The layers of [ADR 1068](1068-agent-instruction-layers.md) keep the Claude-only part small and separate:** only what Claude Code alone can follow is in `CLAUDE.md`, below its `@AGENTS.md` import; procedures are tool-neutral skills in `.agents/skills/`; and the rules a program checks are hooks and CI checks whose docstrings and tests describe them, so a new tool would replace `CLAUDE.md` and the Claude Code hooks, and keep the rest.
- **The boundary is on GitHub, not in the tool:** the `main` rulesets, the required checks and the `merge-gate` check hold for any agent or person, whatever harness they use ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md)).
- **If Anthropic's service is lost,** the work goes on by hand with the same rules and checks, or Claude Code runs through Amazon Bedrock in the Organization, a change that needs a recorded decision ([supplier register](../../security/suppliers.md)); Anthropic's Claude Code pages list Amazon Bedrock as a provider, turned on with `CLAUDE_CODE_USE_BEDROCK` ("`CLAUDE_CODE_USE_BEDROCK` must be 1."; [Data usage](https://code.claude.com/docs/en/data-usage#default-behaviors-by-api-provider)).

## Alternatives considered

- **No rule; judge each tool when it is chosen:** less process, but it is how Terraform and Semgrep were picked without their licenses being weighed.
- **Open source only, with no exceptions:** consistent, but it would mean self-hosting the code host, chat and sign-in, and giving up the AWS services the design is built on.
- **Keep the switched tools until they cause a problem** (as improvements for after go-live): less work now, but every config, workflow and runbook written in the meantime would have to be changed later; nothing using them exists yet.

## Consequences

- The tools the project runs are open source, except the exceptions above, each with its reason in one place.
- **Zensical is young** (version 0.0.x, pinned): a release may change behavior, so updates go through Renovate's pull requests and the docs CI, and Material for MkDocs remains a fallback until its end of life.
- **Opengrep does not get Semgrep's maintained rules,** so the SAST rules are the project's own plus open rule sets; coverage depends on keeping them current.
- **Moto covers fewer AWS details than LocalStack** in some services; the ci tests use only S3, SQS and Secrets Manager, which it supports well.
- Every new tool, in any phase, is checked against the rule, and a license change in an existing tool is handled the same way (switch, or add an exception).

## When to revisit

- A recorded exception gains a practical open-source replacement, or its terms change (for example, WPScan's free limit).
- A switched tool falls behind: Opengrep stops tracking new language versions, Moto lacks an AWS feature the tests need, or Zensical stalls before Material for MkDocs' end of life.
- For Claude: Anthropic's terms, its data-use policy or its usage limits change (added 2027-01-01, pending the operator's confirmation).

## Open items

- Whether an open-source harness (Aider, OpenCode or OpenHands, under [The Claude exception](#the-claude-exception)) run against a hosted model is a practical replacement for Claude Code, which would meet the first trigger under [When to revisit](#when-to-revisit), is for the operator to decide; this ADR does not judge it.
- Phase 1 step 0.2: confirm the S3 offload plugin works against Moto's S3 endpoint (it replaces the LocalStack-or-MinIO choice).
- Phase 1 step 5.1: Opengrep in CI, with the project's rules and any outside rule set whose license allows it.
- Phase 1 step 5.4: the ci tests against Moto.

## References

- HashiCorp: ["HashiCorp adopts Business Source License"](https://www.hashicorp.com/en/blog/hashicorp-adopts-business-source-license), checked 2026-12-27
- OpenTofu: ["FAQ"](https://opentofu.org/faq/), checked 2026-12-27
- OpenTofu: ["OpenTofu lets you declaratively manage your cloud infrastructure"](https://github.com/opentofu/opentofu), checked 2026-12-27
- Semgrep: ["Important updates to Semgrep OSS"](https://semgrep.dev/blog/2024/important-updates-to-semgrep-oss/), checked 2026-12-27
- Opengrep: ["Opengrep: the most advanced open source SAST engine"](https://www.opengrep.dev/), checked 2026-12-27
- LocalStack: ["LocalStack Pricing"](https://www.localstack.cloud/pricing), checked 2026-12-27
- MinIO: ["MinIO is a high-performance, S3 compatible object store"](https://github.com/minio/minio), checked 2026-12-27
- Material for MkDocs: ["Zensical: A modern static site generator built by the Material for MkDocs team"](https://squidfunk.github.io/mkdocs-material/blog/2025/11/05/zensical/), checked 2026-12-27
- Zensical: ["Migrate from MkDocs"](https://zensical.org/compatibility/configuration/), checked 2026-12-27
- Moto: ["Non-Python SDK's / Server Mode"](https://docs.getmoto.org/en/latest/docs/server_mode.html), checked 2026-12-27
- Better Stack: ["Pricing"](https://betterstack.com/pricing), checked 2026-12-27
- UptimeRobot: ["Slack integration for uptime alerts"](https://uptimerobot.com/integrations/slack-integration/), checked 2026-12-27
- Healthchecks.io: ["Open-source cron job and background task monitoring service"](https://github.com/healthchecks/healthchecks), checked 2026-12-27
- WPScan: ["Pricing"](https://wpscan.com/pricing/), checked 2026-12-27
- WPScan: ["WPScan Public Source License"](https://github.com/wpscanteam/wpscan/blob/master/LICENSE), checked 2026-12-27
- Aegis: ["A free, secure and open source app for Android to manage your 2-step verification tokens"](https://github.com/beemdevelopment/Aegis), checked 2026-12-27
- Ente: ["Ente Auth: Open source 2FA authenticator, with E2EE backups"](https://ente.com/auth/), checked 2026-12-27
- Infracost: ["Cloud cost intelligence for AI coding agents"](https://github.com/infracost/cli), checked 2026-12-27
- CrowdSec: ["Open-source IDS/IPS, WAF and bot detection for Linux, Windows, Docker and Kubernetes"](https://github.com/crowdsecurity/crowdsec), checked 2026-12-27
- BerriAI: ["LiteLLM license"](https://github.com/BerriAI/litellm/blob/main/LICENSE), checked 2026-12-27
- Grafana Labs: ["Grafana, Loki, and Tempo will be relicensed to AGPLv3"](https://grafana.com/blog/2021/04/20/grafana-loki-tempo-relicensing-to-agplv3/), checked 2026-12-27
- Grafana Labs: ["k6: A modern load testing tool, using Go and JavaScript"](https://github.com/grafana/k6), checked 2026-12-27
- Anthropic: ["claude-code/LICENSE.md"](https://github.com/anthropics/claude-code/blob/main/LICENSE.md), checked 2027-01-01
- Anthropic: ["Commercial Terms of Service"](https://www.anthropic.com/legal/commercial-terms) (section D.4), checked 2027-01-01
- Anthropic: ["Consumer Terms of Service"](https://www.anthropic.com/legal/consumer-terms) (sections 3 and 10), checked 2027-01-01
- Anthropic: ["Data usage"](https://code.claude.com/docs/en/data-usage) (which terms govern each plan, where data goes, and the Amazon Bedrock provider), checked 2027-01-01
- Anthropic: ["Advanced setup"](https://code.claude.com/docs/en/setup#install-with-linux-package-managers) (the signed apt repository), checked 2027-01-01
- OpenAI: ["Custom instructions with AGENTS.md"](https://learn.chatgpt.com/docs/agent-configuration/agents-md), checked 2027-01-01
- Aider: ["aider is AI pair programming in your terminal"](https://github.com/Aider-AI/aider), checked 2027-01-01
- OpenCode: ["The open source coding agent."](https://github.com/anomalyco/opencode), checked 2027-01-01
- OpenHands: ["The self-hosted developer control center for coding agents and automations"](https://github.com/OpenHands/OpenHands), checked 2027-01-01
- Qwen: ["Qwen3-Coder"](https://github.com/QwenLM/Qwen3-Coder) and ["`Qwen/Qwen3-Coder-30B-A3B-Instruct`"](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct) (Apache-2.0), checked 2027-01-01
