# Setup guide: the GitHub organization

The step-by-step procedure for the project's **GitHub organization**, `russetleaf`, which holds every RussetLeaf repo (Phase 1 [step 1.1](../plan.md#step-11-create-the-repos)): creating it, requiring security-key-grade two-factor authentication, verifying russetleaf.dev for the organization and for GitHub Pages, and publishing the docs site from `russetleaf-docs` at `docs.russetleaf.dev`, turning on GitHub's secret scanning for each public repo, protecting `main` in each repo with a ruleset, limiting the actions workflows can use, the public Projects board that tracks the plan, and, for the self-hosted runners of [step 5.5](../plan.md#step-55-self-hosted-runners-arc), the Team plan, the private repository `russetleaf-onprem-jobs`, its runner group, the fork-approval policy and the runner and dispatch apps. The reasoning is in [ADR 1060](../adr/1060-github-organization-and-gitlab-group.md). The workflow token, allowed Actions and rulesets are code in `russetleaf-infra/envs/github/` from step 2.4; the organization's own settings, base permissions among them, are set by hand (Part 14) until improvement I1-32 puts them in OpenTofu.

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

## Before starting

Have these ready:

- **The operator's personal GitHub account,** with both YubiKeys registered and the preferred two-factor method set to security keys ([account sign-in setup guide](account-sign-in.md#part-2-github-and-gitlab)). An organization that requires two-factor authentication can only be created and owned by an account that already uses it.
- **The Workspace address** `<name>@russetleaf.dev` ([Google Workspace setup guide](google-workspace.md)), for the organization's contact email.
- **The Cloudflare dashboard,** signed in, for the TXT and CNAME records of russetleaf.dev ([account sign-in setup guide](account-sign-in.md#part-3-cloudflare-and-the-domain-registration)).

To add a record in Cloudflare: **Account home → russetleaf.dev → DNS → Records → Add record**, choose the **Type**, enter the **Name** without the trailing `.russetleaf.dev` (Cloudflare appends the domain), keep **TTL** on Auto, and **Save**.

## Part 1: Create the organization

1. In the upper-right corner of any GitHub page, select the profile picture, then **Settings**.
2. In the **Access** section of the sidebar, select **Organizations**, then **New organization** next to the "Organizations" header.
3. Choose the **Free** plan, and fill in the form:
    - **Organization name:** `russetleaf`
    - **Contact email:** `<name>@russetleaf.dev`
    - **This organization belongs to:** the operator's personal account
4. Skip inviting members.
5. Leave the organization profile's **website** empty until russetleaf.dev is live: the "Verified" badge (Part 3) appears only when the profile's website and email are on verified domains, and `docs.russetleaf.dev` would be a second domain to verify. Set it to `https://russetleaf.dev` once the site is published (step 9.2).

## Part 2: Require two-factor authentication

1. Profile picture → **Organizations** → **russetleaf** → **Settings** (under the organization name).
2. In the **Security** section of the sidebar, select **Authentication security**.
3. Under **Two-factor authentication**, select "Require two-factor authentication for everyone in your organization" and "Only allow secure two-factor methods", then **Save**, and **Confirm**. GitHub asks for a security key to confirm.

Secure methods are passkeys, security keys, authenticator apps and GitHub Mobile; SMS is not. As the only owner, the operator cannot turn off two-factor authentication on the personal account while the organization requires it.

## Part 3: Verify russetleaf.dev for the organization

This gives the organization's profile its **Verified** badge.

1. In the organization's **Settings**, **Security** section of the sidebar, select **Verified and approved domains**.
2. Select **Add a domain**, enter `russetleaf.dev`, and select **Add domain**.
3. Under **Add a DNS TXT record**, GitHub shows the record: the name is `_gh-russetleaf-o` (on russetleaf.dev) and the value is a one-time code. Add it in Cloudflare as type **TXT**, name `_gh-russetleaf-o`, with the value as the content.
4. Back on GitHub, select **Verify**. If it fails, wait a few minutes (GitHub allows up to 72 hours); to return later, select **⋯** next to the domain, then **Continue verifying**, then **Verify**.
5. Keep the TXT record: step 2.3 imports it into OpenTofu with the rest of russetleaf.dev's DNS.

## Part 4: Verify russetleaf.dev for the published sites

A separate verification, in the organization's Pages settings, so that only the organization's repos can publish a Pages site on russetleaf.dev and its immediate subdomains, including `docs.russetleaf.dev`. Without it, a Pages site that is disabled while its DNS record still points at GitHub can be taken over by another GitHub account.

1. In the organization's **Settings**, **Code, planning, and automation** section of the sidebar, select **Pages**.
2. Select **Add a domain**, enter `russetleaf.dev`, and select **Add domain**.
3. Add the TXT record GitHub shows in Cloudflare: type **TXT**, name `_github-pages-challenge-russetleaf`, with the value as the content.
4. Back on GitHub, select **Verify** (or **⋯ → Continue verifying → Verify** later; GitHub allows up to 24 hours).
5. Keep the TXT record for as long as the domain is used: GitHub rechecks it, and removing it removes the protection.

A domain already verified for Pages by another account cannot be verified here until that account deletes its verification (its profile **Settings → Pages**, **⋯** next to the domain, **Delete**).

## Part 5: The docs site

1. **The repo:** create `russetleaf-docs` in the organization (profile picture → **Organizations** → **russetleaf** → **Repositories** → **New repository**), public, as [ADR 1038](../adr/1038-documentation-repo-and-site.md) describes. Its `docs` workflow builds the site with Zensical and deploys it to GitHub Pages.
2. **Pages source:** in the repo's **Settings**, **Code, planning, and automation** section, **Pages**: under **Build and deployment**, set **Source** to **GitHub Actions**.
3. **Custom domain,** before the DNS record, so that no one else can claim the name in between: on the same page, under **Custom domain**, enter `docs.russetleaf.dev` and **Save**. With the GitHub Actions source, no `CNAME` file is needed in the repo.
4. **The DNS record** in Cloudflare: type **CNAME**, name `docs`, target `russetleaf.github.io` (the organization's Pages host, without the repo name), and **Proxy status** set to **DNS only**, so GitHub can issue the site's certificate.
5. **HTTPS:** once the DNS check on the Pages settings page passes, select **Enforce HTTPS**. GitHub can take up to 24 hours to issue the certificate before the option is available.

## Part 6: Notifications to the Workspace address

The organization's **contact email** (Part 1) is where GitHub writes to the organization's owners about billing and the account. Notifications about the organization's repos (pull requests, failed workflows, security alerts) are sent by the personal account's own settings, so they are routed to the Workspace address here, while notifications about any personal repos stay with the personal email.

1. **Add the Workspace address to the personal account:** profile picture → **Settings** → in the **Access** section of the sidebar, **Emails**. Under **Add email address**, enter `<name>@russetleaf.dev` and select **Add**, then open the verification email in the Workspace mailbox and confirm. Keep the personal address as the **Primary email address**.
2. **Route the organization's notifications to it:** profile picture → **Settings** → in the left sidebar, **Notifications**.
    1. **Default notifications email** has a list of the account's verified addresses: leave it on the personal address. It applies to every notification the account receives, including those about personal repos.
    2. Next to it, select **Custom routing**, then **Add new route**: **Pick organization** `russetleaf`, choose `<name>@russetleaf.dev`, and **Save**. Only the organization's notifications then go to the Workspace address.

GitHub's setting that restricts an organization's notifications to its verified domains needs GitHub Enterprise Cloud, so it is not used.

## Part 7: Secret scanning on each public repo

GitHub's **Secret Protection** scans a repo's history for credentials it recognizes and raises an alert; **push protection** rejects a push that contains one. Both are turned on for `russetleaf-docs`, and for each code repo once it is public, after its clean `gitleaks` scan of the full history ([step 1.1](../plan.md#step-11-create-the-repos)). Neither was charged for on the organization's free plan for a public repo, as of 2026-11-29. From step 2.4 the setting is code in `russetleaf-infra/envs/github/`.

1. Open the repo on GitHub and select **Settings**.
2. In the **Security and quality** section of the sidebar, select **Advanced Security**.
3. To the right of **Secret Protection**, select **Enable**, then **Enable Secret Protection**.
4. In the **Secret Protection** section, to the right of **Push protection**, select **Enable**.
5. In a repo that runs GitHub's dependency review action (`russetleaf-wordpress`), next to **Dependency Graph**, select **Enable**. The action reads the repo's dependency graph and fails without it ("Dependency review is not supported on this repository"); making the repo public does not turn the graph on. The other repos do not use the graph, so it stays off there.

## Part 8: Protect `main` in each repo

Every change reaches `main` through a pull request whose checks pass; nobody, the organization's owner included, can push to `main` directly, force-push to it or delete it. A pull request needs no approval, since the project has one operator, and is squash-merged on GitHub, which signs the merge commit, so every commit on `main` shows **Verified**. Each push to `main` is a merge, so the `gitlab-sync` workflow copies only checked commits to GitLab ([GitLab group setup guide](gitlab-group.md)). Rulesets were free for public repos on the organization's free plan, as of 2026-11-29. From step 2.4 the rulesets are code in `russetleaf-infra/envs/github/`; the merge settings (step 1 below) are not, since `envs/github` has no `github_repository` resource, and stay set by hand with `gh repo edit`.

Each repo gets one ruleset, named `main`, made with the GitHub CLI from the workstation; GitHub shows it under the repo's **Settings → Rules → Rulesets**.

1. Allow squash merges only, and delete a pull request's branch once it is merged:

    ```bash
    repo=russetleaf-docs     # then russetleaf-gitops, russetleaf-infra, russetleaf-wordpress
    gh repo edit "russetleaf/${repo}" --enable-squash-merge --enable-merge-commit=false \
      --enable-rebase-merge=false --delete-branch-on-merge
    gh repo view "russetleaf/${repo}" --json squashMergeAllowed,mergeCommitAllowed,rebaseMergeAllowed,deleteBranchOnMerge
    ```

    **Expected:** `{"deleteBranchOnMerge":true,"mergeCommitAllowed":false,"rebaseMergeAllowed":false,"squashMergeAllowed":true}`, read back from GitHub. (`gh repo edit` prints its `✓ Edited repository …` line only when its output is a terminal, never in a logged block.)

2. List the repo's required checks, the jobs of its `ci` workflow (and, in `russetleaf-docs`, its `bash` and `docs` workflows) as GitHub names them. Every required check must run on every pull request, so none of these workflows has a `paths` filter:

    | Repo | Required checks |
    |---|---|
    | `russetleaf-docs` | `build`, `checks / bash`, `checks / docs`, `python-tools`, `security / checkov`, `security / gitleaks`, `security / zizmor` |
    | `russetleaf-gitops` | `bash / bash`, `docs / docs`, `security / checkov`, `security / gitleaks`, `security / zizmor`; from step 3.1, also `manifests` |
    | `russetleaf-infra` | `bash / bash`, `docs / docs`, `security / checkov`, `security / gitleaks`, `security / zizmor`; from step 2.4, also `plan-github` and `static` |
    | `russetleaf-wordpress` | `bash / bash`, `dependency-review`, `docs / docs`, `security / checkov`, `security / gitleaks`, `security / zizmor` |

    From step 2.4 the rulesets are managed by OpenTofu in `russetleaf-infra/envs/github` (`rulesets.tf`), which imports the ones created here; a later change is made there, never in the settings page. Step 2.4 adds `plan-github` and `static` to `russetleaf-infra`'s required checks, from its OpenTofu workflows, and turns on **Require branches to be up to date before merging** (`strict_required_status_checks_policy: true`) for that repo only, so the saved plan its apply uses was made from the code that merged ([step 2.4 spec](../../specs/phase-1/2.4-russetleaf-infra-ci.md), decision 7). Step 3.1's `manifests` job in `russetleaf-gitops` (every Application rendered, schema-checked and scanned) is among that repo's required checks in `rulesets.tf`, added once the job existed (decision log, 2026-12-27); a build from scratch creates the ruleset here without it, and step 3.1's apply adds it.

3. Create the ruleset, with the repo's checks in `checks` (`15368` is the GitHub Actions app, so only a check from the repo's own workflows counts):

    ```bash
    repo=russetleaf-docs     # the same repo as step 1
    case "${repo}" in
      russetleaf-docs) checks='"build","checks / bash","checks / docs","python-tools","security / checkov","security / gitleaks","security / zizmor"' ;;
      russetleaf-wordpress) checks='"bash / bash","dependency-review","docs / docs","security / checkov","security / gitleaks","security / zizmor"' ;;
      *) checks='"bash / bash","docs / docs","security / checkov","security / gitleaks","security / zizmor"' ;;
    esac
    jq -n --argjson c "[${checks}]" '{
      name: "main", target: "branch", enforcement: "active", bypass_actors: [],
      conditions: {ref_name: {include: ["~DEFAULT_BRANCH"], exclude: []}},
      rules: [
        {type: "deletion"}, {type: "non_fast_forward"}, {type: "required_signatures"},
        {type: "pull_request", parameters: {required_approving_review_count: 0,
          dismiss_stale_reviews_on_push: false, require_code_owner_review: false,
          require_last_push_approval: false, required_review_thread_resolution: false,
          allowed_merge_methods: ["squash"]}},
        {type: "required_status_checks", parameters: {strict_required_status_checks_policy: false,
          do_not_enforce_on_create: false,
          required_status_checks: [$c[] | {context: ., integration_id: 15368}]}}
      ]}' | gh api -X POST "repos/russetleaf/${repo}/rulesets" --input - --jq '{id, name, enforcement}'
    ```

    **Expected:** `{"enforcement":"active","id":<number>,"name":"main"}`; an error such as `Name must be unique` means the repo already has the ruleset (step 2.4 manages it from then on).

From then on, a change goes to a branch, is pushed, and is merged once its checks pass. The pull request's body starts from the repo's template, `.github/pull_request_template.md`: a summary, links to the issue and the spec, the **Change** section for production changes ([ADR 1063](../adr/1063-change-management.md)), and the checklist (documents updated, decisions recorded, deferred work recorded, checks passing). `gh pr create --fill` ignores the template, so the body is written from a copy of it instead, in a fixed file in memory so each block finds it. The pattern, run in the repo's clone with the branch name, paths and message filled in:

1. **Check the clone first** (read-only): the branch, uncommitted files, and whether the commit-signing key is loaded:

    ```bash
    git branch --show-current
    git status --short --untracked-files=no
    ssh-add -l 2>/dev/null | grep -c 'russetleaf git signing'
    ```

    **Expected:** `main`, then the changed files the repo already tracks, each a path of the change (anything else belongs to other work: leave it out of the commit), then `1`. `--untracked-files=no` lists tracked files only, so it shows nothing for files the change adds and nothing for the agents' worktrees under `.claude/worktrees/`; a change made only of new files prints no lines here, and its paths are seen with `git status --short -- <path>` for each new path. If the last line prints `0`, load the key in a block of its own, not logged, since `ssh-add` asks `Enter passphrase for <file>:`, the passphrase from the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`:

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    **Expected:** `Identity added: <file> (<host> russetleaf git signing)`.

2. **Commit and push.** The commit is signed with the commit-signing key through the SSH agent, with no prompt once the key is loaded ([workstation YubiKey setup guide](workstation-yubikey.md), Part 1, step 5); the push asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    git switch -c <branch>
    git add <paths> && git commit -S -m "<message>"
    git push -u origin <branch>
    cp .github/pull_request_template.md /dev/shm/rl-pr-body.md
    ```

    **Expected:** `Switched to a new branch '<branch>'`, the commit's summary line, and the push ending `set up to track 'origin/<branch>'`.

3. **Write the body** in its own step, not logged, since `vim` takes over the terminal:

    ```bash
    vim /dev/shm/rl-pr-body.md
    ```

4. **Open the pull request, wait for its checks and merge it;** the last line's `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    gh pr create --title "$(git log -1 --format=%s)" --body-file /dev/shm/rl-pr-body.md && rm -f /dev/shm/rl-pr-body.md
    for _ in $(seq 1 30); do
      [ -n "$(gh pr checks --json name --jq '.[].name' 2>/dev/null)" ] && break
      sleep 10
    done
    gh pr checks --watch && gh pr merge --squash
    git switch main && git pull --ff-only
    ```

    **Expected:** the pull request's address; the checks registering within five minutes, then every check `pass`; the merge; `main` fast-forwarded to the squashed commit. If a check fails, nothing is merged: fix the cause and push again.

## Part 9: Limit the actions workflows can use

Workflows in the organization's repos may use only the organization's own actions and reusable workflows, GitHub's own actions, and an allow-list of other actions, so a workflow cannot start using a new outside action without a deliberate change here; the default `GITHUB_TOKEN` is read-only and cannot create or approve pull requests. From step 2.4 these settings are code in `russetleaf-infra/envs/github/`.

1. Select the profile picture, then **Organizations**, then **Settings** next to `russetleaf`.
2. In the left sidebar, select **Actions**, then **General**.
3. Under **Policies**, select **Allow russetleaf, and select non-russetleaf, actions and reusable workflows** (GitHub's documentation writes it as "Allow OWNER, and select non-OWNER, actions and reusable workflows"). The organization's own actions and reusable workflows, including those in `russetleaf-docs` that the code repos call, are allowed by this option.
4. Under it:
    - Select **Allow actions created by GitHub** (the `actions` and `github` organizations: `actions/checkout`, `github/codeql-action` and others).
    - Leave **Allow actions by Marketplace verified creators** cleared: a verified creator is not a reviewed action, so each outside action is listed by name instead.
    - In **Allow or block specified actions and reusable workflows**, enter the outside actions the repos use, each for all its versions (`@*`), so Renovate's updates to newer pinned commits still match:

        ```text
        DavidAnson/markdownlint-cli2-action@*, jdx/mise-action@*, kujov/gitlab-sync@*, ossf/scorecard-action@*, renovatebot/github-action@*
        ```

    - Leave **Require actions to be pinned to a full-length commit SHA** cleared. The repos' own workflows already pin every action by commit (zizmor and Checkov check it), but two of the actions they use call others by tag (`actions/upload-pages-artifact` calls `actions/upload-artifact@v4`, and `kujov/gitlab-sync` calls `actions/checkout@v5`), which the setting could refuse ([improvements list](../improvements.md)).
5. Select **Save** under **Policies**.
6. Under **Workflow permissions**, select **Read repository contents and packages permissions**, which gives the `GITHUB_TOKEN` only read access to the `contents` and `packages` permissions, and clear **Allow GitHub Actions to create and approve pull requests**. Select **Save** under **Workflow permissions**. Each workflow asks for any further permission it needs in its own `permissions:` block.

A new outside action is added to the list in step 4 in the same change that first uses it; until then, its workflow fails with a message that the action is not allowed.

## Part 10: The project board

The public board **`RussetLeaf Phase 1 roadmap`** shows one issue per plan step, with each step's estimate, its actual hours once it is done, and its milestone's start and latest dates from the [roadmap](../roadmap.md), and a **Roadmap** view grouped by milestone. The issues and milestones come first, from `tools/plan_to_issues.py` ([plan step 1.1](../plan.md#step-11-create-the-repos), "Track the plan on GitHub"). Steps 1–3 run in the `russetleaf-docs` clone; step 3 reads the board's number again itself, since a logged block's variables do not reach the next one.

1. Give the GitHub CLI the `project` scope, which it needs to manage boards:

    ```bash
    gh auth refresh -h github.com -s project --clipboard
    ```

    It copies a one-time code to the clipboard and asks for **Enter**, which opens GitHub's device page in the browser. Paste the code, continue, and authorize **GitHub CLI**; GitHub can ask for a YubiKey. The browser ends on a page reading "Congratulations, you're all set! Your device is now connected." `gh auth status` then lists `project` among the token scopes.

2. Create the board, make it public, link it to `russetleaf-docs`, and keep its number:

    ```bash
    number="$(gh project create --owner russetleaf --title "RussetLeaf Phase 1 roadmap" --format json --jq '.number')"
    gh project edit "${number}" --owner russetleaf --visibility PUBLIC --description "Phase 1 (russetleaf.dev): one issue per plan step, in the roadmap's milestones"
    gh project link "${number}" --owner russetleaf --repo russetleaf/russetleaf-docs
    echo "${number}"
    ```

    The last line prints the board's number (`1` for the first board in the organization).

3. Fill the board. The script creates the fields **Estimate** (text), **Actual hours** (number), **Start date** and **Target date** (dates), adds every step's issue, and sets its estimate and its milestone's start and latest dates; run again, it changes only values that differ:

    ```bash
    number="$(gh project list --owner russetleaf --closed --format json --jq '[.projects[] | select(.title == "RussetLeaf Phase 1 roadmap")] | if length == 1 then .[0].number else empty end')"
    echo "board: ${number:-NOT FOUND, or more than one board with the title}"
    [ -n "${number}" ] && tools/plan_to_issues.py --phase-dir docs/phase-1-russetleaf-dev --repo russetleaf/russetleaf-docs --project "${number}" --apply
    ```

    The lookup includes closed boards (`--closed`, "Include closed projects", from `gh project list`'s manual) and fills the board only when exactly one board has the title; otherwise it prints `NOT FOUND, or more than one board with the title`, and the boards are compared on `https://github.com/orgs/russetleaf/projects` before running it again. The board's default workflows set the **Status** of closed issues to **Done**; set the step in progress to **In Progress** on the board.

4. Add the **Roadmap** view by hand, since GitHub's API cannot create views. Open `https://github.com/orgs/russetleaf/projects/<number>`. GitHub's documentation puts **Rename view** in the **View** menu; on screen it is in the view tab's arrow menu.
    1. To the right of the **View 1** tab, select **New view**. The new view, **View 2**, is saved by itself.
    2. On the **View 2** tab, select the arrow next to its name, then **Rename view**. Enter `Roadmap` and press **Return**.
    3. Select **View** (the gear icon, at the right of the filter bar). At the top of the menu, select **Roadmap**.
    4. In the same menu, select **Dates**, and set the start to `Start date` and the target to `Target date`.
    5. Select **View**, then **Group by**, then **Milestone**.
    6. Select **View**, then **Markers**, then **Milestones**, which draws each milestone's due date as a vertical line.
    7. Select **View**, then **Zoom level**, then **Quarter**.
    8. Select **View**, then **Save changes**, which clears the dot on the tab.
    9. Rename **View 1** to `Table` the same way as in step 2.

## Part 11: The change and problem labels

Two labels record work that has no pull request of its own ([ADR 1063](../adr/1063-change-management.md)): `change`, on an issue in `russetleaf-docs` for a change made by hand that changes no document, and `problem`, on an issue in any repo for a recurring cause behind incidents or failed changes, reviewed monthly. Create them from the workstation, with `gh` signed in:

```bash
gh label create change -R russetleaf/russetleaf-docs --color d93f0b --description "A production change made by hand that changes no document (ADR 1063)" --force
for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
  gh label create problem -R "russetleaf/${repo}" --color 5319e7 --description "A recurring cause behind incidents or failed changes, reviewed monthly (ADR 1063)" --force
done
```

Each command prints `✓ Label "<name>" created in russetleaf/<repo>`. `--force` updates a label that already exists, so the commands can be run again.

## Part 12: The `apply` and `plan` environments in `russetleaf-infra` (step 2.1)

OpenTofu's apply jobs run in a GitHub environment named `apply`, which each account's `rl-<account code>-github-apply` role trusts through its OIDC subject `environment:apply` ([step 2.1 spec](../../specs/phase-1/2.1-opentofu-bootstrap.md)). It is created, with its protection, before any role trusts it, because "Running a workflow that references an environment that does not exist will create an environment with the referenced name", and GitHub does not say what protection that one has. Its protection is a required reviewer, the operator, and deployment limited to `main`; **Prevent self-review** stays off, since the operator is the only reviewer and also starts the runs. Required reviewers and deployment branch rules are available because the repo is public: "If you are on a GitHub Free, GitHub Pro, or GitHub Team plan, required reviewers are only available for public repositories." From step 2.4 the environment is code in `russetleaf-infra/envs/github/`.

The environment is made with the GitHub CLI from the workstation; GitHub shows it under the repo's **Settings → Environments → apply**.

1. **Check the starting state** (read-only):

    ```bash
    gh api user --jq .login
    gh api repos/russetleaf/russetleaf-infra --jq .permissions.admin
    gh api repos/russetleaf/russetleaf-infra/environments \
      --jq '.environments[].name'
    ```

    Expected: the operator's GitHub user name; `true` (creating an environment needs admin access to the repo, and `gh` signed in with the `repo` scope, which `gh auth status` lists); then the existing environments, without `apply`. If `apply` is listed, a workflow has already made it: go on, since step 2 sets its protection either way.

2. **Create the environment with its protection:**

    ```bash
    env=repos/russetleaf/russetleaf-infra/environments/apply
    uid="$(gh api user --jq .id)"
    jq -n --argjson id "${uid}" '{
      reviewers: [{type: "User", id: $id}],
      prevent_self_review: false,
      deployment_branch_policy:
        {protected_branches: false, custom_branch_policies: true}}' |
      gh api -X PUT "${env}" --input - --jq .name
    gh api -X POST "${env}/deployment-branch-policies" \
      -f name=main -f type=branch --jq .name
    ```

    Expected: `apply`, then `main`. The `jq` that builds the request is installed by the setup script. If the environment already had the rule, the second command reports that it exists (GitHub answers HTTP 303, "Response if the same branch name pattern already exists"): go on to step 3, which shows it.

3. **Check it:**

    ```bash
    env=repos/russetleaf/russetleaf-infra/environments/apply
    gh api "${env}" --jq '.protection_rules[] | [.type,
      (if has("prevent_self_review")
        then (.prevent_self_review | tostring) else "-" end),
      ([.reviewers[]?.reviewer.login] | join(","))] | @tsv'
    gh api "${env}" --jq '.deployment_branch_policy'
    gh api "${env}/deployment-branch-policies" \
      --jq '.branch_policies[].name'
    ```

    Expected: `required_reviewers`, `false` and the operator's user name on one line, and `branch_policy` and `-` on another (in either order); a `wait_timer` line, if GitHub lists one, does not matter; then `{"custom_branch_policies":true,"protected_branches":false}` (the order of the keys may differ); then `main`.

### The `plan` environment

> [!IMPORTANT]
> This procedure was added on 2026-12-27 from GitHub's documentation and has not yet been carried out. It goes through the verifier, as `AGENTS.md` requires, before it is handed to the operator or followed.

OpenTofu's plan jobs on pull requests run in a second environment, `plan`: `rl-shared-github-plan` trusts its OIDC subject `environment:plan`, and no other pull-request job, since a plan runs the pull request's code with a role that reads the state passphrase, and any party able to open a pull request in the repository, the Renovate app included, could otherwise run code with it (decision log, 2026-12-27; [step 2.1 spec](../../specs/phase-1/2.1-opentofu-bootstrap.md#decisions), decision 4). Its protection is a required reviewer, the operator, with **Prevent self-review** off, since the operator approves the plans of their own pull requests; it has **no deployment branch rule**, since a pull request's branch must deploy to it, a departure from AWS's advice to "Use deployment branches and tags to restrict which branches and tags can deploy to the environment", accepted by the operator because the reviewer's approval of each run is the protection. **Allow administrators to bypass configured protection rules** stays selected, as in `apply`. It is created, like `apply`, before the role trusts it, and is code in `russetleaf-infra/envs/github/` (`environments.tf`) from step 2.4.

1. **Create the environment with its protection;** `deployment_branch_policy: null` lets every branch deploy ("To allow all branches to deploy, set to `null`"):

    ```bash
    env_plan=repos/russetleaf/russetleaf-infra/environments/plan
    uid="$(gh api user --jq .id)"
    jq -n --argjson id "${uid}" '{
      reviewers: [{type: "User", id: $id}],
      prevent_self_review: false,
      deployment_branch_policy: null}' |
      gh api -X PUT "${env_plan}" --input - --jq .name
    ```

    Expected: `plan`.

2. **Check it:**

    ```bash
    env_plan=repos/russetleaf/russetleaf-infra/environments/plan
    gh api "${env_plan}" --jq '.protection_rules[] | [.type,
      (if has("prevent_self_review")
        then (.prevent_self_review | tostring) else "-" end),
      ([.reviewers[]?.reviewer.login] | join(","))] | @tsv'
    gh api "${env_plan}" --jq '.deployment_branch_policy'
    ```

    Expected: `required_reviewers`, `false` and the operator's user name on one line, with no `branch_policy` line (a `wait_timer` line, if GitHub lists one, does not matter); then `null`.

**Approving a plan:** each pull request's plan job waits in `plan` until the operator approves it. First read the pull request's changes (**Files changed**), since the job runs that code with the plan role; then, in the workflow run, select **Review deployments**, select the `plan` environment, and select **Approve and deploy**, or **Reject**, which fails the workflow. GitHub: "Once a job is approved (and any other deployment protection rules have passed), the job will proceed."

## Part 13: The OpenTofu apps (step 2.4)

`envs/github` manages the organization's settings through two GitHub Apps ([step 2.4 spec](../../specs/phase-1/2.4-russetleaf-infra-ci.md), decision 3): **`russetleaf-opentofu-read`**, read-only, whose key the plan role reads on pull requests and in the weekly drift check, and **`russetleaf-opentofu`**, which can change the settings and whose key only the apply role reads, in the `apply` environment, so no pull request can obtain a token that writes. Settings the provider manages only through `github_repository`, which with an app needs **Contents: Read and write** (push access to every repo), stay as set by hand: each repo's merge settings (Part 8) and its secret scanning and push protection (Part 7). No later plan step uses these apps for anything else; a step that does adds its permissions here first (`AGENTS.md`).

Each app's private key is its only credential, so it is kept in Bitwarden and in Secrets Manager in Shared Services (the secrets `bootstrap/` creates), renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)), and replaced at once if it may have leaked. A hand-off logs each copied block in a child shell (`AGENTS.md`), so no variable or `export` set in one block reaches the next: each block that reads Bitwarden sets the CLI's data folder and checks that the project's vault is unlocked itself, and works out the IDs it needs again by name. A block that prints `Bitwarden <state>: unlock the project's vault …` has done nothing else. Run the blocks in the terminal where step 5 unlocked the vault (`BW_SESSION` lasts there).

1. **Check first** (read-only):

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    for app in russetleaf-opentofu-read russetleaf-opentofu; do
      slug="$(gh api "apps/${app}" --jq .slug 2>/dev/null)" && echo "${slug}" || echo "${app}: does not exist"
    done
    gh api orgs/russetleaf/installations --jq '.installations[].app_slug'
    unset app slug
    ```

    (On a missing app, `gh api` prints GitHub's `Not Found` body instead of applying `--jq`; capturing it keeps that body off the screen.) Expected: signed in as the operator, with `read:org` (or `admin:org`) among the token's scopes; `russetleaf-opentofu-read: does not exist` and `russetleaf-opentofu: does not exist`; and the installed apps, without either name. If an app already exists, go on with its remaining steps instead of creating it again. If neither scope is listed, add `read:org` with this command, on its own and not logged, since it prompts:

    ```bash
    gh auth refresh -h github.com -s read:org
    ```

    It prints a one-time code and asks to press **Enter** to open `https://github.com/login/device` in the browser; press **Enter** and enter the code on that page. If the browser is not signed in to GitHub, the page asks for the username and then the password, both from the Bitwarden item `GitHub personal - operator login`, then a YubiKey touch; then authorize GitHub CLI (the device page's buttons are not checked by the verifier; follow the screen). Expected: `✓ Authentication complete.` Then run the check above again.
2. **Create each app,** first `russetleaf-opentofu-read`, then `russetleaf-opentofu`: profile picture → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** (as the screen showed it on 2026-12-24) → **New GitHub App**, with:
    - **GitHub App name:** the app's name; in the description box, on the **Write** tab: `OpenTofu's read access to the RussetLeaf organization's settings (plans)` or `OpenTofu's write access to the RussetLeaf organization's settings (applies)`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-infra`
    - **Redirect URL** (GitHub's pages call it **Callback URL**) and **Setup URL:** empty; **Expire user authorization tokens:** left selected; **Request user authorization (OAuth) during installation**, **Enable Device Flow** and **Redirect on update:** cleared; **Webhook:** **Active** cleared
    - **Permissions,** every other one left at **No access** (GitHub lists reading environments under **Actions**, and changing them and the rulesets under **Administration**; its permissions page also lists a **Rulesets** permission for reading rulesets, which the form did not offer on 2026-12-24):

        | Permission | `russetleaf-opentofu-read` | `russetleaf-opentofu` |
        |---|---|---|
        | Repository permissions → **Actions** | Read-only | Read-only |
        | Repository permissions → **Administration** | Read-only | Read and write |
        | Repository permissions → **Metadata** | Read-only (set by GitHub) | Read-only (set by GitHub) |
        | Organization permissions → **Administration** | Read-only | Read and write |

    - **Where can this GitHub App be installed?:** **Only on this account**

    Select **Create GitHub App**.
3. **Install each app** on the organization: on its settings, **Install App** → **Install** next to `russetleaf` → **All repositories** (every repo's rulesets and environments are managed, including repos created later) → **Install**.
4. **Make each app's key:** on its settings (profile picture → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to the app), select **Credentials** in the left sidebar, then **Key pairs**, then **New key**. The browser downloads a `.pem` file, named `<app>.<date>.private-key.pem` as the screen gave it on 2026-12-24 (GitHub's documentation does not give the name; if `ls ~/Downloads/*.pem` shows another, rename the file to that pattern before step 6, which looks for it).
5. **The Bitwarden CLI:** set its data folder, then check that it is signed in to the project's account and whether it is unlocked (read-only):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (the data folder is signed in to the project's account, whose address is at `russetleaf.dev`; only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. If it prints `Bitwarden LOCKED`, unlock it with this block, on its own and not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. It sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

6. **Save each key in Bitwarden,** as a **Note** item named `GitHub <app> - app private key`, the key in the note and custom fields `App ID`, `Client ID` and `Installation ID` read from GitHub's API; the command stops for an app whose file or IDs are missing. jq reads the key from the file with `--rawfile` ("This option reads in the named file and binds its content to the given global variable", from the manual of `jq`), so the key never appears on a command line, where other processes of the same user could read it:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in step 5, then run this block again"
    else
      for app in russetleaf-opentofu-read russetleaf-opentofu; do
        pem="$(ls -t ~/Downloads/${app}.*.private-key.pem 2>/dev/null | head -n 1)"
        ids="$(gh api "apps/${app}" --jq '[.id, .client_id] | @tsv' 2>/dev/null | grep -E '^[0-9]+[[:space:]][^[:space:]]+$')"
        inst="$(gh api orgs/russetleaf/installations --jq ".installations[] | select(.app_slug == \"${app}\") | .id")"
        [ -n "${pem}" ] && [ -n "${ids}" ] && [ -n "${inst}" ] && bw get template item \
          | jq --arg n "GitHub ${app} - app private key" --rawfile notes "${pem}" \
               --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" \
            '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
             | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                          {name: "Installation ID", value: $iid, type: 0}]' \
          | bw encode | bw create item >/dev/null && echo "${app}: item created" || echo "${app}: item NOT created"
      done
      bw sync
    fi
    unset st
    ```

    Expected: `russetleaf-opentofu-read: item created`, `russetleaf-opentofu: item created`, `Syncing complete.`
7. **Check each item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): it is **found** by its exact name, with its note and each field filled, and it **works**: a short-lived installation token minted with the key from the item (signed in memory, never written to disk) has the app's permissions. Only the permissions are printed, never the token, which is revoked at once:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in step 5, then run this block again"
    else
      b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
      for app in russetleaf-opentofu-read russetleaf-opentofu; do
        n="GitHub ${app} - app private key"
        item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
        jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)"))' <<<"${item}"
        cid="$(jq -r '.[0].fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
        iid="$(jq -r '.[0].fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
        now="$(date +%s)"
        hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
        sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.[0].notes' <<<"${item}") | b64url)"
        resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
          | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
            "https://api.github.com/app/installations/${iid}/access_tokens")"
        jq -S -c --arg app "${app}" '{app: $app, token: (if (.token // "") == "" then "NONE" else "minted" end), permissions}' <<<"${resp}"
        jq -r '.token // empty' <<<"${resp}" | sed 's/^/Authorization: Bearer /' \
          | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
      done
      unset -f b64url; unset app n item cid iid now hp sig resp
    fi
    unset st
    ```

    Expected, for each app: `1 item(s) named …`, `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`; a line with `"token":"minted"` and the app's permissions, sorted by name: `"actions":"read"`, `"administration":"read"` (`"write"` for `russetleaf-opentofu`), `"metadata":"read"`, `"organization_administration":"read"` (`"write"` for `russetleaf-opentofu`); then `revoked: 204`. Anything else: keep the `.pem` files and fix the item or the app's permissions.
8. **Delete the downloaded files** once both items check out: `shred -u ~/Downloads/russetleaf-opentofu*.private-key.pem`.
9. **Put each key in Secrets Manager,** once `bootstrap/` has created the secrets `rl/org/github/opentofu-read-app` and `rl/org/github/opentofu-app` in Shared Services (step 2.4). First check the AWS sign-in (read-only):

    ```bash
    aws sts get-caller-identity --profile rl-shared-admin --query Arn --output text
    ```

    Expected: an ARN containing `AWSReservedSSO_admin_`; the profile `rl-shared-admin` is russetleaf-shared-services with the `admin` permission set. If it fails instead (an expired or missing session), sign in with this command, on its own and not logged, since it prompts in the browser:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch (no PIN), then approval on the screen that shows a client whose name begins with `botocore-client-` (AWS's documentation does not name that screen's button: it is the one that allows the client). Expected: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`.

    Then, in one block, check each secret exists and put its value (the two IDs and the key, as JSON read from the item and passed on standard input). The line `apps=` at the top names the apps whose keys are written; the credential-leak runbook gives a copy of this block for each app alone. Secrets Manager does not let the operator read the values back (`bootstrap/ci-secrets.tf` denies `GetSecretValue` to every principal but each secret's one reader), so the block cannot compare them:

    ```bash
    apps="russetleaf-opentofu-read russetleaf-opentofu"
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in step 5, then run this block again"
    else
      for app in ${apps}; do
        sid="rl/org/github/${app#russetleaf-}-app"
        n="GitHub ${app} - app private key"
        aws secretsmanager describe-secret --profile rl-shared-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
          && bw list items --search "${n}" \
          | jq -c --arg n "${n}" '.[] | select(.name == $n)
              | {app_id: (.fields[] | select(.name == "App ID") | .value),
                 installation_id: (.fields[] | select(.name == "Installation ID") | .value),
                 private_key: .notes}' \
          | aws secretsmanager put-secret-value --profile rl-shared-admin --region us-east-1 \
              --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text
      done
    fi
    unset st apps app sid n
    ```

    Expected: each secret's name twice (from `describe-secret`, then `put-secret-value`). An empty value is refused by Secrets Manager (its minimum length is 1). The stored values are proven by the CI jobs that read them, in `russetleaf-infra`: `rl/org/github/opentofu-read-app` by the `plan-github` job of `opentofu-pr` and the `drift-github` job of `opentofu-drift` (which can be started by hand at once, read-only, with `gh workflow run opentofu-drift.yml -R russetleaf/russetleaf-infra --ref main`), and `rl/org/github/opentofu-app` by the `apply-github` job of `opentofu-apply` after the next merge to `main` whose `envs/github` plan has changes (the job is skipped when the plan has none), and by its by-hand `refresh-github` job, which writes the state, so on first setup it is not started only to check the key; a rotation starts it on purpose (the [credential-leak runbook](../../runbooks/credential-leak.md)'s OpenTofu section, step 5). On first setup, step 2.4's tests are that proof.
10. **Put the `#rl-security` webhook in Secrets Manager,** in the secret `rl/org/slack/security-webhook` that `bootstrap/` also creates, for the weekly drift check (`opentofu-drift` posts to `#rl-security` when it finds drift or fails; [step 2.4 spec](../../specs/phase-1/2.4-russetleaf-infra-ci.md), decision 6). The URL comes from the Bitwarden item `Slack russetleaf #rl-security - incoming webhook` ([Slack and monitoring setup guide](slack-and-monitoring.md#part-5-security-advisories-in-rl-security), Part 5), piped so it is never shown or on a command line; in the same terminal, signed in and unlocked as in step 9:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in step 5, then run this block again"
    else
      bw sync
      aws secretsmanager describe-secret --profile rl-shared-admin --region us-east-1 \
        --secret-id rl/org/slack/security-webhook --query Name --output text \
        && url="$(bw get notes 'Slack russetleaf #rl-security - incoming webhook')" && [ -n "${url}" ] \
        && printf '%s' "${url}" | aws secretsmanager put-secret-value --profile rl-shared-admin --region us-east-1 \
          --secret-id rl/org/slack/security-webhook --secret-string file:///dev/stdin --query Name --output text
      unset url
    fi
    unset st
    ```

    Expected: `rl/org/slack/security-webhook` twice. Only the plan role can read it back (`bootstrap/ci-secrets.tf`); the first `opentofu-drift` run in step 2.4's tests shows it read the value, and the URL itself was checked with a test message in that guide's Part 5.

## Part 14: Base permissions

> [!IMPORTANT]
> This part was added on 2026-12-27 and its steps compared with GitHub's ["Setting base permissions for an organization"](https://docs.github.com/en/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/setting-base-permissions-for-an-organization) and ["Get an organization"](https://docs.github.com/en/rest/orgs/orgs#get-an-organization) the same day, but it has not yet been through the verifier. It goes through the verifier, as `AGENTS.md` requires, before it is handed to the operator or followed.

The organization's members get **Read** on every repo by default ([ADR 1060](../adr/1060-github-organization-and-gitlab-group.md)), so a member added later gains no write access unless a repo grants it. The setting is made by hand until the organization's own settings are in OpenTofu (improvement I1-32 in the [improvements list](../improvements.md)).

1. **Check first** (read-only):

    ```bash
    gh api orgs/russetleaf --jq '.default_repository_permission,.members_can_create_repositories'
    ```

    Expected: two lines, the base permission (`read` once this part is done) and whether members can create repositories (`true` or `false`). Both fields are part of the organization's full details, which GitHub returns only to an owner: "To see the full details about an organization, the authenticated user must be an organization owner", and a personal access token (classic) or OAuth app token, which `gh` uses, needs "the admin:org scope to see the full details about an organization". If both lines are `null`, the signed-in account or its token lacks that access, and the check is made on the page in step 3 instead. If the first line is already `read`, the part is done: skip steps 2 to 5.

2. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Organizations**, and click **russetleaf**.
3. Under the organization name, click **Settings** (if the **Settings** tab is not shown, open the **More** menu, then click **Settings**). In the **Access** section of the sidebar, click **Member privileges**. Expected: the **Member privileges** page, with **Base permissions** near the top and its menu showing the current level.
4. Under **Base permissions**, open the menu and click **Read**. GitHub asks to review the change: click **Change default permission to Read** (the button names the level chosen, as in "Change default permission to PERMISSION"). Expected: the **Base permissions** menu shows **Read**.
5. **Check the change:** reload the page, and run the command of step 1 again. Expected: **Base permissions** still shows **Read** after the reload, and the command's first line is `read` (or `null`, for the reason in step 1, in which case the page is the check).

## Part 15: The paid GitHub plan for the private repository (step 5.5)

> [!IMPORTANT]
> Parts 15 to 18 were drafted on 2026-12-28 from the [step 5.5 spec](../../specs/phase-1/5.5-self-hosted-runners.md). The verifier checked them five times on 2026-12-28, and the findings of every pass are applied, including blocks that would lose their variables in the hand-off's logged child shell; one check of those last fixes follows, as `AGENTS.md` requires, before they are handed to the operator or followed.

The self-hosted runners serve one private repository, `russetleaf-onprem-jobs` ([step 5.5 spec](../../specs/phase-1/5.5-self-hosted-runners.md), decision 1D2). On the Free plan a private repository has no rulesets, no environments and no extra runner groups, so the organization moves to the **GitHub Team** plan, at $4 per user per month for its one user (the Phase 1 design's [on-premises component mapping and costs](../design.md#on-premises-component-mapping-and-costs)). GitHub's Secret Protection add-on is not bought: gitleaks is a required check in the private repository instead.

1. **Check first** (read-only). The plan and the forking setting are part of the organization's full details, which need the `admin:org` scope:

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    gh api orgs/russetleaf --jq '[.plan.name, .members_can_fork_private_repositories]'
    ```

    Expected: signed in as the operator with `admin:org` among the scopes; then `["free",false]`. If the first value is already `"team"`, skip to step 5. If `admin:org` is missing, add it with this command, on its own and not logged, since it prompts:

    ```bash
    gh auth refresh -h github.com -s admin:org
    ```

    It prints a one-time code and asks to press **Enter** to open `https://github.com/login/device` in the browser; press **Enter** and enter the code on that page. If the browser is not signed in to GitHub, the page asks for the username and then the password, both from the Bitwarden item `GitHub personal - operator login`, then a YubiKey touch; then authorize GitHub CLI, and touch a YubiKey again if GitHub asks to confirm access with a security key (the device page's buttons are not checked by the verifier; follow the screen). Expected: `✓ Authentication complete.` Then run the check above again.
    <!-- vale off -->
    <!-- The confirming button on GitHub's screen uses "my". -->
2. Go to `https://github.com`, click the profile picture in the upper-right corner, then **Organizations**, and click **russetleaf**. Under the organization name, click **Settings**. (This is the path earlier Parts found on the screen; GitHub's upgrade page gives profile picture → **Settings** → **Organizations** instead. Follow the screen.)
3. In the sidebar, under **Access**, click **Billing and licensing**; next to **Current plan**, click **Upgrade to Team**. On the page that reviews the plan's features, click **Upgrade to Team** again. Under **Upgrade summary**, choose monthly billing. Under **Payment method**, choose the credit card the project's other subscriptions use, fill in the card form and click its **Submit** button. Leave **This organization is owned by a business** cleared. Click **Upgrade my organization's account**. (Labels as GitHub's upgrade page gives them; follow the screen where it differs.) Expected: the page shows the Team plan as the current plan. <!-- style: allow -->
    <!-- vale on -->
4. **The cost in the documents:** the design's cost table already lists the Team plan ($4 a month); compare the always-on monthly total with the budget alerts' thresholds in the [AWS management account guide](aws-management-account.md), and record the new total in the step's pull request.
5. **Check the change:**

    ```bash
    gh api orgs/russetleaf --jq '[.plan.name, .members_can_fork_private_repositories]'
    ```

    Expected: `["team",false]`: the Team plan, and members cannot fork private repositories (GitHub's default for a new organization). If the second value is `true`, turn it off: go to `https://github.com`, click the profile picture, then **Organizations**, click **russetleaf**, then **Settings**; in the sidebar, under **Access**, click **Member privileges**; under **Repository forking**, clear **Allow forking of private repositories** and click **Save**; then run the command again.

## Part 16: The private repository `russetleaf-onprem-jobs` (step 5.5)

The jobs that need the on-premises network live in this private repository, the only one the self-hosted runners serve (naming standard: `russetleaf-<what it holds>` with a site scope). It is created by hand, since `envs/github` does not create repositories; its rulesets and its `gitlab-sync` environment are then created by `envs/github` (`rulesets.tf`, `environments.tf`). Do this part after Part 15: on the Free plan the apply that creates them fails.

1. **Check first** (read-only):

    ```bash
    gh repo view russetleaf/russetleaf-onprem-jobs --json name,visibility 2>&1 | head -n 1
    ```

    Expected: `GraphQL: Could not resolve to a Repository with the name 'russetleaf/russetleaf-onprem-jobs'. (repository)` (read from `gh`'s source, not documented, so the screen is the check: any "Could not resolve" line means the repository does not exist). If the repository exists, go on from the first step not yet done.
2. **Create the repository,** private, and set its merge settings as the other repositories' (Part 8):

    ```bash
    gh repo create russetleaf/russetleaf-onprem-jobs --private \
      --description "RussetLeaf: the jobs that need the on-premises network, run on the self-hosted runners"
    gh repo edit russetleaf/russetleaf-onprem-jobs --enable-squash-merge --enable-merge-commit=false \
      --enable-rebase-merge=false --delete-branch-on-merge --enable-wiki=false --enable-projects=false
    gh repo view russetleaf/russetleaf-onprem-jobs --json visibility,squashMergeAllowed,mergeCommitAllowed,rebaseMergeAllowed,deleteBranchOnMerge
    ```

    Expected: the repository's address (`https://github.com/russetleaf/russetleaf-onprem-jobs`); `✓ Edited repository russetleaf/russetleaf-onprem-jobs` only when the output goes to a terminal (`gh` prints it only then, so it is missing from a logged block); then `"visibility":"PRIVATE"`, `"squashMergeAllowed":true`, `"mergeCommitAllowed":false`, `"rebaseMergeAllowed":false` and `"deleteBranchOnMerge":true`.
3. **The first content** (its `README.md`, `LICENSE`, `AGENTS.md`, `.mise.toml`, the shared files every repository copies from `russetleaf-docs`, `.github/workflows/ci.yml` calling the shared checks, the backup workflow `.github/workflows/gitlab-sync.yml` (name `Backup to GitLab`, run by `workflow_dispatch`; sub-step 5.5 runs it), and the receiving workflow `runner-test.yml`) is prepared in a clone of the repository (improvement I1-73) and reviewed like any other change. Once reviewed, push it to `main` once, before the rulesets exist; from then on every change is a pull request. The push goes over SSH, so it asks for a YubiKey touch (no password):

    ```bash
    git -C ~/GitHub/russetleaf-onprem-jobs branch --show-current
    git -C ~/GitHub/russetleaf-onprem-jobs push origin main
    gh api repos/russetleaf/russetleaf-onprem-jobs/commits/main --jq .sha
    ```

    Expected: `main`; a push ending `* [new branch]      main -> main`; then the commit's 40-character SHA, the same as `git -C ~/GitHub/russetleaf-onprem-jobs rev-parse main`.
4. **The rulesets and the environment:** merge `russetleaf-infra`'s branch `prep-5.5-onprem-jobs-repo`, which adds this repository's three rulesets and its mirror environment, and approve its apply. Then:

    ```bash
    gh api repos/russetleaf/russetleaf-onprem-jobs/rulesets --jq '.[] | [.name, .target, .enforcement]'
    gh api repos/russetleaf/russetleaf-onprem-jobs/environments --jq '.environments[].name'
    ```

    Expected: `["main","branch","active"]`, `["branch-creation","branch","active"]` and `["workflow-files","push","active"]`; then `gitlab-sync`.
5. **The GitLab mirror:** the same steps as the [GitLab group setup guide](gitlab-group.md)'s Parts 3, 4 and 6 for the other repositories, with the repository's environment already made by step 4. First sign in to `https://gitlab.com` as the operator, if not already signed in: the page asks for the username and then the password, both from the Bitwarden item `GitLab personal - operator login`, then the second factor the account asks for: a YubiKey touch, or the code from the authenticator app ([account sign-in guide](account-sign-in.md)). Expected: the GitLab home page, with the operator's avatar in the upper-right corner.
    1. **The project:** on `https://gitlab.com`, select **Create new** (**+**), then **New project/repository**, then **Create blank project**. Fill in **Project name** `russetleaf-onprem-jobs`; **Project URL** (the label as the screen showed it when the GitLab group guide was carried out; GitLab's "Create a blank project" page does not list it, so follow the screen): the `russetleaf` group from the namespace list, the **Project slug** left the same as the name; **Project deployment target (optional)**: **No deployment planned**, or left empty; **Visibility Level**: **Private**; **Initialize repository with a README**, **Enable Static Application Security Testing (SAST)** and **Enable Secret Detection**: all cleared, so the project starts empty and holds no commit GitHub does not have. Select **Create project**. Expected: the empty project's page.
    <!-- vale off -->
    <!-- The option's label on GitLab's screen uses "I". -->
    2. **The token:** select the avatar in the upper-right corner, then **Edit profile**; in the left sidebar, **Access → Personal access tokens**; from the **Generate token** list, **Fine-grained token**. Fill in **Name** `russetleaf-onprem-jobs`, **Description** `PAT for GitHub backups`, **Expiration date** one year from today. Under **Group and project access**, select **Only specific groups or projects I have access to** (this option's label and the **Repository** checkbox below come from the screen, through the GitLab group guide's Part 4; GitLab's page says only "select an option" and "select one or more resources") and add `russetleaf/russetleaf-onprem-jobs` only. Under **Add resource permissions**, on the **Group and project** tab, select the **Repository** checkbox and choose **Push** for **Code**, nothing else. Select **Generate token**, and copy the token at once into a new Bitwarden **Login** item named `GitLab russetleaf/russetleaf-onprem-jobs - personal access token`, the token as its password and its expiry date in its notes. Expected: GitLab shows the token once, and the item is saved.
    <!-- vale on -->
    3. **Check the item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)). First set the CLI's data folder and check whether it is unlocked:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
        ```

        Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. If it prints `Bitwarden LOCKED`, unlock it with this block, on its own and not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. It sets the data folder too, so both variables last in the terminal:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        export BW_SESSION="$(bw unlock --raw)"
        ```

        Then:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
        if [ "${st}" != unlocked ]; then
          echo "Bitwarden ${st}: unlock the project's vault as in sub-step 3, then run this block again"
        else
          n='GitLab russetleaf/russetleaf-onprem-jobs - personal access token'
          bw sync
          bw list items --search "${n}" | jq -r --arg n "${n}" '[.[] | select(.name == $n)] | "\(length) item(s) named \($n)", (.[] | "password: \(if (.login.password // "") == "" then "empty" else "set" end); notes: \(if (.notes // "") == "" then "empty" else "set" end)")'
          pat="$(bw get password "${n}")" && [ -n "${pat}" ] \
            && printf 'PRIVATE-TOKEN: %s\n' "${pat}" \
              | curl -s -o /dev/null -w 'Token: HTTP %{http_code}\n' https://gitlab.com/api/v4/personal_access_tokens/self --header @-
          unset pat n
        fi
        unset st
        ```

        Expected: `Syncing complete.`; `1 item(s) named GitLab russetleaf/russetleaf-onprem-jobs - personal access token`, then `password: set; notes: set`; then most likely `Token: HTTP 403` (GitLab knows the token but, since its only permission is pushing code, refuses to describe it). GitLab's documentation does not give this code: its personal access tokens API page lists only `401` and `404` for this request, and its fine-grained tokens page says only that a missing permission returns `403 Forbidden` with `insufficient_granular_scope`. So any code other than `HTTP 401` means GitLab knows the token; `HTTP 401` means the item holds a wrong value. The mirror run in sub-step 5 shows that it **works** for pushing.
    4. **The secrets:** in the same terminal. `gh secret set GITLAB_USERNAME` prompts for the value, so it goes in a block of its own. First the address:

        ```bash
        gh secret set GITLAB_URL --env gitlab-sync -R russetleaf/russetleaf-onprem-jobs --body "https://gitlab.com/russetleaf/russetleaf-onprem-jobs.git"
        ```

        Expected: no output in a logged block (`gh` prints `✓ Set Actions secret GITLAB_URL …` only when the output goes to a terminal). Then the username, on its own and not logged, since it prompts (in a logged block its output is not a terminal, so `gh` would not prompt but wait silently for the value on standard input) `? Paste your secret:` for the operator's GitLab username, typed from the **Username** field of the Bitwarden item `GitLab personal - operator login`. The prompt hides what is typed (`gh` reads it as a password), so nothing appears on the screen until Enter:

        ```bash
        gh secret set GITLAB_USERNAME --env gitlab-sync -R russetleaf/russetleaf-onprem-jobs
        ```

        Expected: the prompt `? Paste your secret:` once; after the username and Enter, `✓ Set Actions secret GITLAB_USERNAME for russetleaf/russetleaf-onprem-jobs`. Then the token and the check:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
        if [ "${st}" != unlocked ]; then
          echo "Bitwarden ${st}: unlock the project's vault as in sub-step 3, then run this block again"
        else
          repo=russetleaf-onprem-jobs
          pat="$(bw get password "GitLab russetleaf/${repo} - personal access token")" && [ -n "${pat}" ] \
            && printf '%s' "${pat}" | gh secret set GITLAB_PAT --env gitlab-sync -R "russetleaf/${repo}" \
            && echo "GITLAB_PAT set" || echo "GITLAB_PAT not set: check the CLI's data folder and unlock"
          unset pat
          gh secret list --env gitlab-sync -R "russetleaf/${repo}" | cut -f1
          unset repo
        fi
        unset st
        ```

        Expected: `GITLAB_PAT set` (the `✓ Set Actions secret` line also appears when the output goes to a terminal); then `GITLAB_PAT`, `GITLAB_URL` and `GITLAB_USERNAME` listed.
    5. **Test the mirror:** run the repository's backup workflow on `main`:

        ```bash
        gh workflow run gitlab-sync.yml -R russetleaf/russetleaf-onprem-jobs --ref main
        ```

        Expected: the run succeeds (in the repository's **Actions** tab, the **Backup to GitLab** run is green), and the GitLab project's `main` shows the same latest commit as GitHub's. Then, in the GitLab project, **Settings → Repository** → **Branch rules** → **View details** next to `main`: **Allowed to force push** is off; leave it off.
    6. **Lock the CLI,** in a block of its own, not logged, since `unset` must act on the terminal itself:

        ```bash
        export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
        bw lock
        unset BW_SESSION
        ```

        Expected: `Your vault is locked.`

## Part 17: The runner group and the fork-approval policy (step 5.5)

The runners register in a runner group of their own, `rl-onprem`, which only `russetleaf-onprem-jobs` may use, so no other repository, public or private, can send a job to them. The group is made by hand rather than in `envs/github`, since the OpenTofu Apps would need the organization's **Self-hosted runners** permission, which none of their other steps uses (the `russetleaf-runners` app of Part 18 has it, for registering runners only). The fork-approval policy, which makes every outside contributor's first workflow run wait for approval, has a REST endpoint but no argument in the OpenTofu provider, so it is set here too.

1. **Check first** (read-only), with the `admin:org` scope from Part 15:

    ```bash
    gh api orgs/russetleaf/actions/runner-groups --jq '.runner_groups[] | [.name, .visibility, .allows_public_repositories]'
    gh api orgs/russetleaf/actions/permissions/fork-pr-contributor-approval --jq .approval_policy
    ```

    Expected: `["Default","all",false]` (the default group, open to private repositories only; GitHub's runner groups REST page documents `all` as the default `visibility`, while the default group's name and public-repository setting are not documented, so the screen is the check for those), and no `rl-onprem` line; then the organization's current policy. If `rl-onprem` is listed, skip to step 4.
2. **Create the group:** go to `https://github.com`, click the profile picture, then **Organizations**, click **russetleaf**, then **Settings**; in the left sidebar, click **Actions**, then **Runner groups**; click **New runner group**. Enter the name `rl-onprem` in the group's name field (GitHub's page says only "Enter a name for your runner group", so the field's label is not documented: it is the first text field of the form). Under **Repository access**, use the dropdown to choose **Selected repositories**, click the gear icon, and in the popup use the checkboxes to select `russetleaf-onprem-jobs` only, then close the popup with its close button (the × in its corner) or by clicking outside it. GitHub's page documents these controls only in its section "Changing which repositories can access a runner group", whose final button is **Save group**; its section on creating a group says only "Assign a policy for repository access", so the screen is the check here. Leave the checkbox that lets public repositories use the group cleared (its label is not documented; GitHub's page says only that by default only private repositories can use a group's runners, which can be overridden: it is the checkbox that names public repositories). Click **Create group**. Expected: `rl-onprem` in the list of runner groups.
3. **Set the fork-approval policy** for the organization and each public repository:

    ```bash
    gh api -X PUT orgs/russetleaf/actions/permissions/fork-pr-contributor-approval \
      -f approval_policy=all_external_contributors
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      gh api -X PUT "repos/russetleaf/${repo}/actions/permissions/fork-pr-contributor-approval" \
        -f approval_policy=all_external_contributors
    done
    ```

    Expected: no output (GitHub answers `204 No Content`).
4. **Check both:**

    ```bash
    gh api orgs/russetleaf/actions/runner-groups --jq '.runner_groups[] | [.name, .visibility, .allows_public_repositories]'
    id="$(gh api orgs/russetleaf/actions/runner-groups --jq '.runner_groups[] | select(.name == "rl-onprem") | .id')"
    gh api "orgs/russetleaf/actions/runner-groups/${id}/repositories" --jq '.repositories[].name'
    gh api orgs/russetleaf/actions/permissions/fork-pr-contributor-approval --jq .approval_policy
    for repo in russetleaf-docs russetleaf-gitops russetleaf-infra russetleaf-wordpress; do
      gh api "repos/russetleaf/${repo}/actions/permissions/fork-pr-contributor-approval" --jq ".approval_policy"
    done
    unset id
    ```

    Expected: `["Default","all",false]` and `["rl-onprem","selected",false]`; `russetleaf-onprem-jobs` alone; then `all_external_contributors` five times.

## Part 18: The runner and dispatch apps (step 5.5)

Two GitHub Apps serve the runners ([step 5.5 spec](../../specs/phase-1/5.5-self-hosted-runners.md)), each with only the permissions its users need (`AGENTS.md`: a credential is created with the permissions of every step that uses it, and no other). The table writes the levels as the Actions Runner Controller's page does ("Read and write", "Read-only"); GitHub's "Registering a GitHub App" page names the choice in each permission's list **Read & write**. The screen is final: choose the entry that means read and write.

| App | Permissions | Installed on | Used by |
|---|---|---|---|
| **`russetleaf-runners`** | Organization permissions → **Self-hosted runners:** Read and write; Repository permissions → **Metadata:** Read-only, set explicitly (the Actions Runner Controller's documentation lists it, and without a repository permission the install offers no repository choice); no **Administration** | `russetleaf-onprem-jobs` only | The runner controller's scale sets, which register their runners in `rl-onprem` (`russetleaf-gitops/platform/actions-runner-controller`, step 5.5) |
| **`russetleaf-dispatch`** | Repository permissions → **Actions:** Read and write; **Metadata:** Read-only (set by GitHub) | `russetleaf-onprem-jobs` only | `russetleaf-gitops`'s `runner-test.yml` (step 5.5) and staging workflow (step 5.6), which start and follow workflow runs in `russetleaf-onprem-jobs`; `russetleaf-infra`'s on-premises applies when they move to the runners |

**Actions** write lets the dispatch App start the workflows already on `main` in that one repository, never change its code; `repository_dispatch`, which needs **Contents** write, is not used. Each key is the App's only credential: kept in Bitwarden and where it is used, renewed yearly ([ADR 1061](../adr/1061-credential-rotation.md)), and replaced at once if it may have leaked (the [credential leak runbook](../../runbooks/credential-leak.md#runner-and-dispatch-github-apps-private-keys)). A hand-off logs each copied block in a child shell (`AGENTS.md`), so no variable or `export` set in one block reaches the next: each block that reads Bitwarden sets the CLI's data folder and checks that the project's vault is unlocked itself, and works out the IDs it needs again by name. A block that prints `Bitwarden <state>: unlock the project's vault …` has done nothing else. Steps 6 to 8 run in the terminal where step 5 unlocked the vault (`BW_SESSION` lasts there); steps 9 and 10 may each run in a new terminal, since each starts with its own check and unlock.

1. **Check first** (read-only):

    ```bash
    gh auth status 2>&1 | grep -E 'Logged in|Token scopes'
    for app in russetleaf-runners russetleaf-dispatch; do
      slug="$(gh api "apps/${app}" --jq .slug 2>/dev/null | grep -x "${app}")" && echo "${slug}" || echo "${app}: does not exist"
    done
    gh api orgs/russetleaf/installations --jq '.installations[].app_slug'
    unset slug
    ```

    Expected: signed in as the operator, with `admin:org` among the scopes (GitHub's page for listing an organization's app installations names an "admin:read" scope, which is not one of the token scopes `gh` shows; Part 15's `admin:org` covers it); `russetleaf-runners: does not exist` and `russetleaf-dispatch: does not exist` (on a missing app `gh api` writes GitHub's `{"message":"Not Found",…}` body to standard output, which the `grep -x` keeps out of sight); the installed apps, without either name. If an app already exists, go on with its remaining steps instead of creating it again.
2. **Create each app,** first `russetleaf-runners`, then `russetleaf-dispatch`: go to `https://github.com`, click the profile picture → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **New GitHub App** (the labels as the screen showed them on 2026-12-24, Part 13; GitHub's documentation says **Your organizations** and **GitHub Apps**; follow the screen). GitHub may ask to confirm access with a security key first: touch a YubiKey. Fill in: <!-- style: allow -->
    - **GitHub App name:** the app's name; **Description:** `Runner registration for the RussetLeaf organization's self-hosted runners (step 5.5)` or `Starts the RussetLeaf on-premises jobs in russetleaf-onprem-jobs (step 5.5)`
    - **Homepage URL:** `https://github.com/russetleaf/russetleaf-gitops`
    - **Callback URL** and **Setup URL:** empty; **Expire user authorization tokens:** left selected; **Request user authorization (OAuth) during installation**, **Enable Device Flow** and **Redirect on update:** cleared; **Webhook:** **Active** cleared
    - **Permissions:** as in the table above, every other one left at **No access**
    - **Where can this GitHub App be installed?:** **Only on this account**

    Select **Create GitHub App**. Expected: the new app's settings page (**General**), showing its **App ID** and **Client ID**; under **Permissions & events**, the permissions of the table above and no others.
3. **Install each app:** go to `https://github.com`, click the profile picture → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to the app; click **Install App** (in the left sidebar on the screen; GitHub's page says only "Click **Install App**"); click **Install** next to `russetleaf`; select **Only select repositories**, choose `russetleaf-onprem-jobs` from the **Select repositories** dropdown, and click **Install**. Expected: the installation's page lists `russetleaf-onprem-jobs` as its only repository. (GitHub offers the repository choice only when the app has a repository permission, which is why both apps set **Metadata** in step 2.)
4. **Make each app's key:** on its settings (profile picture → **Organizations** → **Settings** next to `russetleaf` → **Developer settings** → **Registered GitHub Apps** → **Edit** next to the app), select **Credentials** in the left sidebar, then **Key pairs**, then **New key**, as Part 13 found the screen on 2026-12-24. The browser downloads a `.pem` file, named `<app>.<date>.private-key.pem` as the screen gave it on 2026-12-24 (GitHub's documentation says only that a private key in PEM format is downloaded, and does not give the name; if `ls ~/Downloads/*.pem` shows another, rename the file to that pattern before step 6, which looks for it).
5. **The Bitwarden CLI:** set its data folder, then check whether it is unlocked (read-only):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. If it prints `Bitwarden LOCKED`, unlock it with this block, on its own and not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. It sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

6. **Save each key in Bitwarden,** as a **Note** item named `GitHub <app> - app private key`, the key in the note and the custom fields `App ID`, `Client ID` and `Installation ID` read from GitHub's API; the command stops for an app whose file or IDs are missing. As in Part 13, step 6, jq reads the key from the file with `--rawfile`, so it never appears on a command line:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in step 5, then run this block again"
    else
      for app in russetleaf-runners russetleaf-dispatch; do
        pem="$(ls -t ~/Downloads/${app}.*.private-key.pem 2>/dev/null | head -n 1)"
        ids="$(gh api "apps/${app}" --jq '[.id, .client_id] | @tsv' 2>/dev/null | grep -E '^[0-9]+[[:space:]][^[:space:]]+$')"
        inst="$(gh api orgs/russetleaf/installations --jq ".installations[] | select(.app_slug == \"${app}\") | .id")"
        [ -n "${pem}" ] && [ -n "${ids}" ] && [ -n "${inst}" ] && bw get template item \
          | jq --arg n "GitHub ${app} - app private key" --rawfile notes "${pem}" \
               --arg aid "$(cut -f1 <<<"${ids}")" --arg cid "$(cut -f2 <<<"${ids}")" --arg iid "${inst}" \
            '.type = 2 | .secureNote = {type: 0} | .name = $n | .notes = $notes | .login = null
             | .fields = [{name: "App ID", value: $aid, type: 0}, {name: "Client ID", value: $cid, type: 0},
                          {name: "Installation ID", value: $iid, type: 0}]' \
          | bw encode | bw create item >/dev/null && echo "${app}: item created" || echo "${app}: item NOT created"
      done
      bw sync
    fi
    unset st
    ```

    Expected: `russetleaf-runners: item created`, `russetleaf-dispatch: item created`, `Syncing complete.`
7. **Check each item** ([check of a new Bitwarden item](account-sign-in.md#checking-a-new-bitwarden-item)): it is **found** by its exact name, with its note and each field filled, and it **works**: an installation token minted with the key from the item (signed in memory, never written to disk) has the app's permissions. Only the permissions are printed, never the token, which is revoked at once:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as in step 5, then run this block again"
    else
      b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
      for app in russetleaf-runners russetleaf-dispatch; do
        n="GitHub ${app} - app private key"
        item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)]')"
        jq -r --arg n "${n}" '"\(length) item(s) named \($n)", (.[] | "notes: \(if (.notes // "") == "" then "empty" else "set" end)", (.fields[]? | "\(.name): \(if (.value // "") == "" then "empty" else "set" end)"))' <<<"${item}"
        cid="$(jq -r '.[0].fields[] | select(.name == "Client ID") | .value' <<<"${item}")"
        iid="$(jq -r '.[0].fields[] | select(.name == "Installation ID") | .value' <<<"${item}")"
        now="$(date +%s)"
        hp="$(printf '{"alg":"RS256","typ":"JWT"}' | b64url).$(printf '{"iat":%d,"exp":%d,"iss":"%s"}' "$((now - 60))" "$((now + 540))" "${cid}" | b64url)"
        sig="$(printf '%s' "${hp}" | openssl dgst -sha256 -sign <(jq -r '.[0].notes' <<<"${item}") | b64url)"
        resp="$(printf 'Authorization: Bearer %s.%s\n' "${hp}" "${sig}" \
          | curl -s -X POST -H 'Accept: application/vnd.github+json' --header @- \
            "https://api.github.com/app/installations/${iid}/access_tokens")"
        jq -S -c --arg app "${app}" '{app: $app, token: (if (.token // "") == "" then "NONE" else "minted" end), permissions}' <<<"${resp}"
        jq -r '.token // empty' <<<"${resp}" | sed 's/^/Authorization: Bearer /' \
          | curl -s -o /dev/null -w 'revoked: %{http_code}\n' -X DELETE --header @- https://api.github.com/installation/token
      done
      unset -f b64url; unset app n item cid iid now hp sig resp
    fi
    unset st
    ```

    Expected, for each app: `1 item(s) named …`, `notes: set`, `App ID: set`, `Client ID: set`, `Installation ID: set`; a line with `"token":"minted"` and the app's permissions: for `russetleaf-runners`, `"metadata":"read"` and `"organization_self_hosted_runners":"write"`; for `russetleaf-dispatch`, `"actions":"write"` and `"metadata":"read"`; then `revoked: 204`. Anything else: keep the `.pem` files and fix the item or the app's permissions.
8. **Delete the downloaded files** once both items check out: `shred -u ~/Downloads/russetleaf-runners.*.private-key.pem ~/Downloads/russetleaf-dispatch.*.private-key.pem`.
9. **Put the runners app's key in Secrets Manager,** once `envs/onprem` has created the secret `rl/onprem/actions-runner-controller-runners/github-app` in russetleaf-onprem.

    In a new terminal, first set the Bitwarden CLI's data folder and check whether it is unlocked (read-only):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. If it prints `Bitwarden LOCKED`, unlock it with this block, on its own and not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. It sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    Then check the AWS sign-in (read-only):

    ```bash
    aws sts get-caller-identity --profile rl-onprem-admin --query Arn --output text
    ```

    Expected: an ARN containing `AWSReservedSSO_admin_`. If it fails instead (an expired or missing session), sign in with this command, on its own and not logged, since it prompts in the browser:

    ```bash
    aws sso login --sso-session russetleaf
    ```

    It opens the AWS access portal, `https://russetleaf.awsapps.com/start`, which asks, in the order it shows them, for the IAM Identity Center user's name and then its password, both from the Bitwarden item `AWS Identity Center russetleaf - operator login`, then a YubiKey touch, then approval on the screen that shows a client whose name begins with `botocore-client-` (AWS's documentation does not name that screen's button: it is the one that allows the client); the profile `rl-onprem-admin` is russetleaf-onprem with the `admin` permission set. Expected: `Successfully logged into Start URL: https://russetleaf.awsapps.com/start`. Then put the value (the two IDs and the key, as JSON read from the item and passed on standard input) and check that the stored value matches the item, printing only `match` or `differ`:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as above, then run this block again"
    else
      sid=rl/onprem/actions-runner-controller-runners/github-app
      n="GitHub russetleaf-runners - app private key"
      json() { bw list items --search "${n}" | jq -c --arg n "${n}" '.[] | select(.name == $n)
        | {app_id: (.fields[] | select(.name == "App ID") | .value),
           installation_id: (.fields[] | select(.name == "Installation ID") | .value),
           private_key: .notes}'; }
      aws secretsmanager describe-secret --profile rl-onprem-admin --region us-east-1 --secret-id "${sid}" --query Name --output text \
        && json | aws secretsmanager put-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id "${sid}" --secret-string file:///dev/stdin --query Name --output text \
        && cmp -s <(json | jq -S .) <(aws secretsmanager get-secret-value --profile rl-onprem-admin --region us-east-1 \
          --secret-id "${sid}" --query SecretString --output text | jq -S .) && echo match || echo differ
      unset -f json; unset sid n
    fi
    unset st
    ```

    Expected: the secret's name twice, then `match`. (AWS documents `file://` with an absolute path but not `/dev/stdin`, so the `match` line is what shows the value arrived.) External Secrets copies it into the Secret `actions-runner-controller-github-app` within the hour, or at once after the `actions-runner-controller-runners` Application's next sync.
10. **Put the dispatch app's key and Client ID in the `dispatch` environment** of `russetleaf-gitops`, once `envs/github` has created the environment (`github_repository_environment.new["russetleaf-gitops/dispatch"]`).

    In a new terminal, first set the Bitwarden CLI's data folder and check whether it is unlocked (read-only):

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    bw status | jq -r '"project vault: \(if ((.userEmail // "") | endswith("@russetleaf.dev")) then "yes" else "NO" end)", (if .status == "unlocked" then "Bitwarden unlocked" else "Bitwarden LOCKED" end)'
    ```

    Expected: `project vault: yes` (only yes or no is printed, never the address), then `Bitwarden unlocked` or `Bitwarden LOCKED`. If it prints `Bitwarden LOCKED`, unlock it with this block, on its own and not logged, since `bw unlock` asks `Master password:` (the CLI's own text, [`apps/cli/src/utils.ts`](https://github.com/bitwarden/clients/blob/main/apps/cli/src/utils.ts)): the Bitwarden master password of the project's account, typed from memory. It sets the data folder too, so both variables last in the terminal:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    export BW_SESSION="$(bw unlock --raw)"
    ```

    The key goes to `gh secret set` on standard input, never on a command line; the Client ID, which is not secret, is a variable. The first command checks that the environment exists, and the rest run only if it does:

    ```bash
    export BITWARDENCLI_APPDATA_DIR="${HOME}/.config/Bitwarden CLI RussetLeaf"
    st="$(bw status | jq -r 'if ((.userEmail // "") | endswith("@russetleaf.dev")) then .status else "not the project vault" end')"
    if [ "${st}" != unlocked ]; then
      echo "Bitwarden ${st}: unlock the project's vault as above, then run this block again"
    elif gh api repos/russetleaf/russetleaf-gitops/environments/dispatch --jq .name; then
      n="GitHub russetleaf-dispatch - app private key"
      item="$(bw list items --search "${n}" | jq --arg n "${n}" '[.[] | select(.name == $n)][0] // empty')"
      key="$(jq -r '.notes // empty' <<<"${item}" 2>/dev/null)"
      cid="$(jq -r '.fields[]? | select(.name == "Client ID") | .value' <<<"${item}" 2>/dev/null)"
      if [ -n "${key}" ] && [ -n "${cid}" ]; then
        printf '%s' "${key}" | gh secret set DISPATCH_APP_PRIVATE_KEY --env dispatch --repo russetleaf/russetleaf-gitops
        gh variable set DISPATCH_APP_CLIENT_ID --env dispatch --repo russetleaf/russetleaf-gitops --body "${cid}"
        gh secret list --env dispatch --repo russetleaf/russetleaf-gitops | cut -f1
        gh variable list --env dispatch --repo russetleaf/russetleaf-gitops | cut -f1
      else
        echo "dispatch key or Client ID not set: item missing or incomplete, stop"
      fi
      unset n item key cid
    else
      echo "dispatch environment missing: stop"
    fi
    unset st
    ```

    Expected: `dispatch`. If the environment is missing instead: GitHub's `{"message":"Not Found",…}` body, `gh: Not Found (HTTP 404)` and `dispatch environment missing: stop`, and nothing is set. If the Bitwarden item is missing or lacks its note or **Client ID** field: `dispatch key or Client ID not set: item missing or incomplete, stop`, and nothing is set (check the item with step 7). Otherwise, only when the output goes to a terminal (`gh` prints these lines only then), `✓ Set Actions secret DISPATCH_APP_PRIVATE_KEY for russetleaf/russetleaf-gitops` and `✓ Created variable DISPATCH_APP_CLIENT_ID for russetleaf/russetleaf-gitops environment dispatch` on the first run (on a rerun, such as a key rotation, the variable exists and the line most likely reads `Updated` instead of `Created`: `gh` prints the operation GitHub reports, and its source does not show the literal word; in a logged block neither line prints); then the secret `DISPATCH_APP_PRIVATE_KEY` and the variable `DISPATCH_APP_CLIENT_ID` listed. The listing shows the values are stored, not that they are right: the key and Client ID are shown to **work** later, by the runner test in step 5.5's acceptance tests (`gh workflow run runner-test.yml -R russetleaf/russetleaf-gitops --ref main`), which signs in with it.

## Checks

The organization's part of the step 1.1 test:

- [ ] The organization's **Authentication security** shows two-factor authentication required, with only secure methods.
- [ ] **Verified and approved domains** shows russetleaf.dev as **Verified**.
- [ ] The organization's **Pages** settings show russetleaf.dev as verified.
- [ ] `dig +short docs.russetleaf.dev CNAME` returns `russetleaf.github.io.`.
- [ ] `https://docs.russetleaf.dev` loads the site with a valid certificate, and `http://` redirects to it.
- [ ] The repo's **Pages** settings show the custom domain `docs.russetleaf.dev`, the DNS check passed and **Enforce HTTPS** on.
- [ ] For each public repo, `gh api repos/russetleaf/<repo> --jq '.security_and_analysis'` shows `secret_scanning` and `secret_scanning_push_protection` as `enabled`, and in `russetleaf-wordpress`, `gh api repos/russetleaf/russetleaf-wordpress/dependency-graph/sbom` returns an SBOM rather than `404 Not Found`.
- [ ] For each repo, `gh api repos/russetleaf/<repo>/rulesets` lists one active ruleset named `main`, and `git push origin main` from a clone is refused; a pull request whose checks pass can be squash-merged, and its merge commit shows **Verified**.
- [ ] For each repo, `gh api repos/russetleaf/<repo>/actions/permissions --jq .allowed_actions` returns `selected`, and `gh api repos/russetleaf/<repo>/actions/permissions/workflow` shows `"default_workflow_permissions":"read"` and `"can_approve_pull_request_reviews":false`; every workflow in the repos still runs.
- [ ] `gh project view <number> --owner russetleaf` shows the board as public, with every step's issue; the **Roadmap** tab shows seven groups, M1 to M7, with each issue drawn from its milestone's start date to its latest date; and running the step 3 command again prints no `retrying` line and changes nothing.
- [ ] `gh label list -R russetleaf/<repo> --search problem` lists `problem` in each repo, and `gh label list -R russetleaf/russetleaf-docs --search change` lists `change`.
- [ ] `gh api repos/russetleaf/russetleaf-infra/environments/apply` shows the operator as the only required reviewer, **Prevent self-review** off, and deployment limited to the branch `main`; `gh api repos/russetleaf/russetleaf-infra/environments/plan` shows the operator as the only required reviewer, **Prevent self-review** off, and `deployment_branch_policy` `null` (Part 12).
- [ ] **Custom routing** sends the `russetleaf` organization's notifications to `<name>@russetleaf.dev`, which the personal account lists as verified.
- [ ] **Member privileges** shows **Base permissions** set to **Read** (Part 14).
- [ ] Both OpenTofu apps are installed on the organization with exactly their permissions, their keys are in Bitwarden (each item found, and a token minted with it) and in Secrets Manager, and no `.pem` file is left in `~/Downloads` (Part 13).
- [ ] `gh api orgs/russetleaf --jq '[.plan.name, .members_can_fork_private_repositories]'` returns `["team",false]` (Part 15).
- [ ] `russetleaf-onprem-jobs` is private, with the rulesets `main`, `branch-creation` and `workflow-files` active and the environment `gitlab-sync` (Part 16).
- [ ] The runner group `rl-onprem` reads back `selected`, limited to `russetleaf-onprem-jobs`, the default group `allows_public_repositories` `false`, and the fork-approval policy is `all_external_contributors` for the organization and every public repository (Part 17).
- [ ] Both runner apps are installed on `russetleaf-onprem-jobs` only, with exactly their permissions, their keys in Bitwarden (each item found, and a token minted with it), the runners app's key in Secrets Manager (`match`), the dispatch app's key and Client ID in `russetleaf-gitops`'s `dispatch` environment, and no `.pem` file left in `~/Downloads` (Part 18).

## If something goes wrong

- **"Domain is already taken" or the Pages verification fails:** another account has verified the domain for Pages or uses it as a custom domain. Delete that verification or custom domain in the other account (see Part 4), then verify again.
- **The site shows a 404 from GitHub, or a certificate error:** check that the CNAME points to `russetleaf.github.io` and is **DNS only**, and that the custom domain is set in the repo's Pages settings. If HTTPS stays unavailable after 24 hours, remove the custom domain, save, add it again and save, which restarts certificate issuance.
- **A pull request cannot be merged, waiting for a check that never runs:** the ruleset requires a check whose workflow did not run on the pull request, because of a `paths` filter or a renamed job. Run the workflow on every pull request, or correct the check's name in the ruleset under **Settings → Rules → Rulesets → main**.
- **A workflow fails because an action is not allowed:** the action is not in the allow-list of Part 9, or is called by another action. Add it to the list (by name, with `@*`) if it is wanted, or replace it.
- **`gh` reports that the token lacks the `project` scope:** run step 1 of Part 10 again; `gh auth status` must list `project`.
- **The script prints `retrying` lines:** GitHub limits how fast a board can be changed; the script pauses after every change and retries a failed one. If it stops with `gh failed`, run the same command again: it continues where it stopped.
- **Locked out of the personal account:** the organization is owned by that account alone, so use its recovery codes or a YubiKey ([account sign-in setup guide](account-sign-in.md#if-something-goes-wrong)).

## References

The official pages these steps follow, each checked on the date shown. When a page has moved or changed, find the current one, update the step if needed, and change the date.

- GitHub: ["Managing access to self-hosted runners using groups"](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access), ["Secure use reference"](https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners), ["REST API endpoints for GitHub Actions permissions"](https://docs.github.com/en/rest/actions/permissions) (the fork-approval policy) and ["REST API endpoints for self-hosted runner groups"](https://docs.github.com/en/rest/actions/self-hosted-runner-groups), as the [step 5.5 spec](../../specs/phase-1/5.5-self-hosted-runners.md) quotes them, checked 2026-12-27; Parts 15 to 18 checked against them as written on 2026-12-28
- GitHub: ["Upgrading your account's plan"](https://docs.github.com/en/billing/how-tos/manage-plan-and-licenses/upgrade-plan), ["Managing the forking policy for your organization"](https://docs.github.com/en/organizations/managing-organization-settings/managing-the-forking-policy-for-your-organization), ["Removing self-hosted runners"](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/remove-runners) (**Remove**, **Force remove this runner**) and the Actions Runner Controller's ["Authenticating to the GitHub API"](https://docs.github.com/en/actions/how-tos/manage-runners/use-actions-runner-controller/authenticate-to-the-api) (the runners app's permissions), checked 2026-12-28
- jq: ["jq manual"](https://jqlang.org/manual/) (`--rawfile`), checked 2026-12-28
- GitHub CLI: ["gh secret set"](https://cli.github.com/manual/gh_secret_set) and ["gh variable set"](https://cli.github.com/manual/gh_variable_set) (`--env`, `--body`, and the prompt `Paste your secret:`, from the CLI's source), checked 2026-12-28
- GitLab: ["Create a blank project"](https://docs.gitlab.com/user/project/), ["Personal access tokens API"](https://docs.gitlab.com/api/personal_access_tokens/) (only `401` and `404` documented for `personal_access_tokens/self`), checked 2026-12-28
- AWS CLI: ["Configuring IAM Identity Center authentication with the AWS CLI"](https://docs.aws.amazon.com/cli/latest/userguide/sso-using-profile.html) (the `botocore-client-` screen, `Successfully logged into Start URL:`), checked 2026-12-28
- GitLab: ["Fine-grained personal access tokens"](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/) and ["Protected branches"](https://docs.gitlab.com/user/project/repository/branches/protected/) (**Allowed to force push**), checked 2026-12-28
- GitHub: ["Setting base permissions for an organization"](https://docs.github.com/en/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/setting-base-permissions-for-an-organization), checked 2026-12-27
- GitHub: ["Get an organization"](https://docs.github.com/en/rest/orgs/orgs#get-an-organization) ("To see the full details about an organization, the authenticated user must be an organization owner"), checked 2026-12-27
- GitHub: ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), ["Deployments and environments"](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), ["REST API endpoints for deployment environments"](https://docs.github.com/en/rest/deployments/environments) and ["REST API endpoints for deployment branch policies"](https://docs.github.com/en/rest/deployments/branch-policies), checked 2026-12-20
- GitHub: ["Reviewing deployments"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments) (**Review deployments**, **Approve and deploy**, **Reject**), ["Managing environments for deployment"](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) and ["REST API endpoints for deployment environments"](https://docs.github.com/en/rest/deployments/environments) (`deployment_branch_policy` set to `null` for every branch), for the `plan` environment, checked 2026-12-27
- AWS: ["Create a role for OpenID Connect federation (console)"](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html#idp_oidc_Create_GitHub) (protection rules and deployment branches on an environment that OIDC policies use), checked 2026-12-27
- GitHub CLI: ["gh api"](https://cli.github.com/manual/gh_api), checked 2026-12-20
- GitHub: ["Registering a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), ["Managing private keys for GitHub Apps"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), ["Installing your own GitHub App"](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app), ["Generating a JSON Web Token (JWT) for a GitHub App"](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app), ["Permissions required for GitHub Apps"](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps), the REST pages for [apps](https://docs.github.com/en/rest/apps/apps), [installations](https://docs.github.com/en/rest/apps/installations) and [organizations](https://docs.github.com/en/rest/orgs/orgs), checked 2026-12-24
- AWS CLI: ["Loading parameters from a file"](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-parameters-file.html) and ["put-secret-value"](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/put-secret-value.html), checked 2026-12-24
- OpenTofu's GitHub provider v6.13.0: [`github_repository`](https://github.com/integrations/terraform-provider-github/blob/v6.13.0/docs/resources/repository.md) (with an app, "even GET requests must have the `contents:write` permission"), checked 2026-12-24
- GitHub: ["Managing your views"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/customizing-views-in-your-project/managing-your-views), ["Changing the layout of a view"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/customizing-views-in-your-project/changing-the-layout-of-a-view) and ["Customizing the roadmap layout"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/customizing-views-in-your-project/customizing-the-roadmap-layout), checked 2026-12-01
- GitHub: ["Managing visibility of your projects"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/managing-your-project/managing-visibility-of-your-projects) and ["Using the API to manage Projects"](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects) (the `project` scope), checked 2026-12-01
- GitHub CLI: ["gh auth refresh"](https://cli.github.com/manual/gh_auth_refresh), checked 2026-12-01
- GitHub CLI: `gh label create --help` (version 2.106.0: `--color`, `--description`, `--force`), checked 2026-12-01
- GitHub: ["Disabling or limiting GitHub Actions for your organization"](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization) (the policies, the allow-list format, workflow permissions), checked 2026-11-30
- GitHub: ["Creating a new organization from scratch"](https://docs.github.com/en/organizations/collaborating-with-groups-in-organizations/creating-a-new-organization-from-scratch), checked 2026-11-12
- GitHub: ["Requiring two-factor authentication in your organization"](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-two-factor-authentication-for-your-organization/requiring-two-factor-authentication-in-your-organization), checked 2026-11-12
- GitHub: ["Verifying or approving a domain for your organization"](https://docs.github.com/en/organizations/managing-organization-settings/verifying-or-approving-a-domain-for-your-organization), checked 2026-11-12
- GitHub: ["Verifying your custom domain for GitHub Pages"](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages), checked 2026-11-12
- GitHub: ["Managing a custom domain for your GitHub Pages site"](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site), checked 2026-11-12
- GitHub: ["About GitHub Pages"](https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages), checked 2026-11-12
- GitHub: ["Troubleshooting custom domains and GitHub Pages"](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/troubleshooting-custom-domains-and-github-pages), checked 2026-11-12
- GitHub: ["Adding an email address to your GitHub account"](https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-personal-account-on-github/managing-email-preferences/adding-an-email-address-to-your-github-account), checked 2026-11-13
- GitHub: ["Managing organization notifications"](https://docs.github.com/en/subscriptions-and-notifications/how-tos/managing-organization-notifications) (custom routing per organization), checked 2026-11-13
- GitHub: ["Restricting email notifications for your organization"](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/restricting-email-notifications-for-your-organization) (GitHub Enterprise Cloud only), checked 2026-11-13
- Cloudflare: ["Manage DNS records"](https://developers.cloudflare.com/dns/manage-dns-records/how-to/create-dns-records/), checked 2026-11-12
- GitHub: ["Enabling secret scanning for your repository"](https://docs.github.com/en/code-security/secret-scanning/enabling-secret-scanning-features/enabling-secret-scanning-for-your-repository) and ["Enabling push protection for your repository"](https://docs.github.com/en/code-security/secret-scanning/enabling-secret-scanning-features/enabling-push-protection-for-your-repository), checked 2026-11-29
- GitHub: ["About rulesets"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets), ["Available rules for rulesets"](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) and ["REST API endpoints for rules"](https://docs.github.com/en/rest/repos/rules), checked 2026-11-29
- GitHub: ["Enabling the dependency graph"](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/configuring-the-dependency-graph), checked 2026-11-30
