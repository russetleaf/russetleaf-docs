# ADR 1053: Open-source tools by default, and the recorded exceptions

- **Status:** Accepted
- **Date:** 2026-11-06
- **Applies to:** all repos, both sites, and the operator's workstation
- **Phase:** 1. Later phases apply the same rule to the tools they add.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** WPScan's exception now covers queries **weekly and on pull requests that change the plugin lock file**, one call for WordPress and one per plugin from WordPress's directory, about six a scan, within the free daily limit of 25 ([step 5.1 spec](../../specs/phase-1/5.1-wordpress-image.md#decisions), decision 4; [decision log](../plan.md#decision-log)).

> **Update (2026-12-29, ADR review):** the WPScan row's "Non-commercial use like this project's is allowed" was the agent's reading, not the operator's. WPScan's pricing page says "The WPScan API requires a paid license for commercial use" ([WPScan: "Pricing"](https://wpscan.com/pricing/), read 2026-12-29), and whether the project's use is commercial is a license question for the operator: decision 15 of the [step 5.1 spec](../../specs/phase-1/5.1-wordpress-image.md#decisions), pending.

> **Update ([Phase 2 decision log](../../phase-2-ai-mlops/plan.md#decision-log), 2026-12-29):** the rule covers **model weights the project downloads and runs**, such as Phase 2's self-hosted model, which therefore runs under an OSI-approved license (SmolLM3-3B, Apache-2.0, with Qwen3-4B-Instruct-2507 and Granite 3.3 2B Instruct as the alternatives). Hosted models reached through an API (Claude, Amazon Bedrock) stay in the exceptions below ([Phase 2 step 1.1 spec](../../specs/phase-2/1.1-summarizer-repo.md#decisions), decision 2, answered A by the operator).

> **Update ([decision log](../plan.md#decision-log), 2027-01-01):** **ChatGPT Plus, and the OpenAI models the Codex CLI reaches through it,** are added to the exceptions below as `rl-cross-review`'s first provider ([`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#decisions), decision 5, answered C by the operator). The AI provider evaluation's decision 4 (answered B by the operator, [pull request #1159](https://github.com/russetleaf/russetleaf-docs/pull/1159)) accepts a closed model only as an exception here, with a fallback order: an open-weight model first, then Claude, each Claude run marked with the model that answered, then review by hand, the fallback tested at each yearly review. The Codex CLI itself is open source (Apache-2.0), and `rl-cross-review`'s local open-weight model falls under this ADR's rule for downloaded weights. The same day, the operator's answer B to the spec's [OpenAI terms decision](../../specs/phase-1/rl-cross-review.md#the-openai-terms-decision) replaced ChatGPT Plus with the OpenAI API, with a project key and a hard spend limit; the exception below names the API.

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
| **Claude Code** and hosted models (Claude, Amazon Bedrock) | Proprietary | Open-weight models (Phase 2 runs one with llama.cpp) | How the project is built ([ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)), and the Phase 2 summaries' main model |
| **The OpenAI API** and the OpenAI models it serves, reached through the Codex CLI and `rl-cross-review`'s HTTP adapter (`rl-cross-review`'s provider; the Codex CLI itself is Apache-2.0) | A hosted, proprietary API and models | `rl-cross-review`'s local open-weight model server, its first fallback | A second verifier of a different model family from the Claude writer, as the AI provider evaluation prefers, usage-based under a monthly hard limit ([`rl-cross-review` spec](../../specs/phase-1/rl-cross-review.md#the-openai-terms-decision), the OpenAI terms decision). What limits the dependence: the fallback order of an open-weight model, then Claude marked as the writer's family, then review by hand, tested yearly; changing provider is one line of `rl-cross-review`'s policy; and `rl-cross-review` gates nothing, so no merge waits on OpenAI |
| **Google Authenticator** (only to set up GitHub's two-factor sign-in and GitLab's recovery codes, after which the entries are deleted, and for the uptime checker if codes are all it offers; not used for the AWS root user, [ADR 1056](1056-aws-root-mfa-two-security-keys.md)) | A proprietary app | **Aegis** (Android, GPL 3.0: no cloud sync, encrypted local backups) or **Ente Auth** (iOS, Android and desktop, AGPL 3.0: optional end-to-end-encrypted sync) | The operator's choice, with cloud sync on and the Google Account under Advanced Protection. Either alternative is a drop-in replacement if it is changed later |
| **Better Stack** (the external uptime checks, [design](../design.md#alerting-and-notifications-slack)) | A hosted, proprietary service | Uptime Kuma, Gatus (self-hosted) | Watching the site from outside needs a service outside the platform: a self-hosted checker on premises would go down with what it watches, and no hosted open-source checker offers a free plan with Slack (UptimeRobot's free plan has none). Its free plan is for personal projects, as this one is. The heartbeat service, healthchecks.io, is open source (BSD-3-Clause), and a different provider, so one outage cannot silence both checks |
| **WPScan** (WordPress plugin vulnerabilities) | Its CLI is under its own source-available license, and its vulnerability data comes from a commercial service with a free daily limit | None with the same coverage; Wordfence Intelligence offers a free (not open-source) vulnerability feed | Non-commercial use like this project's is allowed, and the free limit covers a weekly scan; revisit if the limit or terms change |

**Open core, used only for the open parts:** Infracost (the CLI is Apache 2.0; prices come from its free hosted pricing service), CrowdSec (the engine is MIT; the console and paid blocklists are not used), LiteLLM (the MIT core; not its enterprise features). **Copyleft licenses** such as the AGPL (Grafana, Loki, Tempo, k6) are open source; running unmodified copies puts no obligations on the project.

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

## Open items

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
- OpenAI: ["ChatGPT pricing"](https://chatgpt.com/pricing) (Plus, $20 a month), checked 2027-01-01
- OpenAI: ["API pricing"](https://developers.openai.com/api/docs/pricing) (`gpt-6.2-sol`, Standard tier), checked 2027-01-01
- OpenAI: ["Codex"](https://github.com/openai/codex) (the CLI's Apache-2.0 license), checked 2027-01-01
