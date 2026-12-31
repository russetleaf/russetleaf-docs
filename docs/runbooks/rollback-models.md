# Runbook: roll back a bad prompt or model

> [!WARNING]
> **Draft until rehearsed.** Written on 2026-12-29 from the [step 5.2 spec](../specs/phase-2/5.2-ai-observability-and-operations.md) before the summarizer, the gateway or the re-summarize Job exist. Where it lives, `russetleaf-docs` or `russetleaf-gitops`, is that spec's decision 2, **PENDING** the operator; until it is answered the draft is left out of the docs site. Nothing here has been run. The verifier checks every command against the vendors' documentation, and the drill in staging ([Drill](#drill)) runs it, before the [runbook index](../runbooks.md) marks it **Written**. The gaps still open are listed under [Gaps closed at the first drill](#gaps-closed-at-the-first-drill).

- **Alert:** none (a runbook for a situation). It is reached from the alerts `SummaryQualityBudgetBurn` and `SummarizerGuardrailSpike`, from the monthly review of quality and Bedrock spend, or from a reader's report.
- **Severity:** warning
- **Components:** the post-summarizer (namespace `post-summarizer`), the LiteLLM gateway (namespace `llm-gateway`, `platform/llm-gateway/` in `russetleaf-gitops`), the re-summarize Job (step 2.4), WordPress's summary meta (keys proposed as `_rl_summary`, `_rl_summary_model` and `_rl_summary_prompt_version`, **PENDING** the operator under the [step 2.3 spec](../specs/phase-2/2.3-summarizer-code.md#decisions)'s decisions 1 and 2)
- **Related decisions:** [ADR 1016](../phase-1-russetleaf-dev/adr/1016-rollback-strategy.md) (rollback strategy), [ADR 2001](../phase-2-ai-mlops/adr/2001-mlops-lifecycle.md) (the MLOps lifecycle), [ADR 2002](../phase-2-ai-mlops/adr/2002-summary-pipeline-architecture.md) (the summary pipeline)

## Summary

Summaries got worse, or cost more, after a change of the prompt version or of the model that answers. There are two levers, both Git changes in `russetleaf-gitops` that Argo CD applies ([Phase 2 design](../phase-2-ai-mlops/design.md#rollback)):

- **A model or routing change:** revert the routing weights in `platform/llm-gateway/` (Fix 1).
- **A prompt change:** set the summarizer's values back to the earlier prompt version (Fix 2).

Either way, the summaries already saved with the bad version stay until they are rewritten, so the re-summarize Job queues each affected post again (Fix 3).

## Symptoms

- `SummaryQualityBudgetBurn` in `#rl-mlops`: judged summaries are acceptable less often than the quality SLO allows. How that SLO is measured is the [step 5.2 spec](../specs/phase-2/5.2-ai-observability-and-operations.md#decisions)'s decision 1, **PENDING** the operator.
- `SummarizerGuardrailSpike` in `#rl-mlops` (step 4.5): more summaries blocked, retried or redacted than usual.
- The LLM dashboard shows a jump in estimated cost per summary, or in fallbacks, at the time of a merge to `platform/llm-gateway/` or a summarizer release.
- A reader or the operator finds a summary that is wrong, too long, holds a URL or repeats instructions.

## Impact

Wrong or poor summaries are shown above posts, labeled as machine-generated with their model and prompt version. Posts and the site itself are unaffected. This is a SEV3 in [`incident-response.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/incident-response.md), and a SEV2 if a summary holds personal data or text from the system prompt.

## Prerequisites

- Bitwarden open and unlocked on the project's account, since the checks and fixes read the items `Google Workspace russetleaf - operator login`, `YubiKeys - PINs` and `rl-onprem-ws01 - RussetLeaf Git signing key` from it.

A browser address with no placeholder is written as a link, to open as it stands. An address that holds a placeholder in angle brackets, such as `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, stays in code, since it opens only once the operator replaces the placeholder with the value noted earlier.

## Checks

**Check 1. The workstation reaches the cluster.** From the workstation:

```bash
nmcli connection up rl-onprem-vpn
ping -c 3 10.10.0.1
kubectl config current-context
```

**Expected:** `Connection successfully activated`; `3 received` from the router, `10.10.0.1`; then `admin@rl-onprem`. If the context differs, stop: the commands below would run against another cluster. Switch with `kubectl config use-context admin@rl-onprem` and run the block again.

**Check 2. What changed, and when.** From the clone of `russetleaf-gitops`:

```bash
git -C ~/GitHub/russetleaf-gitops fetch origin
git -C ~/GitHub/russetleaf-gitops log --oneline --since="14 days ago" origin/main -- platform/llm-gateway/ apps/post-summarizer/
```

**Expected:** a list of the commits that changed the gateway's routing or the summarizer's values, newest first. Note the commit whose time matches the start of the symptoms. If there is none, the cause is not a change in Git (a Bedrock model update, or a change of the posts themselves): go to [Escalation](#escalation).

**Check 3. Which prompt version and model wrote the recent summaries.** The summarizer's spans carry both as attributes (step 5.2). Open Grafana's **Explore** page, [https://monitoring.russetleaf.dev/explore](https://monitoring.russetleaf.dev/explore), which asks, in order, for two sign-ins. First, Cloudflare Access's login page: enter the operator's Workspace address (`<name>@russetleaf.dev`) and select **Send login code**; paste the PIN from the email in that mailbox and select **Sign in** (the PIN expires after 10 minutes). Then Google sign-in through Dex as the operator's Workspace account: its address and password from the Bitwarden item `Google Workspace russetleaf - operator login`, then a touch of a YubiKey (if Firefox asks for the key's PIN, it is in `YubiKeys - PINs`); Google asks for neither while the browser holds a Google session. Choose the Tempo data source, select the **TraceQL** query type, set the time range to **Last 7 days**, and run this TraceQL query:

```text
{ resource.service.name = "post-summarizer" && name = "save summary" } | select(span.prompt_version, span.model)
```

**Expected:** each saved summary with its prompt version and the model that answered. The versions and models after the commit in Check 2 differ from those before it. Write down the earlier version (`<good-version>`) and the bad one (`<bad-version>`), or the earlier and bad model (`<good-model>`, `<bad-model>`).

**Check 4. The evaluation report of the change.** Every routing change cites an evaluation report, and every prompt version has one in MLflow (step 4.4). Open the commit found in Check 2, `https://github.com/russetleaf/russetleaf-gitops/commit/<commit>`; below its commit message, GitHub links the pull request that merged it (`#<n>`): click it, which opens `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, and follow the link to the report in its description. A routing change's report and a prompt version's run are in MLflow, at `https://<mlflow-host>/`, whose hostname is the [step 4.4 spec](../specs/phase-2/4.4-mlflow.md)'s decision 2, **PENDING** the operator ([Gaps closed at the first drill](#gaps-closed-at-the-first-drill)).

**Expected:** the commit page shows `#<n>` below the commit message, and the report shows the bad version passed the evaluation gate. If it did not, record that in the incident thread: the gate let it through, and the postmortem looks at why.

## Likely causes

1. A new prompt version that passed the evaluation set but does worse on real posts.
2. A routing or canary change that sent more traffic to a model that does worse, or costs more, than expected.
3. A Bedrock model's behavior changed under the same identifier, or a fallback to llama.cpp carried more traffic than usual (check the fallback panel).

## Fixes

Every fix is a production change in `russetleaf-gitops`: it changes files outside `docs/` that are not Markdown, so `russetleaf-gitops`' `.github/merge-gate-paths.txt` matches it, and the required check `merge-gate` (listed as `merge-gate / merge-gate` in this repository) passes only as the [agent merge gate spec](../specs/phase-1/agent-merge-gate.md#decisions) sets (decision 6, answered A). The operator keeps no `gh` sign-in, so each pull request is opened, approved and merged on [https://github.com](https://github.com) in the browser, signed in as the operator's personal GitHub account with its security key (decision 11, answered D). Each branch name follows the [naming standard](../standards/naming.md)'s `<step>-<short description>`. A pull request made as an emergency change carries the `emergency` label ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)); if the same cause has already led to an earlier incident or failed change, open an issue with the `problem` label in `russetleaf-gitops` linking them.

> [!WARNING]
> **The operator opens pull requests only from branches outside `agent/`.** A pull request from an `agent/` branch is treated as an agent's change even when the operator opens it, and `merge-gate` then waits for the operator's approval of its head commit, which the operator cannot give: GitHub does not let the author of a pull request approve it. A revert that an agent prepared on an `agent/` branch is opened by that agent, and the operator approves it (step 5 of each fix).

> [!NOTE]
> **The signing key can be listed while it is still locked.** The desktop's SSH agent may list the signing key in `ssh-add -l` before its passphrase has been entered (GNOME: "ssh-add -l and ssh-add -L will always list automatically loaded keys", [the SSH page of GNOME Keyring](https://wiki.gnome.org/Projects/GnomeKeyring/Ssh)). So if a passphrase dialog appears at the first signature (the `revert` or `commit` of each fix), enter the passphrase, copied from the **Password** of the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`; the commit then completes. The drill checks this ([Gaps closed at the first drill](#gaps-closed-at-the-first-drill)).

**Fix 1. Revert the routing change.** **Risk:** low. **Reversible:** yes. **Git change.** `<commit>` is the commit found in Check 2.

1. **Check the clone** (read-only):

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short
    ssh-add -l
    ```

    **Expected:** the name of the branch checked out (often `main`), then no output from `status --short`; then the SSH agent's keys, among them a line ending `<hostname> russetleaf git signing (ED25519)`, the commit-signing key ([workstation YubiKey setup guide](../phase-1-russetleaf-dev/setup/workstation-yubikey.md), Part 1, step 5). If `status --short` lists any file, stop: the clone holds uncommitted work, which the next block's `switch` would carry onto the revert branch or refuse over. Commit that work on its own branch, or bring it to whoever left it, and run this block again. If no line names `russetleaf git signing` (or the agent prints `The agent has no identities.`), the signing key is locked: unlock it, in a block of its own, with

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    which asks `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`: the passphrase, copied from the **Password** of the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`. **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`.

2. **Make and push the revert branch.** The prompts, in order: the pull asks for a touch of `yubikey-primary`, the security key that holds the SSH key (no PIN), unless a connection opened in the last 10 minutes is reused; `revert` makes a commit, which Git signs (`commit.gpgsign = true`) through the SSH agent with the signing key unlocked in step 1, with no prompt (or a passphrase dialog, as the note above Fix 1 says); the push reuses the pull's connection, so it asks for another touch of `yubikey-primary` only if that connection has closed:

    ```bash
    git -C ~/GitHub/russetleaf-gitops switch main
    git -C ~/GitHub/russetleaf-gitops pull --ff-only
    git -C ~/GitHub/russetleaf-gitops switch -c p2-5.2-revert-llm-routing
    git -C ~/GitHub/russetleaf-gitops revert --no-edit <commit>
    git -C ~/GitHub/russetleaf-gitops push -u origin p2-5.2-revert-llm-routing
    ```

    **Expected:** `Switched to branch 'main'`; the pull's list of updated files, or `Already up to date.`; `Switched to a new branch 'p2-5.2-revert-llm-routing'`; a line `[p2-5.2-revert-llm-routing <hash>] Revert "<subject of commit>"`; then the push's output, for example:

    ```text
    remote: Create a pull request for 'p2-5.2-revert-llm-routing' on GitHub by visiting:
    remote:      https://github.com/russetleaf/russetleaf-gitops/pull/new/p2-5.2-revert-llm-routing
     * [new branch]      p2-5.2-revert-llm-routing -> p2-5.2-revert-llm-routing
    branch 'p2-5.2-revert-llm-routing' set up to track 'origin/p2-5.2-revert-llm-routing'.
    ```

    If `revert` stops with a conflict, a later commit changed the same lines: run `git -C ~/GitHub/russetleaf-gitops revert --abort` and go to [Escalation](#escalation).

3. **Open the pull request:** open [https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-revert-llm-routing](https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-revert-llm-routing), signed in as the operator's personal GitHub account. **Expected:** the compare page, with **base:** `main` and **compare:** `p2-5.2-revert-llm-routing`, and a diff that holds only the revert of `<commit>`: the lines `<commit>` added shown as removed and those it removed shown as added, in files under `platform/llm-gateway/` only. If the diff holds anything else, stop: the branch is more than the revert. Click **Create pull request**; type the title `Revert <commit>: <what the routing change did>`; in the description, which the template fills, fill in **Summary** and **Links**, and in **Change** all seven fields:
    - **Type:** `emergency`, followed by the incident thread's link (`normal` only when no incident is open).
    - **Risk:** `low`: it restores the routing that ran before `<commit>`, and changes no security control.
    - **Impact:** summaries are answered by the earlier model again; if the revert is wrong, summaries stay poor or fall back to llama.cpp; posts, security and privacy are unaffected.
    - **Tested:** the required checks.
    - **Rollback:** revert this pull request's merge commit the same way, in about 15 minutes.
    - **Window:** `when merged`.
    - **Verified:** left for the comment added after the merge (step 6).

    Under **Checklist**, tick each item by changing its `- [ ]` to `- [x]`, or leave it empty with the reason on the line under it:
    - **Docs updated, or not needed:** tick; a revert to the routing that ran before needs no change to the documents (a runbook gap the incident finds goes in its postmortem).
    - **Decisions recorded:** tick; the revert makes no decision, and the incident thread records it.
    - **Deferred work recorded:** tick; none.
    - **Checks pass locally:** leave empty, and write under it `Not run: a revert of a merged commit made during an incident; the required checks run on this pull request.`

    For an emergency change, in the right sidebar, click **Labels**, then click `emergency`, and click outside the list to close it. Click **Create pull request**. **Expected:** the pull request's page opens at `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with its checks starting at the bottom and, for an emergency change, the label `emergency` in the sidebar. Note `<n>`.

4. **Wait for the checks:** on `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, scroll down to the list of checks. **Expected:** within about five minutes every check is listed, then each shows a green check, `merge-gate / merge-gate` among them: the check passes the operator's own pull request from a branch outside `agent/` by itself (decision 8, answered A), and GitHub does not let an author approve their own pull request, so no approval is given; skip step 5 and go on to step 6.
    - **If the `merge-gate / merge-gate` row fails:** decision 8 applies only once `russetleaf-gitops`' `merge-gate` workflow runs the check with `--operator-prs pass`; until then the check fails the operator's own pull requests, as it does for any pull request from a branch starting with `agent/`. If the pull request does not show as blocked, the ruleset `merge-gate` is not yet applied in `russetleaf-gitops`, so the failed row does not hold the merge: go on to step 6. If it shows as blocked, follow the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#if-something-goes-wrong)'s "If something goes wrong", which in an emergency disables the ruleset: open [https://github.com/russetleaf/russetleaf-gitops](https://github.com/russetleaf/russetleaf-gitops); under the repository name, click **Settings**; in the left sidebar, under **Code, planning, and automation**, click **Rules**, then **Rulesets** (follow the screen); on the **Rulesets** page, click `merge-gate`; set the ruleset's status to **Disabled**; at the bottom of the page, click **Save changes**. **Expected:** the **Rulesets** page lists `merge-gate` with its status icon no longer the green icon of an active ruleset (its hover text gives the status as disabled), and the pull request no longer shows as blocked; go on to step 6. After the merge, set the status back to **Active** the same way (the **Active** label is an on-screen check). **Expected:** the status of `merge-gate` is a green icon whose hover text gives it as active. Record both changes in the incident thread; the drift check reports the ruleset until it is active again.
    - **If any other required check fails:** do not merge, and do not disable a ruleset to get past it. Click the pull request's **Checks** tab, click the failed check, and read its log. If the revert caused it, fix the branch with a new commit and push it with `git -C ~/GitHub/russetleaf-gitops push`, which runs the checks again; if the same check also fails on `main`, go to [Escalation](#escalation).

5. **Approve the head commit, only when an agent opened the pull request:** if an agent prepared the revert on an `agent/` branch and opened its pull request in place of steps 1 to 3, the `merge-gate / merge-gate` row fails until the operator approves the head commit (decision 7, answered A). Open `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with `<n>` the number the agent reported; click the **Files changed** tab (the screen may label it **Files**) and read the diff, which holds only the revert of `<commit>`; click the **Submit review** button (GitHub's [changelog of 2025-08-21](https://github.blog/changelog/2025-08-21-pull-request-files-changed-public-preview-experience-august-21-updates/); the docs page still names **Review changes**); in the review submission panel that opens below it, leave the comment empty or type one, select **Approve**, and click **Submit review** in the panel. If the page shows **Review changes** instead (the classic page, which GitHub still lets users opt back to), click **Review changes**, select **Approve**, and click **Submit review**. GitHub's [reviewing proposed changes in a pull request](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/reviewing-proposed-changes-in-a-pull-request) still names a **Review changes** menu that the screen no longer shows (confirmed on the screen on 2026-12-30). **Expected:** within a few minutes the `merge-gate-rerun / merge-gate-rerun` row passes, the `merge-gate / merge-gate` row passes on its re-run, and the pull request no longer shows as blocked. A push to the branch after the approval needs a new approval of the new head commit.
    - **If the pull request still shows as blocked with a failed `merge-gate / merge-gate` row,** re-run that run, as the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#checks)'s step 3 sets out ([re-running workflows and jobs](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/re-running-workflows-and-jobs)): open [https://github.com/russetleaf/russetleaf-gitops/actions](https://github.com/russetleaf/russetleaf-gitops/actions); in the left sidebar, click the workflow `merge-gate`; from the list of workflow runs, click the name of the failed run for this pull request; in the upper-right corner of the workflow, select the **Re-run jobs** drop-down menu and click **Re-run failed jobs**; in the dialog that opens, leave **Enable debug logging** unselected; click **Re-run jobs**; wait for the run to finish. A shortcut that GitHub's page does not document: the failed row's **Details** link on the pull request's page opens the same run. **Expected:** the re-run passes, and the pull request no longer shows as blocked. A run can be re-run only up to 30 days after its first run, and checks the same commit, so after a new push the operator approves the new head commit again.
    - **If GitHub refuses the re-run because the run has been re-run 50 times** (GitHub's limit), ask the agent that opened the pull request, giving its number, to push a new, empty, signed commit to its branch, made on that branch with `git commit --allow-empty -S -m "Merge gate: new head commit, the old one past its 50 re-runs"`, so the change under review stays the same. **Expected:** the agent reports the new commit, and a new `merge-gate / merge-gate` run is listed for it, failing. Approve the new head commit as above. **Expected:** the `merge-gate-rerun / merge-gate-rerun` row passes, the new commit's `merge-gate / merge-gate` row passes on its re-run, and the pull request no longer shows as blocked.

    The operator still merges it in step 6: an agent never merges a production change (`AGENTS.md`).

6. **Merge `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`,** once every check on it shows a green check and it no longer shows as blocked ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)): scroll down to the bottom of the pull request; click the merge drop-down, select **Squash and merge**, and click **Squash and merge**; in the commit message box, accept the default message; if the operator is the pull request's author and the account has more than one verified email address, click the email address drop-down menu (for a squash merge GitHub shows it only to the pull request's author, so for an agent's pull request it does not appear) and select the address to use as the Git author email address; click **Confirm squash and merge**. **Expected:** the pull request shows **Merged**, with the merge commit's short hash. Optionally, click **Delete branch** to delete `p2-5.2-revert-llm-routing` (an agent's `agent/` branch is the operator's to delete).

**After the merge, check Argo CD and the gateway** (read-only):

```bash
kubectl -n argocd get application llm-gateway -o jsonpath='{.status.sync.status} {.status.health.status} {.status.sync.revision}{"\n"}'
kubectl -n llm-gateway rollout status deployment/litellm --timeout=180s
kubectl -n llm-gateway get pods -l app.kubernetes.io/name=litellm
```

**Expected:** within a few minutes of the merge, the Application line reads, for example, `Synced Healthy 9f3c2a1e…`, with the revision starting with the merge commit's short hash from step 6 (if it shows the commit before the merge, wait a minute and run the block again); `deployment "litellm" successfully rolled out`; and the pods, for example:

```text
NAME                       READY   STATUS    RESTARTS   AGE
litellm-6d9f7c8b5d-x2k4p   1/1     Running   0          2m
```

with every pod's **AGE** younger than the merge. `rollout status` alone also succeeds when nothing restarted, so the pods' age is the check that the earlier configuration was loaded. Then add a comment on the pull request, as its **Verified** field asks, naming what showed the change worked (the Application at the merge commit, the pods' age, and the Check 3 query showing `<good-model>` on new summaries).

A revert that changes only the gateway's configuration restarts the gateway only when the Deployment's pod template changes with it. In the step 2.2 build (`russetleaf-gitops` [#116](https://github.com/russetleaf/russetleaf-gitops/pull/116)), the ConfigMap `litellm-config` comes from the Kustomize `configMapGenerator`, whose content-hash suffix renames it on every change, so the revert rolls the Deployment. If the build moves to a Helm chart without a checksum annotation on the pod template, or turns the suffix off, a ConfigMap-only revert leaves the running pods on the bad configuration; when the pods are older than the merge, restart them:

```bash
kubectl -n llm-gateway rollout restart deployment/litellm
kubectl -n llm-gateway rollout status deployment/litellm --timeout=180s
```

**Expected:** `deployment.apps/litellm restarted`, then `deployment "litellm" successfully rolled out`, with every pod younger than the merge.

**Fix 2. Set the prompt version back.** **Risk:** low. **Reversible:** yes. **Git change.** `<prompt-commit>` is the commit found in Check 2 that changed the prompt version in the summarizer's values (under `apps/post-summarizer/`).

1. **Check the clone** (read-only):

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short
    ssh-add -l
    ```

    **Expected:** the name of the branch checked out, then no output from `status --short`; then the SSH agent's keys, among them a line ending `<hostname> russetleaf git signing (ED25519)`, the commit-signing key. If `status --short` lists any file, stop: the clone holds uncommitted work, which the next block's `switch` would carry onto the revert branch or refuse over. Commit that work on its own branch, or bring it to whoever left it, and run this block again. If no line names `russetleaf git signing` (or the agent prints `The agent has no identities.`), the signing key is locked: unlock it, in a block of its own, with

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    which asks `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`: the passphrase, copied from the **Password** of the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`. **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`.

2. **Make and push the revert branch.** The prompts, in order: the pull asks for a touch of `yubikey-primary`, the security key that holds the SSH key (no PIN), unless a connection opened in the last 10 minutes is reused; `revert` makes a commit, which Git signs (`commit.gpgsign = true`) through the SSH agent with the signing key unlocked in step 1, with no prompt (or a passphrase dialog, as the note above Fix 1 says); the push reuses the pull's connection, so it asks for another touch of `yubikey-primary` only if that connection has closed:

    ```bash
    git -C ~/GitHub/russetleaf-gitops switch main
    git -C ~/GitHub/russetleaf-gitops pull --ff-only
    git -C ~/GitHub/russetleaf-gitops switch -c p2-5.2-revert-prompt-version
    git -C ~/GitHub/russetleaf-gitops revert --no-edit <prompt-commit>
    git -C ~/GitHub/russetleaf-gitops push -u origin p2-5.2-revert-prompt-version
    ```

    **Expected:** `Switched to branch 'main'`; the pull's list of updated files, or `Already up to date.`; `Switched to a new branch 'p2-5.2-revert-prompt-version'`; a line `[p2-5.2-revert-prompt-version <hash>] Revert "<subject of prompt-commit>"`; then the push's output, for example:

    ```text
    remote: Create a pull request for 'p2-5.2-revert-prompt-version' on GitHub by visiting:
    remote:      https://github.com/russetleaf/russetleaf-gitops/pull/new/p2-5.2-revert-prompt-version
     * [new branch]      p2-5.2-revert-prompt-version -> p2-5.2-revert-prompt-version
    branch 'p2-5.2-revert-prompt-version' set up to track 'origin/p2-5.2-revert-prompt-version'.
    ```

    If `revert` stops with a conflict, run `git -C ~/GitHub/russetleaf-gitops revert --abort` and go to [Escalation](#escalation).

3. **Open the pull request:** open [https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-revert-prompt-version](https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-revert-prompt-version), signed in as the operator's personal GitHub account. **Expected:** the compare page, with **base:** `main` and **compare:** `p2-5.2-revert-prompt-version`, and a diff that holds only the revert of `<prompt-commit>`: the prompt version changed from `<bad-version>` back to `<good-version>` in the summarizer's values under `apps/post-summarizer/`, and nothing else. If the diff holds anything else, stop. Click **Create pull request**; type the title `Revert <prompt-commit>: prompt version back to <good-version>`; in the description, fill in **Summary** and **Links**, and in **Change** all seven fields:
    - **Type:** `emergency`, followed by the incident thread's link (`normal` only when no incident is open).
    - **Risk:** `low`: it restores the prompt version that ran before `<prompt-commit>`, and changes no security control.
    - **Impact:** new summaries are written with `<good-version>` again; if the revert is wrong, summaries stay poor; posts, security and privacy are unaffected.
    - **Tested:** the required checks.
    - **Rollback:** revert this pull request's merge commit the same way, in about 15 minutes.
    - **Window:** `when merged`.
    - **Verified:** left for the comment added after the merge (step 6).

    Under **Checklist**, tick each item by changing its `- [ ]` to `- [x]`, or leave it empty with the reason on the line under it:
    - **Docs updated, or not needed:** tick; a revert to the prompt version that ran before needs no change to the documents (a runbook gap the incident finds goes in its postmortem).
    - **Decisions recorded:** tick; the revert makes no decision, and the incident thread records it.
    - **Deferred work recorded:** tick; none.
    - **Checks pass locally:** leave empty, and write under it `Not run: a revert of a merged commit made during an incident; the required checks run on this pull request.`

    For an emergency change, in the right sidebar, click **Labels**, then click `emergency`, and click outside the list to close it. Click **Create pull request**. **Expected:** the pull request's page opens at `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with its checks starting at the bottom. Note `<n>`.

4. **Wait for the checks:** on `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, scroll down to the list of checks. **Expected:** within about five minutes every check is listed, then each shows a green check, `merge-gate / merge-gate` among them, since the check passes the operator's own pull request from a branch outside `agent/` (decision 8, answered A); skip step 5 and go on to step 6.
    - **If the `merge-gate / merge-gate` row fails:** decision 8 applies only once `russetleaf-gitops`' `merge-gate` workflow runs the check with `--operator-prs pass`. If the pull request does not show as blocked, the ruleset `merge-gate` is not yet applied in `russetleaf-gitops`: go on to step 6. If it shows as blocked, follow the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#if-something-goes-wrong)'s "If something goes wrong": open [https://github.com/russetleaf/russetleaf-gitops](https://github.com/russetleaf/russetleaf-gitops); under the repository name, click **Settings**; in the left sidebar, under **Code, planning, and automation**, click **Rules**, then **Rulesets** (follow the screen); click `merge-gate`; set the ruleset's status to **Disabled**; at the bottom of the page, click **Save changes**. **Expected:** the **Rulesets** page shows `merge-gate`'s status icon no longer green (its hover text gives it as disabled), and the pull request no longer shows as blocked; go on to step 6. After the merge, set the status back to **Active** the same way (an on-screen label). **Expected:** the status icon of `merge-gate` is green, its hover text giving it as active. Record both changes in the incident thread.
    - **If any other required check fails:** do not merge, and do not disable a ruleset to get past it. Click the pull request's **Checks** tab, click the failed check, and read its log. If the revert caused it, fix the branch with a new commit and push it with `git -C ~/GitHub/russetleaf-gitops push`; if the same check also fails on `main`, go to [Escalation](#escalation).

5. **Approve the head commit, only when an agent opened the pull request** in place of steps 1 to 3, from an `agent/` branch (decision 7, answered A): open `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with `<n>` the number the agent reported; click the **Files changed** tab (the screen may label it **Files**) and read the diff, which holds only the revert of `<prompt-commit>`; click the **Submit review** button (GitHub's [changelog of 2025-08-21](https://github.blog/changelog/2025-08-21-pull-request-files-changed-public-preview-experience-august-21-updates/); the docs page still names **Review changes**); in the review submission panel that opens below it, leave the comment empty or type one, select **Approve**, and click **Submit review** in the panel. If the page shows **Review changes** instead (the classic page, which GitHub still lets users opt back to), click **Review changes**, select **Approve**, and click **Submit review**. **Expected:** within a few minutes the `merge-gate-rerun / merge-gate-rerun` row passes, the `merge-gate / merge-gate` row passes on its re-run, and the pull request no longer shows as blocked. A push after the approval needs a new approval of the new head commit.
    - **If it still shows as blocked with a failed `merge-gate / merge-gate` row,** re-run that run ([re-running workflows and jobs](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/re-running-workflows-and-jobs)): open [https://github.com/russetleaf/russetleaf-gitops/actions](https://github.com/russetleaf/russetleaf-gitops/actions); in the left sidebar, click the workflow `merge-gate`; click the name of the failed run for this pull request; in the upper-right corner, select the **Re-run jobs** drop-down menu and click **Re-run failed jobs**; in the dialog, leave **Enable debug logging** unselected; click **Re-run jobs**; wait for the run to finish. The failed row's **Details** link on the pull request's page is an undocumented shortcut to the same run. **Expected:** the re-run passes, and the pull request no longer shows as blocked. A run can be re-run only up to 30 days after its first run, on the same commit.
    - **If GitHub refuses the re-run after 50 re-runs,** ask the agent that opened the pull request to push a new, empty, signed commit to its branch with `git commit --allow-empty -S -m "Merge gate: new head commit, the old one past its 50 re-runs"`. **Expected:** the agent reports the new commit, and a new, failing `merge-gate / merge-gate` run is listed. Approve the new head commit as above. **Expected:** both merge-gate rows pass, and the pull request no longer shows as blocked.

6. **Merge `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`,** once every check on it shows a green check and it no longer shows as blocked ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)): scroll down to the bottom of the pull request; click the merge drop-down, select **Squash and merge**, and click **Squash and merge**; in the commit message box, accept the default message; if the operator is the pull request's author and the account has more than one verified email address, click the email address drop-down menu (shown only to the pull request's author) and select the address to use as the Git author email address; click **Confirm squash and merge**. **Expected:** the pull request shows **Merged**, with the merge commit's short hash. Optionally, click **Delete branch** to delete `p2-5.2-revert-prompt-version`.

**After the merge, check Argo CD and the summarizer** (read-only):

```bash
kubectl -n argocd get application post-summarizer -o jsonpath='{.status.sync.status} {.status.health.status} {.status.sync.revision}{"\n"}'
kubectl -n post-summarizer rollout status deployment/post-summarizer --timeout=180s
```

**Expected:** within a few minutes of the merge, the Application line reads, for example, `Synced Healthy 4b7e19d0…`, with the revision starting with the merge commit's short hash from step 6; then `deployment "post-summarizer" successfully rolled out`. KEDA may scale the summarizer to zero when the queue is empty; the rollout then completes with no pods, and the next message starts one with the earlier version. Then add the **Verified** comment on the pull request, naming the Application at the merge commit and the Check 3 query showing `<good-version>` on new summaries.

**Fix 3. Re-summarize the affected posts.** **Risk:** low: each post is summarized again with the restored version, and the earlier summary is replaced only when the new one passes the guardrails. **Reversible:** yes, by running it again. **Git change.** The change sets the re-summarize Job's value in the summarizer's values to the bad version, which renders the chart's Job template (step 2.4):

```yaml
resummarize:
  promptVersion: <bad-version>
```

or, for a model, `model: <bad-model>` in place of `promptVersion`. A prompt version is the `version` field of a file in `prompts/` of `russetleaf-llm-summarizer` (the first is `summary-v1`), and a model is the name the gateway returned, as Check 3 shows them.

The Job runs the re-summarize command of step 2.4 (`src/russetleaf_llm_summarizer/requeue.py`, drafted in [`russetleaf-llm-summarizer` pull request #17](https://github.com/russetleaf/russetleaf-llm-summarizer/pull/17), not yet merged):

```text
python -m russetleaf_llm_summarizer.requeue --prompt-version <bad-version>
```

or `--model <bad-model>` in its place. The command:

- reads every published post's summary meta through WordPress's REST API (`GET /wp-json/wp/v2/posts?status=publish&_fields=id,meta._rl_summary_model,meta._rl_summary_prompt_version`, 100 posts a page) as the summarizer's WordPress user, with its application password; the nested `_fields` ask for the two keys only, so WordPress never sends a post's text or a summary's text;
- picks the posts whose stored prompt version (`_rl_summary_prompt_version`) or model (`_rl_summary_model`) is exactly the one given (**PENDING**, as under the components above), so `summary-v1` does not match `summary-v10`;
- sends `{"post_id": <id>}` for each to the summary queue, ten to a call, with the key of the sender `rl-onprem-post-requeue` (step 1.2's decision 7, **PENDING**); the summarizer then rewrites each summary as for a new post;
- logs `<n> published posts have a summary with prompt version '<bad-version>'` (or `model '<bad-model>'`), then `queued <n> posts for a new summary`, and exits 0; it exits 1, with an `ERROR` line naming the cause, when WordPress refuses the user, a credential file is missing or SQS refuses a message, and 2 on bad arguments.

Its settings come from the Job's environment: `WORDPRESS_URL` (WordPress's in-cluster URL), `WORDPRESS_USER` (default `rl-summarizer`), `SUMMARY_QUEUE_URL`, `AWS_REGION` (default `us-east-1`), and the files mounted from the Job's Secrets, `WORDPRESS_APPLICATION_PASSWORD_FILE`, `REQUEUE_ACCESS_KEY_ID_FILE` and `REQUEUE_SECRET_ACCESS_KEY_FILE`; credentials are read only from those files. With `--dry-run` it lists the matching post IDs, one per line, and sends nothing.

`<values-file>` below is the summarizer's values file in `russetleaf-gitops`. It is not known yet: on 2026-12-31 no file on `main` in `russetleaf-gitops` named the summarizer, and step 2.4's build writes it ([Gaps closed at the first drill](#gaps-closed-at-the-first-drill)); until then this fix cannot be run as written.

1. **Check the clone** (read-only):

    ```bash
    git -C ~/GitHub/russetleaf-gitops branch --show-current
    git -C ~/GitHub/russetleaf-gitops status --short
    ssh-add -l
    ```

    **Expected:** the name of the branch checked out, then no output from `status --short`; then the SSH agent's keys, among them a line ending `<hostname> russetleaf git signing (ED25519)`, the commit-signing key. If `status --short` lists any file, stop: commit that work on its own branch, or bring it to whoever left it, and run this block again. If no line names `russetleaf git signing` (or the agent prints `The agent has no identities.`), the signing key is locked: unlock it, in a block of its own, with

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    which asks `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`: the passphrase, copied from the **Password** of the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`. **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`.

2. **Make the branch.** The pull asks for a touch of `yubikey-primary`, the security key that holds the SSH key (no PIN), unless a connection opened in the last 10 minutes is reused:

    ```bash
    git -C ~/GitHub/russetleaf-gitops switch main
    git -C ~/GitHub/russetleaf-gitops pull --ff-only
    git -C ~/GitHub/russetleaf-gitops switch -c p2-5.2-resummarize-posts
    ```

    **Expected:** `Switched to branch 'main'`; the pull's list of updated files, or `Already up to date.`; `Switched to a new branch 'p2-5.2-resummarize-posts'`.

3. **Set the value:**

    ```bash
    vim ~/GitHub/russetleaf-gitops/<values-file>
    ```

    Add the `resummarize` block shown above at the top level of the file, with `<bad-version>` from Check 3 (or `model: <bad-model>` in place of `promptVersion`), and save with `:wq`. **Expected:** vim closes with no error.

4. **Commit and push.** The prompts, in order: the commit is signed through the SSH agent with the signing key unlocked in step 1, with no prompt (or a passphrase dialog, as the note above Fix 1 says); the push asks for a touch of `yubikey-primary`, the security key that holds the SSH key (no PIN), unless the connection of step 2 is still open (it is reused for 10 minutes):

    ```bash
    git -C ~/GitHub/russetleaf-gitops diff
    git -C ~/GitHub/russetleaf-gitops add <values-file>
    git -C ~/GitHub/russetleaf-gitops commit -S -m "Re-summarize the posts written with <bad-version>"
    git -C ~/GitHub/russetleaf-gitops push -u origin p2-5.2-resummarize-posts
    ```

    **Expected:** the diff adds only the `resummarize` block; a line `[p2-5.2-resummarize-posts <hash>] Re-summarize the posts written with <bad-version>` with `1 file changed`; then the push's output, for example:

    ```text
    remote: Create a pull request for 'p2-5.2-resummarize-posts' on GitHub by visiting:
    remote:      https://github.com/russetleaf/russetleaf-gitops/pull/new/p2-5.2-resummarize-posts
     * [new branch]      p2-5.2-resummarize-posts -> p2-5.2-resummarize-posts
    branch 'p2-5.2-resummarize-posts' set up to track 'origin/p2-5.2-resummarize-posts'.
    ```

5. **Open the pull request:** open [https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-resummarize-posts](https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-resummarize-posts), signed in as the operator's personal GitHub account. **Expected:** the compare page, with **base:** `main` and **compare:** `p2-5.2-resummarize-posts`, and a diff that adds only the `resummarize` block to `<values-file>`. If the diff holds anything else, stop. Click **Create pull request**; type the title `Re-summarize the posts written with <bad-version>`; in the description, fill in **Summary** and **Links**, and in **Change** all seven fields:
    - **Type:** `emergency`, followed by the incident thread's link (`normal` only when no incident is open).
    - **Risk:** `low`: each post is summarized again with the restored version, and a summary is replaced only when the new one passes the guardrails.
    - **Impact:** a burst of summarizer work and Bedrock spend for the affected posts; posts, security and privacy are unaffected.
    - **Tested:** the required checks.
    - **Rollback:** run it again; the Job is removed by the follow-up pull request (step 9).
    - **Window:** `when merged`.
    - **Verified:** left for the comment added after the Job completes (step 8).

    Under **Checklist**, tick each item by changing its `- [ ]` to `- [x]`, or leave it empty with the reason on the line under it:
    - **Docs updated, or not needed:** tick; setting the Job's value is a step of this runbook and changes no document.
    - **Decisions recorded:** tick; none made, and the incident thread records the run.
    - **Deferred work recorded:** tick; the follow-up that removes the value is step 9 of this runbook, not deferred work.
    - **Checks pass locally:** leave empty, and write under it `Not run: a one-value change made during an incident; the required checks run on this pull request.`

    For an emergency change, in the right sidebar, click **Labels**, then click `emergency`, and click outside the list to close it. Click **Create pull request**. **Expected:** the pull request's page opens at `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with its checks starting at the bottom. Note `<n>`.

6. **Wait for the checks:** on `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, scroll down to the list of checks. **Expected:** within about five minutes every check is listed, then each shows a green check, `merge-gate / merge-gate` among them, since the check passes the operator's own pull request from a branch outside `agent/` (decision 8, answered A); go on to step 7.
    - **If the `merge-gate / merge-gate` row fails:** decision 8 applies only once `russetleaf-gitops`' `merge-gate` workflow runs the check with `--operator-prs pass`. If the pull request does not show as blocked, the ruleset `merge-gate` is not yet applied: go on to step 7. If it shows as blocked, follow the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#if-something-goes-wrong)'s "If something goes wrong": open [https://github.com/russetleaf/russetleaf-gitops](https://github.com/russetleaf/russetleaf-gitops); under the repository name, click **Settings**; in the left sidebar, under **Code, planning, and automation**, click **Rules**, then **Rulesets** (follow the screen); click `merge-gate`; set the ruleset's status to **Disabled**; at the bottom of the page, click **Save changes**. **Expected:** `merge-gate`'s status icon is no longer green (its hover text gives it as disabled), and the pull request no longer shows as blocked. After the merge, set the status back to **Active** the same way (an on-screen label). **Expected:** the status icon is green, its hover text giving it as active. Record both changes in the incident thread.
    - **If any other required check fails:** do not merge, and do not disable a ruleset to get past it. Click the pull request's **Checks** tab, click the failed check, and read its log; fix the branch with a new commit and push it with `git -C ~/GitHub/russetleaf-gitops push`, or, if the same check fails on `main`, go to [Escalation](#escalation).
    - **If an agent opened the pull request** from an `agent/` branch in place of steps 1 to 5, approve its head commit (decision 7, answered A): open `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with `<n>` the number the agent reported; click the **Files changed** tab (the screen may label it **Files**) and read the diff, which adds only the `resummarize` block; click the **Submit review** button (GitHub's [changelog of 2025-08-21](https://github.blog/changelog/2025-08-21-pull-request-files-changed-public-preview-experience-august-21-updates/); the docs page still names **Review changes**); in the review submission panel that opens below it, leave the comment empty or type one, select **Approve**, and click **Submit review** in the panel. If the page shows **Review changes** instead (the classic page, which GitHub still lets users opt back to), click **Review changes**, select **Approve**, and click **Submit review**. **Expected:** within a few minutes the `merge-gate-rerun / merge-gate-rerun` row passes, the `merge-gate / merge-gate` row passes on its re-run, and the pull request no longer shows as blocked. If it still shows as blocked with a failed `merge-gate / merge-gate` row, re-run it ([re-running workflows and jobs](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/re-running-workflows-and-jobs)): open [https://github.com/russetleaf/russetleaf-gitops/actions](https://github.com/russetleaf/russetleaf-gitops/actions); in the left sidebar, click the workflow `merge-gate`; click the name of the failed run for this pull request; in the upper-right corner, select the **Re-run jobs** drop-down menu and click **Re-run failed jobs**; in the dialog, leave **Enable debug logging** unselected; click **Re-run jobs**; wait for the run to finish (the failed row's **Details** link is an undocumented shortcut to the same run). **Expected:** the re-run passes. A run can be re-run only up to 30 days after its first run, at most 50 times, on the same commit; past 50, ask the agent to push a new, empty, signed commit (`git commit --allow-empty -S -m "Merge gate: new head commit, the old one past its 50 re-runs"`) and approve the new head commit as above. **Expected:** both merge-gate rows pass.

7. **Count the affected posts, then merge.** First, count every published post whose stored summary has the bad version (read-only, against the cluster of Check 1). The count is taken before the merge, since each post drops out of it once its new summary is saved; it covers all of them, not only Check 3's last 7 days:

    ```bash
    kubectl config current-context
    kubectl -n wordpress exec deploy/wordpress -c wordpress -- wp post list --post_type=post --post_status=publish --meta_key=_rl_summary_prompt_version --meta_value=<bad-version> --format=count
    ```

    For a model, use `--meta_key=_rl_summary_model --meta_value=<bad-model>` in place of the two prompt-version options. **Expected:** `admin@rl-onprem`, then one number, for example `12`: note it as `<affected-count>`. If the context differs, stop and switch as in Check 1. The meta keys are **PENDING**, as under the components above.

    Then merge `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, once every check on it shows a green check and it no longer shows as blocked ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)): scroll down to the bottom of the pull request; click the merge drop-down, select **Squash and merge**, and click **Squash and merge**; in the commit message box, accept the default message; if the operator is the pull request's author and the account has more than one verified email address, click the email address drop-down menu (shown only to the pull request's author) and select the address to use as the Git author email address; click **Confirm squash and merge**. **Expected:** the pull request shows **Merged**. Optionally, click **Delete branch** to delete `p2-5.2-resummarize-posts`.

8. **Check the Job** (read-only):

    ```bash
    kubectl -n argocd get application post-summarizer -o jsonpath='{.status.sync.status} {.status.health.status} {.status.sync.revision}{"\n"}'
    kubectl -n post-summarizer wait --for=condition=complete job -l app.kubernetes.io/component=resummarize --timeout=600s
    kubectl -n post-summarizer logs -l app.kubernetes.io/component=resummarize --tail=5
    ```

    **Expected:** the Application line reads, for example, `Synced Healthy 7a1d0c5e…`, with the revision starting with the merge commit's short hash (if it shows the commit before the merge, wait a minute and run the block again); `job.batch/<job name> condition met`, since the command exited 0; then the log, whose last two lines give the number of posts found and the number queued, for example:

    ```text
    INFO __main__: 12 published posts have a summary with prompt version '<bad-version>'
    INFO __main__: queued 12 posts for a new summary
    ```

    (`model '<bad-model>'` in place of the prompt version for a model; the logger is named `__main__` because the Job runs the module with `python -m`), where both numbers equal `<affected-count>` from step 7. With no match, the last line is the count, `INFO __main__: 0 published posts have a summary with prompt version '<bad-version>'`, nothing is queued and the command still exits 0; `<affected-count>` was then `0` too. If `kubectl wait` prints `error: no matching resources found`, Argo CD has not created the Job yet: wait a minute and run the block again. If it times out instead (`error: timed out waiting for the condition`), the Job failed: read its log with `kubectl -n post-summarizer logs job/<job name>`, with `<job name>` the name that `kubectl -n post-summarizer get jobs -l app.kubernetes.io/component=resummarize` lists. Exit code 1 (WordPress refused the user, a credential file is missing or SQS refused a message) ends the log with an `ERROR` line naming the cause (`reading the posts failed: …` or `queueing failed: …`), and exit code 2 (bad arguments, such as an empty `resummarize` value or a missing setting) ends it with a usage line and an `error:` line naming the argument; go to [Escalation](#escalation).

    Then watch the queue drain on the LLM dashboard (step 2.5): open [https://monitoring.russetleaf.dev/dashboards?query=LLM](https://monitoring.russetleaf.dev/dashboards?query=LLM) (the same sign-in as Check 3; the `query` parameter is not in Grafana's documentation; if the list is not filtered, type `LLM` in the search bar of the **Dashboards** page) and click the LLM dashboard. **Expected:** its queue depth panel falls back to 0. Then, on [https://monitoring.russetleaf.dev/explore](https://monitoring.russetleaf.dev/explore), choose the Prometheus data source and run `wordpress_posts_without_summary`. **Expected:** `0`. Run the TraceQL query of Check 3 again over the last hour. **Expected:** only `<good-version>` or `<good-model>` on the new summaries. Run step 7's count block again. **Expected:** `0`. A post whose new summary failed the guardrails keeps its old summary and stays in this count, with its message in the dead-letter queue: record the number in the incident thread and go to [Escalation](#escalation) if it is more than a few. Add the **Verified** comment on the pull request, naming those results.

9. **Remove the value,** so the Job is not rendered again: check the clone, branch, edit, commit and push:

    ```bash
    git -C ~/GitHub/russetleaf-gitops status --short
    ssh-add -l
    ```

    **Expected:** no output from `status --short`, then the SSH agent's keys, among them a line ending `<hostname> russetleaf git signing (ED25519)`. If `status --short` lists any file, stop: commit that work on its own branch, or bring it to whoever left it, and run this block again. If no line names `russetleaf git signing` (or the agent prints `The agent has no identities.`), unlock the signing key, in a block of its own, with

    ```bash
    ssh-add ~/.ssh/id_ed25519_russetleaf_git_signing
    ```

    which asks `Enter passphrase for /home/<user>/.ssh/id_ed25519_russetleaf_git_signing:`: the passphrase, copied from the **Password** of the Bitwarden item `rl-onprem-ws01 - RussetLeaf Git signing key`. **Expected:** `Identity added: /home/<user>/.ssh/id_ed25519_russetleaf_git_signing (<hostname> russetleaf git signing)`. Then make the branch; the pull asks for a touch of `yubikey-primary`, the security key that holds the SSH key (no PIN), unless a connection opened in the last 10 minutes is reused:

    ```bash
    git -C ~/GitHub/russetleaf-gitops switch main
    git -C ~/GitHub/russetleaf-gitops pull --ff-only
    git -C ~/GitHub/russetleaf-gitops switch -c p2-5.2-remove-resummarize
    ```

    **Expected:** `Switched to branch 'main'`; the pull's list of updated files, or `Already up to date.`; `Switched to a new branch 'p2-5.2-remove-resummarize'`. Then:

    ```bash
    vim ~/GitHub/russetleaf-gitops/<values-file>
    ```

    Delete the `resummarize` block and save with `:wq`. **Expected:** vim closes with no error. Then commit and push. The prompts, in order: the commit is signed through the SSH agent with the signing key unlocked above, with no prompt (or a passphrase dialog, as the note above Fix 1 says); the push asks for a touch of `yubikey-primary` (no PIN) unless the pull's connection is still open:

    ```bash
    git -C ~/GitHub/russetleaf-gitops diff
    git -C ~/GitHub/russetleaf-gitops add <values-file>
    git -C ~/GitHub/russetleaf-gitops commit -S -m "Remove the re-summarize Job's value"
    git -C ~/GitHub/russetleaf-gitops push -u origin p2-5.2-remove-resummarize
    ```

    **Expected:** the diff removes only the `resummarize` block; `1 file changed`; the push ends, for example, with `branch 'p2-5.2-remove-resummarize' set up to track 'origin/p2-5.2-remove-resummarize'.` Open [https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-remove-resummarize](https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-remove-resummarize). **Expected:** **base:** `main`, **compare:** `p2-5.2-remove-resummarize`, and a diff that removes only the `resummarize` block. Click **Create pull request**; type the title `Remove the re-summarize Job's value`; fill in **Summary**, **Links** and the seven **Change** fields (**Type:** `normal`; **Risk:** `low`, it removes a Job that has finished; **Impact:** none on posts, summaries, security or privacy; **Tested:** the required checks; **Rollback:** revert the merge commit, in about 15 minutes; **Window:** `when merged`; **Verified:** left for the comment after the merge); under **Checklist**, change each `- [ ]` to `- [x]` for **Docs updated, or not needed** (removing the Job's value changes no document), **Decisions recorded** (none made) and **Deferred work recorded** (none), and leave **Checks pass locally** empty with the line `Not run: removes one value; the required checks run on this pull request.` under it; click **Create pull request**. **Expected:** the page opens at `https://github.com/russetleaf/russetleaf-gitops/pull/<m>`. Wait for its checks: scroll down to the list of checks. **Expected:** within about five minutes every check shows a green check, `merge-gate / merge-gate` among them (decision 8, answered A); go on to the merge below.
    - **If the `merge-gate / merge-gate` row fails:** decision 8 applies only once `russetleaf-gitops`' `merge-gate` workflow runs the check with `--operator-prs pass`. If the pull request does not show as blocked, the ruleset `merge-gate` is not yet applied: go on to the merge below. If it shows as blocked, open [https://github.com/russetleaf/russetleaf-gitops](https://github.com/russetleaf/russetleaf-gitops); under the repository name, click **Settings**; in the left sidebar, under **Code, planning, and automation**, click **Rules**, then **Rulesets** (follow the screen); click `merge-gate`; set the ruleset's status to **Disabled**; at the bottom of the page, click **Save changes** ([agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#if-something-goes-wrong)). **Expected:** `merge-gate`'s status icon is no longer green (its hover text gives it as disabled), and the pull request no longer shows as blocked. After the merge, set the status back to **Active** the same way (an on-screen label). **Expected:** the status icon is green, its hover text giving it as active. Record both changes in the incident thread.
    - **If any other required check fails:** do not merge, and do not disable a ruleset to get past it. Click the pull request's **Checks** tab, click the failed check, and read its log; fix the branch with a new commit and push it with `git -C ~/GitHub/russetleaf-gitops push`, or, if the same check fails on `main`, go to [Escalation](#escalation).

    Merge `https://github.com/russetleaf/russetleaf-gitops/pull/<m>`: at the bottom, click the merge drop-down, select **Squash and merge**, click **Squash and merge**, accept the default message in the commit message box, select the Git author email address in the email drop-down if it is shown (only to the author, with more than one verified address), and click **Confirm squash and merge**. **Expected:** the pull request shows **Merged**; optionally click **Delete branch**. Then add the **Verified** comment once `kubectl -n argocd get application post-summarizer -o jsonpath='{.status.sync.status} {.status.health.status} {.status.sync.revision}{"\n"}'` prints, for example, `Synced Healthy 2c8f4e7b…`, with the revision starting with this merge commit's short hash.

## Drill

In staging, with the [exercise program](../exercises.md)'s procedure, before this runbook is marked **Written**, and then with the Phase 2 drills:

1. Release a deliberately worse prompt version to staging that the output check still lets through, so its summaries are saved: one that asks for each summary in French, kept under 600 characters, as plain text with no URL. The output check of the [step 2.3 spec](../specs/phase-2/2.3-summarizer-code.md#approach) tests only length, markup, URLs and paragraphs, so it saves these summaries, while they miss the English `required_keywords` that the evaluation set's rule-based scorers check (step 4.1), so the online evaluation's rule checks (step 4.6) mark them unacceptable. A prompt the output check blocks (for example, one asking for 400 words) would save no summary at all: each message would be retried once and then go to the dead-letter queue, and Fix 3 would find nothing to queue.
2. Publish three posts in staging and let them be summarized with it. **Expected:** the three summaries show above the posts in French, and Check 3's query shows the bad version on them.
3. Roll it back with Fix 2, then re-summarize with Fix 3. **Expected:** step 7's count of Fix 3 gives `3`, and the Job's log ends `queued 3 posts for a new summary`.

**Expected:** the three posts' summaries are in English again and return to the earlier prompt version (their prompt version in the post meta, `_rl_summary_prompt_version` once the step 2.3 spec's decisions 1 and 2 are answered, is the earlier one), as the [step 5.2 spec](../specs/phase-2/5.2-ai-observability-and-operations.md)'s acceptance criteria ask. Record the date in the runbook index.

## Escalation

- A summary holds personal data or text from the system prompt: declare a SEV2 in `#rl-critical`, remove the summary's meta in WordPress at once, and follow `docs/runbooks/personal-data-breach.md` for the personal data.
- The cause is a Bedrock model's change under the same identifier: route to the other model with a routing change citing its evaluation report, and check AWS's Bedrock model lifecycle page for a notice.
- Neither fix restores quality: open an incident, and hide the summary box (step 1.4's theme box) until a version that passes is found; how the box is hidden comes from step 1.4's build.

## Related

- The LLM dashboard (step 2.5) and the AI SLO dashboard (step 5.2, `rl-ai-slos`).
- `docs/runbooks/rollback-applications.md` (drafted in [pull request #668](https://github.com/russetleaf/russetleaf-docs/pull/668), not yet merged) for the summarizer's own release.
- The [Phase 2 design's rollback](../phase-2-ai-mlops/design.md#rollback) and [updates](../phase-2-ai-mlops/design.md#updates).

## Gaps closed at the first drill

- The summarizer's values file (written here as under `apps/post-summarizer/`, and as `<values-file>` in Fix 3), the `resummarize` value's keys and the Job's labels come from step 2.4's build, not yet written: on 2026-12-31 no file on `main` in `russetleaf-gitops` (at `0fe40a0`) named the summarizer.
- Whether a revert of the gateway's configuration alone restarts the gateway: true while `russetleaf-gitops` #116's `configMapGenerator` keeps its content-hash suffix; Fix 1's pod-age check and `rollout restart` cover a build that loses it (a Helm chart with no checksum annotation on the pod template, or the suffix turned off). The Deployment's name, `litellm`, is #116's.
- The span name `save summary` and the attributes `prompt_version` and `model` come from step 5.2's tracing work.
- The Application names `llm-gateway` and `post-summarizer`, and the Deployment names, are taken from the draft in `russetleaf-gitops` pull request #116 and the step 2.4 spec.
- The summary's meta keys (`_rl_summary`, `_rl_summary_model`, `_rl_summary_prompt_version`) are the [step 2.3 spec](../specs/phase-2/2.3-summarizer-code.md#decisions)'s proposal, **PENDING** the operator under its decisions 1 (the role and the plugin route that saves the keys) and 2 (their names).
- The re-summarize command is `python -m russetleaf_llm_summarizer.requeue`, the module path of the summarizer's package (the name the [step 2.4 spec](../specs/phase-2/2.4-summarizer-chart-and-release.md) gives it), as built in [`russetleaf-llm-summarizer` pull request #17](https://github.com/russetleaf/russetleaf-llm-summarizer/pull/17), not yet merged; its flags, environment variables, log lines and exit codes above are that build's.
- As drafted, the command finds the posts through the `meta` object of WordPress's posts endpoint, which needs step 1.4's plugin to register the three meta keys with `show_in_rest`, publishing them on that endpoint. Whether they are published is **PENDING** the operator (the [step 5.2 spec](../specs/phase-2/5.2-ai-observability-and-operations.md#decisions)'s note after its decision 2: `show_in_rest`, or a dedicated plugin route, or another way), beside the [step 2.3 spec](../specs/phase-2/2.3-summarizer-code.md#decisions)'s decisions 1 and 2, so how the command finds the posts may change.
- Whether the chart's `resummarize` values offer the command's `--dry-run`, to list the posts before they are queued, comes from step 2.4's chart, not yet written.
- The first prompt version, `summary-v1`, is in `prompts/summary-v1.yaml` on the step 2.3 branch of `russetleaf-llm-summarizer` ([pull request #3](https://github.com/russetleaf/russetleaf-llm-summarizer/pull/3), not yet merged); later versions come from step 4.4.
- MLflow's hostname (`<mlflow-host>` in Check 4) is the [step 4.4 spec](../specs/phase-2/4.4-mlflow.md)'s decision 2, **PENDING** the operator.
- The LLM dashboard's title and UID come from step 2.5's `chart/dashboards/llm.json`, not yet written, so Fix 3's step 8 opens it from a search of Grafana's dashboards; once the UID is set, the step links `https://monitoring.russetleaf.dev/d/<uid>` directly.
- The count in Fix 3's step 7 uses `wp post list` with the proposed meta keys; the keys follow the step 2.3 spec's decision 2.
- Whether the desktop's SSH agent lists the signing key in `ssh-add -l` while it is still locked, and so asks for the passphrase in a dialog at the first signature in place of the `ssh-add` prompt in step 1 of each fix (the note above Fix 1), is checked at the drill.
- `SummaryQualityBudgetBurn` depends on the [step 5.2 spec](../specs/phase-2/5.2-ai-observability-and-operations.md#decisions)'s decision 1, **PENDING** the operator.
