# ADR 1013: Image supply chain: SLSA provenance, Opengrep for SAST, and the build pipeline's tools

- **Status:** Accepted; updated by [ADR 1053](1053-open-source-tools-by-default.md) (Opengrep instead of Semgrep, 2026-11-06)
- **Date:** 2026-11-01
- **Applies to:** `russetleaf-wordpress` and `russetleaf-llm-summarizer` (and Scorecard on all four repos)
- **Phase:** 1 (`russetleaf-wordpress`). Later: Phase 2 builds `russetleaf-llm-summarizer` through the same pipeline.

> **Update ([ADR 1053](1053-open-source-tools-by-default.md), 2026-11-06):** SAST uses **Opengrep**, the open-source fork of Semgrep's engine, with the same rule syntax, because Semgrep moved features and its maintained rules away from open source. The rules are the project's own plus open rule sets. The reasoning below for Semgrep over CodeQL applies to Opengrep unchanged.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** from version 4, `actions/attest-build-provenance` is a wrapper around `actions/attest`, and its README says new implementations should use `actions/attest` instead; existing users may keep it ([actions/attest-build-provenance](https://github.com/actions/attest-build-provenance), read 2026-12-27). The decision (signed SLSA provenance from GitHub's artifact attestations, built in a reusable workflow) is unchanged; step 5.1 chooses which of the two actions the release workflow calls.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** a reusable workflow alone does not give **SLSA Build Level 3**. SLSA asks the build platform to "prevent secret material used to sign the provenance from being accessible to the user-defined build steps" ([SLSA v1.2 build track basics](https://slsa.dev/spec/v1.2/build-track-basics), the same words as v1.1's, checked 2026-12-29), while GitHub says only that "Artifact attestations by itself provides SLSA v1.0 Build Level 2" and that "Reusable workflows can provide isolation between the build process and the calling workflow, to meet SLSA v1.0 Build Level 3" ([Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)). The project claims Build L3 because `build.yml` keeps the signing credentials (`id-token`, `attestations`, `artifact-metadata` and `packages` write) only in publish jobs that run none of the repository's code, after build jobs that hold only `contents: read` ([step 5.1 spec](../../specs/phase-1/5.1-wordpress-image.md); project review finding 6a). `gh attestation verify` also takes `--source-ref refs/heads/main` and `--deny-self-hosted-runners` (finding 6f).

> **Update (2026-12-29, ADR review):** Kyverno no longer verifies images with `ClusterPolicy` `verifyImages` rules: "ClusterPolicy, Policy, CleanupPolicy, and the legacy kyverno.io PolicyException are deprecated as of Kyverno v1.19" and "will be removed in v1.20" ([Kyverno: "Migrating to CEL Policies"](https://kyverno.io/docs/guides/migration-to-cel/)), and the replacement, `ImageValidatingPolicy` (`policies.kyverno.io/v1`), is marked "Stable•Kyverno v1.20.0" ([Kyverno: "ImageValidatingPolicy"](https://kyverno.io/docs/policy-types/image-validating-policy/)), both read 2026-12-29. The [step 6.1 spec](../../specs/phase-1/6.1-kyverno.md) already builds the image policies as `ImageValidatingPolicy`. This meets the **When to revisit** trigger "Kyverno's support for verifying GitHub attestation bundles changes"; whether the decision stands is pending the operator, as the brief under [Pending revisit (2026-12-29)](#pending-revisit-2026-12-29) sets out, and until it is answered the decision below stands.

## Context

The image pipelines already had gitleaks, Checkov, Trivy (critical vulnerabilities), WPScan, Syft SBOMs, cosign keyless signing, signed SBOM attestations and Rekor transparency-log entries, with Kyverno verifying signatures and SBOM attestations at admission. Missing were: language linting and application security analysis (SAST) for the project's own Python and PHP; dependency checks before the build; Dockerfile linting; deeper workflow security analysis; checks on the built image's properties; secrets baked into image layers; **build provenance** (how and where an image was built); in-pipeline verification of signatures; and an audit of the repos' own security practices.

## Decision

- **SLSA build provenance** with GitHub's `actions/attest-build-provenance` on every release, with the image build run as a **reusable workflow** (a shared build workflow called by each repo's release workflow), so the provenance meets **SLSA Build Level 3** (with the signing credentials kept out of the build jobs, as the 2026-12-27 Update note sets) (Level 2 without the reusable workflow); Kyverno verifies the reusable workflow's identity: a signed record of the repo, commit, workflow and runner that built each image, stored with the image and recorded in Rekor (public repos). **Kyverno requires** the provenance attestation, alongside the signature and the SBOM attestation.
- **Semgrep Community Edition** for SAST across Python and PHP, rather than CodeQL.
- **Linters:** hadolint (Dockerfiles); ruff and mypy (Python); PHP_CodeSniffer with the WordPress Coding Standards, and PHPStan (PHP).
- **Dependency checks before build:** `composer audit`, pip-audit, and GitHub's dependency-review action.
- **zizmor** for GitHub Actions workflow security, alongside Checkov's workflow checks.
- **Trivy** with its secret and misconfiguration scanners as well as vulnerabilities; accepted findings in `.trivyignore` with reasons and expiry dates.
- **container-structure-test** for the built image's properties.
- **Verify in the pipeline** (`cosign verify`, `cosign verify-attestation`, `gh attestation verify`) before opening the version-bump pull request; record digests and Rekor links in release notes.
- **OpenSSF Scorecard** weekly on all four repos.

## Alternatives considered

- **CodeQL instead of Semgrep:** deeper analysis and free on public repos, but does not support PHP; running both would duplicate Python coverage. CodeQL could be added for Python later.
- **BuildKit's built-in provenance and SBOM attestations** (`docker buildx --provenance --sbom`): stored in the registry, but not signed with the same keyless identity the rest of the pipeline and Kyverno already use; GitHub's attestations integrate with `gh attestation verify` and Sigstore.
- **SLSA Build Level 3 with the SLSA GitHub generator:** a stronger isolation guarantee, but more workflow complexity. *[Corrected:]* GitHub's artifact attestations on their own provide **SLSA Build Level 2** provenance; GitHub documents reaching **Build Level 3** by running the build in a **reusable workflow**, which isolates the build definition from the calling repository. This project adopts that (see Decision), with the signing credentials kept in publish jobs that run none of the repository's code (the 2026-12-27 Update note), rather than the separate SLSA generator.
- **Docker Scout, Snyk Container, Grype:** overlap with Trivy.
- **Chainguard or Wolfi base images:** smaller attack surface, but the free tier offers only `latest` tags, conflicting with pinned versions.

## Consequences

- Every released image carries three verifiable, Rekor-logged records (signature, SBOM, provenance), all checked in the pipeline and again by Kyverno at admission.
- The project's own code is linted and security-scanned in both languages before any image is built.
- More CI time per pull request (roughly a few minutes), and more tools to keep updated (Renovate and `.mise.toml` cover them).
- PHP tools run inside a container in CI (and locally), so no PHP is needed on the workstation.
- Scorecard results are public on each repo, which motivates keeping practices tidy.

## When to revisit

- Kyverno's support for verifying GitHub attestation bundles changes, or GitHub's attestation format changes.
- The project needs SLSA Build Level 3 guarantees explicitly (for example, for a customer requirement).
- Chainguard or Wolfi offers pinned versions on a free tier.

## Pending revisit (2026-12-29)

**Decision 1 of 1: does admission-time verification with Kyverno stand now that `ClusterPolicy` is removed?** (pending the operator; in the decision-brief form of AGENTS.md)

**The problem.** This ADR has Kyverno verify each image's signature, SBOM attestation and provenance at admission, a design written against Kyverno's `ClusterPolicy` `verifyImages` rules. Kyverno 1.20 no longer runs `ClusterPolicy`; image verification is now the `ImageValidatingPolicy` type, stable from v1.20.0, which the [step 6.1 spec](../../specs/phase-1/6.1-kyverno.md) already uses (its decision 1, the CEL types). The ADR's trigger "Kyverno's support for verifying GitHub attestation bundles changes" is met, and judging that a met trigger leaves the decision unchanged is the operator's.

**The standard:**

- NIST SP 800-53 Rev. 5, SR-4 Provenance ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-4/), read 2026-12-29): "Document, monitor, and maintain valid provenance of the following systems, system components, and associated data: [Assignment: organization-defined systems, system components, and associated data]."
- SLSA v1.2, [Build track basics](https://slsa.dev/spec/v1.2/build-track-basics), read 2026-12-29: Build L2 consumers "Validate the authenticity of the provenance", and Build L3 platforms "prevent secret material used to sign the provenance from being accessible to the user-defined build steps".
- Kyverno, [Migrating to CEL Policies](https://kyverno.io/docs/guides/migration-to-cel/), read 2026-12-29: "ClusterPolicy, Policy, CleanupPolicy, and the legacy kyverno.io PolicyException are deprecated as of Kyverno v1.19" and "will be removed in v1.20."; its field map moves `spec.rules.verifyImages.attestors` to `spec.attestors` and `spec.rules.verifyImages.attestations` to "`spec.attestations` and `spec.validations`". [ImageValidatingPolicy](https://kyverno.io/docs/policy-types/image-validating-policy/), read 2026-12-29: "a Kyverno policy type designed for verifying container image signatures and attestations", "Stable•Kyverno v1.20.0".

**Options:**

- **A: the decision stands, with `ImageValidatingPolicy` as the mechanism.** What gets built: this ADR's Decision and Open items name `ImageValidatingPolicy` in place of `verifyImages`; step 6.1 builds as its spec already says. Cost: about 0.25 hours, $0. Risk: the type is new, and the step 6.1 spec records gaps to test (Fulcio's newer extensions accepted only from v1.20.1, cosign v3 bundles and Rekor v2 not covered by Kyverno's documentation). Work later: none beyond step 6.1's tests. Departure: none.
- **B: move admission-time verification to another controller** (for example, Sigstore's policy-controller), Kyverno kept for the other policies. What gets built: a second admission controller, its policies and tests, and step 6.1's spec and [ADR 1035](1035-platform-security.md)'s webhook settings changed. Cost: about 8–12 hours, $0, and one more webhook to keep highly available. Risk: two admission controllers, each fail-closed, double the ways a webhook outage refuses pods. Work later: a second component to update. Departure: from this ADR and the step 6.1 spec.

**Recommendation: A.** SR-4 and SLSA Build L2 ask that provenance be maintained and its authenticity validated by the consumer; `ImageValidatingPolicy` does exactly the work `verifyImages` did, field for field in Kyverno's own map, and step 6.1 is already designed on it. B adds a second fail-closed webhook for no added check.

## Open items

- Phase 1 step 5.1 and Phase 2 step 2.4: implement the pipeline in both repos; record the first release's Rekor links.
- Phase 1 step 6.1: confirm Kyverno can verify the GitHub provenance attestation with the release workflow's identity, and enforce it.
- Record the initial OpenSSF Scorecard scores in the decision log.
- Which tool writes the SBOM, Syft or Trivy: the documents name Syft, and the step 5.1 build uses Trivy (project review finding 6g); pending the operator as the [step 5.1 spec](../../specs/phase-1/5.1-wordpress-image.md)'s decision 11.

## References

- GitHub: ["Artifact attestations"](https://docs.github.com/en/actions/concepts/security/artifact-attestations), checked 2026-12-27
- GitHub: ["Using artifact attestations and reusable workflows to achieve SLSA v1 Build Level 3"](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/increase-security-rating), checked 2026-12-27
- GitHub: ["Action for generating build provenance attestations for workflow artifacts"](https://github.com/actions/attest-build-provenance), checked 2026-12-27
- Kyverno: ["Sigstore"](https://release-1-18-0.kyverno.io/docs/policy-types/cluster-policy/verify-images/sigstore/) (the `ClusterPolicy` form, as of Kyverno 1.18), checked 2026-12-27
- Kyverno: ["ImageValidatingPolicy"](https://kyverno.io/docs/policy-types/image-validating-policy/), checked 2026-12-29
- Kyverno: ["Migrating to CEL Policies"](https://kyverno.io/docs/guides/migration-to-cel/), checked 2026-12-29
- NIST: ["SR-4: Provenance"](https://csf.tools/reference/nist-sp-800-53/r5/sr/sr-4/) (NIST SP 800-53 Rev. 5), checked 2026-12-29
- SLSA: ["Build track basics"](https://slsa.dev/spec/v1.2/build-track-basics) (SLSA v1.2), checked 2026-12-29
- GitHub: ["Supported languages and frameworks"](https://codeql.github.com/docs/codeql-overview/supported-languages-and-frameworks/), checked 2026-12-27
- Docker: ["Build attestations"](https://docs.docker.com/build/metadata/attestations/), checked 2026-12-27
- Aqua Security: ["Secret"](https://trivy.dev/latest/docs/scanner/secret/), checked 2026-12-27
- zizmor: ["Welcome"](https://docs.zizmor.sh/), checked 2026-12-27
- Google: ["container-structure-test: validate the structure of your container images"](https://github.com/GoogleContainerTools/container-structure-test), checked 2026-12-27
- OpenSSF: ["OpenSSF Scorecard: Security health metrics for Open Source"](https://github.com/ossf/scorecard), checked 2026-12-27
- OpenSSF: ["Official GitHub Action for OpenSSF Scorecard"](https://github.com/ossf/scorecard-action), checked 2026-12-27
- Chainguard: ["Understanding Chainguard's container image categories"](https://www.chainguard.dev/docs/chainguard/containers/concepts/container-categories), checked 2026-12-27
