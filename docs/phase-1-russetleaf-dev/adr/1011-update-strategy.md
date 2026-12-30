# ADR 1011: Update strategy: Git-driven, risk-tiered updates with Renovate

- **Status:** Accepted
- **Date:** 2026-11-01
- **Applies to:** both sites and all four repos
- **Phase:** 1. Later: Phase 2 adds model and summarizer updates; Phase 3 adds EKS versions and add-ons.

> **Update ([decision log](../plan.md#decision-log), 2026-12-01, step 1.2):** security updates have **deadlines by severity**, counted from when the advisory or scanner finding is published, instead of one 48-hour rule for everything. A vulnerability in **CISA's Known Exploited Vulnerabilities catalog**, or rated **critical**, is fixed within **7 days**, and within **48 hours** for WordPress core, plugins and themes, as before; **high** within **30 days**; **medium** within **90 days**; **low** at the next routine update. The severity is the one the scanner or advisory gives (WPScan, Trivy, Renovate's alerts, the vendor's advisory). Where no fix exists by the deadline, the risk is reduced another way (a WAF rule, removing the plugin, turning the feature off: `emergency-vulnerability.md`) and recorded in the [risk register](../../security/risk-register.md). From step 5.1, when the scanners run, the weekly progress review lists every vulnerability past its deadline. A WPScan finding without a severity (its free plan gives none) is treated as critical, so a WordPress one is due within 48 hours; it is labeled `deadline:unrated`, its actual severity is recorded when it closes, and the weekly review counts the ones that turn out medium or low (decision log, 2026-12-27). The [security policy](../../security/policy.md#vulnerabilities-and-advisories) states the rule.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27):** the shared Renovate preset, `renovate/default.json`, auto-merges only patch updates of GitHub Actions and the `.mise.toml` tools; patch updates to platform charts are not auto-merged and are normal changes the operator merges, since a platform chart's patch can touch Cilium, Argo CD or storage, which [ADR 1063](1063-change-management.md) rates high risk. The risk tiers below are corrected to match.

> **Update (2026-12-29, ADR review):** WPScan's free plan is not only a daily limit but a license condition: "For non‑commercial use, the API can be used up to 25 API calls per day." and "The WPScan API requires a paid license for commercial use." ([WPScan: "Pricing"](https://wpscan.com/pricing/), read 2026-12-29). Whether the project's use needs a paid license, stays on the free plan as non-commercial use, or moves to another source is pending the operator as decision 15 of the [step 5.1 spec](../../specs/phase-1/5.1-wordpress-image.md#decisions). The Consequences line on WPScan's free tier is corrected to match.

## Context

The project has many layers that need regular updates: WordPress core, plugins and themes; base images; the summarizer's Python dependencies; platform components (Cilium, Argo CD, Kyverno, Falco, Loki and others); Talos and Kubernetes on premises; EKS, AMIs, RDS and ElastiCache on AWS; OpenTofu providers; CLI tools and GitHub Actions; and the models. The design already pins versions (images by digest, charts, OpenTofu), disables WordPress's in-place updates (`DISALLOW_FILE_MODS`), and has ci kind tests, on-demand staging, promotion pull requests and Argo Rollouts canaries. What was missing was one consistent strategy, plus coverage of WordPress plugin vulnerabilities (which Trivy does not detect) and of end-of-life versions.

## Decision

- **Every update is a pull request**, created by **Renovate** where possible (Composer via WPackagist for WordPress plugins and themes; custom version rules for Talos, Kubernetes and the EKS AMI), tested by CI and promoted like any other change. Nothing updates itself in place.
- **Risk tiers:**
    - **Patch** updates to CLI tools (the `.mise.toml` tools) and GitHub Actions **auto-merge** once CI passes, three days after their release. Patch updates to platform charts are **normal changes**, merged by the operator once CI passes ([ADR 1063](1063-change-management.md)).
    - **Minor and major** platform updates are reviewed by hand and rehearsed on a **local Talos-in-Docker cluster** first.
    - **Application** updates (WordPress image, summarizer) go through **ci → staging → promotion → canary**.
    - **Talos and Kubernetes** upgrades follow a fixed procedure (backups, local rehearsal, one node at a time: `rl-onprem-cp02`, `rl-onprem-cp01`, then `rl-onprem-cp03`; rollback with `talosctl rollback`).
    - **EKS** versions are bumped before demos, since the stack is rebuilt each time; RDS's MariaDB version stays matched to the on-premises MariaDB.
    - **Models** change only after the evaluation gate and a gateway canary.
- **Security updates** skip the weekly schedule and are released within **48 hours**, triggered by **WPScan** (WordPress plugins and themes, weekly and in CI), Trivy Operator (running images) and Renovate's security alerts.
- A **monthly version-age report** flags anything within 90 days of end of support.
- **Cadence:** weekly Renovate review and image rebuild; monthly Talos patches and platform minors; quarterly Kubernetes minor upgrades.

## Alternatives considered

- **WordPress auto-updates:** keeps plugins current with no effort, but changes code in place, bypasses CI, staging, signing and the read-only filesystem, and makes rollback hard. Incompatible with [ADR 1002](1002-s3-media-not-efs.md).
- **Auto-merging everything that passes CI:** less review work, but minor and major platform changes (for example, Cilium, Kyverno) can break the cluster in ways CI on kind does not catch.
- **Manual updates only:** easy to fall behind, with no reminders; Renovate's Dependency Dashboard and the version-age report prevent that.
- **Dependabot instead of Renovate:** works for common ecosystems, but Renovate handles more (Helm charts in Argo CD manifests, `.mise.toml`, Composer via WPackagist, custom version rules) and has better grouping and auto-merge controls. Checked again on 2026-11-30: Dependabot now covers Helm, OpenTofu and pre-commit, but still not `.mise.toml` or custom version rules, and auto-merge needs a separate workflow.
- **Snyk:** mainly a vulnerability scanner; its upgrade pull requests cover only npm, pnpm, Yarn and Maven (none of the project's dependencies), with no grouping, auto-merge or custom rules, and the hosted service is proprietary. Its scans are already covered by open-source tools (Trivy, Opengrep, Checkov, `composer audit`, pip-audit).
- **A full staging cluster for platform updates:** would catch more, but `rl-onprem-cp01` has no memory for a second cluster; local Talos-in-Docker rehearsal is the lightweight substitute.

## Consequences

- Updates are small, frequent, reviewed and reversible; nothing drifts from Git.
- Weekly review effort (mostly reading Renovate pull requests), and a monthly maintenance session.
- Plugins must be installable through Composer (WPackagist covers the WordPress.org directory; premium plugins would need another source).
- WPScan's free plan allows 25 API calls a day for non-commercial use only, and commercial use needs a paid license (the Update note of 2026-12-29); the weekly and per-build scans fit within the daily limit for a small plugin list.
- Platform updates are not covered by staging; local rehearsal and canary-free rollback (Git revert) are the safeguards.

## When to revisit

- Updates become too frequent to review weekly: widen auto-merge (for example, minor versions of well-behaved components).
- A second cluster or more memory becomes available: use it as a platform staging environment.
- The site adopts premium plugins outside WPackagist: add their update sources.

## Open items

- Phase 1 step 1.1: write the shared Renovate configuration (schedule, grouping, auto-merge rules, custom version rules).
- Phase 1 step 5.1: move plugins to Composer with WPackagist, and add WPScan to CI and a weekly schedule.
- Phase 1 step 7.6: build the version-age report workflow.
- Record the first Talos and Kubernetes upgrade (with timings and any issues) in the decision log.

## References

- CISA: ["Known Exploited Vulnerabilities Catalog"](https://www.cisa.gov/known-exploited-vulnerabilities-catalog), checked 2026-12-27
- GitHub: ["Automating Dependabot with GitHub Actions"](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions), checked 2026-12-27
- GitHub: ["Dependabot supported ecosystems and repositories"](https://docs.github.com/en/code-security/dependabot/ecosystems-supported-by-dependabot/supported-ecosystems-and-repositories), checked 2026-12-27
- Renovate: ["Automated Dependency Updates for Argo CD"](https://docs.renovatebot.com/modules/manager/argocd/), checked 2026-12-27
- Renovate: ["Automated Dependency Updates for Composer"](https://docs.renovatebot.com/modules/manager/composer/), checked 2026-12-27
- Renovate: ["Automated Dependency Updates for mise-en-place"](https://docs.renovatebot.com/modules/manager/mise/), checked 2026-12-27
- Renovate: ["Custom Manager Support using Regex"](https://docs.renovatebot.com/modules/manager/regex/), checked 2026-12-27
- Sidero Labs: ["Upgrading Talos Linux"](https://docs.siderolabs.com/talos/v1.14/configure-your-talos-cluster/lifecycle-management/upgrading-talos), checked 2026-12-27
- Snyk: ["Troubleshoot fixing vulnerabilities with Snyk Open Source"](https://docs.snyk.io/scan-fix-and-prevent/scan-with-snyk/snyk-open-source/manage-vulnerabilities/troubleshoot-fixing-vulnerabilities-with-snyk-open-source), checked 2026-12-27
- WordPress: ["Editing wp-config.php"](https://developer.wordpress.org/advanced-administration/wordpress/wp-config/), checked 2026-12-27
- WPackagist: ["WPackagist: Manage your WordPress® plugins and themes with Composer"](https://wpackagist.org/), checked 2026-12-27
- WPScan: ["Pricing"](https://wpscan.com/pricing/), checked 2026-12-29
