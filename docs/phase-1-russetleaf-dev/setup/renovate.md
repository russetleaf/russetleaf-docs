# Setup guide: Renovate in every repo

The step-by-step procedure for **Renovate**, which opens a pull request for each dependency update in every repo (Phase 1 [step 1.1](../plan.md#step-11-create-the-repos)), following the Phase 1 design's [update strategy](../design.md#update-strategy) and [ADR 1011](../adr/1011-update-strategy.md). Renovate runs as **Mend's hosted Renovate app** on GitHub, installed on the `russetleaf` organization for the project's repos only; the reasons, and the alternatives (self-hosted Renovate, Dependabot, Snyk), are in the plan's [decision log](../plan.md#decision-log).

**Note:** the click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** which owns the `russetleaf` organization ([GitHub organization setup guide](github-organization.md)), with a YubiKey.
- **Each repo's ruleset on `main`** ([GitHub organization setup guide, Part 8](github-organization.md#part-8-protect-main-in-each-repo)), so Renovate's pull requests must pass the repo's checks like any other change.
- **The shared preset,** `renovate/default.json` in `russetleaf-docs`, on `main`. Every repo's `renovate.json` extends it, so a setting changes in one place.

## What the preset sets

| Setting | Value | Why |
|---|---|---|
| Base | `config:recommended` | Renovate's recommended defaults, including the Dependency Dashboard and updates of actions pinned by commit hash along with their version comments |
| Schedule | Mondays, 00:00 to 06:00 New York time (`America/New_York`, which follows daylight saving time) | One weekly batch to review ([update strategy](../design.md#renovate-settings-all-four-repos)) |
| Security updates | At any time, from the OSV vulnerability database | They skip the weekly schedule; OSV needs no dependency graph, which is off in most repos |
| Auto-merge | Patch updates of GitHub Actions and the `.mise.toml` tools, three days after their release, once the required checks pass | The design's low-risk tier; the three days let a bad release be pulled before it lands |
| Not updated | The shared workflows from `russetleaf-docs` (`russetleaf/russetleaf-docs/.github/workflows/<name>.yml@<commit>` in the code repos) | Moving that pin also needs the copied tool files updated, or the drift check fails, so it is done by hand |

Later steps add the rules for what does not exist yet: Helm charts, images, OpenTofu providers, Composer and Python lock files, and the custom version rules for Talos, Kubernetes and the EKS AMI.

## Part 1: Install the app on the organization (once)

1. Open [the Renovate app's page](https://github.com/apps/renovate) on GitHub, signed in as the operator, and select **Install** (or **Configure**, if it is already installed on another account).
2. Select the `russetleaf` organization.
3. Under **Repository access**, select **Only select repositories**, and select `russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra` and `russetleaf-wordpress`. A repo created later is added here (**Settings → GitHub Apps → Renovate → Configure** on the organization).
4. Select **Install**, and confirm with a YubiKey if GitHub asks. If GitHub then opens Mend's developer portal (`developer.mend.io`), sign in with the GitHub account; the portal shows the app's jobs and logs.

Within minutes, Renovate opens a **Configure Renovate** pull request in each repo, from the branch `renovate/configure`, adding a `renovate.json` file. It changes nothing else until that pull request is merged.

## Part 2: Point each repo at the preset (for each repo)

On each repo's `renovate/configure` branch, replace the contents of `renovate.json` with:

```json
{
  "$schema": "https://docs.renovatebot.com/renovate-schema.json",
  "extends": ["github>russetleaf/russetleaf-docs//renovate/default"]
}
```

```bash
repo=russetleaf-docs     # then russetleaf-gitops, russetleaf-infra, russetleaf-wordpress
cd ~/GitHub/"${repo}" && git fetch origin && git switch renovate/configure
# replace renovate.json as above, then:
git add renovate.json && git commit -m "Renovate: extend the shared RussetLeaf preset"
git push origin renovate/configure
```

Renovate updates the pull request's description to list the updates it would make with the new settings. Check the list, wait for the required checks, and squash-merge the pull request (`gh pr merge --squash`).

## Part 3: Allow auto-merge (for each repo)

Renovate's auto-merge uses GitHub's own auto-merge, which merges a pull request as soon as its required checks pass. Turn it on in each repo:

```bash
gh repo edit "russetleaf/${repo}" --enable-auto-merge
```

## Checks

- [ ] `gh api repos/russetleaf/<repo> --jq .allow_auto_merge` returns `true` for each repo.
- [ ] Each repo has an open issue titled **Dependency Dashboard**, listing its pending updates.
- [ ] Each repo's `renovate.json` on `main` extends `github>russetleaf/russetleaf-docs//renovate/default`.
- [ ] Renovate's first update pull request shows its commits as **Verified**, and its required checks run.

## If something goes wrong

- **Renovate's pull request cannot be merged, because its commits are not signed:** the ruleset requires signed commits. Renovate commits through GitHub's API as a GitHub App, which GitHub signs; if a commit still shows as unverified, check the app's job log in Mend's developer portal, and raise it with Mend before relaxing the ruleset.
- **No onboarding pull request appears:** check that the repo is in the app's selected repositories (Part 1, step 3), and that the repo has no Renovate configuration file already (`renovate.json`, `.github/renovate.json` or `.renovaterc`); with one, Renovate starts without onboarding.
- **The preset cannot be found:** the `extends` line must match the path in `russetleaf-docs` exactly (`renovate/default`, without `.json`), and the file must be on that repo's `main`.
- **An auto-merged update breaks something:** revert its merge commit through a pull request, and add a `packageRules` entry to the preset that stops auto-merge for that dependency, with the reason in its `description`.

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- Renovate: ["Installing and onboarding Renovate into repositories"](https://docs.renovatebot.com/getting-started/installing-onboarding/), checked 2026-11-30
- Renovate: ["Mend-hosted apps: overview"](https://docs.renovatebot.com/mend-hosted/overview/), checked 2026-11-30
- Renovate: ["Security and permissions"](https://docs.renovatebot.com/security-and-permissions/) (the app's GitHub permissions; what Mend keeps), checked 2026-11-30
- Renovate: ["Shareable config presets"](https://docs.renovatebot.com/config-presets/) (`github>owner/repo//path`), checked 2026-11-30
- Renovate: ["Configuration options"](https://docs.renovatebot.com/configuration-options/) (`schedule`, `osvVulnerabilityAlerts`, `minimumReleaseAge`, `automerge`, `platformCommit`), checked 2026-11-30
- GitHub: ["Automatically merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/automatically-merging-a-pull-request), checked 2026-11-30
