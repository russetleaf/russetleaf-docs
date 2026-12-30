# Phase 2 design: AI post summaries and MLOps

**Phase 2** adds **AI-generated post summaries** to russetleaf.dev, run as an event-driven, monitored and tested LLM service with an MLOps lifecycle: an LLM gateway in front of Amazon Bedrock and a self-hosted model, an evaluation gate in CI, experiment tracking and a model registry, guardrails, online evaluation and drift monitoring, and a feedback loop. It needs Phase 1 and is optional.

- **Build plan:** [`plan.md`](plan.md)
- **Decisions:** this phase's ADRs, in the `adr/` folder and listed in the [overview's index](../overview.md#architecture-decision-records)
- **Builds on:** [Phase 1 design](../phase-1-russetleaf-dev/design.md); shared design in [`../overview.md`](../overview.md)

## What Phase 2 adds to Phase 1

- A fourth repo, **`russetleaf-llm-summarizer`** (prompts, evaluation set, the summarizer service and its chart).
- **`rl-onprem-cp02` becomes the dedicated LLM node** (label `workload=llm`, taint `dedicated=llm:NoSchedule`) running llama.cpp, with the CI runners next to it.
- AWS resources in russetleaf-onprem: the **SQS** summary queue and dead-letter queue, **Bedrock** access with a budget, the **model mirror bucket**, and staging equivalents.
- WordPress changes in `russetleaf-wordpress`: the **summary-queue must-use plugin**, the `wordpress_posts_without_summary` metric and its alert, the **AI summary box** in the theme, and the summarizer's application password.
- **Model training:** fine-tuning on a rented spot GPU in AWS, a fine-tuned challenger served on premises, and retraining proposed when drift or quality alerts persist ([ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md)).
- Platform additions: KEDA, LiteLLM, MLflow, Argo Workflows and kagent (an AI operations assistant), plus the AI rows in Phase 1's shared sections (policies, network rules, Falco rules, tracing, alerts, SLOs, costs); see [AI components in the shared platform](#ai-components-in-the-shared-platform).

## Architecture

### Containers (what Phase 2 adds)

```mermaid
flowchart LR
  wp["WordPress<br/>(summary-queue plugin)"] -->|"post ID on publish"| sqs[["Amazon SQS<br/>+ dead-letter queue"]]
  keda["KEDA"] -.->|"scales 0–N on queue depth"| sum
  sqs --> sum["Post-summarizer pods"]
  sum -->|"read post, save summary<br/>(REST API)"| wp
  sum --> gw["LiteLLM gateway<br/>routing, fallback, canaries, budgets"]
  gw --> bedrock["Amazon Bedrock<br/>Claude Haiku, Nova Lite"]
  gw --> llama["llama.cpp (CPU)<br/>on rl-onprem-cp02, the LLM node"]
  mirror[("Model mirror bucket")] -->|"model file"| llama
  mlflow["MLflow<br/>tracking and registry"] -->|"feeds"| mirror
  wf["Argo Workflows<br/>online evaluation, data export"] --> mlflow
  sum --> prom["Prometheus and Grafana<br/>LLM metrics, traces in Tempo"]
  gw --> prom
```

## AI post summaries

### How it works (event-driven)

1. When a post is published or updated, a small **must-use plugin** in the custom WordPress image sends the post ID to an **SQS queue**.
2. **KEDA** watches the queue and scales the **post-summarizer** Deployment from **0 to N pods** based on how many messages are waiting. With nothing to do, no summarizer pods run.
3. The summarizer reads the post through the **WordPress REST API** and sends the text to the **LLM gateway**, which picks a model (see below). The summarizer writes the summary back as the post excerpt or a custom field.
4. Failed messages are retried and, after several attempts, moved to an **SQS dead-letter queue**, which has an alert on it.
5. A daily **CronJob sweep** re-queues any posts still missing a summary, as a backstop.

The summarizer authenticates to WordPress with an **application password** stored in **Secrets Manager** and synced by External Secrets. It reaches SQS with a scoped IAM key, or an IAM role once Phase 1 step 9.1 (keyless AWS access) is done. **Bedrock access:** in commercial Regions, access to most models "is enabled on first use", given the AWS Marketplace permissions and a payment method; only Anthropic models earlier than Claude Opus 4.7 need first-time use case details, so Claude Haiku 5.5 needs none ([Bedrock model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html)).

### LLM gateway and model serving

- **LiteLLM** runs in the cluster as the single entry point for all model calls. It gives the summarizer one OpenAI-compatible API, whichever model answers.
- Models behind the gateway:
    - **Amazon Bedrock: Claude Haiku 5.5** (default), through the United States geographic inference profile `us.anthropic.claude-haiku-5-5`, which may process requests in `us-east-1`, `us-east-2` or `us-west-2` under the Region SCP's one exception for it ([decision log](plan.md#decision-log), 2026-12-29)
    - **Amazon Bedrock: Amazon Nova Lite** (lower-cost alternative), in-Region in `us-east-1`
    - **Self-hosted model** served by **llama.cpp** (OpenAI-compatible server), 4-bit quantized, under an Apache-2.0 license ([ADR 1053](../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s Update of 2026-12-29): SmolLM3-3B to start, with Qwen3-4B-Instruct-2507 and Granite 3.3 2B Instruct as the alternatives; whether it fits `rl-onprem-cp02`'s memory is decided by step 1.3
- The gateway handles:
    - **routing and fallback** (for example, Bedrock first, the self-hosted model if Bedrock fails or is throttled)
    - **canary splits** for model changes (for example, send 10% of requests to a new model, then compare quality scores and cost before switching)
    - **rate limits and spending budgets** per app
- The self-hosted model runs on a **dedicated LLM node**, `rl-onprem-cp02`:
    - The node carries the label `workload=llm` and the taint `dedicated=llm:NoSchedule`, so only the model server (plus cluster-wide agents such as node-exporter) runs there.
    - The model server Deployment has a matching **toleration** and **node selector**.
    - Model files are downloaded once by an init container from the **model mirror bucket** in S3 (so rebuilds do not depend on Hugging Face) into a volume on the node.
    - The model **stays loaded**, since the node is dedicated to it; KEDA scales only the summarizer.

### Prompt versioning and evaluation in CI

The summarizer is its own repo, `russetleaf-llm-summarizer`, built to stand alone as an MLOps project (see [Repository structure](../overview.md#repository-structure-four-repos)).

- The summarizer prompts and model settings live in `russetleaf-llm-summarizer/prompts/`, with a **version number** that the summarizer records alongside each summary.
- A fixed **evaluation set** of 20–30 sample posts lives in `russetleaf-llm-summarizer/evals/`.
- The gateway's **routing settings** (which models run in production, fallbacks, canary weights) are deployment config, so they live in `russetleaf-gitops`. A routing change there should link to the evaluation report that justifies it.
- On every `russetleaf-llm-summarizer` pull request that changes a prompt, the model list being evaluated, or the summarizer code, a GitHub Actions job:
    - generates summaries for the evaluation set **with each model behind the gateway**
    - scores them with **rule-based checks** (length, required keywords, no made-up links) and an **LLM-as-judge** call that grades how faithful each summary is to its post
    - posts the scores **per model** as a **PR comment**, comparing them with the main branch
    - **fails the check** if quality drops below a set threshold
- The job runs on **self-hosted GitHub Actions runners inside the cluster**, managed by **Actions Runner Controller (ARC)**, so it can reach the gateway and the self-hosted model. Runners are **ephemeral** (a fresh pod per job), and jobs from pull requests opened from forks require manual approval, since the repo is public.
- The same gate runs again on a **release tag**. Only if it passes does CI publish the image and Helm chart, attach the evaluation report to the GitHub release, update `MODEL_CARD.md`, and open a version-bump pull request on `russetleaf-gitops`.
- New code rolls out through the Argo Rollouts canary; new models roll out through the gateway's canary split.

### LLM monitoring

The summarizer reports **OpenTelemetry metrics** to Prometheus, labeled by model and prompt version:

- input and output **tokens**
- **latency** per model call
- **errors**, throttling and **gateway fallbacks**
- estimated **cost per summary** and per day
- **queue depth** and age of the oldest message (from SQS)

Prometheus also collects the gateway's metrics (requests, spend and fallbacks per model) and **llama.cpp's built-in metrics** (tokens per second, requests waiting). A **Grafana dashboard** shows these alongside the WordPress metrics, the LLM node's CPU and memory, and the LLM node's cost from OpenCost. **Alertmanager** alerts on error spikes, messages in the dead-letter queue, the self-hosted model being down, and daily Bedrock spend over a set limit, posting them to `#rl-mlops` (and `#rl-critical` for critical alerts). The Argo Rollouts canary analysis uses the same metrics.

## MLOps lifecycle

The summary pipeline covers the **whole machine-learning lifecycle**, not just inference: **data → training → evaluation → registry → deployment → monitoring → retraining**. The reasoning is recorded in [ADR 2001](adr/2001-mlops-lifecycle.md).

```mermaid
flowchart LR
  fb["Feedback and<br/>production samples"] --> data[("DVC-versioned<br/>datasets")]
  data --> train["Fine-tuning<br/>(rented spot GPU)"]
  train --> evalb["Evaluation<br/>against the base"]
  evalb --> reg["MLflow model registry<br/>champion / challenger"]
  reg --> prod["Production<br/>gateway canary → champion"]
  prod --> online["Online evaluation<br/>and drift monitoring"]
  online -->|"retraining triggers"| data
```

### Experiment tracking and model registry (MLflow)

- **MLflow** runs on the on-premises cluster (on `rl-onprem-cp03`), with its metadata in MariaDB and its artifacts in an S3 bucket.
- **Every evaluation run is an MLflow run:** the CI evaluation gate, the online evaluation and every fine-tuning run log their **parameters** (Git commit, prompt version, model and its registry version, dataset version), **metrics** (rule-check pass rate, judge scores, latency, cost per summary) and **artifacts** (reports, sample outputs).
- **Registered models**, with lineage back to the runs that produced them:
    - `rl-summarizer-config`: the prompt, model choice and generation settings as one versioned unit
    - `rl-local-summarizer`: the self-hosted model's file (base or fine-tuned, in llama.cpp's GGUF format)

    Registered models are named `rl-<purpose>`, as the [naming standard](../standards/naming.md#phase-2) requires.
- **Aliases** mark the roles: `champion` (production) and `challenger` (in the gateway canary). Promotion is a reviewed change: the pipeline proposes it, a pull request on `russetleaf-gitops` changes the gateway's routing to the registered version, and the MLflow alias is updated when it merges.
- The model mirror bucket keeps serving files to llama.cpp; it is fed **from the registry**, so every file in use has a registry entry.

### Guardrails

Post content is untrusted input, so the summarizer treats it as data:

- **Prompt-injection defenses:** post text is clearly delimited and labeled as content to summarize, never instructions; the system prompt says so and is never echoed back.
- **Output validation** before anything is saved: length limits, plain text only, no URLs, no instructions or role-play, no text from the system prompt; a failing summary is retried once and then left unsaved with an alert.
- **Personal-data redaction:** email addresses, phone numbers and similar patterns are removed from post text before it leaves the cluster for Bedrock.
- **Adversarial evaluation cases:** the evaluation set includes posts containing injection attempts and personal data; the CI gate fails if any guardrail is bypassed.
- Guardrail outcomes (blocked, retried, redacted) are metrics in Prometheus, with an alert on unusual spikes.

### Online evaluation and drift monitoring

- A **daily job** (Argo Workflows on premises) samples a few percent of the day's new summaries, scores them with the same rule checks and judge as the CI gate, and logs the results to **MLflow** and to **Prometheus**.
- It also tracks **input drift**: post length, language and topic distribution compared with the evaluation set.
- **Grafana** shows quality and drift trends per model and prompt version; **Alertmanager** sends `SummaryQualityDegraded` and `InputDriftDetected` to `#rl-mlops`.
- A sustained drop starts the response: compare the champion and challenger in the evaluation set, roll back routing ([ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md)), or trigger retraining.

### Fine-tuning pipeline (distillation)

- **Goal:** improve the small self-hosted model by **fine-tuning** it (LoRA) on high-quality example summaries, then compare it with the base model ([ADR 2005](adr/2005-fine-tuning-on-a-rented-gpu.md)).
- **Where it runs:** the on-premises environment has no GPU, so each run uses **one rented spot GPU instance** in the russetleaf-onprem account, started from a OpenTofu-managed launch template by the `train` workflow and terminated when the run ends (a few dollars per run). Its instance profile can only read the training data and write to the MLflow artifact bucket.
- **Training data:** curated summaries from the feedback loop and the evaluation set, plus summaries from a stronger **teacher** model. **Check the teacher's terms first:** some model providers' terms restrict using their outputs to train other models. An **open-weights teacher** avoids the question.
- **The pipeline** (`russetleaf-llm-summarizer/training/`, one container): fetch the versioned dataset (DVC) → fine-tune (LoRA) → **evaluate against the base model** on the evaluation set (including the adversarial cases) → convert to GGUF → **register** in MLflow as an `rl-local-summarizer` version with its scores → if it beats the champion, propose it as the **challenger**.
- **Deployment:** the challenger enters the gateway **canary** on premises; online evaluation compares it with the champion; promotion to champion is a reviewed pull request.
- **Drift-triggered retraining:** sustained drift or quality alerts (drift reports from **Evidently**), or enough new feedback, open a **retraining pull request** with the report and the proposed dataset version; merging it starts a training run. A person always decides.

### Data versioning and feedback

- **DVC** versions the evaluation set, the adversarial cases and the training sets, with an S3 remote; MLflow runs record the dataset version they used, so every result can be traced back to its exact data.
- **Feedback loop:** a small must-use plugin adds an **editor-only rating** (helpful / not helpful, with an optional note) to each summary in the WordPress admin, stored as post metadata. A nightly job exports ratings (with the summary's model and prompt version) to the DVC-tracked dataset; poor-rated summaries become new evaluation cases, and good ones become training candidates.

### Cost

MLflow, Argo Workflows and the online-evaluation job run on the on-premises cluster (`rl-onprem-cp03` has the memory); the extra Bedrock calls for daily judging cost cents a month; each fine-tuning run costs **a few dollars** of time on a rented spot GPU instance.

### Rolling back bad AI summaries

Rolling back a prompt or model does not fix summaries already saved. Each summary is stored with its **prompt version and model** (as post metadata), so a **re-summarize job** in `russetleaf-llm-summarizer` can find every post summarized by a bad version and **re-queue** it through SQS, regenerating the summaries with the restored version.

## Repository: `russetleaf-llm-summarizer`

### `russetleaf-llm-summarizer`: the standalone MLOps project

```text
russetleaf-llm-summarizer/
  src/                      # SQS consumer, content source/sink adapters, OpenAI-compatible model client,
                            #   OpenTelemetry metrics
    adapters/wordpress/     # WordPress REST API adapter (the first of possibly several)
  prompts/                  # versioned prompts + model settings (the version is recorded with each summary)
  guardrails/               # input delimiting, personal-data redaction, output validation
  data/                     # DVC-tracked datasets (evaluation, adversarial cases, training, feedback exports)
  training/                 # fine-tuning (LoRA distillation) container, run on a rented spot GPU: data → train →
                            #   evaluate vs base → GGUF → register in MLflow
  online-eval/              # daily sampled scoring of production summaries + input-drift checks
  evals/
    dataset/                # 20–30 sample posts + reference notes
    scorers/                # rule-based checks + LLM-as-judge prompt
    reports/                # saved results per release, compared across models
  chart/                    # Helm chart: Rollout, KEDA ScaledObject, sweep CronJob, ServiceAccount,
                            #   PrometheusRule alerts, Grafana dashboard ConfigMap
  docker/                   # Dockerfile (multi-stage, distroless or slim runtime base)
  demo/                     # docker compose: sample posts + local model or Bedrock, no Kubernetes needed
  ci/                       # kind config, ci chart values (Moto SQS, mock LLM), end-to-end tests
  MODEL_CARD.md             # models evaluated (including fine-tuned versions), scores, cost per summary, known
                            #   limitations, guardrails, links to MLflow runs and registry versions
  dvc.yaml, .dvc/           # data pipeline stages and the S3 remote
  .github/workflows/        # ruff, mypy, Opengrep, pip-audit, dependency review, hadolint, Checkov, zizmor, helm/ct
                            #   lint, unit tests, container-structure-test, Trivy, kind end-to-end tests (mock LLM),
                            #   evaluation gate (on ARC runners); weekly OpenSSF Scorecard;
                            #   on release: gate again, build image and chart, SBOM, scan, sign + attest SBOM and
                            #   SLSA provenance, verify, publish (release notes with digests and Rekor links),
                            #   open a chart-bump pull request on russetleaf-gitops (staging overlay)
```

Design choices that make it stand on its own:

- **Clear interfaces:** jobs come in from a queue (`{"post_id": ...}`), content is read and written through an **adapter** (WordPress is the first), and models are reached through any **OpenAI-compatible endpoint**. LiteLLM (and Bedrock through it) and llama.cpp both qualify, so the summarizer has no hard dependency on any one provider.
- **Its own Helm chart**, published to an OCI registry with the same version as the image. `russetleaf-gitops` only supplies values (queue URL, gateway URL, scaling limits, IAM role). The chart also ships the summarizer's alerts and Grafana dashboard, so whoever deploys it gets monitoring too.
- **Releases gated on quality:** a release tag runs the evaluation gate first; only a passing release is published, with its evaluation report attached to the GitHub release.
- **Model card:** a record of which models were compared (Claude Haiku, Nova Lite and the self-hosted model), the scores, the cost per summary and known limitations, without running anything.
- **Local demo:** `docker compose up` runs it against sample posts, so anyone can try it in minutes.
- **Self-hosted runners:** the evaluation gate runs on ARC runners in the on-premises cluster, registered to this repo, because it needs to reach the gateway and the self-hosted model. Runners are ephemeral, and jobs from fork pull requests need manual approval.

### Where each AI component lives

| AI component | Repo |
|---|---|
| Summarizer code, prompts, guardrails, evaluation set and gate, online evaluation, fine-tuning pipeline, DVC datasets, model card, Helm chart, dashboard and alerts | `russetleaf-llm-summarizer` |
| MLflow, Argo Workflows | `russetleaf-gitops` (platform) |
| Summary feedback plugin | `russetleaf-wordpress` |
| Summarizer deployment settings per environment (queue URL, gateway URL, scaling, chart version) | `russetleaf-gitops` |
| LiteLLM gateway and its routing config (models, fallbacks, canary weights, budgets) | `russetleaf-gitops` |
| Self-hosted model server (llama.cpp Deployment, tolerations, on-premises overlay) | `russetleaf-gitops` |
| `rl-onprem-cp02`'s Talos label and taint | `russetleaf-infra` |
| Bedrock model access, gateway IAM role, SQS queues, Bedrock budget alert | `russetleaf-infra` |
| SQS must-use plugin that queues posts | `russetleaf-wordpress` |

The self-hosted model is not a special case: its deployment is ordinary platform config in `russetleaf-gitops`, on a dedicated node defined in `russetleaf-infra`, and its quality is judged in `russetleaf-llm-summarizer` alongside the Bedrock models.

## AI operations assistant (kagent)

Alongside the agents that help build the project ([ADR 2004](adr/2004-agentic-ai-delivery.md)), Phase 2 runs one agent that helps **operate** it ([ADR 2006](adr/2006-ai-operations-assistant.md)):

- **kagent** in the on-premises cluster, with read-only tools for Kubernetes, Prometheus, Loki, Argo CD and Cilium.
- Its model calls go through the **LiteLLM gateway**, with its own key, budget and rate limits, so its cost appears on the LLM dashboards.
- When an important alert fires, it investigates and posts a **triage note** in the alert's Slack thread: likely cause, evidence and suggested next steps from the runbook. It never changes anything; the operator decides.
- Its diagnoses are checked against a small set of **incident scenarios** in staging, like the summarizer's evaluation gate.
- **Diagnosis with the project's own knowledge** ([ADR 2007](adr/2007-ai-diagnosis-and-remediation-proposals.md)): the docs, runbooks, postmortems and code are indexed (pgvector) so a diagnosis agent can cite the runbook and decisions behind its reasoning.
- **Fixes as pull requests:** when the runbook's fix is a Git change, a remediation agent opens an `ai-proposed` pull request with the evidence and how to undo it; the operator reviews and merges, Argo CD applies it, and a verification agent confirms the alert cleared. A CI check stops these pull requests from touching sensitive paths (RBAC, policies, secrets). Direct actions after approval in Slack are a possible later extension, not part of this design.

## AI components in the shared platform

These parts of Phase 1's shared platform sections exist only once the AI pipeline is added.

### Sandboxed runtimes (gVisor)

| Workload | gVisor? | Why |
|---|---|---|
| llama.cpp | Optional | Parses downloaded model files; CPU-only on premises (gVisor's GPU support is limited) |

### Process allow-listing

| Workload | Expected processes | Anything else |
|---|---|---|
| Post-summarizer | `python` | Alert |
| LiteLLM gateway | `python` (LiteLLM) | Alert |
| llama.cpp | the `llama-server` binary (and the init container's download step) | Alert |

### Checkov

| Repo | What Checkov scans |
|---|---|
| `russetleaf-llm-summarizer` | The **Dockerfile**, the summarizer **Helm chart** |

### Runtime security and compliance scanning

- **Falco:** a rule for **unexpected outbound connections** from the LLM node (`rl-onprem-cp02`), which should only download model files (the CiliumNetworkPolicies also block these; Falco detects any attempt)

### Network policies

| Workload | Allowed inbound | Allowed outbound |
|---|---|---|
| Summarizer | Prometheus | WordPress REST API (layer 7: `GET`/`POST` on `/wp-json/*` only), the LiteLLM gateway, `sqs.<region>.amazonaws.com` |
| LiteLLM gateway | Summarizer, staging summarizer, ARC runners (evaluation), the online evaluation's workflow pods (Argo Workflows, step 4.6), kagent (step 5.2b), the knowledge base's embedding job (Argo Workflows, step 5.2c), Prometheus | llama.cpp, `bedrock-runtime.<region>.amazonaws.com` |
| llama.cpp (the LLM node) | LiteLLM gateway, Prometheus | The model mirror bucket's S3 endpoint only (init container); nothing else |
| Argo Workflows controller (step 4.6, namespace `argo-workflows`) | Prometheus (the controller's metrics, and the online evaluation's exporter if the build serves it from this namespace) | The Kubernetes API server only |
| Online evaluation workflow pods (step 4.6, namespace `online-eval`, service account `online-eval-runner`) | None | The LiteLLM gateway, MLflow, the Prometheus endpoint the build chooses (the Pushgateway, or the exporter in the controller's namespace), and the Kubernetes API server for the executor; nothing else. WordPress's in-cluster Service: PENDING the [step 4.6 spec](../specs/phase-2/4.6-online-evaluation-and-drift.md#decisions)'s decision 2 (how the workflows read summaries and ratings). The NLTK download host: PENDING the same spec's decision 6 (how the drift check counts out-of-vocabulary words); "nothing else" holds under its options A and B, and option C would add egress to the host that `nltk.download` uses, on port 443 |
| kagent (step 5.2b) | Alertmanager (the webhook receiver that sends alerts for triage) | The Kubernetes API server, Prometheus, Loki, Argo CD, the LiteLLM gateway, and Slack's API (`slack.com`) for the triage notes; nothing else (plan step 5.2b; step 5.2c adds what its agents reach) |

### Site design

- **Feature the AI summaries:** a styled "AI summary" box at the top of each post, with the model and prompt version in small print, so readers know the summary is machine-generated and by which model.

### WordPress metrics

| Metric | Meaning | Used for |
|---|---|---|
| `wordpress_posts_without_summary` | Published posts still missing an AI summary | The best end-to-end check that the summarizer pipeline works; alert if above zero for an hour |

### Log-based alerts

| Alert | Fires when | Goes to |
|---|---|---|
| `SummarizerExceptions` | The summarizer logs repeated unhandled exceptions | `#rl-mlops` |
| `BedrockThrottling` | The gateway logs Bedrock throttling or quota errors | `#rl-mlops` |

### Tracing

| Component | How it is instrumented | Spans it produces |
|---|---|---|
| **summary-queue must-use plugin** (custom) | Adds the current trace context (the W3C `traceparent` value) to each SQS message as a **message attribute** | The "queue summary" span |
| **Post-summarizer** | OpenTelemetry's **Python SDK** with auto-instrumentation for boto3 and HTTP clients; reads `traceparent` from each SQS message and continues the trace | Receiving the message, reading the post, the gateway call, saving the summary |
| **LiteLLM gateway** | LiteLLM's built-in **OpenTelemetry** support | Routing, fallback, and the model call, with attributes for the model used, tokens and latency |
| **Model calls** | Covered by the gateway's spans (Bedrock and llama.cpp are not instrumented themselves) | — |

One trace then shows: a post is published → queued → picked up by the summarizer (possibly minutes later) → sent through the gateway → answered by a specific model → summary saved. Because the queue makes the pipeline asynchronous, the summarizer's spans are linked to the publish trace through the message's trace context.

### Slack channels

| Channel | What goes there | Sources |
|---|---|---|
| `#rl-mlops` | Evaluation gate results, summarizer releases, Bedrock spend, dead-letter queue, model server down | GitHub, Alertmanager |

### ci tests

- **Summarizer:** a queued post gets a (mock) summary written back to WordPress; a failing message ends up in the dead-letter queue

### Performance tests

| Test | Load profile | Where | What it shows |
|---|---|---|---|
| **AI pipeline burst** | 200–500 posts queued at once | On-premises staging | KEDA scale-out limits, Bedrock throttling and gateway fallback to llama.cpp, dead-letter-queue behavior, time to drain the queue, cost per burst |

### Cost alerts

| Alert | Source | Fires when |
|---|---|---|
| Bedrock spend | **AWS Budgets** (Bedrock filter) and the gateway's daily-spend metric | Bedrock spending passes its limit |

### Updates

| Layer | How updates arrive | How they are tested and rolled out | Cadence |
|---|---|---|---|
| **Summarizer dependencies** (Python) | Renovate (lock file) | Unit and kind tests, the **evaluation gate**, staging, promotion | Weekly |
| **Models** (Bedrock models, llama.cpp, the local model file) | AWS's **Bedrock model deprecation notices**; llama.cpp image via Renovate | **Evaluation gate** first, then a gateway **canary split**, then a routing change citing the evaluation report | When a new version appears or a deprecation date nears |

### Rollback

| Layer | Trigger | Mechanism | Started by | Expected time |
|---|---|---|---|---|
| **Models** (gateway routing) | Quality or cost problems in the canary or after a switch | **Git revert** of the routing weights in `platform/llm-gateway/`; then **re-summarize** affected posts (below) | Operator | Minutes, plus re-summarizing |

### Model placement on `rl-onprem-cp02`

**Protecting etcd:** etcd is sensitive to CPU starvation and disk latency. llama.cpp on `rl-onprem-cp02` gets a **CPU limit that leaves about one core free**, every node sets Talos's **system and kubelet reservations**, and every node uses an NVMe or SSD disk.

**The model:** the design assumed that `rl-onprem-cp02` has about **5–5.5 GB** free for the model once its control-plane components are running; Phase 1 step 4.4's measurement leaves less, and whether the model fits waits for step 1.3's measurement and a pending decision (the [memory budget](#memory-budget) below). A **3B model** (4-bit) is the best fit: SmolLM3-3B, the starting model (Phase 2 step 1.1, decision 2), needs about 2.07 GiB for its weights and key-value cache at a 4k context (the [memory budget](#memory-budget) gives each candidate's figure), and roughly a minute per summary on its 4-core i5-6500T (measured in step 3.1). That is fine for a queue handling 10–20 posts a month. A 7–8B model would be tight on `rl-onprem-cp02`; moving the model to `rl-onprem-cp03` (6 cores, more memory) is a possible later experiment.

### Memory budget

Each node's memory, as `kubectl top nodes` reported it after the last Phase 1 step that recorded it, against what Phase 2 places there. `kubectl top nodes` gives memory in use as a share of the node's **allocatable** memory unless `--show-capacity` is passed ("Print node resources based on Capacity instead of Allocatable(default) of the nodes", [kubectl top node](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_top/kubectl_top_node/), read 2026-12-29; step 4.4 did not record the flag). Kubernetes defines allocatable memory as "the amount of compute resources that are available for pods" and calculates "by subtracting `kubeReserved`, `systemReserved`, and the eviction thresholds from the node's `Capacity`" ([Reserve Compute Resources for System Daemons](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/), read 2026-12-29). Every node reserves 512 MiB for `systemReserved`, 512 MiB for `kubeReserved` and 300 MiB for the memory eviction threshold (`russetleaf-infra/envs/onprem/talos.tf`). Assuming the kernel reports about 7.7 GiB of an 8 GiB node's memory and about 15.5 GiB of a 16 GiB node's, an 8 GiB node has about 6.4 GiB allocatable and a 16 GiB node about 14.2 GiB; these are estimates, and step 1.3 replaces them with each node's Allocatable figure from `kubectl describe node`. The [Phase 1 design](../phase-1-russetleaf-dev/design.md)'s memory table gives the Phase 1 estimates this table measures against.

| Node | Memory | Measured (Phase 1 step 4.4, 2026-12-18) | Phase 2 places there | Budget |
|---|---|---|---|---|
| `rl-onprem-cp01` | 8 GiB | 50% (about 3.2 GiB of about 6.4 GiB) | kagent (step 5.2b); the pgvector database, about 0.3 GiB, and the knowledge-base search server (step 5.2c); MLflow, if `rl-onprem-cp03` passes its budget (step 4.4) | No figure set; steps 5.2b and 5.2c record the result here |
| `rl-onprem-cp02` (the LLM node) | 8 GiB | 58% (about 3.7 GiB of about 6.4 GiB, about 2.7 GiB unused) | llama.cpp with SmolLM3-3B at Q4_K_M, about 2.07 GiB for its weights and key-value cache at a 4k context ([model memory](#model-memory) below), from step 3.1; the ARC runners (step 4.2) | llama.cpp's memory limit leaves about 0.9 GiB free ("about 1 GB", [ADR 2003](adr/2003-self-hosted-model-on-cp02.md)); node total about 6.1–6.5 GiB ("about 6.5–7 GB", the same ADR) |
| `rl-onprem-cp03` | 16 GiB | 25% (about 3.5 GiB of about 14.2 GiB) | MLflow (step 4.4), Argo Workflows and the online evaluation (step 4.6) | Under about 85%, past which MLflow or Backstage moves to `rl-onprem-cp01` ([ADR 1020](../phase-1-russetleaf-dev/adr/1020-three-node-ha-onprem-cluster.md); the [Phase 1 design](../phase-1-russetleaf-dev/design.md)'s memory rule) |

**`rl-onprem-cp02` against the design:** on step 4.4's figure and the estimated allocatable memory, about 2.7 GiB is unused; keeping about 0.9 GiB free, as [ADR 2003](adr/2003-self-hosted-model-on-cp02.md) asks, leaves about 1.8 GiB for llama.cpp and the runners, below the 2.07 GiB SmolLM3-3B needs at a 4k context ([model memory](#model-memory) below). That premise differs from the design's "about 5–5.5 GB free" (about 4.7–5.1 GiB) in [model placement](#model-placement-on-rl-onprem-cp02), which step 1.3 corrects with its measurement. The figure was taken while `rl-onprem-cp02` was an ordinary node, so it includes Phase 1 workloads that step 1.3 moves off, and it predates the agents later Phase 1 steps add to every node (Alloy in step 4.6, Falco in step 7.1, CrowdSec in step 7.9). Whether the model still fits is a pending decision for the operator, set out in the [step 1.3 spec](../specs/phase-2/1.3-memory-fit.md#decisions); [ADR 2003](adr/2003-self-hosted-model-on-cp02.md) is unchanged until it is answered.

#### Model memory

The starting model is SmolLM3-3B, with Qwen3-4B-Instruct-2507 and Granite 3.3 2B Instruct as the alternatives (Phase 2 step 1.1, decision 2, [plan](plan.md#decision-log)); Qwen2.5-3B, the model this design first assumed, stays as the baseline. Each figure is the 4-bit (Q4_K_M) GGUF file plus the key-value (KV) cache for a 4k context (`--ctx-size 4096`, `--parallel 1`) at llama.cpp's default f16 cache type, computed by the verifier on 2026-12-29 from each model's `config.json` on Hugging Face (its layers, key-value heads and head size) and the file sizes the Hugging Face tree API gives for its GGUF repository. llama.cpp's working buffers come on top and are measured in step 3.1.

| Model | GGUF files (Hugging Face account) | Q4_K_M file | KV cache (4k, f16) | Total |
|---|---|---|---|---|
| Granite 3.3 2B Instruct | [`ibm-granite`](https://huggingface.co/ibm-granite/granite-3.3-2b-instruct-GGUF) | 1.44 GiB | 320 MiB | 1.75 GiB |
| Qwen2.5-3B-Instruct (baseline) | [`Qwen`](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) | 1.96 GiB | 144 MiB | 2.10 GiB |
| Qwen3-4B-Instruct-2507 | [`unsloth`](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF) | 2.33 GiB | 576 MiB | 2.89 GiB |
| SmolLM3-3B (starting model) | [`ggml-org`](https://huggingface.co/ggml-org/SmolLM3-3B-GGUF) | 1.78 GiB (1,915,305,312 bytes) | 288 MiB | 2.07 GiB |

Against the about 1.8 GiB left for llama.cpp and the runners, only Granite 3.3 2B Instruct fits, and on paper only, with about 0.05 GiB left for the runners and none for the working buffers. SmolLM3-3B is no lighter than the Qwen2.5-3B baseline. A `q8_0` KV cache (`--cache-type-k q8_0 --cache-type-v q8_0`) roughly halves the KV part, which brings SmolLM3-3B to about 1.93 GiB, still above 1.8 GiB. These figures are premises for the [step 1.3 spec](../specs/phase-2/1.3-memory-fit.md#decisions)'s pending decision; they choose neither a model nor a cache type.

### SLOs

| Service | SLI | SLO (28-day window) |
|---|---|---|
| AI summaries | Posts summarized within 15 minutes of publishing (**freshness**) | 99% |
| AI summaries | Daily online-evaluation pass rate (quality) | 95% |

### Running costs

| Component | russetleaf.dev (on-premises, 24/7) | aws.russetleaf.dev (AWS, OpenTofu in GitHub) | Est. monthly cost (USD) |
|---|---|---|---|
| AI post summaries | **Real SQS** + KEDA-scaled summarizer | — (not on aws.russetleaf.dev) | <$1 |
| LLM gateway | LiteLLM in-cluster, routing to **real Amazon Bedrock** and the self-hosted model | — (not on aws.russetleaf.dev) | ~$1–$2 (Bedrock tokens) |
| Self-hosted model | llama.cpp (CPU build) on `rl-onprem-cp02`, CPU-limited to protect etcd | — (not on aws.russetleaf.dev) | ~$2–$4 (electricity for `rl-onprem-cp02`) |
| Prompt evaluation | GitHub Actions on ARC runners in the cluster | — (not on aws.russetleaf.dev) | (included above) |
| MLOps lifecycle | MLflow, Argo Workflows, online evaluation with Evidently, feedback, DVC (on-premises cluster); fine-tuning on a rented spot GPU | — (not on aws.russetleaf.dev) | ~$0 always on; a few $ per fine-tuning run |
| Queue metrics (pending) | The queue's depth, oldest-message age and dead-letter metrics read from CloudWatch, if the [step 2.5 spec](../specs/phase-2/2.5-llm-monitoring.md#decisions)'s decision 2 is answered A (YACE) | — (not on aws.russetleaf.dev) | ~$1.04 under option A (`GetMetricData`), $0 under B or C; pending, not counted until the decision is answered |
