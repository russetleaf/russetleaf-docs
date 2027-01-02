# ADR 1030: GitHub Actions for CI/CD, public repositories early, and the runner strategy

- **Status:** Accepted; Jenkins alternative expanded 2026-11-06
- **Date:** 2026-11-01
- **Applies to:** all four repos (and repos created from the golden-path template)
- **Phase:** 1. Later: Phase 2 adds `russetleaf-llm-summarizer`; Phase 3 runs the demo workflows on the on-premises runners.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** the **self-hosted runners serve only one private repository, `russetleaf-onprem-jobs`**, on the **GitHub Team** plan, and the public repositories trigger its workflows from `main` with `workflow_dispatch` through the GitHub App `russetleaf-dispatch` ([step 5.5 spec](../../specs/phase-1/5.5-self-hosted-runners.md#decisions); [decision log](../plan.md#decision-log)). This replaces "the self-hosted label limited to specific trusted workflows" below, since limits by workflow exist only on GitHub Enterprise Cloud. GitHub's guidance: "We recommend that you only use self-hosted runners with private repositories. This is because forks of your public repository can potentially run dangerous code on your self-hosted runner machine by creating a pull request that executes the code in a workflow." The Team plan keeps rulesets and environments on that private repository, which GitHub Free does not give private repositories. The included Actions compute of GitHub Free is now expressed as 12 USD a month rather than about 2,000 minutes, and standard GitHub-hosted runners in public repositories and self-hosted runners stay free. A per-minute platform charge for self-hosted runners, announced for 2026-03-01, was postponed and appears on no current billing page; it is checked under **When to revisit**.

> **Update (2027-01-02):** the **When to revisit** trigger "GitHub starts charging for self-hosted runner minutes" was checked on 2027-01-02, after the announced date of 2026-03-01 had passed, and is not met, so the decision stands unchanged. GitHub's changelog entry of 2025-12-16, in its Update section, says: "We’re postponing the announced billing change for self-hosted GitHub Actions to take time to re-evaluate our approach.", and gives no new date ([GitHub changelog: "Update to GitHub Actions pricing"](https://github.blog/changelog/2025-12-16-coming-soon-simpler-pricing-and-a-better-experience-for-github-actions/)). GitHub Docs still list self-hosted runners as free: "The following usage remains free independently and does not reduce the included compute usage:", followed by "Standard GitHub-hosted runners in public repositories." and "Self-hosted runners." ([GitHub Docs: "GitHub Actions billing"](https://docs.github.com/en/billing/concepts/product-billing/github-actions)). Every `runs-on` in the workflows of the five repositories names a GitHub-hosted runner (`ubuntu-24.04` or `ubuntu-latest`), so no self-hosted runner minutes are used yet. The next check is due on 2027-04-02, or earlier when Phase 1 step 5.5 builds the self-hosted runners.

## Context

The project needs CI for OpenTofu, manifests, images, charts, evaluation and promotion, plus scheduled workflows (scans, reports, demos). The code lives on GitHub. The repos were planned to stay **private** until the end (Phase 1 step 9.2), but GitHub's free plan gives private repos only about **2,000 Actions minutes a month** (check current limits), which image builds, kind clusters, scans and integration tests across four repos would use up quickly. Some jobs also need to reach the on-premises cluster or a restricted EKS API.

## Decision

- **GitHub Actions** is the CI/CD platform, with OIDC to AWS (no stored keys), GitHub Environments for approvals, and reusable workflows (including the SLSA build workflow, [ADR 1013](1013-image-supply-chain.md)).
- **Make the repositories public early** (Phase 1 step 1.1, right after a `gitleaks` scan of their history). By design nothing secret is in Git, and public repos get **free GitHub-hosted runner minutes**, free code scanning and push protection, and public GHCR packages (no storage limit or pull secrets; [ADR 1004](1004-ghcr-not-ecr.md)).
- **Runner strategy:**
    - **GitHub-hosted runners** for most jobs (linting, scans, builds, kind tests).
    - **Self-hosted, ephemeral ARC runners** on the on-premises cluster (under gVisor, [ADR 1009](1009-gvisor-sandboxing.md)) for jobs that must reach the on-premises cluster: the evaluation gate, `staging-test`, on-premises OpenTofu applies, and the **AWS demo workflows** (so the EKS API endpoint can be restricted to the main network's address).
    - Public-repo protections: approval required for workflows from fork pull requests, and the self-hosted label limited to specific trusted workflows.

## Alternatives considered

- **Private repos until the end:** hides work in progress, but runs into the minute limit (or costs a paid plan) and private-package limits.
- **GitLab CI or another platform:** capable, but the code, packages, attestations and code scanning are on GitHub; moving CI elsewhere adds integration work.
- **Self-hosted runners for everything:** no minute limits, but runs untrusted pull-request code on premises for jobs that do not need to, and uses on-premises cluster capacity.
- **Jenkins:** the most widely used self-hosted CI server, with full control over pipelines, no dependence on a CI vendor, and a plugin for almost anything. Against it here:
    - **A server to run:** the Jenkins controller would need memory on the three-node on-premises cluster ([ADR 1020](1020-three-node-ha-onprem-cluster.md)), backups of its configuration and job history, upgrades, and a way to recover it, and it would become one more thing that has to work before anything can be released.
    - **Plugins:** most of its features (Git, Kubernetes agents, credentials, pipelines) come from plugins, which are the source of most of its security advisories and need to be kept current and compatible with each other.
    - **Stored credentials:** Jenkins keeps its own credential store, so it would hold long-lived AWS keys and tokens, where GitHub Actions signs in to AWS with **OIDC** and holds none.
    - **Integration the project relies on:** pull request checks and required reviews, GitHub Environments for approvals, GHCR, signed build provenance (`actions/attest-build-provenance`, [ADR 1013](1013-image-supply-chain.md)), code scanning, and free runner minutes for public repos all come with GitHub Actions; with Jenkins each would be a plugin or custom work, and its agents would run untrusted pull-request code on premises.
- **Tekton or Argo Workflows for CI:** Kubernetes-native, but they share Jenkins' running cost on the on-premises cluster and have less of GitHub's integration; Argo Workflows is used for ML pipelines ([ADR 2001](../../phase-2-ai-mlops/adr/2001-mlops-lifecycle.md)), not general CI.

## Consequences

- No CI minute or package-storage limits; work in progress is visible publicly (acceptable, since nothing secret is in Git, and the full history stays open to audit).
- Fork pull requests must be handled carefully on self-hosted runners (approval, label restrictions, ephemeral gVisor runners).
- The EKS API can be locked to the site's public address because demo workflows run on premises.

## When to revisit

- GitHub starts charging for self-hosted runner minutes (announced for 2026-03-01, then postponed): weigh the cost against GitHub-hosted runners with a network connection, or no self-hosted runners.
- The project needs private code: move to a paid plan, or run most CI on self-hosted runners.
- GitHub's free-tier terms change.
- The code moves off GitHub, or pipelines need control that GitHub Actions cannot give (for example, builds that must run entirely on the project's own hardware): reconsider a self-hosted server such as Jenkins, or the CI of the new code host.

## Open items

- Phase 1 step 1.1: scan and make the repos public; step 5.5: runners; Phase 3 steps 1.4 and 5.1: the restricted endpoint and demo workflows on on-premises runners.

## References

- GitHub: ["Adding self-hosted runners"](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners), checked 2026-12-27
- GitHub: ["Secure use reference"](https://docs.github.com/en/actions/reference/security/secure-use), checked 2026-12-27
- GitHub: ["Managing access to self-hosted runners using groups"](https://docs.github.com/en/enterprise-cloud@latest/actions/how-tos/manage-runners/self-hosted-runners/manage-access) (the GitHub Enterprise Cloud version, the only one with "Changing which workflows can access a runner group"), checked 2026-12-27
- GitHub: ["GitHub Actions billing"](https://docs.github.com/en/billing/concepts/product-billing/github-actions), checked 2027-01-02
- GitHub changelog: ["Update to GitHub Actions pricing"](https://github.blog/changelog/2025-12-16-coming-soon-simpler-pricing-and-a-better-experience-for-github-actions/) (2025-12-16, with its Update section), checked 2027-01-02
- GitHub: ["GitHub's plans"](https://docs.github.com/en/get-started/learning-about-github/githubs-plans), checked 2026-12-27
- GitHub: ["About rulesets"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets), checked 2026-12-27
- GitHub: ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), checked 2026-12-27
- GitHub: ["Approving workflow runs from forks"](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/approve-runs-from-forks), checked 2026-12-27
- GitHub: ["Configuring OpenID Connect in Amazon Web Services"](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws), checked 2026-12-27
- GitHub: ["Actions Runner Controller"](https://docs.github.com/en/actions/concepts/runners/actions-runner-controller), checked 2026-12-27
