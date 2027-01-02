# ADR 1071: A second verifier of a different model family, as evidence only

- **Status:** Accepted
- **Date:** 2027-01-01
- **Applies to:** both
- **Phase:** 1 (outside a plan step: the [`rl-verify` spec](../../specs/phase-1/rl-cross-review.md), decisions 1 to 12, answered by the operator on 2027-01-01). It runs in the four public repositories, which serve both sites; a later phase's repository joins when it is public.

> **Update ([decision log](../plan.md#decision-log), 2027-01-01, the agent naming rule):** `rl-verify` is renamed **`rl-cross-review`**, a name that says what the tool is for and keeps it apart from the Claude `rl-agent-verifier` agent, under the operator's answer B to the agent naming brief: the defined agents take the prefix `rl-agent-`, and a tool the operator also runs is `rl-<purpose>`. The command and its installed copy, `tools/rl_cross_review/`, the findings form `rl-cross-review/v1`, the spec, the setup guide and the runbook, the account `russetleaf-cross-review-openai@russetleaf.dev` and the Bitwarden and keyring items (`OpenAI rl-cross-review - login`) follow; nothing under the old name had been installed or created. This ADR keeps its number and file name, and the text below keeps the name under which it was decided. Since [pull request #1218](https://github.com/russetleaf/russetleaf-docs/pull/1218), the tool lives in `tools/rl_cross_review/` and its installed policy at `~/.local/lib/rl-cross-review/policy.toml`, and risk R47 in the [risk register](../../security/risk-register.md) is the OpenAI API key, not the ChatGPT sign-in the consequences below name.

> **Update ([decision log](../plan.md#decision-log), 2027-01-01, the OpenAI terms decision):** the first provider is no longer a ChatGPT Plus sign-in (decision 5's C, in the table and the consequences below): the operator answered the spec's [OpenAI terms decision](../../specs/phase-1/rl-cross-review.md#the-openai-terms-decision) B, the OpenAI API with the key of a project used only by the tool and a monthly hard spend limit, since OpenAI's Terms of Use for individuals forbid programmatic extraction of Output and Plus states no retention period for the provider evaluation's C6. The cost is usage-based, up to the hard limit ($20, the spec's decision 22, answered A on 2027-01-02, reviewed after the pilot's first week), in the same budget line; the long-lived credential of risk R47 is now the project key, and its record under the provider evaluation is the API's.

## Context

Every change in the project is written by a Claude coding agent and checked by two Claude agents, the `rl-agent-verifier` (procedures and quoted standards against the vendors' pages) and the `rl-agent-reviewer` (every agent branch), before the operator sees it ([agent setup README](../../agents/README.md#agents)). All three are one model family, so a mistake the family tends to make can pass all three. NIST SP 800-53 Rev. 5, SC-29 Heterogeneity, asks to "Employ a diverse set of information technologies for the following system components in the implementation of the system:", since "Such diversity protects against common mode failures, including those failures induced by supply chain attacks." ([csf.tools](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/)). The AI provider evaluation's decision 5, answered B by the operator ([pull request #1159](https://github.com/russetleaf/russetleaf-docs/pull/1159)), prefers a verifier of a different family from the writer.

The operator asked on 2027-01-01 for "a verifier system that could easily swap out providers, such that it essentially just has one endpoint where is calls the agreed upon vendor", with scope rules that decide from a classification whether a change is reviewed at all. The merge gate already decides which changes need the operator's approval ([agent merge gate spec](../../specs/phase-1/agent-merge-gate.md), decision 6), and the reviewer's "report is evidence, never an approval" (`AGENTS.md`).

## Decision

**`rl-verify` is the project's second verifier:** one workstation command that reviews a change with whichever provider the policy names and returns findings in one fixed JSON form, `rl-verify/v1`, whatever the provider. Its results are **evidence only, never a gate**: it never approves, merges, posts to GitHub or counts toward the merge gate, and it is never a required check. A disputed finding goes to the operator through `open-items.md` and a decision brief; a finding in a reserved category stops that line of work as `AGENTS.md` already requires.

The operator's answers of 2027-01-01 to the spec's decisions 1 to 12:

| Decision | Answer |
|---|---|
| 1. Build or adopt | D: the project's own thin engine only; PR-Agent left as an improvement ([I1-251](../improvements.md#the-list)) |
| 2. Where it runs | A: on the workstation only, installed by `scripts/workstation/setup-ubuntu.sh`; no GitHub Actions workflow |
| 3. The provider's key | A: the GNOME keyring, read only by the installed command, with a provider-side limit, as a controlled deviation |
| 4. Which repositories | A: the four public repositories only |
| 5. The first provider | C: Codex on a separate ChatGPT Plus account used only by `rl-verify`, its sign-in in the keyring, $20 a month flat with no credits and automatic reload off, subject to a test run of its token counts |
| 6. The HTTP adapter | A: built now, with a local open-weight model server as its first provider, the first rung of the fallback order |
| 7. The default tier | A: `standard` (production changes, code, specs and procedures; documentation prose skipped) |
| 8. When the allowance runs out | B: record, notify, and flag each skipped production review in the batched merge hand-off, rerun first when the window resets |
| 9. Whether findings are published | A: local only, in `~/.local/state/russetleaf/verify/` and the agents' reports |
| 10. Naming | A: installed workstation commands are named `rl-<purpose>` |
| 11. The Kiro adapter's reach | A: a `bubblewrap` confinement that sees only the clone, if a Kiro month is chosen |
| 12. Where the policy is read from | B: the installed copy only, `~/.local/lib/rl-verify/policy.toml` |

**The class of a change is the merge gate's own:** a changed file on the repository's `.github/merge-gate-paths.txt`, read at `origin/main`, or a filled **Change** section, so the two can never disagree; a caller may raise the class, never lower it.

**The fallback order** is the AI provider evaluation's decision 4, answered B: the open-weight model first, then Claude, each Claude run marked "Fallback run, writer's family (Claude)", then review by hand.

## Alternatives considered

- **Adopt PR-Agent whole** (decision 1's B): provider choice and diff review come ready, but it cannot reach providers available only through their own client (Kiro, or Codex on a ChatGPT plan), and the whole review would rest on one community project.
- **Build nothing and strengthen the Claude `reviewer`** (decision 1's C): the cheapest, but it keeps one model family, the case SC-29's "common mode failures" names, and the provider evaluation's decision 5 rules it out.
- **Make `rl-verify` a required check:** the operator's merges of production changes would wait on a third party's availability and on model output whose error rate the pilot exists to measure; rejected in every decision that touched it (decisions 8 and 9), and in `AGENTS.md`'s rule that a reviewer's report is evidence, never an approval.
- **Run it in GitHub Actions** (decision 2's B and C): it would review every pull request, the operator's included, but the provider's credential would become a long-lived stored secret that a pull request could reach.

## Consequences

- A second family reads the changes the tiers select, at a flat $20 a month while the pilot runs on the Plus plan, inside the AI provider evaluation's $40 monthly ceiling for AI suppliers; the $20 is in the development budget, within its $240 ceiling, during the build and the operating budget after it (the spec's decision 16, settled by [ADR 1072](1072-project-budgets.md)).
- Changing provider is one line of the installed policy, a production change of `tools/rl_verify/policy.toml` the operator approves, and the setup script's rerun.
- Nothing waits on OpenAI: a paused plan or an outage skips reviews, flagged and rerun first, and the Claude agents and the operator review as before.
- New work and risk: a long-lived ChatGPT sign-in in the keyring, reachable by any program running as the operator's Unix user (risk R47, [threat model](../../security/threat-model.md) B7); a prompt injection in a public pull request that steers the model, whose file reads are held inside a `bubblewrap` confinement by the spec's decision 13 (answered A). The session bus was first passed in for the keyring sign-in, filtered with `xdg-dbus-proxy` to the Secret Service (decision 19, answered A on 2027-01-01), since unfiltered it also reached the user's systemd manager, which could start a transient unit outside every namespace; once Codex took the API key for each run alone, the spec's decision 23 (answered A on 2027-01-02) passed no bus at all, so a process inside reaches neither the Secret Service's unlocked items nor the systemd manager; an exception in [ADR 1053](1053-open-source-tools-by-default.md) for the hosted plan and models; and the project's own code to keep, in `tools/rl_verify/` with its tests.

## When to revisit

- The pilot's report (one month on the policy's provider) shows the findings are mostly wrong or ungrounded, or add nothing the Claude agents miss.
- A provider offers a short-lived or federated credential to a workstation command, which reopens decision 3 and decision 2's GitHub Actions options.
- The project's Claude agents stop being the only writers, which changes what "a different family" means.
- A reviewer's findings become a gate anywhere in the project, which would reopen this ADR's "evidence only".

## Open items

- The follow-up brief of the spec's decision 15, if the test run finds nothing that names the model that answered: how Codex runs conform to NIST SP 800-53 AU-3's "Source of the event" ([`rl-verify` spec](../../specs/phase-1/rl-cross-review.md#decisions-13-to-18); decisions 13 to 18 were answered on 2027-01-01).
- The confinement's check on the workstation (`RealCodexConfinement`, once the AppArmor profile of decision 18 is loaded), recorded in the spec and the policy's `read_reach_checked` before the `codex` adapter is used.
- The ChatGPT Plus plan's record under the AI provider evaluation procedure, the test run of its token counts, and the pilot report (the spec's Tasks).

## References

- csf.tools: ["SC-29: Heterogeneity"](https://csf.tools/reference/nist-sp-800-53/r5/sc/sc-29/) (NIST SP 800-53 Rev. 5), checked 2027-01-01
- OpenAI: ["Sandboxing"](https://learn.chatgpt.com/docs/sandboxing) (Codex's read-only mode and `bubblewrap` on Linux), checked 2027-01-01
