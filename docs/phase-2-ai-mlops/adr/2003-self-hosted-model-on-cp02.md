# ADR 2003: Self-hosted model on rl-onprem-cp02 (CPU llama.cpp), dedicated by taint

- **Status:** Accepted
- **Date:** 2026-11-02
- **Applies to:** the on-premises cluster's `rl-onprem-cp02`, the LLM gateway, the model mirror bucket
- **Phase:** 2

> **Update ([decision log](../plan.md#decision-log), 2026-12-29):** the self-hosted model runs under an OSI-approved license, since [ADR 1053](../../phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)'s rule now covers downloaded model weights; the Decision's examples (Qwen2.5-3B, under a research-only license, and Llama 3.2 3B, under Meta's community license) are replaced. The starting model is **SmolLM3-3B** (Apache-2.0), with **Qwen3-4B-Instruct-2507** and **Granite 3.3 2B Instruct** (both Apache-2.0) as the alternatives, among which the agent may switch on step 3.1's or step 4.1's measurements, recording each switch in the decision log. Whether the model fits `rl-onprem-cp02`, and with which KV cache, is still decided by the [Phase 2 step 1.3 spec](../../specs/phase-2/1.3-memory-fit.md#decisions): at a 4k context with an f16 KV cache, SmolLM3-3B needs about 2.07 GiB against that spec's 1.8 GiB budget ([step 1.1 spec](../../specs/phase-2/1.1-summarizer-repo.md#decisions), decision 2).

## Context

The gateway ([ADR 2002](2002-summary-pipeline-architecture.md)) needs a fallback that does not depend on Bedrock, and the project should show model serving on Kubernetes, not only API calls. The on-premises environment has no GPU. `rl-onprem-cp02` (a Dell OptiPlex 3050 with a 4-core i5-6500T and 8 GB) is an etcd member and control-plane node, so anything heavy on it risks the cluster's stability.

## Decision

- **llama.cpp (CPU build)** serving a 4-bit **3B model** (for example, Qwen2.5-3B or Llama 3.2 3B) through its OpenAI-compatible server, behind the gateway as the fallback and canary target.
- **`rl-onprem-cp02` becomes the dedicated LLM node** in Phase 2: label `workload=llm`, taint `dedicated=llm:NoSchedule`; only the model server (plus node agents and the CI runners, which tolerate the taint) runs there. In Phase 1, `rl-onprem-cp02` is an ordinary third node.
- **Protect etcd:** a **CPU limit** on llama.cpp (and the runners) that leaves about one core free, memory limits leaving about 1 GB free, and etcd latency watched while summaries run ([ADR 1026](../../phase-1-russetleaf-dev/adr/1026-cpu-limits.md)).
- **Model files from a mirror bucket** in S3, fed from the MLflow registry ([ADR 2001](2001-mlops-lifecycle.md)), so rebuilds do not depend on Hugging Face and every file in use has a registry entry.
- **The model stays loaded**; KEDA scales only the summarizer.

## Alternatives considered

- **Bedrock only:** simpler and better quality, but no fallback during Bedrock outages or throttling, and a dependence on one provider for every summary.
- **Running the model on `rl-onprem-cp03`:** more CPU and memory, but `rl-onprem-cp03` already carries most of the platform; mixing them makes both less predictable.
- **Ollama:** friendlier, but less control over the server and metrics than llama.cpp directly.
- **A cheap GPU card or a GPU mini PC on premises:** much faster, but extra hardware cost and power; revisit if the AI work grows.

## Consequences

- Summaries from the local model are slow (seconds to tens of seconds each) but fine for a queue-based pipeline.
- `rl-onprem-cp02`'s memory use rises to about 6.5–7 GB, so it can no longer take overflow from `rl-onprem-cp03`.
- The fallback path is exercised in the burst test and in the node-failure drill (`rl-onprem-cp02` offline: the gateway uses Bedrock only).

## When to revisit

- A GPU on premises: move the model to it, and run fine-tuning locally ([ADR 2005](2005-fine-tuning-on-a-rented-gpu.md)).
- etcd latency alerts while summaries run: lower llama.cpp's CPU limit or move the model off a control-plane node.

## Open items

- Phase 2 step 1.3: label and taint `rl-onprem-cp02`, and measure its memory once it is dedicated, which settles whether the model fits (decision 1 of the [step 1.3 spec](../../specs/phase-2/1.3-memory-fit.md#decisions), pending the operator); step 3.1: deploy llama.cpp and record time per summary and memory use, with what is done if the model does not fit and llama.cpp's CPU limit (decisions 2 and 3 of the [step 3.1 spec](../../specs/phase-2/3.1-llama-cpp.md#decisions), pending the operator); step 3.2: gateway routing.

## References

- ggml-org: ["llama.cpp/tools/server at master"](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) ("OpenAI API compatible chat completions, responses, and embeddings routes"; a Prometheus-compatible metrics endpoint with `--metrics`), checked 2026-12-27
- Intel: ["Intel Core i5-6500T Processor (6M Cache, up to 3.10 GHz) - Product Specifications"](https://www.intel.com/content/www/us/en/products/sku/88183/intel-core-i56500t-processor-6m-cache-up-to-3-10-ghz/specifications.html) (4 cores, 4 threads), checked 2026-12-27
- Qwen: ["`Qwen/Qwen2.5-3B-Instruct`"](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct) (3.09B parameters; license `qwen-research`), checked 2026-12-27
- Meta: ["`meta-llama/Llama-3.2-3B-Instruct`"](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct) (3.21B parameters; the Llama 3.2 Community License), checked 2026-12-27
- Hugging Face: ["`HuggingFaceTB/SmolLM3-3B`"](https://huggingface.co/HuggingFaceTB/SmolLM3-3B) (3B parameters; license `apache-2.0`), ["`Qwen/Qwen3-4B-Instruct-2507`"](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) (4.0B parameters; license `apache-2.0`) and ["`ibm-granite/granite-3.3-2b-instruct`"](https://huggingface.co/ibm-granite/granite-3.3-2b-instruct) (the page shows <!-- vale Google.Units = NO -->"3B params"<!-- vale Google.Units = YES --> under "Model size", though the model's name says 2B; license `apache-2.0`), the models of the Update of 2026-12-29 ([step 1.1 spec](../../specs/phase-2/1.1-summarizer-repo.md#context)), checked 2026-12-29
- Kubernetes: ["Taints and Tolerations"](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) (dedicated nodes: a `dedicated=groupName:NoSchedule` taint and a matching label), checked 2026-12-27
