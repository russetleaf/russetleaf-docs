# ADR 1006: Distributed tracing with Tempo and OpenTelemetry

- **Status:** Accepted; updated by [ADR 1020](1020-three-node-ha-onprem-cluster.md)
- **Date:** 2026-11-01
- **Applies to:** both sites (on for every aws.russetleaf.dev demo; always on, sampled, for russetleaf.dev)
- **Phase:** 1 (page traces, always on in the on-premises cluster). Later: Phase 2 traces the summary pipeline end to end (100% of summary jobs); Phase 3 runs Tempo on every demo.

> **Update ([ADR 1020](1020-three-node-ha-onprem-cluster.md), 2026-11-01):** The on-premises cluster now has three nodes (`rl-onprem-cp03`: i5-8500T, 16 GB), so **Tempo runs always on in the on-premises cluster** (sampled, 3-day retention), not on demand.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27, the operator's decision):** Tempo 3.0 changed the deployment modes this decision chose from. The single binary (monolithic mode, `-target=all`) remains, and "In monolithic mode, Tempo runs all components in-process without Kafka" (Grafana, "Deployment modes"); but "the `scalable-single-binary` target is removed", so the step up from one binary is microservices mode, where "a Kafka-compatible system provides durable buffering between ingestion and downstream components" (Grafana, "Version 3.0 release notes"). Grafana's deployment page says "While it's possible to deploy monolithic mode in a Kubernetes cluster, it is not recommended for production use" (Grafana, "Deploy Tempo"). The operator reviewed these changes and **kept the single binary on premises, as an accepted departure from Grafana's guidance** (see **Decision**); the step up under **When to revisit** is now microservices mode with a Kafka-compatible broker, and step 7.4 checks that a supported single-binary Helm chart for Tempo 3.x still exists before installing it.

> **Update ([step 7.4 spec](../../specs/phase-1/7.4-tracing-tempo.md), 2026-12-28):** Grafana moved its Tempo Helm charts out of `grafana/helm-charts`: the `tempo` chart's README says "This chart has been migrated to grafana-community/helm-charts", and "After January 30th, 2026, updates and support for this chart will be provided in the new repository" ([`grafana/helm-charts`, `charts/tempo/README.md`](https://github.com/grafana/helm-charts/blob/main/charts/tempo/README.md)). The single-binary chart now lives in [`grafana-community/helm-charts`](https://github.com/grafana-community/helm-charts) as `tempo` ("Grafana Tempo Single Binary Mode"), whose README says "The code is provided as-is with no warranties"; step 4.6 already installs Loki from the same repository. Which chart step 7.4 installs is the step spec's decision 1, pending.

> **Update ([step 7.4 spec](../../specs/phase-1/7.4-tracing-tempo.md), decision 1, 2026-12-28 and 2026-12-29):** Decision 1 was settled **A** by an agent on 2026-12-28 and **reopened on 2026-12-29, pending the operator**, since this ADR's **When to revisit** trigger had fired and the judgment that a met trigger leaves the decision unchanged is the operator's. Option A, which the build uses meanwhile, is the community `tempo` chart, single binary, at 3.2.2 (Tempo 3.1.2), installed from the community HTTP repository as Loki is and pinned by version, with the image pinned by tag and digest. The chart is community-maintained with no vendor support statement, the same as Loki's; if it stops being maintained, Tempo moves to the project's own manifests (the spec's option C). Moving both charts to the repository's signed OCI artifacts, with signature checks, is improvement I1-165 in the [improvements list](../improvements.md). The build (`russetleaf-gitops` pull request [#71](https://github.com/russetleaf/russetleaf-gitops/pull/71)) keeps the sampling at about 10% (`parentbased_traceidratio`, 0.1) and the 3-day retention; it requests 512 MiB of memory with a 1 GiB limit, from the design's estimate of roughly 200–500 MB. The memory measured over the first week replaces that estimate in a later update.

## Context

The design already has metrics (Prometheus), logs (Loki + Alloy), network flows (Hubble) and security events (Falco). Tracing was listed only as an optional WordPress-only extra, and the AWS plan had no step for it. The AI summary pipeline (WordPress → SQS → summarizer → LiteLLM gateway → Bedrock or llama.cpp) is asynchronous and crosses several services: when a summary is slow or fails, metrics and logs show *that* something went wrong, but not easily *where*.

Constraints: `rl-onprem-cp01` of the on-premises environment has 8 GB of RAM and is close to its limit; EKS (demos only) has memory to spare; cost must stay near zero.

## Decision

- **Instrument with OpenTelemetry everywhere it matters**, built into the images and off unless an endpoint is configured:
    - WordPress: the OpenTelemetry PHP extension and Composer packages (auto-instrumentation for WordPress, database access and HTTP calls). **No WordPress plugin.**
    - The custom summary-queue must-use plugin adds the W3C `traceparent` to each SQS message's attributes.
    - The summarizer: the OpenTelemetry Python SDK, continuing the trace from the message.
    - The LiteLLM gateway: its built-in OpenTelemetry support.
- **Grafana Alloy** (already deployed for logs) receives traces over OTLP and forwards them to **Grafana Tempo** (single-binary mode, S3 storage).
- **Single-binary Tempo on Kubernetes on premises is an accepted departure from Grafana's guidance,** decided by the operator ([decision log](../plan.md#decision-log), 2026-12-27): Grafana says monolithic mode on Kubernetes "is not recommended for production use", and no Grafana page endorses it for production on Kubernetes, so keeping it is the project's own judgment. The reasons: traces are sampled (~10% of page requests) diagnostic data kept for 3 days; a restart loses only the traces not yet flushed to S3; nothing the site depends on reads Tempo; and microservices mode needs a Kafka-compatible broker (three replicas), which would add several GB of memory and a new stateful service to run, back up and upgrade, roughly 10–16 more hours in step 7.4, for the project's least important data.
- **aws.russetleaf.dev:** tracing **on for every demo**, 100% sampling, 7-day retention in a bucket that survives teardown.
- **russetleaf.dev:** tracing **always on** (since [ADR 1020](1020-three-node-ha-onprem-cluster.md)), ~10% sampling of page requests and 100% of summary jobs (Phase 2), 3-day retention.
- **Spans hold metadata only**: no post content, prompts or summaries.

## Alternatives considered

- **WordPress-only tracing (the previous plan):** misses the asynchronous AI pipeline, where tracing helps most.
- **Jaeger:** a well-known tracing backend, but a separate UI from Grafana, and its storage options are heavier for this setup; Tempo integrates directly with Grafana, Loki and Prometheus.
- **AWS X-Ray:** AWS-native, but does not cover the on-premises site, and would split tracing between two tools.
- **A separate OpenTelemetry Collector:** unnecessary, since Alloy already runs on every node and handles OTLP.
- ~~**Always-on Tempo on premises:** does not fit `rl-onprem-cp01`'s memory alongside everything else.~~ **Superseded by [ADR 1020](1020-three-node-ha-onprem-cluster.md):** with three nodes (`rl-onprem-cp03` has 16 GB), Tempo now runs always on in the on-premises cluster.

## Consequences

- One trace shows a post's whole journey, including which model answered and how long each step took: useful for debugging and a strong demo.
- Trace IDs in logs link traces and logs in Grafana; exemplars link latency metrics to example traces.
- The summarizer and summary-queue plugin carry a little extra code for propagating trace context through SQS.
- On-premises tracing is sampled, so a rare slow request may need the sampling rate raised for a while to capture it.
- Traces Tempo has received but not yet flushed to S3 are lost when its pod or node restarts (an upgrade, a node reboot or failure), because monolithic mode has no durable buffer in front of it; a gap of recent traces is accepted (risk R25 in the [risk register](../../security/risk-register.md)).

## When to revisit

- Tempo's memory on `rl-onprem-cp03` grows too large: lower the sampling rate or retention.
- Trace volume growing beyond what single-binary Tempo handles, or traces becoming data the site or its operations depend on: move to microservices mode with a Kafka-compatible broker, the only scalable mode since Tempo 3.0.
- Grafana no longer publishing or supporting a single-binary Helm chart for Tempo 3.x (checked by step 7.4 before installing): the decision reopens.
- A move fully into AWS: reconsider X-Ray or AWS's managed options.

## Open items

- Phase 1 step 7.4: before installing, check that Grafana still publishes and supports a single-binary Helm chart for Tempo 3.x; if it does not, this decision reopens.
- Phase 1 step 7.4: record Tempo's memory use and the sampling rates that work.
- Phase 3 step 2.4: before starting, review whether the on-premises departure from Grafana's guidance (single-binary Tempo on Kubernetes, accepted on 2026-12-27) also applies to the EKS demos, which live a few hours with 100% sampling and keep 7 days of traces in a bucket that outlives each demo; record the decision in the decision log.
- Phase 3 step 2.4: Tempo on EKS, on for every demo; confirm a page request's trace and add a screenshot to the docs.
- Confirm the current OpenTelemetry PHP package names for WordPress, database and HTTP auto-instrumentation when building the image.

## References

- Grafana: ["Deploy Tempo"](https://grafana.com/docs/tempo/latest/setup/deployment/), checked 2026-12-27
- Grafana: ["Deployment modes"](https://grafana.com/docs/tempo/latest/set-up-for-tracing/setup-tempo/plan/deployment-modes/), checked 2026-12-27
- Grafana: ["Version 3.0 release notes"](https://grafana.com/docs/tempo/latest/release-notes/v3-0/), checked 2026-12-27
- Grafana: ["Amazon S3 and S3-compatible storage"](https://grafana.com/docs/tempo/latest/configuration/hosted-storage/s3/), checked 2026-12-27
- Grafana: ["otelcol.receiver.otlp"](https://grafana.com/docs/alloy/latest/reference/components/otelcol/otelcol.receiver.otlp/), checked 2026-12-27
- OpenTelemetry: ["PHP zero-code instrumentation"](https://opentelemetry.io/docs/zero-code/php/auto/), checked 2026-12-27
- OpenTelemetry: ["OpenTelemetry Wordpress auto-instrumentation"](https://github.com/open-telemetry/opentelemetry-php-contrib/tree/main/src/Instrumentation/Wordpress), checked 2026-12-27
- LiteLLM: ["OpenTelemetry Tracing for LiteLLM: v1 Setup"](https://docs.litellm.ai/docs/observability/opentelemetry_integration), checked 2026-12-27
- W3C: ["Trace Context"](https://www.w3.org/TR/trace-context/), checked 2026-12-27
