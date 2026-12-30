# ADR 2005: Fine-tuning on a rented spot GPU, with drift-triggered retraining

- **Status:** Accepted; supersedes [ADR 3002](../../phase-3-aws-russetleaf-dev/adr/3002-fine-tuning-on-eks-gpu.md)
- **Date:** 2026-11-02
- **Applies to:** `russetleaf-llm-summarizer/training/`, the russetleaf-onprem AWS account, the on-premises MLflow registry and llama.cpp
- **Phase:** 2. Training is entirely within Phase 2; Phase 3 does not depend on it.

## Context

[ADR 2001](2001-mlops-lifecycle.md) defines the MLOps lifecycle; [ADR 3002](../../phase-3-aws-russetleaf-dev/adr/3002-fine-tuning-on-eks-gpu.md) put fine-tuning on the EKS GPU node pool, because the on-premises environment has no GPU. That left Phase 2, if built without Phase 3, with no model training at all: evaluation, registry, serving and monitoring, but no training step and no retraining loop. Training and drift-triggered retraining are central to MLOps, and a review against a common MLOps curriculum (KodeKloud's 100 Days of MLOps: data versioning, experiment tracking, training, GPU training, registry, serving, canary deploys, drift-triggered retraining, GitOps) found this the one significant gap.

## Decision

- **Fine-tuning moves into Phase 2**, run on **one rented spot GPU instance** in the russetleaf-onprem account (for example, a g6.xlarge), created for a training run and destroyed afterwards.
- **How a run works:** a `train` workflow in `russetleaf-llm-summarizer` (on the on-premises runners) assumes a narrow **training-launcher role** and starts an instance from a OpenTofu-managed **launch template** (a GPU-ready image, an instance profile limited to reading the DVC training data and writing to the MLflow artifact bucket, outbound-only networking, a maximum run time). The instance runs the **training container**: fetch the DVC-versioned dataset, **LoRA** fine-tune the 3B base model, **evaluate against the base** (including the adversarial cases), convert to GGUF, and **register** the result in the on-premises MLflow as an `rl-local-summarizer` version with its scores and lineage. It then **terminates itself**; the workflow checks it is gone.
- **The challenger on premises:** a version that beats the base becomes the **challenger** on `rl-onprem-cp02`, gets a canary share through the gateway, and is promoted only if online evaluation holds up for a week ([ADR 2003](2003-self-hosted-model-on-cp02.md)).
- **Drift-triggered retraining:** a sustained `InputDriftDetected` or `SummaryQualityDegraded`, or enough new feedback, **opens a retraining pull request** with the drift report and the proposed dataset version; merging it starts a training run. A person decides; nothing retrains on its own.
- **Drift reports with Evidently:** the online evaluation's drift checks use **Evidently**, a widely used open-source drift tool, rather than custom code.
- **Cost controls:** the GPU quota request is made early (Phase 2 step 1.2); the instance's maximum run time, the account budget and a `TrainingInstanceRunningLong` alert stop a forgotten instance; a run costs a few dollars.
- **Training data and teachers:** curated summaries from the feedback loop and the evaluation set, plus a stronger teacher model's outputs only where the provider's terms allow; otherwise an open-weights teacher.

## Alternatives considered

- **Fine-tuning on the EKS GPU node pool** ([ADR 3002](../../phase-3-aws-russetleaf-dev/adr/3002-fine-tuning-on-eks-gpu.md)): runs inside a cluster with its policies and monitoring, but only exists if Phase 3 is built, which would tie the phases together.
- **A hosted notebook (Google Colab, SageMaker Studio Lab):** cheaper or free, but manual and outside infrastructure as code.
- **Amazon SageMaker training jobs:** managed and capable, but a separate platform from the on-premises registry, at more cost and setup than one instance.
- **Fine-tuning on CPU on premises:** impractically slow for a 3B model on these CPUs.
- **GuardDuty Runtime Monitoring on the training instance:** possible, since Falco does not run there, but not worth it for an instance that lives an hour or two with outbound-only networking and a narrow role ([ADR 1017](../../phase-1-russetleaf-dev/adr/1017-intrusion-detection-and-prevention.md)).
- **Fully automatic retraining on drift:** the textbook end state, but it spends money and changes production without review; a pull request keeps a person in the loop.

## Consequences

- Phase 2 covers the whole lifecycle on its own: data, training, evaluation, registry, deployment, monitoring and retraining.
- Phase 2 grows by about 25–40 hours and Phase 3 shrinks by about 20–35; the project as a whole grows by about 5.
- One more AWS pattern to secure: a launch template, a launcher role and an instance profile, all narrow, and a GPU quota to request.

## When to revisit

- A GPU on premises: run the same container locally and drop the rented instance.

## Open items

- Phase 2 step 1.2: the GPU quota request, sized by decision 3 of the [step 1.2 spec](../../specs/phase-2/1.2-aws-ai-resources.md#decisions) (answered A on 2026-12-29: 4 vCPUs of "All G and VT Spot Instance Requests", `L-3819A6DF`, in `us-east-1` for russetleaf-onprem, enough for one g6.xlarge) and made by the operator through the [GPU Spot quota setup guide](../setup/gpu-spot-quota.md); step 4.6: Evidently drift reports; steps 4.8–4.10: the training pipeline, the challenger and drift-triggered retraining.
- Phase 2 step 4.8: confirm the teacher model's terms before generating training data; the [step 4.8 spec](../../specs/phase-2/4.8-fine-tuning-on-a-rented-gpu.md#decisions) puts it as its decision 4, beside the GPU spend limits (decision 1), GuardDuty Runtime Monitoring on the instance, which this ADR's alternatives rejected and the spec's decision 2 reopens, Malware Protection for EC2 (decision 3) and the NVIDIA software against [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md) (decision 5), all pending the operator.
- Phase 2 steps 4.9 and 4.10: where the challenger runs, since the [memory budget](../design.md#memory-budget) leaves `rl-onprem-cp02` no room for a second model, and the promotion rule ([step 4.9 spec](../../specs/phase-2/4.9-fine-tuned-challenger.md#decisions)); the retraining pull request's credential and what it publishes ([step 4.10 spec](../../specs/phase-2/4.10-drift-triggered-retraining.md#decisions)); all pending the operator.

## References

- AWS: ["Amazon EC2 G6 Instances"](https://aws.amazon.com/ec2/instance-types/g6/) (g6.xlarge: one NVIDIA L4 with 24 GB, 4 vCPUs, 16 GiB), checked 2026-12-27
- AWS: ["Amazon EC2 service quotas"](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-resource-limits.html) (request increases ahead of need), checked 2026-12-27
- AWS: ["Change instance initiated shutdown behavior"](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/Using_ChangingInstanceInitiatedShutdownBehavior.html), checked 2026-12-27
- AWS: ["Spot Instances"](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-spot-instances.html), checked 2026-12-27
- AWS: ["Store instance launch parameters in Amazon EC2 launch templates"](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-launch-templates.html), checked 2026-12-27
- Evidently AI: ["What is Evidently?"](https://docs.evidentlyai.com/) (open source under Apache 2.0; data drift tests), checked 2026-12-27
- KodeKloud: ["Master The Full MLOps Lifecycle, Hands-On"](https://kodekloud.com/100-days-of-mlops) (the 100 Days of MLOps topics), checked 2026-12-27
- Microsoft (the paper on `arxiv.org`): ["LoRA: Low-Rank Adaptation of Large Language Models"](https://arxiv.org/abs/2106.09685), checked 2026-12-27
