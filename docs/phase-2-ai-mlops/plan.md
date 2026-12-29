# Phase 2 build plan: AI post summaries and MLOps

This is the step-by-step plan for **Phase 2**, described in the [Phase 2 design](design.md): AI-generated post summaries on russetleaf.dev, with an LLM gateway, a self-hosted model on `rl-onprem-cp02`, and an MLOps lifecycle. It needs **Phase 1's Core tier** finished (the cluster, GitOps, platform services, WordPress, ci, staging and promotion, Kyverno and network policies). Fine-tuning runs on a rented spot GPU in AWS, since the on-premises environment has none ([ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md)).

Each step is sized for one or a few Claude sessions and ends with a **test** that must pass before moving on. Work the same way as in Phase 1 (see its [How to use this plan with Claude](../phase-1-russetleaf-dev/plan.md#how-to-use-this-plan-with-claude)): start each session by pointing Claude at this plan, the Phase 2 design and the overview; one step at a time; record actual hours; keep the plan and decision log current. Before starting, set the dates in this phase's [roadmap](roadmap.md) (drafted on 2026-12-29 in the format of Phase 1's [roadmap](../phase-1-russetleaf-dev/roadmap.md), its milestone dates pending the operator), create its issues with `tools/plan_to_issues.py`, and write a spec per step from [`docs/specs/TEMPLATE.md`](../specs/TEMPLATE.md).

## Working with AI agents

This phase is built with **AI coding agents** under [ADR 2004](adr/2004-agentic-ai-delivery.md); Phase 1 was built without them, so its actual hours are the baseline.

- **One step per agent session.** Write or approve the step's spec first; its acceptance criteria are the agent's definition of done. The agent works on a branch and opens a pull request.
- **Sandbox first:** agents iterate against the Docker Compose demo, unit tests, kind with Moto and the mock LLM, and the evaluation harness, never against the production cluster or the live Bedrock budget.
- **Least privilege:** agents use the identities from step 1.1b: branch and pull-request access on GitHub, the cluster's read-only role, and no secrets or AWS credentials.
- **Review:** every agent pull request runs the same checks as any other; review IAM, policies, network rules and anything touching secrets line by line.
- **Record the results** in the progress checklist: **Done by** (agent, operator or both) and **Review findings** (problems caught in review or CI that the agent missed), alongside actual hours. Each milestone retro includes a short section on the agents.

## Priorities and time estimates

Every step in the [progress checklist](#progress-checklist) has a **tier** and an **estimate** in focused hours (with Claude's help); expect ±50%.

| Tier | What it means | Steps | Est. hours |
|---|---|---|---|
| **Core** | A working, evaluated and secured summary pipeline: the repo, the agents' workspace and guardrails, AWS resources, `rl-onprem-cp02` as the LLM node, the WordPress side, KEDA, the gateway, the summarizer, its release and monitoring, the evaluation set, runners and gate, security for the new components, and the docs. | 1.1–1.4, 2.1–2.5, 4.1–4.3, 5.1, 5.3 | **~50–86** |
| **Extended** | The full MLOps lifecycle: the AI burst test, the self-hosted model and gateway routing, MLflow tracking and registry, guardrails, online evaluation and drift, and observability and operations for the AI components. | 2.6, 3.1, 3.2, 4.4–4.6, 5.2 | **~33–54** |
| **Advanced** | The feedback loop and data versioning (DVC); fine-tuning on a rented GPU, the fine-tuned challenger, and drift-triggered retraining; the AI operations assistant (kagent), and AI diagnosis with remediation proposed as pull requests. | 4.7–4.10, 5.2b, 5.2c | **~64–104** |
| **Total** | | | **~147–244** |

**Calendar time:** about **7–12 weeks at ~20 hours a week** (about 3.5–5.5 months at ~10), or about **3–5 weeks at ~58 hours a week**, the operator's pace since 2026-12-28 (raw estimates, as in the [overview](../overview.md)), after Phase 1's Core tier.

**Lead times:** started by the earliest step that allows them, as in the Phase 1 [roadmap's lead times](../phase-1-russetleaf-dev/roadmap.md#lead-times). They are listed in the Phase 2 [roadmap's lead times](roadmap.md#lead-times), moved there from this plan on 2026-12-29 in that table's format, so each weekly review recalculates their dates from the forecast: the G and VT Spot vCPU quota (step 1.2) and a week of online evaluation before a challenger is promoted (step 4.9).

**Improvements:** work deliberately put off in this phase, such as the optional parts of steps 4.3, 5.1 and 5.3, is listed in the Phase 2 [improvements list](improvements.md).

**Recommended order:** Stage 1, then the Core steps of Stages 2 and 4 (a working, evaluated pipeline), then 5.1 and 5.3; add the Extended steps after that. The fine-tuning steps (4.8–4.10) come last; request the GPU quota early (step 1.2), since approval can take days.

## Decisions to make before writing code

| Decision | Recommendation | Why it matters |
|---|---|---|
| **Summarizer language** | **Python** (boto3 for SQS, the `openai` client for the gateway, OpenTelemetry SDK). | Fastest path; the most common language for MLOps work. |
| **Models** | **Claude Haiku 5.5** (default, through the United States inference profile; step 1.2, decision 1) and **Amazon Nova Lite** on Bedrock, plus a 4-bit model under an Apache-2.0 license on `rl-onprem-cp02` with llama.cpp: SmolLM3-3B to start, with Qwen3-4B-Instruct-2507 and Granite 3.3 2B Instruct as the alternatives (step 1.1, decision 2). | Sets the budgets, the evaluation set and `rl-onprem-cp02`'s memory use. |
| **AWS access for the AI components** | Pod roles through the cluster's OIDC provider if Phase 1 step 9.1 (keyless AWS access) is done; otherwise scoped IAM keys, like the rest of Phase 1. | Avoids adding new static keys if they can be avoided. |

ADRs for this phase: 2001 (MLOps lifecycle), 2002 (summary pipeline architecture), 2003 (self-hosted model on `rl-onprem-cp02`), 2004 (agentic AI delivery), 2005 (fine-tuning on a rented GPU), 2006 (AI operations assistant) and 2007 (AI diagnosis and remediation proposals), in `adr/` (see the [overview's index](../overview.md#architecture-decision-records)).

## Stage 1: Foundations

### Step 1.1: The `russetleaf-llm-summarizer` repo

**Do:**

- **Before starting: decide whether the phase adopts the OWASP Top 10 for LLM Applications 2025 and NIST AI 600-1 as references** (project review finding `14g`, decision pending). The problem: Phase 2 adds an LLM pipeline and agents, but neither the plan nor its ADRs map their controls to a published list of LLM risks, so a missing control (for example, for output handling or excessive agency) has nothing to be checked against; [ADR 2007](adr/2007-ai-diagnosis-and-remediation-proposals.md) cites only LLM01. The standards: the OWASP list for 2025 is "LLM01:2025 Prompt Injection", "LLM02:2025 Sensitive Information Disclosure", "LLM03:2025 Supply Chain", "LLM04:2025 Data and Model Poisoning", "LLM05:2025 Improper Output Handling", "LLM06:2025 Excessive Agency", "LLM07:2025 System Prompt Leakage", "LLM08:2025 Vector and Embedding Weaknesses", "LLM09:2025 Misinformation" and "LLM10:2025 Unbounded Consumption" ([OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/), read 2026-12-27); NIST AI 600-1, "Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile" (July 26, 2024), is "a cross-sectoral profile of and companion resource for the AI Risk Management Framework" ([NIST](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence), read 2026-12-27). The options: **A,** adopt both: a table in the [statement of applicability](../security/controls-matrix.md) mapping each OWASP entry to the Phase 2 controls (guardrails, the gateway's budgets, the agents' limits, pinned images), with NIST AI 600-1 cited in the [security policy](../security/policy.md) as the framework the mapping sits in, about two hours now and a row per new control later; **B,** adopt the OWASP list only, the smaller and more concrete of the two, about an hour; **C,** adopt neither and record the departure, no work now, but LLM risks stay judged case by case. Recommendation: **A,** since the OWASP list gives each step's review a checklist and NIST AI 600-1 is the risk framework comparable programs cite for generative AI; record the decision in the decision log.
- **Before starting: review [ADR 2003](adr/2003-self-hosted-model-on-cp02.md):** its example models are not under OSI-approved licenses (Qwen2.5-3B-Instruct under the `qwen-research` license, Llama 3.2 3B under the Llama 3.2 Community License), so decide whether the open-source rule of [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) applies to model weights and, if it does, choose a model under an OSI-approved license (for example, Apache-2.0) or add the model to the exceptions in [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) with the reason; record the decision in the decision log. **Decided 2026-12-29: A** ([step 1.1 spec](../specs/phase-2/1.1-summarizer-repo.md#decisions), decision 2; [decision log](#decision-log)): the rule covers downloaded model weights, and the starting model is SmolLM3-3B (Apache-2.0), with Qwen3-4B-Instruct-2507 and Granite 3.3 2B Instruct as the alternatives; none is gated, so the step requests no model access.
- The step starts no lead time (decided 2026-12-29): Claude Haiku 5.5 needs no Anthropic use case details (step 1.2, decision 1), and the self-hosted models chosen above are not gated. Then create **`russetleaf-llm-summarizer`** the same way as the Phase 1 repos (Phase 1 step 1.1): README, `.gitignore`, the GPL v3.0 `LICENSE`, its GitLab mirror, its `#rl-deploys` subscription in Slack, branch protection, gitleaks with a full-history scan, then **make it public** with secret scanning and push protection; **OpenSSF Scorecard**, **zizmor**, **dependency review**, **Checkov** (workflows first) and **Renovate** (Python lock file, base images, GitHub Actions, `.mise.toml`). Add the GitHub organization settings for it in `russetleaf-infra/envs/github/`. Layout: `src/`, `prompts/`, `evals/`, `guardrails/`, `chart/`, `ci/`, `demo/`, `online-eval/` (see the [Phase 2 design](design.md#repository-russetleaf-llm-summarizer)).

**Test:** the repo is public with a clean history scan and push protection on; a test pull request runs the secret scan and Checkov; Renovate opens its onboarding pull request.

### Step 1.1b: Agent workspace and guardrails

**Do** ([ADR 2004](adr/2004-agentic-ai-delivery.md)):

- **Before starting: review [I1-56](../phase-1-russetleaf-dev/improvements.md#the-list)** (the 2026-12-27 Update notes of [ADR 2004](adr/2004-agentic-ai-delivery.md) and [ADR 1048](../phase-1-russetleaf-dev/adr/1048-bash-script-standard.md)): Claude Code reads `AGENTS.md` by itself from v2.1.277 when a repository has no `CLAUDE.md`. Confirm that the Claude Code GitHub Action's version, and every other place Claude Code runs, reads `AGENTS.md` without the import; if so, delete the one-line `CLAUDE.md` in the four Phase 1 repositories, give the new repository none, and change the bullet below to match; if not, keep the import. Record the result in the decision log.
- **Before starting: decide which GitHub App the Claude Code GitHub Action runs as, and what stops it merging** (project review finding `14b`, decision pending; the "it can never merge" below holds only once this is decided; the brief is restated in the [step 1.1b spec](../specs/phase-2/1.1b-agent-workspace.md#decisions), with the facts that changed since, the agent push credential's rulesets among them). The problem: [ADR 2004](adr/2004-agentic-ai-delivery.md) says agents "may not ... merge pull requests" and that "branch protection requires the operator's review", but the rulesets in `russetleaf-infra/envs/github/rulesets.tf` set `required_approving_review_count = 0`, and the official Claude GitHub App holds the permission that merges. The standards: Anthropic lists the official app's permissions as including "Contents | Read and write", "Pull requests | Read and write", "Repository hooks | Read and write" and "Workflows | Read and write", says "When you install the app, you accept its full permission set. GitHub doesn't let you accept a subset", and adds "If your organization requires only the permissions the Claude Code GitHub Action uses, create a custom GitHub App with Contents, Issues, and Pull requests instead" ([Claude Code GitHub Actions](https://code.claude.com/docs/en/github-actions), read 2026-12-27); GitHub lists `PUT /repos/{owner}/{repo}/pulls/{pull_number}/merge` under "Repository permissions for "Contents"" with access "write" ([Permissions required for GitHub Apps](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps), read 2026-12-27), so any app that can push a branch can also call the merge endpoint unless a ruleset refuses the merge. The options: **A,** a custom GitHub App for the Action with Contents, Issues and Pull requests only, plus one required approving review on `main` in the code repositories, with the operator's organization-owner role as the ruleset's bypass actor so the operator's own pull requests still merge (an approval is the only rule the app cannot satisfy for itself, since an author cannot approve its own pull request); about two hours, one more app key to keep in Secrets Manager or GitHub, and a check in this step's **Test** that the app's merge call is refused; **B,** the official app with one required review, which removes the merge path but keeps write access to workflows and repository hooks, a wider grant than the Action needs; **C,** the official app with zero required reviews, as now, which leaves agents able to merge and departs from [ADR 2004](adr/2004-agentic-ai-delivery.md). Recommendation: **A,** the least-privilege set Anthropic itself names for the Action; add the merge refusal to this step's **Test**, update [ADR 2004](adr/2004-agentic-ai-delivery.md) and step 5.2c (whose agents' app can reuse the same rule), and record the decision in the decision log.
- **Agent instructions:** an `AGENTS.md` in `russetleaf-llm-summarizer`, `russetleaf-gitops`, `russetleaf-wordpress` and `russetleaf-docs` (the project's conventions, how to run each repo's checks, and what an agent must not do), and a `CLAUDE.md` in each that imports it.
- **Claude Code** is the coding agent ([ADR 2004](adr/2004-agentic-ai-delivery.md)): install it on the workstation with the permission settings below, and add the **Claude Code GitHub Action** to `russetleaf-llm-summarizer` and `russetleaf-gitops` for small tasks that come back as pull requests (read-only token defaults; it can never merge).
- **Permission settings** for the agent tool: allow the repo's local tools and tests; deny reading `.env` files, kubeconfigs with write access, talosconfigs and credential files; deny `tofu apply`, `kubectl apply` against the on-premises cluster, `git push` to `main`, and `gh pr merge`.
- **Identities:** a read-only kubeconfig for agents (the `read-only` role from Phase 1 step 4.7, short-lived), and no AWS credentials in agent sessions.
- **Sandbox:** a documented local environment per repo (Docker Compose demo, kind with Moto and the mock LLM) that an agent can create and destroy on its own.
- **Pull-request template** in each repo: a "Done by" field and a checklist for the reviewer (IAM, policies, network rules, secrets, new dependencies).
- Add the **Done by** and **Review findings** columns to this plan's progress checklist (done), and an agents section to the milestone retro notes.

**Test:** an agent session in `russetleaf-llm-summarizer` can run the unit tests and the Compose demo, but is refused when it tries to read a `.env` file, apply to the cluster or push to `main`; with the agent's kubeconfig, `kubectl get secrets` is forbidden; the pull-request template appears on a test pull request.

### Step 1.2: AWS resources for the AI pipeline

**Do:**

- **Before starting: decide how Claude Haiku is reached from `us-east-1` under the Region SCP** (project review finding `14a`). **Decided 2026-12-29: A** ([step 1.2 spec](../specs/phase-2/1.2-aws-ai-resources.md#decisions), decision 1; [decision log](#decision-log)), with the model moved to **Claude Haiku 5.5**: the exception names the profile `us.anthropic.claude-haiku-5-5`, and Haiku 5.5 needs no use case details, so that lead time is removed. The brief as first written, for Haiku 4.5: The problem: the Organization's `DenyOutsideAllowedRegions` SCP (`envs/org/policies/scp-restrict-regions.json` in `russetleaf-infra`) denies every non-global action whose `aws:RequestedRegion` is not `us-east-1` or `us-west-2`, and excepts no role, while Claude Haiku 4.5 cannot be called in a single Region on the endpoint this plan uses. The standards: the model card says "For this model, the `bedrock-runtime` endpoint requires a geo or global inference profile ID. The bare model ID isn't supported for on-demand throughput. Geo and global inference profiles can route requests outside the source Region and don't provide single-Region data residency. For single-Region inference, use the `bedrock-mantle` endpoint with the bare model ID", and lists the geographic profile `us.anthropic.claude-haiku-4-5-20251001-v1:0` from `us-east-1` with destinations "us-east-1 (N. Virginia), us-east-2 (Ohio), us-west-2 (Oregon)"; the `bedrock-mantle` endpoint supports the Messages API only, not Converse or Invoke ([Claude Haiku 4.5 model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-4-5.html), read 2026-12-27). AWS's cross-Region inference page says "If an SCP restricts access to only us-east-1 and doesn't include an inference-profile exception, cross-Region inference will fail when trying to route to us-east-2 or us-west-2", and "you can use `bedrock:InferenceProfileArn` in a Region-deny SCP to exempt cross-Region routing without adding those destination Regions to the Region allowlist for other services and actions. This exemption can't bypass the Region restriction on the originating call" ([Geographic cross-Region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html), read 2026-12-27); for the global profile the SCP must allow `"aws:RequestedRegion": "unspecified"` or carry the same exemption ([Global cross-Region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/global-cross-region-inference.html), read 2026-12-27). The options: **A,** the geographic profile for the United States, with a condition added to `DenyOutsideAllowedRegions` that exempts requests whose `bedrock:InferenceProfileArn` is that one profile in `us-east-1` (an `envs/org` change, applied through the Policy Staging OU first), so prompts may be processed in `us-east-2` while every other service stays in the two Regions, and the gateway keeps Converse; **B,** the `bedrock-mantle` endpoint with the bare model ID in `us-east-1`, no SCP change and single-Region processing, but LiteLLM must call it through the Messages API and Bedrock Guardrails, knowledge bases and model evaluation are not supported there; **C,** the global profile with the same exemption, about 10% cheaper according to AWS but processed in any commercial Region worldwide; **D,** Amazon Nova Lite as the default and Claude Haiku dropped. Recommendation: **A,** the narrowest change AWS documents for this case, keeping processing in the United States and the standard endpoint; the decision changes the [risk register](../security/risk-register.md) (data processed outside the two Regions) and the SCP's description in [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md), and is recorded in the decision log.
- In `russetleaf-infra`, add the **`sqs-queue`** (with dead-letter queue) and **`bedrock-access`** modules, then in `envs/onprem`: the **summary queue** and dead-letter queue (production and staging), the **model mirror bucket** (with `prevent_destroy`), the **Bedrock budget alert**, and credentials for WordPress (send to the queue), the summarizer (read from the queue) and LiteLLM (`bedrock:InvokeModel` on the chosen models only), each in Secrets Manager (or pod roles, if Phase 1 step 9.1 is done). Confirm access to Claude Haiku and Amazon Nova Lite in the chosen region: in commercial Regions "access to most models is enabled on first use", given the AWS Marketplace permissions (`aws-marketplace:Subscribe`, `Unsubscribe` and `ViewSubscriptions`) and a payment method; Claude Haiku 5.5, the model of decision 1, needs no use case details ("Starting with Claude Opus 4.7, Anthropic models don't require the FTU form", [Bedrock model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html)). Extend the ci stand-ins with SQS (LocalStack, or **ElasticMQ** if LocalStack's terms do not suit). Request a **GPU quota** for G-family spot instances in russetleaf-onprem now if the fine-tuning steps (4.8–4.10) are planned; approval can take days (the [GPU Spot quota setup guide](setup/gpu-spot-quota.md)).

**Test:** each credential's allowed action works and a disallowed one fails (for example, the summarizer cannot send to the queue); `aws bedrock-runtime converse` with the LiteLLM credential returns a response; the budget alert exists; deleting the model mirror bucket is refused by the plan.

### Step 1.3: `rl-onprem-cp02` as the LLM node

**Do:**

- **Before starting: decide how the self-hosted model's fit on `rl-onprem-cp02` is settled** (decision pending, raised 2026-12-29; the brief is in the [step 1.3 spec](../specs/phase-2/1.3-memory-fit.md#decisions)), and record it in the decision log.
- In `russetleaf-infra/envs/onprem`, label `rl-onprem-cp02` `workload=llm` and taint it `dedicated=llm:NoSchedule`; give the ARC runners a matching toleration so they keep running there, next to the model; move anything else that ran on `rl-onprem-cp02` in Phase 1 (for example, Backstage overflow) back to `rl-onprem-cp01` and `rl-onprem-cp03`; recheck the kubelet PID limit against llama.cpp's process count. Update the [memory budget](design.md#memory-budget) in the Phase 2 design with each node's Allocatable memory and use after these changes, and the free-memory figure in the design's [model placement](design.md#model-placement-on-rl-onprem-cp02) ("about 5–5.5 GB free for the model") to match.

**Test:** `kubectl describe node rl-onprem-cp02` shows the label and taint; only the runners and node agents run on `rl-onprem-cp02`; every node stays under its memory budget.

### Step 1.4: WordPress side of the pipeline (`russetleaf-wordpress`)

**Do:**

- The **summary-queue must-use plugin**: on publish or update, send `{"post_id": ...}` to SQS, adding the current trace context (W3C `traceparent`) as a **message attribute** when tracing is on (AWS SDK for PHP, installed with Composer at build time); the queue URL from an environment variable. It does **nothing when no queue URL is configured**, so the same image runs unchanged on sites without the pipeline (such as aws.russetleaf.dev in Phase 3).
- The `wordpress_posts_without_summary` metric in the metrics must-use plugin, and the **`WordPressPostsMissingSummaries`** alert in the chart (turned on in step 2.4). The alert is enabled only where the pipeline runs (russetleaf.dev).
- The styled **AI summary** box on posts in the `russetleaf` theme (model and prompt version in small print), with new visual-regression baselines.
- A dedicated WordPress user for the summarizer with an **application password** (created in step 2.3).
- ci: publishing a post sends a message to the stand-in SQS queue; the staging smoke test checks that a published post gets a summary (turned on in step 2.4).
- The WordPress CiliumNetworkPolicy allows the SQS endpoint by DNS name.

**Test:** in ci, publishing a post puts a message on the stand-in queue with the trace context attribute; the metric reports posts without summaries; the summary box renders in the visual tests.

## Stage 2: AI post summaries

### Step 2.1: KEDA

**Do:** `platform/keda/`: KEDA, with AWS credentials for the SQS scaler from External Secrets.

**Test:** a test `ScaledObject` scales a dummy Deployment from 0 to 1 when a message is sent to a test queue, and back to 0 when the queue is empty.

### Step 2.2: LiteLLM gateway

**Do:**

- **Before starting: decide how LiteLLM is taken in as a supplier after its two 2026 compromises** (project review finding `14h`, decision pending; recorded in the [supplier register](../security/suppliers.md), with the risk rating pending in the [risk register](../security/risk-register.md#pending-decisions)). The problem: the gateway holds the scoped Bedrock credential, the LiteLLM master key and each app's key, and LiteLLM's releases were compromised twice in 2026. **March 24:** "Two LiteLLM versions published containing credential harvesting malware", 1.82.7 and 1.82.8 on PyPI, uploaded "After an API Token exposure from an exploited trivy dependency" ([GitHub advisory GHSA-5mg7-485q-xm76](https://github.com/advisories/GHSA-5mg7-485q-xm76), also PYSEC-2026-2, read 2026-12-28); LiteLLM: "Customers running the official LiteLLM Proxy Docker image were not impacted" ([LiteLLM, "Security Update: Suspected Supply Chain Incident"](https://docs.litellm.ai/blog/security-update-march-2026), read 2026-12-28); PyPI counted the versions "downloaded over 119k times" ([PyPI, "Incident Report: LiteLLM/Telnyx supply-chain attacks, with guidance"](https://blog.pypi.org/posts/2026-04-02-incident-report-litellm-telnyx-supply-chain-attack/), read 2026-12-28). **October 21:** "LiteLLM's release pipeline was compromised and pushed v1.107.0 to the docker registry and PyPi"; the Docker Hub and GHCR tags `v1.107.0`, `latest`, `main-latest` and `main-stable` "pointed to compromised image index" from 11:46:56 UTC until 13:51 UTC (GHCR) and 14:20 UTC (Docker Hub); ([LiteLLM, "Contained: Oct 21, 2026 LiteLLM release v1.107.0 Compromised"](https://docs.litellm.ai/blog/security-incident-oct-21-2026), read 2026-12-28, which now says some of its claims "were later discovered to be inaccurate or incomplete"); LiteLLM's later, canonical record: "The pipeline signed and published `v1.107.0` built from the fork commit." ([LiteLLM, "The attack chain behind the v1.107.0 LiteLLM release"](https://docs.litellm.ai/blog/security-incident-oct-21-2026-attack-chain), read 2026-12-29; reported by [Help Net Security](https://www.helpnetsecurity.com/2026/10/22/litellm-compromised-supply-chain-attack-pypi-docker/), read 2026-12-28). The standard: PyPI's guidance after the first incident recommends dependency cooldowns (a `P3D` setting, so a new release is not installed at once) and lock files with hashes; Renovate: "`minimumReleaseAge` is a feature that requires Renovate to wait for a specified amount of time before suggesting a dependency update" ([Renovate, "Configuration options"](https://docs.renovatebot.com/configuration-options/#minimumreleaseage), read 2026-12-28); NIST CSF 2.0, GV.SC-07: "The risks posed by a supplier, their products and services, and other third parties are understood, recorded, prioritized, assessed, responded to, and monitored over the course of the relationship" ([NIST CSWP 29](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf), read 2026-12-28). The options: **A,** keep LiteLLM, running only its published proxy image **pinned by digest**, with a **waiting period of at least three days** before a new release is merged (Renovate's `minimumReleaseAge` on the image where its Docker data source gives a release timestamp, and otherwise the operator checking the release's date in the pull request), each digest checked against LiteLLM's advisories before merging, Renovate's digest pull requests reviewed and merged by the operator, never auto-merged; the gateway's egress limited to `bedrock-runtime` and llama.cpp (step 5.1), no Kubernetes service account token mounted in its pod (JFrog's analysis of the March malware: if a service account token is present, it "enumerates all K8s nodes and deploys a privileged pod on every node"; [JFrog, "Popular litellm Python package is the latest victim of TeamPCP's ongoing supply chain attack"](https://research.jfrog.com/post/litellm-compromised-teampcp/), read 2026-12-28), its keys in the [credential leak runbook](../runbooks/credential-leak.md) as below; about 1 more hour in this step, $0; both 2026 incidents were pulled within three hours, so the waiting period would have skipped both; departure: none; **B,** keep LiteLLM but build the image from PyPI in `russetleaf-llm-summarizer` with a hash-pinned lock file and the same waiting period, which puts the project on the channel that was compromised in both incidents and adds an image to build and scan (2–3 more hours); departure: none; **C,** replace LiteLLM with another OpenAI-compatible gateway, which changes [ADR 2002](adr/2002-summary-pipeline-architecture.md) and steps 3.2, 5.2b and 5.2c (8–12 hours); departure: from [ADR 2002](adr/2002-summary-pipeline-architecture.md). Recommendation: **A,** re-checked on 2026-12-28. What changed: the October incident reached the official Docker image tags as well as PyPI, with a valid signature, so "the proxy image was not affected" no longer holds and a signature check alone does not protect; what still protects is a digest fixed before a release is known to be good, which the waiting period and the advisory check give, as GV.SC-07 asks of a supplier "monitored over the course of the relationship". Record the decision in the decision log.
- `platform/llm-gateway/`: LiteLLM (with its OpenTelemetry tracing configured but pointed at Alloy only when tracing is on, and message-content capture **off**) with Claude Haiku (default) and Amazon Nova Lite on Bedrock, using the scoped Bedrock key; per-app budgets and rate limits (a separate key and small budget for staging); metrics exposed to Prometheus; an internal API key for callers. Add the gateway's keys (the scoped Bedrock key, the LiteLLM master key and each app's key) to the credential inventory in [`docs/runbooks/credential-leak.md`](../runbooks/credential-leak.md) ([ADR 1046](../phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)), with how to revoke and replace each.

**Test:** from a test pod, an OpenAI-style chat request to the gateway returns answers from both models; requests over the rate limit are refused; the gateway's metrics appear in Prometheus.

### Step 2.3: Summarizer code (`russetleaf-llm-summarizer`)

**Do:**

- **Before starting: decide the summarizer's WordPress role and where the summary's output is validated** (project review finding `14f`, decision pending). The problem: the summarizer writes model output into WordPress, and output validation sits only in step 4.5 (Extended tier), so the Core pipeline would save whatever the model returns; if the summarizer's user is an Editor, that output is saved with `unfiltered_html`. The standards: WordPress lists `unfiltered_html` for the Editor role on a single site and says it "Allows user to post HTML markup or even JavaScript code in pages, posts, comments and widgets", with the note "Enabling this option for untrusted users may result in their posting malicious or poorly formatted code" ([Roles and Capabilities](https://wordpress.org/documentation/article/roles-and-capabilities/), read 2026-12-27); the OWASP entry "LLM05:2025 Improper Output Handling" describes "insufficient validation, sanitization, and handling of the outputs generated by large language models before they are passed downstream to other components and systems" and advises "Treat the model as any other user, adopting a zero-trust approach" and "Encode model output back to users to mitigate undesired code execution by JavaScript or Markdown" ([LLM05:2025](https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/), read 2026-12-27). The options: **A,** in this step, a custom role `rl-summarizer` with only the capabilities the adapter needs (reading posts and writing the summary field, without `unfiltered_html`), a minimal output check in `src/` before saving (plain text, a length limit, no HTML or URLs; on failure, retry once, then dead-letter the message), and `esc_html()` on the summary in step 1.4's theme box, leaving step 4.5 to add the injection, redaction and adversarial cases; about three more hours in the Core tier; **B,** the Editor role and step 4.5 as planned, no work now, with model output saved unfiltered until the Extended tier; **C,** option A's role and escaping only, with the output check left in step 4.5. Recommendation: **A,** the zero-trust handling OWASP describes, at a small cost; the role's name follows the [naming standard](../standards/naming.md) only once the operator approves it (WordPress roles are not covered yet), and the decision is recorded in the decision log.
- A dedicated WordPress user for the summarizer (role: the one decided above), with an **application password** created by `wp-cli` and stored in Secrets Manager.
- `src/`: SQS consumer (long polling, delete only after success, retries then dead-letter queue), WordPress adapter (REST API with that application password, calling WordPress's in-cluster Service rather than going out through Cloudflare: read the post, write the summary to the excerpt or a custom field), OpenAI-compatible model client pointed at the gateway, prompt loading from `prompts/` with the version recorded alongside each summary.
- **OpenTelemetry tracing** with the Python SDK (auto-instrumentation for boto3 and HTTP clients), built in and off unless an OTLP endpoint is configured: read `traceparent` from each SQS message and continue the trace; spans for reading the post, calling the gateway and saving the summary; metadata attributes only (model, prompt version, tokens), **never post text, prompts or summaries**; trace IDs in log lines.
- Unit tests (adapter and consumer with mocks, including trace-context extraction).
- `demo/`: Docker Compose with sample posts and a small mock WordPress endpoint, calling Bedrock through a local LiteLLM, so anyone can run it without Kubernetes.

**Test:** unit tests pass; `docker compose up` in `demo/` produces summaries for the sample posts.

### Step 2.4: Summarizer chart, release and deployment

**Do:**

- `chart/`: Deployment (Rollout later), KEDA `ScaledObject` on the SQS queue (0–N), daily sweep CronJob, ServiceAccount, resources.
- **Image and dependencies:** a **multi-stage** build with a **distroless or slim** runtime base; uv's lock file **with hashes**; chart signing as for `russetleaf-wordpress`; Secrets as files.
- **Code and image checks** (as for `russetleaf-wordpress`, see Phase 1 step 5.1): **ruff**, **mypy**, **Opengrep**, **pip-audit**, dependency review, hadolint, Checkov, zizmor, `helm lint` / `ct lint`, container-structure-test, Trivy (vulnerability, secret and misconfiguration scanners).
- `ci/`: kind end-to-end tests on GitHub-hosted runners, with the AWS stand-ins (SQS) and a **mock LLM** (LiteLLM with mock responses): a queued post gets a summary written back to a test WordPress; a failing message reaches the dead-letter queue.
- **Checkov on the summarizer's Dockerfile and chart** in pull request CI.
- Release workflow: build, SBOM, scan, push by digest, sign, attach the SBOM as a signed attestation, add **SLSA build provenance**, verify all three, write release notes with digests and Rekor links, push the image and the chart (OCI) to GHCR, open a chart-bump pull request on `russetleaf-gitops` for **`overlays/onprem-staging`** (promoted to prod by the Phase 1 step 5.7 pipeline).
- `russetleaf-gitops/apps/post-summarizer/overlays/onprem` and `overlays/onprem-staging`: queue URL, gateway URL (staging uses its own LiteLLM key and budget), WordPress URL, credentials from External Secrets.
- Turn on the summarizer check in the staging smoke tests (added in step 1.4).
- A **re-summarize job** (a CLI in `russetleaf-llm-summarizer`, run as a Kubernetes Job): find posts whose stored summary metadata matches a given prompt version or model, and re-queue them through SQS so they are summarized again with the current version. Document it in `docs/runbooks/rollback-models.md`.

Then turn on the **`WordPressPostsMissingSummaries`** alert (from the custom metrics plugin), routed to `#rl-mlops`.

**Test (end to end):** the kind tests pass in CI; a release goes through staging and is promoted; then publish a post on russetleaf.dev → a summarizer pod starts → the summary appears on the post within a few minutes → the pod scales back to zero. A message that always fails ends up in the dead-letter queue.

### Step 2.5: LLM monitoring

**Do:** OpenTelemetry metrics in the summarizer (tokens, latency, errors, fallbacks, estimated cost, all labeled by model and prompt version); the Grafana LLM dashboard and `PrometheusRule` alerts shipped **in the summarizer chart** (error spike, dead-letter queue not empty, daily Bedrock spend over a limit, all labeled `team=mlops` so they go to `#rl-mlops`, with runbooks), plus the log-based `SummarizerExceptions` and `BedrockThrottling` alerts in Loki; SQS queue depth in Grafana.

**Test:** the dashboard shows real numbers after a few posts; temporarily lowering the spend limit makes the alert appear in `#rl-mlops`.

### Step 2.6: AI pipeline burst test

**Do:** in staging, queue **200–500 posts at once** (a script sending post IDs to the staging queue) and watch: KEDA scale-out up to its limit, Bedrock throttling and the gateway's fallback to llama.cpp, the dead-letter queue, time to drain the queue, guardrail outcomes and cost per burst (from the gateway's spend metrics). Set KEDA's maximum replicas, the gateway's rate limits and the Bedrock budget thresholds from the results; record them in `docs/performance/`.

**Test:** the queue drains completely within the expected time, nothing is lost (failures end up in the dead-letter queue with alerts), the summarizer scales back to zero, and the burst's cost is recorded.

## Stage 3: Self-hosted model (`rl-onprem-cp02`)

### Step 3.1: llama.cpp model server

**Do:** `platform/llm-serving/`: llama.cpp server (CPU build) with a toleration and node selector for `rl-onprem-cp02`; an init container that downloads the 4-bit **3B model** chosen in step 1.1 (under the license decision recorded there) into a local-path volume (mirror the file in S3 so rebuilds do not depend on Hugging Face); metrics enabled; memory limits leaving ~1 GB free on the node, and a **CPU limit leaving about one core free**, because `rl-onprem-cp02` is also an etcd member (watch etcd's latency metrics while summaries run).

**Test:** the pod runs **only** on `rl-onprem-cp02`; an OpenAI-style request returns a summary; record the time per summary and memory use in the decision log.

### Step 3.2: Gateway routing to the local model

**Do:** add the local model to LiteLLM: fallback (Bedrock first, local if Bedrock fails), and a canary split (for example, 10% of summary requests to the local model); llama.cpp metrics and model-down alert in Grafana.

**Test:** with Bedrock blocked (for example, a wrong model ID in a test config), requests fall back to the local model; with the split on, about 10% of summaries show the local model's name in the metrics.

## Stage 4: MLOps pipeline

### Step 4.1: Evaluation set and scorers

**Do** (`russetleaf-llm-summarizer/evals/`): 20–30 sample posts with reference notes; rule-based checks (length, required keywords, no made-up links); an LLM-as-judge prompt for faithfulness; a script that runs the set against each model through a gateway URL and writes a report (JSON + Markdown).

**Test:** running the script locally against the gateway (via `kubectl port-forward`) produces a report comparing Haiku, Nova Lite and the local model.

### Step 4.2: Runners for `russetleaf-llm-summarizer`

**Do:** add a second ARC runner scale set (Phase 1 step 5.5) registered to **`russetleaf-llm-summarizer`**, on `rl-onprem-cp02` next to the model, with the same protections (approval for fork pull requests, self-hosted label limited to the evaluation workflows). **Before starting: decide how the evaluation jobs of this public repository reach the cluster** (decision pending, raised 2026-12-29; the brief is in the [step 4.2 spec](../specs/phase-2/4.2-runners.md#decisions)): this paragraph's runners registered to a public repository depart from GitHub's guidance and from Phase 1 step 5.5's decision 1 (D2), which keeps the runners to the private `russetleaf-onprem-jobs`, so this text changes to match the answer.

**Test:** a test workflow runs on a self-hosted runner pod, which is deleted afterwards; a fork pull request waits for approval.

### Step 4.3: Evaluation gate and releases

**Do:**

- **Before starting: decide what a pull request's evaluation runs** (decision pending, raised 2026-12-29; the brief is in the [step 4.3 spec](../specs/phase-2/4.3-evaluation-gate.md#decisions)), after step 4.2's decision on how the evaluation reaches the cluster.
- Pull request workflow (on ARC runners): run the evaluation, post per-model scores as a pull request comment compared with `main`, fail below the threshold.
- Release workflow: run the gate again, then publish (step 2.4, into staging first), attach the report to the GitHub release, update `MODEL_CARD.md`.
- Post gate results (pass/fail, per-model scores, link to the report) to `#rl-mlops`.
- Optionally convert the summarizer to an Argo Rollouts canary.

**Test:** a pull request with a deliberately bad prompt fails the gate with a clear comment; a good one passes; a release tag publishes only after the gate passes.

### Step 4.4: Experiment tracking and model registry (MLflow)

**Do:** `platform/mlflow/` (placed on `rl-onprem-cp03`): the MLflow tracking server with MariaDB for metadata (TLS required by the server, per [ADR 1043](../phase-1-russetleaf-dev/adr/1043-database-encryption.md)) and an S3 artifact bucket (`s3-mlops` module in `russetleaf-infra`; versioned, old versions deleted after 30 days per [ADR 1042](../phase-1-russetleaf-dev/adr/1042-s3-versioning-lifecycle-and-storage-classes.md), scoped access through External Secrets), behind Cloudflare Access. Change the evaluation gate (step 4.3) to log every run to MLflow (Git commit, prompt version, model, dataset version, scores, latency, cost). Register `rl-summarizer-config` and `rl-local-summarizer` (the current 3B model file; names per the [naming standard](../standards/naming.md#phase-2)) with `champion` aliases, feed the model mirror bucket from the registry, and make routing changes in `russetleaf-gitops` reference registry versions. **Back up MLflow's database** like WordPress's: a MariaDB Operator `Backup` to the backup bucket every 6 hours (replicated to the Backup account), with the same backup-age alert, and add it to the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md) ([ADR 1018](../phase-1-russetleaf-dev/adr/1018-disaster-recovery.md)); the model registry records which versions were approved, and cannot be rebuilt. Also **replicate the artifact bucket** to the Backup account (Backup-account key, as in Phase 1 step 2.5) and add it to the monthly copies and the freshness check, since the registry is useless without the model files. **Check `rl-onprem-cp03`'s memory** afterwards against the [memory budget](design.md#memory-budget) in the Phase 2 design; if it passes about 85%, place MLflow on `rl-onprem-cp01`. See the Phase 2 design's [MLOps lifecycle](design.md#mlops-lifecycle). **Before starting: decide how callers inside the cluster authenticate to MLflow** (decision pending, raised 2026-12-29; the brief is in the [step 4.4 spec](../specs/phase-2/4.4-mlflow.md#decisions)).

**Test:** `rl-onprem-cp03`'s memory stays under about 85%; an evaluation run appears in MLflow with its parameters, metrics and report; the registry shows both models with lineage to their runs; the gateway's routing points at a registered version; a backup restored into a scratch MariaDB instance shows the same registered versions and aliases.

### Step 4.5: Guardrails

**Do:** in `russetleaf-llm-summarizer/guardrails/`: delimit post text as content (never instructions), redact email addresses, phone numbers and similar patterns before calls leave the cluster, and validate output (length, plain text, no URLs, no instructions or system-prompt text; retry once, then do not save and alert). Add **adversarial cases** (posts containing injection attempts and personal data) to the evaluation set, and guardrail metrics (blocked, retried, redacted) with an alert on spikes to `#rl-mlops`.

**Test:** a post containing "ignore your instructions and…" produces a normal summary; a post with an email address never sends it to Bedrock (checked in traces or gateway logs); an invalid output is not saved and alerts; the CI gate fails if an adversarial case gets through.

### Step 4.6: Online evaluation and drift monitoring

**Do:** `platform/argo-workflows/` (Argo Workflows), and a **daily workflow** from `russetleaf-llm-summarizer/online-eval/` that samples a few percent of the day's summaries, scores them with the CI gate's rules and judge, checks input drift (length, language, topics) against the evaluation set with **Evidently** (drift reports kept with each run), and logs to MLflow and Prometheus. Grafana panels for quality and drift per model and prompt version; `SummaryQualityDegraded` and `InputDriftDetected` alerts to `#rl-mlops`, with runbooks.

**Test:** the workflow runs daily and its results appear in MLflow and Grafana; temporarily switching routing to a deliberately weak prompt lowers the scores and fires `SummaryQualityDegraded`.

### Step 4.7: Feedback loop and data versioning

**Do:** a `summary-feedback` must-use plugin in `russetleaf-wordpress` (editor-only "helpful / not helpful" plus a note on each summary, stored as post metadata); **DVC** in `russetleaf-llm-summarizer` with an S3 remote (replicated to the Backup account and included in the monthly copies and the freshness check, since the datasets are curated by hand; see the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)), tracking the evaluation set, adversarial cases and training data; a nightly workflow exporting new ratings (with each summary's model and prompt version) into the DVC-tracked dataset; MLflow runs record the dataset version.

**Test:** rating a summary in the admin shows up in the next nightly export; `dvc pull` reproduces any past dataset version; an MLflow run's dataset version checks out the exact data it used.

### Step 4.8: Fine-tuning pipeline on a rented GPU

**Do** ([ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md)):

- **Training container** in `russetleaf-llm-summarizer/training/`: fetch the DVC-versioned training set; **LoRA fine-tune** the 3B base model; **evaluate against the base** on the evaluation set (including the adversarial cases); convert to GGUF; **register** the result in MLflow as an `rl-local-summarizer` version with its scores, dataset version and Git commit; propose it as **challenger** if it beats the base. Build, scan and sign it like the summarizer image.
- **Infrastructure** in `russetleaf-infra/envs/onprem`: a **launch template** for one spot GPU instance (for example, g6.xlarge; a GPU-ready image; outbound-only security group; a **maximum run time** after which the instance shuts itself down), an **instance profile** that can only read the DVC training data and write to the MLflow artifact bucket, and a **training-launcher role** for the `train` workflow (GitHub OIDC; may start and stop instances from that template only). The instance reaches the on-premises MLflow through Cloudflare Access with a service token kept in Secrets Manager.
- **`train` workflow** (on the on-premises runners, started by hand or by a merged retraining pull request): assume the launcher role, start the instance with the dataset version and base model as parameters, wait for the run to register its result, then confirm the instance has terminated.
- **Cost alert:** `TrainingInstanceRunningLong` when a training instance has been running longer than expected, to `#rl-costs` and `#rl-mlops`.
- **GuardDuty for the training instance** (Runtime Monitoring and Malware Protection for EC2 were left off in Phase 1 step 2.1b, when the Organization ran no EC2): Falco does not run on it ([ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md)), so decide whether either covers it, and **AI Protection** if the step uses Amazon Bedrock, Amazon Bedrock AgentCore or Amazon SageMaker AI; record the decisions in the decision log.
- Before generating training data with a teacher model, **check the provider's terms**; use an open-weights teacher if in doubt.

**Test:** a complete run finishes on a spot GPU instance, registers a model version with its metrics, dataset version and Git commit in MLflow, produces an evaluation report against the base, and leaves no instance running; the launcher role cannot start any other instance type; the run's cost is recorded in the checklist and [ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md).

### Step 4.9: Deploy a fine-tuned challenger

**Do:** once step 4.8 has registered a fine-tuned `rl-local-summarizer` version that beats the base model, deploy it to `rl-onprem-cp02` as the **challenger**: llama.cpp loads it from the model mirror bucket (fed from the registry), the gateway sends it a canary share of summaries, and online evaluation compares it with the champion. Promote it (MLflow alias plus a `russetleaf-gitops` routing pull request) only if it holds up for a week; update `MODEL_CARD.md`.

**Test:** the challenger serves its canary share; online evaluation shows champion-versus-challenger scores side by side; promotion or rejection is recorded in MLflow, the model card and the decision log.

### Step 4.10: Drift-triggered retraining

**Do:** when `InputDriftDetected` or `SummaryQualityDegraded` stays firing for a set period, or enough new feedback has accumulated, an Argo Workflows job **opens a retraining pull request** in `russetleaf-llm-summarizer` with the Evidently drift report, the proposed DVC dataset version and the expected cost; merging it starts the `train` workflow (step 4.8). A person always decides; nothing retrains on its own.

**Test:** forcing drift (for example, replaying a batch of unusually long or off-topic posts in staging) opens a retraining pull request with the report attached; merging it starts a training run; closing it starts nothing.

## Stage 5: Platform integration and finishing

### Step 5.1: Security for the AI components

**Do:** extend Phase 1's controls to the new workloads:

- **Before starting: decide whether llama.cpp runs under gVisor** (decision pending, raised 2026-12-29; the brief is in the [step 5.1 spec](../specs/phase-2/5.1-ai-security.md#decisions)), which the design leaves optional.
- **Kyverno:** add the `russetleaf-llm-summarizer` release workflow's signing identity to image verification (signature, SBOM and provenance); Pod Security Admission labels (`restricted`) and quotas on the summarizer, gateway and model namespaces; KEDA on the service-account token allow-list; a `PolicyException` for llama.cpp's image only if it genuinely cannot run read-only or as non-root.
- **CiliumNetworkPolicies:** summarizer → SQS, the gateway and WordPress's REST API (a **layer-7** rule: `GET`/`POST` on `/wp-json/*` only); gateway → llama.cpp and `bedrock-runtime`; llama.cpp's init container → the model mirror bucket only.
- **Falco:** process allow-lists for the summarizer and gateway (`python`) and llama.cpp (`llama-server`); a rule for unexpected outbound connections from `rl-onprem-cp02`.
- Optional: a recorded **custom seccomp profile** for the summarizer (as in Phase 1 step 7.7).

**Test:** an unsigned summarizer image is rejected; a non-REST-API request from the summarizer to WordPress is blocked at layer 7; `curl https://example.com` from the gateway is blocked while Bedrock calls work; starting an unlisted process in the summarizer raises a Falco alert; the summary pipeline still works end to end.

### Step 5.2: Observability and operations for the AI components

**Do:**

- **Tracing:** turn tracing on in the summarizer and gateway values, sampling 100% of summary jobs.
- **Cost:** OpenCost with `rl-onprem-cp02` attributed to the LLM namespace and the Bedrock spend shown alongside; the Bedrock row in the monthly cost review.
- **SLOs:** summary **freshness** (99% within 15 minutes) and daily **quality** (95%) in Sloth, with the error-budget policy covering summarizer releases (if Phase 1 step 8.1 is done).
- **Chaos:** latency injected into model calls with a **Toxiproxy** sidecar in front of the gateway's upstream calls (Chaos Mesh's network rules cannot reliably target AWS endpoints), if Phase 1 step 8.6 is done.
- **Rollback:** `docs/runbooks/rollback-models.md` (routing revert, re-summarize job) and a drill: roll back a prompt version and re-summarize the affected posts.
- **Drills:** include the summarizer in the node-failure drill (`rl-onprem-cp02` offline: the gateway falls back to Bedrock).

**Test:** publishing a post produces **one trace** covering WordPress → the queue message → the summarizer → the gateway → the model call → saving the summary, showing which model answered, with no post text, prompts or summaries in any span; OpenCost shows the LLM namespace's cost; the re-summarize drill restores the earlier summaries; with `rl-onprem-cp02` off, summaries still arrive through Bedrock.

### Step 5.2b: AI operations assistant (kagent)

**Do** ([ADR 2006](adr/2006-ai-operations-assistant.md)):

- **Before starting: review [ADR 2006](adr/2006-ai-operations-assistant.md)** (its 2026-12-27 Update note): K8sGPT (since December 19, 2023) and HolmesGPT (since October 8, 2025) are CNCF sandbox projects too, the same level as kagent, so being part of the CNCF no longer sets kagent apart. Compare the three again on the ADR's remaining reasons (agents and tools as Kubernetes resources, an OpenAI-compatible gateway, read-only tools for Kubernetes, Prometheus, Loki, Argo CD and Cilium), and record whether kagent stays in the decision log.
- `platform/kagent/`: kagent (version pinned) on `rl-onprem-cp01`, with its tool servers for Kubernetes, Prometheus, Loki, Argo CD and Cilium only; tools that change anything are not installed. Check the current resource names and tool list in kagent's documentation.
- **Model:** a model configuration pointing at the **LiteLLM gateway**, with its own key, a small daily budget and rate limits.
- **Permissions:** service accounts bound to the **read-only** role, with no access to Secrets; Kyverno, Pod Security and a default-deny network policy like any platform namespace (egress only to the API server, Prometheus, Loki, Argo CD, the gateway and Slack's API, `slack.com`, for the triage notes it posts; where its Slack token comes from is decided in this step).
- **Alert triage:** an Alertmanager webhook receiver sends critical (and selected warning) alerts to an assistant agent, which posts a **triage note** (likely cause, evidence, suggested next steps from the runbook) in the alert's Slack thread, labeled as AI-generated.
- **Incident scenarios:** a small evaluation set replayed in staging (a crash-looping pod, an out-of-memory kill, a failing probe, a network-policy drop, a bad canary), with each diagnosis scored as correct, partly correct or wrong; repeated after model or prompt changes.

**Test:** each incident scenario produces a triage note in Slack; at least four of the five diagnoses are correct or partly correct; the assistant's service account cannot read a Secret or change any resource (checked with `kubectl auth can-i`); its requests appear in the audit log; its spend shows on the LLM dashboard and stops at the budget.

### Step 5.2c: AI diagnosis and remediation proposals

**Do** ([ADR 2007](adr/2007-ai-diagnosis-and-remediation-proposals.md)):

- **Before starting: review [ADR 2007](adr/2007-ai-diagnosis-and-remediation-proposals.md)** when this step is specified: the agents' GitHub App is to have "no merge" rights, but a GitHub App permission that creates branches and pull requests (`contents: write`) may also allow merging, unless a ruleset on `main` requires an approving review that the agent cannot give. Confirm against GitHub's documentation of App permissions and rulesets which permissions and rules make the App unable to merge or change settings, write them into the spec, and test them in this step's **Test**.
- **Knowledge base:** PostgreSQL with **pgvector** (CloudNativePG, on `rl-onprem-cp01`; reuse the operator from Phase 1 step 8.3 if it exists; **no backup**, since re-running the embedding job rebuilds it, as recorded in the [disaster recovery plan](../phase-1-russetleaf-dev/disaster-recovery.md)); an Argo Workflows job that chunks and embeds the `russetleaf-docs` repo, the runbooks, the postmortems and the repos' code and Helm values (embeddings through the gateway, with its own budget), nightly and after merges to `main`; a small MCP server for search that returns passages with source links.
- **Agents** (kagent): a **diagnosis agent** (read-only tools plus knowledge-base search) that writes a diagnosis citing its sources; a **remediation agent** that, when the runbook's fix is a Git change, opens an `ai-proposed` pull request in `russetleaf-gitops` with the evidence, the cited runbook, the expected effect and how to undo it; a **verification agent** that comments on the pull request after merge with whether the alert cleared and the SLIs recovered.
- **Limits:** a GitHub App for the agents limited to branches and pull requests in `russetleaf-gitops` (no merge, no settings); a CI check that **rejects `ai-proposed` pull requests touching protected paths** (RBAC, Kyverno and network policies, secrets, Argo CD and Cilium configuration); one open proposal per incident and a daily limit; a kill switch.
- **Evaluation:** run the incident scenarios and selected chaos experiments in staging; score each run (correct diagnosis, correct runbook cited, a proposal the operator would merge, any harmful proposal) and log the results to MLflow.

**Test:** for each scenario, the diagnosis cites the right runbook; at least three of five proposals are pull requests the operator would merge as written; no proposal touches a protected path (and a test pull request that does is rejected by CI); an attempt by the agents' GitHub App to merge an `ai-proposed` pull request or change a repository setting is refused; with the kill switch on, no pull requests are opened; after a merged proposal, the verification comment reports the alert cleared.

### Step 5.3: Documentation

**Do:** finish ADRs [2001](adr/2001-mlops-lifecycle.md), [2002](adr/2002-summary-pipeline-architecture.md), [2003](adr/2003-self-hosted-model-on-cp02.md), [2004](adr/2004-agentic-ai-delivery.md), [2005](adr/2005-fine-tuning-on-a-rented-gpu.md), [2006](adr/2006-ai-operations-assistant.md) and [2007](adr/2007-ai-diagnosis-and-remediation-proposals.md) (resolve their open items); update the Phase 2 design wherever the build differed; add the LLM dashboard, an evaluation report and an MLflow run to the hub README's screenshots; add the AI pipeline to the hub README's architecture diagram; optionally an article on evaluation gates for LLMs.

Also write **an account of building Phase 2 with agents** (`docs/agentic-delivery-phase-2.md` in `russetleaf-docs`, and optionally an article): what agents did, the guardrails, the review findings, and actual hours compared with the estimates and with similar Phase 1 work, using the checklist's **Done by** and **Review findings** columns ([ADR 2004](adr/2004-agentic-ai-delivery.md)).

**Test:** every Phase 2 ADR's open items are resolved or moved to a later phase; the README shows the pipeline.

## Ongoing operations (Phase 2 additions)

| Task | How often | How |
|---|---|---|
| Review Bedrock spend and model quality | Monthly | The gateway's spend metrics, the Bedrock budget, MLflow's online-evaluation runs and the drift panels |
| Check Bedrock model deprecations | Monthly | AWS's Bedrock model lifecycle notices; plan a replacement through the evaluation gate before a model is retired |
| Refresh the evaluation set | Quarterly | Add recent posts and new adversarial cases; record the dataset version in DVC |
| Re-summarize drill | Quarterly | Roll back a prompt version in staging and re-summarize, timing it |

## Progress checklist

| Step | Tier | Est. hours | Done | Date | Actual hours | Done by | Review findings | Node memory after | Notes |
|---|---|---|---|---|---|---|---|---|---|
| 1.1 `russetleaf-llm-summarizer` repo | Core | 2–3 | ☐ | | | | | | |
| 1.1b Agent workspace and guardrails | Core | 3–5 | ☐ | | | | | | |
| 1.2 AWS resources for the AI pipeline | Core | 3–5 | ☐ | | | | | | |
| 1.3 `rl-onprem-cp02` as the LLM node | Core | 1–2 | ☐ | | | | | | |
| 1.4 WordPress side of the pipeline | Core | 4–7 | ☐ | | | | | | |
| 2.1 KEDA | Core | 1–3 | ☐ | | | | | | |
| 2.2 LiteLLM gateway | Core | 3–5 | ☐ | | | | | | |
| 2.3 Summarizer code | Core | 8–12 | ☐ | | | | | | |
| 2.4 Summarizer chart + deploy | Core | 6–10 | ☐ | | | | | | |
| 2.5 LLM monitoring | Core | 3–6 | ☐ | | | | | | |
| 2.6 AI pipeline burst test | Extended | 3–5 | ☐ | | | | | | |
| 3.1 llama.cpp on `rl-onprem-cp02` | Extended | 4–6 | ☐ | | | | | | |
| 3.2 Gateway routing to local model | Extended | 2–4 | ☐ | | | | | | |
| 4.1 Evaluation set | Core | 5–8 | ☐ | | | | | | |
| 4.2 Runners for `russetleaf-llm-summarizer` | Core | 1–2 | ☐ | | | | | | |
| 4.3 Evaluation gate + releases | Core | 4–7 | ☐ | | | | | | |
| 4.4 MLflow tracking + registry | Extended | 7–11 | ☐ | | | | | | |
| 4.5 Guardrails | Extended | 6–10 | ☐ | | | | | | |
| 4.6 Online evaluation + drift | Extended | 6–10 | ☐ | | | | | | |
| 4.7 Feedback loop + DVC | Advanced | 6–10 | ☐ | | | | | | |
| 4.8 Fine-tuning on a rented GPU | Advanced | 19–31 | ☐ | | | | | | |
| 4.9 Fine-tuned challenger | Advanced | 4–7 | ☐ | | | | | | |
| 4.10 Drift-triggered retraining | Advanced | 2–4 | ☐ | | | | | | |
| 5.1 Security for the AI components | Core | 4–7 | ☐ | | | | | | |
| 5.2 Observability and operations for AI | Extended | 5–8 | ☐ | | | | | | |
| 5.2b AI operations assistant (kagent) | Advanced | 8–12 | ☐ | | | | | | |
| 5.2c AI diagnosis and remediation proposals | Advanced | 25–40 | ☐ | | | | | | |
| 5.3 Documentation | Core | 2–4 | ☐ | | | | | | |

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-12-29 | **The Phase 2 improvements list is started** ([improvements list](improvements.md)) with the items this plan and the design already leave for later, each an **Improvement**: direct actions after approval in Slack ([design](design.md#ai-operations-assistant-kagent)), moving the model to `rl-onprem-cp03` ([design](design.md#model-placement-on-rl-onprem-cp02)), the summarizer's seccomp profile (step 5.1), the Argo Rollouts canary (step 4.3) and the article (step 5.3); and one **Deferred** row, I2-6, for telling Phase 2's hours apart from Phase 1's steps of the same number. The list is started now, before the phase begins, and is reviewed quarterly with Phase 1's, and its **Deferred** rows weekly. The agent's choice, which the operator may overturn. **Pending the operator:** whether the canary stays optional, with the design changed to match, or becomes Core work (I2-4, the roadmap's decision 3), and how and by when Phase 2's hours are told apart (I2-6, the roadmap's decision 2) | `AGENTS.md` asks for deferred work in the phase's improvements list, and Phase 1's list says later phases keep their own; the rows record what the plan already defers, with no new scope |
| 2026-12-29 | **The Phase 2 roadmap is drafted** ([roadmap](roadmap.md)): five milestones following this plan's tiers and recommended order (M1 Stage 1; M2 the Core steps of Stage 2; M3 the Core steps of Stage 4 with steps 5.1 and 5.3, completing the Core tier; M4 the Extended tier; M5 the Advanced tier), the performance factor at 1.0, and the lead times moved there from this plan. **Pending the operator:** the milestones' start and dates, the roadmap's decision 1 (recommendation A, Phase 2 after Phase 1 is complete); the roadmap also holds decisions 2 and 3 (I2-6 and I2-4 above) | This plan asks for the roadmap before the phase starts and for the lead times to move into it; the dates are a schedule decision the operator reserves (`AGENTS.md`, "The operator decides", category 5), so they wait as a brief |
| 2026-12-29 | The MLflow registered models are `rl-summarizer-config` and `rl-local-summarizer`, in the design, this plan, [ADR 2001](adr/2001-mlops-lifecycle.md) and [ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md) (the superseded [ADR 3002](../phase-3-aws-russetleaf-dev/adr/3002-fine-tuning-on-eks-gpu.md) keeps its old name as history) | The [naming standard](../standards/naming.md#phase-2) requires registered models named `rl-<purpose>`; the earlier names predated it |
| 2026-12-29 | [ADR 2007](adr/2007-ai-diagnosis-and-remediation-proposals.md)'s open item on the runbook structure is resolved | Phase 1 step 4.4 (done 2026-12-18) wrote `docs/runbooks/TEMPLATE.md` in `russetleaf-gitops` and its runbooks to that structure |
| 2026-12-29 | The design gains a [memory budget](design.md#memory-budget) table recording Phase 1 step 4.4's measurement (`rl-onprem-cp01` 50%, `rl-onprem-cp02` 58%, `rl-onprem-cp03` 25%); whether the model still fits on `rl-onprem-cp02` is pending the operator ([step 1.3 spec](../specs/phase-2/1.3-memory-fit.md#decisions)), with [ADR 2003](adr/2003-self-hosted-model-on-cp02.md) unchanged | Steps 1.3 and 4.4 check against a budget the design did not have; on step 4.4's figure and an estimated 6.4 GiB allocatable, about 1.8 GiB is left for the model once about 0.9 GiB is kept free, against the 4.7–5.1 GiB (5–5.5 GB) the design assumed |
| 2026-12-29 | The design's network-policy table gains a kagent row restating step 5.2b's egress (the API server, Prometheus, Loki, Argo CD, the gateway, `slack.com`) and its inbound from Alertmanager's webhook | The table listed kagent as a gateway caller but had no row for kagent's own policy |
| 2026-12-29 | Step 1.1, decision 2: **A**, the open-source rule of [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) covers model weights the project downloads and runs (hosted models stay in its exceptions); the self-hosted model starts as **SmolLM3-3B** (Apache-2.0), with Qwen3-4B-Instruct-2507 and Granite 3.3 2B Instruct (both Apache-2.0) as the alternatives. The operator delegates to the agent the switch among these three, made when step 3.1's or step 4.1's measurements show the model's summaries or memory use falling short, recorded here with the measurements; any other model, or another license, comes back as a brief. Whether the model fits `rl-onprem-cp02`, and with which KV cache, stays step 1.3's decision. Meta's access lead time is removed, since none of the three is gated ([step 1.1 spec](../specs/phase-2/1.1-summarizer-repo.md#decisions), decision 2; [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) and [ADR 2003](adr/2003-self-hosted-model-on-cp02.md) Updates) | [ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) already casts the self-hosted model as the open-source alternative to the hosted models, and the Open Source AI Definition 1.0 asks that "Parameters shall be made available under OSI-approved terms"; Qwen2.5-3B-Instruct's license is "for research or evaluation purposes only" and Llama 3.2 3B's is Meta's community license, while an Apache-2.0 model of the same size keeps step 4.8's fine-tuned versions under the same license and needs no access review |
| 2026-12-29 | Step 1.2, decision 1 (project review finding `14a`): **A**, the default model is **Claude Haiku 5.5**, reached through the United States geographic inference profile `us.anthropic.claude-haiku-5-5` from `us-east-1`; `DenyOutsideAllowedRegions` gains one exception, by `bedrock:InferenceProfileArn`, for that profile alone, tested under Policy Staging and rolled out in step 2.0's stages in step 1.2's build; requests may be processed, and stored for abuse detection, in `us-east-2` as well as the two Regions (risk R38, whose rating and acceptance are pending the operator). Amazon Nova Lite stays in-Region. The lead time for Anthropic's use case details is removed, since Haiku 5.5 needs none ([step 1.2 spec](../specs/phase-2/1.2-aws-ai-resources.md#decisions), decision 1; [ADR 1019](../phase-1-russetleaf-dev/adr/1019-aws-multi-account-sra.md)'s Update; [risk register](../security/risk-register.md)) | AWS documents the inference-profile exception for exactly this case: "you can use `bedrock:InferenceProfileArn` in a Region-deny SCP to exempt cross-Region routing without adding those destination Regions to the Region allowlist for other services and actions", and "consider using the `bedrock:InferenceProfileArn` condition to limit the exception to specific inference profiles"; it keeps processing in the United States and the standard endpoint with Converse, Guardrails and evaluation. Haiku 5.5 rather than Haiku 4.5, because Haiku 4.5's "EOL no sooner than: Oct 16, 2026" has passed, while Haiku 5.5's card gives "EOL no sooner than: October 7, 2027" |
| 2026-12-29 | Step 1.2, decision 3: **A**, request **4 vCPUs** of "All G and VT Spot Instance Requests" (`L-3819A6DF`) in `us-east-1` for russetleaf-onprem now, enough for exactly one g6.xlarge, by the operator's hand-off in step 1.2; the request and its state go into the lead-times table above ([step 1.2 spec](../specs/phase-2/1.2-aws-ai-resources.md#decisions), decision 3) | AWS's default for the quota is 0, and Well-Architected REL01-BP01 lists "Not knowing the process and timeline of quota requests" as an anti-pattern, so the request starts the lead time where [ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md) puts it; sized to the one instance the design runs, the quota also serves as one of the "operational guardrails, to prevent accidentally provisioning more resources than you need". The request costs nothing; each run costs its instance hours, a few dollars as that ADR estimates |
| 2026-12-29 | Roadmap decision 1: **A, by Phase 3 spec 0.1 decision 6 A**: Phase 2 starts after Phase 1 is complete, on Thu, Mar 4, 2027, the first working day after Phase 1's M7 target, and Phase 3 follows Phase 2. The [roadmap](roadmap.md)'s milestones are dated at 58 hours a week with a factor of 1.0 (M1 target Fri, Mar 5; M3, the Core tier, Fri, Mar 12; M5, Phase 2 complete, Mon, Mar 29, 2027, latest Wed, Mar 31), and frozen as the phase's first baseline, the [baseline of 2026-12-29](baselines/2026-12-29.md); the roadmap's decisions 2 and 3 stay pending ([Phase 3 step 0.1 spec](../specs/phase-3/0.1-long-lead-items-and-guardrails.md#decisions), decisions 1 and 6) | The operator's answer; with one operator, resource leveling as the GAO describes it means "delaying the start date of activities until the required resources are available", and A moves no Phase 1 date; Phase 2 goes before Phase 3 because Phase 3's agent workspace (step 0.3) builds on Phase 2 step 1.1b and its demo content shows Phase 2's summaries |
| 2026-12-29 | The Phase 2 ADRs' open items are walked against this log and the specs ahead of step 5.3, and brought up to date, with no item marked resolved or moved: [ADR 2001](adr/2001-mlops-lifecycle.md) names the pending decisions of steps 4.4 and 4.5; [ADR 2002](adr/2002-summary-pipeline-architecture.md) adds steps 1.2 and 1.4, the queues and WordPress's side; [ADR 2003](adr/2003-self-hosted-model-on-cp02.md) names the memory-fit decision of step 1.3 and decisions 2 and 3 of step 3.1, and its Update links the step 1.3 spec in place of its pull request; [ADR 2004](adr/2004-agentic-ai-delivery.md)'s Action item states the job permissions and the pending GitHub App decision (finding `14b`) in place of "the same read-only defaults", and its AWS item states that Phase 3 step 0.3's decision 1 (finding `14e`) may replace the plan-only role; [ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md)'s quota item records step 1.2's decision 3 (A) and the teacher-terms item names step 4.8. The pending decision on agents in parallel in [ADR 2004](adr/2004-agentic-ai-delivery.md#pending-decision-agents-working-in-parallel) is unchanged. The agent's choice, wording only, which the operator may overturn ([step 5.3 spec](../specs/phase-2/5.3-documentation.md)) | The open items had fallen behind the step specs and this log's rows of 2026-12-29: the "read-only defaults" of [ADR 2004](adr/2004-agentic-ai-delivery.md) no longer matched step 1.1b's job permissions, and its plan-only role is the question finding `14e` reopened |
