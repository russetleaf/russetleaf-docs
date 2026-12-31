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

**Check 3. Which prompt version and model wrote the recent summaries.** The summarizer's spans carry both as attributes (step 5.2). In Grafana, open **Explore**, choose the Tempo data source, and run this TraceQL query over the last 7 days:

```text
{ resource.service.name = "post-summarizer" && name = "save summary" } | select(span.prompt_version, span.model)
```

**Expected:** each saved summary with its prompt version and the model that answered. The versions and models after the commit in Check 2 differ from those before it. Write down the earlier version (`<good-version>`) and the bad one (`<bad-version>`), or the earlier and bad model (`<good-model>`, `<bad-model>`).

**Check 4. The evaluation report of the change.** Every routing change cites an evaluation report, and every prompt version has one in MLflow (step 4.4). Open the pull request of the commit in Check 2 on GitHub and follow its link to the report.

**Expected:** the report shows the bad version passed the evaluation gate. If it did not, record that in the incident thread: the gate let it through, and the postmortem looks at why.

## Likely causes

1. A new prompt version that passed the evaluation set but does worse on real posts.
2. A routing or canary change that sent more traffic to a model that does worse, or costs more, than expected.
3. A Bedrock model's behavior changed under the same identifier, or a fallback to llama.cpp carried more traffic than usual (check the fallback panel).

## Fixes

**Fix 1. Revert the routing change.** **Risk:** low. **Reversible:** yes. **Git change.** From the clone of `russetleaf-gitops`, with `<commit>` the commit found in Check 2:

```bash
git -C ~/GitHub/russetleaf-gitops switch main
git -C ~/GitHub/russetleaf-gitops pull --ff-only
git -C ~/GitHub/russetleaf-gitops switch -c p2-5.2-revert-llm-routing
git -C ~/GitHub/russetleaf-gitops revert --no-edit <commit>
git -C ~/GitHub/russetleaf-gitops push -u origin p2-5.2-revert-llm-routing
```

**Expected:** the push ends with `branch 'p2-5.2-revert-llm-routing' set up to track 'origin/p2-5.2-revert-llm-routing'`, after a touch of the security key that holds the SSH key. The branch name follows the [naming standard](../standards/naming.md)'s `<step>-<short description>`. The pull request needs no label as a normal change; made as an emergency change, it carries the `emergency` label ([ADR 1063](../phase-1-russetleaf-dev/adr/1063-change-management.md)); and if the same cause has already led to an earlier incident or failed change, open an issue with the `problem` label in `russetleaf-gitops` linking them.

The revert changes files outside `docs/` that are not Markdown, so it is a production change: `russetleaf-gitops`' `.github/merge-gate-paths.txt` matches it, and the required check `merge-gate` (listed as `merge-gate / merge-gate` in this repository) passes only as the [agent merge gate spec](../specs/phase-1/agent-merge-gate.md#decisions) sets (decision 6, answered A). The operator keeps no `gh` sign-in, so the pull request is opened, approved and merged on `https://github.com` in the browser, behind the operator's security-key sign-in (decision 11, answered D):

1. **Open the pull request:** open `https://github.com/russetleaf/russetleaf-gitops/compare/main...p2-5.2-revert-llm-routing`, signed in as the operator's personal GitHub account; type the title `Revert <commit>: <what the routing change did>`; fill in the template's **Change** section with the incident thread's link; add the `emergency` label if it is an emergency change; click **Create pull request**. **Expected:** the pull request's page opens at `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with its checks starting at the bottom. Note `<n>`.
2. **Wait for the checks:** on that page, scroll down to the list of checks. **Expected:** within about five minutes every check is listed, then each shows a green check. The `merge-gate` row passes by itself, since the operator opened the pull request from a branch outside `agent/` (decision 8, answered A); GitHub does not let an author approve their own pull request, so no approval is given; skip step 3.
3. **Approve the head commit, when an agent opened the pull request:** if an agent prepared the revert on an `agent/` branch and opened its pull request, the `merge-gate` row fails until the operator approves the head commit (decision 7, answered A). Open `https://github.com/russetleaf/russetleaf-gitops/pull/<n>`, with `<n>` the number the agent reported; click the **Files changed** tab (the screen may label it **Files**) and read the diff, which holds only the revert of `<commit>`; click the green **Submit review** button; in the box that opens, select **Approve**; click **Submit review** in that box. GitHub's [reviewing proposed changes in a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests/reviewing-proposed-changes-in-a-pull-request) still names a **Review changes** menu that the screen no longer shows ([agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#checks), confirmed on the screen on 2026-12-30). **Expected:** within a few minutes the `merge-gate-rerun / merge-gate-rerun` row passes, the `merge-gate` row passes on its re-run, and the pull request no longer shows as blocked. A push to the branch after the approval needs a new approval of the new head commit. If the pull request still shows as blocked with a failed `merge-gate` row, re-run that run as the [agent merge gate setup guide](../phase-1-russetleaf-dev/setup/agent-merge-gate.md#checks)'s step 3 sets out: on the failed row, click **Details**; in the upper-right corner of the run, select the **Re-run jobs** drop-down and click **Re-run failed jobs**, then **Re-run jobs**. **Expected:** the re-run passes. The operator still merges it in step 4: an agent never merges a production change (`AGENTS.md`).
4. **Merge it,** once every check is green, on the same page: at the bottom of the pull request, select **Squash and merge** in the merge drop-down, click **Squash and merge**, then **Confirm squash and merge** ([merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)). **Expected:** the pull request shows **Merged**.

**Expected:** Argo CD shows the Application `llm-gateway` `Synced` and `Healthy` at the merge commit within a few minutes, and the gateway's pod has restarted with the earlier configuration:

```bash
kubectl -n llm-gateway rollout status deployment/litellm --timeout=180s
kubectl -n llm-gateway get pods -l app.kubernetes.io/name=litellm
```

**Expected:** `deployment "litellm" successfully rolled out`, and every pod's **AGE** is younger than the merge. `rollout status` alone also succeeds when nothing restarted, so the pods' age is the check that the earlier configuration was loaded.

A revert that changes only the gateway's configuration restarts the gateway only when the Deployment's pod template changes with it. In the step 2.2 build (`russetleaf-gitops` [#116](https://github.com/russetleaf/russetleaf-gitops/pull/116)), the ConfigMap `litellm-config` comes from the Kustomize `configMapGenerator`, whose content-hash suffix renames it on every change, so the revert rolls the Deployment. If the build moves to a Helm chart without a checksum annotation on the pod template, or turns the suffix off, a ConfigMap-only revert leaves the running pods on the bad configuration; when the pods are older than the merge, restart them:

```bash
kubectl -n llm-gateway rollout restart deployment/litellm
kubectl -n llm-gateway rollout status deployment/litellm --timeout=180s
```

**Expected:** `deployment.apps/litellm restarted`, then `deployment "litellm" successfully rolled out`, with every pod younger than the merge.

**Fix 2. Set the prompt version back.** **Risk:** low. **Reversible:** yes. **Git change.** Revert the commit that changed the prompt version in the summarizer's values, as in Fix 1, on a branch named `p2-5.2-revert-prompt-version`, with that branch in the pull request's address and the same approval and merge steps. **Expected:** the Application `post-summarizer` `Synced` and `Healthy`, and:

```bash
kubectl -n post-summarizer rollout status deployment/post-summarizer --timeout=180s
```

**Expected:** `deployment "post-summarizer" successfully rolled out`. KEDA may scale the summarizer to zero when the queue is empty; the rollout then completes with no pods, and the next message starts one with the earlier version.

**Fix 3. Re-summarize the affected posts.** **Risk:** low: each post is summarized again with the restored version, and the earlier summary is replaced only when the new one passes the guardrails. **Reversible:** yes, by running it again. **Git change.** Set the re-summarize Job's value in the summarizer's values to the bad version, which renders the chart's Job template (step 2.4):

```yaml
resummarize:
  promptVersion: <bad-version>
```

or, for a model, `model: <bad-model>` in place of `promptVersion`. A prompt version is the `version` field of a file in `prompts/` of `russetleaf-llm-summarizer` (the first is `summary-v1`), and a model is the name the gateway returned, as Check 3 shows them.

The Job runs the re-summarize command of step 2.4 (`src/russetleaf_llm_summarizer/requeue.py`, drafted in [`russetleaf-llm-summarizer` pull request #17](https://github.com/russetleaf/russetleaf-llm-summarizer/pull/17), not yet merged):

```bash
python -m russetleaf_llm_summarizer.requeue --prompt-version <bad-version>
```

or `--model <bad-model>` in its place. The command:

- reads every published post's summary meta through WordPress's REST API (`GET /wp-json/wp/v2/posts?status=publish&_fields=id,meta._rl_summary_model,meta._rl_summary_prompt_version`, 100 posts a page) as the summarizer's WordPress user, with its application password; the nested `_fields` ask for the two keys only, so WordPress never sends a post's text or a summary's text;
- picks the posts whose stored prompt version (`_rl_summary_prompt_version`) or model (`_rl_summary_model`) is exactly the one given (**PENDING**, as under the components above), so `summary-v1` does not match `summary-v10`;
- sends `{"post_id": <id>}` for each to the summary queue, ten to a call, with the key of the sender `rl-onprem-post-requeue` (step 1.2's decision 7, **PENDING**); the summarizer then rewrites each summary as for a new post;
- logs `<n> published posts have a summary with prompt version '<bad-version>'` (or `model '<bad-model>'`), then `queued <n> posts for a new summary`, and exits 0; it exits 1, with an `ERROR` line naming the cause, when WordPress refuses the user, a credential file is missing or SQS refuses a message, and 2 on bad arguments.

Its settings come from the Job's environment: `WORDPRESS_URL` (WordPress's in-cluster URL), `WORDPRESS_USER` (default `rl-summarizer`), `SUMMARY_QUEUE_URL`, `AWS_REGION` (default `us-east-1`), and the files mounted from the Job's Secrets, `WORDPRESS_APPLICATION_PASSWORD_FILE`, `REQUEUE_ACCESS_KEY_ID_FILE` and `REQUEUE_SECRET_ACCESS_KEY_FILE`; credentials are read only from those files. With `--dry-run` it lists the matching post IDs, one per line, and sends nothing. Open the pull request, have it approved when an agent opened it, and merge it, as in Fix 1. **Expected:** the Job completes:

```bash
kubectl -n post-summarizer wait --for=condition=complete job -l app.kubernetes.io/component=resummarize --timeout=600s
kubectl -n post-summarizer logs -l app.kubernetes.io/component=resummarize --tail=5
```

**Expected:** `condition met`, then the last line `INFO russetleaf_llm_summarizer.requeue: queued <n> posts for a new summary`, where `<n>` matches the number of summaries with the bad version in Check 3 (with no match, the last line is the count `0 published posts have a summary with ...`, and nothing is queued). After the queue drains (the LLM dashboard's queue depth back to 0), `wordpress_posts_without_summary` is 0, and the TraceQL query of Check 3 shows only `<good-version>` or `<good-model>` on the new summaries. Remove the `resummarize` value in a follow-up pull request, so the Job is not rendered again.

## Drill

In staging, with the [exercise program](../exercises.md)'s procedure, before this runbook is marked **Written**, and then with the Phase 2 drills:

1. Release a deliberately worse prompt version to staging (for example, one that asks for summaries of 400 words, which the output validation's length limit blocks).
2. Publish three posts in staging and let them be summarized with it.
3. Roll it back with Fix 2, then re-summarize with Fix 3.

**Expected:** the three posts' summaries return to the earlier prompt version (their prompt version in the post meta, `_rl_summary_prompt_version` once the step 2.3 spec's decisions 1 and 2 are answered, is the earlier one), as the [step 5.2 spec](../specs/phase-2/5.2-ai-observability-and-operations.md)'s acceptance criteria ask. Record the date in the runbook index.

## Escalation

- A summary holds personal data or text from the system prompt: declare a SEV2 in `#rl-critical`, remove the summary's meta in WordPress at once, and follow `docs/runbooks/personal-data-breach.md` for the personal data.
- The cause is a Bedrock model's change under the same identifier: route to the other model with a routing change citing its evaluation report, and check AWS's Bedrock model lifecycle page for a notice.
- Neither fix restores quality: open an incident, and hide the summary box (step 1.4's theme box) until a version that passes is found; how the box is hidden comes from step 1.4's build.

## Related

- The LLM dashboard (step 2.5) and the AI SLO dashboard (step 5.2, `rl-ai-slos`).
- `docs/runbooks/rollback-applications.md` (drafted in [pull request #668](https://github.com/russetleaf/russetleaf-docs/pull/668), not yet merged) for the summarizer's own release.
- The [Phase 2 design's rollback](../phase-2-ai-mlops/design.md#rollback) and [updates](../phase-2-ai-mlops/design.md#updates).

## Gaps closed at the first drill

- The summarizer's values file (written here as under `apps/post-summarizer/`), the `resummarize` value's keys and the Job's labels come from step 2.4's build, not yet written.
- Whether a revert of the gateway's configuration alone restarts the gateway: true while `russetleaf-gitops` #116's `configMapGenerator` keeps its content-hash suffix; Fix 1's pod-age check and `rollout restart` cover a build that loses it (a Helm chart with no checksum annotation on the pod template, or the suffix turned off). The Deployment's name, `litellm`, is #116's.
- The span name `save summary` and the attributes `prompt_version` and `model` come from step 5.2's tracing work.
- The Application names `llm-gateway` and `post-summarizer`, and the Deployment names, are taken from the draft in `russetleaf-gitops` pull request #116 and the step 2.4 spec.
- The summary's meta keys (`_rl_summary`, `_rl_summary_model`, `_rl_summary_prompt_version`) are the [step 2.3 spec](../specs/phase-2/2.3-summarizer-code.md#decisions)'s proposal, **PENDING** the operator under its decisions 1 (the role and the plugin route that saves the keys) and 2 (their names).
- The re-summarize command is `python -m russetleaf_llm_summarizer.requeue`, the module path of the summarizer's package (the [step 2.4 spec](../specs/phase-2/2.4-summarizer-chart-and-release.md)'s `summarizer.requeue` is its short form), as built in [`russetleaf-llm-summarizer` pull request #17](https://github.com/russetleaf/russetleaf-llm-summarizer/pull/17), not yet merged; its flags, environment variables, log lines and exit codes above are that build's.
- The command finds the posts through the `meta` object of WordPress's posts endpoint, so step 1.4's plugin must register the three meta keys with `show_in_rest`; that registration waits on the [step 2.3 spec](../specs/phase-2/2.3-summarizer-code.md#decisions)'s decisions 1 and 2.
- Whether the chart's `resummarize` values offer the command's `--dry-run`, to list the posts before they are queued, comes from step 2.4's chart, not yet written.
- The first prompt version, `summary-v1`, is in `prompts/summary-v1.yaml` on the step 2.3 branch of `russetleaf-llm-summarizer` ([pull request #3](https://github.com/russetleaf/russetleaf-llm-summarizer/pull/3), not yet merged); later versions come from step 4.4.
- `SummaryQualityBudgetBurn` depends on the [step 5.2 spec](../specs/phase-2/5.2-ai-observability-and-operations.md#decisions)'s decision 1, **PENDING** the operator.
